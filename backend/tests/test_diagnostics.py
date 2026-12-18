import json

from app.services.llm import LlmUnavailable


def analyze(client, vid, **kw):
    return client.post("/api/diagnostics/analyze", json={"vehicle_id": vid, **kw})


def test_mock_mode_is_clearly_identified(client, vehicle):
    r = analyze(client, vehicle["id"], symptoms="rough idle and shaking", codes=["p0301"])
    assert r.status_code == 201
    res = r.json()["result"]
    assert res["ai"]["mode"] == "mock" and res["ai"]["status"] == "mock"
    assert "MOCK" in res["ai"]["message"]
    assert res["verified_findings"][0] == {**res["verified_findings"][0], "code": "P0301", "status": "verified",
                                           "title": "Cylinder 1 Misfire Detected"}
    assert res["severity"] == "high"
    assert "NOT a confirmed" in res["disclaimer"]
    assert res["uncertainty"]


def test_requires_symptoms_or_code(client, vehicle):
    assert analyze(client, vehicle["id"]).status_code == 422
    assert analyze(client, vehicle["id"], codes=["BAD"]).status_code == 422
    assert analyze(client, 999, symptoms="noise").status_code == 404


def test_unknown_code_not_invented(client, vehicle, fake_llm):
    fake_llm(json.dumps({"summary": "x", "hypotheses": [], "follow_up_questions": []}))
    res = analyze(client, vehicle["id"], codes=["P3999"]).json()["result"]
    f = res["verified_findings"][0]
    assert f["status"] == "not_in_dataset" and f["title"] is None and f["causes"] == []
    assert res["severity"] == "moderate"
    assert "not in the local dataset" in res["uncertainty"]


def test_red_flag_escalates_to_critical(client, vehicle):
    res = analyze(client, vehicle["id"], symptoms="the brake pedal goes to the floor").json()["result"]
    assert res["severity"] == "critical"
    assert any("professional" in w.lower() for w in res["safety_warnings"])


def test_ollama_unavailable_degrades_gracefully(client, vehicle, fake_llm):
    fake_llm(error=LlmUnavailable("connection refused"))
    r = analyze(client, vehicle["id"], symptoms="grinding when braking", codes=["P0420"])
    assert r.status_code == 201
    res = r.json()["result"]
    assert res["ai"]["status"] == "unavailable"
    assert res["ai_hypotheses"] == []
    assert res["verified_findings"][0]["status"] == "verified"
    assert res["knowledge_matches"][0]["id"] == "kb-brake-grinding"


def test_invalid_llm_output_is_handled(client, vehicle, fake_llm):
    fake_llm("this is not json at all")
    assert analyze(client, vehicle["id"], symptoms="rough idle").json()["result"]["ai"]["status"] == "invalid_output"


def test_llm_output_is_sanitized(client, vehicle, fake_llm):
    fake_llm(json.dumps({"summary": "Looks like P0999 means turbo failure.", "hypotheses": [
        {"cause": "Bad coil", "reasoning": "Common on this symptom.", "confidence": "high"},
        {"cause": "Code P0999 indicates a bad turbo", "reasoning": "invented", "confidence": "low"}],
        "follow_up_questions": ["Does it happen cold?"]}))
    res = analyze(client, vehicle["id"], symptoms="misfire", codes=["P0301"]).json()["result"]
    assert [h["cause"] for h in res["ai_hypotheses"]] == ["Bad coil"]       # invented-code hypothesis dropped
    assert res["ai_hypotheses"][0]["confidence"] == "medium"                # never 'high'
    assert res["ai_summary"] is None                                        # summary citing an unsupplied code dropped
    assert res["ai"]["status"] == "ok"


def test_prompt_only_contains_verified_context(client, vehicle, fake_llm):
    f = fake_llm(json.dumps({"summary": "s", "hypotheses": [], "follow_up_questions": []}))
    analyze(client, vehicle["id"], symptoms="overheating", codes=["P3999", "P0217"])
    prompt = f.calls[0][1]["content"]
    assert "NOT IN LOCAL DATASET" in prompt and "Engine Coolant Over Temperature Condition" in prompt


def test_history_detail_and_pdf(client, vehicle):
    sid = analyze(client, vehicle["id"], symptoms="check engine light on", codes=["P0420"]).json()["id"]
    hist = client.get("/api/diagnostics", params={"vehicle_id": vehicle["id"]}).json()
    assert [h["id"] for h in hist] == [sid]
    assert client.get("/api/diagnostics", params={"severity": "critical"}).json() == []
    assert client.get(f"/api/diagnostics/{sid}").json()["result"]["verified_findings"][0]["code"] == "P0420"
    pdf = client.get(f"/api/diagnostics/{sid}/report")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF") and len(pdf.content) > 2000
    assert client.get("/api/diagnostics/9999/report").status_code == 404
    assert client.delete(f"/api/diagnostics/{sid}").status_code == 204


def test_pdf_handles_markup_in_user_text(client, vehicle):
    sid = analyze(client, vehicle["id"], symptoms="<b>weird</b> & <unclosed noise", observations="x < y").json()["id"]
    assert client.get(f"/api/diagnostics/{sid}/report").status_code == 200
