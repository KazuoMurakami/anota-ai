"""
Servidor local que recebe audio da extensao do browser, salva no disco
e dispara a transcricao em seguida (em background).
"""
from __future__ import annotations

import datetime as dt
import subprocess
import sys
import threading
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

RAIZ = Path(__file__).resolve().parent.parent
PASTA_AUDIOS = RAIZ / "audios"
PASTA_ANOTACOES = RAIZ / "anotacoes"
PASTA_AUDIOS.mkdir(exist_ok=True)
PASTA_ANOTACOES.mkdir(exist_ok=True)

SCRIPT_TRANSCREVER = RAIZ / "transcrever.py"

app = FastAPI(title="Browser Transcritor")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^chrome-extension://.*$",
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _transcrever_em_background(caminho_audio: Path) -> None:
    """Dispara `python transcrever.py <audio>` e espera terminar em uma thread."""
    try:
        print(f"[transcrever] iniciando para {caminho_audio.name}", flush=True)
        subprocess.run(
            [sys.executable, str(SCRIPT_TRANSCREVER), str(caminho_audio)],
            check=True,
        )
        print(f"[transcrever] concluido para {caminho_audio.name}", flush=True)
    except subprocess.CalledProcessError as e:
        print(f"[transcrever] erro ({e.returncode}) para {caminho_audio.name}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[transcrever] falha inesperada: {e}", flush=True)


@app.get("/")
def ping() -> dict:
    return {"ok": True, "servico": "browser-transcritor"}


@app.post("/upload")
async def upload(arquivo: UploadFile = File(...), titulo: str = Form("gravacao")) -> dict:
    carimbo = dt.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    # Defesa contra path traversal: usa so o nome, descarta qualquer separador.
    titulo_seguro = Path(titulo).name.strip() or "gravacao"
    nome_final = f"{carimbo}__{titulo_seguro}.webm"
    destino = PASTA_AUDIOS / nome_final

    conteudo = await arquivo.read()
    destino.write_bytes(conteudo)

    # Dispara a transcricao em uma thread separada pra nao bloquear a resposta.
    threading.Thread(target=_transcrever_em_background, args=(destino,), daemon=True).start()

    return {
        "ok": True,
        "arquivo": nome_final,
        "bytes": len(conteudo),
        "mensagem": "Audio salvo. Transcricao iniciada em background.",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765)
