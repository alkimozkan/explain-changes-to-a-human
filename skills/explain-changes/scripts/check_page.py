#!/usr/bin/env python3
"""Check an explain-changes page against the uncommitted (or since-base) diff.

Usage (run from the repo root):

  python3 check_page.py PAGE.html [options] [--xref] [--json]
  python3 check_page.py --list [options] [--json]

Options:
  --base REV          compare the working tree with REV instead of HEAD (e.g. the merge-base
                      of a pull request: --base "$(git merge-base origin/main HEAD)"). In a
                      repository without commits the empty tree is used.
  --ext EXT           source extension to cover (repeatable, comma lists allowed: --ext c,h).
                      Default: the programming languages in DEFAULT_EXTS; data and markup
                      formats (yaml, toml, xml, html, css ...) only when named here.
  --only GLOB         cover only paths matching GLOB (repeatable) -- to split a large change
                      into several pages.
  --exclude GLOB      skip paths matching GLOB (repeatable), e.g. 'tests/*' for test files that
                      the page summarises as a table.
  --include-generated also cover generated and vendored files (skipped by default).
  --xref              also check the cross-references of the local HTML mode.
  --list              print the files the check covers and the ones it skips, with the reason,
                      and the number of changed code lines; then exit.
  --json              machine-readable output.

Exit codes: 0 OK, 1 problems found, 2 usage error, 3 unresolved merge conflict.

Checks:
  1. Callouts: inside every <div class="listing">, the <i class="co">N</i> markers run 1..n in
     order, and the <ol class="notes"> right after the listing explains exactly those numbers.
  2. Coverage: every added or removed *code* line of every covered file appears as a
     <span class="l add"> / <span class="l del"> line in a listing whose head names that file
     (its base name or path; "file.c / .h" names both). A line changed twice must be shown
     twice. Comments, docstrings, blank lines and punctuation-only lines are not required;
     a shown line with a secret replaced by ••• covers the changed line whose other parts match;
     whitespace-only and line-ending changes are ignored (indentation still counts in
     Python and other indentation-sensitive languages). In C-family files a prototype counts
     as shown when some listing shows that function's definition on the same side.
     Renamed files only need their changed lines; deleted, binary, generated and vendored
     files are skipped and reported by --list so the page can summarise them.
  3. Width: one even, wide column; long lines wrap, never scroll sideways (see the reference
     page CSS and its hanging-indent script).
  4. Cross-references (--xref): the style and script of assets/xref-snippet.html are present,
     every <h3> that names a function as <code>name()</code> carries an id and a data-fn with
     those names, and every data-fn name is shown as `name(` in some listing.
"""
import ast
import fnmatch
import html
import io
import json
import os
import re
import subprocess
import sys
import tokenize
from collections import Counter

# --------------------------------------------------------------------------- languages

