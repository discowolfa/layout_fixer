import ctypes
import math
import os
import random
import re
import string
import sys
import threading
import time
import traceback
import wave
import winsound
from dataclasses import dataclass, field
from ctypes import wintypes

import keyboard
import pyperclip
import pystray
from PIL import Image, ImageDraw, ImageFont
from wordfreq import top_n_list, zipf_frequency


EN_TO_RU = {
    "`": "ё",
    "q": "й",
    "w": "ц",
    "e": "у",
    "r": "к",
    "t": "е",
    "y": "н",
    "u": "г",
    "i": "ш",
    "o": "щ",
    "p": "з",
    "[": "х",
    "]": "ъ",
    "a": "ф",
    "s": "ы",
    "d": "в",
    "f": "а",
    "g": "п",
    "h": "р",
    "j": "о",
    "k": "л",
    "l": "д",
    ";": "ж",
    "ñ": "ж",
    "'": "э",
    "z": "я",
    "x": "ч",
    "c": "с",
    "v": "м",
    "b": "и",
    "n": "т",
    "m": "ь",
    ",": "б",
    ".": "ю",
    "/": ".",
    "´": "х",
    "¨": "х",
    "^": "х",
    "~": "х",
    "ˋ": "х",
    "ˊ": "х",
    "ˆ": "х",
    "˜": "х",
}
RU_TO_EN = {value: key for key, value in EN_TO_RU.items()}

SHORT_RU_WORDS = {
    "а",
    "в",
    "и",
    "к",
    "о",
    "с",
    "у",
    "я",
    "бы",
    "вы",
    "да",
    "до",
    "ее",
    "её",
    "же",
    "за",
    "из",
    "ли",
    "мы",
    "на",
    "не",
    "но",
    "он",
    "от",
    "по",
    "та",
    "то",
    "ты",
    "уж",
    "что",
    "как",
    "все",
    "всё",
    "еще",
    "ещё",
    "уже",
    "для",
    "или",
    "это",
}
SHORT_EN_KEYS_FOR_RU_WORDS = {
    "".join(RU_TO_EN.get(char, char) for char in word)
    for word in SHORT_RU_WORDS
    if len(word) <= 3
}

SHORT_EN_WORDS = {
    "a",
    "i",
    "am",
    "an",
    "as",
    "at",
    "be",
    "by",
    "do",
    "go",
    "he",
    "if",
    "in",
    "is",
    "it",
    "me",
    "my",
    "no",
    "of",
    "on",
    "or",
    "so",
    "to",
    "up",
    "us",
    "we",
    "are",
    "for",
    "not",
    "the",
    "you",
}

SHORT_ES_WORDS = {
    "a",
    "al",
    "de",
    "del",
    "el",
    "en",
    "es",
    "la",
    "lo",
    "los",
    "las",
    "me",
    "mi",
    "no",
    "por",
    "que",
    "qué",
    "se",
    "si",
    "sí",
    "te",
    "tu",
    "un",
    "una",
    "y",
    "yo",
}

LAYOUT_IDS = {
    "EN": "00000409",  # English (United States)
    "RU": "00000419",  # Russian
    "ES": "00000C0A",  # Spanish (Spain)
}

PRIMARY_LAYOUT_NAMES = {
    0x09: "EN",
    0x19: "RU",
    0x0A: "ES",
}

TRAY_COLORS = {
    "EN": ((32, 91, 214), (255, 255, 255)),
    "RU": ((211, 47, 47), (255, 255, 255)),
    "ES": ((245, 184, 0), (28, 28, 28)),
    "??": ((85, 85, 85), (255, 255, 255)),
}
TRAY_PAUSED_COLORS = ((94, 94, 94), (245, 245, 245))

APP_NAME = "Layout Fixer"
APP_VERSION = "1.2.7"
APP_AUTHOR = "Dmitrii Meius"
MB_OK = 0x00000000
MB_ICONINFORMATION = 0x00000040
CAPS_LOCK_DOUBLE_PRESS_SECONDS = 0.45
VK_CAPITAL = 0x14
KEYEVENTF_KEYUP = 0x0002
CAPS_LOCK_IGNORE_SECONDS = 0.25
ERROR_ALREADY_EXISTS = 183
APP_MUTEX_NAME = "Local\\DmitriiMeiusLayoutFixer"
APP_LOCK_DIR = os.path.join(os.environ.get("TEMP", "."), "layout_fixer_app.lock")
SUPPORTED_LANGUAGES = ("EN", "RU", "ES")
SOUND_THEMES = ("soft", "clicks", "pistol", "rifle", "system", "off")
SPANISH_DEAD_KEY_NAMES = {
    "acute",
    "dead acute",
    "grave",
    "dead grave",
    "circumflex",
    "dead circumflex",
    "tilde",
    "dead tilde",
    "diaeresis",
    "dead diaeresis",
    "umlaut",
    "dead umlaut",
}
SPANISH_DEAD_KEY_CHARS = "`´¨^~ˋˊˆ˜"
EN_LAYOUT_LETTER_KEYS = set("`[];'´¨^~ˋˊˆ˜")
PREFIX_LANG_CODES = {
    "EN": "en",
    "RU": "ru",
    "ES": "es",
}
PREFIX_WORD_LIMIT = 60000
PREFIX_MAX_LEN = 12
SOUND_THEME_LABELS = {
    "soft": "Soft tones",
    "clicks": "Clicks",
    "pistol": "Pistol click",
    "rifle": "Rifle click",
    "system": "System beep",
    "off": "Off",
}
LANGUAGE_LABELS = {
    "EN": "English",
    "RU": "Russian",
    "ES": "Spanish",
}
HELP_TEXT = {
    "EN": (
        "Layout Fixer checks completed words against English, Russian, and Spanish.\n\n"
        "If the word looks like it was typed with the wrong keyboard layout, it rewrites the word, "
        "switches to the detected layout, and plays a short sound.\n\n"
        "Use the language checkboxes to choose which languages are active.\n"
            "Press Caps Lock once to switch to the next active layout, even while monitoring is paused.\n"
            "Double-press Caps Lock to pause or resume word monitoring and corrections."
    ),
    "RU": (
        "Layout Fixer проверяет завершенные слова по английскому, русскому и испанскому.\n\n"
        "Если слово похоже на текст, набранный в неправильной раскладке, программа заменяет слово, "
        "переключает раскладку на найденный язык и проигрывает короткий звук.\n\n"
        "Галочками языков выбери, какие языки активны.\n"
            "Одно нажатие Caps Lock переключает на следующую активную раскладку даже на паузе.\n"
            "Двойное нажатие Caps Lock ставит на паузу или возвращает мониторинг и исправления слов."
    ),
    "ES": (
        "Layout Fixer comprueba cada palabra terminada en ingles, ruso y espanol.\n\n"
        "Si una palabra parece escrita con una distribucion de teclado incorrecta, la corrige, "
        "cambia a la distribucion detectada y reproduce un sonido corto.\n\n"
        "Usa las casillas de idioma para elegir que idiomas estan activos.\n"
        "Pulsa Caps Lock una vez para cambiar a la siguiente distribucion activa, incluso en pausa.\n"
        "Pulsa Caps Lock dos veces para pausar o reanudar el monitoreo y las correcciones."
    ),
}

