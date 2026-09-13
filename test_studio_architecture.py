from pathlib import Path
import ast
import json
import re
import subprocess
import unittest


ROOT = Path(__file__).parent
STUDIO = (ROOT / 'studio.html').read_text()
ADVISOR = (ROOT / 'advisor.py').read_text()


class StudioArchitectureTest(unittest.TestCase):
    @staticmethod
    def render(architecture, step=0):
        functions = STUDIO[STUDIO.index('function architectureState'):STUDIO.index('function work')]
        script = r'''
const COPY={requirements:'What does your app need to do?',requirementsInfo:'Answer what you know.',
  step:'Requirements step',back:'Previous questions',next:'Next questions',saveRequirements:'Save requirements',
  unknown:'I don’t know yet',assessment:'Requirement-to-capability review',proposal:'Proposal',
  selectArchitecture:'Record your architecture decision',decision:'Selected decision',approach:'Approach',
  preserve:'Keep',manual:'Manual',stack:'Stack',rationale:'Rationale',select:'Save decision',
  setupPlan:'Matching setup plan',setupTasks:'Review matching setup tasks',applySetup:'Apply'};
const t=k=>COPY[k]||k,esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon=()=>'',actionIcon=()=>'',button=(key,action,extra='',primary=false)=>`<button type="button" data-action="${action}" ${extra} class="${primary?'primary':''}"><span>${esc(t(key))}</span></button>`;
let fieldIds={};function fieldId(name){fieldIds[name]=(fieldIds[name]||0)+1;return 'f-'+name;}
const field=(name,label,value='',type='text',required=false)=>`<div class="field"><label>${esc(label)}</label><input name="${name}" value="${esc(value)}"></div>`;
const select=(name,label,options,value='')=>`<div class="field"><label>${esc(label)}</label><select name="${name}">${options.map(([v,l])=>`<option value="${esc(v)}" ${String(v)===String(value)?'selected':''}>${esc(l)}</option>`).join('')}</select></div>`;
const detail=x=>`<details><summary>Technical</summary><pre>${esc(JSON.stringify(x))}</pre></details>`;
let disclosures={'requirements-step':STEP},intakeStep=0,requirementsDraft=null,data={architecture:ARCHITECTURE};
''' + functions + r'''
const html=architecture();
console.log(JSON.stringify({html,intakeStep,state:architectureState(data.architecture),disclosures}));
'''
        script = script.replace('STEP', str(step), 1).replace('ARCHITECTURE', json.dumps(architecture), 1)
        result = subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    @staticmethod
    def fixture(requirements=None, needs_reassessment=False):
        questions = [
            {'id': f'q{index}', 'question': f'Question {index}', 'type': 'text'}
            for index in range(17)
        ]
        questions[1] = {'id': 'shared_data', 'question': 'Shared?', 'choices': ['yes', 'no', 'unknown']}
        questions[2] = {'id': 'conflicting_writes', 'question': 'Conflicts?', 'choices': ['yes', 'no', 'unknown']}
        decision = None if requirements is None else {
            'requirements_revision': requirements['revision'], 'stack': 'Python and SQLite',
            'rationale': 'Matches the recorded constraints.', 'approach': 'preserve',
        }
        return {
            'requirements': requirements, 'needs_reassessment': needs_reassessment,
            'questions': questions, 'decision': decision,
            'assessment': {'matrix': []},
            'setup': {'status': 'decision_needed' if decision is None else 'review_required', 'tasks': []},
        }

    def test_backend_state_signals_drive_exactly_three_layout_states(self):
        tree = ast.parse(ADVISOR)
        get_state = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'get_state')
        returned = next(node.value for node in ast.walk(get_state) if isinstance(node, ast.Return))
        fields = {key.value: value for key, value in zip(returned.keys, returned.values)
                  if isinstance(key, ast.Constant)}
        requirements_key = next(key for key, value in fields.items()
                                if isinstance(value, ast.Name) and value.id == 'requirements')
        boolean_state_keys = [key for key, value in fields.items()
                              if isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                              and value.func.id == 'bool']
        self.assertEqual(1, len(boolean_state_keys),
                         'advisor added an Architecture state signal that the page does not handle')
        reassessment_key = boolean_state_keys[0]
        source = STUDIO[STUDIO.index('function architectureState'):STUDIO.index('function architectureIntake')]
        self.assertEqual({requirements_key, reassessment_key}, set(re.findall(r'a\.([a-z_]+)', source)))
        cases = [
            {requirements_key: None, reassessment_key: False},
            {requirements_key: {'revision': 1}, reassessment_key: False},
            {requirements_key: {'revision': 1}, reassessment_key: True},
        ]
        script = source + '\nconsole.log(JSON.stringify(' + json.dumps(cases) + '.map(architectureState)));'
        states = json.loads(subprocess.run(['node', '-e', script], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(3, len(set(states)), 'a backend state was added without a distinct Architecture layout')

    def test_first_setup_leads_with_wizard(self):
        result = self.render(self.fixture())
        self.assertEqual('setup', result['state'])
        self.assertLess(result['html'].index('What does your app need to do?'),
                        result['html'].index('Requirement-to-capability review'))

    def test_recorded_requirements_lead_with_outcome_and_keep_answers_readable(self):
        requirements = {'revision': 2, 'values': {'q0': 'Build a catalogue', 'shared_data': 'unknown'}}
        result = self.render(self.fixture(requirements))
        self.assertEqual('current', result['state'])
        self.assertLess(result['html'].index('Selected decision'),
                        result['html'].index('Requirement-to-capability review'))
        self.assertIn('Recorded requirements', result['html'])
        self.assertIn('Build a catalogue', result['html'])
        self.assertIn('I don’t know yet', result['html'])
        self.assertRegex(result['html'], r'<details[^>]+data-disclosure="requirements-wizard"(?![^>]* open)')

    def test_reassessment_notice_leads_and_names_each_exposed_cause(self):
        requirements = {'revision': 2, 'values': {'q0': 'Build a catalogue'}}
        changed = self.fixture(requirements, True)
        changed['decision']['requirements_revision'] = 1
        requirements_result = self.render(changed)
        self.assertEqual('reassess', requirements_result['state'])
        self.assertLess(requirements_result['html'].index('Architecture review needed.'),
                        requirements_result['html'].index('Selected decision'))
        self.assertIn('requirements changed from revision 1 to 2', requirements_result['html'])
        self.assertIn('data-action="requirements-open"', requirements_result['html'])

        code_changed = self.fixture(requirements, True)
        code_result = self.render(code_changed)
        self.assertIn('observed code changed', code_result['html'])

    def test_intake_step_is_persisted_and_clamped_after_shared_data_shrinks_questions(self):
        architecture = self.fixture({'revision': 1, 'values': {'shared_data': 'no'}})
        result = self.render(architecture, step=4)
        self.assertEqual(3, result['intakeStep'])
        self.assertEqual(3, result['disclosures']['requirements-step'])
        self.assertIn('Requirements step 4 / 4', result['html'])
        self.assertIn('Question 16', result['html'])
        self.assertNotIn('Requirements step 5 / 4', result['html'])


if __name__ == '__main__':
    unittest.main()
