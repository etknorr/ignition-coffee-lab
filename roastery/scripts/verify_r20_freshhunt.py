"""Polish round 20 fresh hunt suite: HUNT-141 to HUNT-153.

Library and data integrity (hunter A):
HUNT-141: the .alog import AUC ran to the end of timex,
so a normal Artisan file that keeps recording through
COOL stored the post Drop cooling tail in the AUC
(436.1 vs 325.0 F-min on the probe curve). HUNT-112
clipped the live save at Drop; profile_to_batch now
passes the same end point to curve_auc.
HUNT-142: the .alog export resurrected fields the
editor cleared. HUNT-138 popped moisture_greens,
operator and roastery_meta before their conditional
writes, but every other metadata owned key the
_classify copy carries verbatim had the same trap
(roastingnotes, cuppingnotes, defects_weight, volume,
beansize_min/max, ambientTemp, ambient_humidity,
ambient_pressure, moisture_roasted, greens_temp,
whole_color, ground_color, color_system, density,
density_roasted): clearing one left the imported value
in the profile (a cleared defects weight of 0 exported
as the old 12.0 while the computed block in the same
file wrote 0.0). All of them are popped first now.
HUNT-143: an import whose charge sample is a probe gap
(-1) stored an AUC integrated from a 0 F base
(1352.8 F-min where the honest figure was 12.3).
curve_auc now falls back to the first real sample as
the base when the charge temp is unknown.
HUNT-144: pre-charge fan/heat slider events were
dropped on import, so the imported batch read the
default level 5 at every sample even when the roast
ran at the level set before Charge. The events now
seed level_at (they are state, not curve rows); the
trace still starts at Charge.
HUNT-145: the editor recompute with Drop cleared set
the total to the last stamped event but kept
development at 0 and Maillard at (fc - dry) or 0, so
the splits did not sum to the total (240 + 240 + 0
against a 540 total with SC Start stamped). The
no-Drop branch now follows build_document: an
unstamped FC Start is the total and the last phase
runs to the total. The HUNT-85 case (FC Start the
last stamp) is unchanged.
HUNT-146: the live Config popup path (config_submit)
had none of the HUNT-129 numeric guards, and percent
fields were unbounded above on both editor paths
(MoisturePct 500 stored a 490 percent moisture loss).
core.clamp_form_value now guards config_submit,
_apply_form caps percent members at 100, and
loss_yield_density reads the moisture percents
clamped, so legacy or imported documents cannot
render a loss above 100 percent either.
HUNT-147: the export file hash diverged from
Artisan's when a text field contained a backspace or
form feed: _json_escape emitted \\u0008 and \\u000c
where CPython json.dumps (the string Artisan hashes)
uses \\b and \\f, and Artisan rejected the file. The
short escapes are written now.
HUNT-148: export of a batch with no curve wrote
timeindex [0,0,0,0,0,0,0,0] against empty arrays
(_nearest_index returns 0 on an empty timex). The
index writes now run only when a curve exists; with
no curve the timeindex keeps the unstamped
convention [-1, 0, 0, 0, 0, 0, 0, 0].

Live UI at phone and desktop widths (hunter B,
renumbered on triage):
HUNT-149: the desktop Roast chart Bean Temp tick
labels overlapped: the canvas is short (plot about
200px), so 8 ticks at a 50 F step stand about 25px
apart while each vertical label is about 30px long.
The LargeRoot instance now splits 3 (a 100 F step);
the taller phone instance keeps split 6.
HUNT-150: the desktop chart head clipped wrapped
text at 1280px with a long ghost name: the title was
squeezed to 79px and both it and the ghost chip
wrapped inside the fixed head and sliced. The title
now keeps its width (shrink 0) and the chip takes
the roast-ellipsis treatment (one line, truncates
with a glyph), the phone head's HUNT-120 growth is
unchanged.
HUNT-151: the BatchDetail phone Phase Analysis
table read "Development00:07" at 360px: the word
fills its 89px cell exactly, leaving zero gap before
the Time value. The phone column weights now give
Phase 110 of 266 (was 78 of 248).
HUNT-152: the alarm banner truncation never painted
its ellipsis: a label renders its text in a child
span, the span is the box the text overflows, and
the ellipsis trio on the label root alone never
paints (the same mechanism HUNT-140 documented for
table cells). The advanced stylesheet now gives the
banner span (and the roast-ellipsis span) overflow
hidden with the ellipsis.
HUNT-153: the Compare picker's open option list
hard cut long batch names mid word with no ellipsis:
Perspective's own option rule sets nowrap and
text-overflow ellipsis on .ia_dropdown__option but
leaves overflow visible. The stylesheet completes
the trio with overflow hidden; option geometry is
unchanged.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0
events, ThemeMode System, batch 1042 staged, ghost
cleared, alarm tags empty).
"""
import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r20-screenshots')
VIEWS = 'com.inductiveautomation.perspective/views/Views'
B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
FAILS = []
PASSES = [0]

