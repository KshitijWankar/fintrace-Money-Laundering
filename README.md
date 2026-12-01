# FinTrace · Analyst workspace

An academic financial transaction monitoring prototype from the Department of Information Technology, NMIET, Pune. The workspace supports alert triage, investigation notes, network exploration, and internal report review.

**All customers, transactions, risk scores, and submission outcomes are demonstrations. No trained ML model, core banking service, identity provider, or regulatory gateway is connected.**

## Run the workspace

Python 3.11+ is required for the backend. From this folder:

```powershell
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. API documentation is at http://127.0.0.1:8000/docs.

The backend creates `runtime/fintrace.sqlite3` on first startup. Cases, notes, assignments, report versions, simulated holds, and activity history survive restarts. Initial data comes from `assets/demo-alerts.json`; restarting does not reset existing records. Set `FINTRACE_DB` to use a different database path.

For a standalone browser demonstration:

```powershell
python -m http.server 3000 --bind 127.0.0.1
```

Open http://127.0.0.1:3000. Standalone mode uses localStorage on that browser and origin. It has no server-side security boundary, shared records, or graph algorithm service. Opening `index.html` directly with `file://` is not supported because the frontend uses JavaScript modules and fetches fixtures.

## Workflow

1. Use **Alert queue** to search, filter by period/severity/status, sort, or open saved views. Queue filters are remembered locally. KPI counts describe the whole workspace; the table describes the selected filters.
2. Select a case to inspect its summary. **Open investigation** provides Summary, Transactions, Network, Evidence, and Activity sections.
3. Assign a case, start an investigation, record a note, or record an escalation/EDD request. Sensitive actions require a recorded reason. Closed cases permit additional notes only.
4. Open **Reports** from the selected investigation. Generate a case-specific template, edit it, and explicitly **Save draft**.
5. Run internal content checks. Switch to a reviewer identity to approve the current validated version. Editing a saved draft clears its prior checks and approval.
6. **Record demo submission** makes that report read-only and stores a `DEMO-` reference. It never sends a filing. JSON export and browser print / save PDF use the saved report.

Report saves reject stale versions with HTTP 409 instead of overwriting another session's changes. Failed API requests never turn into a simulated success or switch the current server session into local mode.

The report editor warns before navigation discards unsaved narrative edits. Notes require an explicit save. The `/` keyboard shortcut focuses workspace search. Native dialogs support Escape and keyboard focus. Navigation collapses on mobile, and light/dark themes are available.

## Access configuration

The default identity is an openly accessible **demo analyst**. The profile control can select a demo reviewer. Before sharing the backend, configure strong passwords for each enabled role:

```powershell
$env:FINTRACE_ANALYST_PASSWORD = '<choose a strong analyst password>'
$env:FINTRACE_REVIEWER_PASSWORD = '<choose a different strong reviewer password>'
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

If either password is configured, any role without a configured password is disabled. Successful login issues an opaque bearer session lasting eight hours. Case/report mutations require a session; reviewer approval, simulated submissions, and simulated holds require the reviewer role. Synthetic demo reads remain public. Restart with a fresh database to revoke all stored sessions, or delete expired sessions through your database administration process. This is a local prototype access model, not production SSO or individual employee identity management.

`FINTRACE_ORIGINS` accepts comma-separated allowed web origins. The default allows local ports 8000 and 3000 only. Keep the server on loopback for local use. Real deployment would need HTTPS, individual identities, credential management, rate limiting, retention, backups, and deployment review.

## Capability register

| Capability | Current state |
| --- | --- |
| Responsive analyst UI, saved queue filters, case selection | Implemented |
| Case ownership, notes, state transitions, activity history | Implemented; SQLite on server, localStorage standalone |
| Report drafts, version checks, internal completeness checks, reviewer approval | Implemented |
| Session permissions | Implemented on backend; standalone roles are demonstrative |
| Graph exploration, search, transfer details, time/amount filters, accessible transfer table | Implemented on synthetic presets |
| Cycle detection, weighted Louvain communities, betweenness centrality | NetworkX computations on complete demo presets; backend required |
| Account-specific graph API | Filters preset nodes by actual account and hop depth; returns 404 when absent |
| What-if contributions | Handwritten illustration; not SHAP and not an explanation of seeded case scores |
| Pattern injection | Creates an audited, persisted synthetic alert from a scenario fixture |
| Benchmark metrics | Arithmetic from a fixed example confusion matrix; not an empirical evaluation |
| Trained XGBoost/Isolation Forest, real TreeSHAP, reproducible dataset evaluation | Planned |
| Banking holds, customer EDD dispatch, regulatory gateway | Not connected; internal simulations only |

The example matrix is TP=4,620, FP=355, TN=44,645, FN=380. Precision, recall, F1, and FPR are derived from those counts. AUC, model latency, and reduction against a baseline are not established. The original presentation and `FinTrace_Implementation_Blueprint.pdf` are retained as proposal artifacts; their planned architecture and performance claims are not evidence of current implementation. The in-app capability register and this README describe the implemented scope.

## Development and checks

The frontend uses native HTML/CSS and JavaScript modules; no build step, CDN, or React dependency is required. The Research Edition design uses warm ivory surfaces, forest-green navigation, editorial serif headings, a custom SVG trace mark, and a labeled network study. Fonts use local system stacks, so the UI also works offline. Backend storage uses Python's built-in SQLite module.

```powershell
python -m pip install -r backend/requirements-dev.txt
python -m pytest -q tests/test_workspace.py
python tests/browser_qa.py
```

Browser checks use an installed Chrome browser and the DevTools protocol. Set `FINTRACE_CHROME` to a different Chrome/Chromium executable if needed. They launch isolated localhost servers and temporary browser profiles, exercise both server and standalone modes, and save screenshots under `runtime/browser-qa/`. That directory is ignored by Git. The API tests use isolated temporary databases.

Source layout:

```text
index.html                 Accessible application shell
css/styles.css             Responsive light/dark design system
css/identity.css           Research Edition visual identity and responsive layouts
js/app.js                  Navigation, queue, and investigation workspace
js/overview.js             Editorial overview and prioritized case ledger
js/visuals.js              Custom network illustration and risk dials
js/data.js                 API client and explicit standalone persistence
js/reports.js              Draft, validation, and reviewer workflow
js/network.js              SVG graph and transfer inspection
js/lab.js                  Isolated scoring, benchmarks, and pattern demos
js/ui.js                   Escaping, icons, notifications, shared formatting
backend/app/main.py        API routes and permission enforcement
backend/app/models.py      Validated request contracts
backend/app/store.py       SQLite persistence and transactional activity records
backend/app/graph_service.py NetworkX graph algorithms
backend/app/ml_engine.py   Explicitly illustrative scoring heuristic
```

Legacy `js/graph.js`, `js/blueprint-data.js`, and `generate_pdf.py` belong to the original presentation prototype and are not loaded by the workspace. The legacy PDF generator is not a current verification or compliance report.
