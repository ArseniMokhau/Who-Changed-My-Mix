# Additional measurements for the article

Written on 29 December 2026. The protocol of every part was committed before its test: [PLAN.md](PLAN.md). Files with the numbers are in [results/](results).

**The program was not changed for this.** These songs have been used before, so these are additional tests of a fixed program, not a new untouched test set. All ranges are 95 % ranges from drawing whole songs again 2,000 times.

## Summary

| Part | Question | Answer | Songs, pairs or files |
|---|---|---|---|
| A1 | Smallest change named in 90 % of the pairs | Volume 1 dB, equaliser 3 dB, cut and replaced part 2 s, tempo 2 %, pitch 50 cents, compression 4:1 from 18 dB below the peak. Reverb and changes to one stem: never | 45 songs, 4,365 pairs |
| A1 | Smallest change noticed in 90 % | Volume 1 dB, equaliser 2–3 dB, volume of a stem 2 dB, pitch 25 cents, reverb 12 dB below the dry sound | the same |
| A1 | Why are smaller ones not named? | The rules, not the measuring: a cut of 0.5 s is measured to 0.01 s in the middle, but named in 0 of 45 songs | 45 songs, 990 pairs |
| A2 | Error of the start, single steps | Cut 0.05 s (0.04–0.06), replaced part 0.02 s (0.01–0.03), none missed | 45 songs, 135 pairs |
| A2 | Placed within 0.5 s with several steps in between | Cut 86.1 % (80.8–90.9), replaced part 75.3 % (71.4–79.6) | 17 and 28 songs, 187 and 308 pairs |
| A3 | Right name with SoX, FFmpeg, Audacity | 78.0 % (74.6–81.5), 69.9 % (66.9–72.6), 78.3 % (74.6–82.0) | 45 songs, 405 pairs each |
| A3 | Echo of a real church on the mix | Noticed in 45 of 45, called reverb in 13.3 % (4.4–22.2) | 45 songs, 45 pairs |
| A4 | v3 on Audacity with SBSMS | Rank score 0.921 (0.890–0.948), flagged 28.7 % (23.6–34.0) | 100 songs, 800 files |
| A4 | v3 on Signalsmith Stretch | Rank score 0.784 (0.752–0.817), flagged 14.1 % (10.7–18.0) | 100 songs, 800 files |
| A4 | v3 against v2 on these two | Rank score not clearly different, v2 flags 5.0 and 9.9 points more | the same |
| A5 | SoX and Audacity as held-out tools for speed changes | No: the files are the same up to the noise of the export (−59.9 dB) | 20 songs, 20 pairs |
| B4 | Attacks found | 13 of 15 kinds in all 20 tries. Missed: description edited in the database, file saved again as MP3 | 20 versions, 300 tries |
| B4 | Time until a version is confirmed | 21 to 28 s in the middle, for 1 to 100 versions at once | 5 tries each |
| B5 | Are the sentences right? | Yes, 147 of 150 for both readers: 98.0 % (94.3–99.3). The three others do not say clearly how long a cut is | 150 sentences, 2 readers |

## A1. How small may a change be and still be named?

**From about 1 dB of volume, 3 dB of equaliser, a 2 s cut, 2 % of tempo or half a semitone of pitch, nine of ten changes get the right name. Reverb and changes to one stem never reach that share.** 4,365 new pairs of 45 songs, each with exactly one change to the full mix, made with SoX.

The smallest strength from which at least 90 % (50 %) of the pairs succeed, at this and every larger strength. "–" means not reached at any tested strength.

