# Word Blind
# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later
# Free software under the GNU General Public License v3 or later, without any warranty. See LICENSE.
# Third-party software and word data have their own licences. See CREDITS.md.

import os
import sys
import time
import threading
import subprocess
import tempfile
import re
import asyncio
import json
import urllib.request
import urllib.parse
import zipfile
import shutil
import random
import gzip
import bisect
import webbrowser
import base64
import io
from xml.sax.saxutils import escape as xml_escape
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont


# =====================================================================
# SUPPORT FOR THE PACKAGED .EXE
# =====================================================================
# A windowed .exe has no console, and download progress bars crash without one
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")


def app_data_dir():
    """Where settings are saved: next to the script, or in AppData for the .exe."""
    if not getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(__file__))
    folder = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "DyslexiaAssistant")
    os.makedirs(folder, exist_ok=True)
    return folder


# The helper modules live in the folder 'dyslexia_app' next to this file
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dyslexia_app.core.logsetup import setup_logging, get_logger, swallowed as _swallowed  # noqa: E402

LOG_FILE = setup_logging(app_data_dir())  # a rotating log file: what went wrong, and where
LOG = get_logger("app")


def apply_app_icon(root, dark=True):
    """The black logo is used for the windows and the taskbar in both themes."""
    folder = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    icon = os.path.join(folder, "app.ico")
    if sys.platform == "win32" and os.path.exists(icon):
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WordBlind.App")
            root.iconbitmap(default=icon)
        except Exception as e:
            print("Icon note:", e)


def show_in_taskbar(root):
    """The toolbar has no window frame, so Windows must be asked to give it a taskbar button."""
    if sys.platform != "win32":
        return
    if root.state() == "withdrawn":  # first-run setup is still open
        root.after(1000, show_in_taskbar, root)
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
        ctypes.windll.user32.SetWindowLongW(hwnd, -20, (style & ~0x00000080) | 0x00040000)
        root.withdraw()
        root.after(50, root.deiconify)
    except Exception as e:
        print("Taskbar note:", e)


# The toolbar logos are stored inside the program, so no extra files are needed
TOOLBAR_LOGO_DARK = (
    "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"
)
TOOLBAR_LOGO_LIGHT = TOOLBAR_LOGO_DARK  # one logo for both themes


def make_toolbar_logo(size, dark):
    """Scales the 128 px logo straight to the wanted size with a high-quality filter."""
    try:
        from PIL import ImageFilter, ImageTk
        image = Image.open(io.BytesIO(base64.b64decode(TOOLBAR_LOGO_DARK if dark else TOOLBAR_LOGO_LIGHT))).convert("RGBA")
        image = image.resize((size, size), Image.LANCZOS)
        alpha = image.getchannel("A")
        image = image.filter(ImageFilter.UnsharpMask(radius=0.6, percent=40, threshold=2))
        image.putalpha(alpha)
        return ImageTk.PhotoImage(image)
    except Exception as e:
        print("Toolbar logo note:", e)
        return None


# =====================================================================
# PRIVACY: ONE GATE FOR EVERY ONLINE REQUEST
# =====================================================================
NET_STATE = {"offline_only": False, "online_translation": False, "online_voices": False}


def online_voices_allowed():
    """Microsoft's online voices (unofficial edge-tts connection) are used only when the person switched them on
    AND Offline only is off. They are off by default."""
    return bool(NET_STATE["online_voices"]) and not NET_STATE["offline_only"]


def _saved_offline_only():
    """Reads the privacy switch before anything else runs (e.g. package installs)."""
    base = app_data_dir()
    for name in ("dyslexia_assistant_copy_data.json", "dyslexia_assistant_copy_data.json.bak",
                 "dyslexia_assistant_data.json"):
        try:
            with open(os.path.join(base, name), "r", encoding="utf-8") as f:
                return bool(json.load(f).get("offline_only", False))
        except Exception:
            continue
    return False


NET_STATE["offline_only"] = _saved_offline_only()


def is_local_url(url):
    return (urllib.parse.urlparse(url).hostname or "") in ("localhost", "127.0.0.1", "::1")


def online_urlopen(req, timeout):
    """urlopen that refuses to leave this computer while offline-only mode is on."""
    url = getattr(req, "full_url", req)
    if NET_STATE["offline_only"] and not is_local_url(url):
        raise OSError("Blocked: offline-only mode is on")
    return urllib.request.urlopen(req, timeout=timeout)


# Auto-check and import core dependencies safely
def ensure_packages():
    # Skip runtime pip installs when packaged as a frozen .exe (e.g. PyInstaller)
    if getattr(sys, "frozen", False) or NET_STATE["offline_only"]:
        return
    required = {
        "pyperclip": "pyperclip",
        "keyboard": "keyboard",
        "sounddevice": "sounddevice",
        "soundfile": "soundfile",
        "numpy": "numpy",
        "edge_tts": "edge-tts",
        "wordfreq": "wordfreq",
        "PIL": "Pillow",
        "rapidocr_onnxruntime": "rapidocr-onnxruntime",
        "pyphen": "pyphen"
    }
    missing = []
    for mod, pkg in required.items():
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"Installing required packages: {', '.join(missing)}...")
        subprocess.call([sys.executable, "-m", "pip", "install", *missing])

    # Optional packages (installed best-effort without blocking startup): offline dictation, PDF files and
    # Windows UI Automation. The program works without them and says so when a feature needs one.
    optional = [("faster_whisper", "faster-whisper"), ("pypdf", "pypdf")]
    if sys.platform == "win32":
        optional.append(("uiautomation", "uiautomation"))
    for mod, pkg in optional:
        try:
            __import__(mod)
        except ImportError:
            try:
                subprocess.call([sys.executable, "-m", "pip", "install", "--quiet", pkg])
            except Exception:
                _swallowed()
        except Exception:
            LOG.exception("The optional package %s is installed but does not load", pkg)


ensure_packages()

import numpy as np
import pyperclip
import keyboard
import edge_tts
import sounddevice as sd
import soundfile as sf
from PIL import Image, ImageGrab, ImageOps
from wordfreq import top_n_list

try:
    import pyphen
except Exception:
    pyphen = None

from dyslexia_app.audio.pauses import add_pauses, LEVELS as PAUSE_LEVELS  # noqa: E402
from dyslexia_app.audio.mixed import mix_languages, PROMPTS as MIXED_PROMPTS  # noqa: E402
from dyslexia_app.core.workers import UiQueue  # noqa: E402
from dyslexia_app.core.settings_store import write_json_atomic, as_float, as_int  # noqa: E402
from dyslexia_app.core import preferences as _prefs  # noqa: E402
from dyslexia_app.core import hotkeys as _hotkeys  # noqa: E402
from dyslexia_app.llm import engine as _llm_engine, textdiff as _textdiff  # noqa: E402
from dyslexia_app.integrations import uia as _uia, sendinput as _sendinput, pdf as _pdf_tools  # noqa: E402
from dyslexia_app.integrations.clipboard_guard import CLIP_LOCK, safe_copy, safe_paste  # noqa: E402
from dyslexia_app.integrations.keychar import typed_char as _typed_char, WILDCARDS as _WILDCARDS  # noqa: E402
from dyslexia_app.ocr.engine import make_lazy_engine  # noqa: E402
from dyslexia_app.prediction import wildcards as _wild  # noqa: E402
from dyslexia_app.prediction.ngrams import NgramModel  # noqa: E402
from dyslexia_app.ui.geometry import (clamp_into, clip_field, dock_position, fit_font_size, follow_caret, glide_points,  # noqa: E402
                                      dock_side, grow_box, nudge_caret, pick_line, place_inline, place_side, typed_columns, wrap_caret, limit_right)
from dyslexia_app.ui.loading import LoadingNotice  # noqa: E402
from dyslexia_app.ui.dragorder import DragOrderList as _DragOrderList  # noqa: E402
from dyslexia_app.ui.pdf_window import PdfReaderWindow  # noqa: E402

# Heavy parts load the first time they are used, not at start-up. The window shows a notice while they load.
LOADING_HOOK = [None]


def close_splash():
    """Closes the start-up picture of the built program (made by PyInstaller's --splash), once the window is ready."""
    try:
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass  # not the built program: there is no start-up picture
DICTATION_MODELS = ["base", "small", "medium", "large-v3-turbo"]
DICTATION_DOWNLOAD = {"base": "150 MB", "small": "480 MB", "medium": "1.5 GB", "large-v3-turbo": "1.6 GB"}
PANEL_MODES = ["docked", "free"]


def _on_lazy_state(name, state):
    hook = LOADING_HOOK[0]
    if hook is not None:
        try:
            hook(name, state)
        except Exception:
            _swallowed()


RAPID_OCR = make_lazy_engine(on_state=_on_lazy_state)  # RapidOCR is created on the first picture

try:
    import pytesseract
    default_tess = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(default_tess):
        pytesseract.pytesseract.tesseract_cmd = default_tess
except Exception:
    pytesseract = None

try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    _swallowed()


# =====================================================================
# UI LOCALIZATION TABLE (ENGLISH & DANISH MENU MODES)
# =====================================================================
UI_STRINGS = {
    "en": {
        "reader_offline": "Offline: using Windows voice",
        "mic_error_title": "No microphone",
        "mic_error_text": "The microphone could not be opened. Check that one is connected and that this app is allowed to use it.",
        "reader_error": "Voice unavailable – check internet",
        "settings_title": "Settings - Word Blind",
        "settings_heading": "Settings",
        "settings_sub": "Customize voice, language, mini bar, and writing helpers",
        "sec_lang_voice": "Language & Voice",
        "sec_mini_mode": "Custom Mini Mode",
        "sec_helpers": "Writing & Reading Helpers",
        "menu_language": "Menu Language:",
        "reading_speed": "Reading Speed: {speed:.2f}x",
        "voice_label": "Reading Voice:",
        "mini_auto": "Use Custom Mini Mode when toggling mini bar",
        "mini_tools_label": "Tools in Mini Mode:",
        "tool_read": "Read",
        "tool_speak": "Speak",
        "tool_words": "Words",
        "tool_note": "Note",
        "tool_menu": "Menu",
        "mini_show_brand": "Show logo",
        "mini_show_close": "Show close (✕) button",
        "mini_logo_only": "Show only the logo (no buttons)",
        "theme_follow": "Match my computer (light or dark mode)",
        "mini_preview_btn": "Apply & Preview Mini Mode",
        "math_mode": "Math Mode (prioritize math class words in word suggestions)",
        "hover_speak": "Read word suggestions out loud when mouse hovers over word",
        "space_on_word": "Add a space bar after pressing a word in word suggestions",
        "footer_info": "Global Dictation Shortcut: Ctrl + Shift + Space  •  Auto-Save Enabled",
        "sample_voice": "Hello! This is my natural English reading voice.",
        "math_on": "Math mode is on for word suggestions.",
        "math_off": "Math mode is off.",
        "hover_on": "Reading word suggestions out loud when hovering is on.",
        "hover_off": "Reading word suggestions out loud is off.",
        "space_on": "Adding a space bar after pressing a word suggestion is on.",
        "space_off": "Adding a space bar after pressing a word suggestion is off.",
        "lang_switched": "Switched to English mode.",
        "read_lbl": "Read",
        "stop_lbl": "Stop",
        "speak_lbl": "Speak",
        "listening_lbl": "Listening",
        "words_lbl": "Words",
        "note_lbl": "Note",
        "menu_lbl": "Menu",
        "pic_to_read": "Picture to Read",
        "settings_btn": "Settings",
        "reading_banner": "Reading Aloud",
        "no_pic_text": "No text is available in that picture.",
        "no_clear_pic_text": "No clear text is available in that picture.",
        "timer_done": "Time is up! Great job on your homework session.",
        "timer_label": "Homework Timer:",
        "start_btn": "▶ Start",
        "pause_btn": "⏸ Pause",
        "note_tab": "📝 Note",
        "todo_tab": "✓ To-Do",
        "dict_tab": "📚 Dictionary",
        "grammar_tab": "✍ Grammar Fix",
        "notepad_title": "Word Blind Notepad",
        "dictate_btn": "🎙 Dictate",
        "stop_dictate_btn": "⏹ Stop Dictating",
        "read_note_btn": "🔊 Read Note",
        "copy_all_btn": "📋 Copy All",
        "add_btn": "+ Add",
        "clear_done_btn": "🗑 Clear Completed",
        "define_btn": "Define",
        "play_btn": "▶ Play",
        "dict_placeholder": "Type a word and press Define to read its meaning, then click ▶ Play if you want it read out loud.",
        "dict_looking_up": "Looking up '{word}'...",
        "dict_not_found": "No definition found for '{word}'.",
        "dict_common_word": "{word}: Common English word.",
        "grammar_heading": "Grammar & Spelling Fixer",
        "grammar_placeholder": "Paste or type text here (e.g. 'mi bast firend is Bob' or 'i wrote this cilarly yesterday')...",
        "grammar_fix_btn": "✨ Fix Grammar",
        "grammar_delete_btn": "🗑 Delete",
        "grammar_older_btn": "← Older",
        "grammar_newer_btn": "Newer →",
        "grammar_history_fmt": "Version {idx}/{total}",
        "grammar_preview_badge": "PREVIEW • Improved Version",
        "grammar_fixed_badge": "FIXED • Spelling & Grammar",
        "grammar_send_note_btn": "📝 Put in Note",
        "grammar_play_btn": "▶ Play",
        "grammar_copy_btn": "📋 Copy",
        "grammar_changes_none": "No spelling or grammar issues found.",
        "grammar_changes_fmt": "Fixed {count} item(s): {summary}",
        "run_setup_btn": "✨ Run Start Setup",
        "save_settings_btn": "💾 Save settings",
        "save_settings_done": "✓ Settings saved",
        "save_settings_failed": "⚠ Could not save. See the log file.",
        "setup_title": "Welcome Setup - Word Blind",
        "setup_step_of": "Step {step} of 6",
        "setup_back": "← Back",
        "setup_next": "Next →",
        "setup_finish": "🚀 Open App",
        "setup_s1_sub": "Choose your preferred language to get started",
        "setup_s2_title": "Voice & Reading Speed",
        "setup_s2_sub": "Pick a natural reading voice and test how fast it reads",
        "setup_s2_sample": "Today is a wonderful day.",
        "setup_s2_try_btn": "▶ Try Voice",
        "setup_s3_title": "Writing & Reading Helpers",
        "setup_s3_sub": "Choose how word suggestions help you while typing",
        "setup_s4_title": "Custom Mini Mode",
        "setup_s4_sub": "Choose which tools appear when you shrink the toolbar",
        "setup_s5_title": "You are ready to use the app!",
        "setup_s5_sub": "Your settings are saved automatically. You can always change them later in Settings.",
        "sec_theme": "Appearance Theme",
        "theme_label": "Theme Mode:",
        "theme_light": "☀ Light Mode",
        "theme_dark": "🌙 Dark Mode",
        "theme_switched_light": "Switched to light mode.",
        "theme_switched_dark": "Switched to dark mode.",
        "sec_custom_vocab": "Personal / Custom Vocabulary",
        "custom_vocab_desc": "Add classmates, teachers, subjects, or technical terms to prioritize in word suggestions:",
        "custom_vocab_placeholder": "Enter word or name...",
        "custom_vocab_added": "Added '{word}' to your personal vocabulary.",
        "custom_vocab_empty": "No custom words added yet.",
        "syllable_btn": "🔤 Syllables",
        "syllable_off_btn": "🔤 Normal",
        "export_btn": "💾 Export",
        "export_title": "Export Text",
        "export_title": "Export Text",
        "export_done": "Exported file successfully.",
        "sec_system_mode": "System & Function Mode",
        "system_off_no_fn": "Turn off system without function (disable active helpers while keeping menu & export)",
        "system_off_notice": "System helpers turned off.",
        "system_on_notice": "System helpers turned on.",
        "system_off_badge": "SYSTEM OFF (NO FUNCTION)",
        "da_to_en_badge": "DA → EN",
    },
    "da": {
        "reader_offline": "Offline: bruger Windows-stemme",
        "mic_error_title": "Ingen mikrofon",
        "mic_error_text": "Mikrofonen kunne ikke åbnes. Tjek, at der er sluttet en til, og at appen må bruge den.",
        "reader_error": "Stemmen virker ikke – tjek internet",
        "settings_title": "Indstillinger - Word Blind",
        "settings_heading": "Indstillinger",
        "settings_sub": "Tilpas stemme, sprog, minilinje og skrivehjælp",
        "sec_lang_voice": "Sprog og stemme",
        "sec_mini_mode": "Tilpasset minitilstand",
        "sec_helpers": "Skrive- og læsehjælp",
        "menu_language": "Menusprog:",
        "reading_speed": "Læsehastighed: {speed:.2f}x",
        "voice_label": "Læsestemme:",
        "mini_auto": "Brug tilpasset minitilstand ved skift til minilinje",
        "mini_tools_label": "Værktøjer i minitilstand:",
        "tool_read": "Læs",
        "tool_speak": "Tal",
        "tool_words": "Ord",
        "tool_note": "Note",
        "tool_menu": "Menu",
        "mini_show_brand": "Vis logo",
        "mini_show_close": "Vis luk-knap (✕)",
        "mini_logo_only": "Vis kun logoet (ingen knapper)",
        "theme_follow": "Følg min computer (lys eller mørk tilstand)",
        "mini_preview_btn": "Anvend og vis minitilstand",
        "math_mode": "Matematiktilstand (prioritér matematikord i ordforslag)",
        "hover_speak": "Læs ordforslag højt, når musen føres over et ord",
        "space_on_word": "Tilføj mellemrum efter tryk på et ordforslag",
        "footer_info": "Global diktering: Ctrl + Shift + Mellemrum  •  Automatisk gemning aktiv",
        "sample_voice": "Hej! Dette er min naturlige danske læsestemme.",
        "math_on": "Matematiktilstand er slået til for ordforslag.",
        "math_off": "Matematiktilstand er slået fra.",
        "hover_on": "Højtlæsning af ordforslag ved mus over ord er slået til.",
        "hover_off": "Højtlæsning af ordforslag er slået fra.",
        "space_on": "Mellemrum efter valgt ordforslag er slået til.",
        "space_off": "Mellemrum efter valgt ordforslag er slået fra.",
        "lang_switched": "Skiftet til dansk tilstand.",
        "read_lbl": "Læs",
        "stop_lbl": "Stop",
        "speak_lbl": "Tal",
        "listening_lbl": "Lytter",
        "words_lbl": "Ord",
        "note_lbl": "Note",
        "menu_lbl": "Menu",
        "pic_to_read": "Billede til oplæsning",
        "settings_btn": "Indstillinger",
        "reading_banner": "Læser højt",
        "no_pic_text": "Der er ingen tekst i det billede.",
        "no_clear_pic_text": "Der er ingen tydelig tekst i det billede.",
        "timer_done": "Tiden er gået! Godt klaret med lektierne.",
        "timer_label": "Lektietimer:",
        "start_btn": "▶ Start",
        "pause_btn": "⏸ Pause",
        "note_tab": "📝 Note",
        "todo_tab": "✓ Huskeliste",
        "dict_tab": "📚 Ordbog",
        "grammar_tab": "✍ Grammatik",
        "notepad_title": "Word Blind-notesblok",
        "dictate_btn": "🎙 Dikter",
        "stop_dictate_btn": "⏹ Stop diktering",
        "read_note_btn": "🔊 Læs note",
        "copy_all_btn": "📋 Kopiér alt",
        "add_btn": "+ Tilføj",
        "clear_done_btn": "🗑 Ryd udførte",
        "define_btn": "Slå op",
        "play_btn": "▶ Afspil",
        "dict_placeholder": "Skriv et ord og tryk på Slå op for at se betydningen, og klik derefter på ▶ Afspil for oplæsning.",
        "dict_looking_up": "Slår '{word}' op...",
        "dict_not_found": "Ingen definition fundet for '{word}'.",
        "dict_common_word": "{word}: Dansk ord i ordforrådet (da-DK).",
        "grammar_heading": "Grammatik- og stavehjælp",
        "grammar_placeholder": "Indsæt eller skriv tekst her (fx 'jeg har læst en bog og vi cykler i dag')...",
        "grammar_fix_btn": "✨ Ret grammatik",
        "grammar_delete_btn": "🗑 Slet",
        "grammar_older_btn": "← Ældre",
        "grammar_newer_btn": "Nyere →",
        "grammar_history_fmt": "Version {idx}/{total}",
        "grammar_preview_badge": "FORHÅNDSVISNING • Forbedret tekst",
        "grammar_fixed_badge": "RETTET • Stavning & grammatik",
        "grammar_send_note_btn": "📝 Indsæt i Note",
        "grammar_play_btn": "▶ Afspil",
        "grammar_copy_btn": "📋 Kopiér",
        "grammar_changes_none": "Ingen stave- eller grammatikfejl fundet.",
        "grammar_changes_fmt": "Rettede {count} ting: {summary}",
        "run_setup_btn": "✨ Start opsætningsguide",
        "save_settings_btn": "💾 Gem indstillinger",
        "save_settings_done": "✓ Indstillinger gemt",
        "save_settings_failed": "⚠ Kunne ikke gemme. Se logfilen.",
        "setup_title": "Velkommen - Opsætning af Word Blind",
        "setup_step_of": "Trin {step} af 6",
        "setup_back": "← Tilbage",
        "setup_next": "Næste →",
        "setup_finish": "🚀 Åbn app",
        "setup_s1_sub": "Vælg dit foretrukne sprog for at komme i gang",
        "setup_s2_title": "Læsestemme og læsehastighed",
        "setup_s2_sub": "Vælg din stemme og prøv oplæsningen",
        "setup_s2_sample": "I dag er en vidunderlig dag.",
        "setup_s2_try_btn": "▶ Prøv stemme",
        "setup_s3_title": "Skrive- og læsehjælp",
        "setup_s3_sub": "Vælg hvordan ordforslag skal hjælpe dig, når du skriver",
        "setup_s4_title": "Minitilstand",
        "setup_s4_sub": "Vælg hvilke værktøjer der skal vises i din minilinje",
        "setup_s5_title": "Nu er du klar til at bruge appen!",
        "setup_s5_sub": "Dine indstillinger er gemt automatisk. Du kan altid ændre dem under Indstillinger.",
        "sec_theme": "Udseende og tema",
        "theme_label": "Tematilstand:",
        "theme_light": "☀ Lys tilstand",
        "theme_dark": "🌙 Mørk tilstand",
        "theme_switched_light": "Skiftet til lys tilstand.",
        "theme_switched_dark": "Skiftet til mørk tilstand.",
        "sec_custom_vocab": "Personligt ordforråd",
        "custom_vocab_desc": "Tilføj klassekammerater, lærere, fag eller fagord, så de vises øverst i ordforslag:",
        "custom_vocab_placeholder": "Skriv ord eller navn...",
        "custom_vocab_added": "Tilføjede '{word}' til dit personlige ordforråd.",
        "custom_vocab_empty": "Ingen egne ord tilføjet endnu.",
        "syllable_btn": "🔤 Stavelser",
        "syllable_off_btn": "🔤 Normal",
        "export_btn": "💾 Eksportér",
        "export_title": "Eksportér tekst",
        "export_title": "Eksportér tekst",
        "export_done": "Filen blev eksporteret.",
        "sec_system_mode": "System- og funktionstilstand",
        "system_off_no_fn": "Slå system fra uden funktion (slår hjælpefunktioner fra, men bevarer menu og eksport)",
        "system_off_notice": "Systemfunktioner er slået fra.",
        "system_on_notice": "Systemfunktioner er slået til.",
        "system_off_badge": "SYSTEM FRA (UDEN FUNKTION)",
        "da_to_en_badge": "DA → EN",
    }
}

# =====================================================================
# SYLLABLE SPLITTER & DOCX EXPORT HELPERS
# =====================================================================
class SyllableSplitter:
    def __init__(self):
        self._dic_en = None
        self._dic_da = None
        if pyphen is not None:
            try:
                self._dic_en = pyphen.Pyphen(lang="en_US")
            except Exception:
                try:
                    self._dic_en = pyphen.Pyphen(lang="en")
                except Exception:
                    self._dic_en = None
            try:
                self._dic_da = pyphen.Pyphen(lang="da_DK")
            except Exception:
                try:
                    self._dic_da = pyphen.Pyphen(lang="da")
                except Exception:
                    self._dic_da = None

    def split_word(self, word, lang="en"):
        if not word or len(word) < 4:
            return word
        dic = self._dic_da if lang == "da" else self._dic_en
        if dic is not None:
            try:
                res = dic.inserted(word, hyphen="·")
                if "·" in res:
                    return res
            except Exception:
                _swallowed()
        # Lightweight vowel-cluster heuristic fallback
        vowels = "aeiouyæøåAEIOUYÆØÅ"
        parts = []
        cur = ""
        for idx, ch in enumerate(word):
            cur += ch
            if (
                ch in vowels
                and idx + 2 < len(word)
                and word[idx + 1] not in vowels
                and word[idx + 2] in vowels
                and len(cur) >= 2
            ):
                parts.append(cur)
                cur = ""
        if cur:
            if parts and len(cur) == 1:
                parts[-1] += cur
            else:
                parts.append(cur)
        return "·".join(parts) if len(parts) > 1 else word

    def split_text(self, text, lang="en"):
        if not text:
            return text
        return re.sub(
            r"[A-Za-zæøåÆØÅ]{4,}",
            lambda m: self.split_word(m.group(0), lang=lang),
            text
        )


_syllable_splitter = SyllableSplitter()


def export_text_to_file(filepath, content):
    """Exports text directly to .txt or a valid Office Open XML .docx file."""
    clean_content = content or ""
    if filepath.lower().endswith(".docx"):
        paragraphs = clean_content.splitlines() or [""]
        para_xml = []
        for p in paragraphs:
            safe_p = xml_escape(p)
            para_xml.append(
                f'<w:p><w:r><w:rPr><w:rFonts w:ascii="Verdana" w:hAnsi="Verdana"/><w:sz w:val="24"/></w:rPr>'
                f'<w:t xml:space="preserve">{safe_p}</w:t></w:r></w:p>'
            )
        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:body>{"".join(para_xml)}<w:sectPr/></w:body></w:document>'
        )
        content_types_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        )
        rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/>'
            '</Relationships>'
        )
        with zipfile.ZipFile(filepath, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types_xml)
            zf.writestr("_rels/.rels", rels_xml)
            zf.writestr("word/document.xml", document_xml)
    else:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(clean_content)


# =====================================================================
# BUILT-IN DANISH DICTIONARY FALLBACK + DDO (ORDNET.DK) LOOKUP HELPER
# =====================================================================
DANISH_MINI_DICTIONARY = {
    "jeg": "(stedord / pronomen) Den talende eller skrivende person selv (1. person ental).\nEksempel: \"Jeg læser en god bog i dag.\"",
    "du": "(stedord / pronomen) Den person man taler eller skriver til (2. person ental).\nEksempel: \"Kan du hjælpe mig med opgaven?\"",
    "han": "(stedord / pronomen) En mandlig person eller hankønsvæsen (3. person ental).\nEksempel: \"Han cykler til skole hver morgen.\"",
    "hun": "(stedord / pronomen) En kvindelig person eller hunkønsvæsen (3. person ental).\nEksempel: \"Hun skriver en historie på computeren.\"",
    "vi": "(stedord / pronomen) Den talende sammen med en eller flere andre (1. person flertal).\nEksempel: \"Vi arbejder sammen i gruppen.\"",
    "de": "(stedord / pronomen) Flere personer eller ting (3. person flertal) – eller høflig tiltale.\nEksempel: \"De glæder sig til ferien.\"",
    "det": "(stedord / pronomen) Bruges om et intetkønsord eller som formelt subjekt.\nEksempel: \"Det er dejligt vejr i dag.\"",
    "den": "(stedord / kendeord) Bruges om et fælleskønsord i ental.\nEksempel: \"Den bog er meget spændende.\"",
    "en": "(kendeord / talord) Ubestemt artikel for fælleskønsord eller tallet 1.\nEksempel: \"Jeg har en rød blyant.\"",
    "et": "(kendeord / talord) Ubestemt artikel for intetkønsord eller tallet 1.\nEksempel: \"Vi bor i et gult hus.\"",
    "og": "(bindeord / konjunktion) Forbinder ord, led eller sætninger med hinanden.\nEksempel: \"Vi købte æbler og bananer.\"",
    "men": "(bindeord / konjunktion) Udtrykker en modsætning eller begrænsning.\nEksempel: \"Jeg ville gerne med, men jeg havde lektier.\"",
    "fordi": "(bindeord / konjunktion) Angiver årsag eller begrundelse.\nEksempel: \"Jeg tog jakke på, fordi det var koldt.\"",
    "hvad": "(spørgende stedord) Bruges til at spørge om ting, forhold eller handlinger.\nEksempel: \"Hvad betyder dette ord?\"",
    "hvordan": "(spørgende biord) På hvilken måde eller hvordan noget foregår.\nEksempel: \"Hvordan løser man ligningen?\"",
    "hvorfor": "(spørgende biord) Af hvilken grund eller årsag.\nEksempel: \"Hvorfor er himlen blå?\"",
    "er": "(udsagnsord / verbum, nutid af 'være') Eksisterer, befinder sig eller har en bestemt egenskab.\nEksempel: \"København er Danmarks hovedstad.\"",
    "har": "(udsagnsord / verbum, nutid af 'have') Ejer, besidder eller oplever noget.\nEksempel: \"Jeg har to søskende.\"",
    "kan": "(udsagnsord / verbum, nutid af 'kunne') Har evne, mulighed eller tilladelse til noget.\nEksempel: \"Jeg kan godt læse teksten selv.\"",
    "skal": "(udsagnsord / verbum, nutid af 'skulle') Udtrykker pligt, plan eller fremtid.\nEksempel: \"Vi skal aflevere opgaven i morgen.\"",
    "vil": "(udsagnsord / verbum, nutid af 'ville') Ønsker, har til hensigt eller kommer til.\nEksempel: \"Jeg vil gerne øve mig i dansk.\"",
    "ordbog": "(navneord / substantiv, en) Bog eller digital opslagstjeneste med ord og deres betydning, stavning og bøjning.\nEksempel: \"Jeg slår svære ord op i ordbogen.\"",
    "ordblind": "(tillægsord / adjektiv) Som har vanskeligt ved at læse og stave ord sikkert (dyslektisk).\nEksempel: \"Hjælpeværktøjer gør det lettere at læse, når man er ordblind.\"",
    "ligning": "(navneord / substantiv, en) Matematisk udtryk hvor to størrelser er forbundet med et lighedstegn (=).\nEksempel: \"Løs ligningen 2x + 4 = 10.\"",
    "brøk": "(navneord / substantiv, en) Tal skrevet som en tæller over en nævner adskilt af en brøkstreg.\nEksempel: \"En halv skrives som brøken 1/2.\"",
    "trekant": "(navneord / substantiv, en) Geometrisk figur med tre sider og tre vinkler.\nEksempel: \"Vinkelsummen i en trekant er 180 grader.\"",
    "areal": "(navneord / substantiv, et) Størrelsen af en flade målt i f.eks. kvadratmeter eller kvadratcentimeter.\nEksempel: \"Arealet af et rektangel er længde gange bredde.\"",
    "rumfang": "(navneord / substantiv, et) Hvor meget plads en tredimensionel figur fylder (volumen).\nEksempel: \"Beregn kassens rumfang i kubikcentimeter.\"",
}


def lookup_danish_dictionary_entry(raw_word):
    """Slår et dansk ord op i dansk Wiktionary og den lokale danske ordbog."""
    w = (raw_word or "").strip().lower()
    if not w:
        return ""

    # 1. Forsøg Dansk Wiktionary (da.wiktionary.org)
    try:
        wiki_url = (
            "https://da.wiktionary.org/w/api.php?action=query&prop=extracts"
            f"&explaintext=1&format=json&titles={urllib.parse.quote(w)}"
        )
        req = urllib.request.Request(wiki_url, headers={"User-Agent": "Mozilla/5.0"})
        with online_urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        pages = ((payload.get("query") or {}).get("pages") or {})
        for page_id, p in pages.items():
            if str(page_id) == "-1":
                continue
            ext = (p.get("extract") or "").strip()
            if ext:
                filtered = []
                for ln in ext.splitlines():
                    s_ln = ln.strip()
                    if not s_ln or s_ln.startswith("=="):
                        continue
                    filtered.append(s_ln)
                    if len(filtered) >= 4:
                        break
                if filtered:
                    return f"{w.capitalize()}\n" + "\n".join(filtered) + "\nKilde: Dansk Wiktionary (da.wiktionary.org), CC BY-SA 4.0"
    except Exception:
        _swallowed()

    # 2. Indbygget dansk kerneordbog som offline fallback
    if w in DANISH_MINI_DICTIONARY:
        return f"{w.capitalize()}\n{DANISH_MINI_DICTIONARY[w]}"

    return ""




DA_TO_EN_PHRASES = {
    "hej": "hi",
    "hej med dig": "hi there",
    "godmorgen": "good morning",
    "godaften": "good evening",
    "tak": "thanks",
    "mange tak": "thank you very much",
    "undskyld": "sorry",
    "jeg hedder": "my name is",
    "jeg er": "i am",
    "jeg har": "i have",
    "jeg kan": "i can",
    "jeg vil": "i want to",
    "jeg skal": "i need to",
    "jeg elsker": "i love",
    "jeg kan lide": "i like",
    "jeg læser": "i am reading",
    "jeg skriver": "i am writing",
    "jeg laver lektier": "i am doing homework",
    "hvad hedder du": "what is your name",
    "hvordan har du det": "how are you",
    "hvorfor": "why",
    "hvordan": "how",
    "hvad": "what",
    "hvor": "where",
    "hvornår": "when",
    "fordi": "because",
    "men": "but",
    "og": "and",
    "eller": "or",
    "ikke": "not",
    "ja": "yes",
    "nej": "no",
    "god": "good",
    "godt": "well",
    "stor": "big",
    "lille": "small",
    "ny": "new",
    "gammel": "old",
    "skole": "school",
    "klasse": "class",
    "lærer": "teacher",
    "ven": "friend",
    "venner": "friends",
    "bog": "book",
    "ordbog": "dictionary",
    "opgave": "task",
    "lektier": "homework",
    "ligning": "equation",
    "brøk": "fraction",
    "trekant": "triangle",
    "areal": "area",
    "rumfang": "volume",
    "i dag": "today",
    "i morgen": "tomorrow",
    "i går": "yesterday",
}

DA_TO_EN_WORDS = {
    "jeg": "i",
    "du": "you",
    "han": "he",
    "hun": "she",
    "vi": "we",
    "de": "they",
    "dem": "them",
    "mig": "me",
    "dig": "you",
    "ham": "him",
    "hende": "her",
    "os": "us",
    "min": "my",
    "mit": "my",
    "mine": "my",
    "din": "your",
    "dit": "your",
    "dine": "your",
    "sin": "his",
    "sit": "its",
    "sine": "their",
    "vores": "our",
    "deres": "their",
    "den": "the",
    "det": "it",
    "en": "a",
    "et": "a",
    "er": "is",
    "var": "was",
    "har": "have",
    "havde": "had",
    "kan": "can",
    "kunne": "could",
    "skal": "will",
    "skulle": "should",
    "vil": "want",
    "ville": "would",
    "bliver": "becomes",
    "blev": "became",
    "går": "goes",
    "gik": "went",
    "kommer": "comes",
    "kom": "came",
    "ser": "sees",
    "så": "saw",
    "siger": "says",
    "sagde": "said",
    "laver": "makes",
    "lavet": "made",
    "læser": "reads",
    "læste": "read",
    "skriver": "writes",
    "skrev": "wrote",
    "hjælper": "helps",
    "hjælp": "help",
    "med": "with",
    "til": "to",
    "fra": "from",
    "på": "on",
    "af": "of",
    "for": "for",
    "om": "about",
    "efter": "after",
    "før": "before",
    "hos": "at",
    "uden": "without",
    "mange": "many",
    "meget": "very",
    "også": "also",
    "nu": "now",
    "her": "here",
    "der": "there",
    "alle": "all",
    "noget": "something",
    "nogen": "someone",
    "altid": "always",
    "aldrig": "never",
    "måske": "maybe",
    "gerne": "gladly",
    "dag": "day",
    "tid": "time",
    "år": "year",
    "arbejde": "work",
    "svar": "answer",
    "spørgsmål": "question",
    "eksempel": "example",
    "ord": "word",
    "sætning": "sentence",
    "betydning": "meaning",
    "tekst": "text",
    "fil": "file",
    "eksportér": "export",
    "skifte": "switch",
    "tilstand": "mode",
    "uden": "without",
    "funktion": "function",
    "slå": "turn",
}


def translate_da_to_en(text):
    """Translates Danish text to English with a simple local word list.
    MyMemory online translation is used only if the user has switched it on in Settings."""
    src_txt = (text or "").strip()
    if not src_txt:
        return ""

    # Online translation is opt-in; the local fallback below needs no internet
    try:
        if not NET_STATE["online_translation"]:
            raise OSError("Online translation is switched off")
        q_url = (
            "https://api.mymemory.translated.net/get?q="
            f"{urllib.parse.quote(src_txt[:500])}&langpair=da|en"
        )
        req = urllib.request.Request(q_url, headers={"User-Agent": "DyslexiaAssistant/1.0"})
        with online_urlopen(req, timeout=2.5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        translated = ((payload.get("responseData") or {}).get("translatedText") or "").strip()
        if translated and translated.upper() != "MYMEMORY WARNING":
            return translated
    except Exception:
        _swallowed()

    # Local phrase + word-by-word Danish -> English fallback
    lines_out = []
    for line in src_txt.splitlines():
        norm_line = re.sub(r"\s+", " ", line).strip()
        if not norm_line:
            lines_out.append("")
            continue
        lower_clean = re.sub(r"[^a-zæøå0-9\s]", " ", norm_line.lower())
        lower_clean = re.sub(r"\s+", " ", lower_clean).strip()
        if lower_clean in DA_TO_EN_PHRASES:
            res_phrase = DA_TO_EN_PHRASES[lower_clean]
            if norm_line[0].isupper():
                res_phrase = res_phrase.capitalize()
            lines_out.append(res_phrase)
            continue

        # Multi-word phrase replacement inside sentence
        working = norm_line
        for p_da, p_en in sorted(DA_TO_EN_PHRASES.items(), key=lambda x: -len(x[0])):
            pat = re.compile(r"\b" + re.escape(p_da) + r"\b", flags=re.IGNORECASE)
            working = pat.sub(
                lambda m, rep=p_en: rep.capitalize() if m.group(0)[0].isupper() else rep,
                working
            )

        def _repl_word(m):
            tok = m.group(0)
            low_t = tok.lower()
            if low_t in DA_TO_EN_WORDS:
                mapped = DA_TO_EN_WORDS[low_t]
                if mapped == "i":
                    return "I"
                return mapped.capitalize() if tok[0].isupper() else mapped
            return tok

        translated_line = re.sub(r"[A-Za-zæøåÆØÅ]+", _repl_word, working)
        lines_out.append(translated_line)

    return "\n".join(lines_out)


# =====================================================================
# 1. NATURAL BILINGUAL TEXT-TO-SPEECH ENGINE (SENTENCE READER)
# =====================================================================
# Text is read one sentence at a time: speech starts quickly, the next
# sentence is prepared in the background, and the user can pause, skip,
# repeat, change speed or jump to any word while listening.
_ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "mr.", "mrs.", "ms.", "dr.", "prof.", "vs.", "approx.", "no.",
    "f.eks.", "bl.a.", "dvs.", "osv.", "m.m.", "ca.", "nr.", "kl.", "d.", "evt.", "pga.",
    "mht.", "ift.", "jf.", "hhv.", "inkl.", "ekskl.", "fx.", "st.", "hr.", "fr.",
}


def split_first_chunk(words, chunks, first_chars=100):
    """The first sentence is cut into two at a comma (or after about first_chars letters), so the voice has only
    a short piece to prepare before the first sound. The rest follows while that piece is playing."""
    if not chunks:
        return chunks
    start, end = chunks[0]
    total, cut, fallback = 0, None, None
    for i in range(start, end - 1):
        total += len(words[i]) + 1
        if total >= first_chars:
            fallback = i + 1
            break
        if total >= 35 and words[i].endswith((",", ";", ":")):
            cut = i + 1
    pick = cut or fallback
    if pick and pick - start >= 3 and end - pick >= 3:
        return [(start, pick), (pick, end)] + list(chunks[1:])
    return chunks


def split_reading_chunks(text, max_chars=260, first_chars=100):
    """Splits text into readable chunks. Returns (words, [(start_word, end_word), ...])."""
    words, chunks = [], []
    for line in (text or "").splitlines():
        line_words = line.split()
        if not line_words:
            continue
        base = len(words)
        words.extend(line_words)
        start = base
        length = 0
        for offset, w in enumerate(line_words):
            idx = base + offset
            length += len(w) + 1
            core = w.rstrip("\"'”’)]")
            ends = core.endswith((".", "!", "?", "…"))
            if ends and core.endswith("."):
                nxt = line_words[offset + 1] if offset + 1 < len(line_words) else ""
                if core.lower().lstrip("\"'“‘([") in _ABBREVIATIONS:
                    ends = False
                elif nxt[:1].islower():
                    ends = False
            too_long = length >= max_chars and (core.endswith((",", ";", ":")) or length >= max_chars + 100)
            if ends or too_long:
                chunks.append((start, idx + 1))
                start, length = idx + 1, 0
        if start < len(words):
            chunks.append((start, len(words)))
    return words, split_first_chunk(words, chunks, first_chars)


def _speech_key(s):
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def estimate_word_times(words, duration):
    """Start time of each word, estimated from word length and punctuation pauses."""
    weights = []
    for w in words:
        extra = 4.0 if w[-1:] in ".!?" else (2.0 if w[-1:] in ",;:" else 0.0)
        weights.append(max(1.5, len(_speech_key(w)) + 1.0) + extra)
    total = sum(weights) or 1.0
    times, acc = [], 0.0
    for wt in weights:
        times.append(duration * acc / total)
        acc += wt
    return times


def align_word_times(words, boundaries, duration):
    """Maps the voice's real word timings [(seconds, text), ...] onto the displayed words."""
    times = [None] * len(words)
    pointer = 0
    for offset, spoken in boundaries:
        key = _speech_key(spoken)
        if not key:
            continue
        for i in range(pointer, min(len(words), pointer + 5)):
            wk = _speech_key(words[i])
            if wk and (key in wk or wk in key):
                if times[i] is None:
                    times[i] = offset
                pointer = i
                break
    guess = estimate_word_times(words, duration)
    if not any(t is not None for t in times):
        return guess
    # Fill words without a timing by interpolating between their neighbours
    known = [(-1, 0.0)] + [(i, t) for i, t in enumerate(times) if t is not None] + [(len(words), duration)]
    for (i0, t0), (i1, t1) in zip(known, known[1:]):
        for i in range(i0 + 1, i1):
            times[i] = t0 + (t1 - t0) * (i - i0) / (i1 - i0)
    return times


class NaturalEnglishTTSEngine:
    def __init__(self):
        self.voice = "en-US-AvaMultilingualNeural"
        self.da_voice = "da-DK-ChristelNeural"
        self.language = "en"
        self.speed = 1.0
        self.is_playing = False
        self.is_paused = False
        self.notice = ""             # "offline" while a backup voice is in use, "error" if none works
        self.on_word_progress = None  # (word_index, word, full_text); index -1 = finished
        self.on_new_text = None       # (full_text) called when a new reading replaces the old one
        self.pause_scale = 1.0        # pause after punctuation: 0 = none, 1 = normal
        self._session_id = 0
        self._command = None          # pending ("sentence", delta) or ("word", index)
        self._lock = threading.Lock()

    def get_active_voice(self):
        return self.da_voice if self.language == "da" else self.voice

    def warm_up(self):
        """Prepares the online voice in the background (the first connection), so the first reading does not have to
        wait for it. Sends only the single word "Hi", and nothing at all when offline-only is on."""
        def run():
            try:
                if online_voices_allowed():
                    self._synth_edge(["Hi"], "Hi", self.da_voice if self.language == "da" else self.voice, 1.0)
            except Exception:
                _swallowed()
        threading.Thread(target=run, daemon=True, name="tts-warmup").start()

    # ---- playback controls ------------------------------------------
    def stop(self):
        with self._lock:
            self._session_id += 1
            self._command = None
            self.is_playing = False
            self.is_paused = False
        try:
            sd.stop()
        except Exception:
            _swallowed()

    def toggle_pause(self):
        if self.is_playing:
            self.is_paused = not self.is_paused

    def skip_sentence(self, delta):
        """delta: +1 next, -1 previous, 0 repeat the current sentence."""
        if self.is_playing:
            self._command = ("sentence", int(delta))
            self.is_paused = False

    def jump_to_word(self, word_idx):
        if self.is_playing:
            self._command = ("word", int(word_idx))
            self.is_paused = False

    def speak(self, text, on_finish=None, language=None):
        full_text = (text or "").strip()
        words, chunks = split_reading_chunks(full_text)
        if not words:
            if on_finish:
                on_finish()
            return
        self.stop()
        with self._lock:
            self._session_id += 1
            session = self._session_id
            self.is_playing = True
            self.notice = ""
        if self.on_new_text:
            try:
                self.on_new_text(full_text)
            except Exception:
                _swallowed()
        language = language or self.language
        voice = self.da_voice if language == "da" else self.voice
        threading.Thread(
            target=self._reading_loop,
            args=(session, full_text, words, chunks, voice, language, on_finish),
            daemon=True
        ).start()

    # ---- reading loop ------------------------------------------------
    def _alive(self, session):
        return session == self._session_id

    def _emit(self, idx, word, full_text):
        if self.on_word_progress:
            try:
                self.on_word_progress(idx, word, full_text)
            except Exception:
                _swallowed()

    def _reading_loop(self, session, full_text, words, chunks, voice, language, on_finish):
        cache = {}

        def fetch(i, speed):
            key = (i, speed)
            if key not in cache:
                job = {"done": threading.Event(), "result": None}
                cache[key] = job

                def run():
                    try:
                        s, e = chunks[i]
                        result = self._synthesize(words[s:e], voice, speed, language, session)
                        if result is not None and self.pause_scale > 0:
                            try:
                                result = add_pauses(
                                    result, words[s:e], self.pause_scale,
                                    lambda c: c.lower().lstrip("\"'“‘([") in _ABBREVIATIONS)
                            except Exception:
                                _swallowed()
                        job["result"] = result
                    except Exception as err:
                        print("TTS error:", err)
                    finally:
                        job["done"].set()

                threading.Thread(target=run, daemon=True).start()
            return cache[key]

        pos, start_word, failures = 0, None, 0
        try:
            while self._alive(session) and 0 <= pos < len(chunks):
                speed = round(self.speed, 2)
                s, e = chunks[pos]
                if not _speech_key("".join(words[s:e])):  # a line of symbols has nothing to say
                    pos, start_word = pos + 1, None
                    continue
                first = s if start_word is None else start_word
                self._emit(first, words[first], full_text)
                job = fetch(pos, speed)
                for ahead in (1, 2):  # the next two pieces are prepared in parallel, so there is no gap later
                    if pos + ahead < len(chunks):
                        fetch(pos + ahead, speed)
                while not job["done"].wait(0.03):
                    if not self._alive(session) or self._command:
                        break
                outcome = ("command",) if self._command else None
                if outcome is None:
                    if not self._alive(session):
                        break
                    audio = job["result"]
                    if audio is None:
                        cache.pop((pos, speed), None)
                        failures += 1
                        self.notice = "error"
                        self._emit(first, words[first], full_text)
                        if failures >= 2:
                            time.sleep(2.0)  # leave the message visible
                            break
                        continue
                    failures = 0
                    if pos + 1 < len(chunks):
                        fetch(pos + 1, speed)
                    outcome = self._play_chunk(session, audio, words, s, e, first, speed, full_text)

                if outcome[0] == "done":
                    pos, start_word = pos + 1, None
                elif outcome[0] == "speed":
                    start_word = outcome[1]
                elif outcome[0] == "command" and self._command:
                    kind, value = self._command
                    self._command = None
                    if kind == "sentence":
                        pos, start_word = max(0, min(len(chunks) - 1, pos + value)), None
                    else:
                        value = max(0, min(len(words) - 1, value))
                        pos = next(i for i, (a, b) in enumerate(chunks) if a <= value < b)
                        start_word = value
                else:
                    break
        except Exception as err:
            print("Reader error:", err)
        finally:
            if self._alive(session):
                self.is_playing = False
                self.is_paused = False
                self._emit(-1, "", full_text)
                if on_finish:
                    try:
                        on_finish()
                    except Exception:
                        _swallowed()

    def _play_chunk(self, session, audio, words, s, e, first, speed, full_text):
        data, rate, times = audio
        duration = len(data) / float(rate)
        position = times[first - s] if first > s else 0.0
        current = -1
        playing_since = None
        speed_changed_at, last_seen_speed = None, speed
        try:
            while self._alive(session):
                if self._command:
                    return ("command",)
                now = time.monotonic()
                if self.is_paused:
                    if playing_since is not None:
                        position += now - playing_since
                        playing_since = None
                        sd.stop()
                elif playing_since is None:
                    sd.play(data[int(position * rate):], rate)
                    playing_since = time.monotonic()
                    now = playing_since
                elapsed = position + (now - playing_since if playing_since is not None else 0.0)

                # A new speed is applied once the slider has stopped moving
                live_speed = round(self.speed, 2)
                if live_speed != last_seen_speed:
                    last_seen_speed, speed_changed_at = live_speed, now
                if live_speed != speed and speed_changed_at and now - speed_changed_at > 0.5:
                    return ("speed", s + max(0, current))

                idx = max(first - s, 0)
                while idx + 1 < len(times) and times[idx + 1] <= elapsed + 0.03:
                    idx += 1
                if idx != current:
                    current = idx
                    self._emit(s + idx, words[s + idx], full_text)
                if playing_since is not None and elapsed >= duration + 0.12:
                    return ("done",)
                time.sleep(0.02)
            return ("stopped",)
        finally:
            if self._alive(session):
                try:
                    sd.stop()
                except Exception:
                    _swallowed()

    # ---- voices ------------------------------------------------------
    def _synthesize(self, words, voice, speed, language, session):
        """Returns (samples, sample_rate, word_start_times) or None."""
        text = " ".join(words)
        if not online_voices_allowed():
            result = self._synth_windows(words, text, speed, language)
            if result is not None:
                self.notice = "offline" if NET_STATE["offline_only"] else ""
            return result
        for attempt in range(2):
            if not self._alive(session):
                return None
            try:
                result = self._synth_edge(words, text, voice, speed)
                if self.notice and self._alive(session):
                    self.notice = ""
                return result
            except Exception as err:
                print("Edge TTS note:", err)
                time.sleep(0.2)
        # No connection to the online voice: use an installed Windows voice and say so on screen
        result = self._synth_windows(words, text, speed, language)
        if result is not None:
            self.notice = "offline"
        return result

    def _synth_edge(self, words, text, voice, speed):
        rate_str = f"{int(round((speed - 1.0) * 100)):+d}%"
        fd, tmp_mp3 = tempfile.mkstemp(prefix="dyslexia_tts_", suffix=".mp3")
        os.close(fd)
        boundaries = []

        async def run():
            try:
                comm = edge_tts.Communicate(text, voice, rate=rate_str, boundary="WordBoundary")
            except TypeError:  # older edge-tts sends word boundaries by default
                comm = edge_tts.Communicate(text, voice, rate=rate_str)
            with open(tmp_mp3, "wb") as out:
                async for part in comm.stream():
                    if part["type"] == "audio":
                        out.write(part["data"])
                    elif part["type"] == "WordBoundary":
                        boundaries.append((part["offset"] / 10_000_000.0, part["text"]))

        try:
            asyncio.run(asyncio.wait_for(run(), timeout=20))
            data, rate = sf.read(tmp_mp3, dtype="float32")
            return data, rate, align_word_times(words, boundaries, len(data) / float(rate))
        finally:
            try:
                os.remove(tmp_mp3)
            except OSError:
                pass

    def _synth_windows(self, words, text, speed, language):
        if sys.platform != "win32":
            return None
        with tempfile.TemporaryDirectory(prefix="dyslexia_sapi_") as folder:
            txt_path = os.path.join(folder, "text.txt")
            wav_path = os.path.join(folder, "speech.wav")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(text)
            culture = "da" if language == "da" else "en"
            # Text and paths travel as environment variables, never as part of the script
            script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$v = $s.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -like '{culture}*' }} | Select-Object -First 1; "
                "if ($v -eq $null) { exit 1 }; $s.SelectVoice($v.VoiceInfo.Name); "
                f"$s.Rate = {max(-10, min(10, int(round((speed - 1.0) * 8))))}; "
                "$s.SetOutputToWaveFile($env:DA_WAV); "
                "$s.Speak([IO.File]::ReadAllText($env:DA_TXT, [Text.Encoding]::UTF8)); $s.Dispose()"
            )
            try:
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", script],
                    env=dict(os.environ, DA_TXT=txt_path, DA_WAV=wav_path),
                    creationflags=0x08000000, timeout=30, check=True
                )
                data, rate = sf.read(wav_path, dtype="float32")
            except Exception as err:
                print("Windows voice note:", err)
                return None
        return data, rate, estimate_word_times(words, len(data) / float(rate))


# =====================================================================
# 2. LOCAL BILINGUAL DICTATION ENGINE (WHISPER OR IN-APP SPEECH ENGINE)
# =====================================================================
class HandyDictationEngine:
    def __init__(self):
        self.model = None
        self.language = "en"
        self.is_recording = False
        self._frames = []
        self._stream = None
        self.sample_rate = 16000
        self._load_lock = threading.Lock()
        self._load_failed = False
        self.model_name = "base"   # base, small, medium or large-v3-turbo (bigger = better Danish, but slower)
        self.mixed = False         # True: Danish and English words in the same sentence
        self.word_known = None     # function(language, word) -> True for a real word (set by the app)

    def set_model(self, name):
        """Chooses another Whisper model. It is loaded the next time it is needed (or by load_model)."""
        if name != self.model_name:
            self.model_name = name
            self.model = None
            self._load_failed = False

    def _create_model(self, name):
        from faster_whisper import WhisperModel
        local = NET_STATE["offline_only"]
        try:
            import ctranslate2
            if ctranslate2.get_cuda_device_count() > 0:  # a graphics card makes the big models fast
                try:
                    return WhisperModel(name, device="cuda", compute_type="float16", local_files_only=local)
                except Exception:
                    LOG.warning("The graphics card could not be used for dictation, using the processor", exc_info=True)
        except Exception:
            _swallowed()
        return WhisperModel(name, device="cpu", compute_type="int8", local_files_only=local)

    def load_model(self, status_callback=None):
        """Loads the offline speech model (once). Called when dictation is first used, never at start-up.
        If the chosen model cannot be loaded (not downloaded while offline, too little memory), the small
        'base' model is used instead, and a notice says so."""
        with self._load_lock:
            if self.model is not None or self._load_failed:
                return
            _on_lazy_state("dictation", "loading")
            try:
                if status_callback:
                    status_callback("Loading offline dictation model...")
                try:
                    self.model = self._create_model(self.model_name)
                    _on_lazy_state("dictation", "ready")
                except ImportError:
                    raise
                except Exception:
                    if self.model_name == "base":
                        raise
                    LOG.exception("The %s dictation model could not be loaded, using base instead", self.model_name)
                    self.model = self._create_model("base")
                    _on_lazy_state("dictation", "fallback")
            except ImportError:
                self._load_failed = True  # not installed: the Windows recogniser is used instead
                _on_lazy_state("dictation", "ready")
            except Exception:
                LOG.exception("The offline dictation model could not be loaded")
                self.model = None
                self._load_failed = True
                _on_lazy_state("dictation", "failed")

    def start_recording(self):
        if self.is_recording:
            return
        self._frames = []
        self.is_recording = True

        dev_idx = None
        try:
            default_in = sd.default.device[0]
            if default_in is not None and default_in >= 0:
                dev_idx = default_in
        except Exception:
            dev_idx = None

        def _callback(indata, frames, time_info, status):
            if self.is_recording:
                self._frames.append(indata.copy())

        try:
            self._stream = sd.InputStream(
                device=dev_idx,
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
                callback=_callback
            )
            self._stream.start()
        except Exception as e:
            print("Mic error:", e)
            self.is_recording = False
            self._stream = None
            return False
        return True

    def stop_and_transcribe(self, on_transcribed):
        self.is_recording = False
        try:
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()
                self._stream = None
        except Exception:
            _swallowed()

        captured_frames = list(self._frames)
        self._frames = []
        lang_code = "da" if self.language == "da" else "en"

        def _transcribe_worker():
            if not captured_frames:
                on_transcribed("")
                return
            try:
                audio = np.concatenate(captured_frames, axis=0).flatten().astype(np.float32)
                peak = float(np.max(np.abs(audio))) if audio.size > 0 else 0.0
                if peak < 1e-5:
                    on_transcribed("")
                    return

                if peak < 0.06:
                    audio = np.clip(audio * (0.06 / peak), -1.0, 1.0)

                energy = np.abs(audio)
                threshold = max(0.002, peak * 0.05)
                active_idx = np.where(energy > threshold)[0]
                if len(active_idx) == 0:
                    trimmed = audio
                else:
                    start_i = max(0, int(active_idx[0]) - 2400)
                    end_i = min(len(audio), int(active_idx[-1]) + 2400)
                    trimmed = audio[start_i:end_i]

                if self.model is None:
                    self.load_model()

                if self.model is not None:
                    text = self._whisper_text(trimmed, lang_code)
                    print("Dictation transcribed:", text)
                    on_transcribed(text)
                else:
                    text = self._in_app_speech_recognition(trimmed, lang_code)
                    print("Dictation in-app transcribed:", text)
                    on_transcribed(text)
            except Exception as e:
                print("Transcription error:", e)
                on_transcribed("")

        threading.Thread(target=_transcribe_worker, daemon=True).start()

    def _whisper_text(self, audio, lang_code):
        """Runs Whisper. A short prompt in the right language helps with spelling, æ ø å and punctuation.
        In mixed mode the chosen language stays the main one, and single words from the other language
        (an English word in a Danish sentence) are kept or repaired, see dyslexia_app/audio/mixed.py."""
        prompts = {"da": "Dette er en dansk tekst med korrekt tegnsætning, med æ, ø og å."}
        common = dict(vad_filter=False, beam_size=5, condition_on_previous_text=False)

        def run(sound, language, prompt, **extra):
            segments, _info = self.model.transcribe(sound, language=language, initial_prompt=prompt or None,
                                                    **common, **extra)
            segments = list(segments)
            text = " ".join(seg.text.strip() for seg in segments).strip()
            if prompt and text.strip(" .") == prompt.strip(" ."):  # the model repeated the prompt on silence
                return "", []
            return text, segments

        if self.mixed:
            try:
                return self._mixed_text(audio, lang_code, run)
            except Exception:
                LOG.exception("Mixed dictation failed, using the chosen language only")
        return run(audio, lang_code, prompts.get(lang_code, ""))[0]

    def _mixed_text(self, audio, lang_code, run):
        other = "en" if lang_code == "da" else "da"
        text, segments = run(audio, lang_code, MIXED_PROMPTS[lang_code], word_timestamps=True)
        words = [(w.word, w.start, w.end, w.probability) for seg in segments for w in (seg.words or [])]
        known = self.word_known
        if not text or not words or known is None:
            return text
        rate = self.sample_rate
        quiet = np.zeros(int(rate * 0.3), dtype=np.float32)

        def hear_again(start, end):
            a, b = max(0, int((start - 0.15) * rate)), min(len(audio), int((end + 0.15) * rate))
            if b - a < rate * 0.2:
                return ""
            return run(np.concatenate([quiet, audio[a:b], quiet]), other, "")[0]

        return mix_languages(words, hear_again, lambda w: known(lang_code, w), lambda w: known(other, w)) or text

    def _in_app_speech_recognition(self, audio_f32, lang_code="en"):
        """Transcribes the recorded microphone audio directly inside the app."""
        tmp_wav = os.path.join(tempfile.gettempdir(), f"dyslexia_dict_{int(time.time()*1000)}.wav")
        sr_locale = "da-DK" if lang_code == "da" else "en-US"
        try:
            pcm16 = np.clip(audio_f32 * 32767.0, -32768, 32767).astype(np.int16)
            sf.write(tmp_wav, pcm16, self.sample_rate, subtype="PCM_16")

            # The file name travels as an environment variable, so any user name works (even O'Brien)
            ps_cmd = (
                "Add-Type -AssemblyName System.Speech; "
                # Use the chosen language when Windows has a recognizer for it, else the Windows default
                "try { $rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine("
                "(New-Object System.Globalization.CultureInfo($env:DA_LOCALE))) } "
                "catch { $rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine }; "
                "$rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar)); "
                f"$wave = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo({self.sample_rate}, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono); "
                "$rec.SetInputToWaveFile($null); "
                "try { "
                "  $rec.SetInputToWaveFile($env:DA_WAV, $wave); "
                "  $res = $rec.Recognize(); "
                "  if ($res -ne $null) { Write-Output $res.Text }; "
                "} finally { $rec.Dispose(); }"
            )
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                env=dict(os.environ, DA_WAV=tmp_wav, DA_LOCALE=sr_locale),
                capture_output=True, text=True, creationflags=0x08000000, timeout=60
            )
            return (proc.stdout or "").strip()
        except Exception as e:
            print("In-app speech recognition error:", e)
            return ""
        finally:
            try:
                if os.path.exists(tmp_wav):
                    os.remove(tmp_wav)
            except Exception:
                _swallowed()


# =====================================================================
# 3. BILINGUAL WORD SUGGESTIONS ENGINE (ENGLISH & DANISH + MATH MODE)
# =====================================================================
# =====================================================================
# LARGER WORD LISTS: COR, THE DANISH CENTRAL WORD REGISTER
# =====================================================================
COR_URL = "https://ordregister.dk/files/cor1.5.1.0.tsv"
COR_EXT_URL = "https://ordregister.dk/files/corext1.0.tsv"  # extra words from Den Danske Ordbog
COR_FILE = "cor_da_v2.tsv.gz"


def cor_rows(tsv_text):
    """Base form, word class and inflected form from a COR or COR.EXT file."""
    rows = set()
    for line in tsv_text.splitlines():
        cols = line.split("\t")
        if not cols[0].startswith("COR."):
            continue
        # COR.EXT has its columns in a different order from COR
        gram_at, form_at = (6, 7) if cols[0].startswith("COR.EXT.") else (3, 4)
        if len(cols) <= form_at:
            continue
        lemma, gram, form = cols[1].strip(), cols[gram_at].strip(), cols[form_at].strip()
        if form and " " not in form and not form.startswith("-") and not form.endswith("-"):
            rows.add(f"{form.lower()}\t{lemma}\t{gram}")
    return rows


def pack_cor(tsv_text, target, minimum=50000, extra_text=""):
    """Saves COR, and COR.EXT when it was downloaded, as one compressed word list."""
    rows = cor_rows(tsv_text)
    if len(rows) < minimum:  # an error page or a changed format must not replace the word list
        raise ValueError(f"The download held only {len(rows)} usable rows")
    rows |= cor_rows(extra_text)
    with gzip.open(target + ".part", "wt", encoding="utf-8") as f:
        f.write("\n".join(sorted(rows)))
    os.replace(target + ".part", target)
    return len(rows)


class CorWords:
    """All Danish word forms, searchable by beginning, with base form and inflections."""

    def __init__(self):
        self.forms = []     # sorted word forms
        self.entries = {}   # form -> "lemma<TAB>class" lines
        self.by_lemma = None

    def load(self, path):
        entries = {}
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                form, lemma, gram = line.rstrip("\n").split("\t")
                info = f"{lemma}\t{gram}"
                entries[form] = entries[form] + "\n" + info if form in entries else info
        self.entries, self.by_lemma = entries, None
        self.forms = sorted(entries)

    def __contains__(self, word):
        return word in self.entries

    def starting_with(self, prefix, limit, skip=()):
        """Shortest matches first, since they are the most likely intended word."""
        i = bisect.bisect_left(self.forms, prefix)
        found = []
        while i < len(self.forms) and self.forms[i].startswith(prefix) and len(found) < 3000:
            if self.forms[i] not in skip:
                found.append(self.forms[i])
            i += 1
        return sorted(found, key=lambda w: (len(w), w))[:limit]

    def lemmas(self, form):
        found = []
        for info in self.entries.get(form, "").split("\n"):
            if info:
                lemma, gram = info.split("\t")
                pair = (lemma, gram.split(".")[0])
                if pair not in found:
                    found.append(pair)
        return found

    def inflections(self, lemma, word_class, limit=12):
        if self.by_lemma is None:  # built on the first dictionary search only
            table = {}
            for form, infos in self.entries.items():
                for info in infos.split("\n"):
                    name, gram = info.split("\t")
                    table.setdefault((name, gram.split(".")[0]), set()).add(form)
            self.by_lemma = table
        return sorted(self.by_lemma.get((lemma, word_class), ()), key=lambda w: (len(w), w))[:limit]

    def describe(self, word):
        """An offline dictionary note: word class, base form and the other forms."""
        names = {"sb": "navneord", "vb": "udsagnsord", "adj": "tillægsord", "adv": "biord",
                 "pron": "stedord", "præp": "forholdsord", "konj": "bindeord", "prop": "egennavn",
                 "talord": "talord", "udråbsord": "udråbsord"}
        lines = []
        for lemma, word_class in self.lemmas(word)[:3]:
            lines.append(f"• {names.get(word_class, word_class)}, grundform: {lemma}")
            forms = self.inflections(lemma, word_class)
            if forms:
                lines.append("  Former: " + ", ".join(forms))
        return "\n".join(lines + ["Kilde: COR og COR.EXT, Det Centrale Ordregister (CC0)"]) if lines else ""


COR = CorWords()
_cor_lock = threading.Lock()


def load_cor_in_background():
    """Uses the word list packed into the .exe, or downloads it once."""
    def work():
        with _cor_lock:
            if COR.forms:
                return
            bundled = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), COR_FILE)
            saved = os.path.join(app_data_dir(), COR_FILE)
            for path in (saved, bundled):
                if os.path.exists(path):
                    try:
                        COR.load(path)
                        return
                    except Exception as e:
                        print("Word list note:", e)
            try:
                def fetch(url):
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                    with online_urlopen(req, timeout=60) as resp:
                        return resp.read().decode("utf-8")
                core = fetch(COR_URL)
                try:
                    extra = fetch(COR_EXT_URL)
                except Exception as e:
                    print("Extra Danish words not downloaded:", e)
                    extra = ""
                # Without the extra words, save under a name that is tried again next time
                target = saved if extra else saved + ".core"
                pack_cor(core, target, extra_text=extra)
                COR.load(target)
            except Exception as e:
                print("Danish word list not downloaded:", e)
    threading.Thread(target=work, daemon=True).start()


def english_base_forms(word, known):
    """'carried' -> 'carry', 'running' -> 'run': candidates that really are words."""
    found = []
    for ending, replacements in (("ies", ["y"]), ("ied", ["y"]), ("ing", ["", "e"]), ("ed", ["", "e"]),
                                 ("es", ["", "e"]), ("est", ["", "e"]), ("er", ["", "e"]), ("s", [""])):
        if word.endswith(ending) and len(word) - len(ending) >= 2:
            stem = word[:-len(ending)]
            options = [stem + r for r in replacements]
            if len(stem) > 2 and stem[-1] == stem[-2]:
                options.insert(0, stem[:-1])
            found += [o for o in options if o in known and o != word and o not in found]
    return found[:3]


# =====================================================================
# BUILT-IN DICTIONARIES: DANNET (DANISH) AND OPEN ENGLISH WORDNET
# =====================================================================
class LocalDictionary:
    """Words and definitions that ship with the app, so lookups also work offline."""

    POS = {
        "da": {"n": "navneord", "v": "udsagnsord", "a": "tillægsord", "s": "tillægsord", "r": "biord"},
        "en": {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"},
    }
    SOURCE = {"da": "Kilde: DanNet (wordnet.dk), CC BY-SA 4.0",
              "en": "Source: Open English WordNet (CC BY 4.0)"}

    def __init__(self, lang):
        self.lang = lang
        self.senses = {}    # word -> [(pos, definition, example)]
        self.forms = {}     # irregular form -> base word
        self.words = {}     # lower-case single word -> spelling shown in suggestions
        self.common = set()  # words that are not only names
        self.listed = {}  # long-word list: word -> (parts, explanation)
        self.ordered = []

    def load(self, path):
        senses, forms, words, common = {}, {}, {}, set()
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f.read().split("\n"):
                cols = line.split("\t")
                if len(cols) < 3:
                    continue
                if cols[0] == "F":
                    forms.setdefault(cols[1].lower(), cols[2])
                    surface = cols[1]
                else:
                    surface = cols[1]
                    key = surface.lower()
                    if cols[0] == "D" and len(cols) >= 5:
                        senses.setdefault(key, []).append((cols[2], cols[3], cols[4]))
                key = surface.lower()
                if surface.isalpha():
                    if surface.islower():
                        words[key] = surface
                        common.add(key)
                    else:
                        words.setdefault(key, surface)
        self.senses, self.forms, self.words, self.common = senses, forms, words, common
        self.ordered = sorted(words)

    def add_word_list(self, path):
        """Adds a long-word list: word<TAB>parts<TAB>explanation (the last two are optional).
        Lines starting with # are notes."""
        listed = {}
        with open(path, "r", encoding="utf-8-sig") as f:
            for line in f:
                cols = [c.strip() for c in line.rstrip("\r\n").split("\t")] + ["", ""]
                if cols[0].isalpha():
                    listed[cols[0].lower()] = (cols[1], cols[2])
        for word in listed:
            self.words.setdefault(word, word)
        self.common = self.common | set(listed)
        self.listed = listed
        self.ordered = sorted(self.words)

    def split_compound(self, word):
        """Splits a long Danish compound into dictionary words, using as few parts as possible."""
        def known(part, last):
            if part in self.senses:
                return part
            if last:  # the final part carries the ending, e.g. -erne
                for base in self.base_forms(part):
                    if len(base) >= 3:
                        return base
            return None

        best = {len(word): []}
        for start in range(len(word) - 3, -1, -1):
            for end in range(start + 3, len(word) + 1):
                if end == len(word):
                    options = [(end, known(word[start:end], True))]
                else:
                    base = known(word[start:end], False)
                    # parts may be glued together with an s or an e
                    options = [(end, base)] + ([(end + 1, base)] if word[end] in "se" else [])
                for following, base in options:
                    if base and base != word and following in best:
                        candidate = [(word[start:end], base)] + best[following]
                        score = (len(candidate), sum(len(part) ** -1 for part, _ in candidate))
                        old = best.get(start)
                        if old is None or score < (len(old), sum(len(part) ** -1 for part, _ in old)):
                            best[start] = candidate
        return best.get(0, [])

    def describe_listed(self, word):
        """The entry for a word from the long-word list, followed by any dictionary meanings."""
        parts, explanation = self.listed[word]
        da = self.lang == "da"
        lines = [f"{word.capitalize()}  ({len(word)} {'bogstaver' if da else 'letters'})"]
        if parts:
            lines.append(("Opdeling: " if da else "Word parts: ") + parts)
        if explanation:
            lines.append(("Forklaring: " if da else "Explanation: ") + explanation)
        elif da:
            split = self.split_compound(word)
            if split:
                if not parts:
                    lines.append("Mulig opdeling (lavet automatisk): " + " + ".join(part for part, _ in split))
                lines += [f"• {part}: {self.senses[base][0][1]}" for part, base in split]
                lines.append(self.SOURCE["da"])
        lines.append("Kilde: din liste med lange ord" if da else "Source: your long-word list")
        entries = self.senses.get(word, [])[:4]
        if entries:
            lines.append("")
            lines += [f"{n}. ({self.POS[self.lang].get(pos, pos)}) {text}"
                      for n, (pos, text, _) in enumerate(entries, 1)]
            lines.append(self.SOURCE[self.lang])
        return "\n".join(lines)

    def __contains__(self, word):
        return word in self.words

    def starting_with(self, prefix, limit, skip=()):
        i = bisect.bisect_left(self.ordered, prefix)
        found = []
        while i < len(self.ordered) and self.ordered[i].startswith(prefix) and len(found) < 3000:
            if self.ordered[i] not in skip:
                found.append(self.ordered[i])
            i += 1
        return sorted(found, key=lambda w: (w not in self.common, len(w), w))[:limit]

    def base_forms(self, word):
        found = [self.forms[word]] if word in self.forms else []
        if self.lang == "en":
            found += english_base_forms(word, self.senses)
        else:
            for ending in ("erne", "ende", "ene", "ede", "ers", "ens", "ets", "en", "et", "er", "te", "e", "r", "t", "s"):
                stem = word[:-len(ending)] if word.endswith(ending) else ""
                if len(stem) >= 2:
                    options = [stem, stem + "e"]
                    if stem[-1] == stem[-2:-1]:
                        options.append(stem[:-1])  # kat-t-en
                    found += [o for o in options if o in self.senses]
        unique = []
        for base in found:
            if base.lower() != word and base.lower() not in unique:
                unique.append(base.lower())
        return unique[:2]

    def describe(self, word):
        """A readable dictionary entry, or '' when neither the word nor its base form is known."""
        word = word.lower()
        if word in self.listed:
            return self.describe_listed(word)
        blocks = []
        targets = [word] if word in self.senses else []
        for base in (COR.lemmas(word) if self.lang == "da" else []):
            if base[0].lower() != word and base[0].lower() in self.senses:
                targets.append(base[0].lower())
        if not targets or word in self.forms:
            targets += self.base_forms(word)
        for target in list(dict.fromkeys(targets))[:3]:
            entries = self.senses.get(target, [])[:4]
            if not entries:
                continue
            if target == word:
                lines = [word.capitalize()]
            else:
                lines = [f"{word} → grundform: {target}" if self.lang == "da" else f"{word} → base form: {target}"]
            for number, (pos, definition, example) in enumerate(entries, 1):
                lines.append(f"{number}. ({self.POS[self.lang].get(pos, pos)}) {definition}")
                if example and number <= 2:
                    lines.append(f"    \"{example}\"")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks + [self.SOURCE[self.lang]]) if blocks else ""


LOCAL_DICTS = {"da": LocalDictionary("da"), "en": LocalDictionary("en")}


def load_local_dictionaries():
    def work():
        folder = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        for lang, dictionary in LOCAL_DICTS.items():
            path = os.path.join(folder, f"dict_{lang}.txt.gz")
            try:
                dictionary.load(path)
                extra = os.path.join(folder, f"long_words_{lang}.txt")
                if os.path.exists(extra):
                    dictionary.add_word_list(extra)
            except Exception as e:
                print("Built-in dictionary note:", e)
    threading.Thread(target=work, daemon=True).start()


# =====================================================================
# DICTIONARY WEBSITE LINK
# =====================================================================
DICTIONARY_PAGES = {
    "ordnet.dk": "https://ordnet.dk/ddo/ordbog?query={}",
}


class DyslexiaWordPredictor:
    def __init__(self):
        self.language = "en"
        self.math_mode = False
        self.custom_words = []
        # Phrases the user types (learned only from real words), stored in one small file on this computer
        self.ngrams = NgramModel(os.path.join(app_data_dir(), "phrase_history.json"))
        self._rank_cache = {}

        # --- English datasets ---
        self.en_math_words = [
            "equation", "expression", "variable", "coefficient", "fraction", "numerator",
            "denominator", "decimal", "percentage", "ratio", "proportion", "integer",
            "algebra", "geometry", "triangle", "rectangle", "circle", "perimeter",
            "area", "volume", "radius", "diameter", "angle", "parallel", "perpendicular",
            "hypotenuse", "theorem", "pythagorean", "slope", "intercept", "linear",
            "quadratic", "polynomial", "exponent", "square", "cube", "root", "factor",
            "multiple", "divisor", "quotient", "product", "sum", "difference", "average",
            "mean", "median", "mode", "probability", "graph", "coordinate", "axis",
            "function", "derivative", "integral", "inequality", "simplify", "solve",
            "calculate", "estimate", "measure", "unit", "kilogram", "centimeter"
        ]
        try:
            self.en_vocab = top_n_list("en", 200000)
        except Exception:
            self.en_vocab = [
                "the", "and", "that", "have", "for", "not", "with", "you", "this", "but",
                "his", "from", "they", "say", "her", "she", "will", "one", "all", "would",
                "there", "their", "what", "so", "up", "out", "if", "about", "who", "get",
                "which", "go", "me", "when", "make", "can", "like", "time", "no", "just",
                "him", "know", "take", "people", "into", "year", "your", "good", "some", "could",
                "them", "see", "other", "than", "then", "now", "look", "only", "come", "its",
                "over", "think", "also", "back", "after", "use", "two", "how", "our", "work",
                "because", "before", "different", "important", "example", "something", "question"
            ]

        self.en_starters = [
            "The", "I", "It", "He", "In", "But", "This", "A", "She", "And",
            "We", "They", "You", "Can", "What", "When", "Why", "How", "Because", "For",
            "My", "So", "If", "As", "At", "On", "To", "From", "With", "There"
        ]

        self.en_context = {
            "i": ["am", "have", "think", "want", "need", "will", "can", "was", "like", "know"],
            "you": ["are", "can", "have", "will", "need", "want", "know", "should", "do", "were"],
            "he": ["is", "was", "has", "had", "said", "will", "can", "went", "wanted", "could"],
            "she": ["is", "was", "has", "had", "said", "will", "can", "went", "wanted", "could"],
            "it": ["is", "was", "will", "can", "has", "looks", "seems", "takes", "makes", "means"],
            "we": ["are", "have", "can", "will", "need", "were", "should", "went", "want", "know"],
            "they": ["are", "were", "have", "will", "can", "said", "went", "need", "want", "know"],
            "the": ["first", "next", "same", "best", "most", "other", "new", "main", "answer", "question"],
            "a": ["lot", "few", "little", "new", "good", "great", "different", "small", "large", "number"],
            "an": ["example", "important", "answer", "equation", "angle", "area", "easy", "idea", "old", "object"],
            "this": ["is", "was", "means", "shows", "will", "can", "one", "way", "time", "problem"],
            "that": ["is", "was", "the", "it", "we", "you", "they", "will", "can", "means"],
            "to": ["be", "do", "make", "find", "solve", "get", "go", "have", "see", "know"],
            "in": ["the", "a", "this", "that", "order", "my", "our", "class", "school", "front"],
            "on": ["the", "a", "this", "top", "my", "your", "time", "each", "both", "one"],
            "for": ["the", "a", "example", "this", "me", "you", "each", "all", "more", "some"],
            "with": ["the", "a", "this", "my", "your", "each", "other", "all", "no", "some"],
            "is": ["a", "the", "not", "very", "also", "equal", "important", "different", "going", "called"],
            "are": ["the", "not", "very", "also", "many", "some", "different", "equal", "going", "called"],
            "was": ["a", "the", "not", "very", "also", "going", "born", "made", "used", "found"],
            "have": ["a", "the", "to", "been", "not", "many", "some", "more", "two", "already"],
            "can": ["be", "see", "find", "solve", "use", "make", "help", "do", "write", "read"],
            "will": ["be", "have", "make", "find", "help", "go", "need", "use", "see", "take"],
            "because": ["it", "the", "of", "they", "we", "he", "she", "i", "there", "this"],
            "what": ["is", "are", "was", "do", "did", "can", "will", "happened", "does", "means"],
            "how": ["to", "many", "much", "do", "did", "can", "is", "are", "does", "long"],
            "why": ["is", "are", "do", "did", "does", "was", "were", "can", "not", "the"],
            "when": ["the", "you", "we", "they", "it", "he", "she", "i", "is", "was"],
            "solve": ["the", "for", "this", "each", "an", "equations", "problems", "it", "by", "using"],
            "find": ["the", "out", "a", "an", "x", "y", "area", "volume", "value", "answer"],
            "calculate": ["the", "how", "each", "total", "average", "area", "volume", "percentage", "distance", "rate"],
            "equal": ["to", "parts", "sides", "angles", "groups", "fractions", "numbers", "values", "amounts", "length"]
        }

        # --- Danish datasets ---
        self.da_math_words = [
            "ligning", "udtryk", "variabel", "koefficient", "brøk", "tæller",
            "nævner", "decimaltal", "procent", "forhold", "proportion", "heltal",
            "algebra", "geometri", "trekant", "rektangel", "cirkel", "omkreds",
            "areal", "rumfang", "radius", "diameter", "vinkel", "parallel", "vinkelret",
            "hypotenuse", "sætning", "hældning", "lineær", "kvadratrod", "potens",
            "faktor", "multiplum", "kvotient", "produkt", "sum", "differens", "gennemsnit",
            "median", "typetal", "sandsynlighed", "graf", "koordinat", "akse",
            "funktion", "beregn", "løs", "reducer", "måle", "enhed", "kilogram", "centimeter"
        ]
        try:
            self.da_vocab = top_n_list("da", 500000)  # everything wordfreq has
        except Exception:
            self.da_vocab = []

        da_core_words = [
            "og", "i", "at", "det", "en", "den", "til", "er", "som", "på", "de", "med",
            "han", "af", "for", "ikke", "der", "var", "mig", "sig", "men", "et", "har",
            "om", "vi", "min", "skal", "have", "helt", "fra", "du", "ud", "sin", "hun",
            "kan", "ved", "man", "får", "vil", "denne", "noget", "hvad", "alle", "når",
            "andre", "før", "efter", "mange", "fordi", "hvor", "hvordan", "hvorfor", "meget",
            "også", "godt", "stor", "lille", "ny", "nyeste", "første", "sidste", "dag", "tid",
            "år", "arbejde", "skole", "læse", "skrive", "hjælp", "spørgsmål", "svar", "eksempel",
            "opgave", "lektier", "betydning", "ord", "sætning", "sammen", "uden", "over", "under"
        ]
        seen_da = {w.lower() for w in self.da_vocab}
        for dw in da_core_words:
            if dw.lower() not in seen_da:
                self.da_vocab.append(dw)
                seen_da.add(dw.lower())

        self.da_starters = [
            "Jeg", "Det", "Vi", "Han", "Hun", "De", "Du", "En", "Et", "Den",
            "På", "I", "Til", "Men", "Og", "Fordi", "Hvad", "Hvordan", "Hvorfor", "Når",
            "Her", "Der", "Man", "Min", "Vores", "Kan", "Skal", "Vil", "Så", "Hvis"
        ]

        self.da_context = {
            "jeg": ["er", "har", "kan", "vil", "skal", "tror", "ved", "synes", "laver", "læser"],
            "du": ["er", "har", "kan", "vil", "skal", "ved", "skal", "bør", "får", "ser"],
            "han": ["er", "var", "har", "havde", "sagde", "kan", "vil", "skal", "gik", "fandt"],
            "hun": ["er", "var", "har", "havde", "sagde", "kan", "vil", "skal", "gik", "fandt"],
            "vi": ["er", "har", "kan", "vil", "skal", "var", "skal", "laver", "ser", "finder"],
            "de": ["er", "var", "har", "havde", "kan", "vil", "skal", "sagde", "gik", "fandt"],
            "det": ["er", "var", "kan", "vil", "skal", "har", "ser", "betyder", "viser", "bliver"],
            "en": ["stor", "lille", "ny", "god", "vigtig", "anden", "opgave", "måde", "tid", "bog"],
            "et": ["stort", "lille", "nyt", "godt", "vigtigt", "andet", "spørgsmål", "svar", "eksempel", "ord"],
            "den": ["første", "næste", "samme", "bedste", "anden", "nye", "vigtige", "ene", "rigtige", "store"],
            "på": ["en", "et", "den", "det", "min", "vores", "skolen", "bordet", "tidspunktet", "mange"],
            "i": ["en", "et", "den", "det", "min", "vores", "klassen", "skolen", "dag", "år"],
            "til": ["at", "en", "et", "den", "det", "mig", "dig", "os", "skole", "hjælp"],
            "med": ["en", "et", "den", "det", "mig", "dig", "os", "hinanden", "mange", "flere"],
            "for": ["at", "en", "et", "den", "det", "mig", "dig", "os", "eksempel", "alle"],
            "er": ["en", "et", "den", "det", "ikke", "meget", "også", "vigtig", "klar", "lige"],
            "har": ["en", "et", "den", "det", "ikke", "mange", "flere", "allerede", "fået", "lavet"],
            "kan": ["være", "se", "finde", "løse", "bruge", "lave", "hjælpe", "skrive", "læse", "regne"],
            "skal": ["være", "jeg", "vi", "du", "finde", "løse", "lave", "skrive", "læse", "huske"],
            "vil": ["gerne", "være", "have", "se", "finde", "lave", "hjælpe", "skrive", "læse", "vide"],
            "fordi": ["det", "jeg", "vi", "han", "hun", "de", "der", "man", "den", "det"],
            "hvad": ["er", "var", "kan", "skal", "vil", "har", "betyder", "sker", "hedder", "laver"],
            "hvordan": ["kan", "skal", "vil", "er", "gør", "finder", "løser", "ser", "virker", "man"],
            "hvorfor": ["er", "var", "kan", "skal", "vil", "har", "sker", "gør", "det", "man"],
            "når": ["jeg", "vi", "du", "han", "hun", "de", "det", "man", "vi", "skolen"],
            "løs": ["opgaven", "ligningen", "det", "den", "først", "næste", "hver", "alle", "problemet", "disse"],
            "find": ["ud", "frem", "arealet", "rumfanget", "svaret", "x", "forskellen", "summen", "gennemsnittet", "ordet"],
            "beregn": ["arealet", "rumfanget", "omkredsen", "procenten", "gennemsnittet", "summen", "forskellen", "værdien", "tiden", "prisen"]
        }

        self.en_soundex = self._build_soundex_map(self.en_vocab[:60000])
        self.da_soundex = self._build_soundex_map(self.da_vocab[:60000])
        load_cor_in_background()
        load_local_dictionaries()
        self.en_phonetic_map = self._build_phonetic_map(self.en_vocab, "en")
        self.da_phonetic_map = self._build_phonetic_map(self.da_vocab, "da")

    def set_custom_words(self, words):
        cleaned = []
        seen = set()
        for w in (words or []):
            s = str(w).strip()
            if s and s.lower() not in seen:
                seen.add(s.lower())
                cleaned.append(s)
        self.custom_words = cleaned

    def _phonetic_key(self, s, lang="en"):
        w = re.sub(r"[^a-zæøå]", "", (s or "").lower())
        if not w:
            return ""
        if lang == "da":
            w = w.replace("aa", "å").replace("ae", "æ").replace("oe", "ø")
            rules = [
                (r"^hv", "v"),
                (r"^hj", "j"),
                (r"sj", "sh"),
                (r"skj", "sh"),
                (r"stj", "sh"),
                (r"ch", "sh"),
                (r"ph", "f"),
                (r"qu", "kv"),
                (r"th", "t"),
                (r"ds$", "s"),
                (r"dt$", "t"),
                (r"nd", "n"),
                (r"ld", "l"),
                (r"rd", "r"),
                (r"eg", "aj"),
                (r"øg", "oj"),
                (r"c(?=[eiyæø])", "s"),
                (r"c", "k"),
                (r"x", "ks"),
                (r"z", "s"),
                (r"w", "v"),
            ]
        else:
            rules = [
                (r"^kn", "n"),
                (r"^gn", "n"),
                (r"^wr", "r"),
                (r"^ps", "s"),
                (r"^wh", "w"),
                (r"ph", "f"),
                (r"gh$", ""),
                (r"ght", "t"),
                (r"tion", "shn"),
                (r"sion", "shn"),
                (r"sh", "sh"),
                (r"ch", "ch"),
                (r"th", "t"),
                (r"qu", "kw"),
                (r"ck", "k"),
                (r"c(?=[eiy])", "s"),
                (r"c", "k"),
                (r"x", "ks"),
                (r"z", "s"),
            ]
        for pat, rep in rules:
            w = re.sub(pat, rep, w)
        # Collapse double consonants and normalize inner vowels for resilient fuzzy phonetic matching
        w = re.sub(r"([a-zæøå])\1+", r"\1", w)
        if len(w) > 1:
            first_ch = w[0]
            rest = re.sub(r"[aeiouyæøå]+", "a", w[1:])
            w = first_ch + rest
        return w[:6]

    def _build_phonetic_map(self, vocab_list, lang="en"):
        mapping = {}
        for w in vocab_list[:35000]:
            clean_w = re.sub(r"[^a-zæøå]", "", w.lower())
            if len(clean_w) >= 2:
                pkey = self._phonetic_key(clean_w, lang=lang)
                if pkey:
                    mapping.setdefault(pkey, []).append(w)
        return mapping

    def _build_soundex_map(self, vocab_list):
        mapping = {}
        for w in vocab_list:
            clean_w = re.sub(r"[^a-zæøå]", "", w.lower())
            if len(clean_w) >= 2:
                code = self._soundex(clean_w)
                mapping.setdefault(code, []).append(w)
        return mapping

    def _soundex(self, s):
        raw_up = (s or "").upper()
        # Normalize Danish digraphs to æ/ø/å before Soundex grouping
        raw_up = raw_up.replace("AA", "Å").replace("AE", "Æ").replace("OE", "Ø")
        word = re.sub(r"[^A-ZÆØÅ]", "", raw_up)
        if not word:
            return "0000"
        first = word[0]
        mapping = {
            "B": "1", "F": "1", "P": "1", "V": "1",
            "C": "2", "G": "2", "J": "2", "K": "2", "Q": "2", "S": "2", "X": "2", "Z": "2",
            "D": "3", "T": "3",
            "L": "4",
            "M": "5", "N": "5",
            "R": "6"
        }
        digits = [first]
        prev = mapping.get(first, "")
        for ch in word[1:]:
            code = mapping.get(ch, "")
            if code and code != prev:
                digits.append(code)
            prev = code
        return "".join(digits)[:4].ljust(4, "0")

    def get_active_vocab(self):
        return self.da_vocab if self.language == "da" else self.en_vocab

    def _normalize_da_prefix(self, text):
        if self.language != "da":
            return text
        return text.replace("aa", "å").replace("ae", "æ").replace("oe", "ø")

    def _typo_matches(self, low, limit=3):
        """Common words that are one slip away: swapped, missing, extra or wrong letter."""
        lang = self.language
        cache = self.__dict__.setdefault("_rank_cache", {})
        if lang not in cache:
            cache[lang] = {w: i for i, w in enumerate(self.get_active_vocab()[:30000])}
        rank = cache[lang]
        if len(low) < 3 or rank.get(low, 99999) < 15000 or (lang == "da" and low in COR) or low in LOCAL_DICTS[lang].common:
            return []
        letters = "abcdefghijklmnopqrstuvwxyz" + ("æøå" if lang == "da" else "")
        splits = [(low[:i], low[i:]) for i in range(len(low) + 1)]
        swaps = {a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1}
        others = {a + b[1:] for a, b in splits if b}
        others |= {a + c + b[1:] for a, b in splits if b for c in letters}
        others |= {a + c + b for a, b in splits for c in letters}
        found = [w for w in (swaps | others) if w in rank and w != low and len(w) > 2]
        # Swapped letters are the most telling slip, so they get a head start
        found.sort(key=lambda w: rank[w] / (8 if w in swaps else 1))
        return found[:limit]

    # ---- wildcards, phrases and word frequency --------------------------------
    def _lang(self):
        return "da" if self.language == "da" else "en"

    def _rank_for(self, lang):
        """word -> position in the frequency list (0 = most common). Built on first use."""
        table = self._rank_cache.get(lang)
        if table is None:
            vocab = self.da_vocab if lang == "da" else self.en_vocab
            table = {}
            for i, w in enumerate(vocab):
                table.setdefault(w, i)
            self._rank_cache[lang] = table
        return table

    def _known_word(self, lang, word):
        w = word.lower()
        return (w in self._rank_for(lang) or w in LOCAL_DICTS[lang].words
                or w in {c.lower() for c in self.custom_words} or (lang == "da" and w in COR))

    def learn_word(self, prev2, prev1, word):
        """Remembers 'prev2 prev1 word' as a phrase, but only if 'word' is a real word (never a misspelling)."""
        try:
            if not self.ngrams.enabled or not word or _wild.has_wildcard(word):
                return
            lang = self._lang()
            if len(word) >= 2 and self._known_word(lang, word):
                self.ngrams.learn(lang, prev2, prev1, word)
        except Exception:
            _swallowed()

    def _predict_wildcard(self, prefix, prev_word, prev2_word, limit):
        """ha?ing, hou*e, #ing ...: words that fit the shape, own words and learned phrases first."""
        lang = self._lang()
        pattern = re.sub(r"[^\w'*?#æøåÆØÅéÉ-]", "", prefix or "").lower().replace("_", "")
        is_cap = (prefix or "")[:1].isupper()
        found, seen = [], set()

        def add(word):
            key = word.lower()
            if key not in seen:
                seen.add(key)
                shown = word if any(ch.isupper() for ch in word) else (word.capitalize() if is_cap else word)
                found.append(shown)

        for cw in self.custom_words:
            if _wild.matches(pattern, cw):
                add(cw)
        for w in self.ngrams.continuations(lang, prev2_word, prev_word, limit=6,
                                           accept=lambda w: _wild.matches(pattern, w)):
            add(w)
        vocab = self.da_vocab if lang == "da" else self.en_vocab
        sources = [vocab, LOCAL_DICTS[lang].ordered] + ([COR.forms] if lang == "da" else [])
        for w in _wild.find(pattern, sources, limit=limit):
            add(w)
            if len(found) >= limit:
                break
        return found[:limit]

    def _apply_phrases(self, results, prefix, prev_word, prev2_word, limit):
        """Learned phrases first, and common words ahead of rare dictionary words among the prefix matches."""
        lang = self._lang()
        clean = re.sub(r"[^a-zA-ZæøåÆØÅéÉ']", "", prefix or "")
        low = self._normalize_da_prefix(clean.lower()) if clean else ""
        custom = {c.lower() for c in self.custom_words}
        keep = 0
        while keep < len(results) and results[keep].lower() in custom:
            keep += 1
        head, tail = list(results[:keep]), list(results[keep:])
        learned = self.ngrams.continuations(lang, prev2_word, prev_word, low, limit=6) if prev_word else []
        if learned:
            shown = [w.capitalize() if clean[:1].isupper() else w for w in learned]
            have = {w.lower() for w in learned}
            tail = [w for w in tail if w.lower() not in have]
            head += shown
        if low:
            rank = self._rank_for(lang)

            def tier(word):
                r = rank.get(word.lower())
                return 2 if r is None else (0 if r < 25000 else 1)

            places = [i for i, w in enumerate(tail) if w.lower().startswith(low)]
            for i, w in zip(places, sorted((tail[i] for i in places), key=tier)):
                tail[i] = w
        return (head + tail)[:limit]

    def predict(self, prefix, prev_word="", limit=30, prev2_word=""):
        if _wild.has_wildcard(prefix):
            return self._predict_wildcard(prefix, prev_word, prev2_word, limit)
        results = self._predict_with_fixes(prefix, prev_word=prev_word, limit=limit)
        try:
            return self._apply_phrases(results, prefix, prev_word, prev2_word, limit)
        except Exception:
            LOG.exception("Phrase ranking failed")
            return results

    def _predict_with_fixes(self, prefix, prev_word="", limit=30):
        results = self._predict_base(prefix, prev_word=prev_word, limit=limit)
        try:
            clean = re.sub(r"[^a-zA-ZæøåÆØÅéÉ]", "", prefix or "")
            if not clean:
                return results
            fixes = self._typo_matches(self._normalize_da_prefix(clean.lower()))
            if clean[0].isupper():
                fixes = [w.capitalize() for w in fixes]
            lowered = {f.lower() for f in fixes}
            custom = {c.lower() for c in self.custom_words}
            # Keep the user's own words first, then slot corrections near the top of page one
            keep = 0
            while keep < len(results) and results[keep].lower() in custom:
                keep += 1
            rest = [w for w in results[keep:] if w.lower() not in lowered]
            fixes = [f for f in fixes if f.lower() not in {w.lower() for w in results[:keep]}]
            return (results[:keep] + rest[:2] + fixes + rest[2:])[:limit]
        except Exception as e:
            print("Typo helper note:", e)
            return results

    def _predict_base(self, prefix, prev_word="", limit=30):
        try:
            is_da = (self.language == "da")
            lang_code = "da" if is_da else "en"
            clean = re.sub(r"[^a-zA-ZæøåÆØÅéÉ']", "", (prefix or "")).strip()
            prev_clean = re.sub(r"[^a-zA-ZæøåÆØÅ']", "", (prev_word or "")).strip().lower()

            context_map = self.da_context if is_da else self.en_context
            math_list = self.da_math_words if is_da else self.en_math_words
            starters_list = self.da_starters if is_da else self.en_starters
            vocab_list = self.da_vocab if is_da else self.en_vocab
            soundex_map = self.da_soundex if is_da else self.en_soundex
            phonetic_map = self.da_phonetic_map if is_da else self.en_phonetic_map

            if not clean:
                context_list = []
                if prev_clean and prev_clean in context_map:
                    context_list = list(context_map[prev_clean])
                custom_top = list(self.custom_words)
                if self.math_mode:
                    math_starters = [w.capitalize() if not context_list else w for w in math_list[:limit]]
                    merged = []
                    for w in (custom_top + context_list + math_starters + starters_list):
                        if w.lower() not in {m.lower() for m in merged}:
                            merged.append(w)
                    return merged[:limit]
                if context_list or custom_top:
                    merged = []
                    for w in (custom_top + context_list + starters_list):
                        if w.lower() not in {m.lower() for m in merged}:
                            merged.append(w)
                    return merged[:limit]
                return starters_list[:limit]

            low = self._normalize_da_prefix(clean.lower())
            is_cap = clean[0].isupper()
            results = []
            seen = set()

            def _format_candidate(cand_word):
                if any(ch.isupper() for ch in cand_word):
                    return cand_word
                return cand_word.capitalize() if is_cap else cand_word

            # 1. Personal / Custom Vocabulary List always appears at the top
            query_pkey = self._phonetic_key(low, lang=lang_code)
            for cw in self.custom_words:
                cw_low = cw.lower()
                if cw_low.startswith(low) and cw_low not in seen:
                    seen.add(cw_low)
                    results.append(_format_candidate(cw))
                    if len(results) >= limit:
                        return results
            if len(low) >= 2 and query_pkey:
                for cw in self.custom_words:
                    cw_low = cw.lower()
                    if cw_low not in seen and self._phonetic_key(cw_low, lang=lang_code) == query_pkey:
                        seen.add(cw_low)
                        results.append(_format_candidate(cw))
                        if len(results) >= limit:
                            return results

            # 2. Context-aware next-word predictions
            if prev_clean and prev_clean in context_map:
                for cw in context_map[prev_clean]:
                    if cw.startswith(low) and cw not in seen:
                        seen.add(cw)
                        results.append(cw.capitalize() if is_cap else cw)
                        if len(results) >= limit:
                            return results

            # 3. Math Mode vocabulary boost
            if self.math_mode:
                for mw in math_list:
                    if mw.startswith(low) and mw not in seen:
                        seen.add(mw)
                        results.append(mw.capitalize() if is_cap else mw)
                        if len(results) >= limit:
                            return results

            # 4. Direct prefix matches from active dictionary
            for w in vocab_list:
                if w.startswith(low) and w not in seen:
                    seen.add(w)
                    results.append(w.capitalize() if is_cap else w)
                    if len(results) >= limit:
                        return results

            # 4b. Every word in the built-in dictionary, plus all Danish forms from COR
            if len(low) >= 2:
                extra = LOCAL_DICTS[lang_code].starting_with(low, limit - len(results), skip=seen)
                if is_da:
                    extra += COR.starting_with(low, limit, skip=seen)
                    extra = sorted(dict.fromkeys(extra), key=lambda w: (len(w), w))
                for w in extra:
                    if len(results) >= limit:
                        return results
                    seen.add(w)
                    shown = LOCAL_DICTS[lang_code].words.get(w, w)
                    results.append(_format_candidate(shown))

            # 5. Phonetic "Sounds-Like" Boost for Danish & English (hv->v, sj->sh, ph->f, soft d, etc.)
            if len(low) >= 2 and query_pkey:
                for w in phonetic_map.get(query_pkey, []):
                    w_low = w.lower()
                    if w_low not in seen and abs(len(w_low) - len(low)) <= 3:
                        seen.add(w_low)
                        results.append(w.capitalize() if is_cap else w)
                        if len(results) >= limit:
                            return results

            # 6. Classic Soundex fallback
            if len(low) >= 2:
                code = self._soundex(low)
                for w in soundex_map.get(code, []):
                    w_low = w.lower()
                    if w_low not in seen and abs(len(w_low) - len(low)) <= 3:
                        seen.add(w_low)
                        results.append(w.capitalize() if is_cap else w)
                        if len(results) >= limit:
                            return results

            return results[:limit]
        except Exception as e:
            print("Predictor error handled safely:", e)
            fallback = self.da_starters if self.language == "da" else self.en_starters
            return fallback[:limit]


# =====================================================================
# 4. FLOATING WORD SUGGESTIONS CARD (MINI WORD STRIP)
# =====================================================================
# =====================================================================
# WHERE IS THE USER TYPING? (for suggestions beside the text cursor)
# =====================================================================
def place_beside(x, top, bottom, width, height, area):
    """Just under the cursor; above it near the bottom of the screen; always fully visible."""
    left, upper, right, lower = area
    px, py = x + 8, bottom + 8
    if py + height > lower:
        py = top - height - 8
    if px + width > right:
        px = x - width - 8
    return (max(left, min(px, right - width)), max(upper, min(py, lower - height)))


def find_text_caret():
    """Screen position (x, top, bottom) of the text cursor in the active Windows program, or None."""
    if sys.platform != "win32":
        return None
    try:
        from ctypes import wintypes

        class GUIThreadInfo(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("hwndActive", wintypes.HWND), ("hwndFocus", wintypes.HWND),
                        ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                        ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND),
                        ("rcCaret", wintypes.RECT)]

        user32 = ctypes.WinDLL("user32")
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
        user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GUIThreadInfo)]
        user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]

        window = user32.GetForegroundWindow()
        if not window:
            return None
        info = GUIThreadInfo()
        info.cbSize = ctypes.sizeof(info)
        if not user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(window, None), ctypes.byref(info)):
            return None

        # 1) The classic Windows cursor (Notepad and many older programs)
        rect = info.rcCaret
        if info.hwndCaret and rect.bottom > rect.top:
            point = wintypes.POINT(rect.left, rect.top)
            if user32.ClientToScreen(info.hwndCaret, ctypes.byref(point)):
                return point.x, point.y, point.y + rect.bottom - rect.top

        # 2) UI Automation text range: browsers, Electron apps, Office and custom editors. The answer comes from
        #    a cache that a background thread keeps fresh, so typing never waits for it
        found = _uia.cached_caret(window)
        if found:
            return found

        # 3) The accessibility cursor (programs that draw their own)
        return _accessible_caret(info.hwndFocus or window)
    except Exception as e:
        print("Text cursor note:", e)
        return None


def _accessible_caret(window):
    from ctypes import wintypes

    class Guid(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD),
                    ("d", ctypes.c_ubyte * 8)]

    class Variant(ctypes.Structure):  # plain fields: ctypes cannot pass a union by value
        _fields_ = [("vt", wintypes.WORD), ("r1", wintypes.WORD), ("r2", wintypes.WORD),
                    ("r3", wintypes.WORD), ("value", ctypes.c_size_t), ("extra", ctypes.c_size_t)]

    iid = Guid(0x618736E0, 0x3C3D, 0x11CF, (ctypes.c_ubyte * 8)(0x81, 0x0C, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71))
    ctypes.WinDLL("ole32").CoInitialize(None)
    oleacc = ctypes.WinDLL("oleacc")
    oleacc.AccessibleObjectFromWindow.argtypes = [
        wintypes.HWND, wintypes.DWORD, ctypes.POINTER(Guid), ctypes.POINTER(ctypes.c_void_p)]
    oleacc.AccessibleObjectFromWindow.restype = ctypes.c_long
    caret = ctypes.c_void_p()
    if oleacc.AccessibleObjectFromWindow(window, 0xFFFFFFF8, ctypes.byref(iid), ctypes.byref(caret)) != 0 or not caret:
        return None
    table = ctypes.cast(caret, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    long_ptr = ctypes.POINTER(ctypes.c_long)
    location = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, long_ptr, long_ptr,
                                  long_ptr, long_ptr, Variant)(table[22])  # IAccessible::accLocation
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])
    try:
        x, y, w, h = ctypes.c_long(), ctypes.c_long(), ctypes.c_long(), ctypes.c_long()
        itself = Variant()
        itself.vt = 3  # VT_I4, value 0: the object itself
        result = location(caret, ctypes.byref(x), ctypes.byref(y), ctypes.byref(w), ctypes.byref(h), itself)
        if result != 0 or h.value <= 0 or (x.value == 0 and y.value == 0):
            return None
        return x.value, y.value, y.value + h.value
    finally:
        release(caret)


def screen_area(x, y, fallback):
    """The usable area (without the taskbar) of the screen that holds this point."""
    if sys.platform != "win32":
        return fallback
    try:
        from ctypes import wintypes

        class MonitorInfo(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

        user32 = ctypes.WinDLL("user32")
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.MonitorFromPoint.restype = ctypes.c_void_p
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MonitorInfo)]
        info = MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(user32.MonitorFromPoint(wintypes.POINT(x, y), 2), ctypes.byref(info)):
            work = info.rcWork
            return work.left, work.top, work.right, work.bottom
    except Exception as e:
        print("Screen note:", e)
    return fallback


def active_window_id():
    if sys.platform != "win32":
        return None
    try:
        return ctypes.windll.user32.GetForegroundWindow()
    except Exception:
        return None


def fit_word(word, measure, room, parts=""):
    """Returns (font size, text) so the whole word fits in 'room' pixels.
    The letters shrink a little first; only then is the word split over two lines."""
    for size in (12, 11, 10):
        if measure(word, size) <= room:
            return size, word
    middle = len(word) // 2
    cuts, length = [], 0
    for part in parts.split("+")[:-1]:  # prefer to split between the parts of a compound
        length += len(part.strip().replace("-", ""))
        cuts.append(length)
    cut = min(cuts, key=lambda c: abs(c - middle)) if cuts else middle
    if not len(word) // 4 <= cut <= len(word) * 3 // 4:
        cut = middle
    return 10, word[:cut] + "-\n" + word[cut:]


# =====================================================================
# DANISH LETTERS FROM PICTURES
# =====================================================================
DANISH_MISREADS = (("aa", ("å",)), ("ae", ("æ",)), ("oe", ("ø",)), ("o", ("ø",)), ("ö", ("ø",)),
                   ("a", ("å", "æ")), ("ä", ("æ",)), ("á", ("å",)), ("à", ("å",)))


# Everyday words that must never be "repaired", even if a word list is missing them
DANISH_KEEP = frozenset("a ad af alt at bag bare da dag dog ham han har hos jo kan man mange mod nok "
                        "og om op os skal to tre var".split())


def restore_danish_letters(word, known, ranks):
    """Puts back æ, ø or å when text recognition dropped them and the result is a Danish word.
    A word that is already a common Danish word (such as "for" or "rad") is left alone."""
    low = word.lower()
    if low in DANISH_KEEP:
        return word
    forms = [("", 0)]  # (spelling so far, letters changed)
    i = 0
    while i < len(low):
        for wrong, rights in DANISH_MISREADS:
            if low.startswith(wrong, i):
                forms = [(f + wrong, n) for f, n in forms] + [(f + right, n + 1) for f, n in forms for right in rights]
                i += len(wrong)
                break
        else:
            forms = [(f + low[i], n) for f, n in forms]
            i += 1
        if len(forms) > 600:
            return word  # too many possibilities to guess safely
    found = [(n, ranks.get(f, 10 ** 9), f) for f, n in forms if n and f in known]
    if low in known:
        # Only replace a rare "word" like "pa" when the Danish spelling is very common
        found = [x for x in found if x[1] < 300 and ranks.get(low, 10 ** 9) > 5000]
    if not found:
        return word
    found.sort()
    if len(found) > 1 and found[0][:2] == found[1][:2]:
        return word  # two equally likely words: do not guess
    best = found[0][2]
    if word.isupper() and len(word) > 1:
        return best.upper()
    return best[0].upper() + best[1:] if word[0].isupper() else best


WINDOWS_OCR_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Result($operation, $type) { $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation)); $task.Wait() | Out-Null; $task.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage((New-Object Windows.Globalization.Language $env:DA_LANG))
if ($engine -eq $null) { exit 2 }
$file = Wait-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:DA_PNG)) ([Windows.Storage.StorageFile])
$stream = Wait-Result ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Wait-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Wait-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$result = Wait-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = $result.Lines | ForEach-Object { $_.Text }
[IO.File]::WriteAllText($env:DA_OUT, ($lines -join "`n"), [Text.Encoding]::UTF8)
$stream.Dispose()
"""


class ClipboardBackup:
    """Remembers everything on the clipboard (text, pictures, copied files) and puts it back later.

    The app borrows the clipboard to paste a word or to copy the selected text. Without this, a copied picture
    or file would be lost. On Windows every ordinary format is saved; elsewhere only the text is."""

    SKIP = {2, 3, 9, 14}  # bitmaps and metafiles: Windows rebuilds them from the other formats
    LIMIT = 96 * 1024 * 1024

    def __init__(self):
        self.text = ""
        self.items = None
        self.x11 = None
        try:
            self.text = pyperclip.paste()
        except Exception:
            self.text = ""
        if sys.platform == "win32":
            try:
                self.items = self._read()
            except Exception as e:
                print("Clipboard backup note:", e)
                self.items = None
        elif shutil.which("xclip"):
            self._read_x11()

    X11_KINDS = ("image/png", "text/uri-list")  # a copied picture, or copied files

    def _read_x11(self):
        """On Linux (X11 with xclip), a copied picture or file list is kept as well."""
        try:
            listing = subprocess.run(["xclip", "-selection", "clipboard", "-t", "TARGETS", "-o"],
                                     capture_output=True, text=True, timeout=2).stdout.split()
            for kind in self.X11_KINDS:
                if kind in listing:
                    data = subprocess.run(["xclip", "-selection", "clipboard", "-t", kind, "-o"],
                                          capture_output=True, timeout=5).stdout
                    if data and len(data) <= self.LIMIT:
                        self.x11 = (kind, data)
                        return
        except Exception as e:
            print("Clipboard backup note:", e)

    @staticmethod
    def _libs():
        return ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)

    def _open(self, user32):
        for _ in range(15):
            if user32.OpenClipboard(None):
                return True
            time.sleep(0.02)
        return False

    def _read(self):
        user32, kernel32 = self._libs()
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.EnumClipboardFormats.argtypes = [ctypes.c_uint]
        user32.EnumClipboardFormats.restype = ctypes.c_uint
        user32.GetClipboardData.argtypes = [ctypes.c_uint]
        user32.GetClipboardData.restype = ctypes.c_void_p
        kernel32.GlobalSize.argtypes = [ctypes.c_void_p]
        kernel32.GlobalSize.restype = ctypes.c_size_t
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        if not self._open(user32):
            return None
        items, total = [], 0
        try:
            fmt = 0
            while True:
                fmt = user32.EnumClipboardFormats(fmt)
                if not fmt:
                    break
                if fmt in self.SKIP or 0x80 <= fmt <= 0x8F or 0x200 <= fmt <= 0x3FF:
                    continue
                handle = user32.GetClipboardData(fmt)
                if not handle:
                    continue
                size = kernel32.GlobalSize(handle)
                if size <= 0:
                    continue
                total += size
                if total > self.LIMIT:
                    return None  # too big to keep safely: fall back to the text only
                pointer = kernel32.GlobalLock(handle)
                if not pointer:
                    continue
                try:
                    items.append((fmt, ctypes.string_at(pointer, size)))
                finally:
                    kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
        return items

    def restore(self):
        try:
            if self.x11 is not None:
                kind, data = self.x11
                subprocess.run(["xclip", "-selection", "clipboard", "-t", kind, "-i"], input=data, timeout=5)
                return
            if self.items is None:
                pyperclip.copy(self.text)
                return
            self._write(self.items)
        except Exception as e:
            print("Clipboard restore note:", e)
            try:
                pyperclip.copy(self.text)
            except Exception:
                _swallowed()

    def _write(self, items):
        user32, kernel32 = self._libs()
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
        if not self._open(user32):
            raise RuntimeError("the clipboard is busy")
        try:
            user32.EmptyClipboard()
            for fmt, data in items:
                handle = kernel32.GlobalAlloc(0x0002, len(data) + 1)  # GMEM_MOVEABLE
                if not handle:
                    continue
                pointer = kernel32.GlobalLock(handle)
                if not pointer:
                    kernel32.GlobalFree(handle)
                    continue
                ctypes.memmove(pointer, data, len(data))
                kernel32.GlobalUnlock(handle)
                if not user32.SetClipboardData(fmt, handle):
                    kernel32.GlobalFree(handle)
        finally:
            user32.CloseClipboard()


_uia_local = threading.local()  # one Windows accessibility connection per thread


def is_password_field(wait=0.15):
    """True when the typing cursor is in a password box (Windows).
    Programs that do not report their password boxes to Windows cannot be recognised.
    wait: the longest this may take (seconds) for a program that answers slowly; 0 = never wait, use the last
    answer. A typing thread or the window must never hang on a program that does not answer."""
    if sys.platform != "win32":
        return False
    try:
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32")
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        window = user32.GetForegroundWindow()
        process = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(process))
        if process.value == os.getpid():
            return False  # this app has no password boxes
        if _classic_password_box(window):
            return True
        answer = _uia.password_box(int(window or 0), timeout=wait)
        if answer is not None:
            return bool(answer)
        return _slow_password_box(wait)
    except Exception as e:
        print("Password field check:", e)
        return False


_slow_pw = {"value": False}


def _slow_password_box(wait):
    """Without the UI Automation package: the older check, but on its own thread so it can be given up on."""
    if _slow_pw.get("busy"):
        return _slow_pw["value"]  # the last question has not been answered yet: do not ask again
    box = {}

    def work():
        try:
            box["value"] = bool(_uia_password_box())
            _slow_pw["value"] = box["value"]
        except Exception:
            _swallowed()
        finally:
            _slow_pw["busy"] = False

    _slow_pw["busy"] = True
    thread = threading.Thread(target=work, daemon=True, name="password-check")
    thread.start()
    thread.join(max(0.0, wait))
    return box.get("value", _slow_pw["value"])


def _classic_password_box(window):
    from ctypes import wintypes

    class GUIThreadInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("hwndActive", wintypes.HWND), ("hwndFocus", wintypes.HWND),
                    ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                    ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND),
                    ("rcCaret", wintypes.RECT)]

    user32 = ctypes.WinDLL("user32")
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GUIThreadInfo)]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    info = GUIThreadInfo()
    info.cbSize = ctypes.sizeof(info)
    if not user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(window, None), ctypes.byref(info)):
        return False
    if not info.hwndFocus:
        return False
    name = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(info.hwndFocus, name, 128)
    return "edit" in name.value.lower() and bool(user32.GetWindowLongW(info.hwndFocus, -16) & 0x20)  # ES_PASSWORD


def _uia_password_box():
    """Asks Windows UI Automation (used by browsers and modern programs) about the focused field."""
    from ctypes import wintypes

    class Guid(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD),
                    ("d", ctypes.c_ubyte * 8)]

    class Variant(ctypes.Structure):
        _fields_ = [("vt", wintypes.WORD), ("r1", wintypes.WORD), ("r2", wintypes.WORD),
                    ("r3", wintypes.WORD), ("value", ctypes.c_size_t), ("extra", ctypes.c_size_t)]

    def method(obj, index, *argtypes):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(table[index])

    automation = getattr(_uia_local, "automation", None)
    if automation is None:
        ole32 = ctypes.WinDLL("ole32")
        ole32.CoInitialize(None)
        clsid = Guid(0xFF48DBA4, 0x60EF, 0x4201, (ctypes.c_ubyte * 8)(0xAA, 0x87, 0x54, 0x10, 0x3E, 0xEF, 0x59, 0x4E))
        iid = Guid(0x30CBE57D, 0xD9D0, 0x452A, (ctypes.c_ubyte * 8)(0xAB, 0x13, 0x7A, 0xC5, 0xAC, 0x48, 0x25, 0xEE))
        ole32.CoCreateInstance.argtypes = [ctypes.POINTER(Guid), ctypes.c_void_p, wintypes.DWORD,
                                           ctypes.POINTER(Guid), ctypes.POINTER(ctypes.c_void_p)]
        automation = ctypes.c_void_p()
        if ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(automation)) != 0:
            return False
        _uia_local.automation = automation
    element = ctypes.c_void_p()
    if method(automation, 8, ctypes.POINTER(ctypes.c_void_p))(automation, ctypes.byref(element)) != 0 or not element:
        return False  # 8 = GetFocusedElement
    try:
        answer = Variant()
        # 10 = GetCurrentPropertyValue, 30019 = IsPassword
        if method(element, 10, ctypes.c_int, ctypes.POINTER(Variant))(element, 30019, ctypes.byref(answer)) != 0:
            return False
        return answer.vt == 11 and bool(answer.value & 0xFFFF)  # VT_BOOL
    finally:
        method(element, 2)(element)  # Release


def foreground_is_own_process():
    """True while the window in front belongs to this program (the person just clicked on the mini words or on
    the bar). That is not 'another program', so the typing place must not be forgotten."""
    if sys.platform != "win32":
        return False
    try:
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value == os.getpid()
    except Exception:
        return False


def foreground_is_shell():
    """True when the window in front is the desktop or the taskbar: nowhere to type."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        name = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(user32.GetForegroundWindow(), name, 64)
        return name.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                              "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland")
    except Exception:
        return False


def foreground_window_rect():
    """(left, top, right, bottom) of the program in front, or None."""
    if sys.platform != "win32":
        return None
    try:
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        rect = wintypes.RECT()
        if user32.GetWindowRect(user32.GetForegroundWindow(), ctypes.byref(rect)):
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        _swallowed()
    return None


def keep_inside_window(caret):
    """A guessed text place that lies outside the program in front (a stale mouse position) is pulled back inside
    that program's window, so the suggestions never show up far away from where the person types."""
    if sys.platform != "win32" or caret is None:
        return caret
    try:
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        rect = wintypes.RECT()
        if not user32.GetWindowRect(user32.GetForegroundWindow(), ctypes.byref(rect)):
            return caret
        x, top, bottom = caret
        height = max(1, bottom - top)
        if rect.right - rect.left < 100 or rect.bottom - rect.top < 100:
            return caret
        nx = max(rect.left + 12, min(x, rect.right - 160))
        ny = max(rect.top + 12, min(top, rect.bottom - height - 12))
        return nx, ny, ny + height
    except Exception:
        return caret


class FloatingWordSuggestionsPopup:
    IGNORED_SCAN_CODES = {
        64, 65, 66,
        173, 174, 175, 176, 177, 178, 179, 180, 181, 182, 183,
        57376, 57390, 57392, 57360, 57369, 57378, 57380
    }
    WORD_END_KEYS = {
        "enter", "tab", "esc", "left", "right", "up", "down", "home", "end", "page up", "page down",
        "delete", "insert", "clear", "num lock", "print screen",
    }
    IGNORED_KEY_PREFIXES = (
        "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
        "volume", "media", "browser", "launch", "play", "pause", "next", "previous", "stop", "mute"
    )

    def __init__(
        self,
        parent_root,
        predictor,
        tts,
        speak_suggestions_var=None,
        space_on_word_var=None,
        on_close_callback=None,
        on_insert_to_notepad=None,
        follow_caret=False,
        direct_insert_var=None,
        mini_var=None,
        mini_only_var=None,
        reranker=None,
        mini_pos_var=None
    ):
        self.mini_pos_var = mini_pos_var  # 'side' (beside the cursor), 'above' or 'below' the line being typed
        self.reranker = reranker            # (sentence words, candidates) -> candidates in a better order, or None
        self._sentence_words = []
        self._rerank_gen = 0
        self._rerank_timer = None
        self._rerank_out = None
        self.mini_var = mini_var            # True: the best words also show on the line being typed
        self.mini_only_var = mini_only_var  # True: the list itself stays hidden while the mini words are on
        self.mini_win = None
        self.mini_labels = []
        self._mini_visible = False
        self._mini_idle_id = None
        self._mini_follow_id = None   # re-places the strip while it shows (the text may wrap to a new line)
        self._mini_geom = None        # (width, height, x, y) the strip was last given
        self._mini_beat_id = None     # the watchdog that keeps the strip on while the setting is on
        self._mini_nudge = None       # (x, line, distance, until): a picked word is on its way into the text
        self._mini_last_caret = None  # the line the strip was last placed for
        self._mini_glide_id = None    # the strip glides to its new place instead of jumping
        self._mini_focus_key = None   # which box has the keyboard (left and right edge)
        self._last_key_t = 0.0        # when a letter was last typed
        self._last_key_window = None  # foreground application that received the latest real keystroke
        self._last_busy_log = 0.0
        self._box_memory = {}         # box -> what was typed in it, for when the person comes back to it
        self._mini_box_id = None      # the box the typed letters belong to
        self._mini_restore = False    # a program switch cleared the letters: give the box back its own on return
        self._click_t = 0.0           # when the mouse was last clicked outside the strip
        self._mini_words_stale = False  # another box got the keyboard: its words are not the old box's
        self._key_busy_since = 0.0    # when the key handler started on the key it is busy with (0 = idle)
        self._mini_quiet_until = 0.0  # no new try before this time (a password box was just found)
        self._last_insert_t = 0.0     # when a word was last picked from the strip or the list
        self._caret_cache = (0.0, None)
        self._field_key = None    # the box being typed in; another box means the old guesses are wrong
        self._restore_reader = lambda: None
        self._track_window = None  # following the text cursor by counting letters (see follow_caret)
        self._track_state = None
        self._track_key = None
        self._track_cols = 0
        self._track_len = 0
        self._tail = ""           # the last letters typed on this line, so Backspace can bring the words back
        self._last_pick_t = 0.0
        self._pick_flag = False   # a word was just picked from the suggestions
        self._pick_floor = None   # (x, top, columns): the cursor is at least this far right after a pick
        self._last_caret = None
        self._anchor_t = 0.0
        self._caret_real = False
        self._anchor = None       # where typing started: the last click, else where the suggestions first showed
        self._mouse_was_down = False
        self.follow = bool(follow_caret)  # True: beside the text cursor. False: panel you drag
        self.direct_insert_var = direct_insert_var  # True: type words with SendInput instead of the clipboard
        self.pinned = False       # True: the list stays where the user put it instead of following the cursor
        self.pin_pos = None
        self._glide_id = None
        self._last_target = None
        self.pin_lbl = None
        self.page_size = 6 if self.follow else 10
        self._visible = True
        self._idle_id = None
        self._last_typed = 0.0
        self._typing_window = None
        self.parent_root = parent_root
        self.predictor = predictor
        self.tts = tts
        self.speak_suggestions_var = speak_suggestions_var
        self.space_on_word_var = space_on_word_var
        self.on_close_callback = on_close_callback
        self.on_mini_visibility = None  # the app switches the pick-a-word shortcuts on while the mini words show
        self.on_insert_to_notepad = on_insert_to_notepad
        self.is_dark_mode = bool(getattr(parent_root, "_is_dark_mode", False))

        self.win = tk.Toplevel(parent_root)
        self.win.title("Word Suggestions")
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-disabled", False)
            if sys.platform == "win32":
                self.win.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
                GWL_EXSTYLE = -20
                WS_EX_NOACTIVATE = 0x08000000
                cur_ex = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, cur_ex | WS_EX_NOACTIVATE)
        except Exception:
            _swallowed()
        popup_bg = "#0F172A" if self.is_dark_mode else "#FFFFFF"
        self.win.configure(bg=popup_bg)

        px = parent_root.winfo_x() + 140
        py = parent_root.winfo_y() + 115
        self.base_width = 240 if self.follow else 220
        self.width = self.base_width
        self.panel_pos = (px, py)  # where the user wants the panel
        self._fonts = {}
        self.win.geometry(f"220x465+{px}+{py}")

        self.drag_x = 0
        self.drag_y = 0
        self.current_page = 0
        self.typed_buffer = ""
        self.prev_word_buffer = ""
        self.prev2_word_buffer = ""
        self.all_suggestions = self.predictor.predict("", prev_word="", limit=30)
        self.row_labels = []
        self.page_buttons = []
        self._hook_id = None
        self._win_hook_handle = None
        self._win_hook_proc = None
        self._win_hook_thread = None
        self._win_hook_tid = None
        self._last_hover_word = ""
        self._hover_timer_id = None
        self._refresh_timer_id = None
        self._inserting_word = False
        self._insert_lock = threading.Lock()
        self._closing = False

        self._build_popup_ui()
        self._refresh_list()
        if self.follow:
            # Show it briefly so the user sees it is on, then wait for typing
            self.win.update_idletasks()
            self.follow_size = (self.width, self.win.winfo_reqheight())
            self.win.geometry(f"{self.follow_size[0]}x{self.follow_size[1]}+{px}+{py}")
            self._idle_id = self.win.after(3000, self._hide)
        self._start_global_key_listener()
        self._apply_list_visibility()

    # ---- mini word suggestion: the best words on the line being typed ----
    MINI_WORDS = 3
    pick_key_names = frozenset()  # the last key of the pick-a-word shortcuts, set by the app
    pick_combos = {}              # last key -> (modifier names, word number 0-2), set by the app
    pick_call = None              # runs a function on the window thread (the app's UiQueue.call)

    @staticmethod
    def _context_from_tail(tail):
        """(letters of the word being typed, word before it, the one before that) from the text just typed."""
        i = len(tail)
        while i > 0 and (tail[i - 1].isalpha() or tail[i - 1] in "'*?#"):
            i -= 1
        buf, rest = tail[i:], tail[:i]
        prev = prev2 = ""
        if rest.endswith(" "):
            parts = rest.split()
            def wordlike(w):
                return bool(w) and all(c.isalpha() or c == "'" for c in w)
            if parts and wordlike(parts[-1]):
                prev = parts[-1]
                if len(parts) > 1 and wordlike(parts[-2]):
                    prev2 = parts[-2]
        return buf[-48:], prev, prev2

    def _pick_held(self, mods):
        for m in mods:
            down = False
            try:
                down = bool(keyboard.is_pressed(m))
            except Exception:
                _swallowed()
            if not down and sys.platform == "win32":
                vk = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "windows": 0x5B}.get(m)
                try:
                    down = bool(vk and ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
                except Exception:
                    _swallowed()
            if not down:
                return False
        return True

    def _try_pick_key(self, low_name):
        """A pick-a-word shortcut, read straight from the key stream (does not depend on the hotkey tables)."""
        combo = self.pick_combos.get(low_name)
        if not combo or not self._pick_held(combo[0]):
            return False
        now = time.monotonic()
        if now - self._last_pick_t > 0.3:  # a held key repeats: pick once
            self._last_pick_t = now
            index = combo[1]
            try:
                if self.pick_call is not None:
                    self.pick_call(lambda: self._pick_shown_word(index))
                else:
                    self.win.after(0, lambda: self._pick_shown_word(index))
            except Exception:
                _swallowed()
        return True

    def _new_line(self):
        """Enter: the cursor is one line further down, at the start of the line."""
        a, cols = self._last_caret, self._track_cols
        self._handle_typed_token("RESET")
        self._forget_caret_track()
        if a is not None and not self._caret_real:
            field = _uia.cached_field(self._typing_window)
            x = field[0] + 8 if field else a[0] - cols * 8
            line = max(16, a[2] - a[1])
            self._anchor = (max(0, int(x)), a[1] + line, a[2] + line)
            self._anchor_t = time.monotonic()

    def _mini_on(self):
        """Whether the compact, cursor-adjacent word strip is enabled."""
        try:
            return self.mini_var is not None and bool(self.mini_var.get())
        except Exception:
            return False

    def _list_hidden(self):
        try:
            return self._mini_on() and self.mini_only_var is not None and bool(self.mini_only_var.get())
        except Exception:
            return False

    def mini_settings_changed(self):
        self._apply_list_visibility()
        self._update_mini()

    def _apply_list_visibility(self):
        if self._closing:
            return
        try:
            if self._list_hidden():
                self._hide()
            elif not self.follow:
                x, y = self.panel_pos
                self.win.geometry(f"{self.width}x465+{x}+{y}")
                self._visible = True
            if not self._mini_on():
                self._hide_mini()
        except Exception:
            _swallowed()

    def _caret(self):
        """The text cursor, asked for at most once per keystroke (the list and the mini words share it)."""
        now = time.monotonic()
        if now - self._caret_cache[0] < 0.06:
            return self._caret_cache[1]
        caret = find_text_caret()
        self._caret_cache = (now, caret)
        return caret

    def _typing_caret(self):
        """The text cursor, corrected for programs whose reported cursor stands still while typing."""
        caret = self._caret()
        self._caret_real = caret is not None
        try:
            window = active_window_id()
            if foreground_is_own_process() and self._track_window is not None:
                window = self._track_window  # a click on the mini words: the person is still in the same program
            if window != self._track_window:  # another program: start again from what it reports
                self._track_window, self._track_state, self._track_cols = window, None, 0
                self._track_key = None
                if time.monotonic() - self._anchor_t > 3:  # a click that brought this program forward counts
                    self._anchor = None
            if caret is None:
                field = _uia.cached_field(window)
                if field:
                    # Left, top and right edge only: a box that grows downward as the text wraps is the SAME box
                    fk = tuple(int(v) // 24 for v in (field[0], field[1], field[2]))
                    if self._field_key is not None and fk != self._field_key:
                        # A different box (another site, a search bar): nothing from the old one applies
                        self._forget_caret_track()
                        self._tail = self.typed_buffer = self.prev_word_buffer = self.prev2_word_buffer = ""
                        self._anchor = (field[0] + 8, field[1], min(field[3], field[1] + 26))
                        self._anchor_t = time.monotonic()
                    self._field_key = fk
            else:
                self._field_key = None
            key = (self.prev_word_buffer, self.prev2_word_buffer)
            typed_len = len(self.typed_buffer)
            if self._track_key is None:
                self._track_cols = 0
            else:
                new_word = key != self._track_key and bool(self.prev_word_buffer)
                if new_word and self._pick_flag and self._last_caret:
                    # A word was picked from the list: whatever the program reports, the cursor is now at least
                    # past the word that was typed in, so the suggestions must not stay on top of it
                    cw = self._track_state["char_w"] if self._track_state else 8.0
                    ahead = len(self.prev_word_buffer) - self._track_len + 1
                    lx, lt, lb = self._last_caret
                    self._pick_floor = [lx + max(1, ahead) * cw, lt, self._track_cols + max(1, ahead)]
                if new_word:
                    self._pick_flag = False
                self._track_cols = typed_columns(self._track_cols, self._track_len, typed_len,
                                                 new_word, len(self.prev_word_buffer))
                if self._track_state and self._track_cols < self._track_state["cols"]:
                    self._track_cols = self._track_state["cols"]  # erased back to where the typing started
            self._track_key, self._track_len = key, typed_len
            if caret is None and self._track_state is None:
                # The program does not tell where its text cursor is (a browser address bar, for one). Start from
                # the mouse pointer ONCE and keep that start, so later letters and picked words move along from it.
                if self._anchor is None:
                    x, y = self.win.winfo_pointerx(), self.win.winfo_pointery()
                    self._anchor = (x, y - 10, y + 14)
                    self._anchor_t = time.monotonic()
                caret = self._anchor
                self._track_state = {"seen": caret, "cols": self._track_cols, "char_w": 8.0}
            else:
                self._track_state, caret = follow_caret(self._track_state, caret, self._track_cols)
            floor = self._pick_floor
            if floor and caret:
                x, top, bottom = caret
                cw = self._track_state["char_w"] if self._track_state else 8.0
                fx = floor[0] + (self._track_cols - floor[2]) * cw
                if abs(top - floor[1]) > max(1, bottom - top) // 2 or x >= fx:
                    self._pick_floor = None  # another line, or the program really did report the new place
                else:
                    caret = (int(fx), top, bottom)
            self._last_caret = caret
        except Exception:
            _swallowed()
        return caret

    def _poll_click(self):
        """A click in the text puts the cursor there: the next typing starts from that spot, not from where the
        mouse happens to be later."""
        if self._closing:
            return
        try:
            if sys.platform == "win32":
                down = bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)
                if down and not self._mouse_was_down:
                    x, y = self.win.winfo_pointerx(), self.win.winfo_pointery()
                    own = False
                    if self.mini_win is not None and self.mini_win.winfo_exists():
                        left, top = self.mini_win.winfo_rootx(), self.mini_win.winfo_rooty()
                        own = (left <= x < left + self.mini_win.winfo_width()
                               and top <= y < top + self.mini_win.winfo_height())
                    if not own and not foreground_is_own_process():
                        self._verify_click(x, y)  # a click on a button or empty space leaves the strip alone
                self._mouse_was_down = down
                result = getattr(self, "_click_result", None)
                if result is not None:
                    self._click_result = None
                    self._click_checked(*result)
        except Exception:
            _swallowed()
        try:
            self.win.after(60, self._poll_click)
        except Exception:
            _swallowed()

    def _forget_caret_track(self):
        self._track_state, self._track_key, self._track_cols, self._track_len = None, None, 0, 0
        self._pick_floor, self._last_caret, self._pick_flag = None, None, False

    def _build_mini(self):
        dark = self.is_dark_mode
        bg = "#0F172A" if dark else "#FFFFFF"
        border = "#38BDF8" if dark else "#0284C7"
        fg = "#F8FAFC" if dark else "#0F172A"
        hover = "#334155" if dark else "#E0F2FE"
        win = tk.Toplevel(self.parent_root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.geometry("+-32000+-32000")
        try:
            if sys.platform == "win32":  # clicking a mini word must not take the keyboard from the program
                win.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
                style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
                ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x08000000)
        except Exception:
            _swallowed()
        frame = tk.Frame(win, bg=bg, highlightbackground=border, highlightthickness=1)
        frame.pack(fill="both", expand=True)
        divider = "#475569" if dark else "#BAE6FD"
        self.mini_dividers = []
        for i in range(self.MINI_WORDS):
            frame.grid_columnconfigure(2 * i, uniform="mini_slot", minsize=74)  # equal slots, like a phone keyboard
            frame.grid_columnconfigure(2 * i + 1, minsize=1)
            if i < self.MINI_WORDS - 1:
                self.mini_dividers.append(tk.Frame(frame, bg=divider, width=1))
        frame.grid_rowconfigure(0, weight=1)
        for i in range(self.MINI_WORDS):
            lbl = tk.Label(frame, text="", width=9, anchor="center",
                           font=("Segoe UI", 11, "bold" if i == 0 else "normal"),
                           fg=fg, bg=bg, padx=4, pady=2, cursor="hand2")
            lbl.full_word = ""
            lbl.bind("<ButtonRelease-1>", lambda e, l=lbl: self._insert_word(l.full_word))
            lbl.bind("<Button-3>", lambda e, l=lbl: l.full_word and self.tts.speak(l.full_word))
            lbl.bind("<Enter>", lambda e, l=lbl: l.config(bg=hover))
            lbl.bind("<Leave>", lambda e, l=lbl: l.config(bg=bg))
            self.mini_labels.append(lbl)
        self.mini_win = win

    def _update_mini(self):
        """Keep the mini strip available whenever enabled; refresh words as typing changes."""
        if self._closing:
            return
        if not self._mini_on():
            self._hide_mini()
            return
        # Never surface suggestions in password fields, even in the always-on mode.
        try:
            if is_password_field(wait=0):  # the window thread never waits for another program
                self._mini_quiet_until = time.monotonic() + 1.5
                self._hide_mini()
                return
        except Exception:
            pass

        # A cleared prefix (after a space, punctuation, or deleting the whole word)
        # is still an enabled mini-suggestion session. Ask for next-word suggestions
        # rather than treating an empty prefix as a reason to turn the strip off.
        words = [w for w in self.all_suggestions[:self.MINI_WORDS] if w]
        if not words:
            try:
                words = [w for w in self.predictor.predict(
                    "", prev_word=self.prev_word_buffer, limit=self.MINI_WORDS,
                    prev2_word=self.prev2_word_buffer
                )[:self.MINI_WORDS] if w]
            except Exception:
                LOG.exception("Getting next-word suggestions failed")

        # Keep the enabled strip alive even when there are temporarily no candidates.
        # The neutral placeholder makes the enabled state visible without covering text.
        if not words:
            words = ["…"]

        try:
            if self.mini_win is None or not self.mini_win.winfo_exists():
                self.mini_labels = []
                self._build_mini()
            for lbl in self.mini_labels:
                lbl.grid_forget()
            for div in getattr(self, "mini_dividers", []):
                div.grid_forget()
            for i, (lbl, word) in enumerate(zip(self.mini_labels, words)):
                lbl.full_word = "" if word == "…" else word
                lbl.config(text=word, state="disabled" if word == "…" else "normal")
                lbl.grid(row=0, column=2 * i, sticky="nsew")
                if i > 0 and i - 1 < len(self.mini_dividers):
                    self.mini_dividers[i - 1].grid(row=0, column=2 * i - 1, sticky="ns", pady=4)
            self.mini_win.update_idletasks()
            self._last_typed = time.monotonic()
            window_now = active_window_id()
            if window_now != self._typing_window:
                self._mini_geom = None  # typing in another window: the strip goes there, not where it was
            self._typing_window = window_now
            # The strip follows the typing, so it moves clear of the text as the line grows. Small wobbles in
            # the cursor estimate are ignored in _place_mini, so it does not shake or jump about by itself.
            self._place_mini(fast_field=True)
            self._mini_visible = True
            self._tell_mini_visibility(True)
            self._watch_mini_idle()
            self._watch_mini_follow()
        except Exception:
            LOG.exception("Showing the mini word suggestion failed")

    def _mini_pos(self):
        try:
            value = self.mini_pos_var.get() if self.mini_pos_var is not None else "side"
        except Exception:
            value = "side"
        return value if value in ("side", "above", "below") else "side"

    # What was typed in a box is remembered while the person types somewhere else for a while, so coming back
    # to it (and clicking into it) continues the word: a Y typed in one place is still there on return.
    def _box_id(self, field):
        return (self._typing_window, int(field[0]) // 24, int(field[2]) // 24, int(field[1]) // 120)

    def _save_box_memory(self):
        if self._mini_box_id is None or not (self.typed_buffer or self._tail):
            return
        self._box_memory[self._mini_box_id] = (self.typed_buffer, self.prev_word_buffer, self.prev2_word_buffer,
                                               self._tail, time.monotonic())
        while len(self._box_memory) > 8:
            self._box_memory.pop(next(iter(self._box_memory)))

    def _load_box_memory(self, box_id):
        item = self._box_memory.pop(box_id, None)
        if not item or time.monotonic() - item[4] > 180:
            return False
        self.typed_buffer, self.prev_word_buffer, self.prev2_word_buffer, self._tail = item[:4]
        try:
            self.all_suggestions = self.predictor.predict(self.typed_buffer, prev_word=self.prev_word_buffer,
                                                          limit=30, prev2_word=self.prev2_word_buffer)
        except Exception:
            self.all_suggestions = []
            _swallowed()
        return True

    def _check_focus_change(self):
        """The person clicked into another box (from a note to a search bar, say): what was learned about the old
        box - where the cursor is, what was typed - does not apply, so the strip starts again where the new box is.
        What was typed in the old box is remembered for when the person comes back to it.
        Only a click counts. While typing, a program may swap the box it reports (a search bar opens its drop-down
        list), and that must never throw away the letters typed so far."""
        field = _uia.cached_field(self._typing_window, refresh_every=0.1)
        key = (int(field[0]) // 24, int(field[2]) // 24) if field else None  # left and right edge: not the scroll
        if field and (self._mini_box_id is None or self._mini_box_id[0] != self._typing_window):
            self._mini_box_id = self._box_id(field)  # another program: its box
        if (field and self._mini_restore and not self.typed_buffer and not self._tail
                and time.monotonic() - self._click_t < 3.0):
            # Back from another program, and clicked into a box: it gets its own letters back
            self._mini_restore = False
            new_id = self._box_id(field)
            if self._load_box_memory(new_id):
                self._mini_box_id = new_id
                self._mini_geom = None
                self._mini_words_stale = True
        if (key is not None and self._mini_focus_key is not None and key != self._mini_focus_key
                and time.monotonic() - self._click_t < 1.2):
            self._save_box_memory()
            self._forget_caret_track()
            self._tail = self.typed_buffer = self.prev_word_buffer = self.prev2_word_buffer = ""
            self._field_key = None
            self._anchor = (field[0] + 8, field[1], min(field[3], field[1] + 26))
            self._anchor_t = time.monotonic()
            self._mini_geom = None
            self._mini_nudge = self._mini_last_caret = None
            self.all_suggestions = []        # the old box's words do not belong here
            self._mini_box_id = self._box_id(field)
            self._load_box_memory(self._mini_box_id)
            self._mini_words_stale = True    # the follow tick shows this box's words
        if key is not None:
            self._mini_focus_key = key

    def _own_foreground(self):
        """True while the window in front belongs to this program (the settings, the notepad, ...)."""
        try:
            pid = ctypes.c_ulong(0)
            ctypes.windll.user32.GetWindowThreadProcessId(ctypes.windll.user32.GetForegroundWindow(), ctypes.byref(pid))
            return pid.value == os.getpid()
        except Exception:
            return False

    def _own_input_widget(self):
        """The text box of ours the person is typing in (not a password box), or None. Pressing a word of the
        strip takes the focus from the box for a moment, so the box stays the same until the focus goes to
        something else of ours."""
        try:
            w = self.win.focus_get()
        except Exception:
            w = None
        if isinstance(w, (tk.Entry, ttk.Entry, tk.Text)):
            if isinstance(w, tk.Entry) and str(w.cget("show")) not in ("", "None"):
                self._own_widget = None
                return None
            self._own_widget = w
            return w
        last = getattr(self, "_own_widget", None)
        try:
            mini = self.mini_win
            on_strip = w is None or (mini is not None and w.winfo_toplevel() is mini)
            if last is not None and on_strip and last.winfo_exists() and last.winfo_ismapped():
                return last
        except Exception:
            _swallowed()
        self._own_widget = None
        return None

    def _insert_into_own_box(self, word, erase, add_space):
        """A word chosen for a text box of ours goes straight into the box (the keys of the strip click would not
        reach it). True when done."""
        w = self._own_input_widget()
        if w is None:
            return False
        text = word + (" " if add_space else "")
        try:
            if isinstance(w, tk.Text):
                if erase:
                    w.delete("insert-%dc" % erase, "insert")
                w.insert("insert", text)
            else:
                at = int(w.index("insert"))
                if erase:
                    w.delete(max(0, at - erase), at)
                w.insert("insert", text)
            w.focus_set()
            return True
        except Exception:
            _swallowed()
            return False

    def _own_entry_box(self):
        """The screen box of a one-line text box of ours that has the focus (not a password box), else None."""
        try:
            w = self._own_input_widget()
            if w is None or not isinstance(w, (tk.Entry, ttk.Entry)):
                return None
            x, y = w.winfo_rootx(), w.winfo_rooty()
            return (x, y, x + w.winfo_width(), y + w.winfo_height())
        except Exception:
            return None

    def _own_text_before_cursor(self):
        """(text before the cursor, exact) in the text box of ours that has the focus, or (None, False)."""
        try:
            w = self._own_input_widget()
            if isinstance(w, (tk.Entry, ttk.Entry)):
                return str(w.get())[:int(w.index("insert"))][-400:], True
            if isinstance(w, tk.Text):
                return w.get("1.0", "insert")[-400:], True
        except Exception:
            _swallowed()
        return None, False

    def _apply_context_text(self, text, exact=False):
        """The words belong to the text that is really in the box. Coming back to a box (from another program, or
        another tab) its own letters are used, not the letters left over from where the person was before."""
        text = text or ""
        if not exact and ("\n" in text or len(text) > 400):
            return False  # a long document: the cursor can be anywhere in it, so the letters typed are kept
        words = re.findall(r"[^\W\d_]+", text)
        if text and text[-1].isalpha() and words:
            buf, rest = words[-1], words[:-1]
        else:
            buf, rest = "", words
        prev = rest[-1] if rest else ""
        prev2 = rest[-2] if len(rest) > 1 else ""
        cur = self.typed_buffer or ""
        if buf and cur and buf.lower().startswith(cur.lower()):
            return False  # the same word (maybe finished by the program's own completion)
        if cur and not exact and text.lower().startswith(cur.lower()):
            return False  # a search bar that finished the typed letters with a longer suggestion
        if (buf.lower(), prev.lower(), prev2.lower()) == (cur.lower(), (self.prev_word_buffer or "").lower(),
                                                          (self.prev2_word_buffer or "").lower()):
            return False
        self.typed_buffer, self.prev_word_buffer, self.prev2_word_buffer = buf, prev, prev2
        self._tail = ""
        try:
            self.all_suggestions = self.predictor.predict(buf, prev_word=prev, limit=30, prev2_word=prev2)
        except Exception:
            self.all_suggestions = []
            _swallowed()
        self._mini_words_stale = True
        return True

    def _start_context_sync(self):
        self._ctx_sync_t = time.monotonic()
        window = active_window_id()

        def ask():
            text = None
            try:
                text = _uia.field_text(timeout=0.4)
            except Exception:
                _swallowed()
            self._ctx_result = (window, text)

        threading.Thread(target=ask, daemon=True, name="ctx-sync").start()

    def _poll_context(self):
        """While the person is not typing, check that the words fit the text in the box in front."""
        if time.monotonic() - self._last_key_t < 0.8:
            return
        result = getattr(self, "_ctx_result", None)
        if result is not None:
            self._ctx_result = None
            window, text = result
            if text is not None and window == active_window_id() and time.monotonic() - self._last_key_t >= 0.8:
                self._apply_context_text(text)
        if foreground_is_own_process():
            text, exact = self._own_text_before_cursor()
            if text is not None:
                self._apply_context_text(text, exact=exact)
        elif time.monotonic() - getattr(self, "_ctx_sync_t", 0.0) > 1.5:
            self._start_context_sync()

    def _own_caret(self):
        """Where the text cursor is in this program's own text box (a box in the settings, the notepad), which
        the other programs' accessibility information does not describe. None when none of ours has the focus."""
        try:
            w = self._own_input_widget()
            if w is None:
                return None
            box = w.bbox("insert")
            if not box:
                return None
            x = w.winfo_rootx() + box[0]
            y = w.winfo_rooty() + box[1]
            return (x, y, y + max(box[3], 16))
        except Exception:
            return None

    def _place_mini(self, fast_field=False):
        """Puts the mini strip next to the line being typed on (above it, or below it when that is chosen), where
        the line is taken from the program's cursor, the end of the typed text, or - when neither is known - a
        guess from the letters typed, folded into the width of the text box."""
        win = self.mini_win
        if win is None or not win.winfo_exists():
            return
        width, height = win.winfo_reqwidth(), win.winfo_reqheight()
        mode = self._mini_pos()
        above = mode == "above"
        self._check_focus_change()
        est = self._typing_caret()
        refresh = 0.0 if fast_field else 0.1
        field = None
        if not self._caret_real:
            # Ask for the box again at once after a keystroke: the text may just have wrapped to a new line, and
            # the box has grown by that line. While the strip only waits, ask often enough to notice it quickly.
            field = _uia.cached_field(self._typing_window, refresh_every=refresh)
            if field:
                field = clip_field(field, foreground_window_rect())
                est = wrap_caret(est, field)
        tail = _uia.cached_tail(self._typing_window, refresh_every=refresh)
        recent = time.monotonic() - self._last_insert_t < 1.5
        caret = pick_line(est, tail, recent)
        at_tail = bool(tail) and caret is tail
        if self._mini_nudge:
            caret, self._mini_nudge = nudge_caret(caret, self._mini_nudge, time.monotonic())
            if field and caret is not None:
                caret = wrap_caret(caret, field)
        own = self._own_caret()
        own_box = self._own_entry_box()
        if own_box is not None:
            # A one-line box of ours: the strip sits still beside it and does not follow each letter typed
            caret, field, at_tail = (own_box[0] + 8, own_box[1], own_box[3]), own_box, False
        elif own is not None:
            caret, field, at_tail = own, None, False
        elif caret is None and self._mini_last_caret:
            caret = self._mini_last_caret  # the cursor is unknown: stay where the strip is, never chase the mouse
        if caret is None:
            x, y = win.winfo_pointerx(), win.winfo_pointery()
            caret = (x, y - 10, y + 14)
        caret = keep_inside_window(caret)
        whole = (0, 0, win.winfo_screenwidth(), win.winfo_screenheight())
        area = screen_area(caret[0], caret[2], whole)
        if field:
            # In side mode, dock beside the active text box/caret so the strip moves
            # laterally out of the writing area. Above/below modes remain outside the box.
            # Grow the box for a wrap the target app has not reported yet.
            box = grow_box(field, caret)
            if own_box is not None:
                px, py = dock_position(own_box, own_box[0] + 8, width, height, area, above=above)
            elif mode == "side":
                px, py = dock_side(box, caret, width, height, area, trusted=bool(self._caret_real))
            else:
                px, py = dock_position(box, box[0] + 8, width, height, area, above=above)
        elif mode == "side":
            px, py = place_side(*caret, width, height, area)
        else:
            px, py = place_inline(*caret, width, height, area, above=above)
        self._mini_last_caret = caret
        geom = (width, height, px, py)
        old = self._mini_geom
        if (old and self._mini_visible and old[:2] == geom[:2] and abs(old[2] - px) <= 10
                and abs(old[3] - py) <= 8):
            return  # a small wobble of the estimate: stay where the strip is
        if geom != self._mini_geom:
            self._mini_geom = geom
            self._move_mini(width, height, px, py)

    def _move_mini(self, width, height, px, py):
        """Moves the strip to its new place: a short glide when it is already showing nearby, a jump otherwise."""
        win = self.mini_win
        self._cancel_mini_glide()
        try:
            cx, cy = win.winfo_rootx(), win.winfo_rooty()
        except Exception:
            cx = cy = -32000
        distance = abs(px - cx) + abs(py - cy)
        if cx < -1000 or distance < 4 or distance > 600:
            win.geometry(f"{width}x{height}+{px}+{py}")
        else:
            points = glide_points((cx, cy), (px, py))

            def step(i):
                self._mini_glide_id = None
                try:
                    if self._closing or not win.winfo_exists():
                        return
                    win.geometry(f"{width}x{height}+{points[i][0]}+{points[i][1]}")
                    if i + 1 < len(points):
                        self._mini_glide_id = self.win.after(14, lambda: step(i + 1))
                except Exception:
                    _swallowed()
            step(0)
        win.attributes("-topmost", True)
        win.lift()

    def _cancel_mini_glide(self):
        if self._mini_glide_id is not None:
            try:
                self.win.after_cancel(self._mini_glide_id)
            except Exception:
                _swallowed()
            self._mini_glide_id = None

    # The strip stays on for as long as the setting is on: a watchdog brings it back when it was hidden (another
    # program came to the front and went away, a click elsewhere, a password box that is over) and keeps it in front.
    def _mini_heartbeat(self):
        self._mini_beat_id = None
        if self._closing:
            return
        try:
            if self._mini_on():
                self._mini_keep_alive()
        except Exception:
            _swallowed()
        try:
            self._mini_beat_id = self.win.after(300, self._mini_heartbeat)
        except Exception:
            _swallowed()

    def _activate_typed_window(self, window):
        """Switch the suggestions to the application that received the latest keystroke."""
        if not window or window == self._typing_window:
            return
        self._save_box_memory()
        self._typing_window = window
        self._forget_caret_track()
        self._field_key = None
        self._anchor = None
        self._mini_nudge = None
        self._mini_last_caret = None
        self._tail = self.typed_buffer = self.prev_word_buffer = self.prev2_word_buffer = ""
        self._mini_box_id = None
        field = _uia.cached_field(window, refresh_every=0.0)
        if field:
            self._mini_box_id = self._box_id(field)
            self._anchor = (field[0] + 8, field[1], min(field[3], field[1] + 26))
            self._anchor_t = time.monotonic()
            self._field_key = tuple(int(v) // 24 for v in (field[0], field[1], field[2]))
            self._load_box_memory(self._mini_box_id)
        self._mini_restore = False
        self._mini_words_stale = True
        self._mini_geom = None
        self._ctx_sync_t = 0.0  # check the new box's own text at the next tick
        # Refresh now, rather than waiting for the old window's idle timer.
        self._update_mini()
        if self._mini_visible:
            self._place_mini(fast_field=True)

    def _mini_keep_alive(self):
        # A global key event identifies the new foreground window even when the
        # previous application's strip is still visible. Move it before idle logic.
        now = time.monotonic()
        try:
            active = active_window_id()
            if (active and active != self._typing_window and active == self._last_key_window
                    and now - self._last_key_t < 1.5 and not foreground_is_own_process()):
                self._activate_typed_window(active)
                return
        except Exception:
            _swallowed()
        busy = self._key_busy_since
        if busy and time.monotonic() - busy > 2.0 and time.monotonic() - self._last_busy_log > 30:
            self._last_busy_log = time.monotonic()
            LOG.warning("The key handler has been busy for %.1f s: typing is not being followed", time.monotonic() - busy)
        if foreground_is_own_process():
            return
        win = self.mini_win
        if self._mini_visible:
            if win is None or not win.winfo_exists():
                self._mini_visible = False
                self._update_mini()
                return
            try:
                if win.state() == "withdrawn":
                    win.deiconify()
                if win.winfo_rootx() < -1000:  # shown, but still parked off screen: place it again
                    self._mini_geom = None
                    self._place_mini(fast_field=True)
            except Exception:
                _swallowed()
            win.attributes("-topmost", True)  # a window that opened later must not hide the strip
            win.lift()
            if self._mini_follow_id is None:
                self._watch_mini_follow()
            if self._mini_idle_id is None:
                self._watch_mini_idle()
            return
        if time.monotonic() < self._mini_quiet_until or foreground_is_shell():
            return
        window = active_window_id()
        if not window:
            return
        # Wherever a person can type, not on the desktop or over a menu: a text box with the keyboard, a click
        # or a letter in this program a moment ago, or a box of a size that holds text
        now = time.monotonic()
        recent = window == self._typing_window and now - self._last_key_t < 30
        clicked = now - self._click_t < 20
        field = _uia.cached_field(window, refresh_every=0.3)
        roomy = bool(field) and field[2] - field[0] >= 120 and 16 <= field[3] - field[1] <= 900
        if recent or clicked or roomy or find_text_caret() or _uia.cached_tail(window, refresh_every=0.3):
            self._typing_window = window
            self._update_mini()

    def _verify_click(self, x, y):
        """Finds out (in the background) whether a click landed in a text box."""
        def ask():
            time.sleep(0.12)  # the program needs a moment to give the box the focus
            field = None
            try:
                field = _uia.field_rect(timeout=0.35)
            except Exception:
                _swallowed()
            self._click_result = (x, y, field)

        threading.Thread(target=ask, daemon=True, name="click-field").start()

    def _click_checked(self, x, y, field):
        """A click in a text box puts the cursor there. A click on a button, a menu or an empty place does not
        move the cursor, so the strip stays where it is instead of jumping to the mouse."""
        inside = bool(field) and field[0] - 8 <= x <= field[2] + 8 and field[1] - 8 <= y <= field[3] + 8
        if not inside and self._caret() is None:
            return
        self._anchor = (x, y - 10, y + 14)
        self._anchor_t = time.monotonic()
        self._click_t = self._anchor_t
        self._forget_caret_track()
        self._field_key = None
        self._tail = ""  # the cursor is somewhere else in the text now
        self._after_click()

    def _after_click(self):
        """A click in the text put the cursor somewhere new: bring the strip there at once."""
        if self._closing or not self._mini_visible:
            return
        try:
            self._mini_geom = None
            self._place_mini(fast_field=True)
        except Exception:
            _swallowed()

    # The strip follows the text while nothing is typed: a program reports its new cursor line or the grown
    # text box a moment after the keystroke, and the strip must not stay on the old spot over the new line.
    def _watch_mini_follow(self):
        if self._mini_follow_id is None and not self._closing:
            try:
                self._mini_follow_id = self.win.after(110, self._mini_follow_tick)
            except Exception:
                _swallowed()

    def _mini_follow_tick(self):
        self._mini_follow_id = None
        if self._closing or not self._mini_visible or not self._mini_on():
            return
        try:
            if active_window_id() == self._typing_window or foreground_is_own_process():
                self._poll_context()
                if self._mini_words_stale:
                    self._mini_words_stale = False
                    self._update_mini()
                # Do not continuously chase caret estimates: they fluctuate while
                # typing and make the floating strip jump between sides/above/below.
                # A deliberate click in another text position still re-anchors it
                # through _after_click().
        except Exception:
            _swallowed()
        self._watch_mini_follow()

    def _tell_mini_visibility(self, visible):
        if self.on_mini_visibility:
            try:
                self.on_mini_visibility(visible)
            except Exception:
                _swallowed()

    def _watch_mini_idle(self):
        self._cancel_mini_idle()
        self._mini_idle_id = self.win.after(400, self._check_mini_idle)

    def _cancel_mini_idle(self):
        if self._mini_idle_id is not None:
            try:
                self.win.after_cancel(self._mini_idle_id)
            except Exception:
                _swallowed()
            self._mini_idle_id = None

    def _check_mini_idle(self):
        self._mini_idle_id = None
        if self._closing or not self._mini_visible:
            return
        try:
            win = self.mini_win
            mx, my = win.winfo_pointerx(), win.winfo_pointery()
            left, top = win.winfo_rootx(), win.winfo_rooty()
            if left <= mx < left + win.winfo_width() and top <= my < top + win.winfo_height():
                self._last_typed = time.monotonic()  # the mouse is on the mini words
        except Exception:
            _swallowed()
        if active_window_id() != self._typing_window and not foreground_is_own_process():
            self._save_box_memory()
            self._mini_restore = True
            self._tail = ""
            self.typed_buffer = self.prev_word_buffer = ""  # the user switched program
            self._hide_mini()
        else:
            self._watch_mini_idle()

    def _hide_mini(self):
        self._cancel_mini_idle()
        self._cancel_mini_glide()
        self._mini_geom = None
        self._mini_nudge = None
        if self._mini_follow_id is not None:
            try:
                self.win.after_cancel(self._mini_follow_id)
            except Exception:
                _swallowed()
            self._mini_follow_id = None
        self._mini_visible = False
        self._tell_mini_visibility(False)
        try:
            if self.mini_win is not None and self.mini_win.winfo_exists():
                self.mini_win.geometry("+-32000+-32000")
        except Exception:
            _swallowed()

    # ---- beside the text cursor --------------------------------------
    def _follow_update(self):
        """Called after typing: show the list beside the cursor, or hide it between sentences."""
        if self._closing or not self.follow:
            return
        if self._list_hidden():  # only the mini words are wanted
            self._hide()
            return
        if not (self.typed_buffer or self.prev_word_buffer):
            self._hide()
            return
        # Prediction can briefly return an empty list while the key stream and
        # predictor are catching up. Retry from the current context instead of
        # making the suggestion menu blink out during ordinary typing.
        if not self.all_suggestions:
            try:
                self.all_suggestions = self.predictor.predict(
                    self.typed_buffer, prev_word=self.prev_word_buffer,
                    limit=30, prev2_word=self.prev2_word_buffer
                ) or []
            except Exception:
                LOG.exception("Refreshing word suggestions failed")
        if not self.all_suggestions:
            if self._visible:
                self._watch_idle()
            else:
                self._hide()
            return
        self._last_typed = time.monotonic()
        self._typing_window = active_window_id()
        self._place_at_caret()
        self._watch_idle()
        self.win.after(90, self._place_at_caret)  # some programs move the cursor a moment later

    def _place_at_caret(self):
        if self._closing or not (self.typed_buffer or self.prev_word_buffer):
            return
        try:
            if self.pinned and self.pin_pos is not None:
                width, height = self.follow_size
                whole = (0, 0, self.win.winfo_screenwidth(), self.win.winfo_screenheight())
                px, py = clamp_into(self.pin_pos[0], self.pin_pos[1], width, height,
                                    screen_area(self.pin_pos[0], self.pin_pos[1], whole))
                self.win.geometry(f"{width}x{height}+{px}+{py}")
                self.win.attributes("-topmost", True)
                self.win.lift()
                self._visible = True
                return
            caret = self._typing_caret()
            if caret is None:
                if self._visible:
                    return  # unknown cursor: stay put instead of chasing the mouse
                x, y = self.win.winfo_pointerx(), self.win.winfo_pointery()
                caret = (x, y - 10, y + 14)
            width, height = self.follow_size
            whole = (0, 0, self.win.winfo_screenwidth(), self.win.winfo_screenheight())
            px, py = place_beside(*caret, width, height, screen_area(caret[0], caret[2], whole))
            if self.pinned:
                self.pin_pos = (px, py)  # pinned while hidden: stays where it first appears
                self.win.geometry(f"{width}x{height}+{px}+{py}")
            else:
                self._glide_to(width, height, px, py)
            self.win.attributes("-topmost", True)
            self.win.lift()
            self._visible = True
        except Exception as e:
            LOG.exception("Placing the suggestions beside the cursor failed")
            print("Follow cursor note:", e)

    def _glide_to(self, width, height, px, py):
        """Moves smoothly to the new place. Small changes are ignored so the list does not jitter while typing."""
        last = self._last_target
        if self._visible and last is not None and abs(px - last[0]) < 10 and abs(py - last[1]) < 10:
            return  # the cursor has not really moved: leave the window (or the glide under way) alone
        if self._glide_id is not None:
            try:
                self.win.after_cancel(self._glide_id)
            except Exception:
                _swallowed()
            self._glide_id = None
        self._last_target = (px, py)
        if not self._visible:
            self.win.geometry(f"{width}x{height}+{px}+{py}")
            return
        points = glide_points((self.win.winfo_x(), self.win.winfo_y()), (px, py))

        def step(i=0):
            self._glide_id = None
            if self._closing:
                return
            x, y = points[i]
            self.win.geometry(f"{width}x{height}+{x}+{y}")
            if i + 1 < len(points):
                self._glide_id = self.win.after(14, step, i + 1)
        step()

    def toggle_pin(self):
        """Pin the list where it is, or let it follow the text cursor again (snap back)."""
        if not self.follow:
            return
        self.pinned = not self.pinned
        self.pin_pos = (self.win.winfo_x(), self.win.winfo_y()) if (self.pinned and self._visible) else None
        self._update_pin_label()
        if not self.pinned and self._visible:
            self._place_at_caret()

    def _update_pin_label(self):
        if self.pin_lbl is not None:
            self.pin_lbl.config(text="📌" if self.pinned else "📍")

    def _watch_idle(self):
        self._cancel_idle()
        self._idle_id = self.win.after(400, self._check_idle)

    def _check_idle(self):
        self._idle_id = None
        if self._closing or not self._visible:
            return
        try:
            mx, my = self.win.winfo_pointerx(), self.win.winfo_pointery()
            left, top = self.win.winfo_rootx(), self.win.winfo_rooty()
            if left <= mx < left + self.follow_size[0] and top <= my < top + self.follow_size[1]:
                self._last_typed = time.monotonic()  # the mouse is on the list
        except Exception:
            _swallowed()
        if active_window_id() != self._typing_window and not foreground_is_own_process():
            self.typed_buffer = self.prev_word_buffer = ""  # the user switched program
            self._hide()
        elif time.monotonic() - self._last_typed > 8:
            self._hide()
        else:
            self._watch_idle()

    def _cancel_idle(self):
        if self._idle_id is not None:
            try:
                self.win.after_cancel(self._idle_id)
            except Exception:
                _swallowed()
            self._idle_id = None

    def _close_clicked(self):
        """The X on the list. While the mini strip is on, only the list goes away: the strip stays on."""
        if self._mini_on() and self.mini_only_var is not None:
            try:
                self.mini_only_var.set(True)
                self._apply_list_visibility()
                return
            except Exception:
                _swallowed()
        self.close()

    def _hide(self):
        """Moved off screen instead of closed, so showing it again never takes over the keyboard."""
        if self._closing:
            return
        self._cancel_idle()
        try:
            self.win.geometry("+-32000+-32000")
            self._visible = False
        except Exception:
            _swallowed()

    def refresh_suggestions(self):
        if self._closing:
            return
        try:
            self.all_suggestions = self.predictor.predict(self.typed_buffer, prev_word=self.prev_word_buffer,
                                                          limit=30, prev2_word=self.prev2_word_buffer)
            self.current_page = 0
            self._refresh_list()
        except Exception as e:
            print("Refresh suggestions note:", e)

    def _schedule_refresh(self):
        if self._closing:
            return
        if self._refresh_timer_id is not None:
            try:
                self.win.after_cancel(self._refresh_timer_id)
            except Exception:
                _swallowed()
            self._refresh_timer_id = None
        try:
            if self.win.winfo_exists():
                self._refresh_timer_id = self.win.after(18, self._flush_scheduled_refresh)
        except Exception:
            _swallowed()

    def _flush_scheduled_refresh(self):
        self._refresh_timer_id = None
        if self._closing:
            return
        try:
            if not self.win.winfo_exists():
                return
        except Exception:
            return
        # Each step on its own: a problem in the list must never stop the mini strip from updating
        for step in (self._refresh_list, self._follow_update, self._update_mini):
            try:
                step()
            except Exception:
                LOG.exception("Updating the suggestions failed")
        try:
            if self._mini_on():
                self.win.after(90, self._update_mini)  # some programs move the cursor a moment later
            self._queue_rerank()
        except Exception:
            _swallowed()

    # ---- re-ordering the list with the local model (Pro) ----
    def _queue_rerank(self):
        """After a short pause in the typing the model is asked to put the likeliest words first."""
        if self.reranker is None or self._closing:
            return
        if self._rerank_timer is not None:
            try:
                self.win.after_cancel(self._rerank_timer)
            except Exception:
                _swallowed()
            self._rerank_timer = None
        self._rerank_gen += 1  # an answer for an earlier state of the list is never used
        if not self.prev_word_buffer:
            self._sentence_words = []
            return
        try:
            self._rerank_timer = self.win.after(160, self._start_rerank)
        except Exception:
            _swallowed()

    def _start_rerank(self):
        self._rerank_timer = None
        if self._closing or self.reranker is None:
            return
        words = list(self._sentence_words[-30:])
        if not words or words[-1] != self.prev_word_buffer:
            words.append(self.prev_word_buffer)
        shown = list(self.all_suggestions[:12])
        if len(shown) < 2:
            return
        gen = self._rerank_gen
        self._rerank_out = None

        def work():
            try:
                result = self.reranker(words, shown)
            except Exception:
                result = None
            self._rerank_out = (gen, shown, result)

        threading.Thread(target=work, daemon=True, name="rerank").start()
        self.win.after(120, self._poll_rerank, gen, 0)

    def _poll_rerank(self, gen, tries):
        if self._closing or gen != self._rerank_gen:
            return
        out = self._rerank_out
        try:
            if out is None or out[0] != gen:
                if tries < 40:
                    self.win.after(100, self._poll_rerank, gen, tries + 1)
                return
            _gen, shown, result = out
            # only when the list still holds the same words, and the answer holds exactly the same words
            if result and result != shown and sorted(result) == sorted(shown) \
                    and self.all_suggestions[:len(shown)] == shown:
                self.all_suggestions[:len(shown)] = result
                self._refresh_list()
                self._update_mini()
        except Exception:
            _swallowed()


    def _build_popup_ui(self):
        is_dark = self.is_dark_mode
        bg_main = "#0F172A" if is_dark else "#FFFFFF"
        border_col = "#334155" if is_dark else "#CBD5E1"
        handle_bg = "#1E293B" if is_dark else "#F1F5F9"
        line_col = "#38BDF8" if is_dark else "#0284C7"
        close_fg = "#94A3B8" if is_dark else "#64748B"
        word_fg = "#F8FAFC" if is_dark else "#0F172A"
        sep_col = "#1E293B" if is_dark else "#E2E8F0"

        outer = tk.Frame(
            self.win,
            bg=bg_main,
            highlightbackground=border_col,
            highlightthickness=1
        )
        outer.pack(fill="both", expand=True)

        handle_cursor = "fleur"
        top_handle = tk.Frame(outer, bg=handle_bg, height=20 if self.follow else 32, cursor=handle_cursor)
        top_handle.pack(fill="x", padx=6, pady=(4, 2) if self.follow else (6, 4))
        top_handle.pack_propagate(False)

        handle_canvas = tk.Canvas(
            top_handle, width=44, height=20, bg=handle_bg, highlightthickness=0, cursor="fleur"
        )
        if not self.follow:
            handle_canvas.place(relx=0.5, rely=0.5, anchor="center")
        handle_canvas.create_line(6, 7, 38, 7, fill=line_col, width=3, capstyle="round")
        handle_canvas.create_line(6, 13, 38, 13, fill=line_col, width=3, capstyle="round")

        close_lbl = tk.Label(
            top_handle, text="✕", font=("Segoe UI", 8, "bold"),
            fg=close_fg, bg=handle_bg, cursor="hand2"
        )
        close_lbl.pack(side="right", padx=6)
        close_lbl.bind("<Button-1>", lambda e: self._close_clicked())

        if self.follow:  # pin = stay here, snap = follow the cursor again. Dragging the header pins too
            self.pin_lbl = tk.Label(top_handle, text="📍", font=("Segoe UI", 8), fg=close_fg, bg=handle_bg,
                                    cursor="hand2")
            self.pin_lbl.pack(side="right", padx=2)
            self.pin_lbl.bind("<Button-1>", lambda e: self.toggle_pin())

        for w in (top_handle, handle_canvas):
            w.bind("<Button-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)

        list_container = tk.Frame(outer, bg=bg_main)
        list_container.pack(fill="both", expand=True, padx=2)

        for i in range(self.page_size):
            row_frame = tk.Frame(list_container, bg=bg_main, height=30 if self.follow else 36)
            row_frame.pack(fill="x")
            row_frame.pack_propagate(False)

            lbl = tk.Label(
                row_frame,
                text="",
                font=("Segoe UI", 12),
                fg=word_fg,
                bg=bg_main,
                anchor="w",
                padx=14,
                cursor="hand2"
            )
            lbl.pack(fill="both", expand=True)

            lbl.bind("<Enter>", lambda e, l=lbl, idx=i: self._on_row_hover(l, idx))
            lbl.bind("<Leave>", lambda e, l=lbl: self._on_row_leave(l))
            lbl.bind("<Button-1>", lambda e, idx=i: self._insert_word_at(idx))
            lbl.bind("<Button-3>", lambda e, idx=i: self._speak_word_at(idx))

            lbl.full_word = ""
            self.row_labels.append(lbl)

            sep = tk.Frame(list_container, bg=sep_col, height=1)
            sep.pack(fill="x")

        if self.follow:
            return  # a short list without page buttons

        footer = tk.Frame(outer, bg=bg_main, height=48)
        footer.pack(fill="x", pady=(4, 6))
        footer.pack_propagate(False)

        btn_group = tk.Frame(footer, bg=bg_main)
        btn_group.place(relx=0.5, rely=0.5, anchor="center")

        for p in range(3):
            p_btn = tk.Label(
                btn_group,
                text=str(p + 1),
                font=("Segoe UI", 10, "bold"),
                width=3,
                height=1,
                pady=5,
                cursor="hand2"
            )
            p_btn.pack(side="left", padx=3)
            p_btn.bind("<Button-1>", lambda e, page=p: self._set_page(page))
            self.page_buttons.append(p_btn)

    def _start_drag(self, event):
        self.drag_x = event.x
        self.drag_y = event.y

    def _on_drag(self, event):
        if self._closing:
            return
        try:
            x = self.win.winfo_x() + (event.x - self.drag_x)
            y = self.win.winfo_y() + (event.y - self.drag_y)
            self.panel_pos = (x, y)
            if self.follow:
                self.pinned, self.pin_pos = True, (x, y)
                self._update_pin_label()
            self.win.geometry(f"+{x}+{y}")
        except Exception:
            _swallowed()

    def _set_page(self, page_idx):
        self.current_page = page_idx
        self._refresh_list()

    def _on_row_hover(self, lbl, row_idx):
        if self._closing:
            return
        try:
            hover_bg = "#1E293B" if self.is_dark_mode else "#F1F5F9"
            lbl.config(bg=hover_bg)
            word = (lbl.full_word or "").strip()
            if not word:
                return
            if self._hover_timer_id is not None:
                try:
                    self.win.after_cancel(self._hover_timer_id)
                except Exception:
                    _swallowed()
                self._hover_timer_id = None
            if self.speak_suggestions_var is not None and bool(self.speak_suggestions_var.get()):
                if word != self._last_hover_word:
                    def _speak_hovered(w=word):
                        self._hover_timer_id = None
                        if self._closing or self._inserting_word:
                            return
                        try:
                            if not self.win.winfo_exists():
                                return
                            cur_w = (lbl.full_word or "").strip()
                            if cur_w != w:
                                return
                        except Exception:
                            return
                        self._last_hover_word = w
                        self.tts.speak(w)
                    self._hover_timer_id = self.win.after(160, _speak_hovered)
        except Exception:
            _swallowed()

    def _on_row_leave(self, lbl):
        try:
            base_bg = "#0F172A" if self.is_dark_mode else "#FFFFFF"
            lbl.config(bg=base_bg)
        except Exception:
            _swallowed()
        if self._hover_timer_id is not None:
            try:
                self.win.after_cancel(self._hover_timer_id)
            except Exception:
                _swallowed()
            self._hover_timer_id = None
        self._last_hover_word = ""

    def _refresh_list(self):
        if self._closing:
            return
        try:
            if not self.win.winfo_exists():
                return
            start = self.current_page * self.page_size
            page_items = self.all_suggestions[start:start + self.page_size]
            for i in range(self.page_size):
                if i < len(self.row_labels) and self.row_labels[i].winfo_exists():
                    word = page_items[i] if i < len(page_items) else ""
                    self.row_labels[i].full_word = word  # what is inserted and read aloud
            self._fit_rows()

            active_bg = "#334155" if self.is_dark_mode else "#F1F5F9"
            active_fg = "#FFFFFF" if self.is_dark_mode else "#0F172A"
            idle_bg = "#0F172A" if self.is_dark_mode else "#FFFFFF"
            idle_fg = "#94A3B8" if self.is_dark_mode else "#475569"

            for idx, btn in enumerate(self.page_buttons):
                if btn.winfo_exists():
                    if idx == self.current_page:
                        btn.config(bg=active_bg, fg=active_fg)
                    else:
                        btn.config(bg=idle_bg, fg=idle_fg)
        except Exception as e:
            print("List refresh note:", e)

    def _measure(self, text, size):
        if size not in self._fonts:
            self._fonts[size] = tkfont.Font(root=self.win, family="Segoe UI", size=size)
        return self._fonts[size].measure(text)

    def _fit_rows(self):
        """Widens the list for long words, so no word is ever cut off."""
        padding = 44  # label margins and borders
        words = [lbl.full_word for lbl in self.row_labels]
        widest = max((self._measure(w, 12) for w in words if w), default=0)
        screen = self.win.winfo_screenwidth()
        limit = max(self.base_width, min(640, screen * 2 // 5))
        width = max(self.base_width, min(limit, widest + padding))
        for lbl, word in zip(self.row_labels, words):
            parts = ""
            for store in LOCAL_DICTS.values():
                parts = parts or store.listed.get(word.lower(), ("", ""))[0]
            size, text = fit_word(word, self._measure, width - padding, parts)
            lbl.config(text=text, font=("Segoe UI", size), justify="left")
        if width != self.width:
            self.width = width
            self._apply_width()

    def _apply_width(self):
        if self.follow:
            if hasattr(self, "follow_size"):
                self.follow_size = (self.width, self.follow_size[1])
                if self._visible:
                    self.win.geometry(f"{self.width}x{self.follow_size[1]}")
            return
        if self._list_hidden():
            return
        x, y = self.panel_pos
        whole = (0, 0, self.win.winfo_screenwidth(), self.win.winfo_screenheight())
        left, _, right, _ = screen_area(x, y, whole)
        # grow towards the left when there is no room on the right
        self.win.geometry(f"{self.width}x465+{max(left, min(x, right - self.width))}+{y}")

    def _pick_shown_word(self, index):
        """Keyboard shortcut: types word number index+1 of the mini words (or of the list when that is what shows)."""
        word = ""
        try:
            if self._mini_visible and index < len(self.mini_labels) and self.mini_labels[index].winfo_ismapped():
                word = getattr(self.mini_labels[index], "full_word", "") or ""
            elif not self._mini_on() and index < len(self.row_labels):
                word = getattr(self.row_labels[index], "full_word", "") or ""
        except Exception:
            _swallowed()
        if word:
            self._insert_word(word)

    def _insert_word_at(self, row_idx):
        if self._closing:
            return
        try:
            if row_idx < 0 or row_idx >= len(self.row_labels):
                return
            word = (self.row_labels[row_idx].full_word or "").strip()
        except Exception:
            return
        self._insert_word(word)

    def _insert_word(self, word):
        """Types the chosen word into the program (from the list or from the mini words)."""
        word = (word or "").strip()
        if self._closing or not word:
            return

        if getattr(self, "on_word_chosen", None):
            self.on_word_chosen(word)

        add_space = True
        if self.space_on_word_var is not None:
            try:
                add_space = bool(self.space_on_word_var.get())
            except Exception:
                add_space = True

        chars_to_erase = len(self.typed_buffer)
        self._tail = (self._tail[:len(self._tail) - chars_to_erase] + word + (" " if add_space else ""))[-600:]
        self._pick_flag = True
        self._last_insert_t = time.monotonic()
        base = self._mini_last_caret
        if base and self._mini_on():
            # The word is not in the text yet: the strip moves on to where the cursor will be, at once
            char_w = self._track_state["char_w"] if self._track_state else 8.0
            moves = len(word) + (1 if add_space else 0) - chars_to_erase
            self._mini_nudge = (base[0], base[1], moves * char_w, time.monotonic() + 1.0)
        self.predictor.learn_word(self.prev2_word_buffer, self.prev_word_buffer, word)
        self.prev2_word_buffer, self.prev_word_buffer = self.prev_word_buffer, word
        self._sentence_words.append(word)
        self.typed_buffer = ""
        use_direct = _sendinput.available() and (
            self.direct_insert_var is None or bool(self.direct_insert_var.get()))
        self.all_suggestions = self.predictor.predict("", prev_word=self.prev_word_buffer, limit=30,
                                                      prev2_word=self.prev2_word_buffer)
        self.current_page = 0
        self._refresh_list()
        if self.follow:
            self.win.after(500, self._follow_update)  # once the word has been typed in
        if self._mini_on():
            self._update_mini()
            self.win.after(520, self._update_mini)

        if self.on_insert_to_notepad is not None:
            try:
                if self.on_insert_to_notepad(word, chars_to_erase, add_space):
                    return
            except Exception:
                _swallowed()

        if self._insert_into_own_box(word, chars_to_erase, add_space):
            return

        def _do_insert():
            if not self._insert_lock.acquire(blocking=False):
                return
            self._inserting_word = True
            try:
                for mod in ("ctrl", "shift", "alt", "space"):
                    try:
                        keyboard.release(mod)
                    except Exception:
                        _swallowed()

                time.sleep(0.06)
                text = word + (" " if add_space else "")
                erased = typed = False

                # 1) Typed straight into the program (Windows SendInput): no clipboard is touched
                if use_direct:
                    try:
                        erased = _sendinput.press_backspace(chars_to_erase)
                        typed = erased and _sendinput.type_text(text)
                    except Exception:
                        LOG.exception("Typing the word with SendInput failed")

                # 2) Otherwise through the clipboard, which is saved and put back afterwards
                if not typed:
                    with CLIP_LOCK:
                        backup = ClipboardBackup()
                        try:
                            if not erased:
                                for _ in range(chars_to_erase):
                                    keyboard.send("backspace")
                                    time.sleep(0.015)
                            if not safe_copy(word):
                                raise OSError("the clipboard stayed locked")
                            time.sleep(0.035)
                            keyboard.press_and_release("ctrl+v")
                            time.sleep(0.06)
                            if keyboard.is_pressed("ctrl"):
                                keyboard.release("ctrl")
                            if add_space:
                                time.sleep(0.03)
                                keyboard.send("space")
                                time.sleep(0.02)
                        finally:
                            time.sleep(0.08)
                            backup.restore()
            except Exception as e:
                LOG.exception("Word insertion failed, typing it key by key")
                print("Word insertion fallback:", e)
                try:
                    keyboard.write(word + (" " if add_space else ""), delay=0.008)
                except Exception:
                    _swallowed()
            finally:
                time.sleep(0.08)  # the key hook sees our own key presses a moment later: keep ignoring them
                self._inserting_word = False
                self._insert_lock.release()

        threading.Thread(target=_do_insert, daemon=True).start()

    def _speak_word_at(self, row_idx):
        try:
            word = self.row_labels[row_idx].full_word
            if word:
                self.tts.speak(word)
        except Exception:
            _swallowed()

    def forget_typing(self):
        """Drops what was typed and empties the list (pause button and password boxes)."""
        self.typed_buffer = ""
        self.prev_word_buffer = ""
        self.all_suggestions = []
        self.current_page = 0
        self._schedule_refresh()

    def _handle_typed_token(self, token, char=""):
        if self._closing or self._inserting_word:
            return
        self._last_key_t = time.monotonic()
        # The global keyboard hook runs for every application. Remember which window
        # actually received the key so the UI-thread watchdog can move the strip there.
        try:
            self._last_key_window = active_window_id()
        except Exception:
            self._last_key_window = None
        if is_password_field():
            self._tail = ""
            self.forget_typing()
            return
        if token == "SPACE":
            self._tail = (self._tail + " ")[-600:]
        elif token == "RESET":
            self._tail = (self._tail + char)[-600:] if char else ""
        elif len(token) == 1:
            self._tail = (self._tail + token)[-600:]
        if token == "BACKSPACE":
            self._tail = self._tail[:-1]
            if self._tail:
                # The words before the cursor come back, so the suggestions keep following the text
                buf, prev, prev2 = self._context_from_tail(self._tail)
                self.typed_buffer, self.prev_word_buffer, self.prev2_word_buffer = buf, prev, prev2
                self._track_len = len(buf)
                self._track_key = (prev, prev2)
            elif self.typed_buffer:
                self.typed_buffer = self.typed_buffer[:-1]
            else:
                self.prev_word_buffer = self.prev2_word_buffer = ""
        elif token == "SPACE":
            word = self.typed_buffer.strip()
            if word and _wild.has_wildcard(word):  # a pattern, not a finished word
                self.prev_word_buffer = self.prev2_word_buffer = ""
                self._track_cols += len(self.typed_buffer) + 1
                self._track_len = 0
            elif word:
                self.predictor.learn_word(self.prev2_word_buffer, self.prev_word_buffer, word)
                self.prev2_word_buffer, self.prev_word_buffer = self.prev_word_buffer, word
                self._sentence_words.append(word)
            self.typed_buffer = ""
        elif token == "RESET":
            self.prev_word_buffer = self.prev2_word_buffer = ""
            self._track_cols += len(self.typed_buffer) + 1  # the letters stay on the line, plus this sign
            self._track_len = 0
            self.typed_buffer = ""
        elif len(token) == 1:
            if len(self.typed_buffer) < 48:
                self.typed_buffer += token
        else:
            return

        self.all_suggestions = self.predictor.predict(
            self.typed_buffer,
            prev_word=self.prev_word_buffer,
            limit=30,
            prev2_word=self.prev2_word_buffer
        )
        self.current_page = 0
        self._schedule_refresh()

    def _start_global_key_listener(self):
        VK_VOLUME_MUTE = 0xAD
        VK_VOLUME_DOWN = 0xAE
        VK_VOLUME_UP = 0xAF
        mute_ignore_until = [0.0]
        last_buf_snapshot = [("", "", 0.0)]
        stop_watcher = [False]

        def _trip_volume_guard():
            now = time.monotonic()
            mute_ignore_until[0] = now + 0.35
            prev_typed, prev_word, snap_t = last_buf_snapshot[0]
            if now - snap_t <= 0.35 and not self._closing and not self._inserting_word:
                self.typed_buffer = prev_typed
                self.prev_word_buffer = prev_word
                self.all_suggestions = self.predictor.predict(
                    self.typed_buffer,
                    prev_word=self.prev_word_buffer,
                    limit=30,
                    prev2_word=self.prev2_word_buffer
                )
                self.current_page = 0
                self._schedule_refresh()

        def _poll_volume_keys():
            if sys.platform != "win32":
                return
            u32 = ctypes.windll.user32
            while not stop_watcher[0] and not self._closing:
                try:
                    for vk in (VK_VOLUME_MUTE, VK_VOLUME_DOWN, VK_VOLUME_UP):
                        state = u32.GetAsyncKeyState(vk)
                        if (state & 0x8000) or (state & 0x0001):
                            _trip_volume_guard()
                            break
                except Exception:
                    _swallowed()
                time.sleep(0.005)

        if sys.platform == "win32":
            threading.Thread(target=_poll_volume_keys, daemon=True).start()

        def _is_volume_key_active():
            if sys.platform != "win32":
                return False
            now = time.monotonic()
            try:
                u32 = ctypes.windll.user32
                for vk in (VK_VOLUME_MUTE, VK_VOLUME_DOWN, VK_VOLUME_UP):
                    state = u32.GetAsyncKeyState(vk)
                    if (state & 0x8000) or (state & 0x0001):
                        _trip_volume_guard()
                        return True
            except Exception:
                _swallowed()
            return now < mute_ignore_until[0]

        def _on_key(event):
            self._key_busy_since = time.monotonic()
            try:
                self._on_key_inner(event)
            finally:
                self._key_busy_since = 0.0

        def _on_key_inner(event):
            try:
                if self._closing or self._inserting_word:
                    return
                if getattr(event, "event_type", None) != "down":
                    return
                if _is_volume_key_active():
                    return

                name = getattr(event, "name", None)
                low_name = name.lower() if isinstance(name, str) and name else ""
                scan = getattr(event, "scan_code", None)
                vk_code = getattr(event, "vk", None)

                if vk_code in (VK_VOLUME_MUTE, VK_VOLUME_DOWN, VK_VOLUME_UP):
                    _trip_volume_guard()
                    return

                if low_name.startswith(self.IGNORED_KEY_PREFIXES):
                    _trip_volume_guard()
                    return

                if isinstance(scan, int) and scan in self.IGNORED_SCAN_CODES:
                    _trip_volume_guard()
                    return

                if not low_name:
                    return

                last_buf_snapshot[0] = (self.typed_buffer, self.prev_word_buffer, time.monotonic())

                shortcut_held = False
                try:
                    shortcut_held = bool(keyboard.is_pressed("ctrl") or keyboard.is_pressed("left alt") or keyboard.is_pressed("windows"))
                except Exception:
                    shortcut_held = False

                # * ? # are wildcards (ha?ing, hou*e). Shift+8 is named '8' by the keyboard library, so Windows is
                # asked which character the key really types. A '?' only counts in the middle of a word.
                wild_char = ""
                if not shortcut_held and len(name) == 1 and not name.isalpha():
                    shifted = False
                    try:
                        shifted = bool(keyboard.is_pressed("shift"))
                    except Exception:
                        _swallowed()
                    wild_char = _typed_char(scan, shift=shifted) if sys.platform == "win32" else name
                    if wild_char not in _WILDCARDS or (wild_char == "?" and not self.typed_buffer):
                        wild_char = ""

                if low_name in self.pick_combos and self._try_pick_key(low_name):
                    return
                if shortcut_held and low_name in self.pick_key_names:
                    return  # a pick-a-word shortcut: the typed letters are still needed to replace them
                if shortcut_held and low_name not in ("ctrl", "left ctrl", "right ctrl", "alt", "left alt", "shift", "left shift", "right shift", "windows", "left windows", "right windows", "alt gr"):
                    # Ctrl+A, Ctrl+Backspace, Ctrl+V and so on change the text in ways we cannot follow
                    self._handle_typed_token("RESET")
                    self._forget_caret_track()
                elif wild_char:
                    self._handle_typed_token(wild_char)
                elif len(name) == 1 and (name.isalpha() or name == "'"):
                    self._handle_typed_token(name)
                elif low_name == "backspace":
                    if not self.typed_buffer:  # erasing text that was typed before: the cursor moves back
                        self._track_cols = max(0, self._track_cols - 1)
                    self._handle_typed_token("BACKSPACE")
                elif low_name == "space":
                    self._handle_typed_token("SPACE")
                elif low_name in self.WORD_END_KEYS or (len(name) == 1 and not name.isalpha()):
                    if low_name == "enter":
                        self._new_line()
                    elif len(name) != 1:  # Tab or an arrow key: the cursor is somewhere else now
                        self._handle_typed_token("RESET")
                        self._forget_caret_track()
                    else:
                        self._handle_typed_token("RESET", name)
            except Exception as e:
                print("Key listener safeguard:", e)

        self._on_key_inner = _on_key_inner
        try:
            self._hook_id = keyboard.hook(_on_key, suppress=False)
            self.win.after(200, self._poll_click)
            self.win.after(600, self._mini_heartbeat)
        except Exception as e:
            print("Key hook note:", e)

        self._stop_volume_watcher = lambda: stop_watcher.__setitem__(0, True)

    def close(self):
        self._cancel_idle()
        self._cancel_mini_idle()
        for attr in ("_mini_follow_id", "_mini_beat_id", "_mini_glide_id"):
            if getattr(self, attr) is not None:
                try:
                    self.win.after_cancel(getattr(self, attr))
                except Exception:
                    _swallowed()
                setattr(self, attr, None)
        self._closing = True
        try:
            self._restore_reader()
        except Exception:
            _swallowed()
        try:
            if self.mini_win is not None and self.mini_win.winfo_exists():
                self.mini_win.destroy()
        except Exception:
            _swallowed()
        self.mini_win = None
        if hasattr(self, "_stop_volume_watcher"):
            try:
                self._stop_volume_watcher()
            except Exception:
                _swallowed()
        if self._hover_timer_id is not None:
            try:
                self.win.after_cancel(self._hover_timer_id)
            except Exception:
                _swallowed()
            self._hover_timer_id = None
        if self._refresh_timer_id is not None:
            try:
                self.win.after_cancel(self._refresh_timer_id)
            except Exception:
                _swallowed()
            self._refresh_timer_id = None
        if sys.platform == "win32" and self._win_hook_tid is not None:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._win_hook_tid, 0x0012, 0, 0)
            except Exception:
                _swallowed()
        try:
            if self._hook_id is not None:
                keyboard.unhook(self._hook_id)
                self._hook_id = None
        except Exception:
            _swallowed()
        try:
            if self.win.winfo_exists():
                self.win.destroy()
        except Exception:
            _swallowed()
        if self.on_close_callback:
            try:
                self.on_close_callback()
            except Exception:
                _swallowed()


# =====================================================================
# LEARNING & COMFORT EXTRAS: CONFUSABLE WORDS, PRACTICE GAME,
# PRIVACY SETTINGS AND READING COMFORT
# =====================================================================
CONFUSABLES = {
    "en": [
        [("their", "Their dog is very friendly."), ("there", "The book is over there."), ("they're", "They're going to school.")],
        [("your", "Is this your bag?"), ("you're", "You're doing well.")],
        [("its", "The cat licked its paw."), ("it's", "It's raining today.")],
        [("to", "I walk to school."), ("too", "This soup is too hot."), ("two", "I have two pencils.")],
        [("then", "We ate, and then we left."), ("than", "She is taller than me.")],
        [("were", "We were at home."), ("where", "Where is my pen?"), ("we're", "We're ready now.")],
        [("hear", "I can hear the music."), ("here", "Please sit here.")],
        [("know", "I know the answer."), ("no", "No, thank you.")],
        [("new", "I got new shoes."), ("knew", "I knew the answer.")],
        [("right", "Turn right at the shop."), ("write", "Please write your name.")],
        [("lose", "I do not want to lose my key."), ("loose", "My tooth is loose.")],
        [("quiet", "The library is quiet."), ("quite", "The test was quite hard.")],
        [("of", "I want a cup of tea."), ("off", "Turn off the light.")],
        [("weather", "The weather is sunny."), ("whether", "I don't know whether to go.")],
        [("accept", "I accept the gift."), ("except", "Everyone came except Sam.")],
        [("affect", "Noise can affect my reading."), ("effect", "The medicine had a good effect.")],
        [("buy", "I want to buy bread."), ("by", "Sit by the window."), ("bye", "Bye, see you soon.")],
        [("piece", "Can I have a piece of cake?"), ("peace", "We want peace and quiet.")],
        [("which", "Which colour do you like?"), ("witch", "The witch has a black hat.")],
    ],
    "da": [
        [("nogle", "Jeg har nogle æbler."), ("nogen", "Er der nogen hjemme?")],
        [("ad", "Hun går op ad trappen."), ("af", "Ringen er lavet af guld.")],
        [("ligge", "Bogen skal ligge på bordet."), ("lægge", "Vil du lægge bogen på bordet?")],
        [("sidde", "Du må gerne sidde her."), ("sætte", "Vil du sætte koppen her?")],
        [("hver", "Jeg læser hver dag."), ("vejr", "Det er godt vejr i dag."), ("vær", "Vær sød at hjælpe mig."), ("værd", "Bogen er pengene værd.")],
        [("end", "Hun er højere end mig."), ("and", "En and svømmer i søen.")],
        [("gerne", "Jeg vil gerne hjælpe."), ("hjerne", "Din hjerne arbejder, når du læser.")],
        [("hjul", "Cyklen har to hjul."), ("jul", "Vi glæder os til jul.")],
        [("synes", "Jeg synes, filmen er god."), ("syntes", "I går syntes jeg, den var lang.")],
        [("hvis", "Hvis det regner, bliver vi inde."), ("vis", "Vis mig din tegning.")],
        [("lære", "Jeg vil lære at læse hurtigere."), ("lærer", "Min lærer hjælper mig.")],
        [("og", "Mor og far er hjemme."), ("at", "Jeg prøver at læse.")],
        [("for", "Gaven er for dig."), ("får", "Jeg får en gave.")],
    ],
}


def find_confusable(word, lang):
    """Returns (index, group) for the confusable group containing word, else None."""
    w = (word or "").strip().lower().replace("’", "'").strip(".,!?;:\"()")
    for i, group in enumerate(CONFUSABLES.get(lang, [])):
        if any(w == item for item, _ in group):
            return i, group
    return None


_CORRECTION_RE = re.compile(r"^([A-Za-zæøåÆØÅ' ]+?) → ([A-Za-zæøåÆØÅ']+)$")


def parse_correction(label):
    """'freind → friend' becomes ('freind', 'friend'); capital-only and punctuation notes are ignored."""
    label = re.sub(r"\s*\([^()]*\)$", "", (label or "").strip())  # drop notes such as "(context)"
    m = _CORRECTION_RE.match(label.replace("’", "'"))
    if not m:
        return None
    wrong, right = m.group(1).strip().lower(), m.group(2).lower()
    if wrong == right or len(right) < 2:
        return None
    return wrong, right


def confusables_in_changes(labels, lang):
    found = []
    for label in labels:
        pair = parse_correction(label)
        for word in (pair[::-1] if pair else ()):
            hit = find_confusable(word, lang)
            if hit and hit[0] not in found:
                found.append(hit[0])
    return found[:4]


def add_tricky_word(store, word, wrong=""):
    entry = store.setdefault(word, {"count": 0, "streak": 0, "wrong": ""})
    entry["count"] += 1
    entry["streak"] = 0
    if wrong:
        entry["wrong"] = wrong
    return entry


def pick_round(store, size=5):
    """Words not yet learned and most often missed come first, in a random order."""
    ranked = sorted(store, key=lambda w: (min(store[w]["streak"], 3), -store[w]["count"], random.random()))
    chosen = ranked[:size]
    random.shuffle(chosen)
    return chosen


def score_answer(store, word, answer):
    ok = (answer or "").strip().lower().replace("’", "'") == word
    entry = store.get(word)
    if entry:
        if ok:
            entry["streak"] += 1
        else:
            entry["streak"] = 0
            entry["count"] += 1
    return ok


COMFORT_FONTS = ["Verdana", "Arial", "Tahoma", "Calibri", "Trebuchet MS", "Comic Sans MS",
                 "OpenDyslexic", "Lexend"]
COMFORT_BACKGROUNDS = {  # key: (page, current sentence)
    "default": None,
    "cream": ("#FDF6E3", "#F3E8C8"),
    "blue": ("#E8F1FB", "#CFE0F5"),
    "green": ("#EAF6EA", "#D2EBD2"),
    "peach": ("#FDEBDD", "#F8D9C0"),
    "yellow": ("#FFF9D6", "#F8EDA8"),
}
LETTER_SPACING = {"normal": "", "wide": " ", "wider": " "}
LINE_SPACING = {"normal": 0, "wide": 6, "wider": 12}


def space_letters(word, level):
    gap = LETTER_SPACING.get(level, "")
    return gap.join(word) if gap else word


EXTRA_STRINGS = {
    "en": {
        "practice_btn": "Practice My Words",
        "menu_lang": "Switch to Danish",
        "practice_title": "Listen and Spell",
        "practice_empty": "No tricky words yet. Fix some text in Grammar Fix, or add a word below.",
        "practice_start": "▶ Start a round",
        "practice_hear": "🔊 Hear word",
        "practice_peek": "👁 Peek",
        "practice_hint": "💡 Hint",
        "practice_check": "Check",
        "practice_next": "Next →",
        "practice_progress": "Word {n} of {total}  •  ⭐ {score}",
        "practice_right": "✓ Correct! Well done.",
        "practice_wrong": "Not yet. It is spelled: {word}",
        "practice_hint_fmt": "Starts with '{first}' and has {length} letters.",
        "practice_done": "Round finished: {score} of {total} correct.",
        "practice_list": "My tricky words (⭐ = right 3 times in a row)",
        "confuse_title": "Which word do you mean?",
        "confuse_setting": "Show help for look-alike words (their/there)",
        "sec_privacy": "Privacy & Offline",
        "privacy_notice": ("When online, text can leave this computer:\n"
                           "• Reading voices: Windows voices on this computer are used by default. Only if you switch on "
                           "Microsoft's online voices below does the text read aloud go to Microsoft's online voice service, "
                           "through an unofficial connection (edge-tts) that Microsoft does not support and that may stop working\n"
                           "• Grammar Fix: your text goes to LanguageTool\n"
                           "• DA → EN translation: only if you switch it on below, your text goes to MyMemory\n"
                           "• Dictionary: words missing from the built-in dictionary go to Wiktionary or dictionaryapi.dev"),
        "online_voices": "Use Microsoft's online voices (unofficial connection, text is sent to Microsoft)",
        "setup_online_voices": "Use Microsoft's natural online voices (text is sent to Microsoft)",
        "setup_online_note": "Off by default. These voices use an unofficial connection that Microsoft does not support. Switch it on, then press Try Voice to listen. Off: the voice on this computer is used. You can change this later in Settings > Other settings > Privacy.",
        "offline_only": "Offline only (block these online services)",
        "offline_effect": ("Offline, voices and checks are simpler. Reading needs an installed Windows or "
                           "downloaded voice, and dictation needs a downloaded model or Windows speech."),
        "offline_note": "Offline only: online services were not used.",
        "reader_offline_only": "Offline only: local voice",
        "reader_error_only": "Offline only: no local voice found",
        "sec_comfort": "Reading Comfort",
        "comfort_font": "Font:",
        "comfort_letter": "Letter spacing (reading panel and game):",
        "comfort_line": "Line spacing:",
        "comfort_bg": "Background colour:",
        "comfort_sample": "The quick brown fox reads a book.",
        "opt_normal": "Normal", "opt_wide": "Wide", "opt_wider": "Extra wide",
        "opt_default": "Theme default", "opt_cream": "Cream", "opt_blue": "Pale blue",
        "opt_green": "Pale green", "opt_peach": "Peach", "opt_yellow": "Pale yellow",
    },
    "da": {
        "practice_btn": "Øv mine ord",
        "menu_lang": "Skift til engelsk",
        "practice_title": "Lyt og stav",
        "practice_empty": "Ingen svære ord endnu. Ret en tekst under Grammatik, eller tilføj et ord nedenfor.",
        "practice_start": "▶ Start en runde",
        "practice_hear": "🔊 Hør ordet",
        "practice_peek": "👁 Kig",
        "practice_hint": "💡 Hjælp",
        "practice_check": "Tjek",
        "practice_next": "Næste →",
        "practice_progress": "Ord {n} af {total}  •  ⭐ {score}",
        "practice_right": "✓ Rigtigt! Godt klaret.",
        "practice_wrong": "Ikke endnu. Det staves: {word}",
        "practice_hint_fmt": "Starter med '{first}' og har {length} bogstaver.",
        "practice_done": "Runden er slut: {score} af {total} rigtige.",
        "practice_list": "Mine svære ord (⭐ = rigtigt 3 gange i træk)",
        "confuse_title": "Hvilket ord mener du?",
        "confuse_setting": "Vis hjælp til ord der ligner hinanden (nogle/nogen)",
        "sec_privacy": "Privatliv og offline",
        "privacy_notice": ("Når du er online, kan tekst forlade computeren:\n"
                           "• Læsestemmer: som standard bruges Windows-stemmer på denne computer. Kun hvis du slår Microsofts "
                           "online stemmer til nedenfor, sendes den oplæste tekst til Microsofts online stemmetjeneste via en "
                           "uofficiel forbindelse (edge-tts), som Microsoft ikke understøtter, og som kan holde op med at virke\n"
                           "• Grammatik: din tekst sendes til LanguageTool\n"
                           "• DA → EN oversættelse: kun hvis du slår den til herunder, sendes din tekst til MyMemory\n"
                           "• Ordbog: ord der mangler i den indbyggede ordbog, sendes til Wiktionary eller dictionaryapi.dev"),
        "online_voices": "Brug Microsofts online stemmer (uofficiel forbindelse, teksten sendes til Microsoft)",
        "setup_online_voices": "Brug Microsofts naturlige online stemmer (teksten sendes til Microsoft)",
        "setup_online_note": "Slået fra som standard. Stemmerne bruger en uofficiel forbindelse, som Microsoft ikke understøtter. Slå til, og tryk så Prøv stemme for at lytte. Slået fra: stemmen på denne computer bruges. Du kan ændre det senere under Indstillinger > Andre indstillinger > Privatliv.",
        "offline_only": "Kun offline (bloker disse onlinetjenester)",
        "offline_effect": ("Offline er stemmer og tjek enklere. Oplæsning kræver en installeret Windows- eller "
                           "hentet stemme, og diktering kræver en hentet model eller Windows-talegenkendelse."),
        "offline_note": "Kun offline: onlinetjenester blev ikke brugt.",
        "reader_offline_only": "Kun offline: lokal stemme",
        "reader_error_only": "Kun offline: ingen lokal stemme fundet",
        "sec_comfort": "Læsekomfort",
        "comfort_font": "Skrifttype:",
        "comfort_letter": "Bogstavafstand (læsepanel og spil):",
        "comfort_line": "Linjeafstand:",
        "comfort_bg": "Baggrundsfarve:",
        "comfort_sample": "Den hurtige brune ræv læser en bog.",
        "opt_normal": "Normal", "opt_wide": "Bred", "opt_wider": "Ekstra bred",
        "opt_default": "Temaets standard", "opt_cream": "Creme", "opt_blue": "Lyseblå",
        "opt_green": "Lysegrøn", "opt_peach": "Fersken", "opt_yellow": "Lysegul",
    },
}
EXTRA_STRINGS["en"].update({
    "sec_bar": "Floating bar",
    "icon_only": "Icons only: hide the words (Read, Words, Note ...) under the toolbar buttons, so the toolbar becomes smaller",
    "mini_suggest": "Mini word suggestion: also show the best matching words in a small strip on the line where I type, in addition to the normal word list",
    "mini_only": "Hide the word list while the mini word suggestion is on",
    "mini_pos_label": "Where the mini strip sits:",
    "mini_pos_side": "Beside my typing (to the right of the text cursor, moves along with it)",
    "mini_pos_above": "Above the line I type on",
    "mini_pos_below": "Below the line I type on",
    "mini_help": "Click a mini word to insert it, or press Alt+Z, Alt+X or Alt+C to choose the first, second or third suggestion without the mouse. Right-click to hear it.",
    "sec_reader": "Reading panel",
    "reader_hl": "Highlight colour of the word being read aloud:",
    "hl_green": "Green", "hl_yellow": "Yellow", "hl_blue": "Blue", "hl_pink": "Pink",
    "reader_next": "Reading panel: also show the next sentence under the sentence being read aloud",
    "sec_data": "Start-up and settings file",
    "autostart": "Start the assistant automatically when I sign in to Windows",
    "autostart_failed": "Windows would not let the assistant change its start-up entry.",
    "data_open": "Open settings folder",
    "data_export": "Export settings…",
    "data_import": "Import settings…",
    "data_reset": "Reset all settings…",
    "data_note": "An exported file also contains your notes and learned words. Do not share it if they are private.",
    "data_export_done": "The settings were saved to:\n{path}",
    "data_import_ask": "Replace your current settings with this file? A copy of the current ones is kept as .bak. Close and start the assistant again afterwards.",
    "data_import_bad": "That file is not a settings file from this assistant.",
    "data_import_done": "The settings were imported. Please close the assistant and start it again.",
    "data_reset_ask": "Reset ALL settings, notes, to-dos and learned words to the start? A copy of the current file is kept as .before_reset. Close and start the assistant again afterwards.",
    "data_reset_done": "Everything was reset. Please close the assistant and start it again.",
    "data_failed": "That did not work: {error}",
    "setup_custom_title": "Make it yours",
    "setup_custom_sub": "Change what you like now. Everything can be changed later in Settings.",
    "setup_open_all": "Open all settings…",
    "setup_font": "Reading font (used in the reading panel and the practice game):",
    "practice_delete": "🗑 Delete word",
    "practice_delete_hint": "Done with a word? Pick it and press Delete.",
    "practice_pick_first": "Pick a word in the list first.",
    "practice_deleted": "'{word}' was deleted.",
    "sec_suggest": "Where should word suggestions appear?",
    "suggest_follow": "Beside my typing: pops up where I write",
    "suggest_panel": "Side panel: I drag it where I want it",
    "suggest_help": "Beside typing switches on by itself. Press Esc to hide the list, or ✕ to turn it off.",
})
EXTRA_STRINGS["da"].update({
    "sec_bar": "Flydende bjælke",
    "icon_only": "Kun ikoner: skjul ordene (Læs, Ord, Note ...) under værktøjslinjens knapper, så værktøjslinjen bliver mindre",
    "mini_suggest": "Mini-ordforslag: vis også de bedst passende ord i en lille stribe på linjen, hvor jeg skriver, ud over den almindelige ordliste",
    "mini_only": "Skjul ordlisten, mens mini-ordforslag er slået til",
    "mini_pos_label": "Hvor mini-striben vises:",
    "mini_pos_side": "Ved siden af min skrivning (til højre for markøren, følger med)",
    "mini_pos_above": "Over den linje, jeg skriver på",
    "mini_pos_below": "Under den linje, jeg skriver på",
    "mini_help": "Klik på et mini-ord for at indsætte det, eller tryk Alt+Z, Alt+X eller Alt+C for at vælge forslag 1, 2 eller 3 uden mus. Højreklik for at høre det.",
    "sec_reader": "Læsepanel",
    "reader_hl": "Fremhævningsfarve for det ord, der læses op:",
    "hl_green": "Grøn", "hl_yellow": "Gul", "hl_blue": "Blå", "hl_pink": "Lyserød",
    "reader_next": "Læsepanel: vis også den næste sætning under den sætning, der læses op",
    "sec_data": "Start og indstillingsfil",
    "autostart": "Start hjælperen automatisk, når jeg logger ind på Windows",
    "autostart_failed": "Windows ville ikke lade hjælperen ændre sin startindstilling.",
    "data_open": "Åbn mappen med indstillinger",
    "data_export": "Eksportér indstillinger…",
    "data_import": "Importér indstillinger…",
    "data_reset": "Nulstil alle indstillinger…",
    "data_note": "En eksporteret fil indeholder også dine noter og lærte ord. Del den ikke, hvis de er private.",
    "data_export_done": "Indstillingerne blev gemt her:\n{path}",
    "data_import_ask": "Erstat dine nuværende indstillinger med denne fil? En kopi af de nuværende gemmes som .bak. Luk og start hjælperen igen bagefter.",
    "data_import_bad": "Den fil er ikke en indstillingsfil fra denne hjælper.",
    "data_import_done": "Indstillingerne blev importeret. Luk hjælperen, og start den igen.",
    "data_reset_ask": "Nulstil ALLE indstillinger, noter, to-dos og lærte ord til start? En kopi af den nuværende fil gemmes som .before_reset. Luk og start hjælperen igen bagefter.",
    "data_reset_done": "Alt blev nulstillet. Luk hjælperen, og start den igen.",
    "data_failed": "Det virkede ikke: {error}",
    "setup_custom_title": "Gør den til din egen",
    "setup_custom_sub": "Ændr, hvad du vil, nu. Alt kan ændres senere under Indstillinger.",
    "setup_open_all": "Åbn alle indstillinger…",
    "setup_font": "Skrifttype til læsning (bruges i læsepanelet og øvespillet):",
    "practice_delete": "🗑 Slet ord",
    "practice_delete_hint": "Færdig med et ord? Vælg det, og tryk Slet.",
    "practice_pick_first": "Vælg først et ord på listen.",
    "practice_deleted": "'{word}' er slettet.",
    "sec_suggest": "Hvor skal ordforslagene vises?",
    "suggest_follow": "Ved siden af teksten: dukker op, hvor jeg skriver",
    "suggest_panel": "Sidepanel: jeg trækker det hen, hvor jeg vil",
    "suggest_help": "Ved siden af teksten starter af sig selv. Tryk Esc for at skjule listen, eller ✕ for at slå den fra.",
})
EXTRA_STRINGS["en"].update({
    "online_translation": "Allow online translation (MyMemory). Off = simple offline word list",
    "translation_warning_title": "Turn on online translation?",
    "translation_warning": ("The text you translate will be sent to MyMemory, an outside company.\n\n"
                            "According to its terms, the text is stored long term. This app does not mark it "
                            "as private, so it can become public data that the company owns.\n\n"
                            "Never translate names, health, school, work or other personal information.\n\n"
                            "Turn it on?"),
})
EXTRA_STRINGS["da"].update({
    "online_translation": "Tillad onlineoversættelse (MyMemory). Fra = enkel offline ordliste",
    "translation_warning_title": "Slå onlineoversættelse til?",
    "translation_warning": ("Teksten, du oversætter, sendes til MyMemory, et eksternt firma.\n\n"
                            "Ifølge firmaets vilkår gemmes teksten i lang tid. Appen markerer den ikke som "
                            "privat, så den kan blive offentlige data, som firmaet ejer.\n\n"
                            "Oversæt aldrig navne, helbred, skole, arbejde eller andre personlige oplysninger.\n\n"
                            "Vil du slå det til?"),
})
EXTRA_STRINGS["en"].update({
    "sec_typing": "Typing and reading",
    "panel_mode_label": "Reading panel and notebook:",
    "panel_docked": "Attached to the toolbar",
    "panel_free": "Free (drag anywhere)",
    "panel_heading": "Where should the reading panel and the notebook open? (These are the windows that appear when you press Read or Note.)",
    "panel_docked_long": "Attached to the toolbar: they open right next to the toolbar and move together with it when I drag the toolbar.",
    "panel_free_long": "Free: I can drag each of them anywhere on the screen, and the program remembers where I put them.",
    "dict_model_label": "Dictation model:",
    "model_base": "Base (fast, 150 MB)",
    "model_small": "Small (better, 480 MB)",
    "model_medium": "Medium (much better Danish, 1.5 GB)",
    "model_large-v3-turbo": "Large turbo (best, 1.6 GB, strong computer)",
    "model_download_ask": "This model is downloaded once (about {size}) and then works offline. Bigger models understand Danish better but need more memory and are slower on weak computers. Continue?",
    "dictation_mixed": "Mixed Danish and English dictation: single English words in a Danish sentence stay English (and the other way round). A little slower. Works best with the Small model or bigger.",
    "loading_fallback": "The chosen dictation model could not be loaded. The Base model is used.",
    "direct_insert": "Insert words without using the clipboard (recommended). Turn off if a program ignores it",
    "learn_phrases": "Learn my phrases so likely next words come first (kept only on this computer)",
    "clear_phrases": "Forget learned phrases",
    "clear_phrases_done": "The learned phrases were deleted.",
    "wildcard_help": "Not sure of a word? Type * for any letters and ? or # for one letter, for example ha?ing or hou*e.",
    "pause_label": "Pause at punctuation:",
    "pause_off": "Off", "pause_short": "Short", "pause_normal": "Normal", "pause_long": "Long",
    "pdf_menu": "Read a PDF",
    "pdf_title": "PDF reader",
    "pdf_open": "Open PDF…",
    "pdf_read": "▶ Read page",
    "pdf_continue": "Continue with the next page",
    "pdf_loading": "Wait a second, opening the PDF…",
    "pdf_empty_page": "This page has no text.",
    "pdf_err_missing_package": "PDF reading needs the 'pypdf' package. Install it with: pip install pypdf",
    "pdf_err_locked": "This PDF is protected with a password, so it cannot be read.",
    "pdf_err_unreadable": "This PDF could not be opened.",
    "pdf_err_no_text": "This PDF has no text, so it is probably a scan. Use picture reading (screen snip) instead.",
    "loading_dictation": "Wait a second, loading speech recognition",
    "loading_ocr": "Wait a second, loading text recognition",
    "loading_failed": "Could not load. The log file has the details.",
})
EXTRA_STRINGS["da"].update({
    "sec_typing": "Skrivning og oplæsning",
    "panel_mode_label": "Læsepanel og notesbog:",
    "panel_docked": "Fast ved værktøjslinjen",
    "panel_free": "Frit (træk dem rundt)",
    "panel_heading": "Hvor skal læsepanelet og notesbogen åbne? (Det er de vinduer, der kommer frem, når du trykker på Læs eller Note.)",
    "panel_docked_long": "Fast ved værktøjslinjen: de åbner lige ved siden af værktøjslinjen og følger med, når jeg flytter værktøjslinjen.",
    "panel_free_long": "Frit: jeg kan trække hver af dem hen, hvor jeg vil på skærmen, og programmet husker, hvor jeg har sat dem.",
    "dict_model_label": "Dikteringsmodel:",
    "model_base": "Base (hurtig, 150 MB)",
    "model_small": "Small (bedre, 480 MB)",
    "model_medium": "Medium (meget bedre dansk, 1,5 GB)",
    "model_large-v3-turbo": "Large turbo (bedst, 1,6 GB, kraftig computer)",
    "model_download_ask": "Modellen hentes én gang (ca. {size}) og virker derefter offline. Større modeller forstår dansk bedre, men bruger mere hukommelse og er langsommere på svage computere. Fortsæt?",
    "dictation_mixed": "Blandet dansk og engelsk diktering: enkelte engelske ord i en dansk sætning forbliver engelske (og omvendt). Lidt langsommere. Virker bedst med Small eller større.",
    "loading_fallback": "Den valgte dikteringsmodel kunne ikke indlæses. Base-modellen bruges.",
    "direct_insert": "Indsæt ord uden at bruge udklipsholderen (anbefalet). Slå fra, hvis et program ignorerer det",
    "learn_phrases": "Lær mine vendinger, så sandsynlige næste ord kommer først (gemmes kun på denne computer)",
    "clear_phrases": "Glem lærte vendinger",
    "clear_phrases_done": "De lærte vendinger blev slettet.",
    "wildcard_help": "Usikker på et ord? Skriv * for vilkårlige bogstaver og ? eller # for ét bogstav, fx ha?ing eller hu*et.",
    "pause_label": "Pause ved tegnsætning:",
    "pause_off": "Fra", "pause_short": "Kort", "pause_normal": "Normal", "pause_long": "Lang",
    "pdf_menu": "Læs en PDF",
    "pdf_title": "PDF-læser",
    "pdf_open": "Åbn PDF…",
    "pdf_read": "▶ Læs siden",
    "pdf_continue": "Fortsæt med næste side",
    "pdf_loading": "Vent et øjeblik, åbner PDF'en…",
    "pdf_empty_page": "Denne side har ingen tekst.",
    "pdf_err_missing_package": "PDF-læsning kræver pakken 'pypdf'. Installer den med: pip install pypdf",
    "pdf_err_locked": "Denne PDF er beskyttet med adgangskode og kan ikke læses.",
    "pdf_err_unreadable": "Denne PDF kunne ikke åbnes.",
    "pdf_err_no_text": "Denne PDF har ingen tekst og er nok et scan. Brug billedlæsning (skærmklip) i stedet.",
    "loading_dictation": "Vent et øjeblik, indlæser talegenkendelse",
    "loading_ocr": "Vent et øjeblik, indlæser tekstgenkendelse",
    "loading_failed": "Kunne ikke indlæses. Loggen har detaljerne.",
})
EXTRA_STRINGS["en"]["link_offline"] = "Offline only is on, so the website was not opened."
EXTRA_STRINGS["da"]["link_offline"] = "Kun offline er slået til, så hjemmesiden blev ikke åbnet."
EXTRA_STRINGS["en"].update({
        "grammar_improve_btn": "🪄 Improve Text",
        "grammar_improved_fmt": "Previewing improved phrasing ({count} enhancement(s)): {summary}",
    "ai_summary": "The AI made {n} change(s): {parts}.",
    "ai_k_spelling": "spelling",
    "ai_k_capital": "capital letters",
    "ai_k_punctuation": "punctuation",
    "ai_k_word": "other words",
    "ai_k_added": "words added",
    "ai_k_removed": "words removed",
    "sec_llm": "Smart helper (local AI model)",
    "llm_enable": "Turn on the smart helper. It runs only on this computer and sends nothing anywhere. It works with Danish and English only.",
    "llm_rerank": "Word suggestions: put the words that fit the sentence so far first (it only re-orders the normal list and never invents a word)",
    "llm_help": "It needs one model file. Press Download the model (needs internet once), or put your own .gguf file in the model folder. For a laptop with 8 GB memory use Gemma 4 E2B, 4-bit (Q4_K_M, a .gguf file of about 3 to 4 GB). With 16 GB or more you can use Gemma 4 E4B. The first use takes some seconds while the model loads. It is unloaded again after 10 minutes without use. The grammar tool then gets the buttons Fix with AI and Rewrite.",
    "llm_open_folder": "Open model folder",
    "llm_download": "Download the model (about 3 GB)",
    "llm_dl_busy": "Downloading the model … {gb} GB so far. Keep the program open; this can take several minutes.",
    "llm_dl_failed": "The download failed: {error}",
    "llm_dl_offline": "Offline only is on in Privacy, so nothing can be downloaded. Turn it off for the download, then on again.",
    "llm_dl_again": "A model file is already in the folder. Download the recommended one as well?",
    "llm_check": "Check now",
    "llm_loading": "Wait a second, loading the model … (can take some seconds)",
    "llm_status_ready": "Status: ready ({name}).",
    "llm_status_idle": "Status: found {name}. It loads the first time it is used.",
    "llm_status_no_runtime": "Status: the program part llama-cpp-python is missing. See README.md, 'Smart helper'.",
    "llm_status_no_model": "Status: no model file found. Press Download the model, or put a .gguf file in the model folder.",
    "llm_status_too_big": "Status: the model file is too big for the memory in this computer ({ram} GB). Use a smaller one, for example Gemma 4 E2B Q4_K_M.",
    "llm_status_error": "Status: the model could not be started: {error}",
    "ai_fix_btn": "✨ Fix with AI",
    "ai_rewrite_btn": "Rewrite",
    "ai_mode_professional": "Professional",
    "ai_mode_friendly": "Friendly",
    "ai_mode_simple": "Simple words",
    "ai_mode_short": "Shorter",
    "ai_working": "The AI helper is working … this can take some seconds.",
    "ai_changes_title": "{count} changes. Press ✕ to undo one change, ↩ to bring it back.",
    "ai_done_fmt": "AI: {count} changes kept.",
    "ai_none": "The AI helper found nothing to change.",
    "ai_failed": "The AI helper could not help this time ({reason}). The normal tools still work.",
    "ai_rejected": "its answer did not pass the safety check, so nothing was changed",
    "ai_too_long": "The text is too long for Rewrite. Rewrite a few paragraphs at a time.",
    "ai_hint_off": "The AI helper is off. Press a button to turn it on.",
    "ai_hint_on": "AI helper is on (runs on this computer).",
    "llm_offer_on": "The smart helper is turned off. Turn it on now? It runs only on this computer.",
    "llm_offer_dl": "No AI model is installed yet. Download it now? It is about 3 GB and needs internet only this once.",
    "llm_dl_keep_open": "Keep the program open until it is finished. You can keep using the other windows.",
    "llm_dl_done": "The model is ready and the smart helper is on. Try Fix with AI in the grammar tool.",
    "improve_option_fmt": "Option {n} of {total}: {summary}. Press Improve again for the next one, or use the arrows to go back.",
    "improve_none": "No more phrasing options for this text.",
})
EXTRA_STRINGS["da"].update({
        "grammar_improve_btn": "🪄 Forbedr tekst",
        "grammar_improved_fmt": "Forhåndsvisning af forbedret tekst ({count} forbedring(er)): {summary}",
    "ai_summary": "AI’en lavede {n} ændring(er): {parts}.",
    "ai_k_spelling": "stavning",
    "ai_k_capital": "store/små bogstaver",
    "ai_k_punctuation": "tegnsætning",
    "ai_k_word": "andre ord",
    "ai_k_added": "ord tilføjet",
    "ai_k_removed": "ord fjernet",
    "sec_llm": "Smart hjælper (lokal AI-model)",
    "llm_enable": "Slå den smarte hjælper til. Den kører kun på denne computer og sender ikke noget nogen steder hen. Den arbejder kun med dansk og engelsk.",
    "llm_rerank": "Ordforslag: sæt de ord først, der passer til sætningen indtil nu (den ændrer kun rækkefølgen i den almindelige liste og finder aldrig på et ord)",
    "llm_help": "Den skal bruge én modelfil. Tryk Hent modellen (kræver internet én gang), eller læg din egen .gguf-fil i modelmappen. Til en bærbar med 8 GB hukommelse: Gemma 4 E2B, 4-bit (Q4_K_M, en .gguf-fil på ca. 3 til 4 GB). Med 16 GB eller mere kan du bruge Gemma 4 E4B. Første gang tager det nogle sekunder at indlæse modellen. Den lukkes igen efter 10 minutters pause. Grammatikværktøjet får så knapperne Ret med AI og Omskriv.",
    "llm_open_folder": "Åbn modelmappen",
    "llm_download": "Hent modellen (ca. 3 GB)",
    "llm_dl_busy": "Henter modellen … {gb} GB indtil nu. Lad programmet være åbent; det kan tage flere minutter.",
    "llm_dl_failed": "Hentningen mislykkedes: {error}",
    "llm_dl_offline": "Kun offline er slået til under Privatliv, så intet kan hentes. Slå det fra mens du henter, og til igen bagefter.",
    "llm_dl_again": "Der ligger allerede en modelfil i mappen. Vil du også hente den anbefalede?",
    "llm_check": "Tjek nu",
    "llm_loading": "Vent et øjeblik, indlæser modellen … (kan tage nogle sekunder)",
    "llm_status_ready": "Status: klar ({name}).",
    "llm_status_idle": "Status: fandt {name}. Den indlæses første gang den bruges.",
    "llm_status_no_runtime": "Status: programdelen llama-cpp-python mangler. Se README.md, 'Smart hjælper'.",
    "llm_status_no_model": "Status: ingen modelfil fundet. Tryk Hent modellen, eller læg en .gguf-fil i modelmappen.",
    "llm_status_too_big": "Status: modelfilen er for stor til hukommelsen i denne computer ({ram} GB). Brug en mindre, fx Gemma 4 E2B Q4_K_M.",
    "llm_status_error": "Status: modellen kunne ikke starte: {error}",
    "ai_fix_btn": "✨ Ret med AI",
    "ai_rewrite_btn": "Omskriv",
    "ai_mode_professional": "Professionel",
    "ai_mode_friendly": "Venlig",
    "ai_mode_simple": "Enkle ord",
    "ai_mode_short": "Kortere",
    "ai_working": "AI-hjælperen arbejder … det kan tage nogle sekunder.",
    "ai_changes_title": "{count} ændringer. Tryk ✕ for at fortryde én ændring, ↩ for at få den tilbage.",
    "ai_done_fmt": "AI: {count} ændringer beholdt.",
    "ai_none": "AI-hjælperen fandt intet at ændre.",
    "ai_failed": "AI-hjælperen kunne ikke hjælpe denne gang ({reason}). De almindelige værktøjer virker stadig.",
    "ai_rejected": "svaret bestod ikke sikkerhedstjekket, så der blev ikke ændret noget",
    "ai_too_long": "Teksten er for lang til Omskriv. Omskriv nogle få afsnit ad gangen.",
    "ai_hint_off": "AI-hjælperen er slået fra. Tryk på en knap for at slå den til.",
    "ai_hint_on": "AI-hjælperen er slået til (kører på denne computer).",
    "llm_offer_on": "Den smarte hjælper er slået fra. Vil du slå den til nu? Den kører kun på denne computer.",
    "llm_offer_dl": "Der er ingen AI-model installeret endnu. Vil du hente den nu? Den er ca. 3 GB og kræver kun internet denne ene gang.",
    "llm_dl_keep_open": "Lad programmet være åbent, til den er færdig. Du kan bruge de andre vinduer imens.",
    "llm_dl_done": "Modellen er klar, og den smarte hjælper er slået til. Prøv Ret med AI i grammatikværktøjet.",
    "improve_option_fmt": "Valg {n} af {total}: {summary}. Tryk Forbedr igen for det næste, eller brug pilene for at gå tilbage.",
    "improve_none": "Ikke flere formuleringer til denne tekst.",
})
EXTRA_STRINGS["en"].update({
    "sec_hotkeys": "Keyboard shortcuts",
    "hk_help": "These shortcuts work in every program. Press Change, then press the new keys. Esc cancels.",
    "hk_speak": "Speak / dictate",
    "hk_read": "Read the selected text",
    "hk_stop": "Stop reading",
    "hk_pause": "Pause / continue reading",
    "hk_toggle": "Show or hide the toolbar",
    "hk_words": "Turn the word suggestions on or off",
    "hk_pick1": "Type word 1 of the suggestions",
    "hk_pick2": "Type word 2 of the suggestions",
    "hk_pick3": "Type word 3 of the suggestions",
    "hk_change": "Change",
    "hk_off": "Off",
    "hk_reset": "Back to the standard shortcuts",
    "hk_cancel": "Cancel",
    "hk_capture_title": "New shortcut",
    "hk_capture_msg": "Press the new shortcut for “{name}” now.  (Esc cancels)",
    "hk_err_no_key": "That needs one normal key together with Ctrl, Alt or Windows.",
    "hk_err_too_plain": "Use Ctrl, Alt or Windows together with a key, so it does not fire while you type.",
    "hk_err_reserved": "Other programs use that one (copy, paste, close…). Please choose another.",
    "hk_err_taken": "Another shortcut here already uses that one.",
})
EXTRA_STRINGS["da"].update({
    "sec_hotkeys": "Tastaturgenveje",
    "hk_help": "Genvejene virker i alle programmer. Tryk Ændr, og tryk derefter på de nye taster. Esc afbryder.",
    "hk_speak": "Tal / diktér",
    "hk_read": "Læs den markerede tekst",
    "hk_stop": "Stop oplæsning",
    "hk_pause": "Pause / fortsæt oplæsning",
    "hk_toggle": "Vis eller skjul værktøjslinjen",
    "hk_words": "Slå ordforslag til eller fra",
    "hk_pick1": "Skriv ordforslag 1",
    "hk_pick2": "Skriv ordforslag 2",
    "hk_pick3": "Skriv ordforslag 3",
    "hk_change": "Ændr",
    "hk_off": "Fra",
    "hk_reset": "Tilbage til standardgenvejene",
    "hk_cancel": "Annuller",
    "hk_capture_title": "Ny genvej",
    "hk_capture_msg": "Tryk på den nye genvej til “{name}” nu.  (Esc afbryder)",
    "hk_err_no_key": "Der skal én almindelig tast sammen med Ctrl, Alt eller Windows.",
    "hk_err_too_plain": "Brug Ctrl, Alt eller Windows sammen med en tast, så den ikke udløses, mens du skriver.",
    "hk_err_reserved": "Andre programmer bruger den (kopiér, indsæt, luk …). Vælg en anden.",
    "hk_err_taken": "En anden genvej her bruger allerede den.",
})
EXTRA_STRINGS["en"].update({
    "cat_appearance": "Appearance",
    "sec_order": "Order of the buttons on the floating bar",
    "order_help": "Drag a button by the dots to a new place, like in Google Keep, or press the arrows. The bar changes at once. Buttons that are switched off in Mini mode stay hidden there.",
    "order_reset": "Standard order",
    "sec_tab_order": "Order of the tabs in the notepad",
    "tab_order_help": "Drag a tab by the dots to a new place, like in Google Keep, or press the arrows. You can also drag the tabs in the notepad itself. The notepad changes at once.",
    "cat_reading": "Reading", "cat_dictation": "Dictation", "cat_words": "Words", "cat_notepad": "Notepad",
    "cat_other": "Other settings",
    "speed_reset": "Reset speed",
    "start_menu": "Show Word Blind in the Windows Start menu",
    "start_menu_failed": "The Start menu shortcut could not be changed.",
    "practice_show": "Show the words (only between rounds)",
})
EXTRA_STRINGS["da"].update({
    "cat_appearance": "Udseende",
    "sec_order": "Rækkefølge af knapperne på den flydende bjælke",
    "order_help": "Træk en knap i prikkerne til et nyt sted, som i Google Keep, eller tryk på pilene. Bjælken ændres med det samme. Knapper, der er slået fra i Mini-tilstand, er stadig skjult dér.",
    "order_reset": "Standardrækkefølge",
    "sec_tab_order": "Rækkefølge af fanerne i notesblokken",
    "tab_order_help": "Træk en fane i prikkerne til et nyt sted, som i Google Keep, eller tryk på pilene. Du kan også trække i selve fanerne i notesblokken. Notesblokken ændres med det samme.",
    "cat_reading": "Læsning", "cat_dictation": "Diktering", "cat_words": "Ord", "cat_notepad": "Notesblok",
    "cat_other": "Andre indstillinger",
    "speed_reset": "Nulstil hastighed",
    "start_menu": "Vis Word Blind i Windows' Start-menu",
    "start_menu_failed": "Genvejen i Start-menuen kunne ikke ændres.",
    "practice_show": "Vis ordene (kun mellem runder)",
})
for _lang, _table in EXTRA_STRINGS.items():
    UI_STRINGS[_lang].update(_table)


class LearningComfortMixin:
    """The added features, kept together so the original app code stays easy to follow."""

    def _init_extras(self):
        self.offline_only_var = tk.BooleanVar(value=NET_STATE["offline_only"])
        self.online_voices_var = tk.BooleanVar(value=False)
        self.confuse_help_var = tk.BooleanVar(value=True)
        self.comfort = {"font": "Verdana", "letter": "normal", "line": "normal", "bg": "default"}
        self.tricky_words = {"en": {}, "da": {}}
        self._counted_corrections = set()
        self._comfort_widgets = []
        self._confuse_win = None
        self._confuse_shown_at = {}
        self._practice_win = None
        self.suggest_mode_var = tk.StringVar(value="panel")
        self.mini_suggest_var = tk.BooleanVar(value=False)  # mini word suggestion: an add-on, off by default
        self.mini_only_var = tk.BooleanVar(value=False)     # hide the list while the mini words are on
        self.mini_pos_var = tk.StringVar(value="side")      # where the mini words sit: side, above or below
        self.icon_only_var = tk.BooleanVar(value=False)     # floating bar buttons without the words under them
        self.reader_hl = "green"                            # colour of the word being read
        self.reader_next_var = tk.BooleanVar(value=True)    # show the next sentence in the reading panel
        self.autostart_var = tk.BooleanVar(value=False)
        self.start_menu_var = tk.BooleanVar(value=False)
        self._start_menu_done = False
        self._install_hover()
        self.llm_enabled_var = tk.BooleanVar(value=False)  # local AI model: off until the person turns it on
        self.llm_rerank_var = tk.BooleanVar(value=True)
        self.llm_on = False         # plain copies for the worker threads, which must not touch Tk variables
        self.llm_rerank_on = True
        self.llm = _llm_engine.LocalLLM(self._llm_folders())
        self._grammar_ai_refresh = None
        self._llm_status_setter = None
        self._llm_downloading = False
        self.root.after(60000, self._llm_idle_tick)
        self._settings_frozen = False                       # after import or reset nothing may overwrite the file
        self.online_translation_var = tk.BooleanVar(value=False)
        self.direct_insert_var = tk.BooleanVar(value=True)
        self.learn_phrases_var = tk.BooleanVar(value=True)
        self.pause_level = "normal"
        self.pdf_window = None
        self.pdf_reading_text = None
        self._grabbing_selection = False
        self.dictation_mixed_var = tk.BooleanVar(value=False)
        self.panel_mode = "docked"   # docked: reading panel and notebook stay with the toolbar. free: drag them
        self.reader_pos = None
        self.note_pos = None
        self.note_window = None
        self.note_window_body = None

    # ---- panels: docked or free ----------------------------------------
    def set_panel_mode(self, mode):
        if mode not in PANEL_MODES or mode == self.panel_mode:
            return
        self.panel_mode = mode
        if mode == "docked":
            self.reader_pos = self.note_pos = None
        if self.reader_banner_popup is not None:
            try:
                self.reader_banner_title.config(cursor="fleur" if mode == "free" else "arrow")
            except Exception:
                _swallowed()
            self._place_reader()
        if self.active_drawer == "note":  # close and open it again in the new mode
            self.toggle_drawer("note")
            self.toggle_drawer("note")
        self._save_state_now()

    def _clamp_pos(self, x, y, width, height):
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        return max(0, min(x, sw - width)), max(0, min(y, sh - 60 - height))

    def _enable_tab_drag(self, nb):
        """The tabs of the notepad can be dragged to a new place with the mouse, like the lists in Google Keep."""
        state = {"i": None}

        def index_at(e):
            try:
                return nb.index(f"@{e.x},{e.y}")
            except tk.TclError:
                return None

        def press(e):
            state["i"] = index_at(e)

        def motion(e):
            if state["i"] is None:
                return
            j = index_at(e)
            if j is None or j == state["i"]:
                return
            try:
                nb.insert(j, nb.tabs()[state["i"]])
                state["i"] = j
                nb.config(cursor="fleur")
            except tk.TclError:
                _swallowed()

        def release(_e):
            try:
                nb.config(cursor="")
            except tk.TclError:
                return
            if state["i"] is None:
                return
            state["i"] = None
            names = {str(f): k for k, f in self._notes_tab_frames.items()}
            order = [names[tab] for tab in nb.tabs() if tab in names]
            if len(order) == len(self._notes_tab_frames) and order != self.tab_order:
                self.tab_order = _prefs.merge_tab_order(order)
                self._save_state_now()

        nb.bind("<ButtonPress-1>", press, add="+")
        nb.bind("<B1-Motion>", motion, add="+")
        nb.bind("<ButtonRelease-1>", release, add="+")

    def _apply_tab_order(self):
        """Put the notepad tabs in the saved order (the selected tab stays selected)."""
        nb = getattr(self, "_notes_tabs", None)
        if nb is None:
            return
        try:
            if not nb.winfo_exists():
                return
            current = nb.select()
            for pos, key in enumerate(self.tab_order):
                frame = self._notes_tab_frames.get(key)
                if frame is not None:
                    nb.insert(pos, frame)
            if current:
                nb.select(current)
        except tk.TclError:
            pass

    def _drawer_host(self):
        """Where the notebook is drawn: the toolbar's drawer, or its own window in free mode."""
        return self.note_window_body if self.note_window_body is not None else self.drawer_frame

    def _close_drawer_window(self):
        win = self.note_window
        if win is not None:
            try:
                if win.winfo_exists():
                    self.note_pos = (win.winfo_x(), win.winfo_y())
                    win.destroy()
            except Exception:
                _swallowed()
        self.note_window = self.note_window_body = None

    def _open_drawer_window(self):
        """Free mode: the notebook gets its own window that can be dragged anywhere."""
        bg = self.drawer_frame.cget("bg")
        border = self.drawer_frame.cget("highlightbackground")
        fg = "#E2E8F0" if self._is_dark() else "#334155"
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=bg, highlightbackground=border, highlightthickness=1)
        header = tk.Frame(win, bg=bg)
        header.pack(fill="x")
        grip = tk.Label(header, text="⠿  " + self._tr("tool_note"), bg=bg, fg=fg, cursor="fleur",
                        font=("Segoe UI", 9, "bold"), padx=10, pady=4)
        grip.pack(side="left", fill="x", expand=True)
        close = tk.Label(header, text="✕", bg=bg, fg=fg, cursor="hand2", font=("Segoe UI", 10, "bold"), padx=10)
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.toggle_drawer("note"))
        drag = {}

        def start(e):
            drag["x"], drag["y"] = e.x_root - win.winfo_x(), e.y_root - win.winfo_y()

        def move(e):
            if drag:
                self.note_pos = (e.x_root - drag["x"], e.y_root - drag["y"])
                win.geometry(f"+{self.note_pos[0]}+{self.note_pos[1]}")
        for w in (header, grip):
            w.bind("<Button-1>", start)
            w.bind("<B1-Motion>", move)
        body = tk.Frame(win, bg=bg, padx=14, pady=12)
        body.pack(fill="both", expand=True)
        self.note_window, self.note_window_body = win, body

    def _place_note_window(self):
        win = self.note_window
        if win is None:
            return
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        if self.note_pos:
            x, y = self.note_pos
        else:
            x, y = self.root.winfo_x(), self.root.winfo_y() + self.root.winfo_height() + 8
        x, y = self._clamp_pos(x, y, w, h)
        win.geometry(f"+{x}+{y}")

    # ---- dictation model and mixed languages -----------------------------
    def set_dictation_model(self, name):
        """Returns False if the person declined the download."""
        if name not in DICTATION_MODELS or name == self.dictation.model_name:
            return True
        if name != "base" and not NET_STATE["offline_only"]:
            if not messagebox.askyesno(self._tr("sec_typing"),
                                       self._tr("model_download_ask").format(size=DICTATION_DOWNLOAD[name]),
                                       parent=self.root):
                return False
        self.dictation.set_model(name)
        threading.Thread(target=self.dictation.load_model, daemon=True, name="load-dictation").start()
        self._save_state_now()
        return True

    def _on_dictation_mixed(self):
        self.dictation.mixed = bool(self.dictation_mixed_var.get())
        self._save_state_now()

    # ---- PDF reader, pauses and phrase learning -------------------------
    def chunker(self, text):
        return split_reading_chunks(text)

    def set_pause_level(self, level):
        if level in PAUSE_LEVELS:
            self.pause_level = level
            self.tts.pause_scale = PAUSE_LEVELS[level]
            self._save_state_now()

    def open_pdf_reader(self):
        if self._is_system_off_without_function():
            return
        if self.pdf_window is not None:
            try:
                if self.pdf_window.win.winfo_exists():
                    self.pdf_window.win.lift()
                    return
            except Exception:
                _swallowed()
        if not _pdf_tools.available():
            messagebox.showwarning(self._tr("pdf_title"), self._tr("pdf_err_missing_package"), parent=self.root)
            return
        try:
            self.pdf_window = PdfReaderWindow(self)
        except Exception:
            LOG.exception("The PDF reader could not be opened")
            self.pdf_window = None

    def _on_learn_phrases_toggled(self):
        self.predictor.ngrams.enabled = bool(self.learn_phrases_var.get())
        self._save_state_now()

    def _clear_phrases(self):
        self.predictor.ngrams.forget()
        messagebox.showinfo(self._tr("sec_typing"), self._tr("clear_phrases_done"))

    # ---- online translation (opt-in) ---------------------------------
    def _on_translation_toggled(self):
        if self.online_translation_var.get():
            try:  # keep the question in front of the settings window
                front = self.root.focus_get().winfo_toplevel()
            except Exception:
                front = self.root
            agreed = messagebox.askyesno(self._tr("translation_warning_title"),
                                         self._tr("translation_warning"), default="no", icon="warning",
                                         parent=front)
            self.online_translation_var.set(bool(agreed))
        NET_STATE["online_translation"] = bool(self.online_translation_var.get())
        self._save_state_now()

    # ---- where the suggestions appear ---------------------------------
    def _sync_suggest_popup(self, reopen=False):
        """Cursor mode switches itself on; the panel opens from the Words button."""
        if self._is_system_off_without_function():
            return
        if self._practice_win is not None and self._practice_win.winfo_exists():
            return
        follow = self.suggest_mode_var.get() == "follow"
        popup = self.words_popup
        if popup is not None and popup.win.winfo_exists():
            if popup.follow == follow:
                return
            popup.close()
            self.words_popup = None
            reopen = True
        if follow or reopen or self.mini_suggest_var.get():
            self._open_words_popup()

    def _on_mini_changed(self):
        self._save_state_now()
        popup = self.words_popup
        try:
            if popup is not None and popup.win.winfo_exists():
                popup.mini_settings_changed()
                return
        except Exception:
            _swallowed()
        self._sync_suggest_popup()

    def _on_online_voices_toggled(self):
        """Switch for Microsoft's online voices (off by default). Used in Settings and in the Start Setup."""
        NET_STATE["online_voices"] = bool(self.online_voices_var.get())
        self.tts.stop()
        try:
            self._close_reader_banner()
            self._set_read_button_state(False)
        except Exception:
            _swallowed()
        self._save_state_now()
        if NET_STATE["online_voices"] and not NET_STATE["offline_only"]:
            self.tts.warm_up()

    def _on_suggest_mode_changed(self):
        self._save_state_now()
        self._sync_suggest_popup(reopen=True)

    # ---- saving ------------------------------------------------------
    def _load_extras(self, data):
        self.offline_only_var.set(bool(data.get("offline_only", False)))
        NET_STATE["offline_only"] = bool(self.offline_only_var.get())
        self.online_voices_var.set(bool(data.get("online_voices", False)))
        NET_STATE["online_voices"] = bool(self.online_voices_var.get())
        self.confuse_help_var.set(bool(data.get("confuse_help", True)))
        self.suggest_mode_var.set("follow" if data.get("suggest_mode") == "follow" else "panel")
        self.mini_suggest_var.set(data.get("mini_suggest") is True)
        self.mini_only_var.set(False)
        pos = data.get("mini_pos")
        self.mini_pos_var.set(pos if pos in ("side", "above", "below") else "side")
        self.icon_only_var.set(data.get("icon_only") is True)
        self.reader_hl = data["reader_hl"] if data.get("reader_hl") in _prefs.HIGHLIGHTS else "green"
        self.reader_next_var.set(data.get("reader_next") is not False)
        self.online_translation_var.set(data.get("online_translation") is True)
        self.hotkeys = _hotkeys.merge(data.get("hotkeys"))
        self.push_to_talk_key = self.hotkeys["speak"]
        self._words_wanted = data.get("words_open") is True
        NET_STATE["online_translation"] = bool(self.online_translation_var.get())
        self.direct_insert_var.set(data.get("direct_insert") is not False)
        self.learn_phrases_var.set(data.get("learn_phrases") is not False)
        self.predictor.ngrams.enabled = bool(self.learn_phrases_var.get())
        if data.get("dictation_model") in DICTATION_MODELS:
            self.dictation.model_name = data["dictation_model"]
        self.dictation_mixed_var.set(data.get("dictation_mixed") is True)
        self.dictation.mixed = bool(self.dictation_mixed_var.get())
        self._start_menu_done = data.get("start_menu_done") is True
        if sys.platform == "win32":
            self.start_menu_var.set(_prefs.has_start_menu_shortcut())
            self.root.after(4000, self._ensure_start_menu)
        # a model file that was put in the folder by hand turns the helper on, unless the person chose otherwise
        self.llm_enabled_var.set(data.get("llm_enabled") is True or
                                 ("llm_enabled" not in data and _llm_engine.find_model(self._llm_folders()) is not None))
        self.llm_rerank_var.set(data.get("llm_rerank") is not False)
        self.llm_on = bool(self.llm_enabled_var.get())
        self.llm_rerank_on = bool(self.llm_rerank_var.get())
        if data.get("panel_mode") in PANEL_MODES:
            self.panel_mode = data["panel_mode"]
        for key, attr in (("reader_pos", "reader_pos"), ("note_pos", "note_pos")):
            value = data.get(key)
            if isinstance(value, (list, tuple)) and len(value) == 2 and all(isinstance(v, int) for v in value):
                setattr(self, attr, (value[0], value[1]))
        if data.get("read_pause") in PAUSE_LEVELS:
            self.pause_level = data["read_pause"]
        self.tts.pause_scale = PAUSE_LEVELS[self.pause_level]
        saved = data.get("comfort")
        if isinstance(saved, dict):
            if saved.get("font") in COMFORT_FONTS:
                self.comfort["font"] = saved["font"]
            for key, allowed in (("letter", LETTER_SPACING), ("line", LINE_SPACING), ("bg", COMFORT_BACKGROUNDS)):
                if saved.get(key) in allowed:
                    self.comfort[key] = saved[key]
        words = data.get("tricky_words")
        if isinstance(words, dict):
            for lang in ("en", "da"):
                entries = words.get(lang)
                for word, e in (entries.items() if isinstance(entries, dict) else ()):
                    try:
                        self.tricky_words[lang][str(word)] = {
                            "count": int(e["count"]), "streak": int(e["streak"]), "wrong": str(e.get("wrong", ""))}
                    except Exception:
                        continue

    def _extras_payload(self):
        return {
            "offline_only": bool(self.offline_only_var.get()),
            "online_voices": bool(self.online_voices_var.get()),
            "confuse_help": bool(self.confuse_help_var.get()),
            "suggest_mode": self.suggest_mode_var.get(),
            "mini_suggest": bool(self.mini_suggest_var.get()),
            "mini_only": bool(self.mini_only_var.get()),
            "mini_pos": self.mini_pos_var.get(),
            "icon_only": bool(self.icon_only_var.get()),
            "reader_hl": self.reader_hl,
            "reader_next": bool(self.reader_next_var.get()),
            "online_translation": bool(self.online_translation_var.get()),
            "hotkeys": dict(self.hotkeys),
            "words_open": bool(getattr(self, "_words_wanted", False)),
            "direct_insert": bool(self.direct_insert_var.get()),
            "learn_phrases": bool(self.learn_phrases_var.get()),
            "read_pause": self.pause_level,
            "dictation_model": self.dictation.model_name,
            "dictation_mixed": bool(self.dictation_mixed_var.get()),
            "llm_enabled": bool(self.llm_enabled_var.get()),
            "llm_rerank": bool(self.llm_rerank_var.get()),
            "start_menu_done": bool(self._start_menu_done),
            "panel_mode": self.panel_mode,
            "reader_pos": list(self.reader_pos) if self.reader_pos else None,
            "note_pos": list(self.note_pos) if self.note_pos else None,
            "comfort": dict(self.comfort),
            "tricky_words": self.tricky_words,
        }

    # ---- hover colour: every button changes a little when the mouse is over it ----
    def _install_hover(self):
        def shade(colour, widget):
            try:
                r, g, b = [v // 257 for v in widget.winfo_rgb(colour)]
            except tk.TclError:
                return None
            if (r * 299 + g * 587 + b * 114) / 1000 < 140:   # dark buttons get lighter, light buttons get darker
                r, g, b = [min(255, int(c + (255 - c) * 0.22)) for c in (r, g, b)]
            else:
                r, g, b = [int(c * 0.9) for c in (r, g, b)]
            return f"#{r:02x}{g:02x}{b:02x}"

        def enter(event):
            w = event.widget
            try:
                if str(w.cget("state")) == "disabled":
                    return
                if not str(w.cget("cursor")):
                    w.config(cursor="hand2")
                base = str(w.cget("bg"))
                new = shade(base, w)
                if new:
                    w._hover_base, w._hover_now = base, new
                    w.config(bg=new)
            except Exception:
                pass

        def leave(event):
            w = event.widget
            try:
                base = getattr(w, "_hover_base", None)
                if base is not None and str(w.cget("bg")) == w._hover_now:  # not changed by the program meanwhile
                    w.config(bg=base)
                w._hover_base = None
            except Exception:
                pass

        for cls in ("Button", "Checkbutton", "Radiobutton"):
            self.root.bind_class(cls, "<Enter>", enter, add="+")
            self.root.bind_class(cls, "<Leave>", leave, add="+")

    # ---- Word Blind in the Windows Start menu ----
    def _toggle_start_menu(self):
        wanted = bool(self.start_menu_var.get())
        if not self._make_start_menu(wanted):
            self.start_menu_var.set(not wanted)
            messagebox.showwarning(self._tr("sec_data"), self._tr("start_menu_failed"), parent=self.root)

    def _make_start_menu(self, wanted):
        frozen = bool(getattr(sys, "frozen", False))
        script = os.path.abspath(sys.argv[0])
        target, args, workdir = _prefs.shortcut_spec(frozen, sys.executable, script)
        icon = sys.executable if frozen else os.path.join(os.path.dirname(script), "app.ico")
        return _prefs.set_start_menu_shortcut(wanted, target, args, workdir, icon)

    def _ensure_start_menu(self):
        """The first time the built program runs, Word Blind is added to the Start menu (it can be removed in Settings)."""
        if sys.platform != "win32" or not getattr(sys, "frozen", False) or self._start_menu_done:
            return
        self._start_menu_done = True
        if self._make_start_menu(True):
            self.start_menu_var.set(True)
        self._save_state_now()

    # ---- local AI model ---------------------------------------------------
    def _llm_folders(self):
        folders = [os.path.join(app_data_dir(), "llm_models")]
        if getattr(sys, "frozen", False):
            folders.append(os.path.join(os.path.dirname(sys.executable), "llm_models"))
        return folders

    def _llm_idle_tick(self):
        try:
            self.llm.unload_if_idle(600)  # gives the memory back after ten minutes without use
        except Exception:
            _swallowed()
        try:
            self.root.after(60000, self._llm_idle_tick)
        except Exception:
            _swallowed()

    def _llm_rerank(self, words, candidates):
        """Called from a worker thread by the word list. None means: leave the list as it is."""
        if not (self.llm_on and self.llm_rerank_on):
            return None
        return self.llm.rerank(words, candidates, self.predictor.language)

    def _llm_status_text(self):
        status = self.llm.status()
        total, free = _llm_engine.system_ram_gb()
        ram = f"{total:.0f}" if total else "?"
        return self._tr("llm_status_" + status, name=self.llm.model_name(), error=(self.llm.last_error or "")[:140],
                        ram=ram)

    def _on_llm_toggled(self):
        self.llm_on = bool(self.llm_enabled_var.get())
        self.llm_rerank_on = bool(self.llm_rerank_var.get())
        if not self.llm_on:
            self.llm.unload()
        self._save_state_now()
        for hook in (self._llm_status_setter, self._grammar_ai_refresh):
            if hook is not None:
                try:
                    hook()
                except Exception:
                    _swallowed()

    def _llm_open_folder(self):
        folder = self._llm_folders()[0]
        try:
            os.makedirs(folder, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception as e:
            messagebox.showwarning(self._tr("sec_llm"), self._tr("data_failed", error=e), parent=self.root)

    def _llm_offer_enable(self):
        """A button of the AI helper was pressed while it is off: offer to turn it on."""
        if not messagebox.askyesno(self._tr("sec_llm"), self._tr("llm_offer_on"), parent=self.root):
            return
        self.llm_enabled_var.set(True)
        self._on_llm_toggled()

    def _llm_offer_download(self):
        if self.llm.status() != "no_model":
            return
        if messagebox.askyesno(self._tr("sec_llm"), self._tr("llm_offer_dl"), parent=self.root):
            self._llm_download(ask_if_present=False)

    def _llm_download(self, ask_if_present=True):
        """One click: fetches the recommended model into the model folder, with a progress window."""
        if NET_STATE["offline_only"]:
            messagebox.showinfo(self._tr("sec_llm"), self._tr("llm_dl_offline"), parent=self.root)
            return
        if self._llm_downloading:
            return
        if ask_if_present and self.llm.model_name() and not messagebox.askyesno(
                self._tr("sec_llm"), self._tr("llm_dl_again"), parent=self.root):
            return
        self._llm_downloading = True
        folder = self._llm_folders()[0]
        setter = self._llm_status_setter
        dark = self._is_dark()
        bg, fg = ("#1E293B", "#F8FAFC") if dark else ("#FFFFFF", "#0F172A")
        win = tk.Toplevel(self.root)
        win.title(self._tr("sec_llm"))
        win.attributes("-topmost", True)
        win.configure(bg=bg, padx=18, pady=14)
        win.geometry(f"420x150+{self.root.winfo_x() + 80}+{self.root.winfo_y() + 120}")
        win.resizable(False, False)
        info = tk.Label(win, text="", font=("Segoe UI", 10), fg=fg, bg=bg, wraplength=380, justify="left")
        info.pack(anchor="w", pady=(0, 10))
        bar = ttk.Progressbar(win, maximum=100, length=380, mode="determinate")
        bar.pack()
        tk.Label(win, text=self._tr("llm_dl_keep_open"), font=("Segoe UI", 8), fg=fg, bg=bg, wraplength=380,
                 justify="left").pack(anchor="w", pady=(10, 0))

        def show(text):
            if setter is not None:
                try:
                    setter(text)
                except Exception:
                    _swallowed()

        def tick():
            if not self._llm_downloading:
                return
            gb = _llm_engine.folder_size_gb(folder)
            text = self._tr("llm_dl_busy", gb=f"{gb:.1f}")
            try:
                info.config(text=text)
                bar["value"] = min(99, gb / _llm_engine.MODEL_GB * 100)
            except tk.TclError:
                pass
            show(text)
            self.root.after(1500, tick)

        def finished(error):
            try:
                win.destroy()
            except tk.TclError:
                _swallowed()
            if error:
                show(self._tr("llm_dl_failed", error=error))
                messagebox.showwarning(self._tr("sec_llm"), self._tr("llm_dl_failed", error=error), parent=self.root)
                return
            self.llm_enabled_var.set(True)
            self._on_llm_toggled()
            show(None)
            messagebox.showinfo(self._tr("sec_llm"), self._tr("llm_dl_done"), parent=self.root)

        def work():
            error = ""
            try:
                _llm_engine.download_model(folder)
            except Exception as e:
                error = str(e)[:140] or "error"
            self._llm_downloading = False
            self.llm.last_error = ""
            self.llm._retry_after = 0.0
            self.ui.call(lambda: finished(error))

        info.config(text=self._tr("llm_dl_busy", gb="0.0"))
        self.root.after(1500, tick)
        threading.Thread(target=work, daemon=True, name="llm-download").start()

    def _llm_check(self):
        """Loads the model now, so the person sees at once whether it works."""
        setter = self._llm_status_setter
        if setter is not None:
            try:
                setter(self._tr("llm_loading"))
            except Exception:
                _swallowed()

        def work():
            self.llm.warm_up()
            if setter is not None:
                self.ui.call(lambda: setter())
        threading.Thread(target=work, daemon=True, name="llm-check").start()

    def _record_corrections(self, source_text, labels, lang_mode):
        lang = "da" if lang_mode == "Dansk" else "en"
        changed = False
        for label in labels:
            pair = parse_correction(label)
            # Pressing Fix again on the same text must not count the same mistake twice
            if pair and (lang, source_text, pair) not in self._counted_corrections:
                self._counted_corrections.add((lang, source_text, pair))
                add_tricky_word(self.tricky_words[lang], pair[1], pair[0])
                changed = True
        if changed:
            self._schedule_autosave()

    # ---- reading comfort ---------------------------------------------
    def _comfort_font_family(self):
        return self.comfort["font"]

    def _register_comfort(self, *widgets):
        keys = ("font", "bg", "fg", "insertbackground", "spacing1", "spacing2", "spacing3")
        for w in widgets:
            if w is None:
                continue
            w._comfort_original = {k: w.cget(k) for k in keys}
            self._comfort_widgets.append(w)
            self._apply_comfort(w)

    def _apply_comfort(self, w):
        original = dict(w._comfort_original)
        size = re.search(r"\s(\d+)\b", str(original["font"]))
        original["font"] = (self.comfort["font"], int(size.group(1)) if size else 10)
        extra = LINE_SPACING[self.comfort["line"]]
        if extra:
            original.update(spacing1=extra // 2, spacing2=extra, spacing3=extra // 2)
        colours = COMFORT_BACKGROUNDS[self.comfort["bg"]]
        if colours:
            original.update(bg=colours[0], fg="#1F2937", insertbackground="#1F2937")
        w.config(**original)

    def _comfort_reader_box(self, box):
        extra = LINE_SPACING[self.comfort["line"]]
        if extra:
            box.config(spacing1=3 + extra // 2, spacing2=6 + extra, spacing3=3 + extra // 2, height=5)
        colours = COMFORT_BACKGROUNDS[self.comfort["bg"]]
        if colours:
            box.config(bg=colours[0], fg="#1F2937")
            box.tag_configure("current", background=colours[1])
            box.tag_configure("next", foreground="#4B5563")
            hl_bg, hl_fg = _prefs.highlight_colours(self.reader_hl, False)
            box.tag_configure("active_word", background=hl_bg, foreground=hl_fg)

    def _comfort_changed(self):
        alive = []
        for w in self._comfort_widgets:
            try:
                if w.winfo_exists():
                    self._apply_comfort(w)
                    alive.append(w)
            except Exception:
                _swallowed()
        self._comfort_widgets = alive
        self._save_state_now()

    # ---- settings cards ----------------------------------------------
    def _build_extra_settings(self, body, card_bg, border, fg, sub_fg):
        """Adds the Reading Comfort and Privacy cards; returns a function that re-translates them."""
        texts = []  # (widget, string key)

        def card(title_key):
            frame = tk.Frame(body, bg=card_bg, highlightbackground=border, highlightthickness=1, padx=12, pady=10)
            frame._key = title_key
            frame.pack(fill="x", pady=(0, 10))
            label(frame, title_key, ("Segoe UI", 11, "bold"), "#0284C7").pack(anchor="w", pady=(0, 6))
            return frame

        def label(parent, key, font=("Segoe UI", 11, "bold"), colour=None):
            w = tk.Label(parent, text=self._tr(key), font=font, fg=colour or fg, bg=card_bg,
                         justify="left", wraplength=465)
            texts.append((w, key))
            return w

        def check(parent, key, variable, command):
            w = tk.Checkbutton(parent, text=self._tr(key), variable=variable, command=command,
                               font=("Segoe UI", 11, "bold"), fg=fg, bg=card_bg, activebackground=card_bg,
                               selectcolor=card_bg, wraplength=440, justify="left")
            texts.append((w, key))
            w.pack(anchor="w", pady=2)

        suggest_card = card("sec_suggest")
        for value in ("follow", "panel"):
            w = tk.Radiobutton(suggest_card, text=self._tr("suggest_" + value), value=value,
                               variable=self.suggest_mode_var, command=self._on_suggest_mode_changed,
                               font=("Segoe UI", 11, "bold"), fg=fg, bg=card_bg, activebackground=card_bg,
                               selectcolor=card_bg, wraplength=440, justify="left")
            texts.append((w, "suggest_" + value))
            w.pack(anchor="w", pady=2)
        label(suggest_card, "suggest_help", ("Segoe UI", 10), sub_fg).pack(anchor="w")
        check(suggest_card, "mini_suggest", self.mini_suggest_var, self._on_mini_changed)
        check(suggest_card, "mini_only", self.mini_only_var, self._on_mini_changed)
        label(suggest_card, "mini_pos_label").pack(anchor="w", pady=(6, 0))
        for value in ("side", "above", "below"):
            w = tk.Radiobutton(suggest_card, text=self._tr("mini_pos_" + value), value=value,
                               variable=self.mini_pos_var, command=self._on_mini_changed,
                               font=("Segoe UI", 11), fg=fg, bg=card_bg, activebackground=card_bg,
                               selectcolor=card_bg, wraplength=440, justify="left")
            texts.append((w, "mini_pos_" + value))
            w.pack(anchor="w", pady=1)
        label(suggest_card, "mini_help", ("Segoe UI", 10), sub_fg).pack(anchor="w")

        bar_card = card("sec_bar")

        def on_icon_only():
            self._save_state_now()
            self._refresh_toolbar_ui()

        check(bar_card, "icon_only", self.icon_only_var, on_icon_only)

        reader_card = card("sec_reader")
        hl_row = tk.Frame(reader_card, bg=card_bg)
        hl_row.pack(fill="x", pady=2)
        label(hl_row, "reader_hl").pack(side="left")
        hl_combo = ttk.Combobox(hl_row, state="readonly", style="Theme.TCombobox", width=15)
        hl_combo.pack(side="right")

        def on_hl(_event=None):
            self.reader_hl = list(_prefs.HIGHLIGHTS)[hl_combo.current()]
            self._save_state_now()

        hl_combo.bind("<<ComboboxSelected>>", on_hl)
        check(reader_card, "reader_next", self.reader_next_var, self._save_state_now)

        data_card = card("sec_data")
        if sys.platform == "win32":
            self.autostart_var.set(_prefs.is_autostart())
            check(data_card, "autostart", self.autostart_var, self._toggle_autostart)
            check(data_card, "start_menu", self.start_menu_var, self._toggle_start_menu)
        data_row = tk.Frame(data_card, bg=card_bg)
        data_row.pack(fill="x", pady=(4, 2))
        for key, command in (("data_open", self._data_open), ("data_export", self._data_export),
                             ("data_import", self._data_import), ("data_reset", self._data_reset)):
            b = tk.Button(data_row, text=self._tr(key), command=command, font=("Segoe UI", 10, "bold"),
                          fg=fg, bg=card_bg, relief="flat", highlightbackground=border,
                          highlightthickness=1, padx=8, cursor="hand2")
            texts.append((b, key))
            b.pack(side="left", padx=(0, 6), pady=2)
        label(data_card, "data_note", ("Segoe UI", 10), sub_fg).pack(anchor="w", pady=(4, 0))

        hk_card = card("sec_hotkeys")
        label(hk_card, "hk_help", ("Segoe UI", 10), sub_fg).pack(anchor="w", pady=(0, 4))
        hk_values = {}

        def hk_refresh():
            for name, widget in hk_values.items():
                try:
                    widget.config(text=_hotkeys.display(self.hotkeys.get(name, "")))
                except tk.TclError:
                    _swallowed()

        for hk_action in _hotkeys.ACTIONS:
            hk_row = tk.Frame(hk_card, bg=card_bg)
            hk_row.pack(fill="x", pady=2)
            hk_name = label(hk_row, "hk_" + hk_action)
            hk_name.config(wraplength=170)
            hk_name.pack(side="left")
            for hk_key, hk_cmd in (("hk_off", lambda a=hk_action: self._hotkey_set(a, "", hk_refresh)),
                                   ("hk_change", lambda a=hk_action: self._hotkey_change(a, hk_refresh))):
                b = tk.Button(hk_row, text=self._tr(hk_key), command=hk_cmd, font=("Segoe UI", 10, "bold"), fg=fg,
                              bg=card_bg, relief="flat", highlightbackground=border, highlightthickness=1, padx=8,
                              cursor="hand2")
                texts.append((b, hk_key))
                b.pack(side="right", padx=(4, 0))
            hk_value = tk.Label(hk_row, text="", font=("Segoe UI", 11, "bold"), fg="#0284C7", bg=card_bg)
            hk_value.pack(side="right", padx=(0, 8))
            hk_values[hk_action] = hk_value
        hk_reset = tk.Button(hk_card, text=self._tr("hk_reset"), command=lambda: self._hotkey_reset(hk_refresh),
                             font=("Segoe UI", 10, "bold"), fg=fg, bg=card_bg, relief="flat",
                             highlightbackground=border, highlightthickness=1, padx=8, cursor="hand2")
        texts.append((hk_reset, "hk_reset"))
        hk_reset.pack(anchor="w", pady=(6, 2))
        hk_refresh()

        order_card = card("sec_order")
        label(order_card, "order_help", ("Segoe UI", 10), sub_fg).pack(anchor="w", pady=(0, 4))
        order_icons = {"read": "▶", "speak": "🎙", "words": "💬", "note": "📝", "menu": "☰"}

        def order_changed(new_order):
            self.tool_order = _prefs.merge_tool_order(new_order)
            self._save_state_now()
            self._refresh_toolbar_ui()

        order_list = _DragOrderList(order_card, self.tool_order,
                                    lambda k: f"{order_icons[k]}  {self._tr('tool_' + k)}", order_changed,
                                    _prefs.move_tool, bg=card_bg, fg=fg, border=border, accent="#0284C7")
        order_list.pack(fill="x")

        def order_reset():
            self.tool_order = list(_prefs.TOOL_KEYS)
            self._save_state_now()
            self._refresh_toolbar_ui()
            order_list.set_order(self.tool_order)

        order_reset_btn = tk.Button(order_card, text=self._tr("order_reset"), command=order_reset,
                                    font=("Segoe UI", 10, "bold"), fg=fg, bg=card_bg, relief="flat",
                                    highlightbackground=border, highlightthickness=1, padx=8, cursor="hand2")
        texts.append((order_reset_btn, "order_reset"))
        order_reset_btn.pack(anchor="w", pady=(6, 2))

        tab_card = card("sec_tab_order")
        label(tab_card, "tab_order_help", ("Segoe UI", 10), sub_fg).pack(anchor="w", pady=(0, 4))
        tab_names = {"note": "note_tab", "todo": "todo_tab", "grammar": "grammar_tab", "dict": "dict_tab"}

        def tab_changed(new_order):
            self.tab_order = _prefs.merge_tab_order(new_order)
            self._save_state_now()
            self._apply_tab_order()

        tab_list = _DragOrderList(tab_card, self.tab_order, lambda k: self._tr(tab_names[k]), tab_changed,
                                  _prefs.move_tab, bg=card_bg, fg=fg, border=border, accent="#0284C7")
        tab_list.pack(fill="x")

        def tab_reset():
            self.tab_order = list(_prefs.TAB_KEYS)
            self._save_state_now()
            self._apply_tab_order()
            tab_list.set_order(self.tab_order)

        tab_reset_btn = tk.Button(tab_card, text=self._tr("order_reset"), command=tab_reset,
                                  font=("Segoe UI", 10, "bold"), fg=fg, bg=card_bg, relief="flat",
                                  highlightbackground=border, highlightthickness=1, padx=8, cursor="hand2")
        texts.append((tab_reset_btn, "order_reset"))
        tab_reset_btn.pack(anchor="w", pady=(6, 2))

        comfort_card = card("sec_comfort")
        installed = set(tkfont.families(self.root))
        fonts = [f for f in COMFORT_FONTS if f in installed or f == "Verdana"]
        options = {
            "font": fonts,
            "letter": list(LETTER_SPACING),
            "line": list(LINE_SPACING),
            "bg": list(COMFORT_BACKGROUNDS),
        }
        combos = {}
        for key in ("font", "letter", "line", "bg"):
            row = tk.Frame(comfort_card, bg=card_bg)
            row.pack(fill="x", pady=2)
            label(row, "comfort_" + key).pack(side="left")
            combo = ttk.Combobox(row, state="readonly", style="Theme.TCombobox", width=15)
            combo.pack(side="right")
            combos[key] = combo
        sample = tk.Text(comfort_card, height=2, width=40, wrap="word", relief="solid", bd=1,
                         padx=8, pady=6, font=("Verdana", 11), bg="#FFFFFF", fg="#1F2937")
        sample.pack(fill="x", pady=(6, 0))
        self._register_comfort(sample)

        def show_sample():
            words = self._tr("comfort_sample").split()
            gap = "  " if self.comfort["letter"] != "normal" else " "
            sample.config(state="normal")
            sample.delete("1.0", tk.END)
            sample.insert("1.0", gap.join(space_letters(w, self.comfort["letter"]) for w in words))
            sample.config(state="disabled")

        def fill_combos():
            for key, combo in combos.items():
                names = options[key] if key == "font" else [self._tr("opt_" + v) for v in options[key]]
                combo.config(values=names)
                current = self.comfort[key]
                combo.set(names[options[key].index(current)] if current in options[key] else names[0])

        def on_pick(key):
            self.comfort[key] = options[key][combos[key].current()]
            self._comfort_changed()
            show_sample()

        for key, combo in combos.items():
            combo.bind("<<ComboboxSelected>>", lambda e, k=key: on_pick(k))

        llm_card = card("sec_llm")
        check(llm_card, "llm_enable", self.llm_enabled_var, self._on_llm_toggled)
        check(llm_card, "llm_rerank", self.llm_rerank_var, self._on_llm_toggled)
        llm_status = tk.Label(llm_card, text="", font=("Segoe UI", 10, "bold"), fg="#0284C7", bg=card_bg,
                              justify="left", wraplength=465)
        llm_status.pack(anchor="w", pady=(2, 2))

        def set_llm_status(text=None):
            try:
                llm_status.config(text=text or self._llm_status_text())
            except tk.TclError:
                self._llm_status_setter = None

        self._llm_status_setter = set_llm_status
        label(llm_card, "llm_help", ("Segoe UI", 10), sub_fg).pack(anchor="w")
        llm_row = tk.Frame(llm_card, bg=card_bg)
        llm_row.pack(fill="x", pady=(4, 2))
        for key, command in (("llm_download", self._llm_download), ("llm_open_folder", self._llm_open_folder),
                             ("llm_check", self._llm_check)):
            b = tk.Button(llm_row, text=self._tr(key), command=command, font=("Segoe UI", 10, "bold"), fg=fg,
                          bg=card_bg, relief="flat", highlightbackground=border, highlightthickness=1, padx=8,
                          cursor="hand2")
            texts.append((b, key))
            b.pack(side="left", padx=(0, 6), pady=2)

        privacy_card = card("sec_privacy")
        label(privacy_card, "privacy_notice", ("Segoe UI", 10)).pack(anchor="w", pady=(0, 4))

        def on_offline():
            NET_STATE["offline_only"] = bool(self.offline_only_var.get())
            self.tts.stop()
            self._close_reader_banner()
            self._set_read_button_state(False)
            self._save_state_now()

        check(privacy_card, "online_voices", self.online_voices_var, self._on_online_voices_toggled)
        check(privacy_card, "offline_only", self.offline_only_var, on_offline)
        check(privacy_card, "online_translation", self.online_translation_var, self._on_translation_toggled)
        label(privacy_card, "offline_effect", ("Segoe UI", 10), sub_fg).pack(anchor="w")
        check(privacy_card, "confuse_setting", self.confuse_help_var, self._save_state_now)

        typing_card = card("sec_typing")
        check(typing_card, "direct_insert", self.direct_insert_var, self._save_state_now)
        check(typing_card, "learn_phrases", self.learn_phrases_var, self._on_learn_phrases_toggled)
        clear_btn = tk.Button(typing_card, text=self._tr("clear_phrases"), command=self._clear_phrases,
                              font=("Segoe UI", 10, "bold"), fg=fg, bg=card_bg, relief="flat",
                              highlightbackground=border, highlightthickness=1, padx=8, cursor="hand2")
        texts.append((clear_btn, "clear_phrases"))
        clear_btn.pack(anchor="w", pady=2)
        label(typing_card, "wildcard_help", ("Segoe UI", 10), sub_fg).pack(anchor="w", pady=(4, 6))
        pause_row = tk.Frame(typing_card, bg=card_bg)
        pause_row.pack(fill="x", pady=2)
        label(pause_row, "pause_label").pack(side="left")
        pause_combo = ttk.Combobox(pause_row, state="readonly", style="Theme.TCombobox", width=15)
        pause_combo.pack(side="right")
        pause_combo.bind("<<ComboboxSelected>>", lambda e: self.set_pause_level(list(PAUSE_LEVELS)[pause_combo.current()]))

        def fill_pause():
            names = [self._tr("pause_" + k) for k in PAUSE_LEVELS]
            pause_combo.config(values=names)
            pause_combo.set(names[list(PAUSE_LEVELS).index(self.pause_level)])

        panel_row = tk.Frame(typing_card, bg=card_bg)
        panel_row.pack(fill="x", pady=2)
        label(panel_row, "panel_mode_label").pack(side="left")
        panel_combo = ttk.Combobox(panel_row, state="readonly", style="Theme.TCombobox", width=26)
        panel_combo.pack(side="right")
        panel_combo.bind("<<ComboboxSelected>>", lambda e: self.set_panel_mode(PANEL_MODES[panel_combo.current()]))
        model_row = tk.Frame(typing_card, bg=card_bg)
        model_row.pack(fill="x", pady=2)
        label(model_row, "dict_model_label").pack(side="left")
        model_combo = ttk.Combobox(model_row, state="readonly", style="Theme.TCombobox", width=34)
        model_combo.pack(side="right")
        check(typing_card, "dictation_mixed", self.dictation_mixed_var, self._on_dictation_mixed)

        def fill_more():
            panel_combo.config(values=[self._tr("panel_" + k) for k in PANEL_MODES])
            panel_combo.set(self._tr("panel_" + self.panel_mode))
            model_combo.config(values=[self._tr("model_" + k) for k in DICTATION_MODELS])
            model_combo.set(self._tr("model_" + self.dictation.model_name))

        def on_model(_event=None):
            if self.set_dictation_model(DICTATION_MODELS[model_combo.current()]) is False:
                fill_more()  # declined: show the model that is still in use
        model_combo.bind("<<ComboboxSelected>>", on_model)

        def refresh():
            for widget, key in texts:
                widget.config(text=self._tr(key))
            fill_combos()
            fill_pause()
            fill_more()
            show_sample()
            order_list.set_order(self.tool_order)
            tab_list.set_order(self.tab_order)
            hl_combo.config(values=[self._tr("hl_" + k) for k in _prefs.HIGHLIGHTS])
            hl_combo.set(self._tr("hl_" + self.reader_hl))
            set_llm_status()

        refresh()
        return refresh

    # ---- the "make it yours" page of the first-start wizard ---------------------
    def _wizard_customise_step(self, parent, wiz, c):
        """The most useful options on one page, so a new person can set everything up on the spot."""
        font_small = ("Segoe UI", 9)
        tk.Label(parent, text=self._tr("setup_custom_title"), font=("Segoe UI", 15, "bold"), fg=c["main"],
                 bg=c["bg"]).pack(pady=(2, 2))
        tk.Label(parent, text=self._tr("setup_custom_sub"), font=("Segoe UI", 9), fg=c["sub"], bg=c["bg"],
                 wraplength=560, justify="center").pack(pady=(0, 8))
        box = tk.Frame(parent, bg=c["panel"], highlightbackground=c["border"], highlightthickness=1, padx=14, pady=10)
        box.pack(fill="both", expand=True)

        def check(key, var, command):
            tk.Checkbutton(box, text=self._tr(key), variable=var, command=command, font=font_small,
                           fg=c["label"], bg=c["panel"], activebackground=c["panel"], selectcolor=c["panel"],
                           wraplength=540, justify="left", anchor="w").pack(fill="x", anchor="w", pady=1)

        def row(key, widget_factory):
            line = tk.Frame(box, bg=c["panel"])
            line.pack(fill="x", pady=2)
            tk.Label(line, text=self._tr(key), font=font_small, fg=c["label"], bg=c["panel"],
                     wraplength=380, justify="left").pack(side="left")
            widget = widget_factory(line)
            widget.pack(side="left", padx=(10, 0))
            return widget

        # panels: with the toolbar or free
        panel_var = tk.StringVar(value=self.panel_mode)

        def on_panel():
            self.set_panel_mode(panel_var.get())
            self._save_state_now()

        tk.Label(box, text=self._tr("panel_heading"), font=("Segoe UI", 9, "bold"), fg=c["main"], bg=c["panel"],
                 wraplength=540, justify="left", anchor="w").pack(fill="x", anchor="w", pady=(0, 2))
        for value in PANEL_MODES:
            tk.Radiobutton(box, text=self._tr("panel_" + value + "_long"), value=value, variable=panel_var,
                           command=on_panel, font=font_small, fg=c["label"], bg=c["panel"],
                           activebackground=c["panel"], selectcolor=c["panel"], wraplength=520, justify="left",
                           anchor="w").pack(fill="x", anchor="w", pady=1)
        tk.Frame(box, bg=c["border"], height=1).pack(fill="x", pady=6)

        def on_icons():
            self._save_state_now()
            self._refresh_toolbar_ui()

        check("icon_only", self.icon_only_var, on_icons)
        check("mini_suggest", self.mini_suggest_var, self._on_mini_changed)
        check("reader_next", self.reader_next_var, self._save_state_now)
        check("dictation_mixed", self.dictation_mixed_var, self._on_dictation_mixed)
        if sys.platform == "win32":
            self.autostart_var.set(_prefs.is_autostart())
            check("autostart", self.autostart_var, self._toggle_autostart)

        # colour of the word being read
        names = [self._tr("hl_" + k) for k in _prefs.HIGHLIGHTS]
        hl = row("reader_hl", lambda p: ttk.Combobox(p, state="readonly", values=names, width=14))
        hl.set(self._tr("hl_" + self.reader_hl))

        def on_hl(_e=None):
            self.reader_hl = list(_prefs.HIGHLIGHTS)[hl.current()]
            self._save_state_now()

        hl.bind("<<ComboboxSelected>>", on_hl)

        # reading font
        installed = set(tkfont.families(self.root))
        fonts = [f for f in COMFORT_FONTS if f in installed or f == "Verdana"]
        fc = row("setup_font", lambda p: ttk.Combobox(p, state="readonly", values=fonts, width=14))
        fc.set(self.comfort["font"] if self.comfort["font"] in fonts else fonts[0])

        def on_font(_e=None):
            self.comfort["font"] = fonts[fc.current()]
            self._comfort_changed()

        fc.bind("<<ComboboxSelected>>", on_font)

        def open_all():
            self.open_settings_popup()

        tk.Button(box, text=self._tr("setup_open_all"), command=open_all, font=("Segoe UI", 9, "bold"),
                  fg="#FFFFFF", bg="#0284C7", activebackground="#0369A1", activeforeground="#FFFFFF", relief="flat",
                  padx=14, pady=6, cursor="hand2").pack(anchor="w", pady=(10, 0))

    # ---- start-up and the settings file ---------------------------------------
    def _toggle_autostart(self):
        wanted = bool(self.autostart_var.get())
        command = _prefs.startup_command(bool(getattr(sys, "frozen", False)), sys.executable,
                                         os.path.abspath(sys.argv[0]))
        if not _prefs.set_autostart(wanted, command):
            self.autostart_var.set(not wanted)
            messagebox.showwarning(self._tr("sec_data"), self._tr("autostart_failed"), parent=self.root)

    def _data_open(self):
        try:
            _prefs.open_folder(os.path.dirname(os.path.abspath(self.data_file_path)))
        except Exception as err:
            messagebox.showwarning(self._tr("sec_data"), self._tr("data_failed", error=err), parent=self.root)

    def _data_export(self):
        self._save_state_now()
        target = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
                                              initialfile="dyslexia_assistant_settings.json",
                                              filetypes=[("JSON", "*.json")])
        if not target:
            return
        try:
            shutil.copy2(self.data_file_path, target)
            messagebox.showinfo(self._tr("sec_data"), self._tr("data_export_done", path=target), parent=self.root)
        except Exception as err:
            messagebox.showwarning(self._tr("sec_data"), self._tr("data_failed", error=err), parent=self.root)

    def _data_import(self):
        source = filedialog.askopenfilename(parent=self.root, filetypes=[("JSON", "*.json")])
        if not source:
            return
        try:
            _prefs.read_settings_file(source)
        except (ValueError, OSError):
            messagebox.showwarning(self._tr("sec_data"), self._tr("data_import_bad"), parent=self.root)
            return
        if not messagebox.askyesno(self._tr("sec_data"), self._tr("data_import_ask"), parent=self.root):
            return
        try:
            _prefs.keep_copy(self.data_file_path)
            shutil.copy2(source, self.data_file_path)
            self._settings_frozen = True  # the running program must not write its old settings over the new file
            messagebox.showinfo(self._tr("sec_data"), self._tr("data_import_done"), parent=self.root)
        except Exception as err:
            messagebox.showwarning(self._tr("sec_data"), self._tr("data_failed", error=err), parent=self.root)

    def _data_reset(self):
        if not messagebox.askyesno(self._tr("sec_data"), self._tr("data_reset_ask"), parent=self.root,
                                   icon="warning"):
            return
        try:
            _prefs.reset_file(self.data_file_path)
            self._settings_frozen = True
            messagebox.showinfo(self._tr("sec_data"), self._tr("data_reset_done"), parent=self.root)
        except Exception as err:
            messagebox.showwarning(self._tr("sec_data"), self._tr("data_failed", error=err), parent=self.root)

    # ---- confusable words --------------------------------------------
    def _say(self, text, lang):
        if not self._is_system_off_without_function():
            self.tts.speak(text, language=lang)

    def _suggest_confusable_help(self, word, lang):
        """Called after a word suggestion is chosen. Waits two minutes before repeating a group."""
        hit = find_confusable(word, lang)
        if not hit or not self.confuse_help_var.get() or self._is_system_off_without_function():
            return
        key = (lang, hit[0])
        if time.monotonic() - self._confuse_shown_at.get(key, -1000.0) < 120:
            return
        self._confuse_shown_at[key] = time.monotonic()
        self._show_confusable(lang, hit[0])

    def _show_confusable(self, lang, index):
        self._close_confusable()
        dark = self._is_dark()
        bg, fg, sub = ("#1E293B", "#F8FAFC", "#CBD5E1") if dark else ("#FFFFFF", "#0F172A", "#475569")
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        if sys.platform == "win32":  # do not take the cursor away from the document being typed in
            try:
                win.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
                style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
                ctypes.windll.user32.SetWindowLongW(hwnd, -20, style | 0x08000000)
            except Exception:
                _swallowed()
        self._confuse_win = win
        wrap = tk.Frame(win, bg=bg, highlightbackground="#F59E0B", highlightthickness=2, padx=12, pady=8)
        wrap.pack(fill="both", expand=True)
        top = tk.Frame(wrap, bg=bg)
        top.pack(fill="x")
        tk.Label(top, text="⇄  " + self._tr("confuse_title"), font=("Segoe UI", 10, "bold"),
                 fg="#D97706", bg=bg).pack(side="left")
        tk.Button(top, text="✕", command=self._close_confusable, relief="flat", bg=bg, fg=fg,
                  cursor="hand2").pack(side="right")
        for word, example in CONFUSABLES[lang][index]:
            row = tk.Frame(wrap, bg=bg)
            row.pack(fill="x", pady=4)
            tk.Button(row, text="▶", width=3, relief="flat", bg="#D1FAE5", fg="#065F46", cursor="hand2",
                      command=lambda w=word, x=example: self._say(f"{w}. {x}", lang)).pack(side="left", padx=(0, 8))
            col = tk.Frame(row, bg=bg)
            col.pack(side="left", fill="x")
            tk.Label(col, text=word, font=(self._comfort_font_family(), 13, "bold"), fg=fg, bg=bg).pack(anchor="w")
            tk.Label(col, text=example, font=(self._comfort_font_family(), 9), fg=sub, bg=bg,
                     wraplength=270, justify="left").pack(anchor="w")
        win.geometry(f"+{self.root.winfo_x() + 380}+{self.root.winfo_y() + 120}")
        win.after(30000, lambda w=win: self._close_confusable(w))

    def _close_confusable(self, only=None):
        win = self._confuse_win
        if win is None or (only is not None and only is not win):
            return
        self._confuse_win = None
        try:
            win.destroy()
        except Exception:
            _swallowed()

    def _render_confusable_buttons(self, row, lang, indexes):
        for child in row.winfo_children():
            child.destroy()
        if not self.confuse_help_var.get():
            indexes = []
        for i in indexes:
            words = " / ".join(w for w, _ in CONFUSABLES[lang][i])
            tk.Button(row, text="⇄ " + words, font=("Segoe UI", 8, "bold"), bg="#FEF3C7", fg="#92400E",
                      relief="flat", padx=6, cursor="hand2",
                      command=lambda n=i: self._show_confusable(lang, n)).pack(side="left", padx=(0, 4), pady=2)
        if not indexes:
            row.config(height=1)

    # ---- listen-and-spell game ---------------------------------------
    def open_practice_game(self):
        if self._practice_win is not None and self._practice_win.winfo_exists():
            self._practice_win.lift()
            return
        if self.words_popup is not None:  # suggestions would give the answers away
            try:
                self._close_words_popup_keep()
            except Exception:
                _swallowed()
            self.words_popup = None
        lang = "da" if self.language_var.get() == "da" else "en"
        store = self.tricky_words[lang]
        dark = self._is_dark()
        bg, fg = ("#1E293B", "#F8FAFC") if dark else ("#FFFFFF", "#0F172A")
        colours = COMFORT_BACKGROUNDS[self.comfort["bg"]]
        if colours:
            bg, fg = colours[0], "#1F2937"
        family = self._comfort_font_family()

        win = tk.Toplevel(self.root)
        win.title(self._tr("practice_title"))
        win.attributes("-topmost", True)
        win.configure(bg=bg, padx=16, pady=12)
        win.geometry(f"430x580+{self.root.winfo_x() + 60}+{self.root.winfo_y() + 100}")
        win.minsize(430, 480)
        self._practice_win = win
        state = {"round": [], "n": 0, "score": 0, "answered": False}

        def button(parent, key, command, colour="#E0F2FE", text_colour="#0369A1"):
            return tk.Button(parent, text=self._tr(key), command=command, font=("Segoe UI", 9, "bold"),
                             bg=colour, fg=text_colour, relief="flat", padx=10, pady=4, cursor="hand2")

        tk.Label(win, text="🎯 " + self._tr("practice_title"), font=(family, 14, "bold"), fg=fg, bg=bg).pack()
        progress = tk.Label(win, text="", font=(family, 10), fg=fg, bg=bg)
        progress.pack(pady=(2, 6))
        tools = tk.Frame(win, bg=bg)
        tools.pack()
        entry = tk.Entry(win, font=(family, 18), justify="center", width=18)
        entry.pack(pady=8, ipady=4)
        feedback = tk.Label(win, text="", font=(family, 12), fg=fg, bg=bg, wraplength=390, justify="center")
        feedback.pack(pady=4)
        actions = tk.Frame(win, bg=bg)
        actions.pack(pady=4)

        def current():
            return state["round"][state["n"]] if state["n"] < len(state["round"]) else None

        def shown(word):
            return space_letters(word, self.comfort["letter"])

        def hear():
            word = current()
            if not word:
                return
            hit = find_confusable(word, lang)
            if hit:  # words that sound alike need their sentence to be spellable
                example = dict(hit[1])[word]
                self._say(f"{word}. {example}", lang)
            else:
                self._say(word, lang)

        def peek():
            word = current()
            if word:
                feedback.config(text=shown(word))
                win.after(1500, lambda: feedback.winfo_exists() and not state["answered"]
                          and feedback.config(text=""))

        def hint():
            word = current()
            if word:
                feedback.config(text=self._tr("practice_hint_fmt", first=word[0], length=len(word)))

        def ask():
            state["answered"] = False
            entry.config(state="normal")
            entry.delete(0, tk.END)
            feedback.config(text="")
            check_btn.config(text=self._tr("practice_check"))
            progress.config(text=self._tr("practice_progress", n=state["n"] + 1,
                                          total=len(state["round"]), score=state["score"]))
            entry.focus_set()
            hear()

        def start():
            state.update(round=pick_round(store), n=0, score=0)
            rebuild_list()
            if state["round"]:
                ask()
            else:
                progress.config(text="")
                feedback.config(text=self._tr("practice_empty"))

        def check(event=None):
            word = current()
            if not word:
                return
            if state["answered"]:
                state["n"] += 1
                if current():
                    ask()
                else:
                    done = self._tr("practice_done", score=state["score"], total=len(state["round"]))
                    progress.config(text="")
                    feedback.config(text="🏆 " + done)
                    self._say(done, lang)
                    rebuild_list()
                return
            if not entry.get().strip():
                return
            ok = score_answer(store, word, entry.get())
            state["answered"] = True
            if ok:
                state["score"] += 1
                feedback.config(text=self._tr("practice_right"))
            else:
                parts = _syllable_splitter.split_text(word, lang=lang)
                feedback.config(text=self._tr("practice_wrong", word=shown(word)) + f"\n({parts})")
                self._say(word, lang)
            check_btn.config(text=self._tr("practice_next"))
            self._save_state_now()
            rebuild_list()

        for key, command in (("practice_hear", hear), ("practice_peek", peek), ("practice_hint", hint)):
            button(tools, key, command).pack(side="left", padx=3)
        check_btn = button(actions, "practice_check", check, "#059669", "#FFFFFF")
        check_btn.pack(side="left", padx=3)
        button(actions, "practice_start", start, "#FEF3C7", "#92400E").pack(side="left", padx=3)
        entry.bind("<Return>", check)

        tk.Label(win, text=self._tr("practice_list"), font=("Segoe UI", 8, "bold"), fg=fg, bg=bg).pack(
            anchor="w", pady=(10, 2))
        reveal = tk.BooleanVar(value=False)
        tk.Checkbutton(win, text=self._tr("practice_show"), variable=reveal, command=lambda: rebuild_list(),
                       font=("Segoe UI", 8), fg=fg, bg=bg, activebackground=bg, selectcolor=bg).pack(anchor="w")
        add_row = tk.Frame(win, bg=bg)
        add_row.pack(fill="x")
        add_entry = tk.Entry(add_row, font=(family, 10))
        add_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        sugg_row = tk.Frame(win, bg=bg)
        sugg_row.pack(fill="x")

        def show_suggestions(event=None):
            """Word recommendations while a new tricky word is typed (not while a round is answered)."""
            for child in sugg_row.winfo_children():
                child.destroy()
            prefix = add_entry.get().strip().lower()
            if len(prefix) < 2 or " " in prefix:
                return
            try:
                found = [w for w in self.predictor.predict(prefix, limit=12) if w.lower() != prefix][:5]
            except Exception:
                found = []
            for w in found:
                tk.Button(sugg_row, text=w, font=("Segoe UI", 9), bg="#E0F2FE", fg="#0369A1", relief="flat",
                          padx=6, pady=1, cursor="hand2", command=lambda w=w: pick_suggestion(w)).pack(
                    side="left", padx=2, pady=2)

        def pick_suggestion(word):
            add_entry.delete(0, tk.END)
            add_entry.insert(0, word)
            show_suggestions()
            add_entry.focus_set()

        add_entry.bind("<KeyRelease>", show_suggestions)
        listbox = tk.Listbox(win, height=6, font=(family, 10), activestyle="none", exportselection=False)

        def rebuild_list():
            listbox.delete(0, tk.END)
            state["listed"] = sorted(store, key=lambda w: (-store[w]["count"], w))
            # The words are hidden (first letter and length only), so the list cannot give the answers away.
            # They can be shown when no round is running.
            show = bool(reveal.get()) and current() is None
            for w in state["listed"]:
                star = "⭐ " if store[w]["streak"] >= 3 else ""
                name = w if show else w[0] + "•" * (len(w) - 1)
                listbox.insert(tk.END, f"{star}{name}  ({store[w]['count']}×)")

        def add(event=None):
            word = add_entry.get().strip().lower()
            if word and " " not in word:
                add_tricky_word(store, word)
                add_entry.delete(0, tk.END)
                show_suggestions()
                self._save_state_now()
                rebuild_list()

        def remove(event=None):
            picked = listbox.curselection()
            if not picked:
                feedback.config(text=self._tr("practice_pick_first"))
                return
            word = state["listed"][picked[0]]
            store.pop(word, None)
            state["round"] = []
            entry.delete(0, tk.END)
            check_btn.config(text=self._tr("practice_check"))
            progress.config(text="")
            feedback.config(text=self._tr("practice_deleted", word=word))
            self._save_state_now()
            rebuild_list()
            if state["listed"]:  # keep a word picked, so several can be deleted in a row
                listbox.selection_set(min(picked[0], len(state["listed"]) - 1))

        button(add_row, "add_btn", add).pack(side="right")
        add_entry.bind("<Return>", add)
        # The delete row is placed at the bottom first, so it is never pushed out of the window
        delete_row = tk.Frame(win, bg=bg)
        delete_row.pack(side="bottom", fill="x", pady=(4, 0))
        button(delete_row, "practice_delete", remove, "#FEE2E2", "#B91C1C").pack(side="right")
        tk.Label(delete_row, text=self._tr("practice_delete_hint"), font=("Segoe UI", 8), fg=fg, bg=bg).pack(
            side="left")
        listbox.pack(fill="both", expand=True, pady=4)
        listbox.bind("<Delete>", remove)
        rebuild_list()
        if not store:
            feedback.config(text=self._tr("practice_empty"))


# =====================================================================
# 5. FLOATING WINDOWS 11 TOOLBAR UI (CUSTOM MINI MODE + EN/DA MODES)
# =====================================================================
class DyslexiaFloatingApp(LearningComfortMixin):
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Word Blind")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        self.transparent_key = "#010203"
        self.root.configure(bg=self.transparent_key)
        try:
            self.root.wm_attributes("-transparentcolor", self.transparent_key)
        except Exception:
            self.root.configure(bg="#1E293B")

        # Worker threads hand their results to the window through this queue (Tk is not thread safe)
        self.ui = UiQueue(self.root)
        self.root.report_callback_exception = lambda *exc: LOG.error("A window callback failed", exc_info=exc)

        self.tts = NaturalEnglishTTSEngine()
        self.dictation = HandyDictationEngine()
        self.dictation.word_known = lambda lang, word: self.predictor._known_word(lang, word)
        self.predictor = DyslexiaWordPredictor()
        self.languagetool_url = "https://api.languagetool.org/v2/check"

        self.active_drawer = None
        self.words_popup = None
        self.menu_popup = None
        self.settings_popup = None
        self.notepad_text = None
        self.note_dictate_btn = None
        self._dictate_target_notepad = False
        self.mini_mode = False
        self.drag_x = 0
        self.drag_y = 0
        self.hotkeys = dict(_hotkeys.DEFAULTS)
        self._hotkey_handles = []
        self.push_to_talk_key = self.hotkeys["speak"]
        self.status_var = tk.StringVar(value="")

        # Mode & custom mini mode state
        self.language_var = tk.StringVar(value="en")
        self.dark_mode_var = tk.BooleanVar(value=False)
        self.math_mode_var = tk.BooleanVar(value=False)
        self.speak_suggestions_var = tk.BooleanVar(value=True)
        self.space_on_word_var = tk.BooleanVar(value=True)
        self.custom_mini_enabled_var = tk.BooleanVar(value=True)
        self.system_without_function_var = tk.BooleanVar(value=False)
        self.mini_show_brand_var = tk.BooleanVar(value=True)
        self.mini_logo_only_var = tk.BooleanVar(value=False)
        self.theme_follow_var = tk.BooleanVar(value=True)
        self.mini_show_close_var = tk.BooleanVar(value=True)
        self.tool_order = list(_prefs.TOOL_KEYS)
        self.tab_order = list(_prefs.TAB_KEYS)
        self._notes_tabs = None
        self._notes_tab_frames = {}
        self.mini_tool_vars = {
            "read": tk.BooleanVar(value=True),
            "speak": tk.BooleanVar(value=False),
            "words": tk.BooleanVar(value=True),
            "note": tk.BooleanVar(value=False),
            "menu": tk.BooleanVar(value=False),
        }

        # Timer state supporting hours, minutes, and seconds (HH:MM:SS)
        self.timer_total_seconds = 25 * 60
        self.timer_remaining = 25 * 60
        self.timer_running = False
        self.timer_after_id = None
        self.timer_display_var = tk.StringVar(value=self._format_timer(self.timer_remaining))
        self.timer_btn_text_var = tk.StringVar(value=self._tr("start_btn"))
        self.todo_items = []
        self.saved_note_content = ""
        self.custom_vocab_words = []
        self._save_timer_id = None
        self.setup_completed = False
        app_base_dir = app_data_dir()
        self.data_file_path = os.path.join(app_base_dir, "dyslexia_assistant_copy_data.json")
        # First start of the copy: bring over the original's settings, notes and to-dos
        original_data = os.path.join(app_base_dir, "dyslexia_assistant_data.json")
        if not os.path.exists(self.data_file_path) and os.path.exists(original_data):
            try:
                shutil.copyfile(original_data, self.data_file_path)
            except OSError as e:
                print("Could not copy original settings:", e)

        # Green word-by-word reading marker tracking state
        self.active_read_widget = None
        self.active_read_text = ""
        self.reader_banner_popup = None
        self.reader_banner_text = None
        self.reader_banner_syllable_mode = False
        self.tts.on_word_progress = self._on_tts_word_progress
        self.tts.on_new_text = self._on_new_reading
        self.reader_font_size = 14
        self._reader = None

        self._init_extras()
        self._load_saved_state()
        if self.theme_follow_var.get():  # the computer's light or dark mode is the start theme
            _sys_dark = self._system_is_dark()
            if _sys_dark is not None:
                self.dark_mode_var.set(_sys_dark)
        self.root._is_dark_mode = bool(self.dark_mode_var.get())
        apply_app_icon(self.root, self.dark_mode_var.get())
        self._apply_language_mode(self.language_var.get(), save=False, speak_notice=False)
        self.root.after(2500, self.tts.warm_up)
        self.root.after(1500, self._words_keep_on)
        self.root.after(4000, self._theme_follow_tick)

        screen_w = self.root.winfo_screenwidth()
        start_x = (screen_w - 530) // 2
        self.root.geometry(f"+{start_x}+60")

        self._build_ui()
        self._init_engines_async()
        self._register_global_hotkeys()
        self.root.after(400, show_in_taskbar, self.root)

        if not self.setup_completed:
            self.root.withdraw()
            self.root.after(120, lambda: self.open_start_setup(is_first_launch=True))
        else:
            self.root.after(900, self._sync_suggest_popup)

    def _tr(self, key, **kwargs):
        lang = self.language_var.get() if hasattr(self, "language_var") else "en"
        table = UI_STRINGS.get(lang) or UI_STRINGS["en"]
        template = table.get(key) or UI_STRINGS["en"].get(key) or key
        try:
            return template.format(**kwargs) if kwargs else template
        except Exception:
            return template

    def _is_system_off_without_function(self):
        return bool(self.system_without_function_var.get()) if hasattr(self, "system_without_function_var") else False

    def _set_system_without_function(self, disabled_no_fn, save=True, speak_notice=False):
        off_mode = bool(disabled_no_fn)
        self.system_without_function_var.set(off_mode)
        if off_mode:
            # Turn off active system functions while keeping the toolbar menu & file export available
            self.tts.stop()
            self._close_reader_banner()
            if self.dictation.is_recording:
                try:
                    self.dictation.stop_and_transcribe(lambda _txt: None)
                except Exception:
                    _swallowed()
                self._set_speak_button_state(False)
            if self.words_popup is not None:
                try:
                    self._close_words_popup_keep()
                except Exception:
                    _swallowed()
                self.words_popup = None
        if save:
            self._save_state_now()
        self._refresh_toolbar_ui()
        if not off_mode:
            self._sync_suggest_popup()
        if speak_notice and not off_mode:
            self.tts.speak(self._tr("system_on_notice"))

    def _apply_language_mode(self, lang_code, save=True, speak_notice=False):
        code = "da" if lang_code == "da" else "en"
        self.language_var.set(code)
        self.tts.language = code
        self.dictation.language = code
        self.predictor.language = code
        if hasattr(self, "timer_btn_text_var") and not self.timer_running:
            self.timer_btn_text_var.set(self._tr("start_btn"))
        if self.words_popup is not None and self.words_popup.win.winfo_exists():
            self.words_popup.refresh_suggestions()
        if save:
            self._save_state_now()
        if speak_notice:
            self.tts.speak(self._tr("lang_switched"))

    def _system_is_dark(self):
        """True when Windows is set to dark mode for apps, False for light, None when it cannot be read."""
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
                return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
        except Exception:
            return None

    def _follow_system_theme(self):
        """Switches to the computer's light or dark mode when that is chosen. True when the theme changed."""
        if not self.theme_follow_var.get():
            return False
        dark = self._system_is_dark()
        if dark is None or dark == bool(self.dark_mode_var.get()):
            return False
        self._apply_theme_mode(dark, save=True)
        return True

    def _theme_follow_tick(self):
        try:
            self._follow_system_theme()
        except Exception:
            _swallowed()
        try:
            self.root.after(4000, self._theme_follow_tick)
        except Exception:
            _swallowed()

    def _apply_theme_mode(self, use_dark, save=True, speak_notice=False):
        self.dark_mode_var.set(bool(use_dark))
        self.root._is_dark_mode = bool(use_dark)
        apply_app_icon(self.root, bool(use_dark))
        if save:
            self._save_state_now()
        was_open = self.words_popup is not None
        if was_open:
            try:
                self._close_words_popup_keep()
            except Exception:
                _swallowed()
            self.words_popup = None
        self._refresh_toolbar_ui()
        if was_open:
            self._sync_suggest_popup(reopen=True)
        if speak_notice:
            self.tts.speak(self._tr("theme_switched_dark" if use_dark else "theme_switched_light"))

    def _draw_rounded_rect(self, canvas, x1, y1, x2, y2, radius=16, **kwargs):
        r = max(2, min(radius, abs(x2 - x1) // 2, abs(y2 - y1) // 2))
        points = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]
        return canvas.create_polygon(points, smooth=True, **kwargs)

    def _load_saved_state(self):
        try:
            data = None
            for path in (self.data_file_path, self.data_file_path + ".bak"):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    break
                except FileNotFoundError:
                    continue
                except Exception as e:
                    print("Damaged settings file, trying backup:", e)
                    try:
                        os.replace(path, path + ".damaged")
                    except OSError:
                        pass
            if not isinstance(data, dict):
                return
            self.setup_completed = bool(data.get("setup_completed", False))
            lang = data.get("language", "en")
            self.language_var.set("da" if lang == "da" else "en")
            self.dark_mode_var.set(bool(data.get("dark_mode", False)))
            self.math_mode_var.set(bool(data.get("math_mode", False)))
            self.predictor.math_mode = bool(self.math_mode_var.get())
            self.speak_suggestions_var.set(bool(data.get("speak_suggestions", True)))
            self.space_on_word_var.set(bool(data.get("space_on_word", True)))
            self.custom_mini_enabled_var.set(bool(data.get("custom_mini_enabled", True)))
            self.system_without_function_var.set(bool(data.get("system_without_function", False)))
            self.mini_show_brand_var.set(bool(data.get("mini_show_brand", True)))
            self.mini_logo_only_var.set(bool(data.get("mini_logo_only", False)))
            self.theme_follow_var.set(bool(data.get("theme_follow", True)))
            self.mini_show_close_var.set(bool(data.get("mini_show_close", True)))
            if data.get("languagetool_url"):
                self.languagetool_url = str(data["languagetool_url"]).strip()

            self.tool_order = _prefs.merge_tool_order(data.get("tool_order"))
            self.tab_order = _prefs.merge_tab_order(data.get("tab_order"))
            saved_tools = data.get("mini_tools")
            if isinstance(saved_tools, dict):
                for k, var in self.mini_tool_vars.items():
                    if k in saved_tools:
                        var.set(bool(saved_tools[k]))

            self.tts.speed = as_float(data.get("reading_speed", 1.0), 1.0, 0.5, 2.0)
            self.reader_font_size = as_int(data.get("reader_font_size", 14), 14, 11, 24)
            if data.get("voice"):
                saved_voice = str(data["voice"])
                if not saved_voice.startswith(("af_", "am_")):  # voices removed from the app
                    self.tts.voice = saved_voice
            if data.get("da_voice"):
                self.tts.da_voice = str(data["da_voice"])

            self.saved_note_content = str(data.get("note_content", ""))
            raw_custom = data.get("custom_vocab_words", [])
            if isinstance(raw_custom, list):
                self.custom_vocab_words = [str(w).strip() for w in raw_custom if str(w).strip()]
            self.predictor.set_custom_words(self.custom_vocab_words)
            raw_todos = data.get("todo_items", [])
            if isinstance(raw_todos, list):
                cleaned = []
                for it in raw_todos:
                    if isinstance(it, dict) and str(it.get("text", "")).strip():
                        cleaned.append({"text": str(it["text"]).strip(), "done": bool(it.get("done", False))})
                self.todo_items = cleaned
            # Last, and guarded on its own: one damaged value here must not lose the notes and to-dos above
            self._load_extras(data)
        except Exception:
            LOG.exception("Some saved settings could not be read")

    def _schedule_autosave(self):
        if self._save_timer_id is not None:
            try:
                self.root.after_cancel(self._save_timer_id)
            except Exception:
                _swallowed()
            self._save_timer_id = None
        try:
            self._save_timer_id = self.root.after(500, self._save_state_now)
        except Exception:
            _swallowed()

    def _save_state_now(self):
        self._save_timer_id = None
        if getattr(self, "_settings_frozen", False):
            return False
        try:
            if self.notepad_text is not None and self.notepad_text.winfo_exists():
                self.saved_note_content = self.notepad_text.get("1.0", "end-1c")
        except Exception:
            _swallowed()
        payload = {
            "setup_completed": bool(self.setup_completed),
            "language": "da" if self.language_var.get() == "da" else "en",
            "dark_mode": bool(self.dark_mode_var.get()),
            "math_mode": bool(self.math_mode_var.get()),
            "speak_suggestions": bool(self.speak_suggestions_var.get()),
            "space_on_word": bool(self.space_on_word_var.get()),
            "custom_mini_enabled": bool(self.custom_mini_enabled_var.get()),
            "system_without_function": bool(self.system_without_function_var.get()),
            "mini_show_brand": bool(self.mini_show_brand_var.get()),
            "mini_logo_only": bool(self.mini_logo_only_var.get()),
            "theme_follow": bool(self.theme_follow_var.get()),
            "mini_show_close": bool(self.mini_show_close_var.get()),
            "mini_tools": {k: bool(v.get()) for k, v in self.mini_tool_vars.items()},
            "tool_order": list(self.tool_order),
            "tab_order": list(self.tab_order),
            "reading_speed": float(self.tts.speed),
            "reader_font_size": int(self.reader_font_size),
            "voice": self.tts.voice,
            "da_voice": self.tts.da_voice,
            "languagetool_url": self.languagetool_url,
            "note_content": self.saved_note_content,
            "custom_vocab_words": self.custom_vocab_words,
            "todo_items": self.todo_items,
            **self._extras_payload(),
        }
        try:
            write_json_atomic(self.data_file_path, payload)
            return True
        except Exception:
            LOG.exception("The settings could not be saved to %s", self.data_file_path)
            return False

    def _show_reader_banner(self, text):
        """Green reading panel: current sentence, word marker and playback controls."""
        self._close_reader_banner()
        try:
            self.active_read_text = (text or "").strip()
            words, chunks = split_reading_chunks(self.active_read_text)
            if not words:
                return
            pop = tk.Toplevel(self.root)
            pop.overrideredirect(True)
            pop.attributes("-topmost", True)
            is_dark = self._is_dark()
            bg = "#064E3B" if is_dark else "#ECFDF5"
            border = "#10B981"
            header_fg = "#6EE7B7" if is_dark else "#047857"
            text_fg = "#ECFDF5" if is_dark else "#065F46"
            next_fg = "#6EAF97" if is_dark else "#6B9E8C"
            line_bg = "#065F46" if is_dark else "#D1FAE5"
            hl_bg, hl_fg = _prefs.highlight_colours(self.reader_hl, is_dark)
            btn_bg = "#047857" if is_dark else "#D1FAE5"
            btn_fg = "#ECFDF5" if is_dark else "#065F46"

            pop.configure(bg=bg)
            wrap = tk.Frame(pop, bg=bg, highlightbackground=border, highlightthickness=2, padx=12, pady=8)
            wrap.pack(fill="both", expand=True)

            top = tk.Frame(wrap, bg=bg)
            top.pack(fill="x", pady=(0, 4))
            title = tk.Label(top, text=f"🔊  {self._tr('reading_banner')}", font=("Segoe UI", 8, "bold"),
                             fg=header_fg, bg=bg, cursor="fleur" if self.panel_mode == "free" else "arrow")
            title.pack(side="left")
            self.reader_banner_title = title
            count_lbl = tk.Label(top, text="", font=("Segoe UI", 8, "bold"), fg=header_fg, bg=bg)
            count_lbl.pack(side="right")
            notice_lbl = tk.Label(top, text="", font=("Segoe UI", 8, "bold"),
                                  fg="#FCD34D" if is_dark else "#B45309", bg=bg)
            notice_lbl.pack(side="right", padx=(0, 10))

            def button(parent, label, command, width=3, side="left"):
                b = tk.Button(parent, text=label, command=command, width=width,
                              font=("Segoe UI", 9, "bold"), bg=btn_bg, fg=btn_fg,
                              activebackground=hl_bg, activeforeground=hl_fg,
                              relief="flat", bd=0, pady=2, cursor="hand2")
                b.pack(side=side, padx=2)
                return b

            bar = tk.Frame(wrap, bg=bg)
            bar.pack(side="bottom", fill="x", pady=(6, 0))
            button(bar, "⏮", lambda: self.tts.skip_sentence(-1))
            pause_btn = button(bar, "⏸", self.tts.toggle_pause, width=4)
            button(bar, "↻", lambda: self.tts.skip_sentence(0))
            button(bar, "⏭", lambda: self.tts.skip_sentence(1))
            button(bar, "■", self._stop_reading)

            syl_btn = button(bar, self._tr("syllable_btn"), lambda: None, width=0, side="right")
            button(bar, "A+", lambda: self._change_reader_font(2), side="right")
            button(bar, "A−", lambda: self._change_reader_font(-2), side="right")
            button(bar, "+", lambda: self._change_reading_speed(0.1), width=2, side="right")
            speed_lbl = tk.Label(bar, text=f"{self.tts.speed:.1f}x", font=("Segoe UI", 9, "bold"),
                                 fg=header_fg, bg=bg, width=4)
            speed_lbl.pack(side="right")
            button(bar, "−", lambda: self._change_reading_speed(-0.1), width=2, side="right")

            box = tk.Text(wrap, height=4, bg=bg, fg=text_fg, relief="flat", highlightthickness=0,
                          wrap="word", cursor="hand2", padx=4, pady=2, spacing1=3, spacing2=6, spacing3=3)
            box.pack(fill="both", expand=True)
            box.tag_configure("current", background=line_bg)
            box.tag_configure("next", foreground=next_fg)
            box.tag_configure("active_word", background=hl_bg, foreground=hl_fg)
            box.tag_raise("active_word")
            self._comfort_reader_box(box)

            self.reader_banner_popup = pop
            self.reader_banner_text = box
            self._reader = {
                "words": words, "chunks": chunks, "chunk": -1, "word": 0, "spans": [],
                "count": count_lbl, "notice": notice_lbl, "speed": speed_lbl, "pause": pause_btn,
            }

            def toggle_syllables():
                self.reader_banner_syllable_mode = not self.reader_banner_syllable_mode
                syl_btn.config(text=self._tr("syllable_off_btn" if self.reader_banner_syllable_mode else "syllable_btn"))
                self._reader["chunk"] = -1
                self._render_reader(self._reader["word"])

            syl_btn.config(command=toggle_syllables)

            def on_click(event):
                index = box.index(f"@{event.x},{event.y}")
                offset = len(box.get("1.0", index))
                for word_idx, a, b in self._reader["spans"]:
                    if a <= offset < b:
                        self.tts.jump_to_word(word_idx)
                        break
                return "break"

            box.bind("<Button-1>", on_click)

            drag = {}

            def drag_start(event):
                if self.panel_mode == "free":  # docked: the panel stays with the toolbar
                    drag["x"], drag["y"] = event.x_root - pop.winfo_x(), event.y_root - pop.winfo_y()

            def drag_move(event):
                if "x" in drag and self.panel_mode == "free":
                    self.reader_pos = (event.x_root - drag["x"], event.y_root - drag["y"])
                    pop.geometry(f"+{self.reader_pos[0]}+{self.reader_pos[1]}")

            title.bind("<Button-1>", drag_start)
            title.bind("<B1-Motion>", drag_move)

            self._render_reader(0)
            self._place_reader()
            self._poll_reader(pop)
        except Exception as e:
            print("Reader panel note:", e)

    def _place_reader(self):
        pop = self.reader_banner_popup
        if pop is None:
            return
        pop.update_idletasks()
        width = 576
        height = max(170, pop.winfo_reqheight())
        if self.panel_mode == "free" and self.reader_pos:
            x, y = self._clamp_pos(self.reader_pos[0], self.reader_pos[1], width, height)
        else:
            x = max(0, min(self.root.winfo_x(), pop.winfo_screenwidth() - width))
            y = self.root.winfo_y() + 92
            if y + height > pop.winfo_screenheight() - 48:
                y = max(0, self.root.winfo_y() - height - 6)
        self._reader_anchor = (self.root.winfo_x(), self.root.winfo_y())
        pop.geometry(f"{width}x{height}+{x}+{y}")

    def _render_reader(self, word_idx):
        """Shows the sentence containing word_idx (plus a preview of the next) and marks the word."""
        box, state = self.reader_banner_text, getattr(self, "_reader", None)
        if box is None or state is None or not box.winfo_exists():
            return
        words, chunks = state["words"], state["chunks"]
        state["word"] = word_idx
        current = next((i for i, (a, b) in enumerate(chunks) if a <= word_idx < b), 0)
        size = self.reader_font_size
        if current != state["chunk"]:
            state["chunk"] = current
            box.config(state="normal", font=(self._comfort_font_family(), size))
            box.tag_configure("active_word", font=(self._comfort_font_family(), size))
            box.delete("1.0", tk.END)
            spans, length = [], 0
            for c in ((current, current + 1) if self.reader_next_var.get() else (current,)):
                if c >= len(chunks):
                    break
                if c != current:
                    box.insert(tk.END, "\n")
                    length += 1
                a, b = chunks[c]
                for i in range(a, b):
                    shown = words[i]
                    if self.reader_banner_syllable_mode:
                        shown = _syllable_splitter.split_text(shown, lang=self.language_var.get())
                    shown = space_letters(shown, self.comfort["letter"])
                    if i > a:
                        gap = "  " if self.comfort["letter"] != "normal" else " "
                        box.insert(tk.END, gap)
                        length += len(gap)
                    box.insert(tk.END, shown, "current" if c == current else "next")
                    spans.append((i, length, length + len(shown)))
                    length += len(shown)
            state["spans"] = spans
            state["count"].config(text=f"{current + 1} / {len(chunks)}" if len(chunks) > 1 else "")
        box.config(state="normal")
        box.tag_remove("active_word", "1.0", tk.END)
        for i, a, b in state["spans"]:
            if i == word_idx:
                box.tag_add("active_word", f"1.0+{a}c", f"1.0+{b}c")
                box.see(f"1.0+{b}c")
                box.see(f"1.0+{a}c")
                break
        box.config(state="disabled")

    def _poll_reader(self, pop):
        """Keeps the pause button, speed label and voice notice up to date."""
        if pop is not self.reader_banner_popup or not pop.winfo_exists():
            return
        state = self._reader
        state["pause"].config(text="▶" if self.tts.is_paused else "⏸")
        state["speed"].config(text=f"{self.tts.speed:.1f}x")
        keys = ({"offline": "reader_offline_only", "error": "reader_error_only"} if NET_STATE["offline_only"]
                else {"offline": "reader_offline", "error": "reader_error"})
        notice = keys.get(self.tts.notice)
        state["notice"].config(text=self._tr(notice) if notice else "")
        if (self.panel_mode != "free" and not getattr(self, "_dragging", False)
                and getattr(self, "_reader_anchor", None) != (self.root.winfo_x(), self.root.winfo_y())):
            self._place_reader()  # docked: follow the toolbar when it is moved (dragging moves it directly)
        pop.after(150, lambda: self._poll_reader(pop))

    def _change_reading_speed(self, delta):
        self.tts.speed = round(max(0.5, min(2.0, self.tts.speed + delta)), 2)
        self._schedule_autosave()

    def _change_reader_font(self, delta):
        self.reader_font_size = max(11, min(24, self.reader_font_size + delta))
        if getattr(self, "_reader", None) is not None:
            self._reader["chunk"] = -1
            self._render_reader(self._reader["word"])
            self._place_reader()
        self._schedule_autosave()

    def _stop_reading(self):
        self.tts.stop()
        self._on_read_finished()

    def _on_new_reading(self, text):
        """Closes the reading panel if something else (e.g. a hovered word) starts speaking."""
        if self.reader_banner_popup is not None and text != self.active_read_text:
            self._on_read_finished()

    def _close_reader_banner(self):
        if self.reader_banner_popup is not None:
            try:
                if self.reader_banner_popup.winfo_exists():
                    self.reader_banner_popup.destroy()
            except Exception:
                _swallowed()
            self.reader_banner_popup = None
            self.reader_banner_text = None
            self._reader = None

    def _on_tts_word_progress(self, word_idx, word_str, full_text):
        def _update_ui():
            pdf = self.pdf_window
            if pdf is not None and pdf.owns(full_text):
                pdf.on_progress(word_idx)
            elif word_idx >= 0 and full_text == self.active_read_text:
                self._render_reader(word_idx)
        try:
            self.ui.call(_update_ui)
        except Exception:
            _swallowed()

    def _is_dark(self):
        return bool(self.dark_mode_var.get()) if hasattr(self, "dark_mode_var") else False

    def _draw_toolbar_logo(self, x, y, size):
        if not hasattr(self, "_logo_images"):
            self._logo_images = {}
        key = (size, bool(self._is_dark()))
        if key not in self._logo_images:  # the reference must be kept, or Tk drops the picture
            self._logo_images[key] = make_toolbar_logo(*key)
        if self._logo_images[key] is not None:
            self.pill_canvas.create_image(x, y, image=self._logo_images[key])

    def _create_circular_control(self, canvas, cx, cy, radius, text, fill, outline, fg, font_spec, command, parent_bg=None):
        """Draws a circular control button on a canvas with click binding and seamless parent background."""
        bg_col = parent_bg if parent_bg is not None else canvas.cget("bg")
        circle_canvas = tk.Canvas(
            canvas,
            width=radius * 2 + 4,
            height=radius * 2 + 4,
            bg=bg_col,
            highlightthickness=0,
            cursor="hand2"
        )
        circle_canvas.create_oval(
            2, 2, radius * 2 + 2, radius * 2 + 2,
            fill=fill,
            outline=outline,
            width=1.5
        )
        circle_canvas.create_text(
            radius + 2, radius + 2,
            text=text,
            font=font_spec,
            fill=fg
        )
        circle_canvas.bind("<Button-1>", lambda e: command())
        canvas.create_window(cx, cy, window=circle_canvas)
        return circle_canvas

    def _create_curved_box_control(self, canvas, x1, y1, x2, y2, radius, text, fill, outline, fg, font_spec, command):
        """Draws a clickable curved rounded-box control directly without an inner circle."""
        self._draw_rounded_rect(
            canvas, x1, y1, x2, y2,
            radius=radius, fill=fill, outline=outline, width=1.2
        )
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        txt_id = canvas.create_text(
            cx, cy,
            text=text,
            font=font_spec,
            fill=fg
        )
        hit_rect = canvas.create_rectangle(
            x1, y1, x2, y2,
            fill="", outline="", tags="curved_box_ctrl"
        )
        for item_id in (txt_id, hit_rect):
            canvas.tag_bind(item_id, "<Button-1>", lambda e: command())
            canvas.tag_bind(item_id, "<Enter>", lambda e, cid=hit_rect: canvas.config(cursor="hand2"))
            canvas.tag_bind(item_id, "<Leave>", lambda e: canvas.config(cursor=""))
        return txt_id

    def _refresh_toolbar_ui(self):
        """Safely rebuilds or updates the toolbar without destroying active drawers unexpectedly."""
        if self.mini_mode:
            self._rebuild_mini_toolbar()
            self.root.after_idle(self._refresh_words_state)
            return

        saved_drawer = self.active_drawer
        self._close_drawer_window()
        try:
            if hasattr(self, "outer_frame") and self.outer_frame.winfo_exists():
                self.outer_frame.destroy()
        except Exception:
            _swallowed()

        self.active_drawer = None
        self.notepad_text = None
        self.note_dictate_btn = None
        self._build_ui()

        if saved_drawer == "note":
            self.toggle_drawer("note")
        if self.tts.is_playing:
            self._set_read_button_state(True)
        if self.dictation.is_recording:
            self._set_speak_button_state(True)
        self.root.after_idle(self._refresh_words_state)

    def _build_ui(self):
        is_dark = self._is_dark()
        pill_fill = "#1E293B" if is_dark else "#FFFFFF"
        pill_outline = "#334155" if is_dark else "#E2E8F0"
        handle_fg = "#94A3B8"
        drawer_bg = "#1E293B" if is_dark else "#FFFFFF"
        drawer_border = "#334155" if is_dark else "#CBD5E1"

        self.outer_frame = tk.Frame(self.root, bg=self.transparent_key)
        self.outer_frame.pack(fill="both", expand=True)

        pill_w, pill_h = 576, 86
        self.pill_canvas = tk.Canvas(
            self.outer_frame,
            width=pill_w,
            height=pill_h,
            bg=self.transparent_key,
            highlightthickness=0
        )
        self.pill_canvas.pack()

        self._draw_rounded_rect(
            self.pill_canvas, 2, 2, pill_w - 2, pill_h - 2,
            radius=30, fill=pill_fill, outline=pill_outline, width=1
        )

        self.drag_handle = tk.Label(
            self.pill_canvas,
            text="⋮⋮",
            font=("Segoe UI", 14, "bold"),
            fg=handle_fg,
            bg=pill_fill,
            cursor="fleur"
        )
        self.pill_canvas.create_window(24, pill_h // 2, window=self.drag_handle)
        self.drag_handle.bind("<Button-1>", self._start_drag)
        self.drag_handle.bind("<B1-Motion>", self._on_drag)
        self.drag_handle.bind("<ButtonRelease-1>", self._end_drag)

        tile_specs = [
            ("read", "▶", self._tr("read_lbl"), "#ECFDF5", "#A7F3D0", "#059669", self.on_read_clicked),
            ("speak", "🎙", self._tr("speak_lbl"), "#FEF2F2", "#FECACA", "#DC2626", self.on_speak_clicked),
            ("words", "💬", self._tr("words_lbl"), "#EEF2FF", "#C7D2FE", "#4F46E5", self.toggle_words_popup),
            ("note", "📝", self._tr("note_lbl"), "#FFFBEB", "#FDE68A", "#D97706", lambda: self.toggle_drawer("note")),
            ("menu", "☰", self._tr("menu_lbl"), "#F1F5F9", "#CBD5E1", "#334155", self.toggle_burger_menu),
        ]

        place = {k: i for i, k in enumerate(self.tool_order)}
        tile_specs.sort(key=lambda spec: place.get(spec[0], 99))  # the order chosen in Settings > Appearance
        start_tile_x = 76
        spacing_x = 74
        self.full_mode_items = [self.drag_handle]
        for idx, (key, icon, label, bg, border, fg, cmd) in enumerate(tile_specs):
            cx = start_tile_x + idx * spacing_x
            cy = pill_h // 2
            tile = self._create_circular_tile(
                self.pill_canvas, cx, cy, icon, label, bg, border, fg, cmd,
                parent_bg=pill_fill
            )
            setattr(self, f"btn_{key}", tile)
            self.full_mode_items.append(tile["canvas"])

        self._draw_toolbar_logo(460, pill_h // 2, 46)

        x_fg = "#FFFFFF" if is_dark else "#64748B"
        mini_fg = "#6EE7B7" if is_dark else "#059669"
        box_fill = "#0F172A" if is_dark else "#F8FAFC"
        box_outline = "#475569" if is_dark else "#CBD5E1"

        self.mini_btn = self._create_curved_box_control(
            self.pill_canvas, 518, pill_h // 2 - 28, 554, pill_h // 2 - 2,
            radius=10, text="↙↗", fill=box_fill, outline=box_outline, fg=mini_fg,
            font_spec=("Segoe UI", 8, "bold"), command=self.toggle_mini_mode
        )

        self.close_btn = self._create_curved_box_control(
            self.pill_canvas, 518, pill_h // 2 + 2, 554, pill_h // 2 + 28,
            radius=10, text="✕", fill=box_fill, outline=box_outline, fg=x_fg,
            font_spec=("Segoe UI", 8, "bold"), command=self._close_app
        )

        self.drawer_frame = tk.Frame(
            self.outer_frame,
            bg=drawer_bg,
            padx=14,
            pady=12,
            highlightbackground=drawer_border,
            highlightthickness=1
        )

    def _close_app(self):
        if self.words_popup is not None:
            try:
                self._close_words_popup_keep()
            except Exception:
                _swallowed()
            self.words_popup = None
        self._save_state_now()
        try:
            self.predictor.ngrams.save()
        except Exception:
            _swallowed()
        try:
            keyboard.unhook_all()
        except Exception:
            _swallowed()
        self.root.destroy()

    def _create_circular_tile(self, canvas, cx, cy, icon, label, bg, border, fg, command, parent_bg="#FFFFFF"):
        tile_w, tile_h = 66, 70
        tile_canvas = tk.Canvas(
            canvas,
            width=tile_w,
            height=tile_h,
            bg=parent_bg,
            highlightthickness=0,
            cursor="hand2"
        )
        self._draw_rounded_rect(
            tile_canvas, 2, 2, tile_w - 2, tile_h - 2,
            radius=22, fill=bg, outline=border, width=2
        )
        var = getattr(self, "icon_only_var", None)
        icon_only = var is not None and bool(var.get())
        icon_id = tile_canvas.create_text(
            tile_w // 2, tile_h // 2 if icon_only else 25,
            text=icon,
            font=("Segoe UI Emoji", 20 if icon_only else 14),
            fill=fg
        )
        text_id = tile_canvas.create_text(
            tile_w // 2, 50,
            text="",
            font=("Segoe UI", 9, "bold"),
            fill=fg
        )
        tile_canvas.bind("<Button-1>", lambda e: command())
        canvas.create_window(cx, cy, window=tile_canvas)
        tile = {"canvas": tile_canvas, "icon_id": icon_id, "text_id": text_id,
                "icon_only": icon_only, "label_width": tile_w - 12}
        self._set_tile(tile, icon, label)
        return tile

    def _refresh_words_state(self):
        """Makes it plain that the word suggestions are on: a green frame and a check mark on the Words button."""
        tile = getattr(self, "btn_words", None)
        if not isinstance(tile, dict):
            return
        try:
            canvas = tile["canvas"]
            canvas.delete("words_on")
            popup = self.words_popup
            if popup is not None and popup.win.winfo_exists():
                w, h = int(canvas.cget("width")), int(canvas.cget("height"))
                self._draw_rounded_rect(canvas, 2, 2, w - 2, h - 2, radius=22, fill="", outline="#16A34A",
                                        width=4, tags="words_on")
                canvas.create_oval(w - 25, 3, w - 3, 25, fill="#16A34A", outline="#FFFFFF", width=2, tags="words_on")
                canvas.create_text(w - 14, 14, text="✓", fill="#FFFFFF", font=("Segoe UI", 10, "bold"),
                                   tags="words_on")
        except tk.TclError:
            _swallowed()

    def _words_keep_on(self):
        """Once a second: the word suggestions the person switched on stay on (also after a restart), and the
        green check mark on the Words button is always drawn while they are on."""
        try:
            practice = getattr(self, "_practice_win", None)
            if getattr(self, "_words_wanted", False) and self.setup_completed and not (
                    practice is not None and practice.winfo_exists()) and (
                    self.words_popup is None or not self.words_popup.win.winfo_exists()):
                self._open_words_popup()
            else:
                self._refresh_words_state()
        except Exception:
            _swallowed()
        try:
            self.root.after(1000, self._words_keep_on)
        except tk.TclError:
            _swallowed()

    def _close_words_popup_keep(self):
        """Closes the suggestions for a moment (a window opens, the theme changes, the app ends) without
        turning them off: they come back, because the person has not switched them off."""
        wanted = getattr(self, "_words_wanted", False)
        try:
            self.words_popup.close()
        finally:
            self._words_wanted = wanted

    def _words_popup_closed(self):
        # Closed by the person (the popup's own close button): that is "off", and it stays completely off
        self._words_wanted = False
        self.words_popup = None
        self._refresh_words_state()

    def _set_tile(self, tile, icon, label):
        """Shows an icon and a word on a floating bar button. A long word ("Listening") gets smaller
        letters so the whole word stays inside the button; with "Icons only" on, no word is shown."""
        c = tile["canvas"]
        c.itemconfig(tile["icon_id"], text=icon)
        if tile.get("icon_only"):
            c.itemconfig(tile["text_id"], text="")
            return
        size = 9
        try:
            def measure(text, pt):
                return tkfont.Font(root=self.root, family="Segoe UI", size=pt, weight="bold").measure(text)
            size = fit_font_size(label, tile.get("label_width", 54), measure)
        except Exception:
            _swallowed()
        c.itemconfig(tile["text_id"], text=label, font=("Segoe UI", size, "bold"))

    def _rebuild_mini_toolbar(self):
        """Renders the floating mini bar using either the user's Custom Mini Mode or default compact tools."""
        if self.active_drawer is not None:
            self._save_state_now()
            self.drawer_frame.pack_forget()
            self._close_drawer_window()
            self.active_drawer = None

        is_dark = self._is_dark()
        pill_fill = "#1E293B" if is_dark else "#FFFFFF"
        pill_outline = "#334155" if is_dark else "#E2E8F0"

        all_defs = {
            "read": ("▶", self._tr("read_lbl"), "#ECFDF5", "#A7F3D0", "#059669", self.on_read_clicked),
            "speak": ("🎙", self._tr("speak_lbl"), "#FEF2F2", "#FECACA", "#DC2626", self.on_speak_clicked),
            "words": ("💬", self._tr("words_lbl"), "#EEF2FF", "#C7D2FE", "#4F46E5", self.toggle_words_popup),
            "note": ("📝", self._tr("note_lbl"), "#FFFBEB", "#FDE68A", "#D97706", lambda: self.toggle_drawer("note")),
            "menu": ("☰", self._tr("menu_lbl"), "#F1F5F9", "#CBD5E1", "#334155", self.toggle_burger_menu),
        }

        if bool(self.custom_mini_enabled_var.get()):
            selected_keys = [k for k, var in self.mini_tool_vars.items() if bool(var.get())]
            if not selected_keys:
                selected_keys = ["read", "words"]
            show_brand = bool(self.mini_show_brand_var.get())
            show_close = bool(self.mini_show_close_var.get())
        else:
            selected_keys = ["read", "words"]
            show_brand = True
            show_close = True

        place = {k: i for i, k in enumerate(self.tool_order)}
        selected_keys.sort(key=lambda k: place.get(k, 99))
        logo_only = bool(self.mini_logo_only_var.get()) and bool(self.custom_mini_enabled_var.get())
        if logo_only:  # just the logo (and the little buttons to move it, expand it and close it)
            selected_keys = []
            show_brand = True
        tile_span = len(selected_keys) * 70
        brand_span = 52 if show_brand else 0
        right_span = 48
        mini_w = max(160 if logo_only else 210, 34 + tile_span + brand_span + right_span)
        mini_h = 82

        self.pill_canvas.config(width=mini_w, height=mini_h)
        self.pill_canvas.delete("all")
        self._draw_rounded_rect(
            self.pill_canvas, 2, 2, mini_w - 2, mini_h - 2,
            radius=28, fill=pill_fill, outline=pill_outline, width=1
        )

        self.drag_handle = tk.Label(
            self.pill_canvas, text="⋮⋮", font=("Segoe UI", 13, "bold"),
            fg="#94A3B8", bg=pill_fill, cursor="fleur"
        )
        self.drag_handle.bind("<Button-1>", self._start_drag)
        self.drag_handle.bind("<B1-Motion>", self._on_drag)
        self.drag_handle.bind("<ButtonRelease-1>", self._end_drag)
        self.pill_canvas.create_window(20, mini_h // 2, window=self.drag_handle)

        cur_x = 68
        for key in selected_keys:
            icon, lbl_txt, bg, border, fg, cmd = all_defs[key]
            tile = self._create_circular_tile(
                self.pill_canvas, cur_x, mini_h // 2, icon, lbl_txt,
                bg, border, fg, cmd, parent_bg=pill_fill
            )
            setattr(self, f"btn_{key}", tile)
            cur_x += 70

        if show_brand:
            self._draw_toolbar_logo(cur_x if logo_only else cur_x - 14, mini_h // 2, 44 if logo_only else 36)
            cur_x += 30

        x_fg = "#FFFFFF" if is_dark else "#64748B"
        expand_fg = "#A5B4FC" if is_dark else "#4F46E5"
        box_fill = "#0F172A" if is_dark else "#F8FAFC"
        box_outline = "#475569" if is_dark else "#CBD5E1"

        right_x = max(cur_x + 12, mini_w - 28)
        if show_close:
            self.mini_btn = self._create_curved_box_control(
                self.pill_canvas, right_x - 18, mini_h // 2 - 28, right_x + 18, mini_h // 2 - 2,
                radius=10, text="↗↙", fill=box_fill, outline=box_outline, fg=expand_fg,
                font_spec=("Segoe UI", 8, "bold"), command=self.toggle_mini_mode
            )
            self.close_btn = self._create_curved_box_control(
                self.pill_canvas, right_x - 18, mini_h // 2 + 2, right_x + 18, mini_h // 2 + 28,
                radius=10, text="✕", fill=box_fill, outline=box_outline, fg=x_fg,
                font_spec=("Segoe UI", 8, "bold"), command=self._close_app
            )
        else:
            self.mini_btn = self._create_curved_box_control(
                self.pill_canvas, right_x - 18, mini_h // 2 - 14, right_x + 18, mini_h // 2 + 14,
                radius=10, text="↗↙", fill=box_fill, outline=box_outline, fg=expand_fg,
                font_spec=("Segoe UI", 8, "bold"), command=self.toggle_mini_mode
            )

        if self.tts.is_playing and hasattr(self, "btn_read"):
            self._set_read_button_state(True)
        if self.dictation.is_recording and hasattr(self, "btn_speak"):
            self._set_speak_button_state(True)

    def toggle_mini_mode(self, force_mini=None):
        if self.menu_popup is not None and self.menu_popup.winfo_exists():
            self.menu_popup.destroy()
            self.menu_popup = None

        target_state = (not self.mini_mode) if force_mini is None else bool(force_mini)
        self.mini_mode = target_state
        self._refresh_toolbar_ui()

    def toggle_burger_menu(self):
        """Opens the burger menu flush against the toolbar with Picture to Read and Settings."""
        if self.menu_popup is not None and self.menu_popup.winfo_exists():
            self.menu_popup.destroy()
            self.menu_popup = None
            return

        is_dark = self._is_dark()
        pop_bg = "#0F172A" if is_dark else "#FFFFFF"
        card_bg = "#1E293B" if is_dark else "#FFFFFF"
        border_col = "#334155" if is_dark else "#CBD5E1"
        btn_bg = "#0F172A" if is_dark else "#F8FAFC"
        btn_fg = "#F8FAFC" if is_dark else "#0F172A"
        pic_hover = "#1E3A8A" if is_dark else "#EEF2FF"
        set_hover = "#334155" if is_dark else "#F1F5F9"

        pop = tk.Toplevel(self.root)
        pop.overrideredirect(True)
        pop.attributes("-topmost", True)
        pop.configure(bg=pop_bg)
        self.menu_popup = pop

        px = self.root.winfo_x() + 245
        py = self.root.winfo_y() + 84

        card = tk.Frame(
            pop, bg=card_bg, highlightbackground=border_col, highlightthickness=1, padx=4, pady=4
        )
        card.pack(fill="both", expand=True)

        def open_pic_to_read():
            pop.destroy()
            self.menu_popup = None
            self.on_picture_to_read()

        def open_settings_window():
            pop.destroy()
            self.menu_popup = None
            self.open_settings_popup()

        pic_btn = tk.Button(
            card,
            text=f"📷  {self._tr('pic_to_read')}",
            font=("Segoe UI", 9, "bold"),
            fg=btn_fg,
            bg=btn_bg,
            activebackground=pic_hover,
            activeforeground=btn_fg,
            relief="flat",
            anchor="w",
            padx=8,
            pady=6,
            cursor="hand2",
            command=open_pic_to_read
        )
        pic_btn.pack(fill="x", pady=(0, 2))

        set_btn = tk.Button(
            card,
            text=f"⚙  {self._tr('settings_btn')}",
            font=("Segoe UI", 9, "bold"),
            fg=btn_fg,
            bg=btn_bg,
            activebackground=set_hover,
            activeforeground=btn_fg,
            relief="flat",
            anchor="w",
            padx=8,
            pady=6,
            cursor="hand2",
            command=open_settings_window
        )
        set_btn.pack(fill="x")

        def switch_language_from_menu():
            pop.destroy()
            self.menu_popup = None
            self._apply_language_mode("en" if self.language_var.get() == "da" else "da", save=True, speak_notice=True)
            self._refresh_toolbar_ui()
            if self.settings_popup is not None and self.settings_popup.winfo_exists():
                self.settings_popup.destroy()  # opens again in the new language
                self.open_settings_popup()

        lang_btn = tk.Button(
            card,
            text=f"🌐  {self._tr('menu_lang')}",
            font=("Segoe UI", 9, "bold"),
            fg=btn_fg,
            bg=btn_bg,
            activebackground=set_hover,
            activeforeground=btn_fg,
            relief="flat",
            anchor="w",
            padx=8,
            pady=6,
            cursor="hand2",
            command=switch_language_from_menu
        )
        lang_btn.pack(fill="x", pady=(2, 0))

        if self._is_system_off_without_function():  # the way back, only while the helpers are switched off
            tk.Button(
                card, text="▶  " + self._tr("system_on_notice").replace(".", ""), font=("Segoe UI", 8, "bold"),
                fg="#6EE7B7" if is_dark else "#047857", bg="#064E3B" if is_dark else "#ECFDF5", relief="flat",
                anchor="w", padx=8, pady=5, cursor="hand2",
                command=lambda: (pop.destroy(), setattr(self, "menu_popup", None),
                                 self._set_system_without_function(False, save=True, speak_notice=True))
            ).pack(fill="x", pady=(2, 0))

        if not self._is_system_off_without_function():
            tk.Button(
                card, text=f"🎯  {self._tr('practice_btn')}", font=("Segoe UI", 9, "bold"),
                fg=btn_fg, bg=btn_bg, activebackground=set_hover, activeforeground=btn_fg,
                relief="flat", anchor="w", padx=8, pady=6, cursor="hand2",
                command=lambda: (pop.destroy(), setattr(self, "menu_popup", None), self.open_practice_game())
            ).pack(fill="x", pady=(2, 0), before=set_btn)
            tk.Button(
                card, text=f"📄  {self._tr('pdf_menu')}", font=("Segoe UI", 9, "bold"),
                fg=btn_fg, bg=btn_bg, activebackground=set_hover, activeforeground=btn_fg,
                relief="flat", anchor="w", padx=8, pady=6, cursor="hand2",
                command=lambda: (pop.destroy(), setattr(self, "menu_popup", None), self.open_pdf_reader())
            ).pack(fill="x", pady=(2, 0), before=set_btn)

        pop.update_idletasks()
        pop.geometry(f"{max(224, pop.winfo_reqwidth())}x{pop.winfo_reqheight()}+{px}+{py}")

    def open_settings_popup(self):
        """Redesigned Settings window matching the floating pill aesthetic with EN/DA mode, Light/Dark mode & Custom Mini Mode."""
        if self.settings_popup is not None and self.settings_popup.winfo_exists():
            self.settings_popup.lift()
            return

        is_dark = self._is_dark()
        win_bg = "#0F172A" if is_dark else "#F8FAFC"
        card_bg = "#1E293B" if is_dark else "#FFFFFF"
        sub_card_bg = "#0F172A" if is_dark else "#F8FAFC"
        mini_card_bg = "#064E3B" if is_dark else "#F0FDF4"
        mini_border = "#059669" if is_dark else "#BBF7D0"
        border_col = "#334155" if is_dark else "#CBD5E1"
        text_main = "#F8FAFC" if is_dark else "#0F172A"
        text_sub = "#94A3B8" if is_dark else "#64748B"
        text_label = "#E2E8F0" if is_dark else "#334155"

        win = tk.Toplevel(self.root)
        win.title(self._tr("settings_title"))
        win.attributes("-topmost", True)
        win.configure(bg=win_bg)
        self.settings_popup = win

        sx = self.root.winfo_x() + 45
        sy = self.root.winfo_y() + 94
        win.geometry(f"580x700+{sx}+{sy}")

        style = ttk.Style(win)
        try:
            style.theme_use("clam")
        except Exception:
            _swallowed()
        combo_field_bg = "#1E293B" if is_dark else "#FFFFFF"
        combo_fg = "#FFFFFF" if is_dark else "#0F172A"
        combo_arrow = "#E2E8F0" if is_dark else "#334155"
        style.configure(
            "Theme.TCombobox",
            fieldbackground=combo_field_bg,
            background=combo_field_bg,
            foreground=combo_fg,
            arrowcolor=combo_arrow,
            bordercolor=border_col,
            lightcolor=combo_field_bg,
            darkcolor=combo_field_bg
        )
        style.map(
            "Theme.TCombobox",
            fieldbackground=[("readonly", combo_field_bg)],
            foreground=[("readonly", combo_fg)],
            selectbackground=[("readonly", "#0284C7")],
            selectforeground=[("readonly", "#FFFFFF")]
        )
        win.option_add("*TCombobox*Listbox.background", combo_field_bg)
        win.option_add("*TCombobox*Listbox.foreground", combo_fg)
        win.option_add("*TCombobox*Listbox.selectBackground", "#0284C7")
        win.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
        sb_trough = "#0F172A" if is_dark else "#E2E8F0"
        sb_thumb = "#38BDF8" if is_dark else "#64748B"
        sb_thumb_active = "#7DD3FC" if is_dark else "#334155"
        style.configure(
            "Theme.Vertical.TScrollbar",
            troughcolor=sb_trough,
            background=sb_thumb,
            bordercolor=border_col,
            arrowcolor=combo_fg,
            relief="flat",
            width=14
        )
        style.map(
            "Theme.Vertical.TScrollbar",
            background=[("active", sb_thumb_active), ("pressed", "#0284C7")]
        )
        style.configure(
            "Theme.Horizontal.TScale",
            troughcolor="#064E3B" if is_dark else "#E2E8F0",
            background="#0284C7",
            bordercolor=border_col
        )

        def on_close():
            self._save_state_now()
            try:
                win.destroy()
            except Exception:
                _swallowed()
            self.settings_popup = None

        win.protocol("WM_DELETE_WINDOW", on_close)

        outer = tk.Frame(
            win,
            bg=card_bg,
            highlightbackground=border_col,
            highlightthickness=1,
            padx=16,
            pady=14
        )
        outer.pack(fill="both", expand=True, padx=10, pady=10)

        header_row = tk.Frame(outer, bg=card_bg)
        header_row.pack(fill="x", pady=(0, 10))

        title_col = tk.Frame(header_row, bg=card_bg)
        title_col.pack(side="left", fill="x", expand=True)

        heading_lbl = tk.Label(
            title_col,
            text=f"⚙  {self._tr('settings_heading')}",
            font=("Segoe UI", 15, "bold"),
            fg=text_main,
            bg=card_bg
        )
        heading_lbl.pack(anchor="w")

        sub_lbl = tk.Label(
            title_col,
            text=self._tr("settings_sub"),
            font=("Segoe UI", 10),
            fg=text_sub,
            bg=card_bg
        )
        sub_lbl.pack(anchor="w")

        lang_pill = tk.Frame(
            header_row,
            bg=sub_card_bg,
            highlightbackground=border_col,
            highlightthickness=1,
            padx=2,
            pady=2
        )
        lang_pill.pack(side="right")

        en_btn = tk.Button(
            lang_pill,
            text="🇬🇧 EN",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2"
        )
        da_btn = tk.Button(
            lang_pill,
            text="🇩🇰 DA",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2"
        )
        en_btn.pack(side="left", padx=(0, 2))
        da_btn.pack(side="left")

        scroll_wrap = tk.Frame(outer, bg=card_bg)
        scroll_wrap.pack(fill="both", expand=True)

        s_canvas = tk.Canvas(scroll_wrap, bg=card_bg, highlightthickness=0)
        s_bar = ttk.Scrollbar(scroll_wrap, orient="vertical", command=s_canvas.yview, style="Theme.Vertical.TScrollbar")
        s_canvas.configure(yscrollcommand=s_bar.set)
        s_bar.pack(side="right", fill="y", padx=(6, 0))
        s_canvas.pack(side="left", fill="both", expand=True)

        body = tk.Frame(s_canvas, bg=card_bg)
        body_win = s_canvas.create_window((0, 0), window=body, anchor="nw")

        def _sync_body(e=None):
            s_canvas.configure(scrollregion=s_canvas.bbox("all"))

        def _sync_body_w(e):
            s_canvas.itemconfig(body_win, width=e.width)

        body.bind("<Configure>", _sync_body)
        s_canvas.bind("<Configure>", _sync_body_w)

        def _on_wheel(e):
            # Smooth, in small steps: a touchpad sends many small deltas (a mouse wheel one big one), and
            # the wheel works over every part of the window, not only over the empty background.
            try:
                if not s_canvas.winfo_exists():
                    return
                top, bottom = s_canvas.yview()
                box = s_canvas.bbox("all")
                if bottom - top >= 1.0 or not box or box[3] - box[1] <= 0:
                    return
                s_canvas.yview_moveto(min(max(top - (e.delta * 0.5) / (box[3] - box[1]), 0.0), 1.0))
            except tk.TclError:
                _swallowed()

        s_canvas.winfo_toplevel().bind("<MouseWheel>", _on_wheel, add="+")

        # --- Card 0: Light / Dark Theme Mode ---
        card_theme = tk.Frame(
            body,
            bg=sub_card_bg,
            highlightbackground=border_col,
            highlightthickness=1,
            padx=12,
            pady=10
        )
        card_theme.pack(fill="x", pady=(0, 10))

        sec_theme_lbl = tk.Label(
            card_theme,
            text=self._tr("sec_theme"),
            font=("Segoe UI", 11, "bold"),
            fg="#0284C7",
            bg=sub_card_bg
        )
        sec_theme_lbl.pack(anchor="w", pady=(0, 6))

        theme_row = tk.Frame(card_theme, bg=sub_card_bg)
        theme_row.pack(fill="x")

        theme_lbl = tk.Label(
            theme_row,
            text=self._tr("theme_label"),
            font=("Segoe UI", 11, "bold"),
            fg=text_label,
            bg=sub_card_bg
        )
        theme_lbl.pack(side="left")

        theme_btns_wrap = tk.Frame(theme_row, bg=sub_card_bg)
        theme_btns_wrap.pack(side="right")

        light_btn = tk.Button(
            theme_btns_wrap,
            text=self._tr("theme_light"),
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2"
        )
        dark_btn = tk.Button(
            theme_btns_wrap,
            text=self._tr("theme_dark"),
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2"
        )
        light_btn.pack(side="left", padx=(0, 4))
        dark_btn.pack(side="left")

        def on_follow_changed():
            self._save_state_now()
            if self.theme_follow_var.get() and self._follow_system_theme():
                on_close()
                self.open_settings_popup()

        theme_follow_chk = tk.Checkbutton(
            card_theme,
            text=self._tr("theme_follow"),
            variable=self.theme_follow_var,
            font=("Segoe UI", 10, "bold"),
            fg=text_label,
            bg=sub_card_bg,
            activebackground=sub_card_bg,
            selectcolor=sub_card_bg if is_dark else "#FFFFFF",
            command=on_follow_changed
        )
        theme_follow_chk.pack(anchor="w", pady=(6, 0))

        # --- Card 1: Language & Voice ---
        card_voice = tk.Frame(
            body,
            bg=sub_card_bg,
            highlightbackground=border_col,
            highlightthickness=1,
            padx=12,
            pady=10
        )
        card_voice.pack(fill="x", pady=(0, 10))

        sec_lv_lbl = tk.Label(
            card_voice,
            text=self._tr("sec_lang_voice"),
            font=("Segoe UI", 11, "bold"),
            fg="#0284C7",
            bg=sub_card_bg
        )
        sec_lv_lbl.pack(anchor="w", pady=(0, 6))

        lang_row = tk.Frame(card_voice, bg=sub_card_bg)
        lang_row.pack(fill="x", pady=(0, 8))

        menu_lang_lbl = tk.Label(
            lang_row,
            text=self._tr("menu_language"),
            font=("Segoe UI", 11, "bold"),
            fg=text_label,
            bg=sub_card_bg
        )
        menu_lang_lbl.pack(side="left")

        lang_combo = ttk.Combobox(
            lang_row,
            values=["English (EN)", "Dansk (DA)"],
            state="readonly",
            style="Theme.TCombobox",
            width=22
        )
        lang_combo.pack(side="right")

        speed_row = tk.Frame(card_voice, bg=sub_card_bg)
        speed_row.pack(fill="x", pady=(2, 2))

        speed_lbl = tk.Label(
            speed_row,
            text=self._tr("reading_speed", speed=self.tts.speed),
            font=("Segoe UI", 11, "bold"),
            fg=text_label,
            bg=sub_card_bg
        )
        speed_lbl.pack(side="left")
        speed_reset_btn = tk.Button(
            speed_row,
            text=self._tr("speed_reset"),
            font=("Segoe UI", 10, "bold"),
            fg=text_label,
            bg=sub_card_bg,
            relief="flat",
            highlightbackground=border_col,
            highlightthickness=1,
            padx=8,
            cursor="hand2",
            command=lambda: (slider.set(1.0), on_speed_change(1.0))
        )
        speed_reset_btn.pack(side="right")

        def on_speed_change(val):
            self.tts.speed = float(val)
            speed_lbl.config(text=self._tr("reading_speed", speed=self.tts.speed))
            self._schedule_autosave()

        slider = ttk.Scale(
            card_voice,
            from_=0.5,
            to=2.0,
            value=self.tts.speed,
            orient="horizontal",
            style="Theme.Horizontal.TScale",
            command=on_speed_change
        )
        slider.pack(fill="x", pady=(2, 8))

        voice_row = tk.Frame(card_voice, bg=sub_card_bg)
        voice_row.pack(fill="x", pady=(2, 0))

        voice_lbl = tk.Label(
            voice_row,
            text=self._tr("voice_label"),
            font=("Segoe UI", 11, "bold"),
            fg=text_label,
            bg=sub_card_bg
        )
        voice_lbl.pack(side="left")

        en_voices = {
            "Ava (Natural US Female - HD)": "en-US-AvaMultilingualNeural",
            "Andrew (Natural US Male - HD)": "en-US-AndrewMultilingualNeural",
            "Brian (Warm US Male - HD)": "en-US-BrianMultilingualNeural",
            "Emma (Clear US Female - HD)": "en-US-EmmaMultilingualNeural",
            "Sonia (Natural UK Female - HD)": "en-GB-SoniaNeural",
            "Ryan (Natural UK Male - HD)": "en-GB-RyanNeural"
        }
        da_voices = {
            "Christel (Naturlig DK Kvinde - HD)": "da-DK-ChristelNeural",
            "Jeppe (Naturlig DK Mand - HD)": "da-DK-JeppeNeural",
        }
        voice_var = tk.StringVar()
        try_state = {}

        def sync_voice_combo_for_lang():
            if try_state.get("var") is not None:
                try_state["var"].set(self._tr("setup_s2_sample"))
            if self.language_var.get() == "da":
                rev = {v: k for k, v in da_voices.items()}
                voice_combo["values"] = list(da_voices.keys())
                voice_var.set(rev.get(self.tts.da_voice, "Christel (Naturlig DK Kvinde - HD)"))
            else:
                rev = {v: k for k, v in en_voices.items()}
                voice_combo["values"] = list(en_voices.keys())
                voice_var.set(rev.get(self.tts.voice, "Ava (Natural US Female - HD)"))

        def on_voice_selected(event):
            sel = voice_var.get()
            if self.language_var.get() == "da":
                if sel in da_voices:
                    self.tts.da_voice = da_voices[sel]
            else:
                if sel in en_voices:
                    self.tts.voice = en_voices[sel]
            self._save_state_now()
            self.tts.speak(self._tr("sample_voice"))

        voice_combo = ttk.Combobox(
            voice_row,
            textvariable=voice_var,
            values=list(en_voices.keys()),
            state="readonly",
            style="Theme.TCombobox",
            width=28
        )
        voice_combo.pack(side="right")
        voice_combo.bind("<<ComboboxSelected>>", on_voice_selected)

        try_row = tk.Frame(card_voice, bg=sub_card_bg)
        try_row.pack(fill="x", pady=(8, 0))
        try_state["var"] = tk.StringVar(value=self._tr("setup_s2_sample"))
        tk.Entry(try_row, textvariable=try_state["var"], font=("Verdana", 10), bg="#FFFFFF", fg="#0F172A",
                 relief="solid", bd=1).pack(side="left", fill="x", expand=True, padx=(0, 10), ipady=4)

        def try_voice():
            self.tts.speak((try_state["var"].get() or "").strip() or self._tr("setup_s2_sample"))

        try_btn = tk.Button(try_row, text=self._tr("setup_s2_try_btn"), font=("Segoe UI", 11, "bold"), fg="#FFFFFF",
                            bg="#059669", activebackground="#047857", relief="flat", padx=12, pady=5,
                            cursor="hand2", command=try_voice)
        try_btn.pack(side="right")

        refresh_extra_cards = self._build_extra_settings(body, sub_card_bg, border_col, text_main, text_sub)

        # --- Card 2: Custom Mini Mode ---
        card_mini = tk.Frame(
            body,
            bg=mini_card_bg,
            highlightbackground=mini_border,
            highlightthickness=1,
            padx=12,
            pady=10
        )
        card_mini.pack(fill="x", pady=(0, 10))

        sec_mini_lbl = tk.Label(
            card_mini,
            text=self._tr("sec_mini_mode"),
            font=("Segoe UI", 11, "bold"),
            fg="#34D399" if is_dark else "#059669",
            bg=mini_card_bg
        )
        sec_mini_lbl.pack(anchor="w", pady=(0, 4))

        def on_mini_option_changed():
            self._save_state_now()
            if self.mini_mode:
                self._rebuild_mini_toolbar()

        mini_auto_chk = tk.Checkbutton(
            card_mini,
            text=self._tr("mini_auto"),
            variable=self.custom_mini_enabled_var,
            font=("Segoe UI", 11, "bold"),
            fg=text_main,
            bg=mini_card_bg,
            activebackground=mini_card_bg,
            selectcolor=sub_card_bg if is_dark else "#FFFFFF",
            command=on_mini_option_changed
        )
        mini_auto_chk.pack(anchor="w", pady=(0, 4))

        mini_tools_lbl = tk.Label(
            card_mini,
            text=self._tr("mini_tools_label"),
            font=("Segoe UI", 10, "bold"),
            fg=text_label,
            bg=mini_card_bg
        )
        mini_tools_lbl.pack(anchor="w", pady=(2, 3))

        tools_chip_row = tk.Frame(card_mini, bg=mini_card_bg)
        tools_chip_row.pack(fill="x", pady=(0, 6))

        tool_key_map = {
            "read": "tool_read",
            "speak": "tool_speak",
            "words": "tool_words",
            "note": "tool_note",
            "menu": "tool_menu",
        }
        tool_check_widgets = {}
        for t_key, tr_key in tool_key_map.items():
            cb = tk.Checkbutton(
                tools_chip_row,
                text=self._tr(tr_key),
                variable=self.mini_tool_vars[t_key],
                font=("Segoe UI", 10, "bold"),
                fg="#FFFFFF" if is_dark else "#000000",
                bg="#047857" if is_dark else "#DCFCE7",
                activebackground="#065F46" if is_dark else "#BBF7D0",
                activeforeground="#FFFFFF" if is_dark else "#000000",
                selectcolor="#064E3B" if is_dark else "#FFFFFF",
                highlightbackground="#34D399" if is_dark else "#86EFAC",
                highlightthickness=1,
                relief="flat",
                padx=6,
                pady=2,
                command=on_mini_option_changed
            )
            cb.pack(side="left", padx=(0, 4))
            tool_check_widgets[t_key] = cb

        mini_extras_row = tk.Frame(card_mini, bg=mini_card_bg)
        mini_extras_row.pack(fill="x", pady=(2, 6))

        mini_brand_chk = tk.Checkbutton(
            mini_extras_row,
            text=self._tr("mini_show_brand"),
            variable=self.mini_show_brand_var,
            font=("Segoe UI", 10, "bold"),
            fg=text_label,
            bg=mini_card_bg,
            activebackground=mini_card_bg,
            selectcolor=sub_card_bg if is_dark else "#FFFFFF",
            command=on_mini_option_changed
        )
        mini_brand_chk.pack(side="left", padx=(0, 12))

        mini_close_chk = tk.Checkbutton(
            mini_extras_row,
            text=self._tr("mini_show_close"),
            variable=self.mini_show_close_var,
            font=("Segoe UI", 10, "bold"),
            fg=text_label,
            bg=mini_card_bg,
            activebackground=mini_card_bg,
            selectcolor=sub_card_bg if is_dark else "#FFFFFF",
            command=on_mini_option_changed
        )
        mini_close_chk.pack(side="left")

        mini_logo_row = tk.Frame(card_mini, bg=mini_card_bg)
        mini_logo_row.pack(fill="x", pady=(0, 6))
        mini_logo_chk = tk.Checkbutton(
            mini_logo_row,
            text=self._tr("mini_logo_only"),
            variable=self.mini_logo_only_var,
            font=("Segoe UI", 10, "bold"),
            fg=text_label,
            bg=mini_card_bg,
            activebackground=mini_card_bg,
            selectcolor=sub_card_bg if is_dark else "#FFFFFF",
            command=on_mini_option_changed
        )
        mini_logo_chk.pack(side="left")

        def apply_and_preview_mini():
            self.custom_mini_enabled_var.set(True)
            self._save_state_now()
            self.toggle_mini_mode(force_mini=True)

        preview_mini_btn = tk.Button(
            card_mini,
            text=f"↙↗  {self._tr('mini_preview_btn')}",
            font=("Segoe UI", 10, "bold"),
            fg="#065F46",
            bg="#D1FAE5",
            activebackground="#A7F3D0",
            relief="flat",
            padx=10,
            pady=5,
            cursor="hand2",
            command=apply_and_preview_mini
        )
        preview_mini_btn.pack(anchor="e")

        # --- Card 3: Writing & Reading Helpers ---
        card_helpers = tk.Frame(
            body,
            bg=sub_card_bg,
            highlightbackground=border_col,
            highlightthickness=1,
            padx=12,
            pady=10
        )
        card_helpers.pack(fill="x", pady=(0, 6))

        sec_help_lbl = tk.Label(
            card_helpers,
            text=self._tr("sec_helpers"),
            font=("Segoe UI", 11, "bold"),
            fg="#818CF8" if is_dark else "#4F46E5",
            bg=sub_card_bg
        )
        sec_help_lbl.pack(anchor="w", pady=(0, 4))

        def on_math_mode_toggle():
            self.predictor.math_mode = bool(self.math_mode_var.get())
            self._save_state_now()
            if self.words_popup is not None and self.words_popup.win.winfo_exists():
                self.words_popup.refresh_suggestions()
            self.tts.speak(self._tr("math_on") if self.predictor.math_mode else self._tr("math_off"))

        def on_speak_suggestions_toggle():
            self._save_state_now()
            self.tts.speak(
                self._tr("hover_on") if bool(self.speak_suggestions_var.get()) else self._tr("hover_off")
            )

        def on_space_on_word_toggle():
            self._save_state_now()
            self.tts.speak(
                self._tr("space_on") if bool(self.space_on_word_var.get()) else self._tr("space_off")
            )

        math_chk = tk.Checkbutton(
            card_helpers,
            text=self._tr("math_mode"),
            variable=self.math_mode_var,
            font=("Segoe UI", 11, "bold"),
            fg=text_main,
            bg=sub_card_bg,
            activebackground=sub_card_bg,
            selectcolor=card_bg if is_dark else "#FFFFFF",
            command=on_math_mode_toggle
        )
        math_chk.pack(anchor="w", pady=(2, 2))

        hover_chk = tk.Checkbutton(
            card_helpers,
            text=self._tr("hover_speak"),
            variable=self.speak_suggestions_var,
            font=("Segoe UI", 11, "bold"),
            fg=text_main,
            bg=sub_card_bg,
            activebackground=sub_card_bg,
            selectcolor=card_bg if is_dark else "#FFFFFF",
            command=on_speak_suggestions_toggle
        )
        hover_chk.pack(anchor="w", pady=(2, 2))

        space_chk = tk.Checkbutton(
            card_helpers,
            text=self._tr("space_on_word"),
            variable=self.space_on_word_var,
            font=("Segoe UI", 11, "bold"),
            fg=text_main,
            bg=sub_card_bg,
            activebackground=sub_card_bg,
            selectcolor=card_bg if is_dark else "#FFFFFF",
            command=on_space_on_word_toggle
        )
        space_chk.pack(anchor="w", pady=(2, 2))

        def on_system_no_fn_toggle():
            self._set_system_without_function(bool(self.system_without_function_var.get()), save=True, speak_notice=True)

        sys_no_fn_chk = tk.Checkbutton(
            card_helpers,
            text=self._tr("system_off_no_fn"),
            variable=self.system_without_function_var,
            font=("Segoe UI", 11, "bold"),
            fg="#FCA5A5" if is_dark else "#B91C1C",
            bg=sub_card_bg,
            activebackground=sub_card_bg,
            selectcolor=card_bg if is_dark else "#FFFFFF",
            wraplength=460,
            justify="left",
            command=on_system_no_fn_toggle
        )
        sys_no_fn_chk.pack(anchor="w", pady=(6, 2))

        # --- Card 4: Personal / Custom Vocabulary List ---
        card_vocab = tk.Frame(
            body,
            bg=sub_card_bg,
            highlightbackground=border_col,
            highlightthickness=1,
            padx=12,
            pady=10
        )
        card_vocab.pack(fill="x", pady=(4, 6))

        sec_vocab_lbl = tk.Label(
            card_vocab,
            text=self._tr("sec_custom_vocab"),
            font=("Segoe UI", 11, "bold"),
            fg="#10B981" if is_dark else "#059669",
            bg=sub_card_bg
        )
        sec_vocab_lbl.pack(anchor="w", pady=(0, 2))

        desc_vocab_lbl = tk.Label(
            card_vocab,
            text=self._tr("custom_vocab_desc"),
            font=("Segoe UI", 10),
            fg=text_sub,
            bg=sub_card_bg,
            wraplength=465,
            justify="left"
        )
        desc_vocab_lbl.pack(anchor="w", pady=(0, 6))

        vocab_input_row = tk.Frame(card_vocab, bg=sub_card_bg)
        vocab_input_row.pack(fill="x", pady=(0, 6))

        vocab_entry_var = tk.StringVar()
        vocab_entry = tk.Entry(
            vocab_input_row,
            textvariable=vocab_entry_var,
            font=("Segoe UI", 11),
            bg=card_bg,
            fg=text_main,
            insertbackground=text_main,
            relief="solid",
            bd=1
        )
        vocab_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=2)

        vocab_chips_frame = tk.Frame(card_vocab, bg=sub_card_bg)
        vocab_chips_frame.pack(fill="x")

        def rebuild_custom_vocab_chips():
            for child in vocab_chips_frame.winfo_children():
                child.destroy()
            if not self.custom_vocab_words:
                tk.Label(
                    vocab_chips_frame,
                    text=self._tr("custom_vocab_empty"),
                    font=("Segoe UI", 10, "italic"),
                    fg=text_sub,
                    bg=sub_card_bg
                ).pack(anchor="w")
                return

            row_wrap = tk.Frame(vocab_chips_frame, bg=sub_card_bg)
            row_wrap.pack(fill="x")
            cur_row = tk.Frame(row_wrap, bg=sub_card_bg)
            cur_row.pack(fill="x", pady=1)
            chars_in_row = 0

            for w_item in list(self.custom_vocab_words):
                if chars_in_row + len(w_item) > 38 and chars_in_row > 0:
                    cur_row = tk.Frame(row_wrap, bg=sub_card_bg)
                    cur_row.pack(fill="x", pady=1)
                    chars_in_row = 0
                chars_in_row += len(w_item) + 4

                chip = tk.Frame(
                    cur_row,
                    bg="#064E3B" if is_dark else "#ECFDF5",
                    highlightbackground="#10B981" if is_dark else "#A7F3D0",
                    highlightthickness=1,
                    padx=6,
                    pady=2
                )
                chip.pack(side="left", padx=(0, 4), pady=1)

                tk.Label(
                    chip,
                    text=w_item,
                    font=("Segoe UI", 10, "bold"),
                    fg="#6EE7B7" if is_dark else "#065F46",
                    bg="#064E3B" if is_dark else "#ECFDF5"
                ).pack(side="left")

                def _remove_custom_word(target_w=w_item):
                    self.custom_vocab_words = [x for x in self.custom_vocab_words if x != target_w]
                    self.predictor.set_custom_words(self.custom_vocab_words)
                    self._save_state_now()
                    if self.words_popup is not None and self.words_popup.win.winfo_exists():
                        self.words_popup.refresh_suggestions()
                    rebuild_custom_vocab_chips()

                del_lbl = tk.Label(
                    chip,
                    text=" ✕",
                    font=("Segoe UI", 10, "bold"),
                    fg="#FCA5A5" if is_dark else "#DC2626",
                    bg="#064E3B" if is_dark else "#ECFDF5",
                    cursor="hand2"
                )
                del_lbl.pack(side="left")
                del_lbl.bind("<Button-1>", lambda e, fn=_remove_custom_word: fn())

        def add_custom_vocab_word(event=None):
            raw_val = (vocab_entry_var.get() or "").strip()
            if not raw_val:
                return
            if raw_val.lower() not in {x.lower() for x in self.custom_vocab_words}:
                self.custom_vocab_words.insert(0, raw_val)
                self.predictor.set_custom_words(self.custom_vocab_words)
                self._save_state_now()
                if self.words_popup is not None and self.words_popup.win.winfo_exists():
                    self.words_popup.refresh_suggestions()
                self.tts.speak(self._tr("custom_vocab_added", word=raw_val))
            vocab_entry_var.set("")
            rebuild_custom_vocab_chips()

        add_vocab_btn = tk.Button(
            vocab_input_row,
            text=self._tr("add_btn"),
            font=("Segoe UI", 10, "bold"),
            bg="#059669",
            fg="#FFFFFF",
            activebackground="#047857",
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
            command=add_custom_vocab_word
        )
        add_vocab_btn.pack(side="right")
        vocab_entry.bind("<Return>", add_custom_vocab_word)
        rebuild_custom_vocab_chips()

        footer_row = tk.Frame(outer, bg=card_bg)
        footer_row.pack(fill="x", pady=(8, 0))

        footer_lbl = tk.Label(
            footer_row,
            text=self._tr("footer_info"),
            font=("Segoe UI", 10),
            fg=text_sub,
            bg=card_bg,
            justify="left",
            anchor="w",
            wraplength=360
        )
        footer_lbl.pack(side="left")

        rerun_setup_btn = tk.Button(
            footer_row,
            text=self._tr("run_setup_btn"),
            font=("Segoe UI", 10, "bold"),
            fg="#0284C7",
            bg="#E0F2FE",
            activebackground="#BAE6FD",
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2",
            command=lambda: (on_close(), self.open_start_setup(is_first_launch=False))
        )
        rerun_setup_btn.pack(side="right")

        save_state = {"timer": None}

        def save_settings_clicked():
            ok = self._save_state_now()
            if not save_settings_btn.winfo_exists():
                return
            save_settings_btn.config(
                text=self._tr("save_settings_done" if ok else "save_settings_failed"),
                bg="#059669" if ok else "#DC2626")
            if save_state["timer"] is not None:
                win.after_cancel(save_state["timer"])

            def restore():
                save_state["timer"] = None
                if save_settings_btn.winfo_exists():
                    save_settings_btn.config(text=self._tr("save_settings_btn"), bg="#0284C7")

            save_state["timer"] = win.after(2500, restore)

        save_settings_btn = tk.Button(
            footer_row,
            text=self._tr("save_settings_btn"),
            font=("Segoe UI", 11, "bold"),
            fg="#FFFFFF",
            bg="#0284C7",
            activebackground="#0369A1",
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=3,
            cursor="hand2",
            command=save_settings_clicked
        )
        save_settings_btn.pack(side="right", padx=(0, 8))
        # Packed again after the buttons, so a narrow window shortens the text and never hides a button
        footer_lbl.pack_forget()
        footer_lbl.pack(side="left")

        # --- Categories: press a heading to open or close the settings under it. Nothing was removed. ---
        cat_defs = [
            ("cat_reading", "📖", ("sec_lang_voice", "sec_reader")),
            ("cat_appearance", "🎨", ("sec_theme", "sec_bar", "sec_comfort", "sec_order", "sec_tab_order", "sec_mini_mode")),
            ("cat_dictation", "🎙", ("sec_typing",)),
            ("cat_words", "🔤", ("sec_suggest", "sec_helpers", "sec_custom_vocab")),
            ("cat_notepad", "📝", ("sec_llm",)),
            ("cat_other", "⚙", None),
        ]
        key_of = {card_theme: "sec_theme", card_voice: "sec_lang_voice", card_mini: "sec_mini_mode",
                  card_helpers: "sec_helpers", card_vocab: "sec_custom_vocab"}
        all_cards = list(body.pack_slaves())
        cat_cards = {name: [] for name, _i, _k in cat_defs}
        for card_w in all_cards:
            card_key = key_of.get(card_w) or getattr(card_w, "_key", None)
            target = "cat_other"
            for name, _icon, keys in cat_defs:
                if keys and card_key in keys:
                    target = name
            cat_cards[target].append(card_w)
        # Settings always opens with every section closed (press a heading to open it)
        cat_open = {}
        self._settings_cats = cat_open
        cat_btns = {}
        cat_head_bg = "#0C4A6E" if is_dark else "#E0F2FE"
        cat_head_fg = "#E0F2FE" if is_dark else "#0369A1"

        def _layout_cats():
            for card_w in all_cards:
                card_w.pack_forget()
            for name, icon, _keys in cat_defs:
                cards = cat_cards[name]
                if not cards:
                    continue
                opened = cat_open.get(name, False)
                head = cat_btns.get(name)
                if head is None:
                    head = tk.Button(body, font=("Segoe UI", 12, "bold"), fg=cat_head_fg, bg=cat_head_bg,
                                     activebackground=cat_head_bg, activeforeground=cat_head_fg, relief="flat",
                                     anchor="w", padx=12, pady=8, cursor="hand2",
                                     command=lambda n=name: _toggle_cat(n))
                    cat_btns[name] = head
                head.config(text=f"{'▾' if opened else '▸'}   {icon}  {self._tr(name)}")
                head.pack_forget()
                head.pack(fill="x", pady=(0, 6))
                if opened:
                    for card_w in cards:
                        card_w.pack(fill="x", pady=(0, 10))

        def _toggle_cat(name):
            cat_open[name] = not cat_open.get(name, False)
            _layout_cats()

        _layout_cats()

        def refresh_settings_texts():
            _layout_cats()
            is_da = (self.language_var.get() == "da")
            cur_dark = self._is_dark()
            win.title(self._tr("settings_title"))
            heading_lbl.config(text=f"⚙  {self._tr('settings_heading')}")
            sub_lbl.config(text=self._tr("settings_sub"))
            sec_theme_lbl.config(text=self._tr("sec_theme"))
            theme_lbl.config(text=self._tr("theme_label"))
            light_btn.config(text=self._tr("theme_light"))
            dark_btn.config(text=self._tr("theme_dark"))
            theme_follow_chk.config(text=self._tr("theme_follow"))
            sec_lv_lbl.config(text=self._tr("sec_lang_voice"))
            sec_mini_lbl.config(text=self._tr("sec_mini_mode"))
            sec_help_lbl.config(text=self._tr("sec_helpers"))
            menu_lang_lbl.config(text=self._tr("menu_language"))
            speed_lbl.config(text=self._tr("reading_speed", speed=self.tts.speed))
            voice_lbl.config(text=self._tr("voice_label"))
            mini_auto_chk.config(text=self._tr("mini_auto"))
            mini_tools_lbl.config(text=self._tr("mini_tools_label"))
            for t_key, tr_key in tool_key_map.items():
                tool_check_widgets[t_key].config(text=self._tr(tr_key))
            mini_brand_chk.config(text=self._tr("mini_show_brand"))
            mini_close_chk.config(text=self._tr("mini_show_close"))
            mini_logo_chk.config(text=self._tr("mini_logo_only"))
            preview_mini_btn.config(text=f"↙↗  {self._tr('mini_preview_btn')}")
            math_chk.config(text=self._tr("math_mode"))
            hover_chk.config(text=self._tr("hover_speak"))
            space_chk.config(text=self._tr("space_on_word"))
            sys_no_fn_chk.config(text=self._tr("system_off_no_fn"))
            try_btn.config(text=self._tr("setup_s2_try_btn"))
            sec_vocab_lbl.config(text=self._tr("sec_custom_vocab"))
            desc_vocab_lbl.config(text=self._tr("custom_vocab_desc"))
            add_vocab_btn.config(text=self._tr("add_btn"))
            rebuild_custom_vocab_chips()
            footer_lbl.config(text=self._tr("footer_info"))
            rerun_setup_btn.config(text=self._tr("run_setup_btn"))
            if save_state["timer"] is None:
                save_settings_btn.config(text=self._tr("save_settings_btn"))
            lang_combo.set("Dansk (DA)" if is_da else "English (EN)")

            if is_da:
                da_btn.config(bg="#0284C7", fg="#FFFFFF")
                en_btn.config(bg=sub_card_bg, fg=text_label)
            else:
                en_btn.config(bg="#0284C7", fg="#FFFFFF")
                da_btn.config(bg=sub_card_bg, fg=text_label)

            if cur_dark:
                dark_btn.config(bg="#0284C7", fg="#FFFFFF")
                light_btn.config(bg=card_bg, fg=text_label)
            else:
                light_btn.config(bg="#0284C7", fg="#FFFFFF")
                dark_btn.config(bg=card_bg, fg=text_label)

            sync_voice_combo_for_lang()
            refresh_extra_cards()

        def switch_theme(use_dark):
            self.theme_follow_var.set(False)  # a choice made by hand stays
            self._apply_theme_mode(use_dark, save=True, speak_notice=True)
            on_close()
            self.open_settings_popup()

        def switch_lang(target_code):
            self._apply_language_mode(target_code, save=True, speak_notice=True)
            refresh_settings_texts()
            self._refresh_toolbar_ui()

        def on_lang_combo(event):
            chosen = "da" if "Dansk" in lang_combo.get() else "en"
            switch_lang(chosen)

        light_btn.config(command=lambda: switch_theme(False))
        dark_btn.config(command=lambda: switch_theme(True))
        en_btn.config(command=lambda: switch_lang("en"))
        da_btn.config(command=lambda: switch_lang("da"))
        lang_combo.bind("<<ComboboxSelected>>", on_lang_combo)

        refresh_settings_texts()

    # =================================================================
    # START SETUP WIZARD (5 STEPS FOR FIRST-RUN / EXE EXPERIENCE)
    # =================================================================
    def open_start_setup(self, is_first_launch=False):
        """
        5-Step Guided Start Setup:
        1. Smooth cross-fade between 'Welcome' and 'Velkommen', English/Dansk choice, Light/Dark mode & illustration
        2. Language-matched Voice & Reading Speed + audio wave illustration + Try Voice preview
        3. Writing & Reading helpers + suggestion/math illustration
        4. Custom Mini Mode tool selection + live mini bar picture preview
        5. Ready to use screen + badge illustration -> launches the main floating app
        """
        is_dark = self._is_dark()
        wiz_bg = "#0F172A" if is_dark else "#F1F5F9"
        card_bg = "#1E293B" if is_dark else "#FFFFFF"
        panel_bg = "#0F172A" if is_dark else "#F8FAFC"
        mini_panel_bg = "#064E3B" if is_dark else "#F0FDF4"
        mini_panel_border = "#059669" if is_dark else "#BBF7D0"
        border_col = "#334155" if is_dark else "#CBD5E1"
        text_main = "#F8FAFC" if is_dark else "#0F172A"
        text_sub = "#94A3B8" if is_dark else "#64748B"
        text_label = "#E2E8F0" if is_dark else "#334155"

        wiz = tk.Toplevel(self.root)
        wiz.title(self._tr("setup_title"))
        wiz.attributes("-topmost", True)
        wiz.configure(bg=wiz_bg)
        wiz.resizable(True, True)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w_width, w_height = 680, max(560, min(660, sh - 90))
        wx = max(20, (sw - w_width) // 2)
        wy = max(20, (sh - w_height) // 2)
        wiz.geometry(f"{w_width}x{w_height}+{wx}+{wy}")
        wiz.minsize(640, 520)

        state = {
            "step": 1,
            "anim_job": None,
            "phase_t0": time.monotonic(),
            "showing_da": False,
            "closed": False
        }

        def _cancel_anim():
            if state["anim_job"] is not None:
                try:
                    wiz.after_cancel(state["anim_job"])
                except Exception:
                    _swallowed()
                state["anim_job"] = None

        def finish_setup(mark_done=True):
            if state["closed"]:
                return
            state["closed"] = True
            _cancel_anim()
            self.tts.stop()
            if mark_done:
                self.setup_completed = True
            self._save_state_now()
            try:
                wiz.destroy()
            except Exception:
                _swallowed()
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self._refresh_toolbar_ui()
            self.root.after(300, self._sync_suggest_popup)

        wiz.protocol("WM_DELETE_WINDOW", lambda: finish_setup(mark_done=True))

        outer = tk.Frame(
            wiz,
            bg=card_bg,
            highlightbackground=border_col,
            highlightthickness=1,
            padx=26,
            pady=20
        )
        outer.pack(fill="both", expand=True, padx=16, pady=16)

        top_bar = tk.Frame(outer, bg=card_bg)
        top_bar.pack(fill="x", pady=(0, 8))

        step_lbl = tk.Label(
            top_bar,
            text="",
            font=("Segoe UI", 9, "bold"),
            fg="#0284C7",
            bg=card_bg
        )
        step_lbl.pack(side="left")

        dots_frame = tk.Frame(top_bar, bg=card_bg)
        dots_frame.pack(side="right")
        dot_labels = []
        for idx in range(1, 7):
            d = tk.Label(
                dots_frame,
                text="●",
                font=("Segoe UI", 10),
                fg="#475569" if is_dark else "#CBD5E1",
                bg=card_bg,
                padx=2
            )
            d.pack(side="left")
            dot_labels.append(d)

        content_area = tk.Frame(outer, bg=card_bg)
        content_area.pack(fill="both", expand=True)

        nav_bar = tk.Frame(outer, bg=card_bg)
        nav_bar.pack(fill="x", pady=(10, 0))

        back_btn = tk.Button(
            nav_bar,
            text=self._tr("setup_back"),
            font=("Segoe UI", 9, "bold"),
            fg=text_label,
            bg=panel_bg,
            activebackground=border_col,
            relief="flat",
            padx=14,
            pady=7,
            cursor="hand2"
        )
        back_btn.pack(side="left")

        next_btn = tk.Button(
            nav_bar,
            text=self._tr("setup_next"),
            font=("Segoe UI", 9, "bold"),
            fg="#FFFFFF",
            bg="#0284C7",
            activebackground="#0369A1",
            relief="flat",
            padx=18,
            pady=7,
            cursor="hand2"
        )
        next_btn.pack(side="right")

        def _blend_hex(c1, c2, t):
            t = max(0.0, min(1.0, t))
            r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
            r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
            r = int(r1 + (r2 - r1) * t)
            g = int(g1 + (g2 - g1) * t)
            b = int(b1 + (b2 - b1) * t)
            return f"#{r:02x}{g:02x}{b:02x}"

        def _draw_setup_picture(parent, kind):
            """Draws a clean custom vector picture/illustration inside the setup wizard."""
            pic = tk.Canvas(
                parent,
                height=86,
                bg=panel_bg,
                highlightbackground=border_col,
                highlightthickness=1
            )
            pic.pack(fill="x", pady=(0, 10))

            def _render_pic(event=None):
                pic.delete("all")
                w = max(320, pic.winfo_width())
                mid_y = 43

                if kind == "welcome_theme":
                    left_x = w // 4
                    self._draw_rounded_rect(pic, left_x - 52, 18, left_x - 4, 68, radius=8, fill="#DBEAFE", outline="#0284C7", width=2)
                    self._draw_rounded_rect(pic, left_x + 4, 18, left_x + 52, 68, radius=8, fill="#DCFCE7", outline="#059669", width=2)
                    pic.create_line(left_x - 38, 32, left_x - 16, 32, fill="#1E40AF", width=3, capstyle="round")
                    pic.create_line(left_x - 38, 44, left_x - 18, 44, fill="#1E40AF", width=3, capstyle="round")
                    pic.create_line(left_x + 16, 32, left_x + 38, 32, fill="#065F46", width=3, capstyle="round")
                    pic.create_line(left_x + 16, 44, left_x + 34, 44, fill="#065F46", width=3, capstyle="round")

                    right_x = (w * 3) // 4
                    pic.create_oval(right_x - 54, 23, right_x - 14, 63, fill="#FDE047", outline="#EAB308", width=2)
                    pic.create_oval(right_x + 14, 23, right_x + 54, 63, fill="#1E293B", outline="#94A3B8", width=2)
                    pic.create_oval(right_x + 24, 19, right_x + 58, 53, fill=panel_bg, outline=panel_bg)

                elif kind == "voice_wave":
                    sx0 = 42
                    self._draw_rounded_rect(pic, sx0, 26, sx0 + 22, 60, radius=6, fill="#0284C7", outline="#0284C7")
                    pic.create_polygon(sx0 + 20, 26, sx0 + 42, 14, sx0 + 42, 72, sx0 + 20, 60, fill="#0284C7", outline="#0284C7")
                    bar_heights = [14, 26, 42, 54, 38, 48, 30, 52, 36, 22, 44, 28, 18]
                    bar_colors = ["#38BDF8", "#34D399", "#818CF8", "#FBBF24", "#38BDF8", "#34D399"]
                    start_bx = sx0 + 62
                    gap = max(14, (w - start_bx - 36) // len(bar_heights))
                    for i, bh in enumerate(bar_heights):
                        bx = start_bx + i * gap
                        col = bar_colors[i % len(bar_colors)]
                        pic.create_line(bx, mid_y - bh // 2, bx, mid_y + bh // 2, fill=col, width=6, capstyle="round")

                elif kind == "helpers_cards":
                    chips = [("word", "#EEF2FF", "#4F46E5"), ("clear", "#ECFDF5", "#059669"), ("math", "#FFFBEB", "#D97706")]
                    cx_cur = 36
                    for label_txt, c_bg, c_fg in chips:
                        self._draw_rounded_rect(pic, cx_cur, 24, cx_cur + 84, 60, radius=12, fill=c_bg, outline=c_fg, width=2)
                        pic.create_text(cx_cur + 42, 42, text=label_txt, font=("Segoe UI", 10, "bold"), fill=c_fg)
                        cx_cur += 98
                    px = min(w - 60, cx_cur + 16)
                    pic.create_polygon(px, 24, px, 64, px + 14, 52, px + 28, 52, fill="#0284C7", outline="#FFFFFF", width=1)

                elif kind == "mini_preview":
                    bar_w = min(w - 48, 456)
                    bx1 = (w - bar_w) // 2
                    bx2 = bx1 + bar_w
                    self._draw_rounded_rect(pic, bx1, 14, bx2, 72, radius=20, fill=card_bg, outline="#10B981", width=2)
                    active_tools = [k for k, v in self.mini_tool_vars.items() if bool(v.get())] if bool(self.custom_mini_enabled_var.get()) else ["read", "words"]
                    if not active_tools:
                        active_tools = ["read", "words"]
                    active_tools.sort(key=lambda k: self.tool_order.index(k) if k in self.tool_order else 99)
                    logo_only_prev = bool(self.mini_logo_only_var.get()) and bool(self.custom_mini_enabled_var.get())
                    if logo_only_prev:
                        active_tools = []
                    icon_lookup = {"read": ("▶", "#059669"), "speak": ("🎙", "#DC2626"), "words": ("💬", "#4F46E5"), "note": ("📝", "#D97706"), "menu": ("☰", "#334155")}
                    cur_tx = bx1 + 34
                    for tk_name in active_tools:
                        ic, ic_col = icon_lookup.get(tk_name, ("▶", "#059669"))
                        self._draw_rounded_rect(pic, cur_tx - 17, 23, cur_tx + 17, 63, radius=10, fill=panel_bg, outline=ic_col, width=2)
                        pic.create_text(cur_tx, 43, text=ic, font=("Segoe UI Emoji", 11), fill=ic_col)
                        cur_tx += 44
                    if bool(self.mini_show_brand_var.get()) or logo_only_prev:
                        pic.logo = make_toolbar_logo(34, bool(is_dark))  # kept, or Tk drops the picture
                        if pic.logo is not None:
                            pic.create_image(min(bx2 - 64, cur_tx + 12), 43, image=pic.logo)
                    if bool(self.mini_show_close_var.get()):
                        c_x = bx2 - 26
                        x_col = "#FFFFFF" if is_dark else "#64748B"
                        r_bg = "#334155" if is_dark else "#F1F5F9"
                        pic.create_oval(c_x - 11, 18, c_x + 11, 40, fill=r_bg, outline="#0284C7", width=1.5)
                        pic.create_text(c_x, 29, text="↗↙", font=("Segoe UI", 7, "bold"), fill="#38BDF8")
                        pic.create_oval(c_x - 11, 46, c_x + 11, 68, fill=r_bg, outline=border_col, width=1.5)
                        pic.create_text(c_x, 57, text="✕", font=("Segoe UI", 8, "bold"), fill=x_col)

                elif kind == "ready_badge":
                    mid_x = w // 2
                    pic.create_oval(mid_x - 28, 15, mid_x + 28, 71, fill="#10B981", outline="#059669", width=2)
                    pic.create_line(mid_x - 11, 43, mid_x - 3, 52, mid_x + 12, 34, fill="#FFFFFF", width=5, capstyle="round", joinstyle="round")
                    pic.create_text(mid_x - 68, 30, text="✦", font=("Segoe UI", 16, "bold"), fill="#F59E0B")
                    pic.create_text(mid_x + 68, 56, text="✦", font=("Segoe UI", 16, "bold"), fill="#38BDF8")

            pic.bind("<Configure>", _render_pic)
            wiz.after(20, _render_pic)

        def render_step(step_num):
            state["step"] = step_num
            _cancel_anim()
            wiz.title(self._tr("setup_title"))
            step_lbl.config(text=self._tr("setup_step_of", step=step_num))
            for idx, d in enumerate(dot_labels, start=1):
                d.config(fg="#0284C7" if idx <= step_num else ("#475569" if is_dark else "#CBD5E1"))

            for child in content_area.winfo_children():
                child.destroy()

            if step_num > 1:
                back_btn.config(text=self._tr("setup_back"), state="normal")
            else:
                back_btn.config(text=self._tr("setup_back"), state="disabled")

            if step_num < 6:
                next_btn.config(
                    text=self._tr("setup_next"),
                    bg="#0284C7",
                    activebackground="#0369A1",
                    command=lambda: render_step(step_num + 1)
                )
            else:
                next_btn.config(
                    text=self._tr("setup_finish"),
                    bg="#059669",
                    activebackground="#047857",
                    command=lambda: finish_setup(mark_done=True)
                )

            back_btn.config(command=lambda: render_step(max(1, step_num - 1)))

            if step_num == 1:
                _draw_setup_picture(content_area, "welcome_theme")

                hero_canvas = tk.Canvas(
                    content_area,
                    height=74,
                    bg=card_bg,
                    highlightthickness=0
                )
                hero_canvas.pack(fill="x", pady=(0, 2))

                title_item = hero_canvas.create_text(
                    220, 37,
                    text="Welcome",
                    font=("Segoe UI", 24, "bold"),
                    fill=text_main
                )

                sub_lbl = tk.Label(
                    content_area,
                    text=self._tr("setup_s1_sub"),
                    font=("Segoe UI", 10),
                    fg=text_sub,
                    bg=card_bg,
                    wraplength=560,
                    justify="center"
                )
                sub_lbl.pack(pady=(0, 10))

                cards_row = tk.Frame(content_area, bg=card_bg)
                cards_row.pack(fill="x", padx=8, pady=(0, 8))
                cards_row.grid_columnconfigure(0, weight=1, uniform="lang_cards")
                cards_row.grid_columnconfigure(1, weight=1, uniform="lang_cards")

                en_card = tk.Frame(cards_row, bg=panel_bg, padx=14, pady=12, cursor="hand2")
                en_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
                en_title = tk.Label(en_card, text="🇬🇧  English", font=("Segoe UI", 12, "bold"), bg=panel_bg, fg=text_main, cursor="hand2")
                en_title.pack(anchor="w")
                en_sub = tk.Label(
                    en_card,
                    text="English voice, spelling & dictionary",
                    font=("Segoe UI", 8),
                    bg=panel_bg,
                    fg=text_sub,
                    wraplength=230,
                    justify="left",
                    cursor="hand2"
                )
                en_sub.pack(anchor="w", pady=(3, 0))

                da_card = tk.Frame(cards_row, bg=panel_bg, padx=14, pady=12, cursor="hand2")
                da_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
                da_title = tk.Label(da_card, text="🇩🇰  Dansk", font=("Segoe UI", 12, "bold"), bg=panel_bg, fg=text_main, cursor="hand2")
                da_title.pack(anchor="w")
                da_sub = tk.Label(
                    da_card,
                    text="Dansk stemme, ordforslag & ordbog",
                    font=("Segoe UI", 8),
                    bg=panel_bg,
                    fg=text_sub,
                    wraplength=230,
                    justify="left",
                    cursor="hand2"
                )
                da_sub.pack(anchor="w", pady=(3, 0))

                theme_strip = tk.Frame(content_area, bg=panel_bg, highlightbackground=border_col, highlightthickness=1, padx=12, pady=8)
                theme_strip.pack(fill="x", padx=8)

                t_mode_lbl = tk.Label(theme_strip, text=self._tr("theme_label"), font=("Segoe UI", 9, "bold"), fg=text_label, bg=panel_bg)
                t_mode_lbl.pack(side="left")

                t_light_btn = tk.Button(theme_strip, text=self._tr("theme_light"), font=("Segoe UI", 8, "bold"), relief="flat", padx=10, pady=3, cursor="hand2")
                t_dark_btn = tk.Button(theme_strip, text=self._tr("theme_dark"), font=("Segoe UI", 8, "bold"), relief="flat", padx=10, pady=3, cursor="hand2")
                t_dark_btn.pack(side="right")
                t_light_btn.pack(side="right", padx=(0, 4))

                def refresh_lang_cards():
                    is_da = (self.language_var.get() == "da")
                    sel_bg = "#172554" if is_dark else "#EFF6FF"
                    sel_fg = "#93C5FD" if is_dark else "#0369A1"
                    if is_da:
                        da_card.config(bg=sel_bg, highlightbackground="#0284C7", highlightthickness=2)
                        da_title.config(bg=sel_bg, fg=sel_fg)
                        da_sub.config(bg=sel_bg)
                        en_card.config(bg=panel_bg, highlightbackground=border_col, highlightthickness=1)
                        en_title.config(bg=panel_bg, fg=text_main)
                        en_sub.config(bg=panel_bg)
                    else:
                        en_card.config(bg=sel_bg, highlightbackground="#0284C7", highlightthickness=2)
                        en_title.config(bg=sel_bg, fg=sel_fg)
                        en_sub.config(bg=sel_bg)
                        da_card.config(bg=panel_bg, highlightbackground=border_col, highlightthickness=1)
                        da_title.config(bg=panel_bg, fg=text_main)
                        da_sub.config(bg=panel_bg)
                    sub_lbl.config(text=self._tr("setup_s1_sub"))
                    step_lbl.config(text=self._tr("setup_step_of", step=1))
                    back_btn.config(text=self._tr("setup_back"))
                    next_btn.config(text=self._tr("setup_next"))
                    t_mode_lbl.config(text=self._tr("theme_label"))
                    t_light_btn.config(text=self._tr("theme_light"))
                    t_dark_btn.config(text=self._tr("theme_dark"))
                    if self._is_dark():
                        t_dark_btn.config(bg="#0284C7", fg="#FFFFFF")
                        t_light_btn.config(bg=card_bg, fg=text_label)
                    else:
                        t_light_btn.config(bg="#0284C7", fg="#FFFFFF")
                        t_dark_btn.config(bg=card_bg, fg=text_label)

                def select_setup_lang(code):
                    self._apply_language_mode(code, save=True, speak_notice=False)
                    refresh_lang_cards()

                def select_setup_theme(use_dark):
                    self.theme_follow_var.set(False)
                    self.dark_mode_var.set(bool(use_dark))
                    self._save_state_now()
                    self._refresh_toolbar_ui()
                    _cancel_anim()
                    wiz.destroy()
                    self.open_start_setup(is_first_launch=is_first_launch)

                for w_en in (en_card, en_title, en_sub):
                    w_en.bind("<Button-1>", lambda e: select_setup_lang("en"))
                for w_da in (da_card, da_title, da_sub):
                    w_da.bind("<Button-1>", lambda e: select_setup_lang("da"))
                t_light_btn.config(command=lambda: select_setup_theme(False))
                t_dark_btn.config(command=lambda: select_setup_theme(True))

                refresh_lang_cards()

                state["phase_t0"] = time.monotonic()

                def _animate_welcome():
                    if state["closed"] or state["step"] != 1 or not hero_canvas.winfo_exists():
                        return
                    cycle = 10.0
                    elapsed = (time.monotonic() - state["phase_t0"]) % cycle
                    if elapsed < 4.2:
                        word = "Welcome"
                        alpha = 1.0
                        y_off = 0.0
                    elif elapsed < 5.0:
                        p = (elapsed - 4.2) / 0.8
                        word = "Welcome"
                        alpha = 1.0 - p
                        y_off = -6.0 * p
                    elif elapsed < 5.8:
                        p = (elapsed - 5.0) / 0.8
                        word = "Velkommen"
                        alpha = p
                        y_off = 6.0 * (1.0 - p)
                    elif elapsed < 9.2:
                        word = "Velkommen"
                        alpha = 1.0
                        y_off = 0.0
                    else:
                        p = (elapsed - 9.2) / 0.8
                        word = "Velkommen"
                        alpha = 1.0 - p
                        y_off = -6.0 * p

                    col = _blend_hex(card_bg, text_main, alpha)
                    cw = max(260, hero_canvas.winfo_width() // 2)
                    hero_canvas.coords(title_item, cw, 37 + y_off)
                    hero_canvas.itemconfig(title_item, text=word, fill=col)
                    state["anim_job"] = wiz.after(33, _animate_welcome)

                _animate_welcome()

            elif step_num == 2:
                _draw_setup_picture(content_area, "voice_wave")

                tk.Label(
                    content_area,
                    text=self._tr("setup_s2_title"),
                    font=("Segoe UI", 14, "bold"),
                    fg=text_main,
                    bg=card_bg
                ).pack(anchor="w", pady=(0, 2))

                tk.Label(
                    content_area,
                    text=self._tr("setup_s2_sub"),
                    font=("Segoe UI", 10),
                    fg=text_sub,
                    bg=card_bg,
                    wraplength=580,
                    justify="left"
                ).pack(anchor="w", pady=(0, 10))

                box = tk.Frame(
                    content_area,
                    bg=panel_bg,
                    highlightbackground=border_col,
                    highlightthickness=1,
                    padx=14,
                    pady=12
                )
                box.pack(fill="x", pady=(0, 10))

                v_row = tk.Frame(box, bg=panel_bg)
                v_row.pack(fill="x", pady=(0, 8))

                tk.Label(
                    v_row,
                    text=self._tr("voice_label"),
                    font=("Segoe UI", 9, "bold"),
                    fg=text_label,
                    bg=panel_bg
                ).pack(side="left")

                en_voices = {
                    "Ava (Natural US Female - HD)": "en-US-AvaMultilingualNeural",
                    "Andrew (Natural US Male - HD)": "en-US-AndrewMultilingualNeural",
                    "Brian (Warm US Male - HD)": "en-US-BrianMultilingualNeural",
                    "Emma (Clear US Female - HD)": "en-US-EmmaMultilingualNeural",
                    "Sonia (Natural UK Female - HD)": "en-GB-SoniaNeural",
                    "Ryan (Natural UK Male - HD)": "en-GB-RyanNeural"
                }
                da_voices = {
                    "Christel (Naturlig DK Kvinde - HD)": "da-DK-ChristelNeural",
                    "Jeppe (Naturlig DK Mand - HD)": "da-DK-JeppeNeural",
                }
                is_da = (self.language_var.get() == "da")
                active_map = da_voices if is_da else en_voices
                rev_map = {v: k for k, v in active_map.items()}
                cur_voice = self.tts.da_voice if is_da else self.tts.voice
                default_label = "Christel (Naturlig DK Kvinde - HD)" if is_da else "Ava (Natural US Female - HD)"
                v_var = tk.StringVar(value=rev_map.get(cur_voice, default_label))

                def on_v_change(event=None):
                    sel = v_var.get()
                    if is_da and sel in da_voices:
                        self.tts.da_voice = da_voices[sel]
                    elif not is_da and sel in en_voices:
                        self.tts.voice = en_voices[sel]
                    self._save_state_now()

                v_combo = ttk.Combobox(
                    v_row,
                    textvariable=v_var,
                    values=list(active_map.keys()),
                    state="readonly",
                    width=34
                )
                v_combo.pack(side="right")
                v_combo.bind("<<ComboboxSelected>>", on_v_change)

                sp_lbl = tk.Label(
                    box,
                    text=self._tr("reading_speed", speed=self.tts.speed),
                    font=("Segoe UI", 9, "bold"),
                    fg=text_label,
                    bg=panel_bg
                )
                sp_lbl.pack(anchor="w", pady=(2, 2))

                def on_sp_change(val):
                    self.tts.speed = float(val)
                    sp_lbl.config(text=self._tr("reading_speed", speed=self.tts.speed))
                    self._schedule_autosave()

                sp_slider = ttk.Scale(
                    box,
                    from_=0.5,
                    to=2.0,
                    value=self.tts.speed,
                    orient="horizontal",
                    command=on_sp_change
                )
                sp_slider.pack(fill="x", pady=(2, 2))

                tk.Checkbutton(
                    box,
                    text=self._tr("setup_online_voices"),
                    variable=self.online_voices_var,
                    command=self._on_online_voices_toggled,
                    font=("Segoe UI", 10, "bold"),
                    fg=text_label,
                    bg=panel_bg,
                    activebackground=panel_bg,
                    selectcolor=panel_bg,
                    wraplength=560,
                    justify="left"
                ).pack(anchor="w", pady=(8, 2))
                tk.Label(
                    box,
                    text=self._tr("setup_online_note"),
                    font=("Segoe UI", 9),
                    fg=text_sub,
                    bg=panel_bg,
                    wraplength=560,
                    justify="left"
                ).pack(anchor="w")

                try_card = tk.Frame(
                    content_area,
                    bg=mini_panel_bg,
                    highlightbackground=mini_panel_border,
                    highlightthickness=1,
                    padx=12,
                    pady=10
                )
                try_card.pack(fill="x")

                sample_var = tk.StringVar(value=self._tr("setup_s2_sample"))
                sample_entry = tk.Entry(
                    try_card,
                    textvariable=sample_var,
                    font=("Verdana", 10),
                    bg="#FFFFFF",
                    fg="#0F172A",
                    relief="solid",
                    bd=1
                )
                sample_entry.pack(side="left", fill="x", expand=True, padx=(0, 10), ipady=4)

                def play_sample():
                    on_v_change()
                    txt = (sample_var.get() or "").strip() or self._tr("setup_s2_sample")
                    self.tts.speak(txt)

                tk.Button(
                    try_card,
                    text=self._tr("setup_s2_try_btn"),
                    font=("Segoe UI", 9, "bold"),
                    fg="#FFFFFF",
                    bg="#059669",
                    activebackground="#047857",
                    relief="flat",
                    padx=12,
                    pady=5,
                    cursor="hand2",
                    command=play_sample
                ).pack(side="right")

            elif step_num == 3:
                _draw_setup_picture(content_area, "helpers_cards")

                tk.Label(
                    content_area,
                    text=self._tr("setup_s3_title"),
                    font=("Segoe UI", 14, "bold"),
                    fg=text_main,
                    bg=card_bg
                ).pack(anchor="w", pady=(0, 2))

                tk.Label(
                    content_area,
                    text=self._tr("setup_s3_sub"),
                    font=("Segoe UI", 10),
                    fg=text_sub,
                    bg=card_bg,
                    wraplength=580,
                    justify="left"
                ).pack(anchor="w", pady=(0, 10))

                card = tk.Frame(
                    content_area,
                    bg=panel_bg,
                    highlightbackground=border_col,
                    highlightthickness=1,
                    padx=14,
                    pady=12
                )
                card.pack(fill="x")

                def save_helpers():
                    self.predictor.math_mode = bool(self.math_mode_var.get())
                    self._save_state_now()

                tk.Label(
                    card, text=self._tr("sec_suggest"), font=("Segoe UI", 10, "bold"),
                    fg="#0284C7", bg=panel_bg
                ).pack(anchor="w", pady=(0, 2))
                for value in ("follow", "panel"):
                    tk.Radiobutton(
                        card,
                        text=self._tr("suggest_" + value),
                        value=value,
                        variable=self.suggest_mode_var,
                        font=("Segoe UI", 9, "bold"),
                        fg=text_main,
                        bg=panel_bg,
                        activebackground=panel_bg,
                        selectcolor=card_bg if is_dark else "#FFFFFF",
                        wraplength=540,
                        justify="left",
                        command=save_helpers
                    ).pack(anchor="w", pady=(0, 2))
                tk.Frame(card, bg=border_col, height=1).pack(fill="x", pady=8)

                tk.Checkbutton(
                    card,
                    text=self._tr("hover_speak"),
                    variable=self.speak_suggestions_var,
                    font=("Segoe UI", 9, "bold"),
                    fg=text_main,
                    bg=panel_bg,
                    activebackground=panel_bg,
                    selectcolor=card_bg if is_dark else "#FFFFFF",
                    wraplength=540,
                    justify="left",
                    command=save_helpers
                ).pack(anchor="w", pady=(0, 8))

                tk.Checkbutton(
                    card,
                    text=self._tr("space_on_word"),
                    variable=self.space_on_word_var,
                    font=("Segoe UI", 9, "bold"),
                    fg=text_main,
                    bg=panel_bg,
                    activebackground=panel_bg,
                    selectcolor=card_bg if is_dark else "#FFFFFF",
                    wraplength=540,
                    justify="left",
                    command=save_helpers
                ).pack(anchor="w", pady=(0, 8))

                tk.Checkbutton(
                    card,
                    text=self._tr("math_mode"),
                    variable=self.math_mode_var,
                    font=("Segoe UI", 9, "bold"),
                    fg=text_main,
                    bg=panel_bg,
                    activebackground=panel_bg,
                    selectcolor=card_bg if is_dark else "#FFFFFF",
                    wraplength=540,
                    justify="left",
                    command=save_helpers
                ).pack(anchor="w")

            elif step_num == 4:
                _draw_setup_picture(content_area, "mini_preview")

                tk.Label(
                    content_area,
                    text=self._tr("setup_s4_title"),
                    font=("Segoe UI", 14, "bold"),
                    fg=text_main,
                    bg=card_bg
                ).pack(anchor="w", pady=(0, 2))

                tk.Label(
                    content_area,
                    text=self._tr("setup_s4_sub"),
                    font=("Segoe UI", 9),
                    fg=text_sub,
                    bg=card_bg
                ).pack(anchor="w", pady=(0, 8))

                card = tk.Frame(
                    content_area,
                    bg=mini_panel_bg,
                    highlightbackground=mini_panel_border,
                    highlightthickness=1,
                    padx=14,
                    pady=10
                )
                card.pack(fill="x")

                def _refresh_step4_mini():
                    self._save_state_now()
                    if self.mini_mode:
                        self._rebuild_mini_toolbar()
                    render_step(4)

                tk.Checkbutton(
                    card,
                    text=self._tr("mini_auto"),
                    variable=self.custom_mini_enabled_var,
                    font=("Segoe UI", 9, "bold"),
                    fg=text_main,
                    bg=mini_panel_bg,
                    activebackground=mini_panel_bg,
                    selectcolor=panel_bg if is_dark else "#FFFFFF",
                    command=_refresh_step4_mini
                ).pack(anchor="w", pady=(0, 6))

                tk.Label(
                    card,
                    text=self._tr("mini_tools_label"),
                    font=("Segoe UI", 8, "bold"),
                    fg=text_label,
                    bg=mini_panel_bg
                ).pack(anchor="w", pady=(0, 3))

                chip_row = tk.Frame(card, bg=mini_panel_bg)
                chip_row.pack(fill="x", pady=(0, 8))

                for t_key, tr_key in (
                    ("read", "tool_read"),
                    ("speak", "tool_speak"),
                    ("words", "tool_words"),
                    ("note", "tool_note"),
                    ("menu", "tool_menu"),
                ):
                    tk.Checkbutton(
                        chip_row,
                        text=self._tr(tr_key),
                        variable=self.mini_tool_vars[t_key],
                        font=("Segoe UI", 8, "bold"),
                        fg="#FFFFFF" if is_dark else "#000000",
                        bg="#047857" if is_dark else "#DCFCE7",
                        activebackground="#065F46" if is_dark else "#BBF7D0",
                        activeforeground="#FFFFFF" if is_dark else "#000000",
                        selectcolor="#064E3B" if is_dark else "#FFFFFF",
                        highlightbackground="#34D399" if is_dark else "#86EFAC",
                        highlightthickness=1,
                        relief="flat",
                        padx=7,
                        pady=2,
                        command=_refresh_step4_mini
                    ).pack(side="left", padx=(0, 4))

                extras_row = tk.Frame(card, bg=mini_panel_bg)
                extras_row.pack(fill="x")

                tk.Checkbutton(
                    extras_row,
                    text=self._tr("mini_show_brand"),
                    variable=self.mini_show_brand_var,
                    font=("Segoe UI", 8, "bold"),
                    fg=text_label,
                    bg=mini_panel_bg,
                    activebackground=mini_panel_bg,
                    selectcolor=panel_bg if is_dark else "#FFFFFF",
                    command=_refresh_step4_mini
                ).pack(side="left", padx=(0, 12))

                tk.Checkbutton(
                    extras_row,
                    text=self._tr("mini_show_close"),
                    variable=self.mini_show_close_var,
                    font=("Segoe UI", 8, "bold"),
                    fg=text_label,
                    bg=mini_panel_bg,
                    activebackground=mini_panel_bg,
                    selectcolor=panel_bg if is_dark else "#FFFFFF",
                    command=_refresh_step4_mini
                ).pack(side="left")

            elif step_num == 5:
                self._wizard_customise_step(content_area, wiz, dict(
                    bg=card_bg, panel=panel_bg, border=border_col, main=text_main, sub=text_sub, label=text_label,
                    dark=is_dark))

            elif step_num == 6:
                _draw_setup_picture(content_area, "ready_badge")

                done_card = tk.Frame(
                    content_area,
                    bg=panel_bg,
                    highlightbackground=border_col,
                    highlightthickness=1,
                    padx=20,
                    pady=18
                )
                done_card.pack(fill="both", expand=True)

                tk.Label(
                    done_card,
                    text=self._tr("setup_s5_title"),
                    font=("Segoe UI", 15, "bold"),
                    fg=text_main,
                    bg=panel_bg
                ).pack(pady=(4, 6))

                tk.Label(
                    done_card,
                    text=self._tr("setup_s5_sub"),
                    font=("Segoe UI", 10),
                    fg=text_sub,
                    bg=panel_bg,
                    wraplength=500,
                    justify="center"
                ).pack(pady=(0, 12))

                lang_badge = "🇩🇰 Dansk (DA)" if self.language_var.get() == "da" else "🇬🇧 English (EN)"
                theme_badge = self._tr("theme_dark") if self._is_dark() else self._tr("theme_light")
                tk.Label(
                    done_card,
                    text=f"{lang_badge}  •  {theme_badge}  •  {self.tts.speed:.2f}x",
                    font=("Segoe UI", 9, "bold"),
                    fg="#0284C7",
                    bg="#E0F2FE",
                    padx=12,
                    pady=4
                ).pack()

        render_step(1)

    # =================================================================
    # PICTURE TO READ (SCREEN SNIP / IMAGE FILE -> OCR -> NATURAL TTS)
    # =================================================================
    def on_picture_to_read(self):
        self.root.withdraw()
        if self.words_popup is not None and self.words_popup.win.winfo_exists():
            self.words_popup.win.withdraw()
        time.sleep(0.15)

        snip = tk.Toplevel(self.root)
        snip.overrideredirect(True)
        snip.attributes("-topmost", True)
        snip.attributes("-alpha", 0.28)
        snip.configure(bg="#0284C7")

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        snip.geometry(f"{sw}x{sh}+0+0")

        canvas = tk.Canvas(snip, width=sw, height=sh, bg="#0284C7", highlightthickness=0, cursor="crosshair")
        canvas.pack(fill="both", expand=True)

        canvas.create_text(
            sw // 2, 42,
            text="Drag around the text picture to read aloud  •  Right-click or Esc to cancel  •  'F' to open an image file",
            font=("Segoe UI", 13, "bold"),
            fill="#FFFFFF"
        )

        state = {"x0": 0, "y0": 0, "rect": None}

        def finish_snip(bbox=None, pick_file=False):
            try:
                snip.destroy()
            except Exception:
                _swallowed()
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            if self.words_popup is not None and self.words_popup.win.winfo_exists():
                self.words_popup.win.deiconify()

            if pick_file:
                path = filedialog.askopenfilename(
                    title="Select a Picture with Text to Read",
                    filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.webp"), ("All files", "*.*")]
                )
                if path and os.path.exists(path):
                    self._read_image_file(path)
                return

            if bbox:
                x1, y1, x2, y2 = bbox
                if abs(x2 - x1) > 8 and abs(y2 - y1) > 8:
                    left, top = min(x1, x2), min(y1, y2)
                    right, bottom = max(x1, x2), max(y1, y2)
                    try:
                        img = ImageGrab.grab(bbox=(left, top, right, bottom))
                        self._read_pil_image(img)
                    except Exception as e:
                        print("Screen capture error:", e)

        def on_press(event):
            state["x0"] = event.x
            state["y0"] = event.y
            if state["rect"]:
                canvas.delete(state["rect"])
            state["rect"] = canvas.create_rectangle(
                event.x, event.y, event.x, event.y,
                outline="#FFFFFF", width=3, fill="#38BDF8"
            )

        def on_move(event):
            if state["rect"]:
                canvas.coords(state["rect"], state["x0"], state["y0"], event.x, event.y)

        def on_release(event):
            finish_snip(bbox=(state["x0"], state["y0"], event.x, event.y))

        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_move)
        canvas.bind("<ButtonRelease-1>", on_release)
        canvas.bind("<Button-3>", lambda e: finish_snip(None))
        snip.bind("<Escape>", lambda e: finish_snip(None))
        snip.bind("<Key-f>", lambda e: finish_snip(pick_file=True))
        snip.bind("<Key-F>", lambda e: finish_snip(pick_file=True))
        snip.focus_force()

    def _read_image_file(self, path):
        try:
            img = Image.open(path)
            self._read_pil_image(img)
        except Exception as e:
            print("Image open error:", e)

    def _prepare_ocr_image(self, pil_img):
        rgb = ImageOps.exif_transpose(pil_img).convert("RGB")
        w, h = rgb.size
        if max(w, h) < 1600:
            scale = min(3.0, 1600.0 / max(1, max(w, h)))
            rgb = rgb.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
        return rgb

    def _windows_ocr(self, image, language):
        """Windows' own text recognition in the chosen language. Returns "" if it is not available."""
        if sys.platform != "win32":
            return ""
        try:
            with tempfile.TemporaryDirectory(prefix="dyslexia_ocr_") as folder:
                png = os.path.join(folder, "picture.png")
                out = os.path.join(folder, "text.txt")
                picture = image.copy()
                picture.thumbnail((2500, 2500))  # Windows refuses very large pictures
                picture.save(png, format="PNG")
                # Paths travel as environment variables, so any user name works
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", WINDOWS_OCR_SCRIPT],
                    env=dict(os.environ, DA_PNG=png, DA_OUT=out, DA_LANG=language),
                    capture_output=True, creationflags=0x08000000, timeout=40, check=True
                )
                with open(out, "r", encoding="utf-8-sig") as f:
                    return f.read().strip()
        except Exception as e:
            print("Windows OCR note:", e)
            return ""

    def _read_pil_image(self, pil_img):
        def _ocr_worker():
            enhanced_img = self._prepare_ocr_image(pil_img)
            danish = self.language_var.get() == "da"
            # For Danish, Windows' Danish recognition comes first because it knows æ, ø and å
            extracted = self._windows_ocr(enhanced_img, "da") if danish else ""
            if danish and not extracted and pytesseract is not None:
                try:
                    extracted = pytesseract.image_to_string(enhanced_img, lang="dan").strip()
                except Exception as e:
                    print("Tesseract OCR note:", e)

            try:
                engine = None if extracted else RAPID_OCR.get()
                if engine is not None:
                    img_arr = np.array(enhanced_img)
                    ocr_out, _ = engine(img_arr)
                    if ocr_out:
                        lines = []
                        for item in ocr_out:
                            if len(item) > 1 and item[1].strip():
                                conf = float(item[2]) if len(item) > 2 else 1.0
                                if conf >= 0.45:
                                    lines.append(item[1].strip())
                        extracted = "\n".join(lines).strip()
            except Exception as e:
                LOG.exception("RapidOCR pass failed")
                print("RapidOCR note:", e)

            if not extracted and pytesseract is not None:
                try:
                    tess_lang = "dan" if self.language_var.get() == "da" else "eng"
                    extracted = pytesseract.image_to_string(enhanced_img, lang=tess_lang).strip()
                except Exception as e:
                    print("Tesseract OCR note:", e)

            if not extracted and not danish:
                extracted = self._windows_ocr(enhanced_img, "en")

            if extracted:
                cleaned = self._clean_ocr_text(extracted)
                print("OCR extracted text:", cleaned)
                if cleaned:
                    self.ui.call(lambda t=cleaned: self._start_reading_extracted_text(t))
                else:
                    self.ui.call(lambda: self.tts.speak(self._tr("no_clear_pic_text")))
            else:
                self.ui.call(lambda: self.tts.speak(self._tr("no_pic_text")))

        threading.Thread(target=_ocr_worker, daemon=True).start()

    def _clean_ocr_text(self, raw_text):
        """Repairs common OCR letter mix-ups while keeping numbers, symbols and punctuation."""
        if not raw_text:
            return ""
        known = {w.lower() for w in self.predictor.get_active_vocab()}
        known.update(LOCAL_DICTS["da" if self.predictor.language == "da" else "en"].common)
        if self.predictor.language == "da":
            known.update(COR.forms)

        danish = self.predictor.language == "da"
        ranks = {}
        if danish:
            for position, w in enumerate(self.predictor.da_vocab):
                ranks.setdefault(w.lower(), position)

        def repair(match):
            word = match.group(0)
            if danish:
                restored = restore_danish_letters(word, known, ranks)
                if restored != word:
                    return restored
            if word.lower() in known:
                return word
            for wrong, right in (("rn", "m"), ("vv", "w"), ("cl", "d")):
                fixed = word.replace(wrong, right)
                if fixed != word and fixed.lower() in known:
                    return fixed
            fixed = re.sub(r"(?<=[a-zæøå])I(?=[a-zæøå])", "l", word)
            return fixed if fixed.lower() in known else word

        text = re.sub(r"(\w)-[ \t]*\n[ \t]*([a-zæøå])", r"\1\2", raw_text)  # re-join hyphenated words
        text = re.sub(r"(?<![.!?:])\n(?=[ \t]*[a-zæøå])", " ", text)       # re-join wrapped lines
        text = re.sub(r"[A-Za-zæøåÆØÅöäÖÄáàÁÀ]+", repair, text)
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
        return "\n".join(line for line in lines if any(ch.isalnum() for ch in line))

    def _start_reading_extracted_text(self, text):
        if hasattr(self, "btn_read"):
            self._set_read_button_state(True)
        self._show_reader_banner(text)
        self.tts.speak(text, on_finish=lambda: self.ui.call(self._on_read_finished))

    def _start_drag(self, event):
        self.drag_x = event.x
        self.drag_y = event.y
        root_x, root_y = self.root.winfo_x(), self.root.winfo_y()
        self._drag_off = (event.x_root - root_x, event.y_root - root_y)
        self._drag_to = None
        self._drag_job = None
        self._drag_reader = None
        self._drag_menu = None
        self._dragging = True
        try:  # the open menu hangs under the toolbar: it moves along instead of staying behind
            menu = self.menu_popup
            if menu is not None and menu.winfo_exists():
                self._drag_menu = (menu, menu.winfo_x() - root_x, menu.winfo_y() - root_y)
        except Exception:
            _swallowed()
        pop = self.reader_banner_popup
        try:  # docked reading panel: remember where it sits under the toolbar, so both move as one
            if pop is not None and self.panel_mode != "free" and pop.winfo_exists():
                self._drag_reader = (pop, pop.winfo_x() - root_x, pop.winfo_y() - root_y)
        except Exception:
            _swallowed()

    def _on_drag(self, event):
        off = getattr(self, "_drag_off", None)
        if off is None:
            return
        # The mouse sends far more positions than the screen can draw. Only the newest one is used.
        self._drag_to = (event.x_root - off[0], event.y_root - off[1])
        if self._drag_job is None:
            self._drag_job = self.root.after_idle(self._apply_drag)

    def _apply_drag(self):
        self._drag_job = None
        if self._drag_to is None:
            return
        x, y = self._drag_to
        self.root.geometry(f"+{x}+{y}")
        menu = getattr(self, "_drag_menu", None)
        if menu is not None:
            try:
                if menu[0] is self.menu_popup and menu[0].winfo_exists():
                    menu[0].geometry(f"+{x + menu[1]}+{y + menu[2]}")
            except Exception:
                _swallowed()
        reader = self._drag_reader
        if reader is not None:
            try:
                if reader[0] is self.reader_banner_popup and reader[0].winfo_exists():
                    reader[0].geometry(f"+{x + reader[1]}+{y + reader[2]}")
                    self._reader_anchor = (x, y)
            except Exception:
                _swallowed()

    def _end_drag(self, event=None):
        if not getattr(self, "_dragging", False):
            return
        self._dragging = False
        self._drag_off = None
        if self._drag_job is not None:
            try:
                self.root.after_cancel(self._drag_job)
            except Exception:
                _swallowed()
            self._apply_drag()
        self._drag_reader = None
        self._drag_menu = None
        if self.reader_banner_popup is not None and self.panel_mode != "free":
            self._place_reader()  # tidy up: keeps the panel on the screen near the edges

    def _init_engines_async(self):
        """Nothing heavy loads at start-up. The speech model loads when dictation starts and the text-recognition
        engine with the first picture. A small notice shows while that happens."""
        self.loading = LoadingNotice(
            self.root,
            lambda name: self._tr("loading_dictation" if name == "dictation" else "loading_ocr"),
            lambda name: self._tr("loading_fallback" if name.endswith(":fallback") else "loading_failed"))
        LOADING_HOOK[0] = lambda name, state: self.ui.call(self.loading.update, name, state)

    def _set_read_button_state(self, reading):
        if not hasattr(self, "btn_read"):
            return
        c = self.btn_read["canvas"]
        if not c.winfo_exists():
            return
        if reading:
            self._set_tile(self.btn_read, "■", self._tr("stop_lbl"))
        else:
            self._set_tile(self.btn_read, "▶", self._tr("read_lbl"))

    def on_read_clicked(self):
        if self._is_system_off_without_function():
            return
        if self.tts.is_playing:
            self.tts.stop()
            self._set_read_button_state(False)
            self._close_reader_banner()
            return

        # 1. If the user has text selected inside the app's own Notepad or Grammar output, read that directly
        local_selected = ""
        for widget in (self.notepad_text, getattr(self, "grammar_output_widget", None)):
            if widget is not None:
                try:
                    if widget.winfo_exists():
                        sel = widget.get("sel.first", "sel.last").strip()
                        if sel:
                            local_selected = sel
                            break
                except Exception:
                    _swallowed()

        if local_selected:
            self._set_read_button_state(True)
            self._show_reader_banner(local_selected)
            self.tts.speak(
                local_selected,
                on_finish=lambda: self.ui.call(self._on_read_finished)
            )
            return

        # 2. Otherwise read what is selected in the program the user is working in. The window steps aside, and the
        #    work happens on a helper thread so the window never freezes while it waits for the other program.
        if self._grabbing_selection:
            return
        self._grabbing_selection = True
        self.root.withdraw()
        if self.words_popup is not None and self.words_popup.win.winfo_exists():
            self.words_popup.win.withdraw()
        threading.Thread(target=self._grab_selection_worker, daemon=True, name="read-selection").start()

    def _grab_selection_worker(self):
        selected = ""
        try:
            time.sleep(0.14)  # let the other program take the keyboard focus back
            selected = self._grab_selected_text()
        except Exception:
            LOG.exception("Reading the selected text failed")
        self.ui.call(self._after_selection_grabbed, selected)

    def _grab_selected_text(self):
        """UI Automation first (the clipboard is not touched). If the program does not share its text, the old way:
        Ctrl+C with the whole clipboard saved first and put back afterwards."""
        text = _uia.selected_text()
        if text:
            return text
        with CLIP_LOCK:
            backup = ClipboardBackup()
            prev_clip = backup.text
            # A unique sentinel tells us for sure whether Ctrl+C delivered fresh text
            sentinel = f"__DYSLEXIA_READ_SENTINEL_{int(time.time()*1000)}__"
            try:
                safe_copy(sentinel)
                for mod in ("ctrl", "shift", "alt"):
                    try:
                        keyboard.release(mod)
                    except Exception:
                        _swallowed()
                keyboard.press_and_release("ctrl+c")
                selected_text = ""
                for _ in range(20):
                    time.sleep(0.04)
                    cur = safe_paste(tries=2)
                    if cur and cur != sentinel and cur.strip():
                        selected_text = cur.strip()
                        break
                # No fresh selection: use the text that was on the clipboard before
                if not selected_text and prev_clip and prev_clip != sentinel and prev_clip.strip():
                    selected_text = prev_clip.strip()
                return selected_text
            finally:
                backup.restore()  # pictures and files included

    def _after_selection_grabbed(self, selected_text):
        self._grabbing_selection = False
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        if self.words_popup is not None and self.words_popup.win.winfo_exists():
            self.words_popup.win.deiconify()
        if not selected_text:
            return
        self._set_read_button_state(True)
        self._show_reader_banner(selected_text)
        self.tts.speak(
            selected_text,
            on_finish=lambda: self.ui.call(self._on_read_finished)
        )

    def _on_read_finished(self):
        self._set_read_button_state(False)
        self._close_reader_banner()

    def _set_speak_button_state(self, recording):
        if hasattr(self, "btn_speak") and self.btn_speak["canvas"].winfo_exists():
            c = self.btn_speak["canvas"]
            if recording:
                self._set_tile(self.btn_speak, "⏹", self._tr("listening_lbl"))
            else:
                self._set_tile(self.btn_speak, "🎙", self._tr("speak_lbl"))

        if self.note_dictate_btn is not None and self.note_dictate_btn.winfo_exists():
            if recording:
                self.note_dictate_btn.config(
                    text=self._tr("stop_dictate_btn"),
                    bg="#FEE2E2",
                    fg="#DC2626"
                )
            else:
                self.note_dictate_btn.config(
                    text=self._tr("dictate_btn"),
                    bg="#FEF2F2",
                    fg="#DC2626"
                )

    def _is_notepad_active_or_focused(self):
        if self.notepad_text is None or not self.notepad_text.winfo_exists():
            return False
        if self._dictate_target_notepad:
            return True
        try:
            focused = self.root.focus_get()
            if focused == self.notepad_text:
                return True
        except Exception:
            _swallowed()
        return self.active_drawer == "note"

    def on_speak_clicked(self, target_notepad=False):
        if self._is_system_off_without_function():
            return
        if not self.dictation.is_recording:
            self._dictate_target_notepad = bool(target_notepad) or self._is_notepad_active_or_focused()
            started = self.dictation.start_recording()
            if started is False:
                self._set_speak_button_state(False)
                try:
                    messagebox.showwarning(self._tr("mic_error_title"), self._tr("mic_error_text"),
                                           parent=self.root)
                except Exception:
                    _swallowed()
                return
            self._set_speak_button_state(True)
            # The speech model loads now, while the person talks (first use only)
            threading.Thread(target=self.dictation.load_model, daemon=True, name="load-dictation").start()
        else:
            self._set_speak_button_state(False)
            self.dictation.stop_and_transcribe(
                lambda txt: self.ui.call(lambda: self._insert_dictated_text(txt))
            )

    def _insert_dictated_text(self, text):
        use_notepad = self._dictate_target_notepad
        self._dictate_target_notepad = False
        if not text:
            return

        if use_notepad and self.notepad_text is not None and self.notepad_text.winfo_exists():
            try:
                cur_pos = self.notepad_text.index(tk.INSERT)
                before_char = self.notepad_text.get(f"{cur_pos} - 1 chars", cur_pos) if cur_pos != "1.0" else ""
                leading_space = " " if (before_char and not before_char.isspace()) else ""
                self.notepad_text.insert(tk.INSERT, leading_space + text + " ")
                self.notepad_text.see(tk.INSERT)
                self.notepad_text.focus_set()
                self._schedule_autosave()
                return
            except Exception as e:
                print("Notepad dictation insert note:", e)

        self.root.withdraw()
        use_direct = _sendinput.available() and bool(self.direct_insert_var.get())
        popup = self.words_popup  # it must not mistake our typing for the user's

        def work():
            if popup is not None:
                popup._inserting_word = True
            try:
                for mod in ("ctrl", "shift", "alt", "space"):
                    try:
                        keyboard.release(mod)
                    except Exception:
                        _swallowed()
                time.sleep(0.12)
                done = False
                if use_direct:
                    try:
                        done = _sendinput.type_text(text + " ")
                    except Exception:
                        LOG.exception("Typing the dictated text with SendInput failed")
                if not done:
                    with CLIP_LOCK:
                        backup = ClipboardBackup()
                        try:
                            safe_copy(text + " ")
                            try:
                                keyboard.press_and_release("ctrl+v")
                                time.sleep(0.06)
                                if keyboard.is_pressed("ctrl"):
                                    keyboard.release("ctrl")
                            except Exception:
                                keyboard.write(text + " ", delay=0.005)
                            time.sleep(0.10)
                        finally:
                            backup.restore()
                time.sleep(0.12)
            except Exception:
                LOG.exception("Inserting the dictated text failed")
            finally:
                if popup is not None:
                    popup._inserting_word = False
                self.ui.call(self._after_dictation_insert, popup)

        threading.Thread(target=work, daemon=True, name="insert-dictation").start()

    def _after_dictation_insert(self, popup):
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        try:
            if popup is not None and popup.win.winfo_exists():
                popup.forget_typing()
        except Exception:
            _swallowed()

    def _unregister_global_hotkeys(self):
        for handle in self._hotkey_handles:
            try:
                keyboard.remove_hotkey(handle)
            except Exception:
                _swallowed()
        self._hotkey_handles = []

    def _register_global_hotkeys(self):
        """Every shortcut that is switched on is registered again from self.hotkeys, so a change takes effect at once."""
        self._unregister_global_hotkeys()
        FloatingWordSuggestionsPopup.pick_key_names = frozenset(
            str(self.hotkeys.get(a, "")).split("+")[-1] for a in ("pick1", "pick2", "pick3") if self.hotkeys.get(a))
        picks = {}
        for n, action in enumerate(("pick1", "pick2", "pick3")):
            parts = str(self.hotkeys.get(action, "")).split("+")
            if parts and parts[-1]:
                picks[parts[-1]] = (frozenset(parts[:-1]), n)
        FloatingWordSuggestionsPopup.pick_combos = picks
        FloatingWordSuggestionsPopup.pick_call = self.ui.call
        for action in _hotkeys.ACTIONS:
            combo = self.hotkeys.get(action)
            if not combo or action in ("pick1", "pick2", "pick3"):
                continue  # the pick shortcuts are read from the key stream itself
            try:
                self._hotkey_handles.append(keyboard.add_hotkey(combo, lambda a=action: self._on_hotkey(a)))
            except Exception as e:
                LOG.exception("The %s hotkey (%s) could not be registered", action, combo)
                print("Hotkey registration note:", e)

    def _on_hotkey(self, action):
        """Runs on the keyboard thread: hand over to the window thread. Reading first waits for the keys to be
        let go, because it copies the selected text with Ctrl+C and a held Alt would turn that into another shortcut."""
        if action != "read":
            self.ui.call(lambda: self._do_hotkey(action))
            return

        def wait_then_run():
            deadline = time.monotonic() + 1.5
            try:
                while time.monotonic() < deadline and any(
                        keyboard.is_pressed(k) for k in ("ctrl", "alt", "shift", "windows")):
                    time.sleep(0.03)
            except Exception:
                _swallowed()
            self.ui.call(lambda: self._do_hotkey("read"))
        threading.Thread(target=wait_then_run, daemon=True, name="hotkey-read").start()

    def _do_hotkey(self, action):
        if action in ("speak", "read"):
            if self._is_system_off_without_function():
                return
            if action == "speak":
                self.on_speak_clicked()
            else:
                self.on_read_clicked()
        elif action == "stop":
            self.tts.stop()
            self._set_read_button_state(False)
            self._close_reader_banner()
        elif action == "pause":
            if self.tts.is_playing:
                self.tts.toggle_pause()
        elif action == "words":
            self.toggle_words_popup()
        elif action in ("pick1", "pick2", "pick3"):
            popup = self.words_popup
            if popup is not None and popup.win.winfo_exists():
                popup._pick_shown_word(int(action[-1]) - 1)
        elif action == "toggle" and self.setup_completed:
            if self.root.state() in ("withdrawn", "iconic"):
                self.root.deiconify()
                self.root.attributes("-topmost", True)
            else:
                self.root.withdraw()

    def _hotkey_set(self, action, combo, after=None):
        self.hotkeys[action] = combo
        if action == "speak":
            self.push_to_talk_key = combo
        self._register_global_hotkeys()
        self._save_state_now()
        if after:
            after()

    def _hotkey_reset(self, after=None):
        self.hotkeys = dict(_hotkeys.DEFAULTS)
        self.push_to_talk_key = self.hotkeys["speak"]
        self._register_global_hotkeys()
        self._save_state_now()
        if after:
            after()

    def _hotkey_change(self, action, after=None):
        """A small window asks for the new shortcut; the person simply presses it. Esc cancels."""
        self._unregister_global_hotkeys()  # so the current shortcut does not fire while it is being replaced
        win = tk.Toplevel(self.root)
        win.title(self._tr("hk_capture_title"))
        win.attributes("-topmost", True)
        win.resizable(False, False)
        dark = self._is_dark()
        bg = "#0F172A" if dark else "#F8FAFC"
        fg = "#F8FAFC" if dark else "#0F172A"
        win.configure(bg=bg)
        tk.Label(win, text=self._tr("hk_capture_msg", name=self._tr("hk_" + action)), bg=bg, fg=fg,
                 font=("Segoe UI", 10, "bold"), wraplength=320, justify="left", padx=18, pady=14).pack()
        finished = [False]

        def finish(combo=""):
            if finished[0]:
                return
            finished[0] = True
            try:
                win.destroy()
            except tk.TclError:
                pass
            combo = _hotkeys.normalize(combo)
            if combo and combo != "esc":
                error = _hotkeys.validate(combo, action, self.hotkeys)
                if error:
                    messagebox.showwarning(self._tr("sec_hotkeys"), self._tr("hk_err_" + error), parent=self.root)
                else:
                    self._hotkey_set(action, combo, after)
                    return
            self._register_global_hotkeys()

        tk.Button(win, text=self._tr("hk_cancel"), command=finish, font=("Segoe UI", 9, "bold"), relief="flat",
                  cursor="hand2", padx=12).pack(pady=(0, 12))
        win.protocol("WM_DELETE_WINDOW", finish)
        win.update_idletasks()
        win.geometry("+%d+%d" % (self.root.winfo_rootx() + 40, self.root.winfo_rooty() + 80))

        def work():
            try:
                combo = keyboard.read_hotkey(suppress=False)
            except Exception:
                _swallowed()
                combo = ""
            self.ui.call(finish, combo)
        threading.Thread(target=work, daemon=True, name="hotkey-capture").start()

    def _format_timer(self, total_secs):
        secs = max(0, int(total_secs))
        hours, rem = divmod(secs, 3600)
        mins, sec = divmod(rem, 60)
        return f"{hours:02d}:{mins:02d}:{sec:02d}"

    def set_homework_hms(self, hours=0, minutes=0, seconds=0):
        h = max(0, min(99, int(hours)))
        m = max(0, min(599, int(minutes)))
        s = max(0, min(59, int(seconds)))
        total = (h * 3600) + (m * 60) + s
        if total <= 0:
            total = 60
        self._pause_timer()
        self.timer_total_seconds = total
        self.timer_remaining = self.timer_total_seconds
        self.timer_display_var.set(self._format_timer(self.timer_remaining))

    def set_homework_minutes(self, minutes):
        self.set_homework_hms(hours=0, minutes=minutes, seconds=0)

    def toggle_homework_timer(self):
        if self.timer_running:
            self._pause_timer()
        else:
            if self.timer_remaining <= 0:
                self.timer_remaining = self.timer_total_seconds
            self.timer_running = True
            self._timer_deadline = time.monotonic() + self.timer_remaining
            self.timer_btn_text_var.set(self._tr("pause_btn"))
            if self.timer_after_id is not None:
                try:
                    self.root.after_cancel(self.timer_after_id)
                except Exception:
                    _swallowed()
            self.timer_after_id = self.root.after(200, self._tick_homework_timer)

    def _pause_timer(self):
        self.timer_running = False
        self.timer_btn_text_var.set(self._tr("start_btn"))
        if self.timer_after_id is not None:
            try:
                self.root.after_cancel(self.timer_after_id)
            except Exception:
                _swallowed()
            self.timer_after_id = None

    def reset_homework_timer(self):
        self._pause_timer()
        self.timer_remaining = self.timer_total_seconds
        self.timer_display_var.set(self._format_timer(self.timer_remaining))

    def _tick_homework_timer(self):
        if not self.timer_running:
            return
        left = self._timer_deadline - time.monotonic()
        self.timer_remaining = max(0, int(left + 0.999))
        self.timer_display_var.set(self._format_timer(self.timer_remaining))
        if left > 0:
            self.timer_after_id = self.root.after(200, self._tick_homework_timer)
        else:
            self.timer_running = False
            self.timer_after_id = None
            self.timer_btn_text_var.set(self._tr("start_btn"))
            self.tts.speak(self._tr("timer_done"))

    def _insert_suggestion_into_notepad(self, word, chars_to_erase, add_space):
        if self.notepad_text is None or not self.notepad_text.winfo_exists():
            return False
        try:
            focused = self.root.focus_get()
            if focused != self.notepad_text:
                return False
            if chars_to_erase > 0:
                self.notepad_text.delete(f"insert-{chars_to_erase}c", tk.INSERT)
            self.notepad_text.insert(tk.INSERT, word + (" " if add_space else ""))
            self.notepad_text.see(tk.INSERT)
            self._schedule_autosave()
            return True
        except Exception:
            return False

    def toggle_words_popup(self):
        if self._is_system_off_without_function():
            return
        if self.words_popup is not None and self.words_popup.win.winfo_exists():
            self._words_wanted = False
            self.words_popup.close()
            self.words_popup = None
        else:
            self._open_words_popup()

    def _open_words_popup(self):
            self._words_wanted = True
            self.root._is_dark_mode = self._is_dark()
            self.words_popup = FloatingWordSuggestionsPopup(
                self.root,
                self.predictor,
                self.tts,
                speak_suggestions_var=self.speak_suggestions_var,
                space_on_word_var=self.space_on_word_var,
                on_close_callback=self._words_popup_closed,
                on_insert_to_notepad=self._insert_suggestion_into_notepad,
                follow_caret=self.suggest_mode_var.get() == "follow",
                direct_insert_var=self.direct_insert_var,
                mini_var=self.mini_suggest_var,
                mini_only_var=self.mini_only_var,
                reranker=self._llm_rerank,
                mini_pos_var=self.mini_pos_var
            )
            self.words_popup.on_word_chosen = lambda w: self.root.after(
                800, self._suggest_confusable_help, w, self.language_var.get())
            self._refresh_words_state()

    def toggle_drawer(self, drawer_name):
        if self.active_drawer == drawer_name:
            self._save_state_now()
            self.drawer_frame.pack_forget()
            self._close_drawer_window()
            self.active_drawer = None
            self.notepad_text = None
            self.note_dictate_btn = None
            return

        self._close_drawer_window()
        for child in self.drawer_frame.winfo_children():
            child.destroy()

        self.active_drawer = drawer_name
        free = self.panel_mode == "free" and drawer_name == "note"
        if free:
            self._open_drawer_window()
        else:
            self.drawer_frame.pack(fill="both", expand=True, pady=(6, 0))

        if drawer_name == "note":
            self._render_note_drawer()
            if free:
                self._place_note_window()

    def _render_note_drawer(self):
        is_dark = self._is_dark()
        timer_bg = "#292524" if is_dark else "#FFFBEB"
        timer_border = "#78350F" if is_dark else "#FDE68A"
        timer_title_fg = "#FCD34D" if is_dark else "#92400E"
        timer_num_fg = "#FBBF24" if is_dark else "#B45309"
        preset_bg = "#451A03" if is_dark else "#FEF3C7"
        preset_fg = "#FDE68A" if is_dark else "#92400E"
        entry_bg = "#0F172A" if is_dark else "#FFFDF7"
        entry_fg = "#F8FAFC" if is_dark else "#1E293B"
        tab_bg = "#1E293B" if is_dark else "#FFFFFF"
        tab_fg = "#F8FAFC" if is_dark else "#0F172A"
        border_col = "#334155" if is_dark else "#CBD5E1"
        muted_fg = "#94A3B8" if is_dark else "#475569"

        nb_style = ttk.Style(self._drawer_host())
        try:
            nb_style.theme_use("clam")
        except Exception:
            _swallowed()
        nb_style.configure(
            "Notes.TNotebook",
            background=tab_bg,
            bordercolor=border_col
        )
        nb_style.configure(
            "Notes.TNotebook.Tab",
            background="#0F172A" if is_dark else "#F1F5F9",
            foreground="#CBD5E1" if is_dark else "#334155",
            padding=[8, 4],
            font=("Segoe UI", 8, "bold")
        )
        nb_style.map(
            "Notes.TNotebook.Tab",
            background=[("selected", "#334155" if is_dark else "#FFFFFF")],
            foreground=[("selected", "#FFFFFF" if is_dark else "#0F172A")]
        )

        timer_card = tk.Frame(
            self._drawer_host(),
            bg=timer_bg,
            highlightbackground=timer_border,
            highlightthickness=1,
            padx=10,
            pady=8
        )
        timer_card.pack(fill="x", pady=(0, 8))

        timer_top = tk.Frame(timer_card, bg=timer_bg)
        timer_top.pack(fill="x")

        tk.Label(
            timer_top,
            text=f"⏱ {self._tr('timer_label')}",
            font=("Segoe UI", 9, "bold"),
            fg=timer_title_fg,
            bg=timer_bg
        ).pack(side="left")

        tk.Label(
            timer_top,
            textvariable=self.timer_display_var,
            font=("Segoe UI", 12, "bold"),
            fg=timer_num_fg,
            bg=timer_bg,
            padx=8
        ).pack(side="left")

        tk.Button(
            timer_top,
            text="↺",
            font=("Segoe UI", 9, "bold"),
            bg=preset_bg,
            fg=preset_fg,
            relief="flat",
            padx=6,
            cursor="hand2",
            command=self.reset_homework_timer
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            timer_top,
            textvariable=self.timer_btn_text_var,
            font=("Segoe UI", 8, "bold"),
            bg="#F59E0B",
            fg="#FFFFFF",
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
            command=self.toggle_homework_timer
        ).pack(side="right")

        preset_row = tk.Frame(timer_card, bg=timer_bg)
        preset_row.pack(fill="x", pady=(6, 0))

        for mins in (15, 25, 45):
            tk.Button(
                preset_row,
                text=f"{mins} min",
                font=("Segoe UI", 8, "bold"),
                bg=preset_bg,
                fg=preset_fg,
                relief="flat",
                padx=6,
                pady=2,
                cursor="hand2",
                command=lambda m=mins: self.set_homework_minutes(m)
            ).pack(side="left", padx=(0, 3))

        cur_h, cur_rem = divmod(self.timer_total_seconds, 3600)
        cur_m, cur_s = divmod(cur_rem, 60)

        sec_var = tk.StringVar(value=f"{cur_s:02d}")
        min_var = tk.StringVar(value=f"{cur_m:02d}")
        hr_var = tk.StringVar(value=f"{cur_h:02d}")

        def apply_hms():
            try:
                h_val = int((hr_var.get() or "0").strip())
                m_val = int((min_var.get() or "0").strip())
                s_val = int((sec_var.get() or "0").strip())
                self.set_homework_hms(hours=h_val, minutes=m_val, seconds=s_val)
            except ValueError:
                pass

        tk.Button(
            preset_row,
            text="Set",
            font=("Segoe UI", 8, "bold"),
            bg="#334155" if is_dark else "#E2E8F0",
            fg="#F8FAFC" if is_dark else "#334155",
            relief="flat",
            padx=6,
            pady=1,
            cursor="hand2",
            command=apply_hms
        ).pack(side="right", padx=(4, 0))

        tk.Label(preset_row, text="s", font=("Segoe UI", 8, "bold"), fg=timer_title_fg, bg=timer_bg).pack(side="right")
        tk.Entry(
            preset_row,
            textvariable=sec_var,
            width=3,
            font=("Segoe UI", 8),
            justify="center",
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            relief="solid",
            bd=1
        ).pack(side="right", padx=(1, 2))

        tk.Label(preset_row, text="m", font=("Segoe UI", 8, "bold"), fg=timer_title_fg, bg=timer_bg).pack(side="right")
        tk.Entry(
            preset_row,
            textvariable=min_var,
            width=3,
            font=("Segoe UI", 8),
            justify="center",
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            relief="solid",
            bd=1
        ).pack(side="right", padx=(1, 2))

        tk.Label(preset_row, text="h", font=("Segoe UI", 8, "bold"), fg=timer_title_fg, bg=timer_bg).pack(side="right")
        tk.Entry(
            preset_row,
            textvariable=hr_var,
            width=3,
            font=("Segoe UI", 8),
            justify="center",
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            relief="solid",
            bd=1
        ).pack(side="right", padx=(1, 2))

        notes_tabs = ttk.Notebook(self._drawer_host(), style="Notes.TNotebook")
        notes_tabs.pack(fill="both", expand=True)

        # --- Tab 1: Word Blind Notepad ---
        note_tab = tk.Frame(notes_tabs, bg=tab_bg, padx=6, pady=6)
        notes_tabs.add(note_tab, text=self._tr("note_tab"))

        top_bar = tk.Frame(note_tab, bg=tab_bg)
        top_bar.pack(fill="x", pady=(0, 6))

        tk.Label(
            top_bar,
            text=self._tr("notepad_title"),
            font=("Segoe UI", 10, "bold"),
            fg="#FBBF24" if is_dark else "#B45309",
            bg=tab_bg
        ).pack(side="left")

        def read_note():
            try:
                content = self.notepad_text.get("sel.first", "sel.last")
            except tk.TclError:
                content = self.notepad_text.get("1.0", tk.END)
            clean_content = content.strip()
            if not clean_content:
                return
            self.active_read_widget = self.notepad_text
            self._set_read_button_state(True)
            self._show_reader_banner(clean_content)
            self.tts.speak(clean_content, on_finish=lambda: self.ui.call(self._on_read_finished))

        def dictate_into_note():
            self.on_speak_clicked(target_notepad=True)

        def copy_all():
            pyperclip.copy(self.notepad_text.get("1.0", tk.END).strip())

        da_to_en_mode_var = tk.BooleanVar(value=False)

        def export_note():
            content = self.notepad_text.get("1.0", "end-1c").strip()
            if not content:
                return
            export_content = translate_da_to_en(content) if bool(da_to_en_mode_var.get()) else content
            default_name = "DA_to_EN_Export" if bool(da_to_en_mode_var.get()) else "Dyslexia_Note"
            path = filedialog.asksaveasfilename(
                title=self._tr("export_title"),
                defaultextension=".docx",
                initialfile=default_name,
                filetypes=[("Word Document (*.docx)", "*.docx"), ("Text File (*.txt)", "*.txt")]
            )
            if path:
                try:
                    export_text_to_file(path, export_content)
                    if not self._is_system_off_without_function():
                        self.tts.speak(self._tr("export_done"))
                except Exception as e:
                    print("Note export error:", e)

        def toggle_da_to_en_mode():
            active_da_en = bool(da_to_en_mode_var.get())
            da_en_btn.config(
                bg="#0284C7" if active_da_en else ("#1E3A8A" if is_dark else "#E0F2FE"),
                fg="#FFFFFF" if active_da_en else ("#93C5FD" if is_dark else "#0369A1")
            )

        self.note_dictate_btn = tk.Button(
            top_bar,
            text=self._tr("stop_dictate_btn") if self.dictation.is_recording else self._tr("dictate_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#7F1D1D" if is_dark else ("#FEE2E2" if self.dictation.is_recording else "#FEF2F2"),
            fg="#FCA5A5" if is_dark else "#DC2626",
            relief="flat",
            padx=8,
            cursor="hand2",
            command=dictate_into_note
        )
        self.note_dictate_btn.pack(side="right", padx=2)

        tk.Button(
            top_bar, text=self._tr("read_note_btn"), font=("Segoe UI", 8, "bold"),
            bg="#064E3B" if is_dark else "#ECFDF5", fg="#6EE7B7" if is_dark else "#059669", relief="flat", padx=8, cursor="hand2",
            command=read_note
        ).pack(side="right", padx=2)

        tk.Button(
            top_bar, text=self._tr("copy_all_btn"), font=("Segoe UI", 8, "bold"),
            bg="#334155" if is_dark else "#F1F5F9", fg="#E2E8F0" if is_dark else "#334155", relief="flat", padx=7, cursor="hand2",
            command=copy_all
        ).pack(side="right", padx=2)

        tk.Button(
            top_bar, text=self._tr("export_btn"), font=("Segoe UI", 8, "bold"),
            bg="#1E3A8A" if is_dark else "#E0F2FE", fg="#93C5FD" if is_dark else "#0369A1", relief="flat", padx=7, cursor="hand2",
            command=export_note
        ).pack(side="right", padx=2)

        da_en_btn = tk.Checkbutton(
            top_bar,
            text=self._tr("da_to_en_badge"),
            variable=da_to_en_mode_var,
            indicatoron=False,
            font=("Segoe UI", 8, "bold"),
            bg="#1E3A8A" if is_dark else "#E0F2FE",
            fg="#93C5FD" if is_dark else "#0369A1",
            selectcolor="#0284C7",
            relief="flat",
            padx=6,
            pady=1,
            cursor="hand2",
            command=toggle_da_to_en_mode
        )
        da_en_btn.pack(side="right", padx=2)

        self.notepad_text = tk.Text(
            note_tab,
            height=6,
            width=46,
            font=("Verdana", 11),
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            spacing1=4,
            spacing2=4,
            wrap="word",
            relief="solid",
            bd=1,
            padx=8,
            pady=8
        )
        self.notepad_text.pack(fill="both", expand=True)
        if self.saved_note_content:
            self.notepad_text.insert("1.0", self.saved_note_content)
        self.notepad_text.focus_set()

        note_pred_bar = tk.Frame(note_tab, bg=tab_bg)
        note_pred_bar.pack(fill="x", pady=(6, 0))

        def on_note_key(event):
            self._schedule_autosave()
            for w in note_pred_bar.winfo_children():
                w.destroy()
            text_before = self.notepad_text.get("1.0", tk.INSERT)
            tokens = text_before.split()
            if text_before.endswith(" "):
                last_word = ""
                prev_word = tokens[-1] if tokens else ""
            else:
                last_word = tokens[-1] if tokens else ""
                prev_word = tokens[-2] if len(tokens) >= 2 else ""
            for word in self.predictor.predict(last_word, prev_word=prev_word, limit=5):
                btn = tk.Button(
                    note_pred_bar,
                    text=word,
                    font=("Verdana", 9, "bold"),
                    bg=preset_bg,
                    fg=preset_fg,
                    relief="flat",
                    padx=7,
                    pady=2,
                    cursor="hand2",
                    command=lambda w=word, lw=last_word: complete_in_note(w, lw)
                )
                btn.pack(side="left", padx=2)

        def complete_in_note(word, last_word):
            if last_word:
                self.notepad_text.delete(f"insert-{len(last_word)}c", tk.INSERT)
            suffix = " " if bool(self.space_on_word_var.get()) else ""
            self.notepad_text.insert(tk.INSERT, word + suffix)
            self._schedule_autosave()
            on_note_key(None)

        self.notepad_text.bind("<KeyRelease>", on_note_key)

        # --- Tab 2: To-Do List with Check Marks and Right Scrollbar ---
        todo_tab = tk.Frame(notes_tabs, bg=tab_bg, padx=6, pady=6)
        notes_tabs.add(todo_tab, text=self._tr("todo_tab"))

        todo_input_row = tk.Frame(todo_tab, bg=tab_bg)
        todo_input_row.pack(fill="x", pady=(0, 6))

        todo_var = tk.StringVar()
        todo_entry = tk.Entry(
            todo_input_row,
            textvariable=todo_var,
            font=("Verdana", 9),
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            relief="solid",
            bd=1
        )
        todo_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        todo_scroll_wrap = tk.Frame(todo_tab, bg=entry_bg, height=185)
        todo_scroll_wrap.pack(fill="both", expand=True)
        todo_scroll_wrap.pack_propagate(False)

        todo_canvas = tk.Canvas(
            todo_scroll_wrap,
            bg=entry_bg,
            highlightthickness=0
        )
        todo_scrollbar = tk.Scrollbar(
            todo_scroll_wrap,
            orient="vertical",
            command=todo_canvas.yview,
            width=12
        )
        todo_canvas.configure(yscrollcommand=todo_scrollbar.set)

        todo_scrollbar.pack(side="right", fill="y")
        todo_canvas.pack(side="left", fill="both", expand=True)

        todo_list_frame = tk.Frame(todo_canvas, bg=entry_bg)
        todo_canvas_win = todo_canvas.create_window((0, 0), window=todo_list_frame, anchor="nw")

        def _sync_todo_scrollregion(event=None):
            todo_canvas.configure(scrollregion=todo_canvas.bbox("all"))

        def _sync_todo_width(event):
            todo_canvas.itemconfig(todo_canvas_win, width=event.width)

        todo_list_frame.bind("<Configure>", _sync_todo_scrollregion)
        todo_canvas.bind("<Configure>", _sync_todo_width)

        def _on_todo_mousewheel(event):
            if todo_canvas.winfo_exists():
                todo_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        for w_target in (todo_scroll_wrap, todo_canvas, todo_list_frame):
            w_target.bind("<MouseWheel>", _on_todo_mousewheel)

        todo_footer = tk.Frame(todo_tab, bg=tab_bg)
        todo_footer.pack(fill="x", pady=(6, 0))

        def clear_completed_todos():
            self.todo_items[:] = [it for it in self.todo_items if not it["done"]]
            self._save_state_now()
            rebuild_todo_rows()

        clear_done_btn = tk.Button(
            todo_footer,
            text=self._tr("clear_done_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#7F1D1D" if is_dark else "#FEE2E2",
            fg="#FCA5A5" if is_dark else "#B91C1C",
            relief="flat",
            padx=8,
            pady=2,
            cursor="hand2",
            command=clear_completed_todos
        )

        def rebuild_todo_rows():
            for child in todo_list_frame.winfo_children():
                child.destroy()
            for item in self.todo_items:
                row = tk.Frame(todo_list_frame, bg=entry_bg, pady=2)
                row.pack(fill="x", pady=1)
                row.bind("<MouseWheel>", _on_todo_mousewheel)

                def toggle_item(entry_obj=item):
                    entry_obj["done"] = not entry_obj["done"]
                    self._save_state_now()
                    rebuild_todo_rows()

                def remove_item(entry_obj=item):
                    if entry_obj in self.todo_items:
                        self.todo_items.remove(entry_obj)
                    self._save_state_now()
                    rebuild_todo_rows()

                mark = "☑" if item["done"] else "☐"
                chk_btn = tk.Button(
                    row,
                    text=mark,
                    font=("Segoe UI Emoji", 11, "bold"),
                    fg="#34D399" if item["done"] else (timer_title_fg if is_dark else "#92400E"),
                    bg=entry_bg,
                    relief="flat",
                    padx=4,
                    cursor="hand2",
                    command=toggle_item
                )
                chk_btn.pack(side="left")
                chk_btn.bind("<MouseWheel>", _on_todo_mousewheel)

                txt_lbl = tk.Label(
                    row,
                    text=("✓ " + item["text"]) if item["done"] else item["text"],
                    font=("Verdana", 9, "overstrike" if item["done"] else "normal"),
                    fg="#64748B" if item["done"] else entry_fg,
                    bg=entry_bg,
                    anchor="w",
                    cursor="hand2"
                )
                txt_lbl.pack(side="left", fill="x", expand=True, padx=4)
                txt_lbl.bind("<Button-1>", lambda e, entry_obj=item: toggle_item(entry_obj))
                txt_lbl.bind("<MouseWheel>", _on_todo_mousewheel)

                tk.Button(
                    row,
                    text="✕",
                    font=("Segoe UI", 9, "bold"),
                    bg=entry_bg,
                    fg="#94A3B8",
                    activeforeground="#DC2626",
                    relief="flat",
                    padx=6,
                    cursor="hand2",
                    command=remove_item
                ).pack(side="right")

                def speak_item(t=item["text"]):
                    self.tts.speak(t)

                tk.Button(
                    row,
                    text="🔊",
                    font=("Segoe UI Emoji", 8),
                    bg="#064E3B" if is_dark else "#ECFDF5",
                    fg="#6EE7B7" if is_dark else "#059669",
                    relief="flat",
                    padx=4,
                    cursor="hand2",
                    command=speak_item
                ).pack(side="right", padx=(0, 2))

            if any(it["done"] for it in self.todo_items):
                clear_done_btn.pack(side="right")
            else:
                clear_done_btn.pack_forget()

            todo_list_frame.update_idletasks()
            todo_canvas.configure(scrollregion=todo_canvas.bbox("all"))

        def add_todo_item(event=None):
            val = (todo_var.get() or "").strip()
            if not val:
                return
            self.todo_items.append({"text": val, "done": False})
            todo_var.set("")
            self._save_state_now()
            rebuild_todo_rows()

        tk.Button(
            todo_input_row,
            text=self._tr("add_btn"),
            font=("Segoe UI", 8, "bold"),
            bg=preset_bg,
            fg=preset_fg,
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2",
            command=add_todo_item
        ).pack(side="right")

        todo_entry.bind("<Return>", add_todo_item)
        rebuild_todo_rows()

        # --- Tab 3: Grammar & Spelling Fixer (Dyslexia Swaps + Context-Aware + LanguageTool) ---
        grammar_tab = tk.Frame(notes_tabs, bg=tab_bg, padx=6, pady=6)
        notes_tabs.add(grammar_tab, text=self._tr("grammar_tab"))

        g_header = tk.Frame(grammar_tab, bg=tab_bg)
        g_header.pack(fill="x", pady=(0, 4))

        tk.Label(
            g_header,
            text=self._tr("grammar_heading"),
            font=("Segoe UI", 9, "bold"),
            fg="#A5B4FC" if is_dark else "#4F46E5",
            bg=tab_bg
        ).pack(side="left")

        g_lang_var = tk.StringVar(value="Dansk" if self.language_var.get() == "da" else "English")
        g_lang_combo = ttk.Combobox(
            g_header,
            textvariable=g_lang_var,
            values=["English", "Dansk"],
            state="readonly",
            width=10
        )
        g_lang_combo.pack(side="right")

        grammar_input = tk.Text(
            grammar_tab,
            height=4,
            width=46,
            font=("Verdana", 9),
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            wrap="word",
            relief="solid",
            bd=1,
            padx=6,
            pady=5
        )
        grammar_input.pack(fill="x", expand=False)
        placeholder_str = self._tr("grammar_placeholder")
        grammar_input.insert("1.0", placeholder_str)

        def _on_grammar_focus_in(event=None):
            if grammar_input.get("1.0", tk.END).strip() == placeholder_str:
                grammar_input.delete("1.0", tk.END)

        def _on_grammar_focus_out(event=None):
            if not grammar_input.get("1.0", tk.END).strip():
                grammar_input.insert("1.0", placeholder_str)

        grammar_input.bind("<FocusIn>", _on_grammar_focus_in)
        grammar_input.bind("<FocusOut>", _on_grammar_focus_out)

        g_btn_row = tk.Frame(grammar_tab, bg=tab_bg)
        g_btn_row.pack(fill="x", pady=(5, 4))

        lt_credit = tk.Label(
            grammar_tab, text="Online grammar check: LanguageTool (languagetool.org) ↗",
            font=("Segoe UI", 7, "underline"), fg="#38BDF8" if self._is_dark() else "#1D4ED8",
            bg=tab_bg, cursor="hand2"
        )
        lt_credit.pack(anchor="w", pady=(0, 2))
        lt_credit.bind("<Button-1>", lambda _e: webbrowser.open("https://languagetool.org"))

        history_nav_row = tk.Frame(grammar_tab, bg=tab_bg)
        history_nav_row.pack(fill="x", pady=(0, 3))

        lt_endpoint = getattr(self, "languagetool_url", "https://api.languagetool.org/v2/check")

        history_state = {
            "entries": [],
            "cursor": -1,
            "fix_pass_count": 0,
            "improve_pass_count": 0,
            "lt_request_id": 0,
        }

        older_btn = tk.Button(
            history_nav_row,
            text=self._tr("grammar_older_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#334155" if is_dark else "#E2E8F0",
            fg="#F8FAFC" if is_dark else "#334155",
            relief="flat",
            padx=7,
            pady=1,
            state="disabled",
            cursor="hand2"
        )
        older_btn.pack(side="left", padx=(0, 4))

        newer_btn = tk.Button(
            history_nav_row,
            text=self._tr("grammar_newer_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#334155" if is_dark else "#E2E8F0",
            fg="#F8FAFC" if is_dark else "#334155",
            relief="flat",
            padx=7,
            pady=1,
            state="disabled",
            cursor="hand2"
        )
        newer_btn.pack(side="left")

        history_counter_lbl = tk.Label(
            history_nav_row,
            text="",
            font=("Segoe UI", 8, "bold"),
            fg=muted_fg,
            bg=tab_bg
        )
        history_counter_lbl.pack(side="right")

        preview_banner = tk.Frame(
            grammar_tab,
            bg="#1E293B" if is_dark else "#EEF2FF",
            highlightbackground="#4F46E5" if not is_dark else "#6366F1",
            highlightthickness=1,
            padx=6,
            pady=2
        )
        preview_badge_lbl = tk.Label(
            preview_banner,
            text=self._tr("grammar_fixed_badge"),
            font=("Segoe UI", 7, "bold"),
            fg="#A5B4FC" if is_dark else "#4338CA",
            bg="#1E293B" if is_dark else "#EEF2FF"
        )
        preview_badge_lbl.pack(side="left")

        out_bg = "#131C31" if is_dark else "#F8FAFC"
        grammar_output = tk.Text(
            grammar_tab,
            height=4,
            width=46,
            font=("Verdana", 9),
            bg=out_bg,
            fg=tab_fg,
            insertbackground=tab_fg,
            wrap="word",
            relief="solid",
            bd=1,
            padx=6,
            pady=5
        )
        grammar_output.pack(fill="both", expand=True)

        grammar_status_lbl = tk.Label(
            grammar_tab,
            text="",
            font=("Segoe UI", 8),
            fg=muted_fg,
            bg=tab_bg,
            wraplength=440,
            justify="left",
            anchor="w"
        )
        grammar_status_lbl.pack(fill="x", pady=(4, 0))
        confuse_row = tk.Frame(grammar_tab, bg=tab_bg)
        confuse_row.pack(fill="x")

        en_typo_map = {
            "mi": "my",
            "bast": "best",
            "firend": "friend",
            "freind": "friend",
            "freinds": "friends",
            "firends": "friends",
            "cilarly": "clearly",
            "cliarly": "clearly",
            "clerly": "clearly",
            "clearlly": "clearly",
            "realy": "really",
            "relly": "really",
            "raelly": "really",
            "wy": "why",
            "techer": "teacher",
            "tacher": "teacher",
            "grad": "grade",
            "esay": "essay",
            "eassy": "essay",
            "erlier": "earlier",
            "eariler": "earlier",
            "teh": "the",
            "hte": "the",
            "annd": "and",
            "annny": "any",
            "anny": "any",
            "becuase": "because",
            "beacuse": "because",
            "recieve": "receive",
            "seperate": "separate",
            "definately": "definitely",
            "untill": "until",
            "occured": "occurred",
            "wich": "which",
            "thier": "their",
            "beleive": "believe",
            "wierd": "weird",
            "alot": "a lot",
            "dont": "don't",
            "doesnt": "doesn't",
            "didnt": "didn't",
            "cant": "can't",
            "wont": "won't",
            "isnt": "isn't",
            "arent": "aren't",
            "wasnt": "wasn't",
            "werent": "weren't",
            "im": "I'm",
            "ive": "I've",
            "id": "I'd",
            "ill": "I'll",
            "youre": "you're",
            "theyre": "they're",
            "homeworks": "homework",
            "furnitures": "furniture",
            "informations": "information",
            "luggages": "luggage",
            "equipments": "equipment",
            "advices": "advice",
        }

        en_contextual_swaps = {
            "mi": {
                "default": "my",
                "after": {"is", "am", "are", "was", "were", "for", "to", "with", "from", "at", "about", "like", "tell", "give", "show", "help", "ask", "call", "text", "email"},
                "after_rep": "me",
            },
            "me": {
                "before": {"best", "good", "great", "new", "old", "little", "big", "favorite", "favourite", "own", "mom", "dad", "friend", "friends", "brother", "sister", "dog", "cat", "car", "house", "school", "class", "homework", "book", "phone", "name", "life", "day", "idea", "team", "room"},
                "before_rep": "my",
            },
            "your": {
                "after_next": {"going", "getting", "doing", "making", "coming", "being", "having", "working", "playing", "right", "wrong", "ready", "welcome", "awesome", "smart", "funny"},
                "after_next_rep": "you're",
            },
            "youre": {
                "default": "you're",
                "before": {"best", "good", "great", "new", "old", "little", "big", "favorite", "favourite", "own", "mom", "dad", "friend", "friends", "dog", "cat", "car", "house", "school", "book", "name", "life", "day"},
                "before_rep": "your",
            },
            "their": {
                "after_next": {"going", "getting", "doing", "making", "coming", "being", "having", "working", "playing", "here", "ready", "wrong", "right"},
                "after_next_rep": "they're",
            },
            "theyre": {
                "default": "they're",
                "before": {"best", "good", "great", "new", "old", "little", "big", "favorite", "favourite", "own", "mom", "dad", "friend", "friends", "dog", "cat", "car", "house", "school", "book", "name", "life", "day"},
                "before_rep": "their",
            },
            "its": {
                "after_next": {"a", "an", "the", "not", "very", "so", "going", "getting", "time", "clear", "easy", "hard", "raining"},
                "after_next_rep": "it's",
            },
            "to": {
                "before": {"many", "much", "big", "small", "hard", "easy", "slow", "fast", "late", "early", "hot", "cold", "loud", "quiet", "tired", "bad", "good", "long", "short", "far", "near", "expensive", "cheap"},
                "before_rep": "too",
            },
            "too": {
                "before": {"go", "do", "make", "get", "see", "find", "solve", "read", "write", "eat", "drink", "play", "work", "study", "help", "be", "have", "come", "take", "use", "buy", "walk", "run", "talk", "listen", "learn"},
                "before_rep": "to",
            },
            "no": {
                "before": {"idea", "problem", "doubt", "way", "matter", "time", "one", "thing", "body", "where", "longer", "more", "clue", "rush", "worries"},
                "before_rep": "know",
            },
            "know": {
                "after": {"i", "he", "she", "we", "they", "you", "there", "is", "are", "was", "were", "have", "has", "had", "can", "could", "will", "would", "dont", "don't", "didnt", "didn't", "not"},
                "after_rep": "no",
            },
            "peace": {
                "before": {"of", "mind"},
                "before_rep": "piece",
            },
            "piece": {
                "after": {"inner", "world", "of", "bring", "keep", "make", "in"},
                "after_rep": "peace",
            },
            "week": {
                "before": {"link", "signal", "connection", "point", "spot", "side", "end", "excuse", "argument", "password", "coffee", "tea", "soup", "beer", "muscles", "legs", "arms"},
                "before_rep": "weak",
            },
            "weak": {
                "after": {"this", "last", "next", "every", "each", "a", "one", "two", "three", "four", "five", "all", "whole"},
                "after_rep": "week",
            },
        }

        da_typo_map = {
            "osgaa": "også",
            "ogsa": "også",
            "vaere": "være",
            "gaa": "gå",
            "faa": "få",
            "saa": "så",
            "moede": "møde",
            "koere": "køre",
            "hoere": "høre",
            "laese": "læse",
            "skrive": "skrive",
            "ordbog": "ordbog",
            "fordi": "fordi",
            "hvad": "hvad",
            "hvordan": "hvordan",
            "hvorfor": "hvorfor",
            "ikke": "ikke",
            "noget": "noget",
            "nogen": "nogen",
            "allerede": "allerede",
            "maaske": "måske",
            "sporgsmal": "spørgsmål",
            "spørgsmal": "spørgsmål",
            "laerer": "lærer",
            "elev": "elev",
            "lektier": "lektier",
            "opgave": "opgave",
        }

        def _edit_distance(s1, s2):
            m_len, n_len = len(s1), len(s2)
            dp = list(range(n_len + 1))
            for i_c in range(1, m_len + 1):
                prev_diag = dp[0]
                dp[0] = i_c
                for j_c in range(1, n_len + 1):
                    temp_val = dp[j_c]
                    cost = 0 if s1[i_c - 1] == s2[j_c - 1] else 1
                    dp[j_c] = min(dp[j_c] + 1, dp[j_c - 1] + 1, prev_diag + cost)
                    prev_diag = temp_val
            return dp[n_len]

        def _adjacent_transpositions(low_w):
            variants = []
            for idx in range(len(low_w) - 1):
                if low_w[idx] != low_w[idx + 1]:
                    variants.append(low_w[:idx] + low_w[idx + 1] + low_w[idx] + low_w[idx + 2:])
            return variants

        def _best_vocab_match(raw_low, vocab_ranked, vocab_set, max_dist=2, require_same_first=True):
            if not raw_low or raw_low in vocab_set:
                return raw_low
            squeezed = re.sub(r"([a-zæøå])\1{2,}", r"\1", raw_low)
            if squeezed in vocab_set:
                return squeezed
            squeezed_double = re.sub(r"([a-zæøå])\1{2,}", r"\1\1", raw_low)
            if squeezed_double in vocab_set:
                return squeezed_double

            best_swap_cand = None
            best_swap_rank = 999999
            for swap_cand in _adjacent_transpositions(squeezed):
                if swap_cand in vocab_set:
                    try:
                        r_idx = vocab_ranked.index(swap_cand)
                    except ValueError:
                        r_idx = 50000
                    if r_idx < best_swap_rank:
                        best_swap_rank = r_idx
                        best_swap_cand = swap_cand
            if best_swap_cand is not None:
                return best_swap_cand

            best_cand = None
            best_score = (999, 999, 999999)
            for rank_idx, cand in enumerate(vocab_ranked):
                if abs(len(cand) - len(squeezed)) > 1:
                    continue
                if require_same_first and cand[0] != squeezed[0]:
                    continue
                dist = _edit_distance(squeezed, cand)
                if dist <= max_dist:
                    end_penalty = 0 if cand[-1] == squeezed[-1] else 1
                    score = (dist, end_penalty, rank_idx)
                    if score < best_score:
                        best_score = score
                        best_cand = cand
                        if dist == 1 and end_penalty == 0 and rank_idx < 1500:
                            break
            return best_cand

        def _merge_accidental_word_splits(text_val, lang_mode, changes_acc):
            if lang_mode == "Dansk":
                vocab_ranked = [w.lower() for w in self.predictor.da_vocab[:25000] if w.isalpha() and len(w) >= 2]
                typo_lookup = da_typo_map
            else:
                vocab_ranked = [w.lower() for w in self.predictor.en_vocab[:25000] if w.isalpha() and len(w) >= 2]
                typo_lookup = en_typo_map
            vocab_set = set(vocab_ranked)

            split_overrides = {
                "al so": "also",
                "cil arly": "clearly",
                "cl iarly": "clearly",
                "w rote": "wrote",
                "ye sterday": "yesterday",
                "to day": "today",
                "to morrow": "tomorrow",
                "home work": "homework",
                "be cause": "because",
                "some thing": "something",
                "every thing": "everything",
                "any thing": "anything",
                "fire nd": "friend",
                "frie nd": "friend",
                "im prove": "improve",
            }
            for pat, rep in split_overrides.items():
                rx = re.compile(r"\b" + re.escape(pat) + r"\b", flags=re.IGNORECASE)
                if rx.search(text_val):
                    def _sub_split(m, r=rep):
                        orig = m.group(0)
                        out = r.capitalize() if orig[0].isupper() else r
                        changes_acc.append((m.start(), f"{orig} → {out}"))
                        return out
                    text_val = rx.sub(_sub_split, text_val)

            tokens = text_val.split(" ")
            merged = []
            i = 0
            char_cursor = 0
            while i < len(tokens):
                if i + 1 < len(tokens):
                    t1_raw = tokens[i]
                    t2_raw = tokens[i + 1]
                    m1 = re.match(r"^([A-Za-zæøåÆØÅ]+)$", t1_raw)
                    m2 = re.match(r"^([A-Za-zæøåÆØÅ]+)([,.;:!?]*)$", t2_raw)
                    if m1 and m2:
                        w1, w2, trailing_punct = m1.group(1), m2.group(1), m2.group(2)
                        low1, low2 = w1.lower(), w2.lower()
                        combined_low = low1 + low2

                        prev_tok_low = ""
                        for b_idx in range(len(merged) - 1, -1, -1):
                            cleaned_b = re.sub(r"[^A-Za-zæøåÆØÅ]", "", merged[b_idx]).lower()
                            if cleaned_b:
                                prev_tok_low = cleaned_b
                                break

                        next_tok_low = ""
                        if i + 2 < len(tokens):
                            next_tok_low = re.sub(r"[^A-Za-zæøåÆØÅ]", "", tokens[i + 2]).lower()

                        w1_valid = (low1 in vocab_set and len(low1) >= 2) or low1 in ("i", "a")
                        w2_valid = (low2 in vocab_set and len(low2) >= 2) or low2 in ("i", "a")

                        context_join_ok = (
                            combined_low in vocab_set
                            and len(combined_low) >= 4
                            and (
                                not (w1_valid and w2_valid)
                                or (
                                    combined_low in ("also", "into", "onto", "upon", "today", "tonight", "maybe", "without", "within", "inside", "outside", "anymore", "anyway", "sometime")
                                    and (
                                        prev_tok_low in {"and", "but", "or", "so", "then", "i", "we", "you", "he", "she", "they", "it", "can", "will", "should", "must", "to", "for", "in", "on", "at"}
                                        or next_tok_low in {"i", "we", "you", "he", "she", "they", "it", "the", "a", "an", "to", "can", "will", "have", "has", "do", "does"}
                                    )
                                )
                            )
                        )

                        tiny_first = low1 in ("a", "an", "i", "the", "to", "of", "in", "on", "is", "it", "my", "we", "he", "me", "so", "or", "at", "as", "be", "by", "do", "go", "if", "no", "up", "us")
                        if tiny_first and combined_low not in vocab_set and combined_low not in typo_lookup:
                            merged.append(tokens[i])
                            char_cursor += len(tokens[i]) + 1
                            i += 1
                            continue
                        if (not (w1_valid and w2_valid) or context_join_ok) and len(combined_low) >= 4:
                            resolved = typo_lookup.get(combined_low)
                            if not resolved and combined_low in vocab_set:
                                resolved = combined_low
                            elif not resolved:
                                resolved = _best_vocab_match(combined_low, vocab_ranked[:12000], vocab_set, max_dist=1, require_same_first=True)

                            if resolved:
                                if w1[0].isupper():
                                    resolved = resolved.capitalize()
                                changes_acc.append((char_cursor, f"{w1} {w2} → {resolved}"))
                                merged.append(resolved + trailing_punct)
                                char_cursor += len(t1_raw) + 1 + len(t2_raw) + 1
                                i += 2
                                continue
                merged.append(tokens[i])
                char_cursor += len(tokens[i]) + 1
                i += 1
            return " ".join(merged)

        def _cleanup_stray_punctuation(text_val, changes_acc):
            cleaned = re.sub(r"[ \t]+", " ", (text_val or "").strip())
            collapsed = re.sub(r"([,;!?])\1+", r"\1", cleaned)
            collapsed = re.sub(r"\.{2,}", ".", collapsed)
            if collapsed != cleaned:
                changes_acc.append("repeated punctuation")
                cleaned = collapsed

            def _drop_noise_token(match):
                prefix_sep, tok, suffix_sep = match.group(1), match.group(2), match.group(3)
                low_t = tok.lower()
                if low_t in ("i", "a", "x", "y", "z", "n", "m", "k", "t"):
                    return match.group(0)
                if len(low_t) >= 4 and len(set(low_t)) == 1:
                    changes_acc.append(f"removed noise '{tok}'")
                    return prefix_sep + suffix_sep
                return match.group(0)

            cleaned = re.sub(r"(^|[\s,])([A-Za-zæøåÆØÅ]{1,3})($|[\s,])", _drop_noise_token, cleaned)
            cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
            cleaned = re.sub(r"([,.;:!?])([A-Za-zæøåÆØÅ0-9])", r"\1 \2", cleaned)
            cleaned = re.sub(r"(,\s*){2,}", ", ", cleaned)
            cleaned = re.sub(r"^\s*,\s*", "", cleaned)
            return re.sub(r"[ \t]+", " ", cleaned).strip()

        def _contextual_word_fix(word_str, prev_w, next_w, lang_mode, vocab_ranked, vocab_set, changes_acc):
            low = word_str.lower()
            prev_low = (prev_w or "").lower()
            next_low = (next_w or "").lower()

            if lang_mode == "Dansk":
                if low in da_typo_map:
                    rep = da_typo_map[low].capitalize() if word_str[0].isupper() else da_typo_map[low]
                    if rep != word_str:
                        changes_acc.append(f"{word_str} → {rep} (kontekst)")
                    return rep
                if low not in vocab_set and len(low) >= 3:
                    cand = _best_vocab_match(low, vocab_ranked, vocab_set, max_dist=2, require_same_first=True)
                    if cand:
                        rep = cand.capitalize() if word_str[0].isupper() else cand
                        if rep != word_str:
                            changes_acc.append(f"{word_str} → {rep}")
                        return rep
                return word_str

            if low == "i":
                if word_str != "I":
                    changes_acc.append("i → I")
                return "I"

            # Check singular 3rd-person contractions BEFORE en_typo_map so "she dont" -> "she doesn't"
            if low in ("dont", "don't", "doesnt", "doesn't", "didnt", "didn't") and prev_low in ("he", "she", "it"):
                rep = "doesn't" if low in ("dont", "don't", "doesnt", "doesn't") else "didn't"
                if word_str[0].isupper():
                    rep = rep.capitalize()
                if rep != word_str:
                    changes_acc.append(f"{word_str} → {rep}")
                return rep

            if low in en_contextual_swaps:
                rule = en_contextual_swaps[low]
                target_low = None
                if "after" in rule and prev_low in rule["after"]:
                    target_low = rule["after_rep"]
                elif "before" in rule and next_low in rule["before"]:
                    target_low = rule["before_rep"]
                elif "after_next" in rule and next_low in rule["after_next"]:
                    target_low = rule["after_next_rep"]
                elif "default" in rule:
                    target_low = rule["default"]
                if target_low:
                    rep = target_low.capitalize() if word_str[0].isupper() else target_low
                    if rep != word_str:
                        changes_acc.append(f"{word_str} → {rep} (context)")
                    return rep

            if low in en_typo_map:
                rep_base = en_typo_map[low]
                rep = rep_base.capitalize() if word_str[0].isupper() else rep_base
                if rep != word_str:
                    changes_acc.append(f"{word_str} → {rep}")
                return rep

            if low == "an" and next_low and next_low[0] not in "aeiouh":
                rep = "A" if word_str[0].isupper() else "a"
                changes_acc.append(f"{word_str} → {rep}")
                return rep
            if low == "a" and next_low and next_low[0] in "aeiou" and not next_low.startswith(("uni", "use", "usu", "uti", "eu", "one", "once", "ubi", "ufo", "ura", "uri", "ute", "uk", "ur")):
                rep = "An" if word_str[0].isupper() else "an"
                changes_acc.append(f"{word_str} → {rep}")
                return rep

            if low in {"go", "went", "do", "did", "have", "had", "be", "am", "is", "are", "was", "were", "see", "saw", "come", "came", "get", "got", "make", "made", "know", "knew", "take", "took", "write", "wrote", "eat", "ate", "read"}:
                if prev_low in {"to", "can", "could", "will", "would", "shall", "should", "may", "might", "must"}:
                    base_map = {"went": "go", "did": "do", "had": "have", "am": "be", "is": "be", "are": "be", "was": "be", "were": "be", "saw": "see", "came": "come", "got": "get", "made": "make", "knew": "know", "took": "take", "wrote": "write", "ate": "eat"}
                    if low in base_map:
                        rep = base_map[low].capitalize() if word_str[0].isupper() else base_map[low]
                        changes_acc.append(f"{word_str} → {rep}")
                        return rep

            if low not in vocab_set and len(low) >= 2:
                # Avoid turning "realy" into "relay" when "really" is the intended word
                if low == "realy":
                    rep = "Really" if word_str[0].isupper() else "really"
                    changes_acc.append(f"{word_str} → {rep}")
                    return rep
                cand = _best_vocab_match(low, vocab_ranked, vocab_set, max_dist=2, require_same_first=True)
                if cand == "relay" and low.startswith("re"):
                    cand = "really"
                if cand:
                    rep = cand.capitalize() if word_str[0].isupper() else cand
                    if rep != word_str:
                        changes_acc.append(f"{word_str} → {rep}")
                    return rep

            return word_str

        # Web addresses, emails, numbers, times and dates must never be "corrected".
        _protect_rx = re.compile(
            r"(?:https?://|www\.)[^\s<>\"]*[^\s<>\".,;:!?)]"
            r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
            r"|\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|dk|edu|gov|io|co\.uk|eu|info|de|se|no)\b(?:/[^\s<>\"]*[^\s<>\".,;:!?)])?"
            r"|\d+(?:[.,:/\-]\d+)+|\d+",
            flags=re.IGNORECASE)

        def _mask_protected(text_val):
            saved = []

            def _keep(match_obj):
                saved.append(match_obj.group(0))
                return "\ue000" + chr(0xe100 + len(saved) - 1) + "\ue001"
            return _protect_rx.sub(_keep, text_val), saved

        def _unmask_protected(text_val, saved):
            for idx, original in enumerate(saved):
                text_val = text_val.replace("\ue000" + chr(0xe100 + idx) + "\ue001", original)
            return text_val

        def _local_grammar_and_spelling_fix(raw_text, lang_mode):
            raw_text, protected_spans = _mask_protected(raw_text)
            starts_with_protected = raw_text.lstrip().startswith("\ue000")
            ordered_changes = []

            def _record_change(pos_idx, label_str):
                if label_str and label_str not in {lbl for _, lbl in ordered_changes}:
                    ordered_changes.append((pos_idx, label_str))

            acc_pre = []
            text = _merge_accidental_word_splits(raw_text, lang_mode, acc_pre)
            for p_idx, c_lbl in acc_pre:
                _record_change(p_idx, c_lbl)

            acc_punct = []
            text = _cleanup_stray_punctuation(text, acc_punct)
            for c_lbl in acc_punct:
                _record_change(len(text) + 10, c_lbl)

            if lang_mode == "Dansk":
                vocab_ranked = [w.lower() for w in self.predictor.da_vocab[:25000] if w.isalpha() and len(w) >= 2]
            else:
                vocab_ranked = [w.lower() for w in self.predictor.en_vocab[:25000] if w.isalpha() and len(w) >= 2]
            vocab_set = set(vocab_ranked)

            token_matches = list(re.finditer(r"[A-Za-zæøåÆØÅ']+", text))
            raw_words = [m.group(0).lower() for m in token_matches]

            rebuilt = []
            last_end = 0
            for idx, m in enumerate(token_matches):
                start_i, end_i = m.span()
                tok = m.group(0)
                prev_w = raw_words[idx - 1] if idx > 0 else ""
                next_w = raw_words[idx + 1] if idx + 1 < len(raw_words) else ""

                word_changes = []
                code_now = "da" if lang_mode == "Dansk" else "en"
                known_rare = tok.lower() in LOCAL_DICTS[code_now].common or (code_now == "da" and tok.lower() in COR)
                leave_alone = (len(tok) >= 2 and tok.isupper()) or (len(tok) >= 2 and len(set(tok.lower())) == 1)  # PDF, III, Mmm
                if leave_alone or (known_rare and tok.lower() not in vocab_set):
                    fixed_tok = tok  # an acronym, an interjection or a rare but correctly spelled word
                else:
                    fixed_tok = _contextual_word_fix(tok, prev_w, next_w, lang_mode, vocab_ranked, vocab_set, word_changes)
                for w_c in word_changes:
                    _record_change(start_i, w_c)

                rebuilt.append(text[last_end:start_i])
                rebuilt.append(fixed_tok)
                last_end = end_i

            rebuilt.append(text[last_end:])
            text = "".join(rebuilt)

            if text:
                first_alpha = re.search(r"[A-Za-zæøåÆØÅ]", text)
                if first_alpha and not starts_with_protected:
                    pos_a = first_alpha.start()
                    ch_a = text[pos_a]
                    if ch_a.islower():
                        text = text[:pos_a] + ch_a.upper() + text[pos_a + 1:]
                        _record_change(pos_a, f"{ch_a} → {ch_a.upper()}")

                def _cap_after_end_punct(match_obj):
                    sep_part = match_obj.group(1)
                    ch_part = match_obj.group(2)
                    if ch_part.islower():
                        _record_change(match_obj.start(2), f"{ch_part} → {ch_part.upper()}")
                        return sep_part + ch_part.upper()
                    return match_obj.group(0)

                text = re.sub(r"([.!?]\s+)([a-zæøå])", _cap_after_end_punct, text)

                if text[-1] not in ".!?":
                    text = text + "."
                    _record_change(len(text), "added period")

            changes = [lbl for _, lbl in sorted(ordered_changes, key=lambda item: item[0])]
            return _unmask_protected(text, protected_spans), changes

        def _apply_languagetool_corrections(text_val, lang_mode):
            if not text_val or not lt_endpoint:
                return text_val, []
            lang_code = "da-DK" if lang_mode == "Dansk" else "en-US"
            form_data = urllib.parse.urlencode({
                "text": text_val,
                "language": lang_code
            }).encode("utf-8")
            req = urllib.request.Request(
                lt_endpoint,
                data=form_data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                    "User-Agent": "DyslexiaAssistant/1.0"
                },
                method="POST"
            )
            with online_urlopen(req, timeout=4.5) as resp:
                payload = json.loads(resp.read().decode("utf-8"))

            matches = payload.get("matches") or []
            if not matches:
                return text_val, []

            ignored_rules = {
                "UPPERCASE_SENTENCE_START",
                "EN_A_VS_AN",
                "COMMA_PARENTHESES_WHITESPACE",
                "WHITESPACE_RULE",
            }
            edits = []
            lt_changes = []
            for m_item in matches:
                rule = m_item.get("rule") or {}
                rule_id = (rule.get("id") or "").upper()
                category = ((rule.get("category") or {}).get("id") or "").upper()
                # Corrections only: skip advice about style and wording
                if (rule.get("issueType") or "").lower() == "style" or category in ("STYLE", "REDUNDANCY", "PLAIN_ENGLISH"):
                    continue
                if rule_id in ignored_rules:
                    continue
                offset = int(m_item.get("offset", -1))
                length = int(m_item.get("length", 0))
                repls = m_item.get("replacements") or []
                if offset < 0 or length <= 0 or not repls:
                    continue
                rep_val = (repls[0].get("value") or "").strip()
                if not rep_val:
                    continue
                orig_seg = text_val[offset:offset + length]
                if not orig_seg or orig_seg == rep_val:
                    continue
                edits.append((offset, offset + length, rep_val))
                lt_changes.append(f"{orig_seg} → {rep_val}")

            if not edits:
                return text_val, []

            edits.sort(key=lambda item: item[0])
            filtered_edits = []
            last_end_offset = -1
            filtered_labels = []
            for s_off, e_off, r_val in edits:
                if s_off >= last_end_offset:
                    filtered_edits.append((s_off, e_off, r_val))
                    filtered_labels.append(f"{text_val[s_off:e_off]} → {r_val}")
                    last_end_offset = e_off

            out_parts = []
            cursor_i = 0
            for s_off, e_off, r_val in filtered_edits:
                out_parts.append(text_val[cursor_i:s_off])
                out_parts.append(r_val)
                cursor_i = e_off
            out_parts.append(text_val[cursor_i:])
            return "".join(out_parts), filtered_labels

        def _sync_history_controls():
            entries = history_state["entries"]
            cur = history_state["cursor"]
            total = len(entries)
            if total == 0 or cur < 0:
                older_btn.config(state="disabled")
                newer_btn.config(state="disabled")
                history_counter_lbl.config(text="")
                preview_banner.pack_forget()
                return

            older_btn.config(state="normal" if cur > 0 else "disabled")
            newer_btn.config(state="normal" if cur < total - 1 else "disabled")
            history_counter_lbl.config(text=self._tr("grammar_history_fmt", idx=cur + 1, total=total))

            cur_entry = entries[cur]
            if cur_entry.get("is_preview"):
                preview_badge_lbl.config(text=self._tr("grammar_preview_badge"))
                preview_banner.pack(fill="x", pady=(0, 3), before=grammar_output)
            else:
                preview_badge_lbl.config(text=self._tr("grammar_fixed_badge"))
                preview_banner.pack(fill="x", pady=(0, 3), before=grammar_output)

        def _display_history_entry(idx):
            entries = history_state["entries"]
            if not entries or idx < 0 or idx >= len(entries):
                return
            history_state["cursor"] = idx
            entry = entries[idx]
            grammar_output.delete("1.0", tk.END)
            grammar_output.insert("1.0", entry["text"])
            grammar_status_lbl.config(text=entry["status"])
            self._render_confusable_buttons(confuse_row, *entry.get("confusables", ("en", [])))
            _sync_history_controls()
            _ai_show(entry.get("ai"))

        def _improve_phrasing(fixed_text, lang_mode, pass_num=1):
            notes = []
            improved = fixed_text

            if lang_mode == "Dansk":
                da_pairs = [
                    (r"\bmeget god\b", "rigtig god", "meget god → rigtig god"),
                    (r"\bmeget godt\b", "rigtig godt", "meget godt → rigtig godt"),
                    (r"\bmeget stor\b", "ret stor", "meget stor → ret stor"),
                    (r"\bmeget lille\b", "ret lille", "meget lille → ret lille"),
                    (r"\btror jeg\b", "synes jeg", "tror jeg → synes jeg"),
                    (r"\blave lektier\b", "lave mine lektier", "lave lektier → lave mine lektier"),
                ]
                for pat, rep, desc in da_pairs:
                    new_i, n_sub = re.subn(pat, rep, improved, flags=re.IGNORECASE)
                    if n_sub > 0:
                        improved = new_i
                        notes.append(desc)
                if pass_num >= 2:
                    improved_p2, n_p2 = re.subn(r"\brigtig god\b", "fremragende", improved, flags=re.IGNORECASE)
                    if n_p2 > 0:
                        improved = improved_p2
                        notes.append("rigtig god → fremragende")
                return improved, notes

            en_pairs = [
                (r"\bvery good\b", "great", "very good → great"),
                (r"\bvery bad\b", "terrible", "very bad → terrible"),
                (r"\bvery big\b", "huge", "very big → huge"),
                (r"\bvery small\b", "tiny", "very small → tiny"),
                (r"\ba lot of\b", "many", "a lot of → many"),
                (r"\bget better\b", "improve", "get better → improve"),
                (r"\bdo homework\b", "complete homework", "do homework → complete homework"),
                (r"\bi think that\b", "I believe", "I think that → I believe"),
                (r"\bbecause of the fact that\b", "because", "wordy phrase → because"),
                (r"\bin order to\b", "to", "in order to → to"),
            ]
            for pat, rep, desc in en_pairs:
                new_i, n_sub = re.subn(pat, rep, improved, flags=re.IGNORECASE)
                if n_sub > 0:
                    improved = new_i
                    notes.append(desc)

            if pass_num >= 2:
                pass2_pairs = [
                    (r"\bgreat\b", "wonderful", "great → wonderful"),
                    (r"\bhuge\b", "enormous", "huge → enormous"),
                    (r"\btiny\b", "compact", "tiny → compact"),
                    (r"\bimprove\b", "enhance", "improve → enhance"),
                ]
                for pat, rep, desc in pass2_pairs:
                    new_i2, n_sub2 = re.subn(pat, rep, improved, flags=re.IGNORECASE)
                    if n_sub2 > 0:
                        improved = new_i2
                        notes.append(desc)

            return improved, notes

        def _push_history_entry(text_val, status_val, is_preview=False, confusables=("en", [])):
            entries = history_state["entries"]
            cur = history_state["cursor"]
            if 0 <= cur < len(entries) - 1:
                del entries[cur + 1:]
            if entries and entries[-1]["text"] == text_val and entries[-1].get("is_preview") == is_preview:
                entries[-1]["status"] = status_val
                entries[-1]["confusables"] = confusables
                history_state["cursor"] = len(entries) - 1
            else:
                entries.append({
                    "text": text_val,
                    "status": status_val,
                    "is_preview": bool(is_preview),
                    "confusables": confusables,
                })
                history_state["cursor"] = len(entries) - 1
            _display_history_entry(history_state["cursor"])

        def _step_history(delta):
            target = history_state["cursor"] + delta
            if 0 <= target < len(history_state["entries"]):
                _display_history_entry(target)

        older_btn.config(command=lambda: _step_history(-1))
        newer_btn.config(command=lambda: _step_history(1))

        def _get_active_grammar_source():
            raw_in = grammar_input.get("1.0", tk.END).strip()
            if raw_in and raw_in != placeholder_str:
                return raw_in
            cur_idx = history_state["cursor"]
            if 0 <= cur_idx < len(history_state["entries"]):
                hist_txt = (history_state["entries"][cur_idx].get("text") or "").strip()
                if hist_txt:
                    return hist_txt
            return (grammar_output.get("1.0", tk.END) or "").strip()

        def run_fix_grammar():
            src = _get_active_grammar_source()
            if not src:
                return
            lang_mode = g_lang_var.get()
            history_state["fix_pass_count"] += 1
            pass_num = history_state["fix_pass_count"]
            fixed, changes = _local_grammar_and_spelling_fix(src, lang_mode)
            code = "da" if lang_mode == "Dansk" else "en"
            self._record_corrections(src, changes, lang_mode)

            # Cycle through alternative grammatical & style choices on repeated Fix Grammar presses
            if pass_num >= 2:
                alt_text = fixed
                alt_notes = []
                if lang_mode == "Dansk":
                    da_alt_cycles = [
                        (r"\bmeget\b", ["rigtig", "ret", "særdeles"], "meget"),
                        (r"\bsynes jeg\b", ["tror jeg", "oplever jeg", "mener jeg"], "synes jeg"),
                        (r"\bopgave\b", ["skoleopgave", "opgave", "opgave"], "opgave"),
                    ]
                    for pat, choices, base_lbl in da_alt_cycles:
                        m_found = re.search(pat, alt_text, flags=re.IGNORECASE)
                        if m_found:
                            picked = choices[(pass_num - 2) % len(choices)]
                            orig_m = m_found.group(0)
                            rep_m = picked.capitalize() if orig_m[0].isupper() else picked
                            if rep_m.lower() != orig_m.lower():
                                alt_text = re.sub(pat, lambda _m, r=rep_m: r, alt_text, count=1, flags=re.IGNORECASE)
                                alt_notes.append(f"{orig_m} → {rep_m} (valg #{((pass_num - 2) % len(choices)) + 1})")
                                break
                else:
                    en_alt_cycles = [
                        (r"\breally\b", ["truly", "genuinely", "certainly"], "really"),
                        (r"\bbad\b", ["poor", "low", "disappointing"], "bad"),
                        (r"\bworked\b", ["studied", "put effort", "worked"], "worked"),
                        (r"\bgave\b", ["handed", "awarded", "gave"], "gave"),
                        (r"\bthink\b", ["feel", "believe", "think"], "think"),
                    ]
                    for pat, choices, _ in en_alt_cycles:
                        m_found = re.search(pat, alt_text, flags=re.IGNORECASE)
                        if m_found:
                            picked = choices[(pass_num - 2) % len(choices)]
                            orig_m = m_found.group(0)
                            rep_m = picked.capitalize() if orig_m[0].isupper() else picked
                            if rep_m.lower() != orig_m.lower():
                                alt_text = re.sub(pat, lambda _m, r=rep_m: r, alt_text, count=1, flags=re.IGNORECASE)
                                alt_notes.append(f"{orig_m} → {rep_m} (choice #{((pass_num - 2) % len(choices)) + 1})")
                                break

                if alt_text != fixed:
                    fixed = alt_text
                    changes = alt_notes + changes
                else:
                    extra_fixed, extra_notes = _improve_phrasing(fixed, lang_mode, pass_num=pass_num - 1)
                    if extra_fixed != fixed:
                        fixed = extra_fixed
                        changes.extend(extra_notes)

            if changes:
                summary = ", ".join(changes[:6])
                status_msg = self._tr("grammar_changes_fmt", count=len(changes), summary=summary)
            else:
                status_msg = self._tr("grammar_changes_none")
            if NET_STATE["offline_only"] and not is_local_url(lt_endpoint):
                status_msg += "\n" + self._tr("offline_note")
            _push_history_entry(fixed, status_msg, is_preview=False,
                                confusables=(code, confusables_in_changes(changes, code)))

            history_state["lt_request_id"] += 1
            req_id = history_state["lt_request_id"]
            entry_ref = history_state["entries"][history_state["cursor"]]

            def _lt_worker(text_snapshot, mode_snapshot, r_id, target_entry):
                try:
                    lt_text, lt_changes = _apply_languagetool_corrections(text_snapshot, mode_snapshot)
                except Exception:
                    return
                if not lt_changes or lt_text == text_snapshot:
                    return

                def _apply_lt_ui():
                    if history_state["lt_request_id"] != r_id:
                        return
                    merged_changes = list(changes)
                    for lbl in lt_changes:
                        if lbl not in merged_changes:
                            merged_changes.append(lbl)
                    summary_all = ", ".join(merged_changes[:6])
                    new_status = self._tr("grammar_changes_fmt", count=len(merged_changes), summary=summary_all)
                    target_entry["text"] = lt_text
                    target_entry["status"] = new_status
                    self._record_corrections(src, lt_changes, mode_snapshot)
                    target_entry["confusables"] = (code, confusables_in_changes(merged_changes, code))
                    cur_i = history_state["cursor"]
                    if 0 <= cur_i < len(history_state["entries"]) and history_state["entries"][cur_i] is target_entry:
                        grammar_output.delete("1.0", tk.END)
                        grammar_output.insert("1.0", lt_text)
                        grammar_status_lbl.config(text=new_status)
                        self._render_confusable_buttons(confuse_row, *target_entry["confusables"])

                try:
                    self.ui.call(_apply_lt_ui)
                except Exception:
                    _swallowed()

            threading.Thread(
                target=_lt_worker,
                args=(fixed, lang_mode, req_id, entry_ref),
                daemon=True
            ).start()

        IMPROVE_EN = [
            (r"\bvery good\b", ["great", "excellent", "really good"]),
            (r"\bvery bad\b", ["terrible", "awful", "really poor"]),
            (r"\bvery big\b", ["huge", "enormous", "really large"]),
            (r"\bvery small\b", ["tiny", "little", "really small"]),
            (r"\ba lot of\b", ["many", "plenty of", "lots of"]),
            (r"\bget better\b", ["improve", "become better", "make progress"]),
            (r"\bdo homework\b", ["complete homework", "finish my homework", "work on homework"]),
            (r"\bi think that\b", ["I believe", "in my opinion,", "I feel that"]),
            (r"\bbecause of the fact that\b", ["because", "since", "as"]),
            (r"\bin order to\b", ["to", "so as to", "to be able to"]),
            (r"\bnice\b", ["pleasant", "lovely", "kind"]),
            (r"\ba bit\b", ["slightly", "somewhat", "a little"]),
            (r"\bkids\b", ["children", "youngsters", "young people"]),
        ]
        IMPROVE_DA = [
            (r"\bmeget god\b", ["rigtig god", "fremragende", "super god"]),
            (r"\bmeget godt\b", ["rigtig godt", "fremragende", "rigtig fint"]),
            (r"\bmeget stor\b", ["ret stor", "enorm", "kæmpestor"]),
            (r"\bmeget lille\b", ["ret lille", "lillebitte", "ganske lille"]),
            (r"\btror jeg\b", ["synes jeg", "mener jeg", "tænker jeg"]),
            (r"\blave lektier\b", ["lave mine lektier", "klare lektierne", "arbejde med lektier"]),
            (r"\ben masse\b", ["mange", "rigtig mange", "adskillige"]),
            (r"\bpå grund af at\b", ["fordi", "da", "eftersom"]),
            (r"\bvirkelig\b", ["rigtig", "meget", "særdeles"]),
            (r"\bikke så godt\b", ["dårligt", "ikke særlig godt", "mindre godt"]),
            (r"\bbørn\b", ["børnene", "de unge", "børn og unge"]),
        ]

        def _improve_variants(base_text, lang_mode):
            """Different, complete versions of the text, best first. Each press of the button shows the next one."""
            rules = IMPROVE_DA if lang_mode == "Dansk" else IMPROVE_EN
            hits = [(pat, alts) for pat, alts in rules if re.search(pat, base_text, flags=re.IGNORECASE)]

            def build(choices):
                text, notes = base_text, []
                for pat, alt in choices:
                    found = re.search(pat, text, flags=re.IGNORECASE)
                    if not found:
                        continue
                    old = found.group(0)

                    def swap(m, alt=alt):
                        return alt[:1].upper() + alt[1:] if m.group(0)[:1].isupper() else alt
                    text = re.sub(pat, swap, text, flags=re.IGNORECASE)
                    notes.append(f"{old.lower()} → {alt}")
                return text, notes

            variants, seen = [], {base_text}
            attempts = [[(pat, alts[k % len(alts)]) for pat, alts in hits] for k in range(3)]
            attempts += [[(pat, alts[0])] for pat, alts in hits] + [[(pat, alts[1])] for pat, alts in hits]
            for choices in attempts:
                if not choices:
                    continue
                text, notes = build(choices)
                if text not in seen:
                    seen.add(text)
                    variants.append((text, notes))
            return variants

        def run_improve_text():
            src = _get_active_grammar_source()
            if not src:
                return
            if src == history_state.get("improve_last"):  # the box is empty and the text on show is our own option
                src = history_state.get("improve_src", src)
            lang_mode = g_lang_var.get()
            if history_state.get("improve_src") != src:
                history_state["improve_src"] = src
                history_state["improve_pass_count"] = 0
            fixed, _ = _local_grammar_and_spelling_fix(src, lang_mode)
            variants = _improve_variants(fixed, lang_mode)
            if not variants:
                grammar_status_lbl.config(text=self._tr("improve_none"))
                return
            idx = history_state["improve_pass_count"] % len(variants)
            history_state["improve_pass_count"] += 1
            text, notes = variants[idx]
            history_state["improve_last"] = text
            status_msg = self._tr("improve_option_fmt", n=idx + 1, total=len(variants), summary=", ".join(notes[:4]))
            _push_history_entry(text, status_msg, is_preview=True)

        def delete_grammar_text():
            history_state["lt_request_id"] += 1
            history_state["entries"].clear()
            history_state["cursor"] = -1
            history_state["fix_pass_count"] = 0
            history_state["improve_pass_count"] = 0
            grammar_input.delete("1.0", tk.END)
            grammar_output.delete("1.0", tk.END)
            grammar_status_lbl.config(text="")
            self._render_confusable_buttons(confuse_row, "en", [])
            _sync_history_controls()
            _ai_show(None)
            grammar_input.focus_set()

        def send_grammar_to_note():
            out_txt = grammar_output.get("1.0", tk.END).strip()
            if not out_txt:
                return
            notes_tabs.select(note_tab)
            if self.notepad_text is not None and self.notepad_text.winfo_exists():
                cur = self.notepad_text.get("1.0", "end-1c")
                sep = "\n" if cur.strip() else ""
                self.notepad_text.insert(tk.END, sep + out_txt)
                self.notepad_text.see(tk.END)
                self._schedule_autosave()

        def play_grammar_out():
            out_txt = grammar_output.get("1.0", tk.END).strip()
            if out_txt:
                self._set_read_button_state(True)
                self._show_reader_banner(out_txt)
                self.tts.speak(out_txt, on_finish=lambda: self.ui.call(self._on_read_finished))

        def copy_grammar_out():
            out_txt = grammar_output.get("1.0", tk.END).strip()
            if out_txt:
                pyperclip.copy(out_txt)

        g_da_to_en_var = tk.BooleanVar(value=False)

        def toggle_g_da_to_en():
            cur_out = grammar_output.get("1.0", "end-1c").strip()
            if bool(g_da_to_en_var.get()) and cur_out:
                grammar_output.delete("1.0", tk.END)
                grammar_output.insert("1.0", translate_da_to_en(cur_out))

        def export_grammar_out():
            out_txt = grammar_output.get("1.0", "end-1c").strip()
            if not out_txt:
                return
            final_out = translate_da_to_en(out_txt) if bool(g_da_to_en_var.get()) else out_txt
            default_g_name = "DA_to_EN_Corrected" if bool(g_da_to_en_var.get()) else "Corrected_Text"
            path = filedialog.asksaveasfilename(
                title=self._tr("export_title"),
                defaultextension=".docx",
                initialfile=default_g_name,
                filetypes=[("Word Document (*.docx)", "*.docx"), ("Text File (*.txt)", "*.txt")]
            )
            if path:
                try:
                    export_text_to_file(path, final_out)
                    if not self._is_system_off_without_function():
                        self.tts.speak(self._tr("export_done"))
                except Exception as e:
                    print("Grammar export error:", e)

        tk.Button(
            history_nav_row,
            text=self._tr("grammar_fix_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#064E3B" if is_dark else "#ECFDF5",
            fg="#6EE7B7" if is_dark else "#047857",
            relief="flat",
            padx=8,
            pady=1,
            cursor="hand2",
            command=run_fix_grammar
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            g_btn_row,
            text=self._tr("grammar_improve_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#312E81" if is_dark else "#EEF2FF",
            fg="#C7D2FE" if is_dark else "#4338CA",
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2",
            command=run_improve_text
        ).pack(side="left", padx=(0, 3))

        tk.Button(
            g_btn_row,
            text=self._tr("grammar_delete_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#7F1D1D" if is_dark else "#FEE2E2",
            fg="#FCA5A5" if is_dark else "#B91C1C",
            relief="flat",
            padx=7,
            pady=3,
            cursor="hand2",
            command=delete_grammar_text
        ).pack(side="left")

        tk.Button(
            g_btn_row,
            text=self._tr("grammar_copy_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#334155" if is_dark else "#F1F5F9",
            fg="#E2E8F0" if is_dark else "#334155",
            relief="flat",
            padx=6,
            pady=3,
            cursor="hand2",
            command=copy_grammar_out
        ).pack(side="right", padx=(2, 0))

        tk.Button(
            g_btn_row,
            text=self._tr("export_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#1E3A8A" if is_dark else "#E0F2FE",
            fg="#93C5FD" if is_dark else "#0369A1",
            relief="flat",
            padx=6,
            pady=3,
            cursor="hand2",
            command=export_grammar_out
        ).pack(side="right", padx=(2, 0))

        tk.Checkbutton(
            g_btn_row,
            text=self._tr("da_to_en_badge"),
            variable=g_da_to_en_var,
            indicatoron=False,
            font=("Segoe UI", 8, "bold"),
            bg="#1E3A8A" if is_dark else "#E0F2FE",
            fg="#93C5FD" if is_dark else "#0369A1",
            selectcolor="#0284C7",
            relief="flat",
            padx=5,
            pady=2,
            cursor="hand2",
            command=toggle_g_da_to_en
        ).pack(side="right", padx=(2, 0))

        tk.Button(
            g_btn_row,
            text=self._tr("grammar_send_note_btn"),
            font=("Segoe UI", 8, "bold"),
            bg="#451A03" if is_dark else "#FEF3C7",
            fg="#FDE68A" if is_dark else "#92400E",
            relief="flat",
            padx=6,
            pady=3,
            cursor="hand2",
            command=send_grammar_to_note
        ).pack(side="right", padx=(2, 0))

        # --- AI helper (Pro): Fix with AI and Rewrite. Every change is listed and can be undone one at a time ---
        ai_modes = list(_llm_engine.MODES)
        ai_cur = [None]       # the changes belonging to the text on show
        ai_busy = [False]
        ai_row = tk.Frame(grammar_tab, bg=tab_bg)
        ai_fix_btn = tk.Button(
            ai_row, text=self._tr("ai_fix_btn"), font=("Segoe UI", 8, "bold"),
            bg="#4C1D95" if is_dark else "#EDE9FE", fg="#DDD6FE" if is_dark else "#5B21B6",
            relief="flat", padx=8, pady=3, cursor="hand2", command=lambda: _run_ai("fix"))
        ai_fix_btn.pack(side="left")
        ai_mode_combo = ttk.Combobox(ai_row, state="readonly", width=13,
                                     values=[self._tr("ai_mode_" + m) for m in ai_modes])
        ai_mode_combo.current(0)
        ai_mode_combo.pack(side="left", padx=(8, 3))
        ai_rewrite_btn = tk.Button(
            ai_row, text=self._tr("ai_rewrite_btn"), font=("Segoe UI", 8, "bold"),
            bg="#4C1D95" if is_dark else "#EDE9FE", fg="#DDD6FE" if is_dark else "#5B21B6",
            relief="flat", padx=8, pady=3, cursor="hand2", command=lambda: _run_ai("rewrite"))
        ai_rewrite_btn.pack(side="left")
        ai_hint = tk.Label(ai_row, text="", font=("Segoe UI", 8), fg=muted_fg, bg=tab_bg)
        ai_hint.pack(side="left", padx=(8, 0))

        ai_changes = tk.Frame(grammar_tab, bg=tab_bg)
        ai_changes_title = tk.Label(ai_changes, text="", font=("Segoe UI", 8, "bold"), fg=muted_fg, bg=tab_bg,
                                    anchor="w", justify="left", wraplength=430)
        ai_changes_title.pack(fill="x")
        ai_holder = tk.Frame(ai_changes, bg=tab_bg)
        ai_holder.pack(fill="x")
        ai_canvas = tk.Canvas(ai_holder, height=92, bg=tab_bg, highlightthickness=0)
        ai_scroll = ttk.Scrollbar(ai_holder, orient="vertical", command=ai_canvas.yview)
        ai_inner = tk.Frame(ai_canvas, bg=tab_bg)
        ai_canvas.create_window((0, 0), window=ai_inner, anchor="nw")
        ai_inner.bind("<Configure>", lambda _e: ai_canvas.configure(scrollregion=ai_canvas.bbox("all")))
        ai_canvas.configure(yscrollcommand=ai_scroll.set)
        ai_canvas.pack(side="left", fill="x", expand=True)
        ai_scroll.pack(side="right", fill="y")
        ai_canvas.bind("<MouseWheel>", lambda e: ai_canvas.yview_scroll(-1 * (e.delta // 120), "units"))

        def _refresh_ai_row():
            try:
                ai_row.pack(fill="x", pady=(0, 4), after=g_btn_row)  # always shown, so the buttons can be found
                ai_hint.config(text=self._tr("ai_hint_on" if self.llm_on else "ai_hint_off"))
            except tk.TclError:
                self._grammar_ai_refresh = None

        def _ai_summary_text(state):
            counts = _textdiff.summarize(state["hunks"], state["rejected"])
            if not counts:
                return self._tr("ai_none")
            parts = ", ".join(f"{self._tr('ai_k_' + kind)} ×{n}" for kind, n in counts.items())
            return self._tr("ai_summary", n=sum(counts.values()), parts=parts)

        def _render_ai_changes():
            for child in ai_inner.winfo_children():
                child.destroy()
            state = ai_cur[0]
            if not state or not state["hunks"]:
                ai_changes.pack_forget()
                return
            ai_changes_title.config(text=self._tr("ai_changes_title", count=len(state["hunks"])) + "\n"
                                    + _ai_summary_text(state))
            for idx, hunk in enumerate(state["hunks"]):
                undone = idx in state["rejected"]
                row = tk.Frame(ai_inner, bg=tab_bg)
                row.pack(fill="x", pady=1, anchor="w")
                tk.Button(row, text="↩" if undone else "✕", width=2, font=("Segoe UI", 8, "bold"),
                          bg="#334155" if is_dark else "#E2E8F0", fg="#F8FAFC" if is_dark else "#334155",
                          relief="flat", cursor="hand2",
                          command=lambda i=idx: _toggle_ai_change(i)).pack(side="left")
                tk.Label(row, text=_textdiff.describe(hunk), bg=tab_bg, anchor="w", justify="left",
                         fg=muted_fg if undone else tab_fg,
                         font=("Segoe UI", 8, "overstrike" if undone else "normal")).pack(side="left", padx=(6, 0))
            ai_changes.pack(fill="x", pady=(4, 0), after=confuse_row)
            ai_canvas.yview_moveto(0)

        def _ai_show(state):
            ai_cur[0] = state
            _render_ai_changes()

        def _toggle_ai_change(idx):
            state = ai_cur[0]
            if not state:
                return
            state["rejected"] ^= {idx}
            text = _textdiff.apply_hunks(state["units"], state["hunks"], state["rejected"])
            cur = history_state["cursor"]
            if 0 <= cur < len(history_state["entries"]):
                history_state["entries"][cur]["text"] = text
            grammar_output.delete("1.0", tk.END)
            grammar_output.insert("1.0", text)
            grammar_status_lbl.config(text=self._tr("ai_done_fmt", count=len(state["hunks"]) - len(state["rejected"])))
            _render_ai_changes()

        def _run_ai(kind):
            if ai_busy[0]:
                return
            if not self.llm_on:
                self._llm_offer_enable()
                if not self.llm_on:
                    return
            if self.llm.status() == "no_model":
                self._llm_offer_download()
                return
            src = _get_active_grammar_source()
            if not src:
                return
            status = self.llm.status()
            if status not in ("ready", "idle"):
                grammar_status_lbl.config(text=self._llm_status_text())
                return
            lang_mode = g_lang_var.get()
            lang = "da" if lang_mode == "Dansk" else "en"
            mode = ai_modes[max(0, ai_mode_combo.current())]
            if kind == "rewrite" and len(src) > _llm_engine.CHUNK_CHARS * 2:
                grammar_status_lbl.config(text=self._tr("ai_too_long"))
                return
            # The quick local fix goes first (letter swaps, common mistakes); the model then improves on that
            model_input = _local_grammar_and_spelling_fix(src, lang_mode)[0] if kind == "fix" else src
            ai_busy[0] = True
            grammar_status_lbl.config(text=self._tr("ai_working"))

            def work():
                try:
                    result = (self.llm.fix_grammar(model_input, lang) if kind == "fix"
                              else self.llm.rewrite(model_input, lang, mode))
                    reason = self.llm.last_error
                except Exception as e:
                    result, reason = None, str(e)
                self.ui.call(done, result, reason)

            def done(result, reason):
                ai_busy[0] = False
                try:
                    if not grammar_output.winfo_exists():
                        return
                except tk.TclError:
                    return
                if result is None:
                    grammar_status_lbl.config(text=self._tr("ai_failed", reason=reason or self._tr("ai_rejected")))
                    return
                split = _textdiff.split_words if kind == "fix" else _textdiff.split_sentences
                old_units = split(src)
                hunks = _textdiff.diff_hunks(old_units, split(result))
                if not hunks:
                    grammar_status_lbl.config(text=self._tr("ai_none"))
                    return
                state = {"units": old_units, "hunks": hunks, "rejected": set(), "kind": kind}
                text = _textdiff.apply_hunks(old_units, hunks)
                _push_history_entry(text, self._tr("ai_done_fmt", count=len(hunks)), is_preview=(kind == "rewrite"))
                entry = history_state["entries"][history_state["cursor"]]
                entry["ai"] = state
                _ai_show(state)
                if kind == "fix":  # the mistakes found feed the word practice, like the normal Fix button
                    self._record_corrections(src, [f"{h['old'].strip()} → {h['new'].strip()}" for h in hunks
                                                   if h["old"].strip() and h["new"].strip()], lang_mode)

            threading.Thread(target=work, daemon=True, name="ai-text").start()

        self._grammar_ai_refresh = _refresh_ai_row
        _refresh_ai_row()

        # --- Tab 4: Dictionary ---
        dict_tab = tk.Frame(notes_tabs, bg=tab_bg, padx=6, pady=6)
        notes_tabs.add(dict_tab, text=self._tr("dict_tab"))
        self._notes_tabs = notes_tabs
        self._notes_tab_frames = {"note": note_tab, "todo": todo_tab, "grammar": grammar_tab, "dict": dict_tab}
        self._apply_tab_order()
        self._enable_tab_drag(notes_tabs)

        d_row = tk.Frame(dict_tab, bg=tab_bg)
        d_row.pack(fill="x", pady=(0, 6))

        dict_var = tk.StringVar()
        dict_entry = tk.Entry(
            d_row,
            textvariable=dict_var,
            font=("Verdana", 9),
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            relief="solid",
            bd=1
        )
        dict_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))

        link_row = tk.Frame(dict_tab, bg=tab_bg)
        link_row.pack(side="bottom", fill="x", pady=(4, 0))
        def open_dictionary_page(site):
            word = (dict_var.get() or "").strip().lower()
            if NET_STATE["offline_only"]:
                dict_result.delete("1.0", tk.END)
                dict_result.insert("1.0", self._tr("link_offline"))
            elif word:
                webbrowser.open(DICTIONARY_PAGES[site].format(urllib.parse.quote(word)))

        for site in DICTIONARY_PAGES:
            tk.Button(
                link_row, text="🔗 " + site, font=("Segoe UI", 8, "bold"), bg="#E0F2FE", fg="#0369A1",
                relief="flat", padx=7, cursor="hand2", command=lambda n=site: open_dictionary_page(n)
            ).pack(side="left", padx=(0, 4))

        dict_result = tk.Text(
            dict_tab,
            height=7,
            width=46,
            font=("Verdana", 9),
            bg=entry_bg,
            fg=entry_fg,
            insertbackground=entry_fg,
            wrap="word",
            relief="solid",
            bd=1,
            padx=8,
            pady=8
        )
        dict_result.pack(fill="both", expand=True)
        dict_result.insert("1.0", self._tr("dict_placeholder"))
        self._register_comfort(self.notepad_text, grammar_input, grammar_output, dict_result)

        dict_state = {"raw_text": self._tr("dict_placeholder"), "syllable_mode": False}

        def _render_dict_box():
            if not dict_result.winfo_exists():
                return
            cur_lang = self.language_var.get()
            txt = (
                _syllable_splitter.split_text(dict_state["raw_text"], lang=cur_lang)
                if dict_state["syllable_mode"]
                else dict_state["raw_text"]
            )
            dict_result.delete("1.0", tk.END)
            dict_result.insert("1.0", txt)

        def lookup_word(event=None):
            w = (dict_var.get() or "").strip().lower()
            if not w:
                return
            dict_state["raw_text"] = self._tr("dict_looking_up", word=w)
            _render_dict_box()
            is_da_mode = (self.language_var.get() == "da")

            def _fetch():
                built_in = LOCAL_DICTS["da" if is_da_mode else "en"].describe(w)
                meaning = built_in
                if is_da_mode:
                    if not meaning:
                        meaning = lookup_danish_dictionary_entry(w)
                    if not meaning:
                        # An inflected form such as "bøgerne": explain it through its base form
                        for lemma, _ in COR.lemmas(w)[:2]:
                            if lemma.lower() != w:
                                found = lookup_danish_dictionary_entry(lemma)
                                if found:
                                    meaning = f"{w} er en form af '{lemma}'.\n\n{found}"
                                    break
                    note = COR.describe(w)
                    if note:
                        meaning = f"{meaning}\n\n{note}" if meaning else f"{w.capitalize()}\n{note}"

                # English dictionaries are not used in Danish mode: "gift" or "and" mean other things
                if not meaning and not is_da_mode:
                    try:
                        url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(w)}"
                        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                        with online_urlopen(req, timeout=5) as resp:
                            data = json.loads(resp.read().decode("utf-8"))
                        if isinstance(data, list) and data:
                            meanings = data[0].get("meanings") or []
                            lines = []
                            for m_item in meanings[:2]:
                                pos = m_item.get("partOfSpeech", "")
                                defs = m_item.get("definitions") or []
                                if defs:
                                    d_txt = defs[0].get("definition", "")
                                    lines.append(f"({pos}) {d_txt}" if pos else d_txt)
                            meaning = "\n".join(lines).strip()
                            if meaning:
                                meaning += "\nSource: Wiktionary (CC BY-SA), via dictionaryapi.dev"
                    except Exception:
                        meaning = ""

                if not meaning and not is_da_mode:
                    try:
                        wiki_url = (
                            "https://en.wiktionary.org/w/api.php?action=query&prop=extracts"
                            f"&explaintext=1&format=json&titles={urllib.parse.quote(w)}"
                        )
                        req = urllib.request.Request(wiki_url, headers={"User-Agent": "Mozilla/5.0"})
                        with online_urlopen(req, timeout=5) as resp:
                            payload = json.loads(resp.read().decode("utf-8"))
                        pages = ((payload.get("query") or {}).get("pages") or {})
                        for page_id, p in pages.items():
                            if str(page_id) == "-1":
                                continue
                            ext = (p.get("extract") or "").strip()
                            if ext:
                                lines = [ln.strip() for ln in ext.splitlines() if ln.strip() and not ln.strip().startswith("==")]
                                if lines:
                                    meaning = "\n".join(lines[:3]) + "\nSource: English Wiktionary (CC BY-SA 4.0)"
                                    break
                    except Exception:
                        meaning = ""

                if not meaning and not is_da_mode:
                    known = set(self.predictor.en_vocab)
                    for base in english_base_forms(w, known):
                        try:
                            url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(base)}"
                            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                            with online_urlopen(req, timeout=5) as resp:
                                entry = json.loads(resp.read().decode("utf-8"))[0]["meanings"][0]
                            meaning = (f"'{w}' is a form of '{base}'.\n({entry.get('partOfSpeech', '')}) "
                                       f"{entry['definitions'][0]['definition']}"
                                       "\nSource: Wiktionary (CC BY-SA), via dictionaryapi.dev")
                            break
                        except Exception:
                            continue

                if not meaning:
                    vocab_set = {item.lower() for item in self.predictor.get_active_vocab()}
                    if w in vocab_set:
                        meaning = self._tr("dict_common_word", word=w.capitalize())
                    else:
                        meaning = self._tr("dict_not_found", word=w)

                if NET_STATE["offline_only"] and not built_in:
                    meaning += "\n\n" + self._tr("offline_note")

                def _show():
                    if dict_result.winfo_exists():
                        dict_state["raw_text"] = meaning
                        _render_dict_box()

                self.ui.call(_show)

            threading.Thread(target=_fetch, daemon=True).start()

        def toggle_dict_syllables():
            dict_state["syllable_mode"] = not dict_state["syllable_mode"]
            dict_syl_btn.config(
                text=self._tr("syllable_off_btn") if dict_state["syllable_mode"] else self._tr("syllable_btn")
            )
            _render_dict_box()

        def play_dict_meaning():
            txt = (dict_state["raw_text"] or dict_result.get("1.0", tk.END)).strip()
            if txt:
                self._set_read_button_state(True)
                self._show_reader_banner(txt)
                self.tts.speak(txt, on_finish=lambda: self.ui.call(self._on_read_finished))

        dict_syl_btn = tk.Button(
            d_row, text=self._tr("syllable_btn"), font=("Segoe UI", 8, "bold"),
            bg="#312E81" if is_dark else "#EEF2FF", fg="#C7D2FE" if is_dark else "#4338CA",
            relief="flat", padx=7, cursor="hand2",
            command=toggle_dict_syllables
        )
        dict_syl_btn.pack(side="right", padx=(4, 0))

        tk.Button(
            d_row, text=self._tr("play_btn"), font=("Segoe UI", 8, "bold"),
            bg="#064E3B" if is_dark else "#ECFDF5", fg="#6EE7B7" if is_dark else "#059669", relief="flat", padx=8, cursor="hand2",
            command=play_dict_meaning
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            d_row, text=self._tr("define_btn"), font=("Segoe UI", 8, "bold"),
            bg="#FEF3C7", fg="#92400E", relief="flat", padx=8, cursor="hand2",
            command=lookup_word
        ).pack(side="right")

        dict_entry.bind("<Return>", lookup_word)

    def run(self):
        self.root.after(200, close_splash)
        self.root.mainloop()


if __name__ == "__main__":
    app = DyslexiaFloatingApp()
    app.run()