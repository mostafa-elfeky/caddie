from pathlib import Path
import unittest

from caddie.serving import nav
from caddie import PACKAGE_DIR
from caddie.serving import web_assets


SKILLS = web_assets.PAGES["skills"].read_text()
SERVE = (PACKAGE_DIR / "serving" / "serve.py").read_text()


class SkillsPageTest(unittest.TestCase):
    def test_skills_is_a_served_shared_navigation_page(self):
        self.assertIn(("/skills", "Skills", "skills"), nav.ITEMS)
        self.assertIn("if path == '/skills':", SERVE)
        self.assertIn("web_assets.PAGES['skills'], 'skills'", SERVE)
        self.assertEqual(1, SKILLS.count("<!--NAV-->"))
        self.assertIn("window.CONSOLE_ENV", SERVE)
        self.assertIn('class="shell cshell"', SKILLS)

    def test_heading_and_loading_state_render_before_skill_state_arrives(self):
        self.assertIn('<h1 id="title">Skills</h1>', SKILLS)
        self.assertIn('role="status">Loading project skills', SKILLS)

    def test_hub_orders_project_matches_before_inventory_and_catalogue(self):
        recommended = SKILLS.index("Recommended for this project")
        inventory = SKILLS.index("Already installed locally")
        catalogue = SKILLS.index("Reviewed first-party catalogue")
        usage = SKILLS.index("Reported skill use")
        self.assertLess(recommended, inventory)
        self.assertLess(inventory, catalogue)
        self.assertLess(catalogue, usage)
        self.assertIn("item.reason", SKILLS)
        self.assertIn("item.equivalent_installed", SKILLS)

    def test_catalogue_keeps_search_without_task_or_client_selects(self):
        self.assertIn('id="skill-search" type="search"', SKILLS)
        self.assertNotIn("<select", SKILLS)
        self.assertNotIn("task_id:", SKILLS)
        self.assertNotIn("caddie-skill-client", SKILLS)

    def test_state_distinctions_and_responsive_reflow_are_explicit(self):
        for label in ("Selected", "Installed", "Client availability", "Reported skill use"):
            self.assertIn(label, SKILLS)
        self.assertNotIn("What each state means", SKILLS)
        self.assertIn("@media(max-width:900px)", SKILLS)
        self.assertIn(".recommendation-list,.inventory-grid{grid-template-columns:1fr}", SKILLS)
        self.assertIn(".catalog-item{grid-template-columns:minmax(0,1fr)", SKILLS)
        self.assertNotIn("635px", SKILLS)

    def test_recommendations_wrap_paths_and_identifiers(self):
        self.assertIn(
            '.recommendation h3,.recommendation p,.next-action,.equivalents li,\n'
            '.inventory-item p,.catalog-purpose p,.catalog-purpose summary,\n'
            '.usage-item h3,.usage-item p{overflow-wrap:anywhere}',
            SKILLS,
        )

    def test_installed_skills_can_be_read_and_marked_for_this_project(self):
        self.assertIn('id="local-search" type="search"', SKILLS)
        self.assertIn("read-skill", SKILLS)
        self.assertIn("item.selected?COPY.deselect:COPY.select", SKILLS)
        self.assertIn("use ${item.use_reports===1?'report':'reports'}", SKILLS)
        self.assertIn("el('review-approve').hidden=readOnly", SKILLS)
        self.assertLess(SKILLS.index("Already installed locally"), SKILLS.index('id="local-search"'))

    def test_only_duplicate_inventory_rows_show_their_install_location(self):
        self.assertIn('entry.name===item.name&&entry.description===item.description&&entry.scope===item.scope',SKILLS)
        self.assertIn('item.location',SKILLS)
        self.assertIn("ConsoleIcons.icon(name,'icon')",SKILLS)


if __name__ == "__main__":
    unittest.main()
