# Lucarne-HA: Home Assistant in your Windows 11 tray

**English** | [Français](README.fr.md)

Lucarne-HA is a **client for [Home Assistant](https://www.home-assistant.io/)**. It lets you control your lights, scenes and other devices from the Windows 11 system tray, in a style inspired by Apple’s Home app.

**You need a running Home Assistant server.** The app does not control any device on its own: every command goes through your Home Assistant.

*Independent project, not affiliated with Home Assistant.*

<p align="center"><img src="docs/screenshot.png" alt="Lucarne-HA panel above the Windows taskbar" width="420"></p>

## Features

- Tiles for lights, scenes, scripts, switches, fans and covers
- Click to turn on, turn off or run
- Drag a light tile sideways to set its brightness
- “…” button for colours
- Optional start with Windows
- English interface, French on a French system

## Installation

Requires:

- a Home Assistant server reachable from your PC
- Windows 11 and Python 3

```powershell
py -m pip install -r requirements.txt
```

Then double-click `lucarne-ha.pyw`. The icon appears near the clock (or behind the `^` arrow).

## Setup

1. In Home Assistant, open your profile, then the Security tab, and create a long-lived access token.
2. In the app, enter the address and token, load your devices and tick your shortcuts.

## Data and security

The address and shortcuts are saved in `%APPDATA%\Lucarne-HA\config.json`. The token is kept in Windows Credential Manager, never in the project. With an `http://` address, the token travels unencrypted on your network.

## Build an executable (optional)

```powershell
py -m pip install pyinstaller
py -m PyInstaller --onefile --noconsole lucarne-ha.pyw
```

## License

[MIT](LICENSE): free to use, modify and share, as long as you keep the copyright notice and the license.
