# =============================================================================
# DOMINIUM | MAPA DE RESPONSABILIDADE
#
# IMPERIUM
# - SIM - contem validacao, consulta ou operacao ligada ao Imperium.
#
# TOA
# - SIM - contem captura, contexto, importacao ou evidencia vinda do TOA.
#
# DOMINIUM COMPARTILHADO
# - Ponte entre os dois dominios; alterar com testes dos dois lados.
#
# Categoria deste arquivo: MISTO.
# Mapa completo: MAPA_DOMINIUM_IMPERIUM_TOA.md
# A ordem executavel abaixo foi preservada para evitar regressao.
# =============================================================================
import argparse
from adhesion_batch_engine import AdhesionEngine, AdhesionQueue, QueueError, ReviewRequired, RetryRead
from adhesion_batch_runtime import AdhesionRuntimeAdapter
from adhesion_technician_evidence import AdhesionTechnicianEvidence, matches_imported_unproductive_alias, verified_stock_alias_login
from desc_review_proxy import DescReviewProxy, ProxyError
import base64
import csv
import datetime as dt
import difflib
import hashlib
import hmac
import ipaddress
import json
import logging
import mimetypes
import os
import re
import secrets
import socket
import threading
import time
import unicodedata
import webbrowser
from collections import Counter
from dataclasses import dataclass, field, replace
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

from api_security import (
    LOCAL_RATE_LIMITER,
    SECURITY_HEADERS,
    rate_limit_for,
    redact_log_text,
    validate_local_request,
)
from auth_store import AuthError, AuthStore
from auto_improductive_close import (
    AutoImproductiveCloser,
    toa_activity_is_complete,
)
from bulk_orders import DEFAULT_SERVICE, build_bulk_preview
from close_report import CloseReportStore, stock_prepare_failure
from close_report_excel import (
    build_close_report_xlsx,
    format_equipment_readable,
    format_materials_readable,
)
from datasnap_client import DataSnapError, load_credentials
from disconnect_automation import DisconnectAutomation
from edge_voice import EDGE_VOICE, EdgeVoiceError
from imperium_http_api import (
    ImperiumHTTPClient,
    ImperiumHTTPError,
    ImperiumHTTPUncertainError,
)
from imperium_api import (
    CAPTURED_CONTROLLER_ID,
    CloseCode,
    CloseCodeUnavailableError,
    CloseConfirmationUncertainError,
    CloseStateConflictError,
    CloseStateIndeterminateError,
    ImperiumAPI,
    MaterialTransferUncertainError,
    Order,
)
from imperium_operation_gate import FairOperationGate
from adhesion_rules import imperium_code, service_role
from official_close import build_manual_official_plan, is_code_only_adhesion_service
from operation_scope import (
    ImportScope,
    OSIdentity,
    OSSnapshot,
    OperationBlocked,
    OperationCoordinator,
    PlannedClose,
    ProjectIdentity,
    validate_payload_scope,
)
from operations_intelligence import (
    HealthCheckService,
    audit_serial_assignments,
    build_intelligence_snapshot,
    render_daily_pdf,
)
from operational_store import OperationalStore
from quality_control import get_quality_control_store
from serialized_transfer import SerializedTransferUncertainError
from stock_pdf import build_stock_pdf, safe_pdf_filename
from technician_directory import TechnicianDirectory, normalize as normalize_technician
from toa_datalake_store import TOADatalakeStore
from toa_import_diagnostics import import_issue_counts
from toa_automation import (
    BUCKET_COLLECTION_TIMES,
    TOAAutomation,
    TOAExistingSessionExporter,
)
from toa_capture_panel import TOACaptureCatalog
from toa_context import PROFILE_ROUTES, TOAContextIndex
from toa_connector import TOAConnector
from toa_contract_registry import TOAContractRegistry
from toa_agenda import parse_agenda
from toa_import import (
    parse_toa_csv,
    parse_toa_timeline_activities,
    unpack_toa_content,
)
from toa_inventory import parse_toa_clipboard
from toa_secondary_session import TOASecondaryBusyError, TOASecondarySession
from toa_local_collector import TOALocalCollector
from toa_bridge_server import ToaBridgeServer


ROOT = Path(__file__).resolve().parent
PROJECT_IDENTITY = ProjectIdentity.load(ROOT)
STATIC_ROOT = ROOT / "static"
LOG_ROOT = ROOT / "logs"
LOG_ROOT.mkdir(parents=True, exist_ok=True)
TECHNICIANS = TechnicianDirectory(ROOT / "config" / "technicians.json")
ADHESION_TECHNICIAN_EVIDENCE = AdhesionTechnicianEvidence()
TOA_CONTEXT = TOAContextIndex(ROOT, TECHNICIANS.resolve)
TOA_CAPTURE_CATALOG = TOACaptureCatalog(ROOT)
TOA_CONTRACTS = TOAContractRegistry(ROOT / "config" / "toa_contract_registry.json")
TOA_LIVE_TECHNICIAN_LOCK = threading.RLock()
TOA_LIVE_TECHNICIANS: dict[tuple[str, str, str], dict] = {}
TOA_LIVE_TECHNICIAN_TTL_SECONDS = 30 * 60
OPERATIONAL_STORE = OperationalStore(
    ROOT / "data" / "dominium_operacional.sqlite3",
    ROOT / "data" / "dominium_operacional.json",
)
DATABASE_URL = os.environ.get("DOMINIUM_DATABASE_URL", "").strip()
AUTH_BACKEND = os.environ.get("DOMINIUM_AUTH_BACKEND", "").strip().lower()
if not AUTH_BACKEND:
    AUTH_BACKEND = "postgres" if DATABASE_URL else "sqlite"
if AUTH_BACKEND == "supabase":
    from supabase_auth_store import SupabaseAuthStore

    AUTH_STORE = SupabaseAuthStore.from_environment()
elif AUTH_BACKEND in {"postgres", "postgresql"}:
    if not DATABASE_URL:
        raise RuntimeError("DOMINIUM_DATABASE_URL e obrigatoria para o backend PostgreSQL")
    from auth_store_postgres import PostgresAuthStore

    AUTH_STORE = PostgresAuthStore(DATABASE_URL)
elif AUTH_BACKEND == "sqlite":
    AUTH_STORE = AuthStore(ROOT / "data" / "dominium_auth.sqlite3")
else:
    raise RuntimeError(f"DOMINIUM_AUTH_BACKEND invalido: {AUTH_BACKEND}")


