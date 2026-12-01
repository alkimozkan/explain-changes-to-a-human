# Language notes: C (and C++ where marked)

Read when the change contains `.c` / `.h` (or `.cpp` / `.hpp` …) files.

## Files

- A **header** (`.h`) whose change is only prototypes or comments gets a short paragraph or bullet
  list, not a listing: the checker counts a prototype as shown when the definition is shown. Every
  other changed header line (macros, types, `extern` variables, static inline functions, tables)
  must appear in a listing like a `.c` line.
- When a `.c` file and its `.h` change together for the same feature, give them one `h2`
  (`<code>file.c</code> / <code>.h</code>`, path line `src/file.c · .h`) and a listing head
  `file.c / .h` when one listing shows lines of both; the checker reads that head as naming both
  files.
- Several files with the same mechanical change (e.g. one `main.c` per board or target) share one
  `h2` that names all of them and shows the change once.

## Listings

- **Prototypes** are covered by showing the definition; `check_page.py` accepts a prototype line
  as shown when the listing shows `name(` on the same side of the diff.
- **Doc comments** to strip: Doxygen (`/** … */`, `///`, `@brief`, `@param`, `@return`). Their
  content goes into the notes.
- **Preprocessor:** show `#if` / `#ifdef` / `#else` / `#endif` lines that wrap changed code — the
  reader needs to know the code is compiled only in some builds. Explain the switch in a note (who
  sets it, what the default is).
- **Macros** that act like constants (`#define TIMEOUT_MS 30000u`) go under a "constants" `h3`
  first; explain the unit and where the number comes from.
- Unsigned suffixes (`u`, `UL`), casts and `sizeof` are noise for a beginner: explain them only when
  they matter for the behavior (overflow, wrap-around, truncation).

## Glossary candidates

Terms a beginner will not know and that C changes often use: `static` (file-local function or
variable that keeps its value), `volatile` (value may change outside the normal flow, e.g. in an
interrupt), `const`, pointer / `NULL`, `struct`, `enum`, header file, macro, interrupt / ISR,
`#if` build switch, `uint8_t`-style fixed-width types. Embedded projects add: register,
peripheral, timer, watchdog, RTOS task, mutex / semaphore, DMA.

## C++ additions

- Methods may be named qualified in headings (`Parser::next`); `data-fn` takes the same form and
  the checker accepts it when the listing shows `next(`.
- Templates: explain what is parameterised, not the syntax. Lambdas inside a changed function stay
  in that function's listing.
- Glossary candidates: class, constructor / destructor, RAII, reference (`&`), `override`,
  `virtual`, namespace, template, smart pointer (`std::unique_ptr`).
