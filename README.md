# CellHub

**Rocket League map manager for Windows** - browse and download custom maps from two open libraries,
keep them organized in a local library, install them into the game's arena slots and switch between
them safely. English and Russian interface, dark design, no Steam integration.

![CellHub Workshop](docs/screenshots/workshop.png)

## Features

- **Two map libraries in one catalog** - bakkesplugins.com and lethamyr.com, all pages fetched and
  merged into a single searchable list.
- **Map page with real data** - author with a profile link, rating, downloads, file size, description
  and cover, opened inside the main window.
- **Library** - every downloaded map with its cover, installed slot and actions (activate, delete,
  open details).
- **Slot management** - automatic original-file backups, a suggested slot for each map, several
  maps installed at once, and a one-click restore of the original files.
- **Favorites, filters and history** - heart any map, filter by source, favorites or library, and see
  past downloads (including deleted maps) in the History tab.
- **Downloads tab** - live transfers with speed, size and status, plus a dock at the bottom of the
  window that shows what is downloading right now.
- **In-app updates** - checks GitHub Releases, verifies the installer and updates itself silently.
- **Startup loading screen** with a real progress bar, and a 6 hour catalog cache on disk.

## Install

### Installer (recommended, no Python needed)

Download `CellHubSetup-x.y.z.exe` from the [Releases](../../releases) page and run it.

![CellHub Setup](docs/screenshots/setup_language.png)

The dark setup wizard:

- asks for the language (Russian / English);
- shows the MIT license;
- installs for the current user into `%LOCALAPPDATA%\Programs\CellHub` - **no administrator rights
  and no UAC prompt**; you can change the folder;
- optionally creates a desktop shortcut, and always creates Start menu shortcuts;
- registers CellHub in *Apps & features* with its own uninstaller.

Windows SmartScreen may warn once because the installer is not code-signed:
*More info -> Run anyway*.

### From source

```bat
install.bat
run.bat
```

Or manually:

```bash
python -m pip install -r requirements.txt
python main.py
```

Dependency versions are not pinned, so pip picks builds compatible with your Python
(tested on Python 3.14 with PySide6 6.12.1).

### Build the installer yourself

```bat
build.bat
```

The script builds the PyInstaller bundle (`dist\CellHub`) and then packages the setup wizard
(`installer/`, built with PySide6 - Inno Setup is not needed) into
`installer_output\CellHubSetup-x.y.z.exe`. The wizard can also be run from source:

```bash
python installer\setup_main.py
```

## Screenshots

### Application

| Workshop | Map page |
|---|---|
| ![Workshop](docs/screenshots/workshop.png) | ![Map page](docs/screenshots/details.png) |

| Library | Downloads |
|---|---|
| ![Library](docs/screenshots/library.png) | ![Downloads](docs/screenshots/downloads.png) |

| History | Help |
|---|---|
| ![History](docs/screenshots/history.png) | ![Help](docs/screenshots/help.png) |

![Settings](docs/screenshots/settings.png)

### Setup wizard

| Language | License |
|---|---|
| ![Setup language](docs/screenshots/setup_language.png) | ![Setup license](docs/screenshots/setup_license.png) |

| Install folder | Installing |
|---|---|
| ![Setup folder](docs/screenshots/setup_folder.png) | ![Setup progress](docs/screenshots/setup_progress.png) |

![Setup finished](docs/screenshots/setup_finish.png)

## Map sources

Two open libraries, both browsed across all pages:

| Source | Catalog |
|---|---|
| **bakkesplugins.com** | ~200 maps with direct `.zip` on their CDN, version history, ratings, downloads |
| **lethamyr.com** | ~200 maps by Leth and featured community maps, direct `.zip` |

The catalog is merged by map id, so a map available in both places is shown once with both source
badges.

## How downloads work

1. The map is fetched as `.zip` from the source CDN and extracted with safety checks
   (no traversal paths, no absolute paths, size limits).
