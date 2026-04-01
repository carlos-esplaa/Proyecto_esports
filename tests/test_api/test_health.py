import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_lol_champions_empty():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/lol/champions")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_val_agents():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/val/agents")
    assert response.status_code == 200
    agents = response.json()
    assert len(agents) > 0
    assert "name" in agents[0]


@pytest.mark.asyncio
async def test_val_maps():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/val/maps")
    assert response.status_code == 200
    maps = response.json()
    assert len(maps) > 0


@pytest.mark.asyncio
async def test_predict_draft_no_model():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/predict/lol/draft",
            json={
                "blue_picks": [],
                "red_picks": [],
                "bans": [],
                "team_side": "blue",
                "pick_position": 0,
            },
        )
    assert response.status_code == 200
    data = response.json()
    assert "recommended_champions" in data
    assert "win_probability" in data
