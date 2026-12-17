"""Shot-list-driven renderer.

    python3 -m kp.render episode/beats_1_2.yaml [--lang en|fr] [--preview]
            [--timings episode/timings.yaml] [--audio narration.wav]
            [--only s03,s04] [--stills] [--jobs 4]

1. Each shot is rendered to its own clip (cached by a hash of its spec, its
   duration, the language and the code version, so changing one shot only
   re-renders that shot).
2. Clips are assembled with transitions: the incoming shot starts at its cue
   time and the outgoing shot runs on underneath for the transition length.
   A shot's `dur` is therefore exactly its narration slot.
3. Outputs: MP4, an EDL (CSV of shot start times), a guide SRT per language
   built from each shot's draft `vo`, and optional mid-shot stills plus a
   contact sheet for review.

Why not ffmpeg xfade for assembly: a 25-input xfade chain is fragile to edit
and cannot do the gold light-leak; blending in Python costs a few seconds.
"""
import argparse
from pathlib import Path
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np
import yaml
from PIL import Image

from .components import COMPONENTS, L
from .config import BUILD, CACHE, CODE_VERSION, ROOT

FFMPEG = "ffmpeg"


def load_episode(path, timings=None):
    ep = yaml.safe_load(open(path))
    over = {}
    if timings and os.path.exists(timings):
        over = yaml.safe_load(open(timings)) or {}
    d = ep.get("defaults", {})
    shots = []
    for s in ep["shots"]:
        s = {**d, **s}
        authored = float(s["dur"])
        actual = float(over.get(s["id"], authored))
        s["_authored"], s["_dur"] = authored, actual
        s["_tscale"] = actual / authored if s.get("scale_times", True) else 1.0
        shots.append(s)
    # Transition into shot i is declared on shot i (trans/tdur); the outgoing
    # shot i-1 must run that much longer.
    for i, s in enumerate(shots):
        nxt = shots[i + 1] if i + 1 < len(shots) else None
        s["_tail"] = float(nxt.get("tdur", 1.0)) if nxt and nxt.get("trans", "dissolve") != "cut" else 0.0
    return ep, shots


def _files_in(obj):
    """All asset paths referenced anywhere in a shot spec."""
    if isinstance(obj, str):
        return [obj] if obj.lower().endswith((".png", ".jpg", ".jpeg")) else []
    if isinstance(obj, dict):
        return [f for v in obj.values() for f in _files_in(v)]
    if isinstance(obj, list):
        return [f for v in obj for f in _files_in(v)]
    return []


def clip_key(s, ep, lang, size, fps):
    spec = {k: v for k, v in s.items() if k not in ("vo", "notes")}
    bases = {k: ep.get("bases", {})[k] for k in (s.get("base"), s.get("bg_base")) if k}
    # Include file mtimes so regenerated art invalidates the clips that use it.
    stamps = {f: os.path.getmtime(ROOT / f) for f in _files_in(spec) if (ROOT / f).exists()}
    blob = json.dumps([spec, bases, stamps, lang, size, fps, CODE_VERSION], sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:14]


def _ffmpeg_writer(path, size, fps, crf=12, preset="veryfast", extra=()):
    w, h = size
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), *extra, "-pix_fmt", "yuv420p", str(path)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


# Master encode: about 10-16 Mbit/s at 1080p30, above YouTube's recommended
# upload bitrate, without the grain-driven 29 Mbit/s of the first render.
MASTER_X264 = ("-tune", "film", "-maxrate", "16M", "-bufsize", "32M", "-g", "60")


def _ffmpeg_reader(path, size):
    w, h = size
    p = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    p.wait()


def render_clip(job):
    s, ep, lang, size, fps, out = job
    length = s["_dur"] + s["_tail"]
    missing = [f for f in _files_in(s) if not (ROOT / f).exists()]
    if missing:
        # Missing asset: show an explicit placeholder instead of failing the render.
        s = {**s, "comp": "slot", "slot": "ASSET MISSING", "brief": ", ".join(missing)}
    ctx = {"size": size, "scale": size[0] / 1920, "lang": lang, "bases": ep.get("bases", {}), "length": length,
           "theme": ep.get("theme", "classic"), "palette": ep.get("palette")}
    comp = COMPONENTS[s["comp"]](s, ctx)
    n = int(round(length * fps))
    tmp = str(out) + ".part.mp4"
    w = _ffmpeg_writer(tmp, size, fps)
    t0 = time.time()
    for i in range(n):
        w.stdin.write(comp.frame(i / fps, i).tobytes())
    w.stdin.close()
    w.wait()
    os.replace(tmp, out)
    return s["id"], n, time.time() - t0


