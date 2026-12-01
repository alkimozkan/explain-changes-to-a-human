"""Tests for scripts/check_page.py and scripts/check_svg.py.

Each test builds a throwaway git repository in a temporary directory and runs the script as a
user would. Standard library only:  python3 -m unittest discover -s tests
"""
import html
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK_PAGE = os.path.join(ROOT, "scripts", "check_page.py")
CHECK_SVG = os.path.join(ROOT, "scripts", "check_svg.py")

PAGE_HEAD = ("<!doctype html><html lang=\"en\"><head><style>main { } .listing { } "
             ".listing pre { white-space: pre-wrap; } .listing pre .l { width: 100%; }</style></head>"
             "<body><main>\n")
PAGE_TAIL = "</main><script>line.style.setProperty('--ind', 1);</script></body></html>\n"


def listing(head, lines, notes=None):
    """lines: [(kind, text)] with kind 'add', 'del' or 'ctx'; a callout number may follow as a 3rd item."""
    out = [f'<div class="listing"><div class="head"><span>{html.escape(head)}</span><span>new</span></div><pre>']
    for item in lines:
        kind, text = item[0], html.escape(item[1])
        co = f'<i class="co">{item[2]}</i>' if len(item) > 2 else ""
        cls = "l" if kind == "ctx" else f"l {kind}"
        out.append(f'<span class="{cls}">{text}{co}</span>')
    out.append("</pre></div>")
    nums = notes if notes is not None else [i[2] for i in lines if len(i) > 2]
    if nums:
        out.append('<ol class="notes">' + "".join(
            f'<li><i class="co">{n}</i><div>note</div></li>' for n in nums) + "</ol>")
    return "\n".join(out) + "\n"


class Repo:
    def __init__(self, tmp):
        self.dir = tmp
        self.git("init", "-q", "-b", "main")
        for k, v in (("user.email", "t@example.com"), ("user.name", "t"), ("core.autocrlf", "false")):
            self.git("config", k, v)

    def git(self, *args, check=True):
        return subprocess.run(["git"] + list(args), cwd=self.dir, capture_output=True,
                              check=check).stdout.decode("utf-8", "replace")

    def write(self, path, text, raw=False):
        full = os.path.join(self.dir, path)
        os.makedirs(os.path.dirname(full) or self.dir, exist_ok=True)
        with open(full, "wb") as f:
            f.write(text if raw else text.encode("utf-8"))

    def commit(self, msg="c"):
        self.git("add", "-A")
        self.git("commit", "-qm", msg)

    def page(self, body):
        self.write("page.html", PAGE_HEAD + body + PAGE_TAIL)
        return "page.html"

    def run(self, *args, env=None):
        res = subprocess.run([sys.executable, CHECK_PAGE] + list(args), cwd=self.dir,
                             capture_output=True, env=env)
        return res.returncode, res.stdout.decode("utf-8", "replace")

    def entries(self, *args):
        code, out = self.run("--list", "--json", *args)
        assert code == 0, out
        return {e["path"]: e for e in json.loads(out)}

    def missing(self, body="", *args):
        page = self.page(body)
        code, out = self.run(page, "--json", "--exclude", "page.html", *args)
        data = json.loads(out)
        return code, data, [(m["file"], m["kind"], m["line"]) for m in data["missing"]]


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()


