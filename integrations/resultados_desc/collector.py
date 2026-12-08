"""Adaptador para a sessão Selenium que já pertence ao coletor XLSX."""
from datetime import datetime, timezone
import json
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from uuid import uuid4

from .metrics import ROUTES, read_route

VIEW = "div[data-ofsc-id='dc__top_panel__viewFilter'] button[data-ofsc-role='button-active-area']"
HIERARCHY = "Aplicar de forma hierárquica"


def hierarchy_state(control):
    if control.tag_name.lower() == "input" and control.get_attribute("type") == "checkbox":
        return control.is_selected()
    value = control.get_attribute("aria-checked")
    if value not in ("true", "false"):
        raise ValueError("O TOA não informou o estado da hierarquia")
    return value == "true"


def ensure_hierarchy(driver):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    wait = WebDriverWait(driver, 15)

    def open_view():
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, VIEW))).click()
        label = wait.until(
            EC.visibility_of_element_located(
                (By.XPATH, f"//*[normalize-space(text())='{HIERARCHY}' and not(self::script)]")))
        control = driver.execute_script(
            """
            const label = arguments[0], wrap = label.closest('label,[role=checkbox]');
            if (wrap?.control) return wrap.control;
            if (wrap?.matches('[role=checkbox]')) return wrap;
            for(let p=label.parentElement,i=0;p && i<4;p=p.parentElement,i++) {
              const candidates=p.querySelectorAll('input[type=checkbox],[role=checkbox]');
              if(candidates.length===1) return candidates[0];
              if(candidates.length>1) return null;
            }
            return null;
        """, label)
        if control is None:
            raise ValueError("Não foi possível identificar o controle hierárquico")
        return label, control

    def apply():
        wait.until(EC.element_to_be_clickable(
            (By.XPATH, "//button[normalize-space(.)='Aplicar']"))).click()
        wait.until(
            EC.invisibility_of_element_located((By.XPATH, "//button[normalize-space(.)='Aplicar']")))

    label, control = open_view()
    if not hierarchy_state(control):
        label.click()
        wait.until(lambda _: hierarchy_state(control))
    apply()
    _, control = open_view()
    if not hierarchy_state(control):
        raise ValueError("TOA não confirmou hierarquia após Aplicar")
    apply()


def archive_run(root, day, export_one, *, source="native_hierarchical_xlsx"):
    """export_one(route, day, private_directory) retorna (arquivo original, hierarquia verificada).
    O exportador confirma recurso selecionado, data e hierarquia na mesma sessão.
    """
    from .report import generate
    if source not in ("native_hierarchical_xlsx","gateway_bucket_csv"):
        raise ValueError("Origem de captura desconhecida")
    is_csv=source=="gateway_bucket_csv"
    extension="csv" if is_csv else "xlsx"
    root = Path(root) / "capturas" / day.isoformat()
    root.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%H%M%S%f") + "-" + uuid4().hex
    stage = root / (run_id + ".partial")
    lock = root / "captura.lock"
    with lock.open("x") as stream:
        stream.write(run_id)
    stage.mkdir()
    info = {"date": day.isoformat(), "started_at": datetime.now(timezone.utc).isoformat(), "source":source,"routes": {}}
    try:
        for route in ROUTES:
            directory = stage / route
            directory.mkdir()
            path, checked = export_one(route, day, directory)
            expected = directory / f"Atividades-{route}_{day:%d_%m_%y}.{extension}"
            if Path(path).resolve()!=expected.resolve():
                raise ValueError(f"{route}: caminho ou nome original divergente")
            if is_csv:
                if checked!={"source":"gateway_bucket_csv","route":route,"date":day.isoformat(),"format":"csv"}:
                    raise ValueError(f"{route}: origem CSV nao confirmada")
            elif checked is not True:
                raise ValueError(f"{route}: hierarquia XLSX nao confirmada")
            raw = expected.read_bytes()
            from .metrics import source_format
            if source_format(raw)!=extension:
                raise ValueError(f"{route}: bytes nao correspondem ao formato declarado")
            rows = read_route(raw, route, day)
            info["routes"][route] = {
                "file": str(expected.relative_to(stage)),
                "rows": len(rows),
                "hierarchical": None if is_csv else True,
                "format":extension,
                "sha256": sha256(raw).hexdigest()
            }
        files = {route: (stage / info["routes"][route]["file"]).read_bytes() for route in ROUTES}
        generate(files, day, stage / "resultado.zip", captured_at=info["started_at"], capture_source=source)
        with ZipFile(stage / "resultado.zip") as own_report:
            own_report.extractall(stage / "relatorio")
        info["complete"] = True
        (stage / "captura.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        final = root / run_id
        stage.rename(final)
        return final
    except Exception as exc:
        info.update(complete=False, error=str(exc))
        (stage / "captura.json").write_text(json.dumps(info, indent=2, ensure_ascii=False),
                                            encoding="utf-8")
        raise
    finally:
        lock.unlink()


def selenium_exporter(driver, download_directory, timeout=120):
    """Use em uma sessão pertencente ao coletor, com download já configurado em XLSX."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    import shutil
    download_directory = Path(download_directory)
    wait = WebDriverWait(driver, timeout)

    def export_one(route, day, directory):
        if route not in ROUTES:
            raise ValueError("Bucket fora da coleta DESC")
        name = f"Atividades-{route}_{day:%d_%m_%y}.xlsx"
        button = f"//button[.//span[contains(@class,'rtl-prov-name') and normalize-space(.)='{route}']]"
        selected = f"//div[contains(concat(' ',normalize-space(@class),' '),' edt-selected ')]{button}"
        wait.until(EC.element_to_be_clickable((By.XPATH, button))).click()
        wait.until(EC.presence_of_element_located((By.XPATH, selected)))
        ensure_hierarchy(driver)
        wait.until(EC.presence_of_element_located((By.XPATH, selected)))
        before = {p.name for p in download_directory.iterdir()}
        if name in before:
            raise ValueError("Diretório de download já contém o arquivo desta rota")
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[title='Ações']"))).click()
        wait.until(
            EC.element_to_be_clickable(
                (By.XPATH,
                 "//*[self::button or self::span or @role='menuitem'][normalize-space(.)='Exportar']"
                 ))).click()

        def downloaded(_):
            completed = [
                p for p in download_directory.iterdir()
                if p.name not in before and p.is_file() and not p.name.endswith((".crdownload", ".tmp"))
            ]
            if not completed:
                return False
            if len(completed) != 1 or completed[0].name != name:
                raise ValueError(f"{route}: TOA retornou arquivo diferente do XLSX original esperado")
            return completed[0]

        original = wait.until(downloaded)
        result = directory / name
        shutil.copyfile(original, result)
        return result, True

    return export_one
