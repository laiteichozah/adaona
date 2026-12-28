#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
#     ▄▀█ █▀▄ ▄▀█ █▀█ █▄ █ ▄▀█
#     █▀█ █▄▀ █▀█ █▄█ █ ▀█ █▀█
#
#     Adaona — a friendly video & audio downloader, powered by yt-dlp
#     Copyright (c) 2026 Laitei · https://laitei.dev
#     SPDX-License-Identifier: MIT  (full text in LICENSE_TEXT below, or run: python adaona.py --license)
#
"""
Adaona — interactive video / audio downloader built on yt-dlp
==============================================================

Run it, paste a link, choose Video or Audio, pick a format. Repeat.

    adaona                          start Adaona (after pip install adaona)
    python adaona.py                start Adaona from the standalone script
    python adaona.py URL            start and download URL right away
    python adaona.py --version      show the version
    python adaona.py --license      show the MIT license
    python adaona.py --setup-termux Android: add the `adaona` command + share menu

Requirements
  * Python 3.10+
  * yt-dlp   ->  pip install -U "yt-dlp[default]"   (the script offers to install it)
  * ffmpeg   ->  needed to merge HD video + audio and to convert audio
                 Windows: winget install ffmpeg      macOS: brew install ffmpeg
                 Debian/Ubuntu: sudo apt install ffmpeg   Termux: pkg install ffmpeg
  * Deno or Node.js (recommended for YouTube, otherwise fewer formats may show)

Android (Termux)
  1. Install Termux from F-Droid or GitHub (the Play Store build is outdated).
  2. pkg update && pkg install python ffmpeg nodejs
  3. python adaona.py   -> allow storage access when asked
  Optional: install the Termux:API app + `pkg install termux-api` for clipboard
  paste, download notifications and instant Gallery/Music visibility.
  Run --setup-termux (or press t) to share links from YouTube/Facebook/TikTok
  straight into Adaona and to start it by typing `adaona`.

Commands at the URL prompt
  q / e  quit            s  settings          h  history
  n      network test    u  update yt-dlp     a  about
  p      paste link      t  Termux setup      ?  help
  - Paste several links separated by spaces to download them one after another.
  - Type words instead of a link to search YouTube.
"""

from __future__ import annotations

# ─────────────────────────── about Adaona ───────────────────────────
APP_NAME = "Adaona"
APP_VERSION = "1.1.0"
APP_TAGLINE = "Video & audio downloader · powered by yt-dlp"
AUTHOR = "Laitei"
DONATION_URL = "https://buymeacoffee.com/laitei"
REPOSITORY = "https://github.com/laiteichozah/adaona"
ISSUES = REPOSITORY + "/issues"
README = REPOSITORY + "#readme"
WEBSITE = "https://laitei.dev"
COPYRIGHT = f"Copyright (c) 2026 {AUTHOR}"

__title__ = APP_NAME
__version__ = APP_VERSION
__author__ = AUTHOR
__license__ = "MIT"
__copyright__ = COPYRIGHT

