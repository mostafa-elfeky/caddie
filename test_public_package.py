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
                        packaged = 'buildcompass/' + reference.lstrip('/')
                        self.assertIn(packaged, names, '%s references missing %s' % (page, packaged))

                source_tests = {path.name for path in Path(__file__).parent.glob('test_*.py')}
                packaged_tests = {Path(name).name for name in names if name.startswith('buildcompass/test_')}
                self.assertEqual(source_tests, packaged_tests)


if __name__ == '__main__':
    unittest.main()