| Change | Tested | Right name, 90 % | Right name, 50 % | Noticed at all, 90 % |
|---|---|---|---|---|
| Volume, up and down | 0.25–6 dB | 1 dB | 1 dB | 1 dB |
| Equaliser, up / down | 0.5–6 dB | 3 / 3 dB | 2 / 2 dB | 2 / 3 dB |
| Compression 1.5:1 | threshold 6–24 dB below the peak | – | – | 12 dB |
| Compression 2:1 | the same | 24 dB | 18 dB | 12 dB |
| Compression 4:1 | the same | 18 dB | 18 dB | 12 dB |
| Reverb | 30–6 dB below the dry sound | – | 6 dB | 12 dB |
| Volume of a stem, up / down | 0.5–9 dB | – / – | – / – | 2 / 2 dB |
| Equaliser on a stem, up / down | 2–12 dB | – / – | 6 dB / – | 6 / 12 dB |
| Reverb on a stem | 30–6 dB below the dry stem | – | 6 dB | 6 dB |
| Cut | 0.1–4 s | 2 s | 1 s | 2 s |
| Replaced part | 0.25–4 s | 2 s | 1 s | 2 s |
| Tempo, up and down | 0.1–2 % | 2 % | 2 % | 2 % |
| Pitch, up and down | 5–100 cents | 50 cents | 50 cents | 25 cents |

*Right name:* the right type, and for a stem the right stem. *Noticed:* any name, or the yes-or-no model says "changed". The strengths are steps, so the true limit lies between a step and the one before it.

![Share of the pairs that are noticed and named, for every strength](results/strength_changes.png)

- **The program measures much smaller changes than it names.** This was looked at after the results were seen (`article.reasons`, 990 pairs):

  | Change | Error of the measured value, median (90 % within) | Got the right name |
  |---|---|---|
  | Volume, 0.5 dB | 0.0 dB (0.0) | 0 of 90 |
  | Cut, 0.5 s | 0.01 s (0.01) | 0 of 45 |
  | Tempo, 0.5 % | 0.00 points (0.01) | 0 of 90 |
  | Tempo, 1 % | 0.00 points (0.01) | 4 of 90 |
  | Pitch, 10 cents | 1 cent (2) | 0 of 90 |

  The reason is not the measuring but the learned rules. They saw only clear changes: cuts from 2 s, equalisers from 2 dB, whole semitones. Below that they stay silent. The numbers are in the report of the program, but no name points to them.
- **A cut of half a second is the worst case:** it is measured in all 45 songs, but the program names something in only one, and there the wrong thing. Shorter cuts are noticed more often (78 % at 0.1 s, 98 % at 0.25 s), because the program does not recognise them as cuts, and the shifted sound then looks changed. At 0.25 s it often gives a wrong name, mostly "part replaced" (16 of 45).
- **A very strong volume change of a stem is named less often than a medium one:** 72 % at 3 dB, 27 % at 9 dB (both directions together). It is still noticed (98 %). The rules learned from 2 to 6 dB. The program measures the 9 dB, with a median error of 1.0 dB, but no rule fits. In 10 of the 90 pairs it also wrongly thought that several steps lie in between. One stem is much weaker than the others: "other" was named in 1 of 22 pairs at 9 dB.
- **Equaliser on a stem** hardly gets better with strength (33 % at 2 dB, about 50 % from 6 dB). It depends on the stem: 19 of 22 for the vocals, 9 of 22 for "other" (at 6, 9 and 12 dB alike).
- **Places in this test:** the start of cuts of 1, 2 and 4 s has a median error of 0.08, 0.06 and 0.04 s, that of replaced parts 0.03, 0.02 and 0.02 s. 90 % are within 0.12 and 0.05 s.
- **Amounts:** volume, tempo, pitch and cuts are exact when they are named. An equaliser on the mix is off by 1.2 to 1.4 dB in the middle at 6 dB, one on a stem by 3.2 to 3.5 dB at 12 dB.
- **Always one clear change to a finished mix.** With several changes at once the program finds fewer (section 18 of EXPERIMENTS.md).

Files: `strength_changes_limits.csv`, `strength_changes_summary.csv` (every strength with its range), `strength_changes_pairs.csv`, `strength_changes_reasons.csv`. Commands: `python -m article.strength make`, then `separate`, `measure`, `score`; `python -m article.reasons`; `python -m article.figures`.

## A2. Is the place of a change right?

**Yes, when only one thing was changed. With several steps in between it is usually right, but sometimes the change is missed or put in a wrong place.** 795 existing pairs of 45 songs with exactly one cut or replaced part. The first tests had only checked the length.

