#!/usr/bin/env python3
"""
╔═══════════════════════════════════════════════════════╗
║  GHOSTTERM v1.0 — Cyberpunk Terminal Simulation       ║
║  Live data feeds disguised as hacker intercepts       ║
╚═══════════════════════════════════════════════════════╝
Dependencies: rich, tqdm, httpx, pyfiglet, art
Build to binary: pyinstaller --onefile --console ghostterm.py
"""

import asyncio
import random
import time
import sys
import os
import math
import threading
from datetime import datetime, timezone
from typing import Optional

import httpx
import pyfiglet
from tqdm import tqdm
from rich.console import Console
from rich.live import Live
from rich.text import Text
from rich.panel import Panel
from rich.table import Table
from rich.columns import Columns
from rich.align import Align
from rich import box

# ─────────────────────────────────────────────
#  GLOBALS
# ─────────────────────────────────────────────
console = Console()
TERM_WIDTH = min(console.width, 120)
TERM_HEIGHT = console.height or 30

# Colour palette
C_GREEN   = "#00ff41"
C_DKGREEN = "#007a1f"
C_CYAN    = "#00d4ff"
C_AMBER   = "#ffb700"
C_RED     = "#ff3c3c"
C_PURPLE  = "#bf5fff"
C_WHITE   = "#e8e8e8"
C_GRAY    = "#4a4a4a"
C_PINK    = "#ff69b4"

# Matrix glyph pool — katakana + hex + latin + symbols
GLYPHS = (
    "アイウエオカキクケコサシスセソタチツテトナニヌネノ"
    "ハヒフヘホマミムメモヤユヨラリルレロワヲン"
    "0123456789ABCDEF"
    "!@#$%^&*()_+-=[]{}|;:,.<>?"
    "▓▒░█▄▀■□▪▫◆◇○●◎"
)

# ─────────────────────────────────────────────
#  ASCII ART ASSETS
# ─────────────────────────────────────────────

SKULL = r"""
        ░░░░░░░░░░░░░░░░░░░
      ░░                   ░░
    ░░   ████       ████    ░░
   ░░   ██████     ██████    ░░
   ░░  ████████   ████████   ░░
   ░░  ████████   ████████   ░░
   ░░   ██████     ██████    ░░
    ░░    ████     ████     ░░
     ░░░░░░░░░░░░░░░░░░░░░░░░
     ░░  ████████████████  ░░
     ░░  ██  ██████  ██  ░░
     ░░  ████████████████  ░░
      ░░░░░░░░░░░░░░░░░░░░░
"""

GHOST = r"""
       .-.
      (o o)    BOO.exe
      | O |    LOADING...
      |   |
      '~~~'
    .-'   '-.
   /  GHOST  \
  | TERMINAL  |
   \   v1.0  /
    '-._____-'
"""

CITY_SKYLINE = r"""
  ___  _  _  _____  ___  ___  ___  ___  _  _  _  _
 |_ _|| \| ||_   _|| __|| _ \/ __|| __|| \| || \| |
  | | | .` |  | |  | _| |   / (__ | _| | .` || .` |
 |___||_|\_|  |_|  |___||_|_\\___||___||_|\_||_|\_|
 ▐█▌  ▐█▌ ████ ▐█▌  ▐█▌    ▐█████▌  ▐█▌  ████ ▐███
 ███  ███ ████ ███  ████   █████████ ███  ████ █████
▐███▌▐███▌████▐███▌ ████  ▐█████████▐███▌ ████▐█████
"""

NEURAL_NET = r"""
   ●─────●─────●
  / \   / \   / \
 ●   ●─●   ●─●   ●   NEURAL MATRIX
  \ /   \ /   \ /     ONLINE
   ●─────●─────●
  / \   / \   / \
 ●   ●─●   ●─●   ●
"""

