import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from caddie.ai import team_models

class ModelCatalogCase(unittest.TestCase):
    def test_cache_hides_internal_models_and_keeps_efforts(self):
        with tempfile.TemporaryDirectory() as temp,patch.dict('os.environ',{'CODEX_HOME':temp}):
            Path(temp,'models_cache.json').write_text(json.dumps({'identity':{'secret':'never-return'},'models':[
                {'slug':'gpt-6-sol','display_name':'GPT-6-Sol','visibility':'list','supported_reasoning_levels':[{'effort':'low'},{'effort':'max'}]},
                {'slug':'internal','visibility':'hide'}]}))
            result=team_models.catalog();sol=next(m for m in result if m['id']=='gpt-6-sol')
            self.assertEqual(['low','max'],sol['efforts'])
            self.assertEqual('Sol · GPT-6',sol['label'])
            self.assertNotIn('internal',json.dumps(result));self.assertNotIn('never-return',json.dumps(result))
    def test_missing_cache_keeps_suggestions_and_custom_choice_possible(self):
        with tempfile.TemporaryDirectory() as temp,patch.dict('os.environ',{'CODEX_HOME':temp}):
            ids={m['id'] for m in team_models.catalog()}
            self.assertTrue({'gpt-6-sol','sonnet','opus','haiku'}.issubset(ids))
