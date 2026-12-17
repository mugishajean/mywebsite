"""YouTube description for kq01: chapter timestamps from the render's EDL, plus sources and credits.
Usage: python3 tools/kq_description.py build/kq01_full_en_edl.csv episodes/kq01/DESCRIPTION.md"""
import csv, sys

rows = list(csv.DictReader(open(sys.argv[1])))
start = {r["id"]: float(r["start"]) for r in rows}
chap = [(next((k for k in ("c01","a01") if k in start), "o00"), "Back in the red"), ("o07", "The comeback"), ("c2_00", "Where the profit went"),
        ("c3_00", "Grounded"), ("c4_00", "The Ethiopian advantage"),
        ("c5_00", "Can the turnaround last?")]


def ts(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


lines = ["Kenya Airways Finally Made a Profit. Then It Lost KSh 17 Billion.", "",
         "In 2024 Kenya Airways posted its first annual profit in more than a decade. In 2025 it lost KSh 17.2 billion. "
         "We break down what went wrong: the exchange rate, the grounded Dreamliners, the cost structure, "
         "and what Ethiopian Airlines' scale buys it.", "", "Chapters"]
lines += [f"{ts(0 if i == 0 else start[i_])} {name}" for i, (i_, name) in enumerate(chap)]
lines += ["", "Sources",
          "• Kenya Airways audited results, FY2023, FY2024 and FY2025; half-year results, H1 2026",
          "• Citizen Digital, \"Kenya Airways losses surge to Ksh.16.1B\", 25 August 2026",
          "• Reuters reporting on Kenya Airways funding plans, November 2026",
          "• Kenya Cabinet announcement on shareholder financing, October 2026",
          "• Ethiopian Airlines Group results, financial year 2025/26",
          "• Reuters, \"Kenya Airways posts $138 million pre-tax loss in 2025\", 24 March 2026",
          "• Jet-fuel stock levels: The Star, Capital FM and Reuters, March 2026",
          "MJF calculations (pre-tax result without FX gain; US$ conversion at ≈KSh 129/US$; Nairobi–Addis distance) are labelled on screen.",
          "", "Interviews and footage",
          "• Julius Thairu, Kenya Airways, at AviaDev Africa, Nairobi (used with permission)",
          "• Sean Mendis, aviation consultant (used with permission)",
          "• George Kamal (acting CEO, Kenya Airways, Dec 2025–Sept 2026) and Kiprono Kittony (chairman), interviewed by APT, August 2026 (used with permission)",
          "• Mary Mwenga (CFO, Kenya Airways) and Kenya Airways footage: Reuters, March 2026 (used with permission)",
          "• Leonard Khafafa, aviation consultant, and Kenya Airways footage: KBC Business (used with permission)",
          "• Mesfin Tasew Bekele (then Group CEO, Ethiopian Airlines): CNBC Africa, Africa Prosperity Dialogues, Accra, 2025 (used with permission)",
          "• Ethiopian Airlines cargo terminal footage: CGTN Africa (used with permission)",
          "• Illustrative refuelling footage (Boeing 747): Pilot Obet (used with permission)",
          "• Kenya Airways apron and hangar footage: APT (used with permission)",
          "• Opening shot (archive Kenya Airways Boeing 777): Reuters (used with permission)",
          "• Kenya Airways b-roll courtesy of Kenya Airways, including the KQ People Series and \"From Farm to Flight: The KQ Fresh Customer Journey\"",
          "• Additional JKIA footage: [creator C credit pending], [creator D credit pending]",
          "• Ethiopian Airlines Boeing 787 photo: Captain Raju / Wikimedia Commons (CC0)",
          "• Map data: Natural Earth (public domain)", "",
          "Fonts: Libre Franklin, Newsreader, Bebas Neue (SIL Open Font License)."]
open(sys.argv[2], "w").write("\n".join(lines) + "\n")
print("\n".join(lines[:12]))
