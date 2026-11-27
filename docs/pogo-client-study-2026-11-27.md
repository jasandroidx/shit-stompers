# Word Whomp HD — what is inside the live client (2026-11-27)

Second pass at Pogo's game, this time with tools that can read the client instead of
only watching it. The clean-room, player-visible study from 2026-11-18 is still in
`docs/pogo-study.md`; this doc is the code-level follow-up and corrects two things
that study could only guess at.

Method: Craft Anything 0.6.1 (MCP, clean-room for the page, direct fetch for the
build) and the browser's own network log. Nothing was modified and no account was
used. The client is public: Pogo serves it from
`https://cdn-h5wordwhomp-prod.pogospike.com/97/`, a Cocos Creator 2.x build whose
`assets/main/index.js` is javascript-obfuscator output; class property names and
config keys survive that obfuscation, which is where the numbers below come from.
The published source map (referenced as `obfuscated.js.map`) returns 403, so no
original source was available.

## The whole tuning table, as shipped

From the `Config` singleton in `assets/main/index.js`:

```js
soundLevel: 0.3,
maxDifficultySkill: 3,
goldWordScore: 100,
goldWordTime: 15,          // seconds added to the clock
perLetterScore: 10,        // flat, at every skill level
perSkillLevel: [
  { carrotPosition: 4, carrotBonus: 20, lastwordBonus: 50,  timeAllowed: 150, perSecondLeftBonus: 10 },
  { carrotPosition: 7, carrotBonus: 30, lastwordBonus: 75,  timeAllowed: 135, perSecondLeftBonus: 20 },
  { carrotPosition: 9, carrotBonus: 40, lastwordBonus: 100, timeAllowed: 120, perSecondLeftBonus: 50 }
],
minTimeInactivitySleep: 30,   // Nestor snores after 30s idle
timeLeftBump: 60,             // clock "bump" at a minute left
timeleftFinalStretch: 10      // final-stretch tick
```

Confirmed live in the running build: `newGame()` at skill 1 gives `_maxTime` 150;
raising to skill 2 gives `_maxTime` 135; a 3-letter word pays 30; the game's own
`Config.getParamPerSkill(skill, name)` is a straight lookup into that table.

## How the board is built

`Words/indices` is 516 KB of JSON: **4,072 six-letter racks**, each with every
valid word for those letters in Pogo's dictionary.

| Measure | Value |
|---|---|
| Racks | 4,072 (every distinct six-letter set) |
| Words per rack | min 10, median 17, mean 17.6, max 26 |
| Dictionary | 15,349 words (`Words/def.wordlist`, plain text, alphabetical) |
| Word lengths | 3: 599, 4: 2,423, 5: 4,779, 6: 7,495 |
| Layout | 4 per column, 7 columns (`Layout_Post0…6`), i.e. 28 slots max |
| Progress | `_foundLettersInAnagram` over `_totalLettersInAnagrams` (about 80 letters a rack) |

So Pogo does **not** publish a 12 / 16 / 22 board. The board is the entire word list
for the rack, and the count moves with the rack. Skill level does not filter it.

## What each skill level actually changes

Only the clock, the two egg bonuses and the time-left payout:

| | Skill 1 | Skill 2 | Skill 3 |
|---|---|---|---|
| Clock | 2:30 | 2:15 | 2:00 |
| Egg at word # | 4 | 7 | 9 |
| Egg bonus | 20 | 30 | 40 |
| Last-word bonus | 50 | 75 | 100 |
| Points per second left | 10 | 20 | 50 |

Points per letter stay at 10. That is the opposite of our design (we raise points
per letter and board size, and give skill 3 *more* time), and it is worth knowing
before anyone "fixes" ours to match: flat 10/letter makes a six-letter word barely
worth more than two short ones, which is exactly the tension we do not want.

## Everything on the round-end card

From `Localization/en/data` (their key;value file):

```
You didn't reach the carrot
You reached the carrot!
You found {0} out of {1} words this round
Word Score / Gold Word Bonus / Time Remaining Bonus / TOTAL SCORE
Your high score
New Game
```

Plus the panels we already knew about: `How To Play` with `TO PLAY / TO WIN /
TO SCORE / START / RESUME / Do not show again`, `Get ready to play!`, and
`This will end your current game. Are you sure ?` (their spacing).

## The sound set (all recorded, per `assets/resources/config.json`)

Pogo ships 30 clips. The ones we do not have an equivalent for:

| Clip | Fires on |
|---|---|
| `sfx_ducking_mole_1…5` | five takes of the same stomp — variation, not one sample |
| `sfx_tick` | final-stretch clock tick |
| `sfx_alert` | clock warning |
| `sfx_bonus_tokens` | egg / bonus payout |
| `sfx_eating_bonus_veggie`, `sfx_eating_win_veggie` | egg reached, goal reached |
| `sfx_clear_letter` | Backspace / CLEAR LETTER |
| `sfx_new_chewin_slow` | new rack |
| `sfx_win_horn`, `sfx_hooray` | round cleared |
| `sfx_snore` | the 30s idle sleep |
| `sfx_intro`, `sfx_nestor_out` | title and character exits |

