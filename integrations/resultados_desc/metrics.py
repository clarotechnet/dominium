"""Offline DESC dashboard pilot. Read-only; never sends or imports OS.
Derived from the supplied XLSX samples and the observed public dashboard rules.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date, datetime
from io import BytesIO
import math
import csv
import io
import re
import unicodedata
from zipfile import ZipFile

from openpyxl import load_workbook

ROUTES = ('NTL-DMV_ADM', 'PWM-DMV_ADM', 'MRO-DMV', 'JCR-DMV_ADM', 'FTZ-DMV_ADM')
ZIP_BUCKETS = {'NTL-DMV_ADM': 8, 'PWM-DMV_ADM': 11, 'MRO-DMV': 6, 'JCR-DMV_ADM': 5, 'FTZ-DMV_ADM': 2}
GROUPS = {
    'NTL': ('NATAL', 'PARNAMIRIM'),
    'MRO': ('MOSSORO', ),
    'PE': ('RECIFE', ),
    'CE': ('FORTALEZA', )
}


def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value or ''))
                   if not unicodedata.combining(c)).strip().lower()


# The observed dashboard classifies by the service, not the bucket or OS code.
DESC_SERVICES = {
    norm(x)
    for x in ('Desconexao Inad', 'Retirada Equipamento', 'Retirar Ponto', 'Desconexao Opcao',
              'Instalacao Streaming Express', 'Troca de Equipamento Streaming',
              'Subs de controle Streaming', 'Subs de Controle', 'Mud Pacote Streaming Express',
              'Entrega de Controle VOZ', 'Entrega Express Shome', 'Desconexao Inad EBT',
              'Retirar Smart home')
}
REQUIRED = ('ID da Atividade', 'Data', 'Recurso', 'Cidade', 'Contrato', 'Status da Atividade',
            'C\u00f3d de Baixa 1', 'Status da O.S 1', 'Motivo de Fechamento Externo', 'Dura\u00e7\u00e3o')


def value_string(x):
    if x is None: return ''
    if isinstance(x, float) and x.is_integer(): return str(int(x))
    return str(x).strip()


def read_date(x):
    if isinstance(x, datetime): return x.date()
    if isinstance(x, date): return x
    for fmt in ('%d/%m/%y', '%d/%m/%Y', '%Y-%m-%d'):
        try:
            return datetime.strptime(str(x).strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError('Data ausente ou invalida no arquivo')


def source_format(raw):
    return "xlsx" if raw.startswith(b"PK\x03\x04") else "csv"


def read_csv_route(raw, route, day):
    """Native TOA gateway CSV. A resource ID is the identity; login is the label.
    Never infer a name or treat CSV as proof of the XLSX hierarchy setting.
    """
    if len(raw)>15*1024*1024:
        raise ValueError(f"{route}: CSV acima do limite")
    try:
        reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        header=next(reader, [])
        labels=[norm(v) for v in header]
        if len(labels)>300:
            raise ValueError(f"{route}: cabecalho fora do limite")
        keys=tuple(k for k in REQUIRED if k!="Recurso")+("ID do Recurso","Login do T\u00e9cnico")
        col={}
        for key in keys:
            hits=[i for i,v in enumerate(labels) if v==norm(key)]
            if len(hits)!=1:
                raise ValueError(f"{route}: coluna CSV ausente ou duplicada: {key}")
            col[key]=hits[0]
        types=[i for i,v in enumerate(labels) if v in ("tipo de atividade","tipo de atividade.1")]
        if len(types)!=2:
            raise ValueError(f"{route}: duas colunas Tipo de Atividade esperadas")
        records=[]
        for number,row in enumerate(reader,2):
            if number>25001:
                raise ValueError(f"{route}: limite de linhas")
            if not any(v.strip() for v in row):
                continue
            if len(row)!=len(header):
                raise ValueError(f"{route}: largura de linha CSV divergente")
            def get(k):
                return row[col[k]].strip()
            if read_date(get("Data"))!=day:
                raise ValueError(f"{route}: data divergente")
            aid=get("ID da Atividade")
            if not re.fullmatch(r"[0-9]+",aid):
                raise ValueError(f"{route}: ID de atividade invalido")
            first,second=(row[i].strip() for i in types)
            if norm(first)!="normal" or not second or norm(second)=="normal":
                raise ValueError(f"{route}: estrutura Tipo de Atividade mudou")
            pid,login=get("ID do Recurso"),get("Login do T\u00e9cnico").upper()
            if norm(second) in DESC_SERVICES:
                if not re.fullmatch(r"[0-9]+",pid) or not re.fullmatch(r"[A-Z0-9_.@-]{1,80}",login):
                    raise ValueError(f"{route}: identidade de tecnico DESC ausente ou invalida")
            records.append({
                "aid":aid,"service":second,"city":get("Cidade"),"contract":get("Contrato"),
                "resource":login,"resource_id":pid,"status":get("Status da Atividade"),
                "code":get("C\u00f3d de Baixa 1"),"os_status":get("Status da O.S 1"),
                "reason":get("Motivo de Fechamento Externo"),"duration":get("Dura\u00e7\u00e3o")
            })
        return records
    except (UnicodeError,csv.Error) as exc:
        raise ValueError(f"{route}: CSV invalido") from exc


def read_route(raw, route, day):
    if source_format(raw)=="csv":
        return read_csv_route(raw,route,day)
    return read_xlsx_route(raw,route,day)


def read_xlsx_route(raw, route, day):
    if len(raw) > 15 * 1024 * 1024: raise ValueError(f'{route}: arquivo acima do limite')
    with ZipFile(BytesIO(raw)) as archive:
        if len(archive.infolist()) > 1000 or sum(x.file_size for x in archive.infolist()) > 100_000_000:
            raise ValueError(f'{route}: XLSX excede o limite descompactado')
    wb = load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        if len(wb.worksheets) != 1: raise ValueError(f'{route}: esperado uma aba')
        sheet = wb.worksheets[0]
        sheet.reset_dimensions()
        it = sheet.iter_rows(values_only=True)
        header = next(it, ())
        labels = [norm(v) for v in header]
        if len(labels) > 300: raise ValueError(f'{route}: cabecalho fora do limite')
        col = {}
        for key in REQUIRED:
            hits = [i for i, v in enumerate(labels) if v == norm(key)]
            if len(hits) != 1:
                raise ValueError(f'{route}: coluna obrigatoria ausente ou duplicada: {key}')
            col[key] = hits[0]
        types = [i for i, v in enumerate(labels) if v in ('tipo de atividade', 'tipo de atividade.1')]
        if len(types) != 2:
            raise ValueError(f'{route}: duas colunas de tipo esperadas no XLSX hierarquico')
        records = []
        for number, row in enumerate(it, 2):
            if number > 25001: raise ValueError(f'{route}: limite de linhas')
            if not any(v is not None and v != '' for v in row): continue

            def get(key):
                return row[col[key]] if col[key] < len(row) else None

            if read_date(get('Data')) != day: raise ValueError(f'{route}: data divergente')
            aid = value_string(get('ID da Atividade'))
            if not re.fullmatch(r'[0-9]+', aid): raise ValueError(f'{route}: ID de atividade invalido')
            first, second = (value_string(row[i]) if i < len(row) else "" for i in types)
            # The supplied exports have a generic first type and service second.
            # Fail closed if the schema changes rather than silently guessing.
            if norm(first) != 'normal' or not second or norm(second) == 'normal':
                raise ValueError(f'{route}: estrutura das colunas Tipo de Atividade mudou')
            records.append({
                'aid': aid,
                'service': second,
                'city': value_string(get('Cidade')),
                'contract': value_string(get('Contrato')),
                'resource': value_string(get('Recurso')),
                'status': value_string(get('Status da Atividade')),
                'code': value_string(get('C\u00f3d de Baixa 1')),
                'os_status': value_string(get('Status da O.S 1')),
                'reason': value_string(get('Motivo de Fechamento Externo')),
                'duration': value_string(get('Dura\u00e7\u00e3o'))
            })
        return records
    finally:
        wb.close()


def classification(r):
    status, os_status, reason = (norm(r.get(k)) for k in ('status', 'os_status', 'reason'))
    if status in ('cancelado', 'cancelada'): return 'cancelled'
    code = re.match(r'^\d+', str(r.get('code', '')).strip())
    if code:
        if int(code[0]) >= 409 or os_status == 'executada' or reason == 'executado no sistema netsms':
            return 'productive'
        if reason in ('cancelado no sistema netsms', 'liberado no sistema netsms'): return 'cancelled'
        return 'unproductive'
    if os_status == 'executada' or status == 'produtiva': return 'productive'
    if status == 'improdutiva': return 'unproductive'
    if status in ('nao concluido', 'nao concluida'): return 'cancelled'
    return 'pending'


def minutes(x):
    x = str(x or '').strip()
    if not x: return 0
    # Match the observed dashboard's string duration interpretation.
    if re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}', x):
        try:
            d = datetime.fromisoformat(x.replace('Z', '+00:00'))
            if d.tzinfo:
                from datetime import timezone
                d = d.astimezone(timezone.utc)
            return d.hour * 60 + d.minute + d.second / 60
        except ValueError:
            pass
    m = re.fullmatch(r'(\d+):(\d{2})(?::\d{2})?', x)
    if m: return int(m[1]) * 60 + int(m[2])
    m = re.search(r'(\d+)\s*h(?:oras?)?\s*(?:(\d+)\s*m(?:in(?:utos?)?)?)?', x, re.I)
    if m: return int(m[1]) * 60 + int(m[2] or 0)
    m = re.fullmatch(r'(\d+)\s*m(?:in(?:utos?)?)?', x, re.I)
    if m: return int(m[1])
    if re.fullmatch(r'\d+(?:\.\d+)?', x): return math.floor(float(x) + .5)
    return 0


def hhmm(m):
    # Preserve site rounding for comparison; this is display only.
    return f'{math.floor(m/60):02d}:{math.floor(m%60+.5):02d}'


def stats(rows):
    counts = Counter(classification(r) for r in rows)
    technicians = len({r.get('resource_id') or r['resource'] for r in rows if r['resource']})
    service_rows = defaultdict(list)
    codes = Counter()
    for r in rows:
        service_rows[r['service']].append(r)
        if r['code']: codes[r['code']] += 1
    services = []
    for name, items in service_rows.items():
        p = sum(classification(x) == 'productive' for x in items)
        n = len(items)
        services.append({
            'service': name,
            'total': n,
            'productive': p,
            'productivity': round(p / n * 100, 4),
            'average_duration': hhmm(sum(minutes(x['duration']) for x in items) / n)
        })
    times_by_service = [{
        'service': item['service'],
        'average_duration': item['average_duration']
    } for item in services[:10]]
    services.sort(key=lambda x: -x['total'])
    by_technician = defaultdict(list)
    for row in rows:
        parts = row['resource'].split()
        if parts:
            label = parts[0] if len(parts) == 1 else f'{parts[0]} {parts[-1]}'
            by_technician[label].append(row)
    technical = [{
        'name': name,
        'total': len(items),
        'productive': sum(classification(x) == 'productive' for x in items)
    } for name, items in by_technician.items()]
    technical.sort(key=lambda item: -item['productive'] / item['total'])
    times = [minutes(r['duration']) for r in rows]
    positive = [t for t in times if t > 0]
    total = len(rows)
    p = counts['productive']
    u = counts['unproductive']
    return {
        'total': total,
        'productive': p,
        'unproductive': u,
        'cancelled': counts['cancelled'],
        'pending': counts['pending'],
        'active_technicians': technicians,
        'productive_per_tech': round(p / technicians, 4) if technicians else 0,
        'unproductive_per_tech': round(u / technicians, 4) if technicians else 0,
        'average_duration': hhmm(sum(positive) / len(positive)) if positive else '00:00',
        'productivity': round(p / total * 100, 4) if total else 0,
        'services': services,
        'times_by_service': times_by_service,
        'technicians': technical,
        'close_codes': [{
            'code': k,
            'count': v
        } for k, v in codes.most_common(10)]
    }


def analyze(route_data, day):
    if set(route_data) != set(ROUTES):
        raise ValueError('As cinco rotas sao obrigatorias, inclusive as vazias')
    formats={source_format(raw) for raw in route_data.values()}
    if len(formats)!=1:
        raise ValueError("Nao misture CSV e XLSX na mesma rodada")
    fmt=formats.pop()
    all_records = {}
    source_counts = {}
    dupes = 0
    for route in ROUTES:
        rows = read_route(route_data[route], route, day)
        source_counts[route] = len(rows)
        for r in rows:
            old = all_records.get(r['aid'])
            if old is not None:
                if old != r: raise ValueError('Mesmo ID de atividade com dados conflitantes')
                dupes += 1
                continue
            all_records[r['aid']] = r
    allowed = {c for v in GROUPS.values() for c in v}
    groups = {k: [] for k in GROUPS}
    outside = 0
    non_desc = Counter()
    no_contract = 0
    for r in all_records.values():
        if norm(r['service']) not in DESC_SERVICES:
            non_desc[r['service']] += 1
            continue
        city = norm(r['city']).upper()
        if city not in allowed:
            outside += 1
            continue
        if not re.fullmatch(r'[0-9]{4,20}', r['contract']): no_contract += 1
        # Preserve the site's front/city aggregation. Flag, do not silently drop,
        # a selected activity without a contract; such a row never authorizes a close.
        for key, cities in GROUPS.items():
            if city in cities:
                groups[key].append(r)
                break
    if fmt=="csv":
        # Fail closed on contradictory resource/login mapping across all regions.
        by_pid,by_login=defaultdict(set),defaultdict(set)
        for group in groups.values():
            for r in group:
                by_pid[r["resource_id"]].add(r["resource"])
                by_login[r["resource"]].add(r["resource_id"])
        if any(len(v)!=1 for v in (*by_pid.values(),*by_login.values())):
            raise ValueError("Identidade de recurso/login conflitante na captura DESC")
    return {
        'source_format':fmt,
        'resource_label':'login_tecnico' if fmt=='csv' else 'recurso',
        'date': day.isoformat(),
        'source_rows': source_counts,
        'source_total': sum(source_counts.values()),
        'duplicate_rows_removed': dupes,
        'desc_outside_selected_cities': outside,
        'selected_desc_without_valid_contract': no_contract,
        'excluded_non_desc': sum(non_desc.values()),
        'excluded_services': dict(non_desc),
        'cities': {
            k: stats(v)
            for k, v in groups.items()
        },
        'mode': 'homologacao'
    }
