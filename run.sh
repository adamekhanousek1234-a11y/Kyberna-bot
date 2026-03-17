#!/bin/bash
echo "=== Kyberna Rozvrh Bot ==="
echo ""

# Kontrola Pythonu
if ! command -v python3 &> /dev/null; then
    echo "Python3 není nainstalován!"
    exit 1
fi

# Instalace Tesseract (pokud chybí)
if ! command -v tesseract &> /dev/null; then
    echo "Instaluji Tesseract OCR..."
    if command -v apt-get &> /dev/null; then
        sudo apt-get update && sudo apt-get install -y tesseract-ocr tesseract-ocr-ces
    elif command -v brew &> /dev/null; then
        brew install tesseract
    else
        echo "Nainstaluj tesseract-ocr ručně!"
        exit 1
    fi
fi

# Instalace Python závislostí
echo "Instaluji Python závislosti..."
pip3 install -r requirements.txt

echo ""
echo "Spouštím bota..."
python3 timetable_bot.py
