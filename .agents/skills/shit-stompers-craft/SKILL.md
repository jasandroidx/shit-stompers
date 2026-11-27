---
name: shit-stompers-craft
description: "SoundCraft 0.20.1 and AniCraft 0.2.1 for Shit Stompers — verified recipes for levelling the voice/sfx clips and building a sprite-sheet idle loop for Crappy, plus the draft-and-ask rule. Load before making any audio or animation asset for this game."
---

# SoundCraft + AniCraft for Shit Stompers

Two ArtCraft apps on this machine are useful to this game. Everything below was run
and verified on 2026-11-27 against the installed binaries; the numbers are observed
output, not documentation.

- `anicraft-cli 0.2.1` at `/usr/bin/anicraft-cli`
- `soundcraft-cli 0.20.1` at `~/.local/bin/soundcraft-cli`
- Both are also reachable through the `artcraft-command-bridge` MCP (tools:
  `artcraft_apps`, `artcraft_commands`, `artcraft_run`, `artcraft_cli`, `artcraft_help`).
  Use the bridge to discover command ids and params (`artcraft_commands {app, ids:[...]}`),
  and the CLI directly for a sequence of steps you already know.

## Rules that outrank everything else

1. **Drafts only.** Jason approves the idea, then approves the finished asset (two yeses).
   Nothing goes into `src/game.html` or `index.html` until both yeses. Work in `drafts/`.
2. **`index.html` is generated.** Assets enter the game by being inlined by
   `build/build.py`; never hand-edit the built file.
3. **One file, no network.** Every asset is base64'd into the page, so bytes are the
   budget. A 1408x128 sheet is +294 KB raw, roughly +392 KB base64; check the payload
   before proposing it (current total ~2,563 KB).
4. **Voice is Jason's voice.** No TTS stands in for it. Missing lines stay missing.
5. **Never claim a pass you did not measure.** Report LUFS / frame counts / pixel alpha.

## AniCraft: a sprite-sheet idle loop (verified end to end)

AniCraft is vector tweening, not art generation and not Live2D. It animates art you
give it. For Crappy that means: cut him out, tween him, export a sheet.

Frames are the classic trap: **CLI flags are 1-based, engine-command params are
0-based.** `--frame 1` and `"frame": 0` are the same frame.

```bash
# 1. cut the character out of the 1600x1600 white-background tile (Python/PIL, draft step)
#    key near-white to alpha, crop to bbox, pad square, resize to 256 -> drafts/.../crappy-cutout.png

# 2. new document
anicraft-cli new --out /tmp/idle.anicraft --width 256 --height 256 --fps 12

# 3. import the PNG at the stage origin (centred if x/y omitted)
anicraft-cli exec /tmp/idle.anicraft file.import \
  "{\"path\":\"$PWD/drafts/anicraft-idle/crappy-cutout.png\",\"x\":0,\"y\":0}" \
  --save /tmp/idle.anicraft

# 4. a motion tween turns the imported bitmap into an animatable symbol.
#    {converted:false, frames:12, motion:0, target:4} is a normal reply.
anicraft-cli exec /tmp/idle.anicraft timeline.create_motion_tween '{"frame":0}' --save /tmp/idle.anicraft

# 5. property keys. element.translate needs a selection and FAILS headless
#    ("nothing is selected") — always drive the tween through motion.set_key.
anicraft-cli exec /tmp/idle.anicraft motion.set_key '{"property":"y","value":0,"frame":0}'   --save /tmp/idle.anicraft
anicraft-cli exec /tmp/idle.anicraft motion.set_key '{"property":"y","value":-7,"frame":6}'  --save /tmp/idle.anicraft
anicraft-cli exec /tmp/idle.anicraft motion.set_key '{"property":"y","value":0,"frame":11}'  --save /tmp/idle.anicraft
anicraft-cli exec /tmp/idle.anicraft motion.set_key '{"property":"scale_y","value":103,"frame":6}' --save /tmp/idle.anicraft

# 6. proof it moves: two renders must differ, first and last must match
anicraft-cli render /tmp/idle.anicraft --out /tmp/f1.png --frame 1
anicraft-cli render /tmp/idle.anicraft --out /tmp/f7.png --frame 7
md5sum /tmp/f1.png /tmp/f7.png      # must differ

# 7. sheet (frame map lands beside it as .json) and a review GIF
anicraft-cli exec /tmp/idle.anicraft file.export_sprite_sheet \
  "{\"path\":\"$PWD/drafts/anicraft-idle/crappy-idle-sheet-128.png\",\"from\":1,\"to\":12,
    \"columns\":12,\"scale\":0.5,\"background\":false}" --save /tmp/idle.anicraft
anicraft-cli gif /tmp/idle.anicraft --out drafts/anicraft-idle/crappy-idle-preview.gif \
  --from 1 --to 12 --overwrite yes
```

