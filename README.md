# Browser Transcritor

Captura o audio de qualquer aba do navegador, transcreve localmente com Whisper e resume com um LLM local via Ollama. Tudo offline — nada sai da sua maquina.

Feito pra quem assiste aula/palestra/podcast no navegador e quer anotacoes automaticas sem pausar o video.

```
[Audio da aba]  ->  [extensao MV3]  ->  [servidor FastAPI]  ->  audios/*.webm
                                                     |
                                                     v
                                           transcrever.py (Whisper)
                                                     |
                                                     v
                                           anotacoes/*.txt
                                                     |
                                        (voce roda resumir.py)
                                                     |
                                                     v
                                           anotacoes/*.resumo.md
```

## Sumario

- [Pre-requisitos](#pre-requisitos)
- [Instalacao passo a passo](#instalacao-passo-a-passo)
- [Uso no dia a dia](#uso-no-dia-a-dia)
- [Opcoes avancadas](#opcoes-avancadas)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Problemas comuns](#problemas-comuns)
- [Seguranca](#seguranca)
- [Licenca](#licenca)

## Pre-requisitos

- **Python 3.11+**
- **FFmpeg** no PATH
  - Windows: `winget install ffmpeg`
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`
- **Ollama** rodando localmente
  - Windows: `winget install Ollama.Ollama`
  - macOS/Linux: https://ollama.com/download
- Um navegador baseado em Chromium (Chrome, Opera, Edge, Brave)
- **(Opcional, recomendado)** GPU NVIDIA com CUDA. Com CPU funciona, mas fica lento em aulas longas.

## Instalacao passo a passo

### 1. Clonar o repositorio

```bash
git clone https://github.com/<seu-usuario>/browser-transcritor.git
cd browser-transcritor
```

### 2. Baixar um modelo no Ollama

O padrao e o `qwen2.5:7b` (bom equilibrio qualidade/velocidade, roda confortavel em GPU com 8GB+):

```bash
ollama pull qwen2.5:7b
```

Alternativas:
- `qwen2.5:14b` — mais caprichado, precisa ~10GB de VRAM
- `llama3.1:8b` — alternativa popular
- `qwen2.5:3b` — leve, funciona ate em CPU

### 3. Subir o servidor pela primeira vez

**Windows:**
```powershell
.\iniciar.bat
```

**macOS/Linux:**
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r servidor/requirements.txt
python servidor/servidor.py
```

Na primeira execucao o script cria o venv e baixa as dependencias (`faster-whisper`, `torch`, `fastapi`, etc.). Pode demorar alguns minutos.

Quando estiver pronto, voce vera:
```
Servidor rodando em http://localhost:8765
```

Deixe essa janela aberta enquanto for usar.

### 4. Carregar a extensao no navegador

1. Abre a pagina de extensoes:
   - Chrome: `chrome://extensions/`
   - Opera: `opera://extensions/`
   - Edge: `edge://extensions/`
   - Brave: `brave://extensions/`
2. Ativa **Modo do desenvolvedor** (canto superior direito).
3. Clica em **Carregar sem compactacao** (ou "Load unpacked").
4. Seleciona a pasta `extensao/` dentro do projeto.
5. Fixa o icone na barra de ferramentas.

Pronto, a instalacao acabou.

## Uso no dia a dia

1. Garante que o **Ollama** esta rodando (icone na bandeja ou `ollama serve`).
2. Abre o `iniciar.bat` (ou roda o servidor manualmente). Deixa a janela aberta.
3. Abre a aba com o conteudo que quer transcrever (video, aula, reuniao).
4. Clica no icone da extensao e aperta **Comecar a gravar**.
5. Escuta normalmente — o audio continua tocando pra voce.
6. Quando acabar, clica em **Parar e enviar**.
7. O `.webm` vai pra `audios/` e a transcricao comeca automaticamente.
8. Em alguns minutos aparece um `.txt` em `anotacoes/`.
9. Pra gerar o resumo:

   **Windows:**
   ```powershell
   .\resumir.bat
   ```

   **macOS/Linux:**
   ```bash
   source .venv/bin/activate
   python resumir.py
   ```

   Por padrao usa a transcricao mais recente. O resumo sai em `anotacoes/<nome>.resumo.md`.

## Opcoes avancadas

### Resumir um arquivo especifico

```bash
python resumir.py anotacoes/2026-04-16_10-00__minha_aula.txt
```

### Usar outro modelo pra resumir

```bash
python resumir.py --modelo qwen2.5:14b
```

### Resumo em ingles

```bash
python resumir.py --idioma en
```

### Variaveis de ambiente do Whisper

| Variavel | Padrao | Descricao |
|---|---|---|
| `WHISPER_MODEL` | `medium` | `tiny`, `base`, `small`, `medium`, `large-v3` |
| `WHISPER_DEVICE` | `cuda` | `cuda` ou `cpu` |
| `WHISPER_COMPUTE` | `float16` | `float16` (GPU), `int8` (CPU) |
| `WHISPER_LANG` | auto | Forca idioma: `pt`, `en`, `es`, etc. |

Exemplo rodando tudo em CPU:

```bash
export WHISPER_DEVICE=cpu
export WHISPER_COMPUTE=int8
export WHISPER_MODEL=small
```

## Estrutura do projeto

```
browser-transcritor/
├── extensao/            <- extensao do navegador (MV3)
│   ├── manifest.json
│   ├── background.js
│   ├── offscreen.html
│   ├── offscreen.js
│   ├── popup.html
│   └── popup.js
├── servidor/
│   ├── servidor.py      <- FastAPI recebe o audio e dispara transcricao
│   └── requirements.txt
├── audios/              <- .webm gravados (gitignored)
├── anotacoes/           <- .txt transcritos + .resumo.md (gitignored)
├── transcrever.py       <- Whisper local (faster-whisper)
├── resumir.py           <- Ollama + map-reduce pra textos longos
├── iniciar.bat          <- sobe o servidor no Windows
├── resumir.bat          <- gera resumo no Windows
└── README.md
```

## Problemas comuns

**"Nao carrega DLL cuBLAS/cuDNN"** — CUDA nao esta no PATH. Forca CPU:

```bash
export WHISPER_DEVICE=cpu
export WHISPER_COMPUTE=int8
```

**"Ollama nao esta rodando"** — Abre o app do Ollama ou roda `ollama serve` num terminal separado.

**"Extensao nao grava nada"** — Alguns sites com DRM (Netflix, Spotify Web, Disney+) bloqueiam captura de audio. Funciona bem em YouTube, Twitch, Meet, Teams Web, podcasts abertos, etc.

**"Som parou de tocar depois que iniciei a gravacao"** — A extensao reconecta o audio via AudioContext. Se travar, para e comeca de novo.

**"Transcricao saiu em lingua errada"** — Forca o idioma com `WHISPER_LANG=pt`.

## Seguranca

- O servidor escuta **apenas em `127.0.0.1:8765`**, nao exposto pra rede local nem internet.
- CORS esta restrito a origens `chrome-extension://*`.
- Nao ha autenticacao no endpoint `/upload` — qualquer processo local pode enviar arquivos. Se isso for um problema no seu contexto, considere adicionar um token simples.
- Tudo roda local: audio, transcricao e resumo. Nenhum dado sai da maquina.

## Licenca

MIT. Ver [LICENSE](LICENSE).
