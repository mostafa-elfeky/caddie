from pathlib import Path
import json
import re
import subprocess
import unittest

import runner


HOME = Path(__file__).with_name('home.html').read_text()


class HomePageContractTest(unittest.TestCase):
    @staticmethod
    def topology_views(topology):
        function = HOME[HOME.index('function topologyForView'):HOME.index('function topologyLayout')]
        script = function + '\nconst topology = ' + json.dumps(topology) + ''';
console.log(JSON.stringify({simple: topologyForView(topology, 'simple'),
                            full: topologyForView(topology, 'full')}));'''
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    @staticmethod
    def topology_layouts(topology):
        functions = HOME[HOME.index('function topologyForView'):HOME.index('function topologyTooltip')]
        script = functions + '\nconst topology = ' + json.dumps(topology) + ''';
const serialize = layout => ({width: layout.width, height: layout.height,
  positions: Object.fromEntries(layout.positions)});
console.log(JSON.stringify({simple: serialize(topologyLayout(topologyForView(topology, 'simple'), false)),
                            full: serialize(topologyLayout(topologyForView(topology, 'full'), false))}));'''
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    @staticmethod
    def edge_geometry(from_box, to_box, label):
        functions = HOME[HOME.index('function edgeRoutePoints'):HOME.index('function renderTopology')]
        script = functions + '\nconst from = ' + json.dumps(from_box) + \
            '; const to = ' + json.dumps(to_box) + ''';
const positions = new Map([['from', from], ['to', to]]);
const route = edgeRoutePoints(from, to);
const plate = edgeLabelPosition(from, to, ''' + json.dumps(label) + ''', positions);
console.log(JSON.stringify({route, plate}));'''
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    def test_runs_consume_shared_presentation_without_classifying_exit_codes(self):
        start = HOME.index('function renderRuns')
        end = HOME.index('async function refreshBoard', start)
        renderer = HOME[start:end]
        self.assertIn('r.presentation', renderer)
        self.assertIn('r.status', renderer)
        self.assertNotIn('exit_code === 0', renderer)

    def test_service_map_and_summary_share_the_resolved_presentation(self):
        start = HOME.index('function renderServices')
        end = HOME.index('function problemsFor', start)
        renderer = HOME[start:end]
        self.assertIn('state = t.presentation', renderer)
        self.assertIn('state.indicator', renderer)
        self.assertIn('t.presentation?.is_problem', renderer)
        self.assertIn('node.presentation?.state', renderer)
        self.assertNotIn('port_open', renderer)

    def test_home_never_recomputes_a_service_verdict_from_port_open(self):
        self.assertNotIn('port_open', HOME)

    def test_status_strip_is_visible_and_sticky(self):
        self.assertIn('<section class="status-strip"', HOME)
        self.assertIn('position: sticky', HOME)
        self.assertNotIn('operator-detail', HOME)

    def test_production_summary_has_no_builder_voice_actions(self):
        start = HOME.index('function renderProductionOverview')
        end = HOME.index('function refreshOverview', start)
        production = HOME[start:end]
        for phrase in ('Open my app', 'Check my changes', 'Help me fix a problem'):
            self.assertNotIn(phrase, production)
        self.assertIn('no release action is available here', production)

    def test_local_page_keeps_runtime_verification_hedge_beside_the_way_in(self):
        """A port answering is not a working feature.

        The hedge used to sit on the "Open my app" card. The service chips are
        the way into a running service now, so it sits with them — but it has
        to sit somewhere, and it has to be this sentence.
        """
        start = HOME.index("$('status-note').innerHTML", HOME.index("if (IS_PROD)"))
        end = HOME.index('refreshState();', start)
        self.assertIn(
            'Ports respond and containers are up; the connections drawn are declared, not observed.',
            HOME[start:end],
        )

    def test_a_chip_is_a_link_only_when_its_port_answers(self):
        start = HOME.index('function renderServices')
        end = HOME.index('function problemsFor', start)
        renderer = HOME[start:end]
        self.assertIn("state.state === 'port_answering' && t.port", renderer)
        self.assertIn('rel="noopener"', renderer)

    def test_a_portless_running_service_can_reveal_itself(self):
        """A simulator has no port to link to, but it has a window.

        It names a script that brings that window forward; the console already
        knows how to run a script, so this adds no second way to do it.
        """
        start = HOME.index('function renderServices')
        end = HOME.index('function problemsFor', start)
        renderer = HOME[start:end]
        self.assertIn("state.state === 'running_unchecked' && t.reveal", renderer)
        self.assertIn('data-reveal=', renderer)
        # a service that was never started has nothing to bring forward
        self.assertNotIn("state.state === 'not_started' && t.reveal", renderer)

    def test_reveal_posts_to_the_existing_run_endpoint(self):
        self.assertIn("button[data-reveal]", HOME)
        self.assertIn("'/api/scripts/run'", HOME)

    def test_topology_edges_are_neutral_and_never_health_styled(self):
        edge_css = HOME[HOME.index('.topology .edge {'):HOME.index('.topology .edge-label-bg')]
        self.assertIn('stroke: var(--line)', edge_css)
        for health in ('--ok', '--fail', '--warn', 'connected', 'latency'):
            self.assertNotIn(health, edge_css)

    def test_every_topology_state_has_distinct_rendering(self):
        for state in runner.SERVICE_PRESENTATIONS:
            self.assertIn('.state-' + state, HOME)

    def test_legend_names_every_state_in_presentation_order(self):
        legend = HOME[HOME.index('<div class="topology-legend"'):
                      HOME.index('</div>', HOME.index('<div class="topology-legend"'))]
        self.assertEqual(
            list(runner.SERVICE_PRESENTATIONS),
            re.findall(r'data-state="([^"]+)"', legend),
        )

    def test_normal_absence_still_renders_state_and_note(self):
        renderer = HOME[HOME.index('function topologyTooltip'):HOME.index('let topologyCloseTimer')]
        self.assertIn("normal_absence: 'not answering, expected off'", HOME)
        self.assertIn('node.note', renderer)

    def test_edge_labels_are_positioned_away_from_every_node(self):
        renderer = HOME[HOME.index('function edgeLabelPosition'):HOME.index('function problemsFor')]
        self.assertIn('Array.from(positions.values()).some', renderer)
        self.assertIn('!overlapsNode(candidate)', renderer)
        self.assertIn('edgeRoutePoints(from, to)', renderer)
        self.assertIn('${edgeMarkup}${tierMarkup}${nodeMarkup}${edgeLabelMarkup}', renderer)

    def test_vertical_connector_keeps_at_least_sixty_percent_of_its_gap_visible(self):
        geometry = self.edge_geometry(
            {'x': 100, 'y': 20, 'width': 140, 'height': 64},
            {'x': 100, 'y': 114, 'width': 140, 'height': 64},
            'REST',
        )
        route, plate = geometry['route'], geometry['plate']
        gap = route['y2'] - route['y1']
        crosses_line = (plate['x'] - plate['width'] / 2 <= route['x1'] <=
                        plate['x'] + plate['width'] / 2)
        covered = 0
        if crosses_line:
            covered = max(0, min(route['y2'], plate['y'] + plate['height'] / 2) -
                          max(route['y1'], plate['y'] - plate['height'] / 2))
        self.assertEqual(30, gap)
        self.assertGreaterEqual((gap - covered) / gap, .6)

    def test_topology_nodes_are_keyboard_reachable_and_share_the_hover_panel(self):
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        self.assertIn('tabindex="0"', renderer)
        self.assertIn("target.addEventListener('pointerenter'", renderer)
        self.assertIn("target.addEventListener('focus'", renderer)
        self.assertIn('topology-tooltip', HOME)

    def test_verdict_sentence_still_comes_from_render_service_summary(self):
        refresh = HOME[HOME.index('async function refreshState'):HOME.index('async function refreshProd')]
        self.assertIn('renderServiceSummary(s.topology?.nodes || s.scripts || [])', refresh)

    def test_simple_view_folds_and_deduplicates_member_edges(self):
        topology = {
            'tiers': ['Clients', 'Application'],
            'nodes': [
                {'id': 'web', 'tier': 'Clients'},
                {'id': 'ios', 'tier': 'Clients'},
                {'id': 'android', 'tier': 'Clients'},
                {'id': 'api', 'tier': 'Application'},
            ],
            'groups': [{'id': 'apps', 'tier': 'Clients', 'members': [
                {'id': 'web'}, {'id': 'ios'}, {'id': 'android'}]}],
            'edges': [
                {'from': 'web', 'to': 'api', 'label': 'REST'},
                {'from': 'ios', 'to': 'api', 'label': 'REST'},
                {'from': 'android', 'to': 'api', 'label': 'REST'},
            ],
        }
        views = self.topology_views(topology)
        self.assertEqual(['apps', 'api'], [node['id'] for node in views['simple']['nodes']])
        self.assertEqual(
            [{'from': 'apps', 'to': 'api', 'label': 'REST'}], views['simple']['edges'])
        self.assertEqual(4, len(views['full']['nodes']))
        self.assertEqual(3, len(views['full']['edges']))

    def test_full_only_node_and_its_edges_exist_only_in_full(self):
        topology = {
            'tiers': ['One'],
            'nodes': [{'id': 'main', 'tier': 'One'},
                      {'id': 'extra', 'tier': 'One', 'full_only': True}],
            'groups': [],
            'edges': [{'from': 'extra', 'to': 'main', 'label': 'HTTP'}],
        }
        views = self.topology_views(topology)
        self.assertEqual(['main'], [node['id'] for node in views['simple']['nodes']])
        self.assertEqual([], views['simple']['edges'])
        self.assertEqual(['main', 'extra'], [node['id'] for node in views['full']['nodes']])
        self.assertEqual(1, len(views['full']['edges']))

    def test_simple_is_the_unstored_default_and_switch_does_not_refetch(self):
        self.assertIn("let topologyView = 'simple';", HOME)
        self.assertIn("localStorage.getItem('console-topology-view')", HOME)
        switch = HOME[HOME.index("$('topology-view-switch').addEventListener"):
                      HOME.index('let topologyResizeTimer')]
        self.assertIn('renderTopology(current.topology)', switch)
        self.assertNotIn('fetch(', switch)
        self.assertIn('aria-pressed="true">Simple', HOME)

    def test_declared_node_names_are_not_truncated(self):
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        self.assertIn('${esc(name)}</text>', renderer)
        self.assertNotIn('name.slice', renderer)
        self.assertNotIn("+ '…'", renderer)

    def test_group_tooltip_keeps_each_member_state_and_link(self):
        tooltip = HOME[HOME.index('function topologyTooltip'):HOME.index('let topologyCloseTimer')]
        self.assertIn("node.kind === 'group'", tooltip)
        self.assertIn('member.presentation', tooltip)
        self.assertIn('member.link', tooltip)
        self.assertIn('group-members', tooltip)

    def test_simple_canvas_is_smaller_with_stable_boxes_and_dependency_order(self):
        nodes = [
            *({'id': f'c{n}', 'tier': 'Clients'} for n in range(1, 5)),
            *({'id': f'a{n}', 'tier': 'Application'} for n in range(1, 7)),
            *({'id': f'd{n}', 'tier': 'Data'} for n in range(1, 3)),
        ]
        for node in nodes:
            if node['id'] in {'c2', 'a4', 'a5', 'a6'}:
                node['full_only'] = True
        topology = {
            'tiers': ['Clients', 'Application', 'Data'],
            'nodes': nodes,
            'groups': [
                {'id': 'clients', 'tier': 'Clients', 'members': [
                    {'id': 'c1'}, {'id': 'c3'}, {'id': 'c4'}]},
                {'id': 'workers', 'tier': 'Application', 'members': [
                    {'id': 'a2'}, {'id': 'a3'}]},
            ],
            'edges': [
                *({'from': source, 'to': 'a1', 'label': 'REST'}
                  for source in ('c1', 'c2', 'c3', 'c4')),
                {'from': 'a1', 'to': 'a2', 'label': 'HTTP'},
                {'from': 'a1', 'to': 'a3', 'label': 'HTTP'},
                {'from': 'a1', 'to': 'd1', 'label': 'SQL'},
                {'from': 'a2', 'to': 'd2', 'label': 'HTTP'},
                {'from': 'a4', 'to': 'a1', 'label': 'REST'},
                {'from': 'a5', 'to': 'a4', 'label': 'HTTP'},
            ],
        }
        layouts = self.topology_layouts(topology)
        simple, full = layouts['simple'], layouts['full']
        self.assertLess(simple['width'], full['width'])
        self.assertLessEqual(simple['height'], full['height'] * .75)
        self.assertEqual(simple['positions']['a1']['width'], full['positions']['a1']['width'])
        left = min(position['x'] for position in simple['positions'].values())
        right = simple['width'] - max(
            position['x'] + position['width'] for position in simple['positions'].values())
        self.assertLess(left, 200)
        self.assertLess(right, 200)
        self.assertLess(simple['positions']['a1']['x'], simple['positions']['workers']['x'])

    def test_map_card_stays_full_width_while_the_drawing_owns_its_width(self):
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        self.assertNotIn('root.style.maxWidth', renderer)
        self.assertIn("svg.style.width = compact ? '100%' : `${layout.width}px`", renderer)
        self.assertIn('justify-content: flex-start', HOME)

    def test_a_map_link_is_received_from_the_resolved_node(self):
        tooltip = HOME[HOME.index('function topologyTooltip'):HOME.index('let topologyCloseTimer')]
        self.assertIn('node.link', tooltip)
        self.assertNotIn('port_open', tooltip)

    def test_qa_is_reported_once(self):
        """Two places holding one number is how this page got its worst bugs."""
        self.assertEqual(HOME.count('<h2>What has been proved</h2>'), 1)
        self.assertNotIn('<h2>QA and tasks</h2>', HOME)
        self.assertNotIn('renderBoard', HOME)

    def test_the_project_root_is_written_in_exactly_one_place(self):
        """It used to be a disclosure in the git column as well as a card."""
        self.assertEqual(HOME.count('<h2>Where this project lives</h2>'), 1)
        self.assertNotIn('project-location', HOME)
        self.assertNotIn("id=\"project-root\"", HOME)

    def test_the_working_copy_card_shows_commits_and_areas(self):
        """The card was a single sentence; git already knew more than that."""
        self.assertIn('git?.recent', HOME)
        self.assertIn('git?.areas', HOME)
        self.assertIn('class="commits"', HOME)

    def test_a_failed_run_is_still_reported_after_its_card_was_removed(self):
        """The count moved to the runs it counts; it did not go away."""
        self.assertNotIn("<h2>What's wrong right now</h2>", HOME)
        self.assertIn("runs have", HOME)
        self.assertIn("$('runs-note')", HOME)

    def test_every_page_title_is_renamed_for_the_project_it_serves(self):
        """serve.py renames pages by rewriting one prefix. A page that does not
        carry it keeps whatever name it was authored with — which is how the
        Workspace tab spent a while advertising a different tool."""
        for page in sorted(Path(__file__).parent.glob('*.html')):
            found = re.search(r'<title>([^<]*)</title>', page.read_text()[:4000])
            self.assertIsNotNone(found, '%s has no title' % page.name)
            self.assertTrue(
                found.group(1).startswith('Rafeeqy console \u2014'),
                '%s title is %r, which serve.py will not rename'
                % (page.name, found.group(1)))

    def test_no_page_ships_another_tool_s_name(self):
        """A provisional working name from another project was rendering in the
        Workspace footer, in both languages."""
        for page in sorted(Path(__file__).parent.glob('*.html')):
            self.assertNotIn('BuildCompass is a provisional', page.read_text(),
                             '%s still names another tool' % page.name)

    def test_workspace_uses_shared_page_width_and_gutter(self):
        studio = Path(__file__).with_name('studio.html').read_text()
        self.assertIn('max-width:var(--console-page);padding-inline:30px', studio)


if __name__ == '__main__':
    unittest.main()