GHOST_LOGO = r"""
  ██████╗ ██╗  ██╗ ██████╗ ███████╗████████╗████████╗███████╗██████╗ ███╗   ███╗
 ██╔════╝ ██║  ██║██╔═══██╗██╔════╝╚══██╔══╝╚══██╔══╝██╔════╝██╔══██╗████╗ ████║
 ██║  ███╗███████║██║   ██║███████╗   ██║      ██║   █████╗  ██████╔╝██╔████╔██║
 ██║   ██║██╔══██║██║   ██║╚════██║   ██║      ██║   ██╔══╝  ██╔══██╗██║╚██╔╝██║
 ╚██████╔╝██║  ██║╚██████╔╝███████║   ██║      ██║   ███████╗██║  ██║██║ ╚═╝ ██║
  ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚══════╝   ╚═╝      ╚═╝   ╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝
"""

# ─────────────────────────────────────────────
#  DATA CACHE — populated by async fetchers
# ─────────────────────────────────────────────
data_cache = {
    "hn_stories":    [],
    "earthquakes":   [],
    "crypto":        [],
    "weather":       {},
    "launches":      [],
    "wiki_excerpts": [],
    "ip_threats":    [],
}

# ─────────────────────────────────────────────
#  ASYNC API FETCHERS
# ─────────────────────────────────────────────

async def fetch_hn(client: httpx.AsyncClient):
    """Hacker News top stories."""
    try:
        resp = await client.get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=8)
        ids = resp.json()[:15]
        stories = []
        for sid in ids[:8]:
            r = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=5)
            item = r.json()
            if item and item.get("title"):
                stories.append({
                    "title": item["title"],
                    "score": item.get("score", 0),
                    "by":    item.get("by", "anon"),
                })
        data_cache["hn_stories"] = stories
    except Exception:
        data_cache["hn_stories"] = [
            {"title": "AI achieves sentience in secret lab", "score": 9999, "by": "ghost_node"},
            {"title": "Global network anomaly detected at 03:42 UTC", "score": 8421, "by": "n0d3_r4ven"},
            {"title": "Zero-day discovered in orbital relay firmware", "score": 7100, "by": "phant0m"},
        ]

async def fetch_earthquakes(client: httpx.AsyncClient):
    """USGS real-time earthquake feed."""
    try:
        url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson"
        resp = await client.get(url, timeout=8)
        data = resp.json()
        quakes = []
        for f in data.get("features", [])[:10]:
            p = f["properties"]
            c = f["geometry"]["coordinates"]
            quakes.append({
                "mag":   p.get("mag", 0),
                "place": p.get("place", "UNKNOWN SECTOR"),
                "time":  p.get("time", 0),
                "depth": c[2] if len(c) > 2 else 0,
                "lat":   c[1] if len(c) > 1 else 0,
                "lon":   c[0],
            })
        data_cache["earthquakes"] = quakes
    except Exception:
        data_cache["earthquakes"] = [
            {"mag": 4.2, "place": "Pacific Sector — NODE-7", "depth": 12.3, "lat": 35.1, "lon": -118.4},
            {"mag": 2.8, "place": "Northern Grid — ZONE-Ω", "depth": 8.1,  "lat": 61.2, "lon": -149.9},
        ]

async def fetch_crypto(client: httpx.AsyncClient):
    """CoinGecko top coins."""
    try:
        url = ("https://api.coingecko.com/api/v3/coins/markets"
               "?vs_currency=usd&order=market_cap_desc&per_page=8&page=1")
        resp = await client.get(url, timeout=8)
        coins = []
        for c in resp.json():
            coins.append({
                "symbol": c["symbol"].upper(),
                "price":  c["current_price"],
                "change": c["price_change_percentage_24h"] or 0,
                "cap":    c["market_cap"],
            })
        data_cache["crypto"] = coins
    except Exception:
        data_cache["crypto"] = [
            {"symbol": "BTC",  "price": 67420,  "change":  2.3,  "cap": 1_320_000_000_000},
            {"symbol": "ETH",  "price": 3510,   "change": -1.1,  "cap": 421_000_000_000},
            {"symbol": "SOL",  "price": 172,    "change":  5.7,  "cap": 79_000_000_000},
            {"symbol": "XRP",  "price": 0.58,   "change":  0.4,  "cap": 31_000_000_000},
        ]

