# Plan of the tests

Every plan below, except the first check, was committed before its runs. The commits show it. Results are added
below their plan. All numbers are from the present grader (see "The grader was changed"), and a test compares each
one that has a mark with the recordings. In square brackets: the range, the middle 95% of 10,000 draws of whole
pages.

Before the repository became public, its history was written again once: old versions of two files held two
messages of Claude Code and one sentence from the order for this project. They were taken out. The dates and the
order of the commits are the old ones.

## First check (done before this repository existed, 2026-12-29)

Pass marks were written into a log first: soft letters must make at least 40% fewer errors than
the better one of two pixel fonts with Opus 5.6, at least 20% fewer with one more model, and at
least 20% fewer than the same letters turned to pure black and white. 72 runs, 6 pages for each
version and model, 1,200 random letters on a page, cell 5 x 8 pixels.

| letters wrong | Opus 5.6 | Sonnet 5.6 | Haiku 5.5 |
|---|---|---|---|
| Spleen 5x8, crisp | <!-- first opus first-spleen --> 25.4% | <!-- first sonnet first-spleen --> 28.0% | <!-- first haiku first-spleen --> 79.1% |
| X11 5x7, crisp | <!-- first opus first-x11 --> 25.2% | <!-- first sonnet first-x11 --> 22.7% | <!-- first haiku first-x11 --> 81.4% |
| Inconsolata, soft | <!-- first opus first-soft --> 9.8% | <!-- first sonnet first-soft --> 10.8% | <!-- first haiku first-soft --> 68.6% |
| the same Inconsolata, black and white only | <!-- first opus first-bw --> 44.0% | <!-- first sonnet first-bw --> 40.0% | <!-- first haiku first-bw --> 82.3% |

All three marks were passed. Haiku 5.5 cannot read this size at all.

(Note, added later the same day: the recordings of these 72 runs are now in `runs/first.jsonl`. By the final
rules 69 of them count, because three Haiku runs looked outside their folder.)

## tune1: which change helps? (written before the runs)

- Reader: Opus 5.6, low effort. 17 versions x 6 pages = 102 runs. Every page has 1,620 random
  letters and digits. All versions show the same six texts.
- `soft` is the version of the first check. Eleven others change one thing: ink, weight, height of
  the small letters, width of the letters, shape of the cell, snapping to whole pixels, colour.
- `crisp` is what pxpipe ships. Three others are the same page with a light blur
  (sigma 0.4, 0.6 and 0.8 pixels).
- Rules: a change goes to a second round with new pages if it makes fewer errors than `soft`. At most
  the four best go. The blur goes to the final test if one strength makes at least 20% fewer errors
  than `crisp` and the 95% range leaves out 0.
- A run counts only if the reader used nothing but the Read tool on its own folder.

## try-log: can the task with commit hashes be used? (written before the runs)

- Reader: Opus 5.6, low effort. 6 versions x 4 pages = 24 runs. A page is a piece of a real commit
  log (axios or black), about 200 entries. The reader gets ten subjects and copies the ten commit
  hashes that belong to them, 40 characters each.
- These runs only choose the settings of the last test. No claim is made from them.
- Rule: the task is kept if `crisp` copies more than 0 and less than 90 of 100 hashes without a
  mistake. If not, the task gets easier or harder, and is tried again on the same four pages.
- The 30 pages of the last test come from five other projects. Nobody looks at them before.

## tune1: result (102 of 102 runs count)

