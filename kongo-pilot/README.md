# Kongo pilot: shot-list renderer

A bilingual (EN/FR) African-history episode renderer: a YAML shot list in, a 1080p30 MP4 out.
The current slice is **beats 1–2** of *Why Did Portugal Reject Kongo's Plea to End the Slave Trade?* (working title).

## Quick start

```bash
pip install -r requirements.txt          # plus ffmpeg with libx264
bash scripts/fetch_assets.sh             # Natural Earth data (~20 MB, not in git)
python3 -m kp.render episode/beats_1_2.yaml --preview --stills   # 960x540, ~3 min on 4 cores
python3 -m kp.render episode/beats_1_2.yaml --stills             # 1920x1080
python3 -m kp.render episode/beats_1_2.yaml --lang fr            # French on-screen text
```

Outputs go to `build/`:

| File | What |
|---|---|
| `kongo_beats_1_2_en.mp4` | The cut, with no audio until narration is supplied |
| `..._edl.csv` | Each shot's start time, duration and draft voice-over, with word counts (to check pace) |
| `..._guide_en.srt`, `..._guide_fr.srt` | The draft narration as timed subtitles. Load one in a player to read along, or use it as a teleprompter cue sheet. |
| `..._stills/`, `..._contact.jpg` | Mid-shot frame of every shot, for review |

## Fitting the cut to recorded narration

Narration is added last, and **in the creator's own voice only**.

1. Record each shot's voice-over line (see `episode/script_beats_1_2.md`).
2. Put each shot's real length in `episode/timings.yaml` (`s11: 18.2`). Map overlays inside a shot (plaques, tags, routes) stretch proportionally, so they still land on the words.
3. Render with the audio: `python3 -m kp.render episode/beats_1_2.yaml --audio narration.wav`.

Only the shots whose timing changed are re-rendered. Clips are cached by a hash of their spec.

## How the renderer works

- **`kp/render.py`**: loads the YAML and timing overrides, renders each shot to a cached clip in parallel, then assembles them. Shot *i* starts exactly at the sum of the earlier `dur`s. The outgoing shot runs on under the incoming one for `tdur` seconds, using dissolve, a gold light-leak, a dip to black, or a cut.
  - Deviation from the brief: assembly blends frames in Python, not with an ffmpeg `xfade` chain. A 20-input xfade graph is brittle to edit and can't do the light-leak.
- **`kp/components.py`**: shot types.
  - `map`: an antique scan in pixel coordinates, or a relief base in lon/lat. It takes camera keyframes `[x, y, width]` with eased motion and zoom in log space, and overlays (`tag`, `plaque`, `ring`, `route`, `label`, `glow`) drawn crisply in screen space every frame.
  - `title`, `portrait`, `quote`, `flow`: cards.
  - `slot`: a labelled placeholder for AI art that hasn't been made yet.
  - `black`.
- **`kp/geo.py`**: builds a relief base from Natural Earth without GDAL or shapely. It resamples the hillshade, rasterises land, draws a sea gradient (measured from the mainland, so islands don't glow), coast and rivers, then multiplies in the paper texture from the 1591 map's own blank verso.
- **`kp/fx.py`**: the grade (desaturate, blue-grey/sepia split-tone, mild S-curve), the soft black vignette frame, grain, and transitions.
- **`kp/draw.py`**: premultiplied-alpha overlay layer. OpenCV anti-aliased lines, rings, dashed routes and arrowheads; Pillow text sprites for the yellow tag + dark date sub-tag, the brick-red plaque with small-caps subtitle, the date chip and captions.
- **`kp/config.py`**: palette, fonts (all SIL OFL), grade defaults. Change these per episode.

## Conventions in the shot list

- **Date chip** = the date being *narrated*. **Caption** = what the image is and when it was *made*. A 1591 map illustrating 1482 shows both.
- **No invented borders.** Kongo's provinces appear as the towns marked on the 1591 map, not as filled areas. The `glow` overlay exists for soft, approximate areas if a beat ever needs one.
- **Routes are labelled schematic or approximate.**
- **Quotes:** under 15 words, or our own translation of the Portuguese. The s05 card is a visible placeholder until that translation exists.

## AI art

```bash
python3 tools/gen_art.py episode/art.yaml            # ~95 s per image on 4 CPU cores
python3 tools/gen_art.py episode/art.yaml --only S02 --force
python3 tools/cutout.py assets/ai/C0?.png            # -> *_cut.png (OpenCV GrabCut, no model)
python3 tools/export_script.py episode/beats_1_2.yaml > episode/script_beats_1_2.md
```

Generation uses SSD-1B (Apache-2.0) with the LCM-LoRA (OpenRAIL++-M); both licences allow commercial use. Cut-outs use OpenCV GrabCut on the plain grey backdrop, with no model. The style prompt is fixed per episode and placed **first** in every prompt, because CLIP drops everything past 77 tokens (`subject_first: true` overrides this for one slot). Clips re-render automatically when an image they use is regenerated: file modification times are part of the cache key.

## Overlay reference

**Anchored overlays** take `at` in the shot's own coordinates:
- `tag`, `plaque`, `ring`, `route`, `label`
- `glow`: a soft area for approximate extents, maps only.

**Screen overlays** take `pos` in 1920×1080 coordinates:
- `figure`: a cut-out PNG. `pos` is its bottom centre. Options: `h`, `enter: left|right|up|none`, `drift`, `flip`, `fade_bottom`.
- `brush`: a big brush word. Options: `style: red|cream`, `size`, `anim: stamp|wipe`.
- `stack`: plaques appearing one after another. Options: `items`, `dt`.
- `particles`: dust or embers. Options: `count`, `color`, `speed`.

**Shot-level options:**
- `shake: [{t, amp, dur}]`
- `dim`
- `spot` (spotlight)

**Shot types:**
- `map` / `image` (camera over a base or an image)
- `portrait`, `quote`, `flow`, `title`
- `title2` (title over art with light sweep and gold rule)
- `sting` (split-strip flash montage)
- `black`

**Transitions:** `dissolve`, `leak`, `flare` (white-gold burn), `flash` (exposure pop), `black`, `cut`.

## Asset rules

`assets/ledger.yaml` records the source, date, licence and on-screen caption of every file. Public-domain scans and AI art only. Never AI-generate text, documents, maps, coats of arms or museum objects.
