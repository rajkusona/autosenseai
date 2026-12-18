from app.services.llm import LlmUnavailable


def test_chat_mock_creates_conversation(client):
    r = client.post("/api/chat", json={"message": "Why is my car shaking at idle?"})
    assert r.status_code == 200
    d = r.json()
    assert d["ai"]["mode"] == "mock" and "MOCK" in d["reply"]["content"]
    conv = client.get(f"/api/conversations/{d['conversation_id']}").json()
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]
    assert any(s["kind"] == "knowledge_base" for s in d["reply"]["sources"])


def test_followup_keeps_context_and_vehicle(client, vehicle, fake_llm):
    f = fake_llm("Answer text")
    cid = client.post("/api/chat", json={"message": "What does P0420 mean?", "vehicle_id": vehicle["id"]}).json()["conversation_id"]
    client.post("/api/chat", json={"message": "Is it safe to keep driving?", "conversation_id": cid})
    second = f.calls[1]
    roles = [m["role"] for m in second]
    assert roles == ["system", "user", "assistant", "user"]
    assert "2018 Toyota Corolla" in second[0]["content"]
    assert "Catalyst System Efficiency" in second[0]["content"]       # follow-up retrieval reuses prior question's code


def test_unknown_code_flagged_in_prompt(client, fake_llm):
    f = fake_llm("ok")
    client.post("/api/chat", json={"message": "What does P3999 mean?"})
    assert "P3999: NOT IN LOCAL DATASET" in f.calls[0][0]["content"]


def test_chat_fallback_when_ollama_down(client, fake_llm):
    fake_llm(error=LlmUnavailable("down"))
    d = client.post("/api/chat", json={"message": "brakes are grinding when I stop"}).json()
    assert d["ai"]["status"] == "unavailable"
    assert "unavailable" in d["reply"]["content"] and "brake" in d["reply"]["content"].lower()
    assert d["reply"]["ai_mode"] == "fallback"


def test_chat_stream_sse(client):
    with client.stream("POST", "/api/chat/stream", json={"message": "oil light is on"}) as r:
        body = "".join(r.iter_text())
    assert "event: meta" in body and "event: token" in body and "event: done" in body
    cid = int(body.split('"conversation_id": ')[1].split(",")[0].split("}")[0])
    assert len(client.get(f"/api/conversations/{cid}").json()["messages"]) == 2


def test_chat_validation_and_404(client):
    assert client.post("/api/chat", json={"message": "   "}).status_code == 422
    assert client.post("/api/chat", json={"message": "hi", "conversation_id": 999}).status_code == 404
    assert client.post("/api/chat", json={"message": "hi", "vehicle_id": 999}).status_code == 404


def test_delete_conversation(client):
    cid = client.post("/api/chat", json={"message": "hello there"}).json()["conversation_id"]
    assert client.delete(f"/api/conversations/{cid}").status_code == 204
    assert client.get(f"/api/conversations/{cid}").status_code == 404