MAPVK_VSC_TO_VK_EX = 3

WORD_RE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñА-Яа-яЁё'´`.,;\[\]/-]+$")
HAS_EN_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]")
HAS_RU_RE = re.compile(r"[А-Яа-яЁё]")

WORD_DELIMITERS = {
    "space": " ",
    "enter": "\n",
    "tab": "\t",
    ".": ".",
    ",": ",",
    ";": ";",
    ":": ":",
    "!": "!",
    "?": "?",
    ")": ")",
    "]": "]",
    "}": "}",
    "dot": ".",
    "comma": ",",
    "semicolon": ";",
}

KEY_NAME_TO_CHAR = {
    "minus": "-",
    "equals": "=",
    "backtick": "`",
    "grave": "`",
    "left bracket": "[",
    "right bracket": "]",
    "backslash": "\\",
    "semicolon": ";",
    "apostrophe": "'",
    "comma": ",",
    "dot": ".",
    "period": ".",
    "slash": "/",
}

SHIFTED_KEYS = {
    "`": "~",
    "1": "!",
    "2": "@",
    "3": "#",
    "4": "$",
    "5": "%",
    "6": "^",
    "7": "&",
    "8": "*",
    "9": "(",
    "0": ")",
    "-": "_",
    "=": "+",
    "[": "{",
    "]": "}",
    "\\": "|",
    ";": ":",
    "'": '"',
    ",": "<",
    ".": ">",
    "/": "?",
}


@dataclass(frozen=True)
class FixDecision:
    fixed: str
    target_layout: str | None
    reason: str


@dataclass
class Config:
    min_score: float = 3.0
    min_advantage: float = 1.0
    keep_score: float = 2.8
    gibberish_score: float = 2.0
    completed_ru_score: float = 1.2
    completed_ru_min_len: int = 6
    prefix_fix_min_chars: int = 3
    prefix_fix_min_count: int = 2
    max_word_len: int = 48
    debug: bool = False
    enabled: bool = True
    switch_system_layout: bool = True
    beep_on_fix: bool = True
    use_wav_sound: bool = True
    show_tray_icon: bool = True
    restore_clipboard: bool = True
    sound_theme: str = "clicks"
    enabled_languages: set[str] = field(default_factory=lambda: set(SUPPORTED_LANGUAGES))


config = Config()
buffer = ""
is_fixing = False
caps_lock_timer: threading.Timer | None = None
caps_lock_lock = threading.Lock()
ignore_caps_lock_until = 0.0
prefix_counts: dict[str, dict[str, int]] | None = None
prefix_lock = threading.Lock()
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
error_log_file = os.path.join(os.environ.get("TEMP", "."), "layout_fixer_error.log")

HKL = wintypes.HANDLE
KLF_ACTIVATE = 0x00000001
WM_INPUTLANGCHANGEREQUEST = 0x0050

user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetKeyboardLayout.argtypes = (wintypes.DWORD,)
user32.GetKeyboardLayout.restype = HKL
user32.GetKeyboardLayoutList.argtypes = (ctypes.c_int, ctypes.POINTER(HKL))
user32.GetKeyboardLayoutList.restype = ctypes.c_int
user32.LoadKeyboardLayoutW.argtypes = (wintypes.LPCWSTR, wintypes.UINT)
user32.LoadKeyboardLayoutW.restype = HKL
user32.UnloadKeyboardLayout.argtypes = (HKL,)
user32.UnloadKeyboardLayout.restype = wintypes.BOOL
user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.PostMessageW.restype = wintypes.BOOL
user32.MessageBoxW.argtypes = (wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT)
user32.MessageBoxW.restype = ctypes.c_int
user32.GetKeyState.argtypes = (ctypes.c_int,)
user32.GetKeyState.restype = ctypes.c_short
user32.keybd_event.argtypes = (ctypes.c_ubyte, ctypes.c_ubyte, wintypes.DWORD, ctypes.c_void_p)
user32.keybd_event.restype = None
user32.MapVirtualKeyExW.argtypes = (wintypes.UINT, wintypes.UINT, HKL)
user32.MapVirtualKeyExW.restype = wintypes.UINT
user32.GetKeyboardState.argtypes = (ctypes.POINTER(ctypes.c_ubyte),)
user32.GetKeyboardState.restype = wintypes.BOOL
user32.ToUnicodeEx.argtypes = (
    wintypes.UINT,
    wintypes.UINT,
    ctypes.POINTER(ctypes.c_ubyte),
    wintypes.LPWSTR,
    ctypes.c_int,
    wintypes.UINT,
    HKL,
)
user32.ToUnicodeEx.restype = ctypes.c_int
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.GetLastError.argtypes = ()
kernel32.GetLastError.restype = wintypes.DWORD
kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel32.CloseHandle.restype = wintypes.BOOL
sound_files: dict[str, str] = {}
stop_event = threading.Event()
tray_icon: pystray.Icon | None = None
about_lock = threading.Lock()
app_mutex = None


def safe_print(message: str) -> None:
    if sys.stdout is None:
        return

    try:
        print(message, flush=True)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "utf-8"
        safe_message = message.encode(encoding, errors="replace").decode(encoding, errors="replace")
        print(safe_message, flush=True)


def log(message: str) -> None:
    if config.debug:
        safe_print(message)


def log_error(message: str) -> None:
    try:
        with open(error_log_file, "a", encoding="utf-8") as file:
            file.write(message.rstrip() + "\n")
    except OSError:
        pass


def convert_layout(text: str, table: dict[str, str]) -> str:
    result = []

    for char in text:
        converted = table.get(char.lower())
        if converted is None:
            result.append(char)
            continue

        result.append(converted.upper() if char.isupper() else converted)

    return "".join(result)


