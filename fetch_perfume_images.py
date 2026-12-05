#!/usr/bin/env python3
"""
Descarga automática de imágenes verificadas en fondo blanco para el catálogo
de Shine Fragancias.

Uso:
    python fetch_perfume_images.py
    python fetch_perfume_images.py --force   # Reemplaza imágenes ya descargadas
"""

import argparse
import html as html_lib
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
INDEX_HTML = BASE_DIR / "index.html"
ASSETS_DIR = BASE_DIR / "assets"
MANIFEST_JS = ASSETS_DIR / "images-manifest.js"
REPORT_JSON = ASSETS_DIR / "download-report.json"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

SHOPIFY_STORES = [
    ("disfragancias", "https://www.disfragancias.com"),
    ("perfumeonline", "https://perfumeonline.ca"),
    ("aurafragrance", "https://www.aurafragrance.com"),
    ("perfumebox", "https://www.perfumebox.com"),
    ("oudstore", "https://www.oudstore.com"),
    ("tripletraders", "https://tripletraders.com"),
    ("labelleperfumes", "https://labelleperfumes.com"),
]

BRAND_ALIASES = {
    "CHRISTIAN DIOR": ["dior", "christian dior"],
    "DIOR": ["dior", "christian dior"],
    "GIORGIO ARMANI": ["giorgio armani", "armani", "emporio armani"],
    "ARMANI": ["armani", "giorgio armani", "emporio armani"],
    "CAROLINA HERRERA": ["carolina herrera", "herrera"],
    "DOLCE & GABBANA": ["dolce gabbana", "dolce & gabbana", "d g"],
    "DOLCE & GABANNA": ["dolce gabbana", "dolce & gabbana", "d g"],
    "JEAN PAUL GAULTIER": ["jean paul gaultier", "gaultier", "jpg"],
    "PACO RABANNE": ["paco rabanne", "rabanne"],
    "RALPH LAURENT": ["ralph lauren", "ralph laurent", "polo"],
    "CALVIN KLEIN": ["calvin klein", "ck"],
    "YVES SAINT LAURENT": ["yves saint laurent", "ysl"],
    "THIERRY MUGLER": ["thierry mugler", "mugler"],
    "PARFUMS DE MARLY": ["parfums de marly", "de marly", "pdm"],
    "MAISON FRANCIS KURKDJIAN": ["maison francis kurkdjian", "francis kurkdjian", "mfk"],
    "MONT BLANC": ["montblanc", "mont blanc"],
    "LANCOME": ["lancome"],
    "VIKTOR & ROLF": ["viktor rolf", "viktor & rolf"],
    "VICTORIA'S SECRET": ["victoria secret", "victorias secret", "victoria's secret"],
    "ANTONIO BANDERAS": ["antonio banderas", "banderas"],
    "AL HARAMAIN": ["al haramain", "haramain"],
    "BVLGARI": ["bvlgari", "bulgari"],
    "LAPIDUS": ["ted lapidus", "lapidus"],
    "FERRAGAMO": ["salvatore ferragamo", "ferragamo"],
    "ABERCROMBIE": ["abercrombie", "abercrombie fitch"],
    "KKW": ["kkw", "kim kardashian"],
    "KORBAJ": ["korbaj", "khadlaj", "paris corner"],
    "JO MILANO": ["jo milano", "game of spades"],
    "JESUS DEL POZO": ["jesus del pozo", "halloween"],
    "VICTORINOX": ["victorinox", "swiss army"],
    "JUICY COUTURE": ["juicy couture"],
    "BENETTON": ["benetton", "united colors of benetton"],
    "LORENZO PAZZAGLIA": ["lorenzo pazzaglia", "pazzaglia"],
    "MAISON CRIVELLI": ["maison crivelli", "crivelli"],
    "TIZIANA TERENZI": ["tiziana terenzi", "terenzi"],
    "INITIO": ["initio", "initio parfums"],
    "BOND NO. 9": ["bond no 9", "bond 9", "bond no. 9"],
    "FRENCH AVENUE": ["french avenue", "fragrance world"],
    "RYAN CASTRO": ["ryan castro", "ghetto"],
    "MESSI": ["messi", "lionel messi"],
    "ZLATAN": ["zlatan", "zlatan ibrahimovic"],
    "OSCAR DE LA RENTA": ["oscar de la renta"],
    "ELIZABETH TAYLOR": ["elizabeth taylor"],
    "BORNTOSTANDOUT": ["borntostandout", "born to stand out", "btso"],
    "KAJAL": ["kajal", "kajal perfumes"],
    "MARC JACOBS": ["marc jacobs"],
    "LOUIS VUITTON": ["louis vuitton", "lv"],
}

