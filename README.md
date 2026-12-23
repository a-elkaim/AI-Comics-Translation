# AI-Comics-Translation

You own a comic in two editions: a complete one in English, and an incomplete one in your language. This guide and its tools help an AI agent (Claude Code, Codex, Gemini CLI...) build a **hybrid**: the complete book, with every page in your language.

1. **Compare** the two editions by their artwork, and match the pages.
2. **Swap in** every page that exists in your language, without recompressing it.
3. **Translate** the pages that exist only in English, using your own books as the reference for names and style.
4. **Letter** them in a font close to the original.
5. **List** every page that was not replaced, and why.

![Pages translated by the tools: original on the left, French on the right](docs/demo.jpg)

*Made-up demo pages: original, then translation.*

## Use it with an AI agent

The agent must be able to **run commands** and **look at images**.

```
git clone https://github.com/a-elkaim/AI-Comics-Translation
```

Put your files in two folders inside it, `English/` and `French/`, as `.cbz` or `.cbr`. Then open the agent in that folder and say:

> Read AGENTS.md and follow it. My complete edition is in English/, my French edition is in French/. Start with the comparison and show me the result before translating anything.

**[AGENTS.md](AGENTS.md) contains every step.** You can also follow it by hand.

## What you need

- Python 3.12. Tested on Windows 11; Linux and macOS should work but were not tested (`bsdtar` is needed there for `.cbr` files).
- About 2.5 times the size of your comics in free disk space.
- To translate pages: [comic-translate](https://github.com/ogkalu2/comic-translate), which finds the balloons, reads them and erases the text. It runs on your computer. Its machine translation is **not** used: the agent translates, with your books as the reference.

## Try it without any comic

This creates a small made-up comic in two languages and runs every step on it:

```
pip install -r requirements.txt
python tests/run_demo.py ../AI-Comics-Translation-demo
```

For the full test, with translation, first do step 5 of [AGENTS.md](AGENTS.md), then add the path of the comic-translate Python at the end of the command.

## What is not included

No comic page, no text taken from the books, and no font. The `.gitignore` file keeps them out of your copy too. Use the tools on comics you own, and check the law in your country before sharing the result.

The code is under the [MIT licence](LICENSE). comic-translate and the fonts have their own licences.
