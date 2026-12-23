# Experiments with the edit-detection model

What was tested, how, and what came out, for the research article. Every number comes from a run on 22–23 December 2026 and can be found in `experiments/results/`. A gentler introduction is in [docs/model-guide.pdf](../../docs/model-guide.pdf).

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

The rooms are echoes recorded in real places, from the MIT IR Survey (Traer and McDermott, PNAS 2016; two mirrors of the data name CC-BY 4.0 as the licence). They are never used in training.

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

**Open (P2).** The fixed rules, the SVM and the random forest were tested on 22 December with the training clips of the first v2. The clips have changed since then, so these methods have to be run again on the new ones before they are compared with v2. The old files `rules.csv`, `svm.csv` and `forest.csv` are kept until then and must not be compared with the numbers above. The CNN variants have not been trained yet.

## 6. Comparing two versions of a recording

`compare.py` gets the original and the suspect. It finds the pitch shift by sliding the average semitone spectrum, undoes it, aligns both files with dynamic time warping, fits a line for the tempo, and compares the matching moments in eight frequency bands. No training is involved.

Test: 50 songs × 28 conditions plus 50 songs in which 5 s were replaced with another song (1,450 pairs). The original is the 30 s excerpt and the suspect the edited middle 24 s, so the two do not start together. Stretches, pitch shifts and speed changes were made with SoX. The one cut-off (`DIFFERENT_BELOW`) was checked on the validation songs. Full table: `compare_summary.csv`, all pairs: `compare_pairs.csv`.

| Edit | Tempo error (%) | Pitch error (semitones) | Volume error (dB) | EQ error (dB) |
|---|---|---|---|---|
| unedited | 0.011 | 0.001 | 0.05 | – |
| mp3 128 | 0.009 | 0.001 | 0.47 | – |
| stretch 0.67 | 0.020 | 0.006 | 0.11 | – |
| stretch 0.9 | 0.014 | 0.005 | 0.07 | – |
| stretch 0.99 | 0.011 | 0.007 | 0.02 | – |
| stretch 1.01 | 0.014 | 0.007 | 0.02 | – |
| stretch 1.1 | 0.015 | 0.006 | 0.06 | – |
| stretch 1.5 | 0.036 | 0.008 | 0.13 | – |
| pitch -6 | 0.024 | 0.004 | 0.13 | – |
| pitch -1 | 0.016 | 0.003 | 0.03 | – |
| pitch -0.25 | 0.010 | 0.007 | 0.01 | – |
| pitch 0.25 | 0.014 | 0.009 | 0.09 | – |
| pitch 1 | 0.014 | 0.005 | 0.13 | – |
| pitch 6 | 0.021 | 0.007 | 0.11 | – |
| speed 0.67 | 0.015 | 0.006 | 0.04 | – |
| speed 0.9 | 0.009 | 0.004 | 0.02 | – |
| speed 0.99 | 0.011 | 0.005 | 0.01 | – |
| speed 1.01 | 0.010 | 0.005 | 0.02 | – |
| speed 1.1 | 0.010 | 0.004 | 0.02 | – |
| speed 1.5 | 0.014 | 0.003 | 0.05 | – |
| stretch 0.8 + pitch -3 | 0.021 | 0.005 | 0.21 | – |
| stretch 1.25 + pitch 3 | 0.032 | 0.008 | 0.27 | – |
| gain_down | 0.011 | 0.001 | 0.05 | – |
| eq_bass | 0.010 | 0.002 | 0.03 | 0.09 |
| eq_treble | 0.011 | 0.001 | 0.07 | 0.12 |
| eq_mid | 0.011 | 0.001 | 0.39 | 0.15 |
| compression | 0.011 | 0.001 | 5.78 | – |
| reverb 0.7 | 0.019 | 0.005 | 2.56 | – |
| replaced part | 0.019 | 0.006 | 0.05 | – |