# Comment syntax per language family: line-comment prefixes and (open, close) block delimiters.
FAMILIES = {
    "c": {"line": ("//",), "block": (("/*", "*/"),)},
    "python": {"line": ("#",), "block": ()},          # docstrings handled by python_flags()
    "hash": {"line": ("#",), "block": ()},
    "ruby": {"line": ("#",), "block": (("=begin", "=end"),)},
    "lua": {"line": ("--",), "block": (("--[[", "]]"),)},
    "sql": {"line": ("--",), "block": (("/*", "*/"),)},
    "haskell": {"line": ("--",), "block": (("{-", "-}"),)},
    "markup": {"line": (), "block": (("<!--", "-->"),)},
    "css": {"line": (), "block": (("/*", "*/"),)},
    "lisp": {"line": (";",), "block": (("#|", "|#"),)},
    "erlang": {"line": ("%",), "block": ()},
    "vb": {"line": ("'",), "block": ()},
}
LANGUAGES = {
    # C family: C, C++, Objective-C, CUDA, Java, Kotlin, Scala, Groovy, C#, Go, Rust, Swift,
    # Dart, JavaScript/TypeScript, PHP, Protobuf, Zig, (System)Verilog, shaders
    **{e: "c" for e in ("c", "h", "cc", "cpp", "cxx", "hh", "hpp", "hxx", "inl", "ino", "m", "mm",
                        "cu", "java", "kt", "kts", "scala", "groovy", "gradle", "cs", "go", "rs",
                        "swift", "dart", "js", "mjs", "cjs", "jsx", "ts", "mts", "cts", "tsx",
                        "php", "proto", "zig", "v", "sv", "glsl", "hlsl")},
    **{e: "python" for e in ("py", "pyi")},
    **{e: "hash" for e in ("sh", "bash", "zsh", "ps1", "pl", "pm", "r", "jl", "nim", "cmake",
                           "mk", "ex", "exs", "tcl", "awk", "yml", "yaml", "toml")},
    "rb": "ruby", "lua": "lua", "sql": "sql", "hs": "haskell",
    **{e: "markup" for e in ("html", "htm", "xml", "vue", "svelte")},
    **{e: "css" for e in ("css", "scss", "less")},
    **{e: "lisp" for e in ("lisp", "el", "clj", "cljs", "scm", "rkt")},
    **{e: "erlang" for e in ("erl", "hrl")},
    **{e: "vb" for e in ("vb", "vbs", "bas")},
}
# Data, markup and style formats are covered only when named with --ext.
OPT_IN_EXTS = {"yml", "yaml", "toml", "xml", "html", "htm", "css", "scss", "less"}
DEFAULT_EXTS = set(LANGUAGES) - OPT_IN_EXTS
# Indentation carries meaning here, so whitespace changes inside a line are not ignored.
INDENT_SENSITIVE = {"py", "pyi", "hs", "nim", "yml", "yaml"}
# Prototype rule (declaration covered by its definition) only where separate declarations exist.
PROTOTYPE_EXTS = {"c", "h", "cc", "cpp", "cxx", "hh", "hpp", "hxx", "inl", "m", "mm", "cu"}
NOT_A_TYPE = {"return", "if", "while", "for", "switch", "else", "case", "goto", "sizeof", "do",
              "throw", "delete", "new", "co_return", "co_await", "co_yield", "typedef", "using"}
REDACTED = "•••"
TRIVIAL = re.compile(r"^[{}()\[\];,\\]+$")      # punctuation only, incl. a macro's trailing "\"

GENERATED_GLOBS = (
    "node_modules/*", "*/node_modules/*", "vendor/*", "*/vendor/*", "third_party/*",
    "*/third_party/*", "third-party/*", "*/third-party/*", "dist/*", "*/dist/*", "build/*",
    "*/build/*", "out/*", "target/*", ".venv/*", "venv/*", "*/__pycache__/*",
    "*.min.js", "*.min.css", "*_pb2.py", "*_pb2_grpc.py", "*.pb.go", "*.pb.h", "*.pb.cc",
    "*.g.dart", "*.freezed.dart", "*.generated.*", "*.Designer.cs", "*.designer.cs",
    "*-lock.yaml", "*.lock.yml",
)
GENERATED_MARK = re.compile(r"@generated|do not edit|auto-?generated|generated by", re.I)


def ext_of(path):
    base = path.rsplit("/", 1)[-1]
    if base in ("Makefile", "makefile", "GNUmakefile"):
        return "mk"
    if base == "CMakeLists.txt":
        return "cmake"
    return os.path.splitext(base)[1][1:].lower()


# --------------------------------------------------------------------------- git

