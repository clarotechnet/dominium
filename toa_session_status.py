"""Bounded, read-only TOA session status probe."""
from __future__ import annotations

import json
import time
from urllib.parse import urlsplit


STATUS_EXPRESSION = r"""(() => {
  const visible = e => !e.disabled && e.getClientRects().length > 0;
  const login = [...document.querySelectorAll('input[type=password]')].some(visible);
  const consolePage = /console de aloca|pesquisa em atividades|detalhes da atividade|dispatch console|activity search|activity details/i.test(document.title);
  const d = window.__TN_TOA_DIRECT_STATUS__?.() || {};
  // Unknown/loading is not proof of logout. A visible password field is.
  if (!login && (document.readyState === 'loading' || !consolePage)) return null;
  const authenticated = consolePage && !login;
  return { authenticated, ready: authenticated && typeof window.__TN_TOA_DIRECT_LOOKUP__ === 'function',
    busy: Boolean(d.directLookupBusy || d.autoLookupBusy), login_required: login };
})()"""

def normalize_probe(value):
    if not isinstance(value, dict):
        return None
    if not all(isinstance(value.get(k), bool) for k in
               ("authenticated", "ready", "busy", "login_required")):
        return None
    if (value["authenticated"] and value["login_required"]) or (value["ready"] and not value["authenticated"]):
        return None
    return {k: value[k] for k in ("authenticated", "ready", "busy", "login_required")}

def _probe_page_once(page, timeout):
    if not isinstance(page, dict):
        return None
    # The managed adapter exposes no CDP URL. Reuse its existing read-only Session.
    if page.get("transport") == "local_read_only_toa_session":
        return _managed_state_once(timeout)[1]
    # Direct-CDP deployments: accept only the local browser endpoint.
    url = str(page.get("webSocketDebuggerUrl") or "")
    try:
        import websocket

        u = urlsplit(url)
        if u.scheme != "ws" or u.hostname not in {"127.0.0.1", "localhost"} or not u.path.startswith("/devtools/page/"):
            return None
        started = time.monotonic()
        ws = websocket.create_connection(url, timeout=timeout, suppress_origin=True)
        try:
            ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                "params": {"expression": STATUS_EXPRESSION, "returnByValue": True}}))
            while time.monotonic() - started < timeout:
                ws.settimeout(max(0.05, timeout - (time.monotonic() - started)))
                response = json.loads(ws.recv())
                if response.get("id") == 1:
                    if response.get("error") or response.get("result", {}).get("exceptionDetails"):
                        return None
                    return normalize_probe(response.get("result", {}).get("result", {}).get("value"))
        finally:
            ws.close()
    except Exception:
        return None
    return None


def probe_page(page):
    # Retry an unverified/temporarily loading page once. Never retry a
    # positively observed login form or replace it with historical success.
    result = _probe_page_once(page, 1.0)
    if result is None and isinstance(page, dict):
        time.sleep(0.15)
        result = _probe_page_once(page, 1.0)
    return result


def _managed_state_once(timeout):
    # Independent read-only connection to the already supervised Chrome.
    # It does not contend with the HTTP gateway's session/lookup lock.
    page = None
    session = None
    try:
        from toa_session_gateway import Session
        session = Session(timeout=timeout)
        page = session.target_state()
        return page, normalize_probe(session.evaluate(STATUS_EXPRESSION))
    except Exception:
        return page, None
    finally:
        if session is not None and session.ws:
            try:
                session.ws.close()
            except Exception:
                pass


def probe_managed_state():
    page, flags = _managed_state_once(1.0)
    if flags is None:
        time.sleep(0.15)
        second_page, flags = _managed_state_once(1.0)
        return second_page, flags
    return page, flags
