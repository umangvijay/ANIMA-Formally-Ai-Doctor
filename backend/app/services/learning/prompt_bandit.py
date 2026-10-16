"""Prompt-version arms — A/B testing of system prompts by a small bandit.

Two chat prompt variants compete; each user rating and eval score feeds back
as reward; the winner gradually takes traffic. State persists in SettingKV so
learning survives restarts and is shared across instances (via the DB)."""
from __future__ import annotations

import math
import threading

from sqlalchemy.orm import Session

from app.services.kv import get_setting, set_setting

_KEY = "prompt_arms"

# Variant "concise" is a patient-communication iteration of the base prompt:
# same safety contract, tighter output instructions.
VARIANTS: dict[str, str] = {
    "base": "",  # resolved lazily to prompts.CHAT_SYSTEM (no duplication)
    "concise": "\nEXTRA STYLE CONTRACT: Be warm but economical. Prefer short sentences and bullets. "
               "Never repeat the question back. Lead with the single most useful sentence.",
}


class PromptBandit:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.arms = list(VARIANTS)
        self._loads: dict[str, dict] = {}

    def _state(self, db: Session | None) -> dict:
        data = get_setting(db, _KEY, {a: {"n": 0, "reward": 0.5} for a in self.arms}) if db else self._loads.get("_", {})
        if not data:
            data = {a: {"n": 0, "reward": 0.5} for a in self.arms}
        for a in self.arms:
            data.setdefault(a, {"n": 0, "reward": 0.5})
        return data

    def select(self, db: Session | None = None) -> str:
        """Thompson-ish selection: explore 25%, otherwise sample proportional to reward."""
        st = self._state(db)
        if __import__("random").random() < 0.25:
            return __import__("random").choice(self.arms)
        total = sum(max(0.05, st[a]["reward"]) for a in self.arms)
        r, pick = __import__("random").uniform(0, total), self.arms[0]
        acc = 0.0
        for a in self.arms:
            acc += max(0.05, st[a]["reward"])
            if r <= acc:
                pick = a
                break
        return pick

    def system_prompt(self, arm: str) -> str:
        from app.services.medical import prompts

        return prompts.CHAT_SYSTEM + VARIANTS.get(arm, "")

    def update(self, db: Session, arm: str, reward: float) -> None:
        with self._lock:
            st = self._state(db)
            cur = st.get(arm, {"n": 0, "reward": 0.5})
            n = cur["n"] + 1
            cur["n"] = n
            cur["reward"] = round(cur["reward"] + (reward - cur["reward"]) / n, 4)
            st[arm] = cur
            set_setting(db, _KEY, st)
            self._loads["_"] = st

    def stats(self, db: Session | None = None) -> dict:
        return self._state(db)

    @staticmethod
    def reward_from_rating(rating: int) -> float:
        return 1.0 if rating >= 0 else 0.0


prompt_bandit = PromptBandit()