def convert_en_to_ru(text: str) -> str:
    return convert_layout(text, EN_TO_RU)


def en_to_ru_variants(text: str) -> list[str]:
    variants = [convert_en_to_ru(text)]
    replacements = []

    # Spanish (Spain) can emit accent/dead-key characters on physical keys
    # that correspond to Russian letters in the Russian layout.
    if any(char in text for char in SPANISH_DEAD_KEY_CHARS):
        accent_pattern = f"[{re.escape(SPANISH_DEAD_KEY_CHARS)}]+"
        replacements.append(re.sub(accent_pattern, "[", text))

        replaced = text
        for accent in SPANISH_DEAD_KEY_CHARS:
            replaced = replaced.replace(accent, "[")
        replacements.append(replaced)

    for candidate in replacements:
        variants.append(convert_en_to_ru(candidate))

    unique = []
    seen = set()
    for variant in variants:
        if variant not in seen:
            unique.append(variant)
            seen.add(variant)

    return unique


def convert_ru_to_en(text: str) -> str:
    return convert_layout(text, RU_TO_EN)


def is_mixed_layout_noise(text: str) -> bool:
    return bool(HAS_EN_RE.search(text) and HAS_RU_RE.search(text))


def text_layout(text: str) -> str | None:
    has_en = bool(HAS_EN_RE.search(text))
    has_ru = bool(HAS_RU_RE.search(text))

    if has_en and has_ru:
        return "MIXED"
    if has_en:
        return "EN"
    if has_ru:
        return "RU"
    return None


def score_for_layout(text: str, layout: str | None) -> float:
    if layout == "EN":
        return word_score(text, "en")
    if layout == "RU":
        return word_score(text, "ru")
    if layout == "ES":
        return word_score(text, "es")
    return 0.0


def is_language_enabled(layout: str | None) -> bool:
    return layout in config.enabled_languages


def enabled_language_list() -> list[str]:
    return [layout for layout in SUPPORTED_LANGUAGES if layout in config.enabled_languages]


def visible_layout_for_target(layout: str | None) -> str | None:
    if layout == "RU":
        return "RU"
    if layout in ("EN", "ES"):
        return "EN"
    return None


def best_readable_layout(text: str) -> tuple[str | None, float]:
    languages = enabled_language_list()
    if not languages:
        return None, 0.0

    scores = [(score_for_layout(text, layout), layout) for layout in languages]
    score, layout = max(scores, key=lambda item: item[0])
    return layout, score


def add_latin_conversion_candidates(
    candidates: list[tuple[float, str, str, str]],
    fixed: str,
    en_score: float,
    es_score: float,
    reason_prefix: str,
) -> None:
    latin_scores = {"EN": en_score, "ES": es_score}

    for layout in ("EN", "ES"):
        if not is_language_enabled(layout):
            continue

        score = latin_scores[layout]
        other_layout = "ES" if layout == "EN" else "EN"
        other_score = latin_scores[other_layout]
        if other_score > score + config.min_advantage:
            continue

        candidates.append((score, fixed, layout, f"{reason_prefix} {layout} text"))


def normalize_dictionary_word(word: str) -> str | None:
    lowered = word.lower().strip(string.punctuation + "«»“”")
    if not lowered or len(lowered) > config.max_word_len:
        return None
    if any(char.isdigit() for char in lowered):
        return None
    if not WORD_RE.match(lowered):
        return None
    return lowered


def build_prefix_counts() -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {layout: {} for layout in SUPPORTED_LANGUAGES}

    for layout, lang_code in PREFIX_LANG_CODES.items():
        try:
            words = top_n_list(lang_code, PREFIX_WORD_LIMIT)
        except Exception:
            log_error("[PREFIX]\n" + traceback.format_exc())
            continue

        for word in words:
            normalized = normalize_dictionary_word(word)
            if not normalized:
                continue

            max_len = min(len(normalized), PREFIX_MAX_LEN)
            for length in range(config.prefix_fix_min_chars, max_len + 1):
                prefix = normalized[:length]
                counts[layout][prefix] = counts[layout].get(prefix, 0) + 1

    return counts


def get_prefix_counts() -> dict[str, dict[str, int]]:
    global prefix_counts

    if prefix_counts is not None:
        return prefix_counts

    with prefix_lock:
        if prefix_counts is None:
            prefix_counts = build_prefix_counts()

    return prefix_counts


def prefix_count(text: str, layout: str) -> int:
    normalized = normalize_dictionary_word(text)
    if not normalized or len(normalized) < config.prefix_fix_min_chars:
        return 0

    return get_prefix_counts().get(layout, {}).get(normalized, 0)


def max_prefix_count(text: str, layout: str) -> int:
    normalized = normalize_dictionary_word(text)
    if not normalized:
        return 0

    counts = get_prefix_counts().get(layout, {})
    max_len = min(len(normalized), PREFIX_MAX_LEN)
    return max((counts.get(normalized[:length], 0) for length in range(config.prefix_fix_min_chars, max_len + 1)), default=0)


def prefix_scores_for_text(text: str) -> dict[str, int]:
    return {layout: prefix_count(text, layout) for layout in enabled_language_list()}


def should_ignore(text: str) -> bool:
    lowered = text.lower().strip()

    if not lowered:
        return True

    if len(lowered) > config.max_word_len:
        return True

    if not WORD_RE.match(lowered):
        return True

    ignored_parts = (
        "http",
        "www.",
        ".com",
        ".ru",
        ".org",
        ".net",
        ".io",
        "@",
        "\\",
        "git",
        "npm",
        "pip",
        "python",
        ".py",
        ".js",
        ".ts",
        ".html",
        ".css",
        ".json",
        ".md",
    )
    if any(part in lowered for part in ignored_parts):
        return True

    return any(char.isdigit() for char in lowered)


def word_score(word: str, lang: str) -> float:
    lowered = word.lower().strip(string.punctuation + "«»“”")

    if not lowered:
        return 0.0

    if lang == "ru" and lowered in SHORT_RU_WORDS:
        return 6.0

    if lang == "en" and lowered in SHORT_EN_WORDS:
        return 6.0

    if lang == "es" and lowered in SHORT_ES_WORDS:
        return 6.0

    try:
        return zipf_frequency(lowered, lang)
    except Exception:
        log_error("[WORD_SCORE]\n" + traceback.format_exc())
        return 0.0


