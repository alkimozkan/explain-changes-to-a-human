---
name: explain-changes
description: Turn uncommitted git changes (or a branch / PR since a base commit), in any programming language, into one plain-language "code guide" page for anyone who did not write the change — developers reviewing it, teammates catching up, managers, testers, auditors — at a chosen explanation level. Every changed function is shown as a +/− listing with numbered callouts and notes, plus glossary, big picture, scenarios and verification status; a bundled checker proves every changed code line is on the page. Use when asked to explain, summarize or walk through uncommitted changes, a diff or a branch, or on /explain-changes.
---

# Explain uncommitted code changes (code guide)

Goal: one page — a **code guide** — that lets anyone who did not write the change understand what
the uncommitted source changes do, why, and how, function by function. The reader may be a
developer reviewing the change, a teammate catching up, the author checking an AI agent's work
before committing, or a manager, tester or auditor who does not read code. The explanation level
(Step 0) sets how much the page assumes: `low` for readers who read code, `medium` (default) for
readers new to this codebase, its domain or its language, `high` for readers with no programming
background.

**When to use:** "explain my uncommitted changes", "what did we change", "walk me through the
diff", "write a code guide", "explain this branch / PR to a reviewer", "make a page that explains
these changes to a manager / tester", or the same in the user's language (e.g. Turkish
"commitlenmemiş değişiklikleri anlat", "kod rehberi hazırla"), or `/explain-changes [level]
[base]` (installed from the `explain-changes-to-a-human` plugin:
`/explain-changes-to-a-human:explain-changes`).

Run the scripts with `python3` (on Windows usually `python`).

**Template and reference are binding.** Start every page as a copy of `assets/template.html` (in
this skill's directory): it holds the head, the style blocks and both scripts (hanging indent for
wrapped listing lines, cross-references), which stay exactly as they are, and a placeholder for
every component. `assets/reference-low.html`, `reference-medium.html` and `reference-high.html` are the
same finished example page (a small invented Python change; its code is in
`tests/fixtures/reference-example`) at the three explanation levels. Read the one for the chosen
level in full before writing and follow its section order, its listing/callout/notes pattern, its
depth and its tone; change only the content.
Two other styles were tried and rejected, and the page must not drift back to them: a story-card
summary with only short code snippets, and a raw diff where every line is numbered and explained.

## Step 0 — Choose language, level and output

