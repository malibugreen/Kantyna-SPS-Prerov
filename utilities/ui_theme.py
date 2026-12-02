"""
Sdílené vizuální tokeny a pomocné funkce pro aplikace Školní Kantýny.
Paleta: tmavý grafitový základ s modrým akcentem a kalibrovanými sémantickými barvami.
Mřížka rozestupů: násobky 4 px, všechny kontrasty ověřeny >= WCAG AA (4.5:1).
"""
from __future__ import annotations

import customtkinter as ctk

# --- BARVY: GRAFITOVÁ TMAVÁ RAMP (unslop Graphite Dark) ---
BG_DEEPEST = "#0f1012"       # Pozadí okna / zapuštěné scroll plochy
BG_PAGE = "#16171a"          # Hlavní panely a záložky
BG_CARD = "#1e2024"          # Karty produktů, řádky tabulek, dialogové karty
BG_CARD_DISABLED = "#151618" # Vyprodaná karta produktu
BG_RAISED = "#272a30"        # Vstupy, sekundární tlačítka, štítky
BG_RAISED_HOVER = "#32363e"  # Hover pro sekundární prvky

BORDER_SUBTLE = "#2b2e35"    # Jemný obrys karet a panelů (~8 % kontrast)
BORDER_STRONG = "#3b3f48"    # Obrys vstupních polí a tlačítek

# --- TEXTOVÉ ROLE (3 úrovně) ---
TEXT_PRIMARY = "#ededef"     # Hlavní text (13.95:1 na kartě)
TEXT_SECONDARY = "#a1a4ad"   # Popisky a sekundární obsah (6.55:1)
TEXT_MUTED = "#848894"       # Metadata, časy, prázdné stavy (4.61:1)
TEXT_ON_ACCENT = "#ffffff"   # Bílý text na modrém / zeleném / červeném tlačítku (5.0:1+)

# --- MODRÝ AKCENT (výběr, ceny, editační a hlavní akce) ---
ACCENT = "#1f66b5"           # 5.79:1 s bílým textem
ACCENT_HOVER = "#185296"     # 7.82:1 s bílým textem
ACCENT_TEXT = "#5aa9ff"      # 6.64:1 na kartě (ceny, celkem, klíčová čísla)
ACCENT_DEEP = "#1f66b5"      # Aktivní záložka / segment
ACCENT_DEEP_HOVER = "#185296"

# --- SÉMANTICKÉ BARVY (kalibrované do grafitové palety, WCAG >= 4.5:1) ---
SUCCESS = "#4cc38a"          # Zelený text a stavové tečky (7.36:1 na kartě)
SUCCESS_BTN = "#1d7f46"      # Zelená tlačítka (Objednat, Přidat produkt, Export) 5.03:1
SUCCESS_BTN_HOVER = "#166838"
WARNING = "#e8a838"          # Jantarová pro čekání na čip (7.84:1 na kartě)
DANGER_TEXT = "#f06569"      # Červený text (nízký sklad, vyprodáno, chyby) 5.26:1
DANGER_BTN = "#c23438"       # Červená tlačítka (Smazat, Vysypat košík, odznak) 5.47:1
DANGER_BTN_HOVER = "#a1282c"
DANGER_SURFACE_HOVER = "#301e20"

# --- ZAOBLENÍ (vnořená logika na 4px mřížce) ---
RADIUS_PANEL = 16
RADIUS_CARD = 12
RADIUS_CONTROL = 8
RADIUS_TAG = 6

# --- SDÍLENÉ TEXTOVÉ KONSTANTY ---
MANAGE_CATEGORIES_OPTION = "+ Správa kategorií"


def entry_style() -> dict:
    """Jednotný styl vstupních polí."""
    return {
        "fg_color": BG_RAISED,
        "border_color": BORDER_STRONG,
        "text_color": TEXT_PRIMARY,
        "placeholder_text_color": TEXT_MUTED,
        "corner_radius": RADIUS_CONTROL,
    }


def option_menu_style() -> dict:
    """Jednotný styl rozbalovacích nabídek."""
    return {
        "fg_color": BG_RAISED,
        "button_color": ACCENT,
        "button_hover_color": ACCENT_HOVER,
        "dropdown_fg_color": BG_CARD,
        "dropdown_hover_color": BG_RAISED,
        "dropdown_text_color": TEXT_PRIMARY,
        "text_color": TEXT_PRIMARY,
        "corner_radius": RADIUS_CONTROL,
    }


def create_status_dot(master, color: str = TEXT_MUTED, size: int = 8) -> ctk.CTkFrame:
    """Vytvoří čistý geometrický indikátor stavu (bez závislosti na emoji fontech)."""
    dot = ctk.CTkFrame(
        master,
        width=size,
        height=size,
        corner_radius=size // 2,
        fg_color=color,
        border_width=0,
    )
    dot.pack_propagate(False)
    return dot


def bind_enter(widget, callback) -> None:
    """Naváže klávesu Enter (hlavní i na numerické klávesnici) na zadanou akci."""
    widget.bind("<Return>", lambda _e: callback())
    widget.bind("<KP_Enter>", lambda _e: callback())


def parse_price(val_str: str) -> float:
    """Převede textový řetězec na cenu (podporuje desetinnou tečku i čárku)."""
    cleaned = str(val_str).strip().replace(" ", "").replace(",", ".")
    return round(float(cleaned), 2)


def format_price(val, with_currency: bool = True) -> str:
    """Naformátuje cenu do českého tvaru s desetinnou čárkou (např. 45,90 Kč nebo 45 Kč)."""
    if val is None or val == "":
        return "0 Kč" if with_currency else "0"
    try:
        f_val = float(val)
    except (ValueError, TypeError):
        return f"{val} Kč" if with_currency else str(val)

    if abs(f_val - round(f_val)) > 1e-6:
        formatted = f"{f_val:.2f}".replace(".", ",")
    else:
        formatted = f"{int(round(f_val))}"

    return f"{formatted} Kč" if with_currency else formatted


def format_price_input(val) -> str:
    """Naformátuje cenu do textového pole (s čárkou, např. 45 nebo 45,90)."""
    if val is None or val == "":
        return "0"
    try:
        f_val = float(val)
    except (ValueError, TypeError):
        return str(val)
    if abs(f_val - round(f_val)) > 1e-6:
        return f"{f_val:.2f}".replace(".", ",")
    return str(int(round(f_val)))
