# Blocks engine: what a video can be made of

No fixed recipes. A storyboard is a list of **scenes**, and each scene is a list of **blocks** placed anywhere on a
1080 × 1920 frame. Positions are percentages: `"at": [x, y]` is the block's centre (characters: their feet).
Only the brand is locked (colours, fonts, logo, character style). Run `python preview.py storyboard.json sheet.jpg`
for a quick contact sheet, `python render.py storyboard.json out` for the full video.

## Storyboard

```json
{"engine": "blocks", "seed": 123456, "music": {"mood": "bright"}, "formats": ["4:5", "1:1"], "loop": true,
 "hooks": [ {alternative scene 1}, {another} ], "short": [1, 4, 8],
 "voice": {"narrator": "jenny", "lines": [{"scene": 1, "at": 0.3, "text": "...", "speaker": "narrator"}]},
 "captions_y": 67,
 "scenes": [{"dur": 3, "bg": "night", "transition": "slide", "camera": {"zoom": [1.08, 1]}, "shake": false, "blocks": [...]}]}
```

- `formats`: extra crops of the same video (`4:5` for feeds, `1:1`). The 9:16 is always made.
- `hooks`: extra versions with a different first scene, for ad testing (video_hook2.mp4, video_hook3.mp4). A hook can carry its own opening voice line(s) in `"voice": [{"at", "text", "emotion"}]`, spoken over scene 1 instead of the main opening line, so each hook can be a different hook type.
- `short`: scene numbers for an 8 to 12 second cut (video_short.mp4).
- `loop`: the last moment fades back into the first frame so the video replays smoothly.
- `voice`: the voiceover. `speaker` is `narrator` or a character block's `id` (its mouth moves with the voice).
  Each line: `scene`, `at` (second in the scene), `text`, `emotion`, optional `speed` (0.8 to 1.2), `"story": true` for a
  character talking in the story (not a claim about Gwithva). Captions are burned in automatically and scenes stretch if a
  line is longer than the scene.
  `emotion` (how the line is performed): neutral, calm, warm, friendly, reassuring, curious, confident, upbeat, excited,
  playful, surprised, relieved, proud, happy, sympathetic, frustrated, stressed, tired, annoyed, thoughtful.
  Non-speech sounds may be written in the text in square brackets: `[sigh]`, `[chuckle]`, `[laugh]`, `[gasp]` (they are
  performed, not shown in captions). Voices are British: narrator `kokoro:bf_emma` (default); each character has its own.
  The engine performs every line with the Chatterbox expressive voice (copying the British voice) and falls back to the
  plain Kokoro voice if that fails. Write Gwithva normally; it is said Gwith-vah. Always call the product Gwithva,
  never "new app".

## Scene

| Field | Values |
|---|---|
| `dur` | 0.8 to 8 seconds |
| `bg` | plain: `cream`, `teal`, `peach`, `terra`, `warm`, `night`, `white` · cartoon rooms: `kitchen`, `living`, `street`, `office`, `night`, `van` · surfaces seen from above: `table` (wood), `marble` |
| `transition` | `slide` (default), `cut`, `zoom`, `whip`, `fade` |
| `camera` | `{"zoom": [from, to], "pan": [[x, y], [x, y]]}` slow push or pan across the scene |
| `shake` | `true` for a short camera shake on entry |

## Blocks (every block: `kind`, `t` = start second in the scene, `until` = optional end second, `at`, `z`)