async def fetch_weather(client: httpx.AsyncClient):
    """Open-Meteo — global grid sample points."""
    try:
        coords = [
            ("SECTOR-TOKYO",    35.68, 139.69),
            ("SECTOR-LONDON",   51.50,  -0.13),
            ("SECTOR-NEWYORK",  40.71, -74.00),
            ("SECTOR-BERLIN",   52.52,  13.41),
        ]
        readings = {}
        for name, lat, lon in coords:
            url = (f"https://api.open-meteo.com/v1/forecast"
                   f"?latitude={lat}&longitude={lon}"
                   f"&current=temperature_2m,wind_speed_10m,weather_code"
                   f"&wind_speed_unit=ms")
            r = await client.get(url, timeout=8)
            d = r.json().get("current", {})
            readings[name] = {
                "temp":  d.get("temperature_2m", 0),
                "wind":  d.get("wind_speed_10m", 0),
                "code":  d.get("weather_code", 0),
            }
        data_cache["weather"] = readings
    except Exception:
        data_cache["weather"] = {
            "SECTOR-TOKYO":   {"temp": 22.4, "wind": 4.2, "code": 3},
            "SECTOR-LONDON":  {"temp": 11.1, "wind": 8.7, "code": 61},
            "SECTOR-NEWYORK": {"temp": 18.9, "wind": 5.3, "code": 0},
            "SECTOR-BERLIN":  {"temp": 15.2, "wind": 6.1, "code": 2},
        }

async def fetch_launches(client: httpx.AsyncClient):
    """SpaceDevs — upcoming rocket launches."""
    try:
        url = "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=5&format=json"
        resp = await client.get(url, timeout=10)
        launches = []
        for item in resp.json().get("results", []):
            launches.append({
                "name":    item.get("name", "CLASSIFIED"),
                "agency":  item.get("launch_service_provider", {}).get("abbrev", "UNKN"),
                "net":     item.get("net", ""),
                "status":  item.get("status", {}).get("abbrev", "?"),
                "pad":     item.get("pad", {}).get("location", {}).get("name", "REDACTED"),
            })
        data_cache["launches"] = launches
    except Exception:
        data_cache["launches"] = [
            {"name": "CLASSIFIED PAYLOAD — GEO-SYNC", "agency": "UNKN", "net": "2025-06-15T04:00:00Z", "status": "GO",  "pad": "SECTOR-7G"},
            {"name": "STARLINK BATCH-ΩΩ",              "agency": "SPX",  "net": "2025-06-18T12:30:00Z", "status": "GO",  "pad": "LC-39A"},
        ]

async def fetch_wiki(client: httpx.AsyncClient):
    """Wikipedia random article excerpts — feeds the glitch rain."""
    try:
        excerpts = []
        for _ in range(6):
            url = "https://en.wikipedia.org/api/rest_v1/page/random/summary"
            r = await client.get(url, timeout=6)
            data = r.json()
            title   = data.get("title", "")
            extract = data.get("extract", "")[:200]
            if title:
                excerpts.append(f"[{title.upper()}] {extract}")
        data_cache["wiki_excerpts"] = excerpts
    except Exception:
        data_cache["wiki_excerpts"] = [
            "[MEMEX-ALPHA] Encrypted reference node. Data integrity compromised. Sector unknown.",
            "[VOID-PROTOCOL] Fragment recovered from corrupted archive. Classification: BURN.",
            "[GHOST-NODE-7] Neural pattern detected. Origin: pre-collapse net. Timestamp: NULL.",
        ]

async def fetch_all_data():
    """Fetch everything concurrently."""
    async with httpx.AsyncClient(
        headers={"User-Agent": "GHOSTTERM/1.0"},
        follow_redirects=True,
    ) as client:
        await asyncio.gather(
            fetch_hn(client),
            fetch_earthquakes(client),
            fetch_crypto(client),
            fetch_weather(client),
            fetch_launches(client),
            fetch_wiki(client),
            return_exceptions=True,
        )

# ─────────────────────────────────────────────
#  TEXT TRANSFORMATION — recontextualise data
# ─────────────────────────────────────────────

def glitch_text(text: str, intensity: float = 0.1) -> str:
    """Randomly corrupt characters in a string."""
    result = []
    for ch in text:
        if random.random() < intensity:
            result.append(random.choice("█▓▒░▪◆⚡∅∞≠≡"))
        else:
            result.append(ch)
    return "".join(result)