- **Explanation level:** `low`, `medium` (default) or `high` — see **Explanation levels** below.
  Take it from the request (`/explain-changes high`, "brief", "short", "detailed", "for a complete
  beginner", "kısa", "detaylı"); otherwise use `medium`. Do not ask for it on its own; when you ask
  the output question anyway, ask the level in the same prompt (default option first).
- **Page language:** the language the user writes in, unless they name another. Take the fixed
  texts (title pattern, section headings, legend, standard phrases) from
  `references/page-strings.md`; for a language not listed there, translate the English column. Set
  `<html lang="…">` to match — the cross-reference pop-up picks its texts from it.
- **Output:** if the request names the format, use it. Otherwise, when an Artifact-publishing tool
  is available and someone can answer, ask the user (one question, two options: *Artifact* — a
  private page published and shared by link; *HTML file* — a single local file with clickable
  function names and a "Back" pop-up). Without such a tool, or when running unattended (CI,
  headless), use the HTML file without asking.
- **Base:** the working tree is compared with `HEAD` (uncommitted changes). When the user asks for
  a branch or a pull request, compare with its merge-base instead and pass it to both script
  calls: `--base "$(git merge-base origin/main HEAD)"` (use the PR's target branch).

The page content (Steps 1–5) is the same in both modes. The HTML mode adds the cross-references
(Step 4b) and is saved and opened locally instead of published (Step 6).

### Explanation levels

The level changes how much is explained, never what is shown: at every level every changed code
line appears in a listing (`check_page.py` checks it), the section order and the reference design
stay, and no level turns into one of the two rejected styles. `medium` is the behaviour described
in Steps 3–5; `low` and `high` adjust it as follows. The three reference pages show the same
change at each level; compare them when unsure how deep to go.

| Aspect | `low` — quick read | `medium` — default | `high` — complete beginner |
|---|---|---|---|
| Reader | reads code (a reviewer, a teammate, the author), wants the gist fast | new to this codebase, its domain or its language — a developer from elsewhere or a careful non-specialist | no programming background at all; reads slowly |
| 1. Why | 2–3 sentences + bullets | problem in plain words + bullets with key numbers | as medium, plus what the user / operator would notice before and after |
| 2. Glossary | domain and project terms only | every term a beginner would not know | as medium, plus the basic language constructs the listings use (function, parameter, return value, `if`, loop, pointer / reference …) |
| 3. Big picture | the `.flow` only, no figure | `.flow` + at most one or two figures | `.flow` + a figure when a sequence over time exists |
| Callouts per listing | 1–3, only the lines that *are* the change | 2–8 | 4–12; also each condition and each call into another changed function — still not every line |
| Notes | one or two sentences: what changes | what the line does at run time and why (risk, case, what breaks without it) | as medium, plus a worked example with concrete values ("if `n` is 0, …") where it helps |
| Unchanged context | minimal; shorten freely | enough to read the function | a little more, so each callout's surroundings make sense |
| Scenarios | 1–2 | 3–5 | 4–6, each with concrete input values and results |
| Known limits / verification | as medium | full | full |

Show the level in the legend (texts in `references/page-strings.md`) so a reader knows how deep
the page goes. Name it in the reply.

## Step 1 — Collect the changes

Run from the repo root:

```bash
python3 "<this skill dir>/scripts/check_page.py" --list [--base REV]   # what the page must cover
git diff -M HEAD -- <file>                    # the actual change of one file (or: git diff -M REV)
```

`--list` prints one line per changed source file and a total:

| Status | Meaning | On the page |
|---|---|---|
| `chg` / `new` | changed / new (also untracked) file, with its number of changed code lines | explained with listings; read new files in full |
| `ren` | renamed (`old -> new`), only the changed lines count | explained like `chg`; say in the intro that it was renamed |
| `… comments only` / `whitespace only` / `renamed only` | nothing to show line by line | one line in the file list of the summary table below |
| `skip … (deleted / binary / generated/vendored / excluded)` | not covered line by line | one row each in the **"Not explained line by line"** table (Step 3) |
| `ctx … (not source)` | changed file that is not source code (docs, data, other types) | context only; a table row only when it ships with the change (below) |

- If it reports an **unresolved merge conflict** (exit code 3), stop and ask the user to resolve it
  first.
- If there are **no** changes, tell the user in one line and stop.
- **Large changes:** above roughly 1500 changed code lines, tell the user the size and propose
  several pages split by directory or component (`--only 'src/net/*'`), one per run, before
  writing anything.
- Data and markup formats (yaml, toml, xml, html, css) are covered only with `--ext`; use it when
  such a file carries real logic (e.g. a CI pipeline the user asks about). `--ext` and `--only`
  narrow the check; pass the same options to the final check. Generated and vendored files
  (lock files, `vendor/`, `dist/`, `*_pb2.py`, files marked "DO NOT EDIT", `.gitattributes`
  `linguist-generated` / `linguist-vendored`) are skipped unless `--include-generated`.
- Re-indented lines count as unchanged (outside Python and other indentation-sensitive
  languages): the line that changed the nesting (the new `if`, the removed loop) is still
  required, so explain the nesting change there.
- Files `--list` marks `ctx … (not source)` — docs, test reports, transcripts, data, other file
  types — are context only: they tell you the intent, the requirement or ticket IDs and the
  verification status. Do not explain them as code. Give them a row in the "Not explained line by
  line" table only when they ship as part of the change (data the code reads, generated code such
  as `.inc` seams, a new run record); documents need no row.
- **Test-case files** (files of test functions, e.g. `test_*.py`, `*_test.go`, `test_*.c`) are
  summarised as a table and excluded from the line check with `--exclude`; test helpers next to
  them (fakes, mocks, adapters, fixtures) are excluded with them and described in the tests
  paragraph, without table rows. A script that only lives in a test folder but is a **tool**
  (bench driver, generator) is code: explain it with listings and do not exclude it. `--exclude`
  and `--only` take shell-style globs in which `*` also matches `/` (`UnitTests/*` covers the
  whole tree).
- Never put secrets on the page: if a changed line holds a real password, token, key or connection
  string, show it with the value replaced by `•••` (exactly these three characters) and say so in
  the note; the checker accepts the line when everything around `•••` matches. Mention the
  redaction in the reply. A deliberately wrong value or a placeholder (`"0" * 24`, `"changeme"`)
  is not a secret, but do not add hints that narrow a real one (its length, its first characters)
  unless the repo's own documents already state them.
- If `references/languages/<language>.md` exists for a language in the change, read it: it holds
  the language-specific notes (what counts as a declaration, which doc-comment style to strip,
  which keywords need a glossary entry).

## Step 2 — Understand before explaining

- Read every changed function **in full in the current file**, plus the callers and declarations
  you need to know what it does at run time. A diff shows what changed, not why.
- Read the project's own guidance (`README`, `CONTRIBUTING`, `CLAUDE.md`, `AGENTS.md`, design docs)
  for domain terms, requirement / ticket / test IDs and verification results.
- Know, for the whole change: what the program did before, what it does now, why (problem, risk,
  requirement), and which functions run in which order at run time.
- Never invent intent or results. If a reason is not visible in code, comments, docs or the
  conversation, say so with the "reason not visible" phrase from `references/page-strings.md`.
  Report only test / build / lint results you saw: either you ran them in this session, or they
  are recorded in a tracked file of the repo (test report, transcript, CI log) — then label them
  with the source ("according to `<file>`"). Never infer a result.

## Step 3 — Page structure (same order as the template and the reference)

1. **Contents rail** — `nav.toc`: numbered sections; under each file section, one sub-entry per
   function shown.
2. **Eyebrow + title + lede** — eyebrow: the ticket / issue / requirement / test IDs the change
   serves, if any (otherwise the branch name, or `HEAD <short id>` when detached). Title: the title pattern from `page-strings.md`
   (`<Topic>: uncommitted code changes`). Lede: 2–3 sentences, the effect in the reader's terms, and
   "this page shows the code function by function and explains the important lines".
3. **Legend** — `.legend` with the `+ code` / `− code` swatches, the callout marker, the
   sentence about removed doc comments / shortened unchanged code, and the explanation level.
4. **1. Why this change?** — the requirement or problem in plain words, then a bullet list of what
   the change does, with the key numbers in bold (durations, limits, sizes, thresholds).
5. **2. A few concepts first** — `dl.gloss`: every term the page uses that a beginner would not
   know (domain terms, framework / platform terms, project terms, language keywords such as
   `volatile`, `async`, `yield`), one or two plain sentences each.
6. **3. The big picture** — how the pieces talk at run time: a `.flow` with two `.lane`s and a
   `.bridge` (who decides, who acts, what crosses between them), `.box.hl` for the new pieces,
   `.box.yield` for the failure / "no" path. Add one SVG figure only if a timeline or before/after
   picture shows something the flow cannot (Step 5). End the section with **one sentence that
   gives the reading path**: the files in the order of the sections below, each with its role in a
   few words ("The files are explained in this order: `config.py` sets the limits, `retry.py`
   defines the new rule, `export.py` uses it"; phrase in `page-strings.md`).
7. **One `h2` per changed file** (or a group of files with the same change), numbered, **in reading
   order: each section builds only on the sections before it**, so the reader never meets
   something that is explained later. Default order: settings and constants → new building blocks
   (helpers, types, rules) → the code that uses them → the entry point (job, handler, main loop).
   Never alphabetical or in `--list` order. If two files depend on each other, start with the one
   whose role is easier to grasp. Tests and the "Not explained line by line" table come last. Each
   section has `<span class="tag new">` / `<span class="tag chg">` (texts from `page-strings.md`)
   and the path
   in `.file`. A one-paragraph role of the file. Then **one `h3` per changed function, method or
   logical block** (constants, types and variables first). Give every `h3` an `id`; in HTML mode
   also a `data-fn` (Step 4b):
   - Optional one-paragraph intro: did the function exist, what is new.
   - A `.listing` (Step 4) followed immediately by its `ol.notes`.
   - A file whose change is only C-family prototypes (covered by the shown definition) or
     comments: a short paragraph or bullet list instead of a listing. Any other changed line —
     also in headers, type stubs and interfaces — must be shown in a listing.
   - Test files: no listing. A short paragraph on how the tests run (real code? mocks / fakes?
     helpers?) and a `.tbl` table `Test | What it proves`, one row per new or changed test function,
     with the concrete values the test checks. Helpers get no rows (Step 1).
   After the file sections, when `--list` reported skipped or "only" files: a short **"Not
   explained line by line"** `.tbl` table `File | Why | What changed`, one row per file
   (deleted, binary, generated/vendored, excluded, renamed only, comments only, whitespace only,
   and the `ctx` files that ship with the change), so the reader sees that nothing was silently
   left out. For a deleted file say what it did and what replaces it.
8. **Scenarios: which lines run, in order?** — 3–5 `h3` scenarios (the normal path, the failure
   the change exists for, each special case), each an `ol.steps` naming the functions in execution
   order and what happens.
9. **Known limits** — `.note.warn` per known limit or open risk (only ones you can point to in
   code, docs or conversation), `.note` for neutral context.
10. **Verification status** — `.status` cards: `b.ok` for done (tests with counts, build, linters /
    static analysis), `b.open` for open items (integration, hardware or manual tests, other build
    targets). Then the path of the test report, if there is one.

No separate file-list table: the file sections are the file list.

## Step 4 — Listings, callouts and notes

The heart of the page. Pattern (as in the template and the reference):

```html
<div class="listing"><div class="head"><span>file.ext</span><span>line 621, new</span></div><pre>
<span class="l">unchanged context line</span>
<span class="l add">added line<i class="co">1</i></span>
<span class="l del">removed line</span>
<span class="l">        <span class="c">… unchanged code shortened …</span></span>
</pre></div>
<ol class="notes">
  <li><i class="co">1</i><div>Plain explanation of the line marked 1.</div></li>
</ol>
```

- **Show the whole function** for new functions. For changed functions show the signature, every
  changed line, and enough unchanged context to read it; shorten long unchanged parts with one muted
  `<span class="c">` line in the language's own comment syntax, saying in the page language what
  the shortened part does.
- **Strip doc comments** (Doxygen, Javadoc, JSDoc, docstrings, rustdoc, XML doc …) **and long
  in-function comments** from listings; their content goes into the notes in plain words. A changed
  comment that matters may be described in the intro or a note. For an added comment block (e.g. a
  rationale above a constant) write one `<span class="l add">` line holding a muted
  `<span class="c">` summary in the page language, so the reader sees that something was added
  there; comments are never required by the checker.
- **Every changed code line must appear** as `l add` / `l del` in a listing **whose head names
  that file** — its base name or its path; `file.c / .h` names both, and one listing may stand for
  several files with the same base name. A line changed twice is shown twice. In C-family
  languages a prototype is covered by showing the definition. A replaced line appears as its
  `del` line next to its `add` line. All of this is checked by `check_page.py`.
- **Callouts only on lines worth explaining** (typically 2–8 per listing at `medium`; see the
  level table for `low` / `high`): new decisions,
  conditions, side effects, the line that *is* the change, a non-obvious unchanged line the reader
  needs. Number 1..n in order of appearance; place `<i class="co">N</i>` at the end of the line.
- **One note per callout**, same number. A note says what the line does at run time and **why** it
  is there: the risk it prevents, the case it handles, what would break without it. Use real
  numbers with units. Bold the key fact. Link to another section when the answer lives there.
- **One even, wide column; long lines wrap, never scroll.** The reader must see each whole line at
  a glance, without a horizontal scrollbar, and every block lines up. `main` has no width cap of
  its own: prose, notes and every `.listing` share the full column (`.wrap` max 1400px, so `main` is
  about 1130px and code lines up to ~130 characters fit on one line); below 1200px the contents
  rail moves above the text so the column keeps its width. Only a line still too long wraps
  (`white-space: pre-wrap` on `.listing pre`, full-width `.l` with a hanging indent set by the
  closing script). Never put `overflow-x: auto` or `white-space: pre` back on listings, never narrow
  `main` (e.g. `max-width: 80ch`) and never size listings to their content (`max-content`). Do not
  hand-break code lines either: write each repo line as one `.l` span (`check_page.py` checks the
  CSS and script).
- `.listing .head`: file name left; line number(s) and "new" right.
- Escape `&`, `<`, `>` in code. Keep code text identical to the repo, apart from the shortened parts
  marked as such. Keep the repo's indentation (tabs as in the file are fine; the hanging-indent
  script measures them).

## Step 4b — Cross-references (HTML mode only)

In HTML mode every explained function becomes a link wherever its name appears in `main`
(listings, notes, prose, scenario steps): a click jumps to its explanation and a "← Back" pop-up
appears in the bottom-right corner, naming the section the reader came from; clicking it (or Esc)
scrolls back to the clicked name and highlights it. Jumps stack: several jumps return one by one.

- The template already contains the style and script of `assets/xref-snippet.html` (the source of
  both; a test keeps them identical). Do not hand-write links: the script creates them when the
  page loads. In Artifact mode they may stay; without `data-fn` they do nothing.
- The only input is `data-fn` on the function headings: on each `h3` that explains functions, list
  the names shown in its listing, space-separated, and give it an `id`:
  `<h3 id="a-tick" data-fn="scheduler_tick"><code>scheduler_tick()</code>: …</h3>`. A grouped heading
  lists every function it shows. A renamed function lists both names (old and new); functions
  only called from the listing are not listed. Methods may be qualified (`Cache.evict`, `Parser::next`); the
  checker accepts them when the listing shows the last part (`evict(`). Headings for constants,
  types, scenarios or test tables get no `data-fn`.
- Name functions in notes, prose and scenario steps exactly as in the code (`scheduler_tick`, not
  "the tick function"): only the exact identifier is linked. A name inside its own section is not
  linked. A name that is also an everyday word (`run`, `update`) is linked only inside `<code>` or
  a listing, so write it as `<code>run</code>` in prose.
- Functions the page does not explain (library calls, unchanged helpers) get no `data-fn` and stay
  plain.

## Step 5 — Writing and diagrams

- Write in the page language with correct spelling and diacritics; identifiers stay as they are.
  Short sentences, everyday words, effect before mechanism. Spell out and define every abbreviation
  the first time (it also goes in the glossary).
- Diagrams: at most one or two, only for a sequence over time or a before/after that the `.flow`
  cannot show. Inline `<svg>` with `viewBox` (width 320–640 when it has text, up to 760 without;
  text ≥ 13 px in viewBox units; labels fit their boxes — the same limits `check_svg.py` checks), colors from the page tokens (`fill="var(--ink)"`, `var(--led)`, `var(--amber)`),
  `role="img"` and an `aria-label` on the `svg`, wrapped as `<figure class="figure">` with
  `<figcaption class="cap">`.
- Fonts come from the template (Bricolage Grotesque, Source Sans 3, JetBrains Mono with system
  fallbacks). Do not introduce others. For a page that must load nothing from the internet
  (offline reading, no request to Google Fonts), delete the three font lines in the head, as the
  comment there says; the page then uses system fonts. The font request carries no page content
  (only the viewer's IP address and the font names), so it is acceptable for confidential code
  too; remove it when the page must work offline or the organisation forbids third-party requests.

## Step 6 — Build, check, publish (Artifact) or save (HTML)

1. Artifact mode: follow the publishing tool's page contract; the template head already satisfies
   the usual one (lang, title, viewport, light/dark theme tokens, gutter). HTML mode: keep the
   template head.
2. File name from `references/page-strings.md` (`code-guide-<branch>-<YYYYMMDD>.html` in English;
   the page language's own row when it has one), with every character outside `A–Z a–z 0–9 . _ -`
   in the branch name replaced by `-` (`feature/x` → `feature-x`; detached HEAD → the short commit
   id). `<title>` `<Topic> Code Guide` in the page language, **2–4 words in total** (so the topic
   is 1–2 words: "Order Export Code Guide", "PID Tavanı Kod Rehberi"); the `h1` carries the long
   topic. Artifact mode: write it to a temporary / scratch directory. HTML mode: write
   it to a `code-guides` folder in the user's Documents folder (create it if missing), unless the
   user named another place.
3. Run both checks from the repo root and fix until each prints `OK`:

   ```bash
   python3 "<this skill dir>/scripts/check_page.py" <page.html> [--base REV] [--exclude '<test-case files>']   # HTML mode: add --xref
   python3 "<this skill dir>/scripts/check_svg.py" <page.html>
   ```

   `check_page.py`: callouts numbered 1..n per listing, notes match callouts one to one, and every
   changed code line of every covered file is shown in a listing named after that file. Pass
   `--exclude` only for test-case files and their helpers, which are summarised as a table
   (Step 1). `--json` gives the missing
   lines per file for the fix loop. `--xref` (HTML mode): the
   snippet is present, every `h3` naming `<code>name()</code>` has an `id` and those names in
   `data-fn`, and every `data-fn` name is shown as `name(` in a listing. `check_svg.py`: viewBox,
   sizes, text size, label fit, captions; `--forbid-font NAME` for a house style that bans a font.
4. Artifact mode: publish (icon "code", a one-sentence description in the page language). On a
   re-run for the same branch and day reuse the same file path so the URL stays. HTML mode: open the
   file in the default browser (`python -c "import sys, webbrowser; webbrowser.open(sys.argv[1])"
   <path>`, works on every OS). A re-run for the same branch and day overwrites the same file.
5. Reply in 2–3 lines: the link (Artifact) or the full file path (HTML), the explanation level,
   how many files / functions are explained, and anything you could not explain confidently.

## Don'ts

- Do not modify, stage or commit any source file — this skill only reads.
- Do not explain committed history beyond the chosen base: by default only the uncommitted working
  tree vs `HEAD`; with `--base`, everything since that commit.
- Do not review the code or suggest fixes on the page. If you notice a likely bug, tell the user in
  the chat reply.
- Do not paste raw diff hunks or number every line; do not reduce the page to summary cards.
