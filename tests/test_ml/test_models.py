import numpy as np
import pytest
from app.ml.lol_draft_model import LoLDraftModel
from app.ml.val_comp_model import ValCompModel
from app.ml.build_recommender import BuildRecommender
import pandas as pd


def _make_draft_data(n_champs=20, n_samples=200):
    rng = np.random.RandomState(42)
    X = rng.randint(0, 2, size=(n_samples, n_champs * 3)).astype(np.float32)
    y = rng.randint(0, n_champs, size=n_samples).astype(np.int32)
    return X, y


def test_draft_model_train_predict():
    X, y = _make_draft_data()
    model = LoLDraftModel(n_champions=20)
    model.train(X, y)
    predictions = model.predict(X[:1], excluded_indices={0, 1})
    assert len(predictions) == 5
    for idx, prob in predictions:
        assert isinstance(idx, int)
        assert 0 <= prob <= 1
    assert all(idx not in {0, 1} for idx, _ in predictions)


def test_draft_model_no_data():
    model = LoLDraftModel(n_champions=20)
    result = model.predict(np.zeros((1, 60), dtype=np.float32))
    assert result == []


def test_val_model_train_predict():
    rng = np.random.RandomState(42)
    n_agents = 10
    n_maps = 3
    n_samples = 100
    X = rng.randint(0, 2, size=(n_samples, n_agents * 2 + n_maps)).astype(np.float32)
    y = rng.randint(0, n_agents, size=n_samples).astype(np.int32)

    model = ValCompModel(n_agents=n_agents, n_maps=n_maps)
    model.train(X, y)
    predictions = model.predict(X[:1])
    assert len(predictions) == 5


def test_build_recommender():
    df = pd.DataFrame({
        "champion": ["Jinx"] * 10 + ["Ahri"] * 10,
        "role": ["BOTTOM"] * 10 + ["MIDDLE"] * 10,
        "items": ['[3006, 3031, 3094, 3036, 0, 0, 0]'] * 20,
        "runes": ['{"styles": []}'] * 20,
        "summoner_spells": ["4,7"] * 20,
        "win": [True] * 8 + [False] * 2 + [True] * 6 + [False] * 4,
        "kills": [5] * 20,
        "deaths": [3] * 20,
        "assists": [7] * 20,
    })
    rec = BuildRecommender()
    rec.train(df)
    result = rec.recommend("Jinx", "BOTTOM")
    assert "items" in result
    assert "runes" in result
    assert result["win_rate"] is not None
    assert result["win_rate"] > 0


def test_build_recommender_unknown():
    rec = BuildRecommender()
    rec._build_stats = {}
    rec._is_trained = True
    result = rec.recommend("UnknownChamp", "TOP")
    assert result["items"] == []
    assert result["win_rate"] is None
