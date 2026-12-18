from datetime import date, timedelta


def run(client, vid, **kw):
    return client.post("/api/diagnostics/analyze", json={"vehicle_id": vid, **kw})


def test_recurring_problems_and_health_score(client, vehicle):
    baseline = client.get(f"/api/vehicles/{vehicle['id']}/health").json()["health_score"]
    run(client, vehicle["id"], codes=["P0301"], symptoms="rough idle")
    run(client, vehicle["id"], codes=["P0301"], symptoms="shaking engine misfire")
    h = client.get(f"/api/vehicles/{vehicle['id']}/health").json()
    assert h["sessions_total"] == 2
    assert any(r["key"] == "P0301" and r["occurrences"] == 2 for r in h["recurring"])
    assert h["health_score"] < baseline
    assert any("P0301" in r for r in h["recommendations"])
    assert "Indicative" in h["score_basis"]


def test_maintenance_status(client, vehicle):
    old = (date.today() - timedelta(days=500)).isoformat()
    client.post(f"/api/vehicles/{vehicle['id']}/services", json={"task": "Engine oil & filter", "service_date": old, "odometer_km": 70000})
    items = {m["task"]: m for m in client.get(f"/api/vehicles/{vehicle['id']}/health").json()["maintenance"]}
    assert items["Engine oil & filter"]["status"] == "overdue"
    assert items["Brake fluid check"]["status"] == "no_record"


def test_ev_has_no_oil_change(client):
    ev = client.post("/api/vehicles", json={"manufacturer": "Tesla", "model": "3", "year": 2021, "fuel_type": "electric",
                                            "transmission": "automatic", "odometer_km": 1000}).json()
    tasks = [m["task"] for m in client.get(f"/api/vehicles/{ev['id']}/health").json()["maintenance"]]
    assert "Engine oil & filter" not in tasks and any("EV" in t for t in tasks)


def test_dashboard(client, vehicle):
    run(client, vehicle["id"], codes=["P0217"])
    run(client, vehicle["id"], symptoms="a/c not cooling")
    d = client.get("/api/dashboard").json()
    assert d["vehicles"] == 1 and d["sessions"] == 2
    assert d["severity_distribution"]["critical"] == 1
    assert d["high_or_critical"] == 1
    assert len(d["trend"]) == 30 and d["trend"][-1]["sessions"] == 2
    assert len(d["recent"]) == 2 and d["ai"]["mode"] == "mock"


def test_health_endpoint(client):
    d = client.get("/api/health").json()
    assert d["status"] == "ok" and d["ai"]["mode"] == "mock"
