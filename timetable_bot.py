#!/usr/bin/env python3
"""
Kyberna Rozvrh Bot - Sleduje změny v rozvrhu a posílá notifikace na Discord.
Autor: Computer pro třídu I2 @ SSAK Hradec Králové
"""

import os
import sys
import json
import time
import hashlib
import logging
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from io import BytesIO

import requests
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ============================================================
# KONFIGURACE - uprav si podle svých potřeb
# ============================================================

# Discord Webhook URL - vlož svůj webhook
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "YOUR_WEBHOOK_URL_HERE")

# Třída, kterou chceš sledovat
TARGET_CLASS = os.environ.get("TARGET_CLASS", "I2")

# Jak často kontrolovat (v sekundách) - výchozí 5 minut
CHECK_INTERVAL = int(os.environ.get("CHECK_INTERVAL", "300"))

# Adresář pro ukládání dat
DATA_DIR = Path(os.environ.get("DATA_DIR", "./data"))

# ============================================================
# KONSTANTY
# ============================================================

BASE_URL = "https://sis.ssakhk.cz/TimeTable"

DAYS = {
    "PO": "Pondělí",
    "UT": "Úterý",
    "ST": "Středa",
    "CT": "Čtvrtek",
    "PA": "Pátek"
}

DAY_CODES = ["PO", "UT", "ST", "CT", "PA"]

# Mapování tříd na řádky v obrázku (y-souřadnice)
CLASS_ROW_MAP = {
    "G1": (100, 144),
    "T1": (144, 188),
    "I1": (188, 232),
    "G2": (232, 276),
    "T2": (276, 320),
    "I2": (320, 364),
    "G3": (364, 408),
    "T3": (408, 452),
    "I3": (452, 496),
    "G4": (496, 540),
    "T4": (540, 584),
    "I4": (584, 628),
    "X3": (628, 672),
}

# Pozice vyučovacích hodin (x-souřadnice)
PERIOD_BOUNDS = [
    (40, 129),   # Hodina 0: 7:00 - 7:45
    (130, 219),  # Hodina 1: 7:50 - 8:35
    (220, 309),  # Hodina 2: 8:45 - 9:30
    (310, 399),  # Hodina 3: 9:45 - 10:30
    (400, 489),  # Hodina 4: 10:45 - 11:30
    (490, 579),  # Hodina 5: 11:45 - 12:30
    (580, 669),  # Hodina 6: 12:45 - 13:30
    (670, 759),  # Hodina 7: 13:45 - 14:30
    (760, 849),  # Hodina 8: 14:45 - 15:30
    (850, 939),  # Hodina 9: 15:45 - 16:30
    (940, 1029), # Hodina 10: 16:45 - 17:30
    (1030, 1119) # Hodina 11: 17:45 - 18:30
]

PERIOD_TIMES = [
    "7:00-7:45", "7:50-8:35", "8:45-9:30", "9:45-10:30",
    "10:45-11:30", "11:45-12:30", "12:45-13:30", "13:45-14:30",
    "14:45-15:30", "15:45-16:30", "16:45-17:30", "17:45-18:30"
]

# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(DATA_DIR / "bot.log", encoding="utf-8") if DATA_DIR.exists() else logging.StreamHandler()
    ]
)
logger = logging.getLogger("KybernaBot")


# ============================================================
# FUNKCE
# ============================================================

