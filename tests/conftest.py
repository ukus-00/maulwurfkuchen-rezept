"""Gemeinsame Hilfen für die Tests.

Die Browser-Tests laufen gegen einen kleinen lokalen Webserver. Alle Anfragen ins
Internet (Supabase, GoatCounter, Web3Forms) werden abgefangen und durch
Test-Antworten ersetzt. So werden keine echten Daten verändert.
"""
import functools
import http.server
import json
import os
import shutil
import socketserver
import threading
from pathlib import Path

import pytest

ORDNER = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def rezept():
    return json.loads((ORDNER / "rezept.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def server():
    """Startet einen Webserver für den Projektordner und gibt die Adresse zurück."""
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ORDNER))
    handler.log_message = lambda *a, **k: None
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """Nutzt ein installiertes Chrome, falls Playwright keinen eigenen Browser hat."""
    pfad = os.environ.get("CHROME_PFAD") or shutil.which("google-chrome")
    if pfad and not os.environ.get("PLAYWRIGHT_EIGENER_BROWSER"):
        return {**browser_type_launch_args, "executable_path": pfad}
    return browser_type_launch_args


class Netz:
    """Fängt alle Anfragen nach außen ab und merkt sich, was gesendet wurde."""

    def __init__(self, page, server):
        self.anfragen = []
        self.antworten = {}
        self.goatcounter = []
        page.route("**/*", lambda route: self._weiter(route, server))
        # GoatCounter-Zähler im Browser durch eine Attrappe ersetzen.
        page.add_init_script("window.__gc=[];window.goatcounter={count:function(o){window.__gc.push(o)}};")

    def antwort(self, teil, status=200, body=None):
        self.antworten[teil] = (status, body)

    def _weiter(self, route, server):
        url = route.request.url
        if url.startswith(server):
            return route.continue_()
        self.anfragen.append({"url": url, "methode": route.request.method, "daten": route.request.post_data})
        for teil, (status, body) in self.antworten.items():
            if teil in url:
                return route.fulfill(status=status, content_type="application/json",
                                     body="" if body is None else json.dumps(body))
        if "gc.zgo.at" in url:
            return route.fulfill(status=200, content_type="text/javascript", body="")
        return route.fulfill(status=503, body="blockiert im Test")

    def an(self, teil):
        return [a for a in self.anfragen if teil in a["url"]]


@pytest.fixture
def netz(page, server):
    return Netz(page, server)
