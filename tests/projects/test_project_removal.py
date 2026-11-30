import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from caddie.projects import bootstrap
from caddie.projects import project_registry as registry


class ProjectRemovalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.app = self.root/'app';self.app.mkdir()
        self.file = self.root/'projects.json'
        env=patch.dict('os.environ',{'CADDIE_PROJECTS_FILE':str(self.file)})
        env.start();self.addCleanup(env.stop)
        bootstrap.initialize(self.app,'Example')
        self.row=registry._entry(registry.preview(str(self.app)))
        with registry._registry() as rows:rows.append(self.row)
        (self.app/'source.py').write_text('print("keep me")')
        (self.app/'.console/board/cards/record.md').write_text('saved task')

    def test_keep_data_removes_only_the_registration(self):
        before=(self.app/'.console/board/cards/record.md').read_bytes()
        result=registry.remove_project(self.row['id'],str(self.app))
        self.assertTrue(result['data_kept']);self.assertFalse(result['data_deleted'])
        self.assertEqual([],registry.projects('')['projects'])
        self.assertEqual(before,(self.app/'.console/board/cards/record.md').read_bytes())
        self.assertTrue((self.app/'source.py').exists())

    def test_delete_data_preserves_source_and_does_not_follow_nested_symlinks(self):
        external=self.root/'external';external.mkdir();(external/'keep.txt').write_text('important')
        (self.app/'.console/external').symlink_to(external,target_is_directory=True)
        result=registry.remove_project(self.row['id'],str(self.app),True)
        self.assertTrue(result['data_deleted']);self.assertFalse((self.app/'.console').exists())
        self.assertEqual('important',(external/'keep.txt').read_text())
        self.assertTrue((self.app/'source.py').exists())

    def test_redirected_data_folder_is_rejected_without_deleting_either_location(self):
        actual=self.app/'.console';moved=self.root/'saved-data';actual.rename(moved);actual.symlink_to(moved,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'symlink'):
            registry.remove_project(self.row['id'],str(self.app),True)
        self.assertTrue((moved/'config.json').exists());self.assertEqual(1,len(registry.projects('')['projects']))

    def test_stale_confirmation_and_non_boolean_delete_flag_are_rejected(self):
        for root,flag in [(str(self.root),False),(str(self.app),'false')]:
            with self.assertRaises(ValueError):registry.remove_project(self.row['id'],root,flag)
        self.assertTrue((self.app/'.console').exists());self.assertEqual(1,len(registry.projects('')['projects']))

    def test_unverified_running_process_is_not_signalled_or_removed(self):
        with patch.object(registry,'_observe',return_value={'status':'ready'}), \
             patch.object(registry,'_process',return_value='S unrelated process'), \
             patch.object(registry.os,'kill') as kill:
            with self.assertRaisesRegex(ValueError,'verify'):
                registry.remove_project(self.row['id'],str(self.app),True)
            kill.assert_not_called()
        self.assertTrue((self.app/'.console').exists());self.assertEqual(1,len(registry.projects('')['projects']))