2. The `.upk`/`.udk` file is stored under `%APPDATA%\CellHub\maps\<id>\` with `info.json` and a cover.
3. The library index `library.json` is rebuilt.
4. Activating a map copies it into the chosen arena slot and backs up the original file first.

## Map slots and multiple installed maps

Rocket League loads custom maps from arena slots in
`TAGame\CookedPCConsole\Labs_*_P.upk`. CellHub:

- lists every available `Labs_*` slot;
- suggests the best slot for a map by name;
- keeps a backup of each original slot file in `%APPDATA%\CellHub\backups\`;
- verifies slot ownership by file hash, so an updated game file is never reported as an active map;
- records a SHA-1 manifest (`backups.json`) so a lost or corrupted backup is detected instead of being
  restored silently;
- restores originals automatically when the game closes (optional) or on demand.

## Multiplayer

Custom maps only load in LAN mode, and LAN mode needs all players on one local network - use a VPN
such as Radmin VPN (ZeroTier, Tailscale or Hamachi work too). Both players must also have the same
maps installed and activated in the same slot, otherwise the game will not start. The Help tab
explains this in both languages.

## Favorites, history and filters

- Favorites are stored in `%APPDATA%\CellHub\favorites.json`.
- Download history (last 100 entries, including deleted maps) in `%APPDATA%\CellHub\history.json`.
- Filters in the Workshop: source (All / Modify / Lethamyr), favorites only, in-library only.
- Sorting: Popular, New, Top rated, Most downloads, Name (A-Z).

## In-app updates

Settings -> About -> *Check for updates*, or the **Update** badge in the sidebar when a newer GitHub
release is found at startup. CellHub downloads `CellHubSetup-<version>.exe` and verifies:

- size;
- SHA-256 (GitHub's asset digest or a matching `.sha256` asset);
- the executable header (`MZ`);
- free disk space.

Only after all checks pass, CellHub closes and shows a small **"Updating..." / "Обновляется..."**
window in the application language. The setup wizard runs silently with the previous install folder,
language and shortcut choice, then CellHub restarts automatically. If Windows protects the install
folder (for example `Program Files`), the standard UAC prompt may appear once.

A release without an installer or without a checksum is refused by the updater.

## Language

Settings -> Language. English is the default. Changing the language restarts CellHub so the whole
interface is rebuilt in the selected language. The setup wizard has its own language page.

## User data

Everything lives in `%APPDATA%\CellHub\`:

```
maps\<id>\        downloaded map, info.json, preview.jpg
backups\          original slot files + backups.json (SHA-1 manifest)
previews\         cached covers
library.json      library index
favorites.json    favorite maps
history.json      download history
settings.json     game path, language, auto restore
catalog_cache.json cached catalog (refreshed every 6 hours)
app.log           application log
```

Uninstalling CellHub removes the program and shortcuts but keeps this folder, so maps and settings
survive a reinstall.

## Project layout

```
main.py                 application entry point, controller and async worker
config.py               paths and color palette
i18n.py                 English and Russian strings
modules/
  api/                  bakkesplugins.com and lethamyr.com clients
  download/             download queue manager
  files/                slots, backups, library, previews, game paths
  process/              Rocket League process monitor
  updater.py            GitHub release check, verified silent update
  favorites.py          favorites store
  history.py            download history store
installer/              CellHub Setup wizard (PySide6)
ui/
  main_window.py        window shell, pages and navigation
  styles.py             global QSS
  icons.py              PNG icon helpers
  widgets/              sidebar, topbar, workshop, library, downloads, history,
                        help, settings, map card, map page, slot dialog
tools/                  logo generation and release helpers
assets/                 logo, icons
```

## Troubleshooting

- **Game folder not found** - set it in Settings -> Game folder (auto-detection covers Epic and
  Steam libraries, including common folders on every drive).
- **Catalog does not load** - the site may be rate limiting your address; the cached catalog is used
  for up to 6 hours, then try again later.
- **Map does not appear in game** - activate it in a slot, restart Rocket League and pick the same
  arena in the match settings.
- **Antivirus warning** - the executable is not code-signed; add an exception if you trust the build.

## Legal notice

CellHub is not affiliated with Psyonix, Epic Games, Valve, bakkesplugins.com or lethamyr.com.
"Rocket League" is a trademark of Psyonix LLC. This project contains no game files and
redistributes no maps; it downloads them from public sources at the user's request. Licensed under
the MIT License - see [LICENSE](LICENSE).

## Limitations

- Windows only (the game and the slot handling are Windows-specific).
- No Steam Workshop integration - Rocket League custom maps are not on Steam.
- The installer and executable are not code-signed, so SmartScreen may warn once.
- Custom maps work in LAN mode only; official servers reject them.
