# 📅 Kyberna Rozvrh Bot

Bot, který automaticky sleduje změny v rozvrhu na **sis.ssakhk.cz** a posílá notifikace na **Discord** když se změní hodiny pro tvoji třídu.

## Co bot dělá

- 🔄 Každých 5 minut stáhne rozvrh ze školního systému
- 🔍 Porovná ho s předchozí verzí
- 📢 Pokud najde změny, pošle na Discord:
  - 🟢 **Odebrané hodiny** (volno!) 
  - 🔴 **Přidané hodiny**
  - 🟡 **Změněné hodiny** (jiný učitel, místnost...)
  - 📌 **Růžově označené změny** (suplování)
- 🖼️ Přiloží obrázek rozvrhu s vyznačenými změnami

## Jak rozjet

### Krok 1: Vytvoř Discord Webhook

1. Otevři svůj **Discord server**
2. Jdi do **Nastavení serveru** → **Integrace** → **Webhooks**
3. Klikni **Nový Webhook**
4. Pojmenuj ho (např. "Rozvrh Bot") a vyber kanál kam má psát
5. Klikni **Kopírovat URL webhooku** - tohle budeš potřebovat

![Discord Webhook](https://support.discord.com/hc/article_attachments/1500000455461)

### Krok 2: Nainstaluj požadavky

#### Windows

1. Nainstaluj [Python 3.10+](https://www.python.org/downloads/) (zaškrtni "Add to PATH")
2. Nainstaluj [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki):
   - Stáhni installer z odkazu výše
   - Při instalaci zaškrtni jazyk **Czech**
   - Přidej cestu do PATH (většinou `C:\Program Files\Tesseract-OCR`)
3. Otevři příkazový řádek ve složce bota a spusť:
   ```
   pip install -r requirements.txt
   ```

#### Linux

```bash
sudo apt-get update
sudo apt-get install tesseract-ocr tesseract-ocr-ces python3-pip
pip3 install -r requirements.txt
```

### Krok 3: Nastav konfiguraci

Zkopíruj `.env.example` na `.env` a vyplň svůj webhook:

```bash
cp .env.example .env
```

Uprav `.env`:
```
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/TVOJE_ID/TVUJ_TOKEN
TARGET_CLASS=I2
CHECK_INTERVAL=300
```

### Krok 4: Spusť bota

#### Varianta A: Přímo Pythonem

```bash
# Linux/Mac
python3 timetable_bot.py

# Windows
python timetable_bot.py

# Nebo s parametry přímo:
python timetable_bot.py --webhook "https://discord.com/api/webhooks/..." --class I2 --interval 300
```

#### Varianta B: Docker (doporučeno pro server)

```bash
# Vytvoř .env soubor (viz výše)
docker-compose up -d

# Logy
docker-compose logs -f

# Zastavení
docker-compose down
```

#### Varianta C: Windows - dvojklik

Uprav `run.bat` - doplň webhook URL do proměnné prostředí a spusť dvojklikem.

## Jak to funguje na pozadí

1. Rozvrh na sis.ssakhk.cz je generovaný jako **JPEG obrázek** (ne HTML)
2. Bot stahuje 10 obrázků (5 dnů × 2 týdny) každých 5 minut
3. Porovnává je pixel-po-pixelu s předchozí verzí
4. Detekuje **růžové buňky** (= změny od školy)
5. Používá **OCR** (Tesseract) k přečtení textu z buněk
6. Posílá formátovanou zprávu na Discord s `@everyone` pingem

## Podporované třídy

G1, T1, I1, G2, T2, **I2**, G3, T3, I3, G4, T4, I4, X3

Změň třídu přes `TARGET_CLASS` proměnnou nebo `--class` parametr.

## Hosting zdarma (aby běžel 24/7)

### Oracle Cloud Free Tier (doporučeno)
1. Zaregistruj se na [cloud.oracle.com](https://cloud.oracle.com) (Free Tier - bez platby)
2. Vytvoř VM instanci (ARM Ampere - 4 CPU, 24GB RAM zdarma navždy)
3. Nainstaluj Docker a spusť `docker-compose up -d`

### Railway.app
1. Zaregistruj se na [railway.app](https://railway.app)
2. Propoj svůj GitHub repo
3. Nastav environment variables (DISCORD_WEBHOOK_URL, TARGET_CLASS)
4. Deploy

### Vlastní PC/Raspberry Pi
Prostě spusť bota a nech ho běžet. Na Raspberry Pi je to ideální řešení.

## Řešení problémů

| Problém | Řešení |
|---------|--------|
| `pytesseract not found` | Nainstaluj Tesseract OCR a přidej do PATH |
| Bot neposílá zprávy | Zkontroluj webhook URL v `.env` |
| `Connection error` | Zkontroluj připojení k internetu |
| OCR čte špatně | To je normální - bot porovnává obrázky, OCR je jen bonus pro popis |

## Licence

Volně k použití pro studenty Kyberna. 🎓
