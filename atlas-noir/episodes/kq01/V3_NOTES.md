# Kenya Airways V3: edit notes

Built from batch 03 and the V3 production brief. The master uses **opening V3A** (Kamal). V3B is rendered as an opening-only comparison.

- Builder: `python3 tools/build_kq_full.py A` (master) or `B`.
- Opening-only files: `episodes/kq01/open_a.yaml` and `open_b.yaml`.

## 1. Every batch-03 clip, reviewed independently

Clean windows come from frame grids plus scene-cut detection (`select=gt(scene,0.25)`). Speech comes from word-level transcription.

| File | What it really is | Clean window used | Decision |
|---|---|---|---|
| 01_KQ_taxi (Reuters) | **Boeing 777-300ER**, water salute, archive (Reuters "File" tag). **Not a Dreamliner**, despite the brief. 4.27 s: apron, 737, fire truck. 7.3 s: tails. 10.5 s: 737 taxi | 0.2–3.85 (a01), 7.35–10.45 (c1_04b), 4.35–7.25 (c5_07); crop excludes the File tag; reporter muted | Opening shot captioned "Archive: Boeing 777" |
| 02_Kamal_fleet (APT) | George Kamal, **acting** CEO (16 Dec 2025 – 30 Sep 2026). APT's burned caption "Chief Executive Officer" is incomplete | Audio 0.0–4.85 ("So the first thing is, we need to get our fleet, all our fleet up"); face 17.3–26.9 ("…you have your aircraft still on the ground"); 5.2–16.8 ("…fleet by Q1, all of it, up and flying"). Burned lower third (2–7 s) is never on screen: those seconds play under b-roll | Opening (A) and Ch5 |
| 03_Cabin (KBC) | 787 take-off 0–1.97, cabin 1.97–6.03, window 6.03–8 | 0.1–1.9, 2.1–7.9; crop [0,0,470,264] removes the KBC logo, sign-language inset, banner and ticker | Opening rewind |
| 04_Hangar (KBC) | 787 5Y-KZG in the hangar; cuts at 2.03, 7.73 and 10.63 | 2.1–7.7 | Ch3, captioned "Archive … in the hangar". No grounding claim |
| 05_Shilling (KBC) | Leonard Khafafa (name per KBC caption). Face 0.63–5.77; KBC EBITDAR chart from 5.77 | Audio 0.0–5.95 (J-cut 1 s ahead of his face); face 1.0–5.7 | Ch1, before the FX chart |
| 06_Loan (KBC) | Excerpt starts mid-sentence: "…that KQ took to acquire the Dreamliner fleet was guaranteed by the Kenya government" | — | **Not used.** It can't run without the subject of its own sentence. Request from ~3:02 |
| 07_Parts (Reuters) | **Mary Mwenga, CFO** (Reuters FY2025 results report, 24 Mar 2026). Apron from 7.37 | 0.0–7.3 with original sound | Ch3, Treatment A |
| 08_Ramp_terminal (Reuters) | Apron wide 0–2.8; 737-700 5Y-KQE boarding 2.8–8.6; arrivals hall 8.6–12.6; KAA check-in queue 12.6–15.2; results briefing 15.2–17. Reporter muted | 0–2.7 (c3_a), 2.85–8.6 (c3_03), 8.7–12.5 (c2_04), 13.0–14.95 (c3_q), 15.3–16.95 (c2_00b) | Ch2, Ch3 |
| 09_Tasew_hub (CNBC Africa) | Mesfin Tasew Bekele at the Africa Prosperity Dialogues, Accra, 30 Jan – 1 Feb 2025 | 10.3–19.6: "Today, we are connecting the 61 cities in Africa using Addis Ababa as a hub, but we believe that is not sufficient." Crop excludes banner and EXCLUSIVE tag | Ch4, replaces the 2022 audio-over-still |
| 10_Addis_sorter (CGTN) | Cargo sorter (Ethiopian flag on parcels); cuts at 3.44 and 7.76; interview from 8 s | 1.0–7.7, muted; crop excludes Africa LIVE bug and ticker | Ch4 cargo |
| 11_Fuel (Pilot Obet) | Boeing 747 refuelling panel; burned subtitle from ~7.9 s | 0.2–7.4, natural sound | Ch5, "Illustrative: Boeing 747 refuelling" |
| 12_Kittony (APT) | Chairman, H1 2026 results, Aug 2026 | 2.55–11.0 (turnover up 9% despite fewer passengers); 18.1–30.05 (fuel \$73 → 220 → 143 a barrel), L-cut over the refuelling, then back to his face at 25.0 | Ch5, replaces the 144p clip |
| 13_KQ_apron (APT) | Apron, E190 and 737; APT headlines from 2.0 s | 0.0–1.95, natural sound | Opening |
| 14_Hangar_wide (APT) | KQ 737 tail at a hangar; **rocket-launch footage from 6.8 s** | 0.0–6.75, natural sound | Ch5, under Kamal's plan |
| REF_Approach, REF_Departure | 144p | — | Reference only, not in the master |

## 2. Opening comparison: V3A (Kamal) vs V3B (Thairu / Mendis)

