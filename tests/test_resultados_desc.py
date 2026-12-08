from datetime import date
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
            with ZipFile(path) as z:
                self.assertEqual(len(z.namelist()), 13)
                for views in a['images'].values():
                    for image in views.values():
                        raw = z.read(image['name'])
                        self.assertEqual(hashlib.sha256(raw).hexdigest(), image['sha256'])
                        with Image.open(BytesIO(raw)) as png:
                            self.assertEqual((png.width, png.format), (1160, 'PNG'))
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
