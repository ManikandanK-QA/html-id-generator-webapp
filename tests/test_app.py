import io

import pytest

import app as flask_app


@pytest.fixture()
def client():
    flask_app.app.config.update(TESTING=True)
    with flask_app.app.test_client() as test_client:
        yield test_client


def test_index_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"HTML ID Generator" in response.data


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_analyze_pasted_html(client):
    response = client.post(
        "/analyze",
        data={"html_content": "<div><button>Save</button></div>"},
    )
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["count"] == 1
    assert payload["suggestions"][0]["suggested_id"] == "button-save"
    assert payload["original_html"] == "<div><button>Save</button></div>"


def test_analyze_uploaded_file(client):
    data = {
        "file": (io.BytesIO(b"<div><input name='q'></div>"), "page.html"),
    }
    response = client.post("/analyze", data=data, content_type="multipart/form-data")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["count"] == 1
    assert payload["suggestions"][0]["element_type"] == "input"


def test_analyze_rejects_empty_input(client):
    response = client.post("/analyze", data={"html_content": "   "})
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_apply_round_trip(client):
    html = "<div><button>Save</button></div>"
    analyzed = client.post("/analyze", data={"html_content": html}).get_json()
    suggestion = analyzed["suggestions"][0]

    response = client.post(
        "/apply",
        json={
            "html_content": html,
            "id_mapping": {suggestion["element_key"]: suggestion["suggested_id"]},
        },
    )
    payload = response.get_json()

    assert response.status_code == 200
    assert 'id="button-save"' in payload["updated_html"]
    assert payload["applied"] == 1


def test_apply_rejects_invalid_mapping(client):
    response = client.post(
        "/apply",
        json={"html_content": "<div></div>", "id_mapping": ["not", "a", "dict"]},
    )
    assert response.status_code == 400


def test_apply_rejects_empty_html(client):
    response = client.post("/apply", json={"html_content": "", "id_mapping": {}})
    assert response.status_code == 400