def _env_enabled(name: str, *, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _web_mode_enabled() -> bool:
    return _env_enabled("DOMINIUM_WEB_MODE")


def _trusted_proxy_context(headers, peer: str) -> tuple[bool, str]:
    if not (_web_mode_enabled() and _env_enabled("DOMINIUM_TRUST_PROXY_HEADERS")):
        return False, peer
    expected_token = os.environ.get("DOMINIUM_PROXY_TOKEN", "").strip()
    supplied_token = str(headers.get("X-Dominium-Proxy-Token", "")).strip()
    if (
        not expected_token
        or not supplied_token
        or not hmac.compare_digest(supplied_token, expected_token)
    ):
        return False, peer
    forwarded_proto = str(headers.get("X-Forwarded-Proto", "")).split(",", 1)[0].strip().lower()
    if forwarded_proto != "https":
        return False, peer
    forwarded_for = str(headers.get("X-Forwarded-For", "")).split(",", 1)[0].strip()
    try:
        client = str(ipaddress.ip_address(forwarded_for))
    except ValueError:
        return False, peer
    return True, client


def _strong_runtime_secret(value: object) -> bool:
    secret = str(value or "").strip()
    upper = secret.upper()
    placeholders = ("COLOQUE_", "CHANGE_ME", "CHANGEME", "EXAMPLE", "PLACEHOLDER")
    return (
        len(secret) >= 32
        and len(set(secret)) >= 8
        and not any(marker in upper for marker in placeholders)
    )


def _validate_web_security_config(host: str) -> None:
    if not _web_mode_enabled():
        return
    if not _env_enabled("DOMINIUM_HTTPS"):
        raise SystemExit("DOMINIUM_HTTPS=1 e obrigatorio no modo web.")
    public_origin = os.environ.get("DOMINIUM_PUBLIC_ORIGIN", "").strip()
    parsed = urlparse(public_origin)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise SystemExit("DOMINIUM_PUBLIC_ORIGIN deve ser uma origem HTTPS valida.")
    remote_bind = host not in {"127.0.0.1", "localhost", "::1"}
    if remote_bind and not _env_enabled("DOMINIUM_TRUST_PROXY_HEADERS"):
        raise SystemExit(
            "DOMINIUM_TRUST_PROXY_HEADERS=1 e obrigatorio para bind web remoto."
        )
    if _env_enabled("DOMINIUM_TRUST_PROXY_HEADERS"):
        proxy_token = os.environ.get("DOMINIUM_PROXY_TOKEN", "").strip()
        if not _strong_runtime_secret(proxy_token):
            raise SystemExit(
                "DOMINIUM_PROXY_TOKEN deve ser um segredo aleatorio forte de pelo menos 32 caracteres."
            )


def _registration_enabled() -> bool:
    return _env_enabled(
        "DOMINIUM_ALLOW_REGISTRATION",
        default=not _web_mode_enabled(),
    )


def _bootstrap_enabled() -> bool:
    return _env_enabled(
        "DOMINIUM_ALLOW_WEB_BOOTSTRAP",
        default=not _web_mode_enabled(),
    )


def _auth_public_state() -> dict[str, bool]:
    bootstrap_required = not AUTH_STORE.has_users()
    return {
        "bootstrap_required": bootstrap_required,
        "bootstrap_allowed": bootstrap_required and _bootstrap_enabled(),
        "registration_enabled": _registration_enabled(),
    }
TOA_DATALAKE = TOADatalakeStore(ROOT / "data" / "toa_datalake.sqlite3")
DISCONNECT_AUTOMATION = DisconnectAutomation(
    ROOT / "config" / "disconnect_automation_state.json"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
LOGGER = logging.getLogger("imperium")


def _repair_catalog_text(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def _load_official_close_codes() -> dict[str, CloseCode]:
    path = (
        ROOT
        / "config"
        / "official_close_code_catalog"
        / "Tabela_codigo_baixa0711.catalog.json"
    )
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOGGER.warning("Catalogo oficial de codigos indisponivel: %s", exc)
        return {}

    definitions: dict[str, CloseCode] = {}
    for entry in document.get("entries", []):
        if not isinstance(entry, dict) or entry.get("status") != "valid":
            continue
        code = str(entry.get("code") or "").strip()
        description = _repair_catalog_text(entry.get("description"))
        if not re.fullmatch(r"\d{3}", code) or not description:
            continue
        category = _repair_catalog_text(entry.get("category"))
        definitions[code] = CloseCode(
            code=code,
            wire_code=code,
            description=description,
            id_code=0,
            suffixes=(),
            productive=normalize_technician(category) != "IMPRODUTIVOS",
        )
    return definitions


OFFICIAL_CLOSE_CODES = _load_official_close_codes()


def _resolve_close_definition(
    profile: "ProfileRuntime",
    code: str,
    transport: str,
) -> CloseCode:
    if code == "410":
        raise ValueError("Codigo 410 exclusivo do TOA. O Imperium nao recebe essa baixa.")
    try:
        return profile.api.close_code(code)
    except ValueError:
        if transport == "official_http" and code in OFFICIAL_CLOSE_CODES:
            return OFFICIAL_CLOSE_CODES[code]
        raise


def _merged_close_code_metadata(profile: "ProfileRuntime") -> list[dict]:
    definitions = {
        code: definition.to_dict()
        for code, definition in OFFICIAL_CLOSE_CODES.items()
    }
    for definition in profile.api.close_codes.values():
        definitions[definition.code] = definition.to_dict()
    definitions.pop("410", None)

    def sort_key(item: dict) -> tuple[int, str]:
        code = str(item.get("code") or "")
        return (int(code) if code.isdigit() else 999999, code)

    return sorted(definitions.values(), key=sort_key)


TOA_LIVE = TOASecondarySession(ROOT, logger=LOGGER)
TOA_CONNECTOR = TOAConnector(ROOT, TOA_LIVE)
TOA_LOCAL_COLLECTOR: TOALocalCollector | None = None
TOA_BRIDGE_SERVER: ToaBridgeServer | None = None
if __name__ == "__main__":
    FILE_HANDLER = logging.FileHandler(
        LOG_ROOT / "painel.log",
        encoding="utf-8",
    )
    FILE_HANDLER.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    LOGGER.addHandler(FILE_HANDLER)


class InstallerMismatchUnresolvedError(ValueError):
    code = "installer_mismatch_unresolved"


class InstallerReassignmentFailedError(ValueError):
    code = "installer_reassignment_failed"


class InstallerReassignmentUnconfirmedError(ValueError):
    code = "installer_reassignment_unconfirmed"


@dataclass
class ProfileRuntime:
    key: str
    label: str
    port: int
    controller_id: int | None
    log_root: Path
    api: ImperiumAPI = field(init=False)
    order_cache: dict[int, Order] = field(default_factory=dict)
    installer_overrides: dict[int, str] = field(default_factory=dict)
    cache_date: dt.date | None = None
    cache_generation: int = 0
    cache_lock: threading.RLock = field(default_factory=threading.RLock)
    failure_date: dt.date = field(default_factory=dt.date.today)
    failure_cache: dict[int, dict] = field(default_factory=dict)
    failure_lock: threading.RLock = field(default_factory=threading.RLock)
    close_report: CloseReportStore = field(init=False)
    operations: OperationCoordinator = field(init=False)
    _stock_technicians_cache: tuple[float, list[dict]] | None = None

    def __post_init__(self) -> None:
        self.log_root.mkdir(parents=True, exist_ok=True)
        self.api = ImperiumAPI(
            ROOT,
            port=self.port,
            company=self.label,
            profile_key=self.key,
            controller_id=self.controller_id or CAPTURED_CONTROLLER_ID,
            expected_username="DOMINIUM",
            log_root=self.log_root,
        )
        self.close_report = CloseReportStore(self.log_root, self.key)
        self.operations = OperationCoordinator(PROJECT_IDENTITY)

    @property
    def close_enabled(self) -> bool:
        return self.controller_id is not None

    @property
    def material_writeoff_enabled(self) -> bool:
        # The captured correction packet is validated only for Natal.
        return self.key == "natal" and self.close_enabled

    @property
    def native_creation_enabled(self) -> bool:
        return self.close_enabled and self.api.native_creation_enabled

    @property
    def installer_change_enabled(self) -> bool:
        return self.close_enabled and self.api.installer_change_enabled

    @property
    def serialized_transfer_enabled(self) -> bool:
        return self.close_enabled and self.api.serialized_transfer_enabled

    @property
    def official_close_enabled(self) -> bool:
        credentials_path = ROOT / "config" / "imperium_http_credentials.dat"
        if not credentials_path.is_file():
            return False
        try:
            load_credentials(credentials_path)
        except (DataSnapError, OSError, ValueError, UnicodeError):
            return False
        return True

    def public_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "project": PROJECT_IDENTITY.to_dict(),
            "close_enabled": self.close_enabled,
            "material_writeoff_enabled": self.material_writeoff_enabled,
            "native_creation_enabled": self.native_creation_enabled,
            "installer_change_enabled": self.installer_change_enabled,
            "serialized_transfer_enabled": self.serialized_transfer_enabled,
            "official_close_enabled": self.official_close_enabled,
            "native_creation_services": self.api.native_creation_services(),
        }


PROFILE_SPECS = (
    ("natal", "NATAL / PARNAMIRIM", 212, 362032, LOG_ROOT),
    ("fortaleza", "FORTALEZA", 596, 90321, LOG_ROOT / "fortaleza"),
    ("mossoro", "MOSSORÓ", 579, 22722, LOG_ROOT / "mossoro"),
    ("recife", "RECIFE", 599, 15787, LOG_ROOT / "recife"),
)
PROFILES = {
    key: ProfileRuntime(key, label, port, controller_id, log_root)
    for key, label, port, controller_id, log_root in PROFILE_SPECS
}
HEALTH_CHECK = HealthCheckService()
DEFAULT_PROFILE = "natal"
OPERATION_GATE = FairOperationGate()
# Admission of a backend batch and a legacy/manual close must be serialized
# per profile, not merely checked against independent snapshots.
ADHESION_ADMISSION = {key: threading.RLock() for key in PROFILES}


def _adhesion_mode(profile):
    if not _env_enabled("DOMINIUM_ADHESION_BACKEND_ENABLED"):
        return "legacy"
    selected = {p.strip() for p in os.getenv("DOMINIUM_ADHESION_BACKEND_PROFILES", "").split(",")}
    if profile not in {"natal", "recife", "fortaleza"} or profile not in selected:
        return "legacy"
    writes = {p.strip() for p in os.getenv("DOMINIUM_ADHESION_BACKEND_WRITE_PROFILES", "").split(",")}
    return "live" if profile in writes else "shadow"


def _adhesion_live_limit(profile):
    expanded = {p.strip() for p in os.getenv("DOMINIUM_ADHESION_BACKEND_BATCH_PROFILES", "").split(",")}
    return 300 if _adhesion_mode(profile) != "live" or profile in expanded else 1


def _adhesion_route(method, path, query):
    if not re.fullmatch(r"profile=(natal|recife|fortaleza)", query):
        return False
    if method == "GET":
        return bool(re.fullmatch(r"/api/adhesion-jobs(?:/[a-f0-9]{32})?", path))
    if method == "POST":
        return bool(re.fullmatch(r"/api/adhesion-jobs(?:/[a-f0-9]{32}/(?:pause|resume|cancel|recheck))?", path))
    return False
IMPORT_AUDIT_LOCK = threading.Lock()
MATERIAL_ASSIGNMENT_LOCK = threading.Lock()
WRITE_OFF_REQUESTS_LOCK = threading.Lock()
WRITE_OFF_REQUESTS: dict[tuple[str, str], dict] = {}
WRITE_OFF_UNCERTAIN: dict[tuple[str, int, tuple[int, ...]], str] = {}
BULK_CREATE_REQUESTS_LOCK = threading.Lock()
BULK_CREATE_REQUESTS: dict[tuple[str, str], dict] = {}
INSTALLER_CHANGE_REQUESTS_LOCK = threading.Lock()
INSTALLER_CHANGE_REQUESTS: dict[tuple[str, str], dict] = {}
SERIAL_TRANSFER_LOCK = threading.Lock()
SERIAL_TRANSFER_PREVIEWS: dict[tuple[str, str], dict] = {}
SERIAL_TRANSFER_REQUESTS: dict[tuple[str, str], dict] = {}
SERIAL_TRANSFER_PREVIEW_TTL = 10 * 60
OFFICIAL_HTTP_CREDENTIALS = ROOT / "config" / "imperium_http_credentials.dat"
OFFICIAL_HTTP_LOCK = threading.RLock()
OFFICIAL_HTTP_CLIENTS: dict[str, ImperiumHTTPClient] = {}
CLOSE_CONFIRM_LOCK = threading.RLock()
CLOSE_CONFIRM_RUNNING: set[tuple[str, str]] = set()
IMPORT_TARGETS = (
    {
        "key": "rn",
        "label": "RN",
        "profile": "natal",
        "description": "Natal e Parnamirim",
        "routes": ("NTL", "PWM"),
    },
    {
        "key": "ftz",
        "label": "FTZ",
        "profile": "fortaleza",
        "description": "Rota Fortaleza",
        "routes": ("FTZ",),
    },
    {
        "key": "jcr",
        "label": "JCR",
        "profile": "recife",
        "description": "Rota Recife",
        "routes": ("JCR",),
    },
    {
        "key": "mro",
        "label": "MRO",
        "profile": "mossoro",
        "description": "Rota Mossoro",
        "routes": ("MRO",),
    },
)
IMPORT_TARGET_BY_KEY = {target["key"]: target for target in IMPORT_TARGETS}


# =============================================================================
# TOA -> IMPERIUM | PREVIA, ESCOPO E PREPARACAO DA IMPORTACAO DE O.S.
# =============================================================================
def _scoped_import_preview(
    content: bytes,
    filename: str,
    profile: ProfileRuntime,
    *,
    batch_id: str = "",
):
    content, filename = unpack_toa_content(content, filename)
    scope = ImportScope.from_source(filename, content, batch_id=batch_id)
    scope.validate_target(profile.key, scope.expected_city)
    preview = TECHNICIANS.enrich_preview(parse_toa_csv(content, filename))
    # A origem do bucket define a praca operacional. A cidade presente na OS
    # descreve o endereco da atividade e pode legitimamente divergir da praca
    # (por exemplo, retirada em outro municipio). Portanto, uma OS nunca deve
    # ser descartada apenas por order.city se veio de um bucket DMV valido
    # para o perfil selecionado.
    cross_city_orders: list[object] = []
    for order in preview.orders:
        try:
            scope.validate_target(profile.key, order.city)
        except OperationBlocked as exc:
            if exc.blockers == ("city_scope_mismatch",):
                cross_city_orders.append(order)
                continue
            raise

    if cross_city_orders:
        LOGGER.info(
            "[%s] Importacao %s: %s OS com cidade divergente preservadas "
            "porque a origem do bucket (%s) define a praca",
            profile.label,
            filename,
            len(cross_city_orders),
            scope.import_origin,
        )

    return replace(
        preview,
        orders=tuple(preview.orders),
        import_scope=scope,
        scope_exclusions=tuple(preview.scope_exclusions),
    )


def _parse_import_request(
    body: dict,
    *,
    require_approval: bool = False,
) -> tuple[dict, ProfileRuntime, object]:
    target_key = str(body.get("target", "")).strip().lower()
    target = IMPORT_TARGET_BY_KEY.get(target_key)
    if target is None:
        raise ValueError("Destino de importacao invalido")
    profile = PROFILES[target["profile"]]
    filename = Path(str(body.get("filename", "atividades.csv"))).name
    if not (filename.lower().endswith(".csv") or filename.lower().endswith(".zip")):
        raise ValueError("Selecione um arquivo CSV ou ZIP exportado pelo TOA")
    encoded = str(body.get("content_base64", ""))
    try:
        content = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("O conteudo do arquivo e invalido") from exc
    preview = _scoped_import_preview(
        content,
        filename,
        profile,
        batch_id=str(body.get("batch_id", "")).strip(),
    )
    scope = preview.import_scope
    if scope is None:
        raise OperationBlocked(("shared_state_contamination",))
    if require_approval:
        if str(body.get("approved_source_hash", "")).strip() != scope.source_hash:
            raise OperationBlocked(("source_file_changed",))
        if str(body.get("approved_batch_id", "")).strip() != scope.batch_id:
            raise OperationBlocked(("shared_state_contamination",))
    only_os_numbers = body.get("only_os_numbers")
    if only_os_numbers is not None:
        if not isinstance(only_os_numbers, list) or not only_os_numbers:
            raise ValueError("A lista de OS para reprocessar e invalida")
        requested = {
            str(value).strip() for value in only_os_numbers if str(value).strip()
        }
        available = {order.os_number for order in preview.orders}
        if not requested or not requested <= available:
            raise ValueError("Uma OS solicitada nao pertence a este CSV")
        preview = replace(
            preview,
            orders=tuple(
                order for order in preview.orders if order.os_number in requested
            ),
        )
    return target, profile, preview


MONITOR_SNAPSHOT_ROOT = LOG_ROOT / "monitor-snapshots"
MONITOR_SNAPSHOT_ROOT.mkdir(parents=True, exist_ok=True)
MONITOR_SNAPSHOT_LOCK = threading.RLock()


# =============================================================================
# TOA | SNAPSHOTS, DATALAKE E MONITORAMENTO OPERACIONAL
# =============================================================================
def _monitor_snapshot_path(profile: ProfileRuntime) -> Path:
    return MONITOR_SNAPSHOT_ROOT / f"{profile.key}.json"


def _monitor_order_dict(order, source_file: str = "") -> dict:
    """Keep only operational TOA fields required by the monitor."""
    technician = order.technician_name or order.technician
    service = order.service_name or order.activity_type or order.os_type
    return {
        "id_os": f"{order.activity_id or order.work_order}:{order.os_number}",
        "num_os": order.os_number,
        "contract": order.contract,
        "service": service,
        "toa_status": order.activity_status,
        "toa_os_status": order.os_status,
        "technician": technician,
        "technician_login": order.technician_login or order.technician,
        "city": order.city,
        "district": order.district,
        "node": order.node,
        "close_code": order.close_code,
        "date": order.date,
        "time_window": order.time_window,
        "service_window": order.service_window,
        "started_at": order.started_at,
        "ended_at": order.ended_at,
        "start_end": order.start_end,
        "sla_start": order.sla_start,
        "sla_end": order.sla_end,
        "duration": order.duration,
        "travel_time": order.travel_time,
        "assignment_time": order.assignment_time,
        "reservation_time": order.reservation_time,
        "activity_type": order.activity_type,
        "work_area": order.work_area,
        "coordinate_x": order.coordinate_x,
        "coordinate_y": order.coordinate_y,
        "activity_id": order.activity_id,
        "read_only": True,
        "source": "monitor_csv",
        "source_file": source_file,
    }


def _monitor_timeline_dict(activity, source_file: str = "") -> dict:
    technician = TECHNICIANS.resolve(activity.technician)
    technician_name = technician["name"] if technician else activity.technician
    timeline_id = (
        f"timeline:{source_file}:{activity.technician}:{activity.source_row}"
    )
    return {
        "id_os": timeline_id,
        "num_os": "",
        "contract": "",
        "service": activity.label,
        "toa_status": activity.activity_status,
        "technician": technician_name,
        "technician_login": activity.technician,
        "date": activity.date,
        "time_window": activity.time_window,
        "service_window": activity.service_window,
        "started_at": activity.started_at,
        "ended_at": activity.ended_at,
        "start_end": activity.start_end,
        "duration": activity.duration,
        "travel_time": "00:00",
        "activity_id": timeline_id,
        "auxiliary_type": "meal",
        "is_auxiliary": True,
        "read_only": True,
        "source": "monitor_csv",
        "source_file": source_file,
    }


def _monitor_profile_for_source(filename: str, content: bytes) -> ProfileRuntime:
    """Resolve the read-only Monitor destination from the official TOA filename."""
    scope = ImportScope.from_source(Path(filename).name, content)
    try:
        return PROFILES[scope.expected_profile_key]
    except KeyError as exc:
        raise OperationBlocked(("profile_scope_mismatch",)) from exc


def _monitor_order_key(order: dict) -> tuple[str, ...]:
    activity_id = str(order.get("activity_id", "")).strip().upper()
    common = (
        str(order.get("num_os", "")).strip().upper(),
        str(order.get("technician_login", "")).strip().upper(),
        str(order.get("contract", "")).strip().upper(),
        str(order.get("city", "")).strip().upper(),
    )
    if activity_id:
        return ("activity", activity_id, *common)
    return (
        "fallback",
        *common,
        str(order.get("date", "")).strip().upper(),
        str(order.get("service", "")).strip().upper(),
    )


def _monitor_timeline_key(activity: dict) -> tuple[str, ...]:
    return tuple(
        str(activity.get(field, "")).strip().upper()
        for field in (
            "technician_login",
            "date",
            "started_at",
            "ended_at",
            "service",
            "toa_status",
        )
    )


def _build_monitor_snapshot_batch(
    profile: ProfileRuntime,
    sources: list[tuple[str, bytes]] | tuple[tuple[str, bytes], ...],
    *,
    persist: bool = True,
) -> dict:
    if not sources:
        raise ValueError("Selecione ao menos um arquivo CSV exportado pelo TOA")

    source_files: list[str] = []
    source_rows = 0
    excluded_count = 0
    order_index: dict[tuple[str, ...], dict] = {}
    timeline_index: dict[tuple[str, ...], dict] = {}

    for filename, content in sources:
        content, safe_filename = unpack_toa_content(content, Path(filename).name)
        if not safe_filename.lower().endswith(".csv"):
            raise ValueError("Selecione apenas arquivos CSV ou ZIP exportados pelo TOA")
        if safe_filename not in source_files:
            source_files.append(safe_filename)
        preview = _scoped_import_preview(content, safe_filename, profile)
        source_rows += preview.source_rows
        excluded_count += len(preview.scope_exclusions)
        for parsed_order in preview.orders:
            order = _monitor_order_dict(parsed_order, safe_filename)
            order_index[_monitor_order_key(order)] = order

        allowed_technicians = {
            str(order.technician or order.technician_login).strip().upper()
            for order in preview.orders
            if str(order.technician or order.technician_login).strip()
        }
        for parsed_activity in parse_toa_timeline_activities(content):
            if parsed_activity.technician.strip().upper() not in allowed_technicians:
                continue
            activity = _monitor_timeline_dict(parsed_activity, safe_filename)
            timeline_index[_monitor_timeline_key(activity)] = activity

    orders = list(order_index.values())
    timeline_activities = list(timeline_index.values())
    assignments_by_os: dict[str, list[dict]] = {}
    for order in orders:
        os_number = str(order.get("num_os", "")).strip()
        if os_number:
            assignments_by_os.setdefault(os_number, []).append(order)
    reallocation_count = sum(
        1
        for assignments in assignments_by_os.values()
        if len({
            str(item.get("technician_login", "")).strip().upper()
            for item in assignments
            if str(item.get("technician_login", "")).strip()
        }) > 1
        and any(
            normalize_technician(item.get("toa_status")) == "SUSPENSO"
            for item in assignments
        )
    )
    activity_keys = {
        str(order.get("activity_id") or order.get("id_os")) for order in orders
    }
    statuses = Counter(
        str(order.get("toa_status", "")).strip() for order in orders
        if str(order.get("toa_status", "")).strip()
    )
    dates = Counter(
        str(order.get("date", "")).strip() for order in orders
        if str(order.get("date", "")).strip()
    )
    snapshot = {
        "schema_version": 2,
        "profile": profile.key,
        "filename": source_files[0] if len(source_files) == 1 else f"{len(source_files)} arquivos TOA",
        "source_files": source_files,
        "uploaded_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_rows": source_rows,
        "order_count": len(assignments_by_os),
        "assignment_count": len(orders),
        "historical_assignment_count": len(orders) - len(assignments_by_os),
        "reallocation_count": reallocation_count,
        "suspended_activity_count": len({
            str(order.get("activity_id") or order.get("id_os"))
            for order in orders
            if normalize_technician(order.get("toa_status")) == "SUSPENSO"
        }),
        "activity_count": len(activity_keys),
        "timeline_activity_count": len(timeline_activities),
        "statuses": dict(sorted(statuses.items())),
        "dates": dict(sorted(dates.items())),
        "excluded_count": excluded_count,
        "orders": orders,
        "timeline_activities": timeline_activities,
    }
    if persist:
        _persist_monitor_snapshot(profile, snapshot)
    return snapshot


def _persist_monitor_snapshot(profile: ProfileRuntime, snapshot: dict) -> None:
    path = _monitor_snapshot_path(profile)
    temporary = path.with_suffix(".tmp")
    with MONITOR_SNAPSHOT_LOCK:
        temporary.write_text(
            json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        temporary.replace(path)
    LOGGER.info(
        "[%s] Monitor atualizado por CSV: %s OS unicas, %s alocacoes, %s atividades + %s blocos de apoio (%s)",
        profile.label,
        snapshot["order_count"],
        snapshot["assignment_count"],
        snapshot["activity_count"],
        snapshot["timeline_activity_count"],
        ", ".join(snapshot.get("source_files", [])),
    )
    try:
        OPERATIONAL_STORE.ingest_monitor_snapshot(profile.key, snapshot)
    except Exception:
        LOGGER.exception("[%s] Falha ao atualizar a base operacional", profile.label)


def _record_operational_orders(profile: ProfileRuntime, rows: list[dict]) -> None:
    try:
        OPERATIONAL_STORE.ingest_imperium_orders(profile.key, rows)
    except Exception:
        LOGGER.exception("[%s] Falha ao registrar ordens na base operacional", profile.label)


def _record_operational_toa_capture(
    profile: ProfileRuntime,
    result: dict,
) -> None:
    capture_file = str(result.get("capture_file") or "").strip()
    if not capture_file:
        return
    path = (ROOT / capture_file).resolve()
    try:
        path.relative_to((ROOT / "logs" / "toa-captures").resolve())
        payload = json.loads(path.read_text(encoding="utf-8"))
        OPERATIONAL_STORE.ingest_toa_capture(
            profile.key,
            payload,
            source="toa_live",
        )
    except Exception:
        LOGGER.exception(
            "[%s] Falha ao registrar captura TOA na base operacional",
            profile.label,
        )


def _record_live_technician_evidence(
    profile: ProfileRuntime,
    result: dict,
) -> None:
    """Keep short-lived, server-side evidence from an authenticated TOA lookup.

    The browser never becomes the source of truth for the technician login.  We
    bind the login returned by TOA to the exact contract + OS task so the
    official Imperium request can reuse it even when today's CSV was not
    exported yet.
    """
    now = time.time()
    records: dict[tuple[str, str, str], dict] = {}
    for capture in result.get("results") or ():
        if not isinstance(capture, dict):
            continue
        contract = "".join(re.findall(r"\d", str(capture.get("contract") or "")))
        technician = capture.get("assigned_technician")
        technician = technician if isinstance(technician, dict) else {}
        login = str(
            technician.get("external_id") or technician.get("login") or ""
        ).strip().upper()
        name = str(technician.get("name") or "").strip()
        activity_id = str(capture.get("aid") or capture.get("activity_id") or "").strip()
        route_value = capture.get("route_provider")
        route_value = route_value if isinstance(route_value, dict) else {}
        route = str(
            route_value.get("name")
            or route_value.get("external_id")
            or capture.get("route")
            or ""
        ).strip().upper()
        allowed_routes = PROFILE_ROUTES.get(profile.key, ())
        route_allowed = any(
            route == prefix or route.startswith(f"{prefix}-")
            for prefix in allowed_routes
        )
        if (
            not contract
            or not activity_id
            or not re.fullmatch(r"Z\d+", login)
            or not name
            or not route_allowed
        ):
            continue
        for task in capture.get("tasks") or ():
            if not isinstance(task, dict):
                continue
            os_number = "".join(re.findall(
                r"\d",
                str(task.get("os_number") or task.get("num_os") or ""),
            ))
            if not os_number:
                continue
            key = (profile.key, contract, os_number)
            records[key] = {
                "profile_key": profile.key,
                "contract": contract,
                "os_number": os_number,
                "activity_id": activity_id,
                "technician_login": login,
                "technician_name": name,
                "route": route,
                "captured_at": now,
            }
    if not records:
        return
    with TOA_LIVE_TECHNICIAN_LOCK:
        expired_before = now - TOA_LIVE_TECHNICIAN_TTL_SECONDS
        for key, evidence in list(TOA_LIVE_TECHNICIANS.items()):
            if float(evidence.get("captured_at") or 0) < expired_before:
                TOA_LIVE_TECHNICIANS.pop(key, None)
        TOA_LIVE_TECHNICIANS.update(records)


def _live_technician_evidence(
    profile: ProfileRuntime,
    order: Order,
) -> dict | None:
    key = (str(getattr(profile, "key", "")), order.contract, order.num_os)
    now = time.time()
    with TOA_LIVE_TECHNICIAN_LOCK:
        evidence = TOA_LIVE_TECHNICIANS.get(key)
        if evidence is None:
            return None
        if now - float(evidence.get("captured_at") or 0) > TOA_LIVE_TECHNICIAN_TTL_SECONDS:
            TOA_LIVE_TECHNICIANS.pop(key, None)
            return None
        return dict(evidence)


def _sync_operational_close_reports() -> None:
    for profile in PROFILES.values():
        try:
            records = profile.close_report.list(dt.date.today())
            OPERATIONAL_STORE.ingest_close_attempts(profile.key, records)
        except Exception:
            LOGGER.exception(
                "[%s] Falha ao sincronizar baixas na base operacional",
                profile.label,
            )


def _bootstrap_operational_store() -> None:
    _sync_operational_close_reports()
    capture_root = ROOT / "logs" / "toa-captures" / "live"
    try:
        registry_records = TOA_CONTRACTS.public_state().get("records", [])
        captures = sorted(
            capture_root.glob("*/*.json"),
            key=lambda path: path.stat().st_mtime,
        )[-1000:]
        for path in captures:
            if not path.name.startswith("toa-live-"):
                continue
            payload = json.loads(path.read_text(encoding="utf-8"))
            contracts = {
                str(item.get("contract") or "").strip()
                for item in payload.get("os_list") or []
                if isinstance(item, dict)
            }
            profile_key = "natal"
            for contract in contracts:
                match = next(
                    (
                        record for record in registry_records
                        if record.get("contract") == contract
                    ),
                    None,
                )
                if match and match.get("profile") in PROFILES:
                    profile_key = str(match["profile"])
                    break
            OPERATIONAL_STORE.ingest_toa_capture(
                profile_key,
                payload,
                source="toa_capture_archive",
                export=False,
            )
        OPERATIONAL_STORE.export_json()
    except Exception:
        LOGGER.exception("Falha ao reconstruir a base operacional local")


def _sync_datalake_to_operational(payload: dict) -> None:
    """Projeta o espelho incremental na Base operacional já exibida no painel."""
    explicit_profile = str(payload.get("profile") or "").strip().lower()
    feed = TOA_DATALAKE.feed(profile=explicit_profile)
    grouped: dict[str, list[dict]] = {}
    for row in feed.get("orders") or []:
        profile = str(row.get("profile") or explicit_profile or "other").strip().lower()
        grouped.setdefault(profile, []).append(row)
    for profile, rows in grouped.items():
        OPERATIONAL_STORE.ingest_monitor_snapshot(
            profile,
            {"orders": rows, "uploaded_at": feed.get("loadedAt")},
        )

    for raw in payload.get("details") or payload.get("detalhes") or []:
        if not isinstance(raw, dict):
            continue
        identifier = "".join(re.findall(
            r"\d",
            str(raw.get("contract") or raw.get("contrato") or raw.get("activity_id")
                or raw.get("atividade_id") or raw.get("id") or ""),
        ))
        if not identifier:
            continue
        record = TOA_DATALAKE.record(identifier)
        inventory: list[dict] = []
        pool_by_category = {
            "installed": "install", "removed": "remove",
            "customer": "customer", "material": "material",
        }
        for category, items in (record.get("inventory") or {}).items():
            for item in items or []:
                normalized = dict(item)
                normalized["pool"] = pool_by_category.get(category, category)
                if category == "material":
                    normalized["kind"] = "material"
                    normalized["material_code"] = normalized.get("code")
                inventory.append(normalized)
        orders_by_activity: dict[str, list[dict]] = {}
        for order in record.get("orders") or []:
            orders_by_activity.setdefault(str(order.get("activity_id") or ""), []).append({
                "os_number": order.get("os_number"), "status": order.get("status"),
                "close_code": order.get("close_code"),
            })
        os_list = []
        for activity in record.get("activities") or []:
            activity_id = str(activity.get("activity_id") or "")
            os_list.append({
                "contract": activity.get("contract"), "aid": activity_id,
                "os": {
                    "activity": {
                        "aid": activity_id, "contract": activity.get("contract"),
                        "date": activity.get("scheduled_date"),
                        "work_type": activity.get("description") or activity.get("activity_type"),
                        "status": activity.get("status"),
                        "time_slot": activity.get("service_window"),
                        "start_time": activity.get("start_time"), "end_time": activity.get("end_time"),
                        "technician_id": activity.get("technician_id"),
                        "technician_external_id": activity.get("technician_login"),
                        "technician_name": activity.get("technician_name"),
                        "technician_observation": activity.get("observation"),
                        "city": activity.get("city"),
                    },
                    "tasks": orders_by_activity.get(activity_id, []),
                    "inventory": [item for item in inventory if str(item.get("activity_id") or "") == activity_id],
                },
            })
        if os_list:
            profile = str((record.get("activities") or [{}])[0].get("profile") or explicit_profile or "other")
            OPERATIONAL_STORE.ingest_toa_capture(
                profile, {"metadata": {"exportedAt": feed.get("loadedAt")}, "os_list": os_list},
                source="toa_datalake", export=False,
            )
    OPERATIONAL_STORE.export_json()


# Initialized after the projection callback exists, so the local collector can
# use the same SQLite and monitor pipeline as network/n8n ingestion.
TOA_LOCAL_COLLECTOR = TOALocalCollector(
    TOA_LIVE,
    TOA_DATALAKE,
    _sync_datalake_to_operational,
    logger=LOGGER,
    mirror_urls=[
        value.strip()
        for value in os.environ.get(
            "DOMINIUM_TV_INGEST_URL",
            "http://127.0.0.1:5173/api/toa-datalake/ingest",
        ).split(",")
        if value.strip()
    ],
)
TOA_BRIDGE_SERVER = ToaBridgeServer(TOA_DATALAKE, port=8787)


def _build_monitor_snapshot(profile: ProfileRuntime, content: bytes, filename: str) -> dict:
    return _build_monitor_snapshot_batch(profile, [(filename, content)])


def _decode_monitor_sources(body: dict) -> list[tuple[str, bytes]]:
    raw_files = body.get("files")
    if raw_files is None:
        raw_files = [body]
    if not isinstance(raw_files, list) or not raw_files or len(raw_files) > 40:
        raise ValueError("Selecione entre 1 e 40 arquivos CSV do TOA")

    sources: list[tuple[str, bytes]] = []
    for raw_file in raw_files:
        if not isinstance(raw_file, dict):
            raise ValueError("A lista de arquivos CSV e invalida")
        filename = Path(str(raw_file.get("filename", "atividades.csv"))).name
        encoded = str(raw_file.get("content_base64", ""))
        try:
            content = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"O conteudo de {filename} e invalido") from exc
        if not content:
            raise ValueError(f"O arquivo {filename} esta vazio")
        sources.append((filename, content))
    return sources


def _route_monitor_sources(
    sources: list[tuple[str, bytes]],
) -> dict[str, list[tuple[str, bytes]]]:
    grouped: dict[str, list[tuple[str, bytes]]] = {}
    for filename, content in sources:
        profile = _monitor_profile_for_source(filename, content)
        grouped.setdefault(profile.key, []).append((filename, content))
    return grouped


def _load_monitor_snapshot(profile: ProfileRuntime) -> dict | None:
    path = _monitor_snapshot_path(profile)
    try:
        with MONITOR_SNAPSHOT_LOCK:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    if not isinstance(snapshot, dict) or snapshot.get("profile") != profile.key:
        return None
    orders = snapshot.get("orders")
    if not isinstance(orders, list):
        return None
    return snapshot


def _clear_monitor_snapshot(profile: ProfileRuntime) -> bool:
    path = _monitor_snapshot_path(profile)
    with MONITOR_SNAPSHOT_LOCK:
        try:
            path.unlink()
            removed = True
        except FileNotFoundError:
            removed = False
    LOGGER.info("[%s] Retrato CSV do monitor removido", profile.label)
    return removed


def _failure_path(profile: ProfileRuntime, date: dt.date) -> Path:
    return profile.log_root / f"falhas-{date:%Y%m%d}.json"


def _load_failures(profile: ProfileRuntime, date: dt.date) -> dict[int, dict]:
    try:
        values = json.loads(
            _failure_path(profile, date).read_text(encoding="utf-8")
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}
    return {
        int(value["id_os"]): value
        for value in values
        if isinstance(value, dict) and str(value.get("id_os", "")).isdigit()
    }


for runtime in PROFILES.values():
    runtime.failure_cache = _load_failures(runtime, runtime.failure_date)


def _profile_from_query(query_string: str) -> ProfileRuntime:
    query = parse_qs(query_string)
    key = query.get("profile", [DEFAULT_PROFILE])[0].strip().lower()
    try:
        return PROFILES[key]
    except KeyError as exc:
        raise ValueError(f"Base do Imperium invalida: {key}") from exc


MANUAL_PROFILE_CITY_SCOPE = {
    "natal": "NATAL",
    "fortaleza": "FORTALEZA",
    "mossoro": "MOSSORO",
    "recife": "RECIFE",
}


def _historical_order_from_record(
    profile: ProfileRuntime,
    record: dict | None,
) -> Order | None:
    if not isinstance(record, dict):
        return None
    if str(record.get("source") or "").strip().lower() != "imperium":
        return None
    try:
        id_os = int(record.get("id_os") or 0)
    except (TypeError, ValueError):
        return None
    num_os = "".join(re.findall(r"\d", str(record.get("os_number") or "")))
    contract = "".join(re.findall(r"\d", str(record.get("contract") or "")))
    service_name = str(record.get("service") or "").strip()
    if id_os <= 0 or not num_os or not contract or not service_name:
        return None
    service_id = 0
    try:
        service = profile.api.native_order_protocol.service(service_name)
        service_id = int(service.id_service)
    except (AttributeError, ValueError):
        service_id = int(TOA_CONTRACTS.service_id(service_name) or 0)
    if service_id <= 0:
        return None
    return Order(
        id_os=id_os,
        num_os=num_os,
        contract=contract,
        id_service=service_id,
        service=service_name,
        status=str(record.get("imperium_status") or "EM CAMPO").strip() or "EM CAMPO",
    )


def _resolve_operational_order(
    profile: ProfileRuntime,
    id_os: int,
) -> tuple[Order | None, str, dict | None]:
    with profile.cache_lock:
        current = profile.order_cache.get(int(id_os))
    if current is not None:
        return current, "imperium_cache", None
    record = OPERATIONAL_STORE.order_by_id_os(
        profile.key,
        int(id_os),
        source="imperium",
    )
    historical = _historical_order_from_record(profile, record)
    if historical is None:
        return None, "", None
    return historical, "imperium_history", record


def _historical_manual_close_scope(
    profile: ProfileRuntime,
    order: Order,
    record: dict,
) -> dict:
    city_scope = MANUAL_PROFILE_CITY_SCOPE.get(profile.key)
    if not city_scope:
        raise OperationBlocked(("profile_scope_mismatch", "operation_blocked"))
    observed_at = str(record.get("updated_at") or "").strip()
    if not observed_at:
        raise OperationBlocked(("stale_snapshot", "operation_blocked"))
    state = {
        "project_id": PROJECT_IDENTITY.project_id,
        "source": "imperium_history_v1",
        "profile_key": profile.key,
        "city_scope": city_scope,
        "history_updated_at": observed_at,
        "id_os": order.id_os,
        "num_os": order.num_os,
        "contract": order.contract,
        "id_service": order.id_service,
        "service": order.service,
        "status": order.status,
    }
    encoded = json.dumps(
        state,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return {
        **state,
        "state_hash": hashlib.sha256(encoded).hexdigest(),
    }


def _manual_close_scope(
    profile: ProfileRuntime,
    order: Order,
    *,
    cache_date: dt.date | None = None,
    cache_generation: int | None = None,
) -> dict:
    """Bind a manual close to one exact row from the current Imperium cache."""
    city_scope = MANUAL_PROFILE_CITY_SCOPE.get(profile.key)
    if not city_scope:
        raise OperationBlocked(("profile_scope_mismatch", "operation_blocked"))
    effective_date = cache_date or profile.cache_date
    generation = (
        profile.cache_generation
        if cache_generation is None
        else cache_generation
    )
    if effective_date is None or generation <= 0:
        raise OperationBlocked(("stale_snapshot", "operation_blocked"))
    state = {
        "project_id": PROJECT_IDENTITY.project_id,
        "source": "imperium_cache_v1",
        "profile_key": profile.key,
        "city_scope": city_scope,
        "cache_date": effective_date.isoformat(),
        "cache_generation": generation,
        "id_os": order.id_os,
        "num_os": order.num_os,
        "contract": order.contract,
        "id_service": order.id_service,
        "service": order.service,
        "status": order.status,
    }
    encoded = json.dumps(
        state,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return {
        **state,
        "state_hash": hashlib.sha256(encoded).hexdigest(),
    }


def _validate_manual_close_operation(
    profile: ProfileRuntime,
    order: Order,
    body: dict,
) -> dict:
    scope = body.get("manual_scope")
    if not isinstance(scope, dict):
        raise OperationBlocked(("payload_scope_violation", "operation_blocked"))

    scope_source = str(scope.get("source") or "").strip()
    if scope_source == "imperium_history_v1":
        record = OPERATIONAL_STORE.order_by_id_os(
            profile.key,
            order.id_os,
            source="imperium",
        )
        historical = _historical_order_from_record(profile, record)
        if historical is None or historical != order or record is None:
            raise OperationBlocked(("stale_snapshot", "operation_blocked"))
        expected = _historical_manual_close_scope(profile, historical, record)
        exact_fields = (
            "history_updated_at",
            "id_os",
            "num_os",
            "contract",
            "id_service",
            "service",
            "status",
        )
    else:
        with profile.cache_lock:
            cached = profile.order_cache.get(order.id_os)
            cache_date = profile.cache_date
            cache_generation = profile.cache_generation
        if cached is None or cached != order:
            raise OperationBlocked(("stale_snapshot", "operation_blocked"))
        if cache_date is None or cache_generation <= 0:
            raise OperationBlocked(("stale_snapshot", "operation_blocked"))

        client_generation = int(scope.get("cache_generation") or 0)
        if (
            client_generation != cache_generation
            or scope.get("cache_date") != cache_date.isoformat()
        ):
            raise OperationBlocked(("stale_snapshot", "operation_blocked"))

        expected = _manual_close_scope(
            profile,
            cached,
            cache_date=cache_date,
            cache_generation=cache_generation,
        )
        exact_fields = (
            "cache_date",
            "id_os",
            "num_os",
            "contract",
            "id_service",
            "service",
            "status",
        )

    blockers: list[str] = []
    if scope.get("project_id") != expected["project_id"]:
        blockers.append("wrong_project_identity")
    if scope.get("profile_key") != expected["profile_key"]:
        blockers.append("profile_scope_mismatch")
    if scope.get("city_scope") != expected["city_scope"]:
        blockers.append("city_scope_mismatch")
    if scope.get("source") != expected["source"]:
        blockers.append("payload_scope_violation")
    if any(scope.get(field) != expected[field] for field in exact_fields):
        blockers.append("stale_snapshot")
    approved_hash = str(body.get("approved_state_hash", "")).strip()
    if (
        scope.get("state_hash") != expected["state_hash"]
        or approved_hash != expected["state_hash"]
    ):
        blockers.append("stale_snapshot")
    if blockers:
        blockers.append("operation_blocked")
        raise OperationBlocked(blockers)
    return expected

def _enrich_orders(
    profile: ProfileRuntime,
    date: dt.date,
    orders: list[Order],
) -> list[dict]:
    rows = TOA_CONTEXT.enrich(profile.key, date, orders)
    with profile.cache_lock:
        overrides = profile.installer_overrides.copy()
    for row in rows:
        override = overrides.get(int(row.get("id_os", 0)))
        if override:
            row["technician"] = override
    grouped: dict[
        tuple[tuple[str, str, str, str], str],
        list[dict],
    ] = {}
    for row in rows:
        scope_value = row.get("import_scope")
        activity_id = str(row.get("activity_id", "")).strip()
        if not isinstance(scope_value, dict) or not activity_id:
            blockers = list(row.get("operation_blockers") or ())
            blockers.append("missing_activity_id")
            row["operation_blockers"] = list(dict.fromkeys(blockers))
            continue
        try:
            scope = ImportScope.from_dict(scope_value)
            scope.validate_target(profile.key, row.get("city", ""))
        except OperationBlocked as exc:
            row["operation_blockers"] = list(exc.blockers)
            continue
        grouped.setdefault(
            (scope.batch_key, str(row.get("contract", "")).strip()),
            [],
        ).append(row)

    response_timestamp = dt.datetime.now(dt.timezone.utc).isoformat(
        timespec="seconds"
    )
    for (_batch_key, contract), contract_rows in grouped.items():
        scope = ImportScope.from_dict(contract_rows[0]["import_scope"])
        identity_rows: dict[tuple[str, str, str, str, str], list[dict]] = {}
        for row in contract_rows:
            try:
                identity = OSIdentity(
                    project_id=PROJECT_IDENTITY.project_id,
                    profile_key=profile.key,
                    city=row.get("city", ""),
                    contract=row.get("contract", ""),
                    activity_id=row.get("activity_id", ""),
                )
            except OperationBlocked as exc:
                row["operation_blockers"] = list(exc.blockers)
                continue
            identity_rows.setdefault(identity.key, []).append(row)

        responses: list[dict] = []
        by_key: dict[tuple[str, str, str, str, str], OSSnapshot] = {}
        for identity_key, related_rows in identity_rows.items():
            identities = [
                str(item.get("technician_login") or item.get("technician") or "").strip()
                for item in related_rows
            ]
            installers = {value for value in identities if value}
            statuses = {str(item.get("status", "")).strip() for item in related_rows}
            if len(installers) != 1 or len(statuses) != 1:
                for row in related_rows:
                    row["operation_blockers"] = ["shared_state_contamination"]
                continue
            identity = OSIdentity(
                project_id=identity_key[0],
                profile_key=identity_key[1],
                city=identity_key[2],
                contract=identity_key[3],
                activity_id=identity_key[4],
            )
            response_version = hashlib.sha256(
                json.dumps(
                    [
                        {
                            "id_os": item.get("id_os"),
                            "num_os": item.get("num_os"),
                            "status": item.get("status"),
                            "service": item.get("service"),
                        }
                        for item in related_rows
                    ],
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            responses.append(
                {
                    **identity.to_dict(),
                    "status": related_rows[0].get("status"),
                    "current_close_code": None,
                    "materials": (),
                    "equipments": (),
                    "installer_id": next(iter(installers)),
                    "response_timestamp": response_timestamp,
                    "response_version": response_version,
                }
            )
        if not responses:
            continue
        try:
            snapshots = profile.operations.refresh_contract(
                scope,
                contract,
                responses,
            )
            by_key = {snapshot.identity.key: snapshot for snapshot in snapshots}
        except OperationBlocked as exc:
            for row in contract_rows:
                row["operation_blockers"] = list(exc.blockers)
            continue
        for identity_key, related_rows in identity_rows.items():
            snapshot = by_key.get(identity_key)
            if snapshot is None:
                continue
            for row in related_rows:
                row["project_id"] = PROJECT_IDENTITY.project_id
                row["profile_key"] = profile.key
                row["city"] = snapshot.identity.city
                row["operation_identity"] = snapshot.identity.to_dict()
                row["approved_state_hash"] = snapshot.state_hash
                row["import_scope"] = scope.to_dict()
                row["operation_source"] = "toa_import"
                row["operation_blockers"] = []
    with profile.cache_lock:
        cache_generation = profile.cache_generation
        cached_orders = profile.order_cache.copy()
    for row in rows:
        if row.get("operation_source") == "toa_import":
            continue
        try:
            id_os = int(row.get("id_os", 0))
            cached_order = cached_orders.get(id_os)
            if cached_order is None:
                raise OperationBlocked(("stale_snapshot",))
            manual_scope = _manual_close_scope(
                profile,
                cached_order,
                cache_date=date,
                cache_generation=cache_generation,
            )
        except (TypeError, ValueError, OperationBlocked) as exc:
            blockers = (
                list(exc.blockers)
                if isinstance(exc, OperationBlocked)
                else ["stale_snapshot"]
            )
            row["operation_blockers"] = list(dict.fromkeys(blockers))
            continue
        toa_blockers = list(row.get("operation_blockers") or ())
        if toa_blockers:
            row["toa_operation_blockers"] = toa_blockers
        row.setdefault("city", manual_scope["city_scope"])
        row["operation_source"] = "imperium_cache"
        row["manual_scope"] = manual_scope
        row["approved_state_hash"] = manual_scope["state_hash"]
        row["operation_blockers"] = []
    return rows


def _read_only_order_rows(
    profile: ProfileRuntime,
    date: dt.date,
    orders: list[Order],
) -> list[dict]:
    """Enrich historical status views without authorizing close operations."""
    rows = TOA_CONTEXT.enrich(profile.key, date, orders)
    with profile.cache_lock:
        overrides = profile.installer_overrides.copy()
    protected_fields = (
        "operation_identity",
        "approved_state_hash",
        "import_scope",
        "manual_scope",
    )
    for row in rows:
        override = overrides.get(int(row.get("id_os", 0)))
        if override:
            row["technician"] = override
        for field_name in protected_fields:
            row.pop(field_name, None)
        row["operation_source"] = "status_view"
        row["operation_blockers"] = ["read_only_status_view"]
        row["read_only"] = True
    return rows


def _live_capture_iso_date(value: object) -> str:
    normalized = str(value or "").strip()
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return dt.datetime.strptime(normalized, pattern).date().isoformat()
        except ValueError:
            continue
    return dt.date.today().isoformat()


def _registry_service_close_code(service: object) -> str:
    """Infer only close codes whose service-to-code mapping is unambiguous."""
    value = unicodedata.normalize("NFD", str(service or "").casefold())
    normalized = "".join(
        character for character in value
        if unicodedata.category(character) != "Mn"
    )
    normalized = re.sub(r"^\s*\d+\s*-\s*", "", normalized).strip()
    if normalized == "envio de chip via tecnico":
        return "706"
    return ""


def _missing_close_code(value: object) -> bool:
    """Treat collector/CSV placeholders as an absent close code."""
    normalized = str(value or "").strip().casefold()
    return normalized in {"", "-", "--", "n/a", "na", "null", "none"}


def _merge_live_capture_registry_tasks(
    capture: dict,
    registry_orders: list[dict],
) -> list[dict]:
    """Complete a live activity with every OS imported for its contract/date."""
    merged: dict[str, dict] = {}
    order: list[str] = []
    for raw_task in capture.get("tasks", []):
        if not isinstance(raw_task, dict):
            continue
        task = dict(raw_task)
        os_number = str(task.get("os_number") or task.get("num_os") or "").strip()
        if not os_number:
            continue
        task["os_number"] = os_number
        merged[os_number] = task
        order.append(os_number)

    for context in registry_orders:
        if not isinstance(context, dict):
            continue
        os_number = str(
            context.get("os_number") or context.get("num_os") or ""
        ).strip()
        if not os_number:
            continue
        task = merged.get(os_number)
        if task is None:
            task = {
                "os_number": os_number,
                "close_code": str(context.get("close_code") or "").strip(),
                "status": str(context.get("os_status") or "").strip(),
                "registry_only": True,
                "source": "toa_csv_registry",
            }
            merged[os_number] = task
            order.append(os_number)
        service = str(context.get("service") or "").strip()
        if service and not str(task.get("service") or "").strip():
            task["service"] = service
        if _missing_close_code(task.get("close_code")):
            task["close_code"] = _registry_service_close_code(
                task.get("service") or service
            )
        task["registry_context"] = {
            "activity_status": str(context.get("activity_status") or "").strip(),
            "date": str(context.get("date") or "").strip(),
            "service_window": str(
                context.get("service_window") or context.get("time_window") or ""
            ).strip(),
            "source_file": str(context.get("source_file") or "").strip(),
        }
    return [merged[os_number] for os_number in order]


def _validate_recife_batch_lookup(result, contract, expected_date):
    """Do not reuse a Natal historical-executor reconciliation for Recife."""
    captures = result.get("results") or []
    if result.get("source") != "toa_secondary_chrome_cdp" or len(captures) != 1:
        raise ValueError("adhesion_activity_scope_unconfirmed")
    capture = captures[0]
    if (
        not isinstance(capture, dict)
        or str(capture.get("contract") or "") != str(contract)
        or str(capture.get("scheduled_date") or "")[:10] != expected_date
        or capture.get("route_name") != "JCR-DMV"
        or not str(capture.get("aid") or "").isdigit()
    ):
        raise ValueError("adhesion_activity_scope_unconfirmed")
    complete = str(capture.get("activity_status") or "").lower() in {
        "complete", "completed", "concluido", "concluida",
    }
    if complete and capture.get("current_toa_provider_confirmed") is not True:
        raise ValueError("Executor atual do TOA nao confirmado em Recife")
    return result


def _validate_fortaleza_batch_lookup(result, contract, expected_date):
    """Accept only a single live activity in Fortaleza's main adhesion bucket."""
    if not isinstance(result, dict) or result.get("source") != "toa_secondary_chrome_cdp":
        raise ValueError("adhesion_activity_scope_unconfirmed")
    captures = result.get("results")
    if not isinstance(captures, list) or len(captures) != 1:
        raise ValueError("adhesion_activity_scope_unconfirmed")
    capture = captures[0]
    if (
        not isinstance(capture, dict)
        or str(capture.get("contract") or "") != str(contract)
        or str(capture.get("scheduled_date") or "")[:10] != expected_date
        or capture.get("route_name") != "FTZ-DMV_01"
        or str(capture.get("city") or "").strip().upper() != "FORTALEZA"
        or not str(capture.get("aid") or "").isdigit()
    ):
        raise ValueError("adhesion_activity_scope_unconfirmed")
    complete = str(capture.get("activity_status") or "").lower() in {
        "complete", "completed", "concluido", "concluida",
    }
    if complete and capture.get("current_toa_provider_confirmed") is not True:
        raise ValueError("Executor atual do TOA nao confirmado em Fortaleza")
    return result


def _match_live_capture_to_orders(
    profile: ProfileRuntime,
    result: dict,
) -> dict:
    """Attach current Imperium rows without performing a new server query."""
    with profile.cache_lock:
        cached = list(profile.order_cache.values())
        cache_date = profile.cache_date or dt.date.today()
    cached_rows = _enrich_orders(profile, cache_date, cached)
    for capture in result.get("results", []):
        if profile.key == "natal":
            from toa_export_task_recovery import reconcile_export_tasks
            capture["tasks"] = reconcile_export_tasks(capture, ROOT / "logs" / "toa-exports")
        contract = str(capture.get("contract", "")).strip()
        activity_id = str(capture.get("aid", "")).strip()
        capture_city = str(capture.get("city", "")).strip()
        capture_date = _live_capture_iso_date(capture.get("scheduled_date"))
        refresh_info = result.get("imperium_refresh")
        refresh_info = refresh_info if isinstance(refresh_info, dict) else {}
        refresh_missing_all = set(refresh_info.get("missing_after_all") or ())
        all_status_rows = result.get("imperium_all_orders")
        all_status_rows = all_status_rows if isinstance(all_status_rows, list) else []
        all_contract_orders = [
            dict(order)
            for order in all_status_rows
            if isinstance(order, dict)
            and str(order.get("contract") or "").strip() == contract
        ]
        all_status_by_os = {
            str(order.get("num_os") or "").strip(): order
            for order in all_contract_orders
            if str(order.get("num_os") or "").strip()
        }
        capture["imperium_all_orders"] = all_contract_orders
        operational_record = OPERATIONAL_STORE.contract(
            contract,
            profile=profile.key,
        ) or {}
        last_imperium_by_os = {
            str(item.get("os_number") or "").strip(): item
            for item in operational_record.get("orders") or ()
            if isinstance(item, dict) and item.get("source") == "imperium"
        }
        registry_records = TOA_CONTRACTS.public_state(
            profile=profile.key,
            date=capture_date,
        ).get("records", [])
        registry_orders = [
            dict(order)
            for record in registry_records
            if isinstance(record, dict)
            and str(record.get("contract") or "").strip() == contract
            for order in record.get("orders", [])
            if isinstance(order, dict)
        ]
        capture["tasks"] = _merge_live_capture_registry_tasks(
            capture,
            registry_orders,
        )
        blockers: list[str] = []
        if not activity_id:
            blockers.append("missing_activity_id")
        task_numbers = {
            str(task.get("os_number", "")).strip()
            for task in capture.get("tasks", [])
            if isinstance(task, dict) and str(task.get("os_number", "")).strip()
        }
        contract_matches = [
            order
            for order in cached_rows
            if order.get("contract") == contract
            and order.get("operation_identity", {}).get("activity_id")
            == activity_id
        ]
        scoped_matches: dict[str, ImportScope] = {}
        for order in contract_matches:
            scope_value = order.get("import_scope")
            if not isinstance(scope_value, dict):
                blockers.append("shared_state_contamination")
                continue
            try:
                scope = ImportScope.from_dict(scope_value)
                scope.validate_target(profile.key, capture_city)
            except OperationBlocked as exc:
                blockers.extend(exc.blockers)
                continue
            scoped_matches[
                json.dumps(scope.to_dict(), sort_keys=True, separators=(",", ":"))
            ] = scope
        if len(scoped_matches) > 1:
            blockers.append("shared_state_contamination")
        if contract_matches and len(scoped_matches) != 1:
            blockers.append("payload_scope_violation")
        exact_matches = [
            order
            for order in contract_matches
            if order.get("num_os") in task_numbers
        ]
        current_contract_matches = [
            order
            for order in cached_rows
            if str(order.get("contract") or "").strip() == contract
            and bool(order.get("approved_state_hash"))
            and not order.get("operation_blockers")
        ]
        current_exact_matches = [
            order
            for order in current_contract_matches
            if order.get("num_os") in task_numbers
        ]
        historical_exact_matches: list[dict] = []
        for os_number in sorted(task_numbers):
            record = last_imperium_by_os.get(os_number)
            historical = _historical_order_from_record(profile, record)
            if historical is None or record is None:
                continue
            scope = _historical_manual_close_scope(profile, historical, record)
            historical_exact_matches.append({
                **historical.to_dict(),
                "operation_source": "imperium_history",
                "manual_scope": scope,
                "approved_state_hash": scope["state_hash"],
                "historical_imperium": True,
                "read_only": False,
            })

        all_matches_map = {
            str(o.get("num_os") or ""): o
            for o in current_contract_matches
        }
        for o in exact_matches:
            num = str(o.get("num_os") or "")
            if num:
                all_matches_map[num] = o
        for o in historical_exact_matches:
            num = str(o.get("num_os") or "")
            if num and num not in all_matches_map:
                all_matches_map[num] = o

        selected = (
            list(all_matches_map.values())
            if all_matches_map
            else (exact_matches or current_exact_matches or historical_exact_matches)
        )
        capture["imperium_matches"] = selected
        capture["imperium_match_kind"] = (
            "os_number_and_activity" if exact_matches
            else "os_number_current_imperium" if current_contract_matches
            else "os_number_operational_history" if historical_exact_matches
            else "activity_without_exact_os" if contract_matches
            else "not_found"
        )
        matches_by_os = {
            str(order.get("num_os") or "").strip(): order
            for order in selected
            if str(order.get("num_os") or "").strip()
        }

        existing_task_numbers = {
            str(task.get("os_number") or "").strip()
            for task in capture.get("tasks", [])
            if isinstance(task, dict) and str(task.get("os_number") or "").strip()
        }

        # Never hide an Imperium OS merely because it is not present in the
        # current TOA task list or because its status is not EM CAMPO.  These
        # synthetic rows are display-only: no close code is guessed.
        for order in all_contract_orders:
            num_os = str(order.get("num_os") or "").strip()
            if not num_os or num_os in existing_task_numbers:
                continue
            existing_task_numbers.add(num_os)
            imperium_status = str(order.get("status") or "NAO INFORMADO").strip()
            capture.setdefault("tasks", []).append({
                "os_number": num_os,
                "service": str(order.get("service") or "").strip(),
                "status": "NAO LOCALIZADA NA CAPTURA TOA",
                "close_code": "",
                "source": "imperium_contract_status",
                "imperium_only": True,
                "imperium_field": imperium_status.upper() == "EM CAMPO",
                "imperium_status": imperium_status,
                "imperium_status_source": "current_all_status_snapshot",
            })

        for task in capture.get("tasks", []):
            if not isinstance(task, dict):
                continue
            os_number = str(task.get("os_number") or "").strip()
            current_order = matches_by_os.get(os_number)
            status_order = all_status_by_os.get(os_number)
            history_order = last_imperium_by_os.get(os_number)
            historical_match = bool(
                current_order
                and current_order.get("operation_source") == "imperium_history"
            )
            task_key = f"{contract}:{os_number}"
            current_status = str(
                (status_order or {}).get("status")
                or (
                    (current_order or {}).get("status")
                    if current_order is not None and not historical_match
                    else ""
                )
                or ""
            ).strip()
            task["imperium_field"] = bool(
                current_status.upper() == "EM CAMPO"
                and (
                    status_order is not None
                    or (current_order is not None and not historical_match)
                )
            )
            if current_order is not None and not historical_match:
                task["imperium_status"] = str(
                    current_order.get("status") or "EM CAMPO"
                ).strip()
                task["imperium_status_source"] = "current_field_cache"
            elif status_order is not None:
                task["imperium_status"] = current_status or "NAO INFORMADO"
                task["imperium_status_source"] = "current_all_status_snapshot"
                task["imperium_read_only"] = bool(status_order.get("read_only"))
            elif refresh_info.get("busy"):
                task["imperium_status"] = "NAO CONFIRMADA - IMPERIUM OCUPADO"
                task["imperium_status_source"] = "refresh_busy"
            elif refresh_info.get("error"):
                task["imperium_status"] = "NAO CONFIRMADA - FALHA NA ATUALIZACAO"
                task["imperium_status_source"] = "refresh_error"
            elif refresh_info.get("refreshed") and task_key in refresh_missing_all:
                task["imperium_status"] = "NAO LOCALIZADA NO IMPERIUM"
                task["imperium_status_source"] = "current_all_status_refresh"
            elif history_order is not None:
                last_status = str(
                    history_order.get("imperium_status") or "OBSERVADA"
                ).strip()
                task["imperium_status"] = f"ULTIMO REGISTRO: {last_status}"
                task["imperium_status_source"] = "operational_history"
                task["imperium_last_seen_at"] = str(
                    history_order.get("updated_at") or ""
                )
            else:
                task["imperium_status"] = "NAO CONFIRMADA NO CACHE ATUAL"
                task["imperium_status_source"] = "unconfirmed"
        if refresh_info.get("busy") and any(
            not bool(task.get("imperium_status"))
            or str(task.get("imperium_status_source")) == "refresh_busy"
            for task in capture.get("tasks", [])
            if isinstance(task, dict)
        ):
            capture.setdefault("validation_warnings", []).append(
                "Imperium ocupado; a situacao atual de todas as OS ainda nao foi confirmada."
            )
        elif refresh_info.get("refreshed") and any(
            str(task.get("imperium_status_source")) == "current_all_status_refresh"
            for task in capture.get("tasks", [])
            if isinstance(task, dict)
        ):
            capture.setdefault("validation_warnings", []).append(
                "Uma ou mais OS do TOA nao foram localizadas em nenhum estado atual do Imperium."
            )
        capture["operation_blockers"] = list(dict.fromkeys(blockers))
    result["profile"] = profile.key
    result["project"] = PROJECT_IDENTITY.to_dict()
    return result
OPERATIONAL_WINDOW_SLOTS = (
    (8 * 60, 11 * 60),
    (11 * 60, 14 * 60),
    (14 * 60, 17 * 60),
    (17 * 60, 20 * 60),
    (20 * 60, 22 * 60),
)


def _window_minutes(value: object) -> tuple[int, int] | None:
    matches = re.findall(r"(?<!\d)([0-2]?\d)(?::([0-5]\d))?", str(value or ""))
    if len(matches) < 2:
        return None
    values = []
    for hour, minute in matches[:2]:
        parsed_hour = int(hour)
        if parsed_hour > 23:
            return None
        values.append(parsed_hour * 60 + int(minute or 0))
    if values[1] <= values[0]:
        return None
    return values[0], values[1]


def _format_operational_window(window: tuple[int, int]) -> str:
    def clock(value: int) -> str:
        return f"{value // 60:02d}:{value % 60:02d}"

    return f"{clock(window[0])} - {clock(window[1])}"


def _current_operational_window(now: dt.datetime | None = None) -> tuple[int, int]:
    current = now or dt.datetime.now().astimezone()
    minute = current.hour * 60 + current.minute
    for window in OPERATIONAL_WINDOW_SLOTS:
        if window[0] <= minute < window[1]:
            return window
    if minute < OPERATIONAL_WINDOW_SLOTS[0][0]:
        return OPERATIONAL_WINDOW_SLOTS[0]
    return OPERATIONAL_WINDOW_SLOTS[-1]


def _is_disconnection_capture(capture: dict) -> bool:
    value = unicodedata.normalize(
        "NFD", str(capture.get("work_type") or "").casefold()
    )
    normalized = "".join(
        character for character in value if unicodedata.category(character) != "Mn"
    )
    return "desconex" in normalized


def _annotate_live_operational_windows(
    result: dict,
    *,
    now: dt.datetime | None = None,
) -> dict:
    current_window = _current_operational_window(now)
    for capture in result.get("results", []):
        if not isinstance(capture, dict):
            continue
        official_text = str(capture.get("service_window") or "").strip()
        official_window = _window_minutes(official_text)
        broad_disconnection = bool(
            _is_disconnection_capture(capture)
            and official_window
            and official_window[0] <= 8 * 60
            and official_window[1] >= 22 * 60
        )
        effective_window = (
            current_window if broad_disconnection else official_window
        )
        capture["official_service_window"] = official_text
        capture["operational_window"] = (
            _format_operational_window(effective_window)
            if effective_window
            else "Sem janela"
        )
        capture["operational_window_source"] = (
            "current_disconnection" if broad_disconnection
            else "official" if official_window
            else "unavailable"
        )
        capture["window_sort"] = list(effective_window or (24 * 60, 24 * 60))
    result["current_operational_window"] = _format_operational_window(current_window)
    result["results"] = sorted(
        result.get("results", []),
        key=lambda capture: (
            tuple(capture.get("window_sort") or (24 * 60, 24 * 60)),
            str(capture.get("scheduled_date") or ""),
            str(capture.get("contract") or ""),
            str(capture.get("aid") or ""),
        ),
    )
    return result


def _resolve_toa_live_reference(
    profile: ProfileRuntime,
    value: object,
) -> tuple[str, str, str]:
    reference = "".join(re.findall(r"\d", str(value or "")))
    if not re.fullmatch(r"\d{5,18}", reference):
        raise ValueError("Informe um contrato ou numero de OS com 5 a 18 digitos")

    with profile.cache_lock:
        matches = [
            order for order in profile.order_cache.values()
            if str(order.num_os).strip() == reference
        ]
    if matches:
        contracts = sorted({str(order.contract).strip() for order in matches if order.contract})
        if len(contracts) != 1:
            raise ValueError(
                "A OS aparece ligada a mais de um contrato; atualize a lista antes de consultar"
            )
        return contracts[0], "os", reference

    # In the current operation contracts are shorter than the 10-digit OS number.
    # Refusing an unresolved OS avoids accidentally searching it as a contract.
    if len(reference) >= 10:
        raise ValueError(
            "OS nao localizada na lista atual do DOMINIUM. Atualize as ordens e tente novamente"
        )
    return reference, "contract", ""


def _live_lookup_task_keys(result: dict) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for capture in result.get("results") or ():
        if not isinstance(capture, dict):
            continue
        contract = "".join(re.findall(r"\d", str(capture.get("contract") or "")))
        if not contract:
            continue
        for task in capture.get("tasks") or ():
            if not isinstance(task, dict):
                continue
            os_number = "".join(re.findall(
                r"\d",
                str(task.get("os_number") or task.get("num_os") or ""),
            ))
            if os_number:
                keys.add((contract, os_number))
    return keys


def _refresh_live_lookup_imperium_cache(
    profile: ProfileRuntime,
    result: dict,
) -> dict:
    """Refresh the field cache and attach a complete current Imperium snapshot.

    The field cache remains the only source that can authorize a close.  The
    all-status snapshot is display-only and exists so a TOA lookup never hides
    an OS merely because it is REAGENDADA, CONCLUIDA or CANCELADA.
    """
    wanted = _live_lookup_task_keys(result)
    contracts = {
        str(capture.get("contract") or "").strip()
        for capture in result.get("results", [])
        if isinstance(capture, dict) and str(capture.get("contract") or "").strip()
    }
    with profile.cache_lock:
        current_field = {
            (str(order.contract).strip(), str(order.num_os).strip())
            for order in profile.order_cache.values()
        }
    missing_before = wanted - current_field
    info = {
        "attempted": bool(contracts),
        "refreshed": False,
        "busy": False,
        "error": "",
        "missing_before": sorted(
            f"{contract}:{os_number}" for contract, os_number in missing_before
        ),
        "missing_after": sorted(
            f"{contract}:{os_number}" for contract, os_number in missing_before
        ),
        "missing_after_all": sorted(
            f"{contract}:{os_number}" for contract, os_number in wanted
        ),
        "status_counts": {},
        "all_status_count": 0,
    }
    result["imperium_all_orders"] = []
    if not contracts:
        return info
    if not OPERATION_GATE.acquire(timeout=5.0):
        info["busy"] = True
        return info

    try:
        date = dt.date.today()
        all_by_id: dict[int, Order] = {}
        field_orders: list[Order] = []
        status_counts: dict[str, int] = {}
        for current_status in ("field", "completed", "canceled", "rescheduled"):
            rows = profile.api.list_orders(
                date,
                status=current_status,
                service_type="all",
            )
            status_counts[current_status] = len(rows)
            if current_status == "field":
                field_orders = list(rows)
            for order in rows:
                all_by_id[order.id_os] = order

        with profile.cache_lock:
            profile.order_cache.clear()
            profile.order_cache.update({
                order.id_os: order for order in field_orders
            })
            profile.cache_date = date
            profile.cache_generation = getattr(profile, "cache_generation", 0) + 1

        _reconcile_failures(profile, field_orders)
        field_rows = _enrich_orders(profile, date, field_orders)
        _record_operational_orders(profile, field_rows)

        all_status_rows = []
        for order in all_by_id.values():
            if str(order.contract).strip() not in contracts:
                continue
            row = order.to_dict()
            row["read_only"] = str(order.status).strip().upper() != "EM CAMPO"
            row["operation_source"] = "imperium_status_snapshot"
            all_status_rows.append(row)
        all_status_rows.sort(
            key=lambda row: (
                str(row.get("contract") or ""),
                str(row.get("num_os") or ""),
                int(row.get("id_os") or 0),
            )
        )
        result["imperium_all_orders"] = all_status_rows

        current_field_keys = {
            (str(order.contract).strip(), str(order.num_os).strip())
            for order in field_orders
        }
        current_all_keys = {
            (str(order.contract).strip(), str(order.num_os).strip())
            for order in all_by_id.values()
        }
        missing_after_field = wanted - current_field_keys
        missing_after_all = wanted - current_all_keys
        info.update({
            "refreshed": True,
            "count": len(field_orders),
            "all_status_count": len(all_by_id),
            "status_counts": status_counts,
            "missing_after": sorted(
                f"{contract}:{os_number}"
                for contract, os_number in missing_after_field
            ),
            "missing_after_all": sorted(
                f"{contract}:{os_number}"
                for contract, os_number in missing_after_all
            ),
        })
        LOGGER.info(
            "[%s] Consulta TOA atualizou Imperium: %s EM CAMPO; %s OS em todos os estados; %s tarefa(s) ausentes do Imperium",
            profile.label,
            len(field_orders),
            len(all_by_id),
            len(missing_after_all),
        )
    except (DataSnapError, OSError) as exc:
        info["error"] = str(exc)
        LOGGER.warning(
            "[%s] Nao foi possivel atualizar snapshot Imperium durante consulta TOA: %s",
            profile.label,
            exc,
        )
    finally:
        OPERATION_GATE.release()
    return info


def _prepare_toa_live_lookup(
    profile: ProfileRuntime,
    result: dict,
    *,
    query: str,
    query_type: str,
    requested_os: str,
) -> dict:
    matched = _match_live_capture_to_orders(profile, result)
    annotated = _annotate_live_operational_windows(matched)
    annotated["query"] = query
    annotated["query_type"] = query_type
    annotated["requested_os"] = requested_os
    annotated["resolved_contract"] = str(result.get("contract") or "")
    requested_os_found = False
    for capture in annotated.get("results", []):
        tasks = capture.get("tasks") if isinstance(capture, dict) else []
        if not isinstance(tasks, list):
            continue
        for task in tasks:
            if not isinstance(task, dict):
                continue
            task["requested"] = bool(
                requested_os and str(task.get("os_number") or "").strip() == requested_os
            )
            requested_os_found = requested_os_found or task["requested"]
        capture["tasks"] = sorted(
            tasks,
            key=lambda task: (
                not bool(task.get("requested")),
                str(task.get("os_number") or ""),
            ),
        )
    annotated["requested_os_found"] = requested_os_found
    return annotated


def _toa_live_public_state() -> dict:
    """Expose the remote collector as the preferred live TOA source."""
    local = dict(TOA_LIVE.public_state())
    cloud = TOA_CONNECTOR.cloud_client.public_state()
    if not cloud.get("configured"):
        return local
    local.update({
        "connected": True,
        "authenticated": True,
        "busy": False,
        "remote": True,
        "mode": "cloud_bridge",
        "last_error": str(cloud.get("last_error") or ""),
        "last_lookup_at": str(cloud.get("last_success_at") or ""),
    })
    return local


def _toa_connector_cache_is_fresh(
    document: dict,
    *,
    max_age_seconds: int = 420,
) -> bool:
    freshness = document.get("freshness")
    if not isinstance(freshness, dict):
        return False
    observed_at = str(freshness.get("observed_at") or "").strip()
    if not observed_at:
        return False
    try:
        observed = dt.datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    local_tz = dt.datetime.now().astimezone().tzinfo
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=local_tz)

    # A completed TOA snapshot is operationally final for that service day.
    # Keep it reusable until the local day changes so the productive auto-close
    # can consume data already collected by the 24h improductive worker.
    today = dt.datetime.now().astimezone().date()
    observed_local = observed.astimezone(local_tz)
    activities = [
        item
        for item in document.get("activities", [])
        if isinstance(item, dict)
    ]
    activities_today = []
    for activity in activities:
        raw_date = str(activity.get("scheduled_date") or "").strip()
        scheduled = None
        for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
            try:
                scheduled = dt.datetime.strptime(raw_date[:10], pattern).date()
                break
            except ValueError:
                continue
        if scheduled == today:
            activities_today.append(activity)

    if (
        observed_local.date() == today
        and activities_today
        and all(toa_activity_is_complete(item.get("status")) for item in activities_today)
    ):
        return True

    age = (
        dt.datetime.now(dt.timezone.utc)
        - observed.astimezone(dt.timezone.utc)
    ).total_seconds()
    return -60 <= age <= max(60, int(max_age_seconds))


def _connector_document_to_live_lookup(
    document: dict,
    elapsed_seconds: float,
) -> dict:
    activities: list[dict] = []
    for raw in document.get("activities", []):
        if not isinstance(raw, dict):
            continue
        technician = raw.get("technician")
        technician = technician if isinstance(technician, dict) else {}
        route = raw.get("route_provider")
        route = route if isinstance(route, dict) else {}
        equipment = raw.get("equipment")
        equipment = equipment if isinstance(equipment, dict) else {}
        validation = raw.get("validation")
        validation = validation if isinstance(validation, dict) else {}
        route_id = str(
            route.get("login")
            or route.get("external_id")
            or route.get("id")
            or route.get("name")
            or ""
        ).strip()
        activities.append({
            "found": True,
            "aid": str(raw.get("activity_id") or "").strip(),
            "contract": str(raw.get("contract") or document.get("contract") or "").strip(),
            "scheduled_date": str(raw.get("scheduled_date") or "").strip(),
            "service_window": str(raw.get("service_window") or "").strip(),
            "start_time": str(raw.get("start_time") or "").strip(),
            "end_time": str(raw.get("end_time") or "").strip(),
            "city": str(raw.get("city") or "").strip(),
            "work_type": str(raw.get("work_type") or "").strip(),
            "activity_status": str(raw.get("status") or "").strip(),
            "assigned_technician": {
                "id": str(technician.get("id") or "").strip(),
                "external_id": str(
                    technician.get("login")
                    or technician.get("external_id")
                    or ""
                ).strip(),
                "name": str(technician.get("name") or "").strip(),
            },
            "route_provider": {
                "id": route_id,
                "external_id": route_id,
                "name": str(route.get("name") or route_id).strip(),
            },
            "technician_observation": str(
                raw.get("technician_observation") or ""
            ).strip(),
            "tasks": [
                dict(item) for item in raw.get("tasks", [])
                if isinstance(item, dict)
            ],
            "installed_equipment": [
                dict(item) for item in equipment.get("installed", [])
                if isinstance(item, dict)
            ],
            "removed_equipment": [
                dict(item) for item in equipment.get("removed", [])
                if isinstance(item, dict)
            ],
            "customer_equipment": [
                dict(item) for item in equipment.get("customer", [])
                if isinstance(item, dict)
            ],
            "materials": [
                dict(item) for item in raw.get("materials", [])
                if isinstance(item, dict)
            ],
            "decision": str(
                validation.get("decision")
                or raw.get("classification")
                or ""
            ).strip(),
            "validation_errors": list(validation.get("errors") or ()),
            "validation_warnings": list(validation.get("warnings") or ()),
            "decision_reasons": list(validation.get("reasons") or ()),
            "source": "toa_cache",
            "read_only": True,
        })
    return {
        "ok": True,
        "contract": str(document.get("contract") or "").strip(),
        "results": activities,
        "elapsed_seconds": round(float(elapsed_seconds), 2),
        "session": _toa_live_public_state(),
        "source": "toa_cache",
        "cache_hit": True,
        "freshness": dict(document.get("freshness") or {}),
        "read_only": True,
    }


def _cloud_snapshot_to_live_lookup(snapshot: dict, elapsed_seconds: float) -> dict:
    """Adapt the sanitized cloud snapshot to the existing close-workspace UI."""
    equipment = snapshot.get("equipment")
    equipment = equipment if isinstance(equipment, dict) else {}
    technician = snapshot.get("technician")
    technician = technician if isinstance(technician, dict) else {}
    validation = snapshot.get("validation")
    validation = validation if isinstance(validation, dict) else {}
    route = str(snapshot.get("route") or "").strip()
    contract = "".join(re.findall(r"\d", str(snapshot.get("contract") or "")))

    materials_applicable = snapshot.get("materials_applicable") if snapshot.get("materials_applicable") is not None else True
    materials_complete = snapshot.get("materials_complete") if snapshot.get("materials_complete") is not None else True
    captured_audit = [
        dict(item) for item in snapshot.get("captured_materials_for_audit", [])
        if isinstance(item, dict)
    ]
    operational_materials = [
        dict(item) for item in snapshot.get("materials", [])
        if isinstance(item, dict)
    ]
    inventory_diagnostics = snapshot.get("inventory_diagnostics")
    if not isinstance(inventory_diagnostics, dict):
        inventory_diagnostics = {
            "inventory_count": len(equipment.get("installed", [])) + len(equipment.get("removed", [])) + len(equipment.get("customer", [])) + len(operational_materials),
            "materials_count": len(operational_materials),
            "captured_materials_count": len(captured_audit),
            "source": "toa_cloud",
        }

    val_errors = list(validation.get("errors") or ())
    val_warnings = list(validation.get("warnings") or ())
    val_reasons = list(validation.get("reasons") or ())

    if materials_applicable is False:
        val_warnings.append("Miscelâneas não aplicáveis à baixa de desconexão; captura mantida apenas para auditoria.")
    elif materials_complete is False:
        val_errors.append("Captura de materiais incompleta no TOA. Revise os itens antes de prosseguir.")

    diag_inv = inventory_diagnostics.get("inventory_count", 0)
    diag_mat = inventory_diagnostics.get("materials_count", 0)
    diag_audit = inventory_diagnostics.get("captured_materials_count", 0)
    diag_status = "captura completa" if materials_complete else "captura incompleta"
    diagnostics_line = f"TOA: inventário {diag_inv} | miscelâneas operacionais {diag_mat} | auditoria {diag_audit} | {diag_status}"

    decision = (
        "candidate_after_validation"
        if (validation.get("valid") is True and materials_complete is not False)
        else "blocked_manual_review"
    )

    activity = {
        "found": True,
        "aid": str(snapshot.get("activity_id") or "").strip(),
        "contract": contract,
        "scheduled_date": str(snapshot.get("scheduled_date") or "").strip(),
        "service_window": str(snapshot.get("service_window") or "").strip(),
        "city": str(snapshot.get("city") or "").strip(),
        "work_type": str(snapshot.get("activity_type") or "").strip(),
        "activity_status": str(snapshot.get("status") or "").strip(),
        "assigned_technician": {
            "id": str(technician.get("id") or "").strip(),
            "external_id": str(technician.get("login") or "").strip(),
            "name": str(technician.get("name") or "").strip(),
        },
        "route_provider": {
            "id": route,
            "external_id": route,
            "name": route,
        },
        "technician_observation": str(
            snapshot.get("technician_observation") or ""
        ).strip(),
        "tasks": [
            dict(item) for item in snapshot.get("tasks", [])
            if isinstance(item, dict)
        ],
        "installed_equipment": [
            dict(item) for item in equipment.get("installed", [])
            if isinstance(item, dict)
        ],
        "removed_equipment": [
            dict(item) for item in equipment.get("removed", [])
            if isinstance(item, dict)
        ],
        "customer_equipment": [
            dict(item) for item in equipment.get("customer", [])
            if isinstance(item, dict)
        ],
        "materials": operational_materials,
        "captured_materials_for_audit": captured_audit,
        "materials_applicable": materials_applicable,
        "materials_complete": materials_complete,
        "inventory_diagnostics": inventory_diagnostics,
        "inventory_diagnostics_line": diagnostics_line,
        "decision": decision,
        "validation_errors": val_errors,
        "validation_warnings": val_warnings,
        "decision_reasons": val_reasons,
        "source": "toa_cloud",
        "read_only": True,
    }
    return {
        "ok": True,
        "contract": contract,
        "results": [activity],
        "elapsed_seconds": round(float(elapsed_seconds), 2),
        "session": _toa_live_public_state(),
        "source": "toa_cloud",
        "read_only": True,
    }


# =============================================================================
# IMPERIUM | VALIDACAO E EXECUCAO CONTROLADA DE BAIXAS
# =============================================================================
def _validated_close_operation(
    profile: ProfileRuntime,
    order: Order,
    body: dict,
    close_code: str,
) -> tuple[OSIdentity, OSSnapshot, ImportScope, PlannedClose] | dict:
    operation_source = str(body.get("operation_source", "")).strip()
    if operation_source in {"imperium_cache", "imperium_history", "toa_live_auto"}:
        return _validate_manual_close_operation(profile, order, body)
    if operation_source not in {"", "toa_import"}:
        raise OperationBlocked(("payload_scope_violation", "operation_blocked"))
    identity_value = body.get("operation_identity")
    scope_value = body.get("import_scope")
    if not isinstance(identity_value, dict):
        raise OperationBlocked(("missing_activity_id", "operation_blocked"))
    if not isinstance(scope_value, dict):
        raise OperationBlocked(("payload_scope_violation", "operation_blocked"))
    identity = OSIdentity.from_mapping(identity_value)
    scope = ImportScope.from_dict(scope_value)
    scope.validate_target(profile.key, identity.city)
    if identity.project_id != PROJECT_IDENTITY.project_id:
        raise OperationBlocked(("wrong_project_identity", "operation_blocked"))
    if identity.contract != order.contract:
        raise OperationBlocked(("contract_identity_mismatch", "operation_blocked"))
    TOA_CONTEXT.validate_scope_source(
        scope,
        profile.cache_date or dt.date.today(),
    )
    profile.operations.validate_exact_scope(identity, scope)
    snapshot = profile.operations.snapshot(identity)
    approved_hash = str(body.get("approved_state_hash", "")).strip()
    if approved_hash != snapshot.state_hash:
        raise OperationBlocked(("stale_snapshot", "operation_blocked"))
    if scope.source_hash != str(body.get("approved_source_hash", "")).strip():
        raise OperationBlocked(("source_file_changed", "operation_blocked"))
    if snapshot.status != "open" or snapshot.current_close_code:
        blockers = ["already_closed"]
        if snapshot.current_close_code:
            blockers.append(
                "already_closed_with_different_code:"
                f"{snapshot.current_close_code}"
            )
        blockers.append("operation_blocked")
        raise OperationBlocked(blockers)
    plan = profile.operations.plan_close(
        scope,
        identity,
        close_code,
    )
    validate_payload_scope(
        scope,
        plan,
        {
            **identity.to_dict(),
            "batch_id": scope.batch_id,
            "source_hash": scope.source_hash,
        },
    )
    return identity, snapshot, scope, plan


def _installer_change_preview(
    profile: ProfileRuntime,
    id_os: int,
    serial: str,
) -> dict:
    if not profile.installer_change_enabled:
        raise ValueError(
            "A alteracao de instalador foi validada somente em Natal"
        )
    requested_serial = str(serial).strip().upper()
    with profile.cache_lock:
        selected = profile.order_cache.get(id_os)
        if selected is None:
            raise ValueError("Atualize a lista antes de mover esta OS")
        affected = sorted(
            (
                order
                for order in profile.order_cache.values()
                if order.contract == selected.contract
            ),
            key=lambda order: (order.num_os, order.id_os),
        )
    ownership = profile.api.find_serial_owner(requested_serial)
    owner = ownership.get("owner") if ownership.get("found") else None
    if not isinstance(owner, dict):
        raise ValueError(
            "O proprietario atual do serial nao foi localizado"
        )
    installer_id = int(owner.get("installer_id", 0))
    installer_name = str(owner.get("technician_name", "")).strip()
    if installer_id <= 0 or not installer_name:
        raise ValueError("O estoque atual nao possui um instalador valido")
    order_ids = [order.id_os for order in affected]
    signature = "|".join(
        (
            profile.key,
            selected.contract,
            requested_serial,
            str(installer_id),
            *(str(value) for value in order_ids),
        )
    )
    token = hashlib.sha256(signature.encode("utf-8")).hexdigest()
    return {
        "ok": True,
        "profile": profile.key,
        "contract": selected.contract,
        "serial": requested_serial,
        "installer_id": installer_id,
        "installer_name": installer_name,
        "stock_id": int(owner.get("stock_id", 0)),
        "count": len(affected),
        "orders": [order.to_dict() for order in affected],
        "preview_token": token,
        "equipment_transfer_enabled": False,
        "equipment_transfer_reason": (
            "A transferencia de equipamento serializado ainda aguarda "
            "captura oficial validada em Natal"
        ),
    }


def _serialized_transfer_preview(
    profile: ProfileRuntime,
    id_os: int,
    serial: str,
) -> dict:
    if not profile.serialized_transfer_enabled:
        raise ValueError(
            "A transferencia de equipamento foi validada somente em Natal"
        )
    with profile.cache_lock:
        selected = profile.order_cache.get(id_os)
    if selected is None:
        raise ValueError("Atualize a lista antes de transferir o equipamento")
    preview = profile.api.serialized_transfer_preview(id_os, serial)
    if preview["contract"] != selected.contract:
        raise ValueError(
            "O contrato da OS mudou desde a consulta. Atualize a lista"
        )
    signature_fields = (
        profile.key,
        str(preview["id_os"]),
        preview["contract"],
        preview["requested_serial"],
        preview["serial"],
        str(preview["source"]["stock_id"]),
        str(preview["source"]["installer_id"]),
        str(preview["target"]["stock_id"]),
        str(preview["target"]["installer_id"]),
        str(preview["equipment"]["equipment_id"]),
    )
    token = hashlib.sha256("|".join(signature_fields).encode("utf-8")).hexdigest()
    result = {
        **preview,
        "order": selected.to_dict(),
        "preview_token": token,
        "expires_in_seconds": SERIAL_TRANSFER_PREVIEW_TTL,
    }
    now = time.monotonic()
    with SERIAL_TRANSFER_LOCK:
        expired = [
            key
            for key, value in SERIAL_TRANSFER_PREVIEWS.items()
            if now - float(value.get("created_at", 0))
            > SERIAL_TRANSFER_PREVIEW_TTL
        ]
        for key in expired:
            SERIAL_TRANSFER_PREVIEWS.pop(key, None)
        SERIAL_TRANSFER_PREVIEWS[(profile.key, token)] = {
            "created_at": now,
            "preview": result,
        }
    return result


def _ensure_failure_day(profile: ProfileRuntime) -> None:
    today = dt.date.today()
    if profile.failure_date != today:
        profile.failure_date = today
        profile.failure_cache = _load_failures(profile, today)


def _persist_failures(profile: ProfileRuntime) -> None:
    path = _failure_path(profile, profile.failure_date)
    temporary = path.with_suffix(".tmp")
    values = sorted(
        profile.failure_cache.values(),
        key=lambda value: value.get("last_at", ""),
        reverse=True,
    )
    temporary.write_text(
        json.dumps(values, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    temporary.replace(path)


def _append_import_audit(
    profile: ProfileRuntime,
    target: dict,
    preview: object,
    duration: float,
    *,
    result: dict | None = None,
    error: BaseException | None = None,
) -> None:
    rows = list(result.get("orders", ())) if result else [
        {
            **order.to_dict(),
            "import_status": "RESULTADO NAO CONFIRMADO",
            "imported": False,
        }
        for order in getattr(preview, "orders", ())
    ]
    status_counts = Counter(
        str(row.get("import_status", "SEM STATUS")) or "SEM STATUS"
        for row in rows
        if isinstance(row, dict)
    )
    entry = {
        "at": dt.datetime.now().isoformat(timespec="seconds"),
        "profile": profile.key,
        "company": profile.label,
        "target": target.get("key", ""),
        "filename": getattr(preview, "filename", ""),
        "source_rows": getattr(preview, "source_rows", 0),
        "count": len(getattr(preview, "orders", ())),
        "scope_exclusions": list(getattr(preview, "scope_exclusions", ())),
        "excluded_count": len(getattr(preview, "scope_exclusions", ())),
        "duration_seconds": round(duration, 3),
        "ok": error is None,
        "imported": int(result.get("imported", 0)) if result else 0,
        "not_imported": int(result.get("not_imported", 0)) if result else 0,
        "status_counts": dict(status_counts),
        "issue_counts": import_issue_counts(rows),
        "orders": [
            {
                "os_number": str(row.get("os_number", "")),
                "contract": str(row.get("contract", "")),
                "service": str(row.get("os_type", "")),
                "status": str(row.get("import_status", "")),
                "imported": bool(row.get("imported")),
            }
            for row in rows
            if isinstance(row, dict)
        ],
    }
    if error is not None:
        entry["error"] = _exception_detail(error)
    path = profile.log_root / f"importacoes-{dt.date.today():%Y%m%d}.jsonl"
    with IMPORT_AUDIT_LOCK, path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")))
        stream.write("\n")


def _safe_append_import_audit(*args, **kwargs) -> None:
    try:
        _append_import_audit(*args, **kwargs)
    except OSError:
        LOGGER.exception("Nao foi possivel gravar a auditoria da importacao")


def _read_import_audit_history(
    profile: ProfileRuntime,
    *,
    audit_date: dt.date | None = None,
    limit: int = 80,
) -> dict:
    day = audit_date or dt.date.today()
    limit = max(1, min(int(limit), 300))
    path = profile.log_root / f"importacoes-{day:%Y%m%d}.jsonl"
    items: list[dict] = []
    malformed = 0
    if path.is_file():
        with IMPORT_AUDIT_LOCK:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for line in reversed(lines):
            if len(items) >= limit:
                break
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            if isinstance(item, dict):
                items.append(item)
    return {
        "ok": True,
        "profile": profile.key,
        "company": profile.label,
        "date": day.isoformat(),
        "count": len(items),
        "malformed": malformed,
        "items": items,
    }


def _safe_record_import_contracts(
    preview: object,
    target: dict,
    profile: ProfileRuntime,
) -> dict:
    try:
        result = TOA_CONTRACTS.record_preview(
            preview,
            profile=profile.key,
            target=str(target.get("key", "")),
            source=str(getattr(preview, "filename", "")),
        )
        LOGGER.info(
            "[%s] Registro por janela atualizado: %s contratos",
            profile.label,
            result["recorded"],
        )
        return result
    except OSError as exc:
        LOGGER.exception("Nao foi possivel atualizar o registro de contratos TOA")
        return {"ok": False, "recorded": 0, "error": str(exc)}


# =============================================================================
# TOA -> IMPERIUM | IMPORTACAO AUTOMATICA DAS ATIVIDADES CAPTURADAS
# =============================================================================
def _automatic_toa_import(route: dict[str, str], path: Path) -> dict:
    target = IMPORT_TARGET_BY_KEY[route["target"]]
    profile = PROFILES[target["profile"]]
    try:
        preview = _scoped_import_preview(
            path.read_bytes(),
            path.name,
            profile,
        )
    except ValueError as exc:
        if "Nenhuma OS foi encontrada" in str(exc):
            LOGGER.info(
                "[%s] TOA automatico: %s sem OS; importacao ignorada",
                profile.label,
                route["route"],
            )
            return {
                "status": "vazia",
                "count": 0,
                "imported": 0,
                "not_imported": 0,
                "requires_human": False,
            }
        raise

    registry_result = _safe_record_import_contracts(preview, target, profile)
    if not registry_result.get("ok"):
        LOGGER.warning(
            "[%s] TOA automatico: bucket lido, mas registro persistente falhou: %s",
            profile.label,
            registry_result.get("error", "erro desconhecido"),
        )

    if not profile.close_enabled:
        raise ValueError(f"Importacao ainda nao habilitada para {profile.label}")
    if not OPERATION_GATE.acquire(timeout=300):
        raise RuntimeError(
            "O Imperium permaneceu ocupado por 5 minutos; rota nao importada"
        )
    started = time.monotonic()
    try:
        LOGGER.info(
            "[%s] TOA automatico: importando %s OS de %s",
            profile.label,
            len(preview.orders),
            route["route"],
        )
        try:
            result = profile.api.import_toa(preview)
        except Exception as exc:
            _safe_append_import_audit(
                profile,
                target,
                preview,
                time.monotonic() - started,
                error=exc,
            )
            raise
        _safe_append_import_audit(
            profile,
            target,
            preview,
            time.monotonic() - started,
            result=result,
        )
        issue_counts = import_issue_counts(result.get("orders", ()))
        requires_human = (
            bool(result.get("requires_human"))
            or int(result.get("not_imported", 0) or 0) > 0
            or any(issue_counts.values())
        )
        partial = bool(result.get("partial")) or requires_human
        return {
            "status": "parcial" if partial else "concluida",
            "count": int(result.get("count", len(preview.orders))),
            "imported": int(result.get("imported", 0)),
            "not_imported": int(result.get("not_imported", 0)),
            "excluded_count": len(preview.scope_exclusions),
            "scope_exclusions": list(preview.scope_exclusions),
            "requires_human": requires_human,
            "partial": partial,
            "issue_counts": issue_counts,
        }
    finally:
        OPERATION_GATE.release()


def _collect_toa_bucket_registry(
    route: dict[str, str],
    path: Path,
) -> dict:
    """Read a TOA bucket export and persist its contracts without writing Imperium."""
    target = IMPORT_TARGET_BY_KEY[route["target"]]
    profile = PROFILES[target["profile"]]
    try:
        preview = _scoped_import_preview(
            path.read_bytes(),
            path.name,
            profile,
        )
    except ValueError as exc:
        if "Nenhuma OS foi encontrada" in str(exc):
            LOGGER.info(
                "[%s] Coleta de bucket: %s sem OS",
                profile.label,
                route["route"],
            )
            return {
                "status": "vazia",
                "count": 0,
                "contracts": 0,
                "requires_human": False,
            }
        raise

    registry_result = _safe_record_import_contracts(preview, target, profile)
    if not registry_result.get("ok"):
        raise OSError(
            str(registry_result.get("error") or "Falha ao persistir contratos do bucket")
        )

    contracts = {
        str(getattr(order, "contract", "") or "").strip()
        for order in getattr(preview, "orders", ()) or ()
        if str(getattr(order, "contract", "") or "").strip()
    }
    LOGGER.info(
        "[%s] Coleta de bucket %s: %s OS / %s contratos guardados",
        profile.label,
        route["route"],
        len(getattr(preview, "orders", ()) or ()),
        len(contracts),
    )
    return {
        "status": "coletada",
        "count": len(getattr(preview, "orders", ()) or ()),
        "contracts": len(contracts),
        "recorded": int(registry_result.get("recorded", 0)),
        "excluded_count": len(getattr(preview, "scope_exclusions", ()) or ()),
        "requires_human": False,
    }


def _toa_document_matches_date(document: dict, expected_date: str) -> bool:
    expected = str(expected_date or "").strip()
    if not expected:
        return True
    for activity in document.get("activities", ()):
        if not isinstance(activity, dict):
            continue
        raw = str(activity.get("scheduled_date") or "").strip()
        for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
            try:
                parsed = dt.datetime.strptime(raw[:10], pattern).date().isoformat()
                if parsed == expected:
                    return True
                break
            except ValueError:
                continue
    return False


def _toa_cached_document(
    contract: str,
    *,
    max_age_seconds: int,
    expected_date: str = "",
) -> dict | None:
    try:
        document = TOA_CONNECTOR.lookup(
            contract,
            refresh=False,
            allow_stale=True,
        )
    except (OSError, RuntimeError, ValueError):
        return None
    if not isinstance(document, dict):
        return None
    if not _toa_connector_cache_is_fresh(
        document,
        max_age_seconds=max_age_seconds,
    ):
        return None
    if not _toa_document_matches_date(document, expected_date):
        return None
    return document


def _toa_document_is_final_for_date(
    document: dict,
    expected_date: str,
) -> bool:
    relevant: list[dict] = []
    for activity in document.get("activities", ()):
        if not isinstance(activity, dict):
            continue
        if expected_date:
            raw = str(activity.get("scheduled_date") or "").strip()
            matched = False
            for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
                try:
                    matched = (
                        dt.datetime.strptime(raw[:10], pattern).date().isoformat()
                        == expected_date
                    )
                    break
                except ValueError:
                    continue
            if not matched:
                continue
        relevant.append(activity)
    return bool(relevant) and all(
        toa_activity_is_complete(activity.get("status"))
        for activity in relevant
    )


def _toa_worker_document(
    contract: str,
    *,
    expected_date: str = "",
) -> tuple[dict, bool]:
    try:
        cached = TOA_CONNECTOR.lookup(
            contract,
            refresh=False,
            allow_stale=True,
        )
    except (OSError, RuntimeError, ValueError):
        cached = None

    if (
        isinstance(cached, dict)
        and _toa_document_matches_date(cached, expected_date)
    ):
        if (
            _toa_document_is_final_for_date(cached, expected_date)
            and _toa_connector_cache_is_fresh(cached, max_age_seconds=86400)
        ):
            return cached, False
        if _toa_connector_cache_is_fresh(cached, max_age_seconds=240):
            return cached, False

    return (
        TOA_CONNECTOR.lookup(
            contract,
            refresh=True,
            allow_stale=False,
        ),
        True,
    )


def _toa_record_due_minute(
    record: dict,
    now: dt.datetime,
) -> int | None:
    current = now.hour * 60 + now.minute
    for field in ("windows", "service_windows"):
        window_starts: list[int] = []
        values = record.get(field)
        if not isinstance(values, list):
            continue
        for raw_window in values:
            match = re.search(r"(?<!\d)(\d{1,2}):(\d{2})", str(raw_window or ""))
            if not match:
                continue
            hour, minute = map(int, match.groups())
            if hour > 23 or minute > 59:
                continue
            window_starts.append(hour * 60 + minute)
        if window_starts:
            due_windows = [value for value in window_starts if value <= current]
            return max(due_windows) if due_windows else None

    slots = record.get("review_slots")
    if not isinstance(slots, list):
        return None
    due_slots: list[int] = []
    for raw_slot in slots:
        match = re.fullmatch(r"(\d{1,2}):(\d{2})", str(raw_slot or "").strip())
        if not match:
            continue
        hour, minute = map(int, match.groups())
        if hour > 23 or minute > 59:
            continue
        value = hour * 60 + minute
        if value <= current:
            due_slots.append(value)
    return max(due_slots) if due_slots else None


def _toa_registry_record_needs_lookup(record: dict) -> bool:
    orders = record.get("orders")
    if not isinstance(orders, list):
        return True
    statuses = [
        str(order.get("activity_status") or "").strip()
        for order in orders
        if isinstance(order, dict)
        and str(order.get("activity_status") or "").strip()
    ]
    if not statuses:
        return True
    return any(toa_activity_is_complete(status) for status in statuses)


def _record_auto_improductive_close_report(
    profile: ProfileRuntime,
    order: Order,
    definition: CloseCode,
    *,
    observation: str,
    result: dict,
) -> None:
    report_date = dt.date.today()
    already_closed = bool(result.get("already_closed"))
    try:
        existing = profile.close_report.list(report_date)
        for record in existing:
            if (
                int(record.get("id_os") or 0) == int(order.id_os)
                and str(record.get("close_code") or "") == definition.code
                and str(record.get("attribution") or "").startswith(
                    "auto_improductive"
                )
                and str(record.get("state") or "") == "confirmed"
            ):
                return

        payload = _report_base(
            order,
            definition,
            transport="datasnap_auto",
            observation=observation,
        )
        payload["attribution"] = (
            "auto_improductive_observed"
            if already_closed
            else "auto_improductive"
        )
        record, _duplicate = profile.close_report.begin(
            payload,
            date=report_date,
            block_active_duplicate=False,
        )
        now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        if already_closed:
            category = "OBSERVED_CLOSED"
            category_label = "Ja estava baixada"
            message = (
                f"Auto-baixa confirmou que a OS ja estava fechada com o codigo "
                f"{definition.code}"
            )
            detail_text = (
                "Nenhuma nova baixa foi atribuida ao DOMINIUM; "
                "o estado fechado ja existia no Imperium."
            )
        else:
            category = "SUCCESS"
            category_label = "Baixada Auto"
            message = f"Auto-baixa confirmada com o codigo {definition.code}"
            detail_text = (
                "Baixa executada pelo worker automatico TOA -> Imperium."
            )
        profile.close_report.update(
            record["request_id"],
            {
                "state": "confirmed",
                "category": category,
                "category_label": category_label,
                "message": message,
                "detail": detail_text,
                "accepted_at": now,
                "confirmed_at": now,
                "safe_to_retry": False,
                "attribution": payload["attribution"],
            },
            date=report_date,
        )
    except Exception:
        LOGGER.exception(
            "[%s] Auto-baixa: a OS %s foi processada, mas o relatorio "
            "nao conseguiu registrar a auditoria",
            profile.label,
            order.num_os,
        )


def _auto_improductive_scan(
    controller: AutoImproductiveCloser,
) -> dict:
    now = dt.datetime.now().astimezone()
    scan_dates = (now.date(),)
    controller.prune_blocked_for_date(now.date())
    improductive_codes = {
        code: definition
        for code, definition in OFFICIAL_CLOSE_CODES.items()
        if not definition.productive
    }
    summary = {
        "ok": True,
        "closed": 0,
        "closed_new": 0,
        "already_closed": 0,
        "waiting_toa": 0,
        "productive_ignored": 0,
        "productive_cached": 0,
        "bucket_waiting": 0,
        "cache_hits": 0,
        "live_refreshes": 0,
        "unknown_code": 0,
        "blocked": 0,
        "datasnap_busy": 0,
        "lookup_errors": 0,
        "toa_busy_deferred": 0,
        "state_deferred": 0,
        "confirmation_uncertain": 0,
        "circuit_breaker": "",
        "profiles": {},
        "details": [],
        "waiting_items": [],
    }
    seen_targets: set[tuple[str, int, str]] = set()

    def publish_progress(*, force: bool = False) -> None:
        controller.publish_progress(summary, force=force)

    def detail(kind: str, profile: str, contract: str, **extra: object) -> None:
        if len(summary["details"]) < 200:
            summary["details"].append({
                "kind": kind,
                "profile": profile,
                "contract": contract,
                **extra,
            })
        publish_progress()

    for profile in PROFILES.values():
        if not controller.is_enabled():
            summary["stopped"] = True
            return summary
        profile_state = {
            "open_orders": 0,
            "contracts_due": 0,
            "bucket_waiting": 0,
            "closed": 0,
            "closed_new": 0,
            "already_closed": 0,
            "waiting_toa": 0,
            "busy_deferred": 0,
            "state_deferred": 0,
            "errors": 0,
        }
        summary["profiles"][profile.key] = profile_state
        if not profile.close_enabled:
            profile_state["error"] = "close_disabled"
            continue

        open_orders: list[Order] = []
        for report_date in scan_dates:
            if not OPERATION_GATE.acquire(blocking=False):
                summary["datasnap_busy"] += 1
                profile_state["errors"] += 1
                detail(
                    "datasnap_busy",
                    profile.key,
                    "",
                    date=report_date.isoformat(),
                )
                continue
            try:
                rows = profile.api.list_orders(
                    report_date,
                    status="field",
                    service_type="all",
                )
                open_orders.extend(rows)
                try:
                    OPERATIONAL_STORE.ingest_imperium_orders(
                        profile.key,
                        [
                            {
                                **order.to_dict(),
                                "date": report_date.isoformat(),
                            }
                            for order in rows
                        ],
                    )
                except Exception:
                    LOGGER.exception(
                        "[%s] Auto-baixa: falha ao registrar snapshot Imperium",
                        profile.label,
                    )
            except Exception as exc:
                profile_state["errors"] += 1
                detail(
                    "imperium_query_error",
                    profile.key,
                    "",
                    date=report_date.isoformat(),
                    error=str(exc),
                )
                LOGGER.exception(
                    "[%s] Auto-baixa improdutiva: falha ao consultar OS abertas",
                    profile.label,
                )
            finally:
                OPERATION_GATE.release()

        open_by_contract: dict[str, dict[str, Order]] = {}
        for order in open_orders:
            open_by_contract.setdefault(order.contract, {})[order.num_os] = order
        profile_state["open_orders"] = len(open_orders)
        if not open_orders:
            continue

        registry_records: list[dict] = []
        for report_date in scan_dates:
            state = TOA_CONTRACTS.public_state(
                profile=profile.key,
                date=report_date.isoformat(),
            )
            for record in state.get("records", []):
                if not isinstance(record, dict):
                    continue
                contract = str(record.get("contract") or "").strip()
                if not contract or contract not in open_by_contract:
                    continue
                if report_date == now.date():
                    if _toa_record_due_minute(record, now) is None:
                        continue
                    if not _toa_registry_record_needs_lookup(record):
                        summary["bucket_waiting"] += 1
                        profile_state["bucket_waiting"] += 1
                        if len(summary["waiting_items"]) < 1500:
                            statuses = sorted({
                                str(order.get("activity_status") or "").strip()
                                for order in record.get("orders", [])
                                if isinstance(order, dict)
                                and str(order.get("activity_status") or "").strip()
                            })
                            summary["waiting_items"].append({
                                "kind": "bucket_waiting",
                                "profile": profile.key,
                                "contract": contract,
                                "statuses": statuses,
                                "windows": list(record.get("windows") or ()),
                                "os_numbers": sorted(
                                    open_by_contract.get(contract, {}).keys()
                                ),
                            })
                        continue
                registry_records.append(record)

        contract_priority: dict[str, int] = {}
        contract_dates: dict[str, str] = {}
        today_text = now.date().isoformat()
        for record in registry_records:
            contract = str(record.get("contract") or "").strip()
            if not contract:
                continue
            record_date = str(record.get("date") or "").strip()
            due_minute = (
                _toa_record_due_minute(record, now)
                if record_date == today_text
                else -1
            )
            if record_date == today_text and due_minute is None:
                continue
            previous = contract_priority.get(contract)
            if previous is None or int(due_minute) > previous:
                contract_priority[contract] = int(due_minute)
                contract_dates[contract] = record_date
        due_contracts = sorted(
            contract_priority,
            key=lambda contract: (-contract_priority[contract], contract),
        )
        profile_state["contracts_due"] = len(due_contracts)
        publish_progress()

        for contract in due_contracts:
            if not controller.is_enabled():
                summary["stopped"] = True
                return summary
            try:
                document, refreshed = _toa_worker_document(
                    contract,
                    expected_date=contract_dates.get(contract, ""),
                )
                if refreshed:
                    summary["live_refreshes"] += 1
                else:
                    summary["cache_hits"] += 1
            except TOASecondaryBusyError as exc:
                summary["toa_busy_deferred"] += 1
                profile_state["busy_deferred"] += 1
                detail(
                    "toa_busy_deferred",
                    profile.key,
                    contract,
                    error=str(exc),
                )
                continue
            except Exception as exc:
                summary["lookup_errors"] += 1
                profile_state["errors"] += 1
                detail(
                    "toa_lookup_error",
                    profile.key,
                    contract,
                    error=str(exc),
                )
                continue

            activities = [
                activity
                for activity in document.get("activities", [])
                if isinstance(activity, dict)
            ]
            relevant = []
            for activity in activities:
                raw_date = str(activity.get("scheduled_date") or "").strip()
                scheduled = None
                for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
                    try:
                        scheduled = dt.datetime.strptime(
                            raw_date[:10],
                            pattern,
                        ).date()
                        break
                    except ValueError:
                        continue
                if scheduled in scan_dates:
                    relevant.append(activity)

            if not relevant:
                profile_state["errors"] += 1
                detail("toa_activity_date_missing", profile.key, contract)
                continue

            for activity in relevant:
                if not toa_activity_is_complete(activity.get("status")):
                    summary["waiting_toa"] += 1
                    profile_state["waiting_toa"] += 1
                    if len(summary["waiting_items"]) < 1500:
                        summary["waiting_items"].append({
                            "kind": "waiting_toa",
                            "profile": profile.key,
                            "contract": contract,
                            "status": str(activity.get("status") or ""),
                            "scheduled_date": str(
                                activity.get("scheduled_date") or ""
                            ),
                            "os_numbers": sorted(
                                open_by_contract.get(contract, {}).keys()
                            ),
                        })
                    detail(
                        "waiting_toa",
                        profile.key,
                        contract,
                        status=str(activity.get("status") or ""),
                        scheduled_date=str(activity.get("scheduled_date") or ""),
                    )
                    continue

                observation = str(
                    activity.get("technician_observation") or ""
                ).strip()
                tasks = activity.get("tasks")
                if not isinstance(tasks, list):
                    continue
                for task in tasks:
                    if not controller.is_enabled():
                        summary["stopped"] = True
                        return summary
                    if not isinstance(task, dict):
                        continue
                    num_os = re.sub(
                        r"\D",
                        "",
                        str(task.get("os_number") or ""),
                    )
                    code = str(task.get("close_code") or "").strip()
                    if not num_os:
                        continue
                    order = open_by_contract.get(contract, {}).get(num_os)
                    if order is None:
                        continue
                    if service_role(order.service) and "ADM" not in str(activity.get("route_name") or activity.get("bucket") or "").upper():
                        code = imperium_code(code)
                    target_key = (profile.key, order.id_os, code)
                    if target_key in seen_targets:
                        continue
                    seen_targets.add(target_key)

                    definition = improductive_codes.get(code)
                    if definition is None:
                        known = OFFICIAL_CLOSE_CODES.get(code)
                        if known is not None and known.productive:
                            summary["productive_ignored"] += 1
                            summary["productive_cached"] += 1
                            detail(
                                "productive_ignored",
                                profile.key,
                                contract,
                                os_number=num_os,
                                code=code,
                            )
                        else:
                            summary["unknown_code"] += 1
                            detail(
                                "unknown_code",
                                profile.key,
                                contract,
                                os_number=num_os,
                                code=code,
                            )
                        continue

                    block_key = (
                        f"{profile.key}:{today_text}:{order.id_os}:{code}"
                    )
                    if controller.is_blocked(block_key):
                        summary["blocked"] += 1
                        detail(
                            "blocked_no_retry",
                            profile.key,
                            contract,
                            os_number=num_os,
                            code=code,
                        )
                        continue

                    if not OPERATION_GATE.acquire(blocking=False):
                        summary["datasnap_busy"] += 1
                        detail(
                            "datasnap_busy",
                            profile.key,
                            contract,
                            os_number=num_os,
                            code=code,
                        )
                        continue
                    try:
                        LOGGER.info(
                            "[%s] Auto-baixa improdutiva: contrato %s OS %s codigo %s",
                            profile.label,
                            contract,
                            num_os,
                            code,
                        )
                        result = profile.api.close_improductive_catalog(
                            order,
                            code,
                            definition.description,
                            observation=observation,
                            report_date=now.date(),
                        )
                        _record_auto_improductive_close_report(
                            profile,
                            order,
                            definition,
                            observation=observation,
                            result=result,
                        )
                        controller.unblock(block_key)
                        already_closed = bool(result.get("already_closed"))
                        summary["closed"] += 1
                        profile_state["closed"] += 1
                        if already_closed:
                            summary["already_closed"] += 1
                            profile_state["already_closed"] += 1
                        else:
                            summary["closed_new"] += 1
                            profile_state["closed_new"] += 1
                        detail(
                            "closed",
                            profile.key,
                            contract,
                            os_number=num_os,
                            id_os=order.id_os,
                            code=code,
                            already_closed=already_closed,
                        )
                    except CloseConfirmationUncertainError as exc:
                        controller.block(
                            block_key,
                            str(exc),
                            metadata={
                                "profile": profile.key,
                                "contract": contract,
                                "id_os": order.id_os,
                                "os_number": num_os,
                                "code": code,
                                "report_date": today_text,
                            },
                        )
                        summary["blocked"] += 1
                        summary["confirmation_uncertain"] += 1
                        detail(
                            "uncertain_no_retry",
                            profile.key,
                            contract,
                            os_number=num_os,
                            code=code,
                            error=str(exc),
                        )
                        if _auto_improductive_should_trip_uncertain_circuit(
                            summary["confirmation_uncertain"]
                        ):
                            summary["ok"] = False
                            summary["circuit_breaker"] = "confirmation_uncertain"
                            detail(
                                "circuit_breaker",
                                profile.key,
                                contract,
                                os_number=num_os,
                                code=code,
                                reason=(
                                    "Duas baixas permaneceram EM CAMPO apos "
                                    "ApplyUpdates; auto-baixa pausada por seguranca"
                                ),
                            )
                            controller.set_enabled(False)
                            publish_progress(force=True)
                            return summary
                    except CloseStateIndeterminateError as exc:
                        summary["state_deferred"] += 1
                        profile_state["state_deferred"] += 1
                        detail(
                            "state_deferred",
                            profile.key,
                            contract,
                            os_number=num_os,
                            code=code,
                            error=str(exc),
                        )
                        LOGGER.info(
                            "[%s] Auto-baixa adiada: OS %s codigo %s: %s",
                            profile.label,
                            num_os,
                            code,
                            exc,
                        )
                    except CloseStateConflictError as exc:
                        controller.block(
                            block_key,
                            str(exc),
                            metadata={
                                "profile": profile.key,
                                "contract": contract,
                                "id_os": order.id_os,
                                "os_number": num_os,
                                "code": code,
                                "report_date": today_text,
                            },
                        )
                        summary["blocked"] += 1
                        detail(
                            "state_conflict",
                            profile.key,
                            contract,
                            os_number=num_os,
                            code=code,
                            error=str(exc),
                        )
                    except CloseCodeUnavailableError as exc:
                        controller.block(
                            block_key,
                            f"unsupported_close_code_for_service:{code}; "
                            "manual_review_required",
                            metadata={
                                "profile": profile.key,
                                "contract": contract,
                                "id_os": order.id_os,
                                "os_number": num_os,
                                "code": code,
                                "report_date": today_text,
                            },
                        )
                        summary["blocked"] += 1
                        detail(
                            "unsupported_service_code",
                            profile.key,
                            contract,
                            os_number=num_os,
                            code=code,
                            error=str(exc),
                        )
                        LOGGER.warning(
                            "[%s] Auto-baixa enviada para revisao manual: "
                            "OS %s codigo %s indisponivel para o servico",
                            profile.label,
                            num_os,
                            code,
                        )
                    except (DataSnapError, OSError, ValueError) as exc:
                        profile_state["errors"] += 1
                        detail(
                            "close_error",
                            profile.key,
                            contract,
                            os_number=num_os,
                            code=code,
                            error=str(exc),
                        )
                        LOGGER.warning(
                            "[%s] Auto-baixa improdutiva retida: OS %s codigo %s: %s",
                            profile.label,
                            num_os,
                            code,
                            exc,
                        )
                    finally:
                        OPERATION_GATE.release()

    summary["ok"] = all(
        int(value.get("errors", 0)) == 0
        for value in summary["profiles"].values()
    )
    publish_progress(force=True)
    return summary


AUTO_IMPRODUCTIVE_UNCERTAIN_LIMIT = 2


def _auto_improductive_should_trip_uncertain_circuit(count: int) -> bool:
    return int(count) >= AUTO_IMPRODUCTIVE_UNCERTAIN_LIMIT


AUTO_IMPRODUCTIVE_CLOSER = AutoImproductiveCloser(
    ROOT / "config" / "auto_improductive_close_state.json",
    LOG_ROOT / "auto-improductive-close.jsonl",
    _auto_improductive_scan,
    interval_seconds=300,
    logger=LOGGER,
)
AUTO_IMPRODUCTIVE_CLOSER.prune_blocked_for_date(dt.date.today())

TOA_AUTOMATION = TOAAutomation(ROOT, _automatic_toa_import, logger=LOGGER)

TOA_BUCKET_AUTOMATION = TOAAutomation(
    ROOT,
    _collect_toa_bucket_registry,
    logger=LOGGER,
    exporter_factory=TOAExistingSessionExporter,
    times=BUCKET_COLLECTION_TIMES,
    export_subdir="toa-bucket-exports",
    history_filename="toa-bucket-collection.jsonl",
    state_filename="toa_bucket_collection_state.json",
    requires_credentials=False,
)


def _auto_improductive_public_state() -> dict:
    state = AUTO_IMPRODUCTIVE_CLOSER.public_state()
    state["bucket_collection"] = TOA_BUCKET_AUTOMATION.public_state()
    return state


def _set_auto_improductive_enabled(enabled: bool) -> dict:
    state = AUTO_IMPRODUCTIVE_CLOSER.set_enabled(enabled)
    if enabled:
        TOA_BUCKET_AUTOMATION.start()
        TOA_BUCKET_AUTOMATION.trigger("auto-improductive-enabled")
    else:
        TOA_BUCKET_AUTOMATION.stop()
    state["bucket_collection"] = TOA_BUCKET_AUTOMATION.public_state()
    return state


def _validated_remote_toa_automation_base(value: object) -> str:
    base = str(value or "").strip().rstrip("/")
    parsed = urlparse(base)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise RuntimeError(
            "DOMINIUM_TOA_AUTOMATION_REMOTE deve ser uma origem HTTP/HTTPS valida"
        )
    return base


REMOTE_TOA_AUTOMATION_BASE = _validated_remote_toa_automation_base(
    os.getenv("DOMINIUM_TOA_AUTOMATION_REMOTE", "http://192.168.0.6:8787")
)
REMOTE_TOA_AUTOMATION_CLIENT = socket.gethostname().strip().upper()


def _remote_toa_automation_request(path: str, method: str = "GET") -> dict:
    request = Request(
        f"{REMOTE_TOA_AUTOMATION_BASE}{path}",
        data=b"{}" if method == "POST" else None,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Dominium-Client": REMOTE_TOA_AUTOMATION_CLIENT,
        },
        method=method,
    )
    try:
        with urlopen(request, timeout=15) as response:  # nosec B310
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Servidor TOA respondeu HTTP {exc.code}: {detail[:240]}") from exc
    except URLError as exc:
        raise RuntimeError(f"Servidor TOA indisponivel: {exc.reason}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("Servidor TOA retornou resposta invalida")
    payload["remote_server"] = True
    return payload


def _bulk_preview_rows(preview: object, status: str) -> list[dict]:
    return [
        {
            **order.to_dict(),
            "import_status": status,
            "imported": False,
        }
        for order in getattr(preview, "orders", ())
    ]


def _confirm_bulk_creation(
    profile: ProfileRuntime,
    preview: object,
    delays: tuple[float, ...] = (0.0, 2.0, 5.0),
) -> dict | None:
    expected = {
        (str(order.os_number), str(order.contract)): order
        for order in getattr(preview, "orders", ())
    }
    if not expected:
        return None

    for attempt, delay in enumerate(delays, start=1):
        if delay > 0:
            time.sleep(delay)
        try:
            current_orders = profile.api.list_orders(dt.date.today())
        except (DataSnapError, ImperiumHTTPError, OSError) as exc:
            LOGGER.warning(
                "[%s] Confirmacao da criacao falhou na tentativa %s/%s: %s",
                profile.label,
                attempt,
                len(delays),
                exc,
            )
            continue

        by_key = {
            (str(order.num_os), str(order.contract)): order
            for order in current_orders
        }
        if not expected.keys() <= by_key.keys():
            LOGGER.info(
                "[%s] Criacao ainda nao localizada na tentativa %s/%s: %s de %s OS",
                profile.label,
                attempt,
                len(delays),
                len(expected.keys() & by_key.keys()),
                len(expected),
            )
            continue

        with profile.cache_lock:
            profile.order_cache.clear()
            profile.order_cache.update(
                {order.id_os: order for order in current_orders}
            )
            profile.cache_date = dt.date.today()
            profile.cache_generation = getattr(
                profile,
                "cache_generation",
                0,
            ) + 1
        rows = [
            {
                **order.to_dict(),
                "import_status": "CRIADA; CONFIRMADA APOS RESPOSTA INCOMPLETA",
                "imported": True,
            }
            for order in getattr(preview, "orders", ())
        ]
        LOGGER.info(
            "[%s] Criacao confirmada por consulta: %s OS localizadas",
            profile.label,
            len(rows),
        )
        return {
            "ok": True,
            "count": len(rows),
            "imported": len(rows),
            "not_imported": 0,
            "confirmed_after_incomplete_response": True,
            "orders": rows,
        }
    return None


# =============================================================================
# IMPERIUM | ESTOQUE, MATERIAIS E VINCULOS COM TECNICOS
# =============================================================================
def _material_assignment_path(profile: ProfileRuntime) -> Path:
    return profile.log_root / f"miscelaneas-toa-{dt.date.today():%Y%m%d}.json"


def _load_material_assignments(profile: ProfileRuntime) -> dict[str, dict]:
    try:
        values = json.loads(
            _material_assignment_path(profile).read_text(encoding="utf-8")
        )
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}
    if not isinstance(values, dict):
        return {}
    return {
        str(key): value
        for key, value in values.items()
        if isinstance(value, dict)
    }


def _material_assignment(profile: ProfileRuntime, paste_key: str) -> dict | None:
    with MATERIAL_ASSIGNMENT_LOCK:
        return _load_material_assignments(profile).get(paste_key)


def _save_material_assignment(
    profile: ProfileRuntime,
    paste_key: str,
    order: Order,
) -> None:
    with MATERIAL_ASSIGNMENT_LOCK:
        values = _load_material_assignments(profile)
        values[paste_key] = {
            "os_number": order.num_os,
            "id_os": order.id_os,
            "at": dt.datetime.now().isoformat(timespec="seconds"),
        }
        path = _material_assignment_path(profile)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(values, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        temporary.replace(path)


def _material_paste_key(text: str) -> str:
    normalized = " ".join(text.upper().split()).encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def _error_category(message: str) -> tuple[str, str]:
    normalized = "".join(
        character
        for character in unicodedata.normalize("NFD", message)
        if not unicodedata.combining(character)
    ).upper()
    if any(
        marker in normalized
        for marker in (
            "COMPLEMENTO DAS MISCELANEAS",
            "COMPLEMENTO DE MISCELANEAS",
            "TRANSFERENCIA DE MISCELANEAS",
        )
    ):
        return "MATERIAL", "Movimentacao de material"
    if any(
        marker in normalized
        for marker in (
            "NAO CONFIRMOU A BAIXA",
            "APPLYUPDATES",
            "NO RESULT",
            "UNEXPECTED RESULT PACKET",
        )
    ):
        return "BAIXA", "Baixa nao confirmada"
    if any(
        marker in normalized
        for marker in (
            "TIMED OUT",
            "TIMEOUT",
            "WINERROR 10060",
            "GETADDRINFO",
            "CONECTAR AO SERVIDOR",
            "CONNECTION RESET",
            "CONNECTION REFUSED",
            "HOST CONECTADO NAO RESPONDEU",
        )
    ):
        return "CONEXAO", "Conexao"
    if any(
        marker in normalized
        for marker in (
            "SERIAL",
            "EQUIPAMENTO",
            "ESTOQUE DO INSTALADOR",
        )
    ):
        return "EQUIPAMENTO", "Equipamento"
    return "API", "API Imperium"


def _exception_detail(exc: BaseException) -> str:
    messages: list[str] = []
    current: BaseException | None = exc
    while current is not None:
        message = str(current).strip()
        if message and message not in messages:
            messages.append(message)
        current = current.__cause__
    return " | ".join(messages)[:1000]


def _record_failure(
    profile: ProfileRuntime,
    order: Order,
    exc: BaseException,
    close_code: str,
) -> dict:
    detail = _exception_detail(exc)
    category, category_label = _error_category(detail)
    now = dt.datetime.now().isoformat(timespec="seconds")
    with profile.failure_lock:
        _ensure_failure_day(profile)
        previous = profile.failure_cache.get(order.id_os, {})
        value = {
            **order.to_dict(),
            "close_code": close_code,
            "category": category,
            "category_label": category_label,
            "error": str(exc),
            "detail": detail,
            "attempts": int(previous.get("attempts", 0)) + 1,
            "first_at": previous.get("first_at", now),
            "last_at": now,
        }
        profile.failure_cache[order.id_os] = value
        _persist_failures(profile)
        return value.copy()


def _resolve_failure(profile: ProfileRuntime, id_os: int) -> None:
    with profile.failure_lock:
        _ensure_failure_day(profile)
        if profile.failure_cache.pop(id_os, None) is not None:
            _persist_failures(profile)


def _reconcile_failures(profile: ProfileRuntime, orders: list[Order]) -> None:
    active = {order.id_os: order for order in orders}
    audit_path = profile.log_root / f"baixas-{dt.date.today():%Y%m%d}.csv"
    latest: dict[int, dict] = {}
    attempts: dict[int, int] = {}
    try:
        with audit_path.open(encoding="utf-8", newline="") as source:
            for row in csv.DictReader(source):
                try:
                    id_os = int(row["IdOS"])
                except (KeyError, TypeError, ValueError):
                    continue
                latest[id_os] = row
                if row.get("Resultado") == "FALHA":
                    attempts[id_os] = attempts.get(id_os, 0) + 1
    except FileNotFoundError:
        pass

    changed = False
    now = dt.datetime.now().isoformat(timespec="seconds")
    with profile.failure_lock:
        _ensure_failure_day(profile)
        for id_os in list(profile.failure_cache):
            if id_os not in active:
                del profile.failure_cache[id_os]
                changed = True
        for id_os, row in latest.items():
            if (
                row.get("Resultado") != "FALHA"
                or id_os not in active
                or id_os in profile.failure_cache
            ):
                continue
            detail = row.get("Detalhe", "") or "Baixa nao confirmada"
            close_code = row.get("Codigo", "106") or "106"
            category, category_label = _error_category(detail)
            order = active[id_os]
            profile.failure_cache[id_os] = {
                **order.to_dict(),
                "close_code": close_code,
                "category": category,
                "category_label": category_label,
                "error": (
                    "O servidor nao confirmou a baixa com o codigo "
                    f"{close_code}"
                ),
                "detail": detail,
                "attempts": attempts.get(id_os, 1),
                "first_at": row.get("DataHora", now),
                "last_at": row.get("DataHora", now),
            }
            changed = True
        if changed:
            _persist_failures(profile)


def _failure_list(profile: ProfileRuntime) -> list[dict]:
    with profile.failure_lock:
        _ensure_failure_day(profile)
        return sorted(
            (value.copy() for value in profile.failure_cache.values()),
            key=lambda value: value.get("last_at", ""),
            reverse=True,
        )


# =============================================================================
# IMPERIUM | CLIENTE HTTP E CANAL OPERACIONAL
# =============================================================================
def _official_http_client(profile_key: str) -> ImperiumHTTPClient:
    with OFFICIAL_HTTP_LOCK:
        if profile_key not in OFFICIAL_HTTP_CLIENTS:
            if not OFFICIAL_HTTP_CREDENTIALS.is_file():
                raise ValueError("Credenciais da integracao IMPERIUM nao configuradas")
            credentials = load_credentials(OFFICIAL_HTTP_CREDENTIALS)
            OFFICIAL_HTTP_CLIENTS[profile_key] = ImperiumHTTPClient(
                credentials["username"],
                credentials["password"],
                tenant=profile_key,
                timeout=45,
            )
        return OFFICIAL_HTTP_CLIENTS[profile_key]


def _clean_operational_technician_name(name: str) -> str:
    norm = normalize_technician(name)
    cleaned = re.sub(
        r"\b(DESC|DESCONEXAO|DESCONEXOES|RETIRADA|RETIRADAS|MDU|FTTH|GPON|PRE|POS|MAN|EQUIPE)\b",
        " ",
        norm,
    )
    return " ".join(cleaned.split())


def _same_technician_name(current_name: str, captured_name: str) -> bool:
    current_key = normalize_technician(current_name)
    captured_key = normalize_technician(captured_name)
    if not current_key or not captured_key:
        return False
    if current_key.startswith(captured_key) or captured_key.startswith(current_key):
        return True

    c_clean = _clean_operational_technician_name(current_name)
    cap_clean = _clean_operational_technician_name(captured_name)
    if c_clean and cap_clean and (c_clean.startswith(cap_clean) or cap_clean.startswith(c_clean)):
        return True

    ignored = {"DA", "DAS", "DE", "DO", "DOS"}
    current_tokens = [item for item in (c_clean or current_key).split() if item not in ignored]
    captured_tokens = [item for item in (cap_clean or captured_key).split() if item not in ignored]
    if not current_tokens or not captured_tokens:
        return False
    first_name_close = difflib.SequenceMatcher(
        None,
        current_tokens[0],
        captured_tokens[0],
    ).ratio() >= 0.88
    shared_surnames = set(current_tokens[1:]) & set(captured_tokens[1:])
    return bool(first_name_close and shared_surnames)


def _technician_by_current_name(name: str) -> dict | None:
    exact = TECHNICIANS.resolve(name)
    if exact is not None:
        return exact

    cleaned_name = _clean_operational_technician_name(name)
    if cleaned_name:
        exact_cleaned = TECHNICIANS.resolve(cleaned_name)
        if exact_cleaned is not None:
            return exact_cleaned

    key = normalize_technician(name)
    cleaned_key = cleaned_name or key
    if not cleaned_key:
        return None

    all_techs = TECHNICIANS.public_dict().get("technicians", [])

    prefix_matches: list[tuple[int, dict]] = []
    for technician in all_techs:
        candidate_name = technician.get("name", "")
        candidate_key = normalize_technician(candidate_name)
        candidate_cleaned = _clean_operational_technician_name(candidate_name)
        if not candidate_key:
            continue
        for k in (cleaned_key, key):
            for ck in (candidate_key, candidate_cleaned):
                if ck.startswith(k) or k.startswith(ck):
                    prefix_matches.append((min(len(k), len(ck)), technician))
                    break

    if prefix_matches:
        best_score = max(score for score, _technician in prefix_matches)
        best_matches = [
            technician
            for score, technician in prefix_matches
            if score == best_score
        ]
        unique_matches = {t["login"]: t for t in best_matches}
        if len(unique_matches) == 1:
            return next(iter(unique_matches.values()))

    ignored = {"DA", "DAS", "DE", "DO", "DOS"}
    current_tokens = [item for item in cleaned_key.split() if item not in ignored]
    if len(current_tokens) >= 2:
        token_matches: list[dict] = []
        for technician in all_techs:
            candidate_tokens = [
                item
                for item in normalize_technician(technician.get("name", "")).split()
                if item not in ignored
            ]
            if not candidate_tokens:
                continue
            if set(current_tokens).issubset(set(candidate_tokens)):
                token_matches.append(technician)
            elif _same_technician_name(cleaned_key, technician.get("name", "")):
                token_matches.append(technician)

        unique_token_matches = {t["login"]: t for t in token_matches}
        if len(unique_token_matches) == 1:
            return next(iter(unique_token_matches.values()))
        elif len(unique_token_matches) > 1:
            best_by_tokens = max(
                unique_token_matches.values(),
                key=lambda t: (
                    1 if "MDU" in t.get("teams", []) else 0,
                    len(set(current_tokens) & set(normalize_technician(t.get("name", "")).split())),
                ),
            )
            return best_by_tokens

    return None


def _cached_stock_technicians(
    profile: ProfileRuntime,
    *,
    max_age: float = 300.0,
) -> list[dict]:
    now = time.monotonic()
    with profile.cache_lock:
        cached = getattr(profile, "_stock_technicians_cache", None)
        if cached is not None and (now - cached[0]) < max_age:
            return cached[1]
    technicians = profile.api.list_stock_technicians()
    with profile.cache_lock:
        profile._stock_technicians_cache = (now, technicians)
    return technicians


TOA_IMPERIUM_INSTALLER_ALIASES: dict[str, tuple[str, ...]] = {
    "ESLI MELQUISEDEQUE DA SILVA": ("MELQUISEDEQUE",),
    "SOMERREGILSON DA SILVA MEDEIROS": ("SONERREGILSON",),
    "SIDNEY DOMINGOS DA SILVA": ("ALTAMIR AVILA",),
}


def _resolve_imperium_installer_for_toa(
    profile: ProfileRuntime,
    toa_technician: dict,
) -> tuple[dict | None, str]:
    """Resolve a TOA technician dictionary to a single Imperium StockTechnician.

    Returns (stock_tech_dict, match_method) if unambiguously resolved, or
    (None, reason) if not found or ambiguous.
    """
    login = str(
        toa_technician.get("login")
        or toa_technician.get("external_id")
        or ""
    ).strip().upper()
    name = str(toa_technician.get("name") or "").strip()

    canonical_name = ""
    if login and re.fullmatch(r"Z\d+", login):
        resolved = TECHNICIANS.resolve(login)
        if resolved:
            canonical_name = str(resolved.get("name") or "").strip()

    names_to_try = [n for n in [name, canonical_name] if n]
    if not names_to_try and not login:
        return None, "no_technician_info"

    try:
        stock_techs = _cached_stock_technicians(profile)
    except Exception as exc:
        LOGGER.warning(
            "[%s] Falha ao listar estoques de tecnicos: %s",
            profile.label,
            exc,
        )
        return None, f"stock_list_failed: {exc}"

    # Strategy 0: aliases operacionais explicitamente aprovados.
    alias_names = TOA_IMPERIUM_INSTALLER_ALIASES.get(normalize_technician(name), ())
    if alias_names:
        alias_norms = {normalize_technician(alias) for alias in alias_names if alias}
        alias_matches = [
            st for st in stock_techs
            if normalize_technician(st.get("technician_name", "")) in alias_norms
            or normalize_technician(st.get("stock_name", "")) in alias_norms
        ]
        unique_aliases = {c["installer_id"]: c for c in alias_matches if c.get("installer_id")}
        if len(unique_aliases) == 1:
            return next(iter(unique_aliases.values())), "explicit_alias"
        if len(unique_aliases) > 1:
            return None, f"ambiguous_alias_{len(unique_aliases)}"

    # Strategy 1: exact normalized match on technician_name or stock_name
    exact_matches: list[dict] = []
    for st in stock_techs:
        st_norm = normalize_technician(st.get("technician_name", ""))
        st_stock_norm = normalize_technician(st.get("stock_name", ""))
        for n in names_to_try:
            n_norm = normalize_technician(n)
            if n_norm and (st_norm == n_norm or st_stock_norm == n_norm):
                exact_matches.append(st)
                break
    unique_exact = {c["installer_id"]: c for c in exact_matches if c.get("installer_id")}
    if len(unique_exact) == 1:
        return next(iter(unique_exact.values())), "exact"
    elif len(unique_exact) > 1:
        return None, f"ambiguous_exact_{len(unique_exact)}"

    # Strategy 2: _same_technician_name
    same_matches: list[dict] = []
    for st in stock_techs:
        for n in names_to_try:
            if _same_technician_name(st.get("technician_name", ""), n) or _same_technician_name(st.get("stock_name", ""), n):
                same_matches.append(st)
                break
    unique_same = {c["installer_id"]: c for c in same_matches if c.get("installer_id")}
    if len(unique_same) == 1:
        return next(iter(unique_same.values())), "same_name"
    elif len(unique_same) > 1:
        return None, f"ambiguous_same_{len(unique_same)}"

    # Strategy 3: token subset match (at least 2 non-ignored tokens)
    ignored = {"DA", "DAS", "DE", "DO", "DOS"}
    token_matches: list[dict] = []
    for st in stock_techs:
        st_tokens = set(normalize_technician(st.get("technician_name", "")).split()) - ignored
        for n in names_to_try:
            n_tokens = set(normalize_technician(n).split()) - ignored
            if len(n_tokens) >= 2 and n_tokens.issubset(st_tokens):
                token_matches.append(st)
                break
    unique_tokens = {c["installer_id"]: c for c in token_matches if c.get("installer_id")}
    if len(unique_tokens) == 1:
        return next(iter(unique_tokens.values())), "token_subset"
    elif len(unique_tokens) > 1:
        return None, f"ambiguous_tokens_{len(unique_tokens)}"

    return None, "not_found"


def _reconcile_order_installer_with_toa(
    profile: ProfileRuntime,
    order: Order,
    body: dict,
    report_date: dt.date,
    *,
    gate_already_acquired: bool = False,
    allow_imported_unproductive_alias: bool = False,
) -> dict | None:
    """Ensure the order installer in Imperium matches the technician in TOA.

    If TOA diverges from Imperium, reassigns the order in Imperium to the TOA
    technician before stock validation or close dispatch.
    """
    # 1. Extract TOA technician information
    toa_tech: dict | None = None
    candidate_tech = body.get("toa_technician") or body.get("assigned_technician")
    if isinstance(candidate_tech, dict) and (
        candidate_tech.get("name")
        or candidate_tech.get("login")
        or candidate_tech.get("external_id")
        or candidate_tech.get("id")
    ):
        toa_tech = candidate_tech
    if toa_tech is None:
        evidence = _live_technician_evidence(profile, order)
        if evidence:
            toa_tech = {
                "name": evidence.get("technician_name", ""),
                "login": evidence.get("technician_login", ""),
                "external_id": evidence.get("technician_login", ""),
            }

    if toa_tech is None or not (
        toa_tech.get("name")
        or toa_tech.get("login")
        or toa_tech.get("external_id")
    ):
        return None

    # 2. Check authoritative installer in Imperium
    current_installer = profile.api.order_installer(order)
    current_installer_id = int(current_installer.get("installer_id") or 0)
    current_installer_name = str(current_installer.get("installer_name") or "").strip()

    toa_name = str(toa_tech.get("name") or "").strip()
    toa_login = str(
        toa_tech.get("login") or toa_tech.get("external_id") or ""
    ).strip().upper()
    batch = body.get("adhesion_batch") is True
    if batch and toa_login:
        canonical = _technician_by_current_name(current_installer_name) or {}
        current_login = str(canonical.get("login") or "").strip().upper()
        if current_login:
            if current_login == toa_login:
                return current_installer
            raise InstallerMismatchUnresolvedError(
                f"OS {order.num_os}: Imperium {current_installer_name} ({current_login}); TOA {toa_login}."
            )

    # Check if current Imperium installer already matches TOA
    if toa_name and _same_technician_name(current_installer_name, toa_name):
        return current_installer
    if toa_login and re.fullmatch(r"Z\d+", toa_login):
        resolved_tech = TECHNICIANS.resolve(toa_login)
        if resolved_tech:
            canon_name = str(resolved_tech.get("name") or "").strip()
            if canon_name and _same_technician_name(current_installer_name, canon_name):
                return current_installer

    if allow_imported_unproductive_alias and matches_imported_unproductive_alias(
        profile.key, order, report_date, toa_tech, current_installer_id, current_installer_name,
        _enrich_orders(profile, report_date, [order])[0],
    ):
        return current_installer
    if batch:
        raise InstallerMismatchUnresolvedError(
            f"OS {order.num_os}: vinculo do instalador {current_installer_name} "
            f"com o login TOA {toa_login or 'nao informado'} nao confirmado."
        )

    # 3. Mismatch detected! Check if installer change is enabled
    if not getattr(profile, "installer_change_enabled", False):
        raise InstallerMismatchUnresolvedError(
            f"Divergencia de instalador na OS {order.num_os}: TOA atribui a "
            f"'{toa_name or toa_login}', mas Imperium esta com '{current_installer_name}'; "
            "a alteracao de instalador nao esta habilitada nesta base"
        )

    # 4. Resolve target installer in Imperium
    target_stock_tech, match_method = _resolve_imperium_installer_for_toa(
        profile,
        toa_tech,
    )
    if target_stock_tech is None:
        raise InstallerMismatchUnresolvedError(
            f"Divergencia de instalador na OS {order.num_os}: TOA atribui a "
            f"'{toa_name or toa_login}', mas Imperium esta com '{current_installer_name}'. "
            f"O tecnico do TOA nao foi localizado de forma unica no Imperium ({match_method})"
        )

    target_installer_id = int(target_stock_tech["installer_id"])
    target_installer_name = str(
        target_stock_tech.get("technician_name")
        or target_stock_tech.get("stock_name")
        or ""
    ).strip()

    if target_installer_id == current_installer_id:
        return current_installer

    # 5. Execute reassignment
    LOGGER.warning(
        "[%s] Divergencia na OS %s (contrato %s): Imperium está com %s (ID %s), "
        "mas TOA atribui a %s (ID %s). Alterando instalador no Imperium antes da baixa...",
        profile.label,
        order.num_os,
        order.contract,
        current_installer_name,
        current_installer_id,
        target_installer_name,
        target_installer_id,
    )

    gate_acquired = False
    if not gate_already_acquired:
        if not OPERATION_GATE.acquire(timeout=20.0):
            raise InstallerReassignmentFailedError(
                "Outra operacao DataSnap esta em andamento; "
                "nao foi possivel alterar o instalador no Imperium"
            )
        gate_acquired = True
    try:
        profile.api.change_order_installer(order.id_os, target_installer_id)
    except Exception as exc:
        raise InstallerReassignmentFailedError(
            f"Falha ao alterar instalador da OS {order.num_os} para "
            f"{target_installer_name} (ID {target_installer_id}): {exc}"
        ) from exc
    finally:
        if gate_acquired:
            OPERATION_GATE.release()

    # 6. Verify confirmation
    confirmed = profile.api.order_installer(order)
    confirmed_id = int(confirmed.get("installer_id") or 0)
    if confirmed_id != target_installer_id:
        raise InstallerReassignmentUnconfirmedError(
            f"Alteracao de instalador solicitada para {target_installer_name} "
            f"(ID {target_installer_id}), mas confirmacao retornou "
            f"{confirmed.get('installer_name')} (ID {confirmed_id})"
        )

    # 7. Update cache
    with profile.cache_lock:
        profile.installer_overrides[order.id_os] = target_installer_name

    LOGGER.warning(
        "[%s] Instalador da OS %s alterado com sucesso para %s (ID %s)",
        profile.label,
        order.num_os,
        target_installer_name,
        target_installer_id,
    )
    return confirmed


def _official_technician_code(
    profile: ProfileRuntime,
    order: Order,
    scheduled_date: dt.date,
    body: dict | None = None,
    *,
    allow_imported_unproductive_alias: bool = False,
) -> tuple[str, str, int]:
    current = profile.api.order_installer(order)
    current_name = str(current.get("installer_name", "")).strip()
    try:
        installer_id = int(current.get("installer_id", 0))
    except (TypeError, ValueError):
        installer_id = 0
    if installer_id <= 0:
        raise ValueError("O instalador atual da OS nao possui ID valido no Imperium")

    supplied = body.get("toa_technician") if isinstance(body, dict) else None
    if isinstance(supplied, dict) and body.get("adhesion_batch") is True:
        supplied_login = str(supplied.get("external_id") or supplied.get("login") or "").strip().upper()
        canonical = _technician_by_current_name(current_name) or {}
        current_login = str(canonical.get("login") or "").strip().upper()
        if supplied_login and current_login:
            if current_login != supplied_login:
                raise InstallerMismatchUnresolvedError(
                    f"OS {order.num_os}: Imperium {current_name} ({current_login}); TOA {supplied_login}."
                )
            return current_login, current_name, installer_id

    enriched = _enrich_orders(profile, scheduled_date, [order])[0]
    if allow_imported_unproductive_alias and matches_imported_unproductive_alias(
        profile.key, order, scheduled_date, supplied, installer_id, current_name, enriched,
    ):
        return str(enriched["technician_login"]).strip().upper(), current_name, installer_id
    captured_login = str(enriched.get("technician_login", "")).strip().upper()
    captured_name = str(enriched.get("technician", "")).strip()
    if not captured_login:
        live_evidence = _live_technician_evidence(profile, order)
        if live_evidence:
            captured_login = str(
                live_evidence.get("technician_login") or ""
            ).strip().upper()
            captured_name = str(
                live_evidence.get("technician_name") or ""
            ).strip()

    if (not captured_login or not captured_name) and isinstance(body, dict):
        toa_tech = body.get("toa_technician") or body.get("assigned_technician")
        if isinstance(toa_tech, dict):
            body_login = str(
                toa_tech.get("login") or toa_tech.get("external_id") or ""
            ).strip().upper()
            body_name = str(toa_tech.get("name") or "").strip()
            if not captured_login and body_login:
                captured_login = body_login
            if not captured_name and body_name:
                captured_name = body_name

    if captured_login and re.fullmatch(r"Z\d+", captured_login):
        if not captured_name or _same_technician_name(current_name, captured_name):
            return captured_login, current_name or captured_name, installer_id

    if ADHESION_TECHNICIAN_EVIDENCE.matches(
        getattr(profile, "key", ""), order, scheduled_date, supplied,
        installer_id, lambda: profile.api.list_stock_technicians(),
    ):
        login = str(supplied.get("external_id") or supplied.get("login")).strip().upper()
        return login, current_name, installer_id

    technician = _technician_by_current_name(current_name)
    if technician is None:
        fallback = TECHNICIANS.resolve(enriched.get("technician_login", ""))
        fallback_name = str((fallback or {}).get("name", "")).strip()
        current_key = normalize_technician(current_name)
        fallback_key = normalize_technician(fallback_name)
        if fallback and current_key and (
            fallback_key.startswith(current_key) or current_key.startswith(fallback_key)
        ):
            technician = fallback
    if technician is None:
        if captured_login and re.fullmatch(r"Z\d+", captured_login):
            return captured_login, current_name, installer_id
        order_login = str(getattr(order, "technician_login", "") or "").strip().upper()
        if order_login and re.fullmatch(r"Z\d+", order_login):
            return order_login, current_name, installer_id
        raise ValueError(
            f"Nao foi possivel relacionar o instalador atual da OS ({current_name}) a um login Z"
        )
    login = str(technician.get("login", "")).strip().upper()
    if not login:
        if captured_login and re.fullmatch(r"Z\d+", captured_login):
            return captured_login, current_name, installer_id
        raise ValueError("O instalador atual da OS nao possui login cadastrado")
    return login, current_name or str(technician.get("name", "")), installer_id


def _inherited_unproductive_installer(profile, order, close_definition, body, scheduled_date):
    source_number = str(body.get("inherited_close_from_os") or "").strip()
    if not source_number:
        return None
    if (
        profile.key != "natal" or body.get("adhesion_batch") is not True
        or close_definition.productive or not is_code_only_adhesion_service(order.service)
        or not re.fullmatch(r"\d{5,18}", source_number) or source_number == order.num_os
    ):
        raise ValueError("Heranca de codigo improdutivo invalida para esta OS")
    sources = {
        int(record.get("id_os") or 0): record
        for record in profile.close_report.list(scheduled_date)
        if str(record.get("num_os")) == source_number and str(record.get("contract")) == order.contract
        and str(record.get("close_code")) == close_definition.code and record.get("state") == "confirmed"
    }
    if len(sources) != 1 or 0 in sources or order.id_os in sources:
        raise ValueError("A baixa da OS principal ainda nao foi confirmada com o mesmo codigo")
    source_order = _confirmation_order(next(iter(sources.values())))
    source = profile.api.order_installer(source_order)
    current = profile.api.order_installer(order)
    installer_id = int(current.get("installer_id") or 0)
    name = str(current.get("installer_name") or "").strip()
    if not installer_id or installer_id != int(source.get("installer_id") or 0):
        raise ValueError("OS principal e acompanhante possuem instaladores diferentes no Imperium")
    login = verified_stock_alias_login(installer_id, name)
    if not login:
        technician = _technician_by_current_name(name) or {}
        login = str(technician.get("login") or "").strip().upper()
    if not re.fullmatch(r"[ZT][A-Z0-9]{3,20}", login):
        raise ValueError("Login do instalador da OS acompanhante nao confirmado no Imperium")
    return login, name, installer_id


def _build_official_panel_plan(
    profile: ProfileRuntime,
    order: Order,
    close_definition,
    body: dict,
    scheduled_date: dt.date,
) -> dict:
    if not OFFICIAL_HTTP_CREDENTIALS.is_file():
        raise ValueError("Credenciais da integracao IMPERIUM nao configuradas")
    inherited = _inherited_unproductive_installer(profile, order, close_definition, body, scheduled_date)
    technician_code, current_installer, installer_id = inherited or _official_technician_code(
        profile,
        order,
        scheduled_date,
        body=body,
        allow_imported_unproductive_alias=not close_definition.productive,
    )
    removed_type_codes = {
        key: value.code
        for key, value in profile.api.removed_equipment.items()
    }
    plan = build_manual_official_plan(
        order=order,
        scheduled_date=scheduled_date,
        technician_code=technician_code,
        close_code=close_definition.code,
        close_description=close_definition.description,
        productive=close_definition.productive,
        body=body,
        removed_type_codes=removed_type_codes,
    )
    return {
        **plan,
        "technician_code": technician_code,
        "technician_name": current_installer,
        "installer_id": installer_id,
        "scheduled_date": scheduled_date.isoformat(),
    }


def _validate_official_installed_serial_ownership(
    profile: ProfileRuntime,
    plan: dict,
) -> None:
    """Block the official API before enqueueing a serial owned by another stock."""
    payload = plan.get("payload", {}).get("ordemservico", {})
    expected_name = str(plan.get("technician_name", "")).strip()
    try:
        expected_installer_id = int(plan.get("installer_id", 0))
    except (TypeError, ValueError):
        expected_installer_id = 0
    if expected_installer_id <= 0 or not expected_name:
        raise ValueError(
            "Nao foi possivel confirmar o instalador atual antes da baixa"
        )

    for item in payload.get("instaladosserializados", []):
        serial = str(item.get("serialnumber", "")).strip().upper()
        if not serial:
            raise ValueError("O serial instalado nao foi informado")
        ownership = profile.api.find_serial_owner(serial, fresh=True)
        if not ownership.get("found"):
            raise ValueError(
                f"O serial {serial} nao foi localizado em nenhum estoque do "
                f"Imperium; estoque de {expected_name}; confira antes da baixa"
            )
        owner = ownership.get("owner") or {}
        try:
            owner_installer_id = int(owner.get("installer_id", 0))
        except (TypeError, ValueError):
            owner_installer_id = 0
        owner_name = str(
            owner.get("technician_name") or owner.get("stock_name") or ""
        ).strip()
        if owner_installer_id != expected_installer_id:
            raise ValueError(
                f"O serial {serial} nao pertence ao estoque de {expected_name}; "
                f"atualmente esta com {owner_name or 'outro tecnico'}"
            )


def _official_material_preparation_items(
    plan: dict,
    body: dict,
) -> list[dict]:
    """Return only materials that survived the official payload validation."""
    payload_items = (
        plan.get("payload", {})
        .get("ordemservico", {})
        .get("instaladosmiscelaneas", [])
    )
    descriptions: dict[str, str] = {}
    for item in body.get("materials") or []:
        if not isinstance(item, dict):
            continue
        code = str(item.get("code", "")).strip()
        if code and code not in descriptions:
            descriptions[code] = str(item.get("description", "")).strip()
    return [
        {
            "code": str(item.get("codigoequipamento", "")).strip(),
            "quantity": item.get("qtd", ""),
            "description": descriptions.get(
                str(item.get("codigoequipamento", "")).strip(),
                "",
            ),
        }
        for item in payload_items
    ]


def _prepare_stock_close_retry(profile, order, close_code, plan, body, report_date, request_id):
    previous = profile.close_report.get(request_id, date=report_date) or {}
    failure = next((item for item in _failure_list(profile) if str(item.get("id_os")) == str(order.id_os)), {})
    if not stock_prepare_failure(previous, failure, order, close_code):
        raise ValueError("A tentativa anterior nao foi comprovada como falha antes do envio")
    detail = profile.api._fetch_detail(order.id_os, timeout=20.0)
    if order.num_os.encode("ascii") not in detail or profile.api._detail_close_code(detail):
        raise ValueError("Nao foi possivel confirmar a OS aberta para retomada")
    items = _official_material_preparation_items(plan, body)
    if not items:
        raise ValueError("Revalide as miscelaneas do TOA antes de retomar a baixa")
    return profile.api.prepare_official_materials(
        order, items, expected_installer_id=plan["installer_id"], allow_transfer=False,
    )


def _report_base(
    order: Order,
    close_definition,
    *,
    transport: str,
    plan: dict | None = None,
    toa_paste_key: str = "",
    scheduled_date: str = "",
    retry_of_request_id: str = "",
    attempts: int = 1,
    installed_equipment: list | None = None,
    removed_equipment: list | None = None,
    materials: list | None = None,
    observation: str = "",
) -> dict:
    value = plan or {}
    inst_eq = installed_equipment or value.get("installed_equipment") or []
    rem_eq = removed_equipment or value.get("removed_equipment") or []
    mats = materials or value.get("materials") or []
    return {
        **order.to_dict(),
        "close_code": close_definition.code,
        "close_description": close_definition.description,
        "transport": transport,
        "installed_count": int(value.get("installed_count", 0)),
        "removed_count": int(value.get("removed_count", 0)),
        "material_count": int(value.get("material_count", 0)),
        "materials_summary": format_materials_readable(mats),
        "installed_equipment_summary": format_equipment_readable(inst_eq),
        "removed_equipment_summary": format_equipment_readable(rem_eq),
        "materials": mats if isinstance(mats, list) else [],
        "installed_equipment": inst_eq if isinstance(inst_eq, list) else [],
        "removed_equipment": rem_eq if isinstance(rem_eq, list) else [],
        "observation": str(observation or "")[:1000],
        "fingerprint": str(value.get("fingerprint", "")),
        "toa_paste_key": toa_paste_key,
        "scheduled_date": scheduled_date,
        "retry_of_request_id": retry_of_request_id,
        "attempts": max(1, int(attempts)),
    }


def _sanitize_response(response: object) -> str:
    """Return a truncated, safe string representation of an official API response.

    Strips control characters and limits length so the value is safe to store
    in the close report without leaking credentials or bloating the JSON file.
    """
    if response is None:
        return ""
    if isinstance(response, (dict, list)):
        try:
            text = json.dumps(response, ensure_ascii=False)
        except (TypeError, ValueError):
            text = str(response)
    else:
        text = str(response)
    # Remove control characters that are not plain whitespace.
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    return text[:2000]



def _confirmation_order(record: dict) -> Order:
    return Order(
        id_os=int(record.get("id_os") or 0),
        num_os=str(record.get("num_os") or ""),
        contract=str(record.get("contract") or ""),
        id_service=int(record.get("id_service") or 0),
        service=str(record.get("service") or ""),
        status="EM CAMPO",
    )


def _start_close_confirmation(
    profile: ProfileRuntime,
    record: dict,
    *,
    initial_delay: float = 6.0,
) -> None:
    request_id = str(record.get("request_id", "")).strip()
    if not request_id:
        return
    key = (profile.key, request_id)
    with CLOSE_CONFIRM_LOCK:
        if key in CLOSE_CONFIRM_RUNNING:
            return
        CLOSE_CONFIRM_RUNNING.add(key)

    def worker() -> None:
        try:
            report_date = dt.date.fromisoformat(
                str(record.get("report_date") or dt.date.today().isoformat())
            )
            order = _confirmation_order(record)
            transport = str(record.get("transport") or "datasnap").strip().lower()
            close_code = _resolve_close_definition(
                profile,
                str(record.get("close_code") or "106"),
                transport,
            )
            last_error = ""
            checks = int(record.get("confirmation_checks") or 0)
        except Exception:
            LOGGER.exception(
                "[%s] Registro de confirmacao invalido; acompanhamento cancelado request_id=%s",
                profile.label,
                request_id,
            )
            with CLOSE_CONFIRM_LOCK:
                CLOSE_CONFIRM_RUNNING.discard(key)
            return
        try:
            for delay in (initial_delay, 12.0, 20.0, 35.0, 60.0, 90.0, 120.0):
                time.sleep(delay)
                checks += 1
                try:
                    detail = profile.api._fetch_detail(order.id_os, timeout=25.0)
                    if profile.api._confirm_remote_close_state(
                        order,
                        detail,
                        close_code,
                        report_date=report_date,
                    ):
                        now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                        confirmed_record = profile.close_report.update(
                            request_id,
                            {
                                "state": "confirmed",
                                "category": "OBSERVED_CLOSED",
                                "category_label": "Fechada observada",
                                "message": (
                                    "OS encontrada fechada no Imperium com o codigo "
                                    f"{close_code.code}"
                                ),
                                "detail": (
                                    "O estado final foi lido diretamente na OS, mas "
                                    "essa verificacao nao identifica se a baixa veio "
                                    "do painel ou de uma pessoa."
                                ),
                                "confirmed_at": now,
                                "confirmation_checks": checks,
                                "last_confirmation_error": "",
                                "safe_to_retry": False,
                                "attribution": "unverified",
                            },
                            date=report_date,
                        )
                        with profile.cache_lock:
                            profile.order_cache.pop(order.id_os, None)
                        _resolve_failure(profile, order.id_os)
                        paste_key = str(record.get("toa_paste_key", "")).strip()
                        if paste_key:
                            try:
                                _save_material_assignment(profile, paste_key, order)
                            except OSError:
                                LOGGER.exception(
                                    "[%s] Falha ao salvar atribuicao TOA da OS %s",
                                    profile.label,
                                    order.num_os,
                                )
                        try:
                            profile.api._append_audit(
                                order,
                                close_code,
                                "FECHADA_OBSERVADA",
                            )
                        except OSError:
                            LOGGER.exception(
                                "[%s] Falha ao gravar CSV de auditoria da OS %s",
                                profile.label,
                                order.num_os,
                            )
                        LOGGER.info(
                            "[%s] OS %s encontrada fechada apos %s checagens; "
                            "origem nao atribuida",
                            profile.label,
                            order.num_os,
                            checks,
                        )
                        return
                    last_error = "Codigo ainda nao apareceu nos detalhes da OS"
                except (DataSnapError, OSError) as exc:
                    last_error = _exception_detail(exc)
                profile.close_report.update(
                    request_id,
                    {
                        "state": str(record.get("state") or "pending"),
                        "category": "PROCESSING",
                        "category_label": "Aguardando confirmacao",
                        "message": (
                            "Solicitacao registrada; aguardando o estado final "
                            "no Imperium"
                        ),
                        "detail": last_error,
                        "confirmation_checks": checks,
                        "last_confirmation_error": last_error,
                        "safe_to_retry": False,
                    },
                    date=report_date,
                )

            message = (
                "A solicitacao foi enviada, mas o Imperium nao confirmou a baixa. "
                "Nao repita automaticamente."
            )
            profile.close_report.update(
                request_id,
                {
                    "state": "uncertain",
                    "category": "CONFIRMATION",
                    "category_label": "Nao confirmada",
                    "message": message,
                    "detail": last_error,
                    "confirmation_checks": checks,
                    "last_confirmation_error": last_error,
                    "safe_to_retry": False,
                },
                date=report_date,
            )
            _record_failure(profile, order, DataSnapError(message), close_code.code)
            LOGGER.warning(
                "[%s] OS %s segue sem confirmacao apos %s checagens",
                profile.label,
                order.num_os,
                checks,
            )
        finally:
            with CLOSE_CONFIRM_LOCK:
                CLOSE_CONFIRM_RUNNING.discard(key)

    threading.Thread(
        target=worker,
        name=f"close-confirm-{profile.key}-{order_number(record)}",
        daemon=True,
    ).start()


def order_number(record: dict) -> str:
    return str(record.get("num_os") or record.get("id_os") or "unknown")


def _resume_close_confirmations() -> None:
    for profile in PROFILES.values():
        for record in profile.close_report.unresolved():
            if (
                record.get("transport") in {"official_http", "datasnap"}
                and int(record.get("confirmation_checks") or 0) < 7
            ):
                _start_close_confirmation(profile, record, initial_delay=2.0)


class ExclusiveThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_EXCLUSIVEADDRUSE,
                1,
            )
        super().server_bind()


# =============================================================================
# DOMINIUM COMPARTILHADO | SERVIDOR HTTP, ROTAS E PONTE ENTRE OS DOMINIOS
# =============================================================================
def _mossoro_adhesion_status(report_date: dt.date) -> dict:
    # Read only the isolated worker's sanitized public projection. Never load
    # its private plan/attempt journal or run a command from this route.
    base = ROOT.parent.parent / "MossoroAutoClose-20261203"
    result = {"profile": "mossoro", "day": report_date.isoformat(),
              "enabled": False, "running": False, "stale": True, "issues": []}
    try:
        state = json.loads((base / "public-status.json").read_text(encoding="utf-8"))
        consent = json.loads((base / "enabled.json").read_text(encoding="utf-8-sig"))
        if (state.get("profile") != "mossoro" or state.get("day") != report_date.isoformat()
                or consent.get("profile") != "mossoro"):
            return result
        heartbeat = dt.datetime.fromisoformat(str(state["heartbeat"]))
        age = (dt.datetime.now().astimezone() - heartbeat).total_seconds()
        fresh = 0 <= age <= 720
        result.update({
            "enabled": consent.get("enabled") is True and state.get("enabled") is True,
            "running": fresh and consent.get("enabled") is True and state.get("running") is True,
            "stale": not fresh,
            "heartbeat": heartbeat.isoformat(),
            "current_contract": str(state.get("current_contract") or "")[:18] if fresh else "",
            "last_result": str(state.get("last_result") or "")[:500],
        })
        for row in state.get("issues", [])[:150]:
            if not isinstance(row, dict):
                continue
            contract, osn = str(row.get("contract") or ""), str(row.get("os") or "")
            if not (re.fullmatch(r"\d{5,18}", contract) and re.fullmatch(r"\d{5,18}", osn)):
                continue
            result["issues"].append({
                "contract": contract, "os": osn,
                "code": str(row.get("code") or "")[:4],
                "message": str(row.get("message") or "")[:450],
                "at": str(row.get("at") or "")[:40],
            })
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return result

# Read-only projection for the visible close-control board. Never initiate
# DataSnap, TOA, callbacks, imports, or mutations from this path.
_CLOSE_CONTROL_LIVE_LOCK = threading.RLock()
_CLOSE_CONTROL_LIVE_CACHE = {}
_CLOSE_CONTROL_ATTEMPT_CACHE = {}
_CLOSE_CONTROL_LIVE_TTL = 4.0
_CLOSE_CONTROL_WATCH_STATES = frozenset({
    "aguardando_inicio", "em_execucao", "aguardando_baixa",
    "desatrelada", "conferir", "finalizada",
})


def _close_control_live_watch(report_date, worker):
    day = report_date.isoformat()
    result = {}
    sources = [
        (ROOT.parent.parent / "RecifeAutoClose-20261209" / "public-status.json", "adesao"),
        (ROOT / "config" / "recife_desc_watch.json", "desc"),
    ]
    available = []
    for path, kind in sources:
        try:
            age = time.time() - path.stat().st_mtime
            if not 0 <= age <= 720:
                continue
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if data.get("profile") != "recife" or data.get("day", data.get("date")) != day:
                continue
            rows = data.get("watch", []) if kind == "adesao" else data.get("orders", {})
            if kind == "desc":
                rows = list(rows.values()) if isinstance(rows, dict) else []
            if not isinstance(rows, list):
                continue
            available.append(kind)
            for row in rows[:4000]:
                if not isinstance(row, dict):
                    continue
                contract, osn = str(row.get("contract") or ""), str(row.get("os") or "")
                aid, status = str(row.get("activity_id") or ""), row.get("status")
                if (not re.fullmatch(r"\d{5,18}", contract) or not re.fullmatch(r"\d{5,18}", osn)
                        or not re.fullmatch(r"\d{1,18}", aid) or status not in _CLOSE_CONTROL_WATCH_STATES):
                    continue
                try:
                    id_os = int(row.get("id_os") or 0)
                    if id_os <= 0: continue
                except (ValueError, TypeError, OverflowError):
                    continue
                next_at = row.get("next")
                if (not isinstance(next_at, (int, float)) or isinstance(next_at, bool)
                        or not 0 < next_at < 4102444800):
                    next_at = None
                clean = {"contract": contract, "os": osn, "id_os": id_os,
                         "activity_id": aid, "status": status, "kind": kind,
                         "window": str(row.get("window") or "")[:60],
                         "service": str(row.get("service") or "")[:120],
                         "toa_status": str(row.get("toa_status") or "")[:50],
                         "reason": str(row.get("reason") or "")[:180],
                         "next": next_at, "at": str(row.get("at") or "")[:40]}
                key = (contract, osn)
                if key in result and (result[key]["id_os"] != id_os or
                                      result[key]["activity_id"] != aid or result[key]["kind"] != kind):
                    result[key].update(status="conferir", reason="identidade_divergente_na_fila", next=None)
                else:
                    result[key] = clean
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return list(result.values()), available


def _close_control_live_worker(profile_key, report_date):
    if profile_key == "mossoro":
        return _mossoro_adhesion_status(report_date)
    if profile_key != "recife":
        return None
    base = ROOT.parent.parent / "RecifeAutoClose-20261209"
    result = {"profile":"recife", "day":report_date.isoformat(), "enabled":False,
              "running":False, "stale":True, "issues":[]}
    try:
        state = json.loads((base / "public-status.json").read_text(encoding="utf-8-sig"))
        consent = json.loads((base / "enabled.json").read_text(encoding="utf-8-sig"))
        if (state.get("profile") != "recife" or consent.get("profile") not in (None, "recife")
                or state.get("day") != report_date.isoformat()):
            return result
        heartbeat = dt.datetime.fromisoformat(str(state["heartbeat"]))
        age = (dt.datetime.now().astimezone() - heartbeat).total_seconds()
        fresh = 0 <= age <= 720
        result.update(enabled=consent.get("enabled") is True and state.get("enabled") is True,
                      running=fresh and consent.get("enabled") is True and state.get("running") is True,
                      stale=not fresh, heartbeat=heartbeat.isoformat(),
                      current_contract=str(state.get("current_contract") or "")[:18] if fresh else "",
                      last_result=str(state.get("last_result") or "")[:180])
        for row in state.get("issues", [])[:150]:
            if not isinstance(row, dict): continue
            contract, osn = str(row.get("contract") or ""), str(row.get("os") or "")
            if re.fullmatch(r"\d{5,18}",contract) and re.fullmatch(r"\d{5,18}",osn):
                result["issues"].append({"contract":contract, "os":osn,
                    "code":str(row.get("code") or "")[:4], "message":str(row.get("message") or "")[:450],
                    "at":str(row.get("at") or "")[:40]})
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return result


def _close_control_live_snapshot(profile, report_date):
    if report_date != dt.date.today():
        raise ValueError("Acompanhamento ao vivo somente para a data atual")
    key = (profile.key, report_date)
    with _CLOSE_CONTROL_LIVE_LOCK:
        cached = _CLOSE_CONTROL_LIVE_CACHE.get(key)
        if cached and time.monotonic()-cached[0] < _CLOSE_CONTROL_LIVE_TTL:
            return cached[1]
        report = profile.close_report.public_state(report_date)
        # Existing callback cache only. Do not call load_callbacks(), which
        # can contact n8n. Never wait for a callback network read in progress.
        callbacks_available = False
        if any(r.get("transport") == "official_http" for r in report["records"]):
            try:
                from official_callback_diagnostics import _CACHE, _LOCK, annotate_records
                item = None
                if _LOCK.acquire(blocking=False):
                    try:
                        item = _CACHE.get(report_date)
                    finally:
                        _LOCK.release()
                if item and item[1]:
                    attempt_cache = _CLOSE_CONTROL_ATTEMPT_CACHE.get(report_date)
                    if attempt_cache and time.monotonic()-attempt_cache[0] < _CLOSE_CONTROL_LIVE_TTL:
                        attempts = attempt_cache[1]
                    else:
                        attempts = []
                        for candidate in PROFILES.values():
                            for offset in (-1, 0, 1):
                                attempts.extend(candidate.close_report.list(report_date + dt.timedelta(days=offset)))
                        _CLOSE_CONTROL_ATTEMPT_CACHE.clear()
                        _CLOSE_CONTROL_ATTEMPT_CACHE[report_date] = (time.monotonic(), attempts)
                    report["records"] = annotate_records(report["records"], attempts, item[1])
                    callbacks_available = True
            except Exception:
                pass
        fields, field_available = [], False
        if profile.key == "mossoro":
            # Cache is populated only by existing operations; never refresh it.
            with profile.cache_lock:
                orders = list(profile.order_cache.values()) if profile.cache_date == report_date else []
                field_available = profile.cache_date == report_date
            if orders:
                # TOA_CONTEXT.enrich only reads the local CSV exports. It does
                # not perform the operational scope/mutation of _enrich_orders.
                for row in TOA_CONTEXT.enrich(profile.key, report_date, orders):
                    if str(row.get("status") or "").strip().upper() != "EM CAMPO":
                        continue
                    fields.append({k:row.get(k) for k in (
                        "id_os","num_os","contract","service","status","technician",
                        "time_window","service_window","toa_status","operation_blockers")})
                    fields[-1].update(city="mossoro", profile_key="mossoro", cached_field=True)
        worker = _close_control_live_worker(profile.key, report_date)
        watch, watch_sources = _close_control_live_watch(report_date, worker) if profile.key == "recife" else ([], [])
        # Expose only the board's display fields, not payloads, credentials,
        # stock, fingerprints, or internal write-authorization objects.
        allowed = ("contract","num_os","os_number","id_os","city","state","close_code","technician","service",
                   "callback_status","callback_message","message","detail","created_at","accepted_at","updated_at")
        report["records"] = [{k:r[k] for k in allowed if k in r} for r in report["records"] if isinstance(r, dict)]
        report.update(live_version=1, profile=profile.key, read_only=True, field_orders=fields,
                      field_available=field_available, field_cached=True,
                      watch=watch, watch_sources=watch_sources, automation=worker,
                      callbacks_cached=callbacks_available, observed_at=dt.datetime.now().astimezone().isoformat(timespec="seconds"))
        _CLOSE_CONTROL_LIVE_CACHE.clear() if len(_CLOSE_CONTROL_LIVE_CACHE) >= 8 else None
        _CLOSE_CONTROL_LIVE_CACHE[key] = (time.monotonic(), report)
        return report



class PanelHandler(BaseHTTPRequestHandler):
    def _desc_request(self, method: str, path: str) -> None:
        user = self._current_user() or {}
        if user.get('role') not in {'admin', 'controller'}:
            self._json(HTTPStatus.FORBIDDEN, {'ok': False, 'error': 'DESCONEXÃO exige perfil operacional'})
            return
        try:
            DescReviewProxy.route(method, path)
        except ProxyError as error:
            self._json(HTTPStatus.BAD_REQUEST, {'ok': False, 'error': str(error)})
            return
        try:
            proxy = getattr(self.server, 'desc_review_proxy', None)
            if proxy is None:
                proxy = DescReviewProxy()
                self.server.desc_review_proxy = proxy
            body = self._body() if method == 'POST' else None
            if method == 'POST' and path in {'/api/disconnection/serial-lookup', '/api/disconnection/serial-apply'}:
                session = self._auth_session() or {}
                fingerprint = str(session.get('token_hash') or session.get('csrf_hash') or '')
                if not fingerprint:
                    raise ProxyError('Sessão operacional não confirmada para a consulta manual')
                identity = str(user.get('id') or user.get('username') or '')
                body = {**(body or {}), 'review_session': hashlib.sha256(
                    (identity + '|' + fingerprint).encode('utf-8')).hexdigest()}
            actor = str(user.get('display_name') or user.get('username') or user.get('id') or '')
            response = proxy.forward(method, path, body, actor=actor)
            if method == 'POST':
                self._auth_audit('desc_review', str(response.status), target=str((body or {}).get('id', '')))
            self.send_response(response.status)
            self.send_header('Content-Type', response.content_type)
            self.send_header('Content-Length', str(len(response.body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(response.body)
        except (ProxyError, ValueError) as error:
            self._json(HTTPStatus.SERVICE_UNAVAILABLE, {'ok': False, 'error': str(error)})
        except OSError:
            LOGGER.warning('Conexão DESC encerrada pelo navegador')

    server_version = "DOMINIUM"
    sys_version = ""

    def version_string(self) -> str:
        return "DOMINIUM"

    def end_headers(self) -> None:
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        if _env_enabled("DOMINIUM_HTTPS"):
            self.send_header(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        if getattr(self, "_clear_site_data", False):
            self.send_header("Clear-Site-Data", '"cache", "cookies", "storage"')
        for cookie in getattr(self, "_response_cookies", ()):
            self.send_header("Set-Cookie", cookie)
        self.send_header(
            "X-Request-ID",
            getattr(self, "_request_id", secrets.token_hex(8)),
        )
        super().end_headers()

    def log_message(self, format: str, *args) -> None:
        LOGGER.info("HTTP %s", redact_log_text(format % args))

    def _session_token(self) -> str:
        raw_cookie = str(getattr(self, "headers", {}).get("Cookie", ""))
        if not raw_cookie:
            return ""
        parsed = SimpleCookie()
        try:
            parsed.load(raw_cookie)
        except Exception:
            return ""
        for name in ("__Host-dominium_session", "dominium_session"):
            morsel = parsed.get(name)
            if morsel is not None:
                return str(morsel.value)
        return ""

    def _auth_session(self, *, touch: bool = True) -> dict | None:
        cached = getattr(self, "_dominium_auth_session", None)
        if cached is not None:
            return cached
        headers = getattr(self, "headers", {})
        ticket = str(headers.get("X-Dominium-Operation-Ticket", "")).strip()
        session = None
        if ticket and hasattr(AUTH_STORE, "redeem_operation_ticket"):
            session = AUTH_STORE.redeem_operation_ticket(
                ticket,
                method=str(getattr(self, "command", "") or ""),
                path=urlparse(str(getattr(self, "path", "") or "")).path,
            )
        if session is None and not ticket:
            user_agent = str(headers.get("User-Agent", ""))
            session = AUTH_STORE.session(
                self._session_token(),
                user_agent=user_agent,
                touch=touch,
            )
        self._dominium_auth_session = session
        return session

    def _queue_session_cookie(self, token: str) -> None:
        secure = os.environ.get("DOMINIUM_HTTPS", "").strip() == "1"
        name = "__Host-dominium_session" if secure else "dominium_session"
        attributes = [f"{name}={token}", "Path=/", "HttpOnly", "SameSite=Strict"]
        if secure:
            attributes.append("Secure")
        cookies = list(getattr(self, "_response_cookies", ()))
        cookies.append("; ".join(attributes))
        self._response_cookies = cookies

    def _clear_session_cookie(self) -> None:
        cookies = list(getattr(self, "_response_cookies", ()))
        for name in ("dominium_session", "__Host-dominium_session"):
            attributes = [
                f"{name}=",
                "Path=/",
                "Max-Age=0",
                "Expires=Thu, 01 Jan 1970 00:00:00 GMT",
                "HttpOnly",
                "SameSite=Strict",
            ]
            if name.startswith("__Host-"):
                attributes.append("Secure")
            cookies.append("; ".join(attributes))
        self._response_cookies = cookies

    def _current_user(self) -> dict | None:
        relay_user = getattr(self, "_adhesion_relay_user", None)
        if relay_user is not None:
            return relay_user
        session = self._auth_session()
        return session.get("user") if session else None

    def _auth_audit(
        self,
        action: str,
        result: str,
        *,
        channel: str = "dominium",
        target: str = "",
        technician: str = "",
        external_actor: str = "",
        metadata: dict | None = None,
    ) -> None:
        try:
            AUTH_STORE.audit(
                user=self._current_user(),
                action=action,
                result=result,
                request_id=getattr(self, "_request_id", ""),
                channel=channel,
                target=target,
                technician=technician,
                external_actor=external_actor,
                metadata=metadata,
            )
        except Exception:
            LOGGER.exception("Falha ao gravar auditoria do operador")

    def _security_preflight(self, method: str, path: str) -> bool:
        headers = getattr(self, "headers", None)
        if headers is None:  # Permite os testes unitarios sem um socket HTTP real.
            return True
        self._request_id = secrets.token_hex(8)
        peer = getattr(self, "client_address", ("127.0.0.1", 0))[0]
        is_loopback = peer in {"127.0.0.1", "::1", "local"}
        trusted_proxy, client = _trusted_proxy_context(headers, peer)
        datalake_post = path in {
            "/api/toa-datalake/ingest",
            "/api/toa-datalake/detail-queue",
            "/api/toa-datalake/collect-now",
        } and method.upper() == "POST"
        if datalake_post:
            expected = os.environ.get("DOMINIUM_INGEST_TOKEN", "").strip()
            supplied = str(headers.get("Authorization", ""))
            token = supplied[7:].strip() if supplied.lower().startswith("bearer ") else ""
            if expected:
                content_type = str(headers.get("Content-Type", "")).split(";", 1)[0].strip().lower()
                if content_type != "application/json":
                    self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"ok": False, "error": "A API aceita somente JSON"})
                    return False
                if not hmac.compare_digest(token, expected):
                    self._json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Token de ingestao invalido"})
                    return False
                return True
            if not is_loopback:
                self._json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Ingestao remota desabilitada"})
                return False
        if not is_loopback and not trusted_proxy:
            self._json(
                HTTPStatus.FORBIDDEN,
                {"ok": False, "error": "Acesso remoto exige o proxy HTTPS confiavel"},
            )
            return False
        # Only the fixed, loopback private Worker route can use this bearer.
        # Do not grant a generic operational session or trust a browser actor.
        if path == "/api/adhesion-jobs" or path.startswith("/api/adhesion-jobs/"):
            if headers.get("Authorization") or headers.get("X-Dominium-Operator-Id"):
                expected = os.getenv("DOMINIUM_ADHESION_RELAY_TOKEN", "").strip()
                supplied = str(headers.get("Authorization", ""))
                operator_id = str(headers.get("X-Dominium-Operator-Id", ""))
                role = str(headers.get("X-Dominium-Role", ""))
                if (not is_loopback or not _adhesion_route(method, path, urlparse(self.path).query)
                        or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", expected)
                        or not hmac.compare_digest(supplied, "Bearer " + expected)
                        or not re.fullmatch(r"[1-9][0-9]{0,14}", operator_id)
                        or role not in {"admin", "controller"}):
                    self._json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Ponte de adesao nao autorizada"})
                    return False
                if method == "POST":
                    if str(headers.get("Content-Type", "")).split(";")[0].strip().lower() != "application/json":
                        self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"ok": False, "error": "Envie JSON"})
                        return False
                    limit, window = rate_limit_for(path)
                    if not LOCAL_RATE_LIMITER.allow("adhesion-relay:" + operator_id + ":" + path, limit, window):
                        self._json(HTTPStatus.TOO_MANY_REQUESTS, {"ok": False, "error": "Aguarde antes de repetir"})
                        return False
                try:
                    operator = AUTH_STORE.get_user(int(operator_id))
                except Exception:
                    self._json(HTTPStatus.SERVICE_UNAVAILABLE, {"ok": False, "error": "Identidade indisponivel"})
                    return False
                if (not isinstance(operator, dict) or str(operator.get("id")) != operator_id
                        or operator.get("status") != "active" or operator.get("role") != role):
                    self._json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Operador nao autorizado"})
                    return False
                self._adhesion_relay_user = operator
                return True
        decision = validate_local_request(headers, method)
        if not decision.allowed:
            LOGGER.warning(
                "HTTP bloqueado request_id=%s path=%s motivo=%s",
                self._request_id,
                redact_log_text(path),
                decision.reason,
            )
            self._json(
                decision.status,
                {"ok": False, "error": decision.reason, "request_id": self._request_id},
            )
            return False
        if method.upper() == "POST":
            limit, window = rate_limit_for(path)
            key = f"{client}:{path}"
            if not LOCAL_RATE_LIMITER.allow(key, limit, window):
                LOGGER.warning(
                    "HTTP limitado request_id=%s path=%s",
                    self._request_id,
                    redact_log_text(path),
                )
                self._json(
                    HTTPStatus.TOO_MANY_REQUESTS,
                    {
                        "ok": False,
                        "error": "Muitas solicitacoes; aguarde um minuto",
                        "request_id": self._request_id,
                    },
                )
                return False
        public_auth = path in {
            "/api/auth/register",
            "/api/auth/login",
            "/api/auth/session",
        }
        if path.startswith("/api/") and not public_auth:
            session = self._auth_session()
            if session is None:
                self._json(
                    HTTPStatus.UNAUTHORIZED,
                    {
                        "ok": False,
                        "error": "Entre no DOMINIUM para continuar",
                        "authentication_required": True,
                    },
                )
                return False
            user = session["user"]
            admin_path = path.startswith("/api/auth/users") or path == "/api/auth/pending-count"
            if admin_path and user.get("role") != "admin":
                self._json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "error": "Esta acao exige um administrador"},
                )
                return False
            operational_read = (
                path in {
                    "/api/health-check",
                    "/api/import-history",
                    "/api/logs",
                    "/api/operational/export.json",
                    "/api/toa-datalake/detail-queue",
                    "/api/toa/v1/openapi.json",
                }
                or path.startswith("/api/toa-datalake/records/")
            )
            if (
                method.upper() == "GET"
                and operational_read
                and user.get("role") not in {"admin", "controller"}
            ):
                self._json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "error": "Esta consulta exige perfil operacional"},
                )
                return False
            if method.upper() == "POST":
                supplied_csrf = str(headers.get("X-CSRF-Token", ""))
                if not AUTH_STORE.validate_csrf(session, supplied_csrf):
                    self._json(
                        HTTPStatus.FORBIDDEN,
                        {"ok": False, "error": "Sessao invalida; atualize e entre novamente"},
                    )
                    return False
                if user.get("role") not in {"admin", "controller"}:
                    self._json(
                        HTTPStatus.FORBIDDEN,
                        {"ok": False, "error": "Seu perfil permite somente consulta"},
                    )
                    return False
        return True

    def _json(self, status: int, payload: dict | list) -> None:
        data = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            LOGGER.warning("O navegador encerrou a conexao antes da resposta")

    def _binary(
        self,
        status: int,
        data: bytes,
        *,
        content_type: str,
        filename: str,
    ) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{filename}"',
            )
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            LOGGER.warning("O navegador encerrou o download antes da resposta")

    def _audio(self, data: bytes) -> None:
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Disposition", 'inline; filename="alerta-tec1.mp3"')
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            LOGGER.warning("O navegador encerrou o audio antes da resposta")

    def _body(self, max_length: int = 64 * 1024) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid request length") from exc
        if length <= 0 or length > max_length:
            raise ValueError("Invalid request body")
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid JSON body") from exc
        if not isinstance(value, dict):
            raise ValueError("The request body must be an object")
        return value

    def _static(self, request_path: str) -> None:
        relative = "index.html" if request_path == "/" else request_path.lstrip("/")
        relative_path = Path(relative)
        filename = relative_path.name.casefold()
        blocked_markers = (".bak", ".old", ".orig", ".tmp", ".swp")
        if (
            any(part.startswith(".") for part in relative_path.parts)
            or any(marker in filename for marker in blocked_markers)
        ):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        path = (STATIC_ROOT / relative_path).resolve()
        if STATIC_ROOT.resolve() not in path.parents and path != STATIC_ROOT.resolve():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        data = path.read_bytes()
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{media_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _adhesion_queue_request(self, method: str, parsed) -> None:
        if not _adhesion_route(method, parsed.path, parsed.query):
            self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Rota ou cidade de fila invalida"})
            return
        user = self._current_user() or {}
        if user.get("role") not in {"admin", "controller"} or user.get("status") != "active":
            self._json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Fila de adesao exige operador ativo"})
            return
        profile = parsed.query.split("=", 1)[1]
        mode = _adhesion_mode(profile)
        engine = getattr(self.server, "adhesion_engine", None)
        queue = engine.queue if engine is not None else getattr(self.server, "adhesion_queue", None)
        actor_id = int(user["id"])
        admin = user["role"] == "admin"
        try:
            if parsed.path == "/api/adhesion-jobs" and method == "GET":
                jobs = queue.list(actor_id, admin=admin, profile=profile) if queue is not None else []
                self._json(HTTPStatus.OK, {"ok": True, "mode": mode, "available": engine is not None,
                                          "profile": profile, "max_contracts": _adhesion_live_limit(profile), "jobs": jobs})
                return
            if queue is None:
                self._json(HTTPStatus.SERVICE_UNAVAILABLE, {"ok": False, "error": "Motor backend nao ativo nesta base"})
                return
            if parsed.path == "/api/adhesion-jobs" and method == "POST":
                if engine is None or mode == "legacy":
                    self._json(HTTPStatus.SERVICE_UNAVAILABLE, {"ok": False, "error": "Motor backend nao ativo nesta base"})
                    return
                body = self._body(max_length=16 * 1024)
                if set(body) != {"profile", "date", "contracts"} or body["profile"] != profile:
                    raise QueueError("Informe somente cidade correspondente, data e contratos")
                if not isinstance(body["contracts"], list) or len(body["contracts"]) > _adhesion_live_limit(profile):
                    raise QueueError("Limite de contratos desta fase de homologacao excedido")
                claim = {"profile": profile, "actor_id": actor_id, "mode": mode}
                engine.adapter.authorize(claim)
                admission = ADHESION_ADMISSION[profile]
                if not admission.acquire(blocking=False):
                    raise QueueError("Baixa em andamento nesta base; aguarde antes de criar o lote")
                try:
                    job = queue.create(profile, body["date"], actor_id, body["contracts"], mode=mode)
                finally:
                    admission.release()
                self._auth_audit("adhesion_queue.create", "accepted", target=job["id"],
                                 metadata={"profile": profile, "mode": mode, "count": len(job["contracts"])})
                self._json(HTTPStatus.ACCEPTED, {"ok": True, "job": job})
                return
            match = re.fullmatch(r"/api/adhesion-jobs/([a-f0-9]{32})(?:/(pause|resume|cancel|recheck))?", parsed.path)
            if match:
                job_id, action = match.groups()
                job = queue.get(job_id, actor_id, admin)
                if job["profile"] != profile:
                    raise QueueError("Fila nao localizada nesta base")
                if method == "GET" and not action:
                    self._json(HTTPStatus.OK, {"ok": True, "job": job})
                    return
                if method == "POST" and action:
                    if self._body(max_length=1024):
                        raise QueueError("Acao de fila nao aceita parametros")
                    if action == "resume":
                        if engine is None or mode == "legacy":
                            raise QueueError("Motor backend nao ativo nesta base")
                        engine.adapter.authorize(job)
                    if action == "recheck" and engine is None:
                        raise QueueError("Motor deve estar em execucao para conciliar")
                    job = queue.action(job_id, actor_id, action, admin=admin)
                    self._auth_audit("adhesion_queue." + action, "accepted", target=job_id)
                    self._json(HTTPStatus.OK, {"ok": True, "job": job})
                    return
            self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Rota de fila invalida"})
        except (QueueError, ReviewRequired, RetryRead) as exc:
            self._json(HTTPStatus.CONFLICT, {"ok": False, "error": str(exc)})
        except Exception:
            LOGGER.exception("Falha na fila backend de adesao")
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Falha no motor de adesao"})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if not self._security_preflight("GET", parsed.path):
            return
        if parsed.path == "/api/adhesion-jobs" or parsed.path.startswith("/api/adhesion-jobs/"):
            self._adhesion_queue_request("GET", parsed)
            return
        if parsed.path.startswith('/api/disconnection/'):
            self._desc_request('GET', self.path)
            return
        try:
            if parsed.path in (
                "/favicon.ico",
                "/.well-known/appspecific/com.chrome.devtools.json",
            ):
                self.send_response(HTTPStatus.NO_CONTENT)
                self.end_headers()
                return
            if parsed.path == "/api/auth/bootstrap":
                self._json(HTTPStatus.OK, {"ok": True, **_auth_public_state()})
                return
            if parsed.path == "/api/auth/session":
                session = self._auth_session()
                self._json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "authenticated": session is not None,
                        **_auth_public_state(),
                        "user": session.get("user") if session else None,
                        "csrf_token": session.get("csrf_token") if session else "",
                    },
                )
                return
            if parsed.path == "/api/auth/users":
                self._json(
                    HTTPStatus.OK,
                    {"ok": True, "users": AUTH_STORE.list_users()},
                )
                return
            if parsed.path == "/api/auth/pending-count":
                # Admin-only: returns count of accounts awaiting approval.
                # The admin path gate (_security_preflight) already enforces role==admin.
                pending = [u for u in AUTH_STORE.list_users() if u.get("status") == "pending"]
                self._json(HTTPStatus.OK, {"ok": True, "pending_count": len(pending)})
                return
            if parsed.path == "/api/stock/quality-control":
                try:
                    rows = get_quality_control_store().list_items()
                    self._json(HTTPStatus.OK, {"ok": True, "items": rows, "count": len(rows)})
                except Exception:
                    LOGGER.exception("Falha ao consultar controle de qualidade Supabase")
                    self._json(
                        HTTPStatus.BAD_GATEWAY,
                        {"ok": False, "error": "Controle de qualidade indisponivel; verifique tabela e conexao Supabase"},
                    )
                return
            if parsed.path == "/api/profiles":
                self._json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "default": DEFAULT_PROFILE,
                        "profiles": [
                            profile.public_dict() for profile in PROFILES.values()
                        ],
                    },
                )
                return
            if parsed.path == "/api/import-targets":
                self._json(
                    HTTPStatus.OK,
                    {"ok": True, "targets": list(IMPORT_TARGETS)},
                )
                return
            if parsed.path == "/api/import-history":
                query = parse_qs(parsed.query)
                profile = _profile_from_query(parsed.query)
                raw_date = str(query.get("date", [""])[0]).strip()
                audit_date = dt.date.fromisoformat(raw_date) if raw_date else dt.date.today()
                raw_limit = str(query.get("limit", ["80"])[0]).strip()
                limit = int(raw_limit or "80")
                self._json(
                    HTTPStatus.OK,
                    _read_import_audit_history(
                        profile,
                        audit_date=audit_date,
                        limit=limit,
                    ),
                )
                return
            if parsed.path == "/api/toa-datalake/status":
                status = TOA_DATALAKE.status()
                if TOA_LOCAL_COLLECTOR is not None:
                    status["local_collector"] = TOA_LOCAL_COLLECTOR.public_state()
                self._json(HTTPStatus.OK, status)
                return
            if parsed.path == "/api/toa-datalake/feed":
                query = parse_qs(parsed.query)
                self._json(
                    HTTPStatus.OK,
                    TOA_DATALAKE.feed(
                        profile=str(query.get("profile", [""])[0]),
                        date=str(query.get("date", [""])[0]),
                    ),
                )
                return
            if parsed.path == "/api/toa-datalake/detail-queue":
                query = parse_qs(parsed.query)
                self._json(
                    HTTPStatus.OK,
                    TOA_DATALAKE.detail_queue(
                        int(str(query.get("limit", ["100"])[0]))
                    ),
                )
                return
            datalake_record_match = re.fullmatch(
                r"/api/toa-datalake/records/(\d{5,18})", parsed.path
            )
            if datalake_record_match:
                self._json(
                    HTTPStatus.OK,
                    TOA_DATALAKE.record(datalake_record_match.group(1)),
                )
                return
            if parsed.path == "/api/voice/status":
                self._json(HTTPStatus.OK, {"ok": True, **EDGE_VOICE.status()})
                return
            if parsed.path == "/api/monitor/snapshot":
                profile = _profile_from_query(parsed.query)
                snapshot = _load_monitor_snapshot(profile)
                self._json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "active": snapshot is not None,
                        "snapshot": snapshot,
                    },
                )
                return
            if parsed.path == "/api/technicians":
                self._json(HTTPStatus.OK, TECHNICIANS.public_dict())
                return
            if parsed.path == "/api/auto-improductive-close":
                self._json(
                    HTTPStatus.OK,
                    _auto_improductive_public_state(),
                )
                return
            if parsed.path == "/api/toa-automation":
                try:
                    state = _remote_toa_automation_request("/toa/import-status")
                except Exception as exc:
                    state = TOA_AUTOMATION.public_state()
                    state.update({
                        "ok": False,
                        "remote_server": True,
                        "running": False,
                        "error": str(exc),
                    })
                self._json(HTTPStatus.OK, state)
                return
            if parsed.path == "/api/toa-live/status":
                self._json(HTTPStatus.OK, _toa_live_public_state())
                return
            if parsed.path == "/api/toa/v1/status":
                self._json(HTTPStatus.OK, TOA_CONNECTOR.status())
                return
            if parsed.path == "/api/toa/v1/openapi.json":
                self._json(HTTPStatus.OK, TOA_CONNECTOR.openapi_document())
                return
            toa_contract_match = re.fullmatch(
                r"/api/toa/v1/contracts/(\d{5,18})",
                parsed.path,
            )
            if toa_contract_match:
                query = parse_qs(parsed.query)
                refresh = str(query.get("refresh", ["true"])[0]).casefold()
                allow_stale = str(
                    query.get("allow_stale", ["true"])[0]
                ).casefold()
                boolean_values = {"1": True, "true": True, "yes": True,
                                  "0": False, "false": False, "no": False}
                if refresh not in boolean_values or allow_stale not in boolean_values:
                    raise ValueError("Parametro booleano invalido")
                self._json(
                    HTTPStatus.OK,
                    TOA_CONNECTOR.lookup(
                        toa_contract_match.group(1),
                        refresh=boolean_values[refresh],
                        allow_stale=boolean_values[allow_stale],
                    ),
                )
                return
            if parsed.path == "/api/toa-capture/lots":
                self._json(HTTPStatus.OK, TOA_CAPTURE_CATALOG.public_state())
                return
            if parsed.path == "/api/toa-contracts":
                query = parse_qs(parsed.query)
                self._json(
                    HTTPStatus.OK,
                    TOA_CONTRACTS.public_state(
                        profile=str(query.get("profile", [""])[0]),
                        date=str(query.get("date", [""])[0]),
                        slot=str(query.get("slot", [""])[0]),
                    ),
                )
                return
            if parsed.path == "/api/operational/contracts":
                query = parse_qs(parsed.query)
                try:
                    limit = int(query.get("limit", ["200"])[0])
                except ValueError as exc:
                    raise ValueError("Limite da base operacional invalido") from exc
                self._json(
                    HTTPStatus.OK,
                    OPERATIONAL_STORE.list_contracts(
                        profile=str(query.get("profile", [""])[0]).strip().lower(),
                        query=str(query.get("q", [""])[0]),
                        date=str(query.get("date", [""])[0]),
                        limit=limit,
                    ),
                )
                return
            operational_contract_match = re.fullmatch(
                r"/api/operational/contracts/(\d{5,18})",
                parsed.path,
            )
            if operational_contract_match:
                query = parse_qs(parsed.query)
                record = OPERATIONAL_STORE.contract(
                    operational_contract_match.group(1),
                    profile=str(query.get("profile", [""])[0]).strip().lower(),
                )
                if record is None:
                    self._json(
                        HTTPStatus.NOT_FOUND,
                        {"ok": False, "error": "Contrato nao localizado na base operacional"},
                    )
                else:
                    self._json(HTTPStatus.OK, {"ok": True, "contract": record})
                return
            if parsed.path == "/api/operational/export.json":
                self._binary(
                    HTTPStatus.OK,
                    OPERATIONAL_STORE.export_json().read_bytes(),
                    content_type="application/json; charset=utf-8",
                    filename="dominium_operacional.json",
                )
                return
            if parsed.path == "/api/intelligence":
                query = parse_qs(parsed.query)
                raw_date = str(
                    query.get("date", [dt.date.today().isoformat()])[0]
                ).strip()
                report_date = dt.date.fromisoformat(raw_date)
                if abs((dt.date.today() - report_date).days) > 90:
                    raise ValueError("A inteligencia permite consultar ate 90 dias")
                try:
                    days = int(query.get("days", ["7"])[0])
                except ValueError as exc:
                    raise ValueError("Periodo invalido") from exc
                self._json(
                    HTTPStatus.OK,
                    build_intelligence_snapshot(PROFILES, report_date, days),
                )
                return
            if parsed.path == "/api/intelligence/report.pdf":
                query = parse_qs(parsed.query)
                raw_date = str(
                    query.get("date", [dt.date.today().isoformat()])[0]
                ).strip()
                report_date = dt.date.fromisoformat(raw_date)
                if abs((dt.date.today() - report_date).days) > 90:
                    raise ValueError("O relatorio permite consultar ate 90 dias")
                snapshot = build_intelligence_snapshot(PROFILES, report_date, 1)
                output_path = (
                    ROOT
                    / "output"
                    / "pdf"
                    / f"Relatorio_Diario_DOMINIUM_{report_date:%Y%m%d}.pdf"
                )
                render_daily_pdf(snapshot, output_path)
                self._binary(
                    HTTPStatus.OK,
                    output_path.read_bytes(),
                    content_type="application/pdf",
                    filename=output_path.name,
                )
                return
            if parsed.path == "/api/health-check":
                query = parse_qs(parsed.query)
                fresh = str(query.get("refresh", ["0"])[0]).lower() in {
                    "1", "true", "yes"
                }
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde para testar as bases"
                            ),
                        },
                    )
                    return
                try:
                    self._json(
                        HTTPStatus.OK,
                        HEALTH_CHECK.check(PROFILES, fresh=fresh),
                    )
                finally:
                    OPERATION_GATE.release()
                return
            if parsed.path == "/api/disconnect-automation":
                self._json(
                    HTTPStatus.OK,
                    DISCONNECT_AUTOMATION.public_state(),
                )
                return
            if parsed.path == "/api/logs":
                query = parse_qs(parsed.query)
                try:
                    limit = max(20, min(500, int(query.get("limit", ["160"])[0])))
                except ValueError:
                    limit = 160
                log_path = LOG_ROOT / "painel.log"
                lines: list[str] = []
                if log_path.is_file():
                    with log_path.open("rb") as stream:
                        stream.seek(0, os.SEEK_END)
                        size = stream.tell()
                        stream.seek(max(0, size - 512 * 1024), os.SEEK_SET)
                        text = stream.read().decode("utf-8", errors="replace")
                    noise = (
                        'HTTP "GET /api/toa-automation',
                        'HTTP "GET /favicon.ico',
                        'HTTP "GET /.well-known/',
                        'HTTP "GET /styles.css',
                        'HTTP "GET /app.js',
                    )
                    lines = [
                        line for line in text.splitlines()
                        if line.strip() and not any(item in line for item in noise)
                    ][-limit:]
                self._json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "lines": lines,
                        "count": len(lines),
                        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
                    },
                )
                return

            profile = _profile_from_query(parsed.query)
            if parsed.path.startswith("/api/imperium-official/"):
                operator = self._current_user() or {}
                if operator.get("role") not in {"admin", "controller"}:
                    self._json(
                        HTTPStatus.FORBIDDEN,
                        {"ok": False, "error": "Esta consulta exige perfil operacional"},
                    )
                    return
                client = _official_http_client(profile.key)
                if parsed.path == "/api/imperium-official/session":
                    self._json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "source": "imperium_official_http",
                            "credential_scope": "server_integration",
                            "profile": profile.key,
                            "identity": client.login_metadata(),
                        },
                    )
                    return
                if parsed.path == "/api/imperium-official/stocks":
                    query = parse_qs(parsed.query)
                    raw_installer = str(query.get("installer_id", [""])[0]).strip()
                    data = client.stock_catalog(raw_installer or None)
                    self._json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "source": "imperium_official_http",
                            "credential_scope": "server_integration",
                            "profile": profile.key,
                            "installer_id": int(raw_installer) if raw_installer else None,
                            "count": len(data) if isinstance(data, list) else None,
                            "stocks": data,
                        },
                    )
                    return
                official_stock_match = re.fullmatch(
                    r"/api/imperium-official/stocks/(\d+)/items",
                    parsed.path,
                )
                if official_stock_match:
                    stock_id = int(official_stock_match.group(1))
                    data = client.stock_items(stock_id)
                    self._json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "source": "imperium_official_http",
                            "credential_scope": "server_integration",
                            "profile": profile.key,
                            "stock_id": stock_id,
                            "count": len(data) if isinstance(data, list) else None,
                            "items": data,
                        },
                    )
                    return
            if parsed.path == "/api/status":
                payload = profile.api.status()
                payload["codes"] = _merged_close_code_metadata(profile)
                payload.update(profile.public_dict())
                self._json(HTTPStatus.OK, payload)
                return
            if parsed.path == "/api/failures":
                failures = _failure_list(profile)
                self._json(
                    HTTPStatus.OK,
                    {"ok": True, "count": len(failures), "failures": failures},
                )
                return
            if parsed.path == "/api/close-report":
                query = parse_qs(parsed.query)
                raw_date = str(
                    query.get("date", [dt.date.today().isoformat()])[0]
                ).strip()
                report_date = dt.date.fromisoformat(raw_date)
                if abs((dt.date.today() - report_date).days) > 90:
                    raise ValueError("O relatorio permite consultar ate 90 dias")
                if query.get("live") == ["1"]:
                    self._json(HTTPStatus.OK, _close_control_live_snapshot(profile, report_date))
                    return
                self._json(
                    HTTPStatus.OK,
                    profile.close_report.public_state(report_date),
                )
                return
            if parsed.path in ("/api/close-report/export.xlsx", "/api/close-report.xlsx"):
                query = parse_qs(parsed.query)
                raw_date = str(
                    query.get("date", [dt.date.today().isoformat()])[0]
                ).strip()
                report_date = dt.date.fromisoformat(raw_date)
                if abs((dt.date.today() - report_date).days) > 90:
                    raise ValueError("O relatorio permite consultar ate 90 dias")
                records = profile.close_report.list(report_date)
                xlsx_bytes = build_close_report_xlsx(records, report_date, profile.label)
                filename = f"relatorio-baixas-{profile.key}-{report_date:%Y%m%d}.xlsx"
                self._binary(
                    HTTPStatus.OK,
                    xlsx_bytes,
                    content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    filename=filename,
                )
                return
            installer_detail_match = re.fullmatch(
                r"/api/orders/(\d+)/installer",
                parsed.path,
            )
            if installer_detail_match is not None:
                id_os = int(installer_detail_match.group(1))
                order, _order_source, _history_record = _resolve_operational_order(
                    profile,
                    id_os,
                )
                if order is None:
                    raise ValueError("A OS nao foi localizada no historico operacional do Imperium")
                # Validacao manual priorizada pela fila FIFO; sem baixa automatica.
                if not OPERATION_GATE.acquire(timeout=75.0):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                try:
                    result = profile.api.order_installer(order)
                    with profile.cache_lock:
                        profile.installer_overrides[id_os] = result[
                            "installer_name"
                        ]
                    self._json(HTTPStatus.OK, result)
                finally:
                    OPERATION_GATE.release()
                return
            installer_preview_match = re.fullmatch(
                r"/api/orders/(\d+)/installer-change-preview",
                parsed.path,
            )
            if installer_preview_match is not None:
                query = parse_qs(parsed.query)
                serial = query.get("serial", [""])[0].strip()
                if not serial:
                    raise ValueError("Informe o serial")
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                try:
                    preview = _installer_change_preview(
                        profile,
                        int(installer_preview_match.group(1)),
                        serial,
                    )
                    self._json(HTTPStatus.OK, preview)
                finally:
                    OPERATION_GATE.release()
                return
            transfer_preview_match = re.fullmatch(
                r"/api/orders/(\d+)/serialized-transfer-preview",
                parsed.path,
            )
            if transfer_preview_match is not None:
                query = parse_qs(parsed.query)
                serial = query.get("serial", [""])[0].strip()
                if not serial:
                    raise ValueError("Informe o serial")
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                try:
                    preview = _serialized_transfer_preview(
                        profile,
                        int(transfer_preview_match.group(1)),
                        serial,
                    )
                    self._json(HTTPStatus.OK, preview)
                finally:
                    OPERATION_GATE.release()
                return
            if parsed.path == "/api/stock/technicians":
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                try:
                    technicians = profile.api.list_stock_technicians()
                    self._json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "count": len(technicians),
                            "technicians": technicians,
                        },
                    )
                finally:
                    OPERATION_GATE.release()
                return
            if parsed.path == "/api/serials/consult":
                query = parse_qs(parsed.query)
                raw_serials = str(query.get("serials", [""])[0])
                serials = list(dict.fromkeys(
                    part.upper() for part in re.split(r"[,;\\s]+", raw_serials.strip())
                    if part.strip()
                ))
                if not serials or len(serials) > 20:
                    raise ValueError("Informe de 1 a 20 seriais por consulta")
                if any(not re.fullmatch(r"[A-Z0-9._/\\-]{4,50}", value)
                       for value in serials):
                    raise ValueError("Ha seriais invalidos na lista")
                references = {
                    serial: OPERATIONAL_STORE.serial_references(
                        serial, profile=profile.key
                    )
                    for serial in serials
                }
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(HTTPStatus.CONFLICT, {
                        "ok": False,
                        "error": "Outra operacao Imperium esta em andamento. Tente novamente.",
                    })
                    return
                live_error = ""
                try:
                    try:
                        live = profile.api.find_serial_owners(serials)
                    except Exception:
                        LOGGER.exception("Falha na consulta de seriais em lote")
                        live = [{"serial": serial, "found": False} for serial in serials]
                        live_error = "Consulta atual do Imperium indisponivel; veja apenas o historico."
                finally:
                    OPERATION_GATE.release()
                by_serial = {record["serial"]: record for record in live}
                self._json(HTTPStatus.OK, {
                    "ok": True,
                    "profile": profile.key,
                    "source": "imperium_datasnap",
                    "historical_source": "dominium_operational_store",
                    "live_error": live_error,
                    "results": [
                        {
                            "serial": serial,
                            "live": by_serial.get(serial),
                            "history": references[serial],
                        }
                        for serial in serials
                    ],
                })
                return
            if parsed.path == "/api/stock/serial-owner":
                query = parse_qs(parsed.query)
                serial = query.get("serial", [""])[0].strip()
                if not serial:
                    raise ValueError("Informe o serial")
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                try:
                    self._json(
                        HTTPStatus.OK,
                        profile.api.find_serial_owner(serial),
                    )
                finally:
                    OPERATION_GATE.release()
                return
            if parsed.path == "/api/stock":
                query = parse_qs(parsed.query)
                try:
                    stock_id = int(query.get("stock_id", ["0"])[0])
                except ValueError as exc:
                    raise ValueError("Estoque invalido") from exc
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                try:
                    self._json(
                        HTTPStatus.OK,
                        profile.api.technician_stock(stock_id),
                    )
                finally:
                    OPERATION_GATE.release()
                return
            inventory_match = re.fullmatch(
                r"/api/orders/(\d+)/material-inventory",
                parsed.path,
            )
            if inventory_match is not None:
                id_os = int(inventory_match.group(1))
                order, _order_source, _history_record = _resolve_operational_order(
                    profile,
                    id_os,
                )
                if order is None:
                    raise ValueError("A OS nao foi localizada no historico operacional do Imperium")
                if not OPERATION_GATE.acquire(timeout=10.0):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                try:
                    LOGGER.info(
                        "[%s] Consultando estoque para IdOS %s",
                        profile.label,
                        id_os,
                    )
                    query = parse_qs(parsed.query)
                    req_installer_id = query.get("installer_id", [None])[0]
                    resolved_installer_id = (
                        int(req_installer_id)
                        if req_installer_id and req_installer_id.isdigit()
                        else None
                    )
                    if resolved_installer_id is None:
                        req_login = (
                            query.get("login")
                            or query.get("technician_login")
                            or [""]
                        )[0].strip().upper()
                        req_name = (
                            query.get("name")
                            or query.get("technician")
                            or [""]
                        )[0].strip()
                        if not req_login and not req_name:
                            evidence = _live_technician_evidence(profile, order)
                            if evidence:
                                req_login = str(
                                    evidence.get("technician_login") or ""
                                ).strip().upper()
                                req_name = str(
                                    evidence.get("technician_name") or ""
                                ).strip()
                        if req_login or req_name:
                            st, _ = _resolve_imperium_installer_for_toa(
                                profile,
                                {"login": req_login, "name": req_name},
                            )
                            if st and st.get("installer_id"):
                                resolved_installer_id = int(st["installer_id"])
                    inventory = profile.api.list_material_inventory(
                        id_os,
                        installer_id=resolved_installer_id,
                    )
                    self._json(HTTPStatus.OK, inventory)
                finally:
                    OPERATION_GATE.release()
                return
            if parsed.path == "/api/orders":
                query = parse_qs(parsed.query)
                raw_date = query.get("date", [dt.date.today().isoformat()])[0]
                date = dt.date.fromisoformat(raw_date)
                status_filter = str(
                    query.get("status", ["field"])[0]
                ).strip().lower()
                allowed_statuses = {
                    "all",
                    "field",
                    "completed",
                    "canceled",
                    "rescheduled",
                }
                if status_filter not in allowed_statuses:
                    raise ValueError("Filtro de status invalido")
                service_type_filter = str(
                    query.get("service_type", ["all"])[0]
                ).strip().lower()
                allowed_service_types = {
                    "all",
                    "installation",
                    "technical",
                    "disconnection",
                    "stock",
                }
                if service_type_filter not in allowed_service_types:
                    raise ValueError("Filtro de tipo de servico invalido")
                if date != dt.date.today():
                    raise ValueError("O painel permite consultar somente a data de hoje")
                wait_for_fresh = (
                    query.get("wait_for_fresh") == ["1"]
                    and profile.key == "natal"
                    and status_filter == "field"
                    and service_type_filter == "all"
                )
                acquired = (
                    OPERATION_GATE.acquire(timeout=35.0)
                    if wait_for_fresh
                    else OPERATION_GATE.acquire(blocking=False)
                )
                if not acquired:
                    with profile.cache_lock:
                        cached_orders = list(profile.order_cache.values())
                        cached_date = profile.cache_date
                    if (
                        not wait_for_fresh
                        and cached_date == date
                        and status_filter == "field"
                        and service_type_filter == "all"
                    ):
                        LOGGER.info(
                            "[%s] Consulta atendida pelo cache: %s OS",
                            profile.label,
                            len(cached_orders),
                        )
                        cached_response_rows = _enrich_orders(
                            profile,
                            date,
                            cached_orders,
                        )
                        self._json(
                            HTTPStatus.OK,
                            {
                                "date": date.isoformat(),
                                "count": len(cached_orders),
                                "orders": cached_response_rows,
                                "stale": True,
                            },
                        )
                        _record_operational_orders(profile, cached_response_rows)
                        return
                    LOGGER.warning(
                        "[%s] Consulta aguardando outra operacao", profile.label
                    )
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                started = time.monotonic()
                try:
                    LOGGER.info(
                        "[%s] Consultando ordens de %s (status=%s, tipo=%s)",
                        profile.label,
                        date.isoformat(),
                        status_filter,
                        service_type_filter,
                    )
                    if status_filter == "all":
                        by_id: dict[int, Order] = {}
                        for current_status in (
                            "field",
                            "completed",
                            "canceled",
                            "rescheduled",
                        ):
                            for order in profile.api.list_orders(
                                date,
                                status=current_status,
                                service_type=service_type_filter,
                            ):
                                by_id[order.id_os] = order
                        orders = list(by_id.values())
                    else:
                        orders = profile.api.list_orders(
                            date,
                            status=status_filter,
                            service_type=service_type_filter,
                        )
                    operational_view = status_filter == "field"
                    if operational_view and service_type_filter == "all":
                        with profile.cache_lock:
                            profile.order_cache.clear()
                            profile.order_cache.update(
                                {order.id_os: order for order in orders}
                            )
                            profile.cache_date = date
                            profile.cache_generation = getattr(
                                profile,
                                "cache_generation",
                                0,
                            ) + 1
                        _reconcile_failures(profile, orders)
                    LOGGER.info(
                        "[%s] Consulta concluida: %s ordens em %.1fs",
                        profile.label,
                        len(orders),
                        time.monotonic() - started,
                    )
                    response_rows = (
                        _enrich_orders(profile, date, orders)
                        if operational_view
                        else _read_only_order_rows(profile, date, orders)
                    )
                    response_payload = {
                        "date": date.isoformat(),
                        "count": len(orders),
                        "status_filter": status_filter,
                        "service_type_filter": service_type_filter,
                        "read_only": not operational_view,
                        "orders": response_rows,
                    }
                finally:
                    OPERATION_GATE.release()
                self._json(HTTPStatus.OK, response_payload)
                _record_operational_orders(profile, response_rows)
                return
            self._static(parsed.path)
        except ValueError as exc:
            LOGGER.warning("Requisicao GET invalida %s: %s", self.path, exc)
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
        except (DataSnapError, OSError) as exc:
            LOGGER.exception("Erro ao atender GET %s", self.path)
            self._json(HTTPStatus.BAD_GATEWAY, {"ok": False, "error": str(exc)})
        except Exception as exc:
            LOGGER.exception("Erro inesperado ao atender GET %s", self.path)
            self._json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"ok": False, "error": "Erro interno; consulte o suporte"},
            )

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if not self._security_preflight("POST", parsed.path):
            return
        if parsed.path == "/api/adhesion-jobs" or parsed.path.startswith("/api/adhesion-jobs/"):
            self._adhesion_queue_request("POST", parsed)
            return
        if parsed.path.startswith('/api/disconnection/'):
            self._desc_request('POST', self.path)
            return
        if parsed.path == "/api/auth/register":
            try:
                if not _registration_enabled():
                    self._json(
                        HTTPStatus.FORBIDDEN,
                        {"ok": False, "error": "Novos cadastros estao desabilitados"},
                    )
                    return
                bootstrap_required = not AUTH_STORE.has_users()
                if bootstrap_required and not _bootstrap_enabled():
                    self._json(
                        HTTPStatus.FORBIDDEN,
                        {
                            "ok": False,
                            "error": "O administrador inicial deve ser criado diretamente no servidor",
                        },
                    )
                    return
                body = self._body(max_length=8 * 1024)
                # Build display_name from first_name + last_name;
                # fall back to display_name for backwards compat.
                first = " ".join(str(body.get("first_name") or "").strip().split())
                last = " ".join(str(body.get("last_name") or "").strip().split())
                if first or last:
                    display_name = f"{first} {last}".strip()
                else:
                    display_name = body.get("display_name") or ""
                user = AUTH_STORE.register(
                    body.get("username"),
                    display_name,
                    body.get("password"),
                    allow_bootstrap=_bootstrap_enabled(),
                    contact_email=body.get("contact_email") or None,
                )
                payload = {
                    "ok": True,
                    "user": user,
                    "pending_approval": user["status"] != "active",
                }
                if user["status"] == "active":
                    token, csrf, user = AUTH_STORE.create_session(
                        int(user["id"]),
                        str(self.headers.get("User-Agent", "")),
                    )
                    self._queue_session_cookie(token)
                    self._dominium_auth_session = {
                        "user": user,
                        "csrf_token": csrf,
                        "csrf_hash": hashlib.sha256(csrf.encode("ascii")).hexdigest(),
                    }
                    payload.update(
                        {"authenticated": True, "user": user, "csrf_token": csrf}
                    )
                AUTH_STORE.audit(
                    user=user,
                    action="auth.register",
                    result="active" if user["status"] == "active" else "pending",
                    request_id=getattr(self, "_request_id", ""),
                    target=user["username"],
                )
                self._json(HTTPStatus.CREATED, payload)
            except AuthError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        if parsed.path == "/api/auth/login":
            try:
                body = self._body(max_length=8 * 1024)
                user = AUTH_STORE.authenticate(body.get("username"), body.get("password"))
                token, csrf, user = AUTH_STORE.create_session(
                    int(user["id"]),
                    str(self.headers.get("User-Agent", "")),
                )
                self._queue_session_cookie(token)
                self._dominium_auth_session = {
                    "user": user,
                    "csrf_token": csrf,
                    "csrf_hash": hashlib.sha256(csrf.encode("ascii")).hexdigest(),
                }
                AUTH_STORE.audit(
                    user=user,
                    action="auth.login",
                    result="success",
                    request_id=getattr(self, "_request_id", ""),
                    target=user["username"],
                )
                self._json(
                    HTTPStatus.OK,
                    {"ok": True, "authenticated": True, "user": user, "csrf_token": csrf},
                )
            except AuthError as exc:
                AUTH_STORE.audit(
                    user=None,
                    action="auth.login",
                    result="denied",
                    request_id=getattr(self, "_request_id", ""),
                )
                self._json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": str(exc)})
            return
        if parsed.path == "/api/stock/quality-control":
            try:
                body = self._body(max_length=16 * 1024)
                current = self._current_user() or {}
                actor = str(current.get("username") or current.get("id") or "operador")
                saved = get_quality_control_store().save_item(body, user=actor)
                self._auth_audit(
                    "stock.quality_control.save", "success",
                    target=str(saved.get("material") or ""),
                    metadata={"record_id": saved.get("id")},
                )
                self._json(HTTPStatus.OK, {"ok": True, "item": saved})
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            except Exception:
                LOGGER.exception("Falha ao salvar controle de qualidade Supabase")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "error": "Nao foi possivel salvar; verifique conexao Supabase e codigo duplicado"},
                )
            return
        if parsed.path == "/api/auth/logout":
            user = self._current_user()
            AUTH_STORE.revoke_session(self._session_token())
            AUTH_STORE.audit(
                user=user,
                action="auth.logout",
                result="success",
                request_id=getattr(self, "_request_id", ""),
            )
            self._clear_session_cookie()
            self._clear_site_data = True
            self._json(HTTPStatus.OK, {"ok": True})
            return
        approve_match = re.fullmatch(r"/api/auth/users/(\d+)/approve", parsed.path)
        if approve_match:
            try:
                body = self._body(max_length=4 * 1024)
                current = self._current_user()
                user = AUTH_STORE.approve(
                    int(approve_match.group(1)),
                    role=str(body.get("role") or "controller"),
                    approved_by=int(current["id"]),
                )
                self._auth_audit(
                    "auth.user.approve",
                    "success",
                    target=user["username"],
                    metadata={"role": user["role"]},
                )
                self._json(HTTPStatus.OK, {"ok": True, "user": user})
            except AuthError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        reject_match = re.fullmatch(r"/api/auth/users/(\d+)/reject", parsed.path)
        if reject_match:
            try:
                body = self._body(max_length=4 * 1024)
                current = self._current_user()
                reason = str(body.get("reason") or "").strip()
                user = AUTH_STORE.reject(
                    int(reject_match.group(1)),
                    rejected_by=int(current["id"]),
                    reason=reason,
                )
                self._auth_audit(
                    "auth.user.reject",
                    "success",
                    target=user["username"],
                    metadata={"reason": reason[:200] if reason else ""},
                )
                self._json(HTTPStatus.OK, {"ok": True, "user": user})
            except AuthError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        identity_match = re.fullmatch(r"/api/auth/users/(\d+)/imperium-identity", parsed.path)
        if identity_match:
            try:
                body = self._body(max_length=4 * 1024)
                current = self._current_user()
                profile_key = str(body.get("profile") or "").strip().lower()
                if profile_key not in PROFILES:
                    raise AuthError("Base Imperium invalida")
                profile = PROFILES[profile_key]
                if not profile.controller_id:
                    raise AuthError("Esta base nao possui controlador DataSnap validado")
                user = AUTH_STORE.set_imperium_identity(
                    int(identity_match.group(1)),
                    profile_key=profile_key,
                    imperium_username=body.get("imperium_username"),
                    controller_id=profile.controller_id,
                    verified_by=int(current["id"]),
                )
                self._auth_audit(
                    "auth.imperium_identity.link",
                    "success",
                    target=user["username"],
                    external_actor=str(body.get("imperium_username") or ""),
                    metadata={"profile": profile_key, "controller_id": profile.controller_id},
                )
                self._json(HTTPStatus.OK, {"ok": True, "user": user})
            except AuthError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        if parsed.path == "/api/toa-datalake/ingest":
            try:
                body = self._body(max_length=24 * 1024 * 1024)
                result = TOA_DATALAKE.ingest(body)
                _sync_datalake_to_operational(body)
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            except Exception as exc:
                LOGGER.exception("Falha ao receber lote do datalake TOA")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            return
        if parsed.path == "/api/toa-datalake/collect-now":
            try:
                if TOA_LOCAL_COLLECTOR is None:
                    raise RuntimeError("Coletor local TOA indisponivel")
                self._json(HTTPStatus.OK, TOA_LOCAL_COLLECTOR.collect_now())
            except (ValueError, RuntimeError) as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            except Exception as exc:
                LOGGER.exception("Falha na coleta local imediata do TOA")
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": "Erro interno; consulte o suporte"})
            return
        if parsed.path == "/api/toa-datalake/detail-queue":
            try:
                body = self._body(max_length=4 * 1024)
                self._json(
                    HTTPStatus.OK,
                    TOA_DATALAKE.detail_queue(int(body.get("limit") or 100)),
                )
            except (TypeError, ValueError) as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        if parsed.path == "/api/voice/synthesize":
            try:
                body = self._body(max_length=4 * 1024)
                audio = EDGE_VOICE.synthesize(
                    body.get("text"),
                    voice=str(body.get("voice") or "pt-BR-FranciscaNeural"),
                    rate=str(body.get("rate") or "-5%"),
                )
                self._audio(audio)
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            except EdgeVoiceError as exc:
                LOGGER.warning("Voz neural indisponivel: %s", exc)
                self._json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    {"ok": False, "error": str(exc), "fallback": "browser"},
                )
            return
        if parsed.path == "/api/monitor/snapshot":
            try:
                requested_profile = _profile_from_query(parsed.query)
                body = self._body(max_length=24 * 1024 * 1024)
                grouped_sources = _route_monitor_sources(
                    _decode_monitor_sources(body)
                )
                snapshots = {
                    profile_key: _build_monitor_snapshot_batch(
                        PROFILES[profile_key], profile_sources, persist=False
                    )
                    for profile_key, profile_sources in grouped_sources.items()
                }
                for profile_key, snapshot_item in snapshots.items():
                    _persist_monitor_snapshot(PROFILES[profile_key], snapshot_item)
                selected_profile = (
                    requested_profile.key
                    if requested_profile.key in snapshots
                    else next(iter(snapshots))
                )
                snapshot = snapshots[selected_profile]
                summaries = {
                    profile_key: {
                        "profile": profile_key,
                        "source_files": item["source_files"],
                        "order_count": item["order_count"],
                        "assignment_count": item["assignment_count"],
                        "timeline_activity_count": item["timeline_activity_count"],
                        "reallocation_count": item["reallocation_count"],
                    }
                    for profile_key, item in snapshots.items()
                }
                self._json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "active": True,
                        "snapshot": snapshot,
                        "profiles": summaries,
                        "routed_from": requested_profile.key,
                        "routed_to": selected_profile,
                    },
                )
            except (ValueError, OperationBlocked) as exc:
                LOGGER.warning("CSV rejeitado no Monitor: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except Exception as exc:
                LOGGER.exception("Erro ao atualizar Monitor por CSV")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            return
        if parsed.path == "/api/monitor/snapshot/clear":
            try:
                profile = _profile_from_query(parsed.query)
                removed = _clear_monitor_snapshot(profile)
                self._json(
                    HTTPStatus.OK,
                    {"ok": True, "active": False, "removed": removed},
                )
            except ValueError as exc:
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            return
        if parsed.path == "/api/intelligence/serial-audit":
            try:
                profile = _profile_from_query(parsed.query)
                body = self._body()
                report_date = dt.date.fromisoformat(
                    str(body.get("date") or dt.date.today().isoformat())
                )
                if abs((dt.date.today() - report_date).days) > 90:
                    raise ValueError("A auditoria permite consultar ate 90 dias")
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde para auditar os seriais"
                            ),
                        },
                    )
                    return
                try:
                    result = audit_serial_assignments(
                        profile,
                        LOG_ROOT / "toa-captures" / "live",
                        report_date,
                    )
                finally:
                    OPERATION_GATE.release()
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            except (DataSnapError, OSError) as exc:
                LOGGER.exception("Falha na auditoria de seriais")
                self._json(HTTPStatus.BAD_GATEWAY, {"ok": False, "error": str(exc)})
            except Exception as exc:
                LOGGER.exception("Erro inesperado na auditoria de seriais")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            return
        if parsed.path.startswith("/api/disconnect-automation/"):
            try:
                body = self._body()
                operation = parsed.path.rsplit("/", 1)[-1]
                if operation == "prepare":
                    profile_key = str(body.get("profile", "natal")).strip()
                    target = str(body.get("target", "rn")).strip().lower()
                    date = str(
                        body.get("date", dt.date.today().isoformat())
                    ).strip()
                    if date != dt.date.today().isoformat():
                        raise ValueError(
                            "A automacao de desconexao aceita somente a data de hoje"
                        )
                    registry = TOA_CONTRACTS.public_state(
                        profile=profile_key,
                        date=date,
                    )
                    result = DISCONNECT_AUTOMATION.prepare(
                        registry.get("records", ()),
                        date=date,
                        profile=profile_key,
                        target=target,
                    )
                elif operation == "action":
                    result = DISCONNECT_AUTOMATION.action(body.get("action", ""))
                elif operation == "claim":
                    result = DISCONNECT_AUTOMATION.claim()
                elif operation == "update":
                    result = DISCONNECT_AUTOMATION.update(
                        str(body.get("contract", "")),
                        str(body.get("lease_token", "")),
                        str(body.get("status", "")),
                        result=(
                            body.get("result")
                            if isinstance(body.get("result"), dict)
                            else {}
                        ),
                        error=str(body.get("error", "")),
                        reasons=(
                            body.get("reasons")
                            if isinstance(body.get("reasons"), list)
                            else ()
                        ),
                    )
                else:
                    raise ValueError("Operacao de automacao invalida")
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except Exception as exc:
                LOGGER.exception(
                    "Falha na automacao de desconexao em %s", parsed.path
                )
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            return
        if parsed.path == "/api/toa-live/connect":
            try:
                body = self._body()
                self._json(
                    HTTPStatus.OK,
                    TOA_LIVE.open_session(
                        body.get("username", ""),
                        body.get("password", ""),
                        body.get("access_mode", "direct"),
                    ),
                )
            except ValueError as exc:
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except Exception as exc:
                LOGGER.exception("Falha ao conectar a sessao TOA ao vivo")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "error": str(exc)},
                )
            return
        if parsed.path == "/api/toa-live/lookup":
            self._toa_live_lookup_request(parsed)
            return
        if parsed.path == "/api/toa-capture/analyze":
            try:
                body = self._body(max_length=512 * 1024)
                contracts = body.get("contracts", "")
                if isinstance(contracts, str):
                    contracts = re.split(r"[\s,;]+", contracts)
                elif not isinstance(contracts, list):
                    raise ValueError("A lista de contratos e invalida")
                result = TOA_CAPTURE_CATALOG.analyze(
                    str(body.get("lot_key", "")), contracts
                )
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc), "dry_run_only": True},
                )
            except Exception as exc:
                LOGGER.exception("Falha no teste de automacao somente leitura")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {
                        "ok": False,
                        "error": "Erro interno; consulte o suporte",
                        "dry_run_only": True,
                    },
                )
            return
        if parsed.path == "/api/auto-improductive-close/toggle":
            try:
                body = self._body(max_length=16 * 1024)
                enabled = body.get("enabled")
                if not isinstance(enabled, bool):
                    raise ValueError("Informe enabled=true ou enabled=false")
                operator = self._current_user() or {}
                if str(operator.get("role") or "").strip().lower() not in {
                    "admin",
                    "controller",
                    "supervisor",
                }:
                    self._json(
                        HTTPStatus.FORBIDDEN,
                        {
                            "ok": False,
                            "error": "Somente admin ou supervisor pode alterar a auto-baixa",
                        },
                    )
                    return
                state = _set_auto_improductive_enabled(enabled)
                self._auth_audit(
                    "auto_improductive.toggle",
                    "enabled" if enabled else "disabled",
                    metadata={"interval_seconds": 300},
                )
                self._json(HTTPStatus.OK, state)
            except ValueError as exc:
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            return
        if parsed.path == "/api/toa-automation/run":
            try:
                state = _remote_toa_automation_request("/toa/import", method="POST")
            except Exception as exc:
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "remote_server": True, "error": str(exc)},
                )
                return
            self._json(HTTPStatus.ACCEPTED, state)
            return
        serialized_transfer_match = re.fullmatch(
            r"/api/orders/(\d+)/transfer-serial",
            parsed.path,
        )
        if serialized_transfer_match is not None:
            gate_acquired = False
            request_key: tuple[str, str] | None = None
            try:
                profile = _profile_from_query(parsed.query)
                body = self._body()
                if body.get("confirmed") is not True:
                    raise ValueError("Confirme a transferencia do equipamento")
                preview_token = str(body.get("preview_token", "")).strip()
                if not re.fullmatch(r"[0-9a-f]{64}", preview_token):
                    raise ValueError("A confirmacao da previa e invalida")
                request_key = (profile.key, preview_token)
                with SERIAL_TRANSFER_LOCK:
                    previous = SERIAL_TRANSFER_REQUESTS.get(request_key)
                    if previous and previous.get("state") == "done":
                        result = dict(previous["result"])
                        result["duplicate_request"] = True
                        self._json(HTTPStatus.OK, result)
                        return
                    if previous and previous.get("state") in (
                        "running",
                        "uncertain",
                    ):
                        self._json(
                            HTTPStatus.CONFLICT,
                            {
                                "ok": False,
                                "uncertain": previous.get("state") == "uncertain",
                                "error": previous.get(
                                    "error",
                                    "Esta transferencia ja esta em andamento",
                                ),
                            },
                        )
                        return
                    stored = SERIAL_TRANSFER_PREVIEWS.get(request_key)
                    if stored is None or (
                        time.monotonic() - float(stored.get("created_at", 0))
                        > SERIAL_TRANSFER_PREVIEW_TTL
                    ):
                        SERIAL_TRANSFER_PREVIEWS.pop(request_key, None)
                        raise ValueError(
                            "A previa expirou. Localize o serial novamente"
                        )
                    preview = stored["preview"]
                    if int(preview["id_os"]) != int(
                        serialized_transfer_match.group(1)
                    ):
                        raise ValueError("A previa pertence a outra OS")
                    SERIAL_TRANSFER_REQUESTS[request_key] = {
                        "state": "running"
                    }
                if not OPERATION_GATE.acquire(blocking=False):
                    with SERIAL_TRANSFER_LOCK:
                        SERIAL_TRANSFER_REQUESTS.pop(request_key, None)
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                gate_acquired = True
                result = profile.api.transfer_serialized_equipment(preview)
                with SERIAL_TRANSFER_LOCK:
                    SERIAL_TRANSFER_REQUESTS[request_key] = {
                        "state": "done",
                        "result": result,
                    }
                    SERIAL_TRANSFER_PREVIEWS.pop(request_key, None)
                LOGGER.warning(
                    "[%s] Serial %s transferido de %s para %s",
                    profile.label,
                    result["serial"],
                    result["source"]["technician_name"],
                    result["target"]["technician_name"],
                )
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                if request_key is not None:
                    with SERIAL_TRANSFER_LOCK:
                        if SERIAL_TRANSFER_REQUESTS.get(
                            request_key, {}
                        ).get("state") == "running":
                            SERIAL_TRANSFER_REQUESTS.pop(request_key, None)
                LOGGER.warning("Transferencia serializada invalida: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except SerializedTransferUncertainError as exc:
                error = str(exc)
                if request_key is not None:
                    with SERIAL_TRANSFER_LOCK:
                        SERIAL_TRANSFER_REQUESTS[request_key] = {
                            "state": "uncertain",
                            "error": error,
                        }
                LOGGER.exception("Resultado incerto na transferencia serializada")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "uncertain": True, "error": error},
                )
            except (DataSnapError, OSError) as exc:
                if request_key is not None:
                    with SERIAL_TRANSFER_LOCK:
                        if SERIAL_TRANSFER_REQUESTS.get(
                            request_key, {}
                        ).get("state") == "running":
                            SERIAL_TRANSFER_REQUESTS.pop(request_key, None)
                LOGGER.exception("Falha antes da transferencia serializada")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "uncertain": False, "error": str(exc)},
                )
            except Exception as exc:
                if request_key is not None:
                    with SERIAL_TRANSFER_LOCK:
                        if SERIAL_TRANSFER_REQUESTS.get(
                            request_key, {}
                        ).get("state") == "running":
                            SERIAL_TRANSFER_REQUESTS.pop(request_key, None)
                LOGGER.exception("Erro inesperado na transferencia serializada")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            finally:
                if gate_acquired:
                    OPERATION_GATE.release()
            return
        installer_change_match = re.fullmatch(
            r"/api/orders/(\d+)/move-installer",
            parsed.path,
        )
        if installer_change_match is not None:
            gate_acquired = False
            request_key: tuple[str, str] | None = None
            changed: list[dict] = []
            try:
                profile = _profile_from_query(parsed.query)
                body = self._body()
                if body.get("confirmed") is not True:
                    raise ValueError("Confirme a alteracao do instalador")
                serial = str(body.get("serial", "")).strip().upper()
                preview_token = str(body.get("preview_token", "")).strip()
                if not re.fullmatch(r"[0-9a-f]{64}", preview_token):
                    raise ValueError("A confirmacao da previa e invalida")
                request_key = (profile.key, preview_token)
                with INSTALLER_CHANGE_REQUESTS_LOCK:
                    previous = INSTALLER_CHANGE_REQUESTS.get(request_key)
                    if previous and previous.get("state") == "done":
                        result = dict(previous["result"])
                        result["duplicate_request"] = True
                        self._json(HTTPStatus.OK, result)
                        return
                    if previous and previous.get("state") in (
                        "running",
                        "uncertain",
                    ):
                        self._json(
                            HTTPStatus.CONFLICT,
                            {
                                "ok": False,
                                "uncertain": previous.get("state") == "uncertain",
                                "error": previous.get(
                                    "error",
                                    "Esta movimentacao ja esta em andamento",
                                ),
                            },
                        )
                        return
                    INSTALLER_CHANGE_REQUESTS[request_key] = {
                        "state": "running"
                    }
                if not OPERATION_GATE.acquire(blocking=False):
                    with INSTALLER_CHANGE_REQUESTS_LOCK:
                        INSTALLER_CHANGE_REQUESTS.pop(request_key, None)
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                gate_acquired = True
                preview = _installer_change_preview(
                    profile,
                    int(installer_change_match.group(1)),
                    serial,
                )
                if preview["preview_token"] != preview_token:
                    raise ValueError(
                        "As OS deste contrato mudaram desde a previa. "
                        "Revise a lista e confirme novamente"
                    )
                LOGGER.warning(
                    "[%s] Alterando %s OS do contrato %s para %s",
                    profile.label,
                    preview["count"],
                    preview["contract"],
                    preview["installer_name"],
                )
                for order in preview["orders"]:
                    profile.api.change_order_installer(
                        int(order["id_os"]),
                        int(preview["installer_id"]),
                    )
                    changed.append(order)
                    with profile.cache_lock:
                        profile.installer_overrides[int(order["id_os"])] = (
                            preview["installer_name"]
                        )
                result = {
                    "ok": True,
                    "contract": preview["contract"],
                    "installer_id": preview["installer_id"],
                    "installer_name": preview["installer_name"],
                    "count": len(changed),
                    "orders": changed,
                }
                with INSTALLER_CHANGE_REQUESTS_LOCK:
                    INSTALLER_CHANGE_REQUESTS[request_key] = {
                        "state": "done",
                        "result": result,
                    }
                LOGGER.warning(
                    "[%s] Instalador alterado em %s OS do contrato %s",
                    profile.label,
                    len(changed),
                    preview["contract"],
                )
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                if request_key is not None:
                    with INSTALLER_CHANGE_REQUESTS_LOCK:
                        if (
                            INSTALLER_CHANGE_REQUESTS.get(
                                request_key, {}
                            ).get("state")
                            == "running"
                        ):
                            INSTALLER_CHANGE_REQUESTS.pop(request_key, None)
                LOGGER.warning("Alteracao de instalador invalida: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except (DataSnapError, OSError) as exc:
                error = (
                    "O resultado da alteracao ficou incerto e nao sera "
                    "repetido automaticamente. Confira o contrato no "
                    f"Imperium: {exc}"
                )
                if request_key is not None:
                    with INSTALLER_CHANGE_REQUESTS_LOCK:
                        INSTALLER_CHANGE_REQUESTS[request_key] = {
                            "state": "uncertain",
                            "error": error,
                        }
                LOGGER.exception("Falha na alteracao de instalador")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {
                        "ok": False,
                        "uncertain": True,
                        "error": error,
                        "changed": changed,
                    },
                )
            except Exception as exc:
                if request_key is not None:
                    with INSTALLER_CHANGE_REQUESTS_LOCK:
                        INSTALLER_CHANGE_REQUESTS[request_key] = {
                            "state": "uncertain",
                            "error": "Erro interno; consulte o suporte",
                        }
                LOGGER.exception("Erro inesperado na alteracao de instalador")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            finally:
                if gate_acquired:
                    OPERATION_GATE.release()
            return
        if parsed.path == "/api/orders/bulk-create":
            request_key: tuple[str, str] | None = None
            gate_acquired = False
            profile: ProfileRuntime | None = None
            preview = None
            started = time.monotonic()
            try:
                profile = _profile_from_query(parsed.query)
                if not profile.native_creation_enabled:
                    raise ValueError(
                        f"Criacao nativa de OS ainda nao mapeada para {profile.label}"
                    )
                body = self._body(max_length=256 * 1024)
                if body.get("confirmed") is not True:
                    raise ValueError("Confirme a criacao das ordens de servico")
                try:
                    technician_id = int(body.get("technician_id", 0))
                except (TypeError, ValueError) as exc:
                    raise ValueError("Selecione um tecnico valido") from exc
                if technician_id <= 0:
                    raise ValueError("Selecione um tecnico valido")
                request_id = str(body.get("request_id", "")).strip()
                if not re.fullmatch(r"[A-Za-z0-9_-]{12,100}", request_id):
                    raise ValueError("Identificador da operacao invalido")
                request_key = (profile.key, request_id)
                with BULK_CREATE_REQUESTS_LOCK:
                    previous = BULK_CREATE_REQUESTS.get(request_key)
                    if previous and previous.get("state") == "done":
                        payload = dict(previous["result"])
                        payload["repeated_request"] = True
                        self._json(HTTPStatus.OK, payload)
                        return
                    if previous and previous.get("state") == "running":
                        self._json(
                            HTTPStatus.CONFLICT,
                            {
                                "ok": False,
                                "error": "Esta criacao de OS ainda esta em andamento",
                            },
                        )
                        return
                    if previous and previous.get("state") == "uncertain":
                        self._json(
                            HTTPStatus.CONFLICT,
                            {
                                "ok": False,
                                "uncertain": True,
                                "error": previous["error"],
                            },
                        )
                        return
                    BULK_CREATE_REQUESTS[request_key] = {"state": "running"}

                gate_acquired = OPERATION_GATE.acquire(blocking=False)
                if not gate_acquired:
                    with BULK_CREATE_REQUESTS_LOCK:
                        BULK_CREATE_REQUESTS.pop(request_key, None)
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return

                technicians = profile.api.list_stock_technicians()
                technician = next(
                    (
                        item
                        for item in technicians
                        if int(item.get("installer_id", 0)) == technician_id
                    ),
                    None,
                )
                if technician is None:
                    raise ValueError(
                        "O tecnico selecionado nao foi localizado nesta base"
                    )
                technician_name = str(technician["technician_name"]).strip()
                preview = build_bulk_preview(
                    body.get("contracts", ""),
                    technician_name,
                    profile.key,
                    service=str(body.get("service", DEFAULT_SERVICE)),
                )
                client_mode = str(
                    body.get("client_mode", "registered")
                ).strip().lower()
                if client_mode not in {"registered", "fixed_123"}:
                    raise ValueError("Modo de cliente invalido para criacao de OS")

                LOGGER.info(
                    "[%s] Criando %s OS em massa para %s (%s)",
                    profile.label,
                    len(preview.orders),
                    preview.orders[0].technician,
                    client_mode,
                )
                result = profile.api.create_native_orders(
                    preview,
                    technician_id,
                    technician_name,
                    client_mode=client_mode,
                )
                result.update(
                    {
                        "profile": profile.key,
                        "company": profile.label,
                        "technician": preview.orders[0].technician,
                        "service": preview.orders[0].os_type,
                    }
                )
                _safe_append_import_audit(
                    profile,
                    {"key": "criacao-em-massa"},
                    preview,
                    time.monotonic() - started,
                    result=result,
                )
                if result.get("uncertain"):
                    error = str(
                        result.get("error")
                        or "O resultado da criacao precisa ser conferido"
                    )
                    with BULK_CREATE_REQUESTS_LOCK:
                        BULK_CREATE_REQUESTS[request_key] = {
                            "state": "uncertain",
                            "error": error,
                        }
                    LOGGER.error(
                        "[%s] Criacao nativa interrompida com resultado incerto: %s",
                        profile.label,
                        error,
                    )
                    self._json(HTTPStatus.BAD_GATEWAY, result)
                    return
                with BULK_CREATE_REQUESTS_LOCK:
                    BULK_CREATE_REQUESTS[request_key] = {
                        "state": "done",
                        "result": result,
                    }
                LOGGER.info(
                    "[%s] Criacao em massa concluida em %.1fs: %s criadas, "
                    "%s nao criadas",
                    profile.label,
                    time.monotonic() - started,
                    result["imported"],
                    result["not_imported"],
                )
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                if request_key is not None:
                    with BULK_CREATE_REQUESTS_LOCK:
                        current = BULK_CREATE_REQUESTS.get(request_key)
                        if current and current.get("state") == "running":
                            BULK_CREATE_REQUESTS.pop(request_key, None)
                LOGGER.warning("Criacao em massa invalida: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except (DataSnapError, OSError) as exc:
                confirmed = (
                    _confirm_bulk_creation(profile, preview)
                    if profile is not None and preview is not None
                    else None
                )
                if confirmed is not None:
                    confirmed.update(
                        {
                            "profile": profile.key,
                            "company": profile.label,
                            "technician": preview.orders[0].technician,
                            "service": preview.orders[0].os_type,
                        }
                    )
                    _safe_append_import_audit(
                        profile,
                        {"key": "criacao-em-massa"},
                        preview,
                        time.monotonic() - started,
                        result=confirmed,
                    )
                    if request_key is not None:
                        with BULK_CREATE_REQUESTS_LOCK:
                            BULK_CREATE_REQUESTS[request_key] = {
                                "state": "done",
                                "result": confirmed,
                            }
                    self._json(HTTPStatus.OK, confirmed)
                    return
                error = (
                    "O resultado da criacao nao foi confirmado. Consulte as OS "
                    "no Imperium antes de tentar novamente: " + str(exc)
                )
                if request_key is not None:
                    with BULK_CREATE_REQUESTS_LOCK:
                        BULK_CREATE_REQUESTS[request_key] = {
                            "state": "uncertain",
                            "error": error,
                        }
                if profile is not None and preview is not None:
                    _safe_append_import_audit(
                        profile,
                        {"key": "criacao-em-massa"},
                        preview,
                        time.monotonic() - started,
                        error=exc,
                    )
                LOGGER.exception("Falha na criacao de OS em massa")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {
                        "ok": False,
                        "uncertain": True,
                        "error": error,
                        "orders": _bulk_preview_rows(
                            preview,
                            "RESULTADO NAO CONFIRMADO",
                        ) if preview is not None else [],
                    },
                )
            except Exception as exc:
                if request_key is not None:
                    with BULK_CREATE_REQUESTS_LOCK:
                        BULK_CREATE_REQUESTS[request_key] = {
                            "state": "uncertain",
                            "error": f"Falha inesperada: {exc}",
                        }
                LOGGER.exception("Erro inesperado na criacao de OS em massa")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            finally:
                if gate_acquired:
                    OPERATION_GATE.release()
            return
        if parsed.path == "/api/stock/writeoff":
            request_key: tuple[str, str] | None = None
            material_key: tuple[str, int, tuple[int, ...]] | None = None
            gate_acquired = False
            started = time.monotonic()
            try:
                profile = _profile_from_query(parsed.query)
                if not profile.material_writeoff_enabled:
                    raise ValueError(
                        "Baixa rapida de material ainda nao validada para "
                        f"{profile.label}"
                    )
                body = self._body(max_length=64 * 1024)
                if body.get("confirmed") is not True:
                    raise ValueError(
                        "Confirme a criacao da OS e a baixa do material"
                    )
                try:
                    stock_id = int(body.get("stock_id", 0))
                except (TypeError, ValueError) as exc:
                    raise ValueError("Estoque invalido") from exc
                materials = body.get("materials", [])
                if not isinstance(materials, list):
                    raise ValueError("A lista de materiais e invalida")
                try:
                    material_ids = tuple(
                        sorted(
                            int(item.get("equipment_id", 0))
                            for item in materials
                        )
                    )
                except (AttributeError, TypeError, ValueError) as exc:
                    raise ValueError("A lista de materiais e invalida") from exc
                if not material_ids or any(value <= 0 for value in material_ids):
                    raise ValueError("Selecione pelo menos um material valido")
                material_key = (profile.key, stock_id, material_ids)
                with WRITE_OFF_REQUESTS_LOCK:
                    uncertain_error = WRITE_OFF_UNCERTAIN.get(material_key)
                if uncertain_error:
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "uncertain": True,
                            "error": uncertain_error,
                        },
                    )
                    return
                request_id = str(body.get("request_id", "")).strip()
                if not re.fullmatch(r"[A-Za-z0-9_-]{12,100}", request_id):
                    raise ValueError("Identificador da operacao invalido")
                request_key = (profile.key, request_id)
                with WRITE_OFF_REQUESTS_LOCK:
                    previous = WRITE_OFF_REQUESTS.get(request_key)
                    if previous and previous.get("state") == "done":
                        cached = dict(previous["result"])
                        cached["duplicate_request"] = True
                        self._json(HTTPStatus.OK, cached)
                        return
                    if previous and previous.get("state") == "blocked":
                        self._json(
                            HTTPStatus.CONFLICT,
                            {
                                "ok": False,
                                "uncertain": True,
                                "error": previous.get(
                                    "error",
                                    "Operacao pendente de verificacao no Imperium",
                                ),
                            },
                        )
                        return
                    if previous and previous.get("state") == "running":
                        self._json(
                            HTTPStatus.CONFLICT,
                            {
                                "ok": False,
                                "error": (
                                    "Esta baixa ja esta sendo processada. "
                                    "Aguarde a confirmacao antes de tentar novamente."
                                ),
                            },
                        )
                        return
                    WRITE_OFF_REQUESTS[request_key] = {
                        "state": "running",
                        "created_at": time.monotonic(),
                    }

                if not OPERATION_GATE.acquire(blocking=False):
                    with WRITE_OFF_REQUESTS_LOCK:
                        WRITE_OFF_REQUESTS.pop(request_key, None)
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                gate_acquired = True
                LOGGER.warning(
                    "[%s] Iniciando baixa rapida no estoque %s (%s materiais)",
                    profile.label,
                    stock_id,
                    len(materials),
                )
                result = profile.api.quick_material_writeoff(stock_id, materials)
                with WRITE_OFF_REQUESTS_LOCK:
                    WRITE_OFF_REQUESTS[request_key] = {
                        "state": "done",
                        "created_at": time.monotonic(),
                        "result": result,
                    }
                    if len(WRITE_OFF_REQUESTS) > 200:
                        completed = sorted(
                            (
                                (key, value)
                                for key, value in WRITE_OFF_REQUESTS.items()
                                if value.get("state") == "done"
                                and key != request_key
                            ),
                            key=lambda pair: pair[1].get("created_at", 0),
                        )
                        excess = len(WRITE_OFF_REQUESTS) - 200
                        for key, _ in completed[:excess]:
                            WRITE_OFF_REQUESTS.pop(key, None)
                LOGGER.warning(
                    "[%s] Baixa rapida concluida: OS %s em %.1fs",
                    profile.label,
                    result.get("num_os"),
                    time.monotonic() - started,
                )
                self._json(HTTPStatus.OK, result)
            except (TypeError, ValueError) as exc:
                if request_key is not None:
                    with WRITE_OFF_REQUESTS_LOCK:
                        if (
                            WRITE_OFF_REQUESTS.get(request_key, {}).get("state")
                            == "running"
                        ):
                            WRITE_OFF_REQUESTS.pop(request_key, None)
                LOGGER.warning("Baixa rapida invalida: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except (DataSnapError, OSError) as exc:
                message = str(exc)
                normalized_message = unicodedata.normalize(
                    "NFD", message
                ).encode("ascii", "ignore").decode("ascii").upper()
                uncertain = (
                    "A OS " in normalized_message
                    and "FOI CRIADA" in normalized_message
                )
                if request_key is not None:
                    with WRITE_OFF_REQUESTS_LOCK:
                        if uncertain:
                            WRITE_OFF_REQUESTS[request_key] = {
                                "state": "blocked",
                                "created_at": time.monotonic(),
                                "error": message,
                            }
                            if material_key is not None:
                                WRITE_OFF_UNCERTAIN[material_key] = (
                                    message
                                    + ". Verifique essa OS no Imperium antes "
                                    "de reiniciar o painel e tentar novamente."
                                )
                        elif (
                            WRITE_OFF_REQUESTS.get(request_key, {}).get("state")
                            == "running"
                        ):
                            WRITE_OFF_REQUESTS.pop(request_key, None)
                LOGGER.exception("Falha na baixa rapida de material")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {
                        "ok": False,
                        "uncertain": uncertain,
                        "error": message,
                    },
                )
            except Exception as exc:
                if request_key is not None:
                    with WRITE_OFF_REQUESTS_LOCK:
                        if (
                            WRITE_OFF_REQUESTS.get(request_key, {}).get("state")
                            == "running"
                        ):
                            WRITE_OFF_REQUESTS.pop(request_key, None)
                LOGGER.exception("Erro inesperado na baixa rapida de material")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            finally:
                if gate_acquired:
                    OPERATION_GATE.release()
            return
        if parsed.path in ("/api/stock/batch", "/api/stock/pdf/batch"):
            if not OPERATION_GATE.acquire(blocking=False):
                self._json(
                    HTTPStatus.CONFLICT,
                    {
                        "ok": False,
                        "error": (
                            "Outra operacao esta em andamento; "
                            "aguarde o terminal concluir"
                        ),
                    },
                )
                return
            started = time.monotonic()
            try:
                profile = _profile_from_query(parsed.query)
                body = self._body(max_length=256 * 1024)
                raw_ids = body.get("stock_ids", [])
                if not isinstance(raw_ids, list):
                    raise ValueError("A selecao de tecnicos e invalida")
                stock_ids = [int(value) for value in raw_ids]
                include_zero = bool(body.get("include_zero", False))
                include_serials = bool(body.get("include_serials", True))
                LOGGER.info(
                    "[%s] Consultando lote de estoque para %s tecnicos",
                    profile.label,
                    len(stock_ids),
                )
                stocks = profile.api.technician_stocks(stock_ids)
                if parsed.path == "/api/stock/batch":
                    self._json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "count": len(stocks),
                            "include_zero": include_zero,
                            "include_serials": include_serials,
                            "stocks": stocks,
                        },
                    )
                else:
                    pdf = build_stock_pdf(
                        stocks,
                        company=profile.label,
                        include_zero=include_zero,
                        include_serials=include_serials,
                    )
                    today = dt.date.today().strftime("%Y%m%d")
                    if len(stocks) == 1:
                        name = stocks[0]["technician"].get(
                            "technician_name", "tecnico"
                        )
                        filename = safe_pdf_filename(
                            f"estoque-{name}-{today}"
                        )
                    else:
                        filename = safe_pdf_filename(
                            f"estoques-{profile.key}-{len(stocks)}-"
                            f"tecnicos-{today}"
                        )
                    self._binary(
                        HTTPStatus.OK,
                        pdf,
                        content_type="application/pdf",
                        filename=filename,
                    )
                LOGGER.info(
                    "[%s] Lote de estoque concluido em %.1fs",
                    profile.label,
                    time.monotonic() - started,
                )
            except (TypeError, ValueError) as exc:
                LOGGER.warning("Lote de estoque invalido: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except (DataSnapError, OSError) as exc:
                LOGGER.exception("Falha ao consultar lote de estoque")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "error": str(exc)},
                )
            except Exception as exc:
                LOGGER.exception("Erro inesperado no lote de estoque")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            finally:
                OPERATION_GATE.release()
            return
        if parsed.path == "/api/imports/preview":
            try:
                body = self._body(max_length=12 * 1024 * 1024)
                target, profile, parsed_preview = _parse_import_request(body)
                registry = _safe_record_import_contracts(
                    parsed_preview, target, profile,
                )
                preview = parsed_preview.to_dict()
                preview["target"] = target
                preview["import_enabled"] = profile.close_enabled
                preview["agenda_registry"] = registry
                self._json(HTTPStatus.OK, {"ok": True, **preview})
            except ValueError as exc:
                LOGGER.warning("Previa de importacao invalida: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except Exception as exc:
                LOGGER.exception("Erro ao preparar previa de importacao")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            return
        if parsed.path == "/api/toa-agenda/import":
            try:
                body = self._body(max_length=24 * 1024 * 1024)
                profile_key = str(body.get("profile", "natal")).strip().lower()
                date = str(body.get("date", dt.date.today().isoformat())).strip()
                filename = str(body.get("filename", "agenda.csv")).strip()
                encoded = str(body.get("content_base64", "")).strip()
                if profile_key not in PROFILES:
                    raise ValueError("Base operacional invalida")
                try:
                    dt.date.fromisoformat(date)
                except ValueError as exc:
                    raise ValueError("Data da agenda invalida") from exc
                try:
                    content = base64.b64decode(encoded, validate=True)
                except (ValueError, TypeError) as exc:
                    raise ValueError("Conteudo da agenda invalido") from exc
                agenda = parse_agenda(content, filename, fallback_date=date)
                agenda["contracts"] = [
                    item for item in agenda["contracts"]
                    if item.get("date") == date
                ]
                agenda["stats"]["contracts_for_selected_date"] = len(agenda["contracts"])
                registry = TOA_CONTRACTS.replace_agenda(
                    agenda["contracts"],
                    profile=profile_key,
                    target=profile_key,
                    date=date,
                    source=filename,
                )
                self._json(HTTPStatus.OK, {
                    **agenda,
                    "profile": profile_key,
                    "date": date,
                    "registry": registry,
                })
            except ValueError as exc:
                self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            except Exception as exc:
                LOGGER.exception("Erro ao carregar agenda TOA")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            return
        if parsed.path == "/api/imports/commit":
            if not OPERATION_GATE.acquire(blocking=False):
                self._json(
                    HTTPStatus.CONFLICT,
                    {
                        "ok": False,
                        "error": (
                            "Outra operacao esta em andamento; "
                            "aguarde o terminal concluir"
                        ),
                    },
                )
                return
            started = time.monotonic()
            target = None
            profile = None
            preview = None
            try:
                body = self._body(max_length=12 * 1024 * 1024)
                target, profile, preview = _parse_import_request(
                    body,
                    require_approval=True,
                )
                if not profile.close_enabled:
                    raise ValueError(
                        f"Importacao ainda nao habilitada para {profile.label}"
                    )
                LOGGER.info(
                    "[%s] Importando %s OS do arquivo %s para %s",
                    profile.label,
                    len(preview.orders),
                    preview.filename,
                    target["label"],
                )
                result = profile.api.import_toa(preview)
                result["target"] = target
                result["filename"] = preview.filename
                result["excluded_count"] = len(preview.scope_exclusions)
                result["scope_exclusions"] = list(preview.scope_exclusions)
                LOGGER.info(
                    "[%s] Importacao concluida em %.1fs: %s importadas, "
                    "%s nao importadas",
                    profile.label,
                    time.monotonic() - started,
                    result["imported"],
                    result["not_imported"],
                )
                status_counts = Counter(
                    str(row.get("import_status", "SEM STATUS")) or "SEM STATUS"
                    for row in result.get("orders", ())
                    if isinstance(row, dict)
                )
                LOGGER.info(
                    "[%s] Resultado por status: %s",
                    profile.label,
                    "; ".join(
                        f"{status}: {count}"
                        for status, count in status_counts.most_common()
                    ),
                )
                _safe_append_import_audit(
                    profile,
                    target,
                    preview,
                    time.monotonic() - started,
                    result=result,
                )
                _safe_record_import_contracts(preview, target, profile)
                self._json(HTTPStatus.OK, result)
            except ValueError as exc:
                LOGGER.warning("Importacao invalida: %s", exc)
                if profile is not None and target is not None and preview is not None:
                    _safe_append_import_audit(
                        profile,
                        target,
                        preview,
                        time.monotonic() - started,
                        error=exc,
                    )
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except (DataSnapError, OSError) as exc:
                LOGGER.exception(
                    "Falha na importacao apos %.1fs",
                    time.monotonic() - started,
                )
                if profile is not None and target is not None and preview is not None:
                    _safe_append_import_audit(
                        profile,
                        target,
                        preview,
                        time.monotonic() - started,
                        error=exc,
                    )
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "error": str(exc)},
                )
            except Exception as exc:
                LOGGER.exception("Erro inesperado durante a importacao")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            finally:
                OPERATION_GATE.release()
            return
        paste_match = re.fullmatch(
            r"/api/orders/(\d+)/material-paste",
            parsed.path,
        )
        if paste_match is not None:
            try:
                profile = _profile_from_query(parsed.query)
                id_os = int(paste_match.group(1))
                body = self._body(max_length=2 * 1024 * 1024)
                paste_text = str(body.get("text", ""))
                inventory = parse_toa_clipboard(paste_text)
                paste_key = _material_paste_key(paste_text)
                order, _order_source, _history_record = _resolve_operational_order(
                    profile,
                    id_os,
                )
                if order is None:
                    raise ValueError("A OS nao foi localizada no historico operacional do Imperium")
                if not OPERATION_GATE.acquire(blocking=False):
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": "Outra operacao esta em andamento; aguarde o terminal concluir",
                        },
                    )
                    return
                try:
                    LOGGER.info(
                        "[%s] Processando colagem TOA para IdOS %s: %s equipamentos, %s miscelaneas",
                        profile.label,
                        id_os,
                        len(inventory.equipment),
                        len(inventory.materials),
                    )
                    if inventory.materials:
                        resolution = profile.api.resolve_toa_materials(
                            id_os,
                            [item.to_dict() for item in inventory.materials],
                        )
                        materials = resolution["materials"]
                    else:
                        materials = []
                    self._json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "id_os": id_os,
                            "paste_key": paste_key,
                            "material_assignment": _material_assignment(
                                profile,
                                paste_key,
                            ),
                            "equipment": [
                                item.to_dict() for item in inventory.equipment
                            ],
                            "materials": materials,
                            "return_stock_name": resolution.get(
                                "return_stock_name", ""
                            ) if inventory.materials else "",
                            "return_stock_error": resolution.get(
                                "return_stock_error", ""
                            ) if inventory.materials else "",
                            "validation": resolution.get("validation", {})
                            if inventory.materials
                            else {},
                        },
                    )
                finally:
                    OPERATION_GATE.release()
            except ValueError as exc:
                LOGGER.warning("Colagem TOA invalida: %s", exc)
                self._json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": str(exc)},
                )
            except (DataSnapError, OSError) as exc:
                LOGGER.exception("Falha ao processar colagem TOA")
                self._json(
                    HTTPStatus.BAD_GATEWAY,
                    {"ok": False, "error": str(exc)},
                )
            except Exception as exc:
                LOGGER.exception("Erro inesperado na colagem TOA")
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"ok": False, "error": "Erro interno; consulte o suporte"},
                )
            return
        match = re.fullmatch(r"/api/orders/(\d+)/close", parsed.path)
        if match is None:
            self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})
            return
        try:
            profile = _profile_from_query(parsed.query)
        except ValueError as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        admission = ADHESION_ADMISSION[profile.key]
        if not admission.acquire(blocking=False):
            self._json(HTTPStatus.CONFLICT, {"ok": False, "safe_to_retry": False,
                       "error": "Outra baixa ou admissao de fila em andamento"})
            return
        try:
            self._order_close_request(parsed, int(match.group(1)))
        finally:
            admission.release()

    def _toa_live_lookup_request(self, parsed) -> None:
        try:
            body = self._body()
            profile = _profile_from_query(parsed.query)
            expected_profile = str(
                body.get("expected_profile_key", "")
            ).strip().casefold()
            if expected_profile != profile.key:
                raise OperationBlocked(
                    ("profile_scope_mismatch", "operation_blocked")
                )
            query = body.get("query", body.get("contract", ""))
            contract, query_type, requested_os = _resolve_toa_live_reference(
                profile,
                query,
            )
            lookup_started_at = time.monotonic()
            prefer_cached = body.get("prefer_cached") is True
            cache_only = body.get("cache_only") is True
            expected_date = str(body.get("expected_date") or "").strip()
            if expected_date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", expected_date):
                raise ValueError("Data esperada do cache TOA invalida")
            adhesion_batch = body.get("adhesion_batch") is True
            if adhesion_batch and (profile.key not in {"natal", "recife", "fortaleza"} or query_type != "contract" or not expected_date
                                   or prefer_cached or cache_only):
                raise ValueError("Consulta de adesao exige contrato, data e sessao ao vivo NTL/PWM, JCR ou FTZ-DMV_01")
            if adhesion_batch:
                dt.date.fromisoformat(expected_date)
            try:
                cache_max_age_seconds = int(
                    body.get("cache_max_age_seconds", 420)
                )
            except (TypeError, ValueError) as exc:
                raise ValueError("Tempo maximo de cache invalido") from exc
            cache_max_age_seconds = max(
                60,
                min(cache_max_age_seconds, 86400 if cache_only else 900),
            )
            result = None
            if prefer_cached or cache_only:
                cached_document = _toa_cached_document(
                    contract,
                    max_age_seconds=cache_max_age_seconds,
                    expected_date=expected_date,
                )
                if cached_document is not None:
                    result = _connector_document_to_live_lookup(
                        cached_document,
                        time.monotonic() - lookup_started_at,
                    )
                elif cache_only:
                    raise ValueError("toa_cache_not_ready")

            if result is None:
                if TOA_CONNECTOR.cloud_client.configured:
                    snapshot = TOA_CONNECTOR.cloud_client.lookup_contract(contract)
                    result = _cloud_snapshot_to_live_lookup(
                        snapshot,
                        time.monotonic() - lookup_started_at,
                    )
                else:
                    result = (TOA_LIVE.lookup_contract(contract, adhesion_date=expected_date)
                              if adhesion_batch and profile.key == "natal" else TOA_LIVE.lookup_contract(contract))
            if adhesion_batch and profile.key == "recife":
                _validate_recife_batch_lookup(result, contract, expected_date)
            elif adhesion_batch and profile.key == "fortaleza":
                _validate_fortaleza_batch_lookup(result, contract, expected_date)
            result["imperium_refresh"] = _refresh_live_lookup_imperium_cache(
                profile,
                result,
            )
            _record_live_technician_evidence(profile, result)
            _record_operational_toa_capture(profile, result)
            prepared = _prepare_toa_live_lookup(
                profile,
                result,
                query="".join(re.findall(r"\d", str(query or ""))),
                query_type=query_type,
                requested_os=requested_os,
            )
            ADHESION_TECHNICIAN_EVIDENCE.record(profile.key, prepared)
            self._json(HTTPStatus.OK, prepared)
        except ValueError as exc:
            self._json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": str(exc)},
            )
        except TimeoutError as exc:
            LOGGER.warning("Consulta TOA ao vivo expirou: %s", exc)
            self._json(
                HTTPStatus.GATEWAY_TIMEOUT,
                {"ok": False, "error": str(exc)},
            )
        except Exception as exc:
            LOGGER.exception("Falha na consulta TOA ao vivo")
            self._json(
                HTTPStatus.BAD_GATEWAY,
                {"ok": False, "error": str(exc)},
            )
        return

    def _order_close_request(self, parsed, id_os: int) -> None:
        try:
            profile = _profile_from_query(parsed.query)
        except ValueError as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        if not profile.close_enabled:
            self._json(
                HTTPStatus.BAD_REQUEST,
                {
                    "ok": False,
                    "error": (
                        "Baixa ainda nao habilitada para esta base: "
                        "controlador do pacote DataSnap nao confirmado"
                    ),
                },
            )
            return

        started = time.monotonic()
        close_code = "106"
        order: Order | None = None
        report_record: dict | None = None
        report_date = dt.date.today()
        gate_acquired = False
        try:
            body = self._body()
            close_code = str(body.get("code", "106")).strip()
            if body.get("adhesion_batch") is True:
                if getattr(self, "server", None) is not None and _adhesion_mode(profile.key) != "legacy":
                    self._json(HTTPStatus.CONFLICT, {"ok": False, "safe_to_retry": False,
                               "error": "Esta base utiliza a fila backend; nao use o executor antigo"})
                    return
                close_code = imperium_code(close_code)
                body["code"] = close_code
            transport = str(body.get("transport", "official_http")).strip().lower()
            if transport not in {"datasnap", "official_http"}:
                raise ValueError("Canal de baixa invalido")
            if transport == "datasnap":
                if not OPERATION_GATE.acquire(blocking=False):
                    LOGGER.warning(
                        "[%s] Baixa DataSnap de IdOS %s aguardando outra operacao",
                        profile.label,
                        id_os,
                    )
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": (
                                "Outra operacao DataSnap esta em andamento; "
                                "aguarde o terminal concluir"
                            ),
                        },
                    )
                    return
                gate_acquired = True
            operator = self._current_user() or {}
            datasnap_identity = (operator.get("imperium_identities") or {}).get(
                profile.key
            )
            if transport == "datasnap":
                if not datasnap_identity:
                    raise ValueError(
                        "DataSnap bloqueado: sua conta nao possui uma identidade "
                        f"Imperium validada para {profile.label}. Use a integracao "
                        "IMPERIUM ou solicite o vinculo ao administrador."
                    )
                if int(datasnap_identity.get("controller_id") or 0) != int(
                    profile.controller_id or 0
                ):
                    raise ValueError(
                        "DataSnap bloqueado: o controlador vinculado nao corresponde "
                        "ao pacote validado desta base"
                    )
            close_definition = _resolve_close_definition(
                profile,
                close_code,
                transport,
            )
            LOGGER.info(
                "[%s] Baixa solicitada para IdOS %s com codigo %s via %s",
                profile.label,
                id_os,
                close_code,
                transport,
            )
            order, _order_source, _history_record = _resolve_operational_order(
                profile,
                id_os,
            )
            if order is None:
                raise ValueError("A OS nao foi localizada no historico operacional do Imperium")
            if str(body.get("num_os", "")) != order.num_os:
                raise ValueError("O numero da OS nao corresponde a linha selecionada")
            _validated_close_operation(profile, order, body, close_code)
            service = getattr(self, "server", None)
            queue = getattr(service, "adhesion_queue", None)
            if queue is not None and queue.protects(
                profile.key, (profile.cache_date or dt.date.today()).isoformat(),
                str(order.contract), order.id_os,
                include_queued=_env_enabled("DOMINIUM_ADHESION_BACKEND_ENABLED"),
            ):
                self._json(HTTPStatus.CONFLICT, {
                    "ok": False, "safe_to_retry": False,
                    "error": "Contrato protegido pela fila backend de adesao; consulte a fila",
                })
                return
            paste_key = str(body.get("toa_paste_key", "")).strip().lower()
            materials = body.get("materials")
            if isinstance(materials, list):
                for material in materials:
                    if not isinstance(material, dict):
                        continue
                    if material.get("requires_confirmation") and (
                        material.get("equivalence_confirmed") is not True
                    ):
                        raise ValueError(
                            "Confirme as substituicoes equivalentes antes da baixa"
                        )
            if paste_key and materials:
                if not re.fullmatch(r"[0-9a-f]{8,64}", paste_key):
                    raise ValueError("A chave da colagem TOA e invalida")
                previous = _material_assignment(profile, paste_key)
                if previous and previous.get("os_number") != order.num_os:
                    raise ValueError(
                        "Estas miscelaneas TOA ja foram usadas na OS "
                        f"{previous.get('os_number', '')}"
                    )
            report_date = profile.cache_date or dt.date.today()
            # The official API locates an order by OS number + its current
            # scheduled date in Imperium. The cache date is therefore the source
            # of truth even when the TOA activity originated on an earlier day.
            raw_scheduled = str(body.get("scheduled_date", "")).strip()
            if raw_scheduled:
                try:
                    toa_scheduled_date = dt.date.fromisoformat(raw_scheduled)
                except ValueError:
                    raise ValueError(
                        "scheduled_date deve ser uma data ISO valida (YYYY-MM-DD)"
                    )
                if toa_scheduled_date != report_date:
                    LOGGER.warning(
                        "[%s] OS %s: data TOA %s difere da data atual no "
                        "Imperium %s; usando a data do Imperium",
                        profile.label,
                        order.num_os,
                        toa_scheduled_date,
                        report_date,
                    )
            retry_of_request_id = str(body.get("retry_of_request_id", "")).strip()[:80]
            stock_retry_request_id = str(body.get("stock_retry_request_id", "")).strip()[:80]
            prepared_stock_retry = None
            effective_scheduled_date = report_date.isoformat()
            if not stock_retry_request_id and not (transport == "official_http" and body.get("inherited_close_from_os")):
                _reconcile_order_installer_with_toa(
                    profile, order, body, report_date, gate_already_acquired=gate_acquired,
                    allow_imported_unproductive_alias=not close_definition.productive,
                )
            official_plan = (
                _build_official_panel_plan(
                    profile,
                    order,
                    close_definition,
                    body,
                    report_date,
                )
                if transport == "official_http"
                else None
            )
            if official_plan is not None:
                _validate_official_installed_serial_ownership(
                    profile,
                    official_plan,
                )
            # ----------------------------------------------------------------
            # Controlled retry gate
            # ----------------------------------------------------------------
            if stock_retry_request_id:
                try:
                    if profile.key != "natal" or official_plan is None or retry_of_request_id:
                        raise ValueError("Retomada de estoque exige baixa oficial de Natal/Parnamirim")
                    prepared_stock_retry = _prepare_stock_close_retry(
                        profile, order, close_code, official_plan, body, report_date, stock_retry_request_id,
                    )
                except (ValueError, DataSnapError, OSError) as exc:
                    self._json(HTTPStatus.CONFLICT, {"ok": False, "error": str(exc), "safe_to_retry": False})
                    return
            if retry_of_request_id:
                # 1. Confirm the OS is still EM CAMPO in the live cache.
                with profile.cache_lock:
                    live_order = profile.order_cache.get(id_os)
                if live_order is None:
                    raise ValueError(
                        "A OS nao esta na lista atual; atualize antes de repetir"
                    )
                # 2. Validate the previous record and mark it for retry.
                try:
                    profile.close_report.authorize_retry(
                        retry_of_request_id,
                        id_os,
                        date=report_date,
                        close_code=close_definition.code,
                        transport=transport,
                    )
                except ValueError as exc:
                    self._json(
                        HTTPStatus.CONFLICT,
                        {
                            "ok": False,
                            "error": str(exc),
                            "retry_of_request_id": retry_of_request_id,
                        },
                    )
                    return
            report_payload = _report_base(
                    order,
                    close_definition,
                    transport=transport,
                    plan=official_plan or {
                        "installed_count": len(body.get("installed_equipment") or []),
                        "removed_count": len(body.get("removed_equipment") or []),
                        "material_count": len(materials or []),
                    },
                    toa_paste_key=paste_key if materials else "",
                    scheduled_date=effective_scheduled_date,
                    retry_of_request_id=stock_retry_request_id or retry_of_request_id,
                    installed_equipment=body.get("installed_equipment"),
                    removed_equipment=body.get("removed_equipment"),
                    materials=materials,
                    observation=body.get("observation") or body.get("notes") or "",
                )
            with profile.cache_lock:
                report_payload["technician"] = profile.installer_overrides.get(
                    id_os,
                    "",
                )
            if official_plan is not None:
                report_payload["technician_id"] = int(
                    official_plan.get("installer_id") or 0
                )
            report_payload["dominium_operator"] = {
                "id": operator.get("id"),
                "username": operator.get("username", ""),
                "display_name": operator.get("display_name", ""),
            }
            report_payload["external_actor"] = (
                {
                    "type": "technician",
                    "identifier": str(official_plan.get("technician_code") or ""),
                }
                if official_plan is not None
                else {
                    "type": "controller",
                    "identifier": str(datasnap_identity.get("username") or ""),
                    "controller_id": int(datasnap_identity.get("controller_id") or 0),
                }
            )
            report_record, duplicate = profile.close_report.begin(
                report_payload,
                date=report_date,
                block_active_duplicate=True,
                **({"stock_retry_request_id": stock_retry_request_id} if stock_retry_request_id else {}),
            )
            if duplicate:
                self._json(
                    HTTPStatus.ACCEPTED,
                    {
                        "ok": True,
                        "pending_confirmation": True,
                        "duplicate_request": True,
                        "safe_to_retry": False,
                        "request_id": report_record.get("request_id"),
                        "state": report_record.get("state"),
                        "id_os": order.id_os,
                        "num_os": order.num_os,
                        "code": close_code,
                        "message": (
                            "Esta OS ja possui uma solicitacao aguardando "
                            "confirmacao; nenhum novo envio foi feito"
                        ),
                    },
                )
                return
            if transport == "official_http":
                material_preparation = prepared_stock_retry or profile.api.prepare_official_materials(
                    order,
                    _official_material_preparation_items(official_plan, body),
                    expected_installer_id=official_plan["installer_id"],
                    omit_unavailable=profile.key == "natal",
                )
                resolved_materials = material_preparation.get("resolved_materials")
                if resolved_materials is not None:
                    official_plan["payload"]["ordemservico"][
                        "instaladosmiscelaneas"
                    ] = resolved_materials
                    official_plan["material_count"] = len(resolved_materials)
                LOGGER.warning(
                    "[%s] Integracao IMPERIUM: enviando uma unica solicitacao para "
                    "OS %s, codigo %s, tecnico %s",
                    profile.label,
                    order.num_os,
                    close_code,
                    official_plan["technician_code"],
                )
                official_result = _official_http_client(profile.key).close_order(
                    official_plan["payload"]
                )
                self._auth_audit(
                    "imperium.close",
                    "accepted",
                    channel="official_http",
                    target=f"contrato={order.contract};os={order.num_os}",
                    technician=str(official_plan.get("technician_code") or ""),
                    external_actor=str(official_plan.get("technician_code") or ""),
                    metadata={"code": close_code, "profile": profile.key},
                )
                now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                if material_preparation.get("transferred"):
                    preparation_detail = (
                        "Estoque complementado pelo RETORNO para "
                        f"{len(material_preparation.get('shortfalls', []))} "
                        "miscelanea(s). "
                    )
                else:
                    preparation_detail = (
                        "Saldo das miscelaneas validado no estoque do tecnico. "
                    )
                for key, label in (
                    ("discarded_shortfalls", "Sem saldo, dispensadas"),
                    ("partial_shortfalls", "Quantidade limitada ao saldo"),
                ):
                    shortages = material_preparation.get(key) or []
                    if shortages:
                        codes = ", ".join(row["code"] for row in shortages)
                        preparation_detail += f"{label}: {codes}. "
                report_record = profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "pending",
                        "category": "QUEUED",
                        "category_label": "Na fila da API",
                        "message": (
                            "Solicitacao recebida pela integracao IMPERIUM; aguardando "
                            "confirmacao no Imperium"
                        ),
                        "detail": (
                            preparation_detail
                            + "HTTP aceito nao confirma a baixa. O painel "
                            "verificara o estado final da OS."
                        ),
                        "official_http_status": official_result.status,
                        "official_http_response": _sanitize_response(
                            official_result.response
                        ),
                        "accepted_at": now,
                        "safe_to_retry": False,
                        "attribution": "pending",
                    },
                    date=report_date,
                ) or report_record
                _start_close_confirmation(profile, report_record)
                self._json(
                    HTTPStatus.ACCEPTED,
                    {
                        "ok": True,
                        "pending_confirmation": True,
                        "safe_to_retry": False,
                        "request_id": report_record.get("request_id"),
                        "state": report_record.get("state"),
                        "id_os": order.id_os,
                        "num_os": order.num_os,
                        "code": close_code,
                        "ignored_material_count": official_plan.get(
                            "ignored_material_count", 0
                        ),
                        "material_preparation": material_preparation,
                        "message": (
                            (
                                "Estoque complementado pelo RETORNO; "
                                if material_preparation.get("transferred")
                                else ""
                            )
                            + "solicitacao enviada uma vez pela integracao IMPERIUM; "
                            "aguardando confirmacao do Imperium"
                        ),
                    },
                )
                return
            if close_definition.productive:
                result = profile.api.close_productive(
                    order,
                    close_code,
                    installed_serial=str(body.get("installed_serial", "")),
                    removed_serial=str(body.get("removed_serial", "")),
                    removed_type=str(body.get("removed_type", "")),
                    installed_equipment=body.get("installed_equipment"),
                    removed_equipment=body.get("removed_equipment"),
                    materials=materials,
                )
            else:
                result = profile.api.close_order(
                    order,
                    close_definition,
                    observation=str(body.get("observation", "")),
                )
            self._auth_audit(
                "imperium.close",
                "confirmed",
                channel="datasnap",
                target=f"contrato={order.contract};os={order.num_os}",
                external_actor=str(datasnap_identity.get("username") or ""),
                metadata={
                    "code": close_code,
                    "profile": profile.key,
                    "controller_id": int(datasnap_identity.get("controller_id") or 0),
                },
            )
            with profile.cache_lock:
                profile.order_cache.pop(id_os, None)
            _resolve_failure(profile, id_os)
            if paste_key and materials:
                try:
                    _save_material_assignment(profile, paste_key, order)
                except OSError:
                    LOGGER.exception(
                        "[%s] Nao foi possivel gravar a atribuicao TOA da OS %s",
                        profile.label,
                        order.num_os,
                    )
            now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
            confirmed_record = profile.close_report.update(
                report_record["request_id"],
                {
                    "state": "confirmed",
                    "category": "SUCCESS",
                    "category_label": "Baixada",
                    "message": f"Baixa confirmada com o codigo {close_code}",
                    "detail": "Confirmacao recebida pelo protocolo DataSnap",
                    "accepted_at": now,
                    "confirmed_at": now,
                    "safe_to_retry": False,
                    "attribution": "panel_confirmed",
                },
                date=report_date,
            )
            LOGGER.info(
                "[%s] Baixa confirmada para IdOS %s em %.1fs",
                profile.label,
                id_os,
                time.monotonic() - started,
            )
            self._json(HTTPStatus.OK, result)
        except (
            InstallerMismatchUnresolvedError,
            InstallerReassignmentFailedError,
            InstallerReassignmentUnconfirmedError,
        ) as exc:
            reason = getattr(exc, "code", "installer_mismatch_unresolved")
            LOGGER.warning(
                "[%s] Baixa de IdOS %s retida para Tratativa Humana: %s (%s)",
                profile.label,
                id_os,
                exc,
                reason,
            )
            if order is not None:
                _record_failure(profile, order, exc, close_code)
            if report_record is not None:
                profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "failed",
                        "category": "HUMAN_REVIEW",
                        "category_label": "Tratativa Humana",
                        "message": str(exc),
                        "detail": _exception_detail(exc),
                        "reason": reason,
                        "safe_to_retry": False,
                    },
                    date=report_date,
                )
            self._json(
                HTTPStatus.UNPROCESSABLE_ENTITY,
                {
                    "ok": False,
                    "error": str(exc),
                    "reason": reason,
                    "human_review": True,
                },
            )
        except ValueError as exc:
            LOGGER.exception(
                "[%s] Requisicao de baixa invalida para IdOS %s",
                profile.label,
                id_os,
            )
            if report_record is not None:
                profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "failed",
                        "category": "VALIDATION",
                        "category_label": "Validacao",
                        "message": str(exc),
                        "detail": _exception_detail(exc),
                        "safe_to_retry": True,
                    },
                    date=report_date,
                )
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
        except ImperiumHTTPUncertainError as exc:
            LOGGER.exception(
                "[%s] Integracao IMPERIUM sem resposta conclusiva para IdOS %s apos %.1fs",
                profile.label,
                id_os,
                time.monotonic() - started,
            )
            now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
            if report_record is not None:
                report_record = profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "uncertain",
                        "category": "OFFICIAL_HTTP_UNCERTAIN",
                        "category_label": "Resposta incerta",
                        "message": str(exc),
                        "detail": _exception_detail(exc),
                        "accepted_at": now,
                        "safe_to_retry": False,
                        "attribution": "pending",
                    },
                    date=report_date,
                ) or report_record
                _start_close_confirmation(profile, report_record)
            self._json(
                HTTPStatus.ACCEPTED,
                {
                    "ok": True,
                    "pending_confirmation": True,
                    "uncertain": True,
                    "safe_to_retry": False,
                    "request_id": (
                        report_record.get("request_id") if report_record else ""
                    ),
                    "state": "uncertain",
                    "id_os": order.id_os if order is not None else id_os,
                    "num_os": order.num_os if order is not None else "",
                    "code": close_code,
                    "message": str(exc),
                },
            )
        except ImperiumHTTPError as exc:
            LOGGER.exception(
                "[%s] Integracao IMPERIUM rejeitou/falhou para IdOS %s apos %.1fs",
                profile.label,
                id_os,
                time.monotonic() - started,
            )
            detail = _sanitize_response(exc.response) or _exception_detail(exc)
            if order is not None:
                _record_failure(profile, order, exc, close_code)
            if report_record is not None:
                profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "failed",
                        "category": "OFFICIAL_HTTP_REJECTED",
                        "category_label": "Rejeitada pela API",
                        "message": str(exc),
                        "detail": detail,
                        "official_http_status": exc.status,
                        "official_http_response": _sanitize_response(exc.response),
                        "safe_to_retry": False,
                        "attribution": "rejected",
                    },
                    date=report_date,
                )
            response_status = (
                HTTPStatus.BAD_REQUEST
                if 400 <= int(exc.status or 0) < 500
                else HTTPStatus.BAD_GATEWAY
            )
            self._json(
                response_status,
                {
                    "ok": False,
                    "error": str(exc),
                    "category": "OFFICIAL_HTTP_REJECTED",
                    "category_label": "Rejeitada pela API",
                    "detail": detail,
                    "safe_to_retry": False,
                },
            )
        except CloseConfirmationUncertainError as exc:
            LOGGER.warning(
                "[%s] Baixa de IdOS %s enviada, mas ainda nao confirmada apos %.1fs",
                profile.label,
                id_os,
                time.monotonic() - started,
            )
            if order is not None:
                _record_failure(profile, order, exc, close_code)
            if report_record is not None:
                now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                report_record = profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "uncertain",
                        "category": "CONFIRMATION",
                        "category_label": "Resultado incerto",
                        "message": str(exc),
                        "detail": _exception_detail(exc),
                        "accepted_at": now,
                        "safe_to_retry": False,
                        "attribution": "pending",
                    },
                    date=report_date,
                ) or report_record
                _start_close_confirmation(profile, report_record)
            self._json(
                HTTPStatus.ACCEPTED,
                {
                    "ok": True,
                    "pending_confirmation": True,
                    "uncertain": True,
                    "safe_to_retry": False,
                    "request_id": (
                        report_record.get("request_id") if report_record else ""
                    ),
                    "state": "uncertain",
                    "id_os": order.id_os if order is not None else id_os,
                    "num_os": order.num_os if order is not None else "",
                    "code": close_code,
                    "message": str(exc),
                },
            )
        except MaterialTransferUncertainError as exc:
            LOGGER.exception(
                "[%s] Complemento de estoque sem confirmacao para IdOS %s "
                "apos %.1fs",
                profile.label,
                id_os,
                time.monotonic() - started,
            )
            if order is not None:
                _record_failure(profile, order, exc, close_code)
            if report_record is not None:
                profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "uncertain",
                        "category": "MATERIAL_TRANSFER_UNCERTAIN",
                        "category_label": "Estoque incerto",
                        "message": str(exc),
                        "detail": _exception_detail(exc),
                        "safe_to_retry": False,
                        "attribution": "stock_preparation",
                    },
                    date=report_date,
                )
            self._json(
                HTTPStatus.BAD_GATEWAY,
                {
                    "ok": False,
                    "error": str(exc),
                    "category": "MATERIAL_TRANSFER_UNCERTAIN",
                    "category_label": "Estoque incerto",
                    "safe_to_retry": False,
                    "close_sent": False,
                },
            )
        except (DataSnapError, OSError) as exc:
            LOGGER.exception(
                "[%s] Falha na baixa de IdOS %s apos %.1fs",
                profile.label,
                id_os,
                time.monotonic() - started,
            )
            failure = (
                _record_failure(profile, order, exc, close_code)
                if order is not None
                else None
            )
            payload = {"ok": False, "error": str(exc)}
            if failure is not None:
                payload.update(
                    {
                        "category": failure["category"],
                        "category_label": failure["category_label"],
                        "detail": failure["detail"],
                    }
                )
                if report_record is not None:
                    profile.close_report.update(
                        report_record["request_id"],
                        {
                            "state": "failed",
                            "category": failure["category"],
                            "category_label": failure["category_label"],
                            "message": str(exc),
                            "detail": failure["detail"],
                            "safe_to_retry": True,
                        },
                        date=report_date,
                    )
            self._json(HTTPStatus.BAD_GATEWAY, payload)
        except Exception as exc:
            LOGGER.exception(
                "[%s] Erro inesperado na baixa de IdOS %s apos %.1fs",
                profile.label,
                id_os,
                time.monotonic() - started,
            )
            if report_record is not None:
                profile.close_report.update(
                    report_record["request_id"],
                    {
                        "state": "failed",
                        "category": "INTERNAL",
                        "category_label": "Erro interno",
                        "message": f"Erro interno: {exc}",
                        "detail": _exception_detail(exc),
                        "safe_to_retry": False,
                    },
                    date=report_date,
                )
            self._json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"ok": False, "error": "Erro interno; consulte o suporte"},
            )
        finally:
            _sync_operational_close_reports()
            if gate_acquired:
                OPERATION_GATE.release()

    def do_OPTIONS(self) -> None:
        self._request_id = secrets.token_hex(8)
        self._json(
            HTTPStatus.METHOD_NOT_ALLOWED,
            {"ok": False, "error": "CORS nao habilitado", "request_id": self._request_id},
        )