| | Pairs (songs) | Not named | Start: median error | Start: 90 % within | Within 0.5 s, of those with a place | Within 0.5 s, of all |
|---|---|---|---|---|---|---|
| Cut, single step | 62 (45) | 0 | 0.05 s (0.04–0.06) | 0.10 s (0.10–0.14) | 100 % | 100 % |
| Cut, several steps | 187 (17) | 17 | 0.07 s (0.05–0.10) | 0.27 s (0.16–0.49) | 94.7 % (90.1–98.8) | 86.1 % (80.8–90.9) |
| Cut, mixtures | 77 (42) | 0 | 0.05 s (0.04–0.06) | 0.14 s (0.11–0.17) | 98.7 % (95.6–100) | 98.7 % (95.6–100) |
| Replaced, single step | 73 (45) | 0 | 0.02 s (0.01–0.03) | 0.05 s (0.04–0.06) | 100 % | 100 % |
| Replaced, several steps | 308 (28) | 41 | 0.04 s (0.03–0.05) | 1.10 s (0.45–1.80) | 86.9 % (83.1–90.6) | 75.3 % (71.4–79.6) |
| Replaced, mixtures | 88 (38) | 13 | 0.05 s (0.03–0.06) | 0.15 s (0.11–0.23) | 96.0 % (90.8–100) | 81.8 % (73.9–88.6) |

- **How much of a replaced part is marked:** the overlap of the true and the reported part (shared time divided by the time that at least one of them covers) is 0.99 in the middle for single steps and 0.98 for the two other groups.
- **Where it goes wrong:** 38 places are more than 1 s off. 33 of them are in "several steps" from `v1` or `v2`, the versions without all stems. Where a stem is missing, the two sounds have less in common, and more parts look replaced.
- A change that was named always had a place.
- **What it does not mean:** in music that repeats exactly, such as a loop, a cut of one round can lie at several places with the same sound. Such cases were not looked for.

Files: `place_pairs.csv`, `place_summary.csv`. Command: `python -m article.places`.

## A3. Does the naming also work with another effect program?

**Yes for volume, equaliser and compression on the mix, tempo and pitch. Reverb depends on the kind of reverb: a real echo is noticed, but rarely called reverb.** The same nine changes of 45 songs, made again with the same amounts in FFmpeg 8.1.1 and Audacity 3.7.9. 405 pairs per program.

Right name, 45 pairs each. In brackets: the difference to SoX with its range, in points. Bold: the range does not contain 0.

| Change | SoX | FFmpeg | Audacity | How independent of SoX |
|---|---|---|---|---|
| Volume | 100 % | 100 % (0) | 95.6 % (−4.4; −11.1 to 0) | not: a multiplication everywhere |
| Volume of a stem | 73.3 % | 73.3 % (0) | 71.1 % (−2.2; −6.7 to 0) | not |
| Equaliser | 97.8 % | 100 % (+2.2; 0 to 6.7) | 100 % (+2.2; 0 to 6.7) | FFmpeg: the same filter; Audacity: own filter, same curve |
| Equaliser on a stem | 48.9 % | 37.8 % (**−11.1**; −22.2 to −2.2) | 40.0 % (−8.9; −20.1 to 2.2) | as above |
| Compression | 75.6 % | 88.9 % (**+13.3**; 4.4 to 24.4) | 68.9 % (−6.7; −17.8 to 2.2) | yes, both |
| Reverb | 66.7 % | 13.3 % (**−53.3**; −68.9 to −39.9) | 82.2 % (**+15.6**; 6.7 to 26.7) | FFmpeg: yes, echo of a real church; Audacity: made from SoX's |
| Reverb on a stem | 40.0 % | 15.6 % (**−24.4**; −40.0 to −8.9) | 46.7 % (+6.7; −6.7 to 20.0) | as above |
| Tempo | 100 % | 100 % (0) | 100 % (0) | yes, both |
| Pitch | 100 % | 100 % (0) | 100 % (0) | yes, both |
| **All nine** | **78.0 %** (74.6–81.5) | **69.9 %** (66.9–72.6; **−8.2**, −11.4 to −4.9) | **78.3 %** (74.6–82.0; +0.2, −2.5 to 3.0) | |

| All nine types | SoX | FFmpeg | Audacity |
|---|---|---|---|
| Exactly the right list | 74.1 % (70.4–78.0) | 65.2 % (62.0–68.2) | 75.1 % (71.1–78.8) |
| Noticed at all | 97.0 % (95.6–98.5) | 96.5 % (95.1–98.0) | 97.5 % (96.0–99.0) |

