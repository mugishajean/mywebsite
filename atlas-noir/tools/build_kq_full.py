"""Builds episodes/kq01/full.yaml: cold open (from intro.yaml) + 5 chapters + end screen.
Shot durations without a recording = narration estimate (2.5 words/s + 0.8 s), never below the visual minimum."""
import sys, yaml, copy
R = '/home/user/mywebsite/atlas-noir/'
intro = yaml.safe_load(open(R + 'episodes/kq01/intro.yaml'))
DRAFT = 'assets/src/kq/draft.mp4'
CLEAN = [120, 60, 1160, 645]
INSET = [147, 13, 1133, 565]
STILL = [60, 60, 1160, 488]
KIT = [50, 166, 706, 536]
B2 = "assets/src/kq/batch02/"
B3 = "assets/src/kq/batch03/"
OPEN = (sys.argv[1] if len(sys.argv) > 1 else "C").upper()   # C = V4 master (777 + Thairu/Mendis); A = Kamal open; B = v3 open
# batch-03 clean crops (source pixels): broadcaster logos, tickers, lower thirds and sign-language insets excluded
C_TAXI = [0, 46, 780, 485]       # Reuters 910x512, excludes the "File" tag top right
C_KBC = [0, 0, 470, 264]         # KBC 640x360, excludes logo, sign-language inset and banner
C_APT_IV = [80, 30, 512, 273]    # APT interviews, excludes the APT bug
C_APT_B = [0, 50, 512, 338]      # APT b-roll, excludes the APT bug
C_KHAFAFA = [110, 0, 470, 203]
C_TASEW = [110, 20, 540, 262]    # excludes EXCLUSIVE tag and CNBC banner
C_SORTER = [80, 0, 560, 270]     # excludes Africa LIVE bug and ticker
CR_R = "Footage: Reuters"
CR_KBC = "Footage: KBC"
CR_APT = "Footage: APT"
# Footage credits (lower left, separate from speaker IDs). C and D await the creators' names.
CR_KQ = "Footage: Kenya Airways"
CR_C = "Footage: [creator C: credit pending]"   # ScreenRecording 17-59-56 (taxi passes)
CR_D = "Footage: [creator D: credit pending]"   # ScreenRecording 18-04-21 (JKIA arrival, terminal)
MAINT = "Illustrative: routine maintenance · " + CR_KQ
CH = ["The comeback", "Where the profit went", "Grounded", "The Ethiopian advantage", "Can the turnaround last?"]
WPS = 2.5

def dur_for(vo, mn):
    if not vo:
        return mn
    return round(max(mn, len(vo.split()) / WPS + 0.8), 2)

shots = []
def add(id, comp, vo=None, mn=4.0, **kw):
    s = {"id": id, "comp": comp}
    s["dur"] = kw.pop("dur", None) or dur_for(vo, mn)
    s.update(kw)
    if vo:
        s["vo"] = {"en": vo}
    shots.append(s)
    return s

def clip(id, ss, vo=None, mn=4.0, crop=CLEAN, speed=1.0, zoom=(1.0, 1.06), **kw):
    if isinstance(ss, tuple):  # (start, end of the clean window)
        ss, kw["end"] = ss
    if "audio" not in kw and "caption" not in kw and crop != STILL:
        kw["caption"] = CR_KQ   # draft b-roll is Kenya Airways footage
    return add(id, "m_clip", vo, mn, src=DRAFT, ss=ss, crop=crop, speed=speed, zoom=list(zoom), **kw)

def b2(id, f, win, vo=None, mn=2.0, speed=1.0, zoom=(1.0, 1.05), **kw):
    """A batch-02 select (already cropped, silent). win = (start, end) inside the select."""
    ss, end = win
    return add(id, "m_clip", vo, mn, src=B2 + f, ss=ss, end=end, speed=speed, zoom=list(zoom), **kw)


def b3(id, f, win, vo=None, mn=2.0, crop=None, speed=1.0, zoom=(1.0, 1.05), **kw):
    """A batch-03 select. win = (start, end) of the clean window in the file; crop in source pixels."""
    ss, end = win
    if crop:
        kw["crop"] = crop
    return add(id, "m_clip", vo, mn, src=B3 + f, ss=ss, end=end, speed=speed, zoom=list(zoom), **kw)

def bite(f, ss, dur, **kw):
    return dict(src=B3 + f, ss=ss, dur=round(dur, 2), **kw)

def nat(f, ss, dur, **kw):
    return dict(src=B3 + f, ss=ss, dur=round(dur, 2), **kw)

def inset(id, f, ss, dur, crop, name, role, source, sound=True, **kw):
    """Treatment B: low-res interview framed on navy with name/role/source beside it.
    sound=False when the bite was started (J-cut) by the previous shot and runs on under this one."""
    if sound:
        kw["audio"] = bite(f, ss, dur)
    return add(id, "m_inset", None, dur, dur=round(dur, 2), src=B3 + f, ss=ss, crop=crop, zoom=[1.0, 1.0],
               name=name, role=role, source=source, **kw)


def chapter(id, n, ss, vo, crop=CLEAN, speed=0.75, **kw):
    s = clip(id, ss, vo, 5.0, crop=crop, speed=speed, dim=0.45, sfx=[{"type": "whoosh", "t": 0.0}], **kw)
    s.setdefault("overlays", []).append({"type": "chapters", "t": 0.15, "pos": [110, 330], "current": n, "items": CH})
    return s