def hn_to_intercept(story: dict) -> str:
    prefixes = [
        "INTERCEPTED COMMS",
        "NODE BROADCAST",
        "DARK-NET SIGNAL",
        "ENCRYPTED RELAY",
        "GHOST CHANNEL",
        "UPLINK FRAGMENT",
    ]
    return f"[{random.choice(prefixes)} #{random.randint(1000,9999)}] {story['title']} — PRIORITY:{story['score']}"

def quake_to_alert(q: dict) -> str:
    mag = q["mag"]
    if mag >= 5.0:
        threat = "CRITICAL"
        color  = C_RED
    elif mag >= 3.5:
        threat = "ELEVATED"
        color  = C_AMBER
    else:
        threat = "NOMINAL"
        color  = C_GREEN
    return (f"SEISMIC EVENT Mw{mag:.1f} — {q['place'].upper()} "
            f"| DEPTH:{q['depth']:.1f}km | STATUS:{threat}")

def weather_code_to_str(code: int) -> str:
    if code == 0:               return "CLEAR — OPTIMAL VISIBILITY"
    elif code <= 3:             return "PARTIAL CLOUD COVER"
    elif code <= 48:            return "ATMOSPHERIC DIFFUSION"
    elif code <= 67:            return "PRECIPITATION DETECTED"
    elif code <= 77:            return "CRYSTALLINE INTERFERENCE"
    elif code <= 82:            return "HEAVY PRECIP — DRONE GROUNDED"
    else:                       return "STORM CONDITIONS — ALERT"

def crypto_ticker_line(coin: dict) -> str:
    sign  = "▲" if coin["change"] >= 0 else "▼"
    color = C_GREEN if coin["change"] >= 0 else C_RED
    price_str = f"${coin['price']:,.2f}" if coin["price"] > 1 else f"${coin['price']:.4f}"
    return f"[DARKMARKET/{coin['symbol']}] {price_str} {sign}{abs(coin['change']):.1f}%"

# ─────────────────────────────────────────────
#  MATRIX RAIN RENDERER
# ─────────────────────────────────────────────

class MatrixRain:
    def __init__(self, width: int, height: int):
        self.w = width
        self.h = height
        self.cols    = [random.randint(0, height) for _ in range(width)]
        self.speeds  = [random.uniform(0.3, 1.0)  for _ in range(width)]
        self.timers  = [random.uniform(0, height)  for _ in range(width)]

    def render_frame(self, inject_text: Optional[str] = None) -> Text:
        grid = [[" "] * self.w for _ in range(self.h)]

        for col_idx in range(self.w):
            self.timers[col_idx] += self.speeds[col_idx]
            if self.timers[col_idx] >= self.h:
                self.timers[col_idx] = 0
                self.cols[col_idx]   = random.randint(3, 8)

            head = int(self.timers[col_idx])
            tail_len = self.cols[col_idx]
            for row in range(max(0, head - tail_len), min(self.h, head + 1)):
                if 0 <= row < self.h and 0 <= col_idx < self.w:
                    grid[row][col_idx] = random.choice(GLYPHS)

        # Inject real-data text horizontally across a random row
        if inject_text and self.h > 4:
            row = random.randint(1, self.h - 2)
            txt = f" {inject_text[:self.w - 4]} "
            for i, ch in enumerate(txt):
                if i < self.w:
                    grid[row][i] = ch

        text = Text()
        for r, row in enumerate(grid):
            for c_idx, glyph in enumerate(row):
                col = c_idx % self.w
                head_dist = abs(self.timers[col] - r)
                if glyph == " ":
                    text.append(" ")
                elif head_dist < 1:
                    text.append(glyph, style=f"bold {C_WHITE}")
                elif head_dist < 3:
                    text.append(glyph, style=f"bold {C_GREEN}")
                elif head_dist < 6:
                    text.append(glyph, style=f"{C_DKGREEN}")
                else:
                    text.append(glyph, style=f"dim {C_DKGREEN}")
            text.append("\n")
        return text

# ─────────────────────────────────────────────
#  BOOT SEQUENCE
# ─────────────────────────────────────────────

