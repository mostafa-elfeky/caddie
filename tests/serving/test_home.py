from pathlib import Path
import json
import re
import subprocess
import unittest

from caddie.run import runner
from caddie import PACKAGE_DIR
from caddie.serving import web_assets


HOME = web_assets.PAGES['home'].read_text()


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
        functions = HOME[HOME.index('function nodeBoundaryPoint'):HOME.index('function renderTopology')]
        script = functions + '\nconst from = ' + json.dumps(from_box) + \
            '; const to = ' + json.dumps(to_box) + ''';
const positions = new Map([['from', from], ['to', to]]);
const route = edgeRoute(from, to, positions);
const plate = edgeLabelPosition(route, ''' + json.dumps(label) + ''', positions);
console.log(JSON.stringify({route, plate}));'''
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    @staticmethod
    def topology_geometry(topology):
        functions = HOME[HOME.index('function topologyForView'):HOME.index('function topologyTooltip')]
        routing = HOME[HOME.index('function nodeBoundaryPoint'):HOME.index('function renderTopology')]
        script = functions + '\n' + routing + '\nconst topology = ' + json.dumps(topology) + ''';
const metrics = view => {
  const shown = topologyForView(topology, view);
  const layout = topologyLayout(shown, false);
  const nodes = Array.from(layout.positions.values());
  const routes = shown.edges.map(edge => {
    const route = edgeRoute(layout.positions.get(edge.from), layout.positions.get(edge.to),
      layout.positions);
    return {...route, label: edgeLabelPosition(route, edge.label, layout.positions)};
  });
  const inside = (point, box) => point.x > box.x && point.x < box.x + box.width &&
    point.y > box.y && point.y < box.y + box.height;
  const plates = routes.map(route => ({x: route.label.x - route.label.width / 2,
    y: route.label.y - route.label.height / 2,
    width: route.label.width, height: route.label.height}));
  const visibility = routes.map(route => {
    let visible = 0;
    for (let sample = 0; sample <= 200; sample++) {
      const point = quadraticPoint(route, sample / 200);
      if (![...nodes, ...plates].some(box => inside(point, box))) visible++;
    }
    return visible / 201;
  });
  const intersections = plates.reduce((count, plate) => count + nodes.filter(node =>
    plate.x < node.x + node.width && plate.x + plate.width > node.x &&
    plate.y < node.y + node.height && plate.y + plate.height > node.y).length, 0);
  const bounds = [...nodes, ...plates];
  for (const route of routes) {
    for (let sample = 0; sample <= 200; sample++) {
      const point = quadraticPoint(route, sample / 200);
      bounds.push({x: point.x, y: point.y, width: 0, height: 0});
    }
  }
  for (const tier of shown.tiers) {
    const first = topologyTierNodes(shown, tier)[0];
    const node = first && layout.positions.get(first.id);
    if (node) bounds.push({x: node.x - 12 - String(tier).length * 7,
      y: node.y + 2, width: String(tier).length * 7, height: 12});
  }
  return {width: layout.width, height: layout.height, visibility, intersections,
    minX: Math.min(...bounds.map(box => box.x)),
    minY: Math.min(...bounds.map(box => box.y)),
    maxX: Math.max(...bounds.map(box => box.x + box.width)),
    maxY: Math.max(...bounds.map(box => box.y + box.height))};
};
console.log(JSON.stringify({simple: metrics('simple'), full: metrics('full')}));'''
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    @staticmethod
    def node_openability(nodes):
        function = HOME[HOME.index('function topologyNodeOpenable'):
                        HOME.index('function checkedAgo')]
        script = function + '\nconsole.log(JSON.stringify((' + json.dumps(nodes) + \
            ').map(topologyNodeOpenable)));'
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return json.loads(result.stdout)

    @staticmethod
    def service_summary(services, hidden=0):
        function = HOME[HOME.index('function renderServiceSummary'):
                        HOME.index('const topologyStateLabel')]
        script = '''const target = {textContent: ''};
const $ = () => target;
const ENV = 'Local';
const num = value => String(value);
''' + function + '\nrenderServiceSummary(' + json.dumps(services) + ', ' + str(hidden) + \
            '); console.log(target.textContent);'
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return result.stdout.strip()

    @staticmethod
    def builder_overview(board, cards=None):
        functions = HOME[HOME.index('function problemsFor'):
                         HOME.index('function renderProductionOverview')]
        current = {
            'scripts': [], 'runs': [], 'problems': [],
            'git': {'dirty': 0, 'untracked': 0, 'branch': 'main', 'recent': [], 'areas': []},
            'qa': {'cases': 0, 'ever_executed': 0, 'never_executed': 0,
                   'verdicts': {}, 'run': 'current'},
            'board': board,
            'boardCards': cards or [],
        }
        script = '''const ENV = 'Local';
const current = ''' + json.dumps(current) + ''';
const HOME_READINESS_COPY = {loading: 'Loading current state…'};
const num = value => String(value ?? 0);
const esc = value => String(value ?? '');
const elements = new Map();
const $ = id => { if (!elements.has(id)) elements.set(id, {textContent: '', className: ''}); return elements.get(id); };
''' + functions + '\nconsole.log(renderBuilderOverview());'
        result = subprocess.run(
            ['node', '-e', script], capture_output=True, text=True, check=True)
        return result.stdout.strip()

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
        self.assertIn('state.is_problem', renderer)
        self.assertIn('node.presentation?.state', renderer)
        self.assertNotIn('port_open', renderer)

    def test_home_never_recomputes_a_service_verdict_from_port_open(self):
        self.assertNotIn('port_open', HOME)

    def test_status_strip_is_retained_only_for_production(self):
        self.assertIn('<section class="status-strip" id="status-strip"', HOME)
        self.assertIn('position: sticky', HOME)
        self.assertIn("$('status-strip').hidden = !IS_PROD", HOME)
        self.assertNotIn('operator-detail', HOME)

    def test_production_summary_has_no_builder_voice_actions(self):
        start = HOME.index('function renderProductionOverview')
        end = HOME.index('function refreshOverview', start)
        production = HOME[start:end]
        for phrase in ('Open my app', 'Check my changes', 'Help me fix a problem'):
            self.assertNotIn(phrase, production)
        self.assertIn('no release action is available here', production)

    def test_local_verdict_and_runtime_hedge_are_removed(self):
        summary = HOME[HOME.index('function renderServiceSummary'):
                       HOME.index('const topologyStateLabel')]
        self.assertNotIn('No service is down.', HOME)
        self.assertNotIn('connections drawn are declared, not observed', HOME)
        self.assertNotIn('status-sentence', summary)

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
        edge_css = HOME[HOME.index('.topology-art .edge {'):HOME.index('.topology-art .edge-label-bg')]
        self.assertIn('stroke: var(--line)', edge_css)
        for health in ('--ok', '--fail', '--warn', 'connected', 'latency'):
            self.assertNotIn(health, edge_css)

    def test_every_topology_state_has_distinct_rendering(self):
        for state in runner.SERVICE_PRESENTATIONS:
            self.assertIn('.topology-art .state-' + state, HOME)

    def test_legend_names_every_state_in_presentation_order(self):
        legend = HOME[HOME.index('<div class="topology-legend"'):
                      HOME.index('</div>', HOME.index('<div class="topology-legend"'))]
        self.assertEqual(
            list(runner.SERVICE_PRESENTATIONS),
            re.findall(r'data-state="([^"]+)"', legend),
        )

    def test_legend_hides_states_that_are_not_in_the_current_drawing(self):
        renderer = HOME[HOME.index('function renderTopology'):
                        HOME.index('function problemsFor')]
        self.assertIn("const present = new Set(drawn.map(node => node.presentation?.state || 'unchecked'))", renderer)
        self.assertIn('item.hidden = sourceMap || !present.has(item.dataset.state)', renderer)
        self.assertIn('.topology-legend span[hidden] { display: none; }', HOME)

    def test_empty_qa_and_production_sets_make_no_success_claim(self):
        self.assertIn("? cases\n      ? `${num(everRun)} of ${num(cases)} cases have ever been run.`", HOME)
        self.assertIn("There is nothing to prove yet. Write the first case on the QA board.", HOME)
        self.assertIn("No production checks are configured.", HOME)

    def test_normal_absence_still_renders_state_and_note(self):
        renderer = HOME[HOME.index('function topologyTooltip'):HOME.index('let topologyCloseTimer')]
        self.assertIn("normal_absence: 'not answering, expected off'", HOME)
        self.assertIn('node.note', renderer)

    def test_edge_labels_are_positioned_away_from_every_node(self):
        renderer = HOME[HOME.index('function edgeLabelPosition'):HOME.index('function problemsFor')]
        self.assertIn('Array.from(positions.values()).some', renderer)
        self.assertIn('!overlapsNode(candidate)', renderer)
        self.assertIn('edgeRoute(from, to, layout.positions)', renderer)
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

    def test_only_info_hover_and_focus_open_the_shared_panel(self):
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        self.assertIn('tabindex="0"', renderer)
        self.assertNotIn("target.addEventListener('pointerenter'", renderer)
        self.assertNotIn("target.addEventListener('focusin'", renderer)
        self.assertIn("info.addEventListener('pointerenter'", renderer)
        self.assertIn("info.addEventListener('pointerleave', scheduleTopologyTooltipClose)", renderer)
        self.assertIn("info.addEventListener('focusin'", renderer)
        self.assertIn("info.addEventListener('focusout'", renderer)
        self.assertIn('topology-tooltip', HOME)

    def test_node_body_openability_uses_the_resolved_http_link(self):
        self.assertEqual(
            [True, False, False, False],
            self.node_openability([
                {'kind': 'port', 'link': 'http://example.test'},
                {'kind': 'port', 'port': 5432},
                {'kind': 'container', 'link': ''},
                {'kind': 'group', 'link': 'http://example.test'},
            ]),
        )
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        self.assertIn('target="_blank" rel="noopener noreferrer"', renderer)
        self.assertIn('node-openable', renderer)

    def test_info_affordance_and_existing_triggers_share_one_tooltip(self):
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        self.assertEqual(1, HOME.count('id="topology-tooltip"'))
        self.assertIn('class="node-info" tabindex="0" role="button"', renderer)
        self.assertGreaterEqual(renderer.count('showTopologyTooltip(node, target)'), 4)
        self.assertIn("event.key !== 'Enter' && event.key !== ' '", renderer)

    def test_inert_body_click_opens_the_panel_while_openable_body_does_not(self):
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        body_click = renderer[renderer.index("body.addEventListener('click'"):
                              renderer.index("info.addEventListener('pointerenter'")]
        self.assertIn('if (!openable)', body_click)
        self.assertIn('showTopologyTooltip(node, target)', body_click)
        self.assertEqual(1, body_click.count('showTopologyTooltip(node, target)'))
        self.assertIn('else if (node.warn)', body_click)
        # The answer is asynchronous, so the click is cancelled first.
        self.assertLess(body_click.index('event.preventDefault()', body_click.index('else if (node.warn)')),
                        body_click.index('openAfterWarning('))

    def test_warning_is_drawn_and_confirmed_before_its_node_opens(self):
        renderer = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        tooltip = HOME[HOME.index('function topologyTooltip'):HOME.index('let topologyCloseTimer')]
        self.assertIn('class="node-warning"', renderer)
        self.assertIn('${esc(node.warn)}</text>', renderer)
        self.assertIn("openAfterWarning(body.getAttribute('href'), node.warn", renderer)
        self.assertIn('data-topology-warn="${esc(node.warn)}"', tooltip)
        self.assertIn('link.dataset.topologyWarn', HOME)
        self.assertIn("addEventListener('click', askBeforeWarnedLink)", HOME)
        self.assertNotIn('This is production.', renderer)

    def test_view_switch_lives_in_the_map_header_not_the_verdict(self):
        status = HOME[HOME.index('<section class="status-strip"'):
                      HOME.index('</section>', HOME.index('<section class="status-strip"'))]
        header = HOME[HOME.index('<header class="topology-head"'):
                      HOME.index('</header>', HOME.index('<header class="topology-head"'))]
        self.assertNotIn('topology-view-switch', status)
        self.assertIn('topology-view-switch', header)
        self.assertIn('aria-pressed="true">Simple', header)
        self.assertIn('margin-inline-start: auto', HOME)

    def test_header_centres_its_children_but_keeps_title_and_legend_on_a_baseline(self):
        head_rule = HOME[HOME.index('.topology-head {'):
                         HOME.index('.topology-head-main {')]
        main_rule = HOME[HOME.index('.topology-head-main {'):
                         HOME.index('.topology-head .topology-view-switch')]
        switch_rule = HOME[HOME.index('.topology-view-switch {'):
                           HOME.index('.topology-view-switch button {')]
        media = HOME[HOME.index('@media (max-width: 900px)'):
                     HOME.index('@media (max-width: 720px)')]
        self.assertIn('align-items: center', head_rule)
        self.assertIn('align-items: baseline', main_rule)
        self.assertNotIn('align-self', switch_rule)
        self.assertNotIn('.topology-head {', media)
        self.assertNotIn('.topology-head .topology-view-switch', media)

    def test_service_counts_still_come_from_render_service_summary(self):
        # The map's own renderer produces them, because it is the only code that
        # knows which view is on screen. The state poll only covers the case
        # where there is no map at all and the script list is all there is.
        render = HOME[HOME.index('function renderTopology'):HOME.index('function problemsFor')]
        self.assertIn('renderServiceSummary(drawn,', render)
        refresh = HOME[HOME.index('async function refreshState'):HOME.index('async function refreshProd')]
        self.assertIn('if (!s.topology && !current.architecture?.graph) renderServiceSummary(s.scripts || [])', refresh)

    def test_service_counts_are_inside_the_map_below_the_drawing(self):
        topology_start = HOME.index('<section class="topology ')
        topology_end = HOME.index('</section>', topology_start)
        canvas = HOME.index('<div class="topology-canvas"', topology_start)
        counts = HOME.index('id="topology-counts"', topology_start)
        self.assertLess(canvas, counts)
        self.assertLess(counts, topology_end)
        self.assertIn('class="topology-summary"', HOME[canvas:topology_end])

    def test_counts_have_one_producer_and_describe_the_view_being_drawn(self):
        # One producer, still. But the line sits under the drawing, inside the
        # same card, so it is read as a caption of what is on the screen: while
        # it counted every declared node, Simple drew six boxes and the caption
        # said twelve — including "1 normally off" about a node with no box.
        # It counts what is drawn, and names the remainder, which is also the
        # only place the Full view is advertised.
        self.assertEqual(1, HOME.count("$('topology-counts').textContent = parts.join(' · ')"))
        services = [
            {'kind': 'port', 'name': 'One', 'presentation': {'state': 'port_answering'}},
            {'kind': 'port', 'name': 'Two', 'presentation': {'state': 'port_answering'}},
            {'kind': 'external', 'name': 'Three', 'presentation': {'state': 'not_started'}},
        ]
        self.assertEqual('2 ports answering · 1 never started',
                         self.service_summary(services))
        self.assertEqual('2 ports answering · 1 never started · 6 more in Full view',
                         self.service_summary(services, 6))

    def test_local_page_starts_with_the_map_and_has_no_visible_strip_above_it(self):
        topology = HOME.index('<section class="topology ')
        production_strip = HOME.index('<section class="status-strip"')
        self.assertLess(topology, production_strip)
        strip_tag = HOME[production_strip:HOME.index('>', production_strip) + 1]
        self.assertIn('hidden', strip_tag)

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
        self.assertIn("localStorage.getItem(((window.CADDIE_PROJECT_PREFIX||'')+'console-topology-view'))", HOME)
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

    def test_node_names_reserve_space_before_the_info_hit_area_in_both_views(self):
        nodes = [
            {'id': 'short', 'tier': 'Clients', 'name': 'Short name'},
            {'id': 'long', 'tier': 'Clients', 'name': 'A considerably longer component'},
            {'id': 'main', 'tier': 'Application', 'name': 'Main component'},
        ]
        topology = {
            'tiers': ['Clients', 'Application'],
            'nodes': nodes,
            'groups': [],
            'edges': [{'from': 'short', 'to': 'main', 'label': 'HTTP'}],
        }
        layouts = self.topology_layouts(topology)
        by_id = {node['id']: node for node in nodes}
        for view, layout in layouts.items():
            for node_id, position in layout['positions'].items():
                with self.subTest(view=view, node=node_id):
                    name_right = position['x'] + 28 + len(by_id[node_id]['name']) * 6.5
                    icon_left = position['x'] + position['width'] - 28
                    self.assertLessEqual(name_right, icon_left)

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

    def test_connectors_avoid_every_node_and_plate_and_drawing_stays_in_viewbox(self):
        nodes = [
            *({'id': f'c{n}', 'tier': 'Clients', 'name': f'Client {n}'} for n in range(1, 5)),
            *({'id': f'a{n}', 'tier': 'Application', 'name': f'Worker {n}'} for n in range(1, 7)),
            *({'id': f'd{n}', 'tier': 'Data', 'name': f'Database {n}'} for n in range(1, 3)),
        ]
        for node in nodes:
            if node['id'] in {'c2', 'a2', 'a3', 'a4', 'a5', 'a6', 'd2'}:
                node['full_only'] = True
        topology = {
            'tiers': ['Clients', 'Application', 'Data'],
            'nodes': nodes,
            'groups': [],
            'edges': [
                *({'from': source, 'to': 'a1', 'label': 'REST'}
                  for source in ('c1', 'c2', 'c3', 'c4')),
                {'from': 'a1', 'to': 'a2', 'label': 'HTTP'},
                {'from': 'a1', 'to': 'a3', 'label': 'HTTP'},
                {'from': 'a1', 'to': 'd1', 'label': 'JDBC'},
                {'from': 'a2', 'to': 'd2', 'label': 'HTTP'},
                {'from': 'a4', 'to': 'a1', 'label': 'REST'},
                {'from': 'a5', 'to': 'a4', 'label': 'HTTP'},
            ],
        }
        for view, metrics in self.topology_geometry(topology).items():
            with self.subTest(view=view):
                self.assertTrue(metrics['visibility'])
                self.assertGreaterEqual(min(metrics['visibility']), .6)
                self.assertEqual(0, metrics['intersections'])
                self.assertGreaterEqual(metrics['minX'], 0)
                self.assertGreaterEqual(metrics['minY'], 0)
                self.assertLessEqual(metrics['maxX'], metrics['width'])
                self.assertLessEqual(metrics['maxY'], metrics['height'])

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

    def test_project_location_remains_available_only_in_production_details(self):
        working_copy = HOME[HOME.index('<h2 id="git-title"'):
                            HOME.index('</section>', HOME.index('<h2 id="git-title"'))]
        self.assertEqual(1, HOME.count('id="project-root"'))
        self.assertIn('id="project-root"', working_copy)
        self.assertIn('id="project-host"', working_copy)
        self.assertIn('id="copy-root"', working_copy)
        self.assertIn("else $('home-details').remove()", HOME)

    def test_board_card_is_first_and_local_overview_stays_three_cards(self):
        board = {
            'total': 5, 'open': 3, 'parked': 1,
            'open_columns': [
                {'id': 'doing', 'title': 'In progress', 'count': 2,
                 'one': 'in progress', 'many': 'in progress'},
                {'id': 'review', 'count': 1,
                 'title': 'Needs your review', 'one': 'needs your review',
                 'many': 'need your review'},
            ],
        }
        html = self.builder_overview(board, [
            {'id': 'T-2', 'title': 'Newer work', 'status': 'doing',
             'updated': '2026-09-14T10:00:00Z'},
            {'id': 'T-1', 'title': 'Older work', 'status': 'doing',
             'updated': '2026-09-13T10:00:00Z'},
        ])
        self.assertEqual(3, html.count('<section>'))
        self.assertLess(html.index('<h2>What is being worked on</h2>'),
                        html.index('<h2>What has been proved</h2>'))
        self.assertIn('<a class="action" href="/tasks">Open the board</a>', html)
        self.assertIn('3 open · 1 needs your review · 1 parked', html)
        self.assertLess(html.index('T-2'), html.index('T-1'))

    def test_board_card_uses_shared_loading_and_distinct_empty_states(self):
        self.assertIn('Loading current state…', self.builder_overview(None))
        self.assertIn('Nothing is on the board.', self.builder_overview({
            'total': 0, 'open': 0, 'open_columns': [],
        }))
        self.assertNotIn('0 cards are open', self.builder_overview({
            'total': 0, 'open': 0, 'open_columns': [],
        }))

    def test_home_has_one_readiness_decision_and_one_loading_vocabulary(self):
        readiness = HOME[HOME.index('const HOME_READINESS_COPY'):
                         HOME.index('function topologyForView')]
        self.assertEqual(1, HOME.count('Loading current state…'))
        self.assertEqual(1, readiness.count('homeReadiness.phase = phase'))
        for old_copy in ('Reading the board…', 'Reading QA…', 'Reading the working copy…',
                         'reading git…', 'checking services…', 'Reading current state…'):
            self.assertNotIn(old_copy, HOME)

    def test_first_load_reserves_every_home_region_before_fetching(self):
        readiness = HOME[HOME.index('function renderHomeReadiness'):
                         HOME.index('function topologyForView')]
        initializer = HOME[HOME.index('async function initializeLocalHome'):
                           HOME.index('async function refreshBoard')]
        self.assertIn("root.classList.add('home-awaiting')", readiness)
        self.assertIn("$('topology-placeholder')", readiness)
        for title in ('What is being worked on', 'What has been proved', 'Check my changes'):
            self.assertIn(title, readiness)
        self.assertNotIn("$('runs')", readiness)
        self.assertNotIn("$('git')", readiness)
        self.assertLess(initializer.index("setHomeReadiness('loading')"),
                        initializer.index('await Promise.all'))

    def test_map_reservation_uses_the_stored_view(self):
        readiness = HOME[HOME.index('function renderHomeReadiness'):
                         HOME.index('function setHomeReadiness')]
        self.assertIn("topologyView === 'full' ? '484px' : '412px'", readiness)
        self.assertIn('.topology.home-awaiting .topology-canvas', HOME)

    def test_view_switch_is_unavailable_until_the_map_is_ready(self):
        readiness = HOME[HOME.index('function renderHomeReadiness'):
                         HOME.index('function setHomeReadiness')]
        renderer = HOME[HOME.index('function renderTopology'):
                        HOME.index('function problemsFor')]
        self.assertIn("$('topology-view-switch').hidden = true", readiness)
        self.assertIn("$('topology-view-switch').hidden = sourceMap", renderer)

    def test_failed_initial_fetch_becomes_an_error_not_an_endless_loader(self):
        initializer = HOME[HOME.index('async function initializeLocalHome'):
                           HOME.index('async function refreshBoard')]
        catch = initializer[initializer.index('} catch (err) {'):]
        self.assertIn("setHomeReadiness('error')", catch)
        self.assertIn('HOME_READINESS_COPY.error', catch)

    def test_polls_never_reenter_first_load_readiness(self):
        polls = HOME[HOME.index('async function refreshBoard'):
                     HOME.index('// Only the half the switch')]
        self.assertNotIn('setHomeReadiness(', polls)
        startup = HOME[HOME.rindex('if (IS_PROD) {'):]
        self.assertIn('refreshHomeNow().finally', startup)
        self.assertIn('if (!document.hidden) refreshState()', startup)
        self.assertNotIn('setInterval(refreshHomeNow', startup)

    def test_board_card_reads_server_summary_without_deriving_card_counts(self):
        renderer = HOME[HOME.index('function renderBuilderOverview'):
                        HOME.index('function renderProductionOverview')]
        refresh = HOME[HOME.index('async function refreshBoard'):
                       HOME.index('async function refreshState')]
        self.assertIn('current.board = t.summary || null', refresh)
        self.assertIn('current.boardCards = t.tasks || []', refresh)
        self.assertIn('current.board.open', renderer)
        self.assertIn('current.board?.open_columns', renderer)
        self.assertNotIn('current.cards', HOME)

    def test_copy_path_keeps_using_the_moved_root_value(self):
        copy_start = HOME.index("event.target.closest('#copy-root[data-path]')")
        copy_handler = HOME[copy_start:HOME.index('if (IS_PROD) {', copy_start)]
        self.assertEqual(1, HOME.count('id="copy-root"'))
        self.assertIn('navigator.clipboard.writeText(button.dataset.path)', copy_handler)

    def test_the_working_copy_card_shows_commits_and_areas(self):
        """The card was a single sentence; git already knew more than that."""
        self.assertIn('git?.recent', HOME)
        self.assertIn('git?.areas', HOME)
        self.assertIn('class="commits"', HOME)

    def test_local_hides_lower_columns_while_production_keeps_their_renderers(self):
        startup = HOME[HOME.index("$('recheck').hidden = !IS_PROD"):]
        local = startup[startup.rindex('} else {'):]
        production = startup[startup.index('if (IS_PROD) {'):startup.rindex('} else {')]
        self.assertIn('if (homeDetails) {', startup)
        self.assertIn('homeDetails.root.hidden = false', startup)
        self.assertIn("else $('home-details').remove()", startup)
        self.assertNotIn('refreshGit()', local)
        self.assertNotIn("$('runs').innerHTML", local)
        self.assertIn("fetchJson('/api/scripts/state?runs=0')", HOME)
        self.assertIn("homeDetails ? '' : '?runs=0'", HOME)
        refresh_home = HOME[HOME.index('async function refreshHome'):
                            HOME.index('const refreshHomeNow')]
        self.assertIn('refreshGit()', refresh_home)
        self.assertIn('setInterval(refreshGit, 30000)', production)
        self.assertIn('homeDetails.runs.innerHTML = renderRuns', HOME)

    def test_local_teardown_has_no_later_direct_reference_to_removed_ids(self):
        details_start = HOME.index('<div class="dense" id="home-details"')
        details_end = HOME.index('\n\n\n\n</main>', details_start)
        removed_ids = set(re.findall(r'id="([^"]+)"', HOME[details_start:details_end]))
        removed_ids.remove('home-details')
        script = HOME[HOME.index('<script>') + len('<script>'):HOME.rindex('</script>')]
        fact_start = script.index('const homeDetails = IS_PROD ? {')
        fact_end = script.index('let topologyView', fact_start)
        fact = script[fact_start:fact_end]
        for element_id in removed_ids:
            with self.subTest(element_id=element_id):
                direct = "$('" + element_id + "')"
                self.assertIn(direct, fact)
                self.assertEqual(script.count(direct), fact.count(direct),
                                 'removed Local id is referenced after the guarded capability')

    def test_nothing_renders_below_local_overview(self):
        overview = HOME.index('<div class="overview" id="overview">')
        details = HOME.index('<div class="dense" id="home-details"', overview)
        detail_tag = HOME[details:HOME.index('>', details) + 1]
        self.assertIn('hidden', detail_tag)
        self.assertIn("else $('home-details').remove()", HOME)

    def test_board_lists_at_most_five_in_progress_cards_newest_first(self):
        board = {'total': 6, 'open': 6, 'open_columns': [
            {'id': 'doing', 'title': 'In progress', 'count': 4,
             'one': 'in progress', 'many': 'in progress'},
            {'id': 'queue', 'title': 'Queued', 'count': 2,
             'one': 'queued', 'many': 'queued'},
        ]}
        cards = [
            {'id': 'T-6', 'title': 'Sixth', 'status': 'doing', 'updated': '2026-09-09'},
            {'id': 'T-4', 'title': 'Fourth', 'status': 'doing', 'updated': '2026-09-11'},
            {'id': 'T-2', 'title': 'Second', 'status': 'doing', 'updated': '2026-09-13'},
            {'id': 'T-X', 'title': 'Not active', 'status': 'queue', 'updated': '2026-09-15'},
            {'id': 'T-1', 'title': 'First', 'status': 'doing', 'updated': '2026-09-14'},
            {'id': 'T-3', 'title': 'Third', 'status': 'doing', 'updated': '2026-09-12'},
            {'id': 'T-5', 'title': 'Fifth', 'status': 'doing', 'updated': '2026-09-10'},
            {'id': 'T-A', 'title': 'Archived', 'status': 'doing', 'updated': '2026-09-16',
             'archived': True},
        ]
        html = self.builder_overview(board, cards)
        visible = ['T-1', 'T-2', 'T-3', 'T-4', 'T-5']
        self.assertEqual(sorted(html.index(card_id) for card_id in visible),
                         [html.index(card_id) for card_id in visible])
        self.assertNotIn('T-6', html)
        self.assertNotIn('T-X', html)
        # The count beside this list excludes archived cards, so the list does
        # too; otherwise a card can be in the list and out of its own tally.
        self.assertNotIn('T-A', html)

    def test_long_board_titles_ellipsize_without_changing_card_height(self):
        title_rule = HOME[HOME.index('.work-title {'):HOME.index('.work-empty {')]
        self.assertIn('overflow: hidden', title_rule)
        self.assertIn('text-overflow: ellipsis', title_rule)
        self.assertIn('white-space: nowrap', title_rule)
        self.assertIn('height: 30px', HOME[HOME.index('.work-list li {'):
                                               HOME.index('.work-list li:first-child')])

    def test_overview_cards_keep_equal_height_in_loading_empty_and_full_states(self):
        # The placeholder reserves about a populated card's height (300px), so
        # data arriving moves Team and Architecture only by what a tall card
        # overflows. Loaded cards keep a smaller floor (240px): an empty card
        # is not padded out to the placeholder, and shrinks by at most 60px.
        # Neither state is shift-free; both stay at or below the old page.
        overview_rule = HOME[HOME.index('.overview section {'):
                             HOME.index('.areas {')]
        self.assertIn('min-height: 240px;', overview_rule[:overview_rule.index('}')])
        self.assertIn('.overview section.awaiting { min-height: 300px; }', overview_rule)
        self.assertNotIn('min-height: 367px', overview_rule)
        self.assertIn('<section class="awaiting">', HOME)
        readiness = HOME[HOME.index('function renderHomeReadiness'):
                         HOME.index('function setHomeReadiness')]
        self.assertIn('.map(title => `<section class="awaiting">', readiness)
        self.assertEqual(3, self.builder_overview(None).count('<section>'))
        self.assertEqual(3, self.builder_overview(
            {'total': 0, 'open': 0, 'open_columns': []}).count('<section>'))

    def test_board_bar_uses_reported_nonzero_columns_and_names_them(self):
        board = {'total': 3, 'open': 3, 'open_columns': [
            {'id': 'alpha', 'title': 'Alpha', 'count': 2, 'one': 'alpha', 'many': 'alpha'},
            {'id': 'zero', 'title': 'Zero', 'count': 0, 'one': 'zero', 'many': 'zero'},
            {'id': 'beta', 'title': 'Beta', 'count': 1, 'one': 'beta', 'many': 'beta'},
        ]}
        html = self.builder_overview(board)
        self.assertEqual(2, html.count('flex-grow:'))
        self.assertIn('Alpha <b>2</b>', html)
        self.assertIn('Beta <b>1</b>', html)
        self.assertNotIn('Zero', html)
        renderer = HOME[HOME.index('function renderBuilderOverview'):
                        HOME.index('function renderProductionOverview')]
        self.assertIn('(current.board?.open_columns || []).filter(column => column.count)', renderer)

    def test_board_counts_use_summary_and_fall_back_without_review_column(self):
        # Found by the column's stable id: renaming the printed title must not
        # silently empty the card, which title matching would have done.
        with_review = {'total': 3, 'open': 3, 'open_columns': [
            {'id': 'review', 'title': 'Ready for Mostafa', 'count': 2,
             'one': 'needs your review', 'many': 'need your review'},
        ]}
        self.assertIn('3 open · 2 need your review', self.builder_overview(with_review))
        without_review = {'total': 3, 'open': 3, 'open_columns': [
            {'id': 'queue', 'title': 'Queued', 'count': 3,
             'one': 'queued', 'many': 'queued'},
        ]}
        html = self.builder_overview(without_review)
        self.assertIn('<p class="board-counts">3 open</p>', html)

    def test_every_page_title_is_renamed_for_the_project_it_serves(self):
        """serve.py renames pages by rewriting one prefix. A page that does not
        carry it keeps whatever name it was authored with — which is how the
        Workspace tab spent a while advertising a different tool."""
        for page in sorted(web_assets.PAGES.values()):
            if page.name == 'projects.html': continue  # The project-independent hub owns this page.
            found = re.search(r'<title>([^<]*)</title>', page.read_text()[:4000])
            self.assertIsNotNone(found, '%s has no title' % page.name)
            self.assertTrue(
                found.group(1).startswith('Caddie console \u2014'),
                '%s title is %r, which serve.py will not rename'
                % (page.name, found.group(1)))
        served = (PACKAGE_DIR / 'serving' / 'serve.py').read_text()
        self.assertIn('body.replace("Caddie console \\u2014", "%s console \\u2014" % project.NAME)', served)

    def test_no_page_ships_a_provisional_product_name(self):
        for page in sorted(web_assets.PAGES.values()):
            self.assertNotIn('Caddie is a provisional', page.read_text(), page.name)

    def test_team_header_sets_the_parallel_limit_and_syncs_instructions_by_itself(self):
        team_js = web_assets.ASSETS['/team.js'].read_text()
        self.assertNotIn('Update team instructions', HOME)
        self.assertIn('<label class="team-limit" id="team-limit" for="team-max-parallel" hidden>Agents at once', HOME)
        self.assertEqual(10, HOME[HOME.index('id="team-max-parallel"'):HOME.index('</select>', HOME.index('id="team-max-parallel"'))].count('<option'))
        # The instructions line is shown only for a failed write; the button under it retries.
        self.assertIn('el(\'team-instructions\').hidden = !problem', team_js)
        self.assertIn('role="switch"', team_js)
        self.assertIn("{max_parallel:value}", team_js)

    def test_architecture_and_review_actions_live_on_home(self):
        self.assertIn('id="analyse-architecture"', HOME)
        self.assertIn('href="/tasks?column=review">Open Needs your review</a>', HOME)
        self.assertIn('.overview section { min-width: 0;', HOME)


if __name__ == '__main__':
    unittest.main()
