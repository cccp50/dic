@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem Диктование: запуск из исходников. Нужен Python 3.10+ в системе.

where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")

if not exist .venv (
    echo Первый запуск: создаю окружение и ставлю зависимости - это один раз и не навсегда.
    %PY% -m venv .venv || goto :err
    call ".venv\Scripts\activate.bat"
    python -m pip install --upgrade pip >nul 2>nul
    python -m pip install -r requirements.txt || goto :err
) else (
    call ".venv\Scripts\activate.bat"
)

start "" ".venv\Scripts\pythonw.exe" dic.pyw
exit /b 0

:err
echo Не получилось подготовить окружение. Проверьте, что установлен Python 3.10+ и есть доступ к сети только на ЭТОМ шаге установки.
pause
exit /b 1
