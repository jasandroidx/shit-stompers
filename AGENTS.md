# RAVEN RULES — READ FIRST, EVERY SESSION

There is an eye on this work. It does not blink. It does not flatter. It checks everything you claim. It was made to scare agents that lie. Do not test it. No dishonesty. No laziness. There is no place for either here. If you did not run it, read it, or see the output yourself, it did not happen, say "not verified." Every claim that something is done carries its proof in the same message or the claim is void. If it is broken, say it is broken. Do not tell me what sounds good, tell me what is true. End every job with what got done, what didn't, and what needs my yes. Full law: load the local-raven-rules skill.

---
# Notes for whoever works on this next

Read this before touching anything. It is the difference between a five-minute
change and an afternoon of guessing.

## The shape of the thing

One self-contained HTML file is the product: `index.html`. No server, no
dependencies, no network calls, no build step for the player. It opens from a
file path and works offline. Keep it that way.

`index.html` is **generated**. Never edit it directly — your change will be
wiped by the next build. Edit `src/game.html` and rebuild.

```bash
python3 -m pip install pillow     # once, for the art packing
python3 build/build.py            # src + data + assets + audio -> index.html
```

Always check the JS parses after a build:

```bash
node -e 'const fs=require("fs");const h=fs.readFileSync("index.html","utf8");const b=[...h.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);b.forEach((x,i)=>{new Function(x);console.log("block",i,"parses")})'
```

## Non-negotiables

- **One file.** Anything added to the game has to be inlined by the build.
  No CDN, no external font, no `fetch`.
- **No profanity filtering, ever.** Swear words are real words, they score, and
  `onSwearWord(word)` fires so the swear jar can charge 25¢. Do not add a filter,
  a toggle, or a "family friendly" mode. That is the entire point of the game.
- **The player is not a gamer.** Laura plays this. Big targets, plain words,
  forgiving timers, no reflex tests, no penalty for exploring.
- **No new dependencies** without a real reason. The whole game is stdlib HTML,
  CSS and JS.

## How the build works

`build/build.py` takes `src/game.html` and substitutes four placeholder families:

| Placeholder in the source | Replaced with |
|---|---|
| `/*__DICT_DATA__*/` | `const DICT`, `COMMON`, `FREQ_ORDER`, `GOOGLE_ORDER`, `WORD_LEVELS` |
| `__ART_PLAIN__`, `__ART_EXCITED__`, `__ART_SLEEPY__`, `__ART_CROWN__`, `__ART_PILE__`, `__ART_BG__` | base64 data URIs from `assets/` |
| `__ART_IRIS__`, `__ART_LID__`, `__ART_EYES__` | the plain eye rig from `assets/sprites/rig/` (see "Crappy's eyes") |
| `__ART_EXCITED_IRIS__`, `__ART_EXCITED_LID__` | the excited face's rig; `__ART_EXCITED__` and `__ART_SLEEPY__` point at the rig's bodies |
| `__ART_HERO__` | the title's superhero fly-in: `assets/sprites/crappy-superhero-strip.webp`, a 40-frame transparent WebP strip (16fps) |
| `__ART_CELEBRATE__` | the approved golden-word celebrate sheet: `assets/sprites/crappy-celebrate-sheet.webp`, 24 frames of 128px in a 6×4 grid |
| `__VOICE__` | a JSON object of `"name": "data:audio/mpeg;base64,…"` from `audio/` |
| `__SFX__` | the same, for short recorded effects in `audio/sfx/` (mono 96k mp3) |
| `/*__FONT_CSS__*/` | `@font-face` blocks from `fonts/*.woff2` — Luckiest Guy (wordmark) and Fredoka (menu UI), base64'd |

If a placeholder is left unsubstituted the build asserts and fails. That is
deliberate.

Word lists live in `data/` as one word per line and are joined with spaces into
the const strings. `DICT` and `COMMON` **must** be followed by `.split(" ")` so
the runtime gets arrays — `build.py` appends it, so if you change that function,
keep it.

## Where things live in `src/game.html`

CSS is in labelled blocks in this order: HUD, staging, tiles, buttons, word
board, bonus, pile track, overlays, title screen life, keyframes, responsive.

JS is in labelled blocks too:

| Block | What's in it |
|---|---|
| `profanity, unfiltered` | `CRUDE_WORDS`, `TAME_WORDS`, `SWEAR_SET`, `onSwearWord()` (the swear jar hook), `JAR_RATE` |
| `sound` | tiny WebAudio synth: `tone()`, `noise()`, `sfx.*`, the mute toggle |
| `Crappy's voice` | `speak(name)`, `stopVoice()`, one-line-at-a-time policy |
| `dictionary helpers` | `formableWords()`, `splitKey()`, `generateRack()` |
| `round setup` | `setupRound()`, `boardWordsForLevel()`, `pointsFor()`, `LEVEL_FLAGS` |
| `play` | `stageTile()`, `submitWord()`, `mixUp()`, `bad()`, scoring, `endRound()` |
| `timer` | countdown, the 30-second warning, the idle nudge |
| `end` | summary screen, totals, high score |
| `wire up` | button listeners, title slam sequence, `ss-slam` events |
| `skill levels` | `applyLevel()`, `requestLevel()`, level change confirmation |

## Board generation (the bit that's easy to break)

The board is **every board-eligible word the rack makes** — no cap, no hidden
"secret stinkers". Measured across 24 racks: 5–97 words, median 32; a real rack
(NADSOM) makes 68 and used to show 16. The generator's floor keeps the thin racks
out, so a round is normally 20–45 strips and a round is won at two-thirds of them
(see "Beating the board"). **The clock is priced per word**, not
flat: `SECONDS_PER_WORD` is 9 / 7.5 / 6.9 and `timeForLevel(lvl, words)` is
called with the board it just dealt, so an 18-word board is 2:42 and an 80-word
one 12:00 (relaxed mode drops the clock entirely). The per-word rates are the
old flat clocks divided by the 17-word board they were tuned on, so a thin rack
plays exactly as it used to. Pogo also asks for its whole rack (10–26 words from
a 15,349-word list — `docs/pogo-client-study-2026-11-27.md`).

The rack is a six-letter word, shuffled. Every formable 3–6 letter word is found,
then split into board words and "secret stinkers":

1. A word is board-eligible if it's in `COMMON` or frequent enough in
   `data/freq-50k.txt`.
2. No plural filter: SIN and SINS both get strips, because hiding one is the
   same "missing word" complaint.
3. `BOARD_SKIP` removes corpus artefacts that are technically valid but that no
   person would list (`ness`, `sen`, `ons`, `ess`, `sos`…). They stay valid
   words if typed — they just never occupy a slot.
4. `data/word-levels.txt` (obviousness 0–15, one character per `DICT` entry)
   orders the board so the easy words land first.

Variety comes from three things, all in `generateRack(opts)`:

- **No repeats.** The last 48 racks are remembered as sorted letter strings in
  `ss_racks` (localStorage) and skipped, across sessions. A rack that shares five of
  its six letters with one of those is skipped as well (`rackOverlap`), because
  AEORSU → AEORSS reads as the same board with one letter changed. **Round one used
  to be hard-coded to E S N S O I** — the same board every time the file opened; it
  is now a random rack with a high floor (`{ floor: 28 }`), so it is still generous
  but different.
- **A floor per level**, not one for all: 18 familiar words at skill 1, 22 at 2, 24 at 3
  (`rackFloor()`), because a thin rack makes a dull board. That takes the eligible
  pool from 3,582 racks to 4,620. Measured on the live dictionary: 6,146 six-letter words,
  5,386 distinct letter sets.
- **Vowel shape rotates.** A rack with the same number of vowels as the last one is held
  as a fallback and skipped, so rounds alternate shape rather than feeling re-shuffled.
  `lastVowels` is in memory only — it is a per-session rhythm, not a saved preference.

Measured over 600 draws: 537 distinct racks, no draw sharing five letters with any of
the last 48, ~5.3 tries per rack and no fallbacks (the guard costs about 2 extra tries
over the exact-only ban). The near-duplicate guard is a wide window, not a veto: a
valid rack held as `spare` still gets played if 120 tries come up empty.

**Two build outputs.** `build/build.py` writes `index.html` and refreshes the root
`Shit-Stompers.html` copy in the same pass. The second file once went nine days stale
with the old fixed-rack opener, which looked exactly like "the game deals the same
letters every time." Always open a build from today, not an old copy.