CATALOG_QUERY_FIXES = {
    "ODYSSEY BA HA MAS": "Odyssey Bahamas",
    "ODYSSEY DUBAI CHOCOLAT": "Odyssey Dubai Chocolate",
    "CLUB NUIT LEON HEART": "Club de Nuit Lionheart",
    "CLUB NUIT PRECIEUX": "Club de Nuit Precieux",
    "CLUB NUIT SILLAGE": "Club de Nuit Sillage",
    "CLUB NUIT UNTOLD": "Club de Nuit Untold",
    "ISLAND BLUE": "Island Bliss",
    "GAME OF SPADE ROYALE": "Game of Spades Royale",
    "BLUE SEDUCCION": "Blue Seduction",
    "FITCH MAN": "Fierce",
    "PRADA PARADIGME": "Paradigme",
    "PRADA PARADOX INT": "Paradoxe Intense",
    "AQUA BVLGARY": "Aqva Pour Homme",
    "AQUA MARINE": "Aqva Pour Homme Marine",
    "OBSESION": "Obsession",
    "BAD BOY M": "Bad Boy",
    "PIMIENTA SAUVAGE": "Sauvage",
    "AVENTUS BY CREED": "Aventus",
    "DOLCE & GABANNA": "Dolce & Gabbana Pour Homme",
    "AQUA DI GIO": "Acqua di Gio",
    "ACQUA DI GIO PROFUNDO": "Acqua di Gio Profondo",
    "GIVENCHY BLUE": "Blue Label",
    "INFINITY M": "Boss Bottled Infinite",
    "BOSS BOTTLE UNLIMITED": "Boss Bottled Unlimited",
    "BOSS HUGO BOSS": "Boss Bottled",
    "LE MALE JPG": "Le Male",
    "SCANDAL ABSOLUT": "Scandal Absolu",
    "ONE MILLION": "1 Million",
    "ONE MILLION ELIXIR": "1 Million Elixir",
    "ONE MILLION LUCKY": "1 Million Lucky",
    "BLACK L' EXCESS": "Black XS L'Exces",
    "BLACK XS L' APHRODISIAQUE": "Black XS L'Aphrodisiaque",
    "BLACK XS PURE": "Pure XS",
    "COSTA AZZURA": "Costa Azzurra",
    "TRIBECCA": "Tribeca",
    "BLEECKER ST": "Bleecker Street",
    "OUD ZAFRON": "Oud Saffron",
    "OMNIA CRISTAL": "Omnia Crystalline",
    "OMNIA PINK": "Omnia Pink Sapphire",
    "CHANEL N° 5": "No 5",
    "JADORE": "J'adore",
    "DIAMANTES BLANCOS": "White Diamonds",
    "L INTERDIT": "L'Interdit",
    "L EAU D ISSEY": "L'Eau d'Issey",
    "9 P.M": "9 PM",
    "9 P.M NIGHT OUT": "9 PM Night Out",
    "9 P.M ELIXIR": "9 PM Elixir",
    "9 P.M REBEL": "9 PM Rebel",
    "9 A.M": "9 AM",
    "9 A.M DIVE": "9 AM Dive",
    "FARAOH RAMSES": "Pharaoh Ramses",
    "GUETTO": "Ghetto",
    "IL EROTIC": "Il Erotique",
    "IL MEXICO": "Il Mexico",
    "IL ORGASME": "Il Orgasme",
    "MOCCA YARA": "Yara Tous",
    "BADEE AL OUD FOR GLORY": "Bade'e Al Oud Oud for Glory",
    "BADEE AL OUD HONOR & GLORY": "Bade'e Al Oud Honor & Glory",
    "BADEE AL OUD AMETHYST": "Bade'e Al Oud Amethyst",
    "BADEE AL OUD SUBLIME": "Bade'e Al Oud Sublime",
    "L AVENTURE FEMME": "L'Aventure Femme",
    "CK ALL BE": "CK Be",
    "CK IN 2 U": "CK IN2U",
    "MY VOYAGE": "Voyage",
    "JEAN PAUL": "Classique",
    "RUSH GUCCI": "Gucci Rush",
    "ARMANI BLACK CODE": "Armani Code",
    "EROS VERSACE": "Eros",
    "SANTOS CARTIER": "Santos de Cartier",
    "MUST CARTIER": "Must de Cartier",
    "3 L'IMPERATRICE": "L'Imperatrice",
    "TOY 2 PEAR": "Toy 2 Pearl",
    "FRESH PINK": "Pink Fresh Couture",
    "FRESH GOLD": "Gold Fresh Couture",
    "BFF KIM KARDASHIAN": "BFF",
    "NEXT GIRLFRIEND": "Girlfriend",
    "212 FOREVER YOUNG": "212 Heroes Forever Young",
    "HUGO BOSS X SUPERMAN": "Hugo Superman",
    "GOLD MYRRH ABSOLUT": "Gold Myrrh Absolute",
    "ZLATAN POUR MEN": "Zlatan Pour Homme",
    "ANGEL": "Angel",
    "VICTORIA ANGEL": "Victoria's Secret Angel",
    "EXPLORER XTREME": "Explorer Extreme",
    "MYSLF ABSOLU": "MYSLF L'Absolu",
    "BLACK CODE ELIXIR": "Armani Code Elixir",
    "DIVINE COUTURE": "Gaultier Divine Couture",
    "BORN IN ROMA INTENSE": "Uomo Born in Roma Intense",
    "DONNA BORN IN ROMA": "Born in Roma Donna",
    "ATTRAPE-REVES": "Attrape Reves",
}

