"""Contextual-bandit routing (LinUCB-style) — online reinforcement learning.

For each request the router extracts a small feature vector x and picks the
provider arm with the highest upper-confidence bound:

    A[a] (dxd), b[a] (d)  ->  theta[a] = A^-1 b,  p = theta·x + alpha·sqrt(x·A^-1·x)

Reward per call blends success (1/0), speed, and later user feedback
(see learning/feedback.py). State persists to JSON so learning survives restarts.
"""
from __future__ import annotations

import json
import math
import threading
import time
from pathlib import Path

import numpy as np

from app.core.config import get_settings
from app.core.logging import logger

DIM = 9  # bias + 3 intent one-hot + image/drug/emergency flags + length + hour
ALPHA = 0.6
ARMS = ("gemini", "vertex", "hf", "local")


def feature_vector(ctx_intent: str, has_image: bool, has_drug: bool, is_emergency: bool,
                   prompt_chars: int, hour: int) -> np.ndarray:
    intent_onehot = {
        "chat": [1, 0, 0],
        "report": [0, 1, 0],
        "extract": [0, 0, 1],
    }.get(ctx_intent, [0, 0, 1])
    return np.array(
        [
            1.0,  # bias
            *intent_onehot,
            1.0 if has_image else 0.0,
            1.0 if has_drug else 0.0,
            1.0 if is_emergency else 0.0,
            min(prompt_chars, 16000) / 16000.0,
            math.sin(2 * math.pi * (hour % 24) / 24.0),
        ],
        dtype=float,
    )


class Bandit:
    """Hybrid policy: LinUCB for context sensitivity + Thompson sampling over a
    Beta posterior on recent rewards, with recency-weighted history and
    feedback-driven temporary demotion of poorly-rated arms."""

    RECENT_WINDOW = 40  # rewards kept per arm for recency-aware posteriors

    def __init__(self, state_file: str | None = None) -> None:
        self._lock = threading.Lock()
        s = get_settings()
        self.state_file = Path(state_file or s.resolved_bandit_state_file)
        self.A: dict[str, np.ndarray] = {a: np.eye(DIM) for a in ARMS}
        self.b: dict[str, np.ndarray] = {a: np.zeros(DIM) for a in ARMS}
        self.stats: dict[str, dict] = {
            a: {"trials": 0, "wins": 0, "ewma_reward": 0.5, "recent": [], "negative_streak": 0,
                "cooldown_until": 0.0, "alpha": 1.0, "beta": 1.0}
            for a in ARMS
        }
        self._load()

    # ------------------------------------------------------------------
    def _thompson(self, arm: str) -> float:
        """Sample from the Beta posterior of recent rewards (exploration-aware)."""
        st = self.stats[arm]
        return float(np.random.beta(st["alpha"], st["beta"]))

    # ------------------------------------------------------------------
    def _load(self) -> None:
        try:
            if self.state_file.exists():
                data = json.loads(self.state_file.read_text())
                for arm in ARMS:
                    if arm in data.get("A", {}):
                        A = np.array(data["A"][arm], dtype=float)
                        b = np.array(data["b"][arm], dtype=float)
                        if A.shape == (DIM, DIM) and b.shape == (DIM,):
                            self.A[arm] = A
                            self.b[arm] = b
                    if arm in data.get("stats", {}):
                        self.stats[arm] = data["stats"][arm]
        except Exception as e:
            logger.warning("bandit state load failed: %s", e)

    def _save(self) -> None:
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "A": {a: self.A[a].tolist() for a in ARMS},
                "b": {a: self.b[a].tolist() for a in ARMS},
                "stats": self.stats,
                "saved_at": time.time(),
            }
            tmp = self.state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload))
            tmp.replace(self.state_file)
        except Exception as e:
            logger.warning("bandit state save failed: %s", e)

    # ------------------------------------------------------------------
    def select(self, arms: list[str], x: np.ndarray, explore: bool = False) -> str:
        """Hybrid selection: UCB score + Thompson sample, demoting arms in
        feedback cooldown. Arms that recently drew negative user feedback are
        skipped unless they are the only option."""
        usable = [a for a in arms if a in ARMS]
        if not usable:
            return "local"
        now = time.time()
        fresh = [a for a in usable if self.stats[a]["cooldown_until"] <= now]
        if fresh:
            usable = fresh
        if len(usable) == 1:
            return usable[0]
        with self._lock:
            scores: dict[str, float] = {}
            for arm in usable:
                A_inv = np.linalg.inv(self.A[arm])
                theta = A_inv @ self.b[arm]
                ucb = float(theta @ x + (ALPHA * math.sqrt(float(x @ A_inv @ x))))
                scores[arm] = 0.6 * ucb + 0.4 * self._thompson(arm)
        # tiny random tie-break keeps exploration alive
        return max(scores, key=lambda a: scores[a] + (0.01 * np.random.rand() if explore else 0))

    COOLDOWN_SECONDS = 900  # demote an arm for 15 min after 3 consecutive dislikes

    def update(self, arm: str, x: np.ndarray, reward: float, *, user_feedback: bool = False) -> None:
        """`user_feedback=True` rewards are strong signals (thumbs) — they drive
        the posterior hard and can trigger a temporary cooldown."""
        if arm not in ARMS:
            return
        with self._lock:
            self.A[arm] += np.outer(x, x)
            self.b[arm] += reward * x
            st = self.stats[arm]
            st["trials"] += 1
            st["wins"] += 1 if reward >= 0.5 else 0
            st["ewma_reward"] = 0.9 * st["ewma_reward"] + 0.1 * reward
            # recency-weighted recent history → Beta posterior
            st["recent"] = (st.get("recent", []) + [reward])[-self.RECENT_WINDOW:]
            if user_feedback:
                step = 3.0
            else:
                step = 1.0
            if reward >= 0.5:
                st["alpha"] += step * reward
                st["beta"] += step * (1.0 - reward)
                st["negative_streak"] = 0
            else:
                st["beta"] += step
                st["negative_streak"] = st.get("negative_streak", 0) + 1
                if user_feedback and st["negative_streak"] >= 3:
                    st["cooldown_until"] = time.time() + self.COOLDOWN_SECONDS
                    st["negative_streak"] = 0
        self._save()

    def stats_view(self) -> dict:
        with self._lock:
            out = {}
            for a in ARMS:
                st = dict(self.stats[a])
                st.pop("recent", None)
                st["win_rate"] = round(self.stats[a]["wins"] / max(1, self.stats[a]["trials"]), 3)
                st["posterior_mean"] = round(
                    self.stats[a]["alpha"] / max(1e-6, self.stats[a]["alpha"] + self.stats[a]["beta"]), 3
                )
                st["in_cooldown"] = self.stats[a]["cooldown_until"] > time.time()
                out[a] = st
            return out


bandit = Bandit()