Gotchas, all hit for real:

- `background` on `file.export_sprite_sheet` is a **boolean**, not a colour —
  `"#ffffff00"` is rejected with `param 'background' must be true or false`.
- `from:1, to:12` on a 12-frame movie exports **11** frames. That is the right answer
  for a loop (frame 12 duplicates frame 1), so do not "fix" it by asking for 13.
- `scale:0.5` halves both the frame size and the output (256 → 128 px frames,
  2816 → 1408 px wide).
- `element.translate` / any selection-driven command needs a selection; `edit.select_all`
  exists, but `motion.set_key` is the reliable headless route.
- AniCraft has no GUI automation API. Never drive the GUI blind; `--screenshot`
  delegates to the GUI binary, so it is not a headless check.
- Verify: alpha channel is `0..255` (`Image.getchannel('A').getextrema()`), sheet width is
  frames × frame width, and the first/last renders hash the same.

**Wiring a sheet into the game** (only after the second yes): the hero strip already
does this — `background-image` plus `animation: … steps(N)` walking `background-position-x`
to `-100% + one frame`. An 11-frame 128 px sheet is `steps(10)` and an end position of
`-90.9%`, matching the existing `-97.5%` trick for the 40-frame superhero strip.

## SoundCraft: what it can and cannot do here (verified)

Works headless:

```bash
soundcraft-cli info file.mp3                       # channels, frames, sample_rate, seconds
soundcraft-cli convert in.mp3 out.wav --rate 44100 --bit-depth 16 --normalize
soundcraft-cli run --demo --bounce /tmp/demo.wav   # bounced 55.9 s, LUFS -19.37, peak -4.35
```

### `enabled: false` does NOT mean unusable — it is a menu-exposure flag

219 of the 483 registry commands report `enabled: false` on 0.20.1, including `edit.undo`,
`mix.insert`, `mix.insert_param`, `mix.insert_params` and `clip.gain`. **They still run.**
Verified on a demo session:

```text
soundcraft-cli run --demo --cmd 'mix.insert={"plugin":"gain"}'        -> {"plugin":"gain","slot":2,"track":3}
soundcraft-cli run --demo --cmd 'file.bounce_stems={"dir":"/tmp/stems"}' -> 7 stems written
soundcraft-cli run --demo --cmd 'edit.undo'                            -> error: nothing to undo  (context, not capability)
```

The flag tracks whether the command appears in the GUI's menus; it is not a gate. Never
tell Jason a SoundCraft command is impossible because of it — run it and see.

### Gain by plugin (works, with two traps)

```bash
soundcraft-cli run \
  --cmd "file.import_audio={\"path\":\"$PWD/audio/clip.mp3\",\"new_tracks\":true}" \
  --cmd 'mix.insert={"track":2,"slot":0,"plugin":"gain","params":{"gain":2.6}}' \
  --cmd 'file.bounce_mix={"path":"/tmp/out.wav","format":"wav"}'
```

