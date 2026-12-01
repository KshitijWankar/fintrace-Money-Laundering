"""Behavioral checks for persistence, permissions, and truthful workflow outcomes."""
import math
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FINTRACE_DB", str(tmp_path / "workspace.sqlite3"))
    monkeypatch.delenv("FINTRACE_ANALYST_PASSWORD", raising=False)
    monkeypatch.delenv("FINTRACE_REVIEWER_PASSWORD", raising=False)
    with TestClient(app) as c:
        yield c


def auth(client, role="analyst", password=""):
    response = client.post("/api/v1/session", json={"role": role, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": "Bearer " + response.json()["token"]}


def test_metrics_derived_from_cases_and_matrix(client):
    cases = client.get("/api/v1/alerts").json()
    metrics = client.get("/api/v1/dashboard/metrics").json()
    assert metrics["total"] == len(cases)
    assert metrics["open"] == sum(metrics["breakdown"].values())
    sample = client.get("/api/v1/models/benchmark-metrics").json()
    assert sample["auc_roc"] is None
    assert sample["precision_pct"] == round(4620 / 4975 * 100, 2)
    assert sample["false_positive_rate_pct"] == round(355 / 45000 * 100, 2)


def test_case_actions_require_session_and_persist(client):
    path = "/api/v1/cases/ALT-2026-9042/actions"
    assert client.post(path, json={"action": "assign"}).status_code == 401
    headers = auth(client)
    assert client.post(path, headers=headers, json={"action": "note", "reason": "too"}).status_code == 422
    note = "Review source invoices and counterparty records."
    assert client.post(path, headers=headers, json={"action": "note", "reason": note}).status_code == 200
    assert client.post(path, headers=headers, json={"action": "assign"}).status_code == 200
    assert client.post(path, headers=headers, json={"action": "hold", "reason": note}).status_code == 403
    assert client.post("/api/v1/cases/missing/actions", headers=headers, json={"action": "escalate", "reason": note}).status_code == 404
    with TestClient(app) as restarted:
        case = restarted.get("/api/v1/cases/ALT-2026-9042").json()
        assert case["notes"][-1]["text"] == note
        assert case["owner"] == "A. Mehta"
        assert len(case["activity"]) == 3


def test_report_uses_selected_case_and_requires_versioned_review(client):
    analyst, reviewer = auth(client), auth(client, "reviewer")
    case_id = "ALT-2026-9041"
    path = f"/api/v1/reports/{case_id}"
    generated = client.post(path + "/generate", headers=analyst).json()["narrative"]
    assert "ACC-77312" in generated and "Apex Logistics" not in generated
    saved = client.put(path, headers=analyst, json={"version": 0, "narrative": generated})
    assert saved.status_code == 200
    assert client.put(path, headers=analyst, json={"version": 0, "narrative": generated}).status_code == 409
    assert client.post(path + "/actions", headers=reviewer, json={"action": "simulate-submit", "version": 1}).status_code == 409
    assert client.post(path + "/actions", headers=analyst, json={"action": "review", "version": 1}).status_code == 403
    assert client.post(path + "/actions", headers=analyst, json={"action": "validate", "version": 1}).json()["status"] == "VALIDATED"
    assert client.post(path + "/actions", headers=reviewer, json={"action": "review", "version": 2}).json()["status"] == "REVIEWED"
    # Editing an approved draft invalidates approval and checks.
    updated = client.put(path, headers=analyst, json={"version": 3, "narrative": generated + "\nAdditional evidence checked."}).json()
    assert updated["status"] == "DRAFT" and not updated["checks"] and "reviewed_by" not in updated
    client.post(path + "/actions", headers=analyst, json={"action": "validate", "version": 4})
    client.post(path + "/actions", headers=reviewer, json={"action": "review", "version": 5})
    submitted = client.post(path + "/actions", headers=reviewer, json={"action": "simulate-submit", "version": 6}).json()
    assert submitted["status"] == "SIMULATED_SUBMISSION"
    assert submitted["simulation_reference"].startswith("DEMO-")
    assert client.put(path, headers=analyst, json={"version": 7, "narrative": generated}).status_code == 409
    assert client.post(path + "/actions", headers=reviewer, json={"action": "simulate-submit", "version": 7}).status_code == 409


def test_invalid_draft_and_disconnected_gateways_never_claim_success(client):
    headers = auth(client)
    path = "/api/v1/reports/ALT-2026-9039"
    client.put(path, headers=headers, json={"version": 0, "narrative": "Incomplete"})
    result = client.post(path + "/actions", headers=headers, json={"action": "validate", "version": 1})
    assert result.status_code == 422
    assert not all(c["ok"] for c in result.json()["detail"]["checks"])
    assert client.get(path).json()["status"] == "DRAFT"
    assert client.post("/api/v1/regulatory/fiu-gateway/submit", headers=headers).status_code == 501
    assert client.post("/api/v1/accounts/ACC-77312/administrative-hold", headers=auth(client, "reviewer")).status_code == 501


def test_server_passwords_and_roles(client, monkeypatch):
    monkeypatch.setenv("FINTRACE_ANALYST_PASSWORD", "test-analyst-pass")
    assert client.post("/api/v1/session", json={"role": "analyst"}).status_code == 401
    assert client.post("/api/v1/session", json={"role": "reviewer"}).status_code == 401
    auth(client, "analyst", "test-analyst-pass")
    assert client.post("/api/v1/session", json={"role": "admin"}).status_code == 422


def test_graph_algorithms_and_account_depth(client):
    headers = auth(client)
    cycle = client.post("/api/v1/graph/algorithms/detect-cycles?preset=circular", headers=headers).json()
    assert cycle["cycles_found"] == 1
    communities = client.post("/api/v1/graph/algorithms/community-detection?preset=smurfing", headers=headers).json()
    assert set(communities["partition"]) == {n["id"] for n in client.get("/api/v1/graph/presets/smurfing").json()["nodes"]}
    narrow = client.get("/api/v1/graph/subgraph?focus_account=ACC-84920&depth=0").json()
    assert len(narrow["nodes"]) == 1 and not narrow["edges"]
    assert client.get("/api/v1/graph/subgraph?focus_account=missing").status_code == 404


def test_simulation_creates_audited_case_and_bounded_what_if(client):
    headers = auth(client)
    case = client.post("/api/v1/simulator/inject-pattern", headers=headers, json={"typology": "mule"}).json()
    assert case["id"].startswith("ALT-DEMO-")
    assert client.get(f"/api/v1/cases/{case['id']}").json()["activity"][0]["action"] == "Demo pattern injected"
    result = client.post("/api/v1/explainability/what-if", headers=headers, json={"amount": 9850, "velocity": 14, "counterparties": 12, "dormancy_days": 180}).json()
    assert result["method"] == "illustrative heuristic"
    assert math.isclose(result["raw_total"], result["base_value"] + sum(f["phi"] for f in result["features"]))
    assert client.post("/api/v1/explainability/what-if", headers=headers, json={"amount": -1, "velocity": 14, "counterparties": 12, "dormancy_days": 180}).status_code == 422


def test_cors_does_not_allow_arbitrary_origins(client):
    response = client.options("/api/v1/session", headers={"Origin": "https://untrusted.invalid", "Access-Control-Request-Method": "POST"})
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