def detect_best_variant(original: str) -> FixDecision:
    en_to_ru = convert_en_to_ru(original)
    en_to_ru_options = en_to_ru_variants(original)
    ru_to_en = convert_ru_to_en(original)
    original_layout = text_layout(original)

    original_en_score = word_score(original, "en")
    original_es_score = word_score(original, "es")
    original_ru_score = word_score(original, "ru")
    converted_ru_options = [(word_score(option, "ru"), option) for option in en_to_ru_options]
    converted_ru_score, en_to_ru = max(converted_ru_options, key=lambda item: item[0])
    converted_en_score = word_score(ru_to_en, "en")
    converted_es_score = word_score(ru_to_en, "es")
    original_score = max(original_en_score, original_es_score, original_ru_score)

    log(
        "[SCORE] "
        f"original='{original}' "
        f"orig_en={original_en_score:.2f} "
        f"orig_es={original_es_score:.2f} "
        f"orig_ru={original_ru_score:.2f} "
        f"en_to_ru='{en_to_ru}' ru={converted_ru_score:.2f} "
        f"ru_to_en='{ru_to_en}' en={converted_en_score:.2f} es={converted_es_score:.2f}"
    )

    original_candidates = []
    conversion_candidates = []

    if original_layout == "RU":
        if is_language_enabled("RU"):
            original_candidates.append((original_ru_score, original, "RU", "original RU text"))
        add_latin_conversion_candidates(
            conversion_candidates,
            ru_to_en,
            converted_en_score,
            converted_es_score,
            "typed RU keys for",
        )
    elif original_layout == "EN":
        if is_language_enabled("EN"):
            original_candidates.append((original_en_score, original, "EN", "original EN text"))
        if is_language_enabled("ES"):
            original_candidates.append((original_es_score, original, "ES", "original ES text"))
        if is_language_enabled("RU"):
            conversion_candidates.append((converted_ru_score, en_to_ru, "RU", "typed EN keys for RU text"))
    elif original_layout == "MIXED":
        if is_language_enabled("RU"):
            conversion_candidates.append((converted_ru_score, en_to_ru, "RU", "typed mixed keys for RU text"))

    original_candidates.sort(key=lambda item: item[0], reverse=True)
    conversion_candidates.sort(key=lambda item: item[0], reverse=True)

    original_best_score = original_candidates[0][0] if original_candidates else original_score
    original_best_layout = original_candidates[0][2] if original_candidates else original_layout

    if not conversion_candidates:
        return FixDecision(original, None, "no conversion candidates")

    candidates = conversion_candidates

    best_score, fixed, target_layout, reason = candidates[0]
    if fixed == original:
        return FixDecision(original, None, "same text")

    if original_layout == "EN" and target_layout == "RU" and original.lower() in SHORT_EN_KEYS_FOR_RU_WORDS:
        return FixDecision(fixed, target_layout, reason)

    if best_score < config.min_score:
        if (
            target_layout == "RU"
            and original_best_score <= config.gibberish_score
            and len(fixed) >= config.completed_ru_min_len
            and best_score >= config.completed_ru_score
        ):
            return FixDecision(fixed, target_layout, f"{reason} by completed RU score")

        return FixDecision(original, None, "low score")

    if is_mixed_layout_noise(original) and best_score >= config.min_score:
        return FixDecision(fixed, target_layout, reason)

    if original_best_score >= config.keep_score and original_best_score >= best_score:
        return FixDecision(original, None, f"keep {original_best_layout}")

    if original_best_score <= config.gibberish_score:
        return FixDecision(fixed, target_layout, reason)

    if best_score > original_best_score + config.min_advantage:
        return FixDecision(fixed, target_layout, reason)

    return FixDecision(original, None, "original looks better")


def detect_prefix_variant(original: str) -> FixDecision:
    if len(original) < config.prefix_fix_min_chars:
        return FixDecision(original, None, "short prefix")

    en_to_ru = convert_en_to_ru(original)
    ru_to_en = convert_ru_to_en(original)
    original_layout = text_layout(original)
    original_candidates = []
    conversion_candidates = []

    if original_layout == "RU":
        if is_language_enabled("RU"):
            original_candidates.append((prefix_count(original, "RU"), original, "RU", "original RU prefix"))
        for layout in ("EN", "ES"):
            if is_language_enabled(layout):
                conversion_candidates.append(
                    (prefix_count(ru_to_en, layout), ru_to_en, layout, f"typed RU prefix for {layout} text")
                )
    elif original_layout == "EN":
        for layout in ("EN", "ES"):
            if is_language_enabled(layout):
                original_candidates.append((prefix_count(original, layout), original, layout, f"original {layout} prefix"))
        if is_language_enabled("RU"):
            conversion_candidates.append((prefix_count(en_to_ru, "RU"), en_to_ru, "RU", "typed EN prefix for RU text"))
    elif original_layout == "MIXED":
        return FixDecision(original, None, "wait for mixed word delimiter")

    if not conversion_candidates:
        return FixDecision(original, None, "no prefix conversion candidates")

    conversion_candidates.sort(key=lambda item: item[0], reverse=True)

    best_count, fixed, target_layout, reason = conversion_candidates[0]
    original_best_count = max((candidate[0] for candidate in original_candidates), default=0)

    log(
        "[PREFIX] "
        f"original='{original}' "
        f"orig_count={original_best_count} "
        f"fixed='{fixed}' "
        f"target={target_layout} "
        f"fixed_count={best_count}"
    )

    if fixed == original:
        return FixDecision(original, None, "same prefix")

    if best_count < config.prefix_fix_min_count:
        return FixDecision(original, None, "rare converted prefix")

    if len(conversion_candidates) > 1:
        second_count, _second_fixed, second_layout, _second_reason = conversion_candidates[1]
        if (
            second_layout != target_layout
            and second_count >= config.prefix_fix_min_count
        ):
            return FixDecision(original, None, "converted prefix is ambiguous")

    if original_best_count == 0:
        return FixDecision(fixed, target_layout, reason)

    return FixDecision(original, None, "prefix is ambiguous")


def append_silence(frames: list[int], duration: float, sample_rate: int) -> None:
    frames.extend([0] * int(sample_rate * duration))


def append_sine(
    frames: list[int],
    frequency: float,
    duration: float,
    amplitude: int,
    sample_rate: int,
    decay: float = 0.0,
) -> None:
    total = int(sample_rate * duration)
    for index in range(total):
        envelope = math.exp(-decay * index / max(total, 1)) if decay else 1.0
        value = int(amplitude * envelope * math.sin(2 * math.pi * frequency * index / sample_rate))
        frames.append(value)