def boot_sequence():
    os.system("cls" if os.name == "nt" else "clear")
    console.print()

    # Logo
    logo_lines = GHOST_LOGO.strip("\n").split("\n")
    for line in logo_lines:
        console.print(f"[bold {C_GREEN}]{line}[/]")
    console.print()
    time.sleep(0.4)

    # Tagline
    console.print(Align.center(
        f"[{C_CYAN}][ GHOST TERMINAL v1.0 — NEURAL UPLINK ACTIVE — {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} ][/]"
    ))
    console.print()
    time.sleep(0.3)

    # BIOS-style init
    bios_lines = [
        ("BIOS v4.2.0-GHOST      CPU: NEURAL-X 256-CORE @ 9.6GHz",  C_GRAY),
        ("RAM: 2048 ZB ΩDDR7     GPU: HOLOGRAPHIC-RTX ΩMEGA",        C_GRAY),
        ("DISK: QUANTUM-SSD 1 YB NET: DARKFIBER 100 Tb/s",           C_GRAY),
        ("",                                                           C_GRAY),
        ("Initializing kernel...                   [OK]",             C_GREEN),
        ("Loading ghost_daemon.ko...               [OK]",             C_GREEN),
        ("Mounting encrypted volumes...            [OK]",             C_GREEN),
        ("Connecting to dark-net relay nodes...    [OK]",             C_CYAN),
        ("Authenticating uplink identity...        [OK]",             C_CYAN),
        ("Bypassing subnet firewall...             [OK]",             C_AMBER),
        ("Injecting neural bridge protocol...      [OK]",             C_AMBER),
        ("Calibrating matrix render engine...      [OK]",             C_PURPLE),
        ("",                                                           C_GRAY),
    ]
    for line, color in bios_lines:
        console.print(f"  [{color}]{line}[/]")
        time.sleep(random.uniform(0.05, 0.15))

    # tqdm progress bars
    fake_tasks = [
        ("Decrypting payload cache",       C_GREEN),
        ("Establishing ghost channels",    C_CYAN),
        ("Loading API intercept modules",  C_AMBER),
        ("Calibrating seismic sensors",    C_PURPLE),
        ("Syncing dark market feeds",      C_RED),
        ("Warming neural pattern engine",  C_GREEN),
    ]
    console.print()
    for task, color in fake_tasks:
        bar_format = (
            f"  [{color}]{{l_bar}}[/][{C_DKGREEN}]{{bar}}[/]"
            f"[{color}]{{r_bar}}[/]"
        )
        steps = random.randint(25, 50)
        with tqdm(
            total=steps,
            desc=f"  [{task:<38}]",
            bar_format="{desc} {bar} {percentage:3.0f}%",
            ncols=TERM_WIDTH - 4,
            colour="green",
            leave=True,
        ) as pbar:
            for _ in range(steps):
                time.sleep(random.uniform(0.01, 0.06))
                pbar.update(1)

    console.print()
    console.print(f"  [bold {C_GREEN}]ALL SYSTEMS NOMINAL — GHOST NET ONLINE[/]")
    console.print(f"  [{C_CYAN}]Fetching live data feeds...[/]")
    console.print()
    time.sleep(0.5)

# ─────────────────────────────────────────────
#  MODE SCREENS
# ─────────────────────────────────────────────

def show_ascii_art(art_str: str, color: str, title: str = ""):
    panel = Panel(
        Align.center(f"[bold {color}]{art_str}[/]"),
        title=f"[bold {color}]{title}[/]" if title else "",
        border_style=color,
        padding=(0, 2),
    )
    console.print(panel)