# ---------------- cold open
def open_b():
    """V3B: the v3 cold open (Thairu J-cut over the taxi, hangar, Thairu, Mendis, reversal, title)."""
    for s in intro["shots"]:
        shots.append(copy.deepcopy(s))
    o01 = next(x for x in shots if x["id"] == "o01")
    aud = o01.pop("audio")
    o01["overlays"] = [ov for ov in o01["overlays"] if ov["type"] != "loc"]
    o01.update(dur=3.0, caption=CR_KQ)
    for ov in o01["overlays"]:
        if ov["type"] == "stat":
            ov["t"] = 0.25
    o00 = {"id": "o00", "comp": "m_clip", "dur": 1.8, "src": B2 + "01_Taxi_wide.mp4", "ss": 0.0, "end": 2.0,
           "zoom": [1.0, 1.04], "audio": aud, "caption": CR_C,
           "overlays": [{"type": "loc", "text": "Jomo Kenyatta International Airport", "sub": "Nairobi, Kenya", "t": 0.05}]}
    shots.insert(shots.index(o01), o00)
    o02 = next(x for x in shots if x["id"] == "o02")
    o02.update(ss=round(aud["ss"] + o00["dur"] + o01["dur"], 2), dur=2.65, caption="Source: AviaDev Africa, Nairobi")
    o03 = next(x for x in shots if x["id"] == "o03")
    o03["caption"] = "Source: AviaDev Africa"
    o07 = shots[-1]
    o07["caption"] = CR_KQ
    o07["vo"] = {"en": "To understand the fall, start with the comeback."}
    o07["end"] = 55.45
    for ov in o07.get("overlays", []):
        if ov["type"] == "chapters":
            ov["items"] = CH
    o07["dur"] = max(o07["dur"], dur_for(o07["vo"]["en"], 5.0))


def open_a():
    """V3A: Kamal (acting CEO, Aug 2026) over the archive 777 and the apron, his face, then an explicit
    rewind to 2024, the reversal, and the title. Title lands at ~0:30."""
    KAMAL = dict(name="George Kamal", role="Acting CEO, Kenya Airways, 2025–26", source="APT · Nairobi · August 2026")
    # Kamal's first line J-cuts in over the archive taxi (no reporter audio: the Reuters track is muted)
    a01 = b3("a01", "01_KQ_taxi.mp4", (0.2, 3.85), None, 3.4, crop=C_TAXI, zoom=(1.0, 1.05),
             caption="Archive: Boeing 777 · " + CR_R,
             audio=bite("02_Kamal_fleet.mp4", 0.0, 4.85, offset=1.0),
             nat=nat("13_KQ_apron.mp4", 0.0, 2.9, lufs=-28),
             overlays=[{"type": "loc", "text": "Jomo Kenyatta International Airport", "sub": "Nairobi, Kenya", "t": 0.1}])
    b3("a02", "13_KQ_apron.mp4", (0.0, 1.95), None, 2.6, crop=C_APT_B, zoom=(1.0, 1.04), caption=CR_APT,
       nat=nat("13_KQ_apron.mp4", 0.0, 1.95, lufs=-28))
    inset("a03", "02_Kamal_fleet.mp4", 17.3, 9.6, C_APT_IV, **KAMAL)
    b3("a05", "03_Cabin.mp4", (0.1, 1.9), "Rewind to 2024.", 2.0, crop=C_KBC, zoom=(1.0, 1.05),
       caption="Archive: Boeing 787 · " + CR_KBC, sfx=[{"type": "whoosh", "t": 0.0}],
       overlays=[{"type": "stat", "t": 0.15, "pos": [110, 760], "size": 150, "label": "Rewind",
                  "values": [{"value": "2024", "t": 0.1}]}])
    b3("a06", "03_Cabin.mp4", (2.1, 7.9), "Kenya Airways had just posted its first profit in over a decade.", 5.0,
       crop=C_KBC, zoom=(1.0, 1.04), caption=CR_KBC)
    add("a08", "m_bars", "A year later, it lost more than 17 billion shillings. So what went wrong at one of Africa's best-known airlines?", 7.0, bg="ink",
        title="Kenya Airways: group profit / loss after tax", subtitle="Full financial years",
        note="Source: Kenya Airways annual results, FY2024 and FY2025",
        items=[{"label": "FY2024", "value": 5.4, "text": "+KSh 5.4B", "t": 0.2},
               {"label": "FY2025", "value": -17.2, "text": "−KSh 17.2B", "t": 1.2}],
        sfx=[{"type": "whoosh", "t": 0.0}, {"type": "tick", "t": 0.8}, {"type": "tick", "t": 1.8}])
    for s in intro["shots"]:
        if s["id"] in ("o06", "o07"):
            shots.append(copy.deepcopy(s))
    o07 = shots[-1]
    o07["caption"] = CR_KQ
    o07["vo"] = {"en": "To understand the fall, start with the comeback."}
    o07["end"] = 55.45
    for ov in o07.get("overlays", []):
        if ov["type"] == "chapters":
            ov["items"] = CH
    o07["dur"] = max(o07["dur"], dur_for(o07["vo"]["en"], 5.0))