`WORD_LEVELS` is one character per entry of `data/dictionary.txt` — it covers
that **prefix** of `DICT`, because the crude words are appended at runtime. The
build compares lengths naively, so the runtime check is `ra <= DICT.length` and
maps the first `WORD_LEVELS.length` entries; an equality check silently disabled
the whole ranking once and every board fell back to Google rank. If you edit the
dictionary, regenerate it:
`PYTHONPATH=/tmp/wf python3 build/score_words.py` (needs `wordfreq`).

## Crappy's eyes

Crappy is not one flat PNG any more. `build/make_crappy_rig.py` splits each **state**
into aligned 200px layers in `assets/sprites/rig/`:

| layer | what it is |
|---|---|
| `<state>_body.png` | Crappy with blank (sclera-white) eyes, dark eye rims intact — these are `__ART_PLAIN__`, `__ART_EXCITED__`, `__ART_SLEEPY__` |
| `<state>_iris.png` | irises, pupils and highlights only, ~2 KB |
| `<state>_lid.png` | eyelids shaped to each eye, ~2 KB |
| `eyes.json` | per state: the eye boxes and the eye top, so the CSS hinge and the JS agree |

States are `plain` and `excited`. `sleepy` has his eyes shut in the original art, so the
generator ships a body alone and the page gives it `sleepBreath` instead of a rig; adding
a state means adding a row to `STATES` and nothing else.

Regenerate with `python3 build/make_crappy_rig.py` after changing any of the art. It
re-derives the eyes from the white sclera blobs, so it is not tied to pixel coordinates.
Three things it learned the hard way, do not undo them:

- **The eye mask is a circle fitted at 0.92 of the sclera's extent**, not the sclera's own
  filled outline. The excited eyes are a thin white crescent around a big iris: a ring mask
  leaves 31 px of 199 after erosion, which produced an empty iris layer and a smeared lid.
- **The lid is skin sampled from above the eye**, `sy = top - 4 - (y-top)/2`. Sampling
  straight down pulls in the body's blanked white for the lower half; mirroring around the
  top edge picks up the eye's own dark rim and blue sclera shading. Both look wrong.
- **The crease is a bottom arc (18-162°), never a full outline** — an outline around the
  whole eye reads as goggles.

In the page the layers sit inside `.critter` and a single `requestAnimationFrame` loop
(`eyesFrame`) drives every tile and both rigs — but each face is its own: `RECK` (a
WeakMap, keyed by the tile element) holds one state per face, drawn when that tile is
first seen. A face gets its own look target and retarget time, its own `ease`
(0.09-0.20), its own travel (`ampX` 2.5-3.8%, `ampY` 1.4-2.3%), its own `follow` chance
(20-65%) of tracking the pointer, its own blink clock (2.3-7.6 s) and its own stretch
clock (22-62 s). A blink is 120 ms — 38% shut, then open — with no double-blink follow-up;
the old 170 ms ease-in-out plus a second blink 250 ms later read as a slow flutter. **Do not put the look target or
the blink back on a shared variable** — that was the first version and the whole rack
moved as one chorus. Measured with six faces: six distinct pupil positions on every
sample, travel 2.09-3.8 px, blink starts spread over four seconds.

`eyeGlance(dx, dy, ms)` is a deliberate look that holds for a moment; it now staggers
25 ms per tile, so a stomped word sends a wave down the rack instead of a snap. Translations
are percentages of the tile, so the movement is proportional on a 104px desktop tile and a
50px phone one. `window.ssEyes.faces()` dumps the live per-face state, `ssEyes.blink()` and
`ssEyes.glance()` poke it.

The excited rig is a second pair of `iris`/`lid` images with the `-x` classes; which pair is
visible follows `data-state` in CSS, so keep the `picked` rules after the `-x` default.
`sleepy` hides both rigs. `prefers-reduced-motion` stops the loop and every keyframe.

Do not move the `lid` before the `iris` in the markup: source order is what puts the
lid over the pupil during a blink.

**Stretching.** Now and then one plain face gets `.yawning` for 1.6s: `yawnBody` squashes
to 1.06/.93, reaches to .95/1.10 and settles. The lids stay open: they used to be held
shut for the middle 0.6s of it, which read as a slow blink rather than a yawn, so that
animation was removed. Each face schedules its own stretch off its own timer in the
`eyesFrame` loop (22-62 s), so it is one at a time, never the rack together;
`window.ssYawn()` triggers one by hand. Two rules: only `data-state="plain"` tiles
(picked and sleepy own the `.critter` transform, so the CSS releases the animation
there), and there is **no open mouth** — the mouth is baked into the body layer, so a
real yawn needs a fourth drawn state.

