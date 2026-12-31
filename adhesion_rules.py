"""Operational rules for service orders in adhesion activities."""
import re
import unicodedata


def words(value):
    text = unicodedata.normalize("NFKD", str(value or "").upper())
    return " ".join(re.findall(r"[A-Z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


SUBSTITUTIONS = {
    "126": "102", "127": "102", "134": "206", "217": "203", "209": "205",
    "316": "305", "471": "537", "476": "537", "473": "570",
    **{str(i): "505" for i in range(500, 510)},
    "582": "516", "584": "505", "590": "516",
}


def imperium_code(code):
    code = str(code or "").strip()
    return SUBSTITUTIONS.get(code, code)


def service_role(service):
    name = words(service)
    if re.search(r"\b(DESCONEXAO|RETIRAR|CANCELAMENTO)\b", name):
        return ""
    if re.search(r"\bMUD(?:ANCA)? (?:DE )?END(?:ERECO)?\b", name):
        return "address"
    if re.search(r"\bMUD(?:ANCA)? (?:DE )?PACOTE\b", name):
        return "digital_swap" if re.search(r"\b(DIGITAL|TV|DECODER|STREAMING)\b", name) else "swap"
    if "ASSINATURA" in name and "ADESAO" in name:
        return "signature"
    if "MESH" in name and re.search(r"ADESAO|INSTAL", name):
        return "mesh"
    if "ENVIO" in name and "CHIP" in name:
        return "chip"
    if "BASE ENTREGA STREAMING" in name:
        return "tv"
    if re.search(r"MODERNIZACAO WI ?FI", name):
        return "internet"
    if re.fullmatch(r"(?:\d+ )?INST PTO PORTAB", name):
        return "phone"
    if re.search(r"ADESAO|INSTAL|PORTABILIDADE", name):
        if re.search(r"VOIP|PORTABILIDADE|TELEFONE", name):
            return "phone"
        if re.search(r"VIRTUA|INTERNET", name):
            return "internet"
        if re.search(r"DIGITAL|STREAMING|DECODER|\bTV\b", name):
            return "tv"
    return ""


def optional_accessory(description):
    return bool(re.search(r"\b(FONTE|CABO (?:DE )?HDMI|CONTROLE REMOTO|PILHAS?)\b", words(description)))


def is_technical_visit(service):
    return bool(re.match(r"^(?:\d+ )?VISITA TECNICA(?: |$)", words(service)))


def check_productive_order(service, code, installed, removed, materials, *, shared_emta=False):
    role = service_role(service)
    incoming = {item.get("type") for item in installed}
    outgoing = {item.get("type") for item in removed}
    if is_technical_visit(service) and code in {"516", "517", "518", "519", "520", "521"}:
        if not installed or not removed or not (incoming & outgoing & {"emta", "decoder", "smart", "mesh"}):
            raise ValueError("Troca de terminal em visita tecnica exige entrada e saida confirmadas")
    if role == "signature" and (code != "409" or installed or removed or materials):
        raise ValueError("Adesao assinatura produtiva exige 409 sem itens")
    if (role == "chip" or code == "706") and (len(installed) != 1 or incoming != {"chip"} or
            not re.fullmatch(r"\d{18,25}", str(installed[0].get("serial") or "")) or removed or materials):
        raise ValueError("Envio de chip exige o ICCID longo")
    if role == "mesh" and (len(installed) != 1 or incoming != {"mesh"} or removed):
        raise ValueError("Instalacao Mesh exige o serial do Wi-Fi Mesh")
    if role == "internet" and incoming != {"emta"}:
        raise ValueError("Ponto Virtua ou modernizacao exige EMTA instalado")
    if role == "phone" and (incoming - {"emta"} or (not incoming and not shared_emta)):
        raise ValueError("VOIP exige EMTA instalado ou reaproveitamento confirmado")
    if role == "tv" and ("decoder" not in incoming or incoming - {"decoder", "smart"}):
        raise ValueError("Ponto digital ou streaming exige DECODER instalado")
    if role in {"swap", "digital_swap"}:
        swapped = incoming & outgoing & ({"decoder"} if role == "digital_swap" else {"emta", "decoder"})
        if not swapped:
            raise ValueError("Mudanca de pacote exige seriais de entrada e saida do equipamento")
    if {item["serial"] for item in installed} & {item["serial"] for item in removed}:
        raise ValueError("Mesmo serial informado na entrada e na saida")
