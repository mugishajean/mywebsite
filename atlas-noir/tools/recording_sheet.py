"""Writes a recording script (one row per narration line) from an episode YAML.
Usage: python3 tools/recording_sheet.py episodes/kq01/full.yaml episodes/kq01/RECORDING_FULL.md"""
import sys, yaml

ep = yaml.safe_load(open(sys.argv[1]))
CH = {"o01": "Cold open", "c1_": "1 · The comeback", "c2_": "2 · Where the profit went", "c3_": "3 · Keeping the fleet flying",
      "c4_": "4 · What Ethiopian's scale buys", "c5_": "5 · Can the next turnaround last?"}


def picture(s):
    c = s["comp"]
    if c == "m_clip":
        if s.get("audio"):
            ov = next((o for o in s.get("overlays", []) if o["type"] == "lower3"), None)
            return f"*Soundbite: {ov['name']}*" if ov else "*Soundbite*"
        ov = next((o for o in s.get("overlays", []) if o["type"] in ("chapters", "stat", "title")), None)
        if ov and ov["type"] == "chapters":
            return f"Footage + chapter list (\"{ov['items'][ov['current']]}\")"
        if ov and ov["type"] == "stat":
            return f"Footage + \"{ov['values'][0]['value']}\""
        return "Footage"
    for k in ("title", "headline", "kicker", "label"):
        if s.get(k):
            return f"{c[2:]}: {str(s[k]).replace('*', '')}"
    return c[2:]


out = ["# Kenya Airways: full-episode recording script", "",
       f"**Video title:** {ep.get('title', '')}", "",
       "One file per row, named after the shot (`c1_03.wav`), dropped into `episodes/kq01/vo/en/`. "
       "Same rules as the cold open: WAV or phone `.m4a`, same mic, room and distance for every line, "
       "best take only. Shots stretch to fit your read, so read at a natural pace.", "",
       "Rows in *italics* have no narration (soundbites, title, end screen). `o04` is the cold-open line you may already have recorded.", ""]
cur = None
words = 0
for s in ep["shots"]:
    ch = next((v for k, v in CH.items() if s["id"].startswith(k)), None)
    if s["id"].startswith("o"):
        ch = CH["o01"]
    if ch != cur:
        out += ["", f"## {ch}", "", "| File | Picture | Read this | ~Secs |", "|---|---|---|---|"]
        cur = ch
    vo = (s.get("vo") or {}).get("en")
    if vo:
        words += len(vo.split())
        out.append(f"| `{s['id']}` | {picture(s)} | {vo} | {s['dur']:.0f} |")
    else:
        out.append(f"| *({s['id']})* | {picture(s)} | *(no narration)* | {s['dur']:.0f} |")
out += ["", f"**Total narration:** {words} words, about {words / 2.5 / 60:.1f} minutes of your voice.", "",
        "**Pronunciation:** \"KSh\" = \"shillings\". \"FY2025\" = \"2025\" (say the year, not \"F-Y\"). "
        "\"2025/26\" = \"twenty twenty-five, twenty-six\". \"Kifaru\" = kee-FAH-roo. \"Bishoftu\" = bee-SHOAF-too. "
        "\"Waswani\" = wah-SWAH-nee. \"Kittony\" = kit-TOH-nee.", ""]
open(sys.argv[2], "w").write("\n".join(out))
print(words)