def prebuild_bases(ep):
    """Build relief caches once in the parent so workers just load PNGs."""
    from .components import get_base
    for name, spec in ep.get("bases", {}).items():
        if spec["type"] == "relief":
            get_base(name, spec)


def _blit(frame, spr, x, y, op):
    """Composite a premultiplied sprite onto an RGB frame in place."""
    if op <= 0.002:
        return
    h, w = spr.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, frame.shape[1]), min(y + h, frame.shape[0])
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) * op
    d = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = np.clip(s[..., :3] + d * (1 - s[..., 3:4] / 255.0) + 0.5, 0, 255).astype(np.uint8)


class Chips:
    """Top-left date chip, drawn at assembly.

    Same date on both sides of a transition: the chip stays solid. Different
    dates: the old chip fades out over the first 40% of the transition and the
    new one fades in over the last 40%, so the numerals never overlap.
    """

    def __init__(self, size, lang):
        from . import draw as D
        self.D, self.k, self.lang = D, size[0] / 1920, lang

    def text(self, s):
        if not s or s.get("chip", True) is False:
            return None
        d = L(s.get("date"), self.lang)
        return str(d) if d else None

    def draw(self, frame, txt, op):
        if txt and op > 0.002:
            spr, pad = self.D.chip_sprite(txt, self.k)
            _blit(frame, spr, 96 * self.k - pad, 70 * self.k - pad, op)

    def apply(self, frame, cur, prev=None, p=None):
        from .fx import smooth
        frame = frame.copy()
        if prev is None or p is None or prev == cur:
            self.draw(frame, cur, 1.0)
        else:
            self.draw(frame, prev, 1 - smooth(p / 0.4))
            self.draw(frame, cur, smooth((p - 0.6) / 0.4))
        return frame


def make_bug(text, size, opacity=0.92):
    """Channel badge for the top-right corner: dark plate, yellow slash, white name.
    Returns (rgb_premultiplied float32, alpha float32, x, y)."""
    from PIL import ImageDraw, ImageFont
    W, H = size
    k = W / 1920
    f = ImageFont.truetype(str(ROOT / "assets/src/fonts/librefranklin_LibreFranklin.ttf"), max(8, int(30 * k)))
    try:
        f.set_variation_by_axes([800])
    except Exception:
        pass
    tw = f.getlength(text)
    bw, bh = int(tw + 60 * k), int(50 * k)
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], max(2, int(6 * k)), fill=(14, 20, 30, 235))
    d.polygon([(16 * k, bh - 12 * k), (24 * k, 12 * k), (31 * k, 12 * k), (23 * k, bh - 12 * k)], fill=(255, 205, 64, 255))
    d.text((40 * k, (bh - 30 * k) / 2 - 3 * k), text, font=f, fill=(245, 245, 240, 255))
    a = np.asarray(im, np.float32) / 255
    alpha = a[..., 3:] * opacity
    return a[..., :3] * alpha * 255, alpha, int(W - bw - 48 * k), int(40 * k)


def apply_bug(fr, bug):
    rgb, al, x, y = bug
    h, w = al.shape[:2]
    roi = fr[y:y + h, x:x + w].astype(np.float32)
    fr = fr.copy()
    fr[y:y + h, x:x + w] = (roi * (1 - al) + rgb).astype(np.uint8)
    return fr


