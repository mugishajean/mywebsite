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
OPEN = (sys.argv[1] if len(sys.argv) > 1 else "A").upper()   # A = Kamal cold open (master), B = v3 Thairu/Mendis open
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

(open_a if OPEN == "A" else open_b)()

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
   zoom=(1.0, 1.05), caption=CR_R, audio=bite("05_Shilling.mp4", 0.0, 5.95, offset=4.2))   # J-cut: "That gain in the shilling..." starts 1 s before his face
inset("c1_04c", "05_Shilling.mp4", 1.0, 4.7, C_KHAFAFA, name="Leonard Khafafa", role="Aviation consultant",
      source="KBC Business · March 2025", sound=False)
add("c1_05", "m_bars", "In 2023, a weak shilling cost Kenya Airways 15 billion shillings in exchange losses. In 2024, the shilling strengthened, and that loss turned into a 10.6 billion shilling gain.", 9.0,
    title="Foreign-exchange gain / loss", subtitle="KSh billions, full financial years",
    note="Source: Kenya Airways FY2023 and FY2024 results",
    items=[{"label": "FY2023", "value": -15.0, "text": "−KSh 15.0B", "t": 1.6},
           {"label": "FY2024", "value": 10.6, "text": "+KSh 10.6B", "t": 5.4}],
    sfx=[{"type": "tick", "t": 2.2}, {"type": "tick", "t": 6.0}])
add("c1_06", "m_number", "Take that gain out, and Kenya Airways would still have made a pre-tax loss of about five billion shillings. The recovery was real. But the exchange rate flattered it.", 8.0,
    value=5.0, decimals=1, prefix="≈ −KSh ", suffix="B", count=0, color="red", t=0.3,
    label="FY2024 pre-tax result without the FX gain", label_t=0.6,
    caption="MJF calculation: pre-tax profit KSh 5.5B minus FX gain KSh 10.6B")

# ---------------- CH2 Where the profit went
chapter("c2_00", 1, (57.8, 60.4), "Then came 2025.", speed=0.7)
b3("c2_00b", "08_Ramp_terminal.mp4", (15.3, 16.95), None, 1.95, zoom=(1.0, 1.04),
   caption="Kenya Airways results briefing, Nairobi, March 2026 · " + CR_R)
add("c2_01", "m_bars", "Total income fell 14%, from 188.5 billion shillings to 161.5 billion. That's 27 billion shillings gone in a single year.", 7.0,
    title="Kenya Airways: total income", subtitle="KSh billions, full financial years",
    note="Source: Kenya Airways FY2024 and FY2025 results",
    items=[{"label": "FY2024", "value": 188.5, "text": "KSh 188.5B", "t": 0.4, "color": "grey"},
           {"label": "FY2025", "value": 161.5, "text": "KSh 161.5B", "t": 2.2, "color": "red"}])
add("c2_02", "m_bars", "Kenya Airways did cut costs, by about five billion shillings. But for every shilling it saved, it lost more than five in income.", 8.0,
    title="2025: what Kenya Airways lost vs what it saved", subtitle="Change vs FY2024, KSh billions",
    note="Source: Kenya Airways FY2025 results. Operating costs ≈ KSh 167B (−3%)",
    items=[{"label": "Cost savings", "value": 4.9, "text": "≈ +KSh 5B", "t": 0.6, "color": "teal"},
           {"label": "Lost income", "value": -27.0, "text": "−KSh 27.0B", "t": 3.2}])
add("c2_03", "m_text", "That's because most of an airline's costs are fixed in the short run. Aircraft leases, loan repayments, maintenance contracts, staff. You pay them whether the plane is flying or sitting in a hangar.", 9.0,
    kicker="Why costs didn't fall",
    lines=[{"text": "Most airline costs are", "t": 0.3}, {"text": "*fixed* in the short run.", "t": 0.9},
           {"text": "Leases. Loans. Maintenance. Staff.", "t": 3.8}],
    size=96)
