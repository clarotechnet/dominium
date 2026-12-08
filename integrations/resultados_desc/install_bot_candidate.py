"""Wire !resultado into a STAGING copy of BotDMV's index.js and handlers."""
import argparse
from pathlib import Path
import shutil

START = "      if (isEParcialCommand(msgTexto)) {"
EARLY = "        const isComandoManual = /^[!/]/.test(msgTextoRaw.trim());"
IMPORT = "const { handleEParcial, isEParcialCommand } = require('./src/handlers/eparcialHandler');"


def install(source, stage):
    if stage.exists() or source.resolve() == stage.resolve():
        raise ValueError("Informe um diretório novo de homologação")
    index = (source / "index.js").read_text(encoding="utf-8")
    guard = index.split(START, 1)[-1].split("void handleEParcial", 1)[0]
    if index.count(EARLY) != 1 or index.count(START) != 1 or index.count(
            IMPORT) != 1 or "const allowed = isGrupo && (" not in guard or len(guard) > 600:
        raise ValueError("Ponto de integração do Bot mudou")
    guard = guard.replace("const allowed = isGrupo && (", "const allowed = chatId.endsWith('@g.us') && (")
    stage.mkdir(parents=True)
    handlers = stage / "src" / "handlers"
    handlers.mkdir(parents=True)
    for name in ("parcialHandler.js", "parcialImageRenderer.js", "eparcialHandler.js"):
        shutil.copy2(source / "src" / "handlers" / name, handlers / name)
    for script in (Path(__file__).parent / "bot").glob("*.js"):
        shutil.copy2(script, handlers / script.name)
    index = index.replace(
        IMPORT, IMPORT +
        "\nconst {handleResultado,isResultadoCommand}=require('./src/handlers/resultadoCommand');")
    block = (
        "      if (isResultadoCommand(msgTexto)) {" + guard +
        "void handleResultado({command:msgTexto,allowed,chatId,sock,notify:text=>sock.sendMessage(chatId,{text},{quoted:m})}).then(result => {\n"
        "          if (result) console.log('[RESULTADO DESC]',result.dir,JSON.stringify(result.errors));\n"
        "        }).catch(error=>console.error('[RESULTADO DESC]',error.message));\n"
        "        return;\n      }\n")
    (stage / "index.js").write_text(index.replace(EARLY, block + EARLY), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("stage", type=Path)
    args = p.parse_args()
    install(args.source, args.stage)