def assemble(shots, clips, size, fps, out, audio=None, stills_dir=None, lang="en", grain=None, bug=None):
    from .fx import add_grain, transition
    W, H = size
    chips = Chips(size, lang)
    bug = make_bug(bug, size) if bug else None
    final_tmp = str(out) + ".video.mp4"
    w = _ffmpeg_writer(final_tmp, size, fps, crf=19, preset="medium", extra=MASTER_X264)
    tail = []  # frames of outgoing shot still to blend
    gidx = 0
    for i, s in enumerate(shots):
        nd = int(round(s["_dur"] * fps))
        kind = s.get("trans", "dissolve") if i > 0 else "cut"
        mid = nd // 2
        new_tail = []
        for j, fr in enumerate(_ffmpeg_reader(clips[s["id"]], size)):
            if j < nd:
                cur = chips.text(s)
                if tail and j < len(tail):
                    p = (j + 0.5) / len(tail)
                    fr_out = transition(tail[j], fr, p, kind)
                    fr_out = chips.apply(fr_out, cur, chips.text(shots[i - 1]), p)
                else:
                    fr_out = chips.apply(fr, cur)
                if bug and s.get("bug", True):
                    fr_out = apply_bug(fr_out, bug)
                w.stdin.write((add_grain(fr_out, gidx) if grain is None else add_grain(fr_out, gidx, grain)).tobytes())
                gidx += 1
                if stills_dir and j == mid:
                    Image.fromarray(fr_out).save(os.path.join(stills_dir, f"{s['id']}.jpg"), quality=88)
            else:
                new_tail.append(fr)
        tail = new_tail
    w.stdin.close()
    w.wait()
    if audio:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", final_tmp, "-i", audio, "-map", "0:v", "-map", "1:a", "-dn", "-map_chapters", "-1", "-map_metadata", "-1",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", str(out)],
                       check=True)
        os.remove(final_tmp)
    else:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", final_tmp, "-dn", "-map_chapters", "-1", "-c", "copy", "-movflags", "+faststart", str(out)],
                       check=True)
        os.remove(final_tmp)


VO_EXT = (".wav", ".m4a", ".mp3", ".flac", ".aif", ".aiff")
VO_LEAD, VO_TAIL = 0.25, 0.35  # breathing room before/after each recorded line


def media_len(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def speech_span(path, floor_db=-42, keep=0.08):
    """(start, length) of the spoken part of a take: leading/trailing room tone is trimmed."""
    total = media_len(path)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=n={floor_db}dB:d=0.15",
                        "-f", "null", "-"], capture_output=True, text=True)
    ev = []
    for line in r.stderr.splitlines():
        if "silence_start:" in line:
            ev.append(("s", float(line.split("silence_start:")[1].split()[0])))
        elif "silence_end:" in line:
            ev.append(("e", float(line.split("silence_end:")[1].split()[0])))
    start, end = 0.0, total
    if ev and ev[0][0] == "s" and ev[0][1] <= 0.05 and len(ev) > 1:
        start = ev[1][1]                     # leading silence ends here
    if ev and ev[-1][0] == "s":
        end = ev[-1][1]                      # trailing silence runs to the end
    elif len(ev) > 1 and ev[-1][0] == "e" and ev[-1][1] >= total - 0.05 and ev[-2][0] == "s":
        end = ev[-2][1]                      # ffmpeg closed the trailing silence at end of file
    start, end = max(0.0, start - keep), min(total, end + keep)
    return (round(start, 3), round(end - start, 3)) if end - start > 0.3 else (0.0, total)


def attach_vo(ep_path, shots, lang):
    """Recorded narration: <episode dir>/vo/<lang>/<shot id>.wav (or .m4a/.mp3...).
    Each file is placed at the start of its shot, and the shot grows to fit the line if needed.
    Returns the number of lines found."""
    vdir = Path(ep_path).parent / "vo" / lang
    n = 0
    for s in shots:
        f = next((vdir / f"{s['id']}{e}" for e in VO_EXT if (vdir / f"{s['id']}{e}").exists()), None)
        if not f:
            continue
        ss, ln = speech_span(f)
        s["_dur"] = max(s["_dur"], round(VO_LEAD + ln + VO_TAIL, 2))
        s["_vo"] = {"src": str(f), "ss": ss, "dur": ln, "offset": VO_LEAD, "gain": s.get("vo_gain", 1.0)}
        n += 1
    return n