- **"Something was changed" works with all three programs.** All 45 songs with a church echo on the mix are noticed.
- **The rules know the reverb of effect programs, not a real room.** All reverbs they learned from are computed ones. The church echo has the same loudness for every pair, but in 33 of 45 songs the program gives no name, and in 6 only a wrong one. This is the weakest point found here.
- **Clearly lower than SoX** (the main question) are only FFmpeg's two reverbs and its equaliser on a stem. With 18 comparisons one can also be a coincidence, so the small one (equaliser on a stem) should not be taken too seriously.
- **How different the files are,** as a check of the last column: the level of the difference between the two files of a pair, in the middle. FFmpeg volume −115 dB, so the same file. Audacity volume −54 dB: only the noise of its 16-bit export. Compression −22 dB (FFmpeg) and −35 dB (Audacity). Tempo and pitch about 0 dB: completely different files.
- **Not independent although it looks so:** Audacity's reverb was made from that of SoX. It is no second opinion about reverb.

**A fault in the first run.** The first files with FFmpeg reverb had no reverb at all: `dry=0` in its filter `afir` turns the input off, not the dry sound. All 90 pairs were unedited copies, and the program said so: 0 of 90 named, 0 of 90 noticed. The result looked wrong, the files were checked, and only these 90 were made again. The other 1,125 rows are the same as before. The first answers are kept in `second_tool_pairs_first_run.csv`, and a test now covers the filter. All other files of A1 and A3 were checked: none is an unedited copy.

Files: `second_tool_summary.csv`, `second_tool_pairs.csv`, `second_tool_pairs_first_run.csv`. Commands: `python -m article.second_tool make`, then `separate`, `measure`, `score`.

## A4. Does the detector find edits by other kinds of engines?

**Partly. v3 ranks these edits as well as those of the old held-out tools, but it still misses 71 % and 86 % of them. And here it is not better than v2.** 100 songs, 800 files per engine, 1,100 unedited files for comparison. Each method answered once. v2 and v3 are means of three seeds.

| Tempo and pitch edits by | Rank score v3 | Rank score v2 | Flagged by v3 | Flagged by v2 |
|---|---|---|---|---|
| SoX (final test, overlaps pieces) | 0.889 (0.859–0.918) | 0.663 (0.620–0.705) | 29.6 % (24.8–34.6) | 3.8 % (1.0–7.5) |
| Audacity without SBSMS (final test, overlaps pieces) | 0.839 (0.805–0.872) | 0.560 (0.527–0.591) | 17.7 % (13.1–22.5) | 2.3 % (0.3–5.1) |
| **Audacity with SBSMS** (sine waves) | 0.921 (0.890–0.948) | 0.897 (0.862–0.927) | 28.7 % (23.6–34.0) | 33.7 % (29.1–38.2) |
| **Signalsmith Stretch** (spectrum) | 0.784 (0.752–0.817) | 0.762 (0.730–0.792) | 14.1 % (10.7–18.0) | 24.0 % (19.9–28.1) |

v3 minus v2, the same songs drawn for both. This comparison was not in the plan. It was added after the answers were seen:

| | Rank score | Flagged |
|---|---|---|
| SoX | +0.226 (0.186 to 0.267) | +25.8 points (21.6 to 30.3) |
| Audacity without SBSMS | +0.279 (0.244 to 0.317) | +15.4 points (11.6 to 19.8) |
| Audacity with SBSMS | +0.024 (−0.004 to 0.052) | **−5.0 points** (−9.6 to −0.3) |
| Signalsmith Stretch | +0.022 (−0.007 to 0.052) | **−9.9 points** (−13.5 to −6.0) |