| Opus 5.6, 6 pages each | letters wrong | against `soft` |
|---|---|---|
| ink10: grey exactly as much as the letter covers | <!-- tune1 opus ink10 --> 9.8% | <!-- change: tune1 opus ink10 soft --> 33% fewer [8, 50] |
| weight500: thinner strokes | <!-- tune1 opus weight500 --> 10.1% | <!-- change: tune1 opus weight500 soft --> 31% fewer [10, 44] |
| low-x: small letters lower | <!-- tune1 opus low-x --> 11.7% | no clear change (-20% [-37, +5]) |
| snapped: heights on whole pixels | <!-- tune1 opus snapped --> 12.0% | no clear change (-18% [-36, +2]) |
| tall-cell | <!-- tune1 opus tall-cell --> 13.1% | no clear change (-10% [-32, +26]) |
| weight700 | <!-- tune1 opus weight700 --> 13.5% | no clear change (-8% [-37, +33]) |
| flat-cell | <!-- tune1 opus flat-cell --> 14.1% | no clear change (-4% [-23, +15]) |
| soft, the version of the first check | <!-- tune1 opus soft --> 14.7% |  |
| slim | <!-- tune1 opus slim --> 15.5% | no clear change (+6% [-18, +32]) |
| ink6 | <!-- tune1 opus ink6 --> 15.7% | no clear change (+7% [-6, +28]) |
| high-x | <!-- tune1 opus high-x --> 16.0% | no clear change (+9% [-15, +49]) |
| wide | <!-- tune1 opus wide --> 17.0% | no clear change (+16% [-10, +64]) |
| white-on-black | <!-- tune1 opus white-on-black --> 21.3% | <!-- change: tune1 opus white-on-black soft --> 45% more [7, 113] |
| crisp and blurred, sigma 0.6 | <!-- tune1 opus crisp-blur6 --> 26.4% | <!-- change: tune1 opus crisp-blur6 soft --> 80% more [41, 152] |
| crisp, as pxpipe ships it | <!-- tune1 opus crisp --> 32.0% | <!-- change: tune1 opus crisp soft --> 118% more [78, 182] |
| crisp and blurred, sigma 0.4 | <!-- tune1 opus crisp-blur4 --> 32.6% | <!-- change: tune1 opus crisp-blur4 soft --> 123% more [78, 193] |
| crisp and blurred, sigma 0.8 | <!-- tune1 opus crisp-blur8 --> 34.8% | <!-- change: tune1 opus crisp-blur8 soft --> 138% more [82, 231] |

- Blur does not repair crisp letters. The best strength makes <!-- change: tune1 opus crisp-blur6 crisp --> 18% fewer [6, 27]
  than `crisp`. The rule asked for 20%, so no blurred version goes to the last test.
- By the rule `low-x` and `snapped` could have gone on too. They were left out, because their ranges hold 0.
- Two runs were cut off when the PC was needed. They were repeated.

## try-log: result

| Opus 5.6, 4 pages each | hashes with a mistake |
|---|---|
| soft-50 (50 pixels for a letter) | <!-- wrong: try-log opus soft-50 --> 23 of 40 |
| crisp-gap2 (50 pixels for a letter: two empty rows, what pxpipe uses for Opus 5.6) | <!-- wrong: try-log opus crisp-gap2 --> 29 of 40 |
| pillow | <!-- wrong: try-log opus pillow --> 29 of 40 |
| soft | <!-- wrong: try-log opus soft --> 30 of 40 |
| crisp | <!-- wrong: try-log opus crisp --> 33 of 40 |
| soft-32 (32 pixels for a letter) | <!-- wrong: try-log opus soft-32 --> 37 of 40 |

- `crisp` copied 7 of 40 hashes without a mistake, so the task is kept.
- With hashes the difference at 5 x 8 pixels is small. A hash has no capital letters, and capitals and
  small letters are what crisp fonts mix up most. The last test must show both kinds of text.
- Six runs broke the rule "only the Read tool": the reader listed its own folder with `ls`. That is
  harmless. The rule was changed after this was seen: a run may list its own folder. The table counts
  these six. Without them the order of the versions is the same, except `soft`, which then has two
  pages only and comes out worse than `crisp`. In the last test the task names the full path.

## tune2: how light should the letters be? (written before the runs)

- Reader: Opus 5.6, low effort. 6 versions x 6 new pages = 36 runs. Only the lighter side won in
  tune1, so the other changes are not carried on.
- `pillow` is the simplest rival: the same font, 10 pixels high, drawn by the Python library Pillow
  with its normal settings.
- Rule: the version with the fewest mistakes becomes the letters of the last test. If `ink10` is less
  than 1 percentage point behind it, `ink10` is taken, because it needs no setting for the grey.

