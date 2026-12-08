from datetime import date, datetime, timezone, timedelta
import csv
import io
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
from io import BytesIO

from openpyxl import Workbook
from PIL import Image
from integrations.resultados_desc.metrics import ROUTES, REQUIRED, analyze, classification
from integrations.resultados_desc.collector import archive_run, hierarchy_state
from integrations.resultados_desc.report import generate

DAY = date(2026, 12, 8)


def workbook(*rows):
    w = Workbook()
    w.active.append([*REQUIRED, 'Tipo de Atividade', 'Tipo de Atividade', 'Tempo de Deslocamento'])
    for r in rows:
        w.active.append(r)
    buf = BytesIO()
    w.save(buf)
    return buf.getvalue()


def activity(aid, city='NATAL', code='', duration='00:12', service='Desconexao Inad', day=DAY):
    return [
        aid, day, 'TÉCNICO TESTE', city, '111111', 'Pendente', code, '', '', duration, 'Normal', service,
        '52:58:00'
    ]


def inputs():
    return {r: workbook() for r in ROUTES}


class ResultadoTests(TestCase):

    def test_five_routes_and_valid_empty(self):
        f = inputs()
        self.assertEqual(analyze(f, DAY)['cities']['PE']['total'], 0)
        del f[ROUTES[3]]
        with self.assertRaises(ValueError):
            analyze(f, DAY)

    def test_identity_date_and_type(self):
        f = inputs()
        f[ROUTES[0]] = workbook(activity(1), activity(1), activity(2, city='PARNAMIRIM'),
                                activity(3, service='Refeicao'))
        result = analyze(f, DAY)
        self.assertEqual(result['duplicate_rows_removed'], 1)
        self.assertEqual(result['cities']['NTL']['total'], 2)
        self.assertEqual(result['cities']['NTL']['average_duration'], '00:12')
        f[ROUTES[1]] = workbook(activity(1, code='430'))
        with self.assertRaises(ValueError):
            analyze(f, DAY)
        f[ROUTES[1]] = workbook(activity(4, day=date(2026, 12, 7)))
        with self.assertRaises(ValueError):
            analyze(f, DAY)

    def test_status_priority(self):
        for row, result in [({
                'status': 'Cancelada',
                'code': '430'
        }, 'cancelled'), ({
                'code': '430'
        }, 'productive'), ({
                'code': '106'
        }, 'unproductive'), ({
                'code': '106',
                'reason': 'Liberado no sistema NETSMS'
        }, 'cancelled'), ({
                'os_status': 'Executada'
        }, 'productive'), ({
                'status': 'Não concluído'
        }, 'cancelled'), ({}, 'pending')]:
            self.assertEqual(classification(row), result)

    def test_region_boundaries(self):
        f = inputs()
        f[ROUTES[0]] = workbook(*(activity(i, c) for i, c in enumerate(
            ['NATAL', 'PARNAMIRIM', 'MOSSORÓ', 'RECIFE', 'FORTALEZA', 'NAVIRAÍ'], 1)))
        result = analyze(f, DAY)
        self.assertEqual([result['cities'][r]['total'] for r in ('NTL', 'MRO', 'PE', 'CE')],
                         [2, 1, 1, 1])
        self.assertEqual(result['desc_outside_selected_cities'], 1)

    def test_publish_pngs(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'resultado.zip'
            f = inputs()
            f[ROUTES[0]] = workbook(activity(1, code='430'), activity(2, code='106'))
            a = generate(f, DAY, path)
            self.assertEqual(a['visual_revision'], 'painel-v1')
            with ZipFile(path) as z:
                self.assertEqual(len(z.namelist()), 13)
                for views in a['images'].values():
                    for image in views.values():
                        raw = z.read(image['name'])
                        self.assertEqual(hashlib.sha256(raw).hexdigest(), image['sha256'])
                        with Image.open(BytesIO(raw)) as png:
                            png.load()
                            self.assertGreater(png.height, 80)
                            self.assertGreater(len(png.convert('L').getcolors(256)), 8)
                            self.assertEqual((png.width, png.format), (2640, 'PNG'))
            with self.assertRaises(FileExistsError):
                generate(f, DAY, path)

    def test_failed_capture_quarantined(self):
        with TemporaryDirectory() as root:

            def wrong(route, day, folder):
                return folder / 'old.xlsx', False

            with self.assertRaises(ValueError):
                archive_run(root, DAY, wrong)
            stage = next(Path(root).rglob('*.partial'))
            self.assertFalse(json.loads((stage / 'captura.json').read_text())['complete'])
            self.assertFalse((stage / 'resultado.zip').exists())

    def test_native_archive(self):
        with TemporaryDirectory() as root:

            def export(route, day, folder):
                file = folder / f'Atividades-{route}_{day:%d_%m_%y}.xlsx'
                file.write_bytes(workbook())
                return file, True

            final = archive_run(root, DAY, export)
            self.assertEqual(len(list(final.glob('*/*.xlsx'))), 5)
            self.assertTrue(json.loads((final / 'captura.json').read_text())['complete'])

    def test_unknown_checkbox(self):

        class Unknown:
            tag_name = 'span'

            def get_attribute(self, key):
                return None

        with self.assertRaises(ValueError):
            hierarchy_state(Unknown())

def csv_source(*rows):
    out=io.StringIO(newline="")
    writer=csv.writer(out)
    writer.writerow([k for k in REQUIRED if k!="Recurso"]+["ID do Recurso","Login do T\u00e9cnico",
                   "Tipo de Atividade","Tipo de Atividade"])
    writer.writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def csv_activity(aid=1,city="NATAL",code="430",pid="123",login="Z000001",day=DAY):
    row=activity(aid,city,code,day=day)
    return row[:2]+row[3:10]+[pid,login]+row[10:12]


class CSVResultadoTests(TestCase):
    def inputs(self):
        return {r:csv_source() for r in ROUTES}

    def test_csv_parity_and_empty(self):
        f=self.inputs()
        f[ROUTES[0]]=csv_source(csv_activity(1),csv_activity(2,"PARNAMIRIM","106"))
        a=analyze(f,DAY)
        self.assertEqual(a["source_format"],"csv")
        self.assertEqual(a["resource_label"],"login_tecnico")
        x=inputs()
        x[ROUTES[0]]=workbook(activity(1,code="430"),activity(2,city="PARNAMIRIM",code="106"))
        expected=analyze(x,DAY)
        for city in a["cities"]:
            self.assertEqual({k:v for k,v in a["cities"][city].items() if k!="technicians"},
                             {k:v for k,v in expected["cities"][city].items() if k!="technicians"})

    def test_csv_dedup_and_id_conflict(self):
        f=self.inputs()
        f[ROUTES[0]]=csv_source(csv_activity(1),csv_activity(1))
        self.assertEqual(analyze(f,DAY)["duplicate_rows_removed"],1)
        f[ROUTES[1]]=csv_source(csv_activity(2,pid="456"))
        with self.assertRaisesRegex(ValueError,"conflitante"):
            analyze(f,DAY)

    def test_invalid_identity_date_format_and_width(self):
        for raw in [csv_source(csv_activity(pid="")),csv_source(csv_activity(login="")),
                    csv_source(csv_activity(day=date(2026,12,7))),csv_source(["short"])]:
            f=self.inputs();f[ROUTES[0]]=raw
            with self.assertRaises(ValueError):
                analyze(f,DAY)
        f=self.inputs();f[ROUTES[0]]=workbook()
        with self.assertRaisesRegex(ValueError,"misture"):
            analyze(f,DAY)

    def test_csv_manifest_and_source(self):
        with TemporaryDirectory() as root:
            def export(route,day,folder):
                file=folder/f"Atividades-{route}_{day:%d_%m_%y}.csv"
                file.write_bytes(csv_source())
                return file,{"source":"gateway_bucket_csv","route":route,"date":day.isoformat(),"format":"csv"}
            final=archive_run(root,DAY,export,source="gateway_bucket_csv")
            c=json.loads((final/"captura.json").read_text(encoding="utf-8"))
            self.assertTrue(c["complete"])
            self.assertTrue(all(x["hierarchical"] is None and x["format"]=="csv" for x in c["routes"].values()))
            m=json.loads((final/"relatorio/resultado.json").read_text(encoding="utf-8"))
            self.assertEqual(m["capture_source"],"gateway_bucket_csv")
            self.assertEqual(m["captured_at"],c["started_at"])
            self.assertEqual(len(list((final/"relatorio").glob("*.png"))),12)
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError,"origem CSV"):
                archive_run(root,DAY,lambda r,d,p:(p/f"Atividades-{r}_{d:%d_%m_%y}.csv",True),source="gateway_bucket_csv")

    def test_gateway_scope_and_import_guard(self):
        from integrations.resultados_desc.gateway_collect import gateway_exporter
        from urllib.parse import parse_qs,urlsplit
        clock=lambda:datetime(2026,12,8,14,tzinfo=timezone(timedelta(hours=-3)))
        running=False
        def request(url,timeout=10):
            if url.endswith("toa-automation"):
                return {"ok":True,"running":running}
            if url.endswith("/health"):
                return {"ok":True,"read_only":True,"scope":"disconnection"}
            if url.endswith("/toa/buckets"):
                return {"ok":True,"buckets":[{"name":r} for r in ROUTES]}
            query=parse_qs(urlsplit(url).query);route=query["route"][0]
            return {"ok":True,"result":{"route":route,"format":"csv","filename":f"Atividades-{route}_08_12_26.csv","csv":csv_source().decode("utf-8-sig")}}
        exporter=gateway_exporter(DAY,request=request,now=clock)
        with TemporaryDirectory() as tmp:
            path,e=exporter(ROUTES[0],DAY,Path(tmp))
            self.assertTrue(path.exists());self.assertEqual(e["format"],"csv")
            running=True
            with self.assertRaisesRegex(RuntimeError,"Importacao"):
                exporter(ROUTES[1],DAY,Path(tmp))