def open_c():
    """V4: A's archive 777 (natural sound) -> Thairu J-cut over the hangar -> Thairu -> Mendis ->
    cabin (2024 profit) -> reversal -> 787 take-off ("What went wrong?") -> title at ~0:27."""
    # "show me an air- an airline": the false start (268.00-268.30) is cut while the hangar b-roll is on screen
    th = {"src": DRAFT, "ss": 267.55, "keep": [[267.55, 268.00], [268.30, 274.65]], "xf": 0.02, "dur": 6.8}
    b3("c01", "01_KQ_taxi.mp4", (0.2, 2.3), None, 2.1, dur=2.1, crop=C_TAXI, zoom=(1.0, 1.04),
       caption="Archive: Boeing 777 · " + CR_R, nat=nat("13_KQ_apron.mp4", 0.0, 2.6, lufs=-26, fade=0.3),
       overlays=[{"type": "loc", "text": "Jomo Kenyatta International Airport", "sub": "Nairobi, Kenya", "t": 0.1}])
    for s in intro["shots"]:
        if s["id"] in ("o01", "o02", "o03"):
            shots.append(copy.deepcopy(s))
    o01, o02, o03 = shots[-3:]
    o01["audio"] = th
    o01["overlays"] = [ov for ov in o01["overlays"] if ov["type"] != "loc"]
    o01.update(dur=3.0, caption=CR_KQ)
    for ov in o01["overlays"]:
        if ov["type"] == "stat":
            ov["t"] = 0.25
    o02.update(ss=268.30 + (3.0 - 0.45), dur=round(th["dur"] - 3.0 + 0.15, 2), caption="Source: AviaDev Africa, Nairobi")
    o02.setdefault("overlays", []).append({"type": "stat", "t": 0.1, "pos": [110, 90], "size": 64, "label": "Dreamliner fleet only",
                                          "values": [{"value": "3 of 9 grounded", "small": "Temporarily · H1 2025", "t": 0.1}]})
    # start on the gap before "I got a ping": 154.95 let the tail of the previous word ("...as") through
    o03.update(ss=154.985, caption="Source: AviaDev Africa")
    o03["audio"] = dict(o03["audio"], ss=154.985)
    b3("c05", "03_Cabin.mp4", (2.1, 7.9), "In 2024, Kenya Airways made a profit: its first in more than a decade.", 5.0,
       crop=C_KBC, zoom=(1.0, 1.04), caption="Archive · " + CR_KBC)
    add("c06", "m_bars", "A year later, it lost more than 17 billion shillings.", 5.0, bg="ink",
        title="Kenya Airways: group profit / loss after tax", subtitle="Full financial years",
        note="Source: Kenya Airways annual results, FY2024 and FY2025",
        items=[{"label": "FY2024", "value": 5.4, "text": "+KSh 5.4B", "t": 0.1},
               {"label": "FY2025", "value": -17.2, "text": "−KSh 17.2B", "t": 1.0}],
        sfx=[{"type": "whoosh", "t": 0.0}, {"type": "tick", "t": 0.7}, {"type": "tick", "t": 1.6}])
    b3("c07", "03_Cabin.mp4", (0.1, 1.9), "So what went wrong?", 2.0, crop=C_KBC, zoom=(1.0, 1.05),
       caption="Archive: Boeing 787 · " + CR_KBC)
    for s in intro["shots"]:
        if s["id"] in ("o06", "o07"):
            shots.append(copy.deepcopy(s))
    o07 = shots[-1]
    o07["caption"] = CR_KQ
    o07["vo"] = {"en": "To understand the fall, start with the comeback."}
    o07["end"] = 55.45
    for ov in o07.get("overlays", []):
        if ov["type"] == "chapters":
            ov["items"] = CH
    o07["dur"] = max(o07["dur"], dur_for(o07["vo"]["en"], 5.0))

{"A": open_a, "B": open_b, "C": open_c}[OPEN]()

# ---------------- CH1 The comeback
b2("c1_01", "02_Taxi_close.mp4", (0.0, 9.0), "By 2023, Kenya Airways had gone years without a profit. That year alone, it lost 22.7 billion shillings.", 5.0,
   dim=0.35, caption=CR_C + " · Data: Kenya Airways FY2023 results",
   overlays=[{"type": "stat", "t": 2.6, "pos": [110, 760], "size": 120, "label": "Group loss after tax · FY2023",
              "values": [{"value": "−KSh 22.7B", "neg": True, "t": 0.2}]}])
clip("c1_02", (47.2, 51.25), "Its recovery plan was called Project Kifaru, Swahili for rhino. Launched after the pandemic, it set out to cut costs and win back revenue.", 6.0,
     zoom=(1.04, 1.0), speed=0.8, dim=0.35,
     overlays=[{"type": "stat", "t": 0.4, "pos": [110, 760], "size": 110, "label": "Post-pandemic recovery plan",
                "values": [{"value": "Project Kifaru", "t": 0.2}]}])
b2("c1_02a", "07_Boxes.mp4", (0.0, 6.4), "Revenue doesn't only come from passengers.", 2.4, caption=CR_KQ)
b2("c1_02b", "08_Pallets.mp4", (0.0, 3.35), "Cargo, like these Kenyan roses, matters too.", 2.4, caption=CR_KQ)
b2("c1_02c", "09_Cargo_apron.mp4", (0.0, 5.0), None, 2.4, caption=CR_KQ)
add("c1_03", "m_stats", "And in 2024, it seemed to work. Kenya Airways flew 10% more capacity, carried about 5.2 million passengers, and total revenue rose 6%, to 188.5 billion shillings.", 8.0,
    title="Kenya Airways in 2024", subtitle="Full financial year",
    note="Source: Kenya Airways FY2024 results. Passenger figure as reported by the company (approx.)",
    items=[{"value": "+10%", "label": "Capacity\nvs 2023", "t": 1.6},
           {"value": "≈5.2M", "label": "Passengers", "t": 3.4},
           {"value": "KSh 188.5B", "label": "Revenue\n+6%", "t": 5.4}])
add("c1_04", "m_bars", "Operating profit jumped to 16.6 billion shillings. After interest and tax, the group made 5.4 billion.", 8.0,
    title="Kenya Airways: operating profit", subtitle="KSh billions, full financial years",
    note="Source: Kenya Airways FY2023 and FY2024 results",
    items=[{"label": "FY2023", "value": 10.5, "text": "KSh 10.5B", "t": 0.4, "color": "grey"},
           {"label": "FY2024", "value": 16.6, "text": "KSh 16.6B", "t": 1.2}],
    sfx=[{"type": "tick", "t": 1.0}, {"type": "tick", "t": 1.8}])
b3("c1_04b", "01_KQ_taxi.mp4", (7.35, 10.45), "But look at where that profit came from.", 5.2, dur=5.2, crop=C_TAXI,
   zoom=(1.0, 1.05), caption=CR_R, audio=bite("05_Shilling.mp4", 0.72, 5.23, offset=4.92))   # source 0.0-0.4 is the tail of a previous word: skip it   # J-cut: "That gain in the shilling..." starts 1 s before his face
