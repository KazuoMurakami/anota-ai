@echo off
REM Sobe o servidor local de transcricao.
REM Na primeira execucao, cria o venv e instala as dependencias.

cd /d "%~dp0"

if not exist ".venv" (
    echo [setup] criando ambiente virtual...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    echo [setup] instalando dependencias...
    python -m pip install --upgrade pip
    pip install -r servidor\requirements.txt
) else (
    call .venv\Scripts\activate.bat
)

echo.
echo ============================================================
echo  Servidor rodando em http://localhost:8765
echo  Deixe esta janela aberta enquanto usar a extensao.
echo  Ctrl+C para parar.
echo ============================================================
echo.

python servidor\servidor.py