LICENSE_TEXT = f"""MIT License

{COPYRIGHT} ({WEBSITE})

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

LOGO = ("▄▀█ █▀▄ ▄▀█ █▀█ █▄ █ ▄▀█",
        "█▀█ █▄▀ █▀█ █▄█ █ ▀█ █▀█")

import csv
import datetime as dt
import importlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# ─────────────────────────── terminal setup ───────────────────────────
def _setup_terminal() -> None:
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if os.name == "nt":
        os.system("")  # turns on ANSI colours in Windows 10+ consoles

IS_TTY = sys.stdout.isatty()


class C:
    RED = "\033[91m"; GREEN = "\033[92m"; YELLOW = "\033[93m"; BLUE = "\033[94m"
    MAGENTA = "\033[95m"; CYAN = "\033[96m"; BOLD = "\033[1m"; DIM = "\033[2m"; END = "\033[0m"


if not IS_TTY or os.environ.get("NO_COLOR"):
    for _n in ("RED", "GREEN", "YELLOW", "BLUE", "MAGENTA", "CYAN", "BOLD", "DIM", "END"):
        setattr(C, _n, "")

CLEAR_LINE = "\r\033[K" if IS_TTY else "\n"

# Android / Termux detection
IS_TERMUX = "com.termux" in os.environ.get("PREFIX", "") or "TERMUX_VERSION" in os.environ
ANDROID_DOWNLOAD = Path("/storage/emulated/0/Download")


def term_width() -> int:
    return shutil.get_terminal_size((80, 24)).columns


def narrow() -> bool:
    """True on phone-sized screens (Termux in portrait is usually 40–60 columns)."""
    return term_width() < 72


def note(msg): print(f"{C.CYAN}ℹ {msg}{C.END}")
def good(msg): print(f"{C.GREEN}✔ {msg}{C.END}")
def warn(msg): print(f"{C.YELLOW}⚠ {msg}{C.END}")
def bad(msg): print(f"{C.RED}✖ {msg}{C.END}")
def rule(): print(f"{C.DIM}{'─' * max(20, min(64, term_width() - 1))}{C.END}")


# Cyan → violet → pink gradient (256-colour), used for the logo and accents
GRADIENT = (51, 45, 39, 33, 63, 99, 135, 171, 207, 213)
USE_256 = bool(C.END) and os.environ.get("TERM") != "linux"


def gradient(text: str, bold: bool = True) -> str:
    """Colour each visible character along the gradient (falls back to magenta)."""
    if not C.END:
        return text
    if not USE_256:
        return f"{C.BOLD if bold else ''}{C.MAGENTA}{text}{C.END}"
    width = max(len(text) - 1, 1)
    out = [C.BOLD if bold else ""]
    for i, ch in enumerate(text):
        if ch == " ":
            out.append(ch)
            continue
        code = GRADIENT[round(i / width * (len(GRADIENT) - 1))]
        out.append(f"\033[38;5;{code}m{ch}")
    out.append(C.END)
    return "".join(out)


def set_window_title(title: str) -> None:
    if not IS_TTY:
        return
    if os.name == "nt":
        os.system(f"title {title}")
    else:
        sys.stdout.write(f"\033]0;{title}\007")
        sys.stdout.flush()


def support_qr() -> list[str]:
    """Generate a local QR code containing the public donation URL only."""
    if not IS_TTY or os.environ.get("ADAONA_SUPPORT_QR", "").lower() in {"0", "false", "no", "off"}:
        return []
    try:
        import qrcode
        qr = qrcode.QRCode(border=4, error_correction=qrcode.constants.ERROR_CORRECT_L)
        qr.add_data(DONATION_URL)
        qr.make(fit=True)
        output = io.StringIO()
        qr.print_ascii(out=output, tty=False, invert=True)
        lines = output.getvalue().splitlines()
        return lines if max(map(len, lines), default=0) <= term_width() else []
    except (ImportError, UnicodeError):
        return []


def show_resources() -> None:
    print(f"   Developed by {AUTHOR}: {WEBSITE}")
    print(f"   Repository: {REPOSITORY}")
    print(f"   Report an issue: {ISSUES}")
    print(f"   Documentation: {README}")
    print(f"   Optional support: {DONATION_URL}")


def banner() -> None:
    print()
    print("   " + gradient(LOGO[0]))
    print("   " + gradient(LOGO[1]) + f"   {C.DIM}v{APP_VERSION}{C.END}")
    site = WEBSITE.removeprefix("https://")
    if narrow():
        print(f"   {C.BOLD}Video & audio downloader{C.END}")
        print(f"   {C.DIM}powered by yt-dlp · MIT License{C.END}")
        print(f"   {C.DIM}© 2026 {AUTHOR} · {site}{C.END}")
    else:
        print(f"   {C.BOLD}{APP_TAGLINE}{C.END}")
        print(f"   {C.DIM}© 2026 {AUTHOR} · {site} · MIT License{C.END}")
    show_resources()
    if qr_lines := support_qr():
        print("\n".join("  " + line for line in qr_lines))


def show_about() -> None:
    print()
    if term_width() < 58:   # phone screen: no frame, just the facts
        print("  " + gradient(LOGO[0]))
        print("  " + gradient(LOGO[1]))
        for k, v in (("Version", APP_VERSION), ("Author", AUTHOR), ("Website", WEBSITE.removeprefix("https://")),
                     ("License", "MIT"), ("Engine", f"yt-dlp {ytdlp_version()}")):
            print(f"  {C.CYAN}{k:<9}{C.END}{v}")
        print(f"  {C.DIM}{COPYRIGHT}.\n  Run with --license for the full text.{C.END}")
        show_resources()
        return
    print(f"   {C.DIM}╭{'─' * 50}╮{C.END}")
    print(f"   {C.DIM}│{C.END}  " + gradient(LOGO[0]) + " " * 24 + f"{C.DIM}│{C.END}")
    print(f"   {C.DIM}│{C.END}  " + gradient(LOGO[1]) + " " * 24 + f"{C.DIM}│{C.END}")
    rows = [
        ("", ""),
        ("Version", APP_VERSION),
        ("Author", AUTHOR),
        ("Website", WEBSITE.removeprefix("https://")),
        ("License", "MIT — free to use, change and share"),
        ("Engine", f"yt-dlp {ytdlp_version()}"),
    ]
    for k, v in rows:
        pad = 48 - len(f"{k:<9}{v}")
        print(f"   {C.DIM}│{C.END}  {C.CYAN}{k:<9}{C.END}{v}{' ' * max(pad, 0)}{C.DIM}│{C.END}")
    print(f"   {C.DIM}╰{'─' * 50}╯{C.END}")
    print(f"   {C.DIM}{COPYRIGHT}. Run with --license for the full text.{C.END}")
    show_resources()


def goodbye() -> None:
    print(f"\n   Thanks for using {gradient(APP_NAME)} 💜  {C.DIM}{WEBSITE.removeprefix('https://')}{C.END}\n")


# ─────────────────────────── settings & files ───────────────────────────
APP_DIR = Path.home() / ".adaona"
CONFIG_FILE = APP_DIR / "config.json"
HISTORY_FILE = APP_DIR / "history.csv"
ERROR_LOG = APP_DIR / "errors.log"

def default_download_dir() -> str:
    if IS_TERMUX:   # the phone's normal Download folder, visible to other apps
        return str(ANDROID_DOWNLOAD / APP_NAME)
    return str(Path.home() / "Downloads" / APP_NAME)


DEFAULTS = {
    "download_dir": default_download_dir(),
    "cookies_browser": "",   # chrome, firefox, edge, brave ... ("" = off)
    "cookies_file": "",      # path to a cookies.txt export (works on Android too)
    "notify": True,          # Android: notification when a download finishes
    "proxy": "",             # e.g. socks5://127.0.0.1:1080
    "rate_limit": "",        # e.g. 500K, 2M
    "embed_extras": True,    # embed thumbnail + metadata + chapters
    "ffmpeg_location": "",   # "" = find automatically
    "max_retries": 3,        # whole-download retries on network errors
}

BROWSERS = ("chrome", "firefox", "edge", "brave", "opera", "vivaldi", "safari", "chromium", "whale")
SITE_OVERRIDES: set[str] = set()   # hosts the user chose to "try anyway"
yt_dlp = None                      # module, loaded in main()
HAS_MUTAGEN = importlib.util.find_spec("mutagen") is not None


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError) as e:
        warn(f"Couldn't read settings ({e}); using defaults.")
    return cfg


def save_config(cfg: dict) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except OSError as e:
        warn(f"Couldn't save settings: {e}")


def log_error(url: str, msg: str) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        with ERROR_LOG.open("a", encoding="utf-8") as f:
            f.write(f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {url}\n{msg}\n\n")
    except OSError:
        pass


def add_history(title: str, url: str, kind: str, files: list[str]) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        new = not HISTORY_FILE.exists()
        with HISTORY_FILE.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "title", "kind", "url", "files"])
            w.writerow([f"{dt.datetime.now():%Y-%m-%d %H:%M}", title, kind, url, " | ".join(files)])
    except OSError:
        pass


def show_history(n: int = 15) -> None:
    try:
        with HISTORY_FILE.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    except FileNotFoundError:
        note("No downloads yet.")
        return
    if not rows:
        note("No downloads yet.")
        return
    print(f"\n{C.BOLD}Last {min(n, len(rows))} downloads{C.END}")
    for r in rows[-n:]:
        print(f"  {C.DIM}{r['time']}{C.END}  {r['kind'][:22]:<22} {r['title'][:50]}")
    note(f"Full list: {HISTORY_FILE}")


# ─────────────────────────── input helpers ───────────────────────────
def ask(prompt: str, default: str = "") -> str:
    shown = f" [{default}]" if default else ""
    ans = input(f"{C.BOLD}{prompt}{shown}: {C.END}").strip()
    return ans or default


def ask_yes_no(prompt: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        a = input(f"{C.BOLD}{prompt} [{hint}]: {C.END}").strip().lower()
        if not a:
            return default
        if a in ("y", "yes"):
            return True
        if a in ("n", "no"):
            return False
        warn("Please answer y or n.")


def menu(title: str, options: list[tuple[str, str]], default: str | None = None) -> str:
    print(f"\n{C.BOLD}{title}{C.END}")
    for key, label in options:
        mark = f" {C.DIM}(default){C.END}" if key == default else ""
        print(f"  {C.CYAN}{key:>2}{C.END}) {label}{mark}")
    keys = {k.lower() for k, _ in options}
    while True:
        a = input(f"{C.BOLD}Choose: {C.END}").strip().lower()
        if not a and default is not None:
            return default
        if a in keys:
            return a
        warn("Invalid choice, try again.")


# ─────────────────────────── formatting helpers ───────────────────────────
def human_size(n) -> str:
    if not n:
        return "?"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}PB"


def fmt_duration(sec) -> str:
    if sec is None:
        return "?"
    sec = int(sec)
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


CODEC_NAMES = {"avc1": "h264", "avc3": "h264", "mp4a": "aac", "vp09": "vp9", "av01": "av1", "hev1": "h265", "hvc1": "h265"}


def short_codec(c) -> str:
    if not c:
        return "?"
    base = str(c).split(".")[0]
    return CODEC_NAMES.get(base, base)[:7]


def est_bytes(f: dict | None, duration) -> int | None:
    if not f:
        return None
    s = f.get("filesize") or f.get("filesize_approx")
    if s:
        return int(s)
    if f.get("tbr") and duration:
        return int(f["tbr"] * 1000 / 8 * duration)
    return None


def size_label(f: dict, duration) -> str:
    if f.get("filesize"):
        return human_size(f["filesize"])
    s = est_bytes(f, duration)
    return f"~{human_size(s)}" if s else "?"


def is_storyboard(f): return f.get("ext") == "mhtml" or "storyboard" in (f.get("format_note") or "").lower()
def is_audio_only(f): return f.get("vcodec") == "none" and f.get("acodec") != "none"
def has_audio(f): return f.get("acodec") != "none"


def has_video(f):
    return (f.get("vcodec") != "none" and f.get("resolution") != "audio only"
            and not is_storyboard(f) and not is_audio_only(f))


# ─────────────────────────── environment checks ───────────────────────────
def check_python() -> None:
    if sys.version_info < (3, 10):
        warn(f"Python {platform.python_version()} detected — current yt-dlp needs Python 3.10 or newer.")


def pip_install_ytdlp() -> bool:
    pip = [sys.executable, "-m", "pip", "install", "-U"]
    attempts = [["yt-dlp[default]"]]
    if not IS_TERMUX:
        attempts.append(["--user", "yt-dlp[default]"])
    # Some extras need a C compiler (common on Termux) — the plain package always works
    attempts += [["yt-dlp", "mutagen"]]
    if IS_TERMUX:
        note("If some extras fail to build on Android, Adaona falls back to the plain package.")
    for extra in attempts:
        note("Running: pip install -U " + " ".join(extra))
        try:
            if subprocess.run(pip + extra).returncode == 0:
                importlib.invalidate_caches()
                return True
        except OSError as e:
            bad(f"Couldn't run pip: {e}")
            return False
    bad('pip failed. Try manually:  pip install -U yt-dlp')
    if IS_TERMUX:
        note("On Termux first run:  pkg install python")
    return False


def ensure_yt_dlp():
    try:
        return importlib.import_module("yt_dlp")
    except ImportError:
        warn("yt-dlp is not installed.")
        if ask_yes_no("Install it now with pip?", False) and pip_install_ytdlp():
            try:
                return importlib.import_module("yt_dlp")
            except ImportError:
                pass
        bad("yt-dlp is required. Exiting.")
        sys.exit(1)


def ytdlp_version() -> str:
    return getattr(getattr(yt_dlp, "version", None), "__version__", "unknown")


def check_ytdlp_age() -> None:
    m = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", ytdlp_version())
    if not m:
        return
    try:
        age = (dt.date.today() - dt.date(*map(int, m.groups()))).days
    except ValueError:
        return
    if age > 60:
        warn(f"yt-dlp is {age} days old — sites change often. Type 'u' to update.")


def find_ffmpeg(cfg: dict) -> str | None:
    loc = cfg.get("ffmpeg_location")
    if loc:
        p = Path(loc).expanduser()
        if p.is_dir():
            p = p / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        return str(p) if p.exists() else None
    return shutil.which("ffmpeg")


def find_js_runtime() -> tuple[str | None, str | None]:
    for name in ("deno", "node", "bun"):
        p = shutil.which(name)
        if p:
            return name, p
    return None, None


def update_ytdlp() -> None:
    if not ask_yes_no("Update yt-dlp in the current Python environment?", False):
        return
    if not ensure_network("https://pypi.org", {}):
        return
    old = ytdlp_version()
    if pip_install_ytdlp():
        good(f"yt-dlp updated (was {old}).")
        if ask_yes_no("Restart the script now to use the new version?", True):
            os.execv(sys.executable, [sys.executable] + sys.argv)


# ─────────────────────────── Android / Termux ───────────────────────────
_TERMUX_API_OK = True   # turns False if Termux:API stops responding


def storage_ready() -> bool:
    """Can we write to the phone's shared Download folder?"""
    try:
        return ANDROID_DOWNLOAD.is_dir() and os.access(ANDROID_DOWNLOAD, os.W_OK)
    except OSError:
        return False


