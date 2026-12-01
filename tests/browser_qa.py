"""Local Chrome DevTools smoke tests. Requires Chrome and websocket-client."""
import base64
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

import websocket

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runtime" / "browser-qa"


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_url(url):
    for _ in range(100):
        try:
            with urllib.request.urlopen(url, timeout=.5) as response:
                return json.load(response)
        except Exception:
            time.sleep(.1)
    raise RuntimeError("Service did not start: " + url)


class Browser:
    def __init__(self, url):
        debug = port()
        chrome = Path(os.environ.get("FINTRACE_CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe"))
        self.process = subprocess.Popen([str(chrome), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                        "--remote-debugging-address=127.0.0.1", f"--remote-debugging-port={debug}",
                                        f"--remote-allow-origins=http://127.0.0.1:{debug}",
                                        f"--user-data-dir={OUT / ('profile-' + str(debug))}", "about:blank"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        target = next(t for t in wait_url(f"http://127.0.0.1:{debug}/json") if t["type"] == "page")
        self.ws = websocket.create_connection(target["webSocketDebuggerUrl"], origin=f"http://127.0.0.1:{debug}", timeout=15)
        self.sequence = 0
        self.errors = []
        self.call("Runtime.enable")
        self.call("Page.enable")
        self.call("Emulation.setDeviceMetricsOverride", {"width": 1600, "height": 1050, "deviceScaleFactor": 1, "mobile": False})
        self.call("Page.navigate", {"url": url})

    def call(self, method, params=None):
        self.sequence += 1
        seq = self.sequence
        self.ws.send(json.dumps({"id": seq, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("method") == "Runtime.exceptionThrown":
                self.errors.append(msg["params"])
            if msg.get("id") == seq:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def js(self, expression):
        result = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result.get("result", {}).get("value")

    def wait(self, expression):
        for _ in range(100):
            if self.js(expression):
                return
            time.sleep(.1)
        raise AssertionError("Timed out: " + expression + "\n" + str(self.js("document.querySelector('main')?.innerText")))

    def click(self, selector):
        self.wait(f"Boolean(document.querySelector({json.dumps(selector)}))")
        self.js(f"document.querySelector({json.dumps(selector)}).dispatchEvent(new MouseEvent('click',{{bubbles:true}}))")

    def screenshot(self, name):
        result = self.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
        (OUT / name).write_bytes(base64.b64decode(result["data"]))

    def close(self):
        self.ws.close()
        self.process.terminate()
        self.process.wait(timeout=15)


def exercise(url, mode):
    browser = Browser(url)
    try:
        browser.wait("document.querySelector('h1')?.textContent==='Overview'")
        assert browser.js("document.querySelectorAll('.kpi').length") == 4
        browser.screenshot(mode + "-overview.png")
        assert browser.js("document.documentElement.scrollWidth<=innerWidth"), "Overview overflow"
        browser.js("location.hash='#/alerts'")
        browser.wait("Boolean(document.querySelector('#queueRows tbody tr'))")
        browser.screenshot(mode + "-desktop.png")
        assert browser.js("document.documentElement.scrollWidth<=innerWidth"), "Desktop overflow"
        browser.js("document.querySelector('#queueSearch').value='Vikram';document.querySelector('#queueSearch').dispatchEvent(new Event('input'))")
        assert browser.js("document.querySelectorAll('#queueRows tbody tr').length") == 1
        browser.click("[data-select='ALT-2026-9041']")
        browser.wait("document.querySelector('.case-header p')?.textContent==='Vikramaditya Enterprises'")
        browser.click(".case-panel a.button.primary")
        browser.wait("document.querySelector('h1')?.textContent==='Vikramaditya Enterprises'")
        # Hostile investigator text must be displayed literally, never run as markup.
        browser.js("document.querySelector('[name=note]').value='<img src=x onerror=window.qaInjected=true> verify source evidence';document.querySelector('#noteForm').requestSubmit()")
        browser.wait("Boolean(document.querySelector('#noteForm button:not(:disabled)')) && document.querySelector('#notifications').innerText.includes('saved')")
        browser.click("[data-case-tab='activity']")
        browser.wait("document.querySelector('.activity')?.innerText.includes('<img src=x')")
        assert browser.js("!window.qaInjected && !document.querySelector('.activity img')")
        browser.js("location.hash='#/reports/ALT-2026-9041'")
        browser.wait("Boolean(document.querySelector('#reportNarrative'))")
        browser.click("#generateNarrative")
        browser.wait("document.querySelector('#reportNarrative')?.value.includes('ACC-77312')")
        assert browser.js("!document.querySelector('#reportNarrative').value.includes('Apex Logistics')")
        browser.click("#saveReport")
        browser.wait("document.querySelector('#draftState')?.textContent.includes('Version 1')")
        browser.click("#validateReport")
        browser.wait("document.querySelector('.step.active')?.textContent.includes('Validated')")
        browser.click("#identityButton")
        browser.js("document.querySelector('#identityForm [name=role]').value='reviewer';document.querySelector('#identityForm').requestSubmit()")
        browser.wait("document.querySelector('#identityLabel')?.textContent.includes('reviewer') && !document.querySelector('#reviewReport')?.disabled")
        browser.click("#reviewReport")
        browser.wait("document.querySelector('.step.active')?.textContent.includes('Reviewed')")
        browser.js("document.querySelector('#notifications').replaceChildren()")
        browser.screenshot(mode + "-report.png")
        previous_origin = browser.js("performance.timeOrigin")
        browser.call("Page.reload")
        browser.wait(f"performance.timeOrigin !== {previous_origin} && document.readyState==='complete' && Boolean(document.querySelector('#reportNarrative')) && document.querySelector('.step.active')?.textContent.includes('Reviewed')")
        assert browser.js("document.querySelector('#reportNarrative').value.includes('ACC-77312')")
        browser.js("window.confirm=()=>true")
        browser.click("#submitReport")
        browser.wait("document.querySelector('.step.active')?.textContent.includes('Demo submission recorded')")
        assert browser.js("document.querySelector('#reportNarrative').readOnly")
        browser.js("location.hash='#/graph'")
        browser.wait("document.querySelectorAll('.graph-node').length>0")
        browser.screenshot(mode + "-network.png")
        browser.click(".graph-node")
        assert browser.js("document.querySelector('#nodeDetails').innerText.includes('ACC-')")
        browser.js("document.querySelector('#minAmount').value='9999999'")
        browser.click("#applyGraphFilter")
        assert browser.js("document.querySelector('#edgeTable').innerText.includes('No matching transfers')")
        browser.js("location.hash='#/lab'")
        browser.wait("Boolean(document.querySelector('#whatIfForm'))")
        browser.js("document.querySelector('#whatIfForm').requestSubmit()")
        browser.wait("document.querySelector('#whatIfResult')?.innerText.includes('demo-heuristic-v1')")
        # A failed write must retain the current owner and display an error.
        browser.js("location.hash='#/investigations/ALT-2026-9039'")
        browser.wait("document.querySelector('h1')?.textContent==='Sunil R. Deshmukh'")
        if mode == "server":
            browser.call("Network.enable")
            browser.call("Network.setBlockedURLs", {"urls": ["*/api/v1/cases/*/actions"]})
        else:
            browser.js("window.qaSetItem=Storage.prototype.setItem;Storage.prototype.setItem=function(key,value){if(key==='fintrace.workspace.v3')throw new Error('Test storage write failed');return window.qaSetItem.call(this,key,value)}")
        browser.click("[data-action='assign']")
        browser.wait("Boolean(document.querySelector('.notification.error'))")
        assert browser.js("document.querySelector('.detail-grid').innerText.includes('Unassigned')")
        if mode == "server":
            browser.call("Network.setBlockedURLs", {"urls": []})
        else:
            browser.js("Storage.prototype.setItem=window.qaSetItem")
        browser.js("location.hash='#/alerts'")
        browser.wait("Boolean(document.querySelector('#queueRows'))")
        browser.click("#themeToggle")
        assert browser.js("document.documentElement.dataset.theme==='dark'")
        browser.js("document.querySelector('#notifications').replaceChildren()")
        browser.wait("document.getAnimations().every(animation=>animation.playState!=='running')")
        browser.screenshot(mode + "-dark.png")
        browser.click("#themeToggle")
        browser.call("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
        browser.wait("document.querySelector('.sidebar').getBoundingClientRect().right<=0 && document.querySelector('.sidebar').inert")
        browser.screenshot(mode + "-mobile.png")
        assert browser.js("document.documentElement.scrollWidth<=innerWidth"), "Mobile overflow"
        browser.click("#menuToggle")
        assert browser.js("document.querySelector('#menuToggle').getAttribute('aria-expanded')==='true'")
        assert browser.js("!document.querySelector('.sidebar').inert")
        assert not browser.errors, browser.errors
        print(mode + ": desktop/mobile, queue search, selected case, XSS-safe notes, versioned report, reviewer approval, demo submission, reload persistence, failed-write handling, graph filters, heuristic lab, theme: PASS", flush=True)
    finally:
        browser.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    api_port, static_port = port(), port()
    env = dict(os.environ, FINTRACE_DB=str(OUT / ("test-" + str(api_port) + ".sqlite3")))
    env.pop("FINTRACE_ANALYST_PASSWORD", None)
    env.pop("FINTRACE_REVIEWER_PASSWORD", None)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(api_port)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    static = subprocess.Popen([sys.executable, "-m", "http.server", str(static_port), "--bind", "127.0.0.1"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    try:
        wait_url(f"http://127.0.0.1:{api_port}/api/v1/system/health-topology")
        exercise(f"http://127.0.0.1:{api_port}", "server")
        exercise(f"http://127.0.0.1:{static_port}", "standalone")
    finally:
        for process in (api, static):
            process.terminate()
            process.wait(timeout=15)


if __name__ == "__main__":
    main()
