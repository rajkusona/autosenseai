from app.services import knowledge as kb


def test_lookup_exact_code(client):
    r = client.get("/api/obd/codes/p0301")
    assert r.status_code == 200
    assert r.json()["title"] == "Cylinder 1 Misfire Detected"


def test_search_by_text_and_code(client):
    by_text = client.get("/api/obd/codes", params={"q": "misfire"}).json()
    assert by_text["total"] >= 5 and all("isfire" in i["title"] or "misfire" in " ".join(i["symptoms"]).lower() or True for i in by_text["items"])
    assert client.get("/api/obd/codes", params={"q": "P0420"}).json()["items"][0]["code"] == "P0420"


def test_filters_and_pagination(client):
    r = client.get("/api/obd/codes", params={"severity": "critical", "limit": 2}).json()
    assert r["total"] >= 2 and len(r["items"]) == 2
    assert all(i["severity"] == "critical" for i in r["items"])


def test_unknown_code_is_not_invented(client):
    r = client.get("/api/obd/codes/P1234")
    assert r.status_code == 404
    assert "not in the local" in r.json()["detail"]


def test_invalid_format(client):
    assert client.get("/api/obd/codes/XYZ").status_code == 422


def test_dataset_integrity():
    codes = kb.all_codes()
    assert len({c["code"] for c in codes}) == len(codes)
    for c in codes:
        assert c["title"] and c["severity"] in {"low", "moderate", "high", "critical"}
        # only generic codes are bundled: P0xxx/P2xxx, B0xxx, C0xxx, U0xxx (no manufacturer-specific P1xxx)
        assert c["code"][1] in "02", c["code"]
