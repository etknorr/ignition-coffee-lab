#!/usr/bin/env python3
"""Round 115 verification. HUNT-1021 comparator
curve-kind visibility plus BBP metrics rows
(Artisan compareBT / compareDeltaBT /
compareMainEvents, canvas.py:958-961,
comparator.py flagChanged; compareBBP /
compareRoast BBP segment). Single probe: ET
and DeltaET kinds skipped, no pre-charge series
stored so BBP maps to metrics rows from the
stored bbp subdocument, not a curve segment.
Root tags CompareShowBt / CompareShowRor
default on, CompareShowEvents default off
(shipped marks default), all riding the
settings backup strict. Deploy, static guards
and scratch build byte identical zero
exclusions, pure BBP rows and kind reads,
live compare drawing and caption, backup
strict carry and junk refusal, UI 360 dark and
320 light with spacing and centering measured
live, lab restore. Not the full battery.
"""
import json
import os
import shutil
import subprocess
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
import verify_r109_freshhunt as R109  # noqa: E402
import verify_r110_freshhunt as R110  # noqa: E402
import verify_r114_freshhunt as R114  # noqa: E402
from api27m import api  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
SHOTS = LAB + '/r115-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R109.FAKE
NEW_TAGS = [('CompareShowBt', 'Boolean', True),
            ('CompareShowRor', 'Boolean', True),
            ('CompareShowEvents', 'Boolean', False)]

# Own geometry helper (visual QA skill): btns,
# offs, sw and text for the shared geo_checks,
# plus the Curves row measured edge to edge:
# caption right to BT button left (roast-gap-8,
# token --roast-space-2 is 8px) and BT button
# right to RoR button left.
GEO_JS = """() => {
  const btns = []; const offs = [];
  for (const b of document.querySelectorAll('button')) {
    const r = b.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    btns.push({t: (b.innerText || '').trim(),
               x: r.x, y: r.y, w: r.width,
               h: r.height});
    const t = b.querySelector('.text');
    if (!t || !(b.innerText || '').trim()
        || r.height < 28) continue;
    const tr = t.getBoundingClientRect();
    offs.push({label: (b.innerText || '').trim()
                    .slice(0, 28),
               off: Math.abs((tr.y + tr.height / 2)
                             - (r.y + r.height / 2))});
  }
  let cap = null;
  for (const e of document.querySelectorAll('*')) {
    if ((e.innerText || '').trim().toUpperCase() === 'CURVES'
        && e.children.length === 0) {
      const r = e.getBoundingClientRect();
      if (r.width > 0) cap = r;
    }
  }
  let gaps = null;
  if (cap) {
    const near = btns.filter(b =>
      Math.abs(b.y - cap.y) < 40 && b.x >= cap.x);
    const bt = near.find(b => b.t === 'BT');
    const ror = near.find(b => b.t === 'RoR');
    if (bt && ror) {
      gaps = {
        cap_to_bt: bt.x - (cap.x + cap.width),
        bt_to_ror: ror.x - (bt.x + bt.w),
        bt_w: bt.w, ror_w: ror.w,
        cap_y: cap.y, bt_y: bt.y};
    }
  }
  const ovs = [...document.querySelectorAll(
    '.ia_qualityOverlay')].filter(e => {
      const r = e.getBoundingClientRect();
      return r.width > 0 && r.height > 0; }).length;
  return {btns: btns, offs: offs, gaps: gaps,
          ovs: ovs,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 90000)};
}"""


def targeted_recover():
    R114.targeted_recover()
    try:
        P.write_tags([(R + 'CompareShowBt', True),
                      (R + 'CompareShowRor', True),
                      (R + 'CompareShowEvents', False),
                      (R + 'BtFunction', ''),
                      (R + 'DeltaBtFunction', ''),
                      (R + 'AucShowArea', False)])
    except Exception as exc:
        print('r115 recover writes:', exc)
    time.sleep(0.4)