LONGNAME = ('Ethiopia Yirgacheffe Konga Washing Station '
            'Natural Process Lot Number Forty Two Reserve '
            'Selection')
LONGALARM = ('Bean temp above 450 F | Rate of rise above '
             '40 F/min | Drum temp above limit | Charge '
             'temp below target window | Development '
             'ratio above 35 percent')


def check(name, cond, detail=''):
    PASSES[0] += 1 if cond else 0
    print(('PASS' if cond else 'FAIL'), '|', name,
          ('| ' + str(detail)[:220]) if (detail and not cond)
          else '', flush=True)
    if not cond:
        FAILS.append(name)


def src(path):
    with open(path) as f:
        return f.read()


def run_snippet(name, body):
    path = '/tmp/r20_%s.jy' % name
    with open(path, 'w') as f:
        f.write(body)
    out = subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'scratch_run.py'), path],
        capture_output=True, text=True, timeout=300)
    lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError('snippet %s produced no output: %s'
                           % (name, out.stderr[-400:]))
    return json.loads(lines[-1])


def static_checks():
    c = src(CORE)
    b = src(BATCHES)
    a = src(ARTISAN)
    bd = src(BUILDER)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-143: auc base falls back (%s)' % tag,
              "base = _band(points[0]['bt'])" in text)  # HUNT-855
        check('HUNT-145: editor no-drop total rule (%s)'
              % tag, "total_v = doc['totalSec']" in text)
        check('HUNT-146: apply_form percent cap (%s)' % tag,
              'core.PERCENT_FORM_FIELDS' in text)
        check('HUNT-146: loss reads moisture clamped (%s)'
              % tag, "min(100.0, _f('MoisturePct'))" in text)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-146: clamp helper (%s)' % tag,
              'def clamp_form_value(member, value):' in text
              and 'PERCENT_FORM_FIELDS' in text)
        check('HUNT-146: config_submit clamps (%s)' % tag,
              'v = clamp_form_value(k, v)' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        # HUNT-361 (polish round 52): the import AUC is
        # no longer the charge base curve_auc literal;
        # profile_to_batch assigns batches._doc_auc (the
        # live definition from the file's own AUC
        # settings), which still clips at the Drop second
        # (total), so the HUNT-141 clip rule holds.
        check('HUNT-141: import auc clipped (%s)' % tag,
              'doc[\'auc\'] = batches._doc_auc(' in text
              and 'for pt in points], doc, total)' in text)
        check('HUNT-142: cleared keys popped (%s)' % tag,
              "'roastingnotes', 'cuppingnotes')" in text
              and "profile.pop(_k, None)" in text)
        check('HUNT-144: pre-charge events seed (%s)' % tag,
              'if t >= 0' in text)
        check('HUNT-147: short escapes (%s)' % tag,
              "elif ch == '\\b':" in text
              and "elif ch == '\\f':" in text)
        check('HUNT-148: timeindex needs a curve (%s)' % tag,
              'if timex:' in text
              and "ti = [-1, 0, 0, 0, 0, 0, 0, 0]" in text)
    check('builder: roast-ellipsis class defined',
          "'roast-ellipsis': {" in bd)
    css = src(PROJ + '/com.inductiveautomation.perspective'
              '/stylesheet/stylesheet.css')
    check('HUNT-152: banner span rule in stylesheet',
          '.psc-roast-banner-text > span' in css)
    check('HUNT-150: ellipsis span rule in stylesheet',
          '.psc-roast-ellipsis > span' in css)
    check('HUNT-153: dropdown option rule in stylesheet',
          '.ia_dropdown__option { overflow: hidden; }'
          in css)
    rp = json.loads(src(PROJ + '/' + VIEWS
                        + '/RoastPage/view.json'))

    def find(node, name, out):
        if isinstance(node, dict):
            if node.get('meta', {}).get('name') == name:
                out.append(node)
            for v in node.values():
                find(v, name, out)
        elif isinstance(node, list):
            for v in node:
                find(v, name, out)

    roots = {}
    for ch in rp['root']['children']:
        roots[ch['meta']['name']] = ch
    charts = []
    find(roots['LargeRoot'], 'RoastChart', charts)
    check('HUNT-149: desktop temp axis split 3',
          charts[0]['props']['yAxis'][0]['ticks']
          ['majorSplit'] == 3, charts[0]['props']['yAxis'][0])
    charts = []
    find(roots['SmallRoot'], 'RoastChart', charts)
    check('HUNT-149: phone temp axis split stays 6',
          charts[0]['props']['yAxis'][0]['ticks']
          ['majorSplit'] == 6)
    heads = []
    find(roots['LargeRoot'], 'ChartHead', heads)
    kids = {k['meta']['name']: k
            for k in heads[0]['children']}
    check('HUNT-150: desktop title keeps its width',
          kids['ChartTitle'].get('position', {}).get(
              'shrink') == 0, kids['ChartTitle'])
    check('HUNT-150: desktop chip ellipsizes',
          'roast-ellipsis' in kids['BgChip']['props']
          ['style']['classes']
          and kids['BgChip'].get('position', {}).get(
              'shrink') == 1, kids['BgChip'])
    det = json.loads(src(PROJ + '/' + VIEWS
                         + '/BatchDetail/view.json'))
    tbls = []
    find(det['root'], 'AnalysisTablePhone', tbls)
    widths = {col['field']: col.get('width')
              for col in tbls[0]['props']['columns']}
    check('HUNT-151: phone phase column widened',
          widths == {'phase': 110, 'time': 54, 'share': 46,
                     'avgRor': 56}, widths)
    for rel in ('ignition/script-python/roastery/core'
                '/code.py',
                'ignition/script-python/roastery/batches'
                '/code.py',
                'ignition/script-python/roastery/artisan'
                '/code.py',
                VIEWS + '/RoastPage/view.json',
                VIEWS + '/BatchDetail/view.json',
                'com.inductiveautomation.perspective'
                '/stylesheet/stylesheet.css',
                'com.inductiveautomation.perspective'
                '/style-classes/roast-ellipsis/style.json',
                'com.inductiveautomation.perspective'
                '/style-classes/roast-ellipsis'
                '/resource.json'):
        check('gateway byte identical: %s'
              % rel.split('/')[-1],
              open(os.path.join(GW, rel), 'rb').read()
              == open(os.path.join(PROJ, rel), 'rb').read())


SNIPPET_AUC = """
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\ttimex = [float(30 * i) for i in range(31)]
\ttemp2 = []
\tfor t in timex:
\t    if t <= 600:
\t        temp2.append(350.0 + 65.0 * t / 600.0)
\t    else:
\t        temp2.append(415.0 - 95.0 * (t - 600.0) / 300.0)
\tprof = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t        'temp1': [-1.0] * 31,
\t        'timeindex': [0, 8, 16, 18, 0, 0, 20, 30],
\t        'roastepoch': 1764000000,
\t        'weight': [200.0, 170.0, 'g']}
\tdoc, pts, _pr = A.profile_to_batch(prof, 9946)
\tout['auc141'] = doc['auc']
\ttimex2 = [float(30 * i) for i in range(11)]
\ttemp22 = [200.0, 250.0, -1.0, 383.0, 388.0, 393.0,
\t          398.0, 403.0, 408.0, 412.0, 415.0]
\tprof2 = {'mode': 'F', 'timex': timex2, 'temp2': temp22,
\t         'temp1': [-1.0] * 11,
\t         'timeindex': [2, 4, 6, 0, 0, 0, 10, 0],
\t         'roastepoch': 1764000000,
\t         'weight': [200.0, 170.0, 'g']}
\tdoc2, pts2, _pr2 = A.profile_to_batch(prof2, 9947)
\tout['auc143'] = doc2['auc']
\tout['first_bt'] = pts2[0]['bt'] if pts2 else None
\tprof3 = {'mode': 'F',
\t         'timex': [0.0, 30.0, 60.0, 90.0, 120.0],
\t         'temp2': [300.0, 320.0, 350.0, 380.0, 400.0],
\t         'temp1': [-1.0] * 5,
\t         'timeindex': [2, 3, 4, 0, 0, 0, 0, 0],
\t         'roastepoch': 1764000000,
\t         'etypes': ['Fan', 'Heater', 'x', 'y'],
\t         'specialevents': [0],
\t         'specialeventstype': [0],
\t         'specialeventsvalue': [11.0],
\t         'weight': [200.0, 170.0, 'g']}
\tdoc3, pts3, _pr3 = A.profile_to_batch(prof3, 9948)
\tout['fan_levels'] = [p['fan'] for p in pts3]
\tout['trace'] = doc3['fanHeatTrace']
\tRESULT = out
"""

SNIPPET_EXPORT = """
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\ttimex = [float(30 * i) for i in range(21)]
\ttemp2 = [350.0 + 3.25 * i for i in range(21)]
\tprof = {'mode': 'F', 'timex': timex, 'temp2': temp2,
\t        'temp1': [-1.0] * 21,
\t        'timeindex': [0, 8, 16, 18, 0, 0, 20, 0],
\t        'roastepoch': 1764000000,
\t        'weight': [200.0, 170.0, 'g'],
\t        'roastingnotes': 'old notes',
\t        'cuppingnotes': 'old cup',
\t        'defects_weight': 12.0,
\t        'volume': [500.0, 600.0, 'ml'],
\t        'whole_color': 55.0, 'ground_color': 44.0,
\t        'beansize_min': '14', 'ambientTemp': 71.6}
\tdoc, pts, _pr = A.profile_to_batch(prof, 9946)
\tmeta = doc['metadata']
\tmeta['Notes'] = ''
\tmeta['CuppingNotes'] = ''
\tmeta['DefectsWeightG'] = 0.0
\tmeta['VolumeInMl'] = 0.0
\tmeta['VolumeOutMl'] = 0.0
\tmeta['WholeColor'] = 0.0
\tmeta['GroundColor'] = 0.0
\tmeta['BeanSizeMinMm'] = 0.0
\tmeta['AmbientTempF'] = 0.0
\tb42 = B.get_batch(1042)
\tbatch = {'batchNumber': 9946, 'document': doc,
\t         'roastStart': b42['roastStart'],
\t         'roastEnd': b42['roastEnd']}
\toutp = A.batch_to_profile(batch)
\tfor k in ('roastingnotes', 'cuppingnotes',
\t          'defects_weight', 'volume', 'whole_color',
\t          'ground_color', 'beansize_min',
\t          'ambientTemp'):
\t    out['has_' + k] = k in outp
\tout['computed_defects'] = (
\t    outp.get('computed') or {}).get(
\t        'roast_defects_weight')
\tdoc2 = {'batchNumber': 9949,
\t        'beanName': 'Editor No Curve',
\t        'metadata': {'ChargeWeightG': 200.0,
\t                     'WeightOutG': 170.0,
\t                     'BeanName': 'Editor No Curve'},
\t        'events': {
\t            'charge': {'t': 0, 'ts': None,
\t                       'tempF': 380.0},
\t            'dryEnd': None, 'fcStart': None,
\t            'fcEnd': None, 'scStart': None,
\t            'scEnd': None,
\t            'drop': {'t': 600, 'ts': None,
\t                     'tempF': 415.0},
\t            'custom': []},
\t        'artisan': {}}
\tbatch2 = {'batchNumber': 9949, 'document': doc2,
\t          'roastStart': b42['roastStart'],
\t          'roastEnd': b42['roastEnd']}
\toutp2 = A.batch_to_profile(batch2)
\tout['ti148'] = outp2.get('timeindex')
\tout['timex148'] = outp2.get('timex')
\tRESULT = out
"""

SNIPPET_EDIT = """
\timport roastery.batches as B
\timport roastery.core as C
\tout = {}
\tdef base_doc(with_sc=True):
\t    ev = {'charge': {'t': 0, 'ts': None,
\t                     'tempF': 380.0},
\t          'dryEnd': {'t': 240, 'ts': None,
\t                     'tempF': 300.0},
\t          'fcStart': {'t': 480, 'ts': None,
\t                      'tempF': 390.0},
\t          'fcEnd': None,
\t          'scStart': {'t': 540, 'ts': None,
\t                      'tempF': 400.0}
\t          if with_sc else None,
\t          'scEnd': None,
\t          'drop': {'t': 600, 'ts': None,
\t                   'tempF': 415.0},
\t          'custom': []}
\t    return {'events': ev, 'metadata': {},
\t            'roastStart': None, 'totalSec': 600,
\t            'roastEnd': None}
\td = base_doc()
\tout['a_err'] = B._apply_events(d, {'Ev_drop_t': ''})
\tout['a_total'] = d['totalSec']
\tout['a_phases'] = d['phases']
\td = base_doc()
\tout['b_err'] = B._apply_events(
\t    d, {'Ev_drop_t': '', 'Ev_fcStart_t': ''})
\tout['b_total'] = d['totalSec']
\tout['b_phases'] = d['phases']
\td = base_doc(with_sc=False)
\tout['c_err'] = B._apply_events(d, {'Ev_drop_t': ''})
\tout['c_total'] = d['totalSec']
\tout['c_phases'] = d['phases']
\tdoc = {'metadata': {}}
\tB._apply_form(doc, {'MoisturePct': 500,
\t                    'AmbientHumidityPct': 450,
\t                    'ChargeWeightG': -5})
\tout['form'] = doc['metadata']
\tout['loss'] = B.loss_yield_density(
\t    {'ChargeWeightG': 200.0, 'WeightOutG': 170.0,
\t     'MoisturePct': 500.0, 'RoastedMoisturePct': 10.0})
\tout['clamp_charge'] = C.clamp_form_value(
\t    'ChargeWeightG', -500.0)
\tout['clamp_moist'] = C.clamp_form_value(
\t    'MoisturePct', 250.0)
\tout['clamp_ambient'] = C.clamp_form_value(
\t    'AmbientTempF', -20.0)
\tout['clamp_year'] = C.clamp_form_value('HarvestYear', -5)
\tout['clamp_density'] = C.clamp_form_value(
\t    'DensityGL', 800.0)
\tRESULT = out
"""

SNIPPET_HASH = """
\timport roastery.artisan as A
\tout = {}
\tout['hash_ctl'] = A._profile_hash(
\t    {'x': 'a' + chr(8) + 'b' + chr(12) + 'c'})
\tout['hash_plain'] = A._profile_hash({'x': 'plain'})
\tRESULT = out
"""


def live_checks():
    r = run_snippet('auc', SNIPPET_AUC)
    check('HUNT-141 live: import AUC clipped at Drop',
          abs(r['auc141'] - 325.0) < 0.6, r)
    # HUNT-143 expected: trapezoid over the imported
    # points (elapsed 30..240) with the first real sample
    # (383 F) as base, clipped at Drop (elapsed 240).
    pts = [(30.0, 383.0), (60.0, 388.0), (90.0, 393.0),
           (120.0, 398.0), (150.0, 403.0), (180.0, 408.0),
           (210.0, 412.0), (240.0, 415.0)]
    exp = 0.0
    for i in range(len(pts) - 1):
        avg = (pts[i][1] + pts[i + 1][1]) / 2.0
        if avg > 383.0:
            exp += (avg - 383.0) * (
                pts[i + 1][0] - pts[i][0]) / 60.0
    check('HUNT-143 live: missing charge sample, first '
          'sample base', abs(r['auc143'] - exp) < 1.0,
          {'got': r['auc143'], 'exp': exp})
    check('HUNT-144 live: pre-charge fan event seeds '
          'the level', r['fan_levels']
          and all(v == 9 for v in r['fan_levels']), r)
    check('HUNT-144 live: no pre-charge trace rows',
          all(e['t'] >= 0 for e in r['trace']), r)
    r = run_snippet('export', SNIPPET_EXPORT)
    cleared = ('roastingnotes', 'cuppingnotes',
               'defects_weight', 'volume', 'whole_color',
               'ground_color', 'beansize_min', 'ambientTemp')
    check('HUNT-142 live: cleared fields stay cleared',
          all(not r['has_' + k] for k in cleared), r)
    check('HUNT-142 live: computed block agrees (0.0)',
          r['computed_defects'] == 0.0, r)
    check('HUNT-148 live: no curve, unstamped timeindex',
          r['ti148'] == [-1, 0, 0, 0, 0, 0, 0, 0]
          and r['timex148'] == [], r)
    r = run_snippet('edit', SNIPPET_EDIT)
    check('HUNT-145 live: drop cleared, SC stamped, '
          'splits sum', r['a_err'] is None
          and r['a_total'] == 540
          and r['a_phases']['dryingSec'] == 240
          and r['a_phases']['maillardSec'] == 240
          and r['a_phases']['developmentSec'] == 60
          and abs(r['a_phases']['dtrPct'] - 11.111) < 0.01,
          r)
    check('HUNT-145 live: drop and FC cleared, splits '
          'sum', r['b_err'] is None
          and r['b_total'] == 540
          and r['b_phases']['dryingSec'] == 240
          and r['b_phases']['maillardSec'] == 300
          and r['b_phases']['developmentSec'] == 0, r)
    check('HUNT-145 live: HUNT-85 case unchanged',
          r['c_err'] is None and r['c_total'] == 480
          and r['c_phases'] == {
              'dryingSec': 240, 'maillardSec': 240,
              'developmentSec': 0, 'dtrPct': 0.0}, r)
    check('HUNT-146 live: editor percent cap',
          r['form'].get('MoisturePct') == 100.0
          and r['form'].get('AmbientHumidityPct') == 100.0
          and r['form'].get('ChargeWeightG') == 1.0, r)
    check('HUNT-146 live: loss reads moisture clamped',
          r['loss'].get('moistureLossPct') == 90.0, r)
    check('HUNT-146 live: config clamp helper',
          r['clamp_charge'] == 1.0
          and r['clamp_moist'] == 100.0
          and r['clamp_ambient'] == -20.0
          and r['clamp_year'] == 1900
          and r['clamp_density'] == 800.0, r)
    r = run_snippet('hash', SNIPPET_HASH)
    exp_ctl = hashlib.sha256(json.dumps(
        {'x': 'a\x08b\x0cc'}, sort_keys=True,
        ensure_ascii=True,
        separators=(',', ':')).encode()).hexdigest()
    exp_plain = hashlib.sha256(json.dumps(
        {'x': 'plain'}, sort_keys=True, ensure_ascii=True,
        separators=(',', ':')).encode()).hexdigest()
    check('HUNT-147 live: hash matches Artisan formula '
          'with control chars', r['hash_ctl'] == exp_ctl,
          {'got': r['hash_ctl'], 'exp': exp_ctl})
    check('HUNT-147 live: plain hash unchanged',
          r['hash_plain'] == exp_plain, r)


SNIPPET_GHOST = """
\timport roastery.batches as B
\tout = {}
\tsystem.tag.writeBlocking(
\t    [B.SELECTED_TAG], [9907])
\ttry:
\t    B.set_background(self)
\t    out['err'] = None
\texcept Exception as e:
\t    out['err'] = str(e)
\tout['label'] = str(system.tag.readBlocking(
\t    [B.BACKGROUND_LABEL])[0].value or '')
\tRESULT = out
"""

SNIPPET_UNGHOST = """
\timport roastery.core as C
\timport roastery.batches as B
\tout = {}
\tC.clear_background()
\tB.stage_detail(1042)
\tout['label'] = str(system.tag.readBlocking(
\t    [B.BACKGROUND_LABEL])[0].value or '')
\tRESULT = out
"""

AXIS_JS = """() => Array.from(
    document.querySelectorAll('canvas')).map(c => {
      const r = c.getBoundingClientRect();
      return {x: r.x, y: r.y, w: r.width, h: r.height};
    })"""

HEAD_JS = """() => {
  const chip = document.querySelector(
    '.ia_labelComponent.psc-roast-ellipsis');
  if (!chip) return {chip: null};
  const cs = getComputedStyle(
    chip.querySelector('span'));
  const cr = chip.getBoundingClientRect();
  const head = chip.parentElement;
  const hr = head.getBoundingClientRect();
  let title = null;
  head.querySelectorAll(
    '.ia_labelComponent').forEach(el => {
      if (el !== chip && !title
          && el.textContent.trim()) title = el;
    });
  const t = title ? {
    h: title.querySelector('span')
      .getBoundingClientRect().height,
    right: title.getBoundingClientRect().right,
    w: title.getBoundingClientRect().width} : null;
  return {chip: {h: cr.height, right: cr.right,
                 left: cr.left},
          span: {overflow: cs.overflow,
                 textOverflow: cs.textOverflow},
          headRight: hr.right, title: t};
}"""

PHASE_JS = """() => {
  function textRect(el) {
    const walker = document.createTreeWalker(
      el, NodeFilter.SHOW_TEXT);
    const n = walker.nextNode();
    if (!n) return null;
    const range = document.createRange();
    range.selectNodeContents(n);
    const r = range.getBoundingClientRect();
    return {left: r.left, right: r.right,
            text: n.textContent};
  }
  const cells = Array.from(document.querySelectorAll(
    '.ia_table__cell'));
  const rows = {};
  cells.forEach(el => {
    const top = Math.round(el.getBoundingClientRect()
      .top + window.scrollY);
    (rows[top] = rows[top] || []).push(el);
  });
  for (const top of Object.keys(rows)) {
    const row = rows[top].sort((a, b) =>
      a.getBoundingClientRect().left
      - b.getBoundingClientRect().left);
    if (row.length >= 2
        && row[0].textContent.trim()
           === 'Development') {
      const a = textRect(row[0]);
      const b = textRect(row[1]);
      if (a && b) return {gap: b.left - a.right,
        phase: a.text, time: b.text};
    }
  }
  return null;
}"""

SCROLL_PHASE_JS = """() => {
  const cells = Array.from(document.querySelectorAll(
    '.ia_table__cell'));
  const hit = cells.find(el =>
    el.textContent.trim() === 'Development');
  if (!hit) return false;
  hit.scrollIntoView({block: 'center'});
  return true;
}"""

BANNER_JS = """() => {
  const el = document.querySelector(
    '.psc-roast-banner-text');
  if (!el) return null;
  const span = el.querySelector('span');
  const cs = getComputedStyle(span);
  const r = el.getBoundingClientRect();
  return {overflow: cs.overflow,
          textOverflow: cs.textOverflow,
          h: r.height,
          truncating: span.scrollWidth
            > span.clientWidth + 2};
}"""

OPTION_JS = """() => {
  const opts = Array.from(document.querySelectorAll(
    '.ia_dropdown__option'));
  const hit = opts.find(o =>
    o.textContent.indexOf('9907') >= 0);
  if (!hit) return {found: false,
    count: opts.length};
  const cs = getComputedStyle(hit);
  return {found: true, overflow: cs.overflow,
          truncating: hit.scrollWidth
            > hit.clientWidth + 2};
}"""


AXIS_ANALYZE = r'''
import json
import sys
from collections import Counter
from PIL import Image

path, cx, cy, cw, ch = sys.argv[1], int(sys.argv[2]), \
    int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
img = Image.open(path).convert('RGB')
x0, x1 = cx + 4, cx + 170
y0, y1 = cy + 6, cy + int(ch * 0.88)
region = img.crop((x0, y0, x1, y1))
bg = Counter(region.getdata()).most_common(1)[0][0]
px = region.load()
W, H = region.width, region.height


def is_text(c):
    return sum(abs(c[i] - bg[i]) for i in range(3)) > 90


col_rows = []
for x in range(W):
    rows = set()
    for y in range(H):
        if is_text(px[x, y]):
            rows.add(y)
    col_rows.append(rows)
qual = [0.05 * H <= len(r) <= 0.85 * H for r in col_rows]
bands = []
x = 0
while x < W:
    if qual[x]:
        start = x
        gap = 0
        last = x
        x += 1
        while x < W and gap <= 2:
            if qual[x]:
                last = x
                gap = 0
            else:
                gap += 1
            x += 1
        bands.append((start, last))
    else:
        x += 1


def band_stats(b):
    rows = set()
    for x in range(b[0], b[1] + 1):
        rows |= col_rows[x]
    clusters = []
    start = None
    for i in range(H):
        if i in rows and start is None:
            start = i
        if i not in rows and start is not None:
            clusters.append((start, i - 1))
            start = None
    if start is not None:
        clusters.append((start, H - 1))
    tall = [c for c in clusters if c[1] - c[0] + 1 >= 5]
    # The tick labels are rotated: one label is a stack
    # of digit glyphs with hairline gaps between them.
    # Merge glyph clusters separated by <= 5 px into
    # label groups before judging separation.
    groups = []
    for c in tall:
        if groups and c[0] - groups[-1][1] - 1 <= 5:
            groups[-1] = (groups[-1][0], c[1])
        else:
            groups.append(c)
    gaps = [groups[i + 1][0] - groups[i][1] - 1
            for i in range(len(groups) - 1)]
    frac = (sum(g[1] - g[0] + 1 for g in groups)
            / float(H))
    return {'n': len(groups),
            'gap': min(gaps) if gaps else 999,
            'frac': frac}


stats = [band_stats(b) for b in bands]
stats = [s for s in stats if s['n'] >= 1]
best = max(stats, key=lambda s: s['n']) if stats else {
    'n': 0, 'gap': 0, 'frac': 1.0}
print(json.dumps(best))
'''


def axis_labels(page):
    """Measure the Bean Temp axis tick labels on the
    largest canvas: scan the canvas's left band for
    text columns (the axis title column and the tick
    label column), take the column band with the most
    label groups (digit glyph stacks merged), and
    report its group count, smallest inter group gap,
    and height coverage. Merged labels (the HUNT-149
    defect) read as near total coverage with no gaps.
    The pixel work runs under the system python3 (PIL
    is not in wsvenv)."""
    boxes = page.evaluate(AXIS_JS)
    big = max(boxes, key=lambda b: b['w'] * b['h'])
    shot_path = '/tmp/r20_axis.png'
    page.screenshot(path=shot_path, timeout=60000)
    out = subprocess.run(
        ['python3', '-c', AXIS_ANALYZE, shot_path,
         str(int(big['x'])), str(int(big['y'])),
         str(int(big['w'])), str(int(big['h']))],
        capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    return r['n'], r['gap'], r['frac']


def browser_checks():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    doc = {'beanName': LONGNAME,
           'origin': 'Ethiopia', 'variety': 'Heirloom',
           'process': 'Natural', 'roastLevel': '',
           'events': {
               'charge': {'t': 0, 'ts': None,
                          'tempF': 380.0},
               'dryEnd': {'t': 240, 'ts': None,
                          'tempF': 300.0},
               'fcStart': {'t': 480, 'ts': None,
                           'tempF': 390.0},
               'fcEnd': None, 'scStart': None,
               'scEnd': None,
               'drop': {'t': 600, 'ts': None,
                        'tempF': 415.0}, 'custom': []},
           'phases': {'dryingSec': 240,
                      'maillardSec': 240,
                      'developmentSec': 120,
                      'dtrPct': 20.0},
           'totalSec': 600,
           'metadata': {'BeanName': LONGNAME}}
    sql = ("INSERT INTO batches (batch_number, "
           "bean_name, roast_start, roast_end, "
           "drop_temp_f, data) VALUES (9907, "
           "'%s', now(), now(), 415, "
           "'%s'::jsonb) ON CONFLICT (batch_number) "
           "DO UPDATE SET bean_name = EXCLUDED."
           "bean_name, data = EXCLUDED.data"
           % (LONGNAME.replace("'", "''"),
              json.dumps(doc).replace("'", "''")))
    P.psql(sql)
    P.psql("INSERT INTO batch_series (batch_number, "
           "t_offset_sec, bean_temp_f, fan_level, "
           "heat_level) VALUES (9907, 0, 380, 5, 5), "
           "(9907, 300, 360, 5, 5), (9907, 600, 415, "
           "5, 5) ON CONFLICT DO NOTHING")
    r = run_snippet('ghost', SNIPPET_GHOST)
    check('HUNT-150 staging: ghost label carries the '
          'long name', r['label'].startswith(
              'Batch 9907'), r)
    with sync_playwright() as pw:
        # Desktop dark: HUNT-149 axis + HUNT-150 head.
        P.write_tags([(TM, 'Dark')])
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 1280, 'height': 900},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/')
        try:
            page.wait_for_timeout(2000)
            n, gap, frac = axis_labels(page)
            check('HUNT-149 live dark: temp labels '
                  'separated', 3 <= n <= 7 and gap >= 4
                  and frac < 0.75,
                  {'clusters': n, 'gap': gap,
                   'frac': frac})
            page.screenshot(path=os.path.join(
                SHOTS, 'r20-axis-dark-desktop.png'),
                timeout=60000)
            head = page.evaluate(HEAD_JS)
            check('HUNT-150 live: chip one line, '
                  'ellipsis armed, title one line',
                  head.get('chip') is not None
                  and head['chip']['h'] <= 24
                  and head['span']['overflow'] == 'hidden'
                  and head['span']['textOverflow']
                  == 'ellipsis'
                  and head['title'] is not None
                  and head['title']['h'] <= 22
                  and head['title']['right']
                  <= head['chip']['left'] + 1
                  and head['chip']['right']
                  <= head['headRight'] + 1, head)
            page.screenshot(path=os.path.join(
                SHOTS, 'r20-ghosthead-dark-desktop.png'),
                timeout=60000)
        finally:
            browser.close()
        # Desktop light: HUNT-149 axis again.
        P.write_tags([(TM, 'Light')])
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 1280, 'height': 900},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/')
        try:
            page.wait_for_timeout(2000)
            n, gap, frac = axis_labels(page)
            check('HUNT-149 live light: temp labels '
                  'separated', 3 <= n <= 7 and gap >= 4
                  and frac < 0.75,
                  {'clusters': n, 'gap': gap,
                   'frac': frac})
            page.screenshot(path=os.path.join(
                SHOTS, 'r20-axis-light-desktop.png'),
                timeout=60000)
        finally:
            browser.close()
        # Phone dark: HUNT-152 banner, HUNT-151 phase
        # table, HUNT-153 compare option.
        P.write_tags([(TM, 'Dark'),
                      (B + '/AlarmText', LONGALARM),
                      (B + '/AlarmActive', True)])
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 740},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/')
        try:
            page.wait_for_timeout(2000)
            banner = page.evaluate(BANNER_JS)
            check('HUNT-152 live: banner span '
                  'ellipsizes, strip stays one line',
                  banner is not None
                  and banner['overflow'] == 'hidden'
                  and banner['textOverflow']
                  == 'ellipsis'
                  and banner['truncating']
                  and banner['h'] <= 26, banner)
            page.screenshot(path=os.path.join(
                SHOTS, 'r20-banner-dark-360.png'),
                timeout=60000)
        finally:
            browser.close()
        P.write_tags([(B + '/AlarmText', ''),
                      (B + '/AlarmActive', False)])
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 740},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/log/detail')
        try:
            page.wait_for_timeout(2000)
            page.evaluate(SCROLL_PHASE_JS)
            page.wait_for_timeout(900)
            phase = page.evaluate(PHASE_JS)
            check('HUNT-151 live: Development clears '
                  'the Time value', phase is not None
                  and phase['gap'] >= 4, phase)
            page.screenshot(path=os.path.join(
                SHOTS, 'r20-phase-dark-360.png'),
                timeout=60000)
        finally:
            browser.close()
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 740},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/log')
        try:
            page.wait_for_timeout(2000)
            opt = {'found': False}
            drops = page.locator('.ia_dropdown')
            for i in range(min(drops.count(), 6)):
                drops.nth(i).click()
                page.wait_for_timeout(1200)
                opt = page.evaluate(OPTION_JS)
                if opt.get('found'):
                    break
                page.keyboard.press('Escape')
                page.wait_for_timeout(400)
            check('HUNT-153 live: compare option '
                  'overflow hidden', opt.get('found')
                  and opt['overflow'] == 'hidden', opt)
            page.screenshot(path=os.path.join(
                SHOTS, 'r20-compare-dark-360.png'),
                timeout=60000)
            page.keyboard.press('Escape')
        finally:
            browser.close()
    r = run_snippet('unghost', SNIPPET_UNGHOST)
    check('cleanup: ghost cleared', r['label'] == '', r)
    P.psql('DELETE FROM batch_series WHERE '
           'batch_number = 9907')
    P.psql('DELETE FROM batches WHERE '
           'batch_number = 9907')
    P.write_tags([(TM, 'System')])


def final_state():
    out = P.psql('SELECT (SELECT count(*) FROM batches)'
                 ', (SELECT count(*) FROM batch_series)'
                 ', (SELECT count(*) FROM batch_events)')
    parts = [p.strip() for p in out.split('|')]
    check('final lab state: 7 batches, 101 series, '
          '0 events', parts[:3] == ['7', '101', '0'],
          out)


def main():
    static_checks()
    live_checks()
    browser_checks()
    final_state()
    print('PASS %d FAIL %d' % (PASSES[0], len(FAILS)),
          flush=True)
    if FAILS:
        print('FAILED:', FAILS, flush=True)
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=600)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