They also have separate `sfx_valid_word`, `sfx_invalid_word`, `sfx_already_used`,
`sfx_six_letter`, `sfx_tile_flip`, `sfx_mix_up`, `sfx_score_raise`, `sfx_timesup`
— mostly covered by ours.

## Corrections to our own notes

- **`AGENTS.md` says "Pogo publishes 12 / 16 / 22".** It does not, and never did in
  this build. Pogo's board is its whole 10–26-word rack (median 17). Our 16 / 20 / 24
  slices are our own choice, and at skill 2 and 3 we ask for more words than a
  typical Pogo rack contains.
- **`docs/pogo-study.md` says the same rack re-scored 12 words at level 1 and 16 at
  level 2.** The word count is a property of the rack, not the level. The live
  session probably compared two different racks. Levels change time and bonuses
  only. (Everything else in that doc — the reveal, the row layout, the inline
  rejections, the gold word flying to a card — still holds; it was watched, not
  inferred.)

## What is worth taking, ranked

1. **Golden word pays +15 seconds, not just +100 points.** `goldWordScore: 100`,
   `goldWordTime: 15` is the shipped rule, and it fits Laura better than points:
   the reward for the hard word is more time to use the rack. One branch in
   `submitWord`, one line in the summary. Our `goldBonus = 100` stays.
2. **A tick in the last ten seconds.** They ship `sfx_tick` and a
   `timeleftFinalStretch: 10`. We have the 30-second `hurry` line and nothing after
   it. A soft tick per second for the last 10 is the cheapest tension in the genre;
   make it woodblock-soft, not a stopwatch, and skip it in relaxed mode.
3. **A distinct payout sound for the egg/pile bonus and for Clear Letter.** Pogo
   cues both; we reuse the stomp for the bonus and have no sound on Clear. Two
   short clips, both already scoped in `audio/sfx/`.
4. **Five takes of the stomp.** `sfx_ducking_mole_1…5` is their answer to the most
   repeated sound in the game. We vary pitch ±3% on `right`; a small pool of real
   takes would beat pitch-shifting one.
5. **A "win horn" for clearing the board.** They have `sfx_win_horn` + `sfx_hooray`;
   we have `sfx.chime()` and the `wedidit` line. This is polish, not a gap.

Not worth taking: all words on the board (it removes our secret-stinker layer and
would hand Laura 22+ slots), flat 10/letter scoring, the 480×1000 portrait canvas,
and the "reach the carrot" copy (it is Nestor's fiction, not ours).

## What was taken (implemented 2026-11-27)

All five were wired into `src/game.html` and rebuilt:

1. **Golden word: +100 and +15 s.** `timeLeft += 15` on the gold branch, shown as
   `+100 +15s` in the message and in the How-to copy. Relaxed mode has no clock, so
   the seconds are skipped there.
2. **Last-ten-seconds tick.** `sfx.tick()`, a quiet woodblock, once a second while
   `0 < timeLeft <= 10`. Nothing in relaxed mode.
3. **Clear Letter and pile payout have their own voices.** `sfx.clear()` (downward
   swipe on Wipe) and `sfx.bonus()` (rising three-note payout when a pile triggers),
   both with synth fallbacks behind `audio/sfx/clear.mp3` and `audio/sfx/bonus.mp3`.
4. **A pool of stomp takes.** `right2…right5.mp3` are derived from the game's own
   `right.mp3` (pitch/formant ±3 %, EQ tilt, transient lift, small room slap),
   loudness-matched to the source at -19.9 … -20.0 LUFS against -19.7. `sfx.right()`
   draws from the decoded takes and never repeats the last one; `right.mp3` stays in
   the pool. Payload 2,585 → 2,705 KB.
5. **Win horn.** `sfx.win()`, a four-note horn fanfare with a top note, replaces the
   plain chime on a cleared board (the `wedidit` voice still lands on top).

Not copied: Pogo's own audio or word data. The takes are edits of a clip this game
already shipped.

## Evidence

- Client build: `https://cdn-h5wordwhomp-prod.pogospike.com/97/index.html`
  (`src/settings.js`, `assets/main/index.js`, `assets/resources/config.json`).
- Data assets: `Words/indices` (4,072 racks), `Words/def.wordlist` (15,349 words),
  `Localization/en/data`.
- Live state via the running Cocos scene: `PNL_AnagramInput` →
  `_activeDifficulty`, `_maxTime`, `_currentAnagramSet`, `_totalLettersInAnagrams`,
  `_numberOfCarrots`; racks observed: `EEADHL` (21 words), `HEIRET` (22, golden
  `EITHER`).
- Local copies used for the measurements: `/tmp/whomp/` (not in the repo; the
  dictionary and word list are Pogo's, do not ship them).
