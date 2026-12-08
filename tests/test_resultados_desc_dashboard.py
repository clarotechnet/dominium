from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from integrations.resultados_desc.dashboard_renderer import DashboardRenderer
from integrations.resultados_desc.metrics import stats


class DashboardTests(TestCase):
    def test_empty_layout_and_repeated_capture(self):
        metrics = stats([])
        with TemporaryDirectory() as folder, DashboardRenderer(folder) as renderer:
            root = Path(folder)
            def evaluate(js):
                return renderer.call("Runtime.evaluate", expression=js, returnByValue=True)["result"]["value"]

            renderer.save(metrics, "kpis", root / "first.png")
            geometry = evaluate("Array.from(document.querySelectorAll('.kpi'), c => c.offsetTop)")
            self.assertEqual(geometry.count(geometry[0]), 5)
            self.assertEqual(geometry.count(geometry[-1]), 3)
            renderer.save(metrics, "resumo", root / "empty.png")
            self.assertEqual(evaluate("document.querySelector('main').innerText"), "Nenhum dado para exibir")
            renderer.save(metrics, "produtividade", root / "prod.png")
            self.assertEqual(evaluate("document.querySelector('.total').textContent"), "Total de OS: 0")
            self.assertEqual(evaluate("document.querySelectorAll('.plot circle').length"), 0)
            renderer.save(metrics, "kpis", root / "second.png")
            self.assertEqual((root / "first.png").read_bytes(), (root / "second.png").read_bytes())
