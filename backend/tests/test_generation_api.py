from __future__ import annotations


def test_generate_persists_and_caches(client, auth, fake_llm):
    payload = {"text": "add two numbers", "language": "python"}

    first = client.post("/generate", json=payload, headers=auth)
    assert first.status_code == 200
    body = first.json()
    assert body["generated_code"] == "def add(a, b):\n    return a + b\n"
    assert body["explanation"] == ""
    assert body["language"] == "python"
    assert body["success"] is True

    second = client.post("/generate", json=payload, headers=auth)
    assert second.status_code == 200
    assert second.json() == body

    # The identical prompt is served from history, not from the provider.
    assert fake_llm.generate_calls == 1

    history = client.get("/history", headers=auth)
    assert history.status_code == 200
    entries = history.json()
    assert len(entries) == 1
    assert entries[0]["query"] == payload["text"]


def test_generate_force_bypasses_cache(client, auth, fake_llm):
    payload = {"text": "add two numbers", "language": "python"}

    first = client.post("/generate", json=payload, headers=auth)
    assert first.status_code == 200
    assert fake_llm.generate_calls == 1

    regenerated = client.post(
        "/generate", json={**payload, "force": True}, headers=auth
    )
    assert regenerated.status_code == 200
    assert fake_llm.generate_calls == 2
    assert regenerated.json()["generated_code"] == first.json()["generated_code"]


def test_prompts_endpoint(client):
    response = client.get("/prompts")
    assert response.status_code == 200
    assert len(response.json()) >= 3