def deploy():
    missing = []
    for name, dtype, val in NEW_TAGS:
        st, out = api('GET', '/tags/read',
                      body=json.dumps(
                          {'tags': [R + name]}))
        res = (out.get('results') or [{}])[0] \
            if st == 200 else {}
        q = (res.get('quality') or {}).get('code', 0)
        if st != 200 or q < 0:
            missing.append((name, dtype, val))
    print('missing tags:', [m[0] for m in missing])
    R81.probe_setup()
    if missing:
        defs = [{'name': n, 'tagType': 'AtomicTag',
                 'valueSource': 'memory',
                 'dataType': d, 'value': v}
                for n, d, v in missing]
        out = probe(
            "import system\n"
            "r = system.tag.configure("
            "'[default]Roastery', %r, 'm')\n"
            "RESULT = [str(x) for x in r]\n" % (defs,))
        print('configure:', out)
    dst = LAB + '/gateway-2027-maker/data/projects/Roastery/'
    r = subprocess.run(['rsync', '-a', '--delete',
                        '--exclude', '__pycache__',
                        PROJ + '/', dst],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    st, out = api('POST', '/scan/projects')
    print('scan:', st)
    shutil.copy(BUILDER, LAB + '/build_roastery_v4.py')
    time.sleep(3)


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def static_checks():
    core = src(R81.CORE)
    batches = src(REPO + '/roastery/project/Roastery'
                  '/ignition/script-python/roastery'
                  '/batches/code.py')
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-1021 static: number, reader and '
          'tags in library, builder mirror and '
          'setup, backup rows strict',
          'HUNT-1021' in core and 'HUNT-1021' in batches
          and 'HUNT-1021' in builder
          and 'def compare_kind_on(' in core
          and 'def toggle_compare_kind(' in batches
          and all("mem('%s'" % n in setup
                  for n, _d, _v in NEW_TAGS)
          and all("('%s', 'bool', None, None)" % n
                  in core for n, _d, _v in NEW_TAGS)
          and "'BBP time'" in batches
          and "'BBP out'" in batches)
    view = json.load(open(VIEWS + '/BatchesPanel'
                          '/view.json'))
    cust = view['custom']
    row = find_all(view['root'], 'CompareKindRow')
    labels = []
    ok = len(row) == 1 \
        and cust.get('cmpShowBt') is True \
        and cust.get('cmpShowRor') is True \
        and cust.get('cmpShowMarks') is False
    if row:
        labels = [c['props']['text']
                  for c in row[0]['children']]
        ok = ok and row[0]['props']['style'][
            'classes'] == 'roast-gap-8' and all(
            c['type'] == 'ia.input.button'
            and c['position'] == {'grow': 0,
                                  'shrink': 1,
                                  'basis': '88px'}
            for c in row[0]['children'][1:])
    check('HUNT-1021 static view: Curves row '
          'native buttons, gap class, defaults',
          ok and labels == ['Curves', 'BT', 'RoR'],
          labels)
    R81.scratch_build_check()


PURE = r'''
def slot(n, doc):
    return {'slot': 'A' if n == 1 else 'B',
            'number': 9000 + n, 'bean': 'Test',
            'doc': doc}
good = {'bbp': {'time_sec': 245.0,
                'bottom_temp_f': 212.4,
                'bottom_sec': 180.0,
                'ror_in_f_min': -18.25,
                'ror_out_f_min': 9.96}}
junk = {'bbp': {'time_sec': '245',
                'bottom_temp_f': True,
                'bottom_sec': -5,
                'ror_in_f_min': 0.01,
                'ror_out_f_min': 5000}}
rows = rb.compare_metrics_rows(
    [slot(1, good), slot(2, junk)], {},
    ref_slot='A')
by = dict((r[0], r[1:]) for r in rows)
empty = rb.compare_metrics_rows([], {})
eby = dict((r[0], r[1:]) for r in empty)
zero = rb.compare_metrics_rows(
    [slot(1, {'bbp': {'time_sec': 0.4,
                      'bottom_temp_f': 0.2,
                      'bottom_sec': 0,
                      'ror_in_f_min': 0.0,
                      'ror_out_f_min': -0.0}})],
    {}, ref_slot='A')
zby = dict((r[0], r[1:]) for r in zero)
RESULT = {'labels': [r[0] for r in rows],
          'bbp': [by[k] for k in
                  ('BBP time', 'BBP low',
                   'BBP low@', 'BBP in',
                   'BBP out')],
          'empty_bbp': [eby[k] for k in
                        ('BBP time', 'BBP low',
                         'BBP low@',
                         'BBP in',
                         'BBP out')],
          'zero_bbp': [zby[k] for k in
                       ('BBP time', 'BBP low',
                        'BBP low@',
                        'BBP in',
                        'BBP out')]}
'''


def pure_checks():
    out = probe(FAKE + PURE)
    check('HUNT-1021 pure BBP rows: exact values, '
          'junk dashes, empty dashes, honest '
          'zero bottom-at and flat RoR',
          out['bbp'] == [['4:05', '--', '--'],
                         ['212F', '--', '--'],
                         ['3:00', '--', '--'],
                         ['-18.2', '--', '--'],
                         ['10.0', '--', '--']]
          and all(r == ['--'] * 3
                  for r in out['empty_bbp'])
          and out['zero_bbp'] == [
              ['--', '--', '--'],
              ['--', '--', '--'],
              ['0:00', '--', '--'],
              ['0.0', '--', '--'],
              ['0.0', '--', '--']],
          out)
    check('HUNT-1021 pure BBP rows sit between '
          'Loss and Shift, RMSE rows last',
          out['labels'].index('BBP time')
          == out['labels'].index('Loss') + 1
          and out['labels'].index('Shift')
          == out['labels'].index('BBP out') + 1
          and out['labels'][-1] == 'RMSE RoR',
          out['labels'])