def append_noise_click(
    frames: list[int],
    duration: float,
    amplitude: int,
    sample_rate: int,
    seed: int,
    decay: float = 8.0,
) -> None:
    generator = random.Random(seed)
    total = int(sample_rate * duration)
    for index in range(total):
        envelope = math.exp(-decay * index / max(total, 1))
        value = int(amplitude * envelope * generator.uniform(-1.0, 1.0))
        frames.append(value)


def append_metal_click(
    frames: list[int],
    base_frequency: float,
    duration: float,
    amplitude: int,
    sample_rate: int,
) -> None:
    total = int(sample_rate * duration)
    for index in range(total):
        envelope = math.exp(-9.0 * index / max(total, 1))
        value = int(
            amplitude
            * envelope
            * (
                0.55 * math.sin(2 * math.pi * base_frequency * index / sample_rate)
                + 0.30 * math.sin(2 * math.pi * base_frequency * 1.7 * index / sample_rate)
                + 0.15 * math.sin(2 * math.pi * base_frequency * 2.4 * index / sample_rate)
            )
        )
        frames.append(value)


def write_wav_file(path: str, frames: list[int], sample_rate: int) -> None:
    with wave.open(path, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(sample_rate)
        file.writeframes(
            b"".join(
                max(-32768, min(32767, value)).to_bytes(2, byteorder="little", signed=True)
                for value in frames
            )
        )


def create_sound_file(target_layout: str) -> str:
    theme = config.sound_theme if config.sound_theme in SOUND_THEMES else "clicks"
    cache_key = f"{theme}:{target_layout}"
    cached = sound_files.get(cache_key)
    if cached and os.path.exists(cached):
        return cached

    sample_rate = 44100
    frames: list[int] = []
    seed = sum(ord(char) for char in f"{theme}:{target_layout}")
    layout_offset = {"EN": 0, "RU": 80, "ES": 150}.get(target_layout, 0)

    if theme == "soft":
        append_sine(frames, 560 + layout_offset, 0.055, 8500, sample_rate, decay=2.0)
        append_silence(frames, 0.018, sample_rate)
        append_sine(frames, 760 + layout_offset, 0.070, 7600, sample_rate, decay=3.0)
    elif theme == "clicks":
        append_noise_click(frames, 0.012, 13000, sample_rate, seed)
        append_silence(frames, 0.020, sample_rate)
        append_metal_click(frames, 1500 + layout_offset, 0.035, 9500, sample_rate)
    elif theme == "pistol":
        append_metal_click(frames, 900 + layout_offset, 0.025, 12000, sample_rate)
        append_silence(frames, 0.030, sample_rate)
        append_noise_click(frames, 0.018, 9000, sample_rate, seed + 1, decay=12.0)
        append_silence(frames, 0.025, sample_rate)
        append_metal_click(frames, 1250 + layout_offset, 0.030, 8500, sample_rate)
    elif theme == "rifle":
        for index, frequency in enumerate((720, 980, 1320, 1060)):
            append_noise_click(frames, 0.010, 10500 - index * 900, sample_rate, seed + index, decay=11.0)
            append_metal_click(frames, frequency + layout_offset, 0.018, 8500 - index * 700, sample_rate)
            append_silence(frames, 0.018, sample_rate)
    else:
        append_sine(frames, 760 + layout_offset, 0.08, 9000, sample_rate, decay=3.0)

    path = os.path.join(os.environ.get("TEMP", "."), f"layout_fixer_{theme}_{target_layout.lower()}.wav")
    write_wav_file(path, frames, sample_rate)
    sound_files[cache_key] = path
    return path


def play_wav_sound(target_layout: str) -> bool:
    if not config.use_wav_sound or config.sound_theme in ("system", "off"):
        return False

    try:
        path = create_sound_file(target_layout)
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        return True
    except Exception:
        log_error("[SOUND]\n" + traceback.format_exc())
        return False


def beep(target_layout: str | None = None) -> None:
    if not config.beep_on_fix or config.sound_theme == "off":
        return

    if target_layout and play_wav_sound(target_layout):
        return

    if config.sound_theme == "system":
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            return
        except Exception as exc:
            log(f"[SOUND] MessageBeep failed: {exc}")

    frequency = 760 if target_layout == "RU" else 980

    try:
        winsound.Beep(frequency, 100)
        return
    except RuntimeError as exc:
        log(f"[SOUND] Beep failed: {exc}")
    except Exception as exc:
        log(f"[SOUND] Beep failed: {exc}")


def layout_name_from_hkl(hkl: int) -> str | None:
    primary_lang_id = (hkl & 0xFFFF) & 0x03FF
    return PRIMARY_LAYOUT_NAMES.get(primary_lang_id)


def installed_keyboard_layouts() -> list[int]:
    count = user32.GetKeyboardLayoutList(0, None)
    if count <= 0:
        return []

    layouts = (HKL * count)()
    actual_count = user32.GetKeyboardLayoutList(count, layouts)
    return [int(layouts[index]) for index in range(max(0, actual_count))]


def find_installed_hkl(target_layout: str) -> int | None:
    for hkl in installed_keyboard_layouts():
        if layout_name_from_hkl(hkl) == target_layout:
            return hkl

    return None


def cleanup_duplicate_loaded_layouts() -> None:
    layouts = installed_keyboard_layouts()
    has_spanish_spain = any((hkl & 0xFFFF) == 0x0C0A for hkl in layouts)
    if not has_spanish_spain:
        return

    for hkl in layouts:
        # Older builds could load plain 040A in addition to the user's es-ES 0C0A input method.
        if (hkl & 0xFFFF) == 0x040A:
            try:
                user32.UnloadKeyboardLayout(hkl)
                log(f"[LAYOUT] unloaded duplicate Spanish HKL {hkl:#x}")
            except Exception as exc:
                log(f"[LAYOUT] duplicate unload failed for {hkl:#x}: {exc}")


def foreground_layout_window() -> wintypes.HWND:
    return user32.GetForegroundWindow()


def apply_layout_once(target_layout: str, hwnd: int | None = None) -> None:
    hkl = find_installed_hkl(target_layout)
    if hkl is None:
        layout_id = LAYOUT_IDS.get(target_layout)
        if not layout_id:
            return

        hkl = int(user32.LoadKeyboardLayoutW(layout_id, KLF_ACTIVATE) or 0)

    if not hkl:
        return

    try:
        target_hwnd = hwnd or foreground_layout_window()

        if not target_hwnd:
            log(f"[LAYOUT] Cannot switch to {target_layout}: hwnd={target_hwnd}, hkl={hkl}")
            return

        # Ask the actual typing window to switch. Do not call ActivateKeyboardLayout
        # here: that would change Layout Fixer's own thread layout and can make
        # the tray icon diverge from the Windows input indicator.
        user32.PostMessageW(target_hwnd, WM_INPUTLANGCHANGEREQUEST, 0, hkl)
        log(f"[LAYOUT] switched request -> {target_layout} hwnd={target_hwnd} hkl={hkl:#x}")
    except Exception as exc:
        log(f"[LAYOUT] switch failed: {exc}")


def switch_layout(target_layout: str, force: bool = False) -> None:
    if not force and (not config.enabled or not config.switch_system_layout):
        return

    hwnd = foreground_layout_window()
    apply_layout_once(target_layout, hwnd)

    for delay in (0.05, 0.15, 0.35):
        timer = threading.Timer(delay, apply_layout_once, args=(target_layout, hwnd))
        timer.daemon = True
        timer.start()


def restore_clipboard_later(old_clipboard: str) -> None:
    if not config.restore_clipboard:
        return

    try:
        pyperclip.copy(old_clipboard)
    except Exception as exc:
        log(f"[CLIPBOARD] restore failed: {exc}")


def rewrite_word(original: str, fixed: str, delimiter: str) -> None:
    try:
        old_clipboard = pyperclip.paste()
    except Exception:
        old_clipboard = ""

    backspaces = len(original) + (1 if delimiter else 0)
    for _ in range(backspaces):
        keyboard.send("backspace")
        time.sleep(0.004)

    pyperclip.copy(fixed + delimiter)
    time.sleep(0.03)
    keyboard.press_and_release("ctrl+v")
    time.sleep(0.08)
    restore_clipboard_later(old_clipboard)


def apply_fix_decision(original: str, decision: FixDecision, delimiter: str) -> None:
    global is_fixing

    log(f"[FIX] {original} -> {decision.fixed} | target={decision.target_layout}")
    is_fixing = True

    try:
        switch_layout(decision.target_layout)
        rewrite_word(original, decision.fixed, delimiter)
        switch_layout(decision.target_layout)
        beep(decision.target_layout)
    finally:
        time.sleep(0.06)
        is_fixing = False


def fix_word(delimiter: str) -> None:
    global buffer

    if is_fixing or not config.enabled or not buffer:
        return

    original = buffer
    buffer = ""

    if should_ignore(original):
        log(f"[IGNORE] {original}")
        return

    decision = detect_best_variant(original)
    if not decision.target_layout:
        log(f"[SKIP] {original} ({decision.reason})")
        return

    apply_fix_decision(original, decision, delimiter)


def try_early_fix_word() -> None:
    global buffer

    if is_fixing or not config.enabled or len(buffer) < config.early_fix_min_chars:
        return

    original = buffer
    if should_ignore(original):
        return

    decision = detect_best_variant(original)
    if not decision.target_layout:
        decision = detect_prefix_variant(original)

    if not decision.target_layout:
        return

    buffer = ""
    apply_fix_decision(original, decision, "")


def is_key_pressed_safe(key_name: str) -> bool:
    try:
        return keyboard.is_pressed(key_name)
    except (KeyError, ValueError):
        return False


def any_key_pressed(*key_names: str) -> bool:
    return any(is_key_pressed_safe(key_name) for key_name in key_names)


def is_shift_pressed() -> bool:
    return any_key_pressed("shift", "right shift", "left shift")


def active_keyboard_layout() -> int:
    hwnd = foreground_layout_window()
    thread_id = user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    return user32.GetKeyboardLayout(thread_id) or 0


def active_layout_name() -> str:
    lang_id = active_keyboard_layout() & 0xFFFF
    primary_lang_id = lang_id & 0x03FF
    if primary_lang_id in PRIMARY_LAYOUT_NAMES:
        return PRIMARY_LAYOUT_NAMES[primary_lang_id]
    return f"0x{lang_id:04X}"


def tray_label(layout_name: str) -> str:
    return layout_name if layout_name in TRAY_COLORS else "??"


def active_ui_language() -> str:
    layout_name = active_layout_name()
    return layout_name if layout_name in HELP_TEXT else "EN"


def tray_title(layout_name: str) -> str:
    languages = "/".join(enabled_language_list()) or "none"
    switch_status = "ON" if config.enabled else "PAUSED"
    return f"{APP_NAME}: {layout_name} | {languages} | {switch_status}"


def localized_help_menu_title() -> str:
    language = active_ui_language()
    if language == "RU":
        return "Как работает"
    if language == "ES":
        return "Como funciona"
    return "How it works"


def create_tray_image(layout_name: str) -> Image.Image:
    label = tray_label(layout_name)
    background, foreground = TRAY_COLORS[label] if config.enabled else TRAY_PAUSED_COLORS
    image = Image.new("RGB", (96, 96), background)
    draw = ImageDraw.Draw(image)

    try:
        font = ImageFont.truetype("arialbd.ttf", 52 if len(label) == 2 else 36)
    except OSError:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), label, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    x = (96 - text_width) / 2
    y = (96 - text_height) / 2 - 5

    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        draw.text((x + dx, y + dy), label, fill=foreground, font=font)

    draw.text(
        (x, y),
        label,
        fill=foreground,
        font=font,
    )

    if not config.enabled:
        draw.rectangle((10, 76, 86, 86), fill=(225, 225, 225))

    return image