class TestClassification(Base):
    def test_c_comments_and_pointer_lines(self):
        r = self.repo
        r.write("a.c", "/* header\n * old */\nint f(int x)\n{\n    return x;\n}\n")
        r.commit()
        r.write("a.c", "/* header\n * new text\n   looks = like(code); */\nint f(int x)\n{\n"
                       "    int *p = &x;\n    *p = 5;\n    /* c */ int y = 1;\n"
                       "    int z; /* trailing\n       continued = 1; */\n    // note\n    return x;\n}\n")
        _, _, miss = r.missing()
        self.assertEqual(sorted(l for _, _, l in miss),
                         sorted(["int *p = &x;", "*p = 5;", "/* c */ int y = 1;", "int z; /* trailing"]))

    def test_comment_inside_multiline_macro(self):
        r = self.repo
        r.write("m.h", "#define LIST \\\n    X(a) \\\n    X(b)\n")
        r.commit()
        r.write("m.h", "#define LIST \\\n    /* explains the list \\\n     * order */ \\\n    X(a) \\\n    X(c)\n")
        _, _, miss = r.missing()
        self.assertEqual(sorted((k, l) for _, k, l in miss), [("add", "X(c)"), ("del", "X(b)")])

    def test_reindent_only_lines_are_unchanged_in_c(self):
        r = self.repo
        r.write("r.c", "void f(void)\n{\n    g();\n}\n")
        r.commit()
        r.write("r.c", "void f(void)\n{\n    if (ok) {\n        g();\n    }\n}\n")
        _, _, miss = r.missing()
        self.assertEqual(miss, [("r.c", "add", "if (ok) {")])

    def test_python_docstrings_and_strings(self):
        r = self.repo
        r.write("b.py", "def g():\n    return 1\n")
        r.commit()
        r.write("b.py", 'def g(n):\n    """Doc.\n\n    text = 1\n    """\n    # comment\n'
                        '    sql = """\n    SELECT 1\n    """\n    return n\n')
        _, _, miss = r.missing()
        self.assertEqual(sorted((k, l) for _, k, l in miss), sorted([
            ("del", "def g():"), ("del", "return 1"), ("add", "def g(n):"), ("add", 'sql = """'),
            ("add", "SELECT 1"), ("add", '"""'), ("add", "return n")]))

    def test_python_that_does_not_parse_uses_fallback(self):
        r = self.repo
        r.write("c.py", "x = 1\n")
        r.commit()
        r.write("c.py", 'SQL = """\nSELECT 1\n"""\ndef f(x:\n    return x + 1\n')
        _, _, miss = r.missing()
        lines = [l for _, _, l in miss]
        self.assertIn("return x + 1", lines)
        self.assertIn("def f(x:", lines)

    def test_whitespace_and_crlf_only(self):
        r = self.repo
        r.write("w.c", "int a;\nint b;\n")
        r.write("w.py", "if x:\n    y = 1\n")
        r.commit()
        r.write("w.c", b"int  a;\r\nint b;   \r\n", raw=True)
        r.write("w.py", "if x:\n        y = 1\n")
        e = r.entries()
        self.assertEqual(e["w.c"]["skipped"], "whitespace only")
        self.assertEqual(e["w.py"]["code_lines"], 2)       # indentation is meaning in Python

    def test_yaml_only_with_ext(self):
        r = self.repo
        r.write("ci.yml", "a: 1\n")
        self.assertEqual(r.entries()["ci.yml"]["skipped"], "not source")   # listed as context only
        e = r.entries("--ext", "yml")["ci.yml"]
        self.assertEqual((e["skipped"], e["code_lines"]), (None, 1))


class TestCoverage(Base):
    def test_per_file_and_repeats(self):
        r = self.repo
        r.write("a.c", "void f(void)\n{\n}\n")
        r.write("b.c", "void g(void)\n{\n}\n")
        r.commit()
        r.write("a.c", "void f(void)\n{\n    x++;\n    x++;\n}\n")
        r.write("b.c", "void g(void)\n{\n    y++;\n}\n")
        body = listing("a.c", [("add", "    x++;")]) + listing("b.c", [("add", "    x++;"), ("add", "    y++;")])
        code, data, miss = r.missing(body)
        self.assertEqual(code, 1)
        self.assertEqual(miss, [("a.c", "add", "x++;")])

    def test_redacted_secret(self):
        r = self.repo
        r.write("cfg.py", 'TOKEN = "abc123"\nURL = "x"\n')
        code, data, miss = r.missing(listing("cfg.py", [("add", 'TOKEN = "•••"'), ("add", 'URL = "x"')]))
        self.assertEqual((code, miss), (0, []), data)
        _, _, miss = r.missing(listing("cfg.py", [("add", 'KEY = "•••"'), ("add", 'URL = "x"')]))
        self.assertEqual(miss, [("cfg.py", "add", 'TOKEN = "abc123"')])

    def test_file_without_listing(self):
        r = self.repo
        r.write("a.c", "int a;\n")
        _, data, miss = r.missing()
        self.assertTrue(any(p.startswith("no listing for a.c") for p in data["problems"]))

    def test_grouped_head_names_both_files(self):
        r = self.repo
        r.write("m.c", "int a;\n")
        r.write("m.h", "extern int b;\n")
        code, data, miss = r.missing(listing("m.c / .h", [("add", "int a;"), ("add", "extern int b;")]))
        self.assertEqual((code, miss), (0, []), data)

    def test_prototype_covered_by_definition_but_not_return(self):
        r = self.repo
        r.write("a.h", "int f(int x);\n")
        r.write("a.c", "int f(int x)\n{\n    return x;\n}\n")
        r.commit()
        r.write("a.h", "int f(int x, int y);\n")
        r.write("a.c", "int f(int x, int y)\n{\n    return compute(x);\n}\n")
        body = listing("a.c", [("del", "int f(int x)"), ("add", "int f(int x, int y)"),
                               ("del", "    return x;"), ("ctx", "    int compute(int v)")])
        _, _, miss = r.missing(body)
        self.assertEqual(miss, [("a.c", "add", "return compute(x);")])

    def test_rename_and_delete(self):
        r = self.repo
        r.write("old.c", "int a;\nint b;\nint c;\nint d;\n")
        r.write("gone.c", "int e;\n")
        r.write("moved.c", "int g;\nint h;\nint i;\nint j;\n")
        r.commit()
        r.git("mv", "old.c", "new.c")
        r.git("mv", "moved.c", "moved2.c")
        r.write("moved2.c", "int g;\nint h;\nint i;\nint k;\n")
        r.git("rm", "-q", "gone.c")
        e = r.entries()
        self.assertEqual(e["new.c"]["skipped"], "renamed only")
        self.assertEqual(e["gone.c"]["skipped"], "deleted")
        self.assertEqual(e["moved2.c"]["code_lines"], 2)
        _, _, miss = r.missing(listing("moved2.c", [("del", "int j;"), ("add", "int k;")]))
        self.assertEqual(miss, [])


