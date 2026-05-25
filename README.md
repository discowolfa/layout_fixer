# Layout Fixer

Windows keyboard layout fixer inspired by Punto Switcher.

The tool watches typed words, detects text entered with the wrong EN/RU keyboard layout, rewrites the last word, plays a short sound, and asks Windows to switch the active layout.

## Features

- Fixes EN keys typed as Russian text, for example `ghbdtn` -> `привет`.
- Fixes RU keys typed as English text, for example `руддщ` -> `hello`.
- Keeps the current expected language after a correction and avoids repeatedly changing normal words.
- Uses Windows API to resolve typed characters from scan codes and the active window layout.
- Preserves delimiters such as spaces and punctuation after rewriting.
- Skips URLs, paths, commands, filenames, digits, and other technical-looking text.

## Run From Source

```powershell
cd D:\.projects_disk_D\.auto_hotkey
python .\layout_fixer.py
```

Exit with `Esc`.

If the `keyboard` package cannot hook keys, run PowerShell as Administrator.

## Build EXE

Console build with debug logs:

```powershell
python -m PyInstaller --clean --onefile --name layout_fixer .\layout_fixer.py
```

Silent build without a console window:

```powershell
python -m PyInstaller --clean --onefile --noconsole --name layout_fixer_silent .\layout_fixer.py
```

The built executables are in `dist/`:

- `dist/layout_fixer.exe` - console version with logs.
- `dist/layout_fixer_silent.exe` - no console window.

To stop the silent version if needed:

```powershell
Stop-Process -Name layout_fixer_silent
```

## Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