def mode_surveillance():
    """Split-pane: threats left, seismic + weather right."""
    os.system("cls" if os.name == "nt" else "clear")
    show_ascii_art(SKULL, C_RED, "☠  SURVEILLANCE MODE — ALL CHANNELS OPEN  ☠")
    time.sleep(0.5)

    # Build left column: HN intercepts + crypto
    left = Table(box=box.SIMPLE, show_header=False, padding=(0, 1), expand=True)
    left.add_column("data", style=C_GREEN, no_wrap=True)

    left.add_row(f"[bold {C_AMBER}]▓▓ INTERCEPTED TRANSMISSIONS ▓▓[/]")
    for story in data_cache["hn_stories"][:5]:
        line = hn_to_intercept(story)
        left.add_row(f"[{C_GREEN}]{glitch_text(line, 0.02)}[/]")
    left.add_row("")
    left.add_row(f"[bold {C_PURPLE}]▓▓ DARK MARKET ASSET FEEDS ▓▓[/]")
    for coin in data_cache["crypto"][:5]:
        line = crypto_ticker_line(coin)
        color = C_GREEN if coin["change"] >= 0 else C_RED
        left.add_row(f"[{color}]{line}[/]")

    # Build right column: seismic + weather
    right = Table(box=box.SIMPLE, show_header=False, padding=(0, 1), expand=True)
    right.add_column("data", style=C_CYAN, no_wrap=True)

    right.add_row(f"[bold {C_RED}]▓▓ SEISMIC DISTURBANCE LOG ▓▓[/]")
    quakes = data_cache["earthquakes"] or [{"mag": 0.0, "place": "NO EVENTS", "depth": 0}]
    for q in quakes[:5]:
        line  = quake_to_alert(q)
        color = C_RED if q["mag"] >= 5.0 else (C_AMBER if q["mag"] >= 3.5 else C_GREEN)
        right.add_row(f"[{color}]{line}[/]")
    right.add_row("")
    right.add_row(f"[bold {C_CYAN}]▓▓ ATMOSPHERIC SENSOR GRID ▓▓[/]")
    for sector, w in data_cache["weather"].items():
        status = weather_code_to_str(w["code"])
        right.add_row(f"[{C_CYAN}]{sector}  T:{w['temp']}°C  W:{w['wind']}m/s  [{status}][/]")

    cols = Columns([left, right], equal=True, expand=True)
    console.print(cols)
    input(f"\n[{C_GRAY}]  Press ENTER to continue...[/]")

def mode_reaper():
    """Full skull + scrolling HN / crypto storm."""
    os.system("cls" if os.name == "nt" else "clear")
    show_ascii_art(SKULL, C_RED, "💀  REAPER MODE — DEATH FEED ACTIVE  💀")
    time.sleep(0.3)

    all_lines = []
    for story in data_cache["hn_stories"]:
        all_lines.append((hn_to_intercept(story), C_GREEN))
    for coin in data_cache["crypto"]:
        all_lines.append((crypto_ticker_line(coin), C_GREEN if coin["change"] >= 0 else C_RED))
    for excerpt in data_cache["wiki_excerpts"]:
        all_lines.append((glitch_text(excerpt[:100], 0.05), C_PURPLE))
    for q in data_cache["earthquakes"][:5]:
        all_lines.append((quake_to_alert(q), C_AMBER))

    random.shuffle(all_lines)
    console.print(f"\n[bold {C_RED}]  ╔══ DEATH FEED — LIVE DATA INTERCEPT ══╗[/]")
    for line, color in all_lines:
        time.sleep(random.uniform(0.06, 0.18))
        prefix = random.choice(["▶", "►", "◉", "⚡", "⊗", "▸"])
        ts = datetime.now().strftime("%H:%M:%S.%f")[:12]
        console.print(f"  [{C_GRAY}]{ts}[/] [{color}]{prefix} {line}[/]")
    console.print(f"\n[bold {C_RED}]  ╚══ END FEED ══╝[/]")
    input(f"\n[{C_GRAY}]  Press ENTER to continue...[/]")