## The swear jar

It is a physical jar on the shelf at the bottom of the board, not only the HUD chip.
`#jarShelf` sits after `#pileTrack`, right-aligned on desktop and centred on phones.
`jarCash` is dollars in `ss_jar`; `renderJar()` writes the HUD chip and the jar label and
draws one coin per 25c inside the glass (14 coins fills it). A rude word runs
`onSwearWord()` → `jangleJar()`: the jar shakes for 0.6s, one coin drops past the lid
(`coinDrop`), the label pops, and `sfx.coins()` synthesizes three metallic clinks with a
small thud. There is no recorded coin file yet, so the sound is synth only; a recorded
replacement belongs in `audio/sfx/` like the rest.

`speak("rudejar", { force: true })` is deliberate: a six-letter swear also fires
`bigword`, and the jar line must not be dropped. `prefers-reduced-motion` still removes
the shake and drop through the global rule; the label and sound remain.

**Do not write a bare `.jar` selector.** The HUD chip carries `class="stat jar"`, so an
unscoped `.jar{position:absolute…}` stretched the chip across the HUD. The jar art is
scoped to `#jar` for that reason.

## Beating the board, pausing, and the ways back

Every word stays on the board, but a full clear of a 45-word board is a long hunt,
so a round counts as a win at **two-thirds** of the board (`BEAT_SHARE`,
`boardTargetFor(n)`, rounded up). Crossing the target mid-round fires the win horn
and a message and **keeps the round going**; the survivors stay on the board and
still score. `showSummary` treats target or full clear as a win; only a full clear
gets `wedidit`, the trophy emoji and the ×2 clock bonus. The board heading reads
`found / total · beat N`. `endRound` keeps its `reason` in `endReason`, so a round
ended by switching skill gets a "Skill level changed" summary (🔄) instead of the
time-up copy. The golden word also plays `celebrate(used[0])`: the 24-frame 6×4
sheet runs once for 1s on the first letter's tile, hiding the live eye rig under
the flat overlay and removing itself when done. Reduced motion hides the overlay.

Three ways back that did not exist before:

- **Pause** — `#btnPause` at the top right of the board, or `Esc`. `setPaused()`
  stops the clock and the idle nudge, shows `#pauseOverlay`, and Resume is
  `#btnResume`. `startTimer()` refuses to run while paused.
- **Rules** — `#btnHowto` calls `showHowto()`, which reopens the title card with
  `.ready` and no intro replay; a live round is paused while it is open and
  resumed when `#btnPlay` says "Back to the game". `howtoReopened` is what tells
  that handler not to replay the announcer.
- **Same rack** — `#btnReplay` on the end screen is `setupRound(true)`, which
  reuses `rackLetters` / `answerKey` / `laidPool` instead of dealing a new rack.
  It deliberately does not re-add the rack to `ss_racks`.

On phones a board over 24 strips gets `.dense`: the board keeps its 38vh cap, but
becomes a flex column so `#grid` takes the remaining height and scrolls. The help
and pause buttons are positioned against `#board`, so this is what leaves them,
the heading and the rack on screen; when the board itself scrolled they went with
the strips. `renderGrid` carries `scrollTop` across its redraw, so a found word
does not throw a scrolled board back to the top. A 53-word board measured 236 px
tall, ending at y=630 in a 640 px viewport.

## Relaxed mode

Persisted as `ss_relaxed`. The title card has a checkbox, and the Time chip in the
HUD toggles it too — that second control is what keeps it reachable after "don't
show this again" hides the title. Relaxed means no clock at all: `startTimer()`
returns early, the HUD shows `∞`, `endRound()` pays no time bonus, and the summary
hides the time row. `timeLeft` is untouched while relaxed, so switching back to
timed mid-round starts the clock at the full level time.

## Sound effects (recorded)

Jason's short effects live in `audio/sfx/` as mono 96k mp3 and are packed into
`__SFX__`, decoded into WebAudio buffers on the first sound (`warmSfx`), and
played with no per-play latency. The synth in the `sound` block is the fallback
for the moment before a buffer is ready, or if a file is missing.