LIVE = r'''
import system
s = mk()
c = s.view.custom
c.cmpA = 1042; c.cmpB = 1043; c.cmpC = 0
c.cmpShowA = True; c.cmpShowB = True
c.cmpShowC = True
c.cmpOffA = 0; c.cmpOffB = 0; c.cmpOffC = 0
c.cmpFocus = ''
c.cmpShowBt = True; c.cmpShowRor = True
c.cmpShowMarks = False
def cols(ds, names):
    idx = [list(ds.columnNames).index(n)
           for n in names]
    return [sum(1 for r in range(ds.rowCount)
                if ds.getValueAt(r, i) is not None)
            for i in idx]
rb.build_compare(s)
base = {'caption': c.compareCaption,
        'cols': cols(c.compareDs,
                     ['btA', 'rorA', 'btB', 'rorB']),
        'metrics': [c.compareMetricsDs.getValueAt(r, 0)
                    for r in range(
                        c.compareMetricsDs.rowCount)]}
rb.toggle_compare_kind(s, 'ror')
ror_off = {'caption': c.compareCaption,
           'cols': cols(c.compareDs,
                        ['btA', 'rorA', 'btB',
                         'rorB']),
           'prop': c.cmpShowRor,
           'tag': system.tag.readBlocking(
               [rc.COMPARE_SHOW_TAGS['ror']]
               )[0].value}
rb.toggle_compare_kind(s, 'bt')
both_off = {'caption': c.compareCaption,
            'cols': cols(c.compareDs,
                         ['btA', 'rorA', 'btB',
                          'rorB'])}
rb.toggle_compare_kind(s, 'bt')
rb.toggle_compare_kind(s, 'ror')
rb.toggle_compare_kind(s, 'events')
ev_on = {'caption': c.compareCaption,
         'prop': c.cmpShowMarks,
         'tag': system.tag.readBlocking(
             [rc.COMPARE_SHOW_TAGS['events']]
             )[0].value,
         'marks': [len(c.cmpMarksA),
                   len(c.cmpMarksB)]}
rb.toggle_compare_marks(s)
junk = rb.toggle_compare_kind(s, 'et')
RESULT = {'base': base, 'ror_off': ror_off,
          'both_off': both_off, 'ev_on': ev_on,
          'junk': junk,
          'kinds': [rc.compare_kind_on(k) for k in
                    ('bt', 'ror', 'events', 'et')]}
'''


def live_checks():
    targeted_recover()
    out = probe(FAKE + LIVE, timeout=90)
    base = out['base']
    check('HUNT-1021 live defaults: BT and RoR '
          'draw, no hidden-curves caption, BBP '
          'rows in metrics dataset',
          base['cols'][0] > 0 and base['cols'][2] > 0
          and base['cols'][1] > 0
          and 'Hidden curves' not in base['caption']
          and 'BBP time' in base['metrics']
          and 'BBP out' in base['metrics'],
          base)
    check('HUNT-1021 live RoR off: RoR columns '
          'null, BT draws, caption names it, '
          'prop and standing tag off',
          out['ror_off']['cols'][0] > 0
          and out['ror_off']['cols'][1] == 0
          and out['ror_off']['cols'][2] > 0
          and out['ror_off']['cols'][3] == 0
          and 'Hidden curves: RoR'
              in out['ror_off']['caption']
          and out['ror_off']['prop'] is False
          and out['ror_off']['tag'] is False,
          out['ror_off'])
    check('HUNT-1021 live both off: all curve '
          'columns null, caption names both',
          out['both_off']['cols'] == [0, 0, 0, 0]
          and 'Hidden curves: BT, RoR'
              in out['both_off']['caption'],
          out['both_off'])
    check('HUNT-1021 live Events on: marks '
          'publish, caption names them, tag on; '
          'unknown kind no-op; kinds read back '
          'defaults after restore toggles',
          'Events marked' in out['ev_on']['caption']
          and out['ev_on']['prop'] is True
          and out['ev_on']['tag'] is True
          and sum(out['ev_on']['marks']) > 0
          and out['junk'] is None
          and out['kinds'] == [True, True, False,
                               True],
          out)
    targeted_recover()


BACKUP = r'''
settings = rc.backup_settings()
carried = [settings.get(n) for n in
           ('CompareShowBt', 'CompareShowRor',
            'CompareShowEvents')]
def validate(d):
    try:
        rc.validate_backup_settings(d)
        return 'ok'
    except Exception as e:
        return str(e)[:80]
bad = [validate({'CompareShowBt': 'yes'}),
       validate({'CompareShowRor': 1}),
       validate({'CompareShowEvents': None}),
       validate({'CompareShowBt': False,
                 'CompareShowRor': False,
                 'CompareShowEvents': True})]
applied = rc.apply_backup_settings(
    [('CompareShowBt', False),
     ('CompareShowEvents', True)])
import system
vals = [system.tag.readBlocking(
            [rc.COMPARE_SHOW_TAGS[k]])[0].value
        for k in ('bt', 'ror', 'events')]
RESULT = {'carried': carried, 'bad': bad,
          'applied': applied, 'vals': vals}
'''


def backup_checks():
    targeted_recover()
    out = probe(FAKE + BACKUP)
    check('HUNT-1021 backup: defaults carried, '
          'junk refuses whole, valid trio '
          'validates and applies to tags',
          out['carried'] == [True, True, False]
          and out['bad'][:3] != ['ok'] * 3
          and all(b != 'ok' for b in out['bad'][:3])
          and out['bad'][3] == 'ok'
          and out['vals'] == [False, True, True],
          out)
    targeted_recover()


