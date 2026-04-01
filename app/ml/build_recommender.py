"""
Build Recommender for LoL.
Uses aggregated build statistics to recommend items and runes
based on champion, role, and win rate.
"""
import json
import logging
from collections import Counter

import numpy as np
import pandas as pd
import joblib
from pathlib import Path

logger = logging.getLogger(__name__)


class BuildRecommender:
    def __init__(self):
        self._build_stats: dict[str, dict] = {}
        self._is_trained = False

    def train(self, builds_df: pd.DataFrame):
        if builds_df.empty:
            logger.warning("No build data provided")
            return

        logger.info(f"Training build recommender with {len(builds_df)} records")

        for (champion, role), group in builds_df.groupby(["champion", "role"]):
            key = f"{champion}_{role}"
            item_counter: Counter = Counter()
            rune_counter: Counter = Counter()
            total = len(group)
            wins = group["win"].sum()

            for _, row in group.iterrows():
                try:
                    items = json.loads(row["items"])
                    non_zero_items = [str(i) for i in items if i != 0]
                    item_counter.update(non_zero_items)
                except (json.JSONDecodeError, TypeError):
                    pass

                try:
                    runes = json.loads(row["runes"])
                    self._extract_rune_ids(runes, rune_counter)
                except (json.JSONDecodeError, TypeError):
                    pass

            self._build_stats[key] = {
                "champion": champion,
                "role": role,
                "total_games": total,
                "win_rate": wins / total if total > 0 else 0,
                "top_items": item_counter.most_common(10),
                "top_runes": rune_counter.most_common(10),
            }

        self._is_trained = True
        logger.info(
            f"Build recommender trained: {len(self._build_stats)} champion-role combos"
        )

    def _extract_rune_ids(self, runes_data: dict, counter: Counter):
        if "styles" in runes_data:
            for style in runes_data["styles"]:
                for selection in style.get("selections", []):
                    counter[str(selection.get("perk", ""))] += 1
        elif "statPerks" in runes_data:
            for key, val in runes_data["statPerks"].items():
                counter[f"stat_{val}"] += 1

    def recommend(
        self,
        champion: str,
        role: str = "",
        n_items: int = 6,
        n_rune_slots: int = 6,
    ) -> dict:
        key = f"{champion}_{role}"
        stats = self._build_stats.get(key)

        if stats is None:
            for k, v in self._build_stats.items():
                if k.startswith(f"{champion}_"):
                    stats = v
                    break

        if stats is None:
            return {
                "items": [],
                "runes": {},
                "win_rate": None,
            }

        items = [item_id for item_id, _ in stats["top_items"][:n_items]]
        rune_ids = [rune_id for rune_id, _ in stats["top_runes"][:n_rune_slots]]

        return {
            "items": items,
            "runes": {"selected": rune_ids},
            "win_rate": stats["win_rate"],
        }

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"build_stats": self._build_stats}, path)
        logger.info(f"Build recommender saved to {path}")

    @classmethod
    def load(cls, path: Path) -> "BuildRecommender":
        bundle = joblib.load(path)
        instance = cls()
        instance._build_stats = bundle["build_stats"]
        instance._is_trained = True
        return instance
