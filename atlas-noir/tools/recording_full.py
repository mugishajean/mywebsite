"""Write RECORDING_FULL.md from a shot list: one row per shot, in order, grouped by chapter."""
import sys, re, yaml
from pathlib import Path

ep = yaml.safe_load(open(sys.argv[1])); out = Path(sys.argv[2])
head = open(sys.argv[3]).read().rstrip() + "\n" if len(sys.argv) > 3 else ""
NAMES = {"m_clip": "Footage", "m_inset": "inset", "m_chapter": "chapter", "m_bars": "bars", "m_waterfall": "waterfall",
         "m_stats": "stats", "m_text": "text", "m_number": "number", "m_doc": "doc", "m_dots": "pictogram",
         "m_cycle": "chain", "m_hub": "hub diagram", "m_versus": "versus", "m_end": "end", "m_title": "title"}
rows, words, sec = [], 0, "Cold open"
lines = [head, f"## {sec}\n", "| File | Picture | Read this | ~Secs |", "|---|---|---|---|"]
for s in ep["shots"]:
    comp = s.get("comp", "")
    ch = [o for o in s.get("overlays") or [] if o.get("type") == "chapters"]
    if ch:
        it = ch[0]["items"][ch[0].get("current", 0)]
        sec = f'{ch[0].get("current", 0) + 1} · {it.get("en") if isinstance(it, dict) else it}'
        lines += ["", f"## {sec}\n", "| File | Picture | Read this | ~Secs |", "|---|---|---|---|"]
    vo = (s.get("vo") or {}).get("en") if isinstance(s.get("vo"), dict) else s.get("vo")
    pic = NAMES.get(comp, comp.replace("m_", ""))
    t = s.get("title") or s.get("headline") or s.get("kicker")
    if isinstance(t, dict): t = t.get("en")
    if t and comp not in ("m_clip", "m_inset"): pic += f": {t}"
    if s.get("audio"): pic = "*Soundbite*" if vo else f"*Soundbite{': ' + s['name'] if s.get('name') else ''}*"
    if comp == "m_inset": pic = f"inset: {s.get('name', '')}".rstrip(": ")
    l3 = [o for o in s.get("overlays") or [] if o.get("type") == "lower3"]
    if l3 and not vo: pic = f"*Soundbite: {l3[0]['name']}*"
    if ch: pic = "Chapter card"
    d = round(s.get("dur", 0))
    if vo:
        words += len(vo.split())
        lines.append(f"| `{s['id']}` | {pic} | {vo} | {d} |")
    else:
        lines.append(f"| *({s['id']})* | {pic} | *(no narration)* | {d} |")
lines += ["", f"**Total narration:** {words} words, about {words/150:.1f} minutes of your voice.", "",
          '**Pronunciation:** "KSh" = "shillings". "FY2025" = "2025" (say the year, not "F-Y"). "2025/26" = "twenty twenty-five, twenty-six". '
          '"Kifaru" = kee-FAH-roo. "Waswani" = wah-SWAH-nee. "Kittony" = kit-TOH-nee. "Kilavuka" = kee-lah-VOO-kah.', ""]
out.write_text("\n".join(lines))
print(words, "words")
