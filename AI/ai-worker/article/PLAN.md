# Plan of the additional measurements for the article

Written on 28 December 2026 and committed before the tests are run. The results are in [REPORT.md](REPORT.md).

The program is finished. **Nothing in it is changed for these tests**: no code, rule, threshold, weight or prompt. Everything new is in this folder.

These songs have been used before. The tests below are additional tests of a fixed program, not a new untouched test set.

## What is done

| Part | Question | State |
|---|---|---|
| A1 | What is the smallest change that is still named? | planned below |
| A2 | Is the place of a cut or replaced part right? | planned below |
| A3 | Does the naming also work with another effect program? | planned below |
| A4 | Does the detector find edits by other kinds of engines? | planned below |
| A5 | Are the plain speed changes a held-out test? | planned below |
| B4 | Which attacks on the registry are found, and how fast is it? | planned below |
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

## A3. A second effect program for the comparison

Added on 29 December 2026, before this test. The rules were fitted on effects by pedalboard and tested on SoX only.

**Pairs:** the nine branches of the 45 songs with one change to the full mix: gain, EQ, compression, reverb, the same four for one stem without compression, tempo and pitch (`v3-gain`, `v3-eq`, `v3-compression`, `v3-reverb`, `v3-stem-gain`, `v3-stem-eq`, `v3-stem-reverb`, `v3-tempo`, `v3-pitch`). Amount, stem and band are those of `history.json`, so every pair has a partner made with SoX. 405 pairs per program.

| Change | FFmpeg 8.1.1 | Audacity 3.7.9 |
|---|---|---|
| gain, stem gain | `volume` | Amplify |
| EQ, stem EQ | `bass`, `treble`, `equalizer` with the settings of SoX | Filter Curve EQ with the curve of the SoX filter as points |
| compression | `acompressor`, same threshold and ratio, 5 and 100 ms | Compressor, same threshold and ratio, 5 and 100 ms |
| reverb, stem reverb | `afir` with a recorded echo of York Minster (`S2`, `R05`), never used before | Reverb with the settings of SoX |
| tempo | `atempo` | Change Tempo without SBSMS |
| pitch | played faster or slower, then `atempo` | Change Pitch without SBSMS |

- **Same loudness after compression,** as in `histories.py`.
- **Level of the FFmpeg reverb:** the echo without its first 5 ms gives the reverb alone. It gets the RMS level of the reverb that SoX makes for the same pair, and is added to the dry sound.
- **Audacity** writes 16-bit files with its default dither.
- **Not independent of SoX:** a volume change is a multiplication in every program. The three EQ filters of FFmpeg and the Reverb of Audacity were taken over from SoX. So that this is not only a claim, the level of the difference to the SoX file is saved for every pair. Independent are the Audacity EQ, both compressors, the recorded echo, and both tempo and pitch methods.
- **SoX is asked again** with the same script, on the files that exist.

**Measures:** right type and stem, exactly right, noticed, per program and type. Difference to SoX pair by pair, with a range from drawing whole songs.

**Main question:** for which types is the share of right names clearly lower than with SoX (the range of the difference does not contain 0)?

## A4. The detector on other kinds of engines

Added on 29 December 2026, before this test. SoX and Audacity without SBSMS overlap short pieces of sound in time, as `audiotsm` in the training does.

**Songs:** the 100 RWC songs of the final test with the same 30 s excerpts. **Edits:** tempo ×0.8, 0.9, 1.1, 1.25 and pitch −4, −2, +2, +4 semitones. 800 files per engine.

| Engine | How it works | Who trained on it |
|---|---|---|
| Audacity 3.7.9 with `SBSMS=1` | takes the sound apart into sine waves that change over time | none of the six methods |
| Signalsmith Stretch (`python-stretch` 0.3.1) | spectrum, keeps the phases of strong peaks together | none of the six methods. Only the experiments v5 and v6, which are not in the program, did |
| élastique (REAPER) | | left out: REAPER is not installed |

The lists of training clips of v3 name librosa, pedalboard, FFmpeg and two settings of `audiotsm`. The SVM and the forest used the same clips, v2 librosa and pedalboard, v1 librosa.