def ensure_termux_storage(cfg: dict) -> None:
    """Ask for Android storage permission when the download folder is on shared storage."""
    if not IS_TERMUX or not cfg["download_dir"].startswith("/storage/") or storage_ready():
        return
    warn("Adaona needs permission to save into your phone's Download folder.")
    if shutil.which("termux-setup-storage") and ask_yes_no("Ask for it now? (tap Allow on the popup)", True):
        try:
            subprocess.run(["termux-setup-storage"], timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            pass
        print(f"{C.DIM}Waiting for permission...{C.END}")
        for _ in range(30):
            if storage_ready():
                good(f"Storage ready — files go to {cfg['download_dir']}")
                return
            time.sleep(1)
    fallback = str(Path.home() / "downloads" / APP_NAME)
    warn("No storage access — saving inside Termux for now (other apps can't see it):")
    note(f"{fallback}   (run termux-setup-storage later, then restart Adaona)")
    cfg["download_dir"] = fallback   # this session only; not written to settings


class WakeLock:
    """Keeps Android from sleeping Termux while a download runs (screen off is fine)."""

    def __enter__(self):
        self.held = False
        if IS_TERMUX and shutil.which("termux-wake-lock"):
            try:
                subprocess.run(["termux-wake-lock"], timeout=5,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.held = True
            except (OSError, subprocess.TimeoutExpired):
                pass
        return self

    def __exit__(self, *exc):
        if self.held:
            try:
                subprocess.run(["termux-wake-unlock"], timeout=5,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.TimeoutExpired):
                pass
        return False


def termux_api(cmd: list[str], timeout: float = 8) -> subprocess.CompletedProcess | None:
    """Run a Termux:API command; these hang if the Termux:API app is missing, so time out."""
    global _TERMUX_API_OK
    if not (IS_TERMUX and _TERMUX_API_OK and shutil.which(cmd[0])):
        return None
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        _TERMUX_API_OK = False
        warn("Termux:API isn't answering — install the Termux:API app to enable notifications & paste.")
    except OSError:
        pass
    return None


def android_after_download(files: list[str], title: str, cfg: dict) -> None:
    if not IS_TERMUX or not files:
        return
    shared = [f for f in files if f.startswith("/storage/")]
    if shared:   # make them appear in Gallery / Music right away
        termux_api(["termux-media-scan", *shared])
    if cfg.get("notify", True):
        termux_api(["termux-notification", "--id", "adaona", "--title", f"{APP_NAME} ✔ Download finished",
                    "--content", f"{title[:80]} — {len(files)} file(s)"])


def read_clipboard() -> str | None:
    if IS_TERMUX:
        r = termux_api(["termux-clipboard-get"], timeout=5)
        if r and r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
        if not shutil.which("termux-clipboard-get"):
            note("For paste: install the Termux:API app, then run  pkg install termux-api")
        return None
    if sys.platform == "darwin":
        cmds = [["pbpaste"]]
    elif os.name == "nt":
        cmds = [["powershell", "-NoProfile", "-Command", "Get-Clipboard"]]
    else:
        cmds = [["wl-paste", "-n"], ["xclip", "-o", "-selection", "clipboard"], ["xsel", "-ob"]]
    for cmd in cmds:
        if not shutil.which(cmd[0]):
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return None


def _write_script(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)


def termux_setup(cfg: dict) -> None:
    """Adds the `adaona` command, Android share-menu support and a home-screen widget shortcut."""
    if not IS_TERMUX:
        warn("This option is for Termux on Android.")
        return
    script = Path(__file__).resolve()
    prefix = Path(os.environ.get("PREFIX", "/data/data/com.termux/files/usr"))
    shell = prefix / "bin" / "bash"
    py = sys.executable
    print(f"\n{C.BOLD}📱 Termux setup{C.END}")
    try:
        command = prefix / "bin" / "adaona"
        if command.exists():
            note("Existing adaona command retained. Use pip to upgrade an installed package.")
        else:
            _write_script(command, f'#!{shell}\nexec "{py}" "{script}" "$@"\n')
            good("Command added — just type:  adaona")

        opener = Path.home() / "bin" / "termux-url-opener"
        if opener.exists() and APP_NAME not in opener.read_text(encoding="utf-8", errors="ignore"):
            opener.replace(opener.with_name("termux-url-opener.bak"))
            note("Your old termux-url-opener was saved as termux-url-opener.bak")
        _write_script(opener, f'#!{shell}\n# Created by {APP_NAME} — links shared to Termux open here\n'
                              f'exec "{py}" "{script}" --url "$1"\n')
        good("Share menu ready — in YouTube/Facebook/TikTok tap Share → Termux")

        _write_script(Path.home() / ".shortcuts" / APP_NAME, f'#!{shell}\nexec "{py}" "{script}"\n')
        good("Widget shortcut added (add a Termux:Widget to your home screen to use it)")
    except OSError as e:
        bad(f"Setup failed: {e}")
        return
    ensure_termux_storage(cfg)
    note(f"If you move {script.name} later, run this setup again.")


# ─────────────────────────── network detection ───────────────────────────
PROBES = [("1.1.1.1", 53), ("8.8.8.8", 53), ("www.google.com", 443), ("www.cloudflare.com", 443)]


def internet_latency(timeout: float = 3.0) -> float | None:
    for host, port in PROBES:
        try:
            t0 = time.perf_counter()
            with socket.create_connection((host, port), timeout=timeout):
                return (time.perf_counter() - t0) * 1000
        except OSError:
            continue
    return None


def host_reachable(host: str, port: int = 443, timeout: float = 6) -> str | None:
    """Returns None if OK, otherwise a short reason."""
    try:
        socket.getaddrinfo(host, port)
    except socket.gaierror:
        return f"DNS lookup failed for {host}"
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return None
    except OSError:
        return f"{host} can't be reached (blocked or down?)"


def network_check(url: str | None = None, proxy: str = "") -> tuple[str, str]:
    """Returns (status, message). status: 'ok' | 'offline' | 'site'."""
    if proxy:
        return "ok", f"Using proxy {proxy}"
    lat = internet_latency()
    if lat is None:
        return "offline", "No internet connection."
    if url:
        p = urlparse(url)
        if p.hostname and p.hostname not in SITE_OVERRIDES:
            reason = host_reachable(p.hostname, p.port or (80 if p.scheme == "http" else 443))
            if reason:
                return "site", reason + "."
    quality = "good" if lat < 150 else "slow" if lat < 600 else "very slow"
    return "ok", f"Online — {lat:.0f} ms ({quality})"


def ensure_network(url: str | None, cfg: dict, max_wait: int = 180) -> bool:
    if url and not url.startswith(("http://", "https://")):
        url = None
    proxy = cfg.get("proxy", "")
    status, msg = network_check(url, proxy)
    if status == "ok":
        return True
    if status == "site":
        warn(msg)
        if ask_yes_no("Try anyway (e.g. you're using a VPN)?", True):
            SITE_OVERRIDES.add(urlparse(url).hostname)
            return True
        return False
    bad(msg)
    note("Waiting for the connection to come back... (Ctrl+C to stop)")
    start, delay = time.monotonic(), 3.0
    try:
        while time.monotonic() - start < max_wait:
            time.sleep(delay)
            status, msg = network_check(url, proxy)
            if status != "offline":
                sys.stdout.write(CLEAR_LINE)
                good("Back online.")
                return ensure_network(url, cfg) if status == "site" else True
            sys.stdout.write(f"{CLEAR_LINE}  {C.DIM}still offline... {int(time.monotonic() - start)}s{C.END}")
            sys.stdout.flush()
            delay = min(delay * 1.5, 15)
    except KeyboardInterrupt:
        sys.stdout.write(CLEAR_LINE)
        warn("Stopped waiting.")
        return False
    sys.stdout.write(CLEAR_LINE)
    bad("Still offline. Check Wi-Fi / mobile data and try again.")
    return False


def speed_test(nbytes: int = 10_000_000, limit_s: float = 8) -> float | None:
    import urllib.request
    req = urllib.request.Request(f"https://speed.cloudflare.com/__down?bytes={nbytes}",
                                 headers={"User-Agent": f"Mozilla/5.0 {APP_NAME}/{APP_VERSION}"})
    t0, got = time.perf_counter(), 0
    with urllib.request.urlopen(req, timeout=10) as r:
        while chunk := r.read(65536):
            got += len(chunk)
            if time.perf_counter() - t0 > limit_s:
                break
    elapsed = time.perf_counter() - t0
    return got / elapsed if elapsed > 0 else None


def network_test(cfg: dict) -> None:
    print(f"\n{C.BOLD}Network test{C.END}")
    lat = internet_latency()
    if lat is None:
        bad("No internet connection.")
        return
    good(f"Internet reachable — latency {lat:.0f} ms")
    for host in ("www.youtube.com", "www.facebook.com", "www.tiktok.com", "www.instagram.com"):
        reason = host_reachable(host, timeout=5)
        (bad if reason else good)(reason or f"{host} reachable")
    if cfg.get("proxy"):
        note(f"Proxy configured: {cfg['proxy']} (the checks above are direct, without proxy)")
    note("Measuring download speed (up to 8 s)...")
    try:
        bps = speed_test()
        if bps:
            mbit = bps * 8 / 1e6
            verdict = "great" if mbit > 20 else "OK" if mbit > 5 else "slow — HD video will take a while"
            good(f"Download speed ≈ {mbit:.1f} Mbit/s ({human_size(bps)}/s) — {verdict}")
    except Exception as e:
        warn(f"Speed test failed: {e}")


# ─────────────────────────── error detection ───────────────────────────
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

ERROR_HINTS = [  # (pattern, hint, is_network_error)
    (r"Unsupported URL", "yt-dlp doesn't support this site or link format.", False),
    (r"not a bot", "YouTube wants a bot check. Turn on browser cookies in settings (s), wait a while, or switch network.", False),
    (r"confirm your age|age.restricted|inappropriate for some users", "Age-restricted. Turn on browser cookies (s) from a browser where you're logged in.", False),
    (r"Private video|members.only|Join this channel|login required|logged.in|requires authentication", "Private / members-only / login required. Use browser cookies (s).", False),
    (r"not available in your country|geo.?restrict|in your country", "Geo-blocked in your region. A VPN or proxy (s) may help.", False),
    (r"Premieres in|live event will begin|This live event", "The stream/premiere hasn't started yet.", False),
    (r"Video unavailable|has been removed|no longer available|terminated|does not exist", "The video was removed or the link is wrong.", False),
    (r"Requested format is not available", "That format isn't available — choose another, or update yt-dlp ('u').", False),
    (r"HTTP Error 429|Too Many Requests", "Rate-limited by the site. Wait 10–30 minutes, or use cookies (s).", False),
    (r"HTTP Error 403|Forbidden", "Access denied (403). Usually fixed by updating yt-dlp ('u'); cookies can also help.", False),
    (r"HTTP Error 404", "Not found (404). Check the link.", False),
    (r"HTTP Error 5\d\d", "The site's server had an error. Retrying...", True),
    (r"ffmpeg|ffprobe|Postprocessing|Conversion failed", "An ffmpeg step failed. Check ffmpeg is installed and recent; try MKV or another format.", False),
    (r"No space left|Errno 28|disk full", "The disk is full. Free some space or change the folder (s).", False),
    (r"Permission denied|Errno 13|Access is denied", "No permission to write there. Change the download folder (s).", False),
    (r"(could not|failed to) (find|decrypt|load|copy).*cookie|DPAPI|keyring", "Couldn't read browser cookies. Close the browser and retry, or use Firefox (s).", False),
    (r"timed? ?out|Connection (reset|refused|aborted)|name resolution|getaddrinfo|Name or service not known|"
     r"Network is unreachable|No route to host|RemoteDisconnected|IncompleteRead|EOF occurred|SSL|"
     r"Unable to download|Failed to resolve|urlopen error|Max retries exceeded|bytes read",
     "Network problem.", True),
]


def clean_msg(s) -> str:
    return ANSI_RE.sub("", str(s)).replace("ERROR: ", "").replace("WARNING: ", "").strip()


def diagnose(msg: str) -> tuple[str | None, bool]:
    for pattern, hint, is_net in ERROR_HINTS:
        if re.search(pattern, msg, re.I):
            return hint, is_net
    return None, False


# ─────────────────────────── yt-dlp plumbing ───────────────────────────
PP_PREFIXES = ("[Merger]", "[ExtractAudio]", "[VideoRemuxer]", "[EmbedThumbnail]", "[Metadata]",
               "[EmbedSubtitle]", "[FixupM3u8]", "[FixupM4a]", "[SubtitlesConvertor]")


class QuietLogger:
    def __init__(self, show_errors: bool = False):
        self.show_errors = show_errors
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def debug(self, msg):
        if msg.startswith("[debug] "):
            return
        if "has already been downloaded" in msg:
            sys.stdout.write(CLEAR_LINE)
            note("Already downloaded — skipping.")
        elif msg.startswith(PP_PREFIXES):
            sys.stdout.write(CLEAR_LINE)
            print(f"  {C.DIM}{clean_msg(msg)[:150]}{C.END}")

    def info(self, msg):
        self.debug(msg)

    def warning(self, msg):
        msg = clean_msg(msg)
        self.warnings.append(msg)
        sys.stdout.write(CLEAR_LINE)
        print(f"  {C.YELLOW}⚠ {msg[:300]}{C.END}")

    def error(self, msg):
        msg = clean_msg(msg)
        self.errors.append(msg)
        if self.show_errors:
            sys.stdout.write(CLEAR_LINE)
            print(f"  {C.RED}✖ {msg[:300]}{C.END}")


class Progress:
    def __init__(self):
        self.last = 0.0
        self.files: list[str] = []

    def hook(self, d):
        st = d.get("status")
        if st == "downloading":
            now = time.monotonic()
            if now - self.last < 0.25:
                return
            self.last = now
            done = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            speed, eta = d.get("speed"), d.get("eta")
            info = d.get("info_dict") or {}
            idx, count = info.get("playlist_index"), info.get("n_entries")
            prefix = f"[{idx}/{count}] " if idx and count else ""
            cols = term_width()
            small = cols < 60
            if total:
                frac = min(done / total, 1.0)
                barw = max(6, min(22, cols - (30 if small else 46)))
                filled = int(frac * barw)
                line = f"{prefix}{'█' * filled}{'░' * (barw - filled)} {frac * 100:{'3.0f' if small else '5.1f'}}%"
                if not small:
                    line += f" {human_size(done)}/{human_size(total)}"
            else:
                line = f"{prefix}{human_size(done)} downloaded"
            if speed:
                line += f" {human_size(speed)}/s" if small else f"  {human_size(speed)}/s"
            if eta is not None:
                line += f" {fmt_duration(eta)}" if small else f"  ETA {fmt_duration(eta)}"
            limit = cols - 3     # never wrap, or the line can't be redrawn in place
            if len(line) > limit:
                line = line[:max(limit - 1, 1)] + "…"
            sys.stdout.write(f"{CLEAR_LINE}  {C.CYAN}{line}{C.END}")
            sys.stdout.flush()
        elif st == "finished":
            sys.stdout.write(CLEAR_LINE)
            print(f"  {C.GREEN}↓ {Path(d.get('filename') or '').name}{C.END}")
        elif st == "error":
            sys.stdout.write(CLEAR_LINE)

    def post(self, filepath):
        self.files.append(filepath)


def base_opts(cfg: dict, ffmpeg: str | None) -> dict:
    o = {
        "quiet": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 10,
        "fragment_retries": 10,
        "extractor_retries": 3,
        "file_access_retries": 3,
        "continuedl": True,                 # resume .part files
        "concurrent_fragment_downloads": 4,
        "windowsfilenames": True,
    }
    cookie_file = cfg.get("cookies_file")
    if cookie_file and Path(cookie_file).expanduser().is_file():
        o["cookiefile"] = str(Path(cookie_file).expanduser())
    elif cfg.get("cookies_browser") and not IS_TERMUX:   # Android browsers can't be read
        o["cookiesfrombrowser"] = (cfg["cookies_browser"],)
    if cfg.get("proxy"):
        o["proxy"] = cfg["proxy"]
    if cfg.get("rate_limit"):
        limit = yt_dlp.utils.parse_bytes(cfg["rate_limit"])
        if limit:
            o["ratelimit"] = limit
    if ffmpeg:
        o["ffmpeg_location"] = ffmpeg
    rt_name, rt_path = find_js_runtime()
    if rt_name and rt_name != "deno":       # yt-dlp uses Deno by default
        o["js_runtimes"] = {rt_name: {"path": rt_path}}
    return o


def out_template(cfg: dict, kind: str, playlist: bool) -> str:
    root = Path(cfg["download_dir"]).expanduser() / kind
    if playlist:
        return str(root / "%(playlist_title|Playlist)s" / "%(playlist_index)03d - %(title).150B [%(id)s].%(ext)s")
    return str(root / "%(title).150B [%(id)s].%(ext)s")


def fetch_info(url: str, base: dict, cfg: dict) -> dict | None:
    opts = dict(base, skip_download=True, extract_flat="in_playlist", ignore_no_formats_error=True)
    retries = max(1, int(cfg.get("max_retries", 3)))
    for attempt in range(1, retries + 1):
        if not ensure_network(url, cfg):
            return None
        opts["logger"] = QuietLogger()
        print(f"{C.DIM}Fetching info...{C.END}")
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url, download=False)
        except yt_dlp.utils.DownloadError as e:
            msg = clean_msg(e)
            hint, is_net = diagnose(msg)
            bad(msg[:400])
            if hint:
                note(hint)
            log_error(url, msg)
            if is_net and attempt < retries:
                warn(f"Retrying in {3 * attempt}s (attempt {attempt + 1}/{retries})...")
                time.sleep(3 * attempt)
                continue
            return None
    return None


def disk_ok(folder: Path, needed: int | None = None) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder):
            pass
        free = shutil.disk_usage(folder).free
    except OSError as e:
        bad(f"Can't write to {folder}: {e}")
        note("Change the download folder in settings (s).")
        return False
    if needed and free < needed * 1.2:
        warn(f"Only {human_size(free)} free; this needs about {human_size(needed)}.")
        return ask_yes_no("Try anyway?", False)
    if free < 300 * 1024 ** 2:
        warn(f"Low disk space: {human_size(free)} free.")
    return True