NON_PERFUME_KEYWORDS = [
    "deodorant", "desodorante", "deo ", "stick", "roll on", "roll-on",
    "shower gel", "gel douche", "gel de ducha", "body wash", "bath gel",
    "body lotion", "lait corps", "locion corporal", "crema", "cream",
    "after shave", "aftershave", "after-shave", "balm", "balsamo",
    "shampoo", "champu", "soap", "jabon", "candle", "vela",
    "gift set", "set de regalo", "coffret", "cofre", "estuche", "combo ",
    "pack ", "kit ", "4x25", "3x", "2x", "duo ", "hair mist", "bruma capilar",
    "decant", "sample", "muestra", "vial", "miniature", "mini ", " + ",
    "body spray", "perfumed spray", "air freshener", "ambientador", "attar oil",
]

FLANKER_WORDS = {
    "elixir", "extrait", "intense", "absolu", "absolut", "absolue", "absolute", "extreme",
    "qahwa", "dukhan", "blush", "legere", "velvet", "flame", "energy", "victory",
    "platinum", "lucky", "royal", "royale", "prive", "privee", "noir", "black",
    "white", "blanc", "gold", "silver", "blue", "bleu", "red", "rouge", "pink",
    "coral", "crystal", "crystalline", "amethyst", "amethyste", "sublime", "honor",
    "rebel", "dive", "night", "bourbon", "zanzibar", "unlimited", "sport", "fraiche",
    "tendre", "profumo", "profondo", "magnetic", "sparkling", "natural", "elegant",
    "carbon", "dubai", "sillage", "untold", "precieux", "spectra", "candee", "bahamas",
    "mango", "chocolat", "chocolate", "cherry", "candy", "paradise", "garden", "heroes",
    "sexy", "vip", "forever", "myrrh", "green", "ivory", "purple", "pearl", "pear",
    "bubble", "summer", "winter", "collector", "glacier", "cobalt", "exclusif", "very",
    "splendide", "marine", "ice", "shadow", "dark", "wild", "intensement", "tous",
    "moi", "dusk", "dawn", "brun", "coral", "fantasy", "midnight", "electric",
    "supreme", "limited", "diamond", "diamonds", "elixir", "intense",
}

STOP_WORDS = {
    "de", "du", "la", "le", "les", "el", "en", "by", "for", "pour", "of", "the",
    "and", "et", "in", "a", "eau", "parfum", "toilette", "edp", "edt", "perfume",
    "fragancia", "fragrance", "spray", "vaporisateur", "ml", "oz", "fl", "natural",
    "cologne", "unisex", "men", "women", "homme", "femme", "him", "her", "100ml",
    "50ml", "200ml", "3.4", "3.4oz", "1.7oz", "tester", "boxed",
}


def normalize_text(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or ""))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.lower()
    s = re.sub(r"['’`°º]", " ", s)
    s = s.replace("&", " ")
    s = re.sub(r"[^a-z0-9.\s]", " ", s)
    s = re.sub(r"\b9\s*p\.?m\.?\b", "9pm", s)
    s = re.sub(r"\b9\s*a\.?m\.?\b", "9am", s)
    s = re.sub(r"\bone\s+million\b", "1 million", s)
    s = re.sub(r"\bno\.?\s*5\b", "no5 5", s)
    s = re.sub(r"\bin\s*2\s*u\b", "in2u", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def slugify(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or ""))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def tokenize_sig(text: str) -> list[str]:
    return [
        t for t in normalize_text(text).split(" ")
        if t and t not in STOP_WORDS and (len(t) >= 2 or t.isdigit() or t in {"y", "k"})
    ]


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def token_matches_list(token: str, targets: list[str]) -> bool:
    for t in targets:
        if t == token:
            return True
        if len(token) >= 4 and len(t) >= 4:
            if t.startswith(token) or token.startswith(t):
                return True
            if abs(len(t) - len(token)) <= 1 and levenshtein(token, t) <= 1:
                return True
    return False


def parse_catalog_from_html() -> list[dict]:
    html = INDEX_HTML.read_text(encoding="utf-8")
    m = re.search(r"const\s+RAW_CATALOG\s*=\s*(\[[\s\S]*?\]);", html)
    if not m:
        raise RuntimeError("No se encontró RAW_CATALOG en index.html")
    raw = json.loads(m.group(1))
    items = []
    name_counts = {}
    for row in raw:
        name_counts[row[0]] = name_counts.get(row[0], 0) + 1

    name_gender_counts = {}
    for row in raw:
        key = (row[0], row[1])
        name_gender_counts[key] = name_gender_counts.get(key, 0) + 1

    for idx, (name, gender, house, family) in enumerate(raw, start=1):
        if name_counts[name] == 1:
            fname = f"{slugify(name)}.jpg"
        elif name_gender_counts[(name, gender)] == 1:
            fname = f"{slugify(name)}-{slugify(gender)}.jpg"
        else:
            fname = f"{slugify(house)}-{slugify(name)}-{slugify(gender)}.jpg"

        items.append({
            "id": idx,
            "name": name,
            "gender": gender,
            "house": house,
            "family": family,
            "filename": fname,
            "has_other_gender": any(
                r[0] == name and r[2] == house and r[1] != gender for r in raw
            ),
        })
    return items


def build_search_spec(item: dict) -> dict:
    house = item["house"]
    clean_house = {
        "RALPH LAURENT": "Ralph Lauren",
        "DOLCE & GABANNA": "Dolce & Gabbana",
        "MONT BLANC": "Montblanc",
        "ABERCROMBIE": "Abercrombie & Fitch",
    }.get(house, house)

    name = item["name"]
    if name == "ANGEL" and house == "THIERRY MUGLER" and item["gender"] == "M":
        clean_name = "A Men"
    elif name == "212" and house == "CAROLINA HERRERA" and item["gender"] == "F":
        clean_name = "212 NYC Women"
    elif name == "CH" and house == "CAROLINA HERRERA" and item["gender"] == "M":
        clean_name = "CH Men"
    elif name == "CH" and house == "CAROLINA HERRERA" and item["gender"] == "F":
        clean_name = "CH Women"
    elif name == "CAROLINA HERRERA" and house == "CAROLINA HERRERA" and item["gender"] == "M":
        clean_name = "Herrera For Men"
    else:
        clean_name = CATALOG_QUERY_FIXES.get(name, name)

    norm_house = normalize_text(clean_house)
    norm_name = normalize_text(clean_name)
    name_has_house = norm_house in norm_name or all(
        w in norm_name for w in norm_house.split() if len(w) > 2
    )
    base = clean_name if name_has_house else f"{clean_house} {clean_name}"

    gender_hint = ""
    if item["has_other_gender"]:
        if item["gender"] == "M":
            gender_hint = " Men"
        elif item["gender"] == "F":
            gender_hint = " Women"

    aliases = [normalize_text(a) for a in BRAND_ALIASES.get(house, [clean_house])]
    house_tokens = tokenize_sig(clean_house)
    name_tokens_raw = tokenize_sig(clean_name)
    name_tokens = [t for t in name_tokens_raw if t not in house_tokens]
    required_tokens = name_tokens if name_tokens else name_tokens_raw

    allowed_flankers = set(
        tokenize_sig(clean_name) + tokenize_sig(name) + house_tokens
    )

    queries = []
    for q in [f"{base}{gender_hint}".strip(), base.strip(), clean_name.strip()]:
        if q and q not in queries:
            queries.append(q)

    return {
        "clean_house": clean_house,
        "clean_name": clean_name,
        "queries": queries,
        "brand_aliases": aliases,
        "required_tokens": required_tokens,
        "allowed_flankers": allowed_flankers,
    }


def score_candidate(item: dict, title: str, brand: str, categories: str, spec: dict) -> tuple[bool, int, str]:
    combined = normalize_text(f"{brand} {title}")
    full_meta = normalize_text(f"{brand} {title} {categories}")
    if not combined:
        return False, 0, "empty"

    allow_mist = item["house"] == "VICTORIA'S SECRET"
    for bad in NON_PERFUME_KEYWORDS:
        if bad in full_meta:
            return False, 0, f"non-perfume:{bad.strip()}"
    if not allow_mist and ("body mist" in full_meta or "brume corporelle" in full_meta):
        return False, 0, "body-mist"

    cand_tokens = tokenize_sig(combined)
    brand_ok = False
    for alias in spec["brand_aliases"]:
        if not alias:
            continue
        if alias in combined:
            brand_ok = True
            break
        atoks = tokenize_sig(alias)
        if atoks and all(token_matches_list(t, cand_tokens) for t in atoks):
            brand_ok = True
            break
    if not brand_ok:
        return False, 0, "brand-mismatch"

    matched = sum(1 for req in spec["required_tokens"] if token_matches_list(req, cand_tokens))
    req_len = len(spec["required_tokens"])
    coverage = matched / req_len if req_len else 1.0
    min_cov = 1.0 if req_len <= 2 else 0.78
    if coverage < min_cov:
        return False, 0, f"name-cov:{matched}/{req_len}"

    title_tokens = tokenize_sig(title)
    for t in title_tokens:
        if t in FLANKER_WORDS and t not in spec["allowed_flankers"]:
            return False, 0, f"extra-flanker:{t}"

    if item["gender"] == "M":
        has_f = bool(re.search(r"\b(pour femme|for women|for her|femme|woman|women|mujer|dama)\b", combined))
        has_m = bool(re.search(r"\b(pour homme|for men|for him|homme|man|men|hombre|caballero|erkek)\b", combined))
        if has_f and not has_m:
            return False, 0, "gender-F"
    elif item["gender"] == "F":
        has_m = bool(re.search(r"\b(pour homme|for men|for him|homme|man|men|hombre|caballero|erkek)\b", combined))
        has_f = bool(re.search(r"\b(pour femme|for women|for her|femme|woman|women|mujer|dama)\b", combined))
        if has_m and not has_f:
            return False, 0, "gender-M"

    score = 60 + int(coverage * 30)
    if re.search(r"\b(eau de parfum|eau de toilette|edp|edt|parfum|perfume|extrait)\b", full_meta):
        score += 10
    if item["gender"] == "M" and re.search(r"\b(pour homme|for men|men|homme)\b", combined):
        score += 8
    if item["gender"] == "F" and re.search(r"\b(pour femme|for women|women|femme)\b", combined):
        score += 8
    if len(title_tokens) <= req_len + 5:
        score += 6
    if "tester" in full_meta:
        score -= 12

    return True, score, "ok"