def ui(pw, width, theme, shot):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        # Drive Compare so caption, chart and the
        # BBP metrics rows draw, then scroll the
        # Curves row into view.
        for label in ('Compare',):
            btn = pg.get_by_role(
                'button', name=label, exact=True)
            if btn.count():
                btn.first.click()
                pg.wait_for_timeout(2500)
        R110.scroll_to(pg, 'CURVES')
        pg.wait_for_timeout(800)
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
    finally:
        browser.close()
        targeted_recover()
    R110.geo_checks('log %d %s' % (width,
                                   theme.lower()),
                    loc, width)
    check('UI log %d %s no quality overlays'
          % (width, theme.lower()),
          loc.get('ovs') == 0, loc.get('ovs'))
    gaps = loc.get('gaps') or {}
    check('UI log %d %s Curves spacing measured '
          'live: caption to BT %s px, BT to RoR '
          '%s px' % (width, theme.lower(),
                     gaps.get('cap_to_bt'),
                     gaps.get('bt_to_ror')),
          gaps.get('cap_to_bt') is not None
          and 4 <= gaps['cap_to_bt'] <= 14
          and 4 <= gaps['bt_to_ror'] <= 14,
          gaps)
    print('GAPS log %d %s %s' % (width,
                                 theme.lower(), gaps))
    return loc



# ------------------------------------------------ fixer HUNT-1022..1033
def static_fixer_checks():
    core = src(R81.CORE)
    batches = src(REPO + '/roastery/project/Roastery'
                  '/ignition/script-python/roastery'
                  '/batches/code.py')
    builder = src(BUILDER)
    detail = json.load(open(VIEWS + '/BatchDetail'
                            '/view.json'))
    settings = src(VIEWS + '/SettingsAuc/view.json')
    charts = []

    def walk(node):
        if isinstance(node, dict):
            if node.get('type') == \
                    'ia.canvas-charts.line':
                charts.append(node)
            for ch in node.get('children') or []:
                walk(ch)
    walk(detail['root'])
    labels = {}
    fonts = {}
    for ch in charts:
        fonts[ch['meta']['name']] = ch['props'][
            'legend'].get('fontSize')
        for ser in ch['props']['series']:
            labels[ser.get('value')] = ser.get(
                'label')
    auc_view = json.loads(settings)
    bounds = []

    def walk2(node):
        if isinstance(node, dict):
            if node.get('meta', {}).get('name') \
                    == 'AucBaseNum':
                bounds.append(node['props'].get(
                    'inputBounds'))
            for ch in node.get('children') or []:
                walk2(ch)
    walk2(auc_view['root'])
    check('HUNT-1022..1033 static: markers in '
          'builder and owning libraries',
          all(('HUNT-%d' % n) in builder
              for n in range(1022, 1034))
          and all(('HUNT-%d' % n) in core
                  for n in (1022, 1023, 1024, 1025,
                            1026, 1030, 1032, 1033))
          and all(('HUNT-%d' % n) in batches
                  for n in (1023, 1024, 1026, 1028,
                            1029, 1031)))
    check('HUNT-1027 static: detail legend pair '
          'labels Base/AUC, legend font 10, no '
          'invented Series label',
          labels.get('aucBase') == 'Base'
          and labels.get('aucArea') == 'AUC'
          and fonts.get('DetailChart') == 10
          and fonts.get('DetailChartPhone') == 10,
          (labels, fonts))
    check('HUNT-1024/1030 static: Settings copy '
          'names raw region and Base/AUC tooltip, '
          'base field bounds 100 to 500',
          'raw bean curve the AUC' in settings
          and 'Base is the base temp and AUC is '
              'the degrees' in settings
          and bounds == [{'minimum': 100,
                          'maximum': 500}],
          bounds)
    changed = [BUILDER, R81.CORE,
               REPO + '/roastery/project/Roastery'
               '/ignition/script-python/roastery'
               '/batches/code.py',
               VIEWS + '/SettingsAuc/view.json',
               VIEWS + '/BatchDetail/view.json',
               VIEWS + '/RoastPage/view.json']
    dashed = [q for q in changed
              if b'\xe2\x80\x94' in
              open(q, 'rb').read()]
    check('no em dashes in fixer changed files',
          not dashed, dashed)