def run_download(url: str, opts: dict, cfg: dict, title: str, kind_label: str,
                 est_size: int | None = None, playlist: bool = False) -> bool:
    if not disk_ok(Path(cfg["download_dir"]).expanduser(), est_size):
        return False
    with WakeLock():     # Android: keep going with the screen off
        return _run_download(url, opts, cfg, title, kind_label, playlist)


def _run_download(url: str, opts: dict, cfg: dict, title: str, kind_label: str, playlist: bool) -> bool:
    retries = max(1, int(cfg.get("max_retries", 3)))
    for attempt in range(1, retries + 1):
        if not ensure_network(url, cfg):
            return False
        prog, logger = Progress(), QuietLogger(show_errors=playlist)
        o = dict(opts, logger=logger, progress_hooks=[prog.hook], post_hooks=[prog.post])
        if playlist:
            o["ignoreerrors"] = True      # one broken item shouldn't stop the playlist
        print(f"\n{C.BOLD}⬇ Downloading {kind_label}{C.END}")
        print(f"  {C.DIM}{'CTRL + C' if IS_TERMUX else 'Ctrl+C'} to cancel"
              f"{' · safe to turn the screen off' if IS_TERMUX else ''}{C.END}")
        start = time.monotonic()
        try:
            with yt_dlp.YoutubeDL(o) as ydl:
                ydl.download([url])
        except KeyboardInterrupt:
            sys.stdout.write(CLEAR_LINE)
            warn("Cancelled. The partial file is kept — run the same download again to resume.")
            return False
        except (yt_dlp.utils.DownloadError, OSError) as e:
            sys.stdout.write(CLEAR_LINE)
            msg = clean_msg(e)
            hint, is_net = diagnose(msg)
            bad(msg[:400])
            if hint:
                note(hint)
            log_error(url, msg)
            if is_net and attempt < retries:
                wait = 5 * attempt
                warn(f"Retrying in {wait}s (attempt {attempt + 1}/{retries}) — it will resume where it stopped.")
                try:
                    time.sleep(wait)
                except KeyboardInterrupt:
                    return False
                continue
            return False

        files = list(dict.fromkeys(prog.files))
        for fp in files:
            try:
                sz = human_size(os.path.getsize(fp))
            except OSError:
                sz = "?"
            good(f"Saved: {fp}  ({sz})")
        if logger.errors:
            warn(f"{len(logger.errors)} item(s) failed — details in {ERROR_LOG}")
            for m in logger.errors:
                log_error(url, m)
        elif not files:
            note("Nothing new was downloaded.")
        good(f"Finished in {fmt_duration(time.monotonic() - start)}.")
        add_history(title, url, kind_label, files)
        android_after_download(files, title, cfg)
        return True
    return False