def http_get_bytes(url: str, timeout: int = 8) -> bytes | None:
    if url.startswith("//"):
        url = "https:" + url
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception:
        return None


def http_get_json(url: str, timeout: int = 8) -> dict | None:
    raw = http_get_bytes(url, timeout=timeout)
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8", "ignore"))
    except Exception:
        return None


def verify_and_prepare_white_bg_image(img_bytes: bytes) -> tuple[bool, Image.Image | None, float]:
    """
    Verifica que la imagen sea una botella real sobre fondo blanco (o transparente)
    y la normaliza sobre lienzo blanco puro #FFFFFF (máx 600px).
    """
    try:
        im = Image.open(io.BytesIO(img_bytes))
        im.load()
    except Exception:
        return False, None, 0.0

    w, h = im.size
    if w < 140 or h < 140:
        return False, None, 0.0
    aspect = w / max(1, h)
    if aspect < 0.35 or aspect > 2.4:
        return False, None, 0.0

    rgba = im.convert("RGBA")
    thumb = rgba.resize((72, 72), Image.Resampling.BILINEAR)
    px = thumb.load()

    def is_white_or_transparent(x: int, y: int) -> bool:
        r, g, b, a = px[x, y]
        if a < 35:
            return True
        mx = max(r, g, b)
        mn = min(r, g, b)
        return r >= 220 and g >= 220 and b >= 220 and (mx - mn) <= 26

    border_total = 0
    border_white = 0
    for y in range(72):
        for x in range(72):
            if x < 3 or x >= 69 or y < 3 or y >= 69:
                border_total += 1
                if is_white_or_transparent(x, y):
                    border_white += 1

    corner_total = 0
    corner_white = 0
    for cx, cy in [(0, 0), (66, 0), (0, 66), (66, 66)]:
        for dy in range(6):
            for dx in range(6):
                corner_total += 1
                if is_white_or_transparent(cx + dx, cy + dy):
                    corner_white += 1

    center_total = 0
    center_content = 0
    for y in range(18, 54):
        for x in range(18, 54):
            center_total += 1
            if not is_white_or_transparent(x, y):
                center_content += 1

    border_ratio = border_white / max(1, border_total)
    corner_ratio = corner_white / max(1, corner_total)
    center_ratio = center_content / max(1, center_total)

    if border_ratio < 0.70 or corner_ratio < 0.75 or center_ratio < 0.05:
        return False, None, border_ratio

    # Componer sobre blanco puro #FFFFFF (elimina transparencias grises)
    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[3])
    bg.thumbnail((600, 600), Image.Resampling.LANCZOS)
    return True, bg, border_ratio


def search_shopify_candidates(item: dict, spec: dict, store_name: str, base_url: str) -> list[dict]:
    found = []
    seen = set()
    for q in spec["queries"][:2]:
        enc = urllib.parse.quote(q)
        url = f"{base_url}/search/suggest.json?q={enc}&resources[type]=product&resources[limit]=8"
        data = http_get_json(url, timeout=7)
        if not data:
            continue
        products = data.get("resources", {}).get("results", {}).get("products", [])
        for p in products:
            img = p.get("image") or (p.get("featured_image") or {}).get("url") or ""
            if not img:
                continue
            if img.startswith("//"):
                img = "https:" + img
            if img in seen:
                continue
            seen.add(img)
            ok, score, _ = score_candidate(
                item,
                p.get("title") or "",
                p.get("vendor") or "",
                p.get("type") or "",
                spec,
            )
            if ok:
                found.append({
                    "url": img,
                    "score": score,
                    "source": store_name,
                    "title": p.get("title") or "",
                })
        if found:
            break
    found.sort(key=lambda x: x["score"], reverse=True)
    return found


