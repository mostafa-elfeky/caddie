from pathlib import Path
import tempfile
import unittest
from caddie.reference import architecture_graph
from caddie import CHECKOUT

class ArchitectureGraphCase(unittest.TestCase):
    def test_caddie_graph_has_real_source_references_and_connections(self):
        root=CHECKOUT
        graph=architecture_graph.build(root,[])
        self.assertEqual('source',graph['mode'])
        ids={node['id'] for node in graph['nodes']}
        self.assertEqual(7,len(ids))
        for node in graph['nodes']:
            for name in node['source_files']: self.assertTrue((root/name).is_file(),name)
            self.assertNotIn('checked',node)
        for edge in graph['edges']:
            self.assertIn(edge['from'],ids); self.assertIn(edge['to'],ids)
        self.assertIn({'from':'hub','to':'worker','label':'Unix socket'},graph['edges'])
    def test_other_projects_get_only_observed_source_containment(self):
        with tempfile.TemporaryDirectory() as temp:
            graph=architecture_graph.build(temp,[{'name':'Python','count':2,'files':['app.py','model.py']}])
            self.assertEqual(2,len(graph['nodes']))
            self.assertEqual(['contains'],[e['label'] for e in graph['edges']])
            self.assertNotIn('hub',[node['id'] for node in graph['nodes']])
            self.assertIn('runtime connections require',graph['summary'])
    def test_empty_project_does_not_invent_architecture(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertIsNone(architecture_graph.build(temp,[]))

if __name__ == '__main__': unittest.main()