def stop_app(icon=None, item=None) -> None:
    stop_event.set()

    try:
        keyboard.unhook_all()
    except Exception:
        log_error("[KEYBOARD_UNHOOK]\n" + traceback.format_exc())

    if icon is not None:
        icon.stop()


def show_about_dialog() -> None:
    if not about_lock.acquire(blocking=False):
        return

    current_layout = active_layout_name()
    message = (
        f"{APP_NAME} {APP_VERSION}\n"
        f"Author: {APP_AUTHOR}\n\n"
        "Portable EN/RU/ES keyboard layout fixer.\n"
        f"Current layout: {current_layout}\n\n"
        "Tray icon shows EN, RU, ES, or ??\n"
        f"Enabled languages: {'/'.join(enabled_language_list())}\n"
        f"Program enabled: {'Yes' if config.enabled else 'No'}\n"
        f"System layout sync: {'On' if config.switch_system_layout else 'Off'}\n\n"
        f"Sound theme: {SOUND_THEME_LABELS.get(config.sound_theme, config.sound_theme)}\n\n"
        "Use Exit in this menu to close the program.\n\n"
        f"Error log:\n{error_log_file}"
    )

    try:
        user32.MessageBoxW(None, message, f"About {APP_NAME}", MB_OK | MB_ICONINFORMATION)
    finally:
        about_lock.release()