def mode_matrix():
    """Matrix rain with injected live data."""
    os.system("cls" if os.name == "nt" else "clear")
    h = max(20, TERM_HEIGHT - 4)
    w = TERM_WIDTH
    rain = MatrixRain(w, h)

    # Build injection queue from all live data
    inject_pool = []
    for story in data_cache["hn_stories"][:6]:
        inject_pool.append(hn_to_intercept(story))
    for coin in data_cache["crypto"][:4]:
        inject_pool.append(crypto_ticker_line(coin))
    for q in data_cache["earthquakes"][:3]:
        inject_pool.append(quake_to_alert(q))
    for excerpt in data_cache["wiki_excerpts"][:3]:
        inject_pool.append(glitch_text(excerpt[:80], 0.08))
    if not inject_pool:
        inject_pool = ["GHOST NET ACTIVE", "ALL NODES ONLINE", "MATRIX RAIN ENGAGED"]
    random.shuffle(inject_pool)

    inject_idx   = 0
    inject_timer = 0
    INJECT_EVERY = 8

    console.print(f"[bold {C_GREEN}]  MATRIX RAIN — LIVE FEED INJECTION ACTIVE   [dim]Press Ctrl+C to exit[/][/]")
    console.print()

    try:
        with Live(refresh_per_second=12, console=console, transient=True) as live:
            for frame_num in range(600):
                inject = None
                if inject_timer >= INJECT_EVERY:
                    inject = inject_pool[inject_idx % len(inject_pool)]
                    inject_idx  += 1
                    inject_timer = 0
                inject_timer += 1

                frame = rain.render_frame(inject_text=inject)
                live.update(frame)
                time.sleep(0.07)
    except KeyboardInterrupt:
        pass

def mode_launch_watch():
    """Rocket launch countdown + seismic sidebar."""
    os.system("cls" if os.name == "nt" else "clear")
    show_ascii_art(NEURAL_NET, C_CYAN, "🚀  LAUNCH WATCH — ORBITAL UPLINK  🚀")

    console.print(f"\n[bold {C_AMBER}]  ╔══ UPCOMING LAUNCH MANIFEST ══╗[/]\n")
    launches = data_cache["launches"]
    if not launches:
        console.print(f"  [{C_RED}]NO LAUNCH DATA AVAILABLE — RELAY OFFLINE[/]")
    for i, lnch in enumerate(launches[:5], 1):
        status_color = C_GREEN if lnch["status"] in ("Go", "GO", "TBC") else C_AMBER
        net_str = lnch["net"][:19].replace("T", " ").replace("Z", " UTC") if lnch["net"] else "T-UNKNOWN"

        console.print(f"  [{C_CYAN}][{i:02d}][/] [{C_WHITE}]{lnch['name'][:55]}[/]")
        console.print(f"       [{C_GRAY}]Agency:[/] [{C_AMBER}]{lnch['agency']:<8}[/]  "
                      f"[{C_GRAY}]T-0:[/] [{C_GREEN}]{net_str}[/]  "
                      f"[{C_GRAY}]Status:[/] [{status_color}]{lnch['status']}[/]")
        console.print(f"       [{C_GRAY}]Pad: {lnch['pad'][:50]}[/]")
        console.print()

    # Animated countdown to next launch
    if launches and launches[0]["net"]:
        try:
            net = launches[0]["net"]
            launch_dt = datetime.fromisoformat(net.replace("Z", "+00:00"))
            now       = datetime.now(timezone.utc)
            delta     = (launch_dt - now).total_seconds()
            if delta > 0:
                console.print(f"  [bold {C_RED}]▶ COUNTDOWN TO NEXT LAUNCH: {launches[0]['name'][:40]}[/]")
                steps = min(40, int(delta))
                with tqdm(
                    total=int(delta),
                    desc="  [T-MINUS]",
                    bar_format=f"  {{desc}} [bold {C_RED}]{{bar}}[/] {{remaining}}s",
                    ncols=TERM_WIDTH - 4,
                    colour="red",
                    leave=True,
                ) as pbar:
                    for _ in range(steps):
                        time.sleep(0.05)
                        pbar.update(int(delta / steps))
        except Exception:
            pass

    console.print(f"\n[bold {C_AMBER}]  ╔══ SEISMIC CLEARANCE CHECKS ══╗[/]")
    for q in data_cache["earthquakes"][:5]:
        color = C_RED if q["mag"] >= 5.0 else (C_AMBER if q["mag"] >= 3.5 else C_GREEN)
        console.print(f"  [{color}]{quake_to_alert(q)}[/]")

    input(f"\n[{C_GRAY}]  Press ENTER to continue...[/]")

