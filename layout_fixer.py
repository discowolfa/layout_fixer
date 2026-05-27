import ctypes
import math
import os
import re
import string
import sys
import threading
import time
import traceback
import wave
import winsound
from dataclasses import dataclass
from ctypes import wintypes

import keyboard
import pyperclip
import pystray
from PIL import Image, ImageDraw, ImageFont
from wordfreq import zipf_frequency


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

LAYOUT_IDS = {
    "EN": "00000409",  # English (United States)
    "RU": "00000419",  # Russian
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

MAPVK_VSC_TO_VK_EX = 3

WORD_RE = re.compile(r"^[A-Za-zА-Яа-яЁё'`.,;\[\]/-]+$")
HAS_EN_RE = re.compile(r"[A-Za-z]")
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
    max_word_len: int = 48
    debug: bool = False
    switch_system_layout: bool = True
    beep_on_fix: bool = True
    use_wav_sound: bool = True
    show_tray_icon: bool = True
    restore_clipboard: bool = True


config = Config()
buffer = ""
is_fixing = False
expected_layout: str | None = None
user32 = ctypes.WinDLL("user32", use_last_error=True)
error_log_file = os.path.join(os.environ.get("TEMP", "."), "layout_fixer_error.log")

HKL = wintypes.HANDLE
KLF_ACTIVATE = 0x00000001
WM_INPUTLANGCHANGEREQUEST = 0x0050

user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetKeyboardLayout.argtypes = (wintypes.DWORD,)
user32.GetKeyboardLayout.restype = HKL
user32.LoadKeyboardLayoutW.argtypes = (wintypes.LPCWSTR, wintypes.UINT)
user32.LoadKeyboardLayoutW.restype = HKL
user32.ActivateKeyboardLayout.argtypes = (HKL, wintypes.UINT)
user32.ActivateKeyboardLayout.restype = HKL
user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.PostMessageW.restype = wintypes.BOOL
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
sound_files: dict[str, str] = {}
stop_event = threading.Event()
tray_icon: pystray.Icon | None = None


def safe_print(message: str) -> None:
    if sys.stdout is None:
        return

    print(message, flush=True)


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
    return 0.0


def opposite_layout(layout: str) -> str:
    return "RU" if layout == "EN" else "EN"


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

    try:
        return zipf_frequency(lowered, lang)
    except Exception:
        log_error("[WORD_SCORE]\n" + traceback.format_exc())
        return 0.0


def detect_best_variant(original: str) -> FixDecision:
    en_to_ru = convert_en_to_ru(original)
    ru_to_en = convert_ru_to_en(original)
    original_layout = text_layout(original)

    original_en_score = word_score(original, "en")
    original_ru_score = word_score(original, "ru")
    converted_ru_score = word_score(en_to_ru, "ru")
    converted_en_score = word_score(ru_to_en, "en")
    original_score = max(original_en_score, original_ru_score)

    log(
        "[SCORE] "
        f"original='{original}' "
        f"orig_en={original_en_score:.2f} "
        f"orig_ru={original_ru_score:.2f} "
        f"en_to_ru='{en_to_ru}' ru={converted_ru_score:.2f} "
        f"ru_to_en='{ru_to_en}' en={converted_en_score:.2f}"
    )

    # Punto-like behavior: after the program has settled on a layout, keep it.
    # Correct only when the visible word is gibberish for the layout it is in.
    if expected_layout in ("EN", "RU"):
        expected_score = score_for_layout(original, expected_layout)
        opposite = opposite_layout(expected_layout)

        if original_layout == expected_layout and expected_score >= config.keep_score:
            return FixDecision(original, None, f"keep {expected_layout}")

        if original_layout == expected_layout and expected_score > config.gibberish_score:
            return FixDecision(original, None, f"not gibberish in {expected_layout}")

        if original_layout == opposite:
            typed_score = score_for_layout(original, original_layout)
            if typed_score >= config.keep_score:
                return FixDecision(original, None, f"user switched to {original_layout}")

            if expected_layout == "RU":
                fixed = en_to_ru
                converted_score = converted_ru_score
                reason = "gibberish in EN, likely RU text"
            else:
                fixed = ru_to_en
                converted_score = converted_en_score
                reason = "gibberish in RU, likely EN text"

            if fixed != original and converted_score >= config.min_score:
                return FixDecision(fixed, expected_layout, reason)

            return FixDecision(original, None, f"keep {expected_layout}, conversion weak")

        if original_layout == expected_layout:
            if opposite == "RU":
                fixed = en_to_ru
                converted_score = converted_ru_score
                reason = "gibberish in EN, likely RU text"
            else:
                fixed = ru_to_en
                converted_score = converted_en_score
                reason = "gibberish in RU, likely EN text"

            if fixed != original and converted_score >= config.min_score:
                return FixDecision(fixed, opposite, reason)

            return FixDecision(original, None, f"keep {expected_layout}, conversion weak")

        return FixDecision(original, None, f"keep {expected_layout}, conversion weak")

    candidates = [
        (converted_ru_score, en_to_ru, "RU", "typed EN keys for RU text"),
        (converted_en_score, ru_to_en, "EN", "typed RU keys for EN text"),
    ]
    candidates.sort(key=lambda item: item[0], reverse=True)

    best_score, fixed, target_layout, reason = candidates[0]
    if fixed == original:
        return FixDecision(original, None, "same text")

    if best_score < config.min_score:
        return FixDecision(original, None, "low score")

    if is_mixed_layout_noise(original) and best_score >= config.min_score:
        return FixDecision(fixed, target_layout, reason)

    if best_score > original_score + config.min_advantage:
        return FixDecision(fixed, target_layout, reason)

    return FixDecision(original, None, "original looks better")


def create_tone_file(target_layout: str) -> str:
    cached = sound_files.get(target_layout)
    if cached and os.path.exists(cached):
        return cached

    path = os.path.join(os.environ.get("TEMP", "."), f"layout_fixer_{target_layout.lower()}.wav")
    sample_rate = 44100
    amplitude = 12000
    tones = (660, 880) if target_layout == "EN" else (880, 660)

    with wave.open(path, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(sample_rate)

        for tone in tones:
            frames = []
            for index in range(int(sample_rate * 0.09)):
                value = int(amplitude * math.sin(2 * math.pi * tone * index / sample_rate))
                frames.append(value.to_bytes(2, byteorder="little", signed=True))
            file.writeframes(b"".join(frames))

            silence = b"\x00\x00" * int(sample_rate * 0.035)
            file.writeframes(silence)

    sound_files[target_layout] = path
    return path


def play_wav_sound(target_layout: str) -> bool:
    if not config.use_wav_sound:
        return False

    try:
        path = create_tone_file(target_layout)
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        return True
    except Exception:
        log_error("[SOUND]\n" + traceback.format_exc())
        return False


def beep(target_layout: str | None = None) -> None:
    if not config.beep_on_fix:
        return

    if target_layout and play_wav_sound(target_layout):
        return

    frequency = 760 if target_layout == "RU" else 980

    try:
        winsound.Beep(frequency, 100)
        return
    except RuntimeError as exc:
        log(f"[SOUND] Beep failed: {exc}")
    except Exception as exc:
        log(f"[SOUND] Beep failed: {exc}")

    try:
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except RuntimeError as exc:
        log(f"[SOUND] MessageBeep failed: {exc}")
    except Exception as exc:
        log(f"[SOUND] MessageBeep failed: {exc}")


def switch_layout(target_layout: str) -> None:
    if not config.switch_system_layout:
        return

    layout_id = LAYOUT_IDS.get(target_layout)
    if not layout_id:
        return

    try:
        hkl = user32.LoadKeyboardLayoutW(layout_id, KLF_ACTIVATE)
        hwnd = user32.GetForegroundWindow()

        if not hwnd or not hkl:
            log(f"[LAYOUT] Cannot switch to {target_layout}: hwnd={hwnd}, hkl={hkl}")
            return

        user32.ActivateKeyboardLayout(hkl, 0)
        # WM_INPUTLANGCHANGEREQUEST asks the active window to use the target HKL.
        user32.PostMessageW(hwnd, WM_INPUTLANGCHANGEREQUEST, 0, hkl)
        log(f"[LAYOUT] switched request -> {target_layout}")
    except Exception as exc:
        log(f"[LAYOUT] switch failed: {exc}")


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


def fix_word(delimiter: str) -> None:
    global buffer
    global is_fixing
    global expected_layout

    if is_fixing or not buffer:
        return

    original = buffer
    buffer = ""

    if should_ignore(original):
        log(f"[IGNORE] {original}")
        return

    decision = detect_best_variant(original)
    if not decision.target_layout:
        current_text_layout = text_layout(original)
        if current_text_layout in ("EN", "RU") and score_for_layout(original, current_text_layout) >= config.keep_score:
            expected_layout = current_text_layout
        log(f"[SKIP] {original} ({decision.reason})")
        return

    log(f"[FIX] {original} -> {decision.fixed} | target={decision.target_layout}")
    is_fixing = True

    try:
        rewrite_word(original, decision.fixed, delimiter)
        switch_layout(decision.target_layout)
        beep(decision.target_layout)
        expected_layout = decision.target_layout
    finally:
        time.sleep(0.06)
        is_fixing = False


def is_shift_pressed() -> bool:
    return keyboard.is_pressed("shift") or keyboard.is_pressed("right shift")


def active_keyboard_layout() -> int:
    hwnd = user32.GetForegroundWindow()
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


def create_tray_image(layout_name: str) -> Image.Image:
    label = tray_label(layout_name)
    background, foreground = TRAY_COLORS[label]
    image = Image.new("RGB", (64, 64), background)
    draw = ImageDraw.Draw(image)

    try:
        font = ImageFont.truetype("arialbd.ttf", 25 if len(label) == 2 else 18)
    except OSError:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), label, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    draw.text(
        ((64 - text_width) / 2, (64 - text_height) / 2 - 1),
        label,
        fill=foreground,
        font=font,
    )
    return image


def stop_app(icon=None, item=None) -> None:
    stop_event.set()

    try:
        keyboard.unhook_all()
    except Exception:
        log_error("[KEYBOARD_UNHOOK]\n" + traceback.format_exc())

    if icon is not None:
        icon.stop()


def create_tray_menu() -> pystray.Menu:
    return pystray.Menu(
        pystray.MenuItem(lambda item: f"Layout: {active_layout_name()}", None, enabled=False),
        pystray.MenuItem("Exit", stop_app),
    )


def update_tray_icon(icon: pystray.Icon) -> None:
    last_layout = None

    while not stop_event.is_set():
        layout_name = active_layout_name()
        if layout_name != last_layout:
            icon.icon = create_tray_image(layout_name)
            icon.title = f"Layout Fixer: {layout_name}"
            icon.menu = create_tray_menu()
            icon.update_menu()
            last_layout = layout_name
        stop_event.wait(0.5)


def run_tray_icon() -> None:
    global tray_icon

    initial_layout = active_layout_name()
    tray_icon = pystray.Icon(
        "layout_fixer",
        create_tray_image(initial_layout),
        f"Layout Fixer: {initial_layout}",
        create_tray_menu(),
    )

    updater = threading.Thread(target=update_tray_icon, args=(tray_icon,), daemon=True)
    updater.start()
    tray_icon.run()


def event_to_char_windows(event) -> str | None:
    if keyboard.is_pressed("ctrl") or keyboard.is_pressed("right ctrl"):
        return None

    if keyboard.is_pressed("alt") or keyboard.is_pressed("right alt"):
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
        char = KEY_NAME_TO_CHAR.get(key_name)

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


def handle_key(event) -> None:
    global buffer

    if is_fixing or event.event_type != "down":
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

    if key in WORD_DELIMITERS:
        fix_word(WORD_DELIMITERS[key])
        return

    char = event_to_char(event)
    if char is None:
        buffer = ""
        return

    if char in string.whitespace:
        fix_word(char)
        return

    if char in "([{":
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
    global expected_layout

    config.debug = False
    examples = ("ghbdtn", "rfr", "ltkf", "руддщ", "еуые")
    for example in examples:
        expected_layout = None
        decision = detect_best_variant(example)
        safe_print(f"{example} -> {decision.fixed} [{decision.target_layout}] {decision.reason}")


def main() -> None:
    if os.environ.get("LAYOUT_FIXER_SELFTEST") == "1":
        run_selftest()
        return

    try:
        keyboard.hook(on_key)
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


if __name__ == "__main__":
    main()