def search_obf_candidates(item: dict, spec: dict) -> list[dict]:
    found = []
    seen = set()
    for q in spec["queries"][:1]:
        enc = urllib.parse.quote(q)
        url = f"https://world.openbeautyfacts.org/cgi/search.pl?search_terms={enc}&search_simple=1&action=process&json=1&page_size=15&fields=product_name,brands,categories,image_front_url,image_url"
        data = http_get_json(url, timeout=8)
        if not data:
            continue
        for p in data.get("products", []):
            img = p.get("image_front_url") or p.get("image_url") or ""
            if not img or img in seen:
                continue
            seen.add(img)
            ok, score, _ = score_candidate(
                item,
                p.get("product_name") or "",
                p.get("brands") or "",
                p.get("categories") or "",
                spec,
            )
            if ok:
                found.append({
                    "url": img,
                    "score": score,
                    "source": "openbeautyfacts",
                    "title": p.get("product_name") or "",
                })
    found.sort(key=lambda x: x["score"], reverse=True)
    return found


def search_bing_candidates(item: dict, spec: dict) -> list[dict]:
    found = []
    seen = set()
    query_variants = [
        f"{spec['queries'][0]} perfume bottle white background",
        f"{spec['queries'][0]} eau de parfum bottle white background",
    ]
    for q in query_variants:
        enc = urllib.parse.quote(q)
        url = f"https://www.bing.com/images/async?q={enc}&first=0&count=15"
        raw = http_get_bytes(url, timeout=8)
        if not raw:
            continue
        body = raw.decode("utf-8", "ignore")
        matches = re.findall(r'm="({[^"]+})"', body)
        for m in matches:
            try:
                obj = json.loads(html_lib.unescape(m))
            except Exception:
                continue
            img_url = obj.get("murl") or ""
            title = obj.get("t") or ""
            page_url = obj.get("purl") or ""
            if not img_url or img_url in seen:
                continue
            seen.add(img_url)
            ok, score, _ = score_candidate(item, title, page_url, "", spec)
            if ok:
                # Prefer direct clean e-commerce/retailer product photos
                if any(dom in img_url.lower() for dom in ("fragrantica", "fimgs.net", "walmart", "sephora", "shopify", "notino", "douglas", "perfume", "fragrance", "druni", "primor")):
                    score += 8
                found.append({
                    "url": img_url,
                    "score": score,
                    "source": "bing",
                    "title": title,
                })
        if len(found) >= 5:
            break
    found.sort(key=lambda x: x["score"], reverse=True)
    return found