## tune2: result (36 of 36 runs count)

| Opus 5.6, 6 pages each | letters wrong | against `ink10` |
|---|---|---|
| w500-ink10 | <!-- tune2 opus w500-ink10 --> 10.2% | no clear change (-4% [-26, +22]) |
| ink13 | <!-- tune2 opus ink13 --> 10.5% | no clear change (-1% [-19, +20]) |
| ink10 | <!-- tune2 opus ink10 --> 10.6% |  |
| weight500 | <!-- tune2 opus weight500 --> 11.4% | no clear change (+8% [-8, +27]) |
| w400-ink10 | <!-- tune2 opus w400-ink10 --> 12.2% | no clear change (+15% [-13, +57]) |
| pillow | <!-- tune2 opus pillow --> 22.3% | <!-- change: tune2 opus pillow ink10 --> 111% more [55, 199] |

- By the rule `ink10` is taken. It is now the default of the package, and is called `last` below.
- Not expected: the same font from Pillow is misread twice as often. Pillow moves strokes onto whole
  pixels ("hinting"). That looks sharper to people.

## The last test (written before its runs, after the letters were fixed)

Readers: fresh subagents of Claude Code, low effort. 30 pages for each version. The folders of one page
stand together, so that a test that must stop early still has whole pages. Only pages that were read
in all versions count then, and the README says how many.

1. `last-chart`, Opus 5.6: new random letters and digits, 1,620 on a page. Versions: `crisp` (what
   pxpipe ships), `last` (ours), `last-bw` (ours in pure black and white), `pillow` (the same font,
   10 pixels, normal settings), `shrunk` (Pillow draws eight times larger and shrinks: the simplest way
   to get letters without hinting).
2. `last-log`, Opus 5.6 and Sonnet 5.6: ten commit hashes to copy from each page of real commit logs of
   five projects that were not used before. Two prices: 40 pixels for a letter (`crisp`, `last`) and 50
   (`crisp-gap2`, which is what pxpipe uses for Opus 5.6, and `last-50`).
3. `last-sonnet`: the pages of `last-chart` in the versions `crisp` and `last`, read by Sonnet 5.6.

Pass marks. "Range" is the middle 95% of 10,000 draws of whole pages.

- A. Opus 5.6, eye chart: `last` makes at least 40% fewer mistakes than `crisp`, range without 0.
- B. Opus 5.6, eye chart: `last` makes at least 20% fewer mistakes than `last-bw`, range without 0.
- C. Sonnet 5.6, eye chart: `last` makes at least 20% fewer mistakes than `crisp`, range without 0.
- D. Opus 5.6, commit hashes: fewer hashes with a mistake than the crisp letters of the same price, at
  both prices, range without 0.

If A or B fails, the idea is wrong and the project stops. If C or D fails, the first screen of the
README says so. `pillow` and `shrunk` have no mark: if one of them is as good as `last` (range with 0, or
less than 10% apart), the first screen says that nobody needs this program for the letters.

## Added after `last-chart` was read, and before the runs of this part

4. `last-room`, Opus 5.6: the 30 pages of `last-chart` with 50 pixels for a letter. `crisp-gap2` is what
   pxpipe really uses for Opus 5.6: its letters with two empty rows of pixels under each line, for about
   25% more tokens. `last-50` are our letters at the same price. The first plan had this comparison only
   for commit hashes. The main table needs it too, because it is the strongest form of the other side.

- E. `last-50` makes at least 20% fewer mistakes than `crisp-gap2`, range without 0. If E fails, the
  first screen of the README says so.

5. `curve`, Opus 5.6, no pass mark: the first six pages of `last-chart` in other sizes. Crisp letters with
   24, 35 and 60 pixels (X11 fonts, Spleen does not have these sizes) and soft letters with 28, 34 and
   60. Question: how many letters fit into one image token at the same share of mistakes? (An earlier
   version of this plan, commit 3b5af29, had ten versions on new pages. No run was started with it.)

## The last test: results (545 of 546 runs count)

