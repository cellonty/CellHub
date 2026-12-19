# CellHub

A custom map manager for Rocket League (Epic Games Store). Browse a map catalog, open a map
page, download maps and launch them in game — with automatic backup of the original file.

![Workshop catalog](docs/workshop.png)

<p align="center">
  <img src="docs/library.png" width="49%" alt="Library">
  <img src="docs/slots.png" width="49%" alt="Slot picker">
</p>

**No Steam required.** No Steam account, no Steam copy of the game, no SteamCMD. Map files are
downloaded directly from open map libraries. Everything is built for the Epic Games Store
version, and the interface ships in English and Russian (English by default).

Stack: **Python 3.10+ / PySide6**, `aiohttp` + `BeautifulSoup4`, `psutil`, `Pillow`.

## Install

### Ready-to-use build (no Python needed)

Download `CellHubSetup-x.y.z.exe` from the [Releases](../../releases) page and run it. The dark
setup wizard lets you choose Russian or English, accept the license and pick the install folder.
By default CellHub is installed for the current user into
`%LOCALAPPDATA%\Programs\CellHub` without administrator rights; an optional desktop shortcut is
offered. It creates Start menu shortcuts and registers an uninstaller in *Apps & features*.
Windows may show SmartScreen once because the file is not code-signed: *More info → Run anyway*.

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

The build script first creates the PyInstaller bundle (`dist\CellHub`) and then packages a
self-contained setup wizard built with PySide6 (no Inno Setup needed):
`installer_output\CellHubSetup-x.y.z.exe`. The setup wizard lives in `installer/` and can also be
run from source with `python installer\setup_main.py`.

## Map sources

Two open libraries, both browsed across all pages:

| Source | Catalog |
|---|---|
| **bakkesplugins.com** | ~200 maps with direct `.zip` on their CDN, version history, ratings, downloads |
| **lethamyr.com** | ~200 maps by Leth and featured community maps, direct `.zip` |

Result: **405 maps** in the catalog, all downloadable without any account.

Steam Workshop maps were removed on purpose. They cannot be downloaded without a Steam copy of
the game, so listing them only produced dead ends.

Other places were checked and are not usable:

| Site | Status |
|---|---|
| rocketleaguemods.com | shut down (HTTP 404) |
| gamebanana.com (Rocket League) | 12 items, no maps category |
| rlgym.org, rlbot.org | bot tooling, no map downloads |
| rlmapmakers, rlmm.io, custommaps.gg, mapository, ballistics | domain does not exist |

## How downloads work