b2("c2_04a", "10_Night_arrival.mp4", (0.0, 1.2), "And Kenya Airways flew less.", 2.0, caption=CR_D,
   overlays=[{"type": "loc", "text": "Jomo Kenyatta International Airport", "sub": "Nairobi, Kenya", "t": 0.05}])
b3("c2_04", "08_Ramp_terminal.mp4", (8.7, 12.5), "Capacity fell 18%. Passengers fell 13%, to about 4.6 million.", 5.0,
   dim=0.4, caption=CR_R + " · Data: Kenya Airways FY2025 results",
   overlays=[{"type": "stat", "t": 0.3, "pos": [110, 700], "size": 110, "label": "Kenya Airways · 2025 vs 2024",
              "values": [{"value": "−18%", "small": "Capacity", "neg": True, "t": 0.6},
                         {"value": "−13%", "small": "Passengers", "neg": True, "t": 1.8}]}])
clip("c2_05", (1.0, 2.2), "Part of the reason was sitting in the hangar. We'll come back to that.", 3.5, zoom=(1.0, 1.05), speed=0.9)
add("c2_06", "m_bars", "So an operating profit of 16.6 billion shillings became an operating loss of 5.6 billion.", 6.0,
    title="Kenya Airways: operating profit / loss", subtitle="KSh billions, full financial years",
    note="Source: Kenya Airways FY2023–FY2025 results",
    items=[{"label": "FY2023", "value": 10.5, "text": "KSh 10.5B", "t": 0.3, "color": "grey"},
           {"label": "FY2024", "value": 16.6, "text": "KSh 16.6B", "t": 0.6, "color": "grey"},
           {"label": "FY2025", "value": -5.6, "text": "−KSh 5.6B", "t": 2.6}])
add("c2_07", "m_bars", "Then add the cost of the airline's debt: 12.4 billion shillings in finance costs. That's how you get to a 17.2 billion shilling loss.", 8.0,
    title="From operating loss to net loss, FY2025", subtitle="KSh billions",
    note="Source: Kenya Airways FY2025 results. Other items and tax: +KSh 0.8B",
    items=[{"label": "Operating loss", "value": -5.6, "text": "−KSh 5.6B", "t": 0.4, "color": "grey"},
           {"label": "Finance costs", "value": -12.4, "text": "−KSh 12.4B", "t": 1.6, "color": "grey"},
           {"label": "Net loss", "value": -17.2, "text": "−KSh 17.2B", "t": 4.6}],
    sfx=[{"type": "tick", "t": 5.2}])

# ---------------- CH3 Keeping the fleet flying
chapter("c3_00", 2, (43.6, 46.95), "The biggest single problem was the fleet.", speed=0.8)
b3("c3_a", "08_Ramp_terminal.mp4", (0.0, 2.7), "In March 2026, the airline's finance chief explained why.", 3.0, zoom=(1.0, 1.06),
   caption=CR_R)
# Treatment A: Reuters 910x512 interview, full frame, original sound
b3("c3_b", "07_Parts.mp4", (0.0, 7.3), None, 7.3, dur=7.3, zoom=(1.0, 1.03),
   audio=bite("07_Parts.mp4", 0.0, 7.3), caption="Source: Reuters · Nairobi, March 2026",
   overlays=[{"type": "lower3", "name": "Mary Mwenga", "title": "Chief Financial Officer, Kenya Airways", "t": 0.2}])
b3("c3_c", "04_Hangar.mp4", (2.1, 7.7), "The shortage hit its Dreamliners hardest.", 3.0, crop=C_KBC, zoom=(1.0, 1.05),
   caption="Archive: Kenya Airways 787 in the hangar · " + CR_KBC)
add("c3_01", "m_dots", "In the first half of 2025, three of Kenya Airways' nine Boeing 787s were grounded, waiting for engines and parts. That's a third of its long-haul fleet.", 9.0,
    total=9, highlight=3, cols=9, hl_t=1.2, label="Boeing 787-8s temporarily grounded · H1 2025", label_t=2.0,
    caption="Source: Kenya Airways FY2025 results. Engines: GE GEnx")
TH = 12.0 if OPEN == "A" else 4.2   # open B already plays the rest of this answer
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
if OPEN == "A":   # open B uses Mendis in the cold open
  clip("c3_mendis", 154.95, None, 4.85, crop=INSET, zoom=(1.0, 1.04),
     audio={"src": DRAFT, "ss": 154.95, "dur": 4.75}, caption="Source: AviaDev Africa",
     overlays=[{"type": "lower3", "name": "Sean Mendis", "title": "Aviation consultant", "t": 0.15}])
add("c3_04", "m_cycle", "And the problem feeds on itself. Grounded aircraft mean fewer seats to sell. Fewer seats mean less cash coming in. And less cash makes it harder to pay for the parts and leases that would put aircraft back in the air.", 12.0,
    title="A loop that feeds itself", t0=1.8, dt=2.2,
    steps=["Aircraft\ngrounded", "Fewer seats\nto sell", "Less cash\ncoming in", "Harder to pay for\nparts and leases"])
clip("c3_05", (30.15, 32.0), "One Dreamliner returned in July 2025. The airline said it expected two of the three back in service by mid-June 2026.", 5.0,
     zoom=(1.0, 1.06), speed=0.8, dim=0.3,
     overlays=[{"type": "stat", "t": 0.5, "pos": [110, 760], "size": 96, "label": "Back in service",
                "values": [{"value": "1 of 3", "small": "July 2025", "t": 0.2}, {"value": "2 of 3", "small": "Target: mid-June 2026", "t": 2.4}]}])

# ---------------- CH4 What Ethiopian's scale buys
chapter("c4_00", 3, (375.0, 384.9), "Some 1,170 kilometres to the north, Ethiopian Airlines has just had a record year.", crop=STILL, speed=0.5,
        caption="Photo: Captain Raju / Wikimedia Commons (CC0)")
add("c4_01", "m_locator", "Two neighbouring hubs, competing for many of the same passengers.", 5.0,
    bg="paper", highlight=["KEN", "ETH"], label=" ", zoom=0.5,
    cities=[{"name": "Addis Ababa", "lon": 38.74, "lat": 9.03, "t": 0.8, "side": "right"},
            {"name": "Nairobi", "lon": 36.82, "lat": -1.29, "t": 1.2, "side": "right"}],
    link="≈1,170 km", link_t=2.0, caption="Natural Earth")
inset("c4_t", "09_Tasew_hub.mp4", 10.3, 9.3, C_TASEW, name="Mesfin Tasew Bekele",
      role="then Group CEO, Ethiopian Airlines", source="CNBC Africa · Africa Prosperity Dialogues, Accra · Jan–Feb 2025")
add("c4_02", "m_hub", "That's the model. A passenger flying from Lusaka to Frankfurt changes planes in Addis Ababa. Every route added to the hub creates new combinations to sell, and that helps fill every flight. At Ethiopian, the scale that builds is enormous.", 11.0,
    title="How a hub sells connections", subtitle="Illustrative: a selection of Ethiopian Airlines destinations",
    hub="Addis Ababa", path=["Lusaka", "Frankfurt"], path_t=3.6,
    spokes=["London", "Frankfurt", "Dubai", "Beijing", "Johannesburg", "Lusaka", "Nairobi", "Lagos", "Accra", "Washington"])
