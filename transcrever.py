"""
Transcreve um arquivo de audio usando faster-whisper e salva o .txt
na pasta anotacoes/ com o mesmo nome base.

Uso:
    python transcrever.py caminho/do/audio.webm
"""
from __future__ import annotations

import os
import site
import sys
from pathlib import Path

# --- Carrega DLLs do CUDA (cuBLAS / cuDNN) que vem nos pacotes pip da NVIDIA.
# Precisa acontecer ANTES de importar faster_whisper/ctranslate2.
def _adicionar_dlls_nvidia() -> None:
    if sys.platform != "win32":
        return

    # Todas as raizes possiveis de site-packages
    raizes: set[Path] = set()
    for sp in site.getsitepackages():
        raizes.add(Path(sp))
    try:
        raizes.add(Path(site.getusersitepackages()))
    except Exception:
        pass
    # Fallback: usa sys.prefix diretamente (funciona sempre no venv do Windows)
    raizes.add(Path(sys.prefix) / "Lib" / "site-packages")

    # Subpastas conhecidas dos pacotes nvidia-*-cu12
    sub_paths = [
        "nvidia/cublas/bin",
        "nvidia/cudnn/bin",
        "nvidia/cuda_runtime/bin",
        "nvidia/cuda_nvrtc/bin",
        "nvidia/cufft/bin",
    ]

    # Tambem faz uma busca fuzzy caso algum pacote use outra estrutura
    alvos_dll = {"cublas64_12.dll", "cudnn_ops64_9.dll", "cudnn64_9.dll"}

    encontrou: set[Path] = set()

    for raiz in raizes:
        if not raiz.is_dir():
            continue
        # 1) Caminhos conhecidos
        for sub in sub_paths:
            pasta = raiz / sub
            if pasta.is_dir():
                encontrou.add(pasta)
        # 2) Busca fuzzy dentro de nvidia/ (pequena, barata)
        nvidia_dir = raiz / "nvidia"
        if nvidia_dir.is_dir():
            for dll in nvidia_dir.rglob("*.dll"):
                if dll.name in alvos_dll:
                    encontrou.add(dll.parent)

    for pasta in sorted(encontrou):
        try:
            os.add_dll_directory(str(pasta))
            os.environ["PATH"] = str(pasta) + os.pathsep + os.environ.get("PATH", "")
            print(f"[whisper] CUDA lib dir: {pasta}", flush=True)
        except (OSError, FileNotFoundError) as e:
            print(f"[whisper] falhou adicionar {pasta}: {e}", flush=True)

    if not encontrou:
        print(
            "[whisper] AVISO: nenhuma pasta nvidia/* encontrada em site-packages.\n"
            "          Rode: pip install nvidia-cublas-cu12 nvidia-cudnn-cu12",
            flush=True,
        )


_adicionar_dlls_nvidia()

from faster_whisper import WhisperModel  # noqa: E402

RAIZ = Path(__file__).resolve().parent
PASTA_ANOTACOES = RAIZ / "anotacoes"
PASTA_ANOTACOES.mkdir(exist_ok=True)

MODELO = os.environ.get("WHISPER_MODEL", "medium")
DEVICE = os.environ.get("WHISPER_DEVICE", "cuda")      # "cuda" ou "cpu"
COMPUTE = os.environ.get("WHISPER_COMPUTE", "float16") # "float16" (GPU), "int8" (CPU)


def _carregar_modelo(device: str, compute: str) -> WhisperModel:
    return WhisperModel(MODELO, device=device, compute_type=compute)


def _tentar_transcrever(modelo: WhisperModel, caminho_audio: Path):
    """Tenta rodar a transcricao. Pode levantar exceao do ctranslate2."""
    # language=None => Whisper auto-detecta (PT, EN, ES, etc.)
    idioma_forcado = os.environ.get("WHISPER_LANG")  # ex: "pt", "en"
    return modelo.transcribe(
        str(caminho_audio),
        language=idioma_forcado,  # None = auto
        vad_filter=True,
        vad_parameters={
            "threshold": 0.3,
            "min_silence_duration_ms": 800,
            "min_speech_duration_ms": 150,
        },
        beam_size=5,
    )


def transcrever(caminho_audio: Path) -> Path:
    if not caminho_audio.exists():
        raise FileNotFoundError(caminho_audio)

    # Tenta GPU; se falhar no load ou na inferencia, cai pra CPU
    tentativas = [(DEVICE, COMPUTE), ("cpu", "int8")]
    ultima_excecao: Exception | None = None

    for device, compute in tentativas:
        try:
            print(f"[whisper] carregando modelo {MODELO} ({device}/{compute})...", flush=True)
            modelo = _carregar_modelo(device, compute)

            print(f"[whisper] transcrevendo {caminho_audio.name}...", flush=True)
            segmentos_iter, info = _tentar_transcrever(modelo, caminho_audio)

            # Materializa o iterador aqui pra capturar erro de cuBLAS,
            # que so aparece durante a iteracao.
            segmentos = list(segmentos_iter)
            break  # sucesso
        except Exception as e:  # noqa: BLE001
            ultima_excecao = e
            print(f"[whisper] falhou em {device}/{compute}: {e}", flush=True)
            if device == "cpu":
                raise
            print("[whisper] tentando novamente na CPU...", flush=True)
    else:
        raise ultima_excecao or RuntimeError("Falha em todos os backends.")

    linhas: list[str] = []
    for seg in segmentos:
        carimbo = _formatar_tempo(seg.start)
        linhas.append(f"[{carimbo}] {seg.text.strip()}")

    if not linhas:
        linhas.append("(Nenhuma fala detectada pelo Whisper. Verifique se o audio tem voz audivel.)")

    saida = PASTA_ANOTACOES / (caminho_audio.stem + ".txt")
    cabecalho = (
        f"# Transcricao: {caminho_audio.name}\n"
        f"# Duracao: {info.duration:.1f}s  |  Idioma detectado: {info.language} (p={info.language_probability:.2f})\n"
        f"# Segmentos: {len(linhas)}\n\n"
    )
    saida.write_text(cabecalho + "\n".join(linhas) + "\n", encoding="utf-8")
    print(f"[whisper] salvo em {saida} ({len(linhas)} segmentos)", flush=True)
    return saida


def _formatar_tempo(segundos: float) -> str:
    m, s = divmod(int(segundos), 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("uso: python transcrever.py <caminho_audio>", file=sys.stderr)
        sys.exit(1)
    transcrever(Path(sys.argv[1]))
