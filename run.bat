@echo off
echo === Kyberna Rozvrh Bot ===
echo.
echo Kontroluji Python...
py --version >nul 2>&1
if errorlevel 1 (
    echo Python neni nainstalovan! Stahni ho z https://python.org
    echo Pri instalaci ZASKRTNI "Add Python to PATH"!
    pause
    exit
)

echo Instaluji zavislosti...
py -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo Chyba pri instalaci zavislosti!
    pause
    exit
)

echo.
echo Jeste nainstaluj Tesseract OCR:
echo https://github.com/UB-Mannheim/tesseract/wiki
echo.
echo Spoustim bota...
py timetable_bot.py
pause
