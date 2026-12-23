# Instructions for the agent

Goal: turn a complete comic in a **source** language into a hybrid where every page is in the user's **target** language. Examples use English and French; any pair works if comic-translate can read both languages.

**Contents:** [Rules](#rules) · [0 Setup](#0-set-up) · [1 Compare](#1-compare-the-two-editions) · [2 First hybrid](#2-build-a-first-hybrid) · [3 Missing pages](#3-look-for-an-official-version-of-the-missing-pages) · [4 Ask](#4-agree-with-the-user) · [5 comic-translate](#5-install-comic-translate) · [6 Translate](#6-translate) · [7 Fonts](#7-match-the-fonts) · [8 Letter](#8-clean-letter-and-check) · [9 Finish](#9-save-rebuild-and-verify) · [Pitfalls](#pitfalls) · [Checklist](#final-checklist)

## Rules

1. **Never modify the user's comics.** The tools only read them.
2. **Official wording first.** Look for a real page in the target language, then for official wording, and translate only when neither exists.
3. **Learn before translating.** Names, terms, tone and the choice between *tu* and *vous* must follow the user's own books.
4. **You translate, not a machine translation service.** Look at the page: who speaks, to whom, and what the picture shows.
5. **Look at every page you make**, at full size, next to the original. The automatic checks do not see a bad sentence or an ugly line break.
6. **Keep track.** Every page left in the source language is listed with a reason. Tell the user what is official, what you translated, and what you left.
7. **Keep it private.** Do not send pages to outside services, and never commit comics, their text or fonts.
8. Work on a few pages first, show them to the user, then do the rest.

## 0. Set up

All commands run from the **project folder**, which holds the comics. The simplest is this repository itself: its `.gitignore` keeps comics out of git.

```
English/        the complete edition, one file per book (.cbz or .cbr)
French/         the edition in the target language
config.json     your settings
```

```bash
pip install -r requirements.txt
cp config.example.json config.json
python tools/get_fonts.py          # free fonts, into Translation/fonts/
```

If the folders have other names, or for other languages, edit `source` and `target` in `config.json`. `tag` is used in file names; `iso` is the two-letter language code. With `"iso": "fr"`, non-breaking spaces are added before `? ! : ;`.

**Page ids.** A page is called `b<book>_<page>`: book number from 1, in alphabetical order, then the page number written in the file name, on 4 digits. Example: `b1_0042`. That number is not always the position in the book.

## 1. Compare the two editions

```bash
python tools/compare_comics.py --left English --right French
```

Pages are matched by their **artwork**, so the language does not matter. Open `comparison_report/report.html` and look at:

- **Only in English:** the candidates for translation.
- **Same art, reframed:** often covers, printed with a frame or combined.
- **Least similar:** check a few, to be sure that the matches are right.

If a match is wrong, write the right one in `corrections.json` and run the comparison again:

```json
[{"left_book": "English book", "left_page": "5", "right_book": "French book", "right_page": "7"}]
```

## 2. Build a first hybrid

```bash
python tools/make_hybrid.py
python tools/verify.py
```

This writes the books and four lists in `Hybrid/`. The important one is `pages_not_replaced.csv`.

Settings in `config.json`:

| Setting | Use |
|---|---|
| `keep_covers` | keep the first page of each book in the source edition |
| `keep_source` | pages to keep on purpose, such as a cover gallery: `{"book": 1, "from": 200, "to": 240, "reason": "Cover gallery"}` |
| `reasons` | same form, only to explain why a page has no version |
| `replace` | force one page: `{"id": "b1_0012", "book": "French book", "page": "8"}` |
| `supplements` | a story found in another publication (see step 3) |
| `main_target_books` | pattern of the target file names used for matching, if some must be left out |

**Ask the user about covers.** A French cover often has a logo, a frame or a crop that the original does not have.

## 3. Look for an official version of the missing pages

Do this **before** translating. For each run of missing pages:

1. **Search the target edition again.** Pages with almost no drawing (title cards, white pages) are easily missed. Look at the first pages of each chapter in the French books. If you find one, add it to `replace`.
2. **Identify the story**: series, issue number, title. Tell the user which issues have no counterpart.
3. **Search the web** for where that issue was published in the target language: other volumes, magazines, special editions. Comic databases list the contents of each publication.
4. If the user obtains it, put the file in the target folder and declare it:

```json
{"file": "Magazine_2.cbz", "book": 1, "first": 120, "pages": [[30, 52]]}
```

This means: pages 30 to 52 of the magazine replace the pages starting at number 120 of book 1. **Check the first and last page by eye**, and leave out advertisements by using several ranges.

5. For titles, check the **contents pages** of the user's own books: they are often more complete than any website.

## 4. Agree with the user

Show the list of what is left, sorted by kind, with your proposal:

| Kind | Usual choice |
|---|---|
| Story and recap pages | translate |
| Title cards, character lists | translate if the user wants, official titles first |
| Title that is the same in both languages | leave |
| Credits, legal text, logos, blank pages | leave |
| Covers, sketches | leave |

## 5. Install comic-translate

It needs its own Python environment, **outside the project folder**. The tools call its code directly, so use this exact version:

```bash
git clone https://github.com/ogkalu2/comic-translate ../ct/repo
git -C ../ct/repo checkout bafc1af7664b0466cd95f6176b4097853ef84382
python3.12 -m venv ../ct/venv                  # Windows: py -3.12 -m venv ../ct/venv
../ct/venv/Scripts/python -m pip install -r requirements-comic-translate.txt
```

On Linux and macOS, the program is `../ct/venv/bin/python`. Then, in every new shell:

```bash
export COMIC_TRANSLATE="$PWD/../ct/repo"       # Git Bash on Windows: use C:/... , not /c/...
V=../ct/venv/Scripts/python
```

Models are downloaded the first time they are used. Commands below that start with `$V` need this environment; the others use the normal Python.

## 6. Translate

**6.1 Make the reference.** This reads all the text of the target edition. It takes a few seconds per page, can be stopped and started again, and several parts can run at the same time:

```bash
$V -X utf8 tools/read_reference.py             # everything
$V -X utf8 tools/read_reference.py 0 4         # or: part 0 of 4, with 1, 2 and 3 in parallel
```

Then search it. Case and accents are ignored:

```bash
python -X utf8 tools/search_reference.py "lighthouse" "gardien du phare"
python -X utf8 tools/search_reference.py --page 01:20
```

**6.2 Learn the vocabulary.** Before the first page, build a list of names and recurring terms by searching for each of them. Do not trust your memory: names change between publishers and periods. Also note who says *tu* and *vous* to whom, and how the books write shouts, thoughts and quotes.

**6.3 Read the pages.**

```bash
python tools/extract.py b1_0042 b1_0043        # or: --missing
$V -X utf8 tools/read_text.py b1_0042 b1_0043
```

`read_text.py` numbers the text blocks and writes them in `Translation/blocks/`. **Open the image too.** The reading makes mistakes, misses signs and sound effects, and does not say who speaks.

**6.4 Write the translation**, one file per page, `Translation/text/b1_0042.json`:

```json
{
  "font": "dialogue",
  "blocks": {
    "0": "OÙ EST PASSÉ TOUT LE MONDE ?",
    "1": "NE TOUCHE PAS À *CETTE* LAMPE !"
  }
}
```

`*...*` is bold. Leave out the blocks that must stay as they are. Titles, signs and boxes: see [docs/text-format.md](docs/text-format.md).

Writing rules:

- Translate meaning, tone and jokes. A pun needs a pun, an accent needs an accent.
- Capitals keep their accents (É, À, Ç, Œ).
- French is often longer than English. **Shorten the sentence before accepting smaller letters.**
- Keep names consistent with the reference, even if you prefer another translation.
- Read all the lines of a scene in a row once finished. They must sound like a conversation.

## 7. Match the fonts

Find a font close to the original lettering. Do this once for each lettering style, not for each page.

```bash
python tools/match_font.py b1_0042 1 "DON'T TOUCH|THAT LAMP!" Translation/fonts/*.ttf
```

Type the text exactly as printed, with `|` between lines. Choose a block with several clear words. The tool prints a score and a width factor, and draws the best candidates under the original in `Translation/work/fonts.png`. **Decide by eye**: look at the shapes of G, R, S, M and Y, and at the slant.

To adjust width, weight or slant, make a copy of the font:

```bash
$V tools/make_font.py Translation/fonts/PlaypenSans.ttf Translation/fonts/recap.ttf --width 0.77 --weight 560
```

Declare it in `config.json` and use its name in the text files:

```json
"fonts": {"recap": {"regular": "Translation/fonts/recap.ttf", "bold": "Translation/fonts/recap-bold.ttf"}}
```

- `axes` sets a variable font, `width` stretches titles. For balloons, use `make_font.py` instead of `width`.
- `fallback` is used when a font lacks a character, and the tool says so. If the user has a favourite comic font, put it there.
- Many comic fonts have no accents. `tools/add_accents.py` builds them for WhizBang and is a starting point for others.
- Respect the licences. Fonts marked "personal use" must not be shared, not even modified.

## 8. Clean, letter and check

```bash
$V -X utf8 tools/clean.py b1_0042
$V -X utf8 tools/letter.py b1_0042
python tools/check_page.py b1_0042
python tools/sheet.py look.jpg 1000 2 Translation/work/src/b1_0042.jpg Translation/work/out/b1_0042.png
```

- `letter.py` measures the height of the original letters and prints the size of each block compared with it. **`SHORTEN` means the text had to be made small, `NOFIT` that it was not written at all.** Shorten the sentence and run it again.
- `check_page.py` lists any change outside the text areas.
- Then look at `look.jpg`. Check for leftover English, letters touching the balloon, lonely words on a line, wrong colours, and text in the wrong balloon.

After changing only the text, run `letter.py` again. `clean.py` is needed again only if you add a block.

## 9. Save, rebuild and verify

```bash
python tools/export.py b1_0042 b1_0043         # into Translation/pages/, and Translation/script.csv
python tools/make_hybrid.py                    # picks up Translation/pages/ by itself
python tools/verify.py                         # must say: Everything matches
```

For the user to review the pages, with a slider between original and translation:

```bash
python tools/make_viewer.py
python tools/serve_viewer.py                   # http://127.0.0.1:8771, keeps running
```

To open it from a phone on the same network, give the computer's local address: `serve_viewer.py 192.168.1.20`. Ask the user first, since anyone on that network can then open it.

**Report to the user:** pages from real books, pages translated, pages left and why, which titles are official, and where you are unsure about a translation.

## Pitfalls

- **Page numbers.** Some files start at 0, others at 1, and a double page may be called `012-013`. Always use the ids given by the tools and confirm on the image.
- **The same issue may be printed in two books.** Translate it once, then make both pages. The backgrounds can differ slightly, so do not copy the image.
- **Block numbers belong to one version of comic-translate.** `clean.py` stops if they changed.
- **Sound effects** drawn in the art are usually left as they are. Ask the user.
- **Accents crash printing** in a Windows terminal: use `python -X utf8`.
- **`.cbr` files:** the `tar` of Git Bash cannot open them. The tools use Windows' own, or `bsdtar`.
- **Compress once.** Work in PNG; only `export.py` writes JPEG.
- **Do not overload the computer.** Reading pages uses the processor for a long time: two to four parts at once are enough. Set `CT_THREADS` to use fewer or more threads.

## Final checklist

- [ ] Official versions searched, in the files and online
- [ ] Names and terms checked in the reference
- [ ] No `NOFIT`, no `SHORTEN`, no unexpected fallback font
- [ ] Every page looked at in full size, next to the original
- [ ] `verify.py` says that everything matches
- [ ] `Hybrid/pages_not_replaced.csv` has a true reason for every page
- [ ] The user knows what is official, what is translated and what is left
