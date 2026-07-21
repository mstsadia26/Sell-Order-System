from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_root_redirects():
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 303, 307)


def test_checkout_page():
    r = client.get("/checkout")
    assert r.status_code == 200
    assert "Shipping" in r.text


def test_login_page():
    r = client.get("/auth/login")
    assert r.status_code == 200
    assert "Login" in r.text


def test_register_page():
    r = client.get("/auth/register")
    assert r.status_code == 200
    assert "Register" in r.text


def test_404_page():
    r = client.get("/nonexistent-route-xyz")
    assert r.status_code == 404
    assert "404" in r.text
