"""Capture README screens using an isolated demo database and headless Chrome.

Run from the repository root: python scripts/capture_readme.py
Requires backend/requirements-dev.txt and Chrome (or FINTRACE_CHROME).
"""
import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("browser_qa", ROOT / "tests/browser_qa.py")
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)
OUT = ROOT / "docs/screenshots"


def capture(browser, name):
    browser.js("document.querySelector('#notifications').replaceChildren();window.scrollTo(0,0)")
    browser.wait("document.getAnimations().every(a=>a.playState!=='running')")
    size = browser.call("Page.getLayoutMetrics")["cssContentSize"]
    result = browser.call("Page.captureScreenshot", {
        "format": "png", "captureBeyondViewport": True,
        "clip": {"x": 0, "y": 0, "width": 1600, "height": size["height"], "scale": 1},
    })
    (OUT / (name + ".png")).write_bytes(base64.b64decode(result["data"]))
    print("Captured " + name, flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    qa.OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fintrace-readme-") as temp:
        env = dict(os.environ, FINTRACE_DB=str(Path(temp) / "demo.sqlite3"))
        for key in ("FINTRACE_ANALYST_PASSWORD", "FINTRACE_REVIEWER_PASSWORD"):
            env.pop(key, None)
        port = qa.port()
        url = f"http://127.0.0.1:{port}"
        with (Path(temp) / "server.log").open("w+") as log:
            server = subprocess.Popen([
                sys.executable, "-m", "uvicorn", "backend.app.main:app",
                "--host", "127.0.0.1", "--port", str(port),
            ], cwd=ROOT, env=env, stdout=log, stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            browser = None
            try:
                qa.wait_url(url + "/api/v1/system/health-topology")
                browser = qa.Browser(url)
                browser.wait("document.querySelector('h1')?.textContent==='Overview'")
                capture(browser, "01-overview")
                for route, ready, name in [
                    ("alerts", "Boolean(document.querySelector('#queueRows tbody tr'))", "02-alert-queue"),
                    ("investigations", "Boolean(document.querySelector('[data-case-tab=transactions]'))", "03-investigations"),
                    ("investigations/ALT-2026-9041", "document.querySelector('h1')?.textContent==='Vikramaditya Enterprises'", "04-investigation-summary"),
                ]:
                    browser.js("location.hash=" + json.dumps("#/" + route))
                    browser.wait(ready)
                    capture(browser, name)
                for index, tab in enumerate(("transactions", "network", "evidence", "activity"), 5):
                    browser.click(f"[data-case-tab='{tab}']")
                    browser.wait(f"document.querySelector('[data-case-tab={tab}]')?.getAttribute('aria-pressed')==='true'")
                    capture(browser, f"{index:02d}-investigation-{tab}")
                browser.js("location.hash='#/graph'")
                browser.wait("document.querySelectorAll('.graph-node').length>0")
                capture(browser, "09-network-explorer")
                browser.js("location.hash='#/reports/ALT-2026-9041'")
                browser.wait("Boolean(document.querySelector('#reportNarrative'))")
                browser.click("#generateNarrative")
                browser.wait("document.querySelector('#reportNarrative')?.value.includes('ACC-77312')")
                browser.click("#saveReport")
                browser.wait("document.querySelector('#draftState')?.textContent.includes('Version 1')")
                capture(browser, "10-reports")
                browser.js("location.hash='#/lab'")
                browser.wait("Boolean(document.querySelector('#whatIfForm'))")
                browser.js("document.querySelector('#whatIfForm').requestSubmit()")
                browser.wait("document.querySelector('#whatIfResult')?.innerText.includes('demo-heuristic-v1')")
                capture(browser, "11-demo-lab")
                browser.js("location.hash='#/settings'")
                browser.wait("document.querySelector('h1')?.textContent==='Administration'")
                capture(browser, "12-administration")
                assert not browser.errors, browser.errors
                print("All 12 screens captured; no browser runtime exceptions.", flush=True)
            except Exception:
                log.flush()
                log.seek(0)
                print(log.read(), file=sys.stderr)
                raise
            finally:
                if browser:
                    browser.close()
                server.terminate()
                server.wait(timeout=15)


if __name__ == "__main__":
    main()
