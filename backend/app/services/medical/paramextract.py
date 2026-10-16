"""Deterministic lab-parameter extraction: 35+ patterns with reference ranges.

This is the reliable skeleton the LLM wraps its interpretation around — values
shown to the user are always traceable to the report text. The LLM adds
parameters the regex set misses (clearly marked as AI-extracted).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Param:
    name: str
    value: float
    unit: str
    ref: str
    status: str  # normal | high | low
    source: str = "extractor"  # extractor | ai


@dataclass
class ExtractionResult:
    params: list[Param] = field(default_factory=list)
    text_chars: int = 0

    def as_lines(self) -> str:
        return "\n".join(
            f"- {p.name}: {p.value} {p.unit} (ref {p.ref}) -> {p.status.upper()}"
            for p in self.params
        ) or "No parameters matched."


# name -> (regex capturing value, unit, low, high)
_PATTERNS: list[tuple[str, str, str, float | None, float | None]] = [
    ("Hemoglobin", r"haemoglobin|hemoglobin", r"([0-9]+\.?[0-9]*)\s*(g/dl|gm%)", 13.0, 17.0),
    ("Hematocrit", r"hematocrit|haematocrit|\bpcv\b|packed cell volume", r"([0-9]+\.?[0-9]*)\s*%", 40.0, 50.0),
    ("RBC", r"\brbc\b|red (blood )?cell count", r"([0-9]+\.?[0-9]*)\s*(million|10\^6|x10\^12|\*10\^12)", 4.5, 5.9),
    ("WBC", r"\bwbc\b|total leukocyte|leucocyte count|white (blood )?cell", r"([0-9]+\.?[0-9]*)\s*(x10\^?3|\*10\^?3|10\^3|k/ul|thou|/cumm|cells?/ul)", 4.0, 11.0),
    ("Platelets", r"platelet", r"([0-9]+\.?[0-9]*)\s*(x10\^?3|\*10\^?3|10\^3|k/ul|lakh|/cumm)", 150.0, 450.0),
    ("MCV", r"\bmcv\b|mean corpuscular volume", r"([0-9]+\.?[0-9]*)\s*(fl|femtoliter)", 80.0, 100.0),
    ("MCH", r"\bmch\b|mean corpuscular hemoglobin\b", r"([0-9]+\.?[0-9]*)\s*(pg|picogram)", 27.0, 33.0),
    ("MCHC", r"\bmchc\b", r"([0-9]+\.?[0-9]*)\s*(g/dl|gm%)", 32.0, 36.0),
    ("ESR", r"\besr\b|erythrocyte sed", r"([0-9]+\.?[0-9]*)\s*(mm/hr|mm per hr)", 0.0, 20.0),
    ("Glucose (fasting)", r"fasting (blood )?(glucose|sugar)|fbs|glucose fasting", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 70.0, 99.0),
    ("Glucose (random)", r"random (blood )?(glucose|sugar)|rbs|postprandial|pp (blood )?sugar", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 70.0, 140.0),
    ("HbA1c", r"\bhba1c\b|glycated hemoglobin|glycosylated", r"([0-9]+\.?[0-9]*)\s*%", 4.0, 5.6),
    ("Total Cholesterol", r"total cholesterol|cholesterol total|serum cholesterol", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", None, 200.0),
    ("LDL", r"\bldl\b", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", None, 100.0),
    ("HDL", r"\bhdl\b", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 40.0, None),
    ("Triglycerides", r"triglyceride", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", None, 150.0),
    ("Creatinine", r"creatinine", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 0.7, 1.3),
    ("Urea", r"\burea\b|blood urea\b", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 15.0, 45.0),
    ("Uric Acid", r"uric acid", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 3.5, 7.2),
    ("Sodium", r"\bsodium\b|\bna\+?\b", r"([0-9]{3}\.?[0-9]*)\s*(mmol/l|meq/l)", 135.0, 145.0),
    ("Potassium", r"\bpotassium\b|\bk\+?\b", r"([0-9]+\.?[0-9]*)\s*(mmol/l|meq/l)", 3.5, 5.1),
    ("Calcium", r"\bcalcium\b", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 8.6, 10.3),
    ("TSH", r"\btsh\b|thyroid stimulating", r"([0-9]+\.?[0-9]*)\s*(uiu/ml|miu/l|iu/ml|uIU/ml)", 0.4, 4.0),
    ("T3", r"\bt3\b|triiodothyronine|total t3", r"([0-9]+\.?[0-9]*)\s*(ng/ml|pg/ml)", 0.8, 2.0),
    ("T4", r"\bt4\b|thyroxine|total t4", r"([0-9]+\.?[0-9]*)\s*(ug/dl|ng/dl)", 5.1, 14.1),
    ("ALT (SGPT)", r"\balt\b|\bsgpt\b", r"([0-9]+\.?[0-9]*)\s*(u/l|iu/l)", 7.0, 55.0),
    ("AST (SGOT)", r"\bast\b|\bsgot\b", r"([0-9]+\.?[0-9]*)\s*(u/l|iu/l)", 8.0, 48.0),
    ("Bilirubin (total)", r"bilirubin", r"([0-9]+\.?[0-9]*)\s*(mg/dl|mg%)", 0.2, 1.2),
    ("Alkaline Phosphatase", r"alkaline phosphatase|\balp\b", r"([0-9]+\.?[0-9]*)\s*(u/l|iu/l)", 40.0, 129.0),
    ("Albumin", r"\balbumin\b", r"([0-9]+\.?[0-9]*)\s*(g/dl|gm/dl)", 3.5, 5.2),
    ("Total Protein", r"total protein", r"([0-9]+\.?[0-9]*)\s*(g/dl|gm/dl)", 6.0, 8.3),
    ("Vitamin D", r"vitamin d|25-?oh ?d|cholecalciferol", r"([0-9]+\.?[0-9]*)\s*(ng/ml|nmol/l)", 30.0, 100.0),
    ("Vitamin B12", r"vitamin b12|\bb12\b", r"([0-9]+\.?[0-9]*)\s*(pg/ml|pmol/l)", 200.0, 900.0),
    ("Ferritin", r"ferritin", r"([0-9]+\.?[0-9]*)\s*(ng/ml|ng/dl)", 30.0, 400.0),
    ("Iron (serum)", r"serum iron|\biron\b", r"([0-9]+\.?[0-9]*)\s*(ug/dl|mcg/dl)", 60.0, 170.0),
    ("PSA", r"\bpsa\b|prostatic? specific", r"([0-9]+\.?[0-9]*)\s*(ng/ml)", 0.0, 4.0),
    ("CRP", r"\bcrp\b|c-?reactive protein", r"([0-9]+\.?[0-9]*)\s*(mg/l|mg/dl)", 0.0, 5.0),
    ("D-Dimer", r"d[- ]?dimer", r"([0-9]+\.?[0-9]*)\s*(ug/ml|ng/ml)", 0.0, 0.5),
    ("Troponin I", r"troponin ?i", r"([0-9]+\.?[0-9]*)\s*(ng/ml|ug/l)", 0.0, 0.04),
    ("Prothrombin Time (INR)", r"\binr\b", r"([0-9]+\.?[0-9]*)\s*(inr)?", 0.8, 1.2),
    ("Beta-hCG", r"beta[- ]?hcg|\bhcg\b", r"([0-9]+\.?[0-9]*)\s*(miu/ml|iu/l)", 0.0, 5.0),
    ("Free T4", r"free t4|ft4", r"([0-9]+\.?[0-9]*)\s*(ng/dl|ug/dl)", 0.8, 1.8),
    ("Insulin (fasting)", r"fasting insulin|\binsulin\b", r"([0-9]+\.?[0-9]*)\s*(uiu/ml|miu/l)", 2.6, 24.9),
]


def _status(value: float, low: float | None, high: float | None) -> str:
    if low is not None and value < low:
        return "low"
    if high is not None and value > high:
        return "high"
    return "normal"


def extract_parameters(text: str) -> ExtractionResult:
    """Find 'Parameter ... value unit' near the parameter name mention."""
    clean = re.sub(r"\s+", " ", text)
    clean = re.sub(r"[|¦·]", " ", clean)
    params: list[Param] = []
    seen: set[str] = set()
    lowtext = clean.lower()
    for name, name_re, val_re, low, high in _PATTERNS:
        for m in re.finditer(name_re, lowtext, re.I):
            window = clean[m.start() : m.start() + 160]
            vm = re.search(val_re, window, re.I)
            if not vm:
                continue
            try:
                value = float(vm.group(1))
            except ValueError:
                continue
            if name in seen:
                break
            unit = (vm.group(2) if vm.lastindex and vm.lastindex >= 2 else "").strip() or "—"
            # prefer the range printed on the report itself (e.g. "12.0 - 15.0", "< 200", "> 40")
            ref_low, ref_high, ref_str = low, high, None
            # ranges are printed immediately after the value/units; cap the lookahead
            # so a neighbouring test's range (e.g. TSH 0.4-4.0) can't be borrowed
            after = window[vm.end():vm.end() + 44]
            rm = re.search(
                r"\(?\s*(?:ref(?:erence)?\s*[:.]?\s*)?(<|<=|>|>=)?\s*([0-9]+\.?[0-9]*)\s*(?:-|–|to)\s*([0-9]+\.?[0-9]*)",
                after, re.I,
            )
            rm2 = re.search(r"\(?\s*(?:ref(?:erence)?\s*[:.]?\s*)?(<|<=|>|>=)\s*([0-9]+\.?[0-9]*)", after, re.I)
            # nearest printed range wins (a far "X - Y" may belong to the next test's row)
            if rm2 and (not rm or rm2.start() < rm.start()):
                op, num = rm2.group(1), float(rm2.group(2))
                if op in (">", ">="):
                    ref_low, ref_high = num, None
                else:
                    ref_low, ref_high = None, num
                ref_str = f"{op} {rm2.group(2)}"
            elif rm:
                ref_low, ref_high = float(rm.group(2)), float(rm.group(3))
                ref_str = f"{rm.group(2)} – {rm.group(3)}"
            ref = ref_str or f"{low if low is not None else '—'} – {high if high is not None else '—'}"
            params.append(Param(name=name, value=value, unit=unit, ref=ref, status=_status(value, ref_low, ref_high)))
            seen.add(name)
            break
    return ExtractionResult(params=params, text_chars=len(text))


# Report kind detection (deterministic, used for routing + UI badge)
_KIND_HINTS = {
    "blood_panel": ["hemoglobin", "platelet", "wbc", "rbc", "cbc", "complete blood", "mcv", "mch"],
    "lipid_panel": ["cholesterol", "ldl", "hdl", "triglyceride"],
    "metabolic_panel": ["glucose", "hba1c", "fasting sugar"],
    "thyroid": ["tsh", "thyroxine", "triiodothyronine", "t3", "t4"],
    "liver_panel": ["sgpt", "sgot", "bilirubin", "alt", "ast", "albumin"],
    "renal_panel": ["creatinine", "urea", "egfr"],
    "urinalysis": ["urine", "urinalysis", "proteinuria"],
    "radiology": ["x-ray", "xray", "radiograph", "mri", "ct scan", "ultrasound", "sonography", "mammogram", "echocardiogram", "impression:", "findings:"],
    "pathology": ["biopsy", "histopath", "cytology", "malignant", "carcinoma", "specimen", "pap smear", "fnac"],
    "prescription": ["rx", "prescri", "tab ", "cap ", "syrup", "dosage", "1-0-1"],
    "discharge_summary": ["discharge", "admitted", "diagnosis at discharge", " operative"],
}


def detect_kind(text: str) -> str:
    low = text.lower()
    scores: dict[str, int] = {}
    for kind, hints in _KIND_HINTS.items():
        scores[kind] = sum(1 for h in hints if h in low)
    best = max(scores.items(), key=lambda kv: kv[1])
    return best[0] if best[1] >= 2 else "other"