inset("c1_04c", "05_Shilling.mp4", 1.0, 4.7, C_KHAFAFA, name="Leonard Khafafa", role="Aviation consultant",
      source="KBC Business · March 2025", sound=False)
add("c1_05", "m_bars", "In 2023, a weak shilling cost Kenya Airways 15 billion shillings in exchange losses. In 2024, the shilling strengthened, and that loss turned into a 10.6 billion shilling gain.", 9.0,
    title="Foreign-exchange gain / loss", subtitle="KSh billions, full financial years",
    note="Source: Kenya Airways FY2023 and FY2024 results",
    items=[{"label": "FY2023", "value": -15.0, "text": "−KSh 15.0B", "t": 1.6},
           {"label": "FY2024", "value": 10.6, "text": "+KSh 10.6B", "t": 5.4}],
    sfx=[{"type": "tick", "t": 2.2}, {"type": "tick", "t": 6.0}])
# [V5 slot] Kilavuka, FY2024 results: "This is testament that the recovery strategy is bearing fruit." Needs the
# original "Kenya Airways Records Highest Profit in 11 Years" file (not in this project). Goes after c1_04.
clip("c1_05b", (30.15, 32.0), "Take that gain out, and the picture changes.", 3.0, zoom=(1.0, 1.06), speed=0.8)
add("c1_06", "m_waterfall", "The business had improved, but not by as much as the headline suggested. Without the currency gain, Kenya Airways would still have been about five billion shillings in the red before tax, all else being equal.", 12.0,
    title="FY2024 pre-tax result, without the currency gain", subtitle="KSh billions · illustrative adjustment",
    note="MJF calculation: reported pre-tax profit KSh 5.53B less reported FX gain KSh 10.55B = −KSh 5.02B. Assumes no other effect of the exchange rate",
    items=[{"label": "Reported\npre-tax profit", "value": 5.53, "text": "+5.5", "t": 0.6, "kind": "total", "color": "amber"},
           {"label": "Less:\nFX gain", "value": -10.55, "text": "−10.6", "t": 4.6},
           {"label": "Without\nthe FX gain", "text": "≈ −5.0", "t": 8.0, "kind": "total"}],
    sfx=[{"type": "tick", "t": 1.2}, {"type": "tick", "t": 5.2}, {"type": "tick", "t": 8.6}])

# ---------------- CH2 Where the profit went
chapter("c2_00", 1, (57.8, 60.4), "Then came 2025.", speed=0.7)
b3("c2_00b", "08_Ramp_terminal.mp4", (15.3, 16.95), None, 1.95, zoom=(1.0, 1.04),
   caption="Kenya Airways results briefing, Nairobi, March 2026 · " + CR_R)
add("c2_01", "m_bars", "Total income fell 14%, from 188.5 billion shillings to 161.5 billion. That's 27 billion shillings gone in a single year.", 7.0,
    title="Kenya Airways: total income", subtitle="KSh billions, full financial years",
    note="Source: Kenya Airways FY2024 and FY2025 results",
    items=[{"label": "FY2024", "value": 188.5, "text": "KSh 188.5B", "t": 0.4, "color": "grey"},
           {"label": "FY2025", "value": 161.5, "text": "KSh 161.5B", "t": 2.2, "color": "red"}])
b2("c2_04a", "10_Night_arrival.mp4", (0.0, 1.2), "And Kenya Airways flew less.", 2.0, caption=CR_D,
   overlays=[{"type": "loc", "text": "Jomo Kenyatta International Airport", "sub": "Nairobi, Kenya", "t": 0.05}])
b3("c2_04", "08_Ramp_terminal.mp4", (8.7, 12.5), "Capacity fell 18%. Passengers fell 13%, to about 4.6 million.", 5.0,
   dim=0.4, caption=CR_R + " · Data: Kenya Airways FY2025 results",
   overlays=[{"type": "stat", "t": 0.3, "pos": [110, 700], "size": 110, "label": "Kenya Airways · 2025 vs 2024",
              "values": [{"value": "−18%", "small": "Capacity", "neg": True, "t": 0.6},
                         {"value": "−13%", "small": "Passengers", "neg": True, "t": 1.8}]}])
clip("c2_05", (1.0, 2.2), "Part of the reason was sitting in the hangar. We'll come back to that.", 3.5, zoom=(1.0, 1.05), speed=0.9)
add("c2_03", "m_waterfall", "Flying less did save money. Direct costs fell by 25.5 billion shillings. But fleet ownership costs rose by almost seven billion. And other operating costs rose by 14 billion, largely because the currency gain that had flattered 2024 was gone.", 13.0,
    title="Where Kenya Airways' operating costs moved, 2025 vs 2024", subtitle="Change, KSh billions",
    note="Source: Kenya Airways 2025 integrated report. Operating costs ≈ KSh 172B in 2024, ≈ KSh 167B in 2025",
    items=[{"label": "Direct\ncosts", "value": -25.5, "text": "−25.5", "t": 2.6, "color": "teal"},
           {"label": "Fleet\nownership", "value": 6.7, "text": "+6.7", "t": 5.4, "color": "red"},
           {"label": "Other operating\ncosts", "value": 14.0, "text": "+14.0", "t": 8.0, "color": "red"},
           {"label": "Net\nsaving", "text": "≈ −4.9", "t": 11.0, "kind": "total", "color": "teal"}],
    sfx=[{"type": "tick", "t": 3.2}, {"type": "tick", "t": 6.0}, {"type": "tick", "t": 8.6}])