1. The map is fetched as `.zip` from the source CDN and extracted.
2. The `.udk` file is renamed to `.upk` when needed.
3. The map file, `preview.jpg` and `info.json` are stored in `%APPDATA%\CellHub\maps\<id>\`.
4. Progress is animated inside the card.

If a map has no downloadable version, the app says so and suggests importing a `.upk` manually
(**Add .upk file** in the Library tab).

## Downloads panel

A panel at the bottom of the window shows every download, Epic-style:

- header with the number of downloads and overall percentage, collapsible with one click;
- one row per map: name, animated progress bar, transferred size, current speed and percentage;
- **Cancel** stops a running download immediately; finished entries show **Remove**;
- **Clear finished** removes all completed, cancelled and failed rows;
- the panel appears automatically on the first download and hides when empty;
- a **Preparing map…** state covers the moment before data starts flowing.

Downloads never block the interface: the network transfer is asynchronous, archive extraction runs
in a worker thread, and progress signals are throttled to five updates per second.

## Catalog behavior and pagination

The catalog holds 405 maps but the grid never renders more than one page at a time.

- **24 maps per page**, 17 pages, with a pager under the grid:
  `‹  Page 3 of 17  ›` and `Showing 49–72 of 405`.
- Switching a page takes about 100 ms, so browsing stays instant.
- Search and sorting run locally over the whole catalog and reset the view to page 1; if a query
  finds fewer than five local matches, the source is queried remotely as well.
- Sorting: Popular, New, Top rated, Most downloads.
- Covers are cached as 280×158 thumbnails, so full-size images are decoded once, not on every page.
- The catalog loads from the sources page by page and publishes twice: an early batch for a fast
  first screen, then the complete list.

## Map details

Clicking a card opens the map page: 16:9 cover, thumbnail gallery, star rating with vote count,
author, size, dates, tags, subscribers and views, plus the full description with working links.
Buttons: **Download** and **Open map page**.

## Map slots and multiple installed maps

The game ships 24 `Labs_*_P.upk` map slots. CellHub finds them automatically and lets you choose
where to install a map, so **several maps stay installed at the same time** — one per slot — and you
no longer need to reinstall a map before every session.

- **Activate** opens a slot picker: every slot shows either *Original file* or the map it currently
  holds, and the recommended slot is highlighted.
- The recommendation comes from the map name: a map called *Cosmic Rings* prefers the Cosmic slot,
  *Double Goal* the DoubleGoal slot, anything else falls back to Underpass.
- Each slot keeps its own backup `%APPDATA%\CellHub\backups\<slot>.upk.bak`, created once.
- Library cards show a yellow badge with the slot where the map is installed.
- The top bar reports `Original files intact`, `Custom map active`, or `N custom maps active`.
- **Restore original file** returns every modified slot to its original file.
- Installed maps **stay in their slots between sessions** — that is the point of slots.
- Optional in Settings: **Restore original files automatically after the game closes**. It is off by
  default; when enabled, originals come back after each play session and on application exit.
- Every step is written to `%APPDATA%\CellHub\app.log`.

## Multiplayer

Custom maps work in **private matches with friends**, not in matchmaking.

- All players must install the same map into the same slot; the game only swaps local files, so a
  mismatched or missing map causes desync or a crash.
- Online playlists and public servers always use official maps, so custom maps cannot be used there.
- Many maps are built for multiplayer: Sumo, Heatseeker, Hoops, Dropshot, Knockout, Free For All,
  Sports and Mini Games.

## Startup

On launch a loading screen shows the logo, a progress bar with the percentage and the number of
maps loaded. The catalog appears as soon as the sources are done; **Skip** jumps to the catalog
immediately while loading continues in the background.

## Interface

- Dark, modern look: gradient sidebar and header, soft ambient glow behind pages, gradient
  primary buttons, hover glow on cards, gradient overlay on covers and staggered card fade-in.
- Icons are line-style PNGs from [Lucide](https://lucide.dev) (ISC License); the licence text is
  in `assets/icons/LICENSE.txt`.
- Layout: sidebar with brand header, icon navigation and an **Update** badge when a newer release
  exists; page header with title and subtitle; adaptive card grid; restyled map page, slot picker,
  downloads panel, help, settings and loading screen.
- The status badge and Play button pulse on state changes.

## Favorites, history and filters

- **Favorites**: heart button on every card and in the map page; a Favorites filter in the
  Workshop. Stored in `%APPDATA%\CellHub\favorites.json`.
- **Download history**: History tab lists past downloads with date, author, source and status,
  lets you download a map again and clears the history. Stored in `%APPDATA%\CellHub\history.json`
  (last 100 entries).
- **Filters**: source (All / Modify / Lethamyr), favorites only, in-library only. Sorting adds
  Name (A-Z) next to Popular, New, Top rated and Most downloads.

## In-app updates

Settings -> About -> Check for updates, or the Update badge in the sidebar when a newer GitHub
release is found at startup. CellHub downloads `CellHubSetup-<version>.exe` from the release and
checks its size and SHA-256 (GitHub's asset `digest` field or a matching `.sha256` asset), the
executable header and free disk space before anything is closed or changed.

Once every check has passed, CellHub launches the installer silently with the same install
folder, language and desktop-shortcut preference as the previous installation, closes itself and
shows a small "Updating..." / "Обновляется..." window in the application language. The setup
wizard is not shown. When the installer finishes, CellHub starts again automatically. If Windows
protects the install folder (for example Program Files), the standard UAC prompt may appear once.

Downloading the installer manually from GitHub starts the normal branded wizard with all pages.
A release without an installer asset or without a checksum is refused by the in-app updater.

## Language

Settings -> Language. English is the default. Changing the language restarts CellHub so the whole
interface is rebuilt in the selected language.

## 1.2.4 changes

- **Redesigned interface**: gradient sidebar and header, ambient glow, gradient buttons, hover
  glow and cover gradient on cards, staggered card animations, restyled dialogs, downloads panel,
  help, settings and loading screen.
- **In-app updater**: checks GitHub releases, shows release notes and installs the update.
- **Favorites**: heart toggle on cards and in the map page, favorites filter.
- **Download history**: new History tab with past downloads and re-download.
- **More filters**: source, favorites only, in-library only; sorting by name.
- **Cleanup**: removed unused dialogs, animations, helpers, translation strings; removed the
  experimental light theme.

## Verified

```
COMPILE_OK
catalog: 405 maps  {bakkesplugins: 202, lethamyr: 203}
pagination: 17 pages x 24 cards, last page 21 cards, next disabled on last page
page switch: 100-135 ms (was 400-600 ms before thumbnail caching)
UI timer drift while loading: max 0.15 s (was 5.0 s)
search "dribble": 22 results on a single page
download: completed, 100%, stored in the library, panel showed speed and percent
slots: 24 discovered, two maps installed into two slots at once, third slot untouched
slot suggestion: "Cosmic Rings" → Cosmic, "Double Goal" → DoubleGoal, unknown → Underpass
real install: activate into Underpass → "Custom map active", restore → byte-identical original
play: no restore while the game is still starting, maps survive a play session by default
auto restore off: after the game closes the map stays installed ("Custom map active")
auto restore on: after the game closes the original returns ("Original files intact")
```

## 1.2.3 changes

- **Help tab** with a searchable FAQ (how to play with friends, common errors, where files are
  stored), translated with the rest of the interface.
- Saving settings asks whether to **restart now or later** so the new settings take effect.
- **Game folder detection** improved: the saved path is no longer overwritten by autodetection,
  Steam libraries are searched too, common folders on every drive are checked and a time-limited
  scan runs as a last resort.
- **Windows installer** (Inno Setup): installs into `C:\Program Files\CellHub`, creates shortcuts
  and registers an uninstaller. Releases now ship an installer instead of a bare executable.
- The catalog is cached on disk and refreshed at most every 6 hours, so the source site is not
  asked for every page on every launch, with 1 s pauses between pages and a wait on HTTP 429.
- Map page shows the real author with a link to the profile (was "Unknown"), taken from the
  `/members/<name>` link on the source site.
- Ratings are read from the rating widget: value, number of ratings and "No ratings yet" for maps
  without votes. Half stars are no longer drawn as a glyph that many fonts lack; the numeric value
  is always shown.
- The map page has a minimum height, so the Download and Open buttons are never cut off.

## 1.2.2 changes

- **Startup loading screen** with a real progress bar: the app opens on it and switches to the
  catalog when the sources are loaded. Progress is based on actual maps loaded, using the exact
  map count published by the site, not a guess. A Skip button is available.
- Fixed a progress callback signature bug that made both sources fail and left the catalog empty.
- bakkesplugins.com moved to the Modify platform (`modifyapp.com`): the parser was rewritten for
  the new catalog (`/rocket-league/maps`), slugs and `/api/v2/files/<id>/download` endpoints.
- Google Drive downloads for Lethamyr maps are now resolved to the direct file endpoint, so maps
  that returned an HTML page instead of a ZIP download correctly.
- Map cards can carry several sources: the badge shows `BAKKES·LETH` when a map exists on both.
- Parallel downloads are limited to two at a time, with retries, so sources stop answering 429.
- Download errors now say whether the source is rate limited or the map has no version.
- Replacing a map in an occupied slot asks for confirmation and keeps the previous map's slot
  for a one-click reinstall.
- The slot picker no longer reports a custom map when a slot merely differs from an old backup
  after a game update (ownership is verified by file hash).
- The Download button in the map page works (it sent a numeric id instead of the catalog key).
- The hover glow no longer throws an exception (removed a dangling graphics effect).
- `sign.bat` / `sign.ps1` added for code signing when a certificate is available.

## 1.2.1 changes

- Fixed a false "CellHub is already running" on startup: the instance lock kept only a PID, and
  Windows reuses PIDs, so an unrelated process could appear to own it. The lock now stores the
  process start time and is honoured only for a live CellHub/python process with the same start
  time; anything else is treated as stale and removed.

- Fixed shared download state: with two downloads at once, a map could be saved into another
  map's folder. Info and target folder are now passed locally.
- A single rate-limited page no longer truncates the catalog: bakkesplugins went from 202 to 366
  maps (427 unique maps in total with Lethamyr).
- Cancelled downloads reset their card instead of staying stuck at "Downloading…".
- Library index is rebuilt once per batch restore instead of after every map.
- Removed four unused imports.

## 1.2.0 changes

- Fixed a bug where pressing **Play** restored every slot: the watcher checked the process 1.5 s
  after launch, saw no game yet and treated it as "game closed". It now waits for the process to
  appear (up to 150 s) and only restores after the game has actually run and exited.
- Automatic restore is now a setting and is **off by default**, so installed maps persist between
  sessions.

## Legal notice

Unofficial project, not affiliated with Psyonix, Epic Games, Valve, bakkesplugins.com or
lethamyr.com. "Rocket League" is a trademark of Psyonix LLC and is used only to describe the
purpose of this tool.

- The app contains and redistributes no game files and no maps; it downloads them from public
  sites at the user's request.
- Replacing `Labs_Underpass_P.upk` modifies game files, which may conflict with the Rocket League
  user agreement. Use at your own risk.
- The catalog is read from public pages. If a site owner asks to stop, that integration must be
  removed.
- Do not use custom maps in online matches: Easy Anti-Cheat.

## Limitations

- Sources may rate-limit frequent requests; retries with delays are built in.
- Subscriber counts exist only on Steam, so they are not shown for these two sources.
- Custom maps cannot be used in online matches.

## Project layout

```
CellHub/
├── main.py                        entry point, controller, background asyncio thread
├── i18n.py                        English and Russian strings
├── config.py                      paths, palette, constants
├── requirements.txt, install.bat, run.bat
├── assets/logo.png, logo.ico
├── modules/
│   ├── api/bakkesplugins.py       catalog, versions, direct .zip
│   ├── api/lethamyr.py            catalog, direct .zip
│   ├── files/backup.py            backups, activation, library
│   ├── files/game_paths.py        game discovery and launch
│   ├── files/preview_cache.py     async cover cache
│   ├── process/monitor.py         waits for RocketLeague.exe to exit
│   └── download/manager.py        download queue
└── ui/
    ├── main_window.py, styles.py, animations.py
    └── widgets/ sidebar, topbar, workshop_tab, library_tab, settings_tab,
                 map_card, map_details_dialog, dialogs
