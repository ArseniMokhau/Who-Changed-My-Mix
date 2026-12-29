# Additional measurements for the article

Written on 29 December 2026. The protocol of every part was committed before its test: [PLAN.md](PLAN.md). Files with the numbers are in [results/](results).

**The program was not changed for this.** These songs have been used before, so these are additional tests of a fixed program, not a new untouched test set. All ranges are 95 % ranges from drawing whole songs again 2,000 times.

<!-- SUMMARY -->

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

<!-- A3 -->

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

**The gap.** The integrity check compares the author, the parents and the hash of the metadata with the chain, and the stored metadata with that hash. It does not compare the texts in the database (description, names, source, type of change) with the stored metadata. Only the description was tried. The true text is still there: `GET /api/versions/:id/metadata` gives the signed one. The program was not changed for these tests, so the gap is still open.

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

## B5. Sheets for human readers: prepared, not filled in

- 150 sentences of `qwen3.5:4b` about changes, each from another report of the 25 final songs, 11 or 12 for each of the 13 types.
- [readers/sheet_1.csv](readers/sheet_1.csv) and [readers/sheet_2.csv](readers/sheet_2.csv) have the same sentences in different order. The instructions are in [readers/README.md](readers/README.md). `readers/key.csv` is not for the readers.
- **All 150 sentences had passed our own check**, as all sentences about these reports did. So the readers test whether the check lets wrong sentences through. If nearly every answer is "yes", Cohen's kappa is low or undefined although the readers agree. Then the plain percentage says more.
- Afterwards `python -m article.readers score` writes `results/readers_summary.csv`.
- **No person has read them yet, so there is no result.**

<!-- END -->