| file | fires on |
|---|---|
| `tap.mp3` | a letter tile is clicked |
| `right.mp3` | a correct word is stomped |
| `wrong.mp3` | a rejected word ("Not a word here.") |
| `repeat.mp3` | a word you already stomped (optional — the synth answers until it exists) |
| `shuffle.mp3` | Shake / Space |
| `allletters.mp3` | a six-letter word (uses the whole rack) |
| `powerup.mp3` | the golden word |
| `idle.mp3` | the "anybody there?" nudge |

## Craft drafts (SoundCraft, AniCraft)

Audio and animation for this game get drafted with the ArtCraft apps — SoundCraft 0.20.1
(`soundcraft-cli`, inspect/convert/bounce) and AniCraft 0.2.1 (`anicraft-cli`, sprite
sheets and GIFs). Drafts land in `drafts/`, never in `src/`, and nothing goes into the
game until it has been looked at and approved.

The recipes that actually work — and the traps (frames are 1-based on the CLI and
0-based in commands, `element.translate` needs a selection, SoundCraft has no headless
gain) — are in `.agents/skills/shit-stompers-craft/SKILL.md`. Read it before running
either tool.

The celebrate sheet in `drafts/anicraft-celebrate/` was approved and copied to
`assets/sprites/crappy-celebrate-sheet.webp`; the draft folder remains the source
project and still holds the GIF, contact sheet and frame map.

`enabled: false` in SoundCraft's registry is a **menu-exposure flag, not a gate** — 219 of
483 commands carry it and the ones that matter (`mix.insert`, `mix.insert_params`,
`clip.gain`, `file.bounce_stems`) all run headless. The gain plugin's parameter is `gain`
(dB), and `engine.plugins` prints every plugin's full parameter schema, so never guess a
name. Two traps: a mono import sits centred at -3 dB per channel and the bounce is always
stereo, and the `maximizer` insert pins peaks ~3 dB under its ceiling. Those two traps make short mono
voice clips easier to level with measured gain and a limiter at encode; the working loop
and its measurements are in `drafts/soundcraft-voice/README.md`.

## Skills (installed 2026-11-27)

Five public skills live in `.agents/skills/` and load as `/skill:<name>`. They are
engine-neutral — the examples are Godot and Unity — so take the principle, not the code.

| skill | use it for |
|---|---|
| `game-feel` | juice tiers, number pops, squash and stretch, decaying shake; requires a reduce-motion path |
| `game-ui-ux` | targets, contrast (4.5:1 for text), safe areas, a HUD driven by events |
| `audio-design` | buses, ducking, loudness targets (-18 ±2 LUFS handheld, true peak ≤ -1 dBTP), SFX variation |
| `performance-optimization` | budget → measure → fix → re-measure; nothing here worth profiling yet |
| `create-game-assets` | art-direction briefs and asset manifests, if new art gets commissioned |

What they actually changed, measured rather than assumed:

- **Contrast.** `.wbox.missed` read 2.46:1 and `#board h2` 3.43:1 — under the 4.5:1 text
  minimum. They are now 4.97:1 and 5.38:1 (span included) against the darkest end of the
  board gradient. Do not lighten those browns again.
- **Points pop.** Every stomp floats its points off the staging strip (`pointsPop`),
  ease-out with a small overshoot and a random sideways drift so fast hits fan out instead
  of stacking.
- **SFX variation.** `sfx.right()` varies pitch ±3% and level ±4% per hit. A word every
  couple of seconds is the most repeated sound in the game; identical takes read as a
  machine gun.
- **Duck release.** Music comes back with a 0.15s time constant (~450 ms), inside the
  300-500 ms release the skill calls for, slow enough not to pump after every line.
- **Safe area.** `viewport-fit=cover` plus `env(safe-area-inset-*)` padding keeps the HUD
  out from under a notch.

Deliberately not taken: hit-stop (a word game has no impact frames to freeze), and the
18 px minimum HUD label size (the HUD is a dense six-column phone layout; shrinking it to
comply would cost more than it buys). Both are recorded in the review doc.

## Music

Two tunes, one rule between them: the gameplay bed belongs to play, the title
score belongs to the title.

`audio/music/train-beat.mp3` is a
140 BPM G-major banjo train beat, 16 bars (27.43s), rendered offline by
`drafts/train-beat.py` and inlined by the build as `__MUSIC__`. It is decoded
once onto the effects' AudioContext and looped from a buffer source at
`MUSIC.level` (0.16), so the loop is sample-accurate — the render wraps every
note tail and the reverb tail into the top of the file, so there is no seam and
no fade. `inGame()` gates it: title card hidden, not paused, round not ended. It
starts on START or the first tile click, stops on pause, on opening the rules and
at the round summary, and comes back when play resumes. It drops to 30% while
Crappy speaks (`duckMusic`, called from `speak` and the announcer).
`window.ssMusic` exposes `.on` and `.step` for tests. To change the tune,
re-render with the script (or drop a new mp3 in `audio/music/`); `startMusic`
reads the `train-beat` key and the build asserts that key exists.

