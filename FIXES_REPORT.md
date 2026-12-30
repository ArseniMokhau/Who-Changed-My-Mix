# Report on the small fixes (29 December 2026)

Eight small fixes were asked for. No model was trained again. No stored rule, weight or threshold was changed, and no older result file was overwritten.

**Numbers in the article:** they belong to `v1.0-submission`, except those from the files listed below.

| | Fix | Full version | Short version |
|---|---|---|---|
| 1 | "WCMM" in the header | done | done |
| 2 | Texts edited in the database are noticed | done | done |
| 3 | Small changes get a name | done | done |
| 4 | "No signs found" instead of "O" | done | done |
| 5 | State of the AI worker | done | done |
| 6 | Main numbers above the result | done | done |
| 7 | `docker compose up` again keeps the contract | done | done |
| 8 | Evidence in the repository, tag `v1.1` | done, local | not added, see below |

## 1. The name in the header

- **Changed:** the header, the titles of the READMEs and the names under which the browser remembers things say WCMM. No other "VIPS" is left in the code of either version.
- **Side effect:** the browser forgets once which track and which registration were shown last, because the stored names changed. Nothing in the database is lost.
- **Tested:** page looked at in a browser, 1280, 1100 and 360 pixels wide.

## 2. Texts edited in the database

- **Changed:** the integrity check compares every field of the database with the signed description. The answer has two new fields: `record` (`VALID`, `CHANGED`, `UNAVAILABLE`) and `changedFields`. The dashboard and the command line show them, for example "Not as signed: description, author". The chain is not blamed for it, so this is not `CHAIN_MISMATCH`.
- **Tested:** 18 new tests, among them one for every field. The 15 attacks of the article were run again, with five new ones, 20 tries each.

| Attack | `v1.0-submission` | After the fix |
|---|---|---|
| Description edited in the database | 0 of 20 | **20 of 20** |
| Author's name, file name, source, artifact type, type of change edited in the database | not tested | 20 of 20 each |
| Saved again as MP3 | 0 of 20 | 0 of 20, known limit of a hash |
| The 13 other attacks | 20 of 20 each | 20 of 20 each |

File: `AI/ai-worker/article/results/registry_attacks_after_fix.csv`.

## 3. Small changes

- **Changed:** when no learned rule names a change of tempo, a change of pitch or a cut, but its measured value reaches a fixed limit, it is named and marked "measured", without a percentage. Limits: 0.3 %, 0.15 semitones, 0.3 s. Volume has no such rule. The learned rules are the same as before.
- **Limits:** taken from the 20 tuning songs, as the largest value in pairs without this change (0.27 %, 0.10 semitones, no cut) and a little above it. They and the protocol were committed before the test and not changed after it.
- **Tested:** 11 new tests of the naming, the texts and the page, and one of the API was extended. Then 3,300 pairs of 100 RWC songs, each answered once. On 3,000 made-up measurements the full and the short version give the same names.

| Right name, in % of the pairs | `v1.0-submission` | After the fix |
|---|---|---|
| Cut of 0.1 / 0.25 / 0.5 / 1 / 2 / 4 s | 0 / 0 / 0 / 68 / 99 / 100 | 0 / 25 / **100 / 100 / 100 / 100** |
| Tempo by 0.1 / 0.25 / 0.5 / 1 / 2 % | 0 / 0 / 0 / 1.5 / 85 | 0 / 0 / **100 / 100 / 100** |
| Pitch by 5 / 10 / 25 / 50 / 100 cents | 0 / 0.5 / 5 / 91.5 / 100 | 0 / 0.5 / **100 / 100 / 100** |
| 700 harmless copies that are flagged | 19.7 (95 % range 15.0–24.6) | 19.7, no copy more |

**Decision:** the rule written before the test allowed at most 1 % more flagged copies. It was 0 %, so the fix is in both versions.

Two weaknesses came out of the test:

1. **New:** a cut of 0.1 s is called a change of tempo in 77 of 100 pairs, one of 0.25 s in 19 of 100. The old program said nothing there.
2. **Old, but not known:** 19.7 % of the harmless copies are flagged on this music (100 RWC songs, 700 copies), against 2.5 % (5 of 200) on the 25 MUSDB18 songs of the last test. **The article must not give the 2.5 % without saying that they hold for MUSDB18.**

The page can also show a small change next to "Anything changed? 17% likely". The second number is from the yes or no model, which was not trained again and does not notice such small changes.

Files, all in `AI/ai-worker/experiments/results/`: `small_changes_named.csv`, `small_changes_false_alarms.csv` (with 95 % ranges), `small_changes_pairs.csv`. Text: section 20 of `AI/ai-worker/EXPERIMENTS.md`.

## 4. The letter "O" in the chart

- **Changed:** a segment without signs has a dash. The legend and the text for screen readers say "No signs found".
- **Tested:** a new test, and pictures of the page.

## 5. State of the AI worker

