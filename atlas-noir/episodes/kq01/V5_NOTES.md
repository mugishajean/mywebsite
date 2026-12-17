# Kenya Airways V5: edit notes

V4 kept as the base: same identity, thumbnail concept, five chapters, Thairu/Mendis opening and title animation. V4's shot list is in git history (commit before V5). The master is **not locked**: narration and the final mix come first.

## 1. Changes

| Area | V4 | V5 |
|---|---|---|
| Thairu false start | "show me an air- an airline" | "an air-" (source 268.00–268.30) cut while the hangar b-roll is on screen; his face is in sync (checked: 0.00 s) |
| Fleet clarifier | Only over the hangar shot | Also on Thairu's face: "Dreamliner fleet only · 3 of 9 grounded · Temporarily · H1 2025" |
| Location tag | Heavy blurred box | Smaller translucent gradient that fades out to the right |
| Opening narration | V4 lines | "In 2024, Kenya Airways made a profit: its first in more than a decade." / "A year later, it lost more than 17 billion shillings." / "So what went wrong?" Title lands at **0:27.7** |
| Ch1 FX section | FX chart straight into the waterfall (≈21 s of graphics) | Hangar footage with "Take that gain out, and the picture changes." between them |
| Ch2 middle | Waterfall → saved-vs-lost bars → operating-profit bars → net-loss waterfall (≈38 s of graphics) | Waterfall → three footage shots carrying "saved ≈5B / lost 27B / 1 to 5" as figures on footage → net-loss waterfall. The operating-profit bars are folded into the waterfall's narration. Rounding note added |
| Mwenga caption | Lost in the last fix (a code comment swallowed it) | Restored: "Source: Reuters · Nairobi, March 2026" |
| Kamal two-part answer | Join at the cut to his face; ambience jump | Join moved under the hangar b-roll with a 0.12 s crossfade and a low hangar bed across it; his face comes in 2 s later (sync checked) |
| Squeeze graphic | Navy card | Chain animated over moving apron footage |
| Fleet status | "Back in service: 1 of 3 (July 2025) / 2 of 3 (target mid-June 2026)" | Dated timeline: **Jul 2025** 1 returns · **May 2026** 1 more (reported) · **2027** in grey, "Target: full fleet" |
| Ch4 hub | Diagram ≈11 s, then the comparison table: 25 s of graphics | Diagram ≈10 s → **Tasew soundbite** → table |
| Ch4 caveat card | "Scale: clear. Profit: not published." card | Ethiopian aircraft at the gate with "+20% revenue / +25% costs". New narration: no disclosed profit, and costs grew faster than revenue |
| Ch5 fuel open | Darkened engine close-up, 8 s | Refuelling footage (labelled on screen for the whole shot: "Illustrative footage · Boeing 747 refuelling, not a Kenya Airways aircraft"), then a short, brighter engine shot for the stock line |
| Ch5 profit warning | Navy "≥ 25%" card | Over apron footage: "≥ 25% worse than FY2025, itself a loss of KSh 17.2B" |
| Ch5 financing | Approved vs sought | **APPROVED** Oct 2026, "paid in stages; receipt not confirmed" · **SOUGHT** $1.5B. The note says no disbursement has been publicly confirmed |
| Ch5 leadership | Dark Kilavuka shot under all three CEOs | Kilavuka shot only for Kilavuka (Dec 2025); then The Star's headline (1 Sept 2026, retyped) for Kamal's exit and Waswani |
| "Still in play" | Separate shot | Removed: the new ending names the same three forces |
| Ending | V4 line | "Kenya Airways has shown it can return to profit. What it hasn't shown is that it can stay there when the shilling weakens, fuel prices rise or aircraft stop flying." Then about 2 s of airport sound before the end screen |
| Thumbnail | M1 | M1 refined (tail saturation +30%, contrast +12%, more padding in the red block). Test variant M1c (full aircraft) made, but **M1 is still the better thumbnail**: in M1c the plane is small and it's the 910-px archive 777 |

Narration lines changed since V4: c05, c07, c1_05b, c1_06, c2_02a–c, c2_07, c3_04a–b, c3_05, c3_05b, c4_02, c4_06, c5_01a–b, c5_03b, c5_05, c5_06, c5_06b, c5_10. Tasew's soundbite (c4_t) now plays after the hub diagram, not before it. Removed: c2_02, c2_06, c3_04, c5_01, c5_07.

