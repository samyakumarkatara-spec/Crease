from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_player_endpoint_and_cache_header():
    r = client.get("/api/players/V Kohli")
    assert r.status_code == 200
    assert r.json()["batting"]["runs"] > 9000
    assert "max-age" in r.headers["cache-control"]


def test_unknown_player_404():
    assert client.get("/api/players/Not A Player").status_code == 404


def test_leaderboard_validation():
    assert client.get("/api/leaderboard/runs?phase=death&limit=5").status_code == 200
    assert client.get("/api/leaderboard/runs?phase=lunch").status_code == 422
    assert client.get("/api/leaderboard/catches").status_code == 404


def test_season():
    s = client.get("/api/seasons/2016").json()
    assert s["final"]["winner"] == "Sunrisers Hyderabad"


def test_ask_disabled_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.post("/api/ask", json={"question": "who has the most runs"}).status_code == 503