FIXER_PURE = r"""
res = {}
pts = [(0.0, 400.0), (600.0, 420.0)]
cols = rc.auc_area_columns(pts, 0, 212.0,
                           2147483647)
res['huge_keys'] = sorted(cols[0].keys())
edge = rc.auc_area_columns(
    [(60.0, 300.0), (120.0, 400.0)], 0, 212.0,
    600)
res['edge'] = [sorted(edge[0].keys()),
               [edge[1][k] for k in
                sorted(edge[1].keys())]]
rows = rc.second_grid(
    {'bean': {0: 400.0, 600: 420.0},
     'aucBase': {99990: 212.0},
     'aucArea': {99990: 10.0}},
    ['bean', 'aucBase', 'aucArea'], 600,
    no_extend_cols=('aucBase', 'aucArea'))
res['grid'] = [len(rows), rows[-1][2]]
def slot(s, points, events=None):
    return {'slot': s, 'number': 9000,
            'bean': 'T', 'points': points,
            'rors': {},
            'events': events or {'charge': 0}}
base_pts = [(float(t), 200.0 + t / 3.0)
            for t in range(0, 601, 30)]
info = rb.align_compare_slots(
    [slot('A', base_pts),
     slot('B', base_pts + [(2147483647.0, 300.0),
                           (-3600.0, 300.0)])],
    'charge')
res['align'] = [info['max_sec'],
                max(info['placed']['btB'].keys()),
                info['capped']]
def mdoc(base_f, from_event, temp=320.0):
    return {'auc': 1000.0,
            'events': {'dryEnd': {'t': 300,
                                  'tempF': temp},
                       'drop': {'t': 600,
                                'tempF': 420.0}},
            'aucDetail': {'begin': 'Dry End',
                          'baseF': base_f,
                          'fromEvent': from_event}}
def auc_row(docs):
    rows = rb.compare_metrics_rows(
        [{'slot': s, 'number': 9000 + i,
          'bean': 'T', 'doc': d}
         for i, (s, d) in enumerate(
             zip(('A', 'B'), docs))],
        {}, ref_slot='A',
        offsets={'A': 0, 'B': 30},
        hidden_slots=['B'])
    by = dict((r[0], r[1:]) for r in rows)
    return [by['AUC'], by['Offset']]
res['star_from_event'] = auc_row(
    [mdoc(212.0, True), mdoc(300.0, True)])
res['star_junk_temp'] = auc_row(
    [mdoc(212.0, True, temp='junk'),
     mdoc(300.0, True, temp='junk')])
res['star_fixed'] = auc_row(
    [mdoc(212.0, False), mdoc(300.0, False)])
dpts = [(float(t), 200.0 + t / 3.0)
        for t in range(0, 601, 60)]
def doc_auc(events, detail=None, end=600):
    doc = {'events': events}
    if detail is not None:
        doc['aucDetail'] = detail
    return [rb._doc_auc(dpts, doc, end),
            rb._auc_area_definition(doc, dpts)]
det = {'begin': 'Dry End', 'baseF': 212.0,
       'fromEvent': False}
res['junk_begin_str'] = doc_auc(
    {'dryEnd': {'t': '300', 'tempF': 300.0},
     'drop': {'t': 600, 'tempF': 420.0}}, det)
res['junk_begin_bool'] = doc_auc(
    {'dryEnd': {'t': True, 'tempF': 300.0},
     'drop': {'t': 600, 'tempF': 420.0}}, det)
res['junk_drop_str'] = doc_auc(
    {'dryEnd': {'t': 300, 'tempF': 300.0},
     'drop': {'t': '600', 'tempF': 420.0}}, det)
res['junk_drop_big'] = doc_auc(
    {'dryEnd': {'t': 300, 'tempF': 300.0},
     'drop': {'t': 8000, 'tempF': 420.0}}, det)
res['clean_doc'] = doc_auc(
    {'dryEnd': {'t': 300, 'tempF': 300.0},
     'drop': {'t': 600, 'tempF': 420.0}}, det)
res['legacy_str_end'] = rb._doc_auc(
    dpts, {'events': {'charge': {'t': 0,
                                 'tempF': 200.0}}},
    '600')
drawn, notes = rc.plotter_series(
    ['FCs', 'Y2{FCs}', 'bFCs'], [0, 600],
    [200.0, 400.0], [0.0, 0.0],
    ghost_bt=[(0.0, 200.0), (600.0, 400.0)],
    events={'FCs': 300},
    ghost_events={'FCs': 300})
res['plotter'] = [drawn[0], drawn[1], drawn[2],
                  notes]
near, near_notes = rc.plotter_series(
    ['FCs'], [0, 600], [200.0, 400.0],
    [0.0, 0.0], events={'FCs': 120})
res['plotter_near'] = [near[0], near_notes]
RESULT = res
"""


