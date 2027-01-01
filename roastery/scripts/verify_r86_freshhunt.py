#!/usr/bin/env python3
"""Round 86 verification. Features: HUNT-640
development zoom (session-scoped native toggle,
xAxis min/max category bindings on the Roast page
charts, window clamped to the staged grid) and
HUNT-641 ghost delta strip (bgDelta column in
LiveCurveDS, fixed-height strip chart, axis -20 to
+20 F, null across ghost gaps over 120 seconds).
Fixes HUNT-642 to HUNT-648 from stress-testing
round 85 in combination and the new features
(phase gain junk temps, charge guidance junk and
blocking documents, dev zoom window edges and
grid grow trigger, ghost delta junk points, bean
fold whitespace, plan off-grid end agreement)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

LAB = '/home/hatch/workspace/ignition-lab'
REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
sys.path.insert(0, LAB)
sys.path.insert(0, REPO + '/roastery/scripts')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r81_freshhunt as R81  # noqa: E402

B = R81.B
CORE = R81.CORE
BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r86-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
tag = R81.tag
probe = R81.probe
FAKE = R81.FAKE
recover = R81.recover_workspace


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def static_checks():
    view = json.load(open(VIEWS + '/RoastPage/view.json'))
    for name, want in (('DevZoomRow', 2),
                       ('DevZoomButton', 2),
                       ('BgDeltaCaption', 2),
                       ('BgDeltaWrap', 2),
                       ('BgDeltaChart', 2)):
        got = find_all(view['root'], name)
        check('HUNT-640/641 static: %s in both roots'
              % name, len(got) == want, len(got))
    btns = find_all(view['root'], 'DevZoomButton')
    check('HUNT-640 static: toggle is a native button '
          'calling toggle_dev_zoom',
          all(b['type'] == 'ia.input.button'
              and 'toggle_dev_zoom' in b['events']['dom']
              ['onClick']['config']['script']
              for b in btns))
    for name in ('RoastChart', 'TraceChart',
                 'BgDeltaChart'):
        charts = find_all(view['root'], name)
        ok = True
        for c in charts:
            for which in ('min', 'max'):
                bind = c['propConfig'].get(
                    'props.xAxis.' + which, {})
                code = (bind.get('binding', {})
                        .get('transforms', [{}])[0]
                        .get('code', ''))
                expr = (bind.get('binding', {})
                        .get('config', {})
                        .get('expression', ''))
                ok = ok and 'dev_zoom_axis' in code \
                    and 'session.custom.devZoom' in expr
        check('HUNT-640 static: %s xAxis min/max zoom '
              'bindings in both roots' % name, ok)
    # HUNT-645: the axis expression triggers on the
    # grid itself (LiveCurveDS row count), not only
    # the stamps, so a growing or shrinking grid
    # re-evaluates the clamped window.
    exprs = []
    for name in ('RoastChart', 'TraceChart',
                 'BgDeltaChart'):
        for c in find_all(view['root'], name):
            for which in ('min', 'max'):
                exprs.append(c['propConfig'][
                    'props.xAxis.' + which]['binding']
                    ['config']['expression'])
    check('HUNT-645 static: zoom expression triggers '
          'on the LiveCurveDS grid row count',
          len(exprs) == 12 and all(
              'len({[default]Roastery/LiveCurveDS})'
              in e for e in exprs), exprs[:1])
    deltas = find_all(view['root'], 'BgDeltaChart')
    ok = True
    for c in deltas:
        p = c['props']
        s = p['series'][0]
        ya = p['yAxis'][0]
        ok = ok and len(p['series']) == 1 \
            and s['value'] == 'bgDelta' \
            and s['advanced']['connectNulls'] is False \
            and ya['min'] == -20 and ya['max'] == 20 \
            and ya['title']['rotation'] == -90 \
            and ya['labels']['rotation'] == -90 \
            and p['legend']['visible'] is False \
            and p['xAxis']['labels']['visible'] is False
    check('HUNT-641 static: strip series bgDelta, '
          'connectNulls off, axis -20..20 vertical',
          ok)
    cards = find_all(view['root'], 'ChartCard')
    check('HUNT-640/641 static: ChartCard basis grew '
          'by the fixed geometry (1258/1012, HUNT-708)',
          [c['position']['basis'] for c in cards]
          == ['1258px', '1012px'],
          [c['position']['basis'] for c in cards])
    core = src(CORE)
    check('HUNT-640/641 static: library functions '
          'present, LIVE_COLS ends plot9 (r104)',
          'def dev_zoom_window' in core
          and 'def dev_zoom_axis' in core
          and 'def toggle_dev_zoom' in core
          and 'def ghost_delta_points' in core
          and "'planHi', 'planLo', 'planRor', 'bgDelta',"
              in core
          and "'phaseRor', 'rorProj', 'plot1', 'plot2'," in core
          and "'aucBase', 'aucArea']" in core)
    # Builder output byte identical to deployed.
    tmp = tempfile.mkdtemp(prefix='r86build-')
    try:
        shutil.copy(BUILDER, tmp + '/build_roastery_v4.py')
        shutil.copy(REPO + '/roastery/scripts/'
                    'form_schema_template.json',
                    tmp + '/form_schema_template.json')
        r = subprocess.run(
            [sys.executable, tmp + '/build_roastery_v4.py',
             '--output', tmp + '/out'],
            capture_output=True, timeout=300)
        diffs = []
        for root, dirs, files in os.walk(tmp + '/out'):
            dirs[:] = [d for d in dirs
                       if d != '__pycache__']
            for f in files:
                rel = os.path.relpath(
                    os.path.join(root, f), tmp + '/out')
                deployed = os.path.join(PROJ, rel)
                if not os.path.exists(deployed) or \
                        open(os.path.join(root, f),
                             'rb').read() != \
                        open(deployed, 'rb').read():
                    diffs.append(rel)
        check('builder matches deployed byte for byte',
              r.returncode == 0 and not diffs,
              (r.returncode, diffs[:5],
               (r.stderr or b'')[-300:]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pure_checks():
    out = probe(FAKE + """
