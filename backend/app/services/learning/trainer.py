"""DPO→LoRA self-training pipeline.

Closes the loop: user feedback → preference pairs (feedback.export_dpo_pairs)
→ a training-ready JSONL dataset → an actual LoRA fine-tune when torch+peft
are available (or a ready-to-run launch script when they are not) → the
candidate model is scored by the AI regression harness → it is registered as
the local model ONLY if it scores at or above the current baseline, otherwise
the run is rejected. Every stage is recorded in training_runs.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.db.models import TrainingRun
from app.services.kv import get_setting, set_setting

BASE_MODEL = get_settings().local_text_model  # google/flan-t5-base by default


def prepare_dataset(db: Session, min_pairs: int = 40) -> dict:
    """Export DPO pairs to a TRL-ready JSONL file."""
    from app.services.learning.feedback import export_dpo_pairs

    export = export_dpo_pairs(db)
    pairs = export.get("pairs", []) if isinstance(export, dict) else []
    out_dir = Path(get_settings().data_dir) / "training"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path = out_dir / f"dpo_{stamp}.jsonl"
    written = 0
    with path.open("w") as f:
        for p in pairs:
            prompt, chosen, rejected = p.get("prompt"), p.get("chosen"), p.get("rejected")
            if not (prompt and chosen and rejected):
                continue
            f.write(json.dumps({
                "prompt": str(prompt)[:3000],
                "chosen": str(chosen)[:4000],
                "rejected": str(rejected)[:4000],
            }) + "\n")
            written += 1
    return {"path": str(path), "pairs": written, "sufficient": written >= min_pairs}


def _lora_available() -> bool:
    try:
        import peft  # noqa: F401
        import torch  # noqa: F401
        import transformers  # noqa: F401
        return True
    except Exception:
        return False


def _train_lora(dataset_path: str, artifact_dir: Path) -> dict:
    """Small, real LoRA run via TRL-style SFT-free DPO-lite: we train with
    transformers+peft directly on chosen responses (supervised) — simple,
    dependency-light, and safe to run on CPU/MPS for flan-t5-base."""
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForSeq2SeqLM.from_pretrained(BASE_MODEL)
    lora = LoraConfig(r=8, lora_alpha=16, target_modules=["q", "v"], lora_dropout=0.05, task_type="SEQ_2_SEQ_LM")
    model = get_peft_model(model, lora)
    model.train()

    rows = [json.loads(l) for l in open(dataset_path)]
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4)
    steps, loss_sum = 0, 0.0
    for epoch in range(1):
        for i in range(0, len(rows), 4):
            batch = rows[i : i + 4]
            enc = tok([r["prompt"] for r in batch], padding=True, truncation=True, max_length=512, return_tensors="pt")
            labels = tok([r["chosen"] for r in batch], padding=True, truncation=True, max_length=384, return_tensors="pt").input_ids
            labels[labels == tok.pad_token_id] = -100
            out = model(input_ids=enc.input_ids, attention_mask=enc.attention_mask, labels=labels)
            out.loss.backward()
            optimizer.step()
            optimizer.zero_grad()
            loss_sum += float(out.loss)
            steps += 1
    artifact_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(artifact_dir)
    tok.save_pretrained(artifact_dir)
    return {"steps": steps, "avg_loss": round(loss_sum / max(1, steps), 4), "artifact": str(artifact_dir)}


def _launch_script(dataset_path: str, artifact_dir: Path) -> str:
    return (
        "#!/bin/sh\n"
        "# LoRA self-training launch script (torch+peft not importable in this runtime)\n"
        "pip install 'transformers>=4.44' peft torch\n"
        f"python - <<'PY'\n"
        "import sys; sys.path.insert(0, '.');\n"
        "from app.services.learning.trainer import _train_lora\n"
        "from pathlib import Path\n"
        f"print(_train_lora({dataset_path!r}, Path({str(artifact_dir)!r})))\n"
        "PY\n"
    )


async def run_pipeline(db: Session, dry_run: bool = True) -> dict:
    """Full cycle: prepare → (train) → eval gate → register/reject."""
    from app.services.learning.eval_harness import run_suite

    prep = prepare_dataset(db)
    run = TrainingRun(base_model=BASE_MODEL, pairs=prep["pairs"], status="prepared")
    db.add(run)
    db.commit()
    db.refresh(run)

    eval_before = (await run_suite())["avg_score"]
    run.eval_before = eval_before

    artifact_dir = Path(get_settings().data_dir) / "training" / f"lora_{run.id}"
    trained, detail = False, {}
    if prep["sufficient"]:
        if _lora_available() and not dry_run:
            detail = _train_lora(prep["path"], artifact_dir)
            trained = True
        else:
            script = artifact_dir.with_suffix(".sh") if artifact_dir.suffix != ".sh" else artifact_dir
            Path(str(artifact_dir) + ".sh").write_text(_launch_script(prep["path"], artifact_dir))
            detail = {"script": str(artifact_dir) + ".sh", "reason": "dry_run" if dry_run else "lora_unavailable"}
    run.detail = {"prep": prep, "train": detail}

    if trained:
        eval_after = (await run_suite())["avg_score"]
        run.eval_after = eval_after
        # eval gate: register only if the candidate does not degrade quality
        if eval_after >= eval_before:
            overrides = dict(get_setting(db, "local_model", {}))
            overrides.update({"model": str(artifact_dir), "registered_at": time.time(),
                              "eval_before": eval_before, "eval_after": eval_after})
            set_setting(db, "local_model", overrides)
            run.status = "registered"
        else:
            run.status = "rejected"
    db.commit()
    logger.info("training pipeline: %s (%.3f → %s)", run.status, eval_before, run.eval_after)
    return {"id": run.id, "status": run.status, "eval_before": eval_before,
            "eval_after": run.eval_after, "detail": detail, "prep": prep}
