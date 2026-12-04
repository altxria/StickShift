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

### Game modes

Open **Game Mode** in Local Match or when creating a public or private room. The online host can also change it in the lobby before starting. Public room listings show the mode. In local setup for the new versus modes, **Play vs CPU** starts a two-fighter game without setting up slots.

| Mode | How to win |
| --- | --- |
| Stock match | Last fighter standing. Set your own stocks, timer, and items. |
| Sudden Shift | Start with one stock at 125% and ring out your rivals in 30 seconds. At time, lower damage wins. |
| King of the Platform | Hold the glowing zone alone for 12 seconds total. It moves every 7 seconds. Respawns are unlimited. Most hold time wins if the 90-second timer expires. |
| Orb Rush | Break Shift Orbs to charge your Awakening. Land two separate casts to win; hitting multiple rivals with one cast only scores once. Respawns are unlimited. Most casts landed wins at the 120-second limit. |
| Mirror Roulette | Everyone gets the same randomly chosen fighter each round. First to three round wins wins the set; after five 45-second rounds, the player with the most wins takes it. Tied leaders draw. |
| Boss Bout | Knock out **Volcanic Earth** within 60 seconds. Earth is a heavier Expert CPU, and the lava vents are on. Available locally and when hosting either room type, but it’s a solo fight: no guests can join a Boss Bout room. |

### Arcade, local CPUs, and Training Lab

- **Arcade:** Pick any fighter and **Rookie**, **Standard**, or **Expert**. The three-fight ladder has two stocks per fight, no items, and a 2:30 timer. Win to unlock the next fight in the run; a loss or draw lets you retry. The final win clears the run.
- **Local match:** Click a slot label (**P2**, **P3**, or **P4**) to toggle it between human and CPU. Use **CPU difficulty** to adjust the bots' reaction speed and aggression. This works with items and mixed human/CPU lineups.
- **Online rooms:** The host can use **Kick** to remove a guest before the match, or **+ Add CPU** to fill a slot and set the CPU's fighter and difficulty. A kick removes the guest and their reconnect session; it isn't a ban. A room can start with one human and one CPU or mix up to four fighters. Only humans need to ready up or vote for a rematch.
- **Training Lab:** Choose both fighters, the dummy's starting damage, and a reaction. While paused, spawn any item, charge your Awakening, or choose **Recovery**, **Edgeguard**, or **Awakening** and select **Set up drill**. Recovery and Edgeguard alternate sides when repeated. Edgeguard uses a recovering CPU, and the drill banner shows the outcome. **F8** advances one frame; **Start charged** restores your charge on reset.
- **Fighter Move Cards:** Browse each fighter's four specials, startup frames, a follow-up to try, a recovery tip, and their Awakening. Open the cards from the main menu, local setup, or Arcade.

### Solo keyboard: WASD + punctuation

**A / D** move, **W** jumps, and **S** drops or fast-falls. **`,`** is basic attack, **`.`** is special, and **`/`** blocks or dodges. Press **`.`** on its own for a neutral special, or with **A / D**, **W**, or **S** for a side, up, or down special. **K** picks up, uses, or throws items, **L** grabs fighters, and **`;`** activates Awakening.

This layout is automatic for Arcade, Training Lab, online matches, and local matches where the other slots are CPUs or have assigned controllers. Old arrow-based solo settings switch to this layout automatically. For the original P1 bindings, choose **Controls → Solo keyboard → Classic layout**.

### Shared keyboard

| Action | P1 | P2 |
| --- | --- | --- |
| Move | A / D | Left / Right arrows |
| Jump / double jump | W | Up arrow |
| Drop through / fast-fall / crouch | S | Down arrow |
| Normal attack | F | J |
| Special | G | K |
| Shield / dodge | H | L |
| Pick up / use item | R | U |
| Elemental Awakening | Q | O |
| Grab fighter | E | I |

