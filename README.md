# FinTrace · Analyst workspace

An academic financial transaction monitoring prototype from the Department of Information Technology, NMIET, Pune. The workspace supports alert triage, investigation notes, network exploration, and internal report review.

**All customers, transactions, risk scores, and submission outcomes are demonstrations. No trained ML model, core banking service, identity provider, or regulatory gateway is connected.**

## Run in Visual Studio Code

Install Python 3.11 or newer. Docker and Node.js are not required for this local setup.

1. In VS Code, choose **File → Open Folder** and open this project folder.
2. Choose **Terminal → New Terminal**. Run these commands in the PowerShell terminal:

```powershell
cd "D:\fintech ai anti money laundering"
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765
```

3. Wait for **Application startup complete**, then open **http://127.0.0.1:8765** in your browser. API documentation is at http://127.0.0.1:8765/docs.
4. Keep the terminal open while using FinTrace. Press **Ctrl+C** to stop the server. To start it again, rerun the last command; dependency installation is needed only on initial setup or when requirements change.

Use the actual project path if you saved the folder elsewhere. Serve the frontend from the same address as the backend; VS Code Live Server is unnecessary.

### Startup troubleshooting

| Message or symptom | What to do |
| --- | --- |
| Browser says it cannot reach the page | Check that the terminal shows the server running and has no startup error. Use the exact host and port shown there, including `http://`. |
| `WinError 10013` while binding to port 8000 | Windows denied access to that port. The commands above use 8765. If another port is also denied, choose another available port and update the browser address to match. |
| `WinError 10048` / address already in use | Another process is using the port. Use a different available port, such as `--port 8766`, and open `http://127.0.0.1:8766`. |
| `No module named uvicorn`, `fastapi`, or another backend dependency | Run `python -m pip install -r backend/requirements.txt` using the same Python interpreter as the server command. |
| `python` is not recognized | Install Python with its PATH option enabled, then open a new terminal. If the Windows Python launcher is installed, use `py` in place of `python` in both commands. |
| `No module named backend` | Run the command from the project root, where `backend/` and `index.html` are located. |

If startup still fails, copy the complete terminal error. Docker is not needed to resolve these local Python startup errors.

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

## Screenshots and page walkthrough

Screenshots below show the running Research Edition with synthetic demo data. They cover every application page and every investigation tab. All links assume the server is running on port 8765. The captures use a separate database, so regenerating them does not change your workspace records.

### 1. Overview