def git(args, check=True):
    res = subprocess.run(["git", "-c", "core.quotepath=off"] + args, capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
    if check and res.returncode not in (0, 1):
        raise SystemExit(res.stderr.strip() or f"git {' '.join(args)} failed")
    return res.stdout


def git_ok(args):
    return subprocess.run(["git"] + args, capture_output=True).returncode == 0


def resolve_base(base):
    if base:
        if not git_ok(["rev-parse", "--verify", "--quiet", base + "^{commit}"]):
            raise SystemExit(f"--base {base}: not a commit")
        return base
    if git_ok(["rev-parse", "--verify", "--quiet", "HEAD"]):
        return "HEAD"
    # No commits yet: compare with the empty tree (works for SHA-1 and SHA-256 repositories).
    res = subprocess.run(["git", "hash-object", "-t", "tree", "--stdin"], input=b"",
                         capture_output=True)
    return res.stdout.decode().strip()


def name_status(base):
    """[(status letter, old path or None, new path)] for tracked changes vs base, renames found."""
    out = git(["diff", base, "-M", "--name-status", "-z"]).split("\0")
    items, i = [], 0
    while i < len(out) and out[i]:
        st = out[i][0]
        if st in "RC":
            items.append((st, out[i + 1], out[i + 2]))
            i += 3
        else:
            items.append((st, None, out[i + 1]))
            i += 2
    return items


def generated_by_attr(paths):
    found = set()
    for k in range(0, len(paths), 200):
        chunk = paths[k:k + 200]
        out = git(["check-attr", "-z", "linguist-generated", "linguist-vendored", "--"] + chunk)
        parts = out.split("\0")
        for j in range(0, len(parts) - 2, 3):
            if parts[j + 2] in ("set", "true"):
                found.add(parts[j])
    return found


# --------------------------------------------------------------------------- classification

class CommentTracker:
    """Classify lines of one file side, in order, as code or not. When unsure: code."""

    def __init__(self, family):
        self.syn = FAMILIES[family]
        self.close = None          # closing delimiter while inside a block comment

    def _scan_tail(self, s):
        """After code on a line, enter a block comment opened (outside a string) and not closed."""
        for opener, closer in self.syn["block"]:
            k = s.rfind(opener)
            if k > 0 and s.count('"', 0, k) % 2 == 0 and closer not in s[k + len(opener):]:
                self.close = closer

    def is_code(self, line):
        s = line.strip()
        if self.close is not None:
            k = s.find(self.close)
            if k < 0:
                return False
            rest = s[k + len(self.close):]
            self.close = None
            return self.is_code(rest) if rest.strip() else False
        if not s or TRIVIAL.match(s):
            return False
        for opener, closer in self.syn["block"]:
            if s.startswith(opener):
                k = s.find(closer, len(opener))
                if k < 0:
                    self.close = closer
                    return False
                rest = s[k + len(closer):]
                return self.is_code(rest) if rest.strip() else False
        if any(s.startswith(p) for p in self.syn["line"]):
            return False
        self._scan_tail(s)
        return True


def python_flags(lines):
    """Exact code/non-code flags for Python from tokenize + ast; None if the source does not parse."""
    src = "\n".join(lines) + "\n"
    try:
        tree = ast.parse(src)
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (SyntaxError, tokenize.TokenError, ValueError):
        return None
    doc = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and body:
            first = body[0]
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                doc.update(range(first.lineno, first.end_lineno + 1))
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
            tokenize.ENDMARKER}
    code = set()
    for t in toks:
        if t.type not in skip:
            code.update(range(t.start[0], t.end[0] + 1))
    return [(n in code and n not in doc and not TRIVIAL.match(lines[n - 1].strip()))
            for n in range(1, len(lines) + 1)]


def python_fallback(lines):
    """Heuristic for Python that does not parse: comments and docstring blocks; strings stay code."""
    flags, state = [], None        # state: None | ("doc", delim) | ("str", delim)
    for line in lines:
        s = line.strip()
        if state and state[0] == "doc":
            if state[1] in s:
                state = None
            flags.append(False)
            continue
        if state and state[0] == "str":
            if s.count(state[1]) % 2 == 1:
                state = None
            flags.append(True)
            continue
        if not s or TRIVIAL.match(s) or s.startswith("#"):
            flags.append(False)
            continue
        is_doc = False
        for d in ('"""', "'''"):
            body = re.sub(r"^[rRuUbBfF]{0,2}", "", s)
            if body.startswith(d):
                is_doc = True
                if body.count(d) == 1:
                    state = ("doc", d)
                break
            if s.count(d) % 2 == 1:
                state = ("str", d)
                break
        flags.append(not is_doc)
    return flags


