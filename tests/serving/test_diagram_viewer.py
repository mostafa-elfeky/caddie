import json
import re
import subprocess
import unittest
from pathlib import Path
from caddie import PACKAGE_DIR
from caddie.serving import web_assets


DOCS = web_assets.PAGES["docs"].read_text()
HOME = web_assets.PAGES["home"].read_text()
VIEWER = web_assets.ASSETS["/diagram-viewer.js"].read_text()
VIEWER_CSS = web_assets.ASSETS["/diagram-viewer.css"].read_text()
SERVE = (PACKAGE_DIR / "serving" / "serve.py").read_text()


class WideDocumentationTest(unittest.TestCase):
    def test_prose_keeps_its_measure_while_wide_content_uses_the_panel(self):
        self.assertIn(".markdown { width:100%; margin:0", DOCS)
        self.assertIn(
            ".markdown > :where(h1,h2,h3,h4,h5,h6,p,ul,ol,blockquote,hr) { max-width:75ch; }",
            DOCS,
        )
        breakout = DOCS[DOCS.index(".markdown > pre"):DOCS.index(".markdown pre {")]
        for selector in ("pre", "table", "svg", "img", ".diagram"):
            self.assertIn(selector, breakout)
        self.assertIn("width:100%; max-width:100%; margin-inline:0", breakout)
        self.assertNotIn("calc((100% - 100cqi) / 2)", breakout)

    def test_wide_content_and_blockquotes_reset_inline_ua_margins(self):
        breakout = DOCS[DOCS.index(".markdown > pre"):DOCS.index(".markdown pre {")]
        for selector in ("pre", "table", ".diagram"):
            self.assertIn(selector, breakout)
        self.assertIn("margin-inline:0", breakout)
        blockquote = DOCS[DOCS.index(".markdown blockquote {"):DOCS.index(".markdown table {")]
        self.assertIn("margin:22px 0", blockquote)

    def test_inline_code_can_wrap_without_changing_preformatted_code(self):
        inline_code = DOCS[DOCS.index(".markdown code {"):DOCS.index(".markdown > pre")]
        self.assertIn("overflow-wrap:anywhere", inline_code)
        pre_code = DOCS[DOCS.index(".markdown pre code {"):DOCS.index(".diagram {")]
        self.assertIn("white-space:pre", pre_code)

    def test_mermaid_uses_natural_width_until_the_panel_is_the_limit(self):
        self.assertIn("width:min(100%, var(--diagram-natural-width, 100%)) !important", DOCS)
        renderer = DOCS[DOCS.index("async function drawDiagrams"):DOCS.index("function breaks")]
        self.assertIn("const naturalWidth=drawing.viewBox.baseVal.width", renderer)
        self.assertIn("setProperty('width','min(100%, var(--diagram-natural-width))','important')", renderer)
        self.assertIn("setProperty('max-width','none','important')", renderer)

    def test_wide_content_scrolls_inside_the_reader_not_the_page(self):
        self.assertIn(".document { container-type:inline-size", DOCS)
        self.assertIn(".markdown pre { overflow:auto", DOCS)
        self.assertIn(".diagram {", DOCS)
        self.assertIn("overflow-x:auto", DOCS[DOCS.index(".diagram {"):DOCS.index(".diagram svg")])