b2("c2_02a", "11_Terminal.mp4", (0.0, 3.5), "So: about five billion shillings saved,", 3.0, caption=CR_D, dim=0.4,
   overlays=[{"type": "stat", "t": 0.2, "pos": [110, 760], "size": 110, "label": "Kenya Airways · 2025 vs 2024",
              "values": [{"value": "≈ KSh 5B", "small": "Costs saved", "t": 0.3}]}])
clip("c2_02b", (56.05, 57.45), "against 27 billion of income lost.", 3.0, zoom=(1.0, 1.05), speed=0.5, dim=0.35,
     overlays=[{"type": "stat", "t": 0.0, "pos": [110, 760], "size": 110, "label": "Kenya Airways · 2025 vs 2024",
                "values": [{"value": "≈ KSh 5B", "small": "Costs saved", "t": -1.0},
                           {"value": "KSh 27B", "small": "Income lost", "neg": True, "t": 0.4}]}])
b2("c2_02c", "12_Lounge_sign.mp4", (0.0, 2.0), "For every shilling it saved, it lost more than five.", 3.0, caption=CR_D, dim=0.3)
# [V5 slot] Khafafa, KBC FY2024 report ~3:02-3:11: the government guarantee on the Dreamliner loan (historical
# financing context, not the source of all 2025 finance costs). Needs the original KBC file. Goes here.
add("c2_07", "m_waterfall", "The operating profit of 2024 had become a loss of 5.6 billion shillings. Then finance costs of 12.4 billion pushed the pre-tax loss to nearly 18 billion. After a tax credit, the net loss was 17.2 billion.", 12.0,
    title="FY2025: from operating loss to net loss", subtitle="KSh billions",
    note="Source: Kenya Airways audited consolidated income statement, FY2025. Figures rounded; components may not sum exactly",
    items=[{"label": "Operating\nloss", "value": -5.607, "text": "−5.6", "t": 0.6},
           {"label": "Finance\ncosts", "value": -12.399, "text": "−12.4", "t": 3.2},
           {"label": "Interest\nincome", "value": 0.079, "text": "+0.1", "t": 5.0, "color": "teal"},
           {"label": "Pre-tax\nloss", "text": "−17.9", "t": 6.2, "kind": "total"},
           {"label": "Tax\ncredit", "value": 0.764, "text": "+0.8", "t": 8.6, "color": "teal"},
           {"label": "Net\nloss", "text": "−17.2", "t": 9.8, "kind": "total"}],
    sfx=[{"type": "tick", "t": 10.4}])

# ---------------- CH3 Keeping the fleet flying
chapter("c3_00", 2, (43.6, 46.95), "The biggest single problem was the fleet.", speed=0.8)
b3("c3_a", "08_Ramp_terminal.mp4", (0.0, 2.7), "In March 2026, the airline's finance chief explained why.", 3.0, zoom=(1.0, 1.06),
   caption=CR_R)
# Treatment A: Reuters 910x512 interview, full frame, original sound
b3("c3_b", "07_Parts.mp4", (0.55, 7.3), None, 6.75, dur=6.75, zoom=(1.0, 1.03),
   audio=bite("07_Parts.mp4", 0.55, 6.75),   # source 0.0-0.27 is a stray fragment; "We" starts 0.66
   caption="Source: Reuters · Nairobi, March 2026",
   overlays=[{"type": "lower3", "name": "Mary Mwenga", "title": "Chief Financial Officer, Kenya Airways", "t": 0.2}])
add("c3_01", "m_dots", "The shortage hit its Dreamliners hardest. In the first half of 2025, three of Kenya Airways' nine Boeing 787s were grounded, waiting for engines and parts. A third of its long-haul fleet.", 9.0,
    icon="plane", total=9, highlight=3, cols=3, hl_t=2.6, label="Boeing 787-8s temporarily grounded · H1 2025", label_t=3.2,
    pct="33% of the Dreamliner fleet", pct_t=7.0,
    caption="Source: Kenya Airways FY2025 results. Engines: GE GEnx")
if OPEN == "C":   # Kamal's admission moves here from the A opening: J-cut over the 787 hangar, then his face
    # one answer, two parts (0.0-4.85, 17.2-26.9): the join is crossfaded and falls under the hangar b-roll,
    # with a low hangar bed across it; his face comes in 2 s after the join
    b3("c3_c", "04_Hangar.mp4", (2.1, 7.7), None, 7.3, dur=7.3, crop=C_KBC, zoom=(1.0, 1.05),
       caption="Archive: Kenya Airways 787 in the hangar · " + CR_KBC,
       audio=dict(bite("02_Kamal_fleet.mp4", 0.0, 14.55, offset=0.45), keep=[[0.0, 4.85], [17.2, 26.9]], xf=0.12),
       nat=nat("14_Hangar_wide.mp4", 0.0, 9.0, lufs=-34, fade=1.0))
    inset("c3_k", "02_Kamal_fleet.mp4", 19.2, 7.7, C_APT_IV, sound=False, name="George Kamal",
          role="Acting CEO, Kenya Airways, 2025–26", source="APT · Nairobi · August 2026")
else:
    b3("c3_c", "04_Hangar.mp4", (2.1, 7.7), None, 3.0, crop=C_KBC, zoom=(1.0, 1.05),
       caption="Archive: Kenya Airways 787 in the hangar · " + CR_KBC)
TH = 12.0 if OPEN == "A" else 4.2   # open B already plays the rest of this answer
if OPEN != "C":
  clip("c3_02", 262.82, None, TH, crop=INSET, zoom=(1.0, 1.04),
     audio={"src": DRAFT, "ss": 262.82, "dur": TH}, caption="Source: AviaDev Africa, Nairobi",
     overlays=[{"type": "lower3", "name": "Julius Thairu", "title": "Chief Commercial & Customer Officer, Kenya Airways", "t": 0.15}])