def mode_ghost():
    """Full ghost/wiki glitch mode — corrupted data rain."""
    os.system("cls" if os.name == "nt" else "clear")
    show_ascii_art(GHOST, C_PURPLE, "👁  GHOST MODE — CORRUPTED ARCHIVE RECOVERY  👁")
    show_ascii_art(CITY_SKYLINE, C_CYAN)

    console.print(f"\n[bold {C_PURPLE}]  ╔══ CORRUPTED ARCHIVE FRAGMENTS — WIKI RECOVER ══╗[/]\n")
    for excerpt in data_cache["wiki_excerpts"]:
        glitched = glitch_text(excerpt[:120], 0.06)
        time.sleep(0.3)
        console.print(f"  [{C_PURPLE}]░ {glitched}[/]")

    console.print(f"\n[bold {C_CYAN}]  ╔══ GHOST NODE TRANSMISSIONS ══╗[/]\n")
    for story in data_cache["hn_stories"][:6]:
        time.sleep(0.15)
        line = hn_to_intercept(story)
        console.print(f"  [{C_CYAN}]{glitch_text(line, 0.03)}[/]")

    input(f"\n[{C_GRAY}]  Press ENTER to continue...[/]")

# ─────────────────────────────────────────────
#  MAIN MENU
# ─────────────────────────────────────────────

MENU_ART = r"""
  ┌─────────────────────────────────────────┐
  │  [1] 👁  SURVEILLANCE MODE              │
  │  [2] 💀  REAPER MODE — DEATH FEED       │
  │  [3] 🌐  MATRIX RAIN — LIVE INJECT      │
  │  [4] 🚀  LAUNCH WATCH                   │
  │  [5] 👻  GHOST MODE — CORRUPTED DATA    │
  │  [0] ⛔  DISCONNECT & EXIT              │
  └─────────────────────────────────────────┘
"""

def main_menu():
    while True:
        os.system("cls" if os.name == "nt" else "clear")
        console.print(f"[bold {C_GREEN}]{GHOST_LOGO}[/]")
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        console.print(Align.center(f"[{C_CYAN}]CONNECTED · {ts} · DATA FEEDS LIVE[/]"))
        console.print()
        console.print(f"[bold {C_GREEN}]{MENU_ART}[/]")
        console.print()

        choice = console.input(f"  [{C_AMBER}]GHOSTTERM:[/] [{C_WHITE}]> [/]").strip()

        if choice == "1":
            mode_surveillance()
        elif choice == "2":
            mode_reaper()
        elif choice == "3":
            mode_matrix()
        elif choice == "4":
            mode_launch_watch()
        elif choice == "5":
            mode_ghost()
        elif choice == "0":
            os.system("cls" if os.name == "nt" else "clear")
            console.print(f"\n[bold {C_RED}]{SKULL}[/]")
            console.print(Align.center(f"[bold {C_RED}]CONNECTION TERMINATED — GHOST NET OFFLINE[/]"))
            console.print(Align.center(f"[{C_GRAY}]Erasing footprints... OK[/]"))
            console.print()
            time.sleep(1.2)
            sys.exit(0)
        else:
            console.print(f"  [{C_RED}]INVALID NODE — try again[/]")
            time.sleep(0.8)

# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────

def main():
    # 1. Boot animation
    boot_sequence()

    # 2. Fetch all live data (runs sync wrapper around async)
    console.print(f"  [{C_CYAN}]⟳ Pulling live feeds from ghost nodes...[/]")
    with tqdm(
        total=6,
        desc="  [Connecting to API relays]",
        bar_format="{desc} {bar} {n_fmt}/{total_fmt}",
        ncols=TERM_WIDTH - 4,
        colour="cyan",
        leave=True,
    ) as pbar:
        # Run async in thread to allow tqdm to update
        result_event = threading.Event()
        def run_async():
            asyncio.run(fetch_all_data())
            result_event.set()
        t = threading.Thread(target=run_async, daemon=True)
        t.start()
        while not result_event.is_set():
            time.sleep(0.4)
            if pbar.n < 5:
                pbar.update(1)
        pbar.update(6 - pbar.n)

    console.print(f"\n  [bold {C_GREEN}]ALL FEEDS ACQUIRED — ENTERING GHOST NET[/]\n")
    time.sleep(0.8)

    # 3. Main menu loop
    main_menu()

if __name__ == "__main__":
    main()