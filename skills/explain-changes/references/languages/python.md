# Language notes: Python

Read when the change contains `.py` / `.pyi` files.

## What the checker requires

- **Docstrings are not required** (module, class and function docstrings, found with Python's own
  parser). Strip them from listings and put their content into the notes.
- **`#` comments are not required.** A short comment inside a function may stay in the listing
  when it helps the reader; long ones go into the notes.
- **Indentation counts.** Re-indenting a line changes its meaning in Python, so a line whose only
  change is its indentation is still a changed line and must be shown. Explain the new nesting in
  a note on the `if` / `for` / `with` / `try` line that caused it.
- A multi-line string that is **not** a docstring (SQL, templates, help texts) is code: every line
  of it is required.
- Lines with only brackets (`)`, `]`, `})`) are not required, but showing them keeps a call
  readable.

## Listings

- Show decorators (`@dataclass`, `@app.route(...)`, `@pytest.fixture`) with the function they
  decorate; explain what the decorator adds.
- `if __name__ == "__main__":` blocks are the script's entry point: say so in a note.
- Type hints (`-> bool`, `list[str]`) are noise for a beginner at `low` and `medium`; mention them
  only when they explain behaviour. At `high`, one glossary entry ("type hint") is enough.
- Imports changed together: one listing with a note per meaningful import, not one per line.

## Cross-references

Python function names are often everyday words (`main`, `run`, `send`, `answer`). The page links
such a name only inside `<code>` or a listing, so in prose always write it as
`<code>main</code>`. Methods may be named `Class.method` in `data-fn`.

## Scripts and tools in test folders

A script under a test directory that is a **tool** (bench driver, fixture generator, data
converter) is code: explain it with listings and do not pass it to `--exclude`. Only files that
contain **test cases** (`test_*.py`, `*_test.py`, `conftest.py` fixtures) are summarised as a
`Test | What it proves` table and excluded from the line check, e.g.
`--exclude '*/test_*.py' --exclude '*/conftest.py'` instead of a whole directory.

## Glossary candidates

`def` / function, parameter and default value, return value, `None`, `True` / `False`,
exception / `try` / `except` / `raise`, `with` block, list / dict, f-string, `import`, module,
decorator, `async` / `await`, virtual environment, pytest fixture.
