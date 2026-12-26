from app import app


def test_landing_page_is_served():
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b"Neon Bot" in response.data


def test_chat_rejects_blank_message():
    response = app.test_client().post("/api/chat", json={"message": "  "})
    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid message"


def test_unknown_static_asset_is_not_served():
    response = app.test_client().get("/secret.txt")
    assert response.status_code == 404