b2("c3_m1", "03_Engine_walkaround.mp4", (0.0, 6.7), "Getting an aircraft back in the air is painstaking work.", 3.6, caption=MAINT)
b2("c3_m2", "04_Panel_open.mp4", (3.0, 8.6), "Walk-round inspections. Engine panels opened. Every check signed off.", 5.6, caption=MAINT)
b2("c3_m3", "05_Flight_deck_entry.mp4", (1.2, 6.7), "The work itself is routine. Waiting for the parts is not.", 4.0, caption=MAINT)
b2("c3_m4", "06_Cockpit_checks.mp4", (0.0, 4.05), "Until they arrive, the aircraft earns nothing, and its costs keep running.", 3.5, caption=MAINT)
b3("c3_03", "08_Ramp_terminal.mp4", (2.85, 8.6), "Meanwhile, its flights still have to be covered: by reshuffling the schedule, leasing in other aircraft, or cancelling.", 6.5,
   zoom=(1.0, 1.05), dim=0.4, caption=CR_R,
   overlays=[{"type": "stat", "t": 0.3, "pos": [110, 760], "size": 84, "label": "The knock-on effect",
              "values": [{"value": "Reshuffle", "t": 2.4}, {"value": "Lease in", "t": 3.4}, {"value": "Cancel", "t": 4.6}]}])
b3("c3_q", "08_Ramp_terminal.mp4", (13.0, 14.95), "Every option costs money. And passengers notice.", 2.6, zoom=(1.0, 1.05),
   caption=CR_R)
if OPEN == "A":   # opens B and C use Mendis in the cold open
  clip("c3_mendis", 154.95, None, 4.85, crop=INSET, zoom=(1.0, 1.04),
     audio={"src": DRAFT, "ss": 154.95, "dur": 4.75}, caption="Source: AviaDev Africa",
     overlays=[{"type": "lower3", "name": "Sean Mendis", "title": "Aviation consultant", "t": 0.15}])
# the squeeze, over moving aircraft (V4 had it on a navy card)
b3("c3_04a", "13_KQ_apron.mp4", (0.0, 1.9), "Grounded aircraft create a financial squeeze:", 3.0, crop=C_APT_B,
   zoom=(1.0, 1.05), dim=0.25, caption=CR_APT, nat=nat("13_KQ_apron.mp4", 0.0, 1.9, lufs=-32),
   overlays=[{"type": "chain", "t": 0.6, "dt": 1.4, "steps": ["Aircraft\ngrounded", "Fewer seats\nto sell", "Less\nrevenue", "Costs keep\nrunning"]}])
b3("c3_04b", "13_KQ_apron.mp4", (8.0, 10.9), "fewer seats to sell, less revenue, and costs that keep running.", 4.0, crop=C_APT_B,
   zoom=(1.0, 1.05), dim=0.25, caption=CR_APT, nat=nat("13_KQ_apron.mp4", 8.0, 2.9, lufs=-32),
   overlays=[{"type": "chain", "t": -1.2, "dt": 1.4, "steps": ["Aircraft\ngrounded", "Fewer seats\nto sell", "Less\nrevenue", "Costs keep\nrunning"]}])
# fleet status as a dated timeline: confirmed returns in white, the target in grey and labelled as a target
b3("c3_05", "04_Hangar.mp4", (7.8, 10.55), "One Dreamliner came back in July 2025. Another return was announced in May 2026.", 4.0, crop=C_KBC,
   zoom=(1.0, 1.05), dim=0.35, caption="Archive: Kenya Airways 787 in the hangar · " + CR_KBC,
   overlays=[{"type": "stat", "t": 0.2, "pos": [110, 720], "size": 84, "label": "Dreamliners back in service",
              "values": [{"value": "Jul 2025", "small": "1 returns", "t": 0.3},
                         {"value": "May 2026", "small": "1 more (reported)", "t": 3.0}]}])
b3("c3_05b", "04_Hangar.mp4", (0.0, 2.0), "But in November, the board said restoring the full fleet was a priority for 2027.", 4.0, crop=C_KBC,
   zoom=(1.0, 1.05), dim=0.35, caption="Archive: Kenya Airways 787 in the hangar · " + CR_KBC + " · Fleet status: company statements",
   overlays=[{"type": "stat", "t": 0.0, "pos": [110, 720], "size": 84, "label": "Dreamliners back in service",
              "values": [{"value": "Jul 2025", "small": "1 returns", "t": -1.0},
                         {"value": "May 2026", "small": "1 more (reported)", "t": -1.0},
                         {"value": "2027", "small": "Target: full fleet", "color": "grey", "t": 1.6}]}])

# ---------------- CH4 What Ethiopian's scale buys
chapter("c4_00", 3, (375.0, 384.9), "Some 1,170 kilometres to the north, Ethiopian Airlines has just had a record year.", crop=STILL, speed=0.5,
        caption="Photo: Captain Raju / Wikimedia Commons (CC0)")
add("c4_01", "m_locator", "Two neighbouring hubs, competing for many of the same passengers.", 5.0,
    bg="paper", highlight=["KEN", "ETH"], label=" ", zoom=0.5,
    cities=[{"name": "Addis Ababa", "lon": 38.74, "lat": 9.03, "t": 0.8, "side": "right"},
            {"name": "Nairobi", "lon": 36.82, "lat": -1.29, "t": 1.2, "side": "right"}],
    link="≈1,170 km", link_t=2.0, caption="Natural Earth")
add("c4_02", "m_hub", "Ethiopian's model is the hub. A passenger flying from Lusaka to Frankfurt changes planes in Addis Ababa. The more connections it offers, the easier it is to fill every aircraft.", 8.0,
    title="How a hub sells connections", subtitle="Illustrative: a selection of Ethiopian Airlines destinations",
    hub="Addis Ababa", path=["Lusaka", "Frankfurt"], path_t=3.6,
    spokes=["London", "Frankfurt", "Dubai", "Beijing", "Johannesburg", "Lusaka", "Nairobi", "Lagos", "Accra", "Washington"])
