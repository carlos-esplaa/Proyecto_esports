import pytest
from app.services.riot_api import RiotAPIClient


def test_riot_client_creation():
    client = RiotAPIClient(api_key="test-key")
    assert client.api_key == "test-key"
    assert "X-Riot-Token" in client.headers


def test_regional_url():
    client = RiotAPIClient(api_key="test-key")
    url = client._regional_url("europe", "/test/endpoint")
    assert url == "https://europe.api.riotgames.com/test/endpoint"


def test_platform_url():
    client = RiotAPIClient(api_key="test-key")
    url = client._platform_url("euw1", "/test/endpoint")
    assert url == "https://euw1.api.riotgames.com/test/endpoint"


def test_invalid_region():
    client = RiotAPIClient(api_key="test-key")
    with pytest.raises(ValueError, match="Unknown region"):
        client._regional_url("invalid", "/test")


def test_invalid_platform():
    client = RiotAPIClient(api_key="test-key")
    with pytest.raises(ValueError, match="Unknown platform"):
        client._platform_url("invalid", "/test")
