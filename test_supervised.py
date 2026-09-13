import os
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest
from test_workspace import WorkspaceCase
import supervised as s

class SupervisedCase(WorkspaceCase):
    def mutate(self, action, **args): return s.mutate(action,{**self.ident,**args})
    def test_restore_is_scoped_and_preserves_executable_mode(self):
        file=self.root/'script.sh';file.write_text('original');file.chmod(0o755)
        other=self.root/'other';other.write_text('keep')
        capture=self.mutate('checkpoint.capture',title='before',paths=['script.sh'])
        file.unlink();preview=s.read('checkpoint.preview',{'id':capture['id']})
        self.mutate('checkpoint.restore',id=capture['id'],digest=preview['digest'])
        self.assertEqual('original',file.read_text());self.assertEqual(0o755,file.stat().st_mode&0o777);self.assertEqual('keep',other.read_text())
    def test_restore_rejects_changed_preview_and_internal_alias(self):
        f=self.root/'app';f.write_text('one');saved=self.mutate('checkpoint.capture',title='before',paths=['app']);f.write_text('two')
        preview=s.read('checkpoint.preview',{'id':saved['id']});f.write_text('three')
        with self.assertRaisesRegex(ValueError,'changed'): self.mutate('checkpoint.restore',id=saved['id'],digest=preview['digest'])
        for path in ['./.git/config','./.console/var/private','.git']:
            with self.assertRaises(ValueError): self.mutate('checkpoint.capture',title='bad',paths=[path])
    def test_dependencies_validate_cycles_and_missing_nodes(self):
        scripts=[{'id':'one','cmd':'true','depends_on':['two']},{'id':'two','cmd':'true','depends_on':['one']}]
        with patch.object(s.runner,'load_scripts',return_value=scripts):
            with self.assertRaisesRegex(ValueError,'cycle'):s.read('workflow.preview',{'script':'one'})
        scripts[1]['depends_on']=['missing']
        with patch.object(s.runner,'load_scripts',return_value=scripts):
            with self.assertRaisesRegex(ValueError,'missing'):s.read('workflow.preview',{'script':'one'})

if __name__=='__main__':unittest.main()