- **Methods:** the six of the final test with their saved weights and thresholds. v2 and v3 with three seeds, as a mean.
- **Compared with:** the 1,100 unedited files of the final test that were not played in a room, and their saved answers.
- **Check of the script:** before the test, files of the old final test are made again for two songs, and every method must give the saved scores.
- **Measures:** rank score, share flagged, exactly right edits. Also the share found when the limit of the score is set so that 1 % or 5 % of the unedited files are flagged, for both new engines and for the two old held-out tools. That limit is taken from the test files themselves, so this only compares the methods. It does not say what a user would get.

**Main question:** the rank score and the share flagged of v3 per engine, next to those of SoX and Audacity in the final test. The pitch steps differ there (±1 and ±3), so the tempo edits, which have the same ratios, are also given on their own.

## A5. Are the plain speed changes a held-out test?

In the final set v3 gives the same verdict for SoX and Audacity on all 400 pairs of files with the same song and ratio, with each of its three seeds (checked on 28 December 2026 before this plan was written).

- **Files:** 5 songs for each of the 4 ratios, 20 pairs, drawn with seed 0. The Audacity files are the exports of the final test. The SoX files are made again with the same command.
- **Method:** the files are lined up to a fraction of a sample and brought to the same volume, then subtracted. The result is the level of the difference against the level of the sound in dB, for the whole band and below 10 kHz, which is roughly what the model hears.
- **For comparison:** the same for SoX against librosa's resampler and against `soxr_mq`, which v3 did train on, and for SoX against Audacity on a tempo change, where the programs work in different ways.

## B4. Attacks on the registry and its speed

Added on 29 December 2026, before this test. A local system started from zero (full version, own containers and volumes): API, PostgreSQL, Redis, storage, Hardhat chain with 12 s between blocks, 2 confirmations, a new transaction at most every 5 s.

**Registered first:** the versions `v1` to `v4` of five `check` songs, each a chain with one parent per step, by five authors: 20 versions.

**Attacks,** 20 tries each, one per registered version. After every try the original state is put back and checked.

| Attack | How | Expected answer |
|---|---|---|
| author changed in the database | another address in the row | `CHAIN_MISMATCH` |
| parents changed in the database | first versions get an invented parent, the others lose theirs | `CHAIN_MISMATCH` |
| description changed in the database | another text in the row | the check says that something is wrong |
| description changed in the stored metadata | another text in the JSON object | metadata `CHANGED` |
| file replaced in the storage | the file of the next version under this name | original `CHANGED` |
| file deleted from the storage | | original `MISSING` |
| signature of another key | a new version, signed by a stranger | 400 |
| old signature for other parents | signed with one parent, sent for a proposal with another | 400 |
| the same, by a dishonest registrar | sent straight to the contract | `WrongSignature` |
| unknown parent | an invented id | 400 |
| unknown parent, by a dishonest registrar | signed by the author, sent straight to the contract | `UnknownParent` |
| same file by a second author | | 400 |
| only the tags changed | FFmpeg writes a title, sound untouched | `SAME_AUDIO` |
| saved again as MP3 | 320 kbit/s | `NONE`: known limit, the comparison is needed for this |
| caller is not the registrar | other accounts call `registerVersions`, with a valid signature of the author | the transaction fails with `NotRegistrar` |

From the code we expect one attack to be missed: the check compares author, parents and the hash of the metadata with the chain, but not the description in the database with the stored metadata.

**Found** means that the answer differs from that for an untouched version and points at the problem. For the MP3 it means that the file is recognised.

**Speed:** 1, 10, 50 and 100 versions signed at the same moment, five times each, in a random part of the 12 s. Time from sending the signature to the first answer `CONFIRMED`, asked every 0.5 s: median and last version of the group. One integrity check (40 s of sound, WAV) for each of the 20 versions. Everything runs on one laptop, so the numbers say nothing about a public chain.

## B5. Sheets for human readers

- 150 sentences of `qwen3.5:4b` about changes, from 150 different reports of the final songs, drawn with seed 0 and spread as evenly over the types of change as the reports allow.
- Two sheets with the same sentences in different order, one per reader: the fact as data, the sentence, and empty columns "correct (yes/no)" and "comment". The verdict of our check is not in them.
- `readers.py score` computes the share of correct sentences and the agreement (percent and Cohen's kappa).
- The sheets are not filled in by us or by an AI assistant.
