# StickShift

StickShift is an elemental platform fighter for 2–4 players, on a shared keyboard or in public or private online rooms. The desktop and Pygbag browser builds use the same Python simulation. Temporary sprite sheets are included; the game also runs without any art files.

**Play in your browser:** [altxria.github.io/StickShift/](https://altxria.github.io/StickShift/)

## Install and play

Use **Python 3.11 or newer**. On Windows, from the repository folder:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On macOS or Linux, use `python3 -m venv .venv` and `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`. With the virtual environment activated on any platform, launch with `python main.py`.

The dependency is **pygame-ce** (Pygame Community Edition), imported as `pygame`. Use a clean virtual environment rather than installing it alongside the `pygame` package, which uses the same import name.

Desktop and browser open in the main menu. Choose **Local match**, **Public rooms**, **Private rooms**, or **Training**. Set the arena, stocks, and timer before starting. Volcanic Ruins also has optional lava vents. Online connects automatically when the room service is running; players never enter a server URL. For hosting and deployment, see the [deployment guide](docs/DEPLOYMENT.md).

In **Training**, choose both fighters and a starting damage percentage for the stationary dummy. Stocks are unlimited. Pause to reset positions and restore starting damage. Desktop supports `python main.py --quick-match` to bypass the menu.

| Action | P1 · Fire | P2 · Water |
| --- | --- | --- |
| Move | A / D | Left / Right arrows |
| Jump / double jump | W | Up arrow |
| Drop through / fast-fall / crouch | S | Down arrow |
| Normal attack | F | J |
| Special | G | K |
| Shield / dodge | H | L |

Hold **S** or **Down** to pass down through thin floating platforms. Let go before reaching a lower platform if you want to land on it. The solid main island cannot be dropped through; Down crouches there when stationary. Down also starts a fast fall once you're descending. Tap jump for a short hop, hold it for a higher jump, or press again in midair to double-jump.

Tap Attack for a jab. Combine it with a direction for a different attack, tap it while running for a dash attack, or use it in the air for an aerial. Up shares the jump key by default: press it together with Attack for a grounded up attack, or bind a separate `up` key.

### Elemental moves

| Input | Fire — faster, stronger up close | Water — longer reach, higher recovery |
| --- | --- | --- |
| Special alone | **Fireball:** fast, short-range projectile | **Water Orb:** slower projectile that travels much farther |
| Left/Right + Special | **Flame Dash:** lunges and strikes in the chosen direction | **Tidal Whip:** reaches out without moving you forward |
| Up + Special | **Flame Rise:** fast upward boost with a hitbox | **Geyser:** higher boost with more sideways reach |
| Down + Special | **Eruption:** slow, strong blast around Fire; grounded only | **Water Barrier:** briefly softens melee hits and absorbs one projectile |

To recover, hold **Up** (W for Fire, ↑ for Water), then tap Special. Also hold Left or Right to aim back toward the stage. You can use the boost once per airtime; landing or respawning restores it. Water Barrier lasts up to **1.8 seconds**, halves incoming melee damage while active, and has a **4-second cooldown** starting at activation. A projectile that hits the barrier consumes it early. A regular shield takes priority over the barrier if both are active.

Hold Shield on the ground to block, or press Shield with a direction for a roll, spot dodge (Down), or directional air dodge. Only one air dodge is available per airtime. Shielding drains the guard meter; hits drain it faster. Release Shield to regenerate it, or risk a shield break that leaves you open.

Press Shield just before a hit to **parry** instead. A parry protects your shield meter and briefly freezes melee attackers. It has a short cooldown; holding Shield gives you a normal block, not repeated parries.

| Fighter | Role | Neutral / Side / Up / Down special |
| --- | --- | --- |
| Earth | Heavyweight | Rock lob / armored shoulder charge / rising pillar / armored quake |
| Air | Aerial mobility | Wind orb / horizontal gust / wind rise / hover with a downward gust |
| Lightning | Speed and combos | Spark bolt / lightning dash / directional blink / radial discharge |
| Ice | Space control | Ice shard / ground wave / ice lift / ground spikes |

Ice slows movement briefly; frost does not stack or refresh while its immunity window is active. Lightning's blink stops at solid stage geometry. Earth still takes damage through armor; strong launches break through it.

Each fighter starts with three stocks by default. After the countdown, hits add damage percentage and launch fighters farther at higher percentages. Cross a blast boundary and you lose a stock. The last survivor wins. **Esc** pauses a local match, **F4** opens the menu, and **Enter** rematches from results. **F2** shows collision and frame data, **F3** shows FPS, and **F11** toggles desktop fullscreen. Online play has no manual pause; the host can return everyone to the lobby from results.

## Settings

- The **Settings** menu saves camera tracking, particles, FPS counter, collision overlay, and audio volumes. Desktop also supports resolution and fullscreen. Browser settings use local storage. For advanced desktop settings such as the render cap, see `data/settings.example.json`.
- Copy `data/controls.example.json` to `data/controls.json` to change key bindings. Key names include `"a"`, `"space"`, and `"left"`. Omitted or invalid entries use defaults; global shortcuts are reserved. The grab input is not in use yet.
- Copy `data/match.example.json` to `data/match.json` to set `stocks` (1–9), `duration_seconds` (0–3600; `0` means untimed), `damage_multiplier`, or `knockback_multiplier` (0.25–3.0). When time expires, more stocks win; equal stocks compare lowest damage, then draw.
- Local configuration files are optional and ignored by Git. Some keyboards limit how many keys register together; remapping can help work around this.

## Project layout

| Path | Purpose |
| --- | --- |
| `main.py`, `core/game.py` | Entry point, display, event pump, and loop |
| `core/clock.py`, `core/simulation.py`, `core/match.py` | Fixed 60 Hz step clock, authoritative state, and match rules |
| `core/settings.py`, `data/` | Local JSON settings and binding examples |
| `controls/` | Device-independent tick inputs and their keyboard adapter |
| `characters/` | Roster, movement stats, normal overrides, and elemental specials |
| `gameplay/fighter.py`, `gameplay/physics.py` | Movement and swept platform collision |
| `gameplay/attacks.py`, `gameplay/combat.py` | Shared frame data, attack selection, defense, and simultaneous hit resolution |
| `gameplay/hitboxes.py`, `gameplay/projectiles.py` | World-space geometry and swept projectile collision |
| `stages/` | Arena catalog, collision layouts, spawns, a timed hazard, and blast boundaries |
| `rendering/spritesheet.py`, `rendering/animation.py` | PNG extraction and caching, clip selection, and attack synchronization |
| `rendering/` | Menus, camera, cached scenery, HUD, results, and snapshot interpolation |
| `assets/characters/`, `tools/` | Temporary PNGs, their generator, and the sprite preview |
| `tests/` | Standard-library unit tests and a Pygame smoke test |

`Simulation.step()` takes one `InputState` per fighter. It doesn't import Pygame or read a wall clock. The renderer reads immutable snapshots and interpolates poses between ticks; the same simulation can later run in a headless host without the window. Long stalls discard excess elapsed time rather than running an unbounded number of catch-up steps.

To tune a fighter, edit `characters/fire.py` or `characters/water.py`. Each profile sets `MovementStats`, copies `BASE_NORMALS`, and overrides or adds attacks by input slot. Startup, active, recovery, and landing lag are measured in 60 Hz ticks. A hitbox is `Box(x, y, width, height)` relative to the fighter's foot anchor in its right-facing pose; negative Y points upward. `Strike` defines damage, launch angle, base knockback, scaling, hitstun, and hitlag. `ProjectileSpec`, `Burst`, and `Barrier` add reusable behaviors on the first active frame. `animation` labels the move but does not drive hit timing. F2 shows gameplay boxes, not the sprite outline.

To add a character, define another `Character` with a unique ID, color, stats, and a move table with the same input keys as Fire and Water, then register it in `characters/__init__.py`. Pass a lineup to `Simulation` when testing. An asset folder and animation JSON are optional.

## Use your own sprites

Put transparent PNGs in `assets/characters/<fighter>/`, then create `data/animations/<fighter>.json` from the [example config](data/animations/fire.example.json). You can replace a single animation while leaving the rest on the bundled sheets. The [asset guide](docs/ASSET_INTEGRATION.md) explains sprite layouts and optional OGG audio.

```console
python -m tools.preview_sprites fire --clip neutral_attack
```

## Tests

From the activated environment:

```console
python -m unittest discover -s tests -v
python main.py --frames 120
python -m tools.preview_sprites fire --frames 30
```

The tests cover movement, match rules, combat, sprites, keyboard input, menu and pause flows, camera framing, and WebSocket rooms. Window tests use SDL's dummy display driver. The last two commands open the game and preview windows, then quit after the specified frames.

## Current limits and next phase

The game supports 2–4 players, six fighters, and five arenas. Some normals are intentionally shared. The included sprite sheets are temporary, and no final music or sound effects are bundled. Online positions interpolate between server snapshots without rollback or prediction. Grabs, charged attacks, ledge grabbing, controllers, and touch controls are not implemented yet.

**Phase 9** focuses on balance, polish, performance, and playtesting.
