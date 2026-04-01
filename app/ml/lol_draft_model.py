"""
LoL Draft Prediction Model using XGBoost.
Predicts the best champion to pick given the current draft state.
"""
import logging
import numpy as np
import joblib
from pathlib import Path
from sklearn.model_selection import cross_val_score

import xgboost as xgb

logger = logging.getLogger(__name__)


class LoLDraftModel:
    def __init__(self, n_champions: int):
        self.n_champions = n_champions
        self.model = xgb.XGBClassifier(
            n_estimators=300,
            max_depth=6,
            learning_rate=0.05,
            objective="multi:softprob",
            num_class=n_champions,
            use_label_encoder=False,
            eval_metric="mlogloss",
            tree_method="hist",
            n_jobs=-1,
            random_state=42,
        )
        self._is_trained = False

    def train(self, X: np.ndarray, y: np.ndarray, eval_set: tuple | None = None):
        if len(X) == 0:
            logger.warning("No training data provided for draft model")
            return

        logger.info(
            f"Training draft model: {X.shape[0]} samples, "
            f"{X.shape[1]} features, {self.n_champions} classes"
        )

        fit_params = {}
        if eval_set is not None:
            fit_params["eval_set"] = [eval_set]
            fit_params["verbose"] = 50

        self.model.fit(X, y, **fit_params)
        self._is_trained = True
        logger.info("Draft model training complete")

    def evaluate(self, X: np.ndarray, y: np.ndarray, cv: int = 5) -> dict:
        if len(X) < cv:
            return {"accuracy": 0.0, "top5_accuracy": 0.0}

        scores = cross_val_score(self.model, X, y, cv=cv, scoring="accuracy")
        logger.info(f"Draft model CV accuracy: {scores.mean():.4f} (+/- {scores.std():.4f})")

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

    def save(self, path: Path, champion_encoder: dict[str, int]):
        path.parent.mkdir(parents=True, exist_ok=True)
        bundle = {
            "model": self.model,
            "champion_encoder": champion_encoder,
            "n_champions": self.n_champions,
        }
        joblib.dump(bundle, path)
        logger.info(f"Draft model saved to {path}")

    @classmethod
    def load(cls, path: Path) -> "LoLDraftModel":
        bundle = joblib.load(path)
        instance = cls(n_champions=bundle["n_champions"])
        instance.model = bundle["model"]
        instance._is_trained = True
        return instance
