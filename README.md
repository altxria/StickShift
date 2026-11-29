# StickShift

StickShift is an elemental platform fighter for 2–4 fighters, with keyboard and gamepad support and public or private online rooms. Pick from ten fighters and five arenas, take on the CPU Arcade ladder, or practice in Training Lab. The desktop and Pygbag browser builds use the same Python simulation. Temporary sprite sheets are included; the game also runs without any art files.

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

Desktop and browser open in the main menu. Choose **Local match**, **Arcade**, **Training Lab**, **Public rooms**, or **Private rooms**. Volcanic Ruins has optional lava vents in local and online matches. Online connects automatically when the room service is running; players never enter a server URL. For hosting and deployment, see the [deployment guide](docs/DEPLOYMENT.md).

Use the mouse, arrows, or **Tab** to navigate the menus and **Enter** to select. The **Controls** screen shows your current bindings. Desktop supports `python main.py --quick-match` to bypass the menu.

### Arcade, local CPUs, and Training Lab

- **Arcade:** Pick any fighter and **Rookie**, **Standard**, or **Expert**. The three-fight ladder has two stocks per fight, no items, and a 2:30 timer. Win to unlock the next fight in the run; a loss or draw lets you retry. The final win clears the run.
- **Local match:** Click a slot label (**P2**, **P3**, or **P4**) to toggle it between human and CPU. Use **CPU difficulty** to adjust the bots' reaction speed and aggression. This works with items and mixed human/CPU lineups.
- **Online rooms:** The host can use **+ Add CPU**, choose each CPU's fighter and difficulty, or remove a CPU to free a slot. A room can start with one human and one CPU or mix up to four fighters. Only humans need to ready up or vote for a rematch.
- **Training Lab:** Choose both fighters, the dummy's starting damage, and a reaction: **Idle**, **Shield after hit**, **Jump after hit**, **Recover**, or **Sparring CPU**. While paused, spawn any of the 37 items, charge your Awakening, change the dummy's behavior, or select **Set up recovery drill** to start below the ledge. Each setup alternates sides. Press **.** to advance one frame while paused. **Start charged** restores your charge on reset.
- **Fighter Move Cards:** Browse each fighter's four specials, startup frames, a follow-up to try, a recovery tip, and their Awakening. Open the cards from the main menu, local setup, or Arcade.

| Action | P1 · Fire | P2 · Water |
| --- | --- | --- |
| Move | A / D | Left / Right arrows |
| Jump / double jump | W | Up arrow |
| Drop through / fast-fall / crouch | S | Down arrow |
| Normal attack | F | J |
| Special | G | K |
| Shield / dodge | H | L |
| Pick up / use item | R | U |
| Elemental Awakening | Q | O |

