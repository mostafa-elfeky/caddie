import re
import tempfile
import unittest
import zipfile
from pathlib import Path

import public_package


class PackagedPageAssetsTest(unittest.TestCase):
    def test_every_local_page_asset_and_test_is_in_the_built_package(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / 'console.zip'
            public_package.build(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
                pages = [name for name in names if name.endswith('.html')]
                for page in pages:
                    source = archive.read(page).decode('utf-8')
                    references = re.findall(
                        r'(?:src|href)=["\'](/[^"\']+\.(?:css|js))(?:\?[^"\']*)?["\']',
                        source,
                    )
                    for reference in references:
                        packaged = 'caddie/' + reference.lstrip('/')
                        self.assertIn(packaged, names, '%s references missing %s' % (page, packaged))

                source_tests = {path.name for path in Path(__file__).parent.glob('test_*.py')}
                packaged_tests = {Path(name).name for name in names if name.startswith('caddie/test_')}
                self.assertEqual(source_tests, packaged_tests)

    def test_packaged_source_contains_no_legacy_or_project_identity(self):
        banned = [
            'build' + 'compass',
            'cockpit_' + 'project',
            'rafee' + 'qy',
            'rafee' + 'ky',
            'tryn' + 'buy',
        ]
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / 'console.zip'
            public_package.build(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                for name in archive.namelist():
                    if name.endswith('/') or name.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                        continue
                    source = archive.read(name).decode('utf-8', 'ignore').casefold()
                    for old_name in banned:
                        self.assertNotIn(old_name, source, '%s carries %s' % (name, old_name))

    def test_engine_source_and_docs_do_not_name_an_embedded_checkout_path(self):
        root = Path(__file__).parent
        embedded_path = 'tools' + '/console'
        text_suffixes = {'.css', '.html', '.js', '.md', '.py', '.sh', ''}
        checked = []
        for path in root.rglob('*'):
            if (not path.is_file() or path.name == 'migrate.py'
                    or '__pycache__' in path.parts or path.suffix not in text_suffixes):
                continue
            checked.append(path)
            self.assertNotIn(
                embedded_path,
                path.read_text(encoding='utf-8', errors='ignore'),
                '%s names the engine as though it were still embedded' % path.relative_to(root),
            )
        self.assertTrue(checked)
        migration = (root / 'migrate.py').read_text(encoding='utf-8')
        self.assertEqual(2, migration.count(embedded_path + '/scripts/'))

    def test_next_case_picker_has_no_silent_cap(self):
        board = Path(__file__).with_name('board.py').read_text(encoding='utf-8')
        self.assertNotIn('pend.slice(', board)


if __name__ == '__main__':
    unittest.main()
