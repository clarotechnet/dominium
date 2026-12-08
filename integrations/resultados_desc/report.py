"""Geração transacional de uma prévia DESC a partir de cinco exportações TOA."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image, ImageDraw, ImageFont
from .metrics import ROUTES, analyze

REGIONS = {"MRO": "Mossoró", "PE": "Recife", "CE": "Fortaleza", "NTL": "Natal e Parnamirim"}
VIEWS = {
    "resumo": "Resumo operacional",
    "kpis": "Indicadores operacionais",
    "produtividade": "Produtividade"
}
WIDTH = 1160
WINE, INK, MUTED, LIGHT, LINE = "#811d37", "#251f27", "#655b61", "#f5f1f2", "#e3d9dd"


def font(size, bold=False):
    names = ("DejaVuSans-Bold.ttf", "arialbd.ttf") if bold else ("DejaVuSans.ttf", "arial.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise RuntimeError("Fonte DejaVu Sans ou Arial necessária para gerar o relatório")


def percent(n):
    return f"{n:.1f}%".replace(".", ",")


def split_lines(value, max_width, face):
    lines = [""]
    for word in str(value).split():
        proposal = (lines[-1] + " " + word).strip()
        if face.getlength(proposal) <= max_width:
            lines[-1] = proposal
        elif face.getlength(word) <= max_width:
            lines.append(word)
        else:
            for char in word:
                if face.getlength(lines[-1] + char) > max_width:
                    lines.append("")
                lines[-1] += char
    return lines or [""]


class Panel:

    def __init__(self, region, day, view):
        self.region, self.day, self.view = region, day, view
        self.rows = []
        self.y = 194

    def line(self, x, y, value, size=22, bold=False, color=INK):
        self.rows.append(("text", (x, y), str(value), font(size, bold), color))

    def box(self, x, y, end_x, end_y, color):
        self.rows.append(("box", (x, y, end_x, end_y), color))

    def heading(self, text):
        self.y += 16
        self.line(48, self.y, text, 25, True, WINE)
        self.y += 48

    def table(self, headings, widths, rows):
        x = 48
        self.box(40, self.y, WIDTH - 40, self.y + 42, LIGHT)
        for label, width in zip(headings, widths):
            self.line(x + 8, self.y + 9, label, 17, True, MUTED)
            x += width
        self.y += 42
        face = font(21)
        for row in rows:
            x = 48
            height = 44
            for val, width in zip(row, widths):
                lines = split_lines(val, width - 22, face)
                for i, line in enumerate(lines):
                    self.line(x + 8, self.y + 9 + 27 * i, line, 21)
                height = max(height, 17 + 27 * len(lines))
                x += width
            self.y += height
            self.box(48, self.y - 1, WIDTH - 48, self.y, LINE)
        self.y += 12

    def cards(self, cards):
        for i, (label, value) in enumerate(cards):
            x = 48 + (i % 3) * 359
            y = self.y + (i // 3) * 114
            self.box(x, y, x + 343, y + 100, LIGHT)
            self.line(x + 17, y + 12, value, 36, True, WINE)
            self.line(x + 17, y + 64, label, 18, False, MUTED)
        self.y += ((len(cards) + 2) // 3) * 114

    def save(self, path):
        height = max(self.y + 80, 470)
        im = Image.new("RGB", (WIDTH, height), "white")
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, WIDTH, 157), fill=WINE)
        d.text((48, 24), "TechNET   /   DOMINIUM", font=font(23, True), fill="white")
        d.text((48, 74), VIEWS[self.view], font=font(46, True), fill="white")
        d.text((WIDTH - 48, 30), self.day.strftime("%d/%m/%Y"), anchor="ra", font=font(22), fill="white")
        d.text((WIDTH - 48, 94), REGIONS[self.region], anchor="ra", font=font(26, True), fill="white")
        for kind, *args in self.rows:
            if kind == "box":
                d.rectangle(args[0], fill=args[1])
            else:
                xy, label, face, color = args
                d.text(xy, label, font=face, fill=color)
        d.text((48, height - 49),
               "DESCONEXÃO   /   " + self.region + "   ·   HOMOLOGAÇÃO",
               font=font(16, True),
               fill=MUTED)
        im.save(path, format="PNG")


def render(data, region, view, path):
    s = data["cities"][region]
    p = Panel(region, date.fromisoformat(data["date"]), view)
    if not s["total"]:
        p.heading("Sem atividades DESC neste período")
        p.line(48, p.y, "As cinco rotas foram recebidas e validadas.", 22)
        p.y += 44
    elif view == "resumo":
        p.heading("Atividades por tipo")
        p.table(["Serviço", "Produtivas / total", "Produtividade"], [550, 260, 246],
                [(v["service"], f'{v["productive"]} / {v["total"]}', percent(v["productivity"]))
                 for v in s["services"][:10]])
        p.heading("Tempo médio por atendimento")
        p.table(["Serviço", "Tempo médio"], [760, 296],
                [(v["service"], v["average_duration"]) for v in s["times_by_service"]])
        p.heading("Códigos de baixa")
        p.table(["Código", "Quantidade"], [890, 166], [(v["code"], v["count"]) for v in s["close_codes"]]
                or [("Sem código registrado", "—")])
    elif view == "kpis":
        p.cards([("Total de atividades", s["total"]), ("Produtivas", s["productive"]),
                 ("Improdutivas", s["unproductive"]), ("Canceladas", s["cancelled"]),
                 ("Pendentes", s["pending"]), ("Técnicos ativos", s["active_technicians"]),
                 ("Produtivas por técnico", f'{s["productive_per_tech"]:.1f}'.replace(".", ",")),
                 ("Improdutivas por técnico", f'{s["unproductive_per_tech"]:.1f}'.replace(".", ",")),
                 ("Tempo médio", s["average_duration"])])
    else:
        p.cards([("Produtividade geral", percent(s["productivity"])),
                 ("Total de atividades", s["total"]), ("Técnicos ativos", s["active_technicians"])])
        p.heading("Distribuição e produtividade por serviço")
        p.table(["Serviço", "Prod. / total", "% da agenda", "Produtividade"], [498, 174, 180, 204], [
            (v["service"], f'{v["productive"]} / {v["total"]}', percent(
                100 * v["total"] / s["total"]), percent(v["productivity"]))
            for v in sorted(s["services"], key=lambda v: (-v["productivity"], -v["total"], v["service"]))
        ])
        p.heading("Produtividade técnica")
        p.table(["Login técnico" if data["source_format"]=="csv" else "Técnico", "Produtivas", "Total", "Produtividade"], [495, 180, 180, 201],
                [(v["name"], v["productive"], v["total"], percent(100 * v["productive"] / v["total"]))
                 for v in s["technicians"]])
    p.save(path)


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
        for region in REGIONS:
            assets[region] = {}
            for view in VIEWS:
                name = f"{day}-{region}-{view}.png"
                render(data, region, view, root / name)
                assets[region][view] = {
                    "name": name,
                    "sha256": sha256((root / name).read_bytes()).hexdigest()
                }
        manifest = {
            "version": 1,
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
