"""
Valorant Composition Prediction Model.
Predicts the best agent to pick given the current composition and map.
"""
import logging
import numpy as np
import joblib
from pathlib import Path
from sklearn.model_selection import cross_val_score

import xgboost as xgb

logger = logging.getLogger(__name__)


class ValCompModel:
    def __init__(self, n_agents: int, n_maps: int = 1):
        self.n_agents = n_agents
        self.n_maps = n_maps
        self.model = xgb.XGBClassifier(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.05,
            objective="multi:softprob",
            num_class=n_agents,
            use_label_encoder=False,
            eval_metric="mlogloss",
            tree_method="hist",
            n_jobs=-1,
            random_state=42,
        )
        self._is_trained = False

    def train(self, X: np.ndarray, y: np.ndarray, eval_set: tuple | None = None):
        if len(X) == 0:
            logger.warning("No training data provided for Valorant comp model")
            return

        logger.info(
            f"Training Valorant comp model: {X.shape[0]} samples, "
            f"{X.shape[1]} features, {self.n_agents} classes"
        )

        fit_params = {}
        if eval_set is not None:
            fit_params["eval_set"] = [eval_set]
            fit_params["verbose"] = 50

        self.model.fit(X, y, **fit_params)
        self._is_trained = True
        logger.info("Valorant comp model training complete")

    def evaluate(self, X: np.ndarray, y: np.ndarray, cv: int = 5) -> dict:
        if len(X) < cv:
            return {"accuracy": 0.0}

        scores = cross_val_score(self.model, X, y, cv=cv, scoring="accuracy")
        logger.info(f"Val comp model CV accuracy: {scores.mean():.4f} (+/- {scores.std():.4f})")

        return {
            "accuracy": float(scores.mean()),
            "accuracy_std": float(scores.std()),
        }

    def predict(
        self, X: np.ndarray, excluded_indices: set[int] | None = None
    ) -> list[tuple[int, float]]:
        if not self._is_trained:
            return []

        probabilities = self.model.predict_proba(X)[0]

        if excluded_indices:
            for idx in excluded_indices:
                if idx < len(probabilities):
                    probabilities[idx] = 0

        top_indices = np.argsort(probabilities)[::-1][:5]
        return [(int(idx), float(probabilities[idx])) for idx in top_indices]

    def save(self, path: Path, agent_encoder: dict[str, int], map_encoder: dict[str, int]):
        path.parent.mkdir(parents=True, exist_ok=True)
        bundle = {
            "model": self.model,
            "agent_encoder": agent_encoder,
            "map_encoder": map_encoder,
            "n_agents": self.n_agents,
            "n_maps": self.n_maps,
        }
        joblib.dump(bundle, path)
        logger.info(f"Valorant comp model saved to {path}")

    @classmethod
    def load(cls, path: Path) -> "ValCompModel":
        bundle = joblib.load(path)
        instance = cls(n_agents=bundle["n_agents"], n_maps=bundle["n_maps"])
        instance.model = bundle["model"]
        instance._is_trained = True
        return instance