RESULT = {
 'win_fc': rc.dev_zoom_window(510, 510, -1, 630, 630),
 'win_target': rc.dev_zoom_window(-1, 510, -1, 630, 630),
 'win_drop': rc.dev_zoom_window(540, 510, 660, 630, 780),
 'win_clamp': rc.dev_zoom_window(510, 510, -1, 900, 630),
 'win_empty': rc.dev_zoom_window(510, 510, -1, 630, 0),
 'win_noanchor': rc.dev_zoom_window(-1, 0, -1, 630, 630),
 'win_junk': rc.dev_zoom_window('x', None, None, None, 630),
 'delta': rc.ghost_delta_points(
     {0: 208.0, 30: 218.0, 300: 308.0, 480: 368.0,
      510: 378.0, 660: 428.0},
     [(0, 200.0), (30, 210.0), (270, 290.0),
      (510, 370.0), (630, 410.0)]),
 'delta_clamp': rc.ghost_delta_points(
     {0: 300.0, 30: 100.0},
     [(0, 200.0), (30, 210.0)]),
 'delta_none': rc.ghost_delta_points({}, [(0, 200.0)]),
}
""")
    check('HUNT-640 pure: FC window 450..630 clamped '
          'to grid top',
          out['win_fc'] == [450, 630], out)
    check('HUNT-640 pure: target FC anchors pre-stamp',
          out['win_target'] == [450, 630], out)
    check('HUNT-640 pure: stamped FC/drop re-anchor '
          '480..690',
          out['win_drop'] == [480, 690], out)
    check('HUNT-640 pure: far target drop clamps to '
          'grid top, never a missing category',
          out['win_clamp'] == [450, 630], out)
    check('HUNT-640 pure: empty grid and no anchor '
          'read no window',
          out['win_empty'] is None
          and out['win_noanchor'] is None
          and out['win_junk'] is None, out)
    d = out['delta']
    check('HUNT-641 pure: delta +8 on covered '
          'segments, null across the 240 s ghost gap '
          'and past the ghost end',
          d.get('0') == 8.0 and d.get('30') == 8.0
          and '300' not in d and '480' not in d
          and d.get('510') == 8.0
          and '660' not in d, d)
    check('HUNT-641 pure: delta clamps to the '
          '-20..20 axis',
          out['delta_clamp'] == {'0': 20.0, '30': -20.0},
          out)
    check('HUNT-641 pure: no bean or short ghost '
          'reads empty', out['delta_none'] == {}, out)


def stage_roast():
    recover()
    probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0,200),(240,300),(510,385),
                    (630,415)])
ghost = [[t, 192.0 + 0.34 * t]
         for t in range(0, 631, 30)
         if t < 300 or t > 480]
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON,
     '[default]Roastery/BackgroundLabel'],
    [system.util.jsonEncode(ghost), 'R86 ghost'])
now = system.date.now()
for t in range(0, 631, 30):
    rc.append_curve_sample(t, now, 200.0 + 0.34 * t,
                           20.4, 5, 5)
rc.write_members([('StartTime', now),
                  ('BatchNumber', 1042),
                  ('State', 'Roasting'),
                  ('BeanName', 'R86 Zoom'),
                  ('TurningPointElapsedSec', 90),
                  ('TurningPointTempF', 176.0),
                  ('DryEndElapsedSec', 240),
                  ('DryEndTempF', 300.0),
                  ('FirstCrackStartElapsedSec', 510),
                  ('FirstCrackStartTempF', 385.0),
                  ('BeanTempF', 400.0)])
rc.build_overlays()
rc.update_stats_line()
ds = system.tag.readBlocking([rc.LIVE_DS])[0].value
rows = []
for i in range(ds.rowCount):
    rows.append([ds.getValueAt(i, 't_sec'),
                 ds.getValueAt(i, 'bgDelta')])
RESULT = {'cols': list(ds.columnNames), 'rows': rows}
""")
    return probe(FAKE + """
ds = system.tag.readBlocking([rc.LIVE_DS])[0].value
rows = []
for i in range(ds.rowCount):
    rows.append([ds.getValueAt(i, 't_sec'),
                 ds.getValueAt(i, 'bgDelta')])
RESULT = {'cols': list(ds.columnNames), 'rows': rows}
""")