def code_flags(path, lines):
    family = LANGUAGES[ext_of(path)]
    if family == "python":
        flags = python_flags(lines)
        return flags if flags is not None else python_fallback(lines)
    tracker = CommentTracker(family)
    return [tracker.is_code(line) for line in lines]


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def changed_code_lines(diff_text, path):
    """Parse a full-context diff: [('add'|'del', normalised line)] for changed code lines."""
    old, new, marks, in_body = [], [], [], False
    for raw in diff_text.splitlines():
        if raw.startswith("@@"):
            in_body = True
            continue
        if not in_body or raw.startswith("\\"):
            continue
        mark, line = raw[:1], raw[1:]
        if mark == " ":
            old.append(line)
            new.append(line)
        elif mark == "-":
            marks.append(("del", len(old)))
            old.append(line)
        elif mark == "+":
            marks.append(("add", len(new)))
            new.append(line)
    old_flags, new_flags = code_flags(path, old), code_flags(path, new)
    out = []
    for kind, idx in marks:
        src, flags = (old, old_flags) if kind == "del" else (new, new_flags)
        if flags[idx]:
            out.append((kind, norm(src[idx])))
    return out, new


def ws_options(path):
    opts = ["--ignore-cr-at-eol", "--ignore-space-at-eol"]
    return opts if ext_of(path) in INDENT_SENSITIVE else opts + ["-b"]


# --------------------------------------------------------------------------- collection

def collect(opts):
    """Return (entries, conflicts). Entry: path, old, status, reason (None = covered), lines."""
    conflicts = [p for p in git(["diff", "--name-only", "-z", "--diff-filter=U"]).split("\0") if p]
    if conflicts:
        return [], conflicts
    base = opts["base"]
    tracked = name_status(base)
    untracked = [p for p in git(["ls-files", "--others", "--exclude-standard", "-z"]).split("\0") if p]
    items = [(st, old, new) for st, old, new in tracked] + [("?", None, p) for p in untracked]

    def wanted(p):
        return (ext_of(p) in opts["exts"]
                and (not opts["only"] or any(fnmatch.fnmatch(p, g) for g in opts["only"])))
    others = [it for it in items if not (wanted(it[2]) or (it[1] and wanted(it[1])))]
    items = [it for it in items if wanted(it[2]) or (it[1] and wanted(it[1]))]
    by_attr = generated_by_attr([it[2] for it in items]) if items else set()

    # Changed files that are not covered source (docs, data, images ...): listed, never demanded.
    entries = [{"path": p, "old": old, "status": {"?": "new", "A": "new", "D": "del"}.get(st, "chg"),
                "reason": "not source", "lines": []} for st, old, p in others]
    for st, old, path in items:
        e = {"path": path, "old": old, "status": {"?": "new", "A": "new", "D": "del",
             "R": "ren", "C": "new"}.get(st, "chg"), "reason": None, "lines": []}
        entries.append(e)
        if any(fnmatch.fnmatch(path, g) for g in opts["excludes"]):
            e["reason"] = "excluded"
            continue
        if st == "D":
            e["reason"] = "deleted"
            continue
        generated = path in by_attr or any(fnmatch.fnmatch(path, g) for g in GENERATED_GLOBS)
        if generated and not opts["include_generated"]:
            e["reason"] = "generated/vendored"
            continue
        if st == "?":
            try:
                data = open(path, "rb").read()
            except OSError:
                e["reason"] = "unreadable"
                continue
            if b"\0" in data[:8000]:
                e["reason"] = "binary"
                continue
            text = "".join("+" + line + "\n" for line in data.decode("utf-8", "replace").splitlines())
            diff = "@@ -0,0 +1 @@\n" + text
        else:
            paths = [old, path] if old else [path]
            diff = git(["diff", base, "-M", "--unified=1000000"] + ws_options(path) + ["--"] + paths)
            if re.search(r"^(Binary files |GIT binary patch)", diff, re.M):
                e["reason"] = "binary"
                continue
        e["lines"], new_lines = changed_code_lines(diff, path)
        head = "\n".join(new_lines[:5])
        if not opts["include_generated"] and GENERATED_MARK.search(head):
            e["reason"], e["lines"] = "generated/vendored", []
            continue
        if not e["lines"]:
            if st == "R" and "@@" not in diff:
                e["reason"] = "renamed only"
            elif "@@" not in diff:
                e["reason"] = "whitespace only"
            else:
                e["reason"] = "comments only"
    return entries, []


