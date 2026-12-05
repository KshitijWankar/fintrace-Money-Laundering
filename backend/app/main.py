"""FinTrace academic workspace API. All financial and model outputs are demo data."""
import hmac
import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app import store
from backend.app.graph_service import FinTraceGraphService
from backend.app.ml_engine import FinTraceMLEngine
from backend.app.models import Login, CaseUpdate, ReportDraft, ReportAction, WhatIf, Simulation


@asynccontextmanager
async def lifespan(app):
    store.initialize()
    yield


app = FastAPI(title="FinTrace Demo Workspace", version="3.0.0", lifespan=lifespan,
              description="Academic prototype. No trained model, banking gateway, or regulatory submission service is connected.")
origins = os.getenv("FINTRACE_ORIGINS",
                    "http://localhost:8000,http://127.0.0.1:8000,http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in origins if o.strip()],
                   allow_credentials=False, allow_methods=["GET", "POST", "PUT"],
                   allow_headers=["Authorization", "Content-Type"])
graph = FinTraceGraphService()
engine = FinTraceMLEngine()


def identity(authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ")
    with store.connection() as db:
        row = db.execute(
            "SELECT role,name,expires FROM sessions WHERE token=?", (token,)).fetchone()
    if not row or row["expires"] < time.time():
        raise HTTPException(
            401, "Sign in again; workspace session is missing or expired.")
    return dict(row)


def reviewer(actor=Depends(identity)):
    if actor["role"] != "reviewer":
        raise HTTPException(403, "A reviewer must approve this demo action.")
    return actor


def require_case(db, case_id):
    case = store.get_case(db, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    return case


@app.post("/api/v1/session")
def login(req: Login):
    # Configuring either password locks both roles: an unconfigured role is disabled.
    configured = any(os.getenv(f"FINTRACE_{r}_PASSWORD")
                     for r in ("ANALYST", "REVIEWER"))
    expected = os.getenv(f"FINTRACE_{req.role.upper()}_PASSWORD", "")
    if configured and (not expected or not hmac.compare_digest(req.password.encode(), expected.encode())):
        raise HTTPException(401, "Invalid role or password")
    token = secrets.token_urlsafe(32)
    name = "A. Mehta" if req.role == "analyst" else "R. Iyer"
    with store.connection() as db:
        db.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        db.execute("INSERT INTO sessions VALUES (?,?,?,?)",
                   (token, req.role, name, time.time() + 8 * 3600))
    return {"token": token, "name": name, "role": req.role, "password_protected": configured, "mode": "demo"}


@app.get("/api/v1/system/health-topology")
def health():
    with store.connection() as db:
        db.execute("SELECT 1").fetchone()
    return {"mode": "demo", "api": "online", "storage": "SQLite", "models": "illustrative heuristics",
            "banking_gateway": "not connected", "regulatory_gateway": "not connected",
            "password_protected": any(os.getenv(f"FINTRACE_{r}_PASSWORD") for r in ("ANALYST", "REVIEWER"))}


@app.get("/api/v1/alerts")
def alerts():
    with store.connection() as db:
        return [json.loads(r[0]) for r in db.execute("SELECT payload FROM cases ORDER BY id DESC")]


@app.post("/api/v1/simulator/inject-pattern")
def inject(req: Simulation, actor=Depends(identity)):
    from datetime import timedelta
    fixtures = json.loads(
        (store.ROOT / "assets" / "demo-alerts.json").read_text(encoding="utf-8"))
    case = fixtures[{"structuring": 0, "circular": 1, "mule": 4}[req.typology]]
    case.update(id="ALT-DEMO-" + secrets.token_hex(4).upper(), owner=None, status="OPEN", notes=[],
                created_at=store.now(), due_at=(datetime.now(timezone.utc) + timedelta(hours=4)).isoformat())
    case.pop("age_hours", None)
    case.pop("due_minutes", None)
    with store.connection() as db:
        db.execute("INSERT INTO cases VALUES (?,?)",
                   (case["id"], json.dumps(case)))
        store.audit(db, case["id"], actor["name"],
                    "Demo pattern injected", "Synthetic scenario: " + req.typology)
    return case


@app.get("/api/v1/dashboard/metrics")
def metrics():
    cases = alerts()
    active = [c for c in cases if not c["status"].startswith("CLOSED")]
    return {"mode": "demo", "total": len(cases), "open": len(active),
            "critical": sum(c["severity"] == "critical" for c in active),
            "unassigned": sum(not c.get("owner") for c in active),
            "breakdown": {s: sum(c["severity"] == s for c in active) for s in ("critical", "high", "medium")}}


@app.get("/api/v1/cases/{case_id}")
def case_detail(case_id: str):
    with store.connection() as db:
        case = require_case(db, case_id)
        return {**case, "activity": [dict(r) for r in db.execute("SELECT * FROM activity WHERE case_id=? ORDER BY id DESC", (case_id,))]}


@app.post("/api/v1/cases/{case_id}/actions")
def case_action(case_id: str, req: CaseUpdate, actor=Depends(identity)):
    if req.action in ("hold",) and actor["role"] != "reviewer":
        raise HTTPException(403, "Reviewer role required for a simulated hold")
    if req.action in ("dismiss", "hold", "escalate", "note", "request-edd") and len(req.reason.strip()) < 8:
        raise HTTPException(422, "Record a reason of at least 8 characters")
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        case = require_case(db, case_id)
        if case["status"].startswith("CLOSED") and req.action != "note":
            raise HTTPException(
                409, "This case is closed. Only additional notes are allowed.")
        labels = {"assign": "Assigned", "start": "Investigation started", "escalate": "Escalated",
                  "dismiss": "Closed as false positive", "note": "Investigator note", "request-edd": "Demo EDD request recorded", "hold": "Simulated hold recorded"}
        if req.action == "assign":
            case["owner"] = actor["name"]
        if req.action in ("start", "escalate", "dismiss"):
            case["status"] = {"start": "INVESTIGATING",
                              "escalate": "ESCALATED", "dismiss": "CLOSED_FP"}[req.action]
        if req.action == "note":
            case.setdefault("notes", []).append(
                {"text": req.reason.strip(), "actor": actor["name"], "timestamp": store.now()})
        if req.action == "hold":
            case["simulated_hold"] = True
        if req.action == "request-edd":
            case["edd_pending"] = True
        store.save_case(db, case)
        store.audit(db, case_id, actor["name"], labels[req.action], req.reason.strip(
        ) or labels[req.action])
    return {"case": case, "message": labels[req.action], "mode": "demo"}


def blank_report(case):
    return {"case_id": case["id"], "subject": case["customer"], "account": case["account"],
            "narrative": "", "status": "DRAFT", "version": 0, "updated_at": None, "checks": []}


@app.get("/api/v1/reports/{case_id}")
def report(case_id: str):
    with store.connection() as db:
        case = require_case(db, case_id)
        return store.get_report(db, case_id) or blank_report(case)


@app.put("/api/v1/reports/{case_id}")
def save_report(case_id: str, req: ReportDraft, actor=Depends(identity)):
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        case = require_case(db, case_id)
        current = store.get_report(db, case_id) or blank_report(case)
        if req.version != current["version"]:
            raise HTTPException(
                409, "This draft changed in another session. Reload before saving.")
        if current["status"] == "SIMULATED_SUBMISSION":
            raise HTTPException(409, "Submitted demo reports are read-only")
        current.update(narrative=req.narrative, status="DRAFT", checks=[
        ], version=current["version"] + 1, updated_at=store.now())
        current.pop("reviewed_by", None)
        current.pop("simulation_reference", None)
        store.save_report(db, current)
        store.audit(
            db, case_id, actor["name"], "Report draft saved", f"Version {current['version']}")
    return current


def draft_checks(report, case):
    return [{"field": "subject", "ok": report["subject"] == case["customer"], "message": "Subject matches selected case"},
            {"field": "account", "ok": report["account"] ==
                case["account"], "message": "Account matches selected case"},
            {"field": "narrative", "ok": len(report["narrative"].strip(
            )) >= 80, "message": "Narrative contains at least 80 characters"},
            {"field": "narrative", "ok": case["account"] in report["narrative"], "message": "Narrative references the subject account"}]


@app.post("/api/v1/reports/{case_id}/actions")
def report_action(case_id: str, req: ReportAction, actor=Depends(identity)):
    if req.action in ("review", "simulate-submit") and actor["role"] != "reviewer":
        raise HTTPException(403, "Reviewer role required")
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        case = require_case(db, case_id)
        current = store.get_report(db, case_id)
        if not current:
            raise HTTPException(409, "Save the draft first")
        if current["version"] != req.version:
            raise HTTPException(
                409, "Draft changed. Reload before continuing.")
        if current["status"] == "SIMULATED_SUBMISSION":
            raise HTTPException(409, "Demo submission already recorded")
        checks = draft_checks(current, case)
        if not all(c["ok"] for c in checks):
            raise HTTPException(
                422, {"message": "Draft checks failed", "checks": checks})
        if req.action == "validate":
            current.update(status="VALIDATED", checks=checks)
        elif req.action == "review":
            if current["status"] != "VALIDATED":
                raise HTTPException(
                    409, "Validate the saved draft before review")
            current.update(status="REVIEWED", reviewed_by=actor["name"])
        else:
            if current["status"] != "REVIEWED":
                raise HTTPException(
                    409, "A reviewer must approve the current draft first")
            current.update(status="SIMULATED_SUBMISSION",
                           simulation_reference="DEMO-" + secrets.token_hex(6).upper())
        current.update(version=current["version"] + 1, updated_at=store.now())
        store.save_report(db, current)
        store.audit(db, case_id, actor["name"], "Report " + current["status"].lower(
        ).replace("_", " "), "Internal demo workflow only; no external transmission")
    return current


@app.post("/api/v1/reports/{case_id}/generate")
def generate(case_id: str, actor=Depends(identity)):
    with store.connection() as db:
        case = require_case(db, case_id)
    return {"narrative": f"DEMONSTRATION DRAFT — investigator review required\n\nSubject: {case['customer']}\nAccount: {case['account']}\nCase: {case['id']}\n\nThe synthetic case contains {case['txCount']} transactions with an aggregate value of {case['amount']}. The recorded detection category is {case['typology']}.\n\nRecorded indicators:\n" + "\n".join(f"- {flag}" for flag in case["flags"]) + "\n\nThese observations are drawn from the demo case fixture, not a trained model. The investigator should verify the source records, document alternative explanations, and record the basis for any further review. This draft is not a regulatory filing.", "mode": "template"}


@app.get("/api/v1/graph/presets/{preset}")
def graph_preset(preset: Literal["circular", "smurfing", "mule"]):
    return graph.get_preset(preset)


@app.get("/api/v1/graph/subgraph")
def subgraph(focus_account: str, depth: int = Query(2, ge=0, le=5)):
    import networkx as nx
    for preset in graph.presets.values():
        center = next(
            (n for n in preset["nodes"] if n["accountNumber"] == focus_account), None)
        if center:
            network = nx.Graph((e["source"], e["target"])
                               for e in preset["edges"])
            ids = set(nx.single_source_shortest_path_length(
                network, center["id"], cutoff=depth))
            return {**preset, "nodes": [n for n in preset["nodes"] if n["id"] in ids], "edges": [e for e in preset["edges"] if e["source"] in ids and e["target"] in ids]}
    raise HTTPException(404, "Account is not present in a demo graph")


@app.post("/api/v1/graph/algorithms/{algorithm}")
def graph_algorithm(algorithm: Literal["detect-cycles", "community-detection", "centrality"], preset: Literal["circular", "smurfing", "mule"] = "circular", actor=Depends(identity)):
    return {"detect-cycles": graph.detect_cycles, "community-detection": graph.detect_communities, "centrality": graph.compute_centrality}[algorithm](preset)


@app.post("/api/v1/explainability/what-if")
def what_if(req: WhatIf, actor=Depends(identity)):
    return {**engine.calculate_shap_values(**req.model_dump()), "method": "illustrative heuristic", "model_version": "demo-heuristic-v1", "scored_at": store.now()}


@app.get("/api/v1/models/benchmark-metrics")
def benchmarks():
    # Derived only from a fixed example matrix; no empirical evaluation is claimed.
    tp, fp, tn, fn = 4620, 355, 44645, 380
    precision, recall = tp / (tp + fp), tp / (tp + fn)
    return {"mode": "illustrative", "confusion_matrix": {"true_positives": tp, "false_positives": fp, "true_negatives": tn, "false_negatives": fn},
            "sample_size": tp + fp + tn + fn, "precision_pct": round(precision * 100, 2),
            "recall_pct": round(recall * 100, 2), "f1_score": round(2 * precision * recall / (precision + recall), 4),
            "false_positive_rate_pct": round(fp / (fp + tn) * 100, 2), "auc_roc": None,
            "note": "Example matrix arithmetic only. No dataset evaluation, AUC, latency benchmark, or reduction against a baseline is available."}


@app.post("/api/v1/regulatory/fiu-gateway/submit")
def legacy_submission(actor=Depends(identity)):
    raise HTTPException(
        501, "No regulatory gateway is connected. Use the explicitly simulated report workflow.")


@app.post("/api/v1/accounts/{account_id}/administrative-hold")
def legacy_hold(account_id: str, actor=Depends(reviewer)):
    raise HTTPException(
        501, "No banking gateway is connected. Record a simulated case hold instead.")


@app.get("/")
def index():
    return FileResponse(store.ROOT / "index.html")


for directory in ("css", "js", "assets"):
    app.mount(f"/{directory}",
              StaticFiles(directory=store.ROOT / directory), name=directory)


@app.get("/FinTrace_Implementation_Blueprint.pdf")
def blueprint():
    return FileResponse(store.ROOT / "FinTrace_Implementation_Blueprint.pdf")

# python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 to run this project or try port 8765