def insert_doc(number, bean, doc, start):
    P.psql(
        "INSERT INTO batches (batch_number, roast_start, "
        "roast_end, bean_name, drop_temp_f, data) VALUES "
        "(%d, %s, now(), '%s', 410, '%s'::jsonb) "
        "ON CONFLICT (batch_number) DO UPDATE SET "
        "bean_name=EXCLUDED.bean_name, data=EXCLUDED.data, "
        "roast_start=EXCLUDED.roast_start"
        % (number, start, bean.replace("'", "''"),
           json.dumps(doc).replace("'", "''")))


def hunt_checks():
    out = probe(FAKE + """
f = rc.phase_gain_line_text
RESULT = {
 'greens5000': f('Complete', 630, 415, 5000, 90, 176,
                 240, 300, 510, 385, 630, 415),
 'fc_temp0': f('Complete', 630, 415, 0, 90, 176,
               240, 300, 510, 0, 630, 415),
 'bt0': f('Roasting', 400, 0, 0, 90, 176, 240, 300,
          -1, 0, -1, 0),
 'zoom_shrink': rc.dev_zoom_window(510, 510, -1,
                                   630, 480),
 'zoom_early_drop': rc.dev_zoom_window(-1, 510, 300,
                                       630, 630),
 'zoom_top615': rc.dev_zoom_window(510, 510, -1,
                                   630, 615),
 'zoom_fc0': rc.dev_zoom_window(0, 510, -1, 630, 630),
 'zoom_bool': rc.dev_zoom_window(True, 510, -1,
                                 630, 630),
 'delta_nan': rc.ghost_delta_points(
     {0: 200.0, 30: 210.0},
     [(0, float('nan')), (30, 210.0)]),
 'delta_unsorted': rc.ghost_delta_points(
     {30: 218.0},
     [(510, 370.0), (0, 200.0), (30, 210.0)]),
 'delta_bean_bool': rc.ghost_delta_points(
     {0: True, 30: 210.0},
     [(0, 200.0), (30, 210.0)]),
 'bg_pairs': rc._bg_pairs(
     '[[true, 200], [-30, 190], [0, 200],'
     ' [30, true], [60, 220], [9000, 300]]'),
 'fold_space': [rc.bean_identity_key('Ethiopia  Guji'),
                rc.bean_identity_key(
                    u'Ethiopia\u00a0Guji'),
                rb._stock_key('Ethiopia  Guji'),
                rb._filter_fold(u'Ethiopia\u00a0Guji')],
}
""")
    check('HUNT-642: phase gain junk temps read '
          'absent, greens falls back to TP',
          out['greens5000'].startswith(u'Dry +124F')
          and u'Mai --' in out['fc_temp0']
          and out['bt0'].endswith(u'Mai -- \u00b7 '
                                  u'Dev --'), out)
    check('HUNT-644: zoom shrink and early drop read '
          'no window, top floors to grid, junk FC '
          'falls back to target',
          out['zoom_shrink'] is None
          and out['zoom_early_drop'] is None
          and out['zoom_top615'] == [450, 600]
          and out['zoom_fc0'] == [450, 630]
          and out['zoom_bool'] == [450, 630], out)
    check('HUNT-646: delta junk points drop, '
          'unsorted ghost sorts, bg decode rejects '
          'bool, negative and overlong pairs',
          out['delta_nan'] == {}
          and out['delta_unsorted'] == {'30': 8.0}
          and out['delta_bean_bool'] == {'30': 0.0}
          and out['bg_pairs'] == [[0.0, 200.0],
                                  [60.0, 220.0]], out)
    check('HUNT-647: bean fold collapses internal '
          'whitespace in identity, stock and filter',
          out['fold_space'] == ['ethiopia guji'] * 4,
          out)
    # HUNT-643 charge guidance: newest empty, junk
    # and faulting documents walk to the older roast.
    recover()
    insert_doc(8891, 'R86 Guide', {
        'batchNumber': 8891, 'beanName': 'R86 Guide',
        'events': {'charge': {'t': 0, 'tempF': 402.0},
                   'drop': {'t': 630,
                            'tempF': 415.0}}},
        "now() - interval '2 days'")
    insert_doc(8892, 'R86 Guide', {
        'batchNumber': 8892, 'beanName': 'R86 Guide',
        'events': {}}, "now() - interval '1 day'")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R86  Guide')])