# --------------------------------------------------------------------------- page checks

def strip_tags(s):
    s = re.sub(r'<i class="co">\d+</i>', "", s)
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def parse_listings(text):
    """[{'head': str, 'names': [...], 'lines': [(kind, normalised text)], 'block': str}]"""
    out = []
    for block in re.split(r'(?=<div class="listing">)', text)[1:]:
        head = re.search(r'<div class="head">\s*<span>(.*?)</span>', block, flags=re.S)
        head_text = norm(strip_tags(head.group(1))) if head else ""
        pre = re.search(r"<pre>(.*?)</pre>", block, flags=re.S)
        lines = [(k, norm(strip_tags(b))) for k, b in
                 re.findall(r'<span class="l (add|del)">(.*?)</span>\n', pre.group(1) if pre else "", flags=re.S)]
        names, stem = [], None
        for tok in re.split(r"[\s,]+", head_text.replace("\\", "/")):
            tok = tok.strip("()[]")
            if tok.startswith(".") and len(tok) > 1 and stem:
                names.append(stem + tok)
            elif "." in tok.strip("."):
                names.append(tok)
                stem = tok.rsplit(".", 1)[0]
        out.append({"head": head_text, "names": names, "lines": lines, "block": block})
    return out


def names_file(listing, path):
    base = path.rsplit("/", 1)[-1]
    return any(n == base or ("/" in n and (path == n or path.endswith("/" + n)))
               for n in listing["names"])


def check_callouts(listings, problems):
    for i, lst in enumerate(listings, 1):
        block, name = lst["block"], lst["head"] or f"listing {i}"
        pre = re.search(r"<pre>(.*?)</pre>", block, flags=re.S)
        marks = [int(n) for n in re.findall(r'<i class="co">(\d+)</i>', pre.group(1))] if pre else []
        if marks != list(range(1, len(marks) + 1)):
            problems.append(f"{name}: callouts not numbered 1..n in order: {marks}")
        after = block[pre.end():] if pre else block
        notes = re.match(r'\s*</div>\s*<ol class="notes">(.*?)</ol>', after, flags=re.S)
        noted = [int(n) for n in re.findall(r'<li>\s*<i class="co">(\d+)</i>', notes.group(1))] if notes else []
        if marks and not notes:
            problems.append(f"{name}: has callouts but no <ol class=\"notes\"> right after it")
        if sorted(noted) != sorted(set(marks)) or len(noted) != len(set(noted)):
            problems.append(f"{name}: callouts {marks} vs notes {noted}")