P3 uses **T** for items, **/** for Awakening, and **,** for grab; P4 uses numpad **7**, **0**, and **9**. The **Controls** screen lists all four layouts.

### Gamepads

Stick or D-pad to move and aim; **A** jumps, **X** attacks, **B** uses a special, **LB** shields, **LT** grabs fighters, **Y** picks up/uses items, and **RB** awakens. Press any gamepad button to claim P1 (also the online slot). On the local setup screen, additional players press **Start** to join the next slot or **Back/View** to release it. Keyboards can still be used for unclaimed slots. In menus, **A** confirms and **B** goes back; during local play **Start** pauses. Desktop supports SDL-mapped controllers; browsers use standard Gamepad API mappings. On the web, click the game first to activate audio.

Copy `data/gamepad.example.json` to `data/gamepad.json` to set the deadzone and remap gameplay buttons on desktop. Menu navigation remains on the stick/D-pad and A/B.

Hold **S** or **Down** to pass through thin floating platforms. Let go before reaching a lower platform if you want to land on it. The solid main island cannot be dropped through; Down crouches there when stationary. **Tap Down while descending** to start a fast-fall. Holding Down from the ground or earlier in the jump won't start one. Tap jump for a short hop, hold it for a higher jump, or press again in midair to double-jump.

**Ledge recovery:** Steer toward the exposed edge of the main island when you're below the lip. Once hanging, tap **toward the stage** again to climb, press **Jump** to spring up, or tap **Down** or **away** to drop. The catch is briefly protected, but only one fighter can use each ledge at once, and you can't grab it again without landing. All arenas give you about **190 more world pixels** before a bottom KO. Save your double jump and **Up + Special** for deep returns: recovery specials can buffer during the end of hitstun and gain lift when cast far below the lip. Solid platforms still block approaches from directly underneath.

Tap Attack for a jab. Combine it with a direction for a different attack, tap it while running for a dash attack, or use it in the air for an aerial. Up shares the jump key by default: press it together with Attack for a grounded up attack, or bind a separate `up` key.

### Elemental moves

| Input | Fire — faster, stronger up close | Water — longer reach, higher recovery |
| --- | --- | --- |
| Special alone | **Fireball:** fast, short-range projectile | **Water Orb:** slower projectile that travels much farther |
| Left/Right + Special | **Flame Dash:** lunges and strikes in the chosen direction | **Tidal Whip:** reaches out without moving you forward |
| Up + Special | **Flame Rise:** fast upward boost with a hitbox | **Geyser:** higher boost with more sideways reach |
| Down + Special | **Eruption:** grounded blast followed by two outward flare zones | **Water Barrier:** quick defense; absorbs one shot and briefly stalls an aerial fall |

To recover, hold **Up** and tap **Special** (**W + `.`** on the default solo layout). Also steer toward the stage. You can use the boost once per airtime; landing or respawning restores it. Water Barrier lasts up to **1.8 seconds**, halves incoming melee damage while active, and has a **3.75-second cooldown** from activation. A projectile that hits the barrier consumes it early. A regular shield takes priority over the barrier if both are active.

Hold Shield on the ground to block, or press Shield with a direction for a roll, spot dodge (Down), or directional air dodge. Only one air dodge is available per airtime. Shielding drains the guard meter; hits drain it faster. Release Shield to regenerate it, or risk a shield break that leaves you open.

Press Shield just before a hit to **parry** instead. A parry protects your shield meter and briefly freezes melee attackers. It has a short cooldown; holding Shield gives you a normal block, not repeated parries.

**Grabs beat shield.** Use Grab while grounded and close to a fighter. On a catch, tap a direction for a directional throw or press Attack for a forward throw. Up and down throws favor follow-ups; back and forward throws send opponents sideways. Dodge away from a grab, or press Jump or Grab while being held to escape a slow throw.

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

Each fighter starts with three stocks by default. After the countdown, hits add damage percentage and launch fighters farther at higher percentages. Cross a blast boundary and you lose a stock. The last survivor wins. **Esc** pauses a local match, **F4** opens the menu, and **Enter** rematches from results. **F11** toggles desktop fullscreen. Online play has no manual pause; the host can return everyone to the lobby from results.

The web build starts with debug overlays off on every load. **F2** toggles collision and frame data, and **F3** toggles the FPS counter. You can also toggle them in **Settings**. Desktop still remembers your choices.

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
- Copy `data/controls.example.json` to `data/controls.json` to change key bindings. `solo` overrides the punctuation layout; `player1` through `player4` override the shared layouts (Classic solo uses `player1`). Key names include `"a"`, `"space"`, and `"left"`. Omitted or invalid entries use defaults; global shortcuts are reserved. Use `item` for the pickup binding (`grab` is still accepted for older configs).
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

Some normals are shared and the sprites are temporary. CPUs have fighter-specific spacing and special choices, but can still miss unusual platform routes or fall after a strong knockback. Online positions interpolate between server snapshots without rollback or prediction. Charged attacks and touch controls are not implemented. Not every physical controller model has been tested.

Deploy the updated room server and clients together: the new Grab input and states require the updated online protocol. See [the balance checklist](docs/BALANCE_PLAYTEST.md) for hands-on 1v1 and four-player tests.

See [Ideas for the next update](docs/NEXT_UP.md) for follow-up work.
