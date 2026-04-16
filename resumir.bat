@echo off
REM Resume a transcricao mais recente (ou a que voce passar como argumento).
REM Exemplos:
REM   resumir.bat
REM   resumir.bat anotacoes\2026-04-16_10-00__aula.txt
REM   resumir.bat --modelo qwen2.5:14b

cd /d "%~dp0"

if not exist ".venv" (
    echo Ambiente virtual nao encontrado. Rode iniciar.bat pelo menos uma vez primeiro.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat
python resumir.py %*
pause