## 2. Where I departed from the brief, and why

1. **The three "recovered" files are not in this project.** The Kilavuka results clip, the full KBC FY2024 report (Khafafa's loan sentence) and the 1080p Reuters loss report were never uploaded here; the reviewer saw them somewhere else. The builder has marked slots for both bites. Upload the files and they go in without another review round.
2. **Opening narration shortened.** The reviewer's lines put the title at 0:31, against the reviewer's own target of ≈0:28. The meaning is the same; the title now lands at 0:27.7.
3. **I dropped the closing kicker** "And until it does, another profitable year may still leave its biggest question unanswered." It adds 6 s of narration over the last footage we have and dilutes the stronger line before it. Easy to restore if you prefer it.
4. **The engine close-up stays in Ch5, shorter and brighter.** There's no fuel-supply footage (request A7). One refuelling clip can't cover both the narration and Kittony's answer.
5. **"Five aircraft grounded" reports not used.** They come from low-quality aggregator sites only.
6. **Thumbnail alternative not recommended**, for the reasons in the table.

## 3. Remaining graphics runs over ≈15 s

| Run | Length | Why it stays |
|---|---|---|
| c1_03 + c1_04 (2024 stats → operating profit) | ≈20 s | The Kilavuka bite (upload) goes right after c1_04. Footage A8/B1 would break it earlier |
| c5_02 + c5_03 (fuel bars → headline) | ≈18 s | Needs fuel or results footage (A6/A7, B9) |
| c4_01 + c4_02 (locator → hub diagram) | ≈18 s | Moving Tasew between the hub and the table broke the old 25 s run, but joined these two. Needs Bole footage (A4/A5) |
| c5_05 (financing) | ≈17 s | Three distinct money facts; B8 (government announcement) would let it run over footage |
| c2_03, c2_07, c5_09, c1_06 | 15–17 s each | Single analytical animations that need their length (the brief's own exception). c5_09 needs B3/B9/B10 for its four backgrounds |

## 4. Slow motion

Footage is stretched to fit narration, and the renderer blends frames below 0.7× speed. Four shots run below 0.4× and will look nearly still: c2_05 (0.19×, since V3), c3_05b (0.29×), c1_02 (0.39×) and c5_03b. They'll tighten when narration is recorded, because shots shrink to your actual read, and when the requested footage arrives.

## 5. Publication blockers (must be cleared before upload)

1. **Narration not recorded.** Final pacing and the screen-time split depend on it.
2. **Music is a procedural stand-in.** License a track.
3. **Footage credits C and D are placeholders** ("credit pending").
4. **Re-check on recording day:** CEO status (Waswani acting; no permanent appointment found as of 17 Dec 2026), latest Dreamliner fleet position (no source after Nov 2026), and whether any of the $350M has been disbursed.
5. **Confirm against primary documents:** FY2025 cost lines (annual report PDF), the profit-warning notice text, the Citizen Digital headline (character for character), and The Star headline.
6. **The May 2026 Dreamliner return** rests on one outlet: confirm, or drop it from the timeline.
7. **The three original files** (above), for the Kilavuka and loan bites and to close the Mwenga check first-hand.
8. **Rights:** the Pilot Obet 747 clip must stay labelled as illustrative; the Captain Raju photo is CC0 (credit shown anyway).

## 6. Screen time (V5 master, 8:56, estimated narration pace)

Computed from `build/kq01_full_en_edl.csv`.

| Category | V5 | Target | Gap |
|---|---|---|---|
| Real-world footage | 41.0% | 40% | Met, but by stretching scarce footage (section 4) |
| Interviews, face on screen | 13.2% | 20% | Interview **audio** is on air 17.1% of the time (J-cuts over b-roll). The Kilavuka and Khafafa uploads plus an analyst (A8) would close it |
| Data visualisation | 33.0% | 25% | High, because five analytical runs still lack footage (section 3) |
| Maps and documents | 4.6% | 10% | Low: no source documents or statements on screen yet |
| Titles, chapters, end screen | 8.2% | 5% | Includes the 14 s end screen, which YouTube needs for end cards |

Longest uninterrupted graphics run: **19.6 s** (V4: 38 s in Ch2 and 25 s in Ch4).
