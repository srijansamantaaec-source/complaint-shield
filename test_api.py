import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    import server

    test_db = tmp_path / "test_users.db"
    monkeypatch.setattr(server, "DB_PATH", str(test_db))
    server.app.config["TESTING"] = True
    server.init_db()
    with server.app.test_client() as c:
        yield c


def test_register_rejects_non_string_name(client):
    res = client.post("/api/auth/register", json={"name": 123, "email": "a@b.com", "password": "password123"})
    assert res.status_code in (400, 422)


def test_predict_requires_login(client):
    res = client.post("/api/predict", json={"text": "Payment failed twice"})
    assert res.status_code == 401


def test_auth_and_prediction_flow(client):
    reg = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": "test@example.com", "password": "password123"},
    )
    assert reg.status_code in (200, 201)

    login = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "password123"},
    )
    assert login.status_code == 200

    pred = client.post(
        "/api/predict",
        json={
            "text": "My account was hacked and double charged",
            "complaint_type": "Account & Security",
            "severity": "Critical",
            "urgency": "Immediate",
            "customer_tier": "Enterprise",
            "file_ticket": True,
        },
    )
    assert pred.status_code == 200
    payload = pred.get_json()
    assert payload["priority"] in ("High", "Medium", "Low")