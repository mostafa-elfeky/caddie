from pathlib import Path
import time
import unittest
from unittest.mock import patch

from caddie.serving import serve
from caddie import PACKAGE_DIR


class FakeStream:
    def __init__(self):
        self.cancelled=False

    def __iter__(self):
        yield {'type':'session','session_id':'session-1'}
        yield {'type':'text_delta','text':'token=abc123'}
        yield {'type':'finished','session_id':'session-1','usage':None}

    def cancel(self):
        self.cancelled=True


class AgentTransportTest(unittest.TestCase):
    def test_call_redacts_buffered_events_and_captures_session(self):
        adapter=FakeStream()
        with patch.object(serve.agent,'stream',return_value=adapter):
            call=serve._AgentCall('secret=abc123','codex',None)
        with call.condition:
            call.condition.wait_for(lambda:call.done,1)
        self.assertEqual('[redacted]',call.prompt.split('=',1)[1])
        self.assertEqual('session-1',call.session_id)
        self.assertEqual('token=[redacted]',call.events[1]['text'])
        call.cancel()
        self.assertTrue(adapter.cancelled)

    def test_routes_use_sse_eof_and_never_offer_write_mode(self):
        source=(PACKAGE_DIR/'serving' / 'serve.py').read_text()
        self.assertIn('Content-Type", "text/event-stream',source)
        self.assertIn("write=False, model=model",source)
        self.assertIn("path == '/api/agent/cancel'",source)
        self.assertIn("_ArchitectureAgentCall",source)
        self.assertIn("_TaskDraftAgentCall",source)
        self.assertNotIn("body.get('write')",source)

    def test_question_call_passes_the_saved_model_to_the_process_adapter(self):
        adapter=FakeStream()
        clients={'clients':[{'id':'codex','available':True,'authenticated':True,'label':'Codex'}]}
        with patch.object(serve.integrations,'state',return_value=clients), \
             patch.object(serve.project,'assistant_model',return_value='gpt-saved'), \
             patch.object(serve.agent,'stream',return_value=adapter) as stream:
            call=serve._start_agent_call({'client':'codex','prompt':'hello'})
        with call.condition: call.condition.wait_for(lambda:call.done,1)
        self.assertEqual('gpt-saved',stream.call_args.kwargs['model'])

    def test_task_draft_uses_configured_client_and_structured_call(self):
        clients={'clients':[{'id':'codex','available':True,'authenticated':True,'label':'Codex'}]}
        result={'status':'draft','title':'Draft','kind':'task','priority':'P2',
                'outcome':'It works','case_ids':[],'questions':[]}
        with patch.object(serve.integrations,'state',return_value=clients), \
             patch.object(serve.project,'assistant_client',return_value='codex'), \
             patch.object(serve.task_draft,'draft',return_value=result) as draft:
            call=serve._start_agent_call({'purpose':'task_draft','description':'Build it'})
        with call.condition: call.condition.wait_for(lambda:call.done,1)
        self.assertEqual('task_draft',call.events[0]['type'])
        self.assertEqual(result,call.events[0]['draft'])
        draft.assert_called_once()

    def test_refusing_dock_action_never_executes_it(self):
        with patch.object(serve.agent,'stream',return_value=FakeStream()), \
             patch.object(serve.supervised,'dock_execute') as execute:
            call=serve._AgentCall('hello','codex',None)
            call.actions['action-1']={'id':'action-1','action':'card.create','args':{'title':'No'},
                                      'review':{'digest':'d'},'status':'pending','result':None}
            result=call.decide('action-1',False)
        execute.assert_not_called()
        self.assertEqual('refused',result['status'])


if __name__ == '__main__':
    unittest.main()