def fetch_and_save_one(item: dict, force: bool = False) -> dict:
    out_path = ASSETS_DIR / item["filename"]
    rel_path = f"assets/{item['filename']}"

    if out_path.exists() and out_path.stat().st_size > 2000 and not force:
        return {
            "id": item["id"],
            "name": item["name"],
            "house": item["house"],
            "status": "cached",
            "file": rel_path,
        }

    spec = build_search_spec(item)

    # 1. Buscar fotos de botella en fondo blanco vía Bing Images (con verificación estricta de nombre + píxeles blancos)
    for cand in search_bing_candidates(item, spec)[:10]:
        raw = http_get_bytes(cand["url"], timeout=7)
        if not raw:
            continue
        ok_bg, prepared_im, white_ratio = verify_and_prepare_white_bg_image(raw)
        if ok_bg and prepared_im is not None:
            prepared_im.save(out_path, format="JPEG", quality=88, optimize=True)
            return {
                "id": item["id"],
                "name": item["name"],
                "house": item["house"],
                "status": "downloaded",
                "file": rel_path,
                "source": cand["source"],
                "matched_title": cand["title"],
                "white_ratio": round(white_ratio * 100),
            }

    # 2. Respaldo en OpenBeautyFacts
    for cand in search_obf_candidates(item, spec)[:5]:
        raw = http_get_bytes(cand["url"], timeout=8)
        if not raw:
            continue
        ok_bg, prepared_im, white_ratio = verify_and_prepare_white_bg_image(raw)
        if ok_bg and prepared_im is not None:
            prepared_im.save(out_path, format="JPEG", quality=88, optimize=True)
            return {
                "id": item["id"],
                "name": item["name"],
                "house": item["house"],
                "status": "downloaded",
                "file": rel_path,
                "source": cand["source"],
                "matched_title": cand["title"],
                "white_ratio": round(white_ratio * 100),
            }

    # 3. Respaldo en tiendas especializadas
    for store_name, base_url in SHOPIFY_STORES[:3]:
        cands = search_shopify_candidates(item, spec, store_name, base_url)
        for cand in cands[:3]:
            raw = http_get_bytes(cand["url"], timeout=8)
            if not raw:
                continue
            ok_bg, prepared_im, white_ratio = verify_and_prepare_white_bg_image(raw)
            if ok_bg and prepared_im is not None:
                prepared_im.save(out_path, format="JPEG", quality=88, optimize=True)
                return {
                    "id": item["id"],
                    "name": item["name"],
                    "house": item["house"],
                    "status": "downloaded",
                    "file": rel_path,
                    "source": cand["source"],
                    "matched_title": cand["title"],
                    "white_ratio": round(white_ratio * 100),
                }

    return {
        "id": item["id"],
        "name": item["name"],
        "house": item["house"],
        "status": "missing",
        "file": None,
    }


def write_manifest(items: list[dict], results: list[dict]) -> None:
    mapping = {}
    for item in items:
        fpath = ASSETS_DIR / item["filename"]
        if fpath.exists() and fpath.stat().st_size > 2000:
            mapping[str(item["id"])] = f"assets/{item['filename']}"

    js_content = (
        "// Generado automáticamente por fetch_perfume_images.py\n"
        f"window.LOCAL_PERFUME_IMAGES = {json.dumps(mapping, indent=2, ensure_ascii=False)};\n"
    )
    MANIFEST_JS.write_text(js_content, encoding="utf-8")

    missing = [r for r in results if r["status"] == "missing"]
    report = {
        "total_catalog": len(items),
        "downloaded_or_cached": len(mapping),
        "missing_count": len(missing),
        "missing": [{"id": m["id"], "house": m["house"], "name": m["name"]} for m in missing],
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Descarga fotos en fondo blanco de Shine Fragancias.")
    parser.add_argument("--force", action="store_true", help="Re-descarga incluso las imágenes que ya existen.")
    parser.add_argument("--workers", type=int, default=8, help="Hilos concurrentes (default: 8).")
    parser.add_argument("--limit", type=int, default=0, help="Limitar cantidad para pruebas (0 = todos).")
    args = parser.parse_args()

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    items = parse_catalog_from_html()
    target_items = items[: args.limit] if args.limit > 0 else items

    print(f"Catálogo detectado: {len(items)} fragancias. Procesando: {len(target_items)}...")
    start = time.time()
    results = []
    done_count = 0
    ok_count = 0

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_and_save_one, it, args.force): it for it in target_items}
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
            done_count += 1
            if res["status"] in ("downloaded", "cached"):
                ok_count += 1
            if done_count % 25 == 0 or done_count == len(target_items):
                elapsed = time.time() - start
                print(f"  Progreso: {done_count}/{len(target_items)} | Encontradas: {ok_count} ({elapsed:.1f}s)", flush=True)

    results.sort(key=lambda r: r["id"])
    write_manifest(items, results)
    elapsed = time.time() - start
    missing_count = len([r for r in results if r["status"] == "missing"])
    print(f"\nCompletado en {elapsed:.1f}s -> {ok_count}/{len(target_items)} fotos guardadas en assets/ | Pendientes: {missing_count}")
    print(f"Manifiesto generado en: {MANIFEST_JS}")


if __name__ == "__main__":
    main()
