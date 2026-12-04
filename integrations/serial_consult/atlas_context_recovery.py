"""Recover only the existing Atlas NetHome tab after confirmed extension invalidation."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
import urllib.request

ROOT = Path(__file__).resolve().parent
PROFILE = Path(r"C:\DominiumRuntime\ManagedAtlasTOA-20261022\profile")
HOSTS = {"atlas.netservicos.com.br", "www.atlas.netservicos.com.br"}
BOT = "http://127.0.0.1:8787"
COOLDOWN_SECONDS = 900
STATE = ROOT / "atlas-context-recovery.json"

PROBE = r"""(async () => {
  const allowed = ['https://atlas.netservicos.com.br','https://www.atlas.netservicos.com.br'].includes(location.origin)
    && /^\/nethome\/?$/.test(location.pathname) && document.title.trim() === 'NetHome';
  const visible = e => !e.disabled && e.getClientRects().length > 0;
  if (!allowed || document.readyState !== 'complete' ||
      [...document.querySelectorAll('input[type=password]')].some(visible)) return {state:'not_eligible'};
  let pending;
  try { pending = sessionStorage.getItem('__TN_ATLAS_PENDING_ACTION__') !== null; }
  catch { return {state:'unknown'}; }
  if (pending) return {state:'action_pending'};
  if (window.__TN_ATLAS_INJECTED__ !== true) return {state:'not_injected'};
  return await new Promise(resolve => {
    const id = 'atlas_watchdog_' + Date.now() + '_' + Math.random().toString(36).slice(2);
    let timer;
    const done = state => {
      clearTimeout(timer); window.removeEventListener('message', handler);
      let pending = true;
      try { pending = sessionStorage.getItem('__TN_ATLAS_PENDING_ACTION__') !== null; } catch {}
      resolve({state:pending ? 'action_pending' : state});
    };
    const handler = e => {
      if (e.source !== window || e.data?.type !== 'TOA_BRIDGE_RESPONSE' || e.data.id !== id) return;
      const m = e.data;
      if (m.success === true && m.result?.status === 200 && m.result?.data?.ok === true) done('healthy');
      else if (m.success === false && /^Extension context invalidated\.?$/i.test(String(m.error||'').trim())) done('invalidated');
      else done('bridge_unavailable');
    };
    window.addEventListener('message', handler);
    timer = setTimeout(() => done('probe_timeout'), 4500);
    window.postMessage({type:'TOA_BRIDGE_REQUEST',id,path:'/atlas/health',options:{method:'GET'}},'*');
  });
})()"""

def get_json(url, timeout=3):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.load(response)

def port():
    lines = (PROFILE / "DevToolsActivePort").read_text(encoding="utf-8").splitlines()
    value = int(lines[0])
    if not 1024 <= value <= 65535 or not re.fullmatch(r"/devtools/browser/[a-zA-Z0-9-]+", lines[1]):
        raise ValueError("invalid managed endpoint")
    return value

def eligible_target(target):
    if not isinstance(target, dict) or target.get("type") != "page":
        return False
    u = urlsplit(str(target.get("url") or ""))
    return u.scheme == "https" and u.hostname in HOSTS and u.path in {"/nethome", "/nethome/"} and not u.query and not u.fragment

def one_atlas_target():
    p = port()
    data = get_json(f"http://127.0.0.1:{p}/json/list")
    atlas = [t for t in data if t.get("type") == "page" and urlsplit(str(t.get("url") or "")).hostname in HOSTS]
    if len(atlas) != 1 or not eligible_target(atlas[0]):
        return None
    t = atlas[0]
    u = urlsplit(str(t.get("webSocketDebuggerUrl") or ""))
    if u.scheme != "ws" or u.hostname not in {"127.0.0.1", "localhost"} or u.port != p or u.path != "/devtools/page/" + str(t.get("id")):
        return None
    return t

def rpc(target, method, params=None):
    import websocket
    ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=6, suppress_origin=True)
    try:
        ws.send(json.dumps({"id":1,"method":method,"params":params or {}}))
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            ws.settimeout(max(.05, deadline - time.monotonic()))
            item = json.loads(ws.recv())
            if item.get("id") == 1:
                if item.get("error") or item.get("result", {}).get("exceptionDetails"):
                    raise RuntimeError("cdp request failed")
                return item.get("result", {})
        raise TimeoutError()
    finally:
        ws.close()

def probe(target):
    result = rpc(target, "Runtime.evaluate", {"expression":PROBE,"returnByValue":True,"awaitPromise":True})
    value = result.get("result", {}).get("value")
    state = value.get("state") if isinstance(value,dict) else None
    return state if state in {"healthy","invalidated","action_pending","not_eligible","not_injected","bridge_unavailable","probe_timeout","unknown"} else "unknown"

def bot_status():
    result = get_json(BOT + "/atlas/extension-status?maxAgeMs=45000")
    if result.get("ok") is not True or not isinstance(result.get("online"),bool):
        return None
    age = result.get("ageMs")
    if not isinstance(age,(int,float)) or isinstance(age,bool) or age < 0:
        return None
    return result["online"], age

def persist(record, path):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, separators=(",",":"))+"\n",encoding="utf-8")
    os.replace(tmp,path)

def recover(previous, *, target_fn=one_atlas_target, probe_fn=probe, status_fn=bot_status, reload_fn=None, save_fn=lambda record: None, sleep_fn=time.sleep, now_fn=time.time):
    """No reload on ambiguity, pending action, generic timeout, or Bot outage."""
    reload_fn = reload_fn or (lambda target: rpc(target, "Page.reload", {"ignoreCache":False}))
    record = {"at":now_fn(),"state":"unknown","last_reload_at":previous.get("last_reload_at",0)}
    def finish(state):
        record["state"] = state
        save_fn(record.copy())
        return record.copy()
    try:
        target = target_fn()
        if not target:
            return finish("no_unique_nethome")
        first = probe_fn(target)
        if first != "invalidated":
            return finish(first)
        status = status_fn()
        if not status or status[0] or status[1] <= 45000:
            return finish("deferred_bot_not_stale")
        last = record["last_reload_at"]
        if not isinstance(last,(int,float)) or now_fn() - last < COOLDOWN_SECONDS:
            return finish("cooldown")
        sleep_fn(1)
        again = target_fn()
        if not again or again.get("id") != target.get("id"):
            return finish("target_changed")
        if probe_fn(again) != "invalidated":
            return finish("invalidation_not_confirmed")
        # Recheck Bot after the two probes, and exact target before reloading.
        status = status_fn()
        if not status or status[0] or status[1] <= 45000:
            return finish("deferred_bot_not_stale")
        current = target_fn()
        if not current or current.get("id") != target.get("id"):
            return finish("target_changed")
        # Record the attempt before issuing CDP reload, even if reply is lost.
        record["last_reload_at"] = now_fn()
        finish("reload_requested")
        reload_fn(current)
        sleep_fn(3)
        after = target_fn()
        if not after or after.get("id") != target.get("id"):
            return finish("reloaded_unconfirmed")
        return finish("recovered" if probe_fn(after) == "healthy" else "reloaded_unconfirmed")
    except Exception:
        return finish("probe_or_reload_failed")

def run(state_path=STATE):
    # Cross-process lock shared by the scheduled watchdog and diagnostics.
    import msvcrt
    state_path = Path(state_path)
    with state_path.with_suffix(".lock").open("a+b") as lock:
        lock.seek(0)
        if not lock.read(1):
            lock.write(b"0"); lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            return {"state":"already_running"}
        try:
            try:
                previous = json.loads(state_path.read_text(encoding="utf-8"))
                if not isinstance(previous,dict):
                    raise ValueError()
            except FileNotFoundError:
                previous = {}
            except (OSError,ValueError):
                # Broken state must not silently disable the reload cooldown.
                return {"state":"state_unavailable"}
            return recover(previous,save_fn=lambda r:persist(r,state_path))
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

if __name__ == "__main__":
    print(json.dumps(run(),sort_keys=True))