- **The gain of v3 belongs to one kind of tool.** v3 learned from more tools, among them one that overlaps short pieces of sound (`audiotsm`). SoX and Audacity without SBSMS do that too, and there v3 is far better. With engines that work on the spectrum or on sine waves v2 is as good, and finds more. A likely reason, not tested: v2 learned only from librosa and pedalboard, which also work on the spectrum.
- **So "v3 generalises better" is true for the tools of the final test, not for every tool.**
- **With tempo only,** the edits that all four engines have in common: rank score of v3 0.931 (SoX), 0.876 (Audacity), 0.931 (SBSMS), 0.770 (Signalsmith).
- **Slower and higher is found much more often than faster and lower.** v3 flags 51 % of the SBSMS files at ×0.8 and 14 % at ×1.25, 54 % at +4 semitones and 5 % at −4. Signalsmith and v2 show the same.
- **The name is rarely right:** v3 names exactly the right edit in 13.5 % (SBSMS) and 5.7 % (Signalsmith) of the files.
- **The simple methods** flag almost nothing (at most 0.6 %). Their rank scores are 0.52 to 0.66, a little above guessing. v1: 0.61 and 0.57, with 3.7 and 4.4 % flagged, about as many as unedited files.
- **When 1 % of the unedited files may be flagged,** v3 finds 32 % (20–50) of the SBSMS and 16 % (11–26) of the Signalsmith edits, v2 24 % (17–52) and 19 % (15–33). That limit comes from the test files themselves, so it only compares the methods. The ranges are wide, because it hangs on a few songs.
- **Check of the script:** eight files of the old final test were made again. All ten models gave exactly the saved scores (`engines_repeated.csv`).
- élastique, the engine in most commercial programs, was not tested. REAPER is not installed.

Files: `engines_summary.csv`, `engines_v3_minus_v2.csv`, `engines_predictions/`, `engines_repeated.csv`. Commands: `python -m article.engines make`, then `repeat`, `answer`, `score`.

## A5. Are the plain speed changes a held-out test?

**No.** SoX and Audacity make practically the same file, and the training had practically the same file too. The rows "SoX, speed change" and "Audacity, speed change" of the final test can therefore not be called held-out tools. They show how the model handles new songs, not new programs.

Level of the difference between two files of the same song, after lining them up. 20 pairs of 20 songs, five for each speed.

| Pair | Whole band, median | Below 10 kHz, median | Loudest, whole band |
|---|---|---|---|
| Speed: SoX and Audacity | −59.9 dB (−62.4 to −56.0) | −82.0 dB | −49.8 dB |
| *For comparison:* unedited song and its Audacity export | −61.6 dB (−65.8 to −56.0) | −82.1 dB | −49.8 dB |
| Speed: SoX and librosa, which v3 trained on | −104.7 dB (−108.5 to −99.0) | −129.1 dB | −90.7 dB |
| Speed: SoX and `soxr_mq`, which v3 trained on | −71.6 dB (−75.2 to −66.1) | −91.8 dB | −58.1 dB |
| *For comparison:* tempo: SoX and Audacity | −0.1 dB | −0.1 dB | 0.0 dB |

- The difference between SoX and Audacity is as large as the one that Audacity's 16-bit export makes on its own. The speed change adds nothing to it.
- v3 gives the same verdict for both programs on all 400 pairs with each of its three seeds. The scores differ by at most 0.011.
- For tempo the two programs make completely different files. There the word held-out is right.

Files: `speed_files_pairs.csv`, `speed_files_summary.csv`, `speed_files_verdicts.csv`. Command: `python -m article.speed_files`.

## B4. Attacks on the registry and its speed

**Everything that is on the chain or in a file cannot be changed without being noticed. One attack is not noticed: a description changed only in the database.** 20 tries for each attack, one per registered version, on a local system started from zero.

| Attack | Expected | Answer | Found |
|---|---|---|---|
| Author changed in the database | `CHAIN_MISMATCH` | `CHAIN_MISMATCH` | 20 of 20 |
| Parents changed in the database | `CHAIN_MISMATCH` | `CHAIN_MISMATCH` | 20 of 20 |
| **Description changed in the database** | a warning | everything valid | **0 of 20** |
| Description changed in the stored metadata | metadata `CHANGED` | metadata `CHANGED` | 20 of 20 |
| File replaced in the storage | original `CHANGED` | original `CHANGED` | 20 of 20 |
| File deleted from the storage | original `MISSING` | original `MISSING` | 20 of 20 |
| Signature of another key | 400 | 400 | 20 of 20 |
| Old signature for other parents | 400 | 400 | 20 of 20 |
| The same, by a dishonest registrar | `WrongSignature` | `WrongSignature` | 20 of 20 |
| Unknown parent | 400 | 400 | 20 of 20 |
| Unknown parent, by a dishonest registrar | `UnknownParent` | `UnknownParent` | 20 of 20 |
| Same file by a second author | 400 | 400 | 20 of 20 |
| Only the tags changed | `SAME_AUDIO` | `SAME_AUDIO` | 20 of 20 |
| Saved again as MP3 | `NONE`, known limit | `NONE` | 0 of 20 |
| Caller is not the registrar | `NotRegistrar` | `NotRegistrar` | 20 of 20 |