def pure_fixer_checks():
    targeted_recover()
    out = probe(FAKE + FIXER_PURE, timeout=90)
    check('HUNT-1022 huge Drop buckets bounded '
          'to the sampled span, no hang',
          out['huge_keys'][0] == 0
          and out['huge_keys'][-1] == 600
          and len(out['huge_keys']) == 21,
          out['huge_keys'][:5])
    check('HUNT-1023 shading only inside sample '
          'span, grid not extended by auc keys',
          out['edge'] == [[60, 90, 120],
                          [88.0, 138.0, 188.0]]
          and out['grid'] == [21, 600],
          out['edge'])
    check('HUNT-1026 align caps tail samples, '
          'max 600, capped slot named',
          out['align'] == [600, 600, ['B']],
          out['align'])
    check('HUNT-1028/1031 from-event baseF-only '
          'difference no star, junk temp and '
          'fixed base still star, hidden offset '
          'dashes',
          out['star_from_event'] == [
              ['1000.0', '1000.0', '--'],
              ['+0F', '--', '--']]
          and out['star_junk_temp'][0][1] \
              == '1000.0*'
          and out['star_fixed'][0][1] == '1000.0*',
          out['star_from_event'])
    check('HUNT-1029 junk stamps: tile zero and '
          'no shading agree, clean doc exact, '
          'legacy string end no raise',
          out['junk_begin_str'] == [0.0, None]
          and out['junk_begin_bool'] == [0.0, None]
          and out['junk_drop_str'] == [0.0, None]
          and out['junk_drop_big'] == [0.0, None]
          and abs(out['clean_doc'][0] - 690.0) < 1e-9
          and out['clean_doc'][1] == [300.0, 212.0,
                                      600.0]
          and out['legacy_str_end'] > 0,
          out['clean_doc'])
    check('HUNT-1033 foreground event in hole '
          'reads -1 with note like ghost, near '
          'event still indexes',
          out['plotter'][0] == [-1.0, -1.0]
          and out['plotter'][1] == [None, None]
          and out['plotter'][2] == [-1.0, -1.0]
          and any('FCs reads -1 (event has no '
                  'sample within 120 s)' in n
                  for n in out['plotter'][3])
          and out['plotter_near'][0] == [0.0, 0.0],
          out['plotter'])
    targeted_recover()


FIXER_LIVE = r"""
import system
rows = []
for t, bt in [(0, 400.0), (60, 180.0),
              (120, 260.0), (180, 320.0),
              (240, 380.0), (300, 410.0)]:
    rows.append([float(t), None, bt, 0.0, 5, 5])
system.tag.writeBlocking(
    [rc.CURVE_SAMPLES],
    [system.dataset.toDataSet(rc.CURVE_COLS,
                              rows)])
rc.write_members([
    ('State', 'Complete'),
    ('StartTime', system.date.addSeconds(
        system.date.now(), -600)),
    ('AucBegin', 'TP'), ('AucBaseTempF', 212.0),
    ('AucBaseFromEvent', False),
    ('TurningPointElapsedSec', 60),
    ('TurningPointTempF', 180.0),
    ('DropElapsedSec', 300),
    ('DropTempF', 410.0),
    ('RateOfRiseF', 10.0)])
system.tag.writeBlocking(
    [rc.AUC_SHOW_AREA_TAG, rc.BT_FUNCTION_TAG],
    [True, 'x + 100'])
rc.build_live_curve()
ds = system.tag.readBlocking([rc.LIVE_DS])[0].value
def cell(ds, sec, col):
    for r in range(ds.rowCount):
        if ds.getValueAt(r, 't_sec') == sec:
            return ds.getValueAt(r, col)
    return 'missing'
raw_shade = [cell(ds, 300, 'bean'),
             cell(ds, 300, 'aucBase'),
             cell(ds, 300, 'aucArea')]
# HUNT-1030 submit door
sub = [rc.auc_setting_submit(
           None, 'AucBaseTempF', 100000.0,
           previous=212.0),
       rc.read_members(['AucBaseTempF'])[
           'AucBaseTempF'],
       rc.auc_setting_submit(
           None, 'AucBaseTempF', -500.0,
           previous=212.0),
       rc.auc_setting_submit(
           None, 'AucBaseTempF', 300.0,
           previous=212.0),
       rc.read_members(['AucBaseTempF'])[
           'AucBaseTempF']]
rc.auc_setting_submit(None, 'AucBaseTempF',
                      212.0, previous=300.0)
# HUNT-1032 restore at Complete
rc.update_live_auc(10.0)
before = rc.read_members(['AucLiveFMin'])[
    'AucLiveFMin']
rc.apply_backup_settings(
    [('AucBegin', 'TP'), ('AucBaseTempF', 300.0),
     ('AucBaseFromEvent', False)])
after = rc.read_members(
    ['AucLiveFMin', 'AucBaseTempF'])
expected = rc.auc_between(
    [(0.0, 400.0), (60.0, 180.0),
     (120.0, 260.0), (180.0, 320.0),
     (240.0, 380.0), (300.0, 410.0)], 60, 300.0)
# HUNT-1025 Drop transition: shading lands at
# Drop with no following tick.
system.tag.writeBlocking([rc.BT_FUNCTION_TAG],
                         [''])
rc.write_members([
    ('State', 'Roasting'),
    ('StartTime', system.date.addSeconds(
        system.date.now(), -300)),
    ('ChargeTime', system.date.addSeconds(
        system.date.now(), -300)),
    ('DropElapsedSec', -1),
    ('BeanTempF', 410.0)])
rc.build_live_curve()
ds0 = system.tag.readBlocking([rc.LIVE_DS])[0].value
pre = sum(1 for r in range(ds0.rowCount)
          if ds0.getValueAt(r, 'aucArea')
          is not None)
rc.drop()
ds1 = system.tag.readBlocking([rc.LIVE_DS])[0].value
post = sum(1 for r in range(ds1.rowCount)
           if ds1.getValueAt(r, 'aucArea')
           is not None)
state = rc.read_members(['State'])['State']
RESULT = {'raw_shade': raw_shade, 'sub': sub,
          'before': before, 'after': after,
          'expected': expected, 'pre': pre,
          'post': post, 'state': state}
"""


def live_fixer_checks():
    targeted_recover()
    try:
        out = probe(FAKE + FIXER_LIVE, timeout=120)
        check('HUNT-1024 live shading raw under '
              'BtFunction: drawn bean 510, fill '
              'top raw 410 over base 212',
              out['raw_shade'] == [510.0, 212.0,
                                   198.0],
              out['raw_shade'])
        check('HUNT-1030 base submit refuses '
              '100000 and -500 whole, 300 lands',
              out['sub'] == [False, 212.0, False,
                             True, 300.0],
              out['sub'])
        check('HUNT-1032 restore at Complete '
              'recomputes AUC tile under new base',
              abs(out['after']['AucLiveFMin']
                  - out['expected']) < 1e-9
              and out['after']['AucBaseTempF']
                  == 300.0
              and out['before']
                  != out['after']['AucLiveFMin'],
              out)
        check('HUNT-1025 shading appears at Drop '
              'with no next tick',
              out['pre'] == 0 and out['post'] > 0
              and out['state'] == 'Dropped',
              out)
    finally:
        # Drop press cleanup: slots first, then
        # rows, the clear_press_slots rule.
        def clear_press():
            P.write_tags(
                [('[default]Roastery/PressSlots/'
                  'Slot%02d' % i, '')
                 for i in range(16)])
            P.psql('DELETE FROM batch_events')
        try:
            clear_press()
            # The press reconciler can resurrect
            # a row after the first delete; clear
            # again after a wait and after the
            # recover chain, slots first each
            # time (clear_press_slots rule).
            time.sleep(3)
            clear_press()
        except Exception as exc:
            print('press cleanup:', exc)
        targeted_recover()
        try:
            clear_press()
        except Exception as exc:
            print('press cleanup:', exc)


def compare_fixer_checks():
    targeted_recover()
    R81._insert_doc(8895, 'R115 Tail', {
        'batchNumber': 8895, 'beanName': 'R115 Tail',
        'totalSec': 600, 'dropTempF': 415.0,
        'metadata': {'BeanName': 'R115 Tail',
                     'ChargeWeightG': 200.0},
        'events': {
            'charge': {'t': 0, 'tempF': 200.0},
            'drop': {'t': 600, 'tempF': 415.0},
            'custom': []},
        'phases': {}})
    P.psql('DELETE FROM batch_series WHERE '
           'batch_number = 8895')
    P.psql(
        'INSERT INTO batch_series (batch_number, '
        't_offset_sec, bean_temp_f) VALUES '
        '(8895, 0, 200), (8895, 300, 320), '
        '(8895, 600, 415), '
        '(8895, 2147483647, 300)')
    try:
        out = probe(FAKE + r"""
rows, caption, refs, info = rb.compare_dataset(
    [('A', 1042), ('B', 8895)])
rb.stage_detail(8895)
import system
ds = system.tag.readBlocking(
    [rb.DETAIL_DS])[0].value
RESULT = {'caption': caption,
          'capped': info.get('capped'),
          'row_top': max(r[2] for r in rows),
          'detail_rows': ds.rowCount,
          'detail_top': max(
              ds.getValueAt(r, 't_sec')
              for r in range(ds.rowCount))}
""", timeout=90)
        check('HUNT-1026 compare tail capped, '
              'caption names omission, detail '
              'grid capped at the curve',
              'Samples outside 0:00-120:00 not '
                  'drawn: B' in out['caption']
              and out['capped'] == ['B']
              and out['row_top'] <= 7200
              and out['detail_top'] <= 7200,
              out)
    finally:
        R81.cleanup_rows()
        targeted_recover()
        probe(FAKE + "rb.stage_detail(1042)\n"
              "rc.build_live_curve()\nRESULT = 1\n")


