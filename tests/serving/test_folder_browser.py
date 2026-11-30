import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from caddie.serving import folder_browser
from caddie import HOME


class FolderBrowserTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_lists_only_visible_directories_without_reading_files_or_creating_data(self):
        for name in ['zeta', 'Alpha', '.hidden']:
            (self.root / name).mkdir()
        (self.root / 'private.txt').write_text('not returned')
        result = folder_browser.folders(str(self.root))
        self.assertEqual(['Alpha', 'zeta'], [item['name'] for item in result['folders']])
        self.assertNotIn('private.txt', json.dumps(result))
        self.assertFalse((self.root / '.console').exists())
        self.assertEqual(str(self.root.parent), result['parent'])

    def test_default_home_and_caddie_shortcut(self):
        with patch.object(folder_browser.Path, 'home', return_value=self.root):
            result = folder_browser.folders()
        self.assertEqual(str(self.root), result['path'])
        shortcut = next(item for item in result['shortcuts'] if item['name'] == 'Caddie')
        self.assertEqual(str(HOME), shortcut['path'])

    def test_resolves_selected_symlink_to_real_folder(self):
        child = self.root / 'actual'; child.mkdir()
        alias = self.root / 'alias'; alias.symlink_to(child, target_is_directory=True)
        self.assertEqual(str(child), folder_browser.folders(str(alias))['path'])

    def test_rejects_missing_path_file_and_relative_path(self):
        file = self.root / 'file'; file.write_text('content')
        for path in [str(self.root / 'missing'), str(file), 'relative', 123]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                folder_browser.folders(path)

    def test_reports_permission_failure_with_recovery(self):
        with patch.object(folder_browser.os, 'scandir', side_effect=PermissionError('denied')):
            with self.assertRaisesRegex(ValueError, 'check its permissions'):
                folder_browser.folders(str(self.root))

    def test_filesystem_root_has_no_parent(self):
        with patch.object(folder_browser.os, 'scandir') as scan:
            scan.return_value.__enter__.return_value = iter([])
            self.assertIsNone(folder_browser.folders('/')['parent'])


if __name__ == '__main__':
    unittest.main()