**The gap.** The integrity check compares the author, the parents and the hash of the metadata with the chain, and the stored metadata with that hash. It does not compare the texts in the database (description, names, source, type of change) with the stored metadata. Only the description was tried. The true text is still there: `GET /api/versions/:id/metadata` gives the signed one. The program was not changed for these tests.

**Repaired afterwards.** All numbers above are from `v1.0-submission`. The check now also compares every text in the database with the signed metadata and names the fields that differ. The same 15 attacks and five new ones were run again on 29 December 2026, 20 tries each:

| Attack, after the repair | Found |
|---|---|
| Description changed in the database | 20 of 20 |
| New: author's name, file name, source, artifact type, type of change changed in the database | 20 of 20 each |
| Saved again as MP3 | 0 of 20, known limit |
| All 13 others | 20 of 20 each |

File: `registry_attacks_after_fix.csv`. The article has to say which version of the program its numbers belong to.

**What the system cannot notice** (follows from how it is built, not from a test):

- somebody who registers a file of somebody else first. The chain proves the time and the key, not who made the sound,
- a wrong description that the author has signed. Only the promise "only the tags changed" is checked,
- a name that does not belong to the person. The address is checked, the name is only text,
- a registrar who leaves versions out or sends them later,
- a copy that was saved again in a lossy format, as the test shows. The comparison of two versions is made for this.

**Speed.** 12 s between blocks, 2 confirmations, a new transaction at most every 5 s. Time from sending the signature to the first answer `CONFIRMED`, five tries each:

| Versions at once | Last one confirmed, median | Shortest and longest |
|---|---|---|
| 1 | 20.9 s | 18.3–30.2 s |
| 10 | 27.5 s | 23.4–30.1 s |
| 50 | 23.5 s | 18.3–28.6 s |
| 100 | 23.9 s | 19.5–31.5 s |

- The number of versions does not matter, because all of them fit into one transaction. The time is made of waiting: for the next round of the API, for the next block, and for the one after it. That 10 took longer than 100 is chance: it depends on the moment within the 12 s, and there were only five tries.
- One integrity check of 40 s of sound takes 0.19 s in the middle (0.13–0.30 s, 20 versions).
- Everything ran on one laptop, with other jobs at the same time. This says nothing about a public chain.

Files: `registry_attacks.csv`, `registry_speed.csv`, `registry_checks.csv`. Commands, from the root of the repository with its ports free:

```bash
docker compose -p wcmm-article up -d --build api
node AI/ai-worker/article/registry.mjs prepare "path/to/histories/check"
node AI/ai-worker/article/registry.mjs attacks
node AI/ai-worker/article/registry.mjs speed
docker compose -p wcmm-article down -v
```

## B5. Do human readers find the sentences right?

**Yes, 98 % of them.** Two people, who stay unnamed, read one sheet each on their own.

- 150 sentences of `qwen3.5:4b` about changes, each from another report of the 25 final songs, 11 or 12 for each of the 13 types.
- [readers/sheet_1.csv](readers/sheet_1.csv) and [readers/sheet_2.csv](readers/sheet_2.csv) have the same sentences in different order. The instructions are in [readers/README.md](readers/README.md). `readers/key.csv` is not for the readers.
- **All 150 sentences had passed our own check**, as all sentences about these reports did. So the readers test whether the check lets wrong sentences through.

| | Reader 1 | Reader 2 | Both |
|---|---|---|---|
| Correct | 147 of 150 | 147 of 150 | the same 147 |
| Share, 95 % range | 98.0 % (94.3–99.3) | 98.0 % (94.3–99.3) | 98.0 % (94.3–99.3) |

