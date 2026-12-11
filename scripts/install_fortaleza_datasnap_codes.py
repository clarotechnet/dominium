"""Install the narrow captured-code extension into the verified legacy runtime.

Dry-run by default. Applies only to the exact audited app/API version, preserves
the existing runtime configuration and routes, and never starts/stops services.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE = Path(r"C:\DominiumRuntime\Imperium\FerramentaImperiumDireto-OLLAMA")
EXPECTED = {
    "app.py": "0433b25d2c68f85fc24f3b404672eff7f0c462ab2d1e614c96a1ef438dcfddf5",
    "imperium_api.py": "9239b5d3a10a02243f31f9401fa858d23edc93939dc44730274bca730bb86f57",
}
IMPORT = "import base64\n"
EXTENSION = IMPORT + "\nimport fortaleza_datasnap_codes as _ftz_captured\n"


def replace_exact(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError("Unexpected runtime anchor: " + old[:90])
    return source.replace(old, new, 1)


def patch_app(source):
    source = replace_exact(source, IMPORT, EXTENSION)
    source = replace_exact(source, """        close_code = _resolve_close_definition(
            profile,
            str(record.get("close_code") or "106"),
            transport,
        )
""", """        requested_code = str(record.get("close_code") or "106")
        close_code = (
            _ftz_captured.definition(profile.api, requested_code, CloseCode)
            if profile.key == "fortaleza" and transport == "datasnap"
            and requested_code in _ftz_captured.EXTRA_CODES
            else _resolve_close_definition(profile, requested_code, transport)
        )
""")
    source = replace_exact(source, """            close_definition = _resolve_close_definition(
                profile,
                close_code,
                transport,
            )
""", """            scoped_captured = (
                profile.key == "fortaleza" and transport == "datasnap"
                and close_code in _ftz_captured.EXTRA_CODES
            )
            close_definition = (
                _ftz_captured.request_definition(profile, body, id_os, report_date, CloseCode)
                if scoped_captured
                else _resolve_close_definition(profile, close_code, transport)
            )
""")
    source = replace_exact(source, """            else:
                result = profile.api.close_order(
                    order,
                    close_code,
                    observation=str(body.get("observation", "")),
                )
""", """            elif scoped_captured:
                result = _ftz_captured.close_captured(profile.api, order, close_definition)
            else:
                result = profile.api.close_order(
                    order,
                    close_code,
                    observation=str(body.get("observation", "")),
                )
""")
    ast.parse(source)
    return source


def patch_api(source):
    source = replace_exact(source, IMPORT, EXTENSION)
    source = replace_exact(source, """    def _is_closed(order: Order, detail: bytes, close_code: CloseCode) -> bool:
        has_expected_description""", """    def _is_closed(order: Order, detail: bytes, close_code: CloseCode) -> bool:
        if close_code.code in _ftz_captured.EXTRA_CODES:
            return _ftz_captured.confirmed(ImperiumAPI, order, detail, close_code)
        has_expected_description""")
    source = replace_exact(source, """        applied = self._detect_applied_close_codes(order, detail)
""", """        if (self.profile_key == "fortaleza"
                and requested_close_code.code in _ftz_captured.EXTRA_CODES):
            return _ftz_captured.guard(self, order, detail, requested_close_code,
                                       CloseStateConflictError)
        applied = self._detect_applied_close_codes(order, detail)
""")
    ast.parse(source)
    return source


def plan(runtime):
    out = {}
    for name, patch in (("app.py", patch_app), ("imperium_api.py", patch_api)):
        path = runtime / name
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != EXPECTED[name]:
            raise RuntimeError("Runtime version changed: " + name)
        # Preserve BOM-independent source and compile before writing.
        source = raw.decode("utf-8-sig").replace("\r\n", "\n")
        out[name] = patch(source).encode("utf-8")
    for name in ("fortaleza_datasnap_codes.py", "fortaleza_improductive.py", "adhesion_rules.py"):
        source = (ROOT / name).read_bytes()
        ast.parse(source.decode("utf-8-sig"))
        if (runtime / name).exists():
            raise RuntimeError("Existing extension requires explicit review: " + name)
        out[name] = source
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    changes = plan(LIVE)
    print("verified_runtime", True)
    print("scoped_captured_codes", "107,206,211,305")
    print("runtime_files", list(changes))
    if not args.apply:
        print("dry_run_only", True)
        return
    backup = LIVE / "backups" / ("pre-ftz-captured-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    backup.mkdir(parents=True, exist_ok=False)
    for name in changes:
        if (LIVE / name).exists():
            shutil.copy2(LIVE / name, backup / name)
    try:
        for name, content in changes.items():
            (LIVE / name).write_bytes(content)
    except BaseException:
        for name in changes:
            if (backup / name).exists():
                shutil.copy2(backup / name, LIVE / name)
            elif (LIVE / name).exists():
                (LIVE / name).unlink()
        raise
    print("backup", backup)
    print("restart_required", True)


if __name__ == "__main__":
    main()
