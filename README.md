# ClickStorm

A polished, feature-rich auto clicker for Windows with a modern dark UI. Left, right, or middle click at fixed intervals, random intervals, or in bursts — with full control over where, how fast, and how many.

![ClickStorm](screenshots/app.png)

## Features

- **Left / Right / Middle Click** — Choose your mouse button, with optional double-click
- **3 Click Modes**
  - **Fixed Interval** — Consistent timing (configurable in ms)
  - **Random Interval** — Randomized between min/max ms for human-like clicking
  - **Burst Mode** — Fire N clicks rapidly, pause, repeat
- **Click Location**
  - **At Cursor** — Clicks wherever your mouse is
  - **Fixed Position** — Pick a screen coordinate with a crosshair overlay
  - **Random in Area** — Drag-select a screen region; clicks land randomly inside it
- **Hold Mode** — Hold the hotkey to click, release to stop (great for games)
- **Click Limit** — Auto-stop after a set number of clicks
- **Global Hotkey** — Default F6, rebindable to any key
- **Live Stats** — Total clicks, clicks-per-second, and elapsed time
- **System Tray** — Minimize with color-coded icon (green = active, red = idle)
- **Dark Theme** — Catppuccin Mocha-inspired UI built with CustomTkinter

## Installation

### Download

Grab the latest `ClickStorm.exe` from [Releases](../../releases) — no Python required, just run it.

### From Source

```bash
git clone https://github.com/badoomtch/ClickStorm.git
cd ClickStorm
pip install -r requirements.txt
python auto_clicker.py
```

### Build Executable

```bash
pip install -r requirements.txt
python build_icon.py
pyinstaller --noconfirm --onefile --windowed --name "ClickStorm" --icon "icon.ico" --add-data "icon.ico;." --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 --hidden-import pystray._win32 auto_clicker.py
```

The executable will be in `dist/ClickStorm.exe`.

## Usage

1. **Start/Stop** — Click the green button or press **F6**
2. **Pick mouse button** — Left, Right, or Middle + optional double-click
3. **Choose a click mode** — Fixed, Random, or Burst, and configure the timing
4. **Set click location** — At cursor, pick a fixed point, or drag-select an area
5. **Hold mode** — Enable the checkbox, then hold F6 to click and release to stop
6. **Set a click limit** — Enter a number to auto-stop after that many clicks (0 = unlimited)
7. **Change hotkey** — Click "Change" and press any key to rebind

## Tech Stack

- **Python 3.10+**
- **CustomTkinter** — Modern themed UI widgets
- **pynput** — Global keyboard listener and mouse control
- **pystray** — System tray integration
- **Pillow** — Icon generation
- **PyInstaller** — Single-file executable packaging

## License

MIT