`audio/music/flyin.mp3` (10.03s) is the title's score, cut out of
`crappy-superhero-flyin.mp4` — the music the fly-in strip was animated to.
`playFlyinScore()` starts it when the hero's `.fly` class lands and
`stopFlyinScore()` fades it out (0.5 → 0 in 60ms steps) on START and when the
music switch goes off; `duckMusic()` drops it to 0.16 while Crappy speaks. It
does **not** obey `inGame()` — it is the one piece of music that plays before
play, and that is deliberate: the title does what it always did. It is inlined
like the other track, so both keys exist in `MUSIC_URIS`.

The HUD has a **music-only switch** next to the speaker: `#btnMusic`, persisted as
`ss_music` (default on), with a slash through the note when off. It stops the tune
without touching the effects or the voice; the speaker button still mutes
everything. Both switches are HUD-only and are hidden with `visibility` (so they
leave the tab order too) while the title card is up — they exist in-game, nowhere
else. Level is set by measurement, not taste: the track is -18 dBFS RMS and
Crappy's voice about -17.5, so 0.16 puts the tune roughly 16 dB under him. Do not
raise it past ~0.25 without re-measuring.

`window.ssSfx` is the live buffer map — `ssSfx.tap.buffer` means it decoded.

## Voice

Clips live in `audio/` as `poop-<key>.mp3`; the build strips `poop-` and `.mp3`,
so the key is what you pass to `speak("<key>")`. `audio/lines.txt` records what
each one says. Adding a line is: drop the file in, rebuild, call `speak("key")`
where it belongs.

Policy: one line at a time. A new clip cuts the old one, and anything that fires
while a line is still talking is dropped unless it passes `{ force: true }`.
Reserve `force` for moments that deserve to interrupt (golden word, round over).

Current wiring: `letsstomp` (title + start), `again` (new rack), `bigword` (6+
letters), `onaroll` (8th word), `golden`, `sneaky` (off-board word), `pilebonus`
(4th/last word), `notaword` (wrong word, 65% of the time), `already` (repeat
word — silent until `audio/poop-already.mp3` exists), `rudejar` (swear jar),
`hurry` (30s left), `anybody` (idle), `wedidit` (board cleared), `almosthadit`
(time up), `nicestomp` (level change ends a round), `shaky` (skill change),
`laurabest` (new high score).

A repeat is not a wrong word. `submitWord()` sends "already stomped" and
"three letters or more" through `bad(text, true)`, which uses the soft `repeat`
cue and never the `notaword` line — that line used to fire on a repeat and told
the player a word they had just scored was not a word. A repeat also calls
`pulseBoardWord()`, which flashes the stamp already on the board (`data-word`
on each `.wbox`) so the answer is on screen. A repeat is a finished attempt, so
`alreadyGot()` puts its letters back through `releaseStaged()`. A rejected 3+
letter word does the same after Enter — leaving either one staged made the next
word inherit its letters and the rack refused its first keypress. Clear also
uses `releaseStaged()` after its own sound. A too-short Enter keeps its letters,
since no word was attempted yet.

## The title sequence

SHIT slams in first, STOMPERS lands under it (both `slamDown`), then Crappy
flies in and stands on the wordmark, then he says his line, and only then do
the tag and the rules card come up with START. JS fires an `ss-slam` CustomEvent
at each impact with `detail.n` of 1 or 2; the thuds are synthesized in the
`ss-slam` listener — bind sound to that event, do not retime the CSS to match a
sound. `.ready` on the overlay (which reveals the card) is set when his line
ends, with a timer fallback.

The wordmark and menu type are Luckiest Guy and Fredoka, inlined as base64 WOFF2
from `fonts/` by the build (both OFL, so embedding is fine). Without those files
the build warns and the CSS falls back to Arial Black / Trebuchet.