One run of `curve` does not count: the reader was stopped before it wrote anything (`crisp-4x6`, page 2). Its
recording holds only its own words about that.

| Mark | Compared | Result | |
|---|---|---|---|
| A | `last-chart`, Opus: `last` against `crisp` | <!-- change: last-chart opus last crisp --> 66% fewer [63, 68] | passed |
| B | `last-chart`, Opus: `last` against `last-bw` | <!-- change: last-chart opus last last-bw --> 70% fewer [68, 73] | passed |
| C | `last-sonnet`: `last` against `crisp` | <!-- change: last-sonnet sonnet last crisp --> 57% fewer [47, 65] | passed |
| D | `last-log`, Opus, 40 pixels, hashes with a mistake: `last` against `crisp` | <!-- change: last-log opus last crisp --> 25% fewer [19, 31] | passed |
| D | `last-log`, Opus, 50 pixels, hashes with a mistake: `last-50` against `crisp-gap2` | <!-- change: last-log opus last-50 crisp-gap2 --> 26% fewer [16, 35] | passed |
| E | `last-room`, Opus: `last-50` against `crisp-gap2` | <!-- change: last-room opus last-50 crisp-gap2 --> 77% fewer [75, 79] | passed |

- `shrunk` is more than 10% behind: `last` makes <!-- change: last-chart opus last shrunk --> 14% fewer [6, 21]
  mistakes, so the rule above does not ask for a note on the first screen. The README says it in its first list
  anyway.
- One claim in the plan was not exact: "at the same price" in part 4. Both pages have the same area (103,044
  and 103,206 pixels). But they have other shapes, and the price counts whole squares of 28 x 28 pixels: 140
  tokens for `crisp-gap2`, 144 for `last-50`. The README says so. In `last-log` both cost 1,456.
- The curve, share of misread letters on the first six pages (five for 24 pixels):

| pixels for a letter | 24 | 28 | 34 or 35 | 40 | 50 | 60 |
|---|---|---|---|---|---|---|
| soft | | 32.3% | 13.0% | 9.9% | 2.5% | 0.8% |
| crisp | 70.0% | | 39.4% | 29.1% | 11.6% | 3.9% |

## The grader was changed after these runs

The first grader matched rows first, and then the letters in each pair of rows. An attack on this project
showed that this is wrong for answers with other line breaks: five of the 60 readers of `last-sonnet` wrote the
whole page on one line or put more groups in a row, and up to 97% of their letters counted as misread. Now the
whole page is compared as one string. Also new: an answer without a code block is no transcription and does not count (every
task asks for a code block). No mark changes. For Opus the shares moved by at most 0.3 points, with one exception:
the smallest crisp letters of the curve.

| | old grader | new grader |
|---|---|---|
| `last-sonnet`, `crisp` | 36.3% [29.7, 44.7] | 30.1% [27.5, 34.9] |
| `last-sonnet`, `last` | 15.4% [11.9, 21.3] | 13.0% [11.8, 15.0] |
| C | 58% fewer [39, 69] | 57% fewer [47, 65] |
| `last-chart`, all five versions | | at most 0.3 points lower |
| `first`, Haiku: Spleen, X11, soft, black and white | 82.7%, 84.8%, 74.2%, 85.2% | 79.1%, 81.4%, 68.6%, 82.3% |
| `last-room`, both versions | | no change |
| `curve`, crisp, 24 pixels | 71.3%, and 75.9% with the reader that was stopped | <!-- curve opus crisp-4x6 --> 70.0% |

Letters that a reader left out count as misread. Letters that it added do not count: on average
<!-- added: last-room opus last-50 --> 0.2% to <!-- added: last-chart opus last-bw --> 4.2% for a version in the tests
with 30 pages, more with crisp letters. The most in any version of the later tests:
<!-- added: curve opus crisp-4x6 --> 7.2%. In the first check Haiku 5.5 added up to
<!-- added: first haiku first-spleen --> 15.9%. A space inside a copied hash is ignored. That decided one hash of
`last-log` (Sonnet, `last-50`).

A few answers stopped early, and all of them count:

| test | version | page | rows written | misread |
|---|---|---|---|---|
| `last-chart` | `last-bw` | 17 | 28 of 36 | 43.7% |
| `last-chart` | `pillow` | 29 | 30 of 36 | 28.9% |
| `last-sonnet` | `last` | 21 | 25 of 36 | 39.4% |
| `last-sonnet` | `crisp` | 24 | 1 of 36 | 97.2% |
| `last-effort` | `crisp-gap2` | 21 | 18 of 36 | 55.0% |

In the first check 7 of the 21 answers of Haiku 5.5 hold less than nine tenths of the letters. The shortest has 113
of 1,200. They count too.

## Other rules that were changed after runs had been seen

- A run may list its own folder. (Before: only the Read tool.) This keeps 18 runs of `first` (Haiku) and 6 of `try-log`.
- The picture that reached the model must be exactly the page of this run. No run was dropped by this.
- An answer without a code block does not count. This drops three runs that were stopped: one of `curve`, and two
  of `tune1` that were repeated.

In the last test and in the test with high effort all runs that count used only the Read tool. So these changes
touch no pass mark. They touch the numbers of Haiku 5.5, of `try-log`, and of the smallest crisp letters of the curve.

## Added after the first attacks on this project, and before the runs of this part

All readers so far had low effort. pxpipe reports that Opus 5.6 copied 15 of 15 strings of 12 characters from
its letters with two empty rows. Its reader ran through the API with the default reasoning. So perhaps a reader
that thinks longer does not need soft letters.

6. `last-effort`, Opus 5.6 with high effort: the 60 pages of `last-room` again.
7. `last-effort-log`, Opus 5.6 with high effort: the 60 pages of `last-log` with 50 pixels for a letter.

- F. `last-effort`: `last-50` makes at least 20% fewer mistakes than `crisp-gap2`, range without 0.
- G. `last-effort-log`: `last-50` has fewer hashes with a mistake than `crisp-gap2`, range without 0.

If F or G fails, the first screen of the README says that the gain was shown for low effort only.

## The readers with high effort: results (120 of 120 runs count)

| Mark | Compared | Result | |
|---|---|---|---|
| F | `last-effort`: `last-50` against `crisp-gap2` | <!-- change: last-effort opus last-50 crisp-gap2 --> 80% fewer [75, 85] | passed |
| G | `last-effort-log`, hashes with a mistake: `last-50` against `crisp-gap2` | <!-- change: last-effort-log opus last-50 crisp-gap2 --> 27% fewer [16, 38] | passed |

| | low effort | high effort |
|---|---|---|
| letters misread, `crisp-gap2` | <!-- last-room opus crisp-gap2 --> 10.4% [10.0, 10.9] | <!-- last-effort opus crisp-gap2 --> 11.6% [9.7, 14.9] |
| letters misread, `last-50` | <!-- last-room opus last-50 --> 2.4% [2.2, 2.6] | <!-- last-effort opus last-50 --> 2.3% [2.1, 2.5] |
| hashes with a mistake, `crisp-gap2` | <!-- last-log opus crisp-gap2 --> 67.7% [62.3, 72.7] | <!-- last-effort-log opus crisp-gap2 --> 67.3% [62.3, 72.0] |
| hashes with a mistake, `last-50` | <!-- last-log opus last-50 --> 50.0% [44.7, 55.3] | <!-- last-effort-log opus last-50 --> 49.0% [42.7, 55.7] |
| tokens for thinking, letters (median) | 0 | 47 |
| tokens for thinking, hashes (median) | 2,072 | 2,872 |

- One crisp answer of `last-effort` stopped after half of its page (see the table above). Without this page it is
  10.1% against 2.3%, 77% fewer mistakes [75, 79], the same as with low effort.
- The model decides itself how long it thinks. On the pages with letters it hardly did, even with high effort. So
  this test does not say what long thinking would change there. On the log pages it did think, and the gain stayed.
  The test does not explain why pxpipe's reader copied 15 of 15 strings. In
  our recordings the first 12 characters are right in 158 of 300 hashes with `crisp-gap2` and in 225 of 300 with
  `last-50` (high effort).