- **The readers agree on every sentence**, kappa 1.00. This rests on only three "no", so the plain percentage says more.
- **The three wrong sentences are of one kind:** "A part was cut out at 22.7 s by 4.9 s." It is not clear whether 4.9 s is the length of the cut. That is 3 of the 12 sentences about cuts, and our check had let them through. Afterwards the check was changed so that it rejects them, see section 16 of [EXPERIMENTS.md](../EXPERIMENTS.md).
- **Comments:** 36 sentences have one in both sheets, mostly the same remark on clumsy English, such as "tone on" instead of "tone of".
- **Ranges:** Wilson, over sentences. `python -m article.readers score` draws whole songs again instead and gives 95.6–100 (`results/readers_summary.csv`). With so few errors, the wider Wilson range is the safer one.
- **What it does not show:** whether the facts are true for the song, and whether people prefer these sentences to fixed ones.

## What was not done

| Part | Reason |
|---|---|
| B1 published method, B2 second data set, B3 real versions | left out, decided on 28 December 2026 |
| élastique in A4 | REAPER is not installed |
| Repair of the gap found in B4 | the program had to stay the same. Done afterwards, see B4 |
| New rules for small changes (A1) | the same, and the test songs are used up for that. Done afterwards for tempo, pitch and cuts, and tested on 100 other songs, see section 20 of [EXPERIMENTS.md](../EXPERIMENTS.md) |

## What differs from earlier sections

The older texts were written before these tests. This is what has to be said differently in the article:

1. **Speed changes are not a held-out test** (A5). The rows "Audacity, speed change" and "SoX, speed change" in section 14 of [EXPERIMENTS.md](../EXPERIMENTS.md) show new songs only.
2. **"v3 generalises better than v2"** (section 14) holds for tools that overlap short pieces of sound. With two engines of other kinds it does not (A4).
3. **"Every cut, replaced part, tempo and pitch change is found"** (sections 15 and 18) holds for clear changes: cuts from 2 s, replaced parts from 3 s, whole semitones. Below that see A1.
4. **Reverb is named in about two of three pairs** (A3, with SoX), but this holds for computed reverbs like those in training. With a recorded echo it is about one in eight.
5. **The integrity check does not cover the texts in the database** (B4). An older sentence in the system guide said it did. It is corrected. The version after `v1.0-submission` covers them.
6. **"2.5 % false alarms on harmless copies"** (section 18) holds for MUSDB18 songs (5 of 200). On 100 RWC songs the same program flags 19.7 % (15.0–24.6) of 700 copies. Measured after this report, see section 20 of [EXPERIMENTS.md](../EXPERIMENTS.md).

## Screenshot

[chrome-capture-2026-11-29.png](chrome-capture-2026-11-29.png) shows the main page after the small fixes. What it shows, and how the example was chosen, is in [FIXES_REPORT.md](../../../FIXES_REPORT.md).

## Tools

| Tool | Version | Licence | Used for |
|---|---|---|---|
| Audacity | 3.7.9, portable | GPL 3 | A3, A4, controlled through its script pipe |
| FFmpeg | 8.1.1, full build of gyan.dev | GPL 3 | A3, tags and MP3 in B4 |
| SoX | 14.4.2 | GPL 2 or later | A1, A3, A5 |
| Signalsmith Stretch, `python-stretch` | 0.3.1 | MIT | A4 |
| Echo of York Minster, `S2`, `R05` ([Zenodo 4040994](https://zenodo.org/records/4040994)) | | CC BY-NC-SA 4.0 | A3 |
| MUSDB18 | compressed version | educational use only | A1, A2, A3, B4 |
| RWC Popular Music ([Zenodo 18656623](https://zenodo.org/records/18656623)) | | CC BY-NC 4.0 | A4, A5 |

Audacity is the only new program. It lies in a folder of its own and is not needed to run the project. No package was added. Everything ran on one laptop: Intel Core i5-13500H, 32 GB, NVIDIA RTX 4060 Laptop, Windows 11, Python 3.14.6, torch 2.12.0.

No audio is in this folder or in Git.
