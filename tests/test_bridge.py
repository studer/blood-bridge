"""End-to-end tests against the release binary and real Blood Browser, using local HTML."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "bridge"


def run(mode, root, data=""):
    return subprocess.run([BINARY, mode, root], input=data, text=True, cwd=root.parent,
                          capture_output=True, timeout=30, env=dict(os.environ, HOME=str(root)))


def session(root, *calls, mode="offline"):
    requests = [
        ("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                        "clientInfo": {"name": "bridge-test", "version": "1"}}),
        ("notifications/initialized", {}),
        ("tools/list", {}),
        *(("tools/call", {"name": name, "arguments": args}) for name, args in calls),
    ]
    lines = []
    for i, (method, params) in enumerate(requests):
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        if i != 1:
            msg["id"] = i
        lines.append(json.dumps(msg) + "\n")
    proc = run(mode, root, "".join(lines))
    assert proc.returncode == 0, proc.stderr
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert [r["id"] for r in replies] == [0, *range(2, len(requests))], replies
    assert replies[0]["result"]["serverInfo"]["name"] == "blood-bridge"
    return [r["result"] for r in replies[1:]]


class Bridge(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for folder in ("plugins", "fixtures"):
            shutil.copytree(ROOT / folder, self.root / folder)
        (self.root / ".tools").symlink_to(ROOT / ".tools", target_is_directory=True)
        shutil.copy(ROOT / "sites.txt", self.root)
        self.books = self.root / "plugins/books.json"
        self.tool_count = 2 * len(list((ROOT / "plugins").glob("*.json")))

    def test_round_trips(self):
        self.assertEqual(run("check", self.root).returncode, 0)
        for site, q, title in [("books", "LANTERN", "The Lantern"),
                               ("python", "example", "Python Example"),
                               ("quotes", "Eva", "Eva Test"),
                               ("toppreise", "example", "Example Air"),
                               ("bloodbuilds", "editor", "Lantern"),
                               ("awesomeblood", "STUDIO/lantern", "Lantern"),
                               ("bloodbath", "miniature", "Lantern Books")]:
            listing, found, detail = session(self.root, (site+"_search", {"query": q}),
                                            (site+"_get", {"id": site+"-1-0"}))
            self.assertEqual(len(listing["tools"]), self.tool_count)
            self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in listing["tools"]))
            hits = found["structuredContent"]
            self.assertEqual(len(hits["items"]), 1)
            if site == "books":
                self.assertEqual(hits["skipped"], 2)
                self.assertEqual(hits["items"][0]["summary"], "£10.50")
            if site == "quotes":
                self.assertTrue(hits["items"][0]["url"].endswith("/Eva-Test/"))
            doc = detail["structuredContent"]
            if site == "awesomeblood":
                self.assertEqual(hits["skipped"], 2)
                self.assertEqual(hits["items"][0]["summary"], "Studio/lantern · A tiny editor.")
                self.assertEqual(doc["url"], "https://awesome-blood.com/written-in-blood/Studio/lantern/")
                self.assertEqual(doc["body"], "Stars: 17\nLicense: MIT")
            if site == "bloodbuilds":
                self.assertEqual(hits["skipped"], 1)
                self.assertEqual(doc["url"], "https://bloodbuilds.com/tools/lantern")
                self.assertEqual(doc["body"], "A sample editor with syntax highlighting.")
            if site == "bloodbath":
                self.assertEqual(doc["url"], "https://bloodbath.sh/llms-full.txt")
                self.assertIn("https://example.org/project", doc["body"])
                self.assertNotIn("Tiny Editor", doc["body"])
            if site == "toppreise":
                self.assertEqual(hits["skipped"], 2)
                self.assertEqual(hits["items"][0]["summary"], "from CHF 94.00")
                self.assertEqual(doc["body"], "3 offers from CHF 94.00 incl. shipping costs CHF 89.00 plus shipping costs")
            self.assertEqual(doc["title"], title)
            self.assertEqual(doc["url"], hits["items"][0]["url"])
            self.assertEqual(json.loads(detail["content"][0]["text"]), doc)

    def test_personal_library_and_host_approval(self):
        folder = self.root / ".blood-bridge"
        folder.mkdir(mode=0o700)
        (folder / "plugins").mkdir()
        plugin = json.loads(self.books.read_text())
        plugin.update(id="library", host="books.example.org")
        file = folder / "plugins/library.json"
        file.write_text(json.dumps(plugin))
        shutil.copytree(self.root / "fixtures/books", self.root / "fixtures/library")
        policy = folder / "library.json"
        self.assertNotIn("library_search", [t["name"] for t in session(self.root)[0]["tools"]])
        policy.write_text(json.dumps(dict(disabled=["books"], approved=["library books.example.org"])))
        listing, result = session(self.root, ("library_search", {"query": "Lantern"}))
        self.assertIn("library_get", [t["name"] for t in listing["tools"]])
        self.assertNotIn("books_search", [t["name"] for t in listing["tools"]])
        self.assertEqual(result["structuredContent"]["items"][0]["title"], "The Lantern")
        plugin["host"] = "changed.example.org"
        file.write_text(json.dumps(plugin))
        self.assertNotIn("library_search", [t["name"] for t in session(self.root)[0]["tools"]])
        policy.write_text(json.dumps(dict(disabled=[p.stem for p in (self.root / "plugins").glob("*.json")])))
        # The Blood MCP catalog omits the tools capability if no tools exist.
        init = dict(jsonrpc="2.0", id=1, method="initialize", params=dict(
            protocolVersion="2025-11-25", capabilities={}, clientInfo=dict(name="test", version="1")))
        proc = run("offline", self.root, json.dumps(init) + "\n")
        self.assertNotIn("tools", json.loads(proc.stdout)["result"]["capabilities"])
        policy.write_text("{")
        self.assertNotEqual(run("offline", self.root).returncode, 0)

    def test_new_site_no_recompile(self):
        p = json.loads(self.books.read_text())
        p.update(id="demo", host="demo.example.org")
        p["search"]["title"] = ".alternative, h3 a"
        (self.root / "plugins/demo.json").write_text(json.dumps(p))
        self.assertNotEqual(run("check", self.root).returncode, 0)
        self.assertEqual(len(session(self.root)[0]["tools"]), self.tool_count)
        with (self.root / "sites.txt").open("a") as f:
            f.write("demo demo.example.org\n")
        shutil.copytree(self.root / "fixtures/books", self.root / "fixtures/demo")
        listing, found, detail = session(self.root, ("demo_search", {"query": "lantern"}),
                                        ("demo_get", {"id": "demo-1-0"}))
        self.assertEqual(len(listing["tools"]), self.tool_count + 2)
        self.assertEqual(found["structuredContent"]["items"][0]["url"],
                         "https://demo.example.org/catalogue/lantern/index.html")
        self.assertEqual(detail["structuredContent"]["title"], "The Lantern")

    def test_isolated_live_contexts_without_network(self):
        # Use the real pipe and session lifecycle with a synthetic same-origin page.
        for name in ("first", "second"):
            plugin = json.loads(self.books.read_text())
            plugin.update(id=name, host="shared.example.org")
            (self.root / f"plugins/{name}.json").write_text(json.dumps(plugin))
            with (self.root / "sites.txt").open("a") as f:
                f.write(f"{name} shared.example.org\n")
        (self.root / "fetch.js").write_text("""
            (() => {
                const n = Number(localStorage.getItem("visits") || 0) + 1
                localStorage.setItem("visits", String(n))
                return '<article class="product_pod"><h3><a href="/catalogue/test/">Visit '
                     + n + '</a></h3></article>'
            })()
        """)
        a = ("first_search", {"query": "visit"})
        b = ("second_search", {"query": "visit"})
        fresh = ("first_search", {"query": "visit", "fresh": True})
        _, one, two, other, new, stale, kept = session(
            self.root, a, a, b, fresh, ("first_get", {"id": "first-2-0"}), b, mode="serve")
        hits = [item["structuredContent"]["items"][0] for item in (one, two, other, new, kept)]
        self.assertEqual([hit["title"] for hit in hits],
                         ["Visit 1", "Visit 2", "Visit 1", "Visit 1", "Visit 2"])
        self.assertEqual(hits[3]["id"], "first-3-0")
        self.assertTrue(stale["isError"])
        self.assertIn("latest successful search", stale["content"][0]["text"])
        again = session(self.root, a, mode="serve")[1]
        self.assertEqual(again["structuredContent"]["items"][0]["title"], "Visit 1")

    def test_invalid_plugin_isolated(self):
        saved = self.books.read_text()
        bad = ["{", " " * 8200, saved.replace('"version": 1', '"version": 2'),
               json.dumps(dict(json.loads(saved), examples=["same", "same"])),
               json.dumps(dict(json.loads(saved), examples=["1", "2", "3", "4"])),
               json.dumps(dict(json.loads(saved), name="x" * 31)),
               json.dumps(dict(json.loads(saved), coverage="<script>")),
               saved.replace('"version": 1', '"version": 1, "max_html_bytes": 1000001'),
               saved.replace('"version": 1', '"version": 1, "max_html_bytes": 0'),
               saved.replace('"books"', '"wrong"'), saved.replace('"books"', '"é"'),
               saved.replace('"path": "/"', '"path": "//elsewhere.com"'),
               saved.replace('"rows":', '"script":"x","rows":'),
               saved.replace('"link": "h3 a"', '"link": ""'),
               saved.replace('books.toscrape.com', '127.0.0.1')]
        for sample in bad:
            with self.subTest(sample=sample[:60]):
                self.books.write_text(sample)
                result = run("check", self.root)
                self.assertEqual(result.returncode, 1, result)
                self.assertIn("books.json", result.stderr)
                self.assertEqual(len(session(self.root)[0]["tools"]), self.tool_count - 2)

    def test_public_mode_rejects_sign_in_selectors(self):
        shutil.copy(ROOT / "authenticated/runbox.json", self.root / "plugins")
        with (self.root / "sites.txt").open("a") as allow:
            allow.write("\nrunbox runbox.com\n")
        result = run("check", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("dedicated Runbox command", result.stderr)
        self.assertEqual(len(session(self.root)[0]["tools"]), self.tool_count)

    def test_json_index_is_local_scoped_and_bounded(self):
        path = self.root / "fixtures/awesomeblood/search.json"
        entries = json.loads(path.read_text())
        (self.root / ".tools").unlink()  # offline JSON searches need no browser
        search = ("awesomeblood_search", {"query": "editor"})
        missing = ("awesomeblood_search", {"query": "unknown"})
        _, first, empty = session(self.root, search, missing)
        self.assertEqual(first["structuredContent"]["items"][0]["title"], "Lantern")
        self.assertEqual(empty["structuredContent"]["items"], [])
        path.write_text(json.dumps(entries * 12).ljust(1700000))
        hits = session(self.root, search)[1]["structuredContent"]
        self.assertTrue(hits["limited"])
        self.assertEqual(len(hits["items"]), 10)
        path.write_text("[]")
        self.assertEqual(session(self.root, search)[1]["structuredContent"]["items"], [])
        for bad in ["[", "{}", "<p>Blocked</p>", "[null]", json.dumps(entries[:2]),
                    json.dumps(entries).ljust(2500001)]:
            path.write_text(bad)
            self.assertTrue(session(self.root, search)[1]["isError"])
        plugin = self.root / "plugins/awesomeblood.json"
        data = json.loads(plugin.read_text())
        data["search"].update(parameter="q", empty_text="No results")
        plugin.write_text(json.dumps(data))
        self.assertNotEqual(run("check", self.root).returncode, 0)

    def test_bloodbuilds_empty_vs_unexpected_page(self):
        page = self.root / "fixtures/bloodbuilds/search.html"
        call = ("bloodbuilds_search", {"query": "unknown"})
        page.write_text('<main><div class="empty"><h2>No results for “unknown”.</h2>'
                        '<p>Built something with Blood? List it here.</p></div></main>')
        self.assertEqual(session(self.root, call)[1]["structuredContent"]["items"], [])
        page.write_text('<main><div class="empty"><p>Site unavailable</p></div></main>')
        self.assertTrue(session(self.root, call)[1]["isError"])

    def test_catalogue_sections_limits_and_ids(self):
        # No browser needed for an offline catalogue, including its detail reads.
        (self.root / ".tools").unlink()
        search = ("bloodbath_search", {"query": "EDITOR"})
        get = ("bloodbath_get", {"id": "bloodbath-1-1"})
        _, found, second, foreign, missing, stale = session(
            self.root, search, get, ("bloodbath_get", {"id": "books-1-0"}),
            ("bloodbath_search", {"query": "outside"}), get)
        self.assertEqual(len(found["structuredContent"]["items"]), 2)
        self.assertIn("Type: Guide", second["structuredContent"]["body"])
        self.assertTrue(foreign["isError"] and stale["isError"])
        self.assertEqual(missing["structuredContent"]["items"], [])
        page = self.root / "fixtures/bloodbath/search.md"
        page.write_text("## All entries\n" + "#### Editor\n- Description: " + "a" * 5100 +
                        "\n" + "#### Editor\n- Description: More\n" * 10)
        _, found, first = session(self.root, search, ("bloodbath_get", {"id": "bloodbath-1-0"}))
        self.assertTrue(found["structuredContent"]["limited"])
        self.assertEqual(len(found["structuredContent"]["items"]), 10)
        self.assertTrue(first["structuredContent"]["truncated"])
        for data in ("<html>Access denied</html>", "## All entries\n#### Item\nNo description",
                     "## All entries\n#### Editor\n- Description: " + "a" * 500001):
            page.write_text(data)
            self.assertTrue(session(self.root, search)[1]["isError"])

    def test_toppreise_limits_and_verification_page(self):
        path = self.root / "fixtures/toppreise/search.html"
        call = ("toppreise_search", {"query": "Air"})
        html = path.read_text()
        path.write_text(html.ljust(425000))
        self.assertEqual(len(session(self.root, call)[1]["structuredContent"]["items"]), 1)
        path.write_text(html.ljust(1000001))
        self.assertTrue(session(self.root, call)[1]["isError"])
        path.write_text("<h1>Quick check</h1>")
        self.assertTrue(session(self.root, call)[1]["isError"])
        path.write_text(html)
        missing = ("toppreise_search", {"query": "unlisted"})
        self.assertEqual(session(self.root, missing)[1]["structuredContent"]["items"], [])

    def test_extraction_uses_stdin_and_keeps_page_script_inert(self):
        (self.root / ".tools").unlink()  # temporary symlink only
        (self.root / ".tools").mkdir()
        wrapper = self.root / ".tools/blood-browser"
        wrapper.write_text(f"""#!/bin/sh