- **Changed:** the worker writes a sign of life to Redis every 5 seconds. `GET /api/worker` returns `alive`, `lastSeenAt`, `modelVersion` and `jobsWaiting`. The header shows it next to the chain. After 15 seconds without a sign the worker counts as offline.
- **Tested:** new tests in the worker, the API and the dashboard. In the running system: worker on, worker stopped (offline, with the time of the last sign) and Redis stopped (the API answered after 2.1 s with an error text and recovered).

## 6. Main numbers above the result

- **Changed:** the row stands under the upload field and above the result.
- **Tested:** the upload field ends 501 pixels from the top in a window 900 pixels high, so it stays on the first screen.

## 7. Starting again

- **Changed:** the deploy step asks the chain first. If the contract is still at its address, with the same code and registrar, nothing is deployed.
- **Tested:** 4 new tests. In the running system, both versions: a version was registered, `docker compose up -d` was run again, and the version was still registered and valid.
- **Not solved:** the chain lives in memory. After a restart of the chain, Docker or the computer it is empty. `docker compose up -d --build` empties it too, because Docker gives the image a new number each time and replaces the container. The READMEs now say: `--build` the first time and after a change to the code, otherwise `docker compose up -d`.

## 8. Evidence

- `AI/ai-worker/article/` is in Git in the full version: 48 files, 3 MB. It holds no audio, no weights and no private paths.
- The tag `v1.1` is on the full version. `v1.0-submission` is unchanged.
- The folder is not in the short version, because its scripts need the experiments of the full one.

## Screenshot of the main page

- **File:** [`AI/ai-worker/article/chrome-capture-2026-11-29.png`](AI/ai-worker/article/chrome-capture-2026-11-29.png), 2560 × 2824 pixels, taken on 30 December 2026 in the short version with all fixes. It was added after the tag `v1.1`.
- **Shown:** three registered MUSDB18 songs and four checked files. The open result is a song shifted up by 3 semitones with SoX.
- **The example was chosen:** of the first twelve songs of this test set, the model flags seven. The picture shows the first flagged one. The page also names time-stretching as the closest match, although the pitch was changed, and says that the type is uncertain.

## Test audio

The audio of the test with small changes (100 songs, 17 GB) was deleted on 30 December 2026. The results are in Git, and the source songs are still there. `python -m experiments.small_changes make` writes the audio again.

## Fixes of 30 December 2026

Made after the tag `v1.1`, on the branch `fix/unclear-sentences`, in both versions. No model, rule, weight or threshold was changed.

**1. Clear sentences about cuts and stems**

- **Changed:** a cut has its length and its place: "A part of 4.9 s was cut out at 1:12." The language model gets "the tone of the vocals", so it no longer writes "tone on". The same for volume, tempo and pitch. The place of a replaced part is still given in seconds.
- **The check** rejects "cut … by X s", and a cut without its length or its place. The fixed sentence is used instead.
- **Stored sentences:** it now rejects 23 of 3,041, all because of "cut … by X s". Among the 150 for the readers it rejects exactly the three that both had marked.
- **Tested:** 12 new tests in each version. Then the language model described the check songs again: 587 of 588 sentences pass, "cut … by" fell from 10 to 0, and "tone on" and the like from 99 to 0.
- **Files:** `text_unclear_cuts.csv` and `text_clear.csv` in `AI/ai-worker/experiments/results/`, section 16 of `AI/ai-worker/EXPERIMENTS.md`.

**2. The readers** (full version)

Two people, one sheet each, found 147 of 150 sentences right (98.0 %, 95 % range 94.3–99.3), with the same verdict for every sentence, kappa 1.00. The filled sheets are in `AI/ai-worker/article/readers/`, unedited. Details: part B5 of `AI/ai-worker/article/REPORT.md`.

**3. False alarms**

Wherever 2.5 % false alarms on harmless copies is given, the text now says that this is for MUSDB18 songs (5 of 200), and that it was 19.7 % of 700 copies on 100 RWC songs.

**4. Tag**

`v1.2` is on the full version and contains the new screenshot. `v1.1` was not moved.

## Tests in the short version

| Part | Before | 29 December | 30 December |
|---|---|---|---|
| `BLOCKCHAIN` | 17 | 21 | 21 |
| `API/main-api` | 107 | 134 | 134 |
| `FRONTEND/frontend` | 116 | 123 | 123 |
| `AI/ai-worker` | 75 | 86 | 98 |

All pass, and the linters report nothing. The full version has 21, 138, 124 and 238 tests, which pass too.

The short version was also started with Docker: register, start again, edit the database, stop the worker, compare a file with a cut of 0.5 s and a harmless copy, open the pages.

## What was not done

- The wrong name for very short cuts and the false alarms on other music were not fixed. The limits must not follow the test, and the learned rules were not to be changed.
- Signing with the real MetaMask was not tested. The command line tool signed.
- The study with people is still open.
- The type check of the API tests in the short version shows two errors in `verification.dto.spec.ts` and `comparisons.service.spec.ts`. They are older than these fixes. The tests themselves pass, and the build is not affected.
- The linter of the API in the full version shows 17 findings in `audio.controller.ts`, `audio.entity.ts`, `audio.service.ts` and `main.ts`, nearly all about line breaks. They are older than these fixes.
- The new sentences of 30 December were not read by people again.
