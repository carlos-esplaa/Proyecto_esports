"""El generador demo produce el esquema de Oracle's Elixir y es determinista."""
import pandas as pd
import pytest

from heretics.data.oe_schema import OE_COLUMNS
from heretics.data.synthetic import DemoWorld, generate_ranked_frames


@pytest.fixture(scope="module")
def world_df():
    return DemoWorld(seed=1, years=(2024,)).generate()


def test_schema_and_shape(world_df):
    assert list(world_df.columns) == OE_COLUMNS
    per_game = world_df.groupby("gameid").size()
    assert (per_game == 12).all()
    assert set(world_df["position"]) == {"top", "jng", "mid", "bot", "sup", "team"}


def test_lane_diffs_are_mirrored(world_df):
    p = world_df[world_df.position != "team"]
    x = p.pivot_table(index=["gameid", "position"], columns="side", values="golddiffat15")
    assert (x["Blue"] + x["Red"]).abs().max() == 0


def test_one_winner_per_game(world_df):
    t = world_df[world_df.position == "team"]
    assert (t.groupby("gameid")["result"].sum() == 1).all()


def test_deterministic():
    a = generate_ranked_frames(20, seed=3)
    b = generate_ranked_frames(20, seed=3)
    pd.testing.assert_frame_equal(a, b)