def mix_audio(shots, video, out, ep=None):
    """Audio for the cut, three buses:
      voice  per-shot `audio` soundbites + recorded narration (`_vo`), each loudness-matched
      music  `music:` (a file, or `procedural`), ducked under the voice by a sidechain
      sfx    per-shot `sfx: [{type: whoosh|tick|impact|riser, t}]` (t relative to the shot)
    then limited and muxed."""
    from . import sound
    ep = ep or {}
    segs, nats, starts, t = [], [], {}, 0.0
    for s in shots:
        starts[s["id"]] = t
        au = s.get("audio")   # one dict, or a list of dicts (an internally edited answer)
        for a in ([au] if isinstance(au, dict) else list(au or [])) + [s.get("_vo")]:
            if a:
                segs.append((t + a.get("offset", 0.0), a))
        n = s.get("nat")
        for a in ([n] if isinstance(n, dict) else (n or [])):
            nats.append((t + a.get("offset", 0.0), a))
        t += s["_dur"]
    total = t
    music = ep.get("music")
    events = [(starts[s["id"]] + e.get("t", 0.0), e["type"]) for s in shots for e in s.get("sfx", [])]
    if not segs and not music and not events and not nats:
        return False
    cmd = [FFMPEG, "-v", "error", "-y", "-i", str(video)]
    parts, n_in = [], 1
    for i, (start, a) in enumerate(segs):
        ms = int(start * 1000)
        keep = a.get("keep")   # [[src_start, src_end], ...]: one answer with internal cuts (a false start removed)
        if keep:
            k0, k1 = keep[0][0], keep[-1][1]
            cmd += ["-ss", str(k0), "-t", str(round(k1 - k0, 3)), "-i", str(ROOT / a["src"])]
            n, xf = len(keep), a.get("xf", 0.02)
            parts.append(f"[{n_in}:a]asplit={n}" + "".join(f"[ks{i}_{j}]" for j in range(n)))
            for j, (u, v) in enumerate(keep):
                parts.append(f"[ks{i}_{j}]atrim={u - k0:.3f}:{v - k0:.3f},asetpts=PTS-STARTPTS,"
                             f"afade=t=in:d={xf},afade=t=out:st={v - u - xf:.3f}:d={xf}[k{i}_{j}]")
            parts.append("".join(f"[k{i}_{j}]" for j in range(n)) + f"concat=n={n}:v=0:a=1[kc{i}]")
            src_lbl = f"[kc{i}]"
            a = dict(a, dur=round(sum(v - u for u, v in keep), 3))
        else:
            cmd += ["-ss", str(a["ss"]), "-t", str(a["dur"]), "-i", str(ROOT / a["src"])]
            src_lbl = f"[{n_in}:a]"
        parts.append(f"{src_lbl}aformat=channel_layouts=stereo,aresample=48000,afade=t=in:d=0.08,"
                     f"afade=t=out:st={a['dur'] - 0.15}:d=0.15,loudnorm=I=-16:TP=-2,aresample=48000,"
                     f"volume={a.get('gain', 1.0)},adelay={ms}|{ms}[a{i}]")
        n_in += 1
    if segs:
        mix = "".join(f"[a{i}]" for i in range(len(segs)))
        parts.append(f"{mix}amix=inputs={len(segs)}:normalize=0,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[voice]")
    else:
        parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{total:.3f}[voice]")
    buses = ["[vmain]"]
    parts.append("[voice]asplit=2[vmain][vkey]")
    # natural sound: location audio (engines, apron, machinery) at a fixed ambient level,
    # not loudness-matched to speech and not ducking the music
    for j, (start, a) in enumerate(nats):
        cmd += ["-ss", str(a["ss"]), "-t", str(a["dur"]), "-i", str(ROOT / a["src"])]
        ms = int(start * 1000)
        fo = a.get("fade", 0.4)
        parts.append(f"[{n_in}:a]aformat=channel_layouts=stereo,aresample=48000,afade=t=in:d={fo},"
                     f"afade=t=out:st={max(0, a['dur'] - fo):.3f}:d={fo},loudnorm=I={a.get('lufs', -26)}:TP=-4,"
                     f"aresample=48000,adelay={ms}|{ms},apad=whole_dur={total:.3f},atrim=0:{total:.3f}[n{j}]")
        buses.append(f"[n{j}]")
        n_in += 1
    if music:
        if music.get("src", "procedural") == "procedural":
            hit = starts.get(music.get("hit")) if music.get("hit") else None
            mpath = CACHE / f"music_{ep.get('slice', 'x')}.wav"
            sound.write_wav(mpath, sound.music_bed(total, music.get("bpm", 100), hit))
            cmd += ["-i", str(mpath)]
        else:
            cmd += ["-stream_loop", "-1", "-i", str(ROOT / music["src"])]
        parts.append(f"[{n_in}:a]aformat=channel_layouts=stereo,aresample=48000,atrim=0:{total:.3f},"
                     f"afade=t=out:st={max(0, total - 2):.3f}:d=2,volume={music.get('gain_db', -16)}dB[mraw]")
        parts.append("[mraw][vkey]sidechaincompress=threshold=0.02:ratio=10:attack=20:release=400:makeup=1[music]")
        buses.append("[music]")
        n_in += 1
    else:
        parts.append("[vkey]anullsink")
    if events:
        spath = CACHE / f"sfx_{ep.get('slice', 'x')}.wav"
        sound.write_wav(spath, sound.sfx_track(total, events))
        cmd += ["-i", str(spath)]
        parts.append(f"[{n_in}:a]volume={ep.get('sfx_gain_db', -6)}dB[sfx]")
        buses.append("[sfx]")
        n_in += 1
    parts.append(f"{''.join(buses)}amix=inputs={len(buses)}:normalize=0,alimiter=limit=0.89,"
                 f"aresample=48000:async=1:first_pts=0,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[aout]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]", "-dn", "-map_chapters", "-1", "-map_metadata", "-1", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    if any(s.get("_vo") for s in shots):
        master_loudness(out)
    return True


def master_loudness(path, target=-14.0, tp=-1.0):
    """Two-pass linear loudness normalisation of the finished mix (YouTube delivery:
    about -14 LUFS integrated, true peak <= -1 dBTP). Only run once narration is in,
    otherwise a music-only preview would be pushed up to speech level."""
    import json as _json
    r = subprocess.run([FFMPEG, "-nostats", "-i", str(path), "-af",
                        f"loudnorm=I={target}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = _json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    tmp = str(path) + ".ln.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(path), "-map", "0:v", "-map", "0:a", "-c:v", "copy", "-af",
                    f"loudnorm=I={target}:TP={tp}:LRA=11:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
                    f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']},aresample=48000",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, path)


def embed_cover(video, image, title=None):
    """Attach the thumbnail as MP4 cover art, so file browsers, phones and players show it
    instead of the first frame. (YouTube ignores this: upload the JPG in YouTube Studio.)"""
    from PIL import Image as _I
    jpg = str(video) + ".cover.jpg"
    _I.open(ROOT / image).convert("RGB").save(jpg, quality=92)
    tmp = str(video) + ".cov.mp4"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(video), "-i", jpg, "-map", "0:v:0", "-map", "0:a?",
                    "-map", "1", "-dn", "-map_chapters", "-1", "-c", "copy", "-c:v:1", "mjpeg", "-disposition:v:1", "attached_pic"]
                   + (["-metadata", f"title={title}"] if title else []) + ["-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, video)
    os.remove(jpg)


def review_copy(src, dst, height=720, poster=None, poster_dur=0.7, max_mb=29.5):
    """Size-capped wrapper: re-encodes at a higher CRF until the copy is under max_mb (shareable limit)."""
    for crf in (24, 26, 28, 30):
        _review_copy(src, dst, height, poster, poster_dur, crf)
        if os.path.getsize(dst) <= max_mb * 1e6:
            return crf
    return crf


def _review_copy(src, dst, height=720, poster=None, poster_dur=0.7, crf=24):
    """Small H.264 copy for sharing a review cut (about 3 Mbit/s at 720p).
    With `poster`, the thumbnail is held for `poster_dur` s before the cut: phone players
    show frame 0 as the preview and ignore MP4 cover art. Review copies only; the master
    and the YouTube upload never get this (YouTube uses the thumbnail uploaded in Studio)."""
    enc = ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-maxrate", "3500k", "-bufsize", "7M",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-dn", "-map_chapters", "-1",
           "-map_metadata", "-1", "-movflags", "+faststart", str(dst)]
    if not poster:
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a?",
                        "-vf", f"scale=-2:{height}:flags=lanczos"] + enc, check=True)
        return
    w = int(round(height * 16 / 9 / 2)) * 2
    fc = (f"[1:v]scale={w}:{height}:flags=lanczos,setsar=1,fps=30,format=yuv420p,trim=0:{poster_dur}[p];"
          f"[0:v:0]scale={w}:{height}:flags=lanczos,setsar=1,fps=30,format=yuv420p[v];"
          f"anullsrc=r=48000:cl=stereo,atrim=0:{poster_dur}[ps];[0:a:0]aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo[a];"
          f"[p][ps][v][a]concat=n=2:v=1:a=1[vo][ao]")
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(src), "-loop", "1", "-t", str(poster_dur), "-i", str(ROOT / poster),
                    "-filter_complex", fc, "-map", "[vo]", "-map", "[ao]"] + enc, check=True)