class SharedDiagramViewerTest(unittest.TestCase):
    def test_body_state_and_opener_classes_are_distinct_and_svg_safe(self):
        body_state = re.search(
            r"document\.body\.classList\.add\('([^']+)'\)", VIEWER,
        ).group(1)
        control_class = re.search(
            r"control\.className = '([^']+)'", VIEWER,
        ).group(1)
        self.assertNotEqual(body_state, control_class)
        self.assertIn("document.body.classList.remove('%s')" % body_state, VIEWER)
        self.assertIn('.%s > svg' % control_class, VIEWER_CSS)
        selectors = [
            selector.strip()
            for selector in re.findall(r'([^{}]+)\{[^{}]*\}', VIEWER_CSS)
            if '.%s' % body_state in selector
        ]
        self.assertTrue(selectors)
        self.assertFalse(
            any(re.search(r'\.%s\s+.*\bsvg\b' % re.escape(body_state), selector)
                for selector in selectors),
            'body viewer state must not style descendant SVGs',
        )

    def test_clone_ids_and_style_text_use_one_prefix_safe_rewriter(self):
        helper = VIEWER[VIEWER.index("function escapePattern"):VIEWER.index("function readonlyClone")]
        fixture = """
const ids = new Map([
  ['diagram-x-1', 'viewer-diagram-x-1'],
  ['diagram-x-11', 'viewer-diagram-x-11'],
]);
const rewrite = idRewriter(ids);
console.log(JSON.stringify(rewrite('#diagram-x-1 .edgePath .path,#diagram-x-11 .messageLine0{marker-end:url(#diagram-x-11)}')));
"""
        result = subprocess.run(
            ['node', '-e', helper + fixture], check=True, capture_output=True, text=True,
        )
        self.assertEqual(
            '#viewer-diagram-x-1 .edgePath .path,#viewer-diagram-x-11 .messageLine0'
            '{marker-end:url(#viewer-diagram-x-11)}',
            json.loads(result.stdout),
        )
        clone = VIEWER[VIEWER.index("function readonlyClone"):VIEWER.index("function open(")]
        self.assertIn("const identified = [clone, ...clone.querySelectorAll('[id]')]", clone)
        self.assertIn("node.id = old ? replacement", clone)
        self.assertNotIn("clone.removeAttribute('id')", clone)
        self.assertIn("node.textContent = rewrite(node.textContent)", clone)

    def test_opener_is_an_accessibly_named_icon_without_text(self):
        attach = VIEWER[VIEWER.index("function attach"):VIEWER.index("window.DiagramViewer")]
        self.assertIn('<svg viewBox="0 0 24 24" aria-hidden="true"', attach)
        self.assertNotIn("control.textContent", attach)
        self.assertIn("control.setAttribute('aria-label', label)", attach)
        self.assertIn("control.title = label", attach)
        opener = VIEWER_CSS[VIEWER_CSS.index('.diagram-viewer-open {'):
                            VIEWER_CSS.index('.diagram-viewer-open:hover')]
        self.assertIn('width: 30px', opener)
        self.assertIn('height: 30px', opener)

    def test_clone_wrapper_has_only_the_explicit_scope_classes(self):
        helper = VIEWER[VIEWER.index("function scopeClasses"):VIEWER.index("function cloneWrapper")]
        fixture = """
console.log(JSON.stringify({none: scopeClasses(), one: scopeClasses('drawing'),
  many: scopeClasses('drawing high-contrast')}));
"""
        result = subprocess.run(
            ['node', '-e', helper + fixture], check=True, capture_output=True, text=True,
        )
        self.assertEqual(
            {'none': [], 'one': ['drawing'], 'many': ['drawing', 'high-contrast']},
            json.loads(result.stdout),
        )
        wrapper = VIEWER[VIEWER.index("function cloneWrapper"):VIEWER.index("function open(")]
        self.assertIn("wrapper.className = 'diagram-viewer-clone'", wrapper)
        self.assertIn("wrapper.classList.add(...scopeClasses(scopeClass))", wrapper)
        self.assertNotIn('topology-art', VIEWER)

    def test_topology_art_is_a_scope_not_a_box(self):
        styles = '\n'.join(re.findall(r'<style>(.*?)</style>', HOME, re.S))
        scoped_rules = [
            (selectors, declarations)
            for selectors, declarations in re.findall(r'([^{}]+)\{([^{}]*)\}', styles)
            if '.topology-art' in selectors
        ]
        self.assertTrue(scoped_rules)
        box_properties = {'padding', 'margin', 'border', 'background', 'width', 'height'}
        for selectors, declarations in scoped_rules:
            properties = set(re.findall(r'(?:^|;)\s*([\w-]+)\s*:', declarations))
            offenders = {
                prop for prop in properties
                if prop in box_properties or any(prop.startswith(name + '-') for name in box_properties)
            }
            self.assertFalse(offenders, '%s carries box properties %s' % (selectors.strip(), offenders))

    def test_every_rendered_drawing_class_has_topology_art_vocabulary(self):
        renderer = HOME[HOME.index("function renderTopology"):HOME.index("function problemsFor")]
        attributes = ' '.join(re.findall(r'class="([^"]+)"', renderer))
        classes = set(re.findall(
            r'(?<![\w-])(?:node(?:-[a-z][a-z0-9-]*)?|edge(?:-[a-z][a-z0-9-]*)?'
            r'|tier-[a-z][a-z0-9-]*|state-dot)(?![\w-])',
            attributes,
        ))
        self.assertTrue(classes)
        for name in classes:
            self.assertRegex(HOME, r'\.topology-art[^{}]*\.' + re.escape(name) + r'(?![\w-])')

    def test_only_the_viewer_clone_hides_node_info(self):
        self.assertIn('.diagram-viewer-clone .node-info { display: none; }', HOME)
        self.assertIn('<section class="topology topology-art"', HOME)
        self.assertNotIn('.topology-art .node-info { display: none', HOME)
        self.assertIn("{scopeClass: 'topology-art'}", HOME)

    def test_both_surfaces_load_the_same_dependency_free_viewer(self):
        for page in (DOCS, HOME):
            self.assertEqual(1, page.count('<script src="/diagram-viewer.js"></script>'))
            self.assertEqual(1, page.count('<link rel="stylesheet" href="/diagram-viewer.css">'))
        self.assertLessEqual({'/diagram-viewer.js', '/diagram-viewer.css'}, web_assets.WORKER_ASSETS)

    def test_one_dialog_is_reused_regardless_of_diagram_count(self):
        self.assertEqual(1, VIEWER.count("document.createElement('dialog')"))
        self.assertIn("if (dialog) return dialog", VIEWER)
        self.assertIn("window.DiagramViewer = Object.freeze({attach})", VIEWER)
        self.assertIn("DiagramViewer.attach(drawing", DOCS)
        self.assertIn("DiagramViewer.attach(svg, sourceMap ? 'Architecture component map' : 'Local service map',", HOME)
        docs_attach = DOCS[DOCS.index('DiagramViewer.attach(drawing'):
                           DOCS.index(';', DOCS.index('DiagramViewer.attach(drawing'))]
        self.assertNotIn('scopeClass', docs_attach)

    def test_open_close_and_focus_return_are_keyboard_complete(self):
        self.assertIn("control.onclick = () => open(element, title, control, options)", VIEWER)
        self.assertIn("if (event.key === 'Escape')", VIEWER)
        self.assertIn("returnTo?.focus()", VIEWER)
        self.assertIn("dialog.showModal()", VIEWER)
        self.assertIn('aria-labelledby', VIEWER)

    def test_zoom_reports_fit_reset_and_keyboard_pan(self):
        self.assertIn("levelNode.textContent = `${Math.round(scale * 100)}%`", VIEWER)
        self.assertIn('data-viewer="fit"', VIEWER)
        self.assertIn('data-viewer="reset"', VIEWER)
        self.assertIn("event.key === '0'", VIEWER)
        self.assertIn("event.key.startsWith('Arrow')", VIEWER)
        self.assertIn("event.key === '+'", VIEWER)
        self.assertIn("event.key === '-'", VIEWER)

    def test_drag_threshold_suppresses_activation_and_touch_can_pinch(self):
        self.assertIn("DRAG_THRESHOLD = 6", VIEWER)
        self.assertIn("Math.hypot(dx, dy) > DRAG_THRESHOLD", VIEWER)
        self.assertIn("event.stopImmediatePropagation()", VIEWER)
        self.assertIn("pointers.size === 2", VIEWER)
        self.assertIn("touch-action: none", VIEWER_CSS)

    def test_viewer_clone_is_read_only_so_warn_nodes_cannot_open(self):
        clone = VIEWER[VIEWER.index("function readonlyClone"):VIEWER.index("function open(")]
        self.assertIn("clone.setAttribute('inert', '')", clone)
        self.assertIn("node.removeAttribute('href')", clone)
        self.assertIn("pointer-events: none", VIEWER_CSS)
        renderer = HOME[HOME.index("function renderTopology"):HOME.index("function problemsFor")]
        self.assertIn("openAfterWarning(body.getAttribute('href'), node.warn", renderer)

    def test_viewer_clamps_content_and_reduced_motion_stays_still(self):
        self.assertIn("clamp(x, keep - width, vw - keep)", VIEWER)
        self.assertIn("clamp(y, keep - height, vh - keep)", VIEWER)
        self.assertIn("prefers-reduced-motion: reduce", VIEWER_CSS)


if __name__ == "__main__":
    unittest.main()