class TestRepositoryStates(Base):
    def test_unicode_path(self):
        r = self.repo
        r.write("ü dir/ça.c", "int a;\n")
        self.assertIn("ü dir/ça.c", r.entries())

    def test_no_commits(self):
        r = self.repo
        r.write("a.c", "int a;\n")
        self.assertEqual(r.entries()["a.c"]["status"], "new")

    def test_base_covers_committed_changes(self):
        r = self.repo
        r.write("a.c", "int a;\n")
        r.commit()
        base = r.git("rev-parse", "HEAD").strip()
        r.write("a.c", "int a;\nint b;\n")
        r.commit()
        self.assertNotIn("a.c", r.entries())
        self.assertEqual(r.entries("--base", base)["a.c"]["code_lines"], 1)

    def test_merge_conflict_stops(self):
        r = self.repo
        r.write("a.c", "int a;\n")
        r.commit()
        r.git("checkout", "-q", "-b", "other")
        r.write("a.c", "int b;\n")
        r.commit()
        r.git("checkout", "-q", "main")
        r.write("a.c", "int c;\n")
        r.commit()
        r.git("merge", "-q", "other", check=False)
        code, out = r.run("--list")
        self.assertEqual(code, 3)
        self.assertIn("merge conflict", out)

    def test_generated_vendored_binary(self):
        r = self.repo
        r.write("vendor/lib.c", "int v;\n")
        r.write("gen.go", "// Code generated by tool. DO NOT EDIT.\npackage x\n")
        r.write("attr.c", "int a;\n")
        r.write(".gitattributes", "attr.c linguist-generated\n")
        r.write("bin.c", b"int\0x;\n", raw=True)
        e = r.entries()
        for p in ("vendor/lib.c", "gen.go", "attr.c"):
            self.assertEqual(e[p]["skipped"], "generated/vendored", p)
        self.assertEqual(e["bin.c"]["skipped"], "binary")
        self.assertIsNone(r.entries("--include-generated")["vendor/lib.c"]["skipped"])

    def test_non_utf8_console(self):
        r = self.repo
        r.write("çğü.c", "int a;\n")
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        code, out = r.run("--list", env=env)
        self.assertEqual(code, 0, out)

    def test_usage_errors(self):
        code, out = self.repo.run("missing.html")
        self.assertEqual((code, "page not found" in out), (2, True), out)
        with tempfile.TemporaryDirectory() as plain:     # not a git repository
            res = subprocess.run([sys.executable, CHECK_PAGE, "--list"], cwd=plain, capture_output=True)
            self.assertEqual(res.returncode, 2)
            self.assertIn(b"not inside a git working tree", res.stdout)
        code, out = self.repo.run("--help")
        self.assertEqual((code, "Usage" in out), (0, True))

    def test_unknown_ext(self):
        code, out = self.repo.run("--list", "--ext", "foo")
        self.assertEqual(code, 2)


class TestPageRules(Base):
    def test_callouts_must_match_notes(self):
        r = self.repo
        r.write("a.c", "int a;\n")
        _, data, _ = r.missing(listing("a.c", [("add", "int a;", 2)], notes=[1]))
        self.assertTrue(any("not numbered" in p for p in data["problems"]))
        self.assertTrue(any("vs notes" in p for p in data["problems"]))

    def test_width_rules(self):
        r = self.repo
        r.write("page.html", "<style>.listing pre { overflow-x: auto; }</style>" + listing("x.c", []))
        code, out = r.run("page.html", "--exclude", "page.html")
        self.assertEqual(code, 1)
        self.assertIn("pre-wrap", out)

    def test_xref(self):
        r = self.repo
        r.write("a.c", "int run(void)\n{\n    return 1;\n}\n")
        body = ('<h3 data-fn="run"><code>run()</code></h3>'
                + listing("a.c", [("add", "int run(void)"), ("add", "    return 1;")]))
        page = r.page(body.replace("</main>", ""))
        code, out = r.run(page, "--xref", "--exclude", "page.html")
        self.assertIn("has no id", out)
        self.assertIn("xref-snippet", out)


