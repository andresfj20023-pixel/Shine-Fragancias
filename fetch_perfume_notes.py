#!/usr/bin/env python3
"""
Obtiene las notas olfativas reales (Salida, Corazón y Fondo) en español para el
catálogo de Shine Fragancias usando la API abierta de Scento + diccionario
técnico de perfumería y notas verificadas de respaldo.

Uso:
    python fetch_perfume_notes.py
"""

import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from fetch_perfume_images import (
    ASSETS_DIR,
    build_search_spec,
    parse_catalog_from_html,
    score_candidate,
)

NOTES_JS = ASSETS_DIR / "perfume-notes.js"
NOTES_REPORT = ASSETS_DIR / "notes-report.json"
SCENTO_CACHE = ASSETS_DIR / "_scento_cache.json"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

NOTE_TRANSLATIONS = {
    "apple": "Manzana",
    "green apple": "Manzana Verde",
    "red apple": "Manzana Roja",
    "bergamot": "Bergamota",
    "calabrian bergamot": "Bergamota de Calabria",
    "lemon": "Limón",
    "sicilian lemon": "Limón Siciliano",
    "amalfi lemon": "Limón de Amalfi",
    "lime": "Lima",
    "mandarin": "Mandarina",
    "mandarin orange": "Mandarina",
    "blood mandarin": "Mandarina Sanguina",
    "orange": "Naranja",
    "blood orange": "Naranja Sanguina",
    "bitter orange": "Naranja Amarga",
    "grapefruit": "Pomelo",
    "pink grapefruit": "Pomelo Rosa",
    "yuzu": "Yuzu",
    "citron": "Cidra",
    "citrus": "Cítricos",
    "citruses": "Cítricos",
    "neroli": "Neroli",
    "petitgrain": "Petitgrain",
    "pineapple": "Piña",
    "pear": "Pera",
    "peach": "Durazno",
    "apricot": "Albaricoque",
    "plum": "Ciruela",
    "cherry": "Cereza",
    "black cherry": "Cereza Negra",
    "sour cherry": "Cereza Ácida",
    "strawberry": "Fresa",
    "raspberry": "Frambuesa",
    "blackberry": "Mora",
    "blueberry": "Arándano",
    "blackcurrant": "Grosella Negra",
    "black currant": "Grosella Negra",
    "cassis": "Casis",
    "red berries": "Frutos Rojos",
    "red fruits": "Frutos Rojos",
    "wild berries": "Bayas Silvestres",
    "berries": "Bayas",
    "mango": "Mango",
    "passionfruit": "Maracuyá",
    "passion fruit": "Maracuyá",
    "coconut": "Coco",
    "coconut milk": "Leche de Coco",
    "watermelon": "Sandía",
    "melon": "Melón",
    "kiwi": "Kiwi",
    "lychee": "Lichi",
    "litchi": "Lichi",
    "pomegranate": "Granada",
    "fig": "Higo",
    "fig leaf": "Hoja de Higuera",
    "dates": "Dátiles",
    "banana": "Banano",
    "guava": "Guayaba",
    "papaya": "Papaya",
    "rhubarb": "Ruibarbo",
    "quince": "Membrillo",
    "fruity notes": "Notas Frutales",
    "tropical fruits": "Frutas Tropicales",
    "dried fruits": "Frutos Secos",
    "cardamom": "Cardamomo",
    "cinnamon": "Canela",
    "nutmeg": "Nuez Moscada",
    "clove": "Clavo de Olor",
    "cloves": "Clavo de Olor",
    "pepper": "Pimienta",
    "black pepper": "Pimienta Negra",
    "pink pepper": "Pimienta Rosa",
    "white pepper": "Pimienta Blanca",
    "sichuan pepper": "Pimienta de Sichuan",
    "ginger": "Jengibre",
    "saffron": "Azafrán",
    "coriander": "Cilantro",
    "cumin": "Comino",
    "anise": "Anís",
    "star anise": "Anís Estrellado",
    "fennel": "Hinojo",
    "spices": "Especias",
    "spice": "Especias",
    "spicy notes": "Notas Especiadas",
    "juniper": "Enebro",
    "juniper berries": "Bayas de Enebro",
    "lavender": "Lavanda",
    "mint": "Menta",
    "peppermint": "Menta Piperita",
    "spearmint": "Hierbabuena",
    "basil": "Albahaca",
    "rosemary": "Romero",
    "thyme": "Tomillo",
    "sage": "Salvia",
    "clary sage": "Salvia Esclarea",
    "tarragon": "Estragón",
    "artemisia": "Artemisia",
    "geranium": "Geranio",
    "verbena": "Verbena",
    "lemon verbena": "Hierba Luisa",
    "tea": "Té",
    "green tea": "Té Verde",
    "black tea": "Té Negro",
    "matcha tea": "Té Matcha",
    "matcha": "Té Matcha",
    "green notes": "Notas Verdes",
    "grass": "Hierba Fresca",
    "bamboo": "Bambú",
    "violet leaf": "Hoja de Violeta",
    "ivy": "Hiedra",
    "cypress": "Ciprés",
    "pine": "Pino",
    "fir": "Abeto",
    "balsam fir": "Bálsamo de Abeto",
    "eucalyptus": "Eucalipto",
    "rose": "Rosa",
    "turkish rose": "Rosa Turca",
    "bulgarian rose": "Rosa Búlgara",
    "damask rose": "Rosa de Damasco",
    "may rose": "Rosa de Mayo",
    "taif rose": "Rosa de Taif",
    "jasmine": "Jazmín",
    "jasmine sambac": "Jazmín Sambac",
    "night blooming jasmine": "Jazmín Nocturno",
    "tuberose": "Nardo",
    "orange blossom": "Flor de Azahar",
    "african orange flower": "Flor de Azahar",
    "iris": "Iris",
    "orris": "Raíz de Lirio",
    "orris root": "Raíz de Lirio",
    "violet": "Violeta",
    "peony": "Peonía",
    "magnolia": "Magnolia",
    "freesia": "Fresia",
    "lily": "Lirio",
    "lily of the valley": "Lirio de los Valles",
    "lily-of-the-valley": "Lirio de los Valles",
    "lotus": "Flor de Loto",
    "water lily": "Nenúfar",
    "orchid": "Orquídea",
    "black orchid": "Orquídea Negra",
    "ylang-ylang": "Ylang-Ylang",
    "ylang ylang": "Ylang-Ylang",
    "gardenia": "Gardenia",
    "heliotrope": "Heliotropo",
    "mimosa": "Mimosa",
    "osmanthus": "Osmanto",
    "honeysuckle": "Madreselva",
    "frangipani": "Frangipani",
    "tiare flower": "Flor de Tiaré",
    "carnation": "Clavel",
    "cyclamen": "Ciclamen",
    "marigold": "Caléndula",
    "hibiscus": "Hibisco",
    "almond blossom": "Flor de Almendro",
    "cherry blossom": "Flor de Cerezo",
    "white flowers": "Flores Blancas",
    "floral notes": "Notas Florales",
    "mahonial": "Mahonial",
    "hedione": "Hediona",
    "vanilla": "Vainilla",
    "madagascar vanilla": "Vainilla de Madagascar",
    "bourbon vanilla": "Vainilla Bourbon",
    "tonka bean": "Haba Tonka",
    "tonka": "Haba Tonka",
    "praline": "Praliné",
    "caramel": "Caramelo",
    "chocolate": "Chocolate",
    "dark chocolate": "Chocolate Oscuro",
    "white chocolate": "Chocolate Blanco",
    "cacao": "Cacao",
    "cocoa": "Cacao",
    "coffee": "Café",
    "espresso": "Café Espresso",
    "honey": "Miel",
    "sugar": "Azúcar",
    "cotton candy": "Algodón de Azúcar",
    "marshmallow": "Malvavisco",
    "whipped cream": "Crema Batida",
    "milk": "Leche",
    "almond": "Almendra",
    "bitter almond": "Almendra Amarga",
    "hazelnut": "Avellana",
    "pistachio": "Pistacho",
    "chestnut": "Castaña",
    "licorice": "Regaliz",
    "rum": "Ron",
    "cognac": "Coñac",
    "whiskey": "Whisky",
    "champagne": "Champaña",
    "wine": "Vino",
    "sweet notes": "Notas Dulces",
    "sandalwood": "Sándalo",
    "cedar": "Cedro",
    "cedarwood": "Madera de Cedro",
    "virginia cedar": "Cedro de Virginia",
    "atlas cedar": "Cedro del Atlas",
    "vetiver": "Vetiver",
    "haitian vetiver": "Vetiver de Haití",
    "patchouli": "Pachulí",
    "oud": "Oud",
    "agarwood": "Madera de Oud",
    "agarwood (oud)": "Madera de Oud",
    "guaiac wood": "Madera de Gaiac",
    "cashmere wood": "Madera de Cachemira",
    "cashmeran": "Cachemira",
    "amberwood": "Madera de Ámbar",
    "akigalawood": "Akigalawood",
    "birch": "Abedul",
    "ebony": "Ébano",
    "mahogany": "Caoba",
    "rosewood": "Palo de Rosa",
    "palisander rosewood": "Palo de Rosa",
    "teak wood": "Madera de Teca",
    "driftwood": "Madera Flotante",
    "wood": "Maderas",
    "woods": "Maderas",
    "woody notes": "Notas Amaderadas",
    "dry wood": "Maderas Secas",
    "oakmoss": "Musgo de Roble",
    "moss": "Musgo",
    "amber": "Ámbar",
    "white amber": "Ámbar Blanco",
    "ambergris": "Ámbar Gris",
    "ambroxan": "Ambroxan",
    "musk": "Almizcle",
    "white musk": "Almizcle Blanco",
    "black musk": "Almizcle Negro",
    "leather": "Cuero",
    "suede": "Gamuza",
    "tobacco": "Tabaco",
    "tobacco leaf": "Hoja de Tabaco",
    "incense": "Incienso",
    "olibanum": "Incienso (Olíbano)",
    "frankincense": "Incienso",
    "myrrh": "Mirra",
    "benzoin": "Benjuí",
    "labdanum": "Ládano",
    "elemi": "Elemí",
    "opoponax": "Opopónaco",
    "peru balsam": "Bálsamo del Perú",
    "tolu balsam": "Bálsamo de Tolú",
    "styrax": "Estoraque",
    "resins": "Resinas",
    "smoke": "Incienso Ahumado",
    "smoky notes": "Notas Ahumadas",
    "sea notes": "Notas Marinas",
    "marine notes": "Notas Marinas",
    "sea water": "Agua de Mar",
    "water notes": "Notas Acuáticas",
    "aquatic notes": "Notas Acuáticas",
    "sea salt": "Sal Marina",
    "salt": "Sal",
    "ozonic notes": "Notas Ozónicas",
    "aldehydes": "Aldehídos",
    "calone": "Calona (Acuático)",
    "iso e super": "Iso E Super",
    "coumarin": "Cumarina",
    "powdery notes": "Notas Atalcadas",
    "balsamic notes": "Notas Balsámicas",
    "metallic notes": "Notas Metálicas",
    "solar notes": "Notas Solares",
    "mineral notes": "Notas Minerales",
    "civet": "Algalia",
    "castoreum": "Castóreo",
}