- **Tempo and pitch** are found almost exactly, also for 1 % speed changes and 0.25 semitones, which the detector cannot hear. Plain speed changes, which are hard for the detector, are easy here.
- **Replaced parts:** 97.5 % of the replaced 5 s is marked, and 0.12 % of the file wrongly.
- **Volume** is measured per band and reported as the median. Compression and reverb really change the level, so there the "error" (5.8 and 2.6 dB) is the level change caused by the effect. MP3 at 128 kbit/s shows 0.47 dB, which fits the small volume reduction we expect from the LAME encoder; this was not checked further.
- **Compression** shows as a dynamics ratio of 0.86 on average (1.0 = unchanged). The ratio tells that the dynamics changed. It does not give the compressor's setting of 4:1.
- **Limits:** the shift must be within ±8 semitones and the tempo ratio between about 0.5 and 2. All pairs come from the same digital master. Live versions, remasters and phone recordings were not tested.
- **Not in the panel:** the plan assumed that the system stores the registered originals. It stores only their SHA-256 hash, so the user has to supply both files. Connecting this needs a decision about storing audio.

## 7. Error analysis and speed

**Open (P4).** Neither has been run yet.

## 8. Negative results and mistakes found on the way

- **v1's 100 % was an artefact of the test.** With the same tool and sample rate as in training it is perfect, with SoX it finds nothing (section 2). Even the resampler matters: for the same librosa stretches of 50 songs, v1 named the edit correctly for 97–98 % of segments after ffmpeg's resampler and for 1–2 % after librosa's, which the worker uses.
- **Fixed rules do not work** (run with the first v2's clips, to be repeated in P2). Tuning distance and onset sharpness flag edited files no more often than unedited ones. Finished songs differ from each other far more than an edit changes them.
- **MFCC and spectral features do not work** with an SVM or a random forest (same clips, to be repeated in P2). They describe tone colour, and the traces of an edit are small time–frequency details.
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

## 9. Limitations

- Only 81 songs for training and 50 for testing, all from one dataset, mostly Western pop and rock.
- The MUSDB18 originals are already AAC-compressed, so "original" means "decoded once from AAC".
- Files are mono, 30 s long, and edited as a whole. Stereo processing, edits of single stems and real edits found online were not tested.
- One held-out tool. SoX and ffmpeg's `atempo` both work by overlapping short pieces of sound, so SoX is new to the model as a program but not as a kind of algorithm.
- The `mixing` test uses pedalboard, which also made the random EQ, compression and reverb in training. It shows that v2 ignores such mixing, not that it ignores every plugin.
- With 15 validation songs, the 1 % false alarm limit is only roughly known for new songs.
- A finished mix already contains EQ, compression and reverb. From one file nobody can tell whether they were added later, so v2 does not report them.
- The test songs were looked at more than once while v2 was developed (section 8). Design choices were made on validation songs, but two changes were suggested by test results, so the test numbers may be slightly optimistic.
- Rooms with a long, strong echo cause false alarms. Real live recordings were not tested.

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
```

One training run took about 10 minutes and one evaluation about 2. The same seed gives the same model on this machine: two runs of the first v2 gave identical logs. The final v2 was not run twice. The first v2 can be rebuilt from commit `712fd2b` plus the network in `model.py`; its weights are kept outside Git.

## 11. Checklist for the article

| Item | State |
|---|---|
| Data and method, threshold rule | done (section 1) |
| v1 against v2, three seeds | done (section 2) |
| Generalisation to a held-out tool | done (section 3) |
| Limits per edit type, speed-ups, combined edits | done (sections 2 and 4) |
| Comparison of methods and CNN variants | **missing**, P2 |
| Comparison of two versions | done (section 6), not reviewed yet |
| Error analysis and speed | **missing**, P4 |
| Figures: strength, confusion matrix, training curve | done |
| Figure: comparison of methods | **missing**, P2 |
| Negative results | done (section 8), P2 may add some |
| Reproducibility, model cards | done |
| MUSDB18-HQ | not on this machine, so the compressed version was used |