add("c4_03", "m_versus", "In its 2025/26 financial year, Ethiopian earned 9.1 billion dollars, up 20%. Kenya Airways' 2025 income was about 1.25 billion. Ethiopian carried about 20.7 million passengers; Kenya Airways, 4.6 million.", 11.0,
    title="Kenya Airways vs Ethiopian Airlines", subtitle="Latest full financial year",
    note="KQ: year to Dec 2025, converted at ≈KSh 129/US$. Ethiopian: year to June 2026. Source: company results",
    heads=["Kenya Airways · 2025", "Ethiopian · 2025/26"],
    rows=[{"label": "Revenue (US$)", "a": "≈ $1.25B", "b": "$9.1B", "t": 1.0},
          {"label": "Passengers", "a": "4.6M", "b": "20.7M", "t": 6.2},
          {"label": "Cargo (tonnes)", "a": "64,800", "b": "897,000", "t": 10.4}])
b3("c4_s", "10_Addis_sorter.mp4", (1.0, 7.7), "And cargo. Ethiopian moved almost 900,000 tonnes in 2025/26, about 14 times Kenya Airways' 65,000.", 6.0,
   crop=C_SORTER, zoom=(1.0, 1.05), dim=0.35, caption="Ethiopian Airlines cargo terminal, Addis Ababa · Footage: CGTN Africa",
   overlays=[{"type": "stat", "t": 1.2, "pos": [110, 760], "size": 120, "label": "Ethiopian cargo · 2025/26",
              "values": [{"value": "897,000 t", "t": 0.2}]}])
add("c4_06", "m_text", "Ethiopian also earns money maintaining other airlines' aircraft, and it is building a new 12.5 billion dollar airport at Bishoftu. Two caveats. Ethiopian is state-owned, and it did not publish a profit figure for the year. Scale is the advantage we can measure. Profitability isn't.", 13.0,
    kicker="Two caveats",
    lines=[{"text": "State-owned.", "t": 6.2}, {"text": "Profit for the year: *not published.*", "t": 7.6}], size=92)

# ---------------- CH5 Can the next turnaround last?
chapter("c5_00", 4, (47.3, 51.25), "First, the bad news: 2026 has been even harder.", speed=0.75)
clip("c5_01", (23.4, 27.1), "The war in the Middle East sent jet fuel prices soaring; at one point they more than doubled. In late March, Kenya had less than two months of jet fuel in stock.", 8.0,
     crop=[560, 60, 1160, 645], zoom=(1.0, 1.04), speed=0.5, dim=0.3,
     overlays=[{"type": "loc", "text": "2026", "t": 0.1}])
KIT3 = dict(name="Kiprono Kittony", role="Chairman, Kenya Airways", source="APT · Nairobi · August 2026")
inset("c5_k1", "12_Kittony.mp4", 2.55, 8.45, C_APT_IV, **KIT3)
# L-cut: his fuel answer continues over refuelling detail, then back to his face for the numbers' end
b3("c5_k2", "11_Fuel.mp4", (0.2, 7.4), None, 6.9, dur=6.9, zoom=(1.0, 1.05),
   caption="Illustrative: Boeing 747 refuelling · Footage: Pilot Obet",
   audio=bite("12_Kittony.mp4", 18.1, 11.95), nat=nat("11_Fuel.mp4", 0.2, 6.9, lufs=-30))
inset("c5_k3", "12_Kittony.mp4", 25.0, 5.05, C_APT_IV, sound=False, **KIT3)
add("c5_02", "m_bars", "In the first half of 2026, Kenya Airways' fuel bill rose from about 17.5 billion shillings to about 29 billion. Higher revenue couldn't cover that.", 8.0,
    title="Kenya Airways: fuel costs", subtitle="KSh billions, first half (January–June)",
    note="Source: Kenya Airways H1 2026 results (rounded)",
    items=[{"label": "H1 2025", "value": 17.5, "text": "≈ KSh 17.5B", "t": 0.6, "color": "grey"},
           {"label": "H1 2026", "value": 29.0, "text": "≈ KSh 29B", "t": 3.0, "color": "red"}],
    sfx=[{"type": "tick", "t": 3.6}])