class _AdhesionServiceResult:
    """Private response sink for the same validated services as PanelHandler.

    Only the worker constructs this object, after revalidating the stored
    operator ID. It is not an HTTP session or a general request dispatcher.
    """
    def __init__(self, body, operator):
        self.body = body
        self.operator = operator
        self.result = None
        self._request_id = secrets.token_hex(8)

    def _body(self, max_length=64 * 1024):
        if len(json.dumps(self.body, ensure_ascii=False).encode("utf-8")) > max_length:
            raise ValueError("Corpo excede o limite do servico")
        return self.body

    def _json(self, status, payload):
        self.result = (int(status), payload)

    def _current_user(self):
        return self.operator

    def _auth_audit(self, *args, **kwargs):
        PanelHandler._auth_audit(self, *args, **kwargs)


def _adhesion_worker_lookup(profile, day, contract, operator):
    sink = _AdhesionServiceResult({
        "query": contract, "expected_profile_key": profile, "expected_date": day,
        "adhesion_batch": True,
    }, operator)
    PanelHandler._toa_live_lookup_request(sink, urlparse("/api/toa-live/lookup?profile=" + profile))
    return sink.result


def _adhesion_worker_orders(profile_key, day, operator):
    # Same current field-list semantics and OPERATION_GATE as GET /api/orders.
    profile = PROFILES[profile_key]
    date = dt.date.fromisoformat(day)
    if date != dt.date.today():
        return 400, {"ok": False, "error": "Data operacional encerrada"}
    if not OPERATION_GATE.acquire(timeout=35.0):
        return 409, {"ok": False, "error": "Outra operacao em andamento"}
    try:
        orders = profile.api.list_orders(date, status="field", service_type="all")
        with profile.cache_lock:
            profile.order_cache.clear()
            profile.order_cache.update({order.id_os: order for order in orders})
            profile.cache_date = date
            profile.cache_generation = getattr(profile, "cache_generation", 0) + 1
        _reconcile_failures(profile, orders)
        rows = _enrich_orders(profile, date, orders)
    except (DataSnapError, OSError):
        return 502, {"ok": False, "error": "Consulta atualizada do Imperium indisponivel"}
    finally:
        OPERATION_GATE.release()
    _record_operational_orders(profile, rows)
    return 200, {"ok": True, "date": day, "orders": rows}


