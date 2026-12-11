"""Install only the new authenticated route into the deployed relay.
Default is dry run. Explicit --apply installs with a timestamped backup.
Does not restart services or change credentials/configuration.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE = Path(r"C:\DominiumRuntime\DescRelay-20261010")
RUNTIME = Path(r"C:\DominiumRuntime\Imperium\FerramentaImperiumDireto-OLLAMA")
SOURCES = {
    "adhesion_rules.py": ROOT / "adhesion_rules.py",
    "fortaleza_improductive.py": ROOT / "fortaleza_improductive.py",
    "fortaleza_improductive_relay.py": ROOT / "integrations/import_bridge/fortaleza_improductive_relay.py",
}
ANCHOR = "        route = urlsplit(self.path)\n"
INSERT = ("        if self.path.startswith('/api/fortaleza-improductive/'):\n"
          "            from fortaleza_improductive_relay import dispatch as dispatch_ftz_improductive\n"
          "            dispatch_ftz_improductive(self)\n"
          "            return\n")
def patch_relay(original):
    # Confirm insertion is strictly AFTER existing bearer authorization and actor validation.
    start = original.index("    def _dispatch(self):")
    end = original.index(ANCHOR, start)
    before = original[start:end]
    if ("hmac.compare_digest" not in before or "self.server.relay_token" not in before
            or "if not actor:" not in before or original.count(ANCHOR) != 1):
        raise RuntimeError("Unexpected relay authorization structure")
    if INSERT in original:
        return original
    result = original.replace(ANCHOR, INSERT + ANCHOR, 1)
    ast.parse(result)
    return result

def verify_controller(runtime):
    tree = ast.parse((runtime / "app.py").read_text(encoding="utf-8-sig"))
    specs = next(node.value for node in tree.body if isinstance(node, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "PROFILE_SPECS" for t in node.targets))
    rows = [node for node in specs.elts if isinstance(node, ast.Tuple)
            and isinstance(node.elts[0], ast.Constant) and node.elts[0].value == "fortaleza"]
    if len(rows) != 1 or ast.literal_eval(rows[0].elts[3]) != 90321:
        raise RuntimeError("Controller Fortaleza differs from validated deployment")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    verify_controller(RUNTIME)
    target = LIVE / "desc_review_relay.py"
    patched = patch_relay(target.read_text(encoding="utf-8-sig"))
    for source in SOURCES.values():
        ast.parse(source.read_text(encoding="utf-8-sig"))
    print("controller_verified", True)
    print("route_patch_verified", True)
    print("existing_routes_preserved", True)
    if not args.apply:
        print("dry_run_only", True)
        return
    backup = LIVE / "backups" / ("pre-ftz-improductive-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    backup.mkdir(parents=True, exist_ok=False)
    for name in [target.name, *SOURCES]:
        if (LIVE / name).exists():
            shutil.copy2(LIVE / name, backup / name)
    try:
        for name, source in SOURCES.items():
            shutil.copy2(source, LIVE / name)
        target.write_text(patched, encoding="utf-8")
    except Exception:
        for name in [target.name, *SOURCES]:
            if (backup / name).exists():
                shutil.copy2(backup / name, LIVE / name)
            elif (LIVE / name).exists():
                (LIVE / name).unlink()
        raise
    print("installed_files", 3)
    print("backup", backup)
    print("service_restart_required", True)

if __name__ == "__main__":
    main()
