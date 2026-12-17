# Kenya Airways V4: edit notes

Built from the V4 review. V3 is preserved: `episodes/kq01/full_v3.yaml` (shot list), the V3 renders in git history (commit 124b864), and `python3 tools/build_kq_full.py A|B` still builds the V3 openings.

- Builder: `python3 tools/build_kq_full.py` (default is now opening **C**).
- Recording script: `python3 tools/recording_full.py episodes/kq01/full.yaml episodes/kq01/RECORDING_FULL.md <header.md>`.

## 1. What changed

| Area | V3 | V4 |
|---|---|---|
| Opening | A: Kamal, 15 s statement, title ≈0:35 | **C**: 777 water salute with natural sound → hangar with Thairu starting → Thairu full frame → Mendis (six-hour delay) → cabin + VO → profit-to-loss bars + VO → 787 take-off + "What went wrong?" → title at **≈0:27** |
| Kamal "aircraft still on the ground" | Cold open | Ch3 (c3_c J-cut over the hangar, c3_k inset). No Kamal excerpt is used twice |
| Ch1 FX adjustment | Large "−5.0" card | **Waterfall**: reported pre-tax +5.5 → less FX gain −10.6 → ≈ −5.0, labelled "illustrative adjustment", "all else being equal" |
| Ch2 cost story | Generic fixed-cost card | **Cost waterfall**: direct costs −25.5, fleet ownership +6.7, other operating +14.0, net ≈ −4.9 saved; VO says the other-costs rise is mostly the missing 2024 FX gain |
| Ch2 reconciliation | Three separate bars | **Reconciled waterfall**: operating loss −5.6 → finance costs −12.4 → interest income +0.1 → pre-tax −17.9 → tax credit +0.8 → net −17.2 |
| Ch3 fleet | Nine dots | 3×3 **aircraft silhouettes**, three turn amber, "33% of the Dreamliner fleet" |
| Ch3 loop | Circular feedback loop with a causal claim | **Four-step chain** (grounded → fewer seats → less revenue → costs keep running), ≈11 s, no arrow back, VO "a financial squeeze" |
| Ch3 June 2026 forecast | Stated as a forecast | Split into what was said in March ("two of the three back by mid-June") and the later status ("still working to get the whole fleet flying") |
| Ch4 hub VO | "Every route… fills every flight" | More precise: more ways to fill each aircraft; one flight feeds onto dozens |
| Ch4 caveat card | 13 s, four caveats | **8 s**: "Scale: clear. Profit for the year: not published." Caveat also in the versus-chart note |
| Ch5 headline | Held for 18 s of VO | 5 s, then a separate **"≥ 25%" profit-warning** number |
| Ch5 financing | Three equal stats | **APPROVED** $350M (amber) vs **SOUGHT** $1.5B (grey) |
| Ch5 leadership | Text card | Kilavuka footage with a two-date **timeline** (Dec 2025, Sept 2026): "third chief executive in a year" |
| Ch5 four indicators | Row | **2×2 grid** |
| Ending | "can it have a second good year" | The reviewer's restrained ending: proved it can turn a profit, not yet that it can sustain one |
| Location tag | No background | Soft dark scrim (was unreadable on bright sky in the opening shot) |

## 2. Where I did not follow the review, and why

1. **"Recover the loan quote from the original KBC report at ≈03:05."** No full KBC report was ever uploaded to this project. The uploads are the draft, batch 02, batch 03, the under-30 MB export and the reference videos, and none contains the start of that sentence. 06_Loan still begins mid-sentence ("…that KQ took to acquire…"), so it is still unused, and request #6 in FOOTAGE_REQUESTS stays open. If you have that file, upload it and the clip goes into Ch5 in one pass. Confidence: high.
2. **The ending is not over a Dreamliner departure.** No clean Kenya Airways 787 departure with natural sound exists in the footage. The two 787 take-off clips are 1.8 s (KBC) and 144p (reference). The ending uses the E190 taxi (8 s), which is honest. This is footage request #1.
3. **MRO and Bishoftu dropped from the caveat card.** There are no visuals for them, and they were a digression from the profitability question. They remain in FACTS.md.
4. **"The June target slipped" is not claimed.** One 787 was reported back on 9 May 2026 (single source), and in August Kamal said the whole fleet would fly by Q1 2027. Whether "two of three by mid-June" was met is not established, so the script states what was said and what was still true five months later.
5. **M2 thumbnail ("WHAT WENT WRONG?" over a grounded Dreamliner close-up) not made.** There is no HD image of a grounded KQ Dreamliner. A 910-px archive frame of a 777 would be blurry, and the wrong aircraft. M1 stays.
6. **Opening C vs A.** I agree with the switch. A's weakness was Kamal's 15-second hesitant delivery before any number appeared. C puts the money on screen at 0:20 (c06).

## 3. Numbers to confirm before publishing (see FACTS.md)

- FY2025 cost lines (direct 127.6 → 102.0, other operating 23.9 → 37.9): consistent with the totals but taken from the brief and press coverage. Check them against the annual report PDF.
- FY2026 profit warning, "at least 25% worse": confirm the exact wording.
- Habil Waswani is still acting CEO: re-check on recording day.

## 4. Still placeholder

- Music: procedural stand-in. Replace it with a licensed track.
- Credits C and D ("credit pending") for the two screen recordings: fill these in.
- Narration: none yet. Every shot stretches to fit your read.
