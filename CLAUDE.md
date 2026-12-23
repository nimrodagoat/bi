# YouTube Shorts autopilot

A GitHub Actions job (`.github/workflows/daily-short.yml`) runs daily, takes the
first entry of `content/queue.yaml`, renders a vertical Short and uploads it; then
it moves the entry to `content/posted.yaml` and commits. Everything is free: Edge
TTS (Piper fallback), ffmpeg, YouTube Data API.

Current format: **text-message storytimes**. Each queue entry has `contact:` and
`messages:` ([me, "..."] / [them, "..."]); `shorts/chat.py` draws an iMessage-style
panel (bundled Inter font in `assets/fonts/`) that fills up one message at a time
over the owner's Minecraft parkour clip (`assets/gameplay/minecraft-parkour.mp4`,
cropped to vertical so the creator's watermark is outside the frame; credit
"@rephyr2000 on TikTok" goes in the description via `visuals.gameplay_credits`).
Each message is read out: `me:` / `them:` pick voice presets from `chat.voices`
in `config.yaml` (male, female, young_male, young_female, old_male, deep_male).
No music under stories by default (`chat.music`). Stories: 20–28 short messages,
~90–150 words (≈45–60 s), lower-case texting style, a hook in the first message,
a twist or punchline at the end; mix suspense-with-a-twist, comedy and wholesome;
all original (never copy other channels' stories); no emoji inside messages (the
font can't draw them; titles may have one).

**Current format since Dec 23 (owner): THE WIZARD'S NEWS**: internet news and pop culture ("things you
missed in Avengers: Doomsday", box office, games, music, viral trends), presented by the 2D wizard in the
owner's voice, 6 a day (`every_hours: 4`), alternating circus tent / Minecraft gameplay, medieval music.
Same 2D engine and layout as the tales below (`style: whiteboard`, 5 shots, 100-120 words), `series: THE
WIZARD'S NEWS`, last line "Follow for more news from the wizard.", and a `sources:` list of URLs on each item
(added to the description). Batches: content/drafts/wizard-news-*.yaml. Research with WebSearch (this sandbox
can't open most sites): use only facts that reputable outlets agree on, attribute and hedge, label rumours,
put a spoiler warning first for film/TV details, no gossip, lawsuits, arrests or private matters about living
people, nothing about real deaths unless confirmed by major outlets. Pictures: Wikimedia Commons only (CC
photos of public figures are fine); never film stills, posters, game art or logos; otherwise big words.
News goes stale: keep ~1.5 days queued and write fresh ones daily. No 3D (owner stopped it; make-3d.yml's
schedule is commented out). The wizard history tales were taken out of the queue (all still in drafts).

**Earlier format, Dec 8 to Dec 23: ONLY WIZARD VIDEOS**, 2-3 2D "wizard tales" plus 2 3D
wizard videos a day (3D live since Dec 20, when the owner approved the test). Since Dec 20 (owner: "two of each"):
6 a day, the free upload quota's limit (`every_hours: 4`): 2 Minecraft + 2 circus + 2 3D; queue order 2D, 3D, 2D,
2D, 3D, 2D, repeating, the 2D ones alternating gameplay / tent. Since Dec 20 there are THREE kinds: 2D tales in a colourful medieval circus
tent (`backdrop: tent`), 2D tales over the owner's Minecraft parkour clip (`backdrop: gameplay`; credit added
automatically), both with medieval Kevin MacLeod music (`stickman.wizard_look`), and the 3D tales; the 2D ones
alternate tent / gameplay. Story direction (owner, Dec 20): mainly con artists, impostors, heists, forgers and
hoaxers (content/drafts/wizard-tales-14.yaml), an outrageous first line, often a question to the viewer at the end; channel picture: assets/branding/wizard-profile.png (tools/wizard_profile_picture.py). 2D tales: `format: stickman`, `style: whiteboard`,
`narrator: wizard` (since Dec 20: the owner's designed voice from Speechma Voice Design,
assets/voices/wizard-designed.mp3, read by Chatterbox (open source, MIT; tools/chatterbox_worker.py in its own
.venv-chatterbox; exaggeration 0.7, cfg 0.3 = "wizard nr 2"); Edge Ryan is only the backup. Never copy a real person's voice), series WIZARD'S TALES: a cartoon wizard on a white
page tells a true story from history or legend with real Wikimedia Commons pictures (public domain /
CC only; credits go in the description automatically; `image: {search: ...}`). 5 shots, 100-120 words
(40-60 s), hook first, true twist at the end, "Follow for another tale from the wizard." Check pictures
with the "Check pictures" workflow (pictures.yml -> `pictures` branch; this sandbox can't reach
Wikimedia). Batches live in content/drafts/wizard-tales*.yaml. Upload hashtags and category come from
`stickman.style_upload.whiteboard` in config.yaml. `schedule.every_hours` sets the pace.
3D tales (`style: wizard3d`, drafts in content/drafts/wizard3d-tales*.yaml): the 3D wizard in his tower
study (tools/blender/wizard3d.py, one reusable Blender set) tells the story while each shot's
`picture: {search: ...}` (or `big: "WORD"`) appears in a golden frame; shots use `scene: footage` and a
wizard `pose` (idle, point, cast, shrug); 115-130 words (about 42-50 s). They take ~1.5 h to render, so
the "Make 3D" workflow (make-3d.yml, every 3 h) renders the next one ahead of time on 16 machines
(tools/wizard3d_make.py pick/plan/compose) and stores it in the `wizard3d` release; Daily Short downloads
ready ones and posts them in their turn (an unready 3D tale is skipped for the next 2D one), then
deletes the release asset. A dispatch with an id from content/drafts/ makes a test that is never posted. The stickman
stories below are paused (NIGHT ICE stopped after part 4; parts 5-6 and THE FLIGHT are in drafts).

**Previous format, Oct 19 to Dec 8: stickman stories**
(`format: stickman`, `shots:`): original animated survival series in the style
of an example reel the owner sent: day counter + clock + place + meter in the
corner, numbered rules, inventory board, radio, blueprint map, CCTV feeds,
cliffhanger "X or Y? comment below", "follow for day/night N+1". One part every
6 hours (`schedule.every_hours: 6`; the "Post timer" workflow keeps time because
GitHub skips scheduled runs). Rendered at 1080x1920, 60 fps, CRF 18, with soft
crossfades between shots. Narrator: Edge en-US-AndrewMultilingualNeural (owner
asked for a better voice twice: Kokoro was glitchy, Christopher was replaced).
On Oct 20 the owner asked for higher quality and an easier-to-follow story:
NIGHT SHIFT is 6 parts with one place, one job, the same cast every part, a
one-line "previously" recap (`recap: true`) at the start of parts 2+, every rule
explained in plain words, and a clear goal per part. Write new series that way.
Stickman episodes sit at the top of the queue; the text stories below are a
paused fallback. Engine and options: `shorts/stick/README.md`; every series is
also saved in `content/drafts/`. Series so far: BLACKOUT (3, posted), NIGHT SHIFT
(6, posted), FOG LINE (3, posted), SNOWBOUND (3, posted), LAST TRAIN (6, posted; subway; `train` and `tunnel` scenes), LINE FOUR (6, posted; night radio host; `on_air` sign,
`radio_label`), HIGH TIDE (6, posted; tidal-island caretaker; street `sea: true` + blue fog as water), LOOKOUT (6, posted; fire-lookout tower;
`window_view: forest`, `window_lights`, coloured map `danger`), THE STACKS (6, posted; night library; hallway `shelves`,
room `people`; twist: you were the ghost), MIDNIGHT REEL (6, posted; cinema projectionist; `cinema` scene, booth
`window_view: cinema`; meta twist: the viewer is the audience), ROUTE NINE (6, posted; gas-station night
clerk vs a hitchhiker who needs to be sold something; clever-win twist), WARD C (6, hospital night porter;
time-loop twist; a shot-level `day: 1` resets the corner counter), FUNLAND (6, theme-park night guard;
`carousel` scene, bear `mascot` people; double twist: a staged tryout, but the carousel girl was real), MILK ROUND (6, pre-dawn village milkman; notes from a
house not on the map; twist: the notes were the real Walt, the radio voice was the house), LOST & FOUND (6, station lost-property night clerk; the office keeps lost
names; hallway `shelves` as storage aisles; twist: you return Arthur's name and the office files yours), BED NINE (6, glasshouse night keeper; a
moonflower whose song puts you to sleep; meter_label HEAT; clever win: switch the heat off so it can't open), DEEP END (6, night attendant at old swimming
baths; a 1974 swimmer stuck at 99 lengths; pool = blue-tiled hallway; twist: the manager lost count in 1974), NIGHT BELL (6, school night caretaker; the Hall Monitor
who walks when the bell rings; reversal twist: he was guarding you, and the old caretaker was the boy he saved), ROOM EIGHT (6, seaside guesthouse night porter; Room 8
borrows the porter for an hour a night; twist: freeing the ghost porter lets the sea back in), SPIN CYCLE (6, all-night laundromat attendant;
night customers only on the camera, trapped till Dryer 13 finishes; twist: the owner kept them as free labour), LOW WATER (6, reservoir dam night operator; a drowned
village's bell hung in the dam tower; meter_label WATER; twist: returning it drains the reservoir, other bells ring), NEW STAR (6, observatory night assistant; a
lantern-bearer one hill closer each night, `window_lights` as the star; twist: it's a rescuer, the professor is the lost one), LANE THIRTEEN (6, bowling-alley night closer; a ghost
bowler one strike from a perfect game; twist: you gutter your last ball so he can finish, and the owner was his 1979 opponent), KEEPER'S HOUR (6, town clock keeper; a 13th chime freezes the
town for an hour; rescue-across-time twist: you catch the girl who fell in 1962, and she is Agnes on the phone), NIGHT LOAF (6, village night baker; an extra loaf feeds the
Neighbour, who guards the village from the woods; meter_label OVEN; twist: it is the old baker's grandfather), THE TOLL (6, toll-bridge night keeper; the Collector pays
what you ask and takes the same from the town; clever win: charge it everything it ever took). LAMP ROOM (6, coal-mine museum night watchman; tag 47 missing since 1938; hallway `timbers` = mine tunnel;
twist: the miners' tap code, the boy was told "stay put" and nobody ever tapped "come up"). HEADCOUNT (6, city-zoo night keeper; every count one too
many; street `counter` as headcounts; twist: the uncounted thing in Enclosure 9 just wanted to be counted, and next night it is two). DEAD LETTERS (6, village sorting-office night sorter; unposted letters go in
the Night Sack for the Courier; twist: he is Arthur, the dead night sorter, and you hand him his widow's unsent goodbye). CALL SIGN (6, island-airfield night radio operator; a 1953 mail plane asks to land;
it looks for the old lamp-lit grass strip; twist: it went down off the strip, it needed to be found, not land). CHAIR 31 (6, ski-resort night lift operator; a 1976 racer rides chair 31 every night;
villain twist: the owner Ingrid stopped the lift on her rival; you ride up and Lena skis her last run). SINGLE FARE (6, river-ferry night deckhand; a woman from the 1953 flood asks for a return;
the captain only allows singles; twist: she is old Captain Bryn's mother, and a return lets her finish the trip home). TANK SEVEN (6, aquarium night keeper; something unknown in Tank 7 since 1979; room
`window_view: tank`; twist: the rules kept it frightened; it was guarding an egg, swims home and leaves the baby to you). BELL ROW (6, Victorian-cemetery night groundskeeper; safety-coffin bells ring nightly;
the 1886 groundskeeper Silas rings them waiting for an answer; twist: Ada dug herself out and lived to 94; sting: a new grave rings). FALSE LIGHT (6, lighthouse night keeper; an 1868 ship heads for the rocks nightly;
leading lights explained; twist: the Treve family moved the harbour lamp to wreck ships; you move it back; Treve is Josiah from 1868). NIGHT ICE (6, ice-rink night keeper; hallway `boards` = rink; a skater in white at 3 AM;
twist: she is alive, Rosa, 88, the 1959 champion with memory loss; her son skates her late husband's part; sting: two sets of marks). THE FLIGHT (6, canal lock-keeper; a black boat drains the locks at 3 AM; fake-haunting
twist: it is the trust chairman Crale's crew, to get the canal closed and build houses; sting: the ghost towing horse is real). Never reuse a premise; keep every series
original (never copy other channels, e.g. "14 Floors Up").
Nov 2: the owner is weighing a switch to how-it-works explainers (2D `style: explainer` cut-aways with
stickman wizards, or 3D via Blender: `tools/blender/`, `.github/workflows/preview-3d.yml`); previews go
through `.github/workflows/preview.yml` (real voice, no upload). Keep stories posting until they decide.

Older formats still work and are archived in `content/archive/`: cartoon duos
(Dave & Pip, Grug & Nova; `dialogue:` entries, art in `assets/characters/`,
regenerate with `tools/characters.mjs` → `tools/sticker.py` → `tools/design_sheet.py`),
and narrated `script:` videos. Music for those: `assets/music/` or Kevin MacLeod
CC BY tracks (credit added automatically); never copyrighted songs or
synthesised beats. Background fallback when no gameplay file exists: generated
Minecraft-style parkour (`shorts/parkour.py`). Never use footage downloaded
from others unless the owner confirms it's free to use.

Don't imitate copyrighted characters or real people's voices (e.g. Family Guy):
the owner asked once and was steered to original characters; keep it that way.

The owner is not a programmer. They manage the channel by chatting. Keep replies
plain-language, and do the git work for them.

## Layout
- `config.yaml`: default niche, voice, caption style, privacy, uploads per run
- `content/queue.yaml`: upcoming videos (the "content calendar"); top = next
- `content/posted.yaml`: upload log (written by the job; don't hand-edit)
- `shorts/`: code (`tts.py`, `captions.py`, `visuals.py`, `render.py`, `upload.py`, `__main__.py`)
- `SETUP.md`: one-time account setup guide for the owner

## Common requests
- **"Change the niche to X"**: set `channel.niche` in `config.yaml`, then write a
  fresh batch of scripts for X (default 30) and **replace** the unposted entries
  in `content/queue.yaml` (ask first if they'd rather keep the existing ones).
  Update `search_terms`, `tags`, and the closing line of each script to fit.
- **"Make one video about Y" / "tomorrow's video should be Y"**: add a single entry
  at the **top** of the queue with `niche: Y`. Don't touch `config.yaml`.
- **"I need more videos" / queue is low**: append a new batch in the current niche;
  check `content/posted.yaml` and the queue so topics don't repeat.
- **"Post N times a day"**: set `schedule.uploads_per_run` (max ~6/day on the free
  API quota), or add more `cron` lines to the workflow.
- **Change voice / caption look / time of day**: `config.yaml`, or the cron line in
  the workflow (UTC).

## Writing scripts (queue entries)
- Default is `dialogue:` — a list of `[speaker, "line"]` using the character keys
  (`dave`/`pip` or `grug`/`nova`). Pattern: the naive one says/asks something,
  the smart one answers with the fact, reaction, lesson, the naive one ends with
  the call to action. Grug speaks caveman English ("Grug no understand paper").
  8–11 short lines. `script:` (single narrator) still works for one-off videos.
- 85–140 words in total (≈30–55 s). Hook in the first line; no slow intros.
- Short sentences, spoken style, no emojis or symbols in `script` (the voice reads them).
  Spell numbers the way they should be spoken when it matters.
- End with a short call to action (e.g. "Follow for one strange fact every day.").
- `title` ≤ 100 chars, curiosity-driven, may include one emoji.
- `search_terms`: 4–6 concrete, filmable stock-footage queries (e.g. "octopus swimming",
  not "biology"), one per scene, in story order.
- `tags`: 4–6 relevant tags. `id`: short kebab-case, unique, never reused.
- Money niche: explain facts and maths, never tell viewers what to buy or invest in.
- Facts must be accurate; no medical/financial advice, no real people's likeness,
  no copyrighted text. Vary topics and structure; YouTube penalises
  repetitive mass-produced content.

## After editing
1. `python -m shorts status`: must print no `PROBLEM:` lines.
2. Optional local preview: `SHORTS_VOICES=espeak python -m shorts preview <id>`
   (Edge TTS needs a WebSocket connection that some sandboxes block; GitHub Actions is fine).
3. Commit and push to the repository's **default branch**. The scheduled job only
   runs there and reads the queue from there.
