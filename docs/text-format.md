# Translation files

One file per page: `Translation/text/<page id>.json`. All positions are pixels of the original page, from the top left corner. Colours are `[red, green, blue]`.

```json
{
  "font": "dialogue",
  "letter_height": 22,
  "note": "free text, copied to script.csv",
  "blocks": {},
  "clean": [],
  "boxes": [],
  "signs": []
}
```

Every part is optional. Without `letter_height`, the height of the original capitals is measured.

## `blocks`: balloons and captions

Key: the block number given by `read_text.py`. Value: the translation.

```json
"blocks": {
  "0": "LE PHARE EST *ÉTEINT* DEPUIS TROIS JOURS.",
  "1": {"text": "PRÉCÉDEMMENT", "font": "title", "bold": true}
}
```

- **Text:** wrapped inside the real shape of the balloon, in the colour of the original letters.
- **Object:** for a heading. The text is fitted as a whole into the area of the block. It accepts the same options as a box.

## `boxes`: titles and text on the art

```json
"boxes": [
  {"text": "LE DERNIER\nPHARE", "original": "THE LAST LIGHTHOUSE",
   "box": [180, 1215, 1220, 1360], "erase": [140, 1170, 1260, 1420], "font": "title"}
]
```

| Option | Meaning |
|---|---|
| `box` | left, top, right, bottom: the text is made as large as possible inside it |
| `erase` | area to fill with the background colour first; `true` = the box itself. **Only for a flat background** |
| `color` | text colour; measured on the page if missing |
| `outline`, `outline_width` | colour and width of an outline |
| `align` | `"left"`, otherwise centred |
| `line_spacing` | 1.45 by default, compared with the font size |
| `bold`, `font`, `shadow` | style |

If the title is drawn **over the art**, do not use `erase`. Put its block number in `clean`, so that comic-translate rebuilds the art behind it, then add the box.

`\n` starts a new line. A box has no automatic wrapping.

## `signs`: text seen at an angle

```json
"signs": [
  {"erase": [[[610, 650], [960, 690], [955, 800], [605, 760]]], "threshold": 60,
   "texts": [{"text": "ARRIVÉE", "corners": [[630, 670], [940, 705], [936, 780], [626, 745]]}],
   "font": "title", "color": [225, 225, 225]}
]
```

- `erase`: areas where **bright letters on a dark, flat sign** are removed. `threshold` is the brightness from which a pixel counts as a letter.
- `fill`: areas painted with `fill_color` (black by default), for a sign of a single colour.
- `corners`: top left, top right, bottom right, bottom left. The text is drawn in perspective.

To find the corners, crop and enlarge the sign, then convert the positions back to the full page.