class TestReferenceAndTemplate(Base):
    """The bundled example page must pass the bundled checks against its fixture project."""

    FIXTURE = os.path.join(ROOT, "tests", "fixtures", "reference-example")

    def copy_tree(self, src):
        for dirpath, _, files in os.walk(src):
            for name in files:
                rel = os.path.relpath(os.path.join(dirpath, name), src).replace(os.sep, "/")
                with open(os.path.join(dirpath, name), "rb") as f:
                    self.repo.write(rel, f.read(), raw=True)

    LEVELS = ("low", "medium", "high")

    @staticmethod
    def ref(level):
        return os.path.join(ROOT, "assets", f"reference-{level}.html")

    def test_references_pass_their_own_checks(self):
        r = self.repo
        self.copy_tree(os.path.join(self.FIXTURE, "before"))
        r.commit("before")
        for path in r.git("ls-files").split():
            os.remove(os.path.join(r.dir, path))
        self.copy_tree(os.path.join(self.FIXTURE, "after"))
        for level in self.LEVELS:
            code, out = r.run(self.ref(level), "--exclude", "tests/*", "--xref")
            self.assertEqual(code, 0, f"{level}: {out}")
            res = subprocess.run([sys.executable, CHECK_SVG, self.ref(level)], capture_output=True)
            self.assertEqual(res.returncode, 0, f"{level}: {res.stdout.decode()}")

    def test_levels_follow_the_level_table(self):
        import re
        stats = {}
        for level in self.LEVELS:
            t = open(self.ref(level), encoding="utf-8").read()
            per = [len(re.findall(r'<i class="co">', p)) for p in re.findall(r"<pre>(.*?)</pre>", t, flags=re.S)]
            stats[level] = {"max": max(per), "total": sum(per), "gloss": t.count("<dt>"),
                            "scen": len(re.findall(r"<h3>[A-Z]\.", t)), "level": t}
            self.assertIn(f"Explanation level: <b>{level}</b>", t)
            self.assertIn("The files are explained in this order:", t)      # reading path
            heads = re.findall(r'<h2 id="[^"]+">\d+\. <code>([^<]+)</code>', t)
            self.assertEqual(heads[:3], ["config.py", "retry.py", "export.py"], level)
        low, med, high = (stats[l] for l in self.LEVELS)
        self.assertLessEqual(low["max"], 3)
        self.assertLessEqual(med["max"], 8)
        self.assertLessEqual(high["max"], 12)
        self.assertLess(low["total"], med["total"])
        self.assertLess(med["total"], high["total"])
        self.assertLess(low["gloss"], med["gloss"])
        self.assertLess(med["gloss"], high["gloss"])
        self.assertTrue(1 <= low["scen"] <= 2 and 3 <= med["scen"] <= 5 and 4 <= high["scen"] <= 6)
        self.assertNotIn("<svg", low["level"])          # low: the flow only, no figure

    def test_template_passes_page_rules(self):
        code, out = self.repo.run(os.path.join(ROOT, "assets", "template.html"))
        self.assertEqual(code, 0, out)

    def test_shared_blocks_are_identical(self):
        import re
        read = lambda p: open(os.path.join(ROOT, "assets", p), encoding="utf-8").read()
        snippet, tpl = read("xref-snippet.html"), read("template.html")
        css = lambda t: re.search(r"<style>\n(/\* Layout.*?)</style>", t, flags=re.S).group(1)
        hang = lambda t: re.search(r"<script>\n/\* Hanging indent.*?</script>", t, flags=re.S).group(0)
        for level in self.LEVELS:
            ref = read(f"reference-{level}.html")
            for block in re.findall(r"<style>.*?</style>|<script>.*?</script>", snippet, flags=re.S):
                self.assertIn(block, ref)
                self.assertIn(block, tpl)
            self.assertEqual(css(ref), css(tpl), level)
            self.assertEqual(hang(ref), hang(tpl), level)


class TestSvg(unittest.TestCase):
    def run_svg(self, body, *args):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "p.html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(body)
            res = subprocess.run([sys.executable, CHECK_SVG, p] + list(args), capture_output=True)
            return res.returncode, res.stdout.decode()

    def test_good_and_bad(self):
        good = ('<figure><svg viewBox="0 0 400 100" role="img" aria-label="x">'
                '<text x="10" y="20" font-size="14">ok</text></svg><figcaption>c</figcaption></figure>')
        self.assertEqual(self.run_svg(good)[0], 0)
        code, out = self.run_svg('<svg viewBox="0 0 900 100"><text font-size="10">x</text></svg>')
        self.assertEqual(code, 1)
        self.assertIn("font-size 10", out)
        self.assertEqual(self.run_svg(good + "<p style='font-family: Arial'>", "--forbid-font", "Arial")[0], 1)


if __name__ == "__main__":
    unittest.main()
