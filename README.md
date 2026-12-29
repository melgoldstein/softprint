# softprint

**Claude reads tiny text better when it looks blurry to you.**

Some tools save tokens by sending long text to an AI model as a picture, in letters about 5 pixels wide and
8 pixels high. They draw these letters crisp: every pixel is black or white. softprint draws them with soft
grey edges. The text is the same, and so is the number of pixels, which decides the price. But the model
misreads far fewer letters:

| Read by Claude Opus 5.6 | crisp letters, from the tool [pxpipe](https://github.com/teamchong/pxpipe) | soft letters, from softprint |
|---|---|---|
| random letters, 50 pixels for each (pxpipe's own setting) | <!-- last-room opus crisp-gap2 --> 10.4% misread | <!-- last-room opus last-50 --> **2.4% misread** |
| random letters, 40 pixels for each (cheaper) | <!-- last-chart opus crisp --> 29.2% misread | <!-- last-chart opus last --> **10.0% misread** |
| commit hashes copied from real logs, 50 pixels | <!-- exact: last-log opus crisp-gap2 --> 97 of 300 without a mistake | <!-- exact: last-log opus last-50 --> **150 of 300 without a mistake** |

![Two pages with the same letters, one crisp and one soft. Below every enlarged letter stands what Claude wrote. The crisp page has three times as many red marks.](docs/demo.png)

See what Claude misread on the first three pages, letter by letter. One command, no account, about ten seconds.
It writes one page and opens it in your browser ([uv](https://docs.astral.sh/uv/getting-started/installation/) must be installed):

```
git clone https://github.com/melgoldstein/softprint
cd softprint
uv run softprint demo
```

"50 pixels for each" is the whole box of a letter with its white space, for example 5 wide and 10 high.

**The biggest limit:** soft letters are better, not safe. Even at the larger size, half of the commit hashes have
a mistake. Do not use pictures this small where every letter counts.

## What we measured

### What makes the difference

The same 30 pages, 1,620 random letters and digits on each, read by Opus 5.6. Every version has 40 pixels for a
letter and costs the same.

| How the letters are drawn | misread | 95% range | grey pixels |
|---|---|---|---|
| **soft: softprint** | <!-- last-chart opus last --> 10.0% | 9.4 to 10.6 | <!-- grey: last --> 80% |
| the same font, drawn 8 times larger and then shrunk | <!-- last-chart opus shrunk --> 11.6% | 10.7 to 12.5 | <!-- grey: shrunk --> 81% |
| the same font in the normal way, with the library Pillow | <!-- last-chart opus pillow --> 19.0% | 17.5 to 20.5 | <!-- grey: pillow --> 55% |
| crisp: pxpipe's letters | <!-- last-chart opus crisp --> 29.2% | 28.0 to 30.5 | <!-- grey: crisp --> 0% |
| the letters of softprint, only black and white | <!-- last-chart opus last-bw --> 33.8% | 31.8 to 35.9 | <!-- grey: last-bw --> 0% |

"Grey pixels": how many of the pixels with ink (more than 2%) are clearly grey (10 to 90% ink).

- **It is not the font, it is the grey.** The same letters without grey are misread more than three times as
  often.
- **Sharper is worse.** The normal way to draw a font moves its strokes onto whole pixels ("hinting"). Then
  fewer pixels are clearly grey, and Claude misreads almost twice as many letters.
- **Grey must be true.** Blur makes crisp letters just as grey (<!-- grey: crisp-blur6 --> 84%), but adds nothing
  about their shape. On the pages for tuning, the best of three strengths made only
  <!-- change: tune1 opus crisp-blur6 crisp --> 18% fewer mistakes (range 6 to 27).
- **You can have most of the gain without this program.** Draw the text eight times larger with a normal
  font, then shrink the picture. softprint is a little better than that, with
  <!-- change: last-chart opus last shrunk --> 14% fewer mistakes (range 6 to 21), and needs only numpy.
- **Sonnet 5.6 agrees.** On the same pages it misread <!-- last-sonnet sonnet crisp --> 30.1% of the crisp
  letters and <!-- last-sonnet sonnet last --> 13.0% of the soft ones:
  <!-- change: last-sonnet sonnet last crisp --> 57% fewer (range 47 to 65). Two of its 60 answers stopped
  early, one of each kind. pxpipe gives Sonnet 5.6 more room as well, see below. At that setting we tested Sonnet
  only with commit hashes, not with random letters.

### Against pxpipe's own setting

For Opus 5.6 and Sonnet 5.6 pxpipe leaves two empty rows of pixels under every line: 50 pixels for a letter
instead of 40. We gave the soft letters the same room and showed the 30 pages to Opus again. The soft letters had
<!-- change: last-room opus last-50 crisp-gap2 --> 77% fewer mistakes (range 75 to 79). On these small pages the
soft picture costs <!-- tokens: last-room last-50 --> 144 tokens and the crisp one
<!-- tokens: last-room crisp-gap2 --> 140, because the price counts whole squares of 28 x 28 pixels. Both have
103,000 pixels, and a full page costs 1,456 tokens with both.

pxpipe itself [reports](https://github.com/teamchong/pxpipe#the-honest-part) better reading at this setting:
Opus 5.6 copied 15 of 15 strings of 12 characters. Its reader had the default reasoning of the API, ours had low
effort. So we repeated our test with high effort, and the gain stayed.
<!-- last-effort opus crisp-gap2 --> 11.6% of the crisp letters were misread and
<!-- last-effort opus last-50 --> 2.3% of the soft ones,
<!-- change: last-effort opus last-50 crisp-gap2 --> 80% fewer (range 75 to 85). One crisp answer stopped in the
middle of its page. Without this page it is 10.1% against 2.3%, or 77% fewer. The model decides itself how long it
thinks. On these pages it hardly did, even with high effort: half of the readers used fewer than 50 tokens for it.
So we do not know what long thinking would change here, or why pxpipe's reader did better. Its page and its
question were not the same as ours.

You can also take the gain as a lower price. Soft letters with 40 pixels are read about as well as pxpipe's
setting with 50: <!-- last-chart opus last --> 10.0% against <!-- last-room opus crisp-gap2 --> 10.4% misread.
So the same text needs a fifth fewer pixels.

![Two falling lines. With more pixels for a letter, fewer letters are misread. The line of the soft letters runs far below the line of the crisp ones: 13% against 39% at about 35 pixels, 0.8% against 3.9% at 60.](docs/curve.png)

The share of letters that Opus 5.6 misread, on six pages (five for 24 pixels). The scale is not even: each step up is
about three times more mistakes.
The soft line is one design in five sizes. The crisp line joins four pixel fonts, because each has only one size:
three from X11 (24, 35 and 60 pixels) and pxpipe's (40, and 50 with its two empty rows).

### Real text

Each of 30 pages shows about 200 entries from real commit logs. The reader had to copy ten commit hashes of 40
characters. Without a mistake, of 300:

| | Opus 5.6, crisp | Opus 5.6, soft | Sonnet 5.6, crisp | Sonnet 5.6, soft |
|---|---|---|---|---|
| 40 pixels for a letter, <!-- tokens: last-log last --> 1,176 tokens for a page | <!-- exact: last-log opus crisp --> 24 | <!-- exact: last-log opus last --> 92 | <!-- exact: last-log sonnet crisp --> 4 | <!-- exact: last-log sonnet last --> 36 |
| 50 pixels, <!-- tokens: last-log last-50 --> 1,456 tokens (pxpipe's setting) | <!-- exact: last-log opus crisp-gap2 --> 97 | <!-- exact: last-log opus last-50 --> 150 | <!-- exact: last-log sonnet crisp-gap2 --> 45 | <!-- exact: last-log sonnet last-50 --> 106 |

With high effort Opus 5.6 copied <!-- exact: last-effort-log opus crisp-gap2 --> 98 of the larger crisp hashes and
<!-- exact: last-effort-log opus last-50 --> 153 of the soft ones without a mistake, so this changed little. With
hashes the readers did think: about 2,900 tokens with high effort and 2,100 with low effort (median).

pxpipe itself also sends such exact strings as text next to the picture. That is the better way for hashes, with
any letters.

## Use it

```
uv run softprint draw README.md -o out
```

This turns a text file, here this README, into pictures of at most 1568 x 728 pixels: `out/README.md-01.png` and
so on. A full one holds 27,679 letters and costs 1,456 image tokens, 19 letters for one token ([how Claude counts
them](https://platform.claude.com/docs/en/build-with-claude/vision)). With `--area 50` every letter gets 50
pixels instead of 40: 15 letters for one token, and far fewer mistakes. What the font lacks, such as an emoji, is
written as its number: `<U+1F600>`. In Python:

```python
from pathlib import Path
from softprint import pages

for number, page in enumerate(pages(Path("README.md").read_text("utf-8")), 1):
    page.save(f"page-{number}.png")
    print(page.letters, "letters,", page.tokens, "tokens")
```

## How it works

A letter in a font file is a set of curves. For every pixel, softprint computes which part of its square lies
inside the curves, and paints it that grey. No rounding to whole pixels, no hinting. The program is small. The
interesting file is [coverage.py](softprint/coverage.py): it finds the areas with one formula, without loops and
without counting points.

| File | What it does |
|---|---|
| [outline.py](softprint/outline.py) | reads the curves out of a TrueType font |
| [coverage.py](softprint/coverage.py) | turns curves into exact grey pixels |
| [letters.py](softprint/letters.py) | fits a letter into its cell of 5 x 8 pixels, at fractions of a pixel |
| [page.py](softprint/page.py) | sets text on pages, counts tokens, writes PNG files |
| [score.py](softprint/score.py) | compares what the model wrote with the page, so that one skipped letter counts once |
| [stats.py](softprint/stats.py) | the ranges: whole pages are drawn again and again, never single letters |

## How we tested

- **Readers:** fresh subagents of Claude Code, model `claude-opus-5-6` or `claude-sonnet-5-6`, and in the first
  check also `claude-haiku-5-5`, on 29 December 2026. Low effort, only the two tests with `effort` in their name had
  high effort. They ran inside Claude Code, so its settings could not be fixed or fully seen. A reader got a folder with one picture and the task. We searched
  the complete record of every reader for the text of this project and found it in none.
- **What counts as misread:** a wrong letter, a small letter for a capital one, and a letter that was left out.
  Letters that a reader added do not count. In the tests with 30 pages there were
  <!-- added: last-room opus last-50 --> 0.2% to <!-- added: last-chart opus last-bw --> 4.2% of them on average,
  more with crisp letters, and at most <!-- added: curve opus crisp-4x6 --> 7.2% in the curve of sizes. A space
  inside a copied hash is ignored too. That decided one hash (Sonnet, soft, 50 pixels).
- **Pages:** the pages with random letters are small, about 280 x 300 pixels with 40 pixels for a letter, because a
  reader has to write all of their letters down. The log pages with 50 pixels for a letter are as large as a full
  page of pxpipe.
- **Rules first:** for every test after the very first check, the plan was committed before the runs. For the last
  test and the test with high effort it says which results would prove us wrong. Three things had no such mark: the
  curve of sizes, the hashes read by Sonnet, and the two versions drawn with Pillow. See
  [PLAN.md](experiments/PLAN.md), with every test, also the ones that brought nothing.
- **New pages last:** the letters were chosen on other pages. After that we made the random pages of the last
  test. Its log pages were set aside before, and nobody looked at them.
- **Repairs after the runs:** the first grader was unfair to answers with other line breaks. PLAN.md shows the
  numbers before and after. No result changed its side. It also lists the rules for which runs count that were
  changed after the first tests. They touch no pass mark, but two numbers in this text: the one of Haiku 5.5 (18 of
  its 21 runs count only because a reader may now list its own folder) and the smallest crisp letters of the curve
  (one reader that was stopped does not count).
- **Recordings:** `runs/` holds the task, the answer, the tool calls, the effort and the tokens of every reader. Folder paths were
  replaced by `<folder>`. Count any test again, for example with
  `uv run python experiments/stage.py grade last-chart`. The other names are `last-room`, `last-log`,
  `last-sonnet`, `last-effort`, `last-effort-log`, `curve`, and for the tests before them `first`, `tune1`,
  `try-log` and `tune2`.

## Limits

- Only Claude was tested, Opus 5.6 and Sonnet 5.6, on one day. Other models can behave differently.
- Haiku 5.5 was only in the first check. It cannot read letters of this size: it misread 69 to 82% in every version.
- Apart from the curve of sizes, only one soft font (Inconsolata) and one crisp font (Spleen, from pxpipe) went
  through the last test.
- Nobody can guess random letters from the sense. Normal words were not measured. The difference is probably
  smaller there.
- We did not measure whether pictures save money in the end. That depends on your text and your cache.
- Windows: all tests pass (`uv run pytest`). Linux: not tested yet.

## Closest work

- [pxpipe](https://github.com/teamchong/pxpipe) sends the context of coding agents as pictures. Its
  [notes](https://github.com/teamchong/pxpipe/blob/main/FINDINGS.md) say that mistakes go away with more
  pixels for a letter, not with another font. We see both. More pixels help. And at the same number of pixels, soft
  letters had <!-- fewer: last-sonnet sonnet last crisp --> 57% (Sonnet, without pxpipe's empty rows) to
  <!-- fewer: last-effort opus last-50 crisp-gap2 --> 80% (Opus) fewer misread random letters. Commit hashes with a
  mistake were <!-- fewer: last-log opus last crisp --> 25% to
  <!-- fewer: last-effort-log opus last-50 crisp-gap2 --> 27% fewer with Opus, and
  <!-- fewer: last-log sonnet last crisp --> 11% to <!-- fewer: last-log sonnet last-50 crisp-gap2 --> 24% fewer
  with Sonnet. pxpipe's code asks for soft edges (`aa: true`), but its sheet for this font has only black and white
  pixels in all 94 ASCII characters. So its pages are crisp.
- [snapcompact](https://github.com/can1357/oh-my-pi/tree/main/packages/snapcompact) has a
  [script](https://github.com/can1357/oh-my-pi/blob/main/packages/snapcompact/research/exp22_ttf6pt.py) that
  asks the same question for other models. We found no published result.
- [OmniGlyph](https://github.com/diegosouzapw/OmniGlyph/blob/main/docs/benchmarks/BENCHMARKS.md) reports the
  opposite: Claude Fable 5 copied 30 of 30 strings right from black and white letters, and 25 of 30 from grey
  ones. But already in the oldest public version, two days after that test, its black and white letters and its
  grey letters are the same, pixel for pixel, for all 94 ASCII characters. Check it, and the sheet of pxpipe, with
  [same_letters.py](experiments/same_letters.py).
- [Glyph](https://arxiv.org/abs/2510.17800) searched automatically for good fonts, sizes and resolutions.
  [FICO](https://aclanthology.org/2026.findings-acl.1758/) turned pages with larger letters (11 points) into
  black and white: 13 of 16 models then misread more (its table 3). [The Pixel
  Tax](https://arxiv.org/abs/2612.35654) measured how large letters must be for four open models. None of these
  papers tested Claude.

## Who made this

AI wrote the code, the tests and this text (Claude, in Claude Code). Mel Goldstein gave the task and the
rules. The code is under the MIT License. The fonts and the commit logs come from others: see
[NOTICE.md](NOTICE.md).
