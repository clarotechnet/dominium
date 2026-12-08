"""Capture offline dashboard components in one dedicated Chromium per report."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from urllib.request import build_opener, ProxyHandler

from websocket import create_connection

ASSETS = Path(__file__).with_name("dashboard")


def chromium_path():
    configured = os.environ.get("DOMINIUM_DESC_CHROMIUM")
    if configured:
        if Path(configured).is_file():
            return configured
        raise FileNotFoundError("Chromium de relatórios configurado não encontrado")
    for folder in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(folder)
        if base:
            for exe in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                candidate = Path(base) / exe
                if candidate.is_file():
                    return str(candidate)
    for name in ("google-chrome", "chromium", "chrome-headless-shell", "chromium-browser"):
        if shutil.which(name):
            return shutil.which(name)
    raise FileNotFoundError("Instale Chromium ou defina DOMINIUM_DESC_CHROMIUM")


class DashboardRenderer:
    def __init__(self, stage):
        self.profile = Path(stage) / "chromium-profile"
        self.process = self.ws = None
        self.sequence = 0

    def __enter__(self):
        self.profile.mkdir()
        flags = ["--headless=new", "--disable-gpu", "--disable-sync", "--disable-extensions",
                 "--disable-background-networking", "--no-first-run", "--no-default-browser-check",
                 "--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1",
                 "--force-color-profile=srgb", "--hide-scrollbars",
                 "--host-resolver-rules=MAP * ~NOTFOUND", "--user-data-dir=" + str(self.profile)]
        self.process = subprocess.Popen([chromium_path(), *flags, "about:blank"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            opener = build_opener(ProxyHandler({}))
            port_file = self.profile / "DevToolsActivePort"
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline and self.process.poll() is None:
                if port_file.exists():
                    try:
                        port = int(port_file.read_text().splitlines()[0])
                        with opener.open(f"http://127.0.0.1:{port}/json/list", timeout=2) as response:
                            pages = json.load(response)
                        target = next(p for p in pages if p["type"] == "page")
                        self.ws = create_connection(target["webSocketDebuggerUrl"], timeout=20,
                                                    suppress_origin=True, http_no_proxy=["127.0.0.1"])
                        break
                    except (IndexError, ValueError, OSError, StopIteration):
                        pass
                time.sleep(0.1)
            if self.ws is None:
                raise RuntimeError("Chromium de relatórios não iniciou")
            self.call("Emulation.setDeviceMetricsOverride", width=1760, height=1080,
                      deviceScaleFactor=1.5, mobile=False)
            self.call("Page.enable")
            self.call("Page.navigate", url=(ASSETS / "index.html").resolve().as_uri())
            while self.message().get("method") != "Page.loadEventFired":
                pass
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def message(self):
        return json.loads(self.ws.recv())

    def call(self, method, **params):
        self.sequence += 1
        self.ws.send(json.dumps({"id": self.sequence, "method": method, "params": params}))
        while True:
            response = self.message()
            if response.get("id") == self.sequence:
                if "error" in response:
                    raise RuntimeError(f"Chromium: {method}: {response['error']}")
                return response["result"]

    def save(self, metrics, view, path):
        # JSON data is passed as a JS value, never interpolated into HTML.
        args = ", ".join(map(json.dumps, (metrics, view)))
        result = self.call("Runtime.evaluate", expression=f"drawDashboard({args})",
                           awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError("Falha no painel: " + result["result"].get("description", view))
        size = result["result"]["value"]
        frame = self.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                          clip={"x": 0, "y": 0, "scale": 1, **size})
        path.write_bytes(base64.b64decode(frame["data"], validate=True))

    def __exit__(self, *_):
        if self.ws:
            try:
                self.ws.send(json.dumps({"id": self.sequence + 1, "method": "Browser.close"}))
            except OSError:
                pass
            finally:
                self.ws.close()
        if self.process:
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