# ─────────────────────────── video choices ───────────────────────────
def video_formats(info: dict, ffmpeg: str | None) -> list[dict]:
    fmts = [f for f in reversed(info.get("formats") or []) if has_video(f)]  # best first
    if not ffmpeg:
        fmts = [f for f in fmts if has_audio(f)]  # can't merge without ffmpeg
    return fmts


def show_video_table(fmts: list[dict], duration) -> None:
    if narrow():   # phone layout: ~38 columns
        print(f"\n{C.BOLD}{'#':>3} {'RES':<6} {'FPS':>3} {'EXT':<4} {'CODEC':<5} {'A':<2} {'SIZE':>8}{C.END}")
        for i, f in enumerate(fmts, 1):
            h = f.get("height")
            res = (f"{h}p" if h else (f.get("resolution") or "?"))[:6]
            if f.get("dynamic_range") not in (None, "SDR"):
                res = (res + "H")[:6]      # H = HDR
            fps = f"{f['fps']:.0f}" if f.get("fps") else ""
            aud = "—" if f.get("acodec") == "none" else "✓"
            print(f"{C.CYAN}{i:>3}{C.END} {res:<6} {fps:>3} {str(f.get('ext'))[:4]:<4} "
                  f"{short_codec(f.get('vcodec'))[:5]:<5} {aud:<2} {size_label(f, duration):>8}")
        return
    print(f"\n{C.BOLD}{'#':>3}  {'ID':<9} {'EXT':<5} {'RES':<10} {'FPS':>3} {'VCODEC':<7} {'AUDIO':<6} {'SIZE':>9}  NOTE{C.END}")
    for i, f in enumerate(fmts, 1):
        h = f.get("height")
        res = f"{f.get('width') or '?'}x{h}" if h else (f.get("resolution") or "?")
        fps = f"{f['fps']:.0f}" if f.get("fps") else ""
        audio = "—" if f.get("acodec") == "none" else short_codec(f.get("acodec"))
        extra = [f.get("format_note") or ""]
        if f.get("dynamic_range") not in (None, "SDR"):
            extra.append(f["dynamic_range"])
        print(f"{C.CYAN}{i:>3}{C.END}  {str(f.get('format_id'))[:9]:<9} {str(f.get('ext'))[:5]:<5} "
              f"{res[:10]:<10} {fps:>3} {short_codec(f.get('vcodec')):<7} {audio:<6} "
              f"{size_label(f, duration):>9}  {' '.join(x for x in extra if x)[:22]}")


def pick_video_single(info: dict, ffmpeg: str | None) -> dict | None:
    fmts = video_formats(info, ffmpeg)
    if not fmts:
        bad("No usable video formats for this link." + ("" if ffmpeg else " (Installing ffmpeg may unlock more.)"))
        return None
    show_video_table(fmts, info.get("duration"))
    if ffmpeg:
        col = "A" if narrow() else "AUDIO"
        print(f"{C.DIM}  '—' in {col} = no sound in that stream;\n  the best audio is merged in automatically.{C.END}")
    else:
        print(f"{C.DIM}  ffmpeg missing: only formats that\n  already contain audio are shown.{C.END}")
    heights = sorted({f["height"] for f in fmts if f.get("height")}, reverse=True)
    print(f"\n  {C.CYAN}b{C.END}) best   {C.CYAN}w{C.END}) smallest   {C.CYAN}0{C.END}) back")
    if heights:
        print("  or a resolution: " + ", ".join(f"{h}p" for h in heights[:8]))
    print("  or a row number from the table")
    while True:
        a = ask("Your choice", "b").lower()
        if a == "0":
            return None
        if a == "b":
            return {"kind": "best", "label": "best"}
        if a == "w":
            return {"kind": "worst", "label": "smallest"}
        if a.isdigit() and int(a) > len(fmts) and int(a) in heights:
            a += "p"   # phone keyboards: "720" works as well as "720p"
        m = re.fullmatch(r"(\d{3,4})p", a)
        if m:
            return {"kind": "height", "value": int(m.group(1)), "label": f"≤{m.group(1)}p"}
        if a.isdigit() and 1 <= int(a) <= len(fmts):
            f = fmts[int(a) - 1]
            res = f"{f['height']}p" if f.get("height") else f.get("resolution") or ""
            return {"kind": "id", "fmt": f, "label": f"{res} (#{f.get('format_id')})"}
        warn("Not a valid choice.")


def pick_video_preset() -> dict | None:
    c = menu("Video quality (for every item)", [
        ("1", "Best available"), ("2", "1080p max"), ("3", "720p max"),
        ("4", "480p max"), ("5", "360p max"), ("6", "Smallest file"), ("0", "Back")], "1")
    if c == "0":
        return None
    if c == "1":
        return {"kind": "best", "label": "best"}
    if c == "6":
        return {"kind": "worst", "label": "smallest"}
    h = {"2": 1080, "3": 720, "4": 480, "5": 360}[c]
    return {"kind": "height", "value": h, "label": f"≤{h}p"}


def pick_container(ffmpeg: str | None) -> str | None:
    if not ffmpeg:
        return None
    c = menu("Save video as", [
        ("1", "MP4 — plays everywhere (phones, TVs, Windows)"),
        ("2", "MKV — keeps any codec, good for archiving"),
        ("3", "Keep original container")], "1")
    return {"1": "mp4", "2": "mkv", "3": None}[c]


def pick_subtitles(info: dict, container: str | None, ffmpeg: str | None) -> dict | None:
    manual = sorted(k for k in (info.get("subtitles") or {}) if k != "live_chat")
    auto = info.get("automatic_captions") or {}
    if not manual and not auto:
        return None
    shown = ", ".join(manual[:12]) or "auto-generated only"
    if not ask_yes_no(f"Download subtitles? (available: {shown})", False):
        return None
    return subtitle_settings(container, ffmpeg, manual[0] if manual else "en", bool(auto))


def subtitle_settings(container, ffmpeg, default_lang="en", offer_auto=True) -> dict:
    langs = [x.strip() for x in ask("Language codes, comma separated (e.g. en,my)", default_lang).split(",") if x.strip()]
    use_auto = offer_auto and ask_yes_no("Use auto-generated captions when there are no real ones?", True)
    embed = bool(ffmpeg) and container in ("mp4", "mkv") and ask_yes_no("Embed them into the video file?", True)
    return {"langs": langs or ["en"], "auto": use_auto, "embed": embed}