inset("c4_t", "09_Tasew_hub.mp4", 10.3, 9.3, C_TASEW, name="Mesfin Tasew Bekele",
      role="then Group CEO, Ethiopian Airlines", source="CNBC Africa · Africa Prosperity Dialogues, Accra · Jan–Feb 2025")
add("c4_03", "m_versus", "In its 2025/26 financial year, Ethiopian earned 9.1 billion dollars, up 20%. Kenya Airways' 2025 income was about 1.25 billion. Ethiopian carried about 20.7 million passengers; Kenya Airways, 4.6 million.", 11.0,
    title="Kenya Airways vs Ethiopian Airlines", subtitle="Latest full financial year",
    note="KQ: year to Dec 2025, at ≈KSh 129/US$. Ethiopian: year to June 2026, no profit figure disclosed. Source: company results",
    heads=["Kenya Airways · 2025", "Ethiopian · 2025/26"],
    rows=[{"label": "Revenue (US$)", "a": "≈ $1.25B", "b": "$9.1B", "t": 1.0},
          {"label": "Passengers", "a": "4.6M", "b": "20.7M", "t": 6.2},
          {"label": "Cargo (tonnes)", "a": "64,800", "b": "897,000", "t": 10.4}])
b3("c4_s", "10_Addis_sorter.mp4", (1.0, 7.7), "And cargo. Ethiopian moved almost 900,000 tonnes in 2025/26, about 14 times Kenya Airways' 65,000.", 6.0,
   crop=C_SORTER, zoom=(1.0, 1.05), dim=0.35, caption="Ethiopian Airlines cargo terminal, Addis Ababa · Footage: CGTN Africa",
   overlays=[{"type": "stat", "t": 1.2, "pos": [110, 760], "size": 120, "label": "Ethiopian cargo · 2025/26",
              "values": [{"value": "897,000 t", "t": 0.2}]}])
clip("c4_06", 378.0, "Ethiopian's size is clear. Its profitability is harder to judge. It didn't disclose a profit figure for the year, and its costs grew faster than its revenue: up 25%, against 20%.", 8.0,
     crop=[560, 120, 1160, 458], speed=0.5, zoom=(1.08, 1.0), dim=0.35, caption="Photo: Captain Raju / Wikimedia Commons (CC0) · Data: Ethiopian Airlines, via Aviation Week",
     overlays=[{"type": "stat", "t": 5.0, "pos": [110, 720], "size": 96, "label": "Ethiopian · 2025/26 vs 2024/25",
                "values": [{"value": "+20%", "small": "Revenue", "t": 0.2}, {"value": "+25%", "small": "Costs", "neg": True, "t": 1.0}]}])

# ---------------- CH5 Can the next turnaround last?
chapter("c5_00", 4, (47.3, 51.25), "First, the bad news: 2026 has been even harder.", speed=0.75)
FUEL_ID = {"type": "loc", "text": "Illustrative footage", "sub": "Boeing 747 refuelling, not a Kenya Airways aircraft", "t": 0.1}
b3("c5_01a", "11_Fuel.mp4", (0.2, 3.8), "In 2026, war in the Middle East sent jet fuel prices soaring.", 3.0, zoom=(1.0, 1.05),
   caption="Footage: Pilot Obet", nat=nat("11_Fuel.mp4", 0.2, 3.6, lufs=-30), overlays=[FUEL_ID])
clip("c5_01b", (23.4, 27.1), "In late March, Kenya had less than two months of jet fuel in stock.", 4.0,
     crop=[560, 60, 1160, 645], zoom=(1.0, 1.04), speed=0.6, overlays=[{"type": "loc", "text": "Kenya · March 2026", "t": 0.1}])
KIT3 = dict(name="Kiprono Kittony", role="Chairman, Kenya Airways", source="APT · Nairobi · August 2026")
inset("c5_k1", "12_Kittony.mp4", 2.55, 8.45, C_APT_IV, **KIT3)
# L-cut: his fuel answer continues over refuelling detail, then back to his face for the numbers' end
b3("c5_k2", "11_Fuel.mp4", (3.8, 7.4), None, 6.9, dur=6.9, zoom=(1.0, 1.05),
   caption="Footage: Pilot Obet", overlays=[FUEL_ID],
   audio=bite("12_Kittony.mp4", 18.1, 11.95), nat=nat("11_Fuel.mp4", 3.8, 3.6, lufs=-30))
inset("c5_k3", "12_Kittony.mp4", 25.0, 5.05, C_APT_IV, sound=False, **KIT3)
add("c5_02", "m_bars", "In the first half of 2026, Kenya Airways' fuel bill rose from about 17.5 billion shillings to about 29 billion. Higher revenue couldn't cover that.", 8.0,
    title="Kenya Airways: fuel costs", subtitle="KSh billions, first half (January–June)",
    note="Source: Kenya Airways H1 2026 results (rounded)",
    items=[{"label": "H1 2025", "value": 17.5, "text": "≈ KSh 17.5B", "t": 0.6, "color": "grey"},
           {"label": "H1 2026", "value": 29.0, "text": "≈ KSh 29B", "t": 3.0, "color": "red"}],
    sfx=[{"type": "tick", "t": 3.6}])
add("c5_03", "m_doc", "The result: a 16.1 billion shilling loss in six months, up from 12.2 billion a year earlier.", 5.0,
    source="Citizen Digital", doc_date="25 August 2026",
    headline="Kenya Airways losses surge to *Ksh.16.1B*", hl_t=1.0,
    caption="Half-year results, January–June 2026", sfx=[{"type": "whoosh", "t": 0.0}])