def show_about(icon=None, item=None) -> None:
    threading.Thread(target=show_about_dialog, daemon=True).start()


def show_help_dialog() -> None:
    language = active_ui_language()
    user32.MessageBoxW(None, HELP_TEXT[language], localized_help_menu_title(), MB_OK | MB_ICONINFORMATION)


def show_help(icon=None, item=None) -> None:
    threading.Thread(target=show_help_dialog, daemon=True).start()


def is_process_running(pid: int) -> bool:
    if pid <= 0 or pid == os.getpid():
        return False

    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False

    kernel32.CloseHandle(handle)
    return True


def remove_instance_lock() -> None:
    try:
        pid_path = os.path.join(APP_LOCK_DIR, "pid")
        if os.path.exists(pid_path):
            os.remove(pid_path)
        os.rmdir(APP_LOCK_DIR)
    except OSError:
        pass


def acquire_instance_lock() -> bool:
    for _ in range(2):
        try:
            os.mkdir(APP_LOCK_DIR)
            with open(os.path.join(APP_LOCK_DIR, "pid"), "w", encoding="ascii") as file:
                file.write(str(os.getpid()))
            return True
        except FileExistsError:
            try:
                with open(os.path.join(APP_LOCK_DIR, "pid"), encoding="ascii") as file:
                    pid = int(file.read().strip() or "0")
            except (OSError, ValueError):
                pid = 0

            if is_process_running(pid):
                return False

            remove_instance_lock()

    return False


def ensure_single_instance() -> bool:
    global app_mutex

    if not acquire_instance_lock():
        log("[INSTANCE] Another Layout Fixer instance is already running")
        return False

    app_mutex = kernel32.CreateMutexW(None, False, APP_MUTEX_NAME)
    if not app_mutex:
        log_error("[MUTEX] CreateMutexW failed")
        return True

    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        log("[INSTANCE] Another Layout Fixer mutex already exists")
        return False

    return True


def refresh_tray(icon=None) -> None:
    target_icon = icon or tray_icon
    if target_icon is None:
        return

    layout_name = active_layout_name()
    target_icon.icon = create_tray_image(layout_name)
    target_icon.title = tray_title(layout_name)
    target_icon.menu = create_tray_menu()
    target_icon.update_menu()


def toggle_language(layout: str):
    def handler(icon=None, item=None) -> None:
        if layout in config.enabled_languages:
            if len(config.enabled_languages) == 1:
                return
            config.enabled_languages.remove(layout)
        else:
            config.enabled_languages.add(layout)
        refresh_tray(icon)

    return handler


def language_checked(layout: str):
    def checked(item=None) -> bool:
        return layout in config.enabled_languages

    return checked


def toggle_program_enabled(icon=None, item=None) -> None:
    global buffer

    config.enabled = not config.enabled
    buffer = ""
    refresh_tray(icon)


def program_enabled_checked(item=None) -> bool:
    return config.enabled


def select_sound_theme(theme: str):
    def handler(icon=None, item=None) -> None:
        config.sound_theme = theme
        refresh_tray(icon)
        if theme != "off":
            beep(active_layout_name())

    return handler


def sound_theme_checked(theme: str):
    def checked(item=None) -> bool:
        return config.sound_theme == theme

    return checked


def next_enabled_layout() -> str | None:
    languages = enabled_language_list()
    if not languages:
        return None

    current = active_layout_name()
    if current not in languages:
        return languages[0]

    return languages[(languages.index(current) + 1) % len(languages)]


def is_caps_lock_on() -> bool:
    return bool(user32.GetKeyState(VK_CAPITAL) & 1)


def press_windows_caps_lock() -> None:
    global ignore_caps_lock_until

    ignore_caps_lock_until = time.monotonic() + CAPS_LOCK_IGNORE_SECONDS
    user32.keybd_event(VK_CAPITAL, 0, 0, None)
    user32.keybd_event(VK_CAPITAL, 0, KEYEVENTF_KEYUP, None)


def ensure_caps_lock_off() -> None:
    if is_caps_lock_on():
        press_windows_caps_lock()


def schedule_caps_lock_off() -> None:
    for delay in (0.01, 0.05, 0.2):
        timer = threading.Timer(delay, ensure_caps_lock_off)
        timer.daemon = True
        timer.start()


def commit_single_caps_lock() -> None:
    global caps_lock_timer

    with caps_lock_lock:
        caps_lock_timer = None

    target_layout = next_enabled_layout()
    if not target_layout:
        schedule_caps_lock_off()
        return

    switch_layout(target_layout, force=True)
    schedule_caps_lock_off()
    refresh_tray()
    log(f"[CAPS] manual layout switch -> {target_layout}")


def on_caps_lock_pressed(event=None) -> None:
    global caps_lock_timer
    global buffer

    if time.monotonic() < ignore_caps_lock_until:
        return

    schedule_caps_lock_off()

    with caps_lock_lock:
        if caps_lock_timer is not None:
            caps_lock_timer.cancel()
            caps_lock_timer = None
            config.enabled = not config.enabled
            buffer = ""
            schedule_caps_lock_off()
            refresh_tray()
            log(f"[SWITCH] layout fixer enabled -> {config.enabled}")
            return

        caps_lock_timer = threading.Timer(CAPS_LOCK_DOUBLE_PRESS_SECONDS, commit_single_caps_lock)
        caps_lock_timer.daemon = True
        caps_lock_timer.start()


def create_tray_menu() -> pystray.Menu:
    return pystray.Menu(
        pystray.MenuItem(lambda item: f"Current layout: {active_layout_name()}", None, enabled=False),
        pystray.MenuItem(
            "Correction languages",
            pystray.Menu(
                pystray.MenuItem("Use English", toggle_language("EN"), checked=language_checked("EN")),
                pystray.MenuItem("Use Russian", toggle_language("RU"), checked=language_checked("RU")),
                pystray.MenuItem("Use Spanish", toggle_language("ES"), checked=language_checked("ES")),
            ),
        ),
        pystray.MenuItem("Layout Fixer enabled", toggle_program_enabled, checked=program_enabled_checked),
        pystray.MenuItem(
            "Sound theme",
            pystray.Menu(
                *(
                    pystray.MenuItem(
                        SOUND_THEME_LABELS[theme],
                        select_sound_theme(theme),
                        checked=sound_theme_checked(theme),
                    )
                    for theme in SOUND_THEMES
                )
            ),
        ),
        pystray.MenuItem(lambda item: localized_help_menu_title(), show_help),
        pystray.MenuItem("About", show_about),
        pystray.MenuItem("Exit", stop_app),
    )


