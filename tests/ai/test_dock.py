from pathlib import Path
import unittest
from unittest.mock import patch

from caddie.ai import agent
from caddie.serving import nav
from caddie.ai import supervised
from caddie import PACKAGE_DIR


class DockContractTest(unittest.TestCase):
    def test_dock_is_shared_chrome_and_remembers_browser_state(self):
        markup=nav.bar('home')
        self.assertIn('id="assistant-toggle"',markup)
        self.assertIn('id="assistant-dock"',markup)
        self.assertIn("OPEN=((window.CADDIE_PROJECT_PREFIX||'')+'console.assistant.open')",nav.SCRIPT)
        self.assertIn("SESSIONS=((window.CADDIE_PROJECT_PREFIX||'')+'console.assistant.sessions')",nav.SCRIPT)
        self.assertIn("HISTORY=((window.CADDIE_PROJECT_PREFIX||'')+'console.assistant.history')",nav.SCRIPT)
        self.assertIn('/api/agent/stream?call=',nav.SCRIPT)
        self.assertIn('/api/agent/cancel',nav.SCRIPT)

    def test_unavailable_dock_has_settings_link_and_no_composer(self):
        self.assertIn("No assistant connected.",nav.SCRIPT)
        self.assertIn('<a href="/settings">Settings</a>',nav.SCRIPT)
        unavailable=nav.SCRIPT.index("No assistant connected.")
        composer=nav.SCRIPT.index('assistant-dock-compose')
        self.assertNotEqual(unavailable,composer)

    def test_dock_states_its_containment_before_the_first_question(self):
        self.assertIn('Reads console state and proposes listed actions. No file edits or arbitrary commands.',nav.SCRIPT)
        self.assertIn('/api/v1/project/settings?check_model=0',nav.SCRIPT)

    def test_dock_client_has_only_the_local_mcp_and_no_native_tools(self):
        codex=agent._command('codex','/bin/codex',dock_call_id='call-1')
        self.assertIn('--ignore-user-config',codex)
        self.assertIn('shell_tool',codex)
        self.assertTrue(any('mcp_servers.dock.command' in item for item in codex))
        self.assertIn('mcp_servers.dock.enabled_tools='+__import__('json').dumps(list(agent.DOCK_TOOLS)),codex)
        self.assertTrue(all('mcp_servers.dock.tools.'+name+'.approval_mode="approve"' in codex
                            for name in agent.DOCK_TOOLS))
        self.assertNotIn('approval_policy="never"',codex)
        self.assertEqual('read-only',codex[codex.index('-s')+1])
        claude=agent._command('claude','/bin/claude',dock_call_id='call-1')
        self.assertIn('--strict-mcp-config',claude)
        allowed=claude[claude.index('--tools')+1]
        self.assertIn('mcp__dock__run_script',allowed)
        self.assertNotIn('Bash',allowed)
        self.assertNotIn('Edit',allowed)
        self.assertEqual('bypassPermissions',claude[claude.index('--permission-mode')+1])

    def test_proposals_render_named_nonempty_fields_instead_of_json(self):
        self.assertIn('function reviewFields(review)',nav.SCRIPT)
        self.assertIn("add('Command',review.command",nav.SCRIPT)
        self.assertIn("add('From',review.from)",nav.SCRIPT)
        self.assertIn("add('Case',review.case)",nav.SCRIPT)
        self.assertIn("if(value===undefined||value===null||value===''",nav.SCRIPT)
        self.assertNotIn('JSON.stringify(copy,null,2)',nav.SCRIPT)

    def test_tool_activity_displays_the_real_dock_tool_name(self):
        self.assertIn("replace(/^mcp__dock__/,'')",nav.SCRIPT)

    def test_timeout_has_headroom_over_measured_190_seconds(self):
        self.assertEqual(300.0,agent.DEFAULT_TIMEOUT_SECONDS)

    def test_refusal_is_a_browser_decision_before_supervised_execution(self):
        source=(PACKAGE_DIR/'serving' / 'serve.py').read_text()
        self.assertIn("body.get('approved') is True",source)
        self.assertIn('supervised.dock_execute',source)
        self.assertIn("result={'refused':True",source)

    def test_every_approved_mutation_creates_restore_point_first(self):
        events=[]
        with patch.object(supervised,'dock_preview',return_value={'digest':'same'}), \
             patch.object(supervised,'create_restore_point',side_effect=lambda **_:events.append('restore') or {'id':'rp'}), \
             patch.object(supervised.tasks,'create',side_effect=lambda *a,**k:events.append('create') or {'id':'T-1'}):
            result=supervised.dock_execute('card.create',{'title':'One'},'same','user')
        self.assertEqual(['restore','create'],events)
        self.assertEqual('rp',result['restore_point']['id'])

    def test_docker_lifecycle_is_never_offerable(self):
        script={'id':'bad','name':'Bad','cmd':'docker restart app','cwd':'.','env':'Local'}
        with patch.object(supervised.runner,'find_script',return_value=script):
            with self.assertRaisesRegex(ValueError,'Docker lifecycle'):
                supervised.dock_preview('script.run',{'script':'bad'})


if __name__=='__main__': unittest.main()
