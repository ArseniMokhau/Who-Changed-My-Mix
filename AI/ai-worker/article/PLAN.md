# Plan of the additional measurements for the article

Written on 28 December 2026 and committed before the tests are run. The results are in [REPORT.md](REPORT.md).

The program is finished. **Nothing in it is changed for these tests**: no code, rule, threshold, weight or prompt. Everything new is in this folder.

These songs have been used before. The tests below are additional tests of a fixed program, not a new untouched test set.

## What is done

| Part | Question | State |
|---|---|---|
| A1 | What is the smallest change that is still named? | planned below |
| A2 | Is the place of a cut or replaced part right? | planned below |
| A3 | Does the naming also work with another effect program? | details follow before the test |
| A4 | Does the detector find edits by other kinds of engines? | details follow before the test |
| A5 | Are the plain speed changes a held-out test? | planned below |
| B4 | Which attacks on the registry are found, and how fast is it? | details follow before the test |
| B5 | Are the sentences of the language model correct? | sheets only; two people have to read them |
| B1, B2, B3 | Published method, second data set, real versions | left out, decided on 28 December 2026 |

## Rules for all parts

- Every test is run once. If a fault forces a second run, the report says so and the first result is kept.
- Every long run starts with a trial on two songs.
- Ranges are 95 % ranges from drawing whole songs again 2,000 times, seed 0.
- One row per file or pair in a CSV file, and a summary beside it. No audio in Git.
- Bad results are reported like good ones.

## A1. Smallest change that is still named

**Songs:** the 20 `check` and 25 `final` songs. The older version is always the full mix `v3`. Each pair has exactly one change. 97 pairs per song, 4,365 in all.

| Change | Strengths |
|---|---|
| gain | ±0.25, 0.5, 1, 2, 3, 6 dB |
| EQ, whole mix | ±0.5, 1, 2, 3, 6 dB |
| compression | threshold 6, 12, 18, 24 dB below the peak, each with ratio 1.5, 2, 4 |
| reverb | room 0.5, reverb 30, 24, 18, 12, 6 dB below the dry sound |
| stem gain | ±0.5, 1, 2, 3, 6, 9 dB |
| stem EQ | ±2, 4, 6, 9, 12 dB |
| stem reverb | as reverb, on drums, other or vocals |
| cut | 0.1, 0.25, 0.5, 1, 2, 4 s |
| replaced part | 0.25, 0.5, 1, 2, 4 s |
| tempo | ±0.1, 0.25, 0.5, 1, 2 % |
| pitch | ±5, 10, 25, 50, 100 cents |

- **Effects** are those of `histories.py` for these songs: SoX, and plain multiplication for volume.
- **Stem and band:** the songs are shuffled once per type of change (seed 0) and take turns. All strengths of one song use the same stem and band. The bass stem always gets the bass band, as in `histories.py`.
- **Level of the reverb:** SoX makes the reverb alone (`reverb -w 50 50 50`). It is scaled so that its RMS level over the 40 s lies the given number of dB below that of the dry sound, and then added to the unchanged dry sound. For a stem, "dry" is that stem.
- **Place:** a cut and a replaced part start at a random point that is the same for all strengths of a song. The replacement comes from the next song of the group.
- **Asked:** the program as it is, with the same steps as in `report.py`: names, confidence, amounts, places, and the yes-or-no model.

**Measures per type, direction and strength:**

1. *Named:* the right type and stem is among the names.
2. *Exactly right:* it is the only name.
3. *Noticed:* any name, or the yes-or-no model says changed, or too little in common.
4. Median and 90 % error of the amount, where the program gives one.

**Limit:** the smallest strength from which at least 90 % (and separately 50 %) of the pairs are *named*, at this and every larger strength, up and down separately. "Not reached" where there is none. Compression is judged for each ratio separately. The same limit is given for *exactly right* and *noticed*.

**Main question:** the table of the limits. There is no hypothesis to confirm.

**Known beforehand from the code:** `compare.py` ignores cuts below 0.3 s and different parts below 1 s. Shorter ones can therefore not be placed.

## A2. Is the place of a change right?

**Pairs:** all existing pairs of the `check` and `final` songs with exactly one cut or replaced part, in three groups: single steps, several steps, mixtures. The sound is there already; the pairs are compared again, because the places were not saved.

- **True place:** `start` and `end` in `history.json` are seconds in the version in which the change was made. Later changes of the tempo or later cuts move it. `moved()` converts it to the time of the compared version and has a unit test.
- **Place in the report:** the longest cut, or the longest different part, if there are several. The number of places is saved too.
- **Missed:** the program does not name the change. Named without any place is counted separately.
- **Measures:** median and 90 % error of the start; share within 0.1, 0.5 and 1 s, both of the changes with a place and of all changes; for replaced parts the overlap of the true part with all reported parts (intersection divided by union).
- The same start error is computed for the cuts and replaced parts of A1.

## A5. Are the plain speed changes a held-out test?

In the final set v3 gives the same verdict for SoX and Audacity on all 400 pairs of files with the same song and ratio, with each of its three seeds (checked on 28 December 2026 before this plan was written).

- **Files:** 5 songs for each of the 4 ratios, 20 pairs, drawn with seed 0. The Audacity files are the exports of the final test. The SoX files are made again with the same command.
- **Method:** the files are lined up to a fraction of a sample and brought to the same volume, then subtracted. The result is the level of the difference against the level of the sound in dB, for the whole band and below 10 kHz, which is roughly what the model hears.
- **For comparison:** the same for SoX against librosa's resampler and against `soxr_mq`, which v3 did train on, and for SoX against Audacity on a tempo change, where the programs work in different ways.

## B5. Sheets for human readers

- 150 sentences of `qwen3.5:4b` about changes, from 150 different reports of the final songs, drawn with seed 0 and spread as evenly over the types of change as the reports allow.
- Two sheets with the same sentences in different order, one per reader: the fact as data, the sentence, and empty columns "correct (yes/no)" and "comment". The verdict of our check is not in them.
- `readers.py score` computes the share of correct sentences and the agreement (percent and Cohen's kappa).
- The sheets are not filled in by us or by an AI assistant.