```

## User data and updates

Everything the user creates lives in **`%APPDATA%\CellHub`**, outside the program folder. Updating
CellHub — replacing the program files or installing a new build — therefore keeps the library,
active slots, backups and settings intact.

```
%APPDATA%\CellHub\
├── maps\<id>\info.json        one folder per map: file, preview.jpg, metadata, active_slot
├── backups\<slot>.upk.bak     original game file for every modified slot
├── previews\                  cover cache: originals and 280x158 thumbnails
├── library.json               single index: every map, its slot, file, size
├── settings.json              game path, language, page size, schema version
├── instance.lock              prevents two copies from running at once
└── app.log
```

### Library index

`library.json` is the one place that answers “what is installed where”:

```json
{
  "schema_version": 2,
  "maps_count": 2,
  "active_slots": {"Labs_Cosmic_P.upk": "Cosmic Rings"},
  "maps": [
    {"id": "320", "name": "Aim training - By CoCo", "active_slot": null,
     "file": "AimTrainingRL.udk", "size_bytes": 80355172}
  ]
}
```

It is a derived index, rebuilt from `maps/*/info.json` on every start and after each change, so it
can never drift from the real files.

### Migrations

On start CellHub checks `settings.json`:

- missing file → defaults are written;
- corrupt file → recreated, with the previous copy kept as `settings.json.bak`;
- older `schema_version` → merged with new defaults and bumped;
- leftovers cleaned: the obsolete `steamcmd` folder and empty map folders from interrupted downloads.

Every migration step is logged to `app.log`. JSON writes are atomic: data goes to a temporary file
and replaces the target, with the previous version kept as `.bak`.

Only one copy of CellHub can run at a time, so two instances cannot overwrite each other's state.
