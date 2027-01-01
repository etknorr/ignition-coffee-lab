#!/usr/bin/env python3
"""Round 91 verification. Features HUNT-710 segment
analysis start choices (fit start and analysis start:
Dry End, FC minus 120s, Charge plus 180s, the Artisan
choices), HUNT-711 segment merge threshold presets
(Fine, Std, Coarse, Off over Artisan samples and delta
thresholds), HUNT-712 delta RoR projection line beside
the BT projection. Static guards, pure math probes, and
live BatchDetail clicks at 360 dark and 320 light with
button centering and gap checks from the round 90
spacing system."""
import json
import os
import sys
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

BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r91-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE

SEG_BUTTONS = (
    'SegFitDryButton', 'SegFitFcButton',
    'SegFitCustomButton', 'SegStartDryButton',
    'SegStartFcButton', 'SegStartCustomButton',
    'SegMergeFineButton', 'SegMergeStdButton',
    'SegMergeCoarseButton', 'SegMergeOffButton')


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def walk(node):
    if isinstance(node, dict):
        yield node
        for ch in node.get('children', []) or []:
            for n in walk(ch):
                yield n


def static_checks():
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    builder = src(BUILDER)
    check('HUNT-710/711 static: batches carries start '
          'choices and merge presets',
          all(n in batches for n in (
              'HUNT-710', 'HUNT-711',
              'SEG_MERGE_PRESETS',
              "start_choice == 'fc120'",
              "start_choice == 'custom'",
              'def _ror_segments(rors, samples=3, '
              'delta=1.08)')))
    check('HUNT-712 static: core carries RoR projection, '
          'LIVE_COLS 32 aucArea last (r114)',
          all(n in core for n in (
              'HUNT-712', 'def ror_projection_points(',
              'def _projection_setup(',
              "'phaseRor', 'rorProj', 'plot1', 'plot2',",
              "'plot8', 'plot9', 'aucBase', 'aucArea']")))
    detail = json.load(open(VIEWS + '/BatchDetail/view.json'))
    check('HUNT-710/711 static: session props default '
          'dry, dry, std',
          detail['custom'].get('segStart') == 'dry'
          and detail['custom'].get('segFitStart') == 'dry'
          and detail['custom'].get('segMerge') == 'std')
    ok = True
    for name in SEG_BUTTONS:
        found = find_all(detail['root'], name)
        ok = ok and len(found) == 1 \
            and found[0]['type'] == 'ia.input.button' \
            and 'segment_fit_select' in json.dumps(found[0]) \
            and 'seg_button_classes' in json.dumps(found[0])
    check('HUNT-710/711 static: ten native choice '
          'buttons wired to segment_fit_select', ok)
    card = find_all(detail['root'], 'SegmentCard')
    check('HUNT-710/711 static: SegmentCard basis auto '
          '(r104 HUNT-870)',
          len(card) == 1
          and card[0]['position']['basis'] == 'auto')
    bad = []
    for node in walk(detail['root']):
        dom = (node.get('events') or {}).get('dom') or {}
        if 'onClick' in dom and node.get('type') \
                != 'ia.input.button':
            bad.append(node.get('meta', {}).get('name'))
    check('static button guard: BatchDetail onClicks '
          'are native buttons', not bad, bad)
    roast = json.load(open(VIEWS + '/RoastPage/view.json'))
    charts = find_all(roast['root'], 'RoastChart')
    ok = len(charts) == 2
    for ch in charts:
        series = [x for x in ch['props']['series']
                  if x['value'] == 'rorProj']
        ok = ok and len(series) == 1 \
            and series[0]['label'] == 'RoR Proj' \
            and series[0]['advanced']['yAxis'] == 1 \
            and series[0]['advanced']['connectNulls'] \
            is False \
            and series[0]['line']['type'] == 'dashed'
    check('HUNT-712 static: both RoastChart roots carry '
          'RoR Proj on the RoR axis', ok)
    validator = src(REPO + '/roastery/scripts/'
                    'validate_roastery_artisan.py')
    check('HUNT-710/711 static: validator allowlist '
          'carries the choice buttons',
          all(n in validator for n in SEG_BUTTONS))
    bcode = src(PROJ + '/ignition/script-python/'
                'roastery/batches/code.py')
    check('HUNT-713 static: three point plan middle '
          'never scores as Dry End',
          bcode.count('_dry_anchor = _plan[1]') == 1
          and 'HUNT-713' in bcode)
    ccode = src(PROJ + '/ignition/script-python/'
                'roastery/core/code.py')
    check('HUNT-714 static: A/B labels clear event '
          'buckets and coincide as A/B',
          'HUNT-714' in ccode and "'A/B'" in ccode)
    seg_rows = [c for c in walk(detail['root'])
                if c.get('meta', {}).get('name') in
                ('SegmentButtons',
                 'SegmentButtons2',
                 'SegmentFitStartButtons',
                 'SegmentStartButtons',
                 'SegmentMergeButtons')]
    check('HUNT-715 static: segment button rows fund '
          'the 44px button height',
          len(seg_rows) == 5 and all(
              c['position']['basis'] == '44px'
              for c in seg_rows),
          str([c['position'].get('basis')
               for c in seg_rows]))
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
doc = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                  'fcStart': {'t': 510, 'tempF': 385},
                  'drop': {'t': 630, 'tempF': 415}},
       'turningPoint': {'t': 90, 'tempF': 180}}