def update_tray_icon(icon: pystray.Icon) -> None:
    last_state = None

    while not stop_event.is_set():
        layout_name = active_layout_name()
        state = (layout_name, config.enabled, tuple(enabled_language_list()), active_ui_language())
        if state != last_state:
            icon.icon = create_tray_image(layout_name)
            icon.title = tray_title(layout_name)
            icon.menu = create_tray_menu()
            icon.update_menu()
            last_state = state
        stop_event.wait(0.5)


def run_tray_icon() -> None:
    global tray_icon

    initial_layout = active_layout_name()
    tray_icon = pystray.Icon(
        "layout_fixer",
        create_tray_image(initial_layout),
        tray_title(initial_layout),
        create_tray_menu(),
    )

    updater = threading.Thread(target=update_tray_icon, args=(tray_icon,), daemon=True)
    updater.start()
    tray_icon.run()


def event_to_char_windows(event) -> str | None:
    if any_key_pressed("ctrl", "right ctrl", "left ctrl"):
        return None

    if any_key_pressed("alt", "right alt", "left alt", "alt gr"):
        return None

    scan_code = getattr(event, "scan_code", None)
    if scan_code is None:
        return None

    hkl = active_keyboard_layout()
    vk = user32.MapVirtualKeyExW(scan_code, MAPVK_VSC_TO_VK_EX, hkl)
    if not vk:
        return None

    keyboard_state = (ctypes.c_ubyte * 256)()
    if not user32.GetKeyboardState(keyboard_state):
        return None

    buffer_size = 8
    unicode_buffer = ctypes.create_unicode_buffer(buffer_size)
    result = user32.ToUnicodeEx(
        vk,
        scan_code,
        keyboard_state,
        unicode_buffer,
        buffer_size,
        0,
        hkl,
    )

    if result <= 0:
        return None

    return unicode_buffer.value[:result]


def event_to_char_fallback(key_name: str) -> str | None:
    if len(key_name) == 1:
        char = key_name
    else:
        normalized_name = key_name.lower()
        if normalized_name in SPANISH_DEAD_KEY_NAMES:
            char = "´"
        else:
            char = KEY_NAME_TO_CHAR.get(normalized_name)

    if char is None:
        return None

    if is_shift_pressed():
        if char in SHIFTED_KEYS:
            return SHIFTED_KEYS[char]
        if len(char) == 1 and char.isalpha():
            return char.upper()

    return char


def event_to_char(event) -> str | None:
    char = event_to_char_windows(event)
    if char:
        return char

    return event_to_char_fallback(event.name)


def is_en_layout_letter_key(char: str) -> bool:
    return active_layout_name() in ("EN", "ES") and char in EN_LAYOUT_LETTER_KEYS


def handle_key(event) -> None:
    global buffer

    if is_fixing or event.event_type != "down":
        return

    if not config.enabled:
        buffer = ""
        return

    key = event.name

    ignored_keys = {
        "shift",
        "right shift",
        "ctrl",
        "right ctrl",
        "alt",
        "right alt",
        "caps lock",
        "esc",
        "left windows",
        "right windows",
        "menu",
    }
    if key in ignored_keys:
        return

    if key == "backspace":
        buffer = buffer[:-1]
        log(f"[BUFFER] {buffer}")
        return

    if key in ("delete", "home", "end", "page up", "page down", "up", "down", "left", "right"):
        buffer = ""
        return

    char = event_to_char(event)
    if char is None:
        buffer = ""
        return

    if is_en_layout_letter_key(char):
        buffer += char
        log(f"[BUFFER] {buffer}")
        return

    if key in WORD_DELIMITERS:
        fix_word(WORD_DELIMITERS[key])
        return

    if char in string.whitespace:
        fix_word(char)
        return

    if char in "({":
        buffer = ""
        return

    if char in "!?;:.,)]}":
        fix_word(char)
        return

    buffer += char
    log(f"[BUFFER] {buffer}")


def on_key(event) -> None:
    try:
        handle_key(event)
    except Exception:
        log_error("[ON_KEY]\n" + traceback.format_exc())


def print_startup_banner() -> None:
    safe_print("===================================")
    safe_print("Layout Fixer started")
    safe_print(f"Active Windows layout: {active_layout_name()}")
    safe_print(f"Error log: {error_log_file}")
    safe_print("Examples:")
    safe_print("  ghbdtn  -> привет")
    safe_print("  rfr     -> как")
    safe_print("  ltkf    -> дела")
    safe_print("  еуые    -> test")
    safe_print("  руддщ   -> hello")
    safe_print("ESC = exit")
    safe_print("===================================")


def run_selftest() -> None:
    config.debug = False
    examples = (
        "ghbdtn",
        "[jhjij",
        "`jhjij",
        "``jhjij",
        "´jhjij",
        "¨¨jhjij",
        "^^jhjij",
        "~~jhjij",
        ";tcnm",
        "jgznm",
        ",s",
        "d",
        ",fhctkjye",
        "ghbkjñtybz",
        "j,su",
        "j,suhfq",
        "обsuhfq",
        "rfr",
        "ltkf",
        "руддщ",
        "еуые",
        "рщдф",
        "пкфсшфы",
    )
    for example in examples:
        decision = detect_best_variant(example)
        safe_print(f"{example} -> {decision.fixed} [{decision.target_layout}] {decision.reason}")


def main() -> None:
    if os.environ.get("LAYOUT_FIXER_SELFTEST") == "1":
        run_selftest()
        return

    if not ensure_single_instance():
        return

    try:
        cleanup_duplicate_loaded_layouts()
        keyboard.hook(on_key)
        keyboard.on_press_key("caps lock", on_caps_lock_pressed, suppress=True)
        keyboard.add_hotkey("esc", stop_app)
        print_startup_banner()

        if config.show_tray_icon:
            run_tray_icon()
        else:
            stop_event.wait()
    except KeyboardInterrupt:
        pass
    except Exception:
        log_error("[MAIN]\n" + traceback.format_exc())
    finally:
        stop_app(tray_icon)
        remove_instance_lock()


if __name__ == "__main__":
    main()