| | V3A, master | V3B |
|---|---|---|
| First frame | Archive 777 water salute (Reuters, 910×512) | E190 taxi (screen recording, credit pending) |
| Hook | The acting CEO admits the fleet is the problem: "you have your aircraft still on the ground" | Thairu on grounded aircraft, then Mendis's six-hour delay |
| Clarity | One speaker, dated (APT · August 2026), then an explicit **Rewind · 2024** card. Clear chronology | Two speakers in 15 s, then the chart |
| Emotional pull | Institutional: an admission from the top | Human: a passenger's delay. **This is B's real advantage** |
| Picture quality | Kamal is 360p, so he's framed (Treatment B) and smaller on a phone | Thairu and Mendis are larger, closer and sharper |
| Title lands at | **0:32** | **0:23** |
| Total opening | 40.4 s | 31.7 s |

**Strongest case against A:** it is 9 seconds slower to the title, and its talking head is the least sharp image in the cold open. Phone viewers decide in the first 5–10 seconds, and B's first 10 seconds are more vivid.

**Why I still put A in the master (moderate confidence):**
- A chief executive conceding the problem is a stronger promise of inside information than a consultant's anecdote.
- The dated rewind makes the whole video's structure legible.
- A also frees Thairu and Mendis for Ch3, where they now *explain* (Thairu, 12 s) and *humanise* (Mendis) the grounding, instead of being spent in the first 15 seconds.

A's two weaknesses have cheap fixes:
- An HD Kamal original would allow Treatment A, full frame.
- A real Dreamliner departure (request #1 below) would replace the archive 777.

YouTube can't A/B test openings, so the test is the audience-retention graph at 0:30 after publishing.

## 3. Screen time (master, 547.6 s at estimated narration pace)

| Category | Seconds | Share | Brief target |
|---|---|---|---|
| Real footage (incl. figures over footage) | 164.0 | 30.0% | 40% |
| Interviews | 81.5 | 14.9% | 20% |
| Data visualisation | 192.4 | 35.1% | 25% |
| Maps / documents | 23.0 | 4.2% | 10% |
| Text cards | 42.8 | 7.8% | — |
| Chapter / title / end cards | 43.8 | 8.0% | 5% |

**The 40% footage target is not met, and it cannot be met honestly with the current material.**
- Every clean second of batch 03 that fits the story is used once.
- Stretching or repeating clips was ruled out by the brief.
- So was placing footage that contradicts the narration: KBC hangar under "grounded", or the 777 under "Dreamliner".

The remaining gap is about 55 s of footage and 28 s of interviews. Section 5 lists exactly what fills it and which graphic each item would sit under.

## 4. Interview treatments

- **A, full frame:** Mwenga (Reuters 910×512), Thairu, Mendis.
- **B, navy frame with name, role and source:** Kamal, Kittony (APT 360p), Khafafa (KBC 360p, cropped clear of the broadcast graphics), Tasew (CNBC Africa 360p).
- **C, seatback / airport screen:** not possible yet. There is no background footage of a seatback or terminal screen (request #12).
- **J- and L-cuts:**
  - Kamal (in over the 777, out over the apron);
  - Khafafa (1 s ahead of his face);
  - Kittony (fuel answer continues over the refuelling, then back to his face);
  - Kamal Ch5 (in over the hangar).
- **No video from one interview is ever paired with audio from another.** The two internal edits (Kamal 4.85 → 17.3 s; Kittony 11.0 → 18.1 s) fall on sentence boundaries and are covered by a picture cut. Neither changes what was said.

## 5. Corrections to the brief (checked, not assumed)

1. **01_KQ_taxi is a Boeing 777, not a Dreamliner** (six-wheel main bogies, GE90 nacelles; Reuters marks it "File"). Calling it a Dreamliner would be false. It's captioned "Archive: Boeing 777".
2. **Kamal was acting CEO**, not CEO, from 16 Dec 2025, and left on 30 Sept 2026. Captioned "Acting CEO, Kenya Airways, 2025–26". Ch5 now says he resigned weeks after the interview, which is true and strengthens the leadership beat.
3. **The Reuters woman is CFO Mary Mwenga.** Reuters' text quotes her on exactly this point. Moderate confidence that the on-screen person is her: verify against the original Reuters video before publishing.
4. **06_Loan can't be used as supplied** (mid-sentence start).
5. **The 2022 Mesfin bite is dropped.** The CNBC interview is better as picture and sound, and the cargo point is now carried by data plus the sorter footage. Keeping both would have been two Ethiopian CEO bites in one chapter, one of them audio over a still.
6. **The draft's Kittony 144p clip is replaced**, as asked. The cost: the "clean up our balance sheet with the support of our shareholder" line goes with it. The funding beat is now carried by the c5_05 figures.

## 6. Still to confirm before publishing

- Mary Mwenga's identity against the original Reuters video.
- Khafafa's affiliation and the KBC air date (KBC's caption says "Aviation consultant"; the date is inferred from the FY2024 results coverage).
- The exact day of the Tasew interview. "Accra, Jan–Feb 2025" is safe.
- On-screen credit names for batch-02 C and D.
- Whether a permanent CEO has been named (it would date c5_06).
