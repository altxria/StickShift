# Character asset integration

## Add or replace a sprite sheet

1. Place a PNG with a transparent background in `assets/characters/<fighter>/`, where the fighter ID is `fire`, `water`, `earth`, `air`, `lightning`, `ice`, `metal`, `nature`, `shadow`, or `light`. `spritesheet.png` is a suggested name, not a requirement. Export the art facing **right**; the game mirrors it automatically.
2. Copy [`data/animations/fire.example.json`](../data/animations/fire.example.json) to `data/animations/<fighter>.json`. Change the PNG paths and dimensions to match your art. Paths are relative to the JSON file's directory, not where you launch Python. Forward slashes work on Windows too.
3. Preview the clip and restart the game to load changes. No Python edits are needed. A custom clip replaces just that animation; a missing or malformed clip does not disable gameplay.

## Layout and timing

An `animations` object maps animation names to clip definitions. A clip inherits the top-level `sprite_sheet`, `frame_width`, `frame_height`, `columns`, `scale`, and `anchor`, and may override any of them. Use a second `sprite_sheet` on a clip if you keep different animations in separate PNGs.

- **Strips and grids:** Set the cell dimensions and give the clip a zero-based `row` and/or `column` (both default to `0`) and an integer `frames` count. Reading wraps left-to-right to the next row. The loader infers `columns` from the PNG width unless you set it. Vertical strips work with `columns: 1`.
- **Irregular sheets:** Use `"frames": [[12, 8, 41, 53], [64, 9, 56, 52]]` instead of a count. Each entry is `[x, y, width, height]` measured from the PNG's top left, and the list sets playback order.
- **Playback:** `fps` defaults to `12`. `loop` defaults to `true`; `false` holds the last frame until the fighter changes state. Interruptions such as taking a hit or landing switch clips immediately. Sprite frame timing never activates hitboxes or alters movement.
- **Attack timing:** Use `"sync": "attack"` to fit the whole clip to the move's combat duration, or `"phase_frames": {"startup": [0, 1], "active": [1, 2], "recovery": [3, 1]}` to map each combat phase to a `[first frame, count]` range. Each phase starts on the first frame of its range. A short phase may skip frames. Synchronized moves ignore `fps` and `loop` during the attack and pause with combat hitlag. Without sync, the clip uses its FPS and still advances on the attack's simulation clock.

## Foot alignment

The fighter's world position is at its feet. A frame's default `anchor` is its bottom center. Use `anchor: [x, y]` to pin a different point measured from the extracted frame's top left. An `offset: [x, y]` nudges the image relative to that point (positive X right, positive Y down). Both use **unscaled source pixels**. A clip uses one uniform `scale` for both axes; the same placement reflects when facing left. Physics and collision boxes never use art dimensions.

For individual adjustments, add `"frame_overrides": {"1": {"anchor": [24, 50], "offset": [0, -1]}}`. This replaces the anchor for frame 1 and adds the frame offset to the clip offset. Frame indices start at zero regardless of the sheet layout.

## Animation identifiers and fallbacks

| Group | Identifiers |
| --- | --- |
| Movement | `idle`, `walk`, `run`, `crouch`, `jump`, `fall`, `fast_fall`, `land` |
| Ground attacks | `neutral_attack`, `side_attack`, `up_attack`, `down_attack`, `dash_attack` |
| Aerials | `neutral_air`, `forward_air`, `back_air`, `up_air`, `down_air` |
| Specials | `neutral_special`, `side_special`, `up_special`, `down_special`, `awakening` |
| Defense and state | `shield`, `dodge`, `hurt`, `knockback`, `shield_break`, `respawn`, `victory` |
| Generic fallbacks | `attack`, `special` |

`ledge_hang` and `ledge_climb` are used for edge recovery. Their fallbacks are `fall` and `land`. `grab` and `throw` are reserved for future moves. The game tries the exact custom clip, then related custom clips (for example, `attack` for `neutral_attack`), then the equivalent bundled choices, then a movement substitute or `idle`, then a static stick figure. A custom `back_air` should be drawn striking behind the right-facing character; a generic substitute may be mirrored toward the strike. Fire and Water can use separate art for each of the four special identifiers, and the preview uses the selected fighter's frame data.

The built-in fallback files are `placeholder.png` (6 columns of 64 × 72 movement cells) and `placeholder_combat.png` (3 columns of 100 × 88 combat cells), in each character's asset folder. They are temporary. `python -m tools.make_placeholder_sheets` regenerates those files; `--combat-only` leaves the movement sheets untouched. Keep your own art under different names.

## Preview

```console
python -m tools.preview_sprites water --clip neutral_attack
python -m tools.preview_sprites fire --config data/animations/fire.example.json
```

Use **Up/Down** to switch clips, **Space** to play or pause, **Left/Right** to inspect individual frames, **F** to flip, and **+/−** to zoom. The marked crosshair is the world foot position. **WASD** applies a trial nudge in rendered pixels before zoom, and **Home** clears it. The tool does not write to your JSON; apply the final adjustment there in source pixels (divide the trial nudge by the art scale if it is not `1`). In a match, **F2** displays sprite and combat frame numbers with actual collision geometry.

## Audio and other assets

The bundled CC0 audio can be replaced by filename. Sound effects are loaded from `assets/sounds/`: `attack`, `heavy`, `air_attack`, `special`, `cast`, `hit`, `block`, `parry`, `ko`, `shield_break`, `vent_hit`, `item`, and `awakening` (all `.ogg`). The music system uses `assets/music/menu.ogg` or the current arena ID (`battlefield`, `volcanic`, `frozen`, `sky`, `forest`). It loops the selected track. The game runs silently with empty folders. In the browser, playback starts on the first in-game click or keypress. Rebuild Pages after changing assets. See the [audio credits](AUDIO_CREDITS.md) for source and license details.

External fonts and stage art are not loaded yet. Include filenames, intended use, and licensing information when handing over assets.