[Open Overview](http://127.0.0.1:8765/#/overview). Start here to see workspace totals, risk indicators, and priority cases. The case ledger provides entry points into investigations; displayed scores come from demo fixtures.

![Overview with workspace totals and priority cases](docs/screenshots/01-overview.png)

### 2. Alert queue

[Open Alert queue](http://127.0.0.1:8765/#/alerts). Search customers, filter alerts, sort the table, and select a case to read its summary, evidence, or activity. Use **Open investigation** for the full case workspace. KPI totals describe the whole workspace, while table rows reflect the current filters.

![Alert queue with filters, sortable records, and selected case](docs/screenshots/02-alert-queue.png)

### 3. Investigations

[Open Investigations](http://127.0.0.1:8765/#/investigations). This page opens the selected case's dossier; on startup the workspace selects an available case automatically. Choose another case through the alert queue. A fallback selection list is shown if no case is selected.

![Investigations page showing the initially selected case](docs/screenshots/03-investigations.png)

The case dossier provides assignment, investigation, escalation, closure, and report preparation controls. Actions are recorded in activity history; simulated holds require a reviewer. The five tabs explain different parts of the same case:

**Summary:** customer context, risk indicators, ownership, and investigator notes. Save notes explicitly; **Prepare report** opens the report for this case.

![Investigation summary and case actions](docs/screenshots/04-investigation-summary.png)

**Transactions:** transaction count and aggregate value from the fixture. Individual transfers are not available for this case and are not reconstructed.

![Investigation transaction aggregates](docs/screenshots/05-investigation-transactions.png)

**Network:** explains the case-specific graph limitation and links to the independent synthetic presets in Network explorer.

![Investigation network tab and explorer link](docs/screenshots/06-investigation-network.png)

**Evidence:** displays the synthetic source indicators supporting review of the selected case.

![Investigation evidence indicators](docs/screenshots/07-investigation-evidence.png)

**Activity:** displays the case's recorded actions and notes. A fresh case can have an empty activity history until an action is saved.

![Investigation activity history](docs/screenshots/08-investigation-activity.png)

### 4. Network explorer

[Open Network explorer](http://127.0.0.1:8765/#/graph). Explore synthetic transfer presets, select accounts, inspect transfer details, and apply time or amount filters. The transfer table provides an alternative to the visual graph. With the backend running, NetworkX computes cycles, communities, and centrality for the presets.

![Network explorer with synthetic accounts and transfers](docs/screenshots/09-network-explorer.png)

### 5. Reports

[Open an example report](http://127.0.0.1:8765/#/reports/ALT-2026-9041). Reports belong to a selected case. Generate a template, review the narrative against the source indicators, save it, and run content checks. A reviewer can approve the validated version and record a demo submission. JSON export and print/save PDF use the saved draft. These checks do not certify regulatory compliance or transmit a filing.

![Report editor with a saved case narrative and reviewer controls](docs/screenshots/10-reports.png)

### 6. Demo Lab

[Open Demo Lab](http://127.0.0.1:8765/#/lab). Change the input fields to calculate an illustrative score and see its handwritten contributions. Inspect implementation details, export example metric arithmetic, or inject a synthetic pattern to practice triage. Injecting a pattern adds a saved demo alert. The scoring illustration is not trained model inference or SHAP.

![Demo Lab with what-if contributions, example metrics, and pattern simulator](docs/screenshots/11-demo-lab.png)

### 7. Administration

[Open Administration](http://127.0.0.1:8765/#/settings). Inspect implemented, simulated, and planned capabilities; check storage and access status; change the demo identity; or open the original proposal. This page is the quickest way to distinguish working prototype features from the research plan.

![Administration capability register and access settings](docs/screenshots/12-administration.png)

## Access configuration

The default identity is an openly accessible **demo analyst**. The profile control can select a demo reviewer. Before sharing the backend, configure strong passwords for each enabled role:

```powershell
$env:FINTRACE_ANALYST_PASSWORD = '<choose a strong analyst password>'
$env:FINTRACE_REVIEWER_PASSWORD = '<choose a different strong reviewer password>'
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8765
```

If either password is configured, any role without a configured password is disabled. Successful login issues an opaque bearer session lasting eight hours. Case/report mutations require a session; reviewer approval, simulated submissions, and simulated holds require the reviewer role. Synthetic demo reads remain public. Restart with a fresh database to revoke all stored sessions, or delete expired sessions through your database administration process. This is a local prototype access model, not production SSO or individual employee identity management.

`FINTRACE_ORIGINS` accepts comma-separated allowed web origins for cross-origin requests. The backend defaults list local ports 8000 and 3000. The recommended setup serves the UI and API together on port 8765 and uses same-origin requests, so no CORS configuration is needed. If hosting the frontend on a separate origin, explicitly allow that frontend origin. Keep the server on loopback for local use. Real deployment would need HTTPS, individual identities, credential management, rate limiting, retention, backups, and deployment review.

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

To refresh the README's 12 full-page screenshots using the same Chrome tooling:

```powershell
python scripts/capture_readme.py
```

This starts a temporary backend on an automatically selected port with a separate temporary SQLite database, captures every page and investigation tab, then stops its backend and browser. Images are saved in `docs/screenshots/`, which is included in the repository. No existing server needs to be stopped.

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
