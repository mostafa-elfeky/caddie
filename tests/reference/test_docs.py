from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from caddie.reference import docs
from caddie.serving import nav
from caddie.serving import web_assets


class DocsCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.patches = [
            patch.object(docs.project, "ROOT", self.root),
            patch.object(docs.project, "CONFIG", {"docs": {"root": "docs", "pinned": []}}),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    def test_default_root_and_missing_folder_are_an_empty_state(self):
        with patch.object(docs.project, "CONFIG", {}):
            result = docs.catalogue()
        self.assertEqual("docs", result["root"])
        self.assertFalse(result["exists"])
        self.assertEqual([], result["files"])
        page = web_assets.PAGES["docs"].read_text()
        self.assertIn("No documentation folder", page)

    def test_catalogue_preserves_subfolders_titles_changes_and_pins(self):
        (self.root / "docs/features").mkdir(parents=True)
        (self.root / "docs/features/reader.md").write_text("# Reader page\nBody")
        (self.root / "docs/filename-only.md").write_text("No heading")
        (self.root / "README.md").write_text("# Project readme")
        with patch.object(docs.project, "CONFIG", {"docs": {"root": "docs", "pinned": ["README.md"]}}):
            result = docs.catalogue()
        self.assertEqual(3, result["count"])
        by_path = {item["path"]: item for item in result["files"]}
        self.assertEqual("Reader page", by_path["docs/features/reader.md"]["title"])
        self.assertEqual("filename-only", by_path["docs/filename-only.md"]["title"])
        self.assertEqual("features/reader.md", by_path["docs/features/reader.md"]["relative"])
        self.assertTrue(by_path["docs/features/reader.md"]["changed"].endswith("Z"))
        self.assertEqual("pinned", by_path["README.md"]["group"])

    def test_searches_filename_title_and_matching_body_line(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/one.md").write_text("# Special title\nalpha\nNeedle on this line\n")
        body = docs.search("needle")
        self.assertEqual(1, len(body["results"]))
        self.assertEqual(3, body["results"][0]["line"])
        self.assertEqual("Needle on this line", body["results"][0]["match"])
        self.assertEqual(1, len(docs.search("special title")["results"]))
        self.assertEqual(1, len(docs.search("one.md")["results"]))

    def test_traversal_absolute_symlink_and_non_markdown_are_refused(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/good.md").write_text("safe")
        (self.root / "docs/plain.txt").write_text("not documentation")
        outside = self.root / "outside.md"
        outside.write_text("private")
        (self.root / "docs/escape.md").symlink_to(outside)
        for request in ("../outside.md", str(outside), "docs/escape.md", "docs/plain.txt"):
            with self.subTest(request=request), self.assertRaises(ValueError):
                docs.read(request)
        self.assertEqual("safe", docs.read("docs/good.md")["content"])

    def test_hostile_html_code_and_javascript_link_are_visible_but_inert(self):
        source = '<script>alert(1)</script>\n\n```html\n<img src=x onerror=alert(1)>\n```\n\n[attack](javascript:alert(1))'
        rendered = docs.render_markdown(source)
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", rendered)
        self.assertNotIn('href="javascript:', rendered)
        self.assertIn("[attack](javascript:alert(1))", rendered)

    def test_supported_block_constructs_render(self):
        rendered = docs.render_markdown("""# Heading

- item

| A | B |
| --- | --- |
| 1 | 2 |

```py
print('x')
```

> quoted

**bold** and *italic* with `code` and [safe](https://example.com)

---
""")
        for markup in ("<h1>", "<ul>", "<table>", "<pre", "<blockquote>",
                       "<strong>", "<em>", "<code>", '<a href="https://example.com">', "<hr>"):
            self.assertIn(markup, rendered)

    def test_fence_attributes_do_not_swallow_the_trailing_paragraph(self):
        rendered = docs.render_markdown('a\n\n```html title=x\ncode\n```\n\nb\n')
        self.assertIn('data-language="html"', rendered)
        self.assertIn('<p>b</p>', rendered)

    def test_unterminated_fence_keeps_the_content_before_it(self):
        rendered = docs.render_markdown('before\n\n```py\ncode\n')
        self.assertIn('<p>before</p>', rendered)
        self.assertIn('<pre data-language="py"><code>code', rendered)

    def test_docs_is_in_shared_navigation(self):
        self.assertIn(("/docs", "Docs", "docs"), nav.ITEMS)



class MermaidTest(unittest.TestCase):
    """The renderer emits a code listing; the page is what draws it."""

    PAGE = web_assets.PAGES['docs'].read_text()

    def test_a_mermaid_fence_is_still_labelled_for_the_page_to_find(self):
        html = docs.render_markdown('```mermaid\nflowchart TD\n  A --> B\n```\n')
        self.assertIn('data-language="mermaid"', html)

    def test_the_diagram_source_is_escaped_like_any_other_code(self):
        html = docs.render_markdown(
            '```mermaid\nflowchart TD\n  A["<script>alert(1)</script>"]\n```\n')
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)

    def test_the_library_is_pinned_and_loaded_only_when_a_document_needs_it(self):
        """An unpinned CDN import is a silent upgrade on someone else's
        schedule, and loading it eagerly costs every reader who opens a
        document with no diagram in it."""
        self.assertIn('mermaid@11.6.0', self.PAGE)
        self.assertIn('if(!blocks.length) return;', self.PAGE)

    def test_the_diagram_source_may_not_inject_html_or_run_anything(self):
        self.assertIn("securityLevel:'strict'", self.PAGE)

    def test_a_failed_load_leaves_the_listing_it_already_had(self):
        """Offline, or with the CDN blocked, the block must stay readable."""
        self.assertIn("catch(error){ blocks.forEach(", self.PAGE)

if __name__ == "__main__":
    unittest.main()