def check_width(text, problems):
    def rule(sel):
        m = re.search(re.escape(sel) + r"\s*\{([^}]*)\}", text)
        return m.group(1) if m else ""
    pre_rule, line_rule = rule(".listing pre"), rule(".listing pre .l")
    if "max-width" in rule("main") or rule("main > *") or "max-content" in rule(".listing"):
        problems.append("width: one even column -- no `max-width` on `main`, no `main > *` cap,"
                        " no `max-content` on `.listing`")
    if "pre-wrap" not in pre_rule or "overflow-x" in pre_rule:
        problems.append("wrap: `.listing pre` needs `white-space: pre-wrap` and no `overflow-x`")
    if not re.search(r"(?<!-)width:\s*100%", line_rule) or "min-width" in line_rule:
        problems.append("wrap: `.listing pre .l` needs `width: 100%` (not `min-width`)")
    if "setProperty('--ind'" not in text:
        problems.append("wrap: hanging-indent script (--ind) from the reference page missing")


def check_xref(text, problems):
    body = re.sub(r"<script>.*?</script>", "", text, flags=re.S)
    if any(k not in text for k in ("a.xref {", ".xref-back {", "h3[data-fn]", "data-from")):
        problems.append("xref: style and script of assets/xref-snippet.html missing")
    listing_text = " ".join(norm(strip_tags(p)).replace(" (", "(")
                            for p in re.findall(r"<pre>(.*?)</pre>", body, flags=re.S))
    for attrs, inner in re.findall(r"<h3([^>]*)>(.*?)</h3>", body, flags=re.S):
        named = re.findall(r"<code>([\w$]+(?:(?:\.|::|#)[\w$]+)*)\(\)</code>", inner)
        fn = re.search(r'data-fn="([^"]*)"', attrs)
        fns = fn.group(1).split() if fn else []
        title = norm(strip_tags(inner))
        if (named or fn) and 'id="' not in attrs:
            problems.append(f"xref: h3 '{title}' has no id")
        missing = [n for n in named if n not in fns]
        if missing:
            problems.append(f"xref: h3 '{title}' needs data-fn with {' '.join(missing)}")
        for n in fns:
            short = re.split(r"\.|::|#", n)[-1]     # Class.method may appear in code as method(
            if n + "(" not in listing_text and short + "(" not in listing_text:
                problems.append(f"xref: data-fn name {n} ('{title}') is not shown as `{short}(` in any listing")


def is_covered_prototype(path, kind, line, listings):
    if ext_of(path) not in PROTOTYPE_EXTS:
        return False
    m = re.match(r"^((?:[A-Za-z_][\w:<>,]*[\s\*&]+)+)(\w+)\s*\(.*\)\s*(const\s*)?;$", line)
    if not m or m.group(1).split()[0] in NOT_A_TYPE:
        return False
    name = m.group(2) + "("
    return any(k == kind and name in s.replace(" (", "(") and not s.endswith(";")
               for lst in listings for k, s in lst["lines"])


def check_coverage(entries, listings, problems, missing):
    for e in entries:
        if e["reason"] or not e["lines"]:
            continue
        mine = [lst for lst in listings
                if names_file(lst, e["path"]) or (e["old"] and names_file(lst, e["old"]))]
        pool = Counter((k, s) for lst in mine for k, s in lst["lines"])
        # A shown line with a secret replaced by ••• stands for the line whose other parts match.
        redacted = [[k, re.compile("^" + ".+".join(re.escape(p) for p in s.split(REDACTED)) + "$"), 1]
                    for lst in mine for k, s in lst["lines"] if REDACTED in s]
        uncovered = []
        for kind, line in e["lines"]:
            hit = next((r for r in redacted if r[0] == kind and r[2] and r[1].match(line)), None)
            if pool[(kind, line)] > 0:
                pool[(kind, line)] -= 1
            elif hit:
                hit[2] = 0
            elif not is_covered_prototype(e["path"], kind, line, listings):
                uncovered.append((kind, line))
        if uncovered and not mine:
            problems.append(f"no listing for {e['path']} ({len(uncovered)} changed code lines not shown);"
                            " a listing head must name the file")
        for kind, line in uncovered:
            if mine:
                problems.append(f"not shown: {e['path']}: {'+' if kind == 'add' else '-'} {line}")
            missing.append({"file": e["path"], "kind": kind, "line": line})


