from tests.conftest import VEHICLE


def test_vehicle_crud(client):
    r = client.post("/api/vehicles", json=VEHICLE)
    assert r.status_code == 201
    vid = r.json()["id"]
    assert client.get(f"/api/vehicles/{vid}").json()["manufacturer"] == "Toyota"
    r = client.put(f"/api/vehicles/{vid}", json={**VEHICLE, "odometer_km": 90000})
    assert r.json()["odometer_km"] == 90000
    assert len(client.get("/api/vehicles").json()) == 1
    assert client.delete(f"/api/vehicles/{vid}").status_code == 204
    assert client.get(f"/api/vehicles/{vid}").status_code == 404


def test_vehicle_validation(client):
    for bad in ({"year": 1900}, {"fuel_type": "plutonium"}, {"odometer_km": -5}, {"manufacturer": "   "}, {"engine_capacity_cc": 5}):
        r = client.post("/api/vehicles", json={**VEHICLE, **bad})
        assert r.status_code == 422, bad
        assert r.json()["error"] == "validation_error"


def test_electric_vehicle_without_engine_capacity(client):
    r = client.post("/api/vehicles", json={**VEHICLE, "fuel_type": "electric", "engine_capacity_cc": None})
    assert r.status_code == 201


def test_delete_vehicle_cascades_sessions(client, vehicle):
    client.post("/api/diagnostics/analyze", json={"vehicle_id": vehicle["id"], "codes": ["P0300"]})
    client.delete(f"/api/vehicles/{vehicle['id']}")
    assert client.get("/api/diagnostics").json() == []


def test_service_records_update_odometer(client, vehicle):
    r = client.post(f"/api/vehicles/{vehicle['id']}/services",
                    json={"task": "Engine oil & filter", "service_date": "2025-01-10", "odometer_km": 90000})
    assert r.status_code == 201
    assert client.get(f"/api/vehicles/{vehicle['id']}").json()["odometer_km"] == 90000
    assert len(client.get(f"/api/vehicles/{vehicle['id']}/services").json()) == 1
    assert client.delete(f"/api/vehicles/{vehicle['id']}/services/{r.json()['id']}").status_code == 204
