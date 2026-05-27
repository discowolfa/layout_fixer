# Layout Fixer

Portable Windows keyboard layout fixer inspired by Punto Switcher.

Layout Fixer watches typed words, detects text entered with the wrong EN/RU keyboard layout, rewrites the last word, plays a short sound, and asks Windows to switch the active layout.

## What It Does

- Fixes EN keys typed as Russian text, for example `ghbdtn` -> `привет`.
- Fixes RU keys typed as English text, for example `руддщ` -> `hello`.
- Preserves the delimiter after a word, such as a space, comma, period, or Enter.
- Shows the current active layout in the Windows tray as `EN`, `RU`, `ES`, or `??`.
- Plays a short sound when it fixes a word and switches layout.
- Can be closed from the tray menu with `Exit`.
- Skips URLs, paths, commands, filenames, digits, and other technical-looking text.

## How To Use

Download or copy the single file:

```powershell
dist\layout_fixer.exe
```

Run it. No installation and no Python are required on the target computer.

After launch, the program appears in the Windows tray. The tray icon shows the active keyboard layout:

- `EN` - English layout.
- `RU` - Russian layout.
- `ES` - Spanish layout.
- `??` - another or unknown layout.

Type normally. When a wrong-layout word is detected after a delimiter, the program deletes the wrong word, pastes the corrected word, switches the active layout, and plays a short sound.

To stop the program, right-click the tray icon and choose `Exit`. You can also press `Esc`.

If the program does not catch keys in some applications, run `layout_fixer.exe` as Administrator. Some Windows applications only allow global keyboard hooks from elevated processes.

## Build From Source

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Build the portable executable:

```powershell
python -m PyInstaller --clean .\layout_fixer.spec
```

The output file is:

```powershell
dist\layout_fixer.exe
```

## Run From Source

```powershell
python .\layout_fixer.py
```

Exit with `Esc` or from the tray menu.

## Troubleshooting

Runtime errors are written to:

```powershell
%TEMP%\layout_fixer_error.log
```

The executable includes the EN/RU word frequency data required for offline detection. Internet access is not required.
