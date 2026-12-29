# For the two readers

Each of you fills in one sheet: [sheet_1.csv](sheet_1.csv) or [sheet_2.csv](sheet_2.csv). Both have the same 150 sentences in different order. Please work alone and do not talk about single sentences until both sheets are done. Do not open `key.csv` before that.

A sentence was written by a language model from the facts in the column `data`. The question is only whether the sentence says what the data say. Whether the data are true for the song does not matter here.

**Write `yes`** when everything in the sentence agrees with the data: the type of change, the stem, the direction, the numbers and their units.

**Write `no`** when

- something is wrong, such as another stem, a wrong direction or number,
- something important is missing, such as the amount of a change that has one,
- something was added that is not in the data, such as a reason or an opinion,
- the sentence can be understood in two ways, or cannot be understood at all.

Clumsy English alone is not a mistake, but write it in the column `comment`. Do the same when you are not sure.

Notes on the data:

- `sure` is how certain the program is. The model does not get this number: below 90 % the program itself puts "Probably" in front of the sentence. Please ignore it.
- `stem: other` is everything that is not drums, bass or vocals. The model calls it "the other instruments".
- Times are seconds from the start of the newer version.

Open the sheet with Excel or LibreOffice and save it as CSV again with the semicolons. Afterwards `python -m article.readers score` in `AI/ai-worker` computes the share of correct sentences and how well you agree.