res['dry'] = rb._segment_interval(doc, [], 'dry')
res['fc120'] = rb._segment_interval(doc, [], 'fc120')
res['custom'] = rb._segment_interval(doc, [], 'custom')
nofc = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                   'drop': {'t': 630, 'tempF': 415}}}
res['fc120_nofc'] = rb._segment_interval(
    nofc, [], 'fc120')
short = {'events': {'dryEnd': {'t': 60, 'tempF': 250},
                    'drop': {'t': 150, 'tempF': 320}}}
res['custom_short'] = rb._segment_interval(
    short, [], 'custom')
curve = [(float(t), 200.0 + 0.55 * t
          - 0.00035 * t * t
          + 2.0e-7 * t * t * t)
         for t in range(0, 631, 5)]
rors = [(t, 33.0 - 0.042 * t) for t, v in curve]
base = rb.segment_analysis(doc, curve, rors, 'x2')
res['base'] = [base['summary'], base['interval'],
               len(base['rows'])]
fc = rb.segment_analysis(doc, curve, rors, 'x2',
                         start_choice='fc120')
res['fc'] = [fc['summary'], fc['interval']]
fitfc = rb.segment_analysis(doc, curve, rors, 'x2',
                            fit_start_choice='fc120')
res['fitfc'] = [fitfc['summary'], fitfc['rmseBt'],
                base['rmseBt']]
ln = rb.segment_analysis(doc, curve, rors, 'ln')
res['ln'] = ln['summary']
junk = rb.segment_analysis(doc, curve, rors, 'x2',
                           start_choice='junk',
                           merge='junk',
                           fit_start_choice='junk')
res['junk'] = [junk['summary'], junk['startChoice'],
               junk['merge'], junk['fitStartChoice']]