case "$*" in
  *private-query*|*private-text*|*www.python.org*) exit 1 ;;
esac
exec "{ROOT}/.tools/blood-browser" "$@"
""")
        wrapper.chmod(0o700)
        page = self.root / "fixtures/python/search.html"
        page.write_text(page.read_text().replace("Test release",
            'private-text<script>throw Error("inert")</script>'))
        _, found = session(self.root, ("python_search", {"query": "private-query"}))
        self.assertEqual(found["structuredContent"]["items"][0]["summary"], "private-text")

    def test_empty_vs_layout_change(self):
        page = self.root / "fixtures/python/search.html"
        page.write_text('<ul class="list-recent-events"><li>No results found.</li></ul>')
        call = ("python_search", {"query": "missing"})
        self.assertEqual(session(self.root, call)[1]["structuredContent"]["items"], [])
        for html in ("<h1>Please sign in</h1>", '<ul class="list-recent-events"><li>Oops</li></ul>'):
            page.write_text(html)
            self.assertTrue(session(self.root, call)[1]["isError"])

    def test_stale_foreign_and_arbitrary_references(self):
        call = ("books_get", {"id": "books-1-0"})
        _, first, foreign, arbitrary, empty, stale, blank, extra = session(
            self.root, ("books_search", {"query": "lantern"}),
            ("quotes_get", call[1]), ("books_get", {"id": "https://example.org/"}),
            ("books_search", {"query": "absent"}), call,
            ("books_search", {"query": "  "}), ("books_search", {"query": "q", "url": "/"}))
        self.assertTrue(first["structuredContent"]["items"])
        self.assertEqual(empty["structuredContent"]["items"], [])
        for r in [foreign, arbitrary, stale, blank, extra]:
            self.assertTrue(r["isError"])

    def test_caps_and_detail_drift(self):
        page = self.root / "fixtures/books/search.html"
        page.write_text(page.read_text() * 15)
        (page.parent / "detail.html").write_text("<h1>Changed</h1>")
        _, hits, detail = session(self.root, ("books_search", {"query": "lantern"}),
                                  ("books_get", {"id": "books-1-0"}))
        self.assertEqual(len(hits["structuredContent"]["items"]), 10)
        self.assertTrue(hits["structuredContent"]["limited"])
        self.assertTrue(detail["isError"])


if __name__ == "__main__":
    unittest.main()
