"""Build the narration script document from the shot list (single source of truth).

    python3 tools/export_script.py episode/beats_1_2.yaml > episode/script_beats_1_2.md
"""
import sys
from pathlib import Path

import yaml

WPM = 155  # assumed English reading pace; used for the timing check column

HEAD = """# Kongo pilot: narration script, beats 1–2 (generated from `{src}`)

**Record in the creator's own voice; never synthesise it.** English is primary; French is an adaptation.
Read each shot's line as one breath group; the shot ids match the edit. After recording, put each shot's real
length in `episode/timings.yaml` and every overlay inside the shot stretches to match.

Confidence tags in the notes: **[H]** high, **[M]** moderate, **[L]** low, **[OPEN]** unsettled (kept hedged).
The **fit** column compares the line's length at {wpm} words a minute with the shot's duration: **tight** means the
line needs more time than the shot gives, so either the shot grows (timings.yaml) or the line is cut.

Working title (pending creator confirmation):
- EN: *Why Did Portugal Reject Kongo's Plea to End the Slave Trade?*
- FR: *Pourquoi le Portugal a-t-il rejeté l'appel du roi du Kongo en 1526 ?*

"""


def main(path):
    ep = yaml.safe_load(open(path))
    out = [HEAD.format(src=Path(path).name, wpm=WPM)]
    beat = None
    total = 0.0
    words = 0
    for s in ep["shots"]:
        if s.get("beat") != beat:
            beat = s.get("beat")
            out.append(f"\n## Beat {beat}\n\n| shot | start | dur | fit | English | Français |\n|---|---|---|---|---|---|\n")
        vo = s.get("vo") or {}
        en, fr = vo.get("en", ""), vo.get("fr", "")
        need = len(en.split()) / WPM * 60
        fit = "" if not en else ("ok" if need <= s["dur"] - 0.2 else f"tight ({need:.1f}s)")
        words += len(en.split())
        out.append(f"| {s['id']} | {int(total // 60)}:{total % 60:04.1f} | {s['dur']:.1f} | {fit} | {en} | {fr} |\n")
        total += s["dur"]
    out.append(f"\n**Total:** {total:.1f} s, {words} English words ({words / total * 60:.0f} wpm average over the slice).\n")
    out.append("\n## Sourcing and confidence notes\n\n")
    for s in ep["shots"]:
        if s.get("notes"):
            out.append(f"- **{s['id']}**: {s['notes']}\n")
    sys.stdout.write("".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
