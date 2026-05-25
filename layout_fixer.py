import ctypes
import re
import string
import time
import winsound
from dataclasses import dataclass

import keyboard
import pyperclip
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
    debug: bool = True
    switch_system_layout: bool = True
    beep_on_fix: bool = True
    restore_clipboard: bool = True


config = Config()
buffer = ""
is_fixing = False
expected_layout: str | None = None
user32 = ctypes.WinDLL("user32", use_last_error=True)


def log(message: str) -> None:
    if config.debug:
        print(message, flush=True)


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

    return zipf_frequency(lowered, lang)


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


def beep() -> None:
    if not config.beep_on_fix:
        return

    try:
        winsound.Beep(880, 65)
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
        hkl = user32.LoadKeyboardLayoutW(layout_id, 1)
        hwnd = user32.GetForegroundWindow()

        if not hwnd or not hkl:
            log(f"[LAYOUT] Cannot switch to {target_layout}: hwnd={hwnd}, hkl={hkl}")
            return

        # WM_INPUTLANGCHANGEREQUEST asks the active window to use the target HKL.
        user32.PostMessageW(hwnd, 0x0050, 0, hkl)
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
        beep()
        rewrite_word(original, decision.fixed, delimiter)
        switch_layout(decision.target_layout)
        expected_layout = decision.target_layout
    finally:
        time.sleep(0.06)
        is_fixing = False


def is_shift_pressed() -> bool:
    return keyboard.is_pressed("shift") or keyboard.is_pressed("right shift")


def active_keyboard_layout() -> int:
    hwnd = user32.GetForegroundWindow()
    thread_id = user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    return user32.GetKeyboardLayout(thread_id)


def active_layout_name() -> str:
    lang_id = active_keyboard_layout() & 0xFFFF
    if lang_id == 0x0409:
        return "EN"
    if lang_id == 0x0419:
        return "RU"
    return f"0x{lang_id:04X}"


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
    if not user32.GetKeyboardState(ctypes.byref(keyboard_state)):
        return None

    buffer_size = 8
    unicode_buffer = ctypes.create_unicode_buffer(buffer_size)
    result = user32.ToUnicodeEx(
        vk,
        scan_code,
        ctypes.byref(keyboard_state),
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


def on_key(event) -> None:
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


def print_startup_banner() -> None:
    print("===================================")
    print("Layout Fixer started")
    print(f"Active Windows layout: {active_layout_name()}")
    print("Examples:")
    print("  ghbdtn  -> привет")
    print("  rfr     -> как")
    print("  ltkf    -> дела")
    print("  еуые    -> test")
    print("  руддщ   -> hello")
    print("ESC = exit")
    print("===================================")


def main() -> None:
    try:
        keyboard.hook(on_key)
        print_startup_banner()
        keyboard.wait("esc")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