wiggle = [(float(t), 20.0 + (0.4 if (t // 10) % 2
                             else -0.4))
          for t in range(240, 631, 5)]
counts = {}
for name in ('fine', 'std', 'coarse', 'off'):
    r = rb.segment_analysis(doc, curve, wiggle, 'x2',
                            merge=name)
    counts[name] = len(r['rows'])
res['merge_counts'] = counts
res['merge_junk'] = len(rb._ror_segments(
    wiggle, 'junk', None))
res['merge_std'] = len(rb._ror_segments(wiggle))
# HUNT-712 projection agreement, tags faked.
_orig = rc.read_members
rc.read_members = lambda names: {
    'ProjectionEnabled': True,
    'ProjectionMode': 'Quadratic',
    'State': 'Roasting'}
pts = [(float(t), 300.0 + 0.3 * t)
       for t in range(300, 421, 10)]
prors = [(float(t), 24.0 - 0.02 * (t - 300))
         for t in range(300, 421, 10)]
res['bt_proj'] = rc.projection_points(pts, prors)
res['ror_proj'] = rc.ror_projection_points(pts, prors)
rc.read_members = lambda names: {
    'ProjectionEnabled': True,
    'ProjectionMode': 'Linear', 'State': 'Roasting'}
res['ror_lin'] = rc.ror_projection_points(pts, prors)
rc.read_members = lambda names: {
    'ProjectionEnabled': False,
    'ProjectionMode': 'Linear', 'State': 'Roasting'}
res['ror_off'] = rc.ror_projection_points(pts, prors)
rc.read_members = _orig
res['live_cols'] = [len(rc.LIVE_COLS), rc.LIVE_COLS[-1],
                    rc.empty_live_dataset().columnCount]
RESULT = res
""")
    check('HUNT-710 pure: interval choices dry, fc120, '
          'custom',
          out['dry'] == [240.0, 630.0]
          and out['fc120'] == [390.0, 630.0]
          and out['custom'] == [180.0, 630.0], out)
    check('HUNT-710 pure: missing anchors fall back '
          'truthfully',
          out['fc120_nofc'] == [240.0, 630.0]
          and out['custom_short'] == [60.0, 150.0], out)
    check('HUNT-710 pure: fc120 analysis interval and '
          'summary name the choice',
          out['fc'][1] == [390.0, 630.0]
          and 'start fc120' in out['fc'][0], out['fc'])
    check('HUNT-710 pure: fit start moves the fit, '
          'summary names it',
          'fit start fc120' in out['fitfc'][0]
          and abs(out['fitfc'][1] - out['fitfc'][2]) > 0.01,
          out['fitfc'])
    check('HUNT-710 pure: ln still analyzes, junk '
          'choices normalize to defaults',
          'ln ' in out['ln']
          and out['junk'][1:] == ['dry', 'std', 'dry'],
          (out['ln'], out['junk']))
    mc = out['merge_counts']
    check('HUNT-711 pure: merge presets order row '
          'counts off, fine, std, coarse',
          mc['off'] >= mc['fine'] >= mc['std']
          >= mc['coarse'] and mc['off'] > mc['coarse'],
          mc)
    check('HUNT-711 pure: junk thresholds read as '
          'Artisan defaults',
          out['merge_junk'] == out['merge_std'], out)
    bt = out['bt_proj']
    rp = out['ror_proj']
    agree = len(bt) == len(rp) and len(bt) > 2
    if agree:
        for i in range(1, len(bt)):
            step_ror = (bt[i][1] - bt[i - 1][1]) / \
                (bt[i][0] - bt[i - 1][0]) * 60.0
            avg = (rp[i][1] + rp[i - 1][1]) / 2.0
            if abs(step_ror - avg) > 0.6:
                agree = False
    check('HUNT-712 pure: RoR projection is the RoR '
          'the BT projection integrates', agree,
          (bt[:3], rp[:3]))
    check('HUNT-712 pure: linear RoR projection flat, '
          'disabled empty, cols 32',
          all(abs(v - out['ror_lin'][0][1]) < 1e-9
              for _t, v in out['ror_lin'])
          and out['ror_off'] == []
          and out['live_cols'] == [32, 'aucArea', 32], out)


GEO_JS = """() => {
  const vis = e => { const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0; };
  const offs = [];
  for (const b of document.querySelectorAll('button')) {
    if (!vis(b)) continue;
    const r = b.getBoundingClientRect();
    const t = b.querySelector('.text');
    if (!t || !(b.innerText || '').trim()
        || r.height < 28) continue;
    const tr = t.getBoundingClientRect();
    offs.push({label: (b.innerText || '').trim()
                    .slice(0, 24),
                  off: Math.abs((tr.y + tr.height / 2)
                                - (r.y + r.height / 2))});
  }
  const seg = [...document.querySelectorAll('button')]
    .filter(vis).map(b => (b.innerText || '').trim());
  return {sw: document.documentElement.scrollWidth,
          offs: offs, labels: seg,
          text: document.body.innerText.slice(0, 30000)};
}"""


def ui_detail(pw, width, theme):
    tag = 'detail %d %s' % (width, theme.lower())
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.5)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(2000)
        if width == 360:
            # Click FC -120s analysis start, then
            # Coarse merge, by component path.
            # FC -120s appears in Fit and Start rows;
            # the Start row is the second. Coarse is
            # unique. Component paths are numeric, so
            # drive by role and name (round 56 lesson:
            # same-named buttons need the nth).
            pg.get_by_role(
                'button', name='FC-120',
                exact=True).nth(1).click(timeout=20000)
            pg.wait_for_timeout(2500)
            pg.get_by_role(
                'button', name='Coarse',
                exact=True).first.click(timeout=20000)
            pg.wait_for_timeout(2500)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/r91-detail-%d-%s.png'
                      % (width, theme.lower()),
                      full_page=True)
    finally:
        browser.close()
    check('HUNT-710/711 UI %s: no horizontal overflow'
          % tag, g['sw'] <= width + 1, g['sw'])
    for label in ('Dry', 'FC-120', 'Custom',
                  'Fine', 'Std', 'Coarse', 'Off'):
        check('HUNT-710/711 UI %s: %s button present'
              % (tag, label), label in g['labels'],
              g['labels'])
    offs = g['offs']
    check('HUNT-705 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 10
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])
    if width == 360:
        check('HUNT-710/711 UI %s: summary names fc120 '
              'start and coarse merge' % tag,
              'start fc120' in g['text']
              and 'merge coarse' in g['text'],
              g['text'][-800:])


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
    finally:
        R81.probe_teardown()
    R81.probe_setup()
    try:
        probe(FAKE + "RESULT = rb.stage_detail(1042)\n")
    finally:
        R81.probe_teardown()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ui_detail(pw, 360, 'Dark')
        ui_detail(pw, 320, 'Light')
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'System')])
    print('R91 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