def video_format_spec(sel: dict, ffmpeg: str | None) -> str:
    kind = sel["kind"]
    if kind == "id":
        f = sel["fmt"]
        fid = f["format_id"]
        return fid if (has_audio(f) or not ffmpeg) else f"{fid}+ba/{fid}"
    if not ffmpeg:
        if kind == "best":
            return "b"
        if kind == "worst":
            return "w"
        return f"b[height<={sel['value']}]/w"
    if kind == "best":
        return "bv*+ba/b"
    if kind == "worst":
        return "wv*+wa/w"
    h = sel["value"]
    return f"bv*[height<={h}]+ba/b[height<={h}]/wv*+ba/w"


def video_opts(base: dict, cfg: dict, ffmpeg: str | None, sel: dict, container: str | None,
               playlist: bool = False, subs: dict | None = None) -> dict:
    o = dict(base, format=video_format_spec(sel, ffmpeg), outtmpl=out_template(cfg, "Video", playlist))
    extras = bool(ffmpeg) and cfg.get("embed_extras", True)
    thumb = extras and container in ("mp4", "mkv")
    pre, post = [], []
    if container:
        o["merge_output_format"] = container
        if container == "mp4":
            o["format_sort"] = ["res", "ext:mp4:m4a"]   # prefer mp4/m4a streams at the same resolution
        post.append({"key": "FFmpegVideoRemuxer", "preferedformat": container})
    if subs:
        o.update(writesubtitles=True, writeautomaticsub=subs["auto"], subtitleslangs=subs["langs"])
        if ffmpeg:
            pre.append({"key": "FFmpegSubtitlesConvertor", "format": "srt", "when": "before_dl"})
            if subs["embed"]:
                post.append({"key": "FFmpegEmbedSubtitle", "already_have_subtitle": False})
    if extras:
        post.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
    if thumb:
        o["writethumbnail"] = True
        pre.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
        post.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    o["postprocessors"] = pre + post
    return o


def best_audio_format(info: dict) -> dict | None:
    a = [f for f in (info.get("formats") or []) if is_audio_only(f)]
    return a[-1] if a else None


def estimate_video(info: dict, sel: dict, ffmpeg: str | None) -> int | None:
    dur = info.get("duration")
    vids = [f for f in (info.get("formats") or []) if has_video(f) and (ffmpeg or has_audio(f))]
    if sel["kind"] == "id":
        v = sel["fmt"]
    elif sel["kind"] == "best":
        v = vids[-1] if vids else None
    elif sel["kind"] == "worst":
        v = vids[0] if vids else None
    else:
        fit = [f for f in vids if f.get("height") and f["height"] <= sel["value"]]
        v = fit[-1] if fit else None
    size = est_bytes(v, dur)
    if size and ffmpeg and v and not has_audio(v):
        size += est_bytes(best_audio_format(info), dur) or 0
    return size


# ─────────────────────────── audio choices ───────────────────────────
AUDIO_CODECS = [
    ("1", "mp3", "MP3 — works everywhere"),
    ("2", "m4a", "M4A (AAC) — great quality, small, Apple-friendly"),
    ("3", "opus", "Opus — best quality for the size"),
    ("4", "flac", "FLAC — lossless container (big, no gain over the source)"),
    ("5", "wav", "WAV — uncompressed, huge, for editing"),
    ("6", "vorbis", "OGG Vorbis"),
]
LOSSY = {"mp3", "m4a", "opus", "vorbis"}
ORIGINAL_BEST = {"codec": None, "spec": "ba/b", "label": "original best"}


def show_audio_table(fmts: list[dict], duration) -> None:
    if narrow():   # phone layout
        print(f"\n{C.BOLD}{'#':>3} {'EXT':<4} {'CODEC':<5} {'KBPS':>4} {'SIZE':>8} LANG{C.END}")
        for i, f in enumerate(fmts, 1):
            abr = f.get("abr") or f.get("tbr")
            print(f"{C.CYAN}{i:>3}{C.END} {str(f.get('ext'))[:4]:<4} {short_codec(f.get('acodec'))[:5]:<5} "
                  f"{f'{abr:.0f}' if abr else '?':>4} {size_label(f, duration):>8} {(f.get('language') or '')[:6]}")
        return
    print(f"\n{C.BOLD}{'#':>3}  {'ID':<9} {'EXT':<5} {'CODEC':<7} {'KBPS':>5} {'HZ':>6} {'CH':>2} {'SIZE':>9}  NOTE{C.END}")
    for i, f in enumerate(fmts, 1):
        abr = f.get("abr") or f.get("tbr")
        note_ = " ".join(x for x in (f.get("format_note"), f.get("language")) if x)
        print(f"{C.CYAN}{i:>3}{C.END}  {str(f.get('format_id'))[:9]:<9} {str(f.get('ext'))[:5]:<5} "
              f"{short_codec(f.get('acodec')):<7} {f'{abr:.0f}' if abr else '?':>5} "
              f"{f.get('asr') or '?':>6} {f.get('audio_channels') or '?':>2} "
              f"{size_label(f, duration):>9}  {note_[:22]}")


def pick_audio_stream(info: dict) -> dict | None:
    fmts = [f for f in reversed(info.get("formats") or []) if is_audio_only(f)]
    if not fmts:
        warn("No separate audio streams here — the best file containing audio will be saved as-is.")
        return dict(ORIGINAL_BEST)
    show_audio_table(fmts, info.get("duration"))
    while True:
        a = ask("Row number, b = best, 0 = back", "b").lower()
        if a == "0":
            return None
        if a == "b":
            f = fmts[0]
        elif a.isdigit() and 1 <= int(a) <= len(fmts):
            f = fmts[int(a) - 1]
        else:
            warn("Not a valid choice.")
            continue
        return {"codec": None, "spec": f["format_id"], "ext": f.get("ext"), "fmt": f,
                "label": f"original {f.get('ext')} (#{f['format_id']})"}


def pick_audio(info: dict, ffmpeg: str | None, allow_table: bool = True) -> dict | None:
    if not ffmpeg:
        warn("ffmpeg not found — audio can't be converted; you'll get the original stream.")
        return pick_audio_stream(info) if allow_table else dict(ORIGINAL_BEST)
    src = best_audio_format(info)
    if src and (src.get("abr") or src.get("tbr")):
        note(f"Best source audio is about {(src.get('abr') or src.get('tbr')):.0f} kbps — higher settings won't add quality.")
    options = [(k, label) for k, _, label in AUDIO_CODECS]
    options.append(("7", "Original stream — pick from list, no conversion" if allow_table else "Original best stream, no conversion"))
    options.append(("0", "Back"))
    c = menu("Audio format", options, "1")
    if c == "0":
        return None
    if c == "7":
        return pick_audio_stream(info) if allow_table else dict(ORIGINAL_BEST)
    codec = next(codec for k, codec, _ in AUDIO_CODECS if k == c)
    quality = None
    if codec in LOSSY:
        q = menu("Quality", [("1", "Best (VBR, highest)"), ("2", "320 kbps"), ("3", "256 kbps"),
                             ("4", "192 kbps"), ("5", "128 kbps"), ("6", "96 kbps — smallest")], "1")
        quality = {"1": "0", "2": "320", "3": "256", "4": "192", "5": "128", "6": "96"}[q]
    qlabel = "" if not quality else (" best" if quality == "0" else f" {quality}k")
    return {"codec": codec, "quality": quality, "spec": "ba/b", "label": f"{codec}{qlabel}"}


def audio_opts(base: dict, cfg: dict, ffmpeg: str | None, sel: dict, playlist: bool = False) -> dict:
    o = dict(base, format=sel["spec"], outtmpl=out_template(cfg, "Audio", playlist))
    extras = bool(ffmpeg) and cfg.get("embed_extras", True)
    target = sel.get("codec") or sel.get("ext")
    thumb = extras and (target in ("mp3", "m4a") or (HAS_MUTAGEN and target in ("flac", "opus", "vorbis", "ogg")))
    pps = []
    if thumb:
        o["writethumbnail"] = True
        pps.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
    if sel.get("codec"):
        pp = {"key": "FFmpegExtractAudio", "preferredcodec": sel["codec"]}
        if sel.get("quality"):
            pp["preferredquality"] = sel["quality"]
        pps.append(pp)
    if extras:
        pps.append({"key": "FFmpegMetadata", "add_metadata": True})
    if thumb:
        pps.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    o["postprocessors"] = pps
    return o


def estimate_audio(info: dict, sel: dict) -> int | None:
    dur = info.get("duration")
    q = sel.get("quality")
    if q and q != "0" and dur:
        return int(int(q) * 1000 / 8 * dur)
    if sel.get("codec") == "wav" and dur:
        return int(dur * 176_400)
    return est_bytes(sel.get("fmt") or best_audio_format(info), dur)


# ─────────────────────────── flows ───────────────────────────
def show_summary(info: dict) -> None:
    rule()
    print(f"{C.BOLD}{C.MAGENTA}📺 {info.get('title') or 'Untitled'}{C.END}")
    bits = []
    if who := info.get("channel") or info.get("uploader"):
        bits.append(f"👤 {who}")
    if info.get("duration"):
        bits.append(f"⏱ {fmt_duration(info['duration'])}")
    if info.get("view_count") is not None:
        bits.append(f"👁 {info['view_count']:,}")
    d = info.get("upload_date")
    if d and len(d) == 8:
        bits.append(f"📅 {d[:4]}-{d[4:6]}-{d[6:]}")
    bits.append(f"🌐 {info.get('extractor_key') or info.get('extractor') or '?'}")
    print("   " + "   ".join(bits))
    rule()


