"""Geração transacional de uma prévia DESC a partir de cinco exportações TOA."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from .dashboard_renderer import DashboardRenderer
from .metrics import ROUTES, analyze

REGIONS = {"MRO": "Mossoró", "PE": "Recife", "CE": "Fortaleza", "NTL": "Natal e Parnamirim"}
VIEWS = {
    "resumo": "Resumo operacional",
    "kpis": "Indicadores operacionais",
    "produtividade": "Produtividade"
}
def generate(files, day, target, *, captured_at=None, capture_source=None):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(target)
    data = analyze(files, day)
    if capture_source not in (None,"native_hierarchical_xlsx","gateway_bucket_csv"):
        raise ValueError("Origem de captura invalida")
    if capture_source and (capture_source=="gateway_bucket_csv")!=(data["source_format"]=="csv"):
        raise ValueError("Origem e formato de captura divergentes")
    if captured_at is not None and data["source_format"]=="csv" and capture_source!="gateway_bucket_csv":
        raise ValueError("CSV operacional exige origem do gateway")
    with TemporaryDirectory(dir=target.parent) as stage:
        root = Path(stage)
        assets = {}
        with DashboardRenderer(root) as renderer:
            for region in REGIONS:
                assets[region] = {}
                for view in VIEWS:
                    name = f"{day}-{region}-{view}.png"
                    renderer.save(data["cities"][region], view, root / name)
                    assets[region][view] = {
                        "name": name,
                        "sha256": sha256((root / name).read_bytes()).hexdigest()
                    }
        manifest = {
            "version": 1,
            "visual_revision": "painel-v1",
            "mode": "homologacao",
            "captured_at": captured_at,
            "capture_source":capture_source,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "date": str(day),
            "inputs": {
                r: sha256(files[r]).hexdigest()
                for r in ROUTES
            },
            "metrics": data,
            "images": assets
        }
        (root / "resultado.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
        staged = root / "bundle.zip"
        with ZipFile(staged, "w", ZIP_DEFLATED) as out:
            for path in sorted([root / "resultado.json", *root.glob("*.png")]):
                out.write(path, path.name)
        # Atomic publication, exclusive even when another job wins the race.
        import os
        os.link(staged, target)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--routes", required=True, type=Path)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--format", choices=("xlsx","csv"), default="xlsx")
    args = parser.parse_args()
    inputs = {
        r: (args.routes / f"Atividades-{r}_{args.date:%d_%m_%y}.{args.format}").read_bytes()
        for r in ROUTES
    }
    result = generate(inputs, args.date, args.out)
    print(json.dumps({"date": result["date"], "rows": result["metrics"]["source_rows"], "images": 12}))
