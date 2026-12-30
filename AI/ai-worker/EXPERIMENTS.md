# Experiments with the edit-detection model

What was tested, how, and what came out, for the research article. Every number comes from a run on 22–29 December 2026 and can be found in `experiments/results/`, those of section 19 in `article/results/`. A gentler introduction is in [docs/model-guide.pdf](../../docs/model-guide.pdf).

## Summary

As of 24 December 2026. The worker uses **v3**. All methods have answered the untouched [final test set](#14-final-test) once: 12,100 files from 100 songs of another collection. *Held-out tools* are SoX and Audacity, which no model trained on.

| Question | Result on the final set |
|---|---|
| Does v3 generalise better than v2? | Yes: rank score 0.864 against 0.611 on held-out tools (difference 0.253, 95 % range 0.217 to 0.292; 0.5 is guessing) |
| How many edits by held-out tools does it flag? | 23.6 % (v2 3.1 %, v1 3.6 %). It still misses three of four |
| Does it accuse unedited songs? | 0.7 % of the originals (v2 1.7 %, v1 4.0 %), 0 to 2 % in strong echo |
| Where is it worse than v2? | librosa 75.7 % (v2 92.0 %), pedalboard 37.7 % (v2 54.0 %) |
| Does it find plain speed changes? | Some: 22.8 % with SoX, 27.3 % with Audacity. Here the two are no held-out tools ([section 19](#19-additional-measurements-for-the-article)) |
| Is it also better than v2 on engines of another kind? | No: with Audacity's SBSMS and Signalsmith Stretch the rank scores are close, and v2 flags more ([section 19](#19-additional-measurements-for-the-article)) |
| Does it name the edit correctly? | Rarely: 12.3 % of the edits by held-out tools |
| Do methods without deep learning work? | Hardly: rank score 0.51 to 0.54 on held-out tools |
| Is the gain only due to a similar training tool? | No, but partly: about three fifths of it remain without that tool ([section 13](#13-v3-and-the-versions-after-it)) |
| How fast is it? | 0.4 s for a whole song on a laptop CPU, comparing two files 2.6 s ([section 7](#7-error-analysis-and-speed)) |
| Can the change be measured if the original is available? | Yes: tempo within 0.04 % and pitch within 0.01 semitones on average ([section 6](#6-comparing-two-versions-of-a-recording)) |
| Can the kind of change be named? | On synthetic histories of 20 songs: every cut, replaced part, tempo and pitch change, and for 83.6 % of the pairs exactly the right list of changes. Weak for EQ and reverb on one stem ([section 15](#15-naming-the-changes-between-two-versions)) |
| Can a language model describe the changes without inventing any? | Mostly: a small local model said 96.0 % of the facts correctly. The rest is replaced by fixed sentences ([section 16](#16-a-text-from-a-language-model-checked-against-the-report)) |
| Which approach names changes best? | A small learned model: 82.5 % exactly right, hand-written rules 68.6 %, a language model on its own 65.7 %. Anomaly detection notices 99 % of the changes but also flags 19 % of the harmless copies ([section 17](#17-which-approach-is-best)) |
| Does naming hold on 25 untouched songs? | Yes: 81.6 % exactly right (check songs 82.5 %) and 86 % of the changes named; 81.1 % with the rules of today ([section 18](#18-last-test-several-changes-new-songs-and-costs)) |
| What if several things were changed at once? | Harder: 65 % of the changes several steps apart are named, and 91 % of the names are true. With one set of rules it was 44 and 96 % ([section 18](#18-last-test-several-changes-new-songs-and-costs)) |
| Does "something was changed" work on untouched songs? | Mostly: 92 % of the unknown changes are noticed, with 2.5 % false alarms on MUSDB18 songs (5 of 200 copies; on 100 RWC songs 19.7 % of 700). Weak ones are often missed ([section 18](#18-last-test-several-changes-new-songs-and-costs)) |
| How small may a change be and still be named? | Volume 1 dB, equaliser 3 dB, cuts 2 s, tempo 2 %, pitch half a semitone. Reverb and changes to one stem never reach 90 % ([section 19](#19-additional-measurements-for-the-article)) |
| Can smaller ones be named without new false alarms? | Yes, for three types: cuts from 0.5 s, tempo from 0.5 % and pitch from 25 cents are named in every pair, with no extra alarm on 700 harmless copies. A cut of 0.1 s is often called a change of tempo ([section 20](#20-small-changes-measured-but-not-named)) |
| Are harmless copies of other music left alone too? | Less often: on 100 RWC songs 19.7 % of the copies are flagged (138 of 700), against 2.5 % on MUSDB18 (5 of 200) ([section 20](#20-small-changes-measured-but-not-named)) |
| Is the place of a cut or replaced part right? | Yes, to 0.05 s in the middle for single steps ([section 19](#19-additional-measurements-for-the-article)) |

Sections 2 to 4, 8 and 12 are about v1 and v2 on the 50 development songs.

## Contents

1. [Data and method](#1-data-and-method)
2. [Main result: v1 against v2](#2-main-result-v1-against-v2)
3. [Generalisation to an unseen tool](#3-generalisation-to-an-unseen-tool)
4. [Limits: the smallest detectable change](#4-limits-the-smallest-detectable-change)
5. [Comparison of methods](#5-comparison-of-methods)
6. [Comparing two versions of a recording](#6-comparing-two-versions-of-a-recording)
7. [Error analysis and speed](#7-error-analysis-and-speed)
8. [Negative results and mistakes found on the way](#8-negative-results-and-mistakes-found-on-the-way)
9. [Limitations](#9-limitations)
10. [Reproducing everything](#10-reproducing-everything)
11. [Checklist for the article](#11-checklist-for-the-article)
12. [All results](#12-all-results)
13. [v3 and the versions after it](#13-v3-and-the-versions-after-it)
14. [Final test](#14-final-test)
15. [Naming the changes between two versions](#15-naming-the-changes-between-two-versions)
16. [A text from a language model, checked against the report](#16-a-text-from-a-language-model-checked-against-the-report)
17. [Which approach is best?](#17-which-approach-is-best)
18. [Last test: several changes, new songs and costs](#18-last-test-several-changes-new-songs-and-costs)
19. [Additional measurements for the article](#19-additional-measurements-for-the-article)
20. [Small changes: measured, but not named](#20-small-changes-measured-but-not-named)

## 1. Data and method

### Songs

MUSDB18, compressed version (AAC, 44.1 kHz), mixtures only, mono. For educational use only. MUSDB18-HQ was not found on this machine.

| Split | Songs | Use |
|---|---|---|
| Training | 81 | training v2, its variants, the SVM and the random forest |
| Validation | 15 | choosing the epoch, the design and all thresholds |
| Test | 50 (the MUSDB18 test split) | results only |

Training and validation share no artist. Four of the 100 MUSDB18 training songs were dropped because their artist is also in the test split (Hollow Ground, Skelpolu twice, The Long Wait). v1 was trained in October on 85 songs split by song only, so it did see these artists.

### Edits

All edits are made at 44.1 kHz and then resampled to 22.05 kHz with the resampler the worker uses for uploads (`librosa`, soxr). `edits.py` is used for training and for all tests.

| Edit | Tools in training | Training range |
|---|---|---|
| `time_stretch` | librosa 1.0.0 (phase vocoder), pedalboard 0.9.26 (Rubber Band), ffmpeg 8.1.1 (`atempo`) | ratio 0.67–1.5, 35 % of them within 1–5 % |
| `pitch_shift` | librosa, pedalboard, ffmpeg (`asetrate` + `atempo`) | ±0.2–6 semitones, 35 % of them below 1 |
| `resample` (speed and pitch together) | librosa's resampler, ffmpeg (`asetrate`) | ratio 0.67–1.5, 35 % of them within 1–5 % |

SoX 14.4.2 is the held-out tool: it is never used in training. pedalboard has no plain speed change, so librosa's resampler is used in its place.

Training mix: 31 % unedited, 19 % each stretch, pitch and speed change, 12 % stretch followed by pitch shift. Independently of the label, 30 % of clips get reverb (pedalboard, room size 0.1–0.95), half of them before the edit, as in a live recording that is edited later, and half after it. Another 30 % get a random EQ, 20 % compression and 20 % MP3 encoding. The model should ignore all of these. 29,556 training clips, 4,200 validation clips and 2,700 unedited clips for the thresholds, 4 s each, were prepared once.

**Why reverb is not an edit type.** `MODEL_IMPROVEMENTS.md` suggested a `reverb` class. The first v2 had one. It was dropped because reverb is a normal part of mixing and of every live recording, so it says nothing about tampering.

### Model v2 and its training

Two pictures of a 3 s segment at 22.05 kHz (FFT 512, hop 128: 257 × 517 values): the normal decibel spectrogram, and one with each frequency's own average removed. A CNN with 591,000 weights gives one yes/no answer per edit. AdamW, one-cycle learning rate up to 0.002, weight decay 0.01, batch 128, 8 epochs, random blanking of time and frequency stripes, seeds 0, 1 and 2. The epoch with the lowest validation loss is kept.

**Threshold rule:** at most 1 % of the unedited validation segments may be flagged by any answer. The answers are then moved so that each threshold is 0.5. A file is flagged when the average of an answer over its segments is above 0.5. The original values are in `model_cards/v2/model_card.json`.

**Deployed model:** seed 2, chosen because it has the lowest validation loss (0.350, against 0.362 and 0.359).

### Test sets

Each of the 50 test songs gives one 30 s excerpt (position drawn with seed 2026) and 149 versions of it: 7,450 files. `experiments/results/testsets.csv` lists the song, tool, parameters and seed of each.

| Set | Conditions | Content |
|---|---|---|
| `indist` | 9 | v1's own setup: librosa edits made at 22.05 kHz after ffmpeg's resampler |
| `tools` | 32 | stretch ×0.8, 0.9, 1.1, 1.25 and pitch ±1, ±3 semitones with each of the four tools |
| `strength` | 60 | stretch ×0.67–1.5 and pitch ±0.25–6 semitones, with librosa and with SoX |
| `resample` | 10 | plain speed changes ×0.67–1.5 with SoX |
| `combined` | 8 | stretch, then pitch shift, with librosa and with SoX |
| `mixing` | 7 | volume, three EQs, compression, two reverbs |
| `rooms` | 20 | the song played in an auditorium, a gym and a train station; heavy digital reverb; and songs edited after being played in the auditorium or the station |
| `originals` | 3 | unedited, MP3 128 and 320 kbit/s |

The rooms are echoes recorded in real places, from the MIT IR Survey (Traer and McDermott, PNAS 2016). They are never used in training. **Licence:** the authors' page states none, and the one mirror whose terms were read says "unknown". The recordings are therefore only used locally for this test and are not passed on. (An earlier version of this file named CC-BY 4.0. That came from a search summary and could not be confirmed at the source.)

The set `audacity` was added for v3. It has 13 more conditions (650 files): Change Tempo ×0.8–1.25, Change Pitch ±1 and ±3 semitones, Change Speed and Pitch ×0.8–1.25, and a file that was only opened and exported. All were made in the real Audacity 3.7.9 with its default settings and exported as 16-bit WAV. Audacity is held out, like SoX.

### Final test set

The 50 songs above were looked at many times while v2 was made, so they are now a **development set**. A second, untouched set decides how good v3 really is:

| | Development set | Final set |
|---|---|---|
| Songs | 50 from MUSDB18 | 100 from the RWC Music Database (50 of RWC-P, pop; 50 of RWC-G, mixed genres) |
| Echoes | MIT IR Survey | York Minster chapter house (two positions), Ely Cathedral Lady Chapel |
| Tools never used in training | SoX, Audacity | SoX, Audacity |
| Files | 8,100 | 12,100 |
| List | `testsets.csv` | `final.csv`, with the SHA-256 of every file |

Rules, written down before v3 was trained:

1. The final set was built before the training of v3 and no model has been run on it.
2. Every choice (settings, epochs, seed, threshold) is made on validation songs.
3. `evaluate.py --final` answers once per model. It refuses a second run and stops if a file has changed.
4. The result is reported whatever it is. Nothing is tuned afterwards.

Licences: RWC (Goto et al., 2002 and 2003, [Zenodo 18656623](https://zenodo.org/records/18656623)) CC BY-NC 4.0; [York](https://zenodo.org/records/4040994) and [Ely](https://zenodo.org/records/5150020) echoes CC BY-NC-SA 4.0 according to the licence file inside the data; the [Aachen Cathedral chapel](https://zenodo.org/records/23312556) echoes used for validation CC BY 4.0. None of the audio is in this repository.

### Metrics

A file counts as **flagged** when the model reports any edit. **Right edits** means that exactly the true set of edits is reported. With 50 files per condition the uncertainty is large: 0 of 50 is compatible with up to 7 %, and 45 of 50 with 79–96 % (Wilson 95 % intervals, in `summary.csv`). For v2 all numbers are means over three seeds, with the lowest and highest seed in brackets.

## 2. Main result: v1 against v2

Share of files flagged. For edited files higher is better, for unedited files lower. `versions.csv`

| Test files | v1 | v2 |
|---|---|---|
| **Edited** | | |
| `tools`, all four | 11.4 % | **47.0 %** (45.7–48.1) |
| librosa | 43.8 % | **90.8 %** (90.0–91.2) |
| pedalboard | 1.5 % | **71.9 %** (70.0–75.2) |
| ffmpeg | 0.2 % | **19.6 %** (17.0–21.0) |
| SoX (held out) | 0.0 % | 5.6 % (5.0–6.0) |
| `strength` | 22.0 % | **47.5 %** (46.5–48.8) |
| `combined`, librosa | 98.0 % | 99.5 % (99.5–99.5) |
| `combined`, SoX | 0.5 % | **23.0 %** (20.5–25.5) |
| `resample` (plain speed change, SoX) | 0.4 % | 3.1 % (0.4–5.6) |
| `indist` (v1's own setup) | **100 %** | 32.1 % (27.8–35.5) |
| **Unedited** | | |
| original, MP3 128 and 320 | 0.0 % | 0.0 % (0.0–0.0) |
| volume, EQ or compression changed | 0.0 % | 0.0 % (0.0–0.0) |
| reverb 0.3 and 0.7 | 0.0 % | 1.0 % (0.0–2.0) |

- **"Edited or not" works for two of the three training tools.** When v2 flags a file it is almost always right, but it misses about half of the edited files. "Not flagged" is therefore not evidence that a file is original.
- **The type of edit is unreliable.** v2 names exactly the right edits in 19.2 % of the `tools` files (standard deviation over the seeds 0.8 points; v1: 5.8 %). It mostly calls pitch shifts time-stretches (35 % against 12 % named correctly, see the confusion matrix). For this reason the panel says "speed or pitch probably changed" and gives the type only as the closest match.
- **Mixing changes are not mistaken for tempo or pitch edits** (0 % for volume, EQ and compression).
- **v1 is better on its own test.** `indist` edits are made at 22.05 kHz after ffmpeg's resampler. v2 was trained on edits made at 44.1 kHz, as in real use, and flags only a third of them.

Figures: [confusion matrix](experiments/results/figures/confusion_v2.png), [training curve](experiments/results/figures/training_v2.png).

### In rooms

| Files | v1 | v2 |
|---|---|---|
| unedited, auditorium | 2.0 % | 2.0 % (0.0–4.0) |
| unedited, gym | 2.0 % | 3.3 % (2.0–6.0) |
| unedited, heavy digital reverb | 0.0 % | 2.0 % (2.0–2.0) |
| **unedited, train station** | 4.0 % | **53.3 %** (50.0–58.0) |
| edited in the auditorium | 16.0 % | 57.8 % (52.0–61.3) |
| edited in the station | 26.8 % | 91.8 % (90.0–93.5) |

In the auditorium v2 works about as well as without a room. In the station it flags half of the unedited songs, so its answer means little there. In that recording the echo is about 14 dB stronger than the direct sound. A likely reason is that such an echo smears note onsets as an edit does; this was not tested. Only the room echo was simulated: no crowd, loudspeakers or phone microphones.

## 3. Generalisation to an unseen tool

SoX was never used in training. v2 flags 5.6 % of its stretches and pitch shifts, so **v2 does not generalise to SoX** in any useful way. The exceptions are large upward pitch shifts (49 % at +6 semitones) and stretch plus pitch shift together (23 %). Even ffmpeg, which is in the training data, reaches only 19.6 %. SoX's `tempo` and ffmpeg's `atempo` both overlap short pieces of the original sound, which probably leaves fewer traces than the phase vocoder in librosa.

## 4. Limits: the smallest detectable change

Smallest change from which at least 90 % of files are flagged, and every larger tested change too. Data: `figures/strength.csv`.

| Edit | v1 | v2 |
|---|---|---|
| Slower, librosa | ×0.67 (the largest tested) | **×0.97** |
| Faster, librosa | not reached | **×1.10** |
| Pitch up, librosa | not reached | **+0.25 semitones** (the smallest tested) |
| Pitch down, librosa | not reached | not reached: 90–94 % at −0.25 and −0.5, but 39 % at −6 |
| Any stretch or pitch shift, SoX | not reached | not reached |
| Plain speed change, SoX | not reached | not reached (at most a few files per condition) |

![Share of files flagged against edit strength](experiments/results/figures/strength.png)

Larger downward pitch shifts are harder for v2, not easier. Shifting down removes high frequencies and with them, probably, part of the traces.

## 5. Comparison of methods

Three methods without deep learning, fitted on v3's 29,556 training clips, with the same calibration clips and the same threshold rule as v3:

- **Rules:** how far the tuning is from A440, and how smeared the drum hits are. Only for tempo and pitch.
- **SVM** and **random forest:** mean and spread over time of MFCCs and spectral features of a 3 s segment, one classifier per edit.

Rank score, 0.5 is guessing (`final_summary.csv`, `development.csv`):

| Files | Rules | SVM | Random forest | v1 | v2 | v3 |
|---|---|---|---|---|---|---|
| Final set, held-out tools | 0.509 | 0.526 | 0.537 | 0.509 | 0.611 | **0.864** |
| Final set, librosa | 0.735 | 0.787 | 0.747 | 0.905 | **0.995** | 0.984 |
| Final set, pedalboard | 0.571 | 0.690 | 0.614 | 0.586 | **0.949** | 0.944 |
| Final set, ffmpeg | 0.507 | 0.547 | 0.545 | 0.507 | 0.756 | **0.904** |
| Final set, SoX speed change | 0.492 | 0.550 | 0.594 | 0.489 | 0.797 | **0.862** |
| Development, librosa | 0.687 | 0.740 | 0.754 | 0.918 | **0.997** | 0.991 |
| Development, SoX | 0.480 | 0.518 | 0.523 | 0.481 | 0.688 | **0.891** |

- The simple methods hear something with librosa and with two edits at once (0.85 to 0.91), and almost nothing elsewhere. With the shared threshold rule they flag almost none of the edited files (final set: at most 1.3 % outside rooms, except the forest's 13.0 % for two librosa edits).
- They get averages over a whole segment. The traces of an edit are short and small, which may be why a network that sees the full picture does better. That was not tested separately.
- The first runs of these methods, on the clips of the first v2, were replaced by these.
- The CNN variants of the old plan are covered by the versions in [experiments/history](experiments/history/README.md).

## 6. Comparing two versions of a recording

`compare.py` gets the original and the suspect. It finds the pitch shift by sliding the average semitone spectrum, undoes it, lines both files up with one tempo and as few jumps as possible (`alignment.py`), and compares the matching moments in eight frequency bands. No training is involved. The table was made again with this alignment. Before, dynamic time warping was used, which was as exact here but took cuts for tempo changes.

Test: 50 songs × 28 conditions plus 50 songs in which 5 s were replaced with another song (1,450 pairs). The original is the 30 s excerpt and the suspect the edited middle 24 s, so the two do not start together. Stretches, pitch shifts and speed changes were made with SoX. The cut-off for replaced parts (`DIFFERENT_BELOW`) comes from three tuning songs of section 15. Full table: `compare_summary.csv`, all pairs: `compare_pairs.csv`.

| Edit | Tempo error (%) | Pitch error (semitones) | Volume error (dB) | EQ error (dB) |
|---|---|---|---|---|
| unedited | 0.011 | 0.001 | 0.05 | – |
| mp3 128 | 0.009 | 0.001 | 0.47 | – |
| stretch 0.67 | 0.020 | 0.006 | 0.11 | – |
| stretch 0.9 | 0.014 | 0.005 | 0.07 | – |
| stretch 0.99 | 0.017 | 0.007 | 0.02 | – |
| stretch 1.01 | 0.014 | 0.007 | 0.02 | – |
| stretch 1.1 | 0.013 | 0.006 | 0.06 | – |
| stretch 1.5 | 0.034 | 0.008 | 0.13 | – |
| pitch -6 | 0.024 | 0.004 | 0.14 | – |
| pitch -1 | 0.016 | 0.003 | 0.03 | – |
| pitch -0.25 | 0.010 | 0.007 | 0.01 | – |
| pitch 0.25 | 0.014 | 0.009 | 0.09 | – |
| pitch 1 | 0.014 | 0.005 | 0.13 | – |
| pitch 6 | 0.020 | 0.007 | 0.11 | – |
| speed 0.67 | 0.012 | 0.006 | 0.04 | – |
| speed 0.9 | 0.010 | 0.004 | 0.02 | – |
| speed 0.99 | 0.014 | 0.005 | 0.01 | – |
| speed 1.01 | 0.012 | 0.005 | 0.02 | – |
| speed 1.1 | 0.012 | 0.004 | 0.02 | – |
| speed 1.5 | 0.015 | 0.003 | 0.05 | – |
| stretch 0.8 + pitch -3 | 0.022 | 0.005 | 0.21 | – |
| stretch 1.25 + pitch 3 | 0.033 | 0.008 | 0.27 | – |
| gain_down | 0.011 | 0.001 | 0.05 | – |
| eq_bass | 0.010 | 0.002 | 0.03 | 0.09 |
| eq_treble | 0.011 | 0.001 | 0.07 | 0.12 |
| eq_mid | 0.011 | 0.001 | 0.39 | 0.15 |
| compression | 0.011 | 0.001 | 5.78 | – |
| reverb 0.7 | 0.019 | 0.005 | 2.56 | – |
| replaced part | 0.019 | 0.006 | 0.05 | – |

- **Tempo and pitch** are found almost exactly, also for 1 % speed changes and 0.25 semitones, which the detector cannot hear. Plain speed changes, which are hard for the detector, are easy here.
- **Replaced parts:** 99.7 % of the replaced 5 s is marked, and 0.20 % of the file wrongly.
- **Volume** is measured per band and reported as the median. Compression and reverb really change the level, so there the "error" (5.8 and 2.6 dB) is the level change caused by the effect. MP3 at 128 kbit/s shows 0.47 dB, which fits the small volume reduction we expect from the LAME encoder; this was not checked further.
- **Compression** shows as a dynamics ratio of 0.86 on average (1.0 = unchanged). The ratio tells that the dynamics changed. It does not give the compressor's setting of 4:1.
- **Limits:** the shift must be within ±8 semitones and the tempo ratio between about 0.5 and 2. All pairs come from the same digital master. Live versions, remasters and phone recordings were not tested.
- **Not in the panel yet:** versions are now stored with their audio, so the panel can compare them. That is planned with the history view. Songs registered the old way have only a hash.

## 7. Error analysis and speed

### Errors of v3

`python -m experiments.errors v3_seed0`, on the development files, without changes below 5 % speed or 1 semitone.

- 3,055 clear mistakes: 3,038 missed edits and 17 false alarms. v3 is wrong by staying silent.
- The ten worst mistakes, one per song, are nine speed changes of ×0.67 or ×1.5 and one 5 % tempo change, all made with SoX and all missed (`results/errors_v3_seed0.csv`).
- **It depends strongly on the song.** On the development files 11 clear edits are missed for the easiest song and 95 for the hardest. On the final set v3 finds between 0 and 98 % of a song's edits by held-out tools, half of the songs lie between 6 and 35 %, and 14 songs are above 50 % (`results/final_songs.csv`; v2 finds none at all in 87 of 100 songs). It finds twice as many in the mixed genres (31.8 %) as in pop (15.5 %).
- **Part of this is suspicion, not detection.** `RWC_G061` and `RWC_G021`, two of the songs with the most edits found (98 and 88 %), are also the only two songs that v3 accuses when they are unedited.
- It rarely tells a pitch shift from a tempo change: of the single pitch shifts in the final set about half are flagged, but only 13 to 18 % are called a pitch shift and nothing else.

### Speed

`python -m experiments.speed weights/v3/mixauditor-v3.pt`, ten whole songs (median 4:13), Intel Core i5-13500H, without the graphics card (`results/speed.csv`):

| Step | Median | Longest |
|---|---|---|
| Load the WAV file | 0.12 s | 0.22 s |
| v3, 20 segments | 0.30 s | 0.34 s |
| Detector in total | 0.42 s | 0.52 s |
| Compare with the original | 2.58 s | 3.56 s |

The detector takes about the same time for every song, because it never hears more than 20 segments. Uploading and MP3 decoding are not included.

## 8. Negative results and mistakes found on the way

- **v1's 100 % was an artefact of the test.** With the same tool and sample rate as in training it is perfect, with SoX it finds nothing (section 2). Even the resampler matters: for the same librosa stretches of 50 songs, v1 named the edit correctly for 97–98 % of segments after ffmpeg's resampler and for 1–2 % after librosa's, which the worker uses.
- **Fixed rules do not work** (first run with the first v2's clips, repeated with v3's, section 5). Tuning distance and onset sharpness flag edited files no more often than unedited ones. Finished songs differ from each other far more than an edit changes them.
- **MFCC and spectral features do not work** with an SVM or a random forest (the same two runs). They describe tone colour, and the traces of an edit are small time–frequency details.
- **Plain speed changes stay very hard.** No design in the search below found more than 15 % of them on the validation songs at 1 % false alarms, although the ranking was better than chance (AUC 0.75–0.85 with the tone colour left in). Without the tone colour the results were mixed: AUC 0.48–0.50 with the linear spectrogram, 0.71–0.73 with Mel. The unusual overall tone of a song is therefore one hint, but probably not the only one, and all hints are weak.
- **The first v2 was too weak.** v1's network with the new data found 27 % of edited validation segments at 1 % false alarms after 20 epochs, and it was memorising its 81 songs. The design search (first v2's clips and answers, validation songs only, one seed each, so small differences mean little):

| Design | Epochs | Edited segments found | Train loss | Validation loss |
|---|---|---|---|---|
| v1's network, Mel, old settings | 20 | 27.4 % | 0.195 | 0.365 (best epoch) |
| Mel, new settings (one-cycle learning rate, weight decay 0.01) | 4 | 36.5 % | 0.311 | 0.369 |
| Mel, two views | 4 | 36.8 % | 0.319 | 0.361 |
| Mel, only the view without tone colour | 5 | 30.3 % | 0.340 | 0.381 |
| Linear spectrogram, one view | 4 | 41.3 % | 0.331 | 0.344 |
| Linear, only the view without tone colour | 4 | 29.8 % | 0.381 | 0.376 |
| Linear, two views | 4 | 42.9 % | 0.311 | 0.332 |
| Linear, two views | 12 | 39.0 % | 0.202 | 0.355 |
| Linear, two views, masking | 12 | 48.0 % | 0.276 | 0.322 |
| Finest time grid (hop 128), two views | 4 | 48.8 % | 0.295 | 0.320 |
| **Finest grid, two views, masking (chosen)** | 8 | 56.1 % | 0.280 | 0.301 |
| Finest grid, two views, masking, random tone curve | 8 | 54.1 % | 0.294 | 0.295 |

  The random tone curve did not find more edits, so the simpler design was kept. It did lower the false alarms on clips that were only mixed (0.7 against 1.8 % of segments), which is worth another look with more seeds.

  The second view makes no clear difference (41.3 against 42.9 %). It was kept because it does no harm.
- **Whole-semitone pitch shifts in training did not help.** The first v2 often called whole-semitone shifts time-stretches. All training shifts were random amounts, which leave a song out of tune, so the model might have used the tuning as its clue. Half of the shifts were then made whole semitones and three seeds retrained. On validation clips with whole-semitone shifts, 10.4 % were named exactly right, against 9.9 % before, and slightly fewer edited clips were found (48.1 against 49.7 %). The change was undone. The problem was first noticed in the test results. Predictions: `v2whole_seed*.csv`, made before the `rooms` set existed.
- **A threshold for the whole file did not help.** Limits set on 30 s validation excerpts (450 unedited and 450 with ordinary mixing) raised the flagged `tools` files of the first v2 from 37.7 to 59.3 %, but the false alarms on unedited test songs from 1.6 to 11.3 %. At equal false alarms both rules find about the same (SoX 6.5 against 6.7 %, librosa 79.5 against 83.7 %). 15 validation songs are too few to set such a limit. The rule was not adopted and its script not kept; the numbers are in `file_rule.csv`.
- **The reverb answer was a mistake.** The first v2 reported reverb as an edit. Its replacement treats reverb as something to ignore and is better on the same files: 47.0 against 37.5 % of `tools` files flagged as a speed or pitch change, with every new seed above every old one. The cause is not isolated, because the training mix and the number of answers changed as well. `versions.csv` has both (`v2first`). The exception is the train station, where false alarms rose from 42.0 to 53.3 %.
- **Unequal audio broke the classical methods at first.** Training clips were rounded to 16 bits and test files were not. That shifted some spectral features by up to 2.5 standard deviations and gave the SVM 15 % false alarms. After giving both the same rounding the false alarms fell to 0 %. The results above are from the corrected run.
- **The loudness floor of v1 depended on the batch.** The worker computed it over all segments of a file together, while training used one segment at a time. It is now per segment. On 60 files this moved v1's score by at most 0.056 and changed no verdict.
- **Phase, more edit engines and their combination brought nothing that matters over v3** (section 13).
- **Whole semitones failed a second time.** Trained on v6's clips with half of the pitch shifts in whole semitones, v7 is worse than v3 everywhere (section 13).
- **Two ways of ranking the versions gave wrong winners**: own thresholds favoured v3, a shared limit of 1 % false alarms favoured v5. Both followed from a few songs and thresholds, see the [experiment log](experiments/history/README.md).

## 9. Limitations

- Only 81 songs for training, all from one dataset, mostly Western pop and rock. The final set adds 100 songs from a Japanese research collection, but no commercial releases.
- The MUSDB18 originals are already AAC-compressed, so "original" means "decoded once from AAC".
- Files are mono, 30 s long, and edited as a whole. Stereo processing, edits of single stems and real edits found online were not tested.
- Two held-out tools in the final test, two more engines in section 19. SoX works by overlapping short pieces of sound, like ffmpeg's `atempo` and audiotsm, so it is new to the model as a program but not as a kind of algorithm. Section 13 measures how much that matters.
- Results depend strongly on the song (section 7).
- The `mixing` test uses pedalboard, which also made the random EQ, compression and reverb in training. It shows that v2 ignores such mixing, not that it ignores every plugin.
- With 15 validation songs, the 1 % false alarm limit is only roughly known for new songs.
- A finished mix already contains EQ, compression and reverb. From one file nobody can tell whether they were added later, so v2 does not report them.
- The test songs were looked at more than once while v2 was developed (section 8). Design choices were made on validation songs, but two changes were suggested by test results, so the test numbers may be slightly optimistic.
- Rooms with a long, strong echo cause false alarms in v2, rarely in v3. Real live recordings were not tested.

## 10. Reproducing everything

Hardware: Intel Core i5-13500H, 32 GB RAM, NVIDIA RTX 4060 Laptop (8 GB), Windows 11. Python 3.14.6, torch 2.12.0 (CUDA 13.0), torchaudio 2.11.0, librosa 1.0.0, pedalboard 0.9.26, scikit-learn 1.9.1, numpy 2.4.6, scipy 1.18.1, matplotlib 3.11.2, ffmpeg 8.1.1, SoX 14.4.2.

`MIXAUDITOR_DATA` names the folder with `sources`, `pools`, `testsets` and `rooms`. The room echoes come from the [MIT IR Survey](https://mcdermottlab.mit.edu/Reverb/IR_Survey.html), unpacked into `rooms/`.

```bash
cd AI/ai-worker
pip install -r requirements-train.txt
python prepare_musdb.py path/to/musdb18 $MIXAUDITOR_DATA/sources
python make_pool.py $MIXAUDITOR_DATA/sources $MIXAUDITOR_DATA/pools
python -m experiments.build_testsets
python -m experiments.evaluate v1 weights/v1/mixauditor.pt
for s in 0 1 2; do
  python train.py --pools $MIXAUDITOR_DATA/pools --seed $s --out weights/v2/seed$s.pt
  python -m experiments.evaluate v2_seed$s weights/v2/seed$s.pt
done
cp weights/v2/seed2.pt weights/v2/mixauditor-v2.pt
python -m experiments.versions      # v1, first v2 and v2 on every test set
python -m experiments.summarise     # one row per method and condition, with 95 % intervals
python -m experiments.figures
python -m experiments.model_cards
python -m experiments.tables        # section 12 of this file

# section 13: v3 and later versions. v3's clips; v5 and v7 have a build_clips.py in their folder
python make_pool.py $MIXAUDITOR_DATA/sources $MIXAUDITOR_DATA/pools-v3 --echoes $MIXAUDITOR_DATA/echoes/aachen
python -m experiments.unseen_clips unseen && python -m experiments.unseen_clips whole
for v in v3 v4_phase v5_engines v6_phase_engines; do for s in 0 1 2; do
  python -m experiments.lab $v --seed $s && python -m experiments.lab $v --seed $s --test
done; done
python -m experiments.ranking
python -m experiments.history.v3_without_audiotsm.build_clips   # then lab, seeds 0 to 2, as above
for m in rules svm forest; do python -m experiments.baselines $m; done
python -m experiments.development rules svm forest v1 v2 v3 v3_without_audiotsm v4_phase v5_engines v6_phase_engines
for s in 0 1 2; do python -m experiments.lab v3 --seed $s --export; done
cp weights/v3/worker_seed0.pt weights/v3/mixauditor-v3.pt

# section 14: once per method
python -m experiments.evaluate v1 weights/v1/mixauditor.pt --final
for s in 0 1 2; do
  python -m experiments.evaluate v2_seed$s weights/v2/seed$s.pt --final
  python -m experiments.evaluate v3_seed$s weights/v3/worker_seed$s.pt --final
done
for m in rules svm forest; do python -m experiments.baselines $m --final; done
python -m experiments.final
python -m experiments.errors v3_seed0
python -m experiments.speed weights/v3/mixauditor-v3.pt
python -m experiments.model_cards
```

One training run took about 10 minutes and one evaluation about 2. The same seed gives the same model on this machine: two runs of the first v2 gave identical logs. The final v2 was not run twice. The first v2 can be rebuilt from commit `712fd2b` plus the network in `model.py`; its weights are kept outside Git.

## 11. Checklist for the article

| Item | State |
|---|---|
| Data and method, threshold rule | done (section 1) |
| v1 against v2, three seeds | done (section 2) |
| Generalisation to a held-out tool | done (section 3) |
| Limits per edit type, speed-ups, combined edits | done (sections 2 and 4) |
| Comparison of methods and CNN variants | done (sections 5, 13 and 14) |
| Comparison of two versions | done (section 6), not reviewed yet |
| Final test on untouched songs | done (section 14) |
| Error analysis and speed | done (section 7) |
| Figures: strength, confusion matrix, training curve | done |
| Figure: comparison of methods | **missing**, the numbers are in section 14 |
| Negative results | done (sections 8 and 13) |
| Reproducibility, model cards | done |
| MUSDB18-HQ | not on this machine, so the compressed version was used |

## 12. All results

Generated by `python -m experiments.tables`. Do not edit by hand.

- **Flagged:** share of files in which the model reports any edit. For unedited files these are false alarms.
- **Right edits:** share of files with exactly the true set of edits reported.
- **AUC:** how well the score separates these files from the 50 unedited test songs. 0.5 is chance, 1.0 is perfect.
  Those songs were not played in a room, so in `rooms` the echo alone raises the AUC. Compare with the unedited rows there.
- v1 is one model, with the 95 % Wilson interval of its share. v2 is the mean of three seeds, with the lowest and highest seed.

### `indist`: v1's own setup

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| original | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| time_stretch 0.8 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 31.3 % (26.0 %–34.0 %) | 100.0 % | 19.3 % | 1.000 | 0.929 |
| time_stretch 0.9 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 34.7 % (24.0 %–42.0 %) | 100.0 % | 23.3 % | 1.000 | 0.931 |
| time_stretch 1.1 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 43.3 % (34.0 %–52.0 %) | 100.0 % | 32.7 % | 1.000 | 0.937 |
| time_stretch 1.25 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 48.0 % (34.0 %–62.0 %) | 100.0 % | 37.3 % | 1.000 | 0.941 |
| pitch_shift -3 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 7.3 % (4.0 %–14.0 %) | 100.0 % | 3.3 % | 1.000 | 0.731 |
| pitch_shift -1 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 23.3 % (20.0 %–26.0 %) | 100.0 % | 6.0 % | 1.000 | 0.821 |
| pitch_shift 1 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 30.7 % (28.0 %–34.0 %) | 100.0 % | 5.3 % | 1.000 | 0.907 |
| pitch_shift 3 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 38.0 % (34.0 %–44.0 %) | 100.0 % | 5.3 % | 1.000 | 0.941 |

### `tools`: four editing tools

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| time_stretch 0.8 librosa | 50 | 72.0 % (58.3 %–82.5 %) | 98.0 % (98.0 %–98.0 %) | 0.0 % | 53.3 % | 0.986 | 1.000 |
| time_stretch 0.9 librosa | 50 | 58.0 % (44.2 %–70.6 %) | 95.3 % (94.0 %–96.0 %) | 0.0 % | 56.7 % | 0.969 | 0.999 |
| time_stretch 1.1 librosa | 50 | 28.0 % (17.5 %–41.7 %) | 90.7 % (88.0 %–92.0 %) | 0.0 % | 64.0 % | 0.913 | 0.998 |
| time_stretch 1.25 librosa | 50 | 14.0 % (7.0 %–26.2 %) | 90.7 % (88.0 %–92.0 %) | 0.0 % | 67.3 % | 0.862 | 0.998 |
| pitch_shift -3 librosa | 50 | 62.0 % (48.1 %–74.1 %) | 72.0 % (68.0 %–78.0 %) | 62.0 % | 11.3 % | 0.972 | 0.995 |
| pitch_shift -1 librosa | 50 | 48.0 % (34.8 %–61.5 %) | 86.0 % (82.0 %–90.0 %) | 48.0 % | 10.7 % | 0.939 | 0.997 |
| pitch_shift 1 librosa | 50 | 38.0 % (25.9 %–51.8 %) | 94.0 % (92.0 %–96.0 %) | 38.0 % | 3.3 % | 0.926 | 0.998 |
| pitch_shift 3 librosa | 50 | 30.0 % (19.1 %–43.8 %) | 99.3 % (98.0 %–100.0 %) | 30.0 % | 0.0 % | 0.913 | 1.000 |
| time_stretch 0.8 pedalboard | 50 | 4.0 % (1.1 %–13.5 %) | 98.0 % (98.0 %–98.0 %) | 0.0 % | 60.7 % | 0.714 | 0.999 |
| time_stretch 0.9 pedalboard | 50 | 2.0 % (0.4 %–10.5 %) | 78.0 % (76.0 %–80.0 %) | 0.0 % | 60.7 % | 0.636 | 0.993 |
| time_stretch 1.1 pedalboard | 50 | 0.0 % (0.0 %–7.1 %) | 33.3 % (30.0 %–40.0 %) | 0.0 % | 24.7 % | 0.546 | 0.945 |
| time_stretch 1.25 pedalboard | 50 | 0.0 % (0.0 %–7.1 %) | 34.7 % (26.0 %–44.0 %) | 0.0 % | 26.7 % | 0.527 | 0.948 |
| pitch_shift -3 pedalboard | 50 | 2.0 % (0.4 %–10.5 %) | 74.0 % (72.0 %–76.0 %) | 2.0 % | 17.3 % | 0.592 | 0.992 |
| pitch_shift -1 pedalboard | 50 | 0.0 % (0.0 %–7.1 %) | 78.0 % (76.0 %–82.0 %) | 0.0 % | 16.0 % | 0.562 | 0.994 |
| pitch_shift 1 pedalboard | 50 | 2.0 % (0.4 %–10.5 %) | 91.3 % (90.0 %–92.0 %) | 2.0 % | 13.3 % | 0.595 | 0.998 |
| pitch_shift 3 pedalboard | 50 | 2.0 % (0.4 %–10.5 %) | 88.0 % (84.0 %–90.0 %) | 2.0 % | 10.7 % | 0.655 | 0.999 |
| time_stretch 0.8 ffmpeg | 50 | 2.0 % (0.4 %–10.5 %) | 81.3 % (78.0 %–86.0 %) | 0.0 % | 61.3 % | 0.586 | 0.993 |
| time_stretch 0.9 ffmpeg | 50 | 0.0 % (0.0 %–7.1 %) | 22.0 % (16.0 %–26.0 %) | 0.0 % | 14.7 % | 0.526 | 0.927 |
| time_stretch 1.1 ffmpeg | 50 | 0.0 % (0.0 %–7.1 %) | 0.7 % (0.0 %–2.0 %) | 0.0 % | 0.0 % | 0.480 | 0.695 |
| time_stretch 1.25 ffmpeg | 50 | 0.0 % (0.0 %–7.1 %) | 7.3 % (4.0 %–10.0 %) | 0.0 % | 5.3 % | 0.460 | 0.841 |
| pitch_shift -3 ffmpeg | 50 | 0.0 % (0.0 %–7.1 %) | 2.7 % (2.0 %–4.0 %) | 0.0 % | 2.0 % | 0.535 | 0.747 |
| pitch_shift -1 ffmpeg | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.525 | 0.576 |
| pitch_shift 1 ffmpeg | 50 | 0.0 % (0.0 %–7.1 %) | 2.0 % (0.0 %–4.0 %) | 0.0 % | 2.0 % | 0.497 | 0.744 |
| pitch_shift 3 ffmpeg | 50 | 0.0 % (0.0 %–7.1 %) | 40.7 % (36.0 %–46.0 %) | 0.0 % | 8.0 % | 0.487 | 0.975 |
| time_stretch 0.8 sox | 50 | 0.0 % (0.0 %–7.1 %) | 18.0 % (16.0 %–20.0 %) | 0.0 % | 12.0 % | 0.585 | 0.915 |
| time_stretch 0.9 sox | 50 | 0.0 % (0.0 %–7.1 %) | 4.7 % (4.0 %–6.0 %) | 0.0 % | 3.3 % | 0.523 | 0.839 |
| time_stretch 1.1 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.477 | 0.614 |
| time_stretch 1.25 sox | 50 | 0.0 % (0.0 %–7.1 %) | 2.7 % (2.0 %–4.0 %) | 0.0 % | 2.7 % | 0.457 | 0.713 |
| pitch_shift -3 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.526 | 0.620 |
| pitch_shift -1 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.507 | 0.534 |
| pitch_shift 1 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.7 % (0.0 %–2.0 %) | 0.0 % | 0.7 % | 0.500 | 0.676 |
| pitch_shift 3 sox | 50 | 0.0 % (0.0 %–7.1 %) | 18.7 % (16.0 %–22.0 %) | 0.0 % | 6.0 % | 0.505 | 0.908 |

### `strength`: small and large edits

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| time_stretch 0.67 librosa | 50 | 94.0 % (83.8 %–97.9 %) | 100.0 % (100.0 %–100.0 %) | 0.0 % | 45.3 % | 1.000 | 1.000 |
| time_stretch 0.75 librosa | 50 | 76.0 % (62.6 %–85.7 %) | 99.3 % (98.0 %–100.0 %) | 0.0 % | 49.3 % | 0.991 | 1.000 |
| time_stretch 0.85 librosa | 50 | 72.0 % (58.3 %–82.5 %) | 96.7 % (96.0 %–98.0 %) | 0.0 % | 53.3 % | 0.977 | 1.000 |
| time_stretch 0.9 librosa | 50 | 58.0 % (44.2 %–70.6 %) | 95.3 % (94.0 %–96.0 %) | 0.0 % | 56.7 % | 0.969 | 0.999 |
| time_stretch 0.95 librosa | 50 | 50.0 % (36.6 %–63.4 %) | 96.0 % (96.0 %–96.0 %) | 0.0 % | 64.0 % | 0.954 | 0.999 |
| time_stretch 0.97 librosa | 50 | 46.0 % (33.0 %–59.6 %) | 90.7 % (88.0 %–94.0 %) | 0.0 % | 62.0 % | 0.944 | 0.998 |
| time_stretch 0.98 librosa | 50 | 44.0 % (31.2 %–57.7 %) | 88.7 % (86.0 %–92.0 %) | 0.0 % | 60.0 % | 0.943 | 0.997 |
| time_stretch 0.99 librosa | 50 | 40.0 % (27.6 %–53.8 %) | 82.0 % (80.0 %–84.0 %) | 0.0 % | 56.7 % | 0.938 | 0.994 |
| time_stretch 1.01 librosa | 50 | 36.0 % (24.1 %–49.9 %) | 75.3 % (72.0 %–78.0 %) | 0.0 % | 55.3 % | 0.930 | 0.992 |
| time_stretch 1.02 librosa | 50 | 32.0 % (20.8 %–45.8 %) | 83.3 % (82.0 %–84.0 %) | 0.0 % | 58.7 % | 0.931 | 0.995 |
| time_stretch 1.03 librosa | 50 | 38.0 % (25.9 %–51.8 %) | 88.0 % (86.0 %–90.0 %) | 0.0 % | 61.3 % | 0.926 | 0.996 |
| time_stretch 1.05 librosa | 50 | 32.0 % (20.8 %–45.8 %) | 89.3 % (88.0 %–92.0 %) | 0.0 % | 64.7 % | 0.920 | 0.997 |
| time_stretch 1.1 librosa | 50 | 28.0 % (17.5 %–41.7 %) | 90.7 % (88.0 %–92.0 %) | 0.0 % | 64.0 % | 0.913 | 0.998 |
| time_stretch 1.15 librosa | 50 | 22.0 % (12.8 %–35.2 %) | 91.3 % (90.0 %–92.0 %) | 0.0 % | 65.3 % | 0.888 | 0.998 |
| time_stretch 1.25 librosa | 50 | 14.0 % (7.0 %–26.2 %) | 90.7 % (88.0 %–92.0 %) | 0.0 % | 67.3 % | 0.862 | 0.998 |
| time_stretch 1.5 librosa | 50 | 2.0 % (0.4 %–10.5 %) | 93.3 % (90.0 %–96.0 %) | 0.0 % | 72.7 % | 0.784 | 0.997 |
| pitch_shift -6 librosa | 50 | 78.0 % (64.8 %–87.2 %) | 39.3 % (32.0 %–48.0 %) | 78.0 % | 18.7 % | 0.990 | 0.952 |
| pitch_shift -4 librosa | 50 | 64.0 % (50.1 %–75.9 %) | 55.3 % (50.0 %–64.0 %) | 64.0 % | 15.3 % | 0.978 | 0.984 |
| pitch_shift -3 librosa | 50 | 62.0 % (48.1 %–74.1 %) | 72.0 % (68.0 %–78.0 %) | 62.0 % | 11.3 % | 0.972 | 0.995 |
| pitch_shift -2 librosa | 50 | 50.0 % (36.6 %–63.4 %) | 82.7 % (80.0 %–86.0 %) | 50.0 % | 8.0 % | 0.963 | 0.995 |
| pitch_shift -1 librosa | 50 | 48.0 % (34.8 %–61.5 %) | 86.0 % (82.0 %–90.0 %) | 48.0 % | 10.7 % | 0.939 | 0.997 |
| pitch_shift -0.5 librosa | 50 | 48.0 % (34.8 %–61.5 %) | 94.0 % (90.0 %–98.0 %) | 48.0 % | 72.0 % | 0.936 | 1.000 |
| pitch_shift -0.25 librosa | 50 | 44.0 % (31.2 %–57.7 %) | 90.0 % (86.0 %–96.0 %) | 44.0 % | 64.0 % | 0.938 | 0.999 |
| pitch_shift 0.25 librosa | 50 | 38.0 % (25.9 %–51.8 %) | 94.0 % (90.0 %–96.0 %) | 38.0 % | 62.0 % | 0.932 | 0.999 |
| pitch_shift 0.5 librosa | 50 | 44.0 % (31.2 %–57.7 %) | 97.3 % (96.0 %–98.0 %) | 44.0 % | 63.3 % | 0.936 | 1.000 |
| pitch_shift 1 librosa | 50 | 38.0 % (25.9 %–51.8 %) | 94.0 % (92.0 %–96.0 %) | 38.0 % | 3.3 % | 0.926 | 0.998 |
| pitch_shift 2 librosa | 50 | 38.0 % (25.9 %–51.8 %) | 98.0 % (96.0 %–100.0 %) | 38.0 % | 1.3 % | 0.926 | 1.000 |
| pitch_shift 3 librosa | 50 | 30.0 % (19.1 %–43.8 %) | 99.3 % (98.0 %–100.0 %) | 30.0 % | 0.0 % | 0.913 | 1.000 |
| pitch_shift 4 librosa | 50 | 34.0 % (22.4 %–47.9 %) | 100.0 % (100.0 %–100.0 %) | 34.0 % | 0.0 % | 0.901 | 1.000 |
| pitch_shift 6 librosa | 50 | 18.0 % (9.8 %–30.8 %) | 100.0 % (100.0 %–100.0 %) | 18.0 % | 0.0 % | 0.886 | 1.000 |
| time_stretch 0.67 sox | 50 | 2.0 % (0.4 %–10.5 %) | 3.3 % (2.0 %–4.0 %) | 0.0 % | 0.0 % | 0.689 | 0.505 |
| time_stretch 0.75 sox | 50 | 2.0 % (0.4 %–10.5 %) | 5.3 % (4.0 %–6.0 %) | 0.0 % | 2.7 % | 0.627 | 0.826 |
| time_stretch 0.85 sox | 50 | 0.0 % (0.0 %–7.1 %) | 12.0 % (10.0 %–16.0 %) | 0.0 % | 8.0 % | 0.559 | 0.882 |
| time_stretch 0.9 sox | 50 | 0.0 % (0.0 %–7.1 %) | 4.7 % (4.0 %–6.0 %) | 0.0 % | 3.3 % | 0.523 | 0.839 |
| time_stretch 0.95 sox | 50 | 0.0 % (0.0 %–7.1 %) | 2.0 % (2.0 %–2.0 %) | 0.0 % | 2.0 % | 0.525 | 0.704 |
| time_stretch 0.97 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.533 | 0.622 |
| time_stretch 0.98 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.510 | 0.580 |
| time_stretch 0.99 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.523 | 0.556 |
| time_stretch 1.01 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.491 | 0.526 |
| time_stretch 1.02 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.494 | 0.543 |
| time_stretch 1.03 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.489 | 0.540 |
| time_stretch 1.05 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.502 | 0.561 |
| time_stretch 1.1 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.477 | 0.614 |
| time_stretch 1.15 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.7 % (0.0 %–2.0 %) | 0.0 % | 0.7 % | 0.464 | 0.644 |
| time_stretch 1.25 sox | 50 | 0.0 % (0.0 %–7.1 %) | 2.7 % (2.0 %–4.0 %) | 0.0 % | 2.7 % | 0.457 | 0.713 |
| time_stretch 1.5 sox | 50 | 0.0 % (0.0 %–7.1 %) | 5.3 % (4.0 %–8.0 %) | 0.0 % | 5.3 % | 0.445 | 0.806 |
| pitch_shift -6 sox | 50 | 0.0 % (0.0 %–7.1 %) | 2.7 % (2.0 %–4.0 %) | 0.0 % | 2.7 % | 0.569 | 0.700 |
| pitch_shift -4 sox | 50 | 0.0 % (0.0 %–7.1 %) | 2.0 % (0.0 %–4.0 %) | 0.0 % | 2.0 % | 0.555 | 0.647 |
| pitch_shift -3 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.526 | 0.620 |
| pitch_shift -2 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.7 % (0.0 %–2.0 %) | 0.0 % | 0.7 % | 0.515 | 0.588 |
| pitch_shift -1 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.507 | 0.534 |
| pitch_shift -0.5 sox | 50 | 0.0 % (0.0 %–7.1 %) | 10.0 % (4.0 %–18.0 %) | 0.0 % | 3.3 % | 0.528 | 0.893 |
| pitch_shift -0.25 sox | 50 | 0.0 % (0.0 %–7.1 %) | 7.3 % (2.0 %–14.0 %) | 0.0 % | 3.3 % | 0.527 | 0.870 |
| pitch_shift 0.25 sox | 50 | 0.0 % (0.0 %–7.1 %) | 4.7 % (2.0 %–6.0 %) | 0.0 % | 2.0 % | 0.508 | 0.877 |
| pitch_shift 0.5 sox | 50 | 0.0 % (0.0 %–7.1 %) | 10.0 % (4.0 %–18.0 %) | 0.0 % | 6.0 % | 0.528 | 0.897 |
| pitch_shift 1 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.7 % (0.0 %–2.0 %) | 0.0 % | 0.7 % | 0.500 | 0.676 |
| pitch_shift 2 sox | 50 | 0.0 % (0.0 %–7.1 %) | 13.3 % (10.0 %–16.0 %) | 0.0 % | 2.0 % | 0.504 | 0.861 |
| pitch_shift 3 sox | 50 | 0.0 % (0.0 %–7.1 %) | 18.7 % (16.0 %–22.0 %) | 0.0 % | 6.0 % | 0.505 | 0.908 |
| pitch_shift 4 sox | 50 | 0.0 % (0.0 %–7.1 %) | 42.7 % (36.0 %–50.0 %) | 0.0 % | 10.0 % | 0.560 | 0.966 |
| pitch_shift 6 sox | 50 | 0.0 % (0.0 %–7.1 %) | 48.7 % (36.0 %–62.0 %) | 0.0 % | 13.3 % | 0.603 | 0.976 |

### `resample`: plain speed changes

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| resample 0.67 sox | 50 | 2.0 % (0.4 %–10.5 %) | 4.0 % (2.0 %–6.0 %) | 0.0 % | 3.3 % | 0.640 | 0.659 |
| resample 0.8 sox | 50 | 2.0 % (0.4 %–10.5 %) | 1.3 % (0.0 %–2.0 %) | 0.0 % | 0.7 % | 0.577 | 0.810 |
| resample 0.9 sox | 50 | 0.0 % (0.0 %–7.1 %) | 4.7 % (0.0 %–8.0 %) | 0.0 % | 4.7 % | 0.544 | 0.818 |
| resample 0.95 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 0.0 % | 0.0 % | 0.534 | 0.671 |
| resample 0.99 sox | 50 | 0.0 % (0.0 %–7.1 %) | 2.7 % (0.0 %–6.0 %) | 0.0 % | 2.7 % | 0.521 | 0.787 |
| resample 1.01 sox | 50 | 0.0 % (0.0 %–7.1 %) | 1.3 % (0.0 %–2.0 %) | 0.0 % | 1.3 % | 0.491 | 0.767 |
| resample 1.05 sox | 50 | 0.0 % (0.0 %–7.1 %) | 1.3 % (0.0 %–4.0 %) | 0.0 % | 0.7 % | 0.498 | 0.786 |
| resample 1.1 sox | 50 | 0.0 % (0.0 %–7.1 %) | 11.3 % (2.0 %–22.0 %) | 0.0 % | 8.7 % | 0.469 | 0.925 |
| resample 1.25 sox | 50 | 0.0 % (0.0 %–7.1 %) | 3.3 % (0.0 %–6.0 %) | 0.0 % | 2.7 % | 0.426 | 0.755 |
| resample 1.5 sox | 50 | 0.0 % (0.0 %–7.1 %) | 0.7 % (0.0 %–2.0 %) | 0.0 % | 0.7 % | 0.371 | 0.527 |

### `combined`: stretch, then pitch shift

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| stretch 0.8 pitch -3 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 100.0 % (100.0 %–100.0 %) | 0.0 % | 66.7 % | 1.000 | 1.000 |
| stretch 0.9 pitch 2 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 100.0 % (100.0 %–100.0 %) | 0.0 % | 70.0 % | 1.000 | 1.000 |
| stretch 1.1 pitch -2 librosa | 50 | 100.0 % (92.9 %–100.0 %) | 98.0 % (98.0 %–98.0 %) | 0.0 % | 60.0 % | 1.000 | 1.000 |
| stretch 1.25 pitch 3 librosa | 50 | 92.0 % (81.2 %–96.9 %) | 100.0 % (100.0 %–100.0 %) | 0.0 % | 84.7 % | 1.000 | 1.000 |
| stretch 0.8 pitch -3 sox | 50 | 2.0 % (0.4 %–10.5 %) | 4.0 % (2.0 %–8.0 %) | 0.0 % | 0.0 % | 0.610 | 0.810 |
| stretch 0.9 pitch 2 sox | 50 | 0.0 % (0.0 %–7.1 %) | 47.3 % (42.0 %–52.0 %) | 0.0 % | 0.7 % | 0.536 | 0.978 |
| stretch 1.1 pitch -2 sox | 50 | 0.0 % (0.0 %–7.1 %) | 1.3 % (0.0 %–2.0 %) | 0.0 % | 0.0 % | 0.490 | 0.692 |
| stretch 1.25 pitch 3 sox | 50 | 0.0 % (0.0 %–7.1 %) | 39.3 % (38.0 %–40.0 %) | 0.0 % | 2.7 % | 0.463 | 0.967 |

### `mixing`: ordinary mixing, no edit

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gain_down | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| eq_bass | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| eq_treble | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| eq_mid | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| compression | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| reverb 0.3 | 50 | 0.0 % (0.0 %–7.1 %) | 0.7 % (0.0 %–2.0 %) | 100.0 % | 99.3 % | – | – |
| reverb 0.7 | 50 | 0.0 % (0.0 %–7.1 %) | 1.3 % (0.0 %–2.0 %) | 100.0 % | 98.7 % | – | – |

### `rooms`: played in a room, partly edited afterwards

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| auditorium | 50 | 2.0 % (0.4 %–10.5 %) | 2.0 % (0.0 %–4.0 %) | 98.0 % | 98.0 % | – | – |
| gym | 50 | 2.0 % (0.4 %–10.5 %) | 3.3 % (2.0 %–6.0 %) | 98.0 % | 96.7 % | – | – |
| station | 50 | 4.0 % (1.1 %–13.5 %) | 53.3 % (50.0 %–58.0 %) | 96.0 % | 46.7 % | – | – |
| reverb 0.9 | 50 | 0.0 % (0.0 %–7.1 %) | 2.0 % (2.0 %–2.0 %) | 100.0 % | 98.0 % | – | – |
| auditorium time_stretch 1.1 librosa | 50 | 54.0 % (40.4 %–67.0 %) | 90.7 % (90.0 %–92.0 %) | 0.0 % | 50.7 % | 0.930 | 0.997 |
| auditorium time_stretch 1.1 pedalboard | 50 | 2.0 % (0.4 %–10.5 %) | 62.0 % (48.0 %–74.0 %) | 0.0 % | 39.3 % | 0.636 | 0.985 |
| auditorium time_stretch 1.1 ffmpeg | 50 | 2.0 % (0.4 %–10.5 %) | 11.3 % (8.0 %–14.0 %) | 0.0 % | 5.3 % | 0.584 | 0.870 |
| auditorium time_stretch 1.1 sox | 50 | 2.0 % (0.4 %–10.5 %) | 4.7 % (0.0 %–8.0 %) | 0.0 % | 4.0 % | 0.582 | 0.816 |
| auditorium pitch_shift 3 librosa | 50 | 58.0 % (44.2 %–70.6 %) | 98.7 % (98.0 %–100.0 %) | 58.0 % | 4.7 % | 0.953 | 1.000 |
| auditorium pitch_shift 3 pedalboard | 50 | 6.0 % (2.1 %–16.2 %) | 98.0 % (96.0 %–100.0 %) | 6.0 % | 15.3 % | 0.733 | 1.000 |
| auditorium pitch_shift 3 ffmpeg | 50 | 2.0 % (0.4 %–10.5 %) | 69.3 % (52.0 %–80.0 %) | 2.0 % | 27.3 % | 0.619 | 0.991 |
| auditorium pitch_shift 3 sox | 50 | 2.0 % (0.4 %–10.5 %) | 28.0 % (22.0 %–40.0 %) | 2.0 % | 15.3 % | 0.658 | 0.954 |
| station time_stretch 1.1 librosa | 50 | 72.0 % (58.3 %–82.5 %) | 99.3 % (98.0 %–100.0 %) | 0.0 % | 46.0 % | 0.985 | 1.000 |
| station time_stretch 1.1 pedalboard | 50 | 4.0 % (1.1 %–13.5 %) | 97.3 % (96.0 %–98.0 %) | 0.0 % | 50.0 % | 0.770 | 0.999 |
| station time_stretch 1.1 ffmpeg | 50 | 2.0 % (0.4 %–10.5 %) | 82.0 % (76.0 %–88.0 %) | 0.0 % | 46.7 % | 0.761 | 0.996 |
| station time_stretch 1.1 sox | 50 | 4.0 % (1.1 %–13.5 %) | 65.3 % (62.0 %–72.0 %) | 0.0 % | 38.0 % | 0.757 | 0.986 |
| station pitch_shift 3 librosa | 50 | 88.0 % (76.2 %–94.4 %) | 100.0 % (100.0 %–100.0 %) | 88.0 % | 2.0 % | 0.995 | 1.000 |
| station pitch_shift 3 pedalboard | 50 | 22.0 % (12.8 %–35.2 %) | 100.0 % (100.0 %–100.0 %) | 22.0 % | 4.0 % | 0.882 | 1.000 |
| station pitch_shift 3 ffmpeg | 50 | 10.0 % (4.3 %–21.4 %) | 100.0 % (100.0 %–100.0 %) | 10.0 % | 10.0 % | 0.827 | 1.000 |
| station pitch_shift 3 sox | 50 | 12.0 % (5.6 %–23.8 %) | 90.0 % (86.0 %–94.0 %) | 12.0 % | 30.0 % | 0.834 | 0.999 |

### `originals`: unedited

| Condition | Files | v1 flagged | v2 flagged | v1 right edits | v2 right edits | v1 AUC | v2 AUC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| original | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| mp3 128 | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |
| mp3 320 | 50 | 0.0 % (0.0 %–7.1 %) | 0.0 % (0.0 %–0.0 %) | 100.0 % | 100.0 % | – | – |

### Confusion matrix of v2

Files of `tools`, `resample`, `originals` and `mixing`, summed over three seeds. Rows: the true edit. Columns: v2's main answer.

| true | original | time_stretch | pitch_shift | resample |
| --- | --- | --- | --- | --- |
| original | 1497 | 0 | 0 | 3 |
| time_stretch | 1267 | 924 | 209 | 0 |
| pitch_shift | 1279 | 834 | 287 | 0 |
| resample | 1454 | 0 | 8 | 38 |

### Training of v2

Accuracy: segments with every answer right.

| Seed | Epoch | Training loss | Training accuracy | Validation loss | Validation accuracy |
| --- | --- | --- | --- | --- | --- |
| 0 | 1 | 0.551 | 34.0 % | 1.382 | 21.5 % |
| 0 | 2 | 0.478 | 41.2 % | 0.910 | 32.4 % |
| 0 | 3 | 0.421 | 50.1 % | 1.378 | 16.2 % |
| 0 | 4 | 0.396 | 54.4 % | 0.438 | 52.5 % |
| 0 | 5 | 0.372 | 57.5 % | 0.443 | 56.4 % |
| 0 | 6 | 0.351 | 60.1 % | 0.638 | 37.0 % |
| 0 | 7 | 0.332 | 62.9 % | 0.375 | 58.7 % |
| 0 | 8 | 0.317 | 64.7 % | 0.362 | 60.2 % |
| 1 | 1 | 0.556 | 33.1 % | 0.714 | 32.5 % |
| 1 | 2 | 0.495 | 38.8 % | 0.610 | 33.5 % |
| 1 | 3 | 0.473 | 39.6 % | 0.472 | 42.5 % |
| 1 | 4 | 0.462 | 40.7 % | 0.849 | 33.8 % |
| 1 | 5 | 0.425 | 46.7 % | 0.591 | 29.4 % |
| 1 | 6 | 0.386 | 54.5 % | 1.020 | 21.1 % |
| 1 | 7 | 0.358 | 58.5 % | 0.383 | 58.5 % |
| 1 | 8 | 0.346 | 59.9 % | 0.359 | 59.8 % |
| 2 | 1 | 0.552 | 33.7 % | 0.794 | 31.8 % |
| 2 | 2 | 0.479 | 41.4 % | 0.669 | 39.4 % |
| 2 | 3 | 0.423 | 50.3 % | 2.963 | 12.4 % |
| 2 | 4 | 0.395 | 54.0 % | 0.500 | 50.8 % |
| 2 | 5 | 0.374 | 57.1 % | 0.960 | 40.4 % |
| 2 | 6 | 0.354 | 59.7 % | 0.706 | 30.9 % |
| 2 | 7 | 0.335 | 62.1 % | 0.354 | 61.4 % |
| 2 | 8 | 0.317 | 64.2 % | 0.350 | 61.4 % |

## 13. v3 and the versions after it

v3 was planned before it was trained: clips from a second WSOLA tool (audiotsm), five resamplers, strong generated echoes that must be ignored, a steadier training, and a picture made for pitch. v4 to v7 then tried the two most promising further ideas (phase as an input, more edit engines) and combinations. Every version has three seeds. The code, training curves and validation results of each are in [experiments/history](experiments/history/README.md), with what each step taught.

### Choosing a version

Only the 15 validation songs were used. The rank score is the chance that an edited excerpt scores higher than an unedited one. The brackets hold 95 % of 500 repeated draws of the songs (`history/difference.csv`).

| Difference to v3 | Edited | In a church | Unknown tool | Whole semitones |
|---|---|---|---|---|
| v2 | -0.062 [-0.080, -0.042] | -0.042 [-0.059, -0.025] | -0.135 [-0.174, -0.103] | -0.106 [-0.134, -0.075] |
| v4 (phase) | +0.005 [0.001, 0.010] | +0.005 [0.001, 0.011] | +0.007 [-0.001, 0.018] | 0.000 [-0.005, 0.006] |
| v5 (more engines) | +0.004 [-0.004, 0.013] | +0.008 [0.000, 0.018] | +0.002 [-0.010, 0.017] | -0.022 [-0.035, -0.012] |
| v6 (both) | +0.001 [-0.009, 0.011] | +0.006 [-0.003, 0.019] | -0.002 [-0.015, 0.014] | -0.027 [-0.042, -0.014] |
| v7 (v6, whole semitones) | -0.020 [-0.029, -0.009] | -0.012 [-0.023, -0.001] | -0.018 [-0.029, -0.002] | -0.017 [-0.032, -0.004] |

v3 is clearly better than v2. No later version is better than v3 by an amount that matters, so the simplest one is recommended.

### Development test files

`python -m experiments.development`, means of three seeds. These songs were seen during the work on v2; the untouched final set is in section 14. SoX and Audacity are never used in training.

**Files flagged, with each model's own thresholds** (for unedited files these are false alarms):

| Files | v2 | v3 | v4 | v5 | v6 | v3, lowest–highest seed |
|---|---|---|---|---|---|---|
| tools, librosa | 90.8 % | 85.8 % | 84.8 % | 89.2 % | 88.5 % | 84.5–88.0 % |
| tools, pedalboard | 71.9 % | 50.3 % | 47.0 % | 51.5 % | 50.2 % | 48.5–51.5 % |
| tools, ffmpeg | 19.6 % | 33.3 % | 32.6 % | 24.4 % | 23.2 % | 31.2–36.2 % |
| tools, sox | 5.6 % | 31.1 % | 29.7 % | 25.5 % | 24.8 % | 29.8–32.2 % |
| Audacity, tempo or pitch | 0.8 % | 17.8 % | 17.1 % | 16.4 % | 15.1 % | 16.2–20.0 % |
| Audacity, speed change | 5.2 % | 6.3 % | 9.3 % | 10.2 % | 7.7 % | 5.5–8.0 % |
| SoX, speed change | 3.1 % | 6.3 % | 8.4 % | 8.8 % | 7.4 % | 5.6–7.2 % |
| two edits, librosa | 99.5 % | 99.3 % | 99.5 % | 99.7 % | 99.5 % | 99.0–99.5 % |
| two edits, sox | 23.0 % | 74.7 % | 73.0 % | 67.0 % | 63.7 % | 73.5–76.0 % |
| edited, auditorium | 57.8 % | 58.7 % | 55.2 % | 50.7 % | 49.7 % | 51.7–63.2 % |
| edited, station | 91.8 % | 85.7 % | 82.9 % | 88.2 % | 87.0 % | 83.8–87.8 % |
| unedited, originals and exports | 0.0 % | 2.7 % | 2.7 % | 2.7 % | 2.7 % | 2.0–4.0 % |
| unedited, mixing | 0.3 % | 2.3 % | 2.4 % | 2.4 % | 2.4 % | 2.0–2.9 % |
| unedited, auditorium | 2.0 % | 0.0 % | 2.0 % | 1.3 % | 0.7 % | 0.0–0.0 % |
| unedited, gym | 3.3 % | 2.0 % | 2.0 % | 3.3 % | 2.0 % | 2.0–2.0 % |
| unedited, reverb 0.9 | 2.0 % | 2.0 % | 2.0 % | 1.3 % | 2.0 % | 2.0–2.0 % |
| unedited, station | 53.3 % | 5.3 % | 3.3 % | 9.3 % | 8.7 % | 4.0–6.0 % |

**Rank score**, which does not depend on the thresholds:

| Files | v2 | v3 | v4 | v5 | v6 |
|---|---|---|---|---|---|
| tools, librosa | 0.997 | 0.991 | 0.987 | 0.992 | 0.993 |
| tools, pedalboard | 0.978 | 0.958 | 0.951 | 0.957 | 0.956 |
| tools, ffmpeg | 0.781 | 0.912 | 0.908 | 0.874 | 0.873 |
| tools, sox | 0.688 | 0.891 | 0.888 | 0.866 | 0.862 |
| Audacity, tempo or pitch | 0.557 | 0.839 | 0.835 | 0.821 | 0.819 |
| Audacity, speed change | 0.793 | 0.884 | 0.890 | 0.886 | 0.888 |
| SoX, speed change | 0.711 | 0.818 | 0.822 | 0.820 | 0.822 |
| two edits, librosa | 1.000 | 1.000 | 0.999 | 0.999 | 0.999 |
| two edits, sox | 0.837 | 0.979 | 0.977 | 0.970 | 0.969 |
| edited, auditorium | 0.940 | 0.962 | 0.955 | 0.948 | 0.951 |
| edited, station | 0.996 | 0.990 | 0.987 | 0.992 | 0.993 |

**Exactly the right edits:**

| Files | v2 | v3 |
|---|---|---|
| tools, librosa | 33.3 % | 27.6 % |
| tools, pedalboard | 28.7 % | 21.2 % |
| tools, ffmpeg | 11.7 % | 16.3 % |
| tools, sox | 3.1 % | 15.8 % |
| Audacity, tempo or pitch | 0.5 % | 9.2 % |
| Audacity, speed change | 4.2 % | 5.8 % |
| SoX, speed change | 2.5 % | 5.8 % |
| two edits, librosa | 70.3 % | 81.0 % |
| two edits, sox | 0.8 % | 33.2 % |
| edited, auditorium | 20.2 % | 18.8 % |
| edited, station | 28.3 % | 21.0 % |

- **Better than v2:** the tools never used in training (SoX 5.6 to 31.1 %, Audacity tempo and pitch 0.8 to 17.8 %), ffmpeg, and two SoX edits at once (23.0 to 74.7 %). The train station's false alarms fell from 53.3 to 5.3 %.
- **Worse than v2:** pedalboard fell from 71.9 to 50.3 % and librosa from 90.8 to 85.8 %. With librosa, tempo changes of 1 % are found in about half of the files (v2: 75–82 %). The rank scores fell much less (pedalboard 0.978 to 0.958), so a good part of this is a stricter threshold.
- **Unchanged:** plain speed changes are almost never found (6.3 %), and pitch shifts are still mostly called tempo changes: 7.2 % of single pitch shifts are named correctly.
- **One song causes most false alarms.** "The Easton Ellises – Falcon 69" is called a speed change by v3 to v6 with every seed. Because it appears in 14 unedited files, the 2.7 % false alarms on originals are 1 to 2 songs of 50 for v3 (v2: 2 to 3 songs). It was not removed. Whether the published recording itself was sped up is not known.
- With 50 songs a false alarm rate of 1 % cannot be measured. The final set has 100 songs, which is better but still coarse.
- SoX works by overlapping short pieces of sound, as audiotsm does. How much of the gain comes from that is tested next.

### Is it only the similar tool? v3 without audiotsm

`v3_without_audiotsm` is v3 with the same songs, excerpts, echoes, resamplers, network and training, but its edits come only from v2's three tools (29,556 clips, three seeds). ffmpeg's `atempo` also overlaps short pieces and stays, because v2 had it too.

| Development files | Rank score: v2 | without audiotsm | v3 | Flagged: v2 | without audiotsm | v3 |
|---|---|---|---|---|---|---|
| tools, sox | 0.688 | 0.815 | 0.891 | 5.6 % | 14.0 % | 31.1 % |
| Audacity, tempo or pitch | 0.557 | 0.717 | 0.839 | 0.8 % | 5.3 % | 17.8 % |
| two edits, sox | 0.837 | 0.918 | 0.979 | 23.0 % | 39.0 % | 74.7 % |
| tools, ffmpeg | 0.781 | 0.845 | 0.912 | 19.6 % | 22.0 % | 33.3 % |
| tools, pedalboard | 0.978 | 0.972 | 0.958 | 71.9 % | 70.2 % | 50.3 % |
| tools, librosa | 0.997 | 0.989 | 0.991 | 90.8 % | 91.7 % | 85.8 % |
| Audacity, speed change | 0.793 | 0.888 | 0.884 | 5.2 % | 11.3 % | 6.3 % |
| SoX, speed change | 0.711 | 0.819 | 0.818 | 3.1 % | 8.8 % | 6.3 % |
| unedited, station | – | – | – | 53.3 % | 20.0 % | 5.3 % |

- **Both are true.** Of the gain in rank score over v2, 62 % on SoX and 57 % on Audacity remain without audiotsm. That part comes from the pitch picture, the resamplers, the echoes and the training. The rest needs a training tool that works in a similar way.
- **In flagged files the similar tool matters more:** without it only a third of the extra SoX files and a quarter of the extra Audacity files are found.
- The gain on plain speed changes does not depend on audiotsm.
- audiotsm is also what costs v3 its pedalboard edits (70.2 % without it, 50.3 % with it).
- So "v3 generalises to unknown tools" holds only in part. For a tool with a completely new method, expect results nearer to the middle column.

## 14. Final test

### Fixed before the final set was opened

Written and committed on 23 December 2026, before any method answered a file of the final set.

- **Models.** v3 is frozen: `v3` in [experiments/history](experiments/history/README.md), seeds 0, 1 and 2. The worker uses seed 0, which has the lowest validation loss (0.364, 0.372, 0.375). v2 has three seeds, v1 one.
- **Other methods.** Rules, SVM and random forest, fitted on v3's training clips. They are fitted and checked on the development files first and not changed afterwards.
- **Threshold.** The rule stays as it was: each model's limits let at most 1 % of the unedited validation segments through, and a file is flagged when its mean passes 0.5. A finer choice was considered and rejected: 15 validation songs cannot support it, and section 8 shows that a limit for whole files only moved the balance.
- **Primary measures**, on tempo and pitch edits by the tools no model trained on (SoX and Audacity, 16 conditions, 1,600 files):
  1. the rank score against the unedited files without rooms (1,100 files),
  2. the share flagged with the fixed threshold,
  3. the share of the 100 unedited originals that is flagged.
- **Main question.** Does v3 generalise better than v2? Yes, if the 95 % range of the difference in measure 1 lies above zero, with the 100 songs drawn again 1,000 times.
- **Everything else is secondary:** single tools, speed changes, two edits, rooms, right edits. It is reported whatever it is.
- Each method answers once. For v2 and v3 the numbers are means over three seeds.

### Results

Run on 23 December 2026, each method once. Everything is in `results/final_summary.csv`, with ranges for each number; the answers are in `results/final/`.

**Primary measures**, 95 % ranges in brackets:

| Method | 1. Rank score, held-out tools | 2. Edits by held-out tools flagged | 3. Unedited originals flagged |
|---|---|---|---|
| Rules | 0.509 [0.505, 0.517] | 0.1 % | 0.0 % |
| SVM | 0.526 [0.503, 0.551] | 0.0 % | 0.0 % |
| Random forest | 0.537 [0.522, 0.552] | 0.1 % | 0.0 % |
| v1 | 0.509 [0.497, 0.521] | 3.6 % [0.6, 7.6] | 4.0 % [1.0, 8.0] |
| v2 | 0.611 [0.575, 0.648] | 3.1 % [0.7, 6.3] | 1.7 % [0.0, 4.0] |
| **v3** | **0.864 [0.833, 0.895]** | **23.6 % [19.1, 28.7]** | **0.7 % [0.0, 1.7]** |

**Main question: yes.** v3 ranks 0.253 higher than v2 [0.217, 0.292], and the range lies far above zero.

**Secondary measures:**

| Files | Flagged: v1 | v2 | v3 | Rank score: v2 | v3 |
|---|---|---|---|---|---|
| tools, librosa | 34.6 % | 92.0 % | 75.7 % | 0.995 | 0.984 |
| tools, pedalboard | 4.5 % | 54.0 % | 37.7 % | 0.949 | 0.944 |
| tools, ffmpeg | 4.0 % | 15.0 % | 32.9 % | 0.756 | 0.904 |
| tools, sox | 3.9 % | 3.8 % | 29.6 % | 0.663 | 0.889 |
| Audacity, tempo or pitch | 3.4 % | 2.3 % | 17.7 % | 0.560 | 0.839 |
| Audacity, speed change | 4.3 % | 18.4 % | 27.3 % | 0.867 | 0.926 |
| SoX, speed change | 4.2 % | 12.3 % | 22.8 % | 0.797 | 0.862 |
| two edits, librosa | 95.0 % | 98.7 % | 94.7 % | 0.999 | 0.996 |
| two edits, sox | 4.5 % | 12.7 % | 73.7 % | 0.823 | 0.982 |
| edited, York Minster | 75.7 % | 42.7 % | 56.7 % | 0.867 | 0.927 |
| edited, Ely Cathedral | 99.5 % | 40.7 % | 53.2 % | 0.858 | 0.946 |
| unedited, MP3 and export | 4.0 % | 2.0 % | 1.0 % | – | – |
| unedited, mixing | 4.0 % | 1.6 % | 0.7 % | – | – |
| unedited, York Minster, near and far | 86.0 % | 1.5 % | 1.0 % | – | – |
| unedited, Ely Cathedral | 100.0 % | 1.3 % | 0.0 % | – | – |

For edited files in a room the rank score compares with unedited files in the same room (`rank_same_room`). **This was added after the results were seen.** The measure fixed beforehand compares with files that were not in a room, and there v1 scores 0.967 and 0.983 although it only hears the echo: it flags 72 to 100 % of the unedited room recordings too. In the same room v1 scores 0.572 and 0.602.

- **The development results held.** On the development files v3 flagged 31.1 % of the SoX edits and 17.8 % of the tempo and pitch edits in Audacity; on new songs with new echoes it is 29.6 and 17.7 %.
- **Plain speed changes** are found more often than on the development files (6.3 % there). The songs differ, so this is not progress of the model.
- **Worse than v2 on the tools v2 knew:** librosa -16 points, pedalboard -16 points, both ranges clearly below zero. The rank scores differ little (0.011 and 0.005), so most of it is the stricter threshold.
- **False alarms** come from one or two of the 100 songs per seed (v2: two or three). With 100 songs a rate below about 1 % cannot be measured well.
- **Still weak:** three of four edits by held-out tools are missed. "No signs found" says little about a file.
- The held-out tools were also used in the development files, so SoX and Audacity as programs were not new to the people making the choices. The songs and echoes were.

**Added on 29 December 2026:** the speed changes by SoX and Audacity are the same files up to the noise of the export, and v3 trained on such files too. These two rows show new songs, not new tools. And with two engines of another kind v3 is not better than v2 ([section 19](#19-additional-measurements-for-the-article)).

The final set is now used up. A later model needs a new one.

## 15. Naming the changes between two versions

Section 6 measures tempo, pitch and tone. This section answers "what was done?": an edit, a mixing change or mastering, which type, which stem, how much and how sure.

### Version histories

`experiments/histories.py` makes histories from the MUSDB18 stems, 40 s per song. Every song has a chain of eight versions (drums and bass, two more stems, a balance change, an effect on one stem, a master with EQ, compression and gain, a cut or a replaced part, a tempo or pitch change) and 15 branches from the full mix: 12 with exactly one change, one speed change (tempo and pitch together), one MP3 copy and one identical file. The true changes of every step are saved as `history.json`. MUSDB18 has no guitar stem, so the plan's "reverb on the guitar" became a reverb on drums, vocals or "other".

| Part | Songs | Pairs | Effects made with | Used for |
|---|---|---|---|---|
| tune | 20 MUSDB18 training songs | 440 | pedalboard, speed changes librosa | choosing measures, fitting the rules |
| check | 20 MUSDB18 test songs | 440 | SoX | the results below |
| final | the other 25 test songs | 550 | SoX | the last test ([section 18](#18-last-test-several-changes-new-songs-and-costs)) |

The measures were chosen on the tuning songs. The rules were committed (0eebf71) before the check songs were scored for the first time, and nothing was changed after that. The check songs are not new to the project: the detector and section 6 used them too, with other questions.

### Method

1. `alignment.py` finds one tempo for the whole song and then the cheapest path through it, in which every jump costs something. A jump is a cut or a repeat. The earlier version bent the time axis instead and called a 5 s cut a tempo change of about 20 %.
2. A part is *replaced* when the two sounds share less than 45 % at the matching place. On three tuning songs replaced parts shared at most 39 %, everything else, also with a stem added or removed, at least 52 %.
3. `stems.py` splits both versions with Hybrid Demucs (`HDEMUCS_HIGH_MUSDB` from torchaudio). It was trained on the MUSDB18 training songs only, so the check songs are new to it. The tuning songs are not, which can make the tuning results look better.
4. `measures.py` measures gain, tone curve, compression and reverb for the mix and every stem.
5. `classify.py` has one logistic regression per type. The weights are readable in `change_rules.json`. A random forest on nearly the same measures was worse in a first test (84 against 87 % exactly right, 19 tuning songs); this test is not kept as a script.

Compared methods: with stems, the same without separation (*mix only*), and one threshold on one measure per type (*one threshold*). All get the same pairs.

### Results

Share of pairs, with a 95 % range from resampling the songs. The tuning column is cross-validated by song.

| | Tuning songs, stems | **Check songs, stems** | Check songs, mix only | Check songs, one threshold |
|---|---|---|---|---|
| all types exactly right | 86.8 % (83.2–90.2) | 83.6 % (79.8–87.5) | 75.7 % (71.1–79.8) | 12.3 % (10.2–14.1) |
| and the right stem named | 86.8 % (83.2–90.2) | 82.5 % (78.6–86.1) | – | – |
| edit, mix, master exactly right | 89.1 % (85.9–92.0) | 86.1 % (82.7–89.3) | 82.0 % (78.2–85.9) | 25.0 % (21.4–28.4) |
| nothing said about unchanged files (40) | 100.0 % | 100.0 % | 100.0 % | 50.0 % |

| Change | Pairs with it | Found, stems | Wrongly said | Found, mix only | Wrongly said |
|---|---|---|---|---|---|
| cut | 27 | 100.0 % | 0 | 100.0 % | 0 |
| part_replaced | 33 | 100.0 % | 0 | 100.0 % | 0 |
| tempo | 50 | 100.0 % | 0 | 100.0 % | 0 |
| pitch | 50 | 100.0 % | 0 | 100.0 % | 0 |
| gain | 40 | 97.5 % | 1 | 95.0 % | 2 |
| eq | 40 | 95.0 % | 4 | 85.0 % | 1 |
| compression | 40 | 82.5 % | 1 | 80.0 % | 1 |
| reverb | 20 | 85.0 % | 7 | 45.0 % | 3 |
| stem_added | 40 | 77.5 % | 2 | 62.5 % | 6 |
| stem_removed | 20 | 85.0 % | 1 | 85.0 % | 1 |
| stem_gain | 40 | 82.5 % | 4 | 55.0 % | 8 |
| stem_eq | 29 | 48.3 % | 3 | 17.2 % | 4 |
| stem_reverb | 31 | 51.6 % | 6 | 74.2 % | 5 |

- **Edits are solved on this material:** all 160 cuts, replaced parts, tempo and pitch changes are found and none is invented.
- **Separation helps** with naming the stem (impossible without it) and gives 8 points more pairs that are exactly right. For the coarse answer edit, mix or master the gain is 4 points, which is within the uncertainty.
- **One threshold per type is not enough.** A single number cannot tell a changed stem from an equaliser on the whole mix.
- **Weak spots:** an equaliser or reverb on a single stem is found in about half of the cases. More often than not nothing is said, instead of something wrong. Without separation, reverb on a stem is noticed more often (74 %), but not on which stem.
- **Separation makes mistakes:** in three of the 20 songs an added "other" stem was reported as added vocals, alone or as well.

| Amount | Changes | Median error | 90 % are within |
|---|---|---|---|
| stem_gain | 33 | 0.2 dB | 0.58 dB |
| stem_eq | 14 | 3.4 dB | 6.24 dB |
| eq | 38 | 0.85 dB | 2.16 dB |
| gain | 39 | 0.0 dB | 1.6 dB |
| part_replaced | 33 | 0.03 seconds | 0.1 seconds |
| pitch | 50 | 0.0 semitones | 0.01 semitones |
| cut | 27 | 0.01 seconds | 0.01 seconds |
| tempo | 50 | 0.009 percent | 0.012 percent |

| Confidence | Claims | Mean confidence | True |
|---|---|---|---|
| 0.5–0.7 | 48 | 0.593 | 75.0 % |
| 0.7–0.9 | 85 | 0.824 | 89.4 % |
| 0.9–0.99 | 143 | 0.957 | 93.7 % |
| 0.99–1.0 | 154 | 0.997 | 96.8 % |

Compression and reverb are reported without an amount, because our measures do not give the setting of the effect.

### Is a stem in the mix?

`find_stem.py` looks for the one time offset at which a stem and the mix move together (GCC-PHAT). On the check songs it says yes for 99.5 % of 1,308 questions about stems that are inside and never for 774 stems that are not. After a tempo or pitch change it finds only 8.6 %, so there "not found" means nothing.

### Learned embeddings did not help

The plan names embeddings such as MERT or CLAP. We tested CLAP (`larger_clap_music`, Apache-2.0) on the tuning songs, cross-validated. As an extra clue it gives 86.4 % exactly right against 86.8 % without, and 77.7 against 77.3 % without separation. Alone it gives 17.5 %. It is not used. MERT was not tested; its licence forbids commercial use. Numbers: `history_embeddings.csv`.

### Limits

- The histories are synthetic. Versions of one song come from the same files, sample for sample. Real sessions change several things at once, which was not tested here (section 18).
- At most three changes happen in one step, and parts of a real mastering chain are missing (limiter, saturation, stereo).
- Everything is mono. A change of the stereo image is not seen.
- One tempo per file: a version played live is not lined up.
- Songs were chosen so that all four stems are audible.
- When nothing is named, the files can still differ. The metrics in the report show it.

Files: `history_summary.csv`, `history_pairs.csv` (every pair with truth and answer), `history_amounts.csv`, `history_confidence.csv`, `history_stem_checks.csv`, `history_embeddings.csv`. To repeat:

```bash
python -m experiments.histories path/to/musdb18
python -m experiments.compare_histories path/to/musdb18 separate   # graphics card, about 35 minutes
python -m experiments.compare_histories path/to/musdb18 measure
python -m experiments.compare_histories path/to/musdb18 fit
python -m experiments.compare_histories path/to/musdb18 score
python -m experiments.stem_checks path/to/musdb18
```

## 16. A text from a language model, checked against the report

Section 15 gives JSON. This section turns it into a few sentences and makes sure that they say nothing the JSON does not say.

### Method

1. `facts.py` turns the report into single facts. Each has an id, its place in the JSON, its numbers and a fixed sentence.
2. `describe.py` gives the facts, and nothing else, to a local language model (Ollama). It has to answer with exactly one sentence per fact; Ollama enforces this form while the model writes. So no change can be forgotten or added as a sentence of its own.
3. `check_text.py` checks every sentence against its fact: numbers, units, direction, stem, type of change, nothing left out, and no doubt, opinion, reason or denial.
4. A sentence that fails is replaced by the fixed one. The program, not the model, adds "probably" when the confidence is below 90 %.

The final text therefore always covers every change, and every sentence passed the check or is a fixed one. `written_by` and `rejected` in the output show what happened. The fixed sentences alone (`--no-llm`) are the simple method to compare with: always right with respect to the report, free and instant.

**The check compares the text with the report, not with the sound.** If the report is wrong, the text is wrong too (section 15: 83.6 % of the reports list exactly the right changes). One example, BKS – Bulldozer v6: the text says "increased by 6.9 dB", exactly as in the report, but the true change was 3.4 dB together with compression.

### How it was developed

The prompt was written on the tuning songs with `gemma3:4b`. In the first form the model could write any number of sentences, and only 50 % of them passed. The chains of the check songs came next (127 reports, commit 801bcea). Reading all texts by hand showed gaps in the check: 18 of the 226 sentences that passed were wrong ("the loudness went up by -28.5 LUFS", "extending the duration"), and 16 were less sure than the report. Both were fixed, and the doubt was taken away from the model. So these chains are no longer a clean test. The clean test uses the 13 branches of the same 20 songs that have a change, which had not been looked at (commit 25e85ef).

### Clean test

229 reports with 347 facts, one answer each, temperature 0. The range is a 95 % range from resampling the songs.

| | qwen3.5:4b | gemma3:4b |
|---|---|---|
| facts said correctly | 96.0 % | 92.8 % |
| reports without any rejected sentence | 93.9 % (92.3–95.7) | 89.1 % (86.9–91.4) |
| wrong sentences that passed the check, found by reading | 9 of 333 | 1 of 322 |

- All 14 rejected sentences of Qwen were "compressed by 3.0 dB". The prompt had "(3.0 dB)" as an example, and the model used it where a fact has no number.
- Gemma mostly wrote numbers as words ("six point four seconds"), which the check does not accept.
- The sentences that got through all said where a replaced part came from ("a different part of the song"). The report does not know that.

The reading was done by the AI assistant that also wrote the check, not by a second person.

### After the last corrections

The example was removed from the prompt and the gap closed (commit a38d5ea). The same branches again, so this is not a clean test any more:

| | qwen3.5:4b | gemma3:4b |
|---|---|---|
| branches: facts said correctly | 100.0 % | 89.0 % |
| branches: reports without any rejected sentence | 100.0 % (100.0–100.0) | 83.4 % (80.4–86.3) |
| tuning songs: facts said correctly | 100.0 % | 96.2 % |

Gemma got worse without the example, because it writes even more numbers as words. Qwen is the default, so the example stays out.

### Stability

40 of the branches, five answers each. *Same facts*: share of pairs of answers in which the same facts were said correctly.

| | qwen3.5:4b | gemma3:4b |
|---|---|---|
| temperature 0: five times the same text | 82.5 % | 77.5 % |
| temperature 0: same facts | 100.0 % | 100.0 % |
| temperature 0.8: five times the same text | 0.0 % | 22.5 % |
| temperature 0.8: same facts | 96.0 % | 93.0 % |
| temperature 0.8: facts said correctly | 98.5 % | 92.5 % |

The texts at temperature 0 are not always the same because the server answered two questions at a time, which changes the rounding inside. The program uses temperature 0. Because of step 4, the final text names the same changes every time.

### Mistakes put in on purpose

Correct sentences of both models with one mistake each:

| Mistake | Sentences | Found |
|---|---|---|
| wrong type of change | 289 | 100.0 % |
| invented change added | 656 | 100.0 % |
| opinion added | 656 | 100.0 % |
| doubt added | 464 | 100.0 % |
| number a little wrong | 524 | 99.2 % |
| number ten times too large | 524 | 100.0 % |
| wrong unit | 257 | 100.0 % |
| wrong direction | 264 | 100.0 % |
| belongs to another fact | 458 | 100.0 % |
| wrong stem | 86 | 100.0 % |
| added to the stem, not the stem | 2 | 100.0 % |
| all | 4180 | 99.9 % |

The four that were not found are of one kind: "the loudness fell from -29.4 to -29.4 LUFS". These are mistakes we thought of, so the number is higher than it would be for unknown ones. The reading above is the fairer test.

### Clearer sentences about cuts and stems (30 December 2026)

Two people read 150 sentences ([section 19](#19-additional-measurements-for-the-article)). The three they marked as wrong were all like "A part was cut out at 22.7 s by 4.9 s": the length of the cut, or how much something was shortened? They also noted clumsy wording such as "the tone on the vocals". So three things were changed:

- **The facts for the model:** "a part of 4.9 s was cut out" at "0:22", and "the tone of the vocals", instead of single words that the model had to put together. The place is written as on the page.
- **The fixed sentence:** "A part of 4.9 s was cut out at 0:22."
- **The check** rejects "cut … by X s", and a cut without its length or its place. The fixed sentence is used instead.

**Stored sentences** (`text_unclear_cuts.csv`): the new check rejects 23 of 3,041 that the old one had accepted, all by Qwen and all because of "by". They are among 141 sentences about cuts. Among the 150 for the readers it rejects exactly the three that they had marked.

**New sentences** by `qwen3.5:4b` (`text_clear.csv`), old and new both with the check of today. The wording was chosen on the tuning songs, then the check songs were described once:

| Check songs, 588 sentences | Before | After |
|---|---|---|
| pass the check | 578 | 587 |
| "cut … by X s" (27 about cuts) | 10 | 0 |
| cut without its length or place | 0 | 1, replaced by the fixed sentence |
| "tone", "volume", "tempo" or "pitch" followed by "on" | 99 | 0 |

The requirement that a cut has its length and place was added after seeing that one sentence, so for this point the check songs are not a clean test. Nobody has read the new sentences again. The answers and tables of the other parts of this section belong to the old wording.

### Cost

One report at a time on the laptop graphics card (RTX 4060, 8 GB), model already loaded, 20 reports:

| | qwen3.5:4b | gemma3:4b | fixed sentences |
|---|---|---|---|
| median time | 0.9 s | 0.8 s | none |
| slowest | 1.2 s | 1.0 s | – |
| median tokens in / out | 224 / 45 | 220 / 41 | – |

Loading the model took between one and two minutes the first time. Qwen uses about 3.3 GB of graphics memory. There is no price per report, only electricity. **A paid API was not tested**, because we have no key for one. The token counts allow an estimate.

### What the language model is worth

It words facts it is given, and `qwen3.5:4b` does this well. It does not find anything: the fixed sentences say the same. Whether people prefer its wording was not tested; that belongs to the small study with people (section 18), which is prepared but has not been done.

### Limits

- English only, both text and check.
- The check knows a list of words. A wrong claim in words that are not on the list gets through. Two people found three unclear sentences of one kind among 150 that had passed ([section 19](#19-additional-measurements-for-the-article)).
- One sentence per fact reads like a list. This is the price for being able to check every sentence.
- Synthetic histories, as in section 15.

Files: `text_clean_test.csv`, `text_clean_test_sentences.csv`, `text_summary.csv`, `text_sentences.csv` (every sentence and what was wrong with it), `text_stability.csv`, `text_mistakes.csv`, `text_speed_*.csv`, `text_unclear_cuts.csv`, `text_clear.csv`. To repeat, with Ollama running and `OLLAMA_NUM_PARALLEL=2`:

```bash
ollama pull qwen3.5:4b
python -m experiments.compare_texts reports
python -m experiments.compare_texts write branches qwen3.5:4b http://127.0.0.1:11434   # also: tune, check
python -m experiments.compare_texts stability qwen3.5:4b http://127.0.0.1:11434
python -m experiments.compare_texts speed qwen3.5:4b http://127.0.0.1:11434
python -m experiments.compare_texts mistakes
python -m experiments.compare_texts score
python -m experiments.clear_texts stored    # then: write, score
```

## 17. Which approach is best?

P5 of the project plan. Every approach answers for the same pairs of files, and none of them had seen the check songs before (methods committed in b5e535a, scored once). Two questions are asked: *was the song changed?* and *what was done?*

### Approaches

| Approach | How it works | Can name the change |
|---|---|---|
| any difference | the two files do not hold exactly the same samples; the simplest method | no |
| rules (`rule_list.py`) | hand-written conditions per type; only the limits are fitted | yes |
| logistic regression | the program itself (`classify.py`, section 15) | yes |
| random forest | the same measures, 300 trees per type | yes |
| learned yes or no | logistic regression, changed against harmless | no |
| anomaly detection (`unusual.py`) | learns only what harmless copies look like (one-class SVM) | no |
| language model alone (`llm_alone.py`) | reads the measured numbers and names the changes itself | yes |
| detector v3 | hears only the new file, for the case without an earlier version | tempo or pitch only |

Embeddings (CLAP) had not helped on the tuning songs (section 15), so they are not in this comparison.

### Data

The 440 pairs of section 15 for each part, and new ones from `experiments/extra_pairs.py`:

- **Harmless copies** sound the same: MP3, AAC, Vorbis or Opus, another sample rate and back, 16 bit. With the MP3 and identical files of section 15 there are 160 for tuning and 160 for checking. The check songs have other bit rates, and Opus is only there.
- **Unknown changes**, 100 pairs, only for the check songs: saturation, hiss, chorus, tremolo, a fade-out. No approach has a name for them, and none has seen one.

Everything was chosen on the tuning songs (`approaches_tuning.csv`, `approaches_prompts.csv`). For anomaly detection five kinds were compared; four were nearly equal, and the one-class SVM noticed most. Its limit was set for 5 % false alarms.

### Was it changed?

Share of the pairs that are flagged, with a 95 % range from resampling the songs.

| | Known changes (400) | Unknown changes (100) | Harmless copies (160) |
|---|---|---|---|
| any difference | 100 % | 100 % | 91.9 % (89.4–94.4) |
| rules | 84.5 % (81.5–87.3) | 23.0 % (15.0–32.0) | 0.6 % (0.0–1.9) |
| logistic regression | 89.0 % (86.3–91.5) | 11.0 % (6.0–16.0) | 0.0 % |
| random forest | 90.0 % (87.8–92.5) | 10.0 % (5.0–16.0) | 0.0 % |
| **learned yes or no** | 93.5 % (91.5–95.3) | **91.0 %** (85.0–96.0) | **0.6 %** (0.0–1.9) |
| anomaly detection | **99.5 %** (98.8–100) | **99.0 %** (97.0–100) | 18.8 % (9.4–29.4) |
| language model alone, qwen3.5:4b | 99.8 % (99.3–100) | 93.0 % (88.0–97.0) | 38.8 % (33.8–44.4) |
| language model alone, gemma3:4b | 100 % | 100 % | 77.5 % (71.3–84.4) |
| detector v3 | 4.8 % (2.5–7.0) | 0.0 % | 0.0 % |

- **Approaches that name changes miss the unknown ones**, because they only look for what is on their list.
- **Anomaly detection notices nearly everything, but accuses too many copies:** 18.8 % instead of the planned 5 %. All of these are lossy formats (MP3 25 to 30 %, AAC 25 %, Opus 40 %); 16 bit and 48 kHz are never flagged. On the tuning songs it was 5.6 %.
- **This is mostly a matter of the limit.** The rank score, which needs no limit, is 0.978 for this kind and 0.973 to 0.981 for the others (`approaches_anomaly.csv`, looked at afterwards). A limit learned on 20 songs did not fit 20 others.
- **Learning from both sides worked best.** The yes or no classifier saw known changes and harmless copies, and still recognises 91 % of changes it never saw.
- **The detector** had a harder task: it gets no original. Of the 80 pairs with a tempo or pitch change it flags 21.3 %. All of them were made with SoX, which it does not know (compare section 14).

### What was done?

The 440 pairs of section 15. *Exactly right* means the right types on the right stems and nothing else. *Correct* is the share of claims that are true, *complete* the share of the 460 true changes that are named.

| | Exactly right | Correct | Complete | Program better by |
|---|---|---|---|---|
| **logistic regression (the program)** | **82.5 %** (78.6–86.1) | **91.9 %** | **85.9 %** | – |
| random forest | 79.3 % (75.2–83.2) | 89.1 % | 85.4 % | 3.2 points (0.5–5.7) |
| rules | 68.6 % (63.9–73.2) | 81.0 % | 74.1 % | 13.9 points (10.5–17.5) |
| language model alone, qwen3.5:4b | 65.7 % (60.9–70.2) | 64.0 % | 66.7 % | 16.8 points (13.0–20.7) |
| language model alone, gemma3:4b | 42.5 % (39.6–45.7) | 38.1 % | 44.8 % | 40.0 points (36.1–43.9) |

Found and wrongly said, for each type (`approaches_types.csv`):

| Change | Pairs | Rules | Regression | Forest | qwen3.5:4b |
|---|---|---|---|---|---|
| cut | 27 | 27 / 0 | 27 / 0 | 27 / 0 | 27 / 0 |
| part_replaced | 33 | 33 / 1 | 33 / 0 | 32 / 0 | 33 / 9 |
| tempo | 50 | 50 / 0 | 50 / 0 | 50 / 0 | 50 / 0 |
| pitch | 50 | 50 / 0 | 50 / 0 | 50 / 0 | 50 / 0 |
| gain | 40 | 37 / 3 | 39 / 1 | 39 / 1 | 29 / 14 |
| eq | 40 | 26 / 20 | 38 / 4 | 39 / 3 | 8 / 16 |
| compression | 40 | 12 / 3 | 33 / 1 | 29 / 3 | 15 / 24 |
| reverb | 20 | 12 / 6 | 17 / 7 | 13 / 6 | 0 / 2 |
| stem_added | 40 | 23 / 2 | 31 / 2 | 35 / 3 | 30 / 2 |
| stem_removed | 20 | 14 / 1 | 17 / 1 | 18 / 4 | 16 / 1 |
| stem_gain | 40 | 33 / 17 | 33 / 4 | 30 / 8 | 38 / 57 |
| stem_eq | 29 | 17 / 11 | 14 / 3 | 23 / 8 | 14 / 11 |
| stem_reverb | 31 | 9 / 13 | 16 / 6 | 12 / 3 | 3 / 0 |

- **For cuts, tempo and pitch simple rules are enough.** All approaches except Gemma find every one. Here the work is done by lining up the two files.
- **Rules break with another tool.** On the tuning songs (pedalboard) they were 78.9 % exactly right, on the check songs (SoX) 68.6 %. Compression fell from 82.5 to 30 %. The regression lost 4 points.
- **The rules here are much better than the "one threshold" of section 15** (12.3 % by types, now 69.3 %). That method was too easy to beat.
- **The language model finds the change but adds others.** After a change of the whole mix it often lists every stem as well.
- **Examples helped it most.** On seven tuning songs `qwen3.5:4b` was exactly right for 37.0 % with an explanation of the numbers, 46.1 % with usual limits, and 66.9 % with seven solved examples. This is the opposite of section 16, where an example in the prompt did harm. There it had to copy, here it has to decide.

### Is the text of the language model right?

Section 16 compared the text with the report. Here the text of `describe.py` is compared with the true list of changes, for the same 440 pairs:

| | Exactly right | Correct | Complete | Amounts that are close |
|---|---|---|---|---|
| qwen3.5:4b, its own sentences | 82.5 % | 91.9 % | 85.9 % | 91.2 % |
| gemma3:4b, its own sentences | 70.9 % | 90.7 % | 74.1 % | 90.9 % |
| complete text (either model, or none) | 82.5 % | 91.9 % | 85.9 % | 91.2 % |

The numbers for the complete text are those of the program, because every rejected sentence is replaced. So the language model neither adds mistakes nor removes any. **As a writer it is as good as the report, as a judge it is 17 points worse.** *Close* means within 1 dB for volume, 2 dB for an equaliser, 1 % for tempo, 0.25 semitones and 0.5 s; it covers the 284 changes that were found and have an amount.

### Cost

One pair of 40 s versions, RTX 4060 laptop graphics card, median of 20 (`approaches_speed.csv`):

| Step | Time | Needed by |
|---|---|---|
| separate both versions | 2.2 s | all but the detector and "any difference" |
| line up | 0.6 s | the same |
| measure | 0.2 s | the same |
| name with rules or regression, or detect anomalies | under 0.001 s | – |
| language model alone | 1.0 s, 2,600 tokens in | 3.3 GB model; two questions at a time, median of all pairs |
| language model as writer (section 16) | 0.9 s, 224 tokens in | 3.3 GB model |
| detector v3 | 0.02 s, 0.2 s on the CPU | only the new file |

The choice between rules, regression and anomaly detection costs nothing. The random forest was not timed.

### What follows

1. Keep the logistic regression for naming the changes, and the language model for wording only.
2. Add the yes or no classifier as a second opinion. When no change is named but the classifier says *changed*, the report can say "something was changed that we cannot name". Together they notice 98.8 % of the known and 91.0 % of the unknown changes with one false alarm in 160. This combination was put together after the results were seen, so it needed the final songs as a test (section 18). It has been in the program since milestone 14 (see below).
3. Use the detector only when there is no earlier version.

### In the program

The yes or no classifier is trained by `python -m experiments.compare_approaches rule`, which writes `changed_rule.json`. `changed.py` uses it in every report made with stems. On all 660 pairs it gives the same answers as the experiment.

`report.py` on a whole song of 219 s, measured on one song: 16 s on the graphics card (RTX 4060, 1.6 GB of its memory reserved) and 57.6 s on the CPU, with at most 3.1 GB of memory. The language model comes on top.

One history of the check set (`BKS - Bulldozer`, v1 to v8) went through the whole system:

| Compared | True change | Answer |
|---|---|---|
| v1 → v2 | other instruments added | the same, 99 % |
| v2 → v3 | vocals added | the same, 90 % |
| v3 → v4 | drums +4.5 dB | "something was changed" |
| v4 → v5 | reverb on the other instruments | the same, 52 % |
| v5 → v6 | EQ, compression, gain | all three |
| v6 → v7 | 6.9 s cut at 25.4 s | the same, 100 % |
| v7 → v8 | tempo × 1.092 | the same, 99 % |
| v1 → v8 | all of the above | gain and both added stems; **no cut, no tempo** |

The last row is a weak point. The measures were right (tempo × 1.0916, 6.9 s missing), but the classifier learned from single steps and the many other differences made it doubt. It is one example, not a measurement. Section 18 tests this properly.

### Limits

- Synthetic pairs, as in section 15. The five unknown changes are our own choice, each with one fixed strength. Weaker ones were not tested.
- The rules were written by one author in two rounds. An experienced sound engineer might write better ones.
- Only two small language models (4 billion parameters) were tested as judges. A large one may do better; we had no key for a paid service.
- The language model got rounded numbers and no comparison between stems, which the other approaches get as ready-made clues.
- The harmless copies were made with one program per format (FFmpeg).
- The check songs have now been used for sections 15, 16 and 17. The 25 final songs were still untouched at this point; section 18 uses them.

Files: `approaches_noticed.csv`, `approaches_named.csv`, `approaches_differences.csv`, `approaches_types.csv`, `approaches_pairs.csv` (every pair with every answer), `approaches_text.csv`, `approaches_anomaly.csv`, `approaches_prompts.csv`, `approaches_tuning.csv`, `approaches_speed.csv`. To repeat, after sections 15 and 16 and with Ollama running with `OLLAMA_CONTEXT_LENGTH=5120`:

```bash
python -m experiments.extra_pairs make
python -m experiments.extra_pairs separate   # graphics card, about 15 minutes
python -m experiments.extra_pairs measure
python -m experiments.compare_texts reports
python -m experiments.compare_approaches choose
python -m experiments.compare_approaches detector
python -m experiments.compare_approaches llm all qwen3.5:4b http://127.0.0.1:11434 "limits and examples"   # also: tune-sample, gemma3:4b
python -m experiments.compare_texts write check qwen3.5:4b http://127.0.0.1:11434   # and gemma3:4b
python -m experiments.compare_approaches speed
python -m experiments.compare_approaches score
```

---

## 18. Last test: several changes, new songs and costs

P7 of the project plan.

### Fixed before the final songs were opened

Written and committed on 24 December 2026, before any method answered for one of them.

- **Songs:** the 25 MUSDB18 test songs that no method, measure, limit or prompt was chosen on. Every song gives 22 pairs of section 15, 21 pairs of versions several steps apart, 8 random mixtures of 2 to 5 changes, 6 harmless copies and 9 unknown changes, 4 of them weaker than before. The effects are made with SoX.
- **Methods, each asked once:** the program as it is, the program with a second set of rules (`several_rules.json`), the hand-written rules and the random forest of section 17, and the yes or no model. `final_histories.py` refuses a second run.
- **The second set of rules is worth using** if single steps lose at most 2 points of *exactly right*, and pairs with several changes gain at least 10 points of *complete*, for steps and for mixtures.
- **Text:** `qwen3.5:4b` as in the program, one answer per report at temperature 0, plus 40 reports five times each. Every sentence that passes the check is read.

### Several changes: what was found before the last test

Section 17 ended with one example: v1 against v8. `several_changes.py` turns it into a test in two ways:

- **Several steps:** two versions of a chain that are not neighbours, 21 pairs per song. Changes to a stem that the older version does not have count as part of adding it.
- **Mixtures:** 2 to 5 random changes to the full mix at once, 8 per song. In the chains the same changes always come in the same order; here they do not.

**The analysis crashed on some pairs.** When no moment of the two files was alike, nothing was left to measure. The same happened with any two different songs, so in the dashboard such a comparison only said "failed". Now the report has `"comparable": false`, names no change, and the text says: "The two files have too little in common to compare them. They may be different songs." The limit is 10 % of shared sound, chosen on the tuning songs: all 60 pairs of different songs share less (at most 8.1 %), and so do 13 of the 220 pairs that start from v1 or v2, but none of the 160 mixtures.

**The weak point was real.** Five ways to fit the rules were compared (`choose_rules.py`, `several_ways.csv`). *Exact* is exactly right, *complete* the share of the true changes that are named:

| Check songs | Single steps, exact | Several steps, complete | Mixtures, complete |
|---|---|---|---|
| as it is: learned from single steps | **82.5 %** | 46.3 % | 41.3 % |
| edits only look at their own measure | 81.4 % | 55.0 % | 52.0 % |
| learned from all pairs | 73.0 % | 69.0 % | 61.4 % |
| both of these | 71.8 % | **69.1 %** | **61.6 %** |
| **two sets of rules** | 81.8 % | 68.5 % | 58.4 % |

Learning from everything helps with several changes and harms the single steps. So the last way keeps both sets, and one more yes or no rule ("one step or several?") picks one. It was chosen on the tuning songs, where the order was the same.

### Results on the final songs

Run once on 24 December 2026, 25 songs. The range is a 95 % range from resampling the songs.

| | Single steps (550 pairs), exact | complete | Several steps (525), exact | complete | Mixtures (200), exact | complete |
|---|---|---|---|---|---|---|
| **the program** | 81.6 % (78.4–85.1) | 85.9 % | 13.7 % (11.1–16.6) | 44.2 % | 6.0 % (2.5–10.5) | 41.1 % |
| **with a second set of rules** | 80.5 % (77.1–84.2) | 85.9 % | 21.3 % (17.5–26.1) | 65.4 % | 9.0 % (4.5–14.0) | 58.4 % |
| random forest | 82.2 % (79.1–85.5) | 86.3 % | 9.3 % (6.5–12.6) | 34.3 % | 4.5 % (2.0–7.0) | 38.1 % |
| hand-written rules | 69.5 % (65.5–73.3) | 75.8 % | 14.1 % (11.4–17.1) | 36.1 % | 8.0 % (4.5–12.0) | 46.0 % |

*Correct*, the share of the named changes that are true:

| | Single steps | Several steps | Mixtures |
|---|---|---|---|
| the program | 94.1 % | 95.8 % | 92.0 % |
| with a second set of rules | 92.7 % | 91.4 % | 85.9 % |

- **The results of section 15 hold on new songs:** 81.6 % against 82.5 % exactly right. The random forest is as good on single steps and worse on several.
- **With several changes the program says too little, not something wrong.** It names fewer than half of the changes, but more than nine of ten names are true.
- **The second set of rules passes the test fixed above:** it loses 1.1 points on single steps (allowed: 2) and gains 21 points of *complete* on several steps and 17 on mixtures (asked for: 10). The price is more wrong names, above all in mixtures. It is in the program since 26 December 2026 ([below](#the-second-set-of-rules-in-the-program)).
- **"Exactly right" stays rare with several changes**, also with the second set: 21 and 9 %. A complete list needs a comparison step by step, and the registered history allows exactly that.
- 43 of the 725 pairs with several changes shared too little to be compared, 42 of them start from v1 or v2.

Found / wrongly said, by type (`final_histories_types.csv`):

| Change | Single: pairs | Program | Several steps: pairs | Program | Second set | Mixtures: pairs | Program | Second set |
|---|---|---|---|---|---|---|---|---|
| cut | 35 | 35 / 0 | 110 | 59 / 0 | 99 / 0 | 40 | 34 / 0 | 40 / 0 |
| part_replaced | 40 | 40 / 0 | 165 | 8 / 1 | 139 / 24 | 48 | 7 / 1 | 44 / 5 |
| tempo | 65 | 65 / 0 | 90 | 62 / 0 | 74 / 0 | 64 | 43 / 0 | 59 / 0 |
| pitch | 60 | 60 / 0 | 60 | 49 / 0 | 51 / 0 | 60 | 60 / 0 | 60 / 0 |
| gain | 50 | 50 / 2 | 350 | 236 / 9 | 307 / 21 | 54 | 23 / 0 | 36 / 13 |
| eq | 50 | 48 / 1 | 350 | 143 / 3 | 295 / 24 | 68 | 15 / 7 | 31 / 24 |
| compression | 50 | 43 / 2 | 350 | 188 / 3 | 275 / 9 | 67 | 19 / 4 | 41 / 8 |
| reverb | 25 | 13 / 3 | 0 | 0 / 13 | 0 / 12 | 76 | 24 / 3 | 34 / 4 |
| stem_added | 50 | 46 / 3 | 275 | 225 / 0 | 225 / 0 | 0 | 0 / 7 | 0 / 6 |
| stem_removed | 25 | 24 / 5 | 0 | 0 / 8 | 0 / 2 | 62 | 59 / 2 | 57 / 0 |
| stem_gain | 50 | 33 / 5 | 230 | 3 / 0 | 19 / 19 | 54 | 2 / 0 | 5 / 1 |
| stem_eq | 39 | 22 / 2 | 158 | 3 / 0 | 8 / 5 | 51 | 0 / 0 | 1 / 0 |
| stem_reverb | 36 | 16 / 5 | 129 | 3 / 0 | 9 / 8 | 56 | 2 / 0 | 4 / 3 |

**Changes to one stem are almost never named when something else was changed too.** The second set does not help there.

Amounts, median error and the error that 90 % stay below, program (`final_histories_amounts.csv`):

| | Single steps | Several steps | Mixtures |
|---|---|---|---|
| tempo | 0.009 / 0.02 % | 0.034 / 0.08 % | 0.023 / 0.07 % |
| pitch | 0.0 / 0.01 semitones | 0.01 / 0.02 semitones | 0.0 / 0.03 semitones |
| cut | 0.01 / 0.01 s | 0.01 / 0.03 s | 0.01 / 0.01 s |
| part_replaced | 0.03 / 0.09 s | 0.62 / 1.16 s (8 changes) | 0.11 / 1.33 s (7 changes) |
| gain | 0.05 / 1.4 dB | 1.4 / 4.0 dB | 1.0 / 3.3 dB |
| eq | 0.7 / 1.9 dB | 1.9 / 11.6 dB | 0.5 / 8.8 dB |
| stem_gain | 0.3 / 1.0 dB | 0.5 / 1.1 dB (3 changes) | 0.35 / 0.39 dB (2 changes) |
| stem_eq | 1.9 / 11.2 dB | 14.3 / 15.3 dB (3 changes) | – |

Tempo, pitch and cuts are measured exactly in every case. A volume or equaliser amount cannot be trusted when stems were added in between, because the new stem changes both as well.

The confidence stays honest: on single steps 74.5 % of the claims between 0.5 and 0.7 are true, 95.9 % between 0.7 and 0.9, 95.6 % up to 0.99 and 97.2 % above.

### "Something was changed", on the final songs

A change counts as noticed when it is named, when the yes or no model says *changed*, or when the files share too little. The combination was put together after the check songs had been seen, so this is its first fair test.

| | Pairs | Named only | Program (with yes or no) | Check songs |
|---|---|---|---|---|
| single steps | 500 | 85.2 % | **98.0 %** (96.8–99.0) | 98.8 % |
| several steps and mixtures | 725 | 89.5 % | **100 %** | – |
| unknown changes | 125 | 8.8 % | **92.0 %** (87.2–96.0) | 91.0 % |
| unknown changes, weak | 100 | 1.0 % | 28.0 % (24.0–32.0) | – |
| harmless copies | 200 | 2.0 % | 2.5 % (0.0–7.0) | 0.6 % |

- **It works on new songs.** Four of the five false alarms are the same song in four formats (reverb on the drums, invented by the naming rules); the yes or no model itself is wrong once in 200.
- **The 2.5 % hold for MUSDB18 songs only** (5 of 200). On 100 RWC songs 19.7 % of 700 copies were flagged ([section 20](#20-small-changes-measured-but-not-named)).
- **Weak changes get through.** Weak saturation is noticed in 24 of 25 songs, a fade-out of 3 s in 4, hiss at −50 dB and a light tremolo never. "No changes were found" does not prove that nothing was done.

### The text on the final songs

Measured with one set of rules. For the program of today see [below](#the-second-set-of-rules-in-the-program) or `text_*.csv`.

`qwen3.5:4b` described 610 reports with 1,161 facts, among them 184 of mixtures. **Every sentence passed the check.** Reading all 85 forms of sentence found no wrong one. Three say "replaced with a different part", where the report only knows that it is something else. The reading was done by the AI assistant that wrote the check, not by a second person.

40 reports, five answers each: the same facts every time at temperature 0 (the same words in 72.5 %), and in 96.0 % of the pairs of answers at temperature 0.8.

**One mistake comes from the rules, not from the model.** In 15 of the 1,650 pairs the report says that a stem was added and removed at the same time (6 with the second set). The text then repeats both. This is fixed now, see the next part.

### The second set of rules in the program

Added on 26 December 2026, after the test. `classify.py` now asks the rule "one step or several?" and then uses `change_rules.json` or `several_rules.json`. Nothing was fitted again. Without stems (`--no-stems`) there is still one set.

If a stem seems both added and removed, only the surer answer stays. With the second set this happened in 3 pairs of the check songs and in 6 of the final songs, never on the tuning songs. The surer answer was the true one in all nine.

`final_histories.py program` asks the program itself about all 1,650 pairs. Its answers are those of the test above, except for the six contradictions (`final_histories_program.csv`):

| | Exactly right | Complete | Correct |
|---|---|---|---|
| single steps | 81.1 % (77.8–84.4) | 85.9 % | 93.2 % |
| several steps | 21.3 % (17.5–26.1) | 65.4 % | 91.4 % |
| mixtures | 9.0 % (4.5–14.0) | 58.4 % | 86.5 % |

This is no second exam: the fix for contradictions was made after they had been seen on these songs. It can only remove a claim, never add one. "Something was changed" stays as in the table above (`final_histories_noticed.csv`).

The amounts of the extra names are less exact: with several steps the median error of an equaliser is 3.6 dB instead of 1.9, and the length of a replaced part is off by more than 4.6 s in one of ten cases. The confidence is still close to the truth for several steps (52.4 % true between 0.5 and 0.7, 98.7 % above 0.99) and a little too high for mixtures (85.6 % true between 0.9 and 0.99).

**Real reports.** 700 reports of the final songs (500 single steps, 200 mixtures) were made again from the sound. They name the same changes as the test, again except for the six contradictions. 177 of them differ from the reports with one set of rules.

**Text.** `qwen3.5:4b` described the 617 reports that have something to say, with 1,343 facts. Every sentence passed the check, and reading all 145 forms of sentence found no wrong one; some are clumsy ("a part at 16.1 s was cut out by 7.1 s"). The AI assistant that wrote the check did the reading. 40 reports, five answers each: the same facts every time at temperature 0 (the same words in 77.5 %), and in 95.0 % of the pairs of answers at temperature 0.8. The page of the study was made again with these texts.

**Still open:** one of the 700 reports says that the vocals were removed and also made 61.2 dB quieter. Both describe the same thing. It was there before.

### Costs

**Chain** (`npm run gas` in `BLOCKCHAIN`, `costs_gas.csv`). Gas per registered version:

| Parents | Alone | In the largest batch of the API |
|---|---|---|
| 0 | 82,664 | 60,400 (100 versions) |
| 1 | 128,310 | 104,291 (50) |
| 2 | 154,013 | 128,794 (20) |
| 4 | 205,396 | 176,369 (20) |

A song costs 47,113 alone and 25,312 in a batch of 100. Deploying the contract costs 1,061,331. Our local chain costs nothing. On the public Ethereum network the price changes all the time: with 1 gwei and 1,500 dollars per ether, an example and not a quote, a version without parents costs about 0.12 dollars alone and 0.09 in a batch. In December 2026 [Etherscan](https://etherscan.io/gastracker) showed about 0.1 to 0.5 gwei, and [YCharts](https://ycharts.com/indicators/ethereum_average_gas_price) daily averages of up to 8.3.

**Storage** (calculated from the formats): the uploaded file, its standard copy (24 bit, 44.1 kHz: 15.9 MB per minute in stereo) and a description of 1.0 to 1.3 kB. A song of four minutes needs about 64 MB for the copy alone.

**Analysis** (`costs_analysis_*.csv`), whole songs, `report.py`:

| Song | Graphics card (RTX 4060 laptop) | CPU only | Electricity of the graphics card |
|---|---|---|---|
| 1:16 | 13 s | 63 s | 0.04 Wh |
| 3:30 | 33 s | 153 s | 0.09 Wh |
| 4:04 | 40 s | 178 s | 0.10 Wh |

These times are more than twice those of section 17 (16 and 58 s for 3:39). The program did not get slower: this time the laptop ran in its balanced mode at about two thirds of its normal clock, with other programs open. Expect something in between. The electricity of the rest of the computer was not measured.

**Text** (`costs_writer.csv`), 40 reports one after another: 0.93 s, 228 tokens in, 45 out, 0.013 Wh of the graphics card. A paid service was not tested. At 0.10 dollars per million tokens in and 0.50 out, a price that [comparison sites](https://intuitionlabs.ai/articles/llm-api-pricing-comparison-2025) list for small models and that we did not confirm with a provider, 1,000 texts would cost about 5 cents.

### Study with people: prepared, not done

`usefulness.py` makes a page on this computer with six histories of four versions. Everybody gets three with the reports of the program and three without, and answers "who did this?" and "what was changed?". People with odd and even numbers get the reports for different songs. The songs and questions were drawn, not chosen, and the mistakes of the program stay in. The page was tried from start to end with made-up answers. **No real person has taken part yet, so there is no result.** The page contains MUSDB18 songs and must not be put on the internet.

### Limits

- The histories are still synthetic, mono, and made with one tool per part.
- "Several steps" always has the same order of changes. The mixtures vary it, but every change in them is a clear one.
- The 25 songs are new to the naming, the yes or no model and the text, but not to the whole project: the detector and `compare.py` (sections 2 to 6) were tested on all 50 MUSDB18 test songs, with other questions.
- The final songs are now used up. A later change of the rules needs new ones.
- With a few people the study can only show large differences.

Files: `several_ways.csv`, `several_types.csv`, `final_histories_*.csv`, `text_*.csv`, `costs_*.csv`. To repeat, after sections 15 to 17:

```bash
python -m experiments.several_changes make       # then: separate (graphics card), measure
python -m experiments.choose_rules choose
python -m experiments.choose_rules fit
python -m experiments.histories path/to/musdb18 --split final
python -m experiments.compare_histories path/to/musdb18 separate --split final   # then: measure
python -m experiments.extra_pairs make --split final        # then: separate, measure
python -m experiments.several_changes make --split final    # then: separate, measure
python -m experiments.final_histories test                  # refuses a second run
python -m experiments.final_histories program               # the program of today on the same pairs
python -m experiments.compare_texts reports final final-mixed
python -m experiments.compare_texts write final qwen3.5:4b http://127.0.0.1:11434   # and final-mixed
python -m experiments.compare_texts stability qwen3.5:4b http://127.0.0.1:11434 final
python -m experiments.compare_texts score
python -m experiments.costs analysis path/to/musdb18        # with CUDA_VISIBLE_DEVICES=-1 in front: CPU
python -m experiments.costs writer qwen3.5:4b http://127.0.0.1:11434
python -m experiments.usefulness make                       # then collect the answers and run: score
```

## 19. Additional measurements for the article

Run on 29 December 2026 with the finished program, which was not changed for them. The songs were used before, so these are additional tests, not a new untouched test set. The protocol was committed before each test ([article/PLAN.md](article/PLAN.md)). All tables, ranges and limits are in **[article/REPORT.md](article/REPORT.md)**.

| Question | Answer |
|---|---|
| Smallest change with the right name in 90 % of the pairs (45 songs, 4,365 pairs) | Volume 1 dB, equaliser 3 dB, cut and replaced part 2 s, tempo 2 %, pitch 50 cents, compression 4:1 from 18 dB below the peak. Reverb and changes to one stem: never |
| Why not smaller? | The rules learned from clear changes only. The measuring is finer: a cut of 0.5 s is measured to 0.01 s in the middle, but named in 0 of 45 songs |
| Is the place right? (795 pairs) | Single steps: start off by 0.05 s (cut) and 0.02 s (replaced part) in the middle, none missed. Several steps: 86.1 and 75.3 % within 0.5 s |
| Another effect program (405 pairs each) | Right name with SoX 78.0 %, Audacity 78.3 %, FFmpeg 69.9 %. FFmpeg is lower because of its recorded church echo: noticed in 45 of 45 songs, called reverb in 6 |
| Detector on engines of another kind (800 files each) | v3 flags 28.7 % (Audacity with SBSMS) and 14.1 % (Signalsmith Stretch), v2 33.7 and 24.0 %. Rank scores 0.921 and 0.784 against 0.897 and 0.762, not clearly different |
| Are SoX and Audacity held-out tools for speed changes? | No, the files are the same up to the noise of the export |
| Attacks on the registry (300 tries) | 13 of 15 kinds always found. Missed: a description edited in the database, and a file saved again as MP3 |
| Are the sentences of the language model right for human readers? | Yes: two people, one sheet each, 147 of 150 correct in both sheets (98.0 %, 95 % range 94.3–99.3), the same verdict for every sentence, kappa 1.00. The three others say that a part was cut out "by 4.9 s" |

![Share of the pairs that are noticed and named, for every strength](article/results/strength_changes.png)

## 20. Small changes: measured, but not named

Section 19 showed that the program measures small changes better than it names them: a cut of 0.5 s is measured to 0.01 s, but the text says "No changes were found". The learned rules saw clear changes only. They stay as they are. New is a direct rule for **tempo, pitch and cuts**: when no learned rule names the type and its measured value reaches a fixed limit, it is reported with its amount and marked as measured. Volume gets no such rule, because an unchanged song saved as MP3 already measures about −0.5 dB.

### Limits, chosen on the 20 tuning songs only

Largest value in pairs where nothing of this type was changed (`python -m experiments.small_changes tuning`). Pairs with a speed change are left out, because it moves both tempo and pitch.

| | Harmless copies (160 pairs) | Pairs with other changes | Limit |
|---|---|---|---|
| Tempo | 0.01 % | 0.27 % (447 pairs) | **0.3 %** |
| Pitch | 0 semitones | 0.10 semitones (464 pairs) | **0.15 semitones** |
| Cut | none found | none found (474 pairs) | **0.3 s**, the shortest one that `compare.py` looks for |

The harmless copies alone would allow lower limits. The other changes set them, so that a removed stem or a pitch shift is not also called a change of tempo.

### Protocol, written before the test

- **Songs:** 40 s of each of the 100 songs of RWC that were used for the final test of the detector. The naming, the yes or no model and the limits have never seen them. The stems are not needed, because these changes concern the whole mix.
- **Versions per song:** cuts of 0.1, 0.25, 0.5, 1, 2 and 4 s, tempo ±0.1, 0.25, 0.5, 1 and 2 %, pitch ±5, 10, 25, 50 and 100 cents, all with SoX. Seven harmless copies: MP3 at 112 and 224 kbit/s, AAC 160, Vorbis 160, Opus 96, 48 kHz and back, 16 bit. Together 3,300 pairs.
- **One answer per pair.** The old program is the same answer without the direct rule, because this rule only adds names.
- **Reported:** the share with the right name and the share of harmless copies that get a name or are flagged (a name, "changed" above one half, or not comparable), old and new, with 95 % ranges from drawing whole songs again.
- **Decision:** the direct rule goes into the program only if it flags at most 1 % of the harmless copies on top of the old program. The limits are not changed after the test.

### Result

All 3,300 pairs were answered once. Right name, in % of the pairs (cuts 100, tempo and pitch 200 pairs, up and down together):

| Change | Old program | With the direct rule |
|---|---|---|
| cut 0.1 s | 0 | 0 |
| cut 0.25 s | 0 | 25 (17–34) |
| cut 0.5 s | 0 | **100** |
| cut 1 s | 68 | **100** |
| cut 2 s | 99 | 100 |
| cut 4 s | 100 | 100 |
| tempo 0.1 %, 0.25 % | 0 | 0 |
| tempo 0.5 % | 0 | **100** |
| tempo 1 % | 1.5 | **100** |
| tempo 2 % | 85 | **100** |
| pitch 5 cents | 0 | 0 |
| pitch 10 cents | 0.5 | 0.5 |
| pitch 25 cents | 5 | **100** |
| pitch 50 cents | 91.5 | **100** |
| pitch 100 cents | 100 | 100 |

| 700 harmless copies | Old program | With the direct rule | Difference |
|---|---|---|---|
| get a name | 7.4 % (4.3–10.9) | 7.4 % | **0** |
| are flagged | 19.7 % (15.0–24.6) | 19.7 % | **0** |

No copy measured more than 0.01 % of tempo, any pitch or any cut. **So the direct rule goes into the program.**

What the test also shows:

- **Very short cuts get a wrong name.** A cut of 0.1 s is called a change of tempo in 77 of 100 pairs, one of 0.25 s in 19, in 11 of them together with the cut. The clip gets a little shorter, and lining it up as a whole gives about 0.4 % "faster". The old program said nothing here. The limits were not changed after the test. In a clip of 40 s, 0.1 s is 0.25 %; in a whole song it is much less, so this should be rarer there. That was not tested.
- **The old program flags many harmless copies of this music.** 19.7 % of 700 copies here against 2.5 % (5 of 200) on the 25 MUSDB18 songs of section 18. 53 of the 100 songs have at least one flagged copy. It depends on the format: MP3 at 112 kbit/s and Opus 39 %, MP3 at 224 kbit/s 32 %, AAC 14 %, Vorbis 8 %, 48 kHz and back 6 %, 16 bit none. 52 copies got a name, nearly always reverb on one stem (47). The new rule does not change this, but **the 2.5 % hold for MUSDB18 only**. A possible reason: the rules and the yes or no model learned from MUSDB18 in its compressed version, which has lost its highest tones already, so another compression changes little. RWC is not compressed. This was not tested.
- **Outside the protocol:** in the 1,125 older pairs of section 18 the direct rule could give a wrong name in at most 6, none of them a harmless copy.

100 % means that all pairs of 100 songs were right. Every version has one change, made with one program, in 40 s of mono sound.

Files: `small_changes_named.csv`, `small_changes_false_alarms.csv` and `small_changes_pairs.csv` (every pair). Commands: `python -m experiments.small_changes` with `tuning`, `make`, `separate`, `measure`, `score`.
