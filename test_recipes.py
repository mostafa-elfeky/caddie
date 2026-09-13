from pathlib import Path
import tempfile
import unittest
import bootstrap
import public_package

class RecipeCase(unittest.TestCase):
    def test_flutter_check_recipes_disable_dependency_fetch(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'pubspec.yaml').write_text('name: fixture\ndependencies:\n  flutter:\n    sdk: flutter\n')
            recipes=bootstrap.inspect(root)['recipes']
            self.assertEqual(2,len(recipes));self.assertTrue(all('--no-pub' in r['cmd'] and r['confirm'] for r in recipes))
    def test_python_recipe_requires_observed_unittest_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'pyproject.toml').write_text('[project]\nname="fixture"\n');(root/'tests').mkdir()
            self.assertEqual([],bootstrap.inspect(root)['recipes'])
            (root/'tests/test_app.py').write_text('import unittest\nclass TestApp(unittest.TestCase): pass\n')
            self.assertEqual('python-unittest',bootstrap.inspect(root)['recipes'][0]['id'])
    def test_demo_declares_http_preview_and_seeded_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            public_package.demo(folder);recipes=bootstrap.inspect(folder)['recipes']
            service=next(r for r in recipes if r['service']);self.assertEqual(5180,service['port']);self.assertEqual('/',service['health_path'])
            self.assertTrue(any('demo-failure' in r['cmd'] for r in recipes))

if __name__=='__main__':unittest.main()