P3 uses **T** for items and **/** for Awakening; P4 uses numpad **7** and **0**. The **Controls** screen lists all four layouts.

### Gamepads

Stick or D-pad to move and aim; **A** jumps, **X** attacks, **B** uses a special, **LB** shields, **Y** picks up/uses items, and **RB** awakens. Press any gamepad button to claim P1 (also the online slot). On the local setup screen, additional players press **Start** to join the next slot or **Back/View** to release it. Keyboards can still be used for unclaimed slots. In menus, **A** confirms and **B** goes back; during local play **Start** pauses. Desktop supports SDL-mapped controllers; browsers use standard Gamepad API mappings. On the web, click the game first to activate audio.

Copy `data/gamepad.example.json` to `data/gamepad.json` to set the deadzone and remap gameplay buttons on desktop. Menu navigation remains on the stick/D-pad and A/B.

Hold **S** or **Down** to pass through thin floating platforms. Let go before reaching a lower platform if you want to land on it. The solid main island cannot be dropped through; Down crouches there when stationary. **Tap Down while descending** to start a fast-fall. Holding Down from the ground or earlier in the jump won't start one. Tap jump for a short hop, hold it for a higher jump, or press again in midair to double-jump.

**Ledge recovery:** Steer toward the exposed edge of the main island when you're just below the lip. Once hanging, tap **toward the stage** again to climb, press **Jump** to spring up, or tap **Down** or **away** to drop. The catch is briefly protected, but only one fighter can use each ledge at once, and you can't grab it again without landing. The bottom blast zone is deeper and camera tracking now follows low recoveries. Save your double jump and **Up + Special** for paths that cannot reach a ledge directly.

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
| Air | Aerial mobility | Wind orb / gust that pushes fighters and redirects shots / wind rise / hover with a downward gust |
| Lightning | Speed and combos | Spark bolt / lightning dash / directional blink / delayed strike at an opponent's position |
| Ice | Space control | Ice shard / ground wave / ice lift / ground spikes |
| Metal | Ricochets and traps | Bouncing shrapnel / armored ram / piston jump / delayed mine |
| Nature | Spacing and snares | Seed that grows a slowing patch / vine pull / tether recovery / marked snare |
| Shadow | Cross-ups and stealth | Returning blade / blink behind foes and strike backward / short upward blink / pull and fade |
| Light | Range and counters | Piercing beam / delayed pull at range / upward burst / short projectile-reflect window |

Ice slows movement briefly; frost does not stack or refresh while its immunity window is active. Lightning's blink stops at solid stage geometry. Earth still takes damage through armor; strong launches break through it.

Each fighter starts with three stocks by default. After the countdown, hits add damage percentage and launch fighters farther at higher percentages. Cross a blast boundary and you lose a stock. The last survivor wins. **Esc** pauses a local match, **F4** opens the menu, and **Enter** rematches from results. **F2** shows collision and frame data, **F3** shows FPS, and **F11** toggles desktop fullscreen. Online play has no manual pause; the host can return everyone to the lobby from results.

### Items and the Shift Orb

Items are **off by default**. In local setup or as the online host, choose **Low** (20–30 seconds), **Normal** (10–15), **High** (5–8), or **Chaos** (2–4). Pick **All items**, **Artifacts Only**, **Weapons Only**, or **Shift Showdown** (Shift Orbs only). With **All items**, **Drops** changes the rarity preset; standard weights are **50/30/15/4/1%** for common through legendary. To try Awakenings often, use **Chaos + Shift Showdown**.

Open **Item Guide** from the main menu for all 37 icons, pickup actions, rarity, and Awakening names. The same icons appear over pickups and in the match HUD. Four gold pips on the floating Shift Orb show how many hits it has left.

Press **Item** near a drop to collect it. Buffs trigger immediately. Press **Item** again to use or throw a held artifact; temporary weapons instead replace **normal attacks** until their charges or time run out. Specials remain available. Hit a Mystery Crate to spill two pickups. Hit a floating **Shift Orb** four separate times; the fighter who lands the last hit gets one **Awakening**. Activate it with the Awakening binding. You can be interrupted during its wind-up, and losing a stock clears unused items and charge.

Clean Awakening hits deal **32–46%** at default settings. Most are strong finishers; Absolute Zero freezes instead of launching, giving you time to follow up. Watch the named banner and marked zones: you can still leave the hit area, dodge, shield, or parry, and overlapping waves from one cast don't stack damage on the same fighter.

| Fighter | Awakening | Fighter | Awakening |
| --- | --- | --- | --- |
| Fire | Supernova | Ice | Absolute Zero |
| Water | Leviathan | Metal | Railstorm |
| Earth | Cataclysm | Nature | Wild Growth |
| Air | Maelstrom | Shadow | Eclipse |
| Lightning | Thunder God | Light | Daybreak |

## Settings

- The **Settings** menu saves camera tracking, particles, screen shake, FPS counter, collision overlay, and audio volumes. The collision overlay disables camera motion and shake to make frame inspection easier. Desktop also supports resolution and fullscreen. Browser settings use local storage. For advanced desktop settings such as the render cap, see `data/settings.example.json`.
- Copy `data/controls.example.json` to `data/controls.json` to change key bindings. Key names include `"a"`, `"space"`, and `"left"`. Omitted or invalid entries use defaults; global shortcuts are reserved. Use `item` for the pickup binding (`grab` is still accepted for older configs).
- Copy `data/match.example.json` to `data/match.json` to set `stocks` (1–9), `duration_seconds` (0–3600; `0` means untimed), `damage_multiplier`, or `knockback_multiplier` (0.25–3.0). When time expires, more stocks win; equal stocks compare lowest damage, then draw.
- In `data/match.json`, `item_frequency` accepts `off`, `low`, `normal`, `high`, or `chaos`; `item_set` accepts `all`, `artifacts`, `weapons`, or `shift`. `item_weights` is a five-integer array that sums to 100. An optional integer `item_seed` makes local spawn rolls repeatable. Online rules are set separately by the room host.
- Local configuration files are optional and ignored by Git. Some keyboards limit how many keys register together; remapping can help work around this.

## Project layout

| Path | Purpose |
| --- | --- |
| `main.py`, `core/game.py` | Entry point, display, event pump, and loop |
| `core/clock.py`, `core/simulation.py`, `core/match.py` | Fixed 60 Hz step clock, authoritative state, and match rules |
| `core/settings.py`, `data/` | Local JSON settings and binding examples |
| `controls/` | Device-independent tick inputs, keyboard, gamepad, and CPU adapters |
| `core/arcade.py`, `core/training.py` | Solo ladder progression and local practice commands |
| `characters/` | Roster, movement stats, normal overrides, elemental specials, and move-card descriptions |
| `gameplay/fighter.py`, `gameplay/physics.py` | Movement and swept platform collision |
| `gameplay/attacks.py`, `gameplay/combat.py` | Shared frame data, attack selection, defense, and simultaneous hit resolution |
| `gameplay/hitboxes.py`, `gameplay/projectiles.py` | World-space geometry and swept projectile collision |
| `gameplay/items.py`, `gameplay/item_rules.py` | Pickup catalog, inventory, status effects, arena effects and Awakening rules |
| `stages/` | Arena catalog, collision layouts, spawns, a timed hazard, and blast boundaries |
| `rendering/spritesheet.py`, `rendering/animation.py` | PNG extraction and caching, clip selection, and attack synchronization |
| `rendering/lobby.py`, `rendering/match_ui.py`, `rendering/ui.py` | Menus, room directory, scorecards, results, and shared visual styles |
| `rendering/item_icons.py`, `rendering/item_guide.py` | Cached item pictograms and the in-game item reference |
| `rendering/`, `multiplayer/client.py` | Camera, cached arena and sprite art, cosmetic effects, and client snapshot interpolation |
| `assets/characters/`, `tools/` | Temporary PNGs, their generator, and the sprite preview |
| `tests/` | Standard-library unit tests and a Pygame smoke test |

`Simulation.step()` takes one `InputState` per fighter. It doesn't import Pygame or read a wall clock. The renderer reads immutable snapshots and interpolates poses between ticks; the authoritative room server runs the same simulation headlessly. Long stalls discard excess elapsed time rather than running an unbounded number of catch-up steps.

To tune a fighter, edit `characters/fire.py` or `characters/water.py`. Each profile sets `MovementStats`, copies `BASE_NORMALS`, and overrides or adds attacks by input slot. Startup, active, recovery, and landing lag are measured in 60 Hz ticks. A hitbox is `Box(x, y, width, height)` relative to the fighter's foot anchor in its right-facing pose; negative Y points upward. `Strike` defines damage, launch angle, base knockback, scaling, hitstun, and hitlag. `ProjectileSpec`, `Burst`, and `Barrier` add reusable behaviors on the first active frame. `animation` labels the move but does not drive hit timing. F2 shows gameplay boxes, not the sprite outline.

To add a character, define another `Character` with a unique ID, color, stats, and a move table with the same input keys as Fire and Water, then register it in `characters/__init__.py`. Pass a lineup to `Simulation` when testing. An asset folder and animation JSON are optional.

To add a stage, register an `arena(...)` in `stages/catalog.py`. Keep the main platform solid and floating platforms one-way unless the layout calls for something different. Define the scenery in `rendering/stage_art.py`; the art is independent of the collision and blast boundaries. Verify the stage preview, respawns, and recovery routes in a local match before adding it to online play.

## Use your own sprites

Put transparent PNGs in `assets/characters/<fighter>/`, then create `data/animations/<fighter>.json` from the [example config](data/animations/fire.example.json). You can replace a single animation while leaving the rest on the bundled sheets. The [asset guide](docs/ASSET_INTEGRATION.md) explains sprite layouts and OGG audio. The bundled music and sound effects come from existing CC0 releases; see [audio credits](docs/AUDIO_CREDITS.md).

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

The tests cover movement and combat, CPU recovery, Arcade progression, Training Lab, sprites, inputs, camera framing, and WebSocket rooms (including synchronized party-item pools, disconnect, rejoin, and rematch). Window tests use SDL's dummy display driver. The last two commands open the game and preview windows, then quit after the specified frames.

## Current limitations

Some normals are shared and the sprites are temporary. CPUs make decisions about threats, positioning, and recovery; they can still miss unusual platform routes or fall after a strong knockback. Online positions interpolate between server snapshots without rollback or prediction. Fighter grabs, throws, charged attacks, and touch controls are not implemented. The controller adapter handles SDL-mapped devices and browser-standard pads; not every physical model has been tested.

Deploy the updated room server and clients together for online CPU slots and the new ledge states. CPU difficulty, recovery depth, and Awakening balance can benefit from longer human playtests.

See [Ideas for the next update](docs/NEXT_UP.md) for follow-up work.