def ensure_dirs():
    """Vytvoří potřebné adresáře."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "current").mkdir(exist_ok=True)
    (DATA_DIR / "previous").mkdir(exist_ok=True)


def download_timetable(day_code: str, week: int) -> Image.Image | None:
    """Stáhne obrázek rozvrhu pro daný den a týden."""
    url = f"{BASE_URL}/{day_code}{week}.jpg"
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        return Image.open(BytesIO(resp.content))
    except Exception as e:
        logger.error(f"Chyba při stahování {url}: {e}")
        return None


def get_image_hash(img: Image.Image) -> str:
    """Vrátí hash obrázku pro rychlé porovnání."""
    return hashlib.md5(np.array(img).tobytes()).hexdigest()


def extract_class_row(img: Image.Image, class_name: str) -> Image.Image | None:
    """Extrahuje řádek dané třídy z obrázku rozvrhu."""
    if class_name not in CLASS_ROW_MAP:
        logger.error(f"Neznámá třída: {class_name}")
        return None
    y1, y2 = CLASS_ROW_MAP[class_name]
    # Include header row for context
    return img.crop((0, y1, 1120, y2))


def extract_header_and_class(img: Image.Image, class_name: str) -> Image.Image | None:
    """Extrahuje hlavičku + řádek třídy z obrázku pro hezčí zobrazení."""
    if class_name not in CLASS_ROW_MAP:
        return None
    y1, y2 = CLASS_ROW_MAP[class_name]
    
    # Header: top area with date info (y=0-80) + period headers (y=80-100)
    header = img.crop((0, 0, 1120, 100))
    class_row = img.crop((0, y1, 1120, y2))
    
    # Combine
    combined = Image.new("RGB", (1120, 100 + (y2 - y1)), (255, 255, 255))
    combined.paste(header, (0, 0))
    combined.paste(class_row, (0, 100))
    
    return combined


def detect_pink_cells(img: Image.Image, class_name: str) -> list[int]:
    """Detekuje růžové (změněné) buňky v řádku třídy."""
    if class_name not in CLASS_ROW_MAP:
        return []
    
    y1, y2 = CLASS_ROW_MAP[class_name]
    arr = np.array(img)
    
    changed_periods = []
    for i, (xs, xe) in enumerate(PERIOD_BOUNDS):
        cell = arr[y1+2:y2-2, xs+2:xe-2, :]
        
        # Detekce růžového pozadí
        r_diff_g = cell[:,:,0].astype(float) - cell[:,:,1].astype(float)
        light_pink = np.sum(
            (cell[:,:,0] > 225) & 
            (cell[:,:,1] < 230) & 
            (cell[:,:,2] < 230) & 
            (r_diff_g > 3)
        )
        
        if light_pink > 100:
            changed_periods.append(i)
    
    return changed_periods


def extract_edit_timestamp(img: Image.Image) -> str:
    """Extrahuje timestamp 'Poslední Editace' z obrázku."""
    try:
        import pytesseract
        edit_area = img.crop((880, 0, 1242, 50))
        edit_big = edit_area.resize(
            (edit_area.width * 3, edit_area.height * 3), 
            Image.LANCZOS
        )
        text = pytesseract.image_to_string(edit_big, config='--psm 7').strip()
        # Extrahuj datum a čas
        import re
        match = re.search(r'(\d{1,2}\.\d{1,2}\.\d{4}\s+\d{2}:\d{2})', text)
        if match:
            return match.group(1)
    except Exception:
        pass
    return "neznámý"


def ocr_cell(img: Image.Image, class_name: str, period: int) -> str:
    """OCR na jednu buňku rozvrhu - vrátí text předmětu/učitele/místnosti."""
    try:
        import pytesseract
        y1, y2 = CLASS_ROW_MAP[class_name]
        xs, xe = PERIOD_BOUNDS[period]
        
        cell = img.crop((xs, y1, xe, y2))
        # Zvětšit pro lepší OCR
        cell_big = cell.resize((cell.width * 3, cell.height * 3), Image.LANCZOS)
        cell_gray = cell_big.convert('L')
        cell_thresh = cell_gray.point(lambda p: 0 if p < 128 else 255)
        
        text = pytesseract.image_to_string(cell_thresh, config='--psm 6').strip()
        # Vyčistit text
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        return ' / '.join(lines) if lines else "(prázdné)"
    except Exception:
        return "(nelze přečíst)"


def cell_has_content(img: Image.Image, class_name: str, period: int) -> bool:
    """Zjistí, zda buňka obsahuje text (není prázdná)."""
    y1, y2 = CLASS_ROW_MAP[class_name]
    xs, xe = PERIOD_BOUNDS[period]
    
    arr = np.array(img)
    cell = arr[y1+3:y2-3, xs+3:xe-3, :]
    
    # Spočítej tmavé pixely (text)
    dark_pixels = np.sum(np.all(cell < 100, axis=2))
    total_pixels = cell.shape[0] * cell.shape[1]
    
    return dark_pixels > total_pixels * 0.02  # Aspoň 2% tmavých pixelů = má obsah


def compare_timetables(old_img: Image.Image | None, new_img: Image.Image, 
                       class_name: str, day_code: str, week: int) -> dict | None:
    """
    Porovná starý a nový rozvrh. Vrátí slovník se změnami, nebo None pokud beze změn.
    """
    changes = {
        "day_code": day_code,
        "day_name": DAYS[day_code],
        "week": week,
        "added": [],      # Nové hodiny (předtím prázdné)
        "removed": [],    # Odebrané hodiny (teď prázdné)
        "modified": [],   # Změněné hodiny
        "pink_cells": detect_pink_cells(new_img, class_name),
        "edit_timestamp": extract_edit_timestamp(new_img),
    }
    
    if old_img is None:
        # Poprvé - žádné porovnání, jen zaznamenáme stav
        return None
    
    # Porovnej pixel po pixelu řádek třídy
    old_row = extract_class_row(old_img, class_name)
    new_row = extract_class_row(new_img, class_name)
    
    if old_row is None or new_row is None:
        return None
    
    old_hash = get_image_hash(old_row)
    new_hash = get_image_hash(new_row)
    
    if old_hash == new_hash:
        return None  # Beze změn
    
    # Detailní porovnání po hodinách
    for i, (xs, xe) in enumerate(PERIOD_BOUNDS):
        y1, y2 = CLASS_ROW_MAP[class_name]
        
        old_cell = np.array(old_img.crop((xs, y1, xe, y2)))
        new_cell = np.array(new_img.crop((xs, y1, xe, y2)))
        
        # Porovnání pixelů buňky
        if np.array_equal(old_cell, new_cell):
            continue
        
        old_has_content = cell_has_content(old_img, class_name, i)
        new_has_content = cell_has_content(new_img, class_name, i)
        
        period_info = {
            "period": i,
            "time": PERIOD_TIMES[i],
        }
        
        # Zkus OCR pro popis
        try:
            if new_has_content:
                period_info["new_content"] = ocr_cell(new_img, class_name, i)
            if old_has_content:
                period_info["old_content"] = ocr_cell(old_img, class_name, i)
        except Exception:
            pass
        
        if not old_has_content and new_has_content:
            changes["added"].append(period_info)
        elif old_has_content and not new_has_content:
            changes["removed"].append(period_info)
        elif old_has_content and new_has_content:
            changes["modified"].append(period_info)
    
    # Vrať jen pokud jsou skutečné změny
    if changes["added"] or changes["removed"] or changes["modified"]:
        return changes
    
    return None


def format_discord_message(changes: dict, class_name: str) -> dict:
    """Formátuje změny do Discord embed zprávy."""
    
    week_label = "tento týden" if changes["week"] == 1 else "příští týden"
    title = f"📅 Změna rozvrhu - {changes['day_name']} ({week_label})"
    
    color = 0xFF4444  # Červená pro změny
    
    fields = []
    
    if changes["removed"]:
        removed_text = ""
        for p in changes["removed"]:
            old_content = p.get("old_content", "?")
            removed_text += f"~~{p['time']} (hod. {p['period']})~~"
            if old_content != "?":
                removed_text += f" - {old_content}"
            removed_text += "\n"
        fields.append({
            "name": "🟢 Odebrané hodiny (VOLNO!)",
            "value": removed_text.strip(),
            "inline": False
        })
        color = 0x00CC00  # Zelená - volno!
    
    if changes["added"]:
        added_text = ""
        for p in changes["added"]:
            new_content = p.get("new_content", "?")
            added_text += f"**{p['time']} (hod. {p['period']})**"
            if new_content != "?":
                added_text += f" - {new_content}"
            added_text += "\n"
        fields.append({
            "name": "🔴 Přidané hodiny",
            "value": added_text.strip(),
            "inline": False
        })
        color = 0xFF4444  # Červená - přidáno
    
    if changes["modified"]:
        mod_text = ""
        for p in changes["modified"]:
            old_content = p.get("old_content", "?")
            new_content = p.get("new_content", "?")
            mod_text += f"**{p['time']} (hod. {p['period']})**\n"
            mod_text += f"  Bylo: {old_content}\n"
            mod_text += f"  Teď: {new_content}\n"
        fields.append({
            "name": "🟡 Změněné hodiny",
            "value": mod_text.strip(),
            "inline": False
        })
        if not changes["removed"] and not changes["added"]:
            color = 0xFFAA00  # Oranžová - změna

    if changes["pink_cells"]:
        pink_text = ", ".join([f"hod. {p} ({PERIOD_TIMES[p]})" for p in changes["pink_cells"]])
        fields.append({
            "name": "📌 Označené změny (růžové)",
            "value": pink_text,
            "inline": False
        })

    embed = {
        "title": title,
        "color": color,
        "fields": fields,
        "footer": {
            "text": f"Třída {class_name} | Poslední editace: {changes['edit_timestamp']}"
        },
        "timestamp": datetime.utcnow().isoformat()
    }
    
    return embed


def send_discord_notification(embed: dict, image: Image.Image | None = None):
    """Pošle zprávu na Discord webhook."""
    if DISCORD_WEBHOOK_URL == "YOUR_WEBHOOK_URL_HERE":
        logger.warning("Discord Webhook URL není nastavena! Přeskoč Discord notifikaci.")
        logger.info(f"Zpráva: {json.dumps(embed, ensure_ascii=False, indent=2)}")
        return False
    
    payload = {
        "content": "@everyone 📢 **Změna v rozvrhu!**",
        "embeds": [embed]
    }
    
    try:
        if image:
            # Pošli obrázek jako přílohu
            buf = BytesIO()
            image.save(buf, format="PNG")
            buf.seek(0)
            
            files = {
                "file": ("rozvrh.png", buf, "image/png")
            }
            data = {
                "payload_json": json.dumps(payload)
            }
            resp = requests.post(DISCORD_WEBHOOK_URL, data=data, files=files, timeout=15)
        else:
            resp = requests.post(
                DISCORD_WEBHOOK_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=15
            )
        
        if resp.status_code in (200, 204):
            logger.info("Discord notifikace odeslána úspěšně!")
            return True
        else:
            logger.error(f"Discord chyba: {resp.status_code} - {resp.text}")
            return False
    except Exception as e:
        logger.error(f"Chyba při odesílání na Discord: {e}")
        return False


def save_current_state(images: dict):
    """Uloží aktuální stav obrázků."""
    for key, img in images.items():
        if img:
            img.save(DATA_DIR / "current" / f"{key}.png")


def load_previous_state() -> dict:
    """Načte předchozí stav obrázků."""
    images = {}
    current_dir = DATA_DIR / "current"
    if current_dir.exists():
        for f in current_dir.glob("*.png"):
            key = f.stem
            try:
                images[key] = Image.open(f)
            except Exception:
                pass
    return images


def rotate_states():
    """Přesune current do previous."""
    prev_dir = DATA_DIR / "previous"
    curr_dir = DATA_DIR / "current"
    
    # Smaž staré previous
    if prev_dir.exists():
        for f in prev_dir.glob("*"):
            f.unlink()
    
    # Přesuň current do previous
    if curr_dir.exists():
        for f in curr_dir.glob("*"):
            dest = prev_dir / f.name
            f.rename(dest)


def check_for_changes():
    """Hlavní kontrola změn v rozvrhu."""
    logger.info(f"Kontroluji rozvrh pro třídu {TARGET_CLASS}...")
    
    # Načti předchozí stav
    previous = load_previous_state()
    
    # Stáhni aktuální rozvrhy
    current = {}
    all_changes = []
    
    for day_code in DAY_CODES:
        for week in [1, 2]:
            key = f"{day_code}{week}"
            img = download_timetable(day_code, week)
            if img is None:
                continue
            
            current[key] = img
            old_img = previous.get(key)
            
            # Porovnej
            changes = compare_timetables(old_img, img, TARGET_CLASS, day_code, week)
            if changes:
                all_changes.append((key, changes, img))
    
    # Zpracuj změny
    if all_changes:
        logger.info(f"Nalezeno {len(all_changes)} změn(a/y)!")
        
        for key, changes, img in all_changes:
            embed = format_discord_message(changes, TARGET_CLASS)
            
            # Vytvoř obrázek s hlavičkou + řádkem třídy
            class_img = extract_header_and_class(img, TARGET_CLASS)
            
            send_discord_notification(embed, class_img)
            
            logger.info(f"  {key}: Added={len(changes['added'])}, "
                       f"Removed={len(changes['removed'])}, "
                       f"Modified={len(changes['modified'])}")
    else:
        logger.info("Žádné změny v rozvrhu.")
    
    # Ulož aktuální stav
    rotate_states()
    save_current_state(current)
    
    return len(all_changes) > 0


def run_once():
    """Jednorázová kontrola."""
    ensure_dirs()
    had_changes = check_for_changes()
    return had_changes


def run_loop():
    """Běží ve smyčce a kontroluje pravidelně."""
    ensure_dirs()
    logger.info(f"Kyberna Rozvrh Bot spuštěn!")
    logger.info(f"Třída: {TARGET_CLASS}")
    logger.info(f"Interval kontroly: {CHECK_INTERVAL}s ({CHECK_INTERVAL // 60} min)")
    logger.info(f"Data dir: {DATA_DIR.absolute()}")
    
    # Při prvním spuštění stáhneme stav bez odesílání notifikací
    if not any((DATA_DIR / "current").glob("*.png")):
        logger.info("První spuštění - stahování počátečního stavu...")
        current = {}
        for day_code in DAY_CODES:
            for week in [1, 2]:
                key = f"{day_code}{week}"
                img = download_timetable(day_code, week)
                if img:
                    current[key] = img
        save_current_state(current)
        logger.info("Počáteční stav uložen. Od teď budu hlídat změny.")
    
    while True:
        try:
            check_for_changes()
        except Exception as e:
            logger.error(f"Neočekávaná chyba: {e}", exc_info=True)
        
        logger.info(f"Další kontrola za {CHECK_INTERVAL // 60} minut...")
        time.sleep(CHECK_INTERVAL)


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kyberna Rozvrh Bot")
    parser.add_argument("--once", action="store_true", help="Jednorázová kontrola")
    parser.add_argument("--class", dest="target_class", default=None, help="Třída (např. I2)")
    parser.add_argument("--webhook", default=None, help="Discord Webhook URL")
    parser.add_argument("--interval", type=int, default=None, help="Interval v sekundách")
    parser.add_argument("--data-dir", default=None, help="Adresář pro data")
    
    args = parser.parse_args()
    
    if args.target_class:
        TARGET_CLASS = args.target_class
    if args.webhook:
        DISCORD_WEBHOOK_URL = args.webhook
    if args.interval:
        CHECK_INTERVAL = args.interval
    if args.data_dir:
        DATA_DIR = Path(args.data_dir)
    
    if args.once:
        run_once()
    else:
        run_loop()
