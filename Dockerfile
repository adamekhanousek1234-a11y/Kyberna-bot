FROM python:3.11-slim

# Instalace Tesseract OCR a českých jazykových dat
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-ces \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY timetable_bot.py .

# Vytvořit adresář pro data
RUN mkdir -p /app/data

# Spustit bota
CMD ["python", "-u", "timetable_bot.py"]