add("c5_03", "m_doc", "The result: a 16.1 billion shilling loss in six months, up from 12.2 billion a year earlier. And the airline has warned that its full-year 2026 results will be at least 25% worse than 2025's. So what is the airline doing about it?", 10.0,
    source="Citizen Digital", doc_date="25 August 2026",
    headline="Kenya Airways losses surge to *Ksh.16.1B*", hl_t=1.0,
    caption="Half-year results, January–June 2026", sfx=[{"type": "whoosh", "t": 0.0}])

add("c5_05", "m_stats", "The government owns 48.9% of the airline. In October, Kenya's cabinet approved 350 million dollars in shareholder financing. And in November, the chairman told Reuters that Kenya Airways wants about 1.5 billion dollars in equity and debt from a strategic investor, by mid-2027.", 13.0,
    title="Fixing the balance sheet", note="Sources: Kenya Airways; Kenyan Cabinet, Oct 2026; Reuters, Nov 2026",
    items=[{"value": "48.9%", "label": "Government\nstake", "t": 0.6, "color": "white"},
           {"value": "$350M", "label": "Shareholder financing\napproved, Oct 2026", "t": 3.4},
           {"value": "$1.5B", "label": "Equity + debt sought\nby mid-2027", "t": 7.6}])
b3("c5_km1", "14_Hangar_wide.mp4", (0.0, 6.75), "Management's first target is the fleet.", 7.0, dur=7.0, crop=C_APT_B, zoom=(1.0, 1.05),
   caption=CR_APT, audio=bite("02_Kamal_fleet.mp4", 5.2, 11.6, offset=3.4), nat=nat("14_Hangar_wide.mp4", 0.0, 6.75, lufs=-30))
inset("c5_km2", "02_Kamal_fleet.mp4", 8.8, 8.0, C_APT_IV, sound=False, name="George Kamal",
      role="Acting CEO, Kenya Airways, 2025–26", source="APT · Nairobi · August 2026")
add("c5_06", "m_text", "Weeks after that interview, George Kamal resigned. Habil Waswani has been acting CEO since September, while the board searches for a permanent one.", 6.0,
    kicker="Leadership", lines=[{"text": "Acting CEO", "t": 1.2}, {"text": "*Habil Waswani*", "t": 1.8}, {"text": "since September 2026", "t": 2.6}], size=96)
b3("c5_07", "01_KQ_taxi.mp4", (4.35, 7.25), "And the forces that broke the last recovery haven't gone away: fuel prices, engine parts, and the exchange rate.", 6.0,
   crop=C_TAXI, zoom=(1.0, 1.05), dim=0.4, caption=CR_R,
   overlays=[{"type": "stat", "t": 0.3, "pos": [110, 760], "size": 84, "label": "Still in play",
              "values": [{"value": "Fuel", "t": 2.6}, {"value": "Engine parts", "t": 3.3}, {"value": "The shilling", "t": 4.2}]}])
clip("c5_08", 542.45, None, 12.3, crop=INSET, zoom=(1.0, 1.04),
     audio={"src": DRAFT, "ss": 542.45, "dur": 12.3}, caption="Source: AviaDev Africa, Nairobi",
     overlays=[{"type": "lower3", "name": "Julius Thairu", "title": "Chief Commercial & Customer Officer, Kenya Airways", "t": 0.15}])
add("c5_09", "m_stats", "So here's what to watch. How many aircraft are actually flying. Whether the airline makes an operating profit without help from the exchange rate. Whether that profit survives its financing costs. And whether the business brings in cash.", 13.0,
    title="Four things to watch",
    items=[{"value": "01", "label": "Aircraft\nin service", "t": 1.4},
           {"value": "02", "label": "Operating profit\nwithout FX help", "t": 3.4},
           {"value": "03", "label": "Financing\ncosts", "t": 7.4},
           {"value": "04", "label": "Cash from\noperations", "t": 9.8}])
b2("c5_10", "01_Taxi_wide.mp4", (2.0, 8.0), "Kenya Airways has proved it can have a good year. The test now is whether it can have a second one.", 6.5,
   zoom=(1.0, 1.08), dim=0.2, caption=CR_C)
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