def fmt_srt(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_sidecars(shots, base_out):
    starts, t = [], 0.0
    for s in shots:
        starts.append(t)
        t += s["_dur"]
    with open(f"{base_out}_edl.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "beat", "start", "dur", "authored_dur", "comp", "vo_en_words", "vo_en"])
        for s, st in zip(shots, starts):
            vo = L(s.get("vo"), "en") or ""
            wr.writerow([s["id"], s.get("beat", ""), f"{st:.2f}", f"{s['_dur']:.2f}", f"{s['_authored']:.2f}",
                         s["comp"], len(vo.split()), vo])
    for lang in ("en", "fr"):
        with open(f"{base_out}_guide_{lang}.srt", "w") as f:
            n = 0
            for s, st in zip(shots, starts):
                vo = L(s.get("vo"), lang)
                if not vo:
                    continue
                n += 1
                f.write(f"{n}\n{fmt_srt(st + 0.1)} --> {fmt_srt(st + s['_dur'] - 0.1)}\n{vo}\n\n")
    return t


def contact_sheet(stills_dir, ids, out, cols=5):
    ims = [Image.open(os.path.join(stills_dir, f"{i}.jpg")) for i in ids if os.path.exists(os.path.join(stills_dir, f"{i}.jpg"))]
    if not ims:
        return
    tw = 576
    th = int(tw * ims[0].height / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (0, 0, 0))
    for k, im in enumerate(ims):
        sheet.paste(im.resize((tw, th), Image.LANCZOS), ((k % cols) * tw, (k // cols) * th))
    sheet.save(out, quality=86)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--lang", default="en", choices=["en", "fr"])
    ap.add_argument("--timings", default=None, help="YAML {shot_id: seconds} overriding durations")
    ap.add_argument("--audio", default=None)
    ap.add_argument("--preview", action="store_true", help="960x540 for quick review")
    ap.add_argument("--only", default=None, help="comma-separated shot ids (renders clips only)")
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2)))
    a = ap.parse_args(argv)

    ep_path = os.path.abspath(a.episode)
    os.chdir(ROOT)
    timings = a.timings
    if timings is None:
        declared = (yaml.safe_load(open(ep_path)) or {}).get("timings")
        if declared:
            timings = os.path.join(os.path.dirname(ep_path), declared)
    ep, shots = load_episode(ep_path, timings)
    if not a.audio:
        nvo = attach_vo(ep_path, shots, a.lang)
        if nvo:
            print(f"narration: {nvo} recorded line(s) placed from vo/{a.lang}/")
    fps = ep.get("fps", 30)
    size = (960, 540) if a.preview else tuple(ep.get("size", [1920, 1080]))
    name = ep.get("slice", "slice") + f"_{a.lang}" + ("_preview" if a.preview else "")
    CACHE.mkdir(exist_ok=True)
    BUILD.mkdir(exist_ok=True)
    clipdir = CACHE / "clips"
    clipdir.mkdir(exist_ok=True)

    prebuild_bases(ep)
    clips, jobs = {}, []
    sel = set(a.only.split(",")) if a.only else None
    for s in shots:
        out = clipdir / f"{s['id']}_{clip_key(s, ep, a.lang, size, fps)}.mp4"
        clips[s["id"]] = out
        if (sel is None or s["id"] in sel) and not out.exists():
            jobs.append((s, ep, a.lang, size, fps, out))
    t0 = time.time()
    if jobs:
        print(f"rendering {len(jobs)} clip(s) with {a.jobs} worker(s)...", flush=True)
        jobs.sort(key=lambda j: -(j[0]["_dur"]))
        with Pool(min(a.jobs, len(jobs))) as pool:
            for sid, n, dt in pool.imap_unordered(render_clip, jobs):
                print(f"  {sid}: {n} frames in {dt:.1f}s ({n / max(dt, 1e-6):.1f} fps)", flush=True)
    if sel:
        print("clips done (partial render, no assembly)")
        return
    out = BUILD / f"{name}.mp4"
    stills = None
    if a.stills:
        stills = str(BUILD / f"{name}_stills")
        os.makedirs(stills, exist_ok=True)
    assemble(shots, clips, size, fps, out, a.audio, stills, a.lang, ep.get("grain"), ep.get("bug"))
    if not a.audio and (ep.get("music") or any(s.get("audio") or s.get("_vo") or s.get("sfx") for s in shots)):
        tmp = str(out) + ".sb.mp4"
        if mix_audio(shots, out, tmp, ep):
            os.replace(tmp, out)
    if not a.preview:
        review_copy(out, BUILD / f"{name}_review720.mp4", poster=ep.get("thumbnail"))
    if ep.get("thumbnail"):
        for v in (out, BUILD / f"{name}_review720.mp4"):
            if os.path.exists(v):
                embed_cover(v, ep["thumbnail"], ep.get("title"))
    total = write_sidecars(shots, str(BUILD / name))
    if stills:
        contact_sheet(stills, [s["id"] for s in shots], str(BUILD / f"{name}_contact.jpg"))
    print(f"wrote {out} ({total:.1f}s) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
