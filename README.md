# MuvLuv Maze

Maze Dive bot for **Muv-Luv Girls Garden X** (EROLABS), played in the Android
app inside an emulator (tested on MuMu Player 12).

There are two drivers:

- `api`: talks to the game API. Fast, but the server rejects the token (401)
  today, and the required headers are still unknown.
- `adb`: plays the game through the screen. It works today. It recognises the
  screens, picks routes, skips battles, buys in the tune-up and loops.

## What the ADB driver does

1. Maze menu, Prepare, Explore.
2. Battles: taps SKIP.
3. Routes: reads the label of each node and **avoids RISKY_BATTLE**.
4. Relic: picks the card set by `adb.relic_pick`.
5. Mid-run shop: leaves without buying, because the ore is kept for the tune-up.
6. Helpers: picks the type set by `adb.helper_type` and joins the button set by
   `adb.helper_slot`.
7. Formation: OK.
8. Summary and defeat: Next.
9. Tune-up: sets the multiplier to **MAX**, visits Daily, Type Gear, Mining and
   Artifacts, buys in the sub-tabs marked in the window (Skill Report I, Skill
   Report II, Disk, Unit, Physical, EN, Agile), then taps Done. Mining has no
   sub-tabs: it buys what the screen shows.
10. Starts a new run.

## Install

1. Python 3.11 or newer (tested on 3.15).
2. In this folder:
   ```
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. MuMu Player running with the game installed and ADB on. The path to
   `adb.exe` and the port are in `config.yaml`.

## Run

```
ui.bat                              # window: area, relic, helper, tune-up items
iniciar.bat --driver adb            # bot through the screen
iniciar.bat --driver adb --dry-run  # only prints the screen it sees
token.bat                           # reads the app token (needs root)
plantillas.bat --snap route         # screenshots the screen to cut templates
```

You can also run the built `.exe`:

```
build_exe.bat
dist\MuvLuvAuto.exe                 # opens the window
```

The `.exe` has no console window: it opens the window, and the bot output goes
to the log inside it. Use the source (or `iniciar.bat`) when you want the
command line. The `.exe` writes `config.yaml`, `logs/` and `assets/templates/`
next to itself. The icon comes from `assets/maze.ico`, which
`tools/make_icon.py` makes from `assets/app.png`.

## Config (`config.yaml`)

| Key | Meaning |
| --- | --- |
| `adb.relic_pick` | 1..3: which relic card to pick |
| `adb.helper_type` | 1..3: helper type (1 physical, 2 EN, 3 agile) |
| `adb.helper_slot` | 1..6: which Join button to tap |
| `adb.tuneup_buy` | `true` spends the ore in the final tune-up with MAX |
| `adb.snap_tuneup` | `true` saves one screenshot of each tune-up tab in `logs/` |
| `adb.target_area` | `0` leaves the start area alone; `N` presses the arrows until `N` |
| `tuneup.items` | items marked in the window, per tab |
| `adb.poll` | seconds between screenshots |
| `run.max_commands` | step limit per session, api driver only (the screen driver runs until you stop it) |

## Releases and updates

Every tag `v*` builds the `.exe` on GitHub Actions and publishes it in
Releases. You do not compile by hand:

```
git tag v0.2.0
git push origin v0.2.0
```

The tag also writes its number into the `.exe`. When the window starts, it asks
GitHub for the newest release. If there is a newer one, a button opens the
download page. The window shows the number in the top right corner.

`python run.py --version` prints the number without the window.

## Known limits

- The start area is read with digit templates (`digit_0..9.png`). If you
  change the emulator resolution, cut them again with `tools/cut_digits.py`.
- It does not read team HP, so it never rests and never buys Life Core.
- Relic and helper are chosen by position, not by their text.
- Templates are for 3440x1440. If you change the emulator resolution, cut them
  again with `tools/grab_templates.py`.
- Automation can break the game Terms of Service.

## Tests
```
python tests/test_strategy.py
python tests/test_flow.py
```

## Credits

The decision logic comes from [Oxcygen/muvluv-auto-maze](https://github.com/Oxcygen/muvluv-auto-maze)
(MIT). The layout and the lock handling come from
[leydddddd/MuvLuvAssist](https://github.com/leydddddd/MuvLuvAssist) (GPL-3.0).
