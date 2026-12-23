# Experiment log

One folder per version. `version.py` holds what is unique to it (settings, input pictures, network) and imports the rest from the version it builds on, so the difference is easy to see. The weights are not in Git.

| File | Content |
|---|---|
| `<version>/version.py` and its helpers | the code of the idea |
| `<version>/training_seedN.csv` | loss after each epoch |
| `<version>/validation_seedN.csv` | answers on the validation songs with the model's own thresholds |
| `ranking.csv` | rank score of every trained model, and of several models together |
| `difference.csv` | difference of each version to v3, with a 95 % range over songs |

Run one with `python -m experiments.lab <version> --seed 0`, and rank all with `python -m experiments.ranking`. The **rank score** is the chance that an edited excerpt scores higher than an unedited one: 1 is perfect, 0.5 is guessing. It does not depend on a threshold.

## Results

Mean rank score over the seeds, on 15 validation songs. *Unknown tool* is AudioStretchy, which no version trained on.

| Version | Builds on | What is new | Seeds | Edited | In a church | Unknown tool | Whole semitones | Kept? |
|---|---|---|---|---|---|---|---|---|
| `v2` | – | reference | 3 | 0.855 | 0.892 | 0.763 | 0.827 | – |
| `v3a_clips` | v2 | clips from audiotsm, five resamplers, strong echoes | 1 | 0.885 | 0.891 | 0.833 | 0.899 | yes |
| `v3b_steady` | v3a | half the learning rate, averaged weights | 1 | 0.897 | 0.890 | 0.839 | 0.876 | yes, with a faster average |
| `v3c_pitch` | v3b | a third picture made for pitch | 1 | 0.909 | 0.937 | 0.898 | 0.913 | yes |
| `v3d_long` | v3c | 16 epochs instead of 8, faster average | 1 | 0.912 | 0.925 | 0.910 | 0.937 | average yes, 16 epochs no |
| **`v3`** | v3c | 8 epochs, faster average | 3 | **0.917** | **0.934** | **0.898** | **0.933** | **used by the worker** |
| `v3_without_audiotsm` | v3 | v3's clips without audiotsm | 3 | 0.905 | 0.937 | 0.869 | 0.870 | only a question |
| `v4_phase` | v3 | two phase pictures | 3 | 0.922 | 0.940 | 0.905 | 0.933 | no |
| `v5_engines` | v3 | clips from two more edit engines | 3 | 0.921 | 0.942 | 0.900 | 0.911 | no |
| `v6_phase_engines` | v4, v5 | both | 3 | 0.917 | 0.940 | 0.897 | 0.906 | no |
| `v7_whole_semitones` | v6 | half of the pitch shifts are whole semitones | 3 | 0.897 | 0.922 | 0.881 | 0.916 | no |
| `probe_half_songs` | v3 | 41 of the 81 songs, same number of steps | 1 | 0.912 | 0.936 | 0.903 | 0.910 | only a question |

## What each one taught

- **v3a_clips.** New clips alone help with the unknown tool and with whole semitones.
- **v3b_steady.** The average of the weights calms the validation curve, but at 0.998 it lags behind. 0.99 is used from v3d on. Measured by rank score, this step changed little.
- **v3c_pitch.** The biggest single step in the church and for the unknown tool.
- **v3d_long.** The training loss keeps falling (0.274), the validation loss is best at epoch 9 (0.370) and then rises. The model memorises its songs. The rank score is no worse, so the extra time brings neither harm nor a clear gain. This run kept its last epoch; since then `lab.py` keeps the best one.
- **v3_without_audiotsm.** audiotsm works like SoX, so v3's gain on SoX could be mere similarity. Without it the rank score falls by 0.029 for the unknown tool (range 0.018 to 0.040), still 0.106 above v2. Whole semitones lose the most (-0.063). On the development files about three fifths of the gain in rank score on SoX and Audacity remain, but only a third of the extra files flagged.
- **v4_phase.** Ahead of v3 by 0.005 on edited clips (95 % range 0.001 to 0.010). Too small to matter, and it does not appear on the development files.
- **v5_engines.** More tools did not help with the unknown tool (+0.002, range -0.010 to +0.017). Whole semitones got worse (-0.022).
- **v6_phase_engines.** Two ideas that bring nothing alone bring nothing together.
- **v7_whole_semitones.** Worse than v3 in all four columns. Whole-semitone shifts are named correctly in 7.2 % of the excerpts; v6 had 5.7 %, v3 3.6 %. The same idea already failed with v2.
- **probe_half_songs.** With half of the songs the validation loss is higher (0.399 against 0.364 to 0.375), but the rank score is clearly lower only for whole semitones. So it is not shown that more songs of the same kind would help much.

**Several models together.** The mean answer of three v3 models scores 0.925, 0.940, 0.906 and 0.939 in the four columns; three v3 and three v4 together 0.928, 0.942, 0.909 and 0.940. A small gain for three to six times the work.

## Two rankings that were wrong

1. With each model's own thresholds v3 looked best and v5 worse. v5 was only more careful: it flagged fewer unedited clips too.
2. With a limit that allows every model 1 % false alarms, v5 looked best. But 1 % of 631 unedited excerpts are six, and one or two songs decide where the limit lies. On the development files a single song did.

The rank score needs no limit, and `difference.csv` draws the songs again 500 times to show how far a result depends on them.
