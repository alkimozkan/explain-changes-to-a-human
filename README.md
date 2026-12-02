# explain-changes-to-a-human

A Claude Code skill that turns your uncommitted git changes — or a branch or pull request — into
**one plain-language page for anyone who did not write the change**: a developer reviewing it, a
teammate catching up, you before you commit an AI agent's work — and just as well a manager, a
tester or an auditor who does not read code. The explanation level sets the depth for the reader.

**It makes AI-generated code easy to review.** When an agent has changed a dozen files, reading the
raw diff is slow and it is easy to wave things through. The code guide walks you through every
changed function in a sensible reading order and tells you what each important line does and why,
so you can judge the change instead of reverse-engineering it from the raw diff — and nothing is
left out.

Every changed function is shown as a `+`/`−` listing with numbered callouts, and every callout has
a note saying what the line does and *why*. Around the code the page adds a glossary, a
big-picture flow, step-by-step scenarios, known limits and the verification status. A bundled
checker proves that **every changed code line is on the page** — nothing is quietly summarised
away.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/overview-dark.png">
  <img src="docs/images/overview-light.png" alt="Top of a code guide: contents rail, title, summary, notation legend and the 'Why this change?' section">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/listing-dark.png">
  <img src="docs/images/listing-light.png" alt="A changed function as a listing with numbered callouts and one note per callout">
</picture>

**See the example pages live:** the same invented change at three levels —
[`low`](https://alkimozkan.github.io/explain-changes-to-a-human/reference-low.html) ·
[`medium`](https://alkimozkan.github.io/explain-changes-to-a-human/reference-medium.html) ·
[`high`](https://alkimozkan.github.io/explain-changes-to-a-human/reference-high.html)
(sources in [`skills/explain-changes/assets/`](skills/explain-changes/assets/)).

## What makes it different

- **Complete by construction.** `check_page.py` compares the page with the diff, file by file, and
  fails if a changed code line is missing, a callout has no note, or the layout would scroll
  sideways. Comments, docstrings, whitespace-only changes and pure renames are recognised and not
  demanded; deleted, binary, generated and vendored files are listed so the page can summarise
  them in a table.
- **Helps you review; you keep the verdict.** The page explains what the change does and why, in
  the reader's terms, and carries no findings or suggestions of its own — so the same page can go
  to a manager. Likely bugs the agent notices while reading are reported to you in the chat.
- **Three explanation levels.** `low` for people who read code and want the gist fast, `medium`
  (default) for readers new to this code, its domain or its language, `high` for readers with no
  programming background (basic terms, worked examples with real values).
- **Any language, any spoken language.** The checker knows the comment syntax of ~90 file
  extensions (C family, Python, shell, Ruby, Lua, SQL, …). The page is written in the language you
  ask in; fixed texts exist in English and Turkish and are easy to add.
- **One self-contained HTML file.** Light and dark theme, phone-friendly, clickable function names
  that jump to their explanation with a "Back" button — no server, no build step.

## A tour of a code guide

All screenshots come from the [`medium` example page](https://alkimozkan.github.io/explain-changes-to-a-human/reference-medium.html)
unless noted; they follow your light or dark theme.

**The big picture.** Who decides, who acts and what crosses between them, with the new pieces
highlighted and the failure path in its own colour — plus a timeline where one helps. It ends with
the reading order of the file sections.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/picture-dark.png">
  <img src="docs/images/picture-light.png" alt="The big picture: two lanes (exporter, accounting service) joined by a bridge, a timeline of four attempts ending in the outbox, and the reading order">
</picture>

**Click a function name, jump to its explanation.** In the local HTML mode every explained function
is a link. A "Back" box remembers where you came from — here the reader clicked `send_with_retry`
inside `export_daily`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/xref-dark.png">
  <img src="docs/images/xref-light.png" alt="After clicking a function name the page has jumped to its explanation; a 'Back' box in the corner names the section the reader came from">
</picture>

**Scenarios.** Which functions run, in which order, for the normal path and for each case the
change exists for.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/scenarios-dark.png">
  <img src="docs/images/scenarios-light.png" alt="Three scenarios as numbered steps naming the functions in execution order">
</picture>

**Known limits and verification status.** What the change does not cover, and which tests and
checks were run — only results that were actually seen or recorded.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/status-dark.png">
  <img src="docs/images/status-light.png" alt="Known limits as notes and verification status as cards: done items and one open item">
</picture>

**Same function, two levels.** `low` keeps to the lines that are the change; `high` explains every
condition with worked examples for readers who do not program.

`low` — two callouts, one line each:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/level-low-dark.png">
  <img src="docs/images/level-low-light.png" alt="send_with_retry at level low: two callouts with one-line notes">
</picture>

`high` — ten callouts, with the values worked through:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/level-high-dark.png">
  <img src="docs/images/level-high-light.png" alt="send_with_retry at level high: ten callouts with longer notes and worked examples">
</picture>

## Install

As a plugin (Claude Code):

```text
/plugin marketplace add alkimozkan/explain-changes-to-a-human
/plugin install explain-changes-to-a-human@explain-changes-to-a-human
```

Or copy the skill folder by hand:

```bash
cp -r skills/explain-changes ~/.claude/skills/
```

Requirements: git and Python 3.10+ (standard library only).

## Use

Ask in your own words, in the repository you are working in:

```text
Explain my uncommitted changes as an HTML page.
Write a brief code guide for this branch against main.
/explain-changes high
```

The skill collects the changes (`check_page.py --list`), reads the changed functions and their
callers, writes the page from `assets/template.html`, runs the checks until they pass, and opens
the file (HTML mode) or publishes it as a private Artifact where that tool exists.

For a branch or pull request it compares with the merge-base:
`--base "$(git merge-base origin/main HEAD)"`. Changes above ~1500 code lines are split into
several pages by directory.

## The checker on its own

```bash
python3 skills/explain-changes/scripts/check_page.py --list                 # what a page must cover
python3 skills/explain-changes/scripts/check_page.py page.html --xref       # check a page
python3 skills/explain-changes/scripts/check_page.py page.html --json       # missing lines per file
```

Options: `--base REV`, `--ext EXT`, `--only GLOB`, `--exclude GLOB`, `--include-generated`.
Exit codes: 0 OK, 1 problems, 2 usage error, 3 unresolved merge conflict.

## Privacy

- In HTML mode the page stays on your machine. In Artifact mode it is published privately and
  shared only if you share it.
- The page loads three fonts from Google Fonts. Delete the three marked lines in the page head for
  a page that makes no third-party request; it then uses system fonts.
- Secrets in changed lines are shown as `•••`; the checker accepts the redacted line.

## Development

```bash
cd skills/explain-changes
python3 -m unittest discover -s tests
```

The tests build throwaway git repositories and run the scripts as a user would, including a check
that the three example pages pass their own checks against the fixture project in
`tests/fixtures/reference-example`.

## License

MIT — see [LICENSE](LICENSE). The fonts loaded by the pages (Bricolage Grotesque, Source Sans 3,
JetBrains Mono) are under the SIL Open Font License.

---

Not affiliated with or endorsed by Anthropic. Claude and Claude Code are trademarks of Anthropic.
