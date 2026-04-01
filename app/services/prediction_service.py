from pathlib import Path
import joblib
import numpy as np

from app.config import settings


class PredictionService:
    """Loads trained ML models and provides prediction methods."""

    def __init__(self):
        self._models_path = Path(settings.ml_models_path)
        self._draft_model = None
        self._winrate_model = None
        self._val_comp_model = None
        self._champion_encoder: dict[str, int] = {}
        self._champion_decoder: dict[int, str] = {}
        self._agent_encoder: dict[str, int] = {}
        self._agent_decoder: dict[int, str] = {}
        self._load_models()

    def _load_models(self):
        draft_path = self._models_path / "lol_draft_model.pkl"
        if draft_path.exists():
            bundle = joblib.load(draft_path)
            self._draft_model = bundle["model"]
            self._champion_encoder = bundle["champion_encoder"]
            self._champion_decoder = {v: k for k, v in self._champion_encoder.items()}

        winrate_path = self._models_path / "lol_winrate_model.pkl"
        if winrate_path.exists():
            self._winrate_model = joblib.load(winrate_path)["model"]

        val_path = self._models_path / "val_comp_model.pkl"
        if val_path.exists():
            bundle = joblib.load(val_path)
            self._val_comp_model = bundle["model"]
            self._agent_encoder = bundle["agent_encoder"]
            self._agent_decoder = {v: k for k, v in self._agent_encoder.items()}

    @property
    def lol_ready(self) -> bool:
        return self._draft_model is not None

    @property
    def val_ready(self) -> bool:
        return self._val_comp_model is not None

    def _encode_draft_state(
        self, blue_picks: list[str], red_picks: list[str], bans: list[str]
    ) -> np.ndarray:
        n = len(self._champion_encoder)
        features = np.zeros(n * 3, dtype=np.float32)
        for champ in blue_picks:
            idx = self._champion_encoder.get(champ)
            if idx is not None:
                features[idx] = 1
        for champ in red_picks:
            idx = self._champion_encoder.get(champ)
            if idx is not None:
                features[n + idx] = 1
        for champ in bans:
            idx = self._champion_encoder.get(champ)
            if idx is not None:
                features[2 * n + idx] = 1
        return features

    async def predict_draft(
        self,
        blue_team_picks: list[str],
        red_team_picks: list[str],
        bans: list[str],
        team_side: str,
        pick_position: int,
    ) -> dict:
        if not self.lol_ready:
            return self._fallback_draft_prediction(blue_team_picks, red_team_picks, bans, team_side)

        features = self._encode_draft_state(blue_team_picks, red_team_picks, bans)
        probabilities = self._draft_model.predict_proba([features])[0]

        taken = set()
        for champ in blue_team_picks + red_team_picks + bans:
            idx = self._champion_encoder.get(champ)
            if idx is not None:
                taken.add(idx)

        for idx in taken:
            probabilities[idx] = 0

        top_indices = np.argsort(probabilities)[::-1][:5]
        recommendations = []
        for idx in top_indices:
            name = self._champion_decoder.get(idx, f"Champion_{idx}")
            recommendations.append({
                "champion": name,
                "confidence": float(probabilities[idx]),
                "expected_win_rate": None,
            })

        win_prob = 0.5
        if self._winrate_model is not None:
            comp_features = self._encode_draft_state(blue_team_picks, red_team_picks, [])
            win_prob = float(self._winrate_model.predict_proba([comp_features[:len(self._champion_encoder) * 2]])[0][1])
            if team_side == "red":
                win_prob = 1 - win_prob

        return {
            "champions": recommendations,
            "win_probability": win_prob,
            "build": None,
        }

    def _fallback_draft_prediction(
        self,
        blue_picks: list[str],
        red_picks: list[str],
        bans: list[str],
        team_side: str,
    ) -> dict:
        """Return a neutral prediction when no model is loaded."""
        return {
            "champions": [
                {"champion": "N/A - model not trained", "confidence": 0.0, "expected_win_rate": None}
            ],
            "win_probability": 0.5,
            "build": None,
        }

    async def predict_winrate(
        self, blue_picks: list[str], red_picks: list[str]
    ) -> dict:
        if not self.lol_ready or self._winrate_model is None:
            return {"blue_win_probability": 0.5, "red_win_probability": 0.5}

        n = len(self._champion_encoder)
        features = self._encode_draft_state(blue_picks, red_picks, [])[:n * 2]
        blue_prob = float(self._winrate_model.predict_proba([features])[0][1])
        return {
            "blue_win_probability": blue_prob,
            "red_win_probability": 1 - blue_prob,
        }

    async def predict_val_composition(
        self,
        map_name: str,
        ally_agents: list[str],
        enemy_agents: list[str],
        ally_side: str,
    ) -> dict:
        if not self.val_ready:
            return self._fallback_val_prediction()

        n = len(self._agent_encoder)
        features = np.zeros(n * 2 + 1, dtype=np.float32)
        for agent in ally_agents:
            idx = self._agent_encoder.get(agent)
            if idx is not None:
                features[idx] = 1
        for agent in enemy_agents:
            idx = self._agent_encoder.get(agent)
            if idx is not None:
                features[n + idx] = 1

        features[-1] = hash(map_name) % 100 / 100.0

        probabilities = self._val_comp_model.predict_proba([features])[0]
        taken = set()
        for agent in ally_agents + enemy_agents:
            idx = self._agent_encoder.get(agent)
            if idx is not None:
                taken.add(idx)

        for idx in taken:
            if idx < len(probabilities):
                probabilities[idx] = 0

        top_indices = np.argsort(probabilities)[::-1][:5]
        recommendations = []
        for idx in top_indices:
            name = self._agent_decoder.get(idx, f"Agent_{idx}")
            recommendations.append({
                "agent": name,
                "confidence": float(probabilities[idx]),
                "expected_win_rate": None,
            })

        return {
            "recommended_agents": recommendations,
            "win_probability": 0.5,
        }

    def _fallback_val_prediction(self) -> dict:
        return {
            "recommended_agents": [
                {"agent": "N/A - model not trained", "confidence": 0.0, "expected_win_rate": None}
            ],
            "win_probability": 0.5,
        }