def ui_page(pw, width, theme, page, shot):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   theme)])
    probe(FAKE + R114.SEED_LIVE)
    # Annotation marks over the fill: stamped
    # Dry End and FC Start reference lines and
    # labels draw with the seeded shading.
    probe(FAKE + "rc.write_members(["
          "('DryEndElapsedSec', 180),"
          "('DryEndTempF', 320.0),"
          "('FirstCrackStartElapsedSec', 240),"
          "('FirstCrackStartTempF', 380.0)])\n"
          "rc.build_marks()\n"
          "rc.build_live_curve()\nRESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width,
                      'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + page,
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
    finally:
        browser.close()
        targeted_recover()
    R110.geo_checks('%s %d %s' % (page, width,
                                  theme.lower()),
                    loc, width)
    check('UI %s %d %s no quality overlays'
          % (page, width, theme.lower()),
          loc.get('ovs') == 0, loc.get('ovs'))
    return loc


def restore_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")
    time.sleep(0.5)
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [B + 'State', B + 'BatchNumber',
             B + 'SimSeeking',
             R + 'CompareShowBt',
             R + 'CompareShowRor',
             R + 'CompareShowEvents',
             R + 'AucShowArea',
             R + 'PlaybackDueFan',
             R + 'PlaybackDueHeat',
             R + 'PlaybackDueDrop',
             R + 'PlaybackAidLeadSec',
             R + 'AucLcdDelta',
             R + 'BtLabel',
             R + 'BtAxisMinF', R + 'BtAxisMaxF',
             R + 'RorAxisAuto',
             R + 'RorAxisMin', R + 'RorAxisMax',
             R + 'BackgroundCurveJson',
             R + 'BackgroundMainEventsJson',
             R + 'SelectedBatchNumber',
             R + 'CoolElapsedSec',
             R + 'BtFunction',
             R + 'DeltaBtFunction',
             B + 'AucBegin',
             B + 'AucBaseTempF',
             B + 'AucBaseFromEvent']
    vals = dict(zip(paths, R81.read_tags(paths)))
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    press = P.psql(
        "SELECT COUNT(*) FROM batch_events")
    check('restore: batches 1042-1048, 101 series, '
          '0 events, Idle 1042, kinds BT/RoR on '
          'Events off, Show Area off, due on, '
          'lead 30, axis and label defaults, '
          'ghost cleared, custom slots unnamed',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
              == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[B + 'SimSeeking'] is False
          and vals[R + 'CompareShowBt'] is True
          and vals[R + 'CompareShowRor'] is True
          and vals[R + 'CompareShowEvents'] is False
          and vals[R + 'AucShowArea'] is False
          and vals[R + 'PlaybackDueFan'] is True
          and vals[R + 'PlaybackDueHeat'] is True
          and vals[R + 'PlaybackDueDrop'] is True
          and vals[R + 'PlaybackAidLeadSec'] == 30
          and vals[R + 'AucLcdDelta'] is False
          and vals[R + 'BtLabel'] == 'BT'
          and vals[R + 'BtAxisMinF'] == 150.0
          and vals[R + 'BtAxisMaxF'] == 520.0
          and vals[R + 'RorAxisAuto'] is False
          and vals[R + 'RorAxisMin'] == 0.0
          and vals[R + 'RorAxisMax'] == 47.0
          and vals[R + 'BackgroundCurveJson']
              in ('', None)
          and vals[R + 'BackgroundMainEventsJson']
              in ('', None)
          and vals[R + 'SelectedBatchNumber'] == 1042
          and vals[R + 'CoolElapsedSec'] == -1
          and vals[R + 'BtFunction'] in ('', None)
          and vals[R + 'DeltaBtFunction']
              in ('', None)
          and vals[B + 'AucBegin'] == 'TP'
          and vals[B + 'AucBaseTempF'] == 212.0
          and vals[B + 'AucBaseFromEvent'] is False
          and customs == [''] * 4
          and int(press) == 0,
          (counts, nums, vals, customs, press))


def main():
    static_checks()
    static_fixer_checks()
    deploy()
    try:
        R109.capture_originals()
        targeted_recover()
        for _try in range(10):
            warm = probe(FAKE + "RESULT = {'warm': 1}\n")
            if warm == {'warm': 1}:
                break
            time.sleep(1.0)
        pure_checks()
        pure_fixer_checks()
        live_checks()
        live_fixer_checks()
        compare_fixer_checks()
        backup_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            loc = ui(pw, 360, 'Dark',
                     'r115-log-360-dark.png')
            text = loc.get('text') or ''
            check('UI log 360 dark Curves row and '
                  'BBP metrics rows drawn',
                  'CURVES' in text.upper()
                  and 'BBP time' in text
                  and 'BBP out' in text,
                  [ln for ln in text.splitlines()
                   if 'BBP' in ln][:6])
            loc = ui(pw, 320, 'Light',
                     'r115-log-320-light.png')
            text = loc.get('text') or ''
            check('UI log 320 light Curves row and '
                  'BBP metrics rows drawn',
                  'CURVES' in text.upper()
                  and 'BBP time' in text,
                  [ln for ln in text.splitlines()
                   if 'BBP' in ln][:6])
            # HUNT-1027 detail legend geometry:
            # canvas text is not DOM, so spacing
            # and centering measure live here and
            # the legend rows are inspected in
            # the screenshots (dark first).
            loc = ui_page(pw, 360, 'Dark',
                          '/log/detail',
                          'r115-detail-360-dark.png')
            check('UI detail 360 dark batch drawn '
                  'with Show Area seeded',
                  'Batch 1042' in (loc.get('text')
                                   or ''),
                  (loc.get('text') or '')[:200])
            loc = ui_page(pw, 320, 'Light',
                          '/log/detail',
                          'r115-detail-320-light.png')
            check('UI detail 320 light batch drawn '
                  'with Show Area seeded',
                  'Batch 1042' in (loc.get('text')
                                   or ''),
                  (loc.get('text') or '')[:200])
            # Annotation under fill visual check.
            loc = ui_page(pw, 360, 'Dark', '/',
                          'r115-roast-360-dark.png')
            check('UI roast 360 dark seeded curve '
                  'drawn with Show Area',
                  loc.get('ovs') == 0
                  and loc.get('sw') == 360,
                  (loc.get('ovs'), loc.get('sw')))
        restore_checks()
    finally:
        targeted_recover()
        R81.probe_teardown()
    print('R115 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