class ImportWaitTests(TestCase):
    def test_wait_only_for_confirmed_busy_and_restart_capture(self):
        from integrations.resultados_desc.gateway_collect import ImportBusy,collect_waiting
        elapsed=[0];calls=[]
        def run(root,day):
            calls.append(day)
            if len(calls)<3:
                raise ImportBusy("busy")
            return "fresh"
        def pause(seconds):
            elapsed[0]+=seconds
        self.assertEqual(collect_waiting("root",DAY,run=run,clock=lambda:elapsed[0],
                         pause=pause,wait_seconds=30,poll_seconds=10),"fresh")
        self.assertEqual((len(calls),elapsed[0]),(3,20))

    def test_timeout_and_uncertain_state_not_retried(self):
        from integrations.resultados_desc.gateway_collect import ImportBusy,collect_waiting
        elapsed=[0];calls=[]
        def busy(root,day):
            calls.append(day)
            raise ImportBusy("busy")
        def pause(seconds):
            elapsed[0]+=seconds
        with self.assertRaises(ImportBusy):
            collect_waiting("root",DAY,run=busy,clock=lambda:elapsed[0],pause=pause,
                            wait_seconds=25,poll_seconds=10)
        self.assertEqual(elapsed[0],25)
        self.assertEqual(len(calls),4)
        def failed(root,day):
            raise RuntimeError("uncertain")
        with self.assertRaisesRegex(RuntimeError,"uncertain"):
            collect_waiting("root",DAY,run=failed,clock=lambda:elapsed[0],
                            pause=lambda _:self.fail("Unexpected retry"))