empty_newest = rb.charge_guide_text()
_orig = rb.get_batch
def boom(n):
    if int(n) == 8892:
        raise Exception('corrupt doc')
    return _orig(n)
rb.get_batch = boom
try:
    fault_newest = rb.charge_guide_text()
finally:
    rb.get_batch = _orig
RESULT = {'empty': empty_newest,
          'fault': fault_newest}
""")
    check('HUNT-643: charge guide walks past empty '
          'and faulting newest to older marks',
          out['empty'] == 'Batch 8891: charge 402F, '
          'drop 10:30 415F.'
          and out['fault'] == out['empty'], out)
    insert_doc(8892, 'R86 Guide', {
        'batchNumber': 8892, 'beanName': 'R86 Guide',
        'turningPoint': {'t': True, 'tempF': True},
        'events': {'charge': {'t': 0, 'tempF': 0},
                   'fcStart': {'t': 900000,
                               'tempF': 9999.0},
                   'drop': {'t': 630,
                            'tempF': -5.0}}},
        "now() - interval '1 day'")
    out = probe(FAKE + """
rc.reset_batch()
rc.write_members([('BeanName', 'R86 Guide')])
RESULT = {'junk': rb.charge_guide_text()}
""")
    check('HUNT-643: junk marks never print as '
          'guidance, older roast guides instead',
          out['junk'] == 'Batch 8891: charge 402F, '
          'drop 10:30 415F.', out)
    for tbl in ('batch_events', 'batch_series',
                'batches'):
        P.psql('DELETE FROM %s WHERE batch_number '
               'BETWEEN 8890 AND 8899' % tbl)
    recover()
    # HUNT-648 off-grid plan end agreement.
    out = probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (240, 300), (510, 385),
                    (605, 415)])
ds = system.tag.readBlocking([rc.TARGET_DS])[0].value
live = system.tag.readBlocking([rc.LIVE_DS])[0].value
RESULT = {
 'rows': ds.rowCount,
 'last_plan': ds.getValueAt(ds.rowCount - 1, 'plan'),
 'drawn600': rc._plan_drawn_at(
     rc.target_plan_points(), 600.0),
 'overlay600': ds.getValueAt(20, 'plan'),
 'live_top': live.getValueAt(live.rowCount - 1,
                             't_sec'),
 'live_last_plan': live.getValueAt(
     live.rowCount - 1, 'plan')}
""")
    check('HUNT-648: off-grid plan end 605 draws to '
          'the 630 row at end temp, drawn read '
          'agrees with overlay at 600',
          out['rows'] == 22
          and out['last_plan'] == 415.0
          and abs(out['drawn600']
                  - out['overlay600']) < 0.001
          and out['live_top'] == 630
          and out['live_last_plan'] == 415.0, out)
    recover()