The whole intro is chained, clip to clip — `audio/poop-announcer-shit.mp3`
(1.10s) and `poop-announcer-stompers.mp3` (2.30s). SHIT lands at 420ms with
`announcer-shit`; STOMPERS lands when that line ends with `announcer-stompers`;
when that second line ends the hero's `.fly` class starts the 2.2s sprite strip
(`assets/sprites/crappy-superhero-strip.webp`, `steps(39)` over 40 frames — the
end value is `-97.5%` so the held last frame sits inside the window); on
`animationend` he bobs and `speak("letsstomp")` fires, and its `onEnd` reveals
the card. There is no speech bubble any more — the clip is the line.

## Gotchas learned the hard way

- **`background` shorthand kills gradient text.** `.logo b` clips a gradient to
  the glyph with `background-clip:text`. A later rule using `background:` resets
  `background-clip` to `border-box` and the letters become solid blocks. Use
  `background-image:` when overriding.
- CSS custom-property-free codebase: colours are literal, repeated per block.
  Match the surrounding style instead of introducing a token system.
- The word board restyles are keyed off `.wbox.found`, `.wbox.missed`,
  `.wbox.gold` and `.board.reveal`; renaming those breaks the reveal at the end
  of a round.
- `lastWordAt` / `idleSaid` drive the idle nudge. `idleSaid` is reset in
  `setupRound` — it used to live for the whole page load, so the nudge fired once
  and never again.
- The countdown holds while `document.hidden` is true (locked phone, switched
  tab) and resets `lastWordAt` on each held tick, so a player does not lose a
  round to a phone call or get scolded the moment they come back.
- There is **no board cap** any more (`LEVEL_WORDS` was deleted on 2026-11-27).
  `boardWordsForLevel` returns every board-eligible word the rack makes, ordered by
  obviousness, and the board wraps it into columns of four (`.cols4` / `.col4`).
  Do not reintroduce a cap to "tidy" a 40-word board: hiding a valid word is the
  exact complaint that removed it. The clock is derived from the board
  (`timeForLevel(lvl, words)`), so a big board is paid for in minutes, never in
  hidden words.
- Title media queries are order-sensitive: `@media (max-width:640px)` comes after
  `@media (max-height:720px)`, so a short-screen rule that sets `.hero-wrap`,
  `.logo` or `.tag` has to be repeated in the combined
  `(max-width:640px) and (max-height:720px)` block at the very end of the sheet,
  or the width query wins and the card runs past the fold on a 360x640 phone.
- The timer is a plain `setInterval`; anything that pauses the game must clear
  `timerId` or the clock keeps running behind an overlay. `setPaused()` is the one
  sanctioned path for that now — do not hand-roll a second pause flag.
- Never touch `localStorage` directly. `store.get(key, fallback)` / `store.set()`
  swallow the throw that private mode and locked-down file origins raise; an
  unguarded read at load used to blank the whole page before `setupRound()` ran.

## Testing

There is no test suite. The checks that matter:

1. The build runs and the JS parses (commands above).
2. Open `index.html`, start a round, spell a word, stomp it, let the clock run
   out, start a new round. No console errors.
3. Try a rude word — it should score and charge the jar, not be refused.
4. Resize to a phone: the board, the title and the summary all have to fit.

## Open work

See `docs/ideas-and-decisions.md` for parked ideas (the pile growing, the porch
changing with progress, a real animated character). Do not start those without
asking; several are deliberately deferred.

## Craft apps are part of the toolkit — use them

The ArtCraft apps on this PC are open-source and powerful, and Jason expects
them to be used to the best of their ability, not skipped for a hand-rolled
script when a craft app does the job better. Being unaware of them is not an
excuse.

- Router, load before any craft job: `.agents/skills/local-craft-super/SKILL.md`
- This game's verified recipes: `.agents/skills/shit-stompers-craft/SKILL.md`
- Which app: icons, favicons and logos → **VectorCraft**; screens, UI and
  landing-page mockups, design tokens/themes → **FigCraft**; raster edits →
  PhotoCraft; sprite sheets → AniCraft; audio → SoundCraft.
- The skill cards were written on an older machine. Check the installed binary
  (`<app>-cli --version`, `commands`) before quoting a version or a command id;
  the binary wins.
- Icons built this way: `drafts/icons/build_icons.py` writes a command JSON and
  drives `vectorcraft-cli run ... --cmd document.export` to get exact 512 px
  PNGs. Drafts stay in `drafts/`; both of Jason's yeses are still required
  before anything is inlined into `src/game.html`.