b3("c5_03b", "01_KQ_taxi.mp4", (4.35, 7.25), "Then, in November, came a profit warning: 2026 would be at least 25% worse.", 6.0,
   crop=C_TAXI, zoom=(1.0, 1.05), dim=0.45, caption=CR_R + " · Kenya Airways profit warning, Nov 2026",
   overlays=[{"type": "stat", "t": 2.0, "pos": [110, 700], "size": 150, "label": "Profit warning · FY2026 vs FY2025",
              "values": [{"value": "≥ 25% worse", "small": "vs FY2025, itself a KSh 17.2B loss", "neg": True, "t": 0.2}]}])
add("c5_05", "m_stats", "So what is it doing about it? The government, which owns 48.9% of the airline, approved 350 million dollars of financing in October, to be paid in stages. And the airline wants about 1.5 billion dollars from a strategic investor by mid-2027.", 13.0,
    title="Fixing the balance sheet", note="Sources: Kenyan Cabinet, 9 Oct 2026; Reuters, Nov 2026. Disbursement of the $350M not publicly confirmed as of Dec 2026",
    items=[{"value": "48.9%", "label": "Government\nownership", "t": 2.2, "color": "white"},
           {"value": "$350M", "label": "APPROVED, Oct 2026\nPaid in stages;\nreceipt not confirmed", "t": 4.6},
           {"value": "$1.5B", "label": "SOUGHT\nStrategic investor,\nby mid-2027", "t": 10.0, "color": "grey"}])
b3("c5_km1", "14_Hangar_wide.mp4", (0.0, 6.75), "Management's first target was the fleet.", 7.0, dur=7.0, crop=C_APT_B, zoom=(1.0, 1.05),
   caption=CR_APT, audio=bite("02_Kamal_fleet.mp4", 5.2, 11.6, offset=3.4), nat=nat("14_Hangar_wide.mp4", 0.0, 6.75, lufs=-30))
inset("c5_km2", "02_Kamal_fleet.mp4", 8.8, 8.0, C_APT_IV, sound=False, name="George Kamal",
      role="Acting CEO, Kenya Airways, 2025–26", source="APT · Nairobi · August 2026")
clip("c5_06", (2.3, 9.0), "And it's doing all this under its third chief executive in a year. Allan Kilavuka left in December 2025.", 5.0,
     crop=[400, 60, 1120, 465], zoom=(1.0, 1.04), dim=0.2, caption="Allan Kilavuka · Footage: Kenya Airways",
     overlays=[{"type": "stat", "t": 0.3, "pos": [110, 720], "size": 84, "label": "Kenya Airways: chief executives",
                "values": [{"value": "Dec 2025", "small": "Kilavuka leaves", "t": 3.0}]}])
add("c5_06b", "m_doc", "His successor, George Kamal, resigned weeks after that interview. Habil Waswani, the company secretary, has been acting CEO since mid-September, while the board looks for a permanent one.", 6.0,
    source="The Star", doc_date="1 September 2026",
    headline="Kenya Airways appoints Habil Waswani as acting CEO as *Kamal exits*", hl_t=1.0,
    caption="Headline retyped, not a screenshot", sfx=[{"type": "whoosh", "t": 0.0}])
clip("c5_08", 542.45, None, 12.3, crop=INSET, zoom=(1.0, 1.04),
     audio={"src": DRAFT, "ss": 542.45, "dur": 12.3}, caption="Source: AviaDev Africa, Nairobi",
     overlays=[{"type": "lower3", "name": "Julius Thairu", "title": "Chief Commercial & Customer Officer, Kenya Airways", "t": 0.15}])
add("c5_09", "m_stats", "So here's what to watch. How many aircraft are actually flying. Whether the airline makes an operating profit without help from the exchange rate. Whether that profit survives its financing costs. And whether the business brings in cash.", 13.0,
    title="Four things to watch", grid=True,
    items=[{"value": "01", "label": "Aircraft\nin service", "t": 1.4},
           {"value": "02", "label": "Operating profit\nwithout FX help", "t": 3.4},
           {"value": "03", "label": "Financing\ncosts", "t": 7.4},
           {"value": "04", "label": "Cash from\noperations", "t": 9.8}])
V_END = "Kenya Airways has shown it can return to profit. What it hasn't shown is that it can stay there when the shilling weakens, fuel prices rise or aircraft stop flying."
b2("c5_10", "01_Taxi_wide.mp4", (0.0, 8.0), V_END, 8.0, dur=dur_for(V_END, 8.0) + 2.2,   # 2 s of aircraft sound after the last word
   zoom=(1.0, 1.08), dim=0.15, caption=CR_C, nat=nat("13_KQ_apron.mp4", 0.0, 4.0, lufs=-27, fade=0.8, offset=dur_for(V_END, 8.0) - 1.6))
add("c5_11", "m_end", None, 14.0, dur=14.0, bug=False,
    lines=["Thanks for watching.", "Sources and credits are in the description."])

ep = {k: v for k, v in intro.items() if k != "shots"}
ep["slice"] = "kq01_full"
ep["shots"] = shots
hdr = """# Kenya Airways, full episode (CNBC-style). Generated by tools/build_kq_full.py — edit that script, not this file.
# Cold open = intro.yaml. Narration lines are in `vo` (record them; see RECORDING_FULL.md); soundbites play from the draft.
# Facts verified 2026-12-16 (see FACTS.md).
"""
yaml.safe_dump(ep, open(R + 'episodes/kq01/full.yaml', 'w'), sort_keys=False, allow_unicode=True, width=140)
open(R + 'episodes/kq01/full.yaml', 'r+').write  # noqa
txt = open(R + 'episodes/kq01/full.yaml').read()
open(R + 'episodes/kq01/full.yaml', 'w').write(hdr + txt)
tot = sum(s["dur"] for s in shots)
words = sum(len(s["vo"]["en"].split()) for s in shots if s.get("vo"))
print(f"{len(shots)} shots, {tot/60:.1f} min, {words} narration words")