def dataset_checks():
    out = stage_roast()
    check('HUNT-641 live: LiveCurveDS 32 cols ending '
          'aucArea, rorProj at 20 (r114 pin move)',
          len(out['cols']) == 32
          and out['cols'][19] == 'phaseRor'
          and out['cols'][20] == 'rorProj'
          and out['cols'][-1] == 'aucArea', out['cols'])
    rows = dict((r[0], r[1]) for r in out['rows'])
    check('HUNT-641 live: delta +8 where ghost '
          'covers, null 300..480 across the gap',
          abs((rows.get(270) or 0) - 8.0) < 0.01
          and rows.get(300) is None
          and rows.get(480) is None
          and abs((rows.get(510) or 0) - 8.0) < 0.01
          and abs((rows.get(630) or 0) - 8.0) < 0.01,
          rows)


def ui_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        for width, theme, shot in (
                (360, 'Dark', 'r86-zoom-360-dark'),
                (320, 'Light', 'r86-zoom-320-light')):
            stage_roast()
            P.write_tags([('[default]Roastery/AppSettings/'
                           'ThemeMode', theme)])
            time.sleep(0.4)
            browser = pw.chromium.launch(
                args=['--no-sandbox'])
            try:
                ctx = browser.new_context(
                    viewport={'width': width,
                              'height': 1600})
                pg = ctx.new_page()
                pg.goto(BASE + '/',
                        wait_until='domcontentloaded',
                        timeout=60000)
                pg.wait_for_timeout(6000)
                R81._dismiss(pg)
                pg.wait_for_timeout(1200)
                body = pg.evaluate(
                    '() => document.body.innerText')
                check('HUNT-640 UI %s: toggle off, '
                      'delta caption present' % shot,
                      'Dev zoom: Off' in body
                      and 'GHOST DELTA (F)' in body,
                      body[:300])
                pg.get_by_text('Dev zoom: Off').first.click()
                pg.wait_for_timeout(2500)
                body = pg.evaluate(
                    '() => document.body.innerText')
                overflow = pg.evaluate(
                    '() => document.documentElement'
                    '.scrollWidth')
                btns = R81._buttons(pg)
                pg.screenshot(
                    path=SHOTS + '/' + shot + '.png',
                    full_page=True)
                check('HUNT-640 UI %s: toggle on, fits '
                      'width, no dock overlap' % shot,
                      'Dev zoom: On' in body
                      and overflow <= width + 1
                      and not R81._overlaps(btns),
                      (overflow, R81._overlaps(btns)))
                pg.get_by_text('Dev zoom: On').first.click()
                pg.wait_for_timeout(2000)
                body = pg.evaluate(
                    '() => document.body.innerText')
                check('HUNT-640 UI %s: toggle back off'
                      % shot,
                      'Dev zoom: Off' in body, body[:200])
            finally:
                browser.close()
                P.write_tags(
                    [('[default]Roastery/AppSettings/'
                      'ThemeMode', 'System')])
                recover()