def _adhesion_worker_close(profile, id_os, body, operator):
    sink = _AdhesionServiceResult(body, operator)
    PanelHandler._order_close_request(sink, urlparse("/api/orders/"
                                      + str(id_os) + "/close?profile=" + profile), int(id_os))
    return sink.result


def _build_adhesion_engine():
    queue = AdhesionQueue(ROOT / "data" / "adhesion_batch_queue.sqlite3")
    adapter = AdhesionRuntimeAdapter(
        profile=lambda key: PROFILES[key], user=lambda actor_id: AUTH_STORE.get_user(actor_id),
        codes=_merged_close_code_metadata, lookup=_adhesion_worker_lookup,
        orders=_adhesion_worker_orders, close=_adhesion_worker_close,
        enabled=lambda: _env_enabled("DOMINIUM_ADHESION_BACKEND_ENABLED"),
        mode=_adhesion_mode,
        planner=ROOT / "integrations" / "adhesion_batch" / "planner.cjs",
    )
    return AdhesionEngine(queue, adapter)


def main() -> None:
    parser = argparse.ArgumentParser(description="DOMINIUM - painel unificado de OS")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()

    _validate_web_security_config(args.host)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        ingest_token = os.environ.get("DOMINIUM_INGEST_TOKEN", "").strip()
        if not _strong_runtime_secret(ingest_token):
            raise SystemExit(
                "Defina DOMINIUM_INGEST_TOKEN com pelo menos 32 caracteres aleatorios "
                "antes de expor o receptor na rede."
            )
    url = f"http://127.0.0.1:{args.port}"
    try:
        server = ExclusiveThreadingHTTPServer(
            (args.host, args.port),
            PanelHandler,
        )
    except OSError as exc:
        if getattr(exc, "winerror", None) == 10048:
            webbrowser.open(url)
            return
        raise
    profile_summary = ", ".join(
        f"{profile.label}:{profile.port}" for profile in PROFILES.values()
    )
    LOGGER.info(
        "DOMINIUM iniciado em %s (PID %s, project_id=%s, root=%s, "
        "branch=%s, build=%s, DataSnap %s)",
        url,
        os.getpid(),
        PROJECT_IDENTITY.project_id,
        PROJECT_IDENTITY.root,
        PROJECT_IDENTITY.branch or "unknown",
        PROJECT_IDENTITY.build or "unknown",
        profile_summary,
    )
    if args.open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    web_mode = os.getenv("DOMINIUM_WEB_MODE", "0") == "1"
    web_attach_toa = web_mode and _env_enabled("DOMINIUM_WEB_ATTACH_TOA")
    if web_mode:
        AUTO_IMPRODUCTIVE_CLOSER.start()
        auto_improductive_enabled = bool(
            AUTO_IMPRODUCTIVE_CLOSER.public_state().get("enabled")
        )
        LOGGER.info(
            "Auto-baixa improdutiva: worker web iniciado (intervalo %ss, enabled=%s)",
            AUTO_IMPRODUCTIVE_CLOSER.interval_seconds,
            auto_improductive_enabled,
        )
        if auto_improductive_enabled:
            TOA_BUCKET_AUTOMATION.start()
            TOA_BUCKET_AUTOMATION.trigger("startup")
            LOGGER.info(
                "Coleta automatica de buckets TOA iniciada a cada 5 minutos "
                "para alimentar as filas improdutiva e produtiva"
            )
        if web_attach_toa:
            LOGGER.info(
                "Modo web ativo; anexando somente ao Chrome TOA existente, sem iniciar automacao local"
            )
            TOA_LIVE.start()
        else:
            LOGGER.info("Modo web ativo; automacoes e navegadores TOA locais nao serao iniciados")
    else:
        if os.getenv("DOMINIUM_LOCAL_TOA_AUTOMATION", "0") == "1":
            TOA_AUTOMATION.start()
        else:
            LOGGER.info("TOA automatico local desativado; servidor remoto e a fonte oficial")
        TOA_LIVE.start()
        if TOA_LOCAL_COLLECTOR is not None:
            TOA_LOCAL_COLLECTOR.start()
        if TOA_BRIDGE_SERVER is not None:
            TOA_BRIDGE_SERVER.start()
    if web_mode:
        def web_startup_tasks() -> None:
            try:
                _sync_operational_close_reports()
                _resume_close_confirmations()
            except Exception:
                LOGGER.exception("Falha nas tarefas de inicializacao do modo web")

        threading.Thread(
            target=web_startup_tasks,
            name="dominium-web-startup",
            daemon=True,
        ).start()
    else:
        def local_startup_tasks() -> None:
            try:
                _bootstrap_operational_store()
                _resume_close_confirmations()
            except Exception:
                LOGGER.exception("Falha nas tarefas de inicializacao do modo local")

        threading.Thread(
            target=local_startup_tasks,
            name="dominium-local-startup",
            daemon=True,
        ).start()
    if _env_enabled("DOMINIUM_ADHESION_BACKEND_ENABLED"):
        server.adhesion_engine = _build_adhesion_engine()
        server.adhesion_queue = server.adhesion_engine.queue
        server.adhesion_engine.start()
        LOGGER.info("Motor backend de adesao iniciado; somente listas explicitas")
    elif (ROOT / "data" / "adhesion_batch_queue.sqlite3").is_file():
        # The feature switch stops new execution, not protection of previously
        # uncertain writes. An existing journal remains authoritative.
        server.adhesion_queue = AdhesionQueue(ROOT / "data" / "adhesion_batch_queue.sqlite3")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if getattr(server, "adhesion_engine", None) is not None:
            server.adhesion_engine.stop()
        if web_mode:
            AUTO_IMPRODUCTIVE_CLOSER.stop()
            TOA_BUCKET_AUTOMATION.stop()
        if web_attach_toa:
            TOA_LIVE.stop()
        elif not web_mode:
            if TOA_BRIDGE_SERVER is not None:
                TOA_BRIDGE_SERVER.stop()
            if TOA_LOCAL_COLLECTOR is not None:
                TOA_LOCAL_COLLECTOR.stop()
            TOA_LIVE.stop()
            TOA_AUTOMATION.stop()
        server.server_close()


if __name__ == "__main__":
    main()
