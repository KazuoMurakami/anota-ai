"""
Resume uma transcricao (.txt em anotacoes/) usando um modelo local via Ollama.

Uso:
    python resumir.py                              # pega a transcricao mais recente
    python resumir.py anotacoes/2026-04-16_10-00.txt
    python resumir.py --modelo qwen2.5:14b         # usa modelo diferente

Usa map-reduce pra textos longos: quebra em blocos, resume cada um,
depois junta os resumos e gera o resumo final.
"""
from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent
PASTA_ANOTACOES = RAIZ / "anotacoes"

URL_OLLAMA = "http://localhost:11434/api/generate"
MODELO_PADRAO = "qwen2.5:7b"

# Um token ~= 3-4 caracteres em portugues. Usamos caracteres como proxy pra nao
# depender de tokenizador. 12000 chars ~= 3500-4000 tokens -> cabe tranquilo
# em contexto de 16k tokens com folga pro prompt + resposta.
LIMITE_CHARS_POR_BLOCO = 12000
LIMITE_CHARS_UNICO = 18000  # se o texto inteiro couber, resume direto

PROMPTS = {
    "pt": {
        "bloco": (
            "Voce vai receber um TRECHO de uma transcricao maior. O trecho pode estar em qualquer idioma.\n"
            "Resuma este trecho EM PORTUGUES, preservando os pontos principais, numeros, nomes e decisoes.\n"
            "Nao adicione introducao nem conclusao geral. Seja conciso.\n\n"
            "TRECHO:\n{texto}\n\nRESUMO DO TRECHO (em portugues):"
        ),
        "final": (
            "Voce e um assistente que produz resumos claros EM PORTUGUES a partir de transcricoes (o conteudo original pode estar em qualquer idioma).\n\n"
            "Abaixo estao resumos parciais de uma mesma transcricao (ou a transcricao inteira, se couber).\n"
            "Gere um resumo final unificado EM PORTUGUES, estruturado assim:\n\n"
            "## TL;DR\n(2 a 3 linhas com a ideia central)\n\n"
            "## Pontos principais\n- bullet com o ponto 1\n- bullet com o ponto 2\n- ...\n\n"
            "## Detalhes importantes\n(numeros, nomes, datas, decisoes relevantes)\n\n"
            "## Perguntas / duvidas em aberto\n(se houver algo nao resolvido ou vago)\n\n"
            "CONTEUDO:\n{texto}\n\nRESUMO FINAL EM PORTUGUES:"
        ),
    },
    "en": {
        "bloco": (
            "You will receive a SECTION of a larger transcription. The section may be in any language.\n"
            "Summarize it IN ENGLISH, preserving key points, numbers, names and decisions.\n"
            "Do not add intro or general conclusion. Be concise.\n\n"
            "SECTION:\n{texto}\n\nSECTION SUMMARY (in english):"
        ),
        "final": (
            "You are an assistant that produces clear summaries IN ENGLISH from transcriptions (source content may be in any language).\n\n"
            "Below are partial summaries (or the full transcription if short).\n"
            "Produce a final unified summary IN ENGLISH with:\n\n"
            "## TL;DR\n(2-3 lines with the central idea)\n\n"
            "## Main points\n- bullet 1\n- bullet 2\n- ...\n\n"
            "## Important details\n(numbers, names, dates, key decisions)\n\n"
            "## Open questions\n(anything unresolved or vague)\n\n"
            "CONTENT:\n{texto}\n\nFINAL SUMMARY IN ENGLISH:"
        ),
    },
}