- `mix.insert` needs an explicit `track` (or a selection — it fails with *nothing is
  selected* otherwise). The imported clip reports its track: `file.import_audio` returns
  `{"imported":[{"clip":3,"track":2,...}]}`.
- The gain plugin's parameter is **`gain`** (dB), not `gain_db`/`db`/`level_db`.
  `engine.plugins` prints every built-in plugin with its full parameter schema — use it
  instead of guessing (`mix.insert_params` only tells you *that* a name is wrong).
- The bounce is always **stereo**, and a mono import sits centred at **-3 dB** per channel,
  so a bounce measured as a file reads 3 dB above what one channel carries. A mono export
  (`-ac 1`) of that bounce reads the per-channel figure. Budget for that before comparing
  numbers.
- `file.bounce_mix` accepts `fold_down` with exactly one value, `"stereo"` — there is no
  mono bounce. Fold down at encode instead.
- The `maximizer` insert pins peaks about 3 dB below its `ceiling` (post-pan), so using it
  to "just catch peaks" silently costs loudness. A correction loop against it diverges.
- A `compressor` insert with the default **knee of 6 dB** starts compressing 6 dB early;
  set `knee: 0` when you want it transparent below the threshold.

### What that leaves

For **short mono voice clips**, gain in SoundCraft and finish the ceiling at encode. What
produced `drafts/soundcraft-voice/` is: measure the source, apply `volume=<gain>dB` with an
`alimiter` at 0.891, encode mono 96k mp3. SoundCraft is still the right tool for a real
mix — `run --bounce` returned a 55.9 s mix with `lufs` and `true_peak_db` in the receipt.

### The voice levelling pass (what shipped)

This is the pass that actually works, and it is what produced `drafts/soundcraft-voice/`.
Target -16 LUFS, true peak ≤ -1 dB, mono 44.1 kHz 96 kbps mp3.

```bash
for f in audio/poop-*.mp3; do
  I=$(ffmpeg -hide_banner -nostats -i "$f" -af ebur128=framelog=quiet -f null - 2>&1 \
      | awk '/Integrated loudness/{g=1} g&&/I:/{print $2; exit}')
  G=$(awk -v i="$I" 'BEGIN{printf "%.2f", -16.0 - i}')
  ffmpeg -hide_banner -loglevel error -y -i "$f" \
    -af "volume=${G}dB,alimiter=limit=0.891:level=false" \
    -ac 1 -ar 44100 -codec:a libmp3lame -b:a 96k "out/$(basename "$f")"
done
```

Measured result: 18 voice clips went from a **7.2 LU spread (-11.4 … -18.6)** to
**0.4 LU (-16.4 … -16.8)**, every peak ≤ -1.2 dBFS. Do **not** use single-pass
`loudnorm=I=-16` on these: clips under ~3 s come back with a 4.2 LU spread
(-15.9 … -20.1), because it has no time to gather its statistics. Measure, then apply
a fixed gain — that is the reliable short-clip recipe.

SoundCraft's `info` is still the right way to confirm what came out
(`channels:1, sample_rate:44100, format:Mp3`). Bounce writes wav/aiff/flac only — mp3
needs ffmpeg.

**Every voice clip in `audio/` is 24 kHz mono, not 44.1 kHz.** SoundCraft mis-decodes one
of them (`poop-hurry.mp3` reports as 8 kHz / 0.192 s and is refused with *no decodable
packets*); handing it a decoded 44.1 kHz wav first works. Check the rate with `ffprobe`
before blaming the tool.

## Resulting artefacts

- `drafts/anicraft-idle/` — cutout, `.anicraft` project, 256 px and 128 px sheets with
  JSON frame maps, review GIF, stills.
- `drafts/soundcraft-voice/` — 18 levelled clips and `loudness.md` (the measured table).

Both are drafts. Nothing here is wired into the game.
