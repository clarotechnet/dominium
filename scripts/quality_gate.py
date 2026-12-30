from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS_TESTS = (
    ROOT / "tests" / "test_auth_opening.cjs",
    ROOT / "tests" / "test_order_reports_ui.cjs",
    ROOT / "tests" / "test_commission_reports_ui.cjs",
    ROOT / "integrations" / "import_bridge" / "order_reports.test.mjs",
    ROOT / "integrations" / "import_bridge" / "commission_reports.test.mjs",
    ROOT / "tests" / "test_desc_message_formats.cjs",
    ROOT / "integrations" / "toa_cloud_bridge" / "extension-central-2.6.3" / "test-toa-inventory-core.js",
    ROOT / "integrations" / "toa_cloud_bridge" / "extension-central-2.6.3" / "test-toa-route-tree.cjs",
    ROOT / "integrations" / "toa_cloud_bridge" / "test" / "core.test.mjs",
    ROOT / "tests" / "test_productive_snapshot_frontend.js",
    ROOT / "tests" / "test_order_close_proxy.js",
    ROOT / "tests" / "test_import_hostinger.js",
    ROOT / "integrations" / "import_bridge" / "worker.test.mjs",
    ROOT / "integrations" / "desc_review_bot" / "src" / "descReview" / "tests" / "manual-serial.test.js",
    ROOT / "integrations" / "desc_review_bot" / "src" / "descReview" / "tests" / "manual-http.test.js",
    ROOT / "tests" / "test_order_dataset_hostinger.js",
    ROOT / "tests" / "test_daily_orders.cjs",
    ROOT / "tests" / "test_intelligence_frontend.js",
    ROOT / "tests" / "test_disconnection_hostinger.js",
    ROOT / "tests" / "test_disconnection_frontend.js",
    ROOT / "tests" / "test_desc_manual_desk.cjs",
    ROOT / "integrations" / "desc_review_bot" / "src" / "descReview" / "tests" / "standalone-atlas.test.js",
    ROOT / "tests" / "test_disconnect_frontend.js",
    ROOT / "tests" / "test_operations_monitor.js",
    ROOT / "tests" / "test_semiauto_frontend.js",
    ROOT / "tests" / "test_adhesion_batch.cjs",
    ROOT / "tests" / "test_confront_frontend.js",
    ROOT / "tests" / "test_serial_export.cjs",
    ROOT / "tests" / "test_query_import.js",
    ROOT / "tests" / "test_atlas_query_policy.js",
    ROOT / "tests" / "test_atlas_query_ui_status.js",
    ROOT / "tests" / "test_stock_misc_dashboard.cjs",
    ROOT / "tests" / "test_atlas_query_proxy_json.js",
    ROOT / "tests" / "test_access_profiles.cjs",
    ROOT / "tests" / "test_backlog_manual.cjs",
    ROOT / "tests" / "test_quality_modal_frontend.cjs",
    ROOT / "tests" / "test_toa_import_diagnostics_ui.cjs",
)
SECRET_PATTERNS = (
    re.compile(r"sb_secret_[A-Za-z0-9_-]{10,}"),
    re.compile(r"sbp_[A-Za-z0-9_-]{10,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"ANTHROPIC_AUTH_TOKEN\\s*=\\s*[^\\s\\r\\n]{12,}", re.IGNORECASE),
)


def run(label: str, command: list[str]) -> None:
    print(f"\n== {label} ==", flush=True)
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode:
        raise SystemExit(f"{label} falhou com exit code {result.returncode}")


def ruff_command() -> list[str]:
    sibling = Path(sys.executable).with_name(
        "ruff.exe" if sys.platform == "win32" else "ruff"
    )
    executable = sibling if sibling.is_file() else shutil.which("ruff")
    if not executable:
        raise SystemExit(
            "Ruff nao encontrado. Instale requirements-dev.txt antes do gate."
        )
    return [
        str(executable),
        "check",
        ".",
        "--select",
        "E9,F63,F7,F82",
        "--exclude",
        ".venv,backups,config/toa_chrome_profile,logs,tmp,output,data,integrations",
        "--output-format",
        "concise",
    ]


def audit_repository() -> None:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise SystemExit("Nao foi possivel listar os arquivos do Git para auditoria")
    hits: list[str] = []
    for raw in result.stdout.split(b"\\0"):
        if not raw:
            continue
        rel = raw.decode("utf-8", errors="surrogateescape")
        path = ROOT / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            hits.append(rel)
    if hits:
        joined = ", ".join(sorted(hits))
        raise SystemExit(
            f"Segredo potencial detectado em arquivo versionavel: {joined}"
        )


def audit_release(release: Path) -> None:
    forbidden_dirs = {
        ".git",
        ".venv",
        ".secrets",
        ".ruff_cache",
        ".temp",
        "backups",
        "data",
        "logs",
        "tests",
        "tmp",
        "toa_chrome_profile",
    }
    for path in release.rglob("*"):
        if path.is_dir() and path.name in forbidden_dirs:
            raise SystemExit(f"Release contem diretorio proibido: {path}")
        if not path.is_file():
            continue
        if path.name.startswith("test_"):
            raise SystemExit(f"Release contem teste: {path}")
        lowered_name = path.name.casefold()
        if (
            lowered_name.endswith(".bak")
            or ".bak_" in lowered_name
            or lowered_name.endswith(".tmp")
        ):
            raise SystemExit(f"Release contem artefato local/backup: {path}")
        if path.suffix.lower() == ".cmd":
            raise SystemExit(f"Release contem helper local: {path}")
        if path.suffix.lower() == ".ps1":
            rel = path.relative_to(release).as_posix()
            if not rel.startswith("deploy/windows-server/"):
                raise SystemExit(f"Release contem PowerShell fora do deploy: {path}")
        if path.name == ".env" or ".dat" in path.name:
            raise SystemExit(f"Release contem credencial/runtime: {path}")
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                raise SystemExit(f"Release contem segredo detectado em {path}")


def main() -> None:
    os.environ["DOMINIUM_PROJECT_ROOT"] = str(ROOT)

    run(
        "Agent context freshness",
        [sys.executable, str(ROOT / "scripts" / "generate_agent_context.py"), "--check"],
    )

    print("\\n== Repository secret audit ==", flush=True)
    audit_repository()
    print("Repository secret audit: OK", flush=True)

    run(
        "Portable agent memory index",
        [sys.executable, str(ROOT / "scripts" / "agent_memory.py"), "build"],
    )

    run(
        "Python tests",
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
            "-t",
            ".",
            "-p",
            "test_*.py",
            "-q",
        ],
    )
    node = shutil.which("node")
    for pattern in ("test_nightly*.py", "test_whatsapp_bridge_service.py"):
        run(
            f"Portable DESC runtime {pattern}",
            [sys.executable, "-m", "unittest", "discover", "-s",
             "integrations/desc_runtime", "-p", pattern, "-q"],
        )
    if not node:
        raise SystemExit("Node.js nao encontrado; testes JS nao podem ser executados")
    for test in JS_TESTS:
        run(f"JS {test.name}", [node, str(test)])

    run("Ruff critical", ruff_command())

    run(
        "Build release",
        [sys.executable, str(ROOT / "scripts" / "build_web_release.py")],
    )
    release = ROOT / "output" / "dominium-web-release"
    audit_release(release)
    print("\nQUALITY_GATE_OK", flush=True)


if __name__ == "__main__":
    main()