def single_flow(url: str, info: dict, base: dict, cfg: dict, ffmpeg: str | None) -> None:
    show_summary(info)
    live = info.get("live_status")
    if live == "is_upcoming":
        bad("This live stream / premiere hasn't started yet.")
        return
    if live == "is_live" or info.get("is_live"):
        warn("LIVE stream: it records until the stream ends or you press Ctrl+C.")
    if not info.get("formats"):
        bad("No downloadable media found on this page.")
        return
    while True:
        c = menu("Download as", [("1", "🎬 Video"), ("2", "🎵 Audio only"), ("0", "↩ Back to URL")], "1")
        if c == "0":
            return
        if c == "1":
            sel = pick_video_single(info, ffmpeg)
            if not sel:
                continue
            container = pick_container(ffmpeg)
            subs = pick_subtitles(info, container, ffmpeg)
            opts = video_opts(base, cfg, ffmpeg, sel, container, subs=subs)
            label = f"video {sel['label']}" + (f" → {container}" if container else "")
            est = estimate_video(info, sel, ffmpeg)
        else:
            sel = pick_audio(info, ffmpeg, allow_table=True)
            if not sel:
                continue
            opts = audio_opts(base, cfg, ffmpeg, sel)
            label = f"audio {sel['label']}"
            est = estimate_audio(info, sel)
        break
    if est:
        note(f"Estimated size: ~{human_size(est)}")
    run_download(url, opts, cfg, info.get("title") or url, label, est)


def playlist_flow(url: str, info: dict, base: dict, cfg: dict, ffmpeg: str | None) -> None:
    entries = info["entries"]
    n = len(entries)
    rule()
    print(f"{C.BOLD}{C.MAGENTA}📃 Playlist: {info.get('title') or 'Untitled'}{C.END}  ({n} items)")
    for i, e in enumerate(entries[:10], 1):
        print(f"  {i:>3}. {(e.get('title') or e.get('id') or '?')[:58]}  {C.DIM}{fmt_duration(e.get('duration'))}{C.END}")
    if n > 10:
        print(f"  ... and {n - 10} more")
    rule()
    while True:
        items = ask("Which items? e.g. 1-5,8,12-  (Enter = all)", "").replace(" ", "")
        if re.fullmatch(r"[\d,:\-]*", items):
            break
        warn("Use numbers, commas and dashes only.")
    while True:
        c = menu("Download as", [("1", "🎬 Video"), ("2", "🎵 Audio only"), ("0", "↩ Back to URL")], "1")
        if c == "0":
            return
        if c == "1":
            sel = pick_video_preset()
            if not sel:
                continue
            container = pick_container(ffmpeg)
            subs = None
            if ask_yes_no("Download subtitles too (when available)?", False):
                subs = subtitle_settings(container, ffmpeg)
            opts = video_opts(base, cfg, ffmpeg, sel, container, playlist=True, subs=subs)
            label = f"video {sel['label']}" + (f" → {container}" if container else "")
        else:
            sel = pick_audio(info, ffmpeg, allow_table=False)
            if not sel:
                continue
            opts = audio_opts(base, cfg, ffmpeg, sel, playlist=True)
            label = f"audio {sel['label']}"
        break
    if items:
        opts["playlist_items"] = items
    run_download(url, opts, cfg, info.get("title") or url, f"playlist · {label}", playlist=True)


def process_url(url: str, cfg: dict) -> None:
    ffmpeg = find_ffmpeg(cfg)
    base = base_opts(cfg, ffmpeg)
    p = urlparse(url)
    qs = parse_qs(p.query)
    if "list" in qs and ("v" in qs or (p.hostname or "").endswith("youtu.be")):
        c = menu("This link is a video inside a playlist.", [("1", "Just this video"), ("2", "The whole playlist")], "1")
        base["noplaylist"] = c == "1"
    info = fetch_info(url, base, cfg)
    if not info:
        return
    if info.get("_type") == "playlist" or "entries" in info:
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            bad("This playlist is empty or private.")
            return
        if len(entries) == 1:          # e.g. a post with a single video
            e = entries[0]
            if e.get("formats"):
                return single_flow(e.get("webpage_url") or url, e, base, cfg, ffmpeg)
            inner = e.get("url") or e.get("webpage_url")
            if inner and inner != url:
                inner_info = fetch_info(inner, base, cfg)
                if inner_info and "entries" not in inner_info:
                    return single_flow(inner, inner_info, base, cfg, ffmpeg)
        info["entries"] = entries
        return playlist_flow(url, info, base, cfg, ffmpeg)
    single_flow(url, info, base, cfg, ffmpeg)


def search_youtube(query: str, cfg: dict) -> str | None:
    if not ensure_network("https://www.youtube.com", cfg):
        return None
    o = dict(base_opts(cfg, None), skip_download=True, extract_flat=True, logger=QuietLogger())
    print(f"{C.DIM}Searching YouTube for “{query}”...{C.END}")
    try:
        with yt_dlp.YoutubeDL(o) as ydl:
            res = ydl.extract_info(f"ytsearch10:{query}", download=False)
    except yt_dlp.utils.DownloadError as e:
        msg = clean_msg(e)
        bad(msg[:300])
        hint, _ = diagnose(msg)
        if hint:
            note(hint)
        return None
    entries = [e for e in (res or {}).get("entries") or [] if e]
    if not entries:
        warn("No results.")
        return None
    for i, e in enumerate(entries, 1):
        who = e.get("channel") or e.get("uploader") or ""
        print(f"  {C.CYAN}{i:>2}{C.END}) {(e.get('title') or '?')[:56]}  {C.DIM}{who[:20]} · {fmt_duration(e.get('duration'))}{C.END}")
    a = ask("Pick a number (Enter = cancel)", "")
    if a.isdigit() and 1 <= int(a) <= len(entries):
        e = entries[int(a) - 1]
        return e.get("url") or e.get("webpage_url") or f"https://www.youtube.com/watch?v={e['id']}"
    return None


def safe_process(url: str, cfg: dict) -> None:
    try:
        process_url(url, cfg)
    except KeyboardInterrupt:
        print()
        warn("Cancelled — back to the URL prompt.")
    except Exception as e:
        bad(f"Unexpected error: {type(e).__name__}: {e}")
        log_error(url, traceback.format_exc())
        note(f"Details saved to {ERROR_LOG}")


# ─────────────────────────── settings menu ───────────────────────────
def settings_menu(cfg: dict) -> None:
    while True:
        ff = find_ffmpeg(cfg)
        thin = narrow()

        def row(name: str, value) -> str:   # dotted columns on wide screens, compact on phones
            return f"{name}: {C.DIM}{value}{C.END}" if thin else f"{name} {'.' * (22 - len(name))} {value}"

        cookies = (f"file {Path(cfg['cookies_file']).name}" if cfg.get("cookies_file")
                   else cfg["cookies_browser"] or "off")
        options = [
            ("1", row("Download folder", cfg["download_dir"])),
            ("2", row("Cookies", cookies)),
            ("3", row("Proxy", cfg["proxy"] or "off")),
            ("4", row("Speed limit", cfg["rate_limit"] or "unlimited")),
            ("5", row("Embed thumbnail/tags", "on" if cfg["embed_extras"] else "off")),
            ("6", row("ffmpeg", ff or "NOT FOUND")),
            ("7", row("Network retries", cfg["max_retries"])),
        ]
        if IS_TERMUX:
            options += [
                ("9", row("Notifications", "on" if cfg.get("notify", True) else "off")),
                ("10", row("Storage access", "granted" if storage_ready() else "not granted")),
            ]
        options += [("8", "Reset to defaults"), ("0", "Back")]
        c = menu("Settings", options, "0")
        if c == "0":
            return
        if c == "1":
            p = Path(ask("New download folder", cfg["download_dir"])).expanduser()
            try:
                p.mkdir(parents=True, exist_ok=True)
                cfg["download_dir"] = str(p)
                good("Folder set.")
            except OSError as e:
                bad(f"Can't use that folder: {e}")
        elif c == "2":
            note("Cookies let Adaona use your logged-in session for private, age-restricted or bot-checked videos.")
            if IS_TERMUX:
                note("On Android, export a cookies.txt file with a browser add-on and enter its path,\n"
                     "  e.g. /storage/emulated/0/Download/cookies.txt")
                prompt = "Path to cookies.txt, or 'off'"
            else:
                note("Firefox is most reliable. You can also give the path to a cookies.txt file.")
                prompt = f"Browser ({', '.join(BROWSERS)}), cookies.txt path, or 'off'"
            b = ask(prompt, cfg.get("cookies_file") or cfg["cookies_browser"] or "off")
            if b.lower() == "off":
                cfg["cookies_browser"] = cfg["cookies_file"] = ""
            elif Path(b).expanduser().is_file():
                cfg["cookies_file"], cfg["cookies_browser"] = str(Path(b).expanduser()), ""
                good("Cookie file set.")
            elif b.lower() in BROWSERS and not IS_TERMUX:
                cfg["cookies_browser"], cfg["cookies_file"] = b.lower(), ""
            else:
                warn("Not a known browser and no file at that path.")
        elif c == "3":
            p = ask("Proxy URL (e.g. socks5://127.0.0.1:1080) or 'off'", cfg["proxy"] or "off")
            if p.lower() == "off":
                cfg["proxy"] = ""
            elif re.match(r"^(https?|socks4a?|socks5h?)://\S+$", p, re.I):
                cfg["proxy"] = p
            else:
                warn("Proxy must look like http://host:port or socks5://host:port")
        elif c == "4":
            r = ask("Max speed like 500K or 2M, or 'off'", cfg["rate_limit"] or "off")
            if r.lower() == "off":
                cfg["rate_limit"] = ""
            elif yt_dlp.utils.parse_bytes(r):
                cfg["rate_limit"] = r.upper()
            else:
                warn("Couldn't understand that speed.")
        elif c == "5":
            cfg["embed_extras"] = not cfg["embed_extras"]
        elif c == "6":
            p = ask("Path to ffmpeg (file or folder), or 'auto'", cfg["ffmpeg_location"] or "auto")
            cfg["ffmpeg_location"] = "" if p.lower() == "auto" else p
            found = find_ffmpeg(cfg)
            (good if found else warn)(f"ffmpeg: {found or 'not found at that location'}")
        elif c == "7":
            n = ask("Retries on network errors (1-10)", str(cfg["max_retries"]))
            if n.isdigit() and 1 <= int(n) <= 10:
                cfg["max_retries"] = int(n)
            else:
                warn("Enter a number from 1 to 10.")
        elif c == "8":
            if ask_yes_no("Reset all settings?", False):
                cfg.clear()
                cfg.update(DEFAULTS)
        elif c == "9" and IS_TERMUX:
            cfg["notify"] = not cfg.get("notify", True)
        elif c == "10" and IS_TERMUX:
            if storage_ready():
                good("Storage access is already granted.")
            else:
                cfg["download_dir"] = default_download_dir()
                ensure_termux_storage(cfg)
        save_config(cfg)