# --------------------------------------------------------------------------- main

def parse_args(argv):
    opts = {"page": None, "exts": set(), "excludes": [], "only": [], "base": None,
            "xref": False, "list": False, "json": False, "include_generated": False}
    flags = {"--xref": "xref", "--list": "list", "--json": "json",
             "--include-generated": "include_generated"}
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in ("-h", "--help"):
            print(__doc__)
            sys.exit(0)
        if a in flags:
            opts[flags[a]] = True
        elif a in ("--exclude", "--only", "--ext", "--base") and args:
            v = args.pop(0)
            if a == "--ext":
                opts["exts"].update(e.strip().lstrip(".").lower() for e in v.split(",") if e.strip())
            elif a == "--base":
                opts["base"] = v
            else:
                opts["excludes" if a == "--exclude" else "only"].append(v)
        elif not a.startswith("--") and opts["page"] is None:
            opts["page"] = a
        else:
            print(f"unknown argument {a}")
            sys.exit(2)
    unknown = sorted(e for e in opts["exts"] if e not in LANGUAGES)
    if unknown:
        print(f"no comment syntax known for --ext {' '.join(unknown)}; add it to LANGUAGES")
        sys.exit(2)
    opts["exts"] = opts["exts"] or DEFAULT_EXTS
    if not opts["list"] and opts["page"] is None:
        print(__doc__)
        sys.exit(2)
    return opts


def print_list(entries, as_json):
    if as_json:
        print(json.dumps([{"path": e["path"], "old_path": e["old"], "status": e["status"],
                           "skipped": e["reason"], "code_lines": len(e["lines"])} for e in entries],
                         ensure_ascii=False, indent=1))
        return
    source = [e for e in entries if e["reason"] != "not source"]
    other = [e for e in entries if e["reason"] == "not source"]
    if not source:
        print("no uncommitted source changes")
    total = 0
    for e in source:
        name = f"{e['old']} -> {e['path']}" if e["old"] else e["path"]
        if e["reason"] in (None, "comments only", "renamed only", "whitespace only"):
            total += len(e["lines"])
            note = f"{len(e['lines'])} code lines" + (f", {e['reason']}" if e["reason"] else "")
            print(f"{e['status']:<4} {name}  ({note})")
        else:
            print(f"skip {name}  ({e['reason']})")
    for e in other:
        print(f"ctx  {e['path']}  ({e['status']}, not source: context only)")
    if source:
        print(f"total: {total} changed code lines to show")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    opts = parse_args(sys.argv[1:])
    if not opts["list"] and not os.path.isfile(opts["page"]):
        print(f"page not found: {opts['page']}")
        sys.exit(2)
    if not git_ok(["rev-parse", "--is-inside-work-tree"]):
        print("not inside a git working tree -- run from the repository root")
        sys.exit(2)
    opts["base"] = resolve_base(opts["base"])
    entries, conflicts = collect(opts)
    if conflicts:
        msg = "unresolved merge conflict in: " + ", ".join(conflicts) + " -- resolve it first"
        print(json.dumps({"ok": False, "conflicts": conflicts}) if opts["json"] else msg)
        sys.exit(3)
    if opts["list"]:
        print_list(entries, opts["json"])
        return

    text = open(opts["page"], encoding="utf-8").read()
    listings = parse_listings(text)
    problems, missing = [], []
    check_callouts(listings, problems)
    if listings:
        check_width(text, problems)
    if opts["xref"]:
        check_xref(text, problems)
    check_coverage(entries, listings, problems, missing)

    if opts["json"]:
        print(json.dumps({"ok": not problems, "listings": len(listings), "problems": problems,
                          "missing": missing}, ensure_ascii=False, indent=1))
    elif problems:
        print("\n".join(problems))
    else:
        print(f"OK ({len(listings)} listings)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
