"""Set each shot's `dur` from its draft narration (before real audio exists).

    python3 tools/fit_durations.py episodes/ep01_stolen/episode.yaml [--wpm 155] [--pad 0.4]

dur = max(min_dur, words / wpm * 60 + pad). Shots without `vo`, and shot types
whose length is a design choice (sting, title2, brand, black), keep their
authored `dur`. A shot can set `min_dur` when its animation needs time (a
route drawing, a stamp landing). Edits the YAML in place and keeps comments.
"""
import argparse
import re

import yaml

FIXED = {"sting", "title2", "brand", "black", "title", "m_brand"}  # m_clip with audio keeps its dur too


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("--wpm", type=float, default=155)
    ap.add_argument("--pad", type=float, default=0.4)
    a = ap.parse_args()
    txt = open(a.episode).read()
    ep = yaml.safe_load(txt)
    total = 0.0
    for s in ep["shots"]:
        en = (s.get("vo") or {}).get("en", "")
        if en and s["comp"] not in FIXED and not s.get("audio"):
            new = round(max(s.get("min_dur", 2.6), len(en.split()) / a.wpm * 60 + a.pad), 1)
            pat = re.compile(r"(- id: %s\n(?:    .*\n)*?    dur: )([0-9.]+)" % re.escape(s["id"]))
            txt, n = pat.subn(lambda m: m.group(1) + str(new), txt, count=1)
            if n != 1:
                raise SystemExit(f"could not find dur for {s['id']}")
            s["dur"] = new
        total += s["dur"]
    open(a.episode, "w").write(txt)
    print(f"{len(ep['shots'])} shots, {total:.1f}s total")


if __name__ == "__main__":
    main()