# ─────────────────────────── main loop ───────────────────────────
HELP = f"""
{C.BOLD}How to use{C.END}
  Paste a link and press Enter, then choose
  Video or Audio and a format.
  Several links at once? Separate with spaces.
  Words instead of a link = YouTube search.

{C.BOLD}Commands{C.END}
  q / e  quit           s  settings
  p      paste link     h  history
  n      network test   u  update yt-dlp
  a      about          ?  this help
  t      Termux setup (Android share menu)

{C.BOLD}Tips{C.END}
  • Ctrl+C cancels; run it again to resume.
  • 'Sign in / not a bot / age-restricted'
    → set cookies in settings (s).
  • 403 / format errors → update with 'u'.
  • Files go to Video/ and Audio/ folders.
"""

TERMUX_HELP = f"""{C.BOLD}On Android (Termux){C.END}
  • Cancel: tap CTRL (extra keys), then C.
  • Downloads continue with the screen off.
  • Files land in Download/{APP_NAME} on your phone.
  • 'p' pastes a copied link (needs Termux:API).
  • Press 't' once, then share any video link
    from YouTube/Facebook/TikTok → Termux.
"""

HELP_FOOTER = f"{C.DIM}{APP_NAME} v{APP_VERSION} · © 2026 {AUTHOR} · {WEBSITE.removeprefix('https://')} · MIT{C.END}\n"

URL_RE = re.compile(r"https?://[^\s<>\"'`]+", re.I)


def extract_urls(text: str) -> list[str]:
    """Pulls links out of any text — shared posts often look like 'Watch this! https://...'."""
    found = [u.rstrip(").,;!?]}") for u in URL_RE.findall(text or "")]
    if found:
        return list(dict.fromkeys(found))
    tokens = (text or "").split()
    urls = [normalize_url(t) for t in tokens]
    return urls if tokens and all(urls) else []


def normalize_url(s: str) -> str | None:
    s = s.strip().strip("'\"<>")
    if not re.match(r"^[a-z][a-z0-9+.-]*://", s, re.I):
        if re.match(r"^(www\.)?[\w-]+(\.[\w-]+)+(/\S*)?$", s):
            s = "https://" + s
        else:
            return None
    p = urlparse(s)
    return s if p.scheme in ("http", "https") and p.netloc else None


def startup(cfg: dict) -> None:
    set_window_title(f"{APP_NAME} v{APP_VERSION}")
    banner()
    rule()
    system = "Android · Termux" if IS_TERMUX else platform.system()
    good(f"yt-dlp {ytdlp_version()} · Python {platform.python_version()} · {system}")
    check_ytdlp_age()
    ff = find_ffmpeg(cfg)
    if ff:
        good("ffmpeg: ready" if narrow() else f"ffmpeg: {ff}")
    else:
        warn("ffmpeg not found — HD video merging and audio conversion are off.")
        if IS_TERMUX:
            print(f"{C.DIM}    Install it:  pkg install ffmpeg{C.END}")
        else:
            print(f"{C.DIM}    Windows: winget install ffmpeg · macOS: brew install ffmpeg · "
                  f"Linux: sudo apt install ffmpeg{C.END}")
    rt, _ = find_js_runtime()
    if rt:
        good(f"JavaScript runtime: {rt}")
    elif IS_TERMUX:
        warn("No Node.js — YouTube may show fewer formats.")
        print(f"{C.DIM}    Install it:  pkg install nodejs{C.END}")
    else:
        warn("No Deno/Node found — YouTube may show fewer formats. Deno is recommended (deno.com).")
    if IS_TERMUX:
        ensure_termux_storage(cfg)
        if not shutil.which("termux-notification"):
            note("Optional: Termux:API app + 'pkg install termux-api'\n  → paste with p, notifications, Gallery refresh")
        prefix = Path(os.environ.get("PREFIX", "/data/data/com.termux/files/usr"))
        if not (prefix / "bin" / "adaona").exists():
            note("Press t once to share links from other apps into Adaona.")
    status, msg = network_check(None, cfg.get("proxy", ""))
    (good if status == "ok" else bad)(msg)
    note(f"Saving to: {cfg['download_dir']}")
    rule()


def handle_cli_flags() -> list[str]:
    """Handles --version/--license/--help/--setup-termux; returns any links passed on the command line."""
    argv = sys.argv[1:]
    args = {a.lower() for a in argv}
    if args & {"-v", "--version"}:
        print(f"{APP_NAME} {APP_VERSION} · {COPYRIGHT} · MIT License")
        sys.exit(0)
    if args & {"--license", "--licence"}:
        print(LICENSE_TEXT)
        sys.exit(0)
    if args & {"-h", "--help"}:
        print(__doc__)
        sys.exit(0)
    if "--setup-termux" in args:
        termux_setup(load_config())
        sys.exit(0)
    # `--url "<shared text>"` comes from the Android share menu; plain links work too
    return extract_urls(" ".join(a for a in argv if a.lower() != "--url"))


def prompt_line() -> str:
    if narrow():
        hint = "q quit · p paste · s settings · ? help"
    else:
        hint = "q/e quit · p paste · s settings · h history · n net test · u update · a about · ? help"
    return f"{C.BOLD}🔗 Paste a link{C.END} {C.DIM}({hint}){C.END}\n{gradient('adaona ❯')} "


def download_links(urls: list[str], cfg: dict) -> None:
    for i, u in enumerate(urls, 1):
        if len(urls) > 1:
            print(f"\n{C.BOLD}Link {i}/{len(urls)}{C.END}")
        safe_process(u, cfg)


def main() -> None:
    global yt_dlp
    _setup_terminal()
    shared = handle_cli_flags()
    check_python()
    yt_dlp = ensure_yt_dlp()
    cfg = load_config()
    startup(cfg)
    if shared:   # opened from the share menu or with links on the command line
        note(f"Got {len(shared)} link(s) — starting.")
        download_links(shared, cfg)
    while True:
        print()
        try:
            raw = input(prompt_line()).strip()
        except (KeyboardInterrupt, EOFError):
            print()
            break
        if not raw:
            continue
        cmd = raw.lower()
        if cmd in ("q", "e", "quit", "exit"):
            break
        if cmd == "s":
            settings_menu(cfg)
            continue
        if cmd == "h":
            show_history()
            continue
        if cmd == "n":
            network_test(cfg)
            continue
        if cmd == "u":
            update_ytdlp()
            continue
        if cmd in ("?", "help"):
            print(HELP + (TERMUX_HELP if IS_TERMUX else "") + "\n" + HELP_FOOTER)
            continue
        if cmd in ("a", "about"):
            show_about()
            continue
        if cmd == "t":
            termux_setup(cfg)
            continue
        if cmd == "p":
            clip = read_clipboard()
            urls = extract_urls(clip or "")
            if urls:
                note("From clipboard: " + ", ".join(u[:60] for u in urls))
                download_links(urls, cfg)
            elif clip:
                warn("The clipboard has text but no link in it.")
            else:
                warn("Couldn't read the clipboard (or it's empty).")
            continue

        urls = extract_urls(raw)
        if urls:
            download_links(urls, cfg)
        else:
            try:
                if ask_yes_no(f"That's not a link. Search YouTube for “{raw}”?", True):
                    u = search_youtube(raw, cfg)
                    if u:
                        safe_process(u, cfg)
            except KeyboardInterrupt:
                print()
    goodbye()


if __name__ == "__main__":
    main()
