import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from caddie.ai import agent


class AgentContractTest(unittest.TestCase):
    def fake_codex(self, directory):
        path=Path(directory)/'codex'
        path.write_text("""#!/usr/bin/env python3
import json,sys,time
args=sys.argv[1:]
if '--version' in args: print('codex-cli test'); raise SystemExit
if args[:2]==['login','status']: print('Logged in using ChatGPT'); raise SystemExit
prompt=sys.stdin.read()
print(json.dumps({'type':'thread.started','thread_id':'session-test'}),flush=True)
if 'wait' in prompt: time.sleep(30)
else: print(json.dumps({'type':'item.completed','item':{'id':'answer','type':'agent_message','text':'one two'}}),flush=True)
""")
        path.chmod(0o755)
        return str(path)

    def fake_claude(self, directory):
        path=Path(directory)/'claude'
        path.write_text("""#!/usr/bin/env python3
import time
time.sleep(30)
""")
        path.chmod(0o755)
        return str(path)

    def test_codex_is_read_only_by_default_and_resume_is_hidden(self):
        command=agent._command('codex','/bin/codex','thread-1',False)
        self.assertEqual(['/bin/codex','exec','-s','read-only','--json','-C'],command[:6])
        self.assertEqual(1,command.count('--ignore-user-config'))
        self.assertEqual(['resume','thread-1','-'],command[-3:])
        self.assertNotIn('workspace-write',command)

    def test_write_access_is_explicit_for_both_clients(self):
        codex=agent._command('codex','/bin/codex',write=True)
        claude=agent._command('claude','/bin/claude',write=True)
        self.assertIn('workspace-write',codex)
        self.assertIn('acceptEdits',claude)
        self.assertNotIn('read-only',codex)
        self.assertNotIn('Edit,Write,NotebookEdit',claude)

    def test_claude_read_only_has_budget_partial_stream_and_resume(self):
        with patch.dict(os.environ,{'CADDIE_CLAUDE_MAX_BUDGET_USD':'0.12'}):
            command=agent._command('claude','/bin/claude','session-1',False)
        self.assertIn('stream-json',command)
        self.assertIn('--include-partial-messages',command)
        self.assertEqual('0.12',command[command.index('--max-budget-usd')+1])
        self.assertEqual('plan',command[command.index('--permission-mode')+1])
        self.assertIn('Edit,Write,NotebookEdit',command)
        self.assertEqual(['--resume','session-1'],command[-2:])

    def test_default_claude_budget_is_one_dollar(self):
        with patch.dict(os.environ,{},clear=True):
            command=agent._command('claude','/bin/claude')
        self.assertEqual('1.0',command[command.index('--max-budget-usd')+1])

    def test_structured_calls_have_no_repository_or_configured_tools(self):
        codex=agent._command('codex','/bin/codex',tools=False)
        claude=agent._command('claude','/bin/claude',tools=False)
        self.assertIn('--ignore-user-config',codex)
        self.assertIn('shell_tool',codex)
        self.assertEqual('',claude[claude.index('--tools')+1])
        self.assertIn('--strict-mcp-config',claude)
        self.assertIn('{"mcpServers":{}}',claude)

    def test_codex_events_are_normalized_and_incremental(self):
        seen={}
        self.assertEqual([{'type':'session','session_id':'abc'}],agent._normalize('codex',{'type':'thread.started','thread_id':'abc'},seen))
        first=agent._normalize('codex',{'type':'item.updated','item':{'id':'m','type':'agent_message','text':'Hello'}},seen)
        second=agent._normalize('codex',{'type':'item.completed','item':{'id':'m','type':'agent_message','text':'Hello world'}},seen)
        self.assertEqual('Hello',first[0]['text'])
        self.assertEqual(' world',second[0]['text'])

    def test_models_are_forwarded_only_when_selected(self):
        codex=agent._command('codex','/bin/codex',model='gpt-test')
        claude=agent._command('claude','/bin/claude',model='claude-test')
        self.assertEqual('gpt-test',codex[codex.index('--model')+1])
        self.assertEqual('claude-test',claude[claude.index('--model')+1])
        self.assertNotIn('--model',agent._command('codex','/bin/codex'))

    def test_every_codex_call_uses_console_owned_configuration(self):
        for command in (agent._command('codex','/bin/codex'),
                        agent._command('codex','/bin/codex',tools=False),
                        agent._command('codex','/bin/codex',dock_call_id='call')):
            self.assertEqual(1,command.count('--ignore-user-config'))

    def test_public_entry_points_forward_the_selected_model(self):
        schema={'type':'object'}
        with patch.object(agent,'_Stream') as stream:
            agent.stream('question','codex',model='gpt-test')
            self.assertEqual('gpt-test',stream.call_args.args[-1])
        with patch.object(agent,'_run_structured',return_value={}) as run:
            agent.ask('question',schema,'claude',model='claude-test')
            self.assertEqual('claude-test',run.call_args.kwargs['model'])

    def test_codex_double_encoded_error_is_human_readable(self):
        inner=json.dumps({'type':'error','status':400,'error':{
            'type':'invalid_request_error','message':"The 'gpt-6-astra' model requires a newer version of Codex."}})
        events=agent._normalize('codex',{'type':'error','message':inner},{})
        failed=agent._normalize('codex',{'type':'turn.failed','error':{'message':inner}},{})
        expected="The 'gpt-6-astra' model requires a newer version of Codex."
        self.assertEqual(expected,events[0]['message'])
        self.assertEqual(expected,failed[0]['message'])

    def test_claude_budget_error_is_read_from_result_stdout(self):
        record={'type':'result','errors':['Reached maximum budget ($0.01)']}
        self.assertEqual([{'type':'error','message':'Reached maximum budget ($0.01)'}],
                         agent._normalize('claude',record,{}))

    def test_python_exception_prefixes_are_not_displayed(self):
        self.assertEqual('Readable sentence',agent._error_message('RuntimeError: Readable sentence','fallback'))
        self.assertEqual('Readable sentence',agent._error_message('Error: Readable sentence','fallback'))

    def test_claude_partial_and_session_events_are_normalized(self):
        seen={}
        session=agent._normalize('claude',{'type':'system','session_id':'sid'},seen)
        delta=agent._normalize('claude',{'type':'stream_event','event':{'type':'content_block_delta','index':0,'delta':{'type':'text_delta','text':'Hi'}}},seen)
        self.assertEqual('sid',session[0]['session_id'])
        self.assertEqual({'type':'text_delta','text':'Hi'},delta[0])

    def test_mcp_tool_events_keep_the_real_name_and_short_detail(self):
        codex=agent._normalize('codex',{'type':'item.started','item':{'id':'t','type':'mcp_tool_call',
            'tool':'file_card','arguments':{'title':'One'}}},{})
        self.assertEqual('file_card',codex[0]['name'])
        self.assertEqual('{"title":"One"}',codex[0]['detail'])
        claude=agent._normalize('claude',{'type':'stream_event','event':{'type':'content_block_start','index':2,
            'content_block':{'type':'tool_use','name':'mcp__dock__move_card','input':{'card':'T-1'}}}}, {})
        self.assertEqual('mcp__dock__move_card',claude[0]['name'])
        self.assertEqual('{"card":"T-1"}',claude[0]['detail'])

    def test_codex_dock_preapproves_only_the_allowlisted_tools_and_keeps_sandbox(self):
        command=agent._command('codex','/bin/codex',write=False,dock_call_id='dead-call')
        self.assertEqual('read-only',command[command.index('-s')+1])
        enabled='mcp_servers.dock.enabled_tools='+json.dumps(list(agent.DOCK_TOOLS))
        self.assertIn(enabled,command)
        approvals=[value for value in command if value.startswith('mcp_servers.dock.tools.')]
        self.assertEqual(len(agent.DOCK_TOOLS),len(approvals))
        self.assertEqual({f'mcp_servers.dock.tools.{name}.approval_mode="approve"'
                          for name in agent.DOCK_TOOLS},set(approvals))
        self.assertNotIn('--dangerously-bypass-approvals-and-sandbox',command)
        self.assertNotIn('approval_policy="never"',command)

    def test_claude_streamed_tool_input_becomes_finished_detail(self):
        seen={}
        agent._normalize('claude',{'type':'stream_event','event':{'type':'content_block_start','index':1,
            'content_block':{'type':'tool_use','name':'mcp__dock__file_card','input':{}}}},seen)
        agent._normalize('claude',{'type':'stream_event','event':{'type':'content_block_delta','index':1,
            'delta':{'type':'input_json_delta','partial_json':'{"title":"One"}'}}},seen)
        finished=agent._normalize('claude',{'type':'stream_event','event':{'type':'content_block_stop','index':1}},seen)
        self.assertEqual('{"title":"One"}',finished[0]['detail'])

    def test_ask_returns_only_a_locally_validated_object(self):
        schema={'type':'object','properties':{'answer':{'type':'string'}},'required':['answer'],'additionalProperties':False}
        with patch.object(agent,'_run_structured',return_value={'answer':'yes'}):
            self.assertEqual({'answer':'yes'},agent.ask('question',schema,'codex'))
        with patch.object(agent,'_run_structured',return_value={'answer':3}):
            with self.assertRaisesRegex(ValueError,'wrong type'):
                agent.ask('question',schema,'codex')

    def test_structured_failure_prefers_stdout_errors_to_empty_stderr(self):
        schema={'type':'object'}
        class Process:
            returncode=1
            def communicate(self,**kwargs):
                return json.dumps([{'type':'result','errors':['Reached maximum budget ($0.01)']}]),' '
            def poll(self): return self.returncode
        with patch.object(agent,'_client',return_value='/bin/claude'), \
             patch.object(agent.subprocess,'Popen',return_value=Process()):
            with self.assertRaisesRegex(RuntimeError,r'Reached maximum budget \(\$0\.01\)'):
                agent._run_structured('question',schema,'claude',False)

    def test_nonzero_claude_result_is_accepted_when_structured_output_exists(self):
        schema={'type':'object'}
        class Process:
            returncode=1
            def communicate(self,**kwargs):
                return json.dumps({'type':'result','structured_output':{}}),''
            def poll(self): return self.returncode
        with patch.object(agent,'_client',return_value='/bin/claude'), \
             patch.object(agent.subprocess,'Popen',return_value=Process()):
            self.assertEqual({},agent._run_structured('question',schema,'claude',False))

    def test_claude_structured_array_is_parsed(self):
        schema={'type':'object'}
        class Process:
            returncode=0
            def communicate(self,**kwargs):
                return json.dumps([{'type':'result','structured_output':{'answer':'yes'}}]),''
            def poll(self): return self.returncode
        with patch.object(agent,'_client',return_value='/bin/claude'), \
             patch.object(agent.subprocess,'Popen',return_value=Process()):
            self.assertEqual({'answer':'yes'},agent._run_structured('question',schema,'claude',False))

    def test_secret_shaped_environment_values_are_not_forwarded(self):
        with patch.dict(os.environ,{'OPENAI_API_KEY':'secret','CODEX_SANDBOX':'seatbelt','SAFE_SETTING':'yes'},clear=True):
            child=agent._environment()
        self.assertNotIn('OPENAI_API_KEY',child)
        self.assertNotIn('CODEX_SANDBOX',child)
        self.assertEqual('yes',child['SAFE_SETTING'])

    def test_stream_runs_a_jsonl_client_and_can_cancel_its_process_group(self):
        with tempfile.TemporaryDirectory() as directory:
            executable=self.fake_codex(directory)
            with patch.object(agent.shutil,'which',return_value=executable), patch.object(agent.project,'ROOT',directory):
                events=list(agent.stream('answer', 'codex'))
                self.assertEqual(['one ', 'two'],[item['text'] for item in events if item['type']=='text_delta'])
                self.assertEqual('session-test',events[-1]['session_id'])
                running=agent.stream('wait', 'codex')
                received=[]
                worker=threading.Thread(target=lambda:received.extend(running),daemon=True)
                worker.start()
                for _ in range(40):
                    if running.proc: break
                    time.sleep(.01)
                running.cancel();worker.join(3)
                self.assertFalse(worker.is_alive())
                self.assertEqual('error',received[-1]['type'])
                self.assertIn('cancelled',received[-1]['message'].lower())

    def test_structured_call_uses_the_same_process_group_cancellation(self):
        with tempfile.TemporaryDirectory() as directory:
            executable=self.fake_claude(directory)
            control=agent.CallControl(); received=[]
            def run():
                try: agent._run_structured('question',{'type':'object'},'claude',False,control=control)
                except Exception as exc: received.append(str(exc))
            with patch.object(agent,'_client',return_value=executable), patch.object(agent.project,'ROOT',directory):
                worker=threading.Thread(target=run,daemon=True);worker.start()
                for _ in range(100):
                    if control.proc: break
                    time.sleep(.01)
                control.cancel();worker.join(3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(['Agent call cancelled'],received)

    def test_structured_call_cancelled_before_spawn_never_starts(self):
        control=agent.CallControl();control.cancel()
        with patch.object(agent,'_client',return_value='/bin/claude'), \
             patch.object(agent.subprocess,'Popen') as popen:
            with self.assertRaisesRegex(RuntimeError,'cancelled'):
                agent._run_structured('question',{'type':'object'},'claude',False,control=control)
        popen.assert_not_called()

    def test_finished_cli_still_reaps_its_process_group(self):
        class FinishedProcess:
            pid=4321
            def poll(self): return 0
        with patch.object(agent.os,'killpg') as killpg:
            agent._stop_process(FinishedProcess())
        killpg.assert_called_once_with(4321,agent.signal.SIGTERM)

    def test_finished_cli_reaps_a_live_orphaned_child(self):
        code=('import subprocess,sys; child=subprocess.Popen([sys.executable,"-c",'
              '"import time; time.sleep(30)"]); print(child.pid,flush=True)')
        parent=subprocess.Popen([sys.executable,'-c',code],stdout=subprocess.PIPE,
                                text=True,start_new_session=True)
        child_pid=int(parent.stdout.readline())
        parent.stdout.close()
        parent.wait()
        agent._stop_process(parent)
        for _ in range(30):
            try: os.kill(child_pid,0)
            except ProcessLookupError: break
            time.sleep(.05)
        else:
            os.kill(child_pid,agent.signal.SIGKILL)
            self.fail('orphaned process-group child was still alive')


if __name__ == '__main__':
    unittest.main()