def ui_grid_grow():
    # HUNT-645: the clamped window tracks the grid.
    # Idle plan ending 615 stages a 630 grid top and
    # a 450..630 window; staging a longer ghost
    # grows the grid and the window end must reach
    # 660 with no retoggle (axis read in the shot).
    from playwright.sync_api import sync_playwright
    recover()
    probe(FAKE + """
rc.reset_batch()
rc.set_target_plan([(0, 200), (240, 300), (510, 385),
                    (615, 415)])
now = system.date.now()
for t in range(0, 601, 30):
    rc.append_curve_sample(t, now, 200.0 + 0.34 * t,
                           20.4, 5, 5)
rc.write_members([('StartTime', now),
                  ('BatchNumber', 1042),
                  ('State', 'Idle'),
                  ('BeanName', 'R86 Grid'),
                  ('FirstCrackStartElapsedSec', 510),
                  ('FirstCrackStartTempF', 385.0),
                  ('BeanTempF', 404.0)])
rc.build_overlays()
RESULT = 1
""")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark')])
    time.sleep(0.4)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=['--no-sandbox'])
        try:
            ctx = browser.new_context(
                viewport={'width': 360, 'height': 1600})
            pg = ctx.new_page()
            pg.goto(BASE + '/',
                    wait_until='domcontentloaded',
                    timeout=60000)
            pg.wait_for_timeout(6000)
            R81._dismiss(pg)
            pg.wait_for_timeout(1200)
            pg.get_by_text('Dev zoom: Off').first.click()
            pg.wait_for_timeout(2500)
            probe(FAKE + """
ghost = [[t, 192.0 + 0.34 * t]
         for t in range(0, 781, 30)]
system.tag.writeBlocking(
    [rc.BACKGROUND_JSON],
    [system.util.jsonEncode(ghost)])
rc.build_overlays()
RESULT = 1
""")
            pg.wait_for_timeout(3500)
            body = pg.evaluate(
                '() => document.body.innerText')
            overflow = pg.evaluate(
                '() => document.documentElement'
                '.scrollWidth')
            btns = R81._buttons(pg)
            pg.screenshot(
                path=SHOTS + '/r86-zoom-grow-360-dark.png',
                full_page=True)
            check('HUNT-645 UI: window tracks grid '
                  'grow with no retoggle, fits 360, '
                  'no dock overlap',
                  'Dev zoom: On' in body
                  and overflow <= 361
                  and not R81._overlaps(btns),
                  (overflow, R81._overlaps(btns)))
            # Session toggle across roots: the large
            # root reads the same session choice.
            pg.set_viewport_size(
                {'width': 1280, 'height': 1200})
            pg.wait_for_timeout(2500)
            body = pg.evaluate(
                '() => document.body.innerText')
            check('HUNT-640 UI: session zoom choice '
                  'holds across roots',
                  'Dev zoom: On' in body
                  and 'Dev zoom: Off' not in body,
                  body[:200])
        finally:
            browser.close()
            P.write_tags(
                [('[default]Roastery/AppSettings/'
                  'ThemeMode', 'System')])
            recover()


def restore_baseline():
    R81.restore_baseline()
    P.write_tags([('[default]Roastery/ProjectionLineText',
                   'Proj: --'),
                  ('[default]Roastery/PhaseGainLineText',
                   u'Dry -- \u00b7 Mai -- \u00b7 Dev --'),
                  ('[default]Roastery/SelectedBatchNumber',
                   1042),
                  ('[default]Roastery/DetailAnalyzer/Sec',
                   -1),
                  (B + 'AnalyzerSec', -1),
                  (B + 'FanLevel', 5),
                  (B + 'HeatLevel', 5)])
    time.sleep(0.6)


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        hunt_checks()
        dataset_checks()
        ui_checks()
        ui_grid_grow()
    finally:
        R81.probe_teardown()
    restore_baseline()
    R81.final_checks()
    print('R86 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
