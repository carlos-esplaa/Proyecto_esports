"""
Training orchestrator for all ML models.
Run: python -m app.ml.train [--model all|draft|winrate|build|val]
"""
import argparse
import asyncio
import logging
from pathlib import Path

import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
import joblib

from app.config import settings
from app.db.session import AsyncSessionLocal
from app.ml.feature_engineering import (
    extract_lol_draft_features,
    extract_lol_winrate_features,
    extract_lol_build_data,
    extract_val_composition_features,
)
from app.ml.lol_draft_model import LoLDraftModel
from app.ml.build_recommender import BuildRecommender
from app.ml.val_comp_model import ValCompModel

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

MODELS_DIR = Path(settings.ml_models_path)


async def train_draft_model():
    logger.info("=== Training LoL Draft Model ===")
    async with AsyncSessionLocal() as db:
        X, y, champion_encoder = await extract_lol_draft_features(db)

    if len(X) == 0:
        logger.warning("No draft data available. Run the ETL pipeline first.")
        return

    n_champions = len(champion_encoder)
    logger.info(f"Dataset: {X.shape[0]} samples, {n_champions} champions")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = LoLDraftModel(n_champions=n_champions)
    model.train(X_train, y_train, eval_set=(X_test, y_test))

    metrics = model.evaluate(X_test, y_test, cv=3)
    logger.info(f"Draft model metrics: {metrics}")

    model.save(MODELS_DIR / "lol_draft_model.pkl", champion_encoder)


async def train_winrate_model():
    logger.info("=== Training LoL Winrate Model ===")
    async with AsyncSessionLocal() as db:
        X, y, champion_encoder = await extract_lol_winrate_features(db)

    if len(X) == 0:
        logger.warning("No winrate data available. Run the ETL pipeline first.")
        return

    logger.info(f"Dataset: {X.shape[0]} samples")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    model = LogisticRegression(
        max_iter=1000, C=1.0, solver="lbfgs", random_state=42
    )
    model.fit(X_train, y_train)

    accuracy = model.score(X_test, y_test)
    logger.info(f"Winrate model accuracy: {accuracy:.4f}")

    bundle = {"model": model, "champion_encoder": champion_encoder}
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, MODELS_DIR / "lol_winrate_model.pkl")
    logger.info(f"Winrate model saved to {MODELS_DIR / 'lol_winrate_model.pkl'}")


async def train_build_recommender():
    logger.info("=== Training Build Recommender ===")
    async with AsyncSessionLocal() as db:
        builds_df = await extract_lol_build_data(db)

    if builds_df.empty:
        logger.warning("No build data available. Run the ETL pipeline first.")
        return

    logger.info(f"Build records: {len(builds_df)}")

    recommender = BuildRecommender()
    recommender.train(builds_df)
    recommender.save(MODELS_DIR / "lol_build_recommender.pkl")


async def train_val_model():
    logger.info("=== Training Valorant Composition Model ===")
    async with AsyncSessionLocal() as db:
        X, y, agent_encoder, map_encoder = await extract_val_composition_features(db)

    if len(X) == 0:
        logger.warning("No Valorant data available. Run the ETL pipeline first.")
        return

    n_agents = len(agent_encoder)
    n_maps = len(map_encoder)
    logger.info(f"Dataset: {X.shape[0]} samples, {n_agents} agents, {n_maps} maps")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = ValCompModel(n_agents=n_agents, n_maps=n_maps)
    model.train(X_train, y_train, eval_set=(X_test, y_test))

    metrics = model.evaluate(X_test, y_test, cv=3)
    logger.info(f"Val comp model metrics: {metrics}")

    model.save(MODELS_DIR / "val_comp_model.pkl", agent_encoder, map_encoder)


async def train_all():
    await train_draft_model()
    await train_winrate_model()
    await train_build_recommender()
    await train_val_model()


def main():
    parser = argparse.ArgumentParser(description="Train ML models")
    parser.add_argument(
        "--model",
        choices=["all", "draft", "winrate", "build", "val"],
        default="all",
        help="Which model(s) to train",
    )
    args = parser.parse_args()

    model_map = {
        "draft": train_draft_model,
        "winrate": train_winrate_model,
        "build": train_build_recommender,
        "val": train_val_model,
        "all": train_all,
    }

    asyncio.run(model_map[args.model]())


if __name__ == "__main__":
    main()
