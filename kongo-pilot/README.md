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

## Asset rules

`assets/ledger.yaml` records the source, date, licence and on-screen caption of every file. Public-domain scans and AI art only. Never AI-generate text, documents, maps, coats of arms or museum objects.