| kind | Fields | Notes |
|---|---|---|
| `text` | `text` (`\n` for lines, `*word*` = accent colour), `style` `headline`/`big`/`body`/`kicker`/`label`/`number`, `color`, `accent`, `size`, `w`, `in`, `plate` | `in`: `words` (default), `pop`, `rise`, `slam`, `type`, `fade`, `slide-l`, `slide-r`, `drop`, `spin` |
| `character` | `who`, `id`, `pose`, `mood`, `holds`, `size` (% of height, default 40), `flip`, `move` `[{"to": [x, y], "at": 0.5, "dur": 1}]`, `changes` `[{"at": 1.2, "pose": "cheer", "mood": "proud"}]` | cast: cleaners `kerra`, `jago`, `amira`, `dev`; customers `tamsin`, `ollie`, `grace` |
| `prop` | `name`, `size` (% of width), `loop` `bob`/`shake`/`pulse`/`spin`/`float` | phone, bucket, spray, mop, keys, diary, calendar, clock, coffee, laptop, envelope, bell, papers, tick, cross, house, heart, star, sparkle, question, exclaim, lightbulb, sweat, zzz |
| `bubble` | `text`, `style` `speech`/`think`/`text` (a phone message; never put these in `kind`, which must be `bubble`), `tail` `down-l`/`down-r`/`left`/`right`, `w` | |
| `notifs` | `items` `[{"kind": "msg/call/bell/cal/note/email", "title", "body"}]`, `gap`, `w` | stacks phone notifications |
| `checklist` | `items` (max 28 characters each), `gap` | ticks each item |
| `counter` | `from`, `to`, `prefix`, `suffix`, `dur` | big number counting |
| `app` | `lay` (`table`: the phone lies flat on the table in perspective, use with bg `table` or `marble`), `lay_turn` (degrees, default -7), `screen` (bookings, diary, messages, share, expenses, overview, invoice, export, jobs, setup, import) + that screen's sample data (same fields as the v1 engine; always fill it in, or the engine uses its own sample), `w` | the real app, animated, in a phone frame |
| `image` | `src` (`screen:NAME`, or a photo/clip URL from the Photo library; NAME is one of dashboard, bookings, messages, setup-import, setup-prices, setup-hours, setup-mode, setup-bank: real screenshots of the Dec 2026 app. Only use other companies' logos as they appear on setup-import, never on their own), `frame` `phone`/`card`/`circle`/`full`, `zoom` `{"at", "dur", "from": [x, y, scale], "to": [x, y, scale]}` (x and y are 0 to 1, not percent), `clip` `{"start": 2}` | zoom into the part that matters |
| `logo` | `size`, `color` | draws the house-and-arrow mark and the wordmark. Never in the same scene as `cta` (the end card already has the logo; the engine drops it). Use at most once per video, outside the end card |
| `chat` | `contact` (max 18, a made-up first name, e.g. `Sarah (Tuesdays)`), `messages` `[{"from": "them"/"me", "text" (max 70), "time": "21:47"}]` (2 to 7), `gap` (seconds between messages, default 1.1), `w`, `story` | a phone showing a messaging thread: messages arrive one by one with a typing indicator. Generic look, never named after a real app. Set `"story": true` for client talk |
| `notes` | `title` (max 24), `date`, `items` `["text"]` or `[{"text" (max 34), "done": true}]` (2 to 7), `gap`, `strike_gap`, `w` | a phone notes list: items are typed in, then the `done` ones get crossed out one by one. Or give `body` (max 420, paragraphs split by a blank line, `cps` typing speed) for a letter, e.g. a break-up note to the paper diary |
| `call` | `caller` (max 18), `label` (default mobile), `ring` (seconds, default 2.2), `outcome` `missed`/`declined`, `voicemail` (max 60), `w`, `story` | an incoming call that rings, then shows Missed call with the voicemail line |
| `comment` | `user` (invented lowercase handle, 3-24 chars), `text` (max 110), `reply` true for the 'Reply to ...'s comment' sticker look, `time`, `likes`, `w` | an Instagram-style comment card, generic look, with a small Dramatisation label (always on). Questions or pain points only, never praise or anything about Gwithva |
| `question` | `header` (e.g. Cleaners keep asking), `text` (max 90), `w` | a question-sticker card (Instagram-story reply style, generic look). Only questions cleaners really ask (from comments, groups or the Social inbox), reworded |
| `wipe` | `w`, `h` (% of frame), `dur` (seconds to wipe clean, default 2.4), `passes` (rows, default 5), `grime` (colour), `text` (max 30, written in the grime), `seed` | a layer of grime a cloth wipes away row by row, revealing whatever sits underneath (put a text or app block at the same place). Satisfying-clean opener |
| `peel` | `text` (max 60), `peel_at` (second it peels off, default 1.6), `w` | a yellow sticky note covering something, which then peels away to reveal it |
| `cta` | `button`, `sub`, `y` | the end card; must be in the last scene |
| `arrow` | `from`, `to`, `color` | hand-drawn arrow |
| `circle` | `at`, `w`, `h` | hand-drawn ring to highlight something |
| `burst` | `style` `sparkles`/`confetti`/`stress` | |

Poses: idle, wave, point, pointL, phone, shrug, cheer, facepalm, think, carry, type, stressed, thumbs, present, hips.
Moods: happy, neutral, sad, stressed, shocked, proud, annoyed, thinking, tired.

App screens `setup` (first-time set-up: working hours, then your price; fields `days` [["Mon","08:00 – 15:00"], ...], `service`, `rate`, `unit`, `done`) and `import` (bring past jobs and clients across from a spreadsheet, Excel or calendar file; web app only, so say "in the web app"; fields `file`, `jobs`, `clients`).

## Rules the engine checks before rendering

- Every word about Gwithva follows the Fact Sheet (the same banned list as v1). Story lines can be marked `"story": true`.
- Something moves in the first half-second (a block with `t` 0 to 0.2).
- Text, bubbles and the end card sit in the safe zone (x 4-88 %, y 10-80 %) so TikTok and Reels buttons never cover them.
- The last scene holds the `cta` end card. No exclamation marks in on-screen text.
- 3 to 14 scenes, 6 to 45 seconds.
- The product is always called Gwithva: never "new app" or "this app".

## Native formats (2 Dec 2026)

`chat`, `notes` (list or letter), `call` and `question` let a video open like something a cleaner sees on their own phone, not like an ad
(the WhatsApp-text, iPhone-note and phone-call formats). The look is generic: never write a real app or phone brand
in them. Keep the Gwithva brand for the reveal and the end card. See `examples/blocks/native_formats.json`.

## Pattern interrupt and reveal (2 Dec 2026)

Open on something that does not look like an ad (a satisfying clean with `wipe`, a sticky note with `peel`, a cleaning clip
from the Photo library), then cut (transition `zoom` or `whip`) to the real-world moment: the phone lying on the table
(`bg: table`, `app` with `lay: table`) and one line such as Your whole business. One app. See `examples/blocks/pattern_interrupt.json`.
Never use footage, characters or music from someone else's video or game.
