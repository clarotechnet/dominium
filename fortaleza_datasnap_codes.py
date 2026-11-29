"""Captured code-only definitions exclusively for the Fortaleza explicit queue.

No credentials, client data, OS records, or live sessions are retained. Each
definition was observed in a successful manual close, followed by a direct
readback of the exact code field from the same OS. Resolve the service-specific
code ID through the existing strict live lookup before ApplyUpdates.
"""
from __future__ import annotations

import struct
from types import MappingProxyType

from fortaleza_improductive import validate_body

# Captured code, identifier, description (cp1252), and code-specific flags.
# Preserve 305 and 211 descriptions as actually returned by Imperium, not
# the truncated merged catalog. 209 intentionally has no template.
CAPTURED = MappingProxyType({
    "107": (8, "ENTRADA N\u00c3O AUTORIZADA", 4),
    "206": (22, "PR\u00c9DIO SEM BACKBONE", 4),
    "211": (322, "FALTA NAP/NAP LOTADA", 3),
    "305": (29, "RUA N\u00c3O CABEADA", 3),
})
EXTRA_CODES = frozenset(CAPTURED)
CONTROLLER_ID = 90321
PORT = 596
PREFIX = bytes.fromhex("08aaaa0aa8aaaa8aaaa8aaaaa8aaaaaaaaaaaaaaaa02")
TRAILER = bytes.fromhex("030060601000050200000000c0")


def check_api(api):
    if (getattr(api, "profile_key", None) != "fortaleza"
            or getattr(api, "controller_id", None) != CONTROLLER_ID
            or getattr(api, "port", None) != PORT):
        raise ValueError("Modelo capturado exclusivo do controlador de Fortaleza")


def definition(api, code, close_code_type):
    check_api(api)
    if code not in EXTRA_CODES:
        raise ValueError("Codigo sem modelo capturado para Fortaleza")
    code_id, label, flags = CAPTURED[code]
    desc = label.encode("cp1252")
    suffix = (PREFIX + struct.pack("<I", code_id) + b"\x03" + code.encode("ascii")
              + bytes([len(desc)]) + desc + struct.pack("<H", flags)
              + struct.pack("<I", CONTROLLER_ID) + TRAILER)
    return close_code_type(code=code, wire_code=code, description=label,
                           id_code=code_id, suffixes=(suffix,), productive=False,
                           requires_observation=False)


def request_definition(profile, body, id_os, today, close_code_type):
    code = str(body.get("code") or "")
    validate_body(body, profile.key, id_os, today)
    if body["manual_scope"].get("status") != "EM CAMPO":
        raise ValueError("OS fora de campo")
    return definition(profile.api, code, close_code_type)


def detail_identity_matches(api_type, order, detail):
    try:
        r = api_type._detail_record(detail)
        id_os = struct.unpack_from("<I", r, 0)[0]
        num_os, pos = api_type._read_short_text(r, 4)
        contract, pos = api_type._read_short_text(r, pos)
        service = struct.unpack_from("<I", r, pos)[0]
        return (id_os == int(order.id_os) and num_os == str(order.num_os)
                and contract == str(order.contract) and service == int(order.id_service))
    except Exception:
        return False


def confirmed(api_type, order, detail, close_code):
    if not detail_identity_matches(api_type, order, detail):
        return False
    try:
        return api_type._detail_close_code(detail) == close_code.wire_code
    except Exception:
        return False


def guard(api, order, detail, close_code, conflict_type):
    check_api(api)
    if not detail_identity_matches(type(api), order, detail):
        raise conflict_type("Identidade da OS divergente; operacao bloqueada")
    observed = api._detail_close_code(detail)
    if observed:
        if observed != close_code.wire_code:
            raise conflict_type("OS ja fechada com codigo diferente; operacao bloqueada")
        return close_code
    return None


def close_captured(api, order, close_code):
    check_api(api)
    if close_code != definition(api, close_code.code, type(close_code)):
        raise ValueError("Modelo capturado divergente")
    if getattr(order, "status", "") != "EM CAMPO":
        raise ValueError("OS fora de campo")
    # Reuse the existing DataSnap gate, live service-code lookup, and builder.
    # There is exactly one captured variant; never send another ApplyUpdates
    # after an uncertain response. No productive or inventory builder is used.
    return api._close_order_with_builder(
        order, close_code,
        lambda _client, detail, suffix: api._build_apply_blob(detail, suffix),
    )