def chamar_ollama(modelo: str, prompt: str, num_ctx: int = 16384, keep_alive: str = "5m") -> str:
    resp = requests.post(
        URL_OLLAMA,
        json={
            "model": modelo,
            "prompt": prompt,
            "stream": False,
            "keep_alive": keep_alive,
            "options": {
                "num_ctx": num_ctx,
                "temperature": 0.3,
                "top_p": 0.9,
            },
        },
        timeout=600,
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("response", "").strip()


def quebrar_em_blocos(texto: str, limite: int) -> list[str]:
    """Quebra respeitando limites de linha quando possivel."""
    if len(texto) <= limite:
        return [texto]

    blocos: list[str] = []
    atual: list[str] = []
    tamanho = 0
    for linha in texto.splitlines(keepends=True):
        if tamanho + len(linha) > limite and atual:
            blocos.append("".join(atual))
            atual = [linha]
            tamanho = len(linha)
        else:
            atual.append(linha)
            tamanho += len(linha)
    if atual:
        blocos.append("".join(atual))
    return blocos


def resumir_texto(texto: str, modelo: str, idioma: str = "pt") -> str:
    prompts = PROMPTS.get(idioma, PROMPTS["pt"])

    if len(texto) <= LIMITE_CHARS_UNICO:
        print(f"[resumir] texto curto ({len(texto)} chars) -> resumo direto [{idioma}]", flush=True)
        return chamar_ollama(modelo, prompts["final"].format(texto=texto))

    blocos = quebrar_em_blocos(texto, LIMITE_CHARS_POR_BLOCO)
    print(f"[resumir] texto longo ({len(texto)} chars) -> map-reduce em {len(blocos)} blocos [{idioma}]", flush=True)

    parciais: list[str] = []
    for i, bloco in enumerate(blocos, 1):
        print(f"[resumir]   bloco {i}/{len(blocos)} ({len(bloco)} chars)...", flush=True)
        parcial = chamar_ollama(modelo, prompts["bloco"].format(texto=bloco))
        parciais.append(f"### Trecho {i}\n{parcial}")

    consolidado = "\n\n".join(parciais)
    print("[resumir] consolidando resumo final...", flush=True)

    if len(consolidado) > LIMITE_CHARS_UNICO:
        return resumir_texto(consolidado, modelo, idioma)
    return chamar_ollama(modelo, prompts["final"].format(texto=consolidado))


def mais_recente(pasta: Path) -> Path | None:
    arquivos = sorted(pasta.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    return arquivos[0] if arquivos else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Resume transcricoes via Ollama.")
    parser.add_argument("arquivo", nargs="?", help="Caminho do .txt. Se omitido, usa o mais recente.")
    parser.add_argument("--modelo", default=MODELO_PADRAO, help=f"Modelo Ollama (padrao: {MODELO_PADRAO}).")
    parser.add_argument("--idioma", default="pt", choices=["pt", "en"], help="Idioma do resumo (padrao: pt).")
    args = parser.parse_args()

    if args.arquivo:
        caminho = Path(args.arquivo)
    else:
        caminho = mais_recente(PASTA_ANOTACOES)
        if not caminho:
            print(f"Nenhum .txt encontrado em {PASTA_ANOTACOES}", file=sys.stderr)
            sys.exit(1)
        print(f"[resumir] usando transcricao mais recente: {caminho.name}", flush=True)

    if not caminho.exists():
        print(f"Arquivo nao existe: {caminho}", file=sys.stderr)
        sys.exit(1)

    try:
        _ = requests.get("http://localhost:11434/", timeout=3)
    except requests.RequestException:
        print("Ollama nao esta rodando em localhost:11434. Inicia ele primeiro.", file=sys.stderr)
        sys.exit(1)

    texto = caminho.read_text(encoding="utf-8")
    resumo = resumir_texto(texto, args.modelo, args.idioma)

    saida = caminho.with_suffix(".resumo.md")
    cabecalho = (
        f"# Resumo: {caminho.stem}\n"
        f"*Modelo: {args.modelo}*\n\n"
    )
    saida.write_text(cabecalho + resumo + "\n", encoding="utf-8")
    print(f"[resumir] salvo em {saida}", flush=True)
    print("\n" + "=" * 60)
    print(resumo)


if __name__ == "__main__":
    try:
        main()
    except requests.HTTPError as e:
        print(f"Erro HTTP do Ollama: {e} -> {e.response.text}", file=sys.stderr)
        sys.exit(2)