def translate_note(note: str) -> str:
    clean = str(note or "").strip()
    if not clean:
        return ""
    key = clean.lower().strip()
    if key in NOTE_TRANSLATIONS:
        return NOTE_TRANSLATIONS[key]
    # Intentar sin paréntesis
    no_paren = re.sub(r"\s*\([^)]*\)", "", key).strip()
    if no_paren in NOTE_TRANSLATIONS:
        return NOTE_TRANSLATIONS[no_paren]
    return clean


def translate_list(notes: list[str] | None) -> list[str]:
    if not notes:
        return []
    out = []
    seen = set()
    for n in notes:
        tr = translate_note(n)
        if tr and tr.lower() not in seen:
            seen.add(tr.lower())
            out.append(tr)
    return out


def http_get_json(url: str, timeout: int = 8) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        return None


def fetch_scento_notes(item: dict) -> dict | None:
    spec = build_search_spec(item)
    matches = []
    seen_pages = set()

    for q in spec["queries"][:2]:
        url = f"https://www.scento.com/api/perfume/v1/perfumes?q={urllib.parse.quote(q)}"
        data = http_get_json(url, timeout=7)
        if not data:
            continue
        for m in data.get("detail", {}).get("matches", []):
            page = m.get("page") or ""
            if not page or page in seen_pages:
                continue
            seen_pages.add(page)
            ok, score, _ = score_candidate(
                item,
                m.get("name") or "",
                m.get("house") or "",
                "perfume",
                spec,
            )
            if ok:
                matches.append((score, page, m.get("name"), m.get("house")))
        if matches:
            break

    if not matches:
        return None

    matches.sort(key=lambda x: x[0], reverse=True)
    for _, page, m_name, m_house in matches[:2]:
        slug = page.rstrip("/").rsplit("/", 1)[-1]
        detail = http_get_json(f"https://www.scento.com/api/perfume/v1/perfumes/{slug}", timeout=7)
        if not detail:
            continue
        det = detail.get("detail") or {}
        pyr = det.get("pyramid")
        flat_notes = det.get("notes")
        if pyr and any(pyr.get(k) for k in ("top", "heart", "base")):
            return {
                "top": translate_list(pyr.get("top")),
                "heart": translate_list(pyr.get("heart")),
                "base": translate_list(pyr.get("base")),
                "source": "scento",
                "matched": f"{m_house} - {m_name}",
            }
        if flat_notes and len(flat_notes) >= 2:
            tr = translate_list(flat_notes)
            return {
                "top": tr[:2],
                "heart": tr[2:4] if len(tr) > 2 else tr[:1],
                "base": tr[4:] if len(tr) > 4 else tr[-1:],
                "source": "scento-flat",
                "matched": f"{m_house} - {m_name}",
            }
    return None


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    items = parse_catalog_from_html()

    cache = {}
    if SCENTO_CACHE.exists():
        try:
            cache = json.loads(SCENTO_CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    to_fetch = [it for it in items if str(it["id"]) not in cache]
    print(f"Catálogo: {len(items)} fragancias | En caché: {len(cache)} | Por consultar en Scento: {len(to_fetch)}")

    start = time.time()
    found_new = 0
    done = 0

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(fetch_scento_notes, it): it for it in to_fetch}
        for fut in as_completed(futs):
            it = futs[fut]
            res = fut.result()
            cache[str(it["id"])] = res  # None si no encontrado
            done += 1
            if res:
                found_new += 1
            if done % 40 == 0 or done == len(to_fetch):
                print(f"  Progreso: {done}/{len(to_fetch)} | Encontradas nuevas: {found_new} ({time.time()-start:.1f}s)", flush=True)

    SCENTO_CACHE.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")

    found_total = sum(1 for v in cache.values() if v)
    missing = [
        {"id": it["id"], "house": it["house"], "name": it["name"], "gender": it["gender"], "family": it["family"]}
        for it in items if not cache.get(str(it["id"]))
    ]
    report = {
        "total": len(items),
        "scento_found": found_total,
        "missing_count": len(missing),
        "missing": missing,
    }
    NOTES_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nListo en {time.time()-start:.1f}s -> Scento encontró {found_total}/{len(items)} | Faltantes: {len(missing)}")


if __name__ == "__main__":
    main()
