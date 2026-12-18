@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

rem Сборка из Dic-SRC: готовое приложение сразу в соседнюю папку Dic-exe.

if not exist .venv (
    echo Сначала запустите start.bat - он создаст окружение и поставит зависимости.
    pause
    exit /b 1
)
call ".venv\Scripts\activate.bat"
python -m pip install pyinstaller >nul 2>nul

rem PyInstaller пересоздаёт папку приложения с нуля - спасаем модели и настройки
set "KEEP=%TEMP%\dic-keep"
if exist "..\Dic-exe" (
    if not exist "%KEEP%\models" mkdir "%KEEP%\models"
    if not exist "%KEEP%\USERDATA" mkdir "%KEEP%\USERDATA"
    if exist "..\Dic-exe\models" xcopy /E /I /Y /Q "..\Dic-exe\models\*" "%KEEP%\models\" >nul 2>nul
    if exist "..\Dic-exe\USERDATA" xcopy /E /I /Y /Q "..\Dic-exe\USERDATA\*" "%KEEP%\USERDATA\" >nul 2>nul
)

python -m PyInstaller dic.spec --noconfirm --clean --distpath ".." || goto :err

rem возвращаем модели и настройки на место
if exist "%KEEP%\models" (
    if not exist "..\Dic-exe\models" mkdir "..\Dic-exe\models"
    xcopy /E /I /Y /Q "%KEEP%\models\*" "..\Dic-exe\models\" >nul
)
if exist "%KEEP%\USERDATA" (
    if not exist "..\Dic-exe\USERDATA" mkdir "..\Dic-exe\USERDATA"
    xcopy /E /I /Y /Q "%KEEP%\USERDATA\*" "..\Dic-exe\USERDATA\" >nul
)
if not exist "..\Dic-exe\models" mkdir "..\Dic-exe\models"
copy /y "models\README.txt" "..\Dic-exe\models\README.txt" >nul
if exist "%KEEP%" rmdir /S /Q "%KEEP%" >nul 2>nul

powershell -NoProfile -Command "Compress-Archive -Path '..\Dic-exe' -DestinationPath '..\Dic-win-x64.zip' -Force"
echo Готово: папка ..\Dic-exe и архив ..\Dic-win-x64.zip.
pause
exit /b 0

:err
echo Сборка не удалась - прочитайте сообщения выше.
pause
exit /b 1
