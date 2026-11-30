from pathlib import Path
import tempfile
import unittest
from caddie.projects import bootstrap
from caddie.reference import public_package

class RecipeCase(unittest.TestCase):
    def test_nested_manifests_share_one_detection_policy_and_cite_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = {
                'web/client/package.json': '{"dependencies":{"react":"19","vite":"7"}}',
                'mobile/client/pubspec.yaml': 'name: fixture\ndependencies:\n  flutter:\n    sdk: flutter\n',
                'services/search/requirements.txt': 'fastapi==1\n',
                'services/api/build.gradle': "plugins { id 'java'; id 'org.springframework.boot' version '4.0.0' }\n",
                'services/kotlin/pom.xml': '<artifactId>kotlin-maven-plugin</artifactId>',
                'services/kotlin/build.gradle.kts': 'plugins { kotlin("jvm") version "2.2.0" }\n',
                'services/java/pom.xml': '<artifactId>maven-compiler-plugin</artifactId>',
                'services/go/go.mod': 'module example.test/app\n',
                'services/rust/Cargo.toml': '[package]\nname="fixture"\n',
            }
            for name, content in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            result = bootstrap.inspect(root)
            evidence = {(framework, item['path']) for item in result['findings']
                        for framework in item.get('frameworks', [])}
            self.assertTrue({
                ('react', 'web/client/package.json'), ('vite', 'web/client/package.json'),
                ('flutter', 'mobile/client/pubspec.yaml'),
                ('python', 'services/search/requirements.txt'),
                ('java', 'services/api/build.gradle'), ('spring', 'services/api/build.gradle'),
                ('kotlin', 'services/kotlin/pom.xml'),
                ('kotlin', 'services/kotlin/build.gradle.kts'),
                ('java', 'services/java/pom.xml'),
                ('go', 'services/go/go.mod'), ('rust', 'services/rust/Cargo.toml'),
            }.issubset(evidence))
            self.assertTrue(all(item['provenance'] == 'observed_declaration' for item in result['findings']))
            self.assertEqual({'max_depth': 8, 'max_files': 200, 'fallback_enumeration_limit': 5000},
                             result['manifest_budget'])

    def test_manifest_scan_does_not_descend_into_node_modules(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ignored = root / 'node_modules/dependency/package.json'
            ignored.parent.mkdir(parents=True)
            ignored.write_text('{"dependencies":{"react":"19"}}')
            self.assertEqual([], bootstrap.inspect(root)['findings'])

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
