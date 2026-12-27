#!/usr/bin/env python3
"""Round 93 verification. Features HUNT-722 comparator
per-profile BT offset (drawn BT only, RMSE un-offset)
and HUNT-723 live ghost RoR deviation readout. Static
guards, pure probes, live Log compare clicks at 360
dark and 320 light."""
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
import verify_r83_freshhunt as R83  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r93-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def static_checks():
    batches = src(R81.BATCHES)
    core = src(R81.CORE)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-722 static: offset in library '
          'and builder',
          all(n in batches and n in builder for n in (
              'HUNT-722', 'def _compare_offset_value(',
              'def step_compare_offset(',
              'RMSE un-offset'))
          and 'cmpOffA' in builder)
    check('HUNT-723 static: ghost RoR deviation in '
          'core, builder and setup',
          all(n in core and n in builder for n in (
              'HUNT-723', 'BgRorDeviationText',
              'def _bg_ror_pairs('))
          and "mem('BgRorDeviationText'" in setup)
    panel = json.load(open(
        VIEWS + '/BatchesPanel/view.json'))
    check('HUNT-722 static: offset props default 0',
          panel['custom'].get('cmpOffA') == 0
          and panel['custom'].get('cmpOffB') == 0
          and panel['custom'].get('cmpOffC') == 0,
          panel['custom'])
    for slot in 'ABC':
        for kind in ('Plus', 'Minus'):
            btns = find_all(
                panel['root'],
                'CmpOff%s%sButton' % (slot, kind))
            check('HUNT-722 static: %s %s native button'
                  % (slot, kind),
                  len(btns) == 1
                  and btns[0]['type']
                  == 'ia.input.button', btns)
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
res['vals'] = [rb._compare_offset_value(v) for v in
               (0, 5, -5, 99, -99, 4.6, True, '7',
                float('nan'), None)]
slot_data = [
    {'slot': 'A', 'number': 1042, 'bean': 'Guji',
     'doc': {}},
    {'slot': 'B', 'number': 1043, 'bean': 'Huila',
     'doc': {}, 'doc_only': True}]
rows = rb.compare_metrics_rows(
    slot_data, {}, offsets={'A': 5, 'B': -3})
res['offset_row'] = [r for r in rows
                     if r[0] == 'Offset'][0]
RESULT = res
""")
    check('HUNT-722 pure: offset clamp and junk reads 0',
          out['vals'] == [0, 5, -5, 30, -30, 5, 0, 7,
                          0, 0], out)
    check('HUNT-722 pure: metrics Offset row, '
          'document-only dash',
          out['offset_row'] == ['Offset', '+5F', '--',
                                '--'], out)


def hunter_checks():
    out = probe(FAKE + """
res = {}
bool_doc = {'events': {'dryEnd': {'t': True,
                                  'tempF': True},
                       'fcStart': {'t': True,
                                   'tempF': 385},
                       'drop': {'t': 630,
                                'tempF': 415}},
            'totalSec': True,
            'phases': {'developmentSec': True,
                       'dtrPct': True},
            'auc': True, 'weightLossPct': True,
            'metadata': {'ChargeWeightG': True,
                         'WeightOutG': True}}
huge_doc = {'events': {'drop': {'t': 999999,
                                'tempF': 700}},
            'totalSec': 999999,
            'phases': {'developmentSec': 999999,
                       'dtrPct': 150},
            'auc': 0.001, 'weightLossPct': 14.0,
            'metadata': {'ChargeWeightG': 200,
                         'WeightOutG': 250}}
slot_data = [
    {'slot': 'A', 'number': 1042,
     'bean': 'Ethiopia Guji', 'doc': bool_doc},
    {'slot': 'B', 'number': 1043, 'bean': 'Huila',
     'doc': huge_doc}]
rows = rb.compare_metrics_rows(slot_data, {},
                               ref_slot='A')
res['rows'] = rows
res['basis'] = [
    rb._auc_basis({}) == rb._auc_basis(
        {'aucDetail': {}}),
    rb._auc_basis({'aucDetail': {}}) == rb._auc_basis(
        {'aucDetail': {'begin': 'TP'}}),
    rb._auc_basis({'aucDetail': {'baseF': 50}})
    == rb._auc_basis({'aucDetail': {'baseF': 100}}),
    rb._auc_basis({'aucDetail': {'begin': 'Bogus'}})
    == rb._auc_basis({'aucDetail': {}})]
res['noref'] = rb.compare_metrics_rows(
    [{'slot': 'A', 'number': 9, 'bean': 'X', 'doc': {},
      'doc_only': True}], {})
RESULT = res
""")
    rows = dict((r[0], r[1:]) for r in out['rows'])
    check('HUNT-724 pure: bool document fabricates '
          'nothing',
          rows['Dry End'][0] == '--'
          and rows['Total'][0] == '--'
          and rows['DTR'][0] == '--'
          and rows['AUC'][0] == '--'
          and rows['Charge'][0] == '--'
          and rows['Loss'][0] == '--', rows)
    check('HUNT-724 pure: caps and impossible loss '
          'dash, bean truncates clean',
          rows['Drop'][1] == '--'
          and rows['Total'][1] == '--'
          and rows['DTR'][1] == '--'
          and rows['AUC'][1] == '--'
          and rows['Loss'][1] == '--'
          and rows['Bean'][0] == 'Ethiopi.', rows)
    check('HUNT-725 pure: AUC basis normalization',
          out['basis'] == [False, True, True, True],
          out)
    noref = dict((r[0], r[1:]) for r in out['noref'])
    check('HUNT-726 pure: no reference crowns no ref',
          noref['RMSE BT'] == ['--', '--', '--']
          and noref['Shift'][0] == 'no curve', noref)


def hunter_b_checks():
    out = probe(FAKE + """
res = {}
doc = {'events': {'dryEnd': {'t': True, 'tempF': 300},
                  'drop': {'t': 600, 'tempF': 415}}}
res['interval'] = rb._segment_interval(doc, [])
res['rows'] = rb._ror_segments(
    [(float(t), -0.01) for t in range(60, -1, -10)]
    + [(70.0, float('nan')), (80.0, float('inf'))],
    0, 0.0)
curve = [(float(t), 200.0 + 0.34 * t)
         for t in range(0, 631, 5)]
rors = [(t, 20.0) for t, v in curve]
doc2 = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                   'drop': {'t': 600, 'tempF': 415}}}
r = rb.segment_analysis(doc2, curve, rors, 'x2',
                        start_choice='fc120',
                        fit_start_choice='fc120')
res['suffix'] = r['summary']
burst = ([(float(t), 200.0 + 0.34 * t)
          for t in range(240, 381, 10)]
         + [(float(t), 200.0 + 0.34 * t)
            for t in range(580, 601)])
doc3 = {'events': {'dryEnd': {'t': 240, 'tempF': 300},
                   'fcStart': {'t': 510,
                               'tempF': 385},
                   'drop': {'t': 600, 'tempF': 415}}}
r = rb.segment_analysis(
    doc3, burst, [(t, 20.0) for t, v in burst], 'x2',
    fit_start_choice='fc120')
res['burst'] = r['summary']
plan = rb.plan_from_actual_detail(
    curve, {'events': {
        'charge': {'t': 0, 'tempF': 200},
        'dryEnd': {'t': 540, 'tempF': 400},
        'fcStart': {'t': 510, 'tempF': 390},
        'drop': {'t': 600, 'tempF': 415}}})
res['plan'] = [plan['points'], plan['dropped'],
               plan['dry'], plan['fc']]
class C2:
    pass
self2 = C2(); self2.view = C2(); self2.view.custom = C2()
self2.view.custom.analyzerMarkA = 300
self2.view.custom.analyzerMarkB = 330
items = rc.analyzer_mark_items(self2, [], 175.0)
res['marks'] = [[i['label']['text'],
                 i['label']['visible']]
                for i in items]
RESULT = res
""")
    check('HUNT-728 pure: bool dry stamp reads absent',
          out['interval'] == [0.0, 600.0], out)
    check('HUNT-728 pure: segment rows finite, '
          'sorted, no negative zero',
          bool(out['rows'])
          and all('nan' not in str(r)
                  and 'inf' not in str(r)
                  and '-0.0' not in r
                  for r in out['rows']), out)
    check('HUNT-728 pure: fc120 fallback named',
          'fc120 unavailable' in out['suffix'], out)
    check('HUNT-728 pure: burst fit window refused',
          'cover only' in out['burst'], out)
    check('HUNT-730 pure: dry after FC dropped, '
          'FC lands',
          out['plan'][1] == ['Dry End']
          and out['plan'][2] is None
          and out['plan'][3] is not None, out)
    check('HUNT-729 pure: close B label drops, '
          'line stays',
          out['marks'] == [['A', True], ['B', False]],
          out)


def dataset_checks():
    # Two real fixture batches 5 F apart: offsetting B
    # by -5 draws it onto A, RMSE stays the un-offset
    # 5.0 and the caption says so.
    R83.recover()
    R83.curve_doc(8891, 'R93 Cmp', 0)
    R83.curve_doc(8892, 'R93 Cmp', 5)
    try:
        out = probe(FAKE + """
res = {}
rows, caption, refs, info = rb.compare_dataset(
    [('A', 8891), ('B', 8892)],
    offsets={'B': -5, 'C': 'junk'})
res['caption'] = caption
res['rmse'] = info['rmse']
res['offsets'] = info['offsets']
res['metrics'] = info['metrics']
idx = rb.COMPARE_COLS.index('btB')
aidx = rb.COMPARE_COLS.index('btA')
pairs = [(r[aidx], r[idx]) for r in rows
         if r[aidx] is not None and r[idx] is not None]
res['max_drawn_delta'] = max(
    abs(a - b) for a, b in pairs) if pairs else None
ridx = rb.COMPARE_COLS.index('rorB')
res['ror_drawn'] = [r[ridx] for r in rows
                    if r[ridx] is not None][:3]
rows2, caption2, refs2, info2 = rb.compare_dataset(
    [('A', 8891), ('B', 8892)])
res['caption_plain'] = caption2
res['rmse_plain'] = info2['rmse']
RESULT = res
""")
    finally:
        R83.recover()
    check('HUNT-722 live: drawn BT offset onto A',
          out['max_drawn_delta'] is not None
          and out['max_drawn_delta'] < 0.6, out)
    check('HUNT-722 live: RMSE un-offset and caption '
          'names it',
          abs(out['rmse']['A-B']['bt'] - 5.0) < 0.2
          and out['rmse'] == out['rmse_plain']
          and 'BT offset B -5F (RMSE un-offset)'
          in out['caption']
          and 'BT offset' not in out['caption_plain'],
          out)
    check('HUNT-722 live: junk offset reads 0, '
          'metrics row names drawn offset',
          out['offsets'] == {'A': 0, 'B': -5, 'C': 0}
          and ['Offset', '+0F', '-5F', '--']
          in out['metrics'], out)


def ghost_ror_checks():
    # Stage a linear ghost (20 F/min) and read the
    # deviation at a known elapsed/live RoR pair.
    R83.recover()
    try:
        out = probe(FAKE + """
import json as _json
pts = [[t, 200.0 + t / 3.0] for t in range(0, 631, 10)]
system.tag.writeBlocking(
    ['[default]Roastery/BackgroundCurveJson'],
    [_json.dumps(pts)])
res = {}
# HUNT-752 (round 95): deviation is a live roast
# readout, dashed outside Roasting, so stage the
# roast state the readout belongs to.
rc.write_members([('State', 'Roasting'),
                  ('StartTime', system.date.addSeconds(
                      system.date.now(), -300))])
rc.update_bg_deviation(300.0, 300, 25.0)
res['ror_dev'] = system.tag.readBlocking(
    ['[default]Roastery/BgRorDeviationText'])[0].value
res['bt_dev'] = system.tag.readBlocking(
    ['[default]Roastery/CurrentBatch/BgDeviationText']
    )[0].value
rc.update_bg_deviation(300.0, 900, 25.0)
res['ror_outside'] = system.tag.readBlocking(
    ['[default]Roastery/BgRorDeviationText'])[0].value
rc.update_bg_deviation(300.0, 300, None)
res['ror_nolive'] = system.tag.readBlocking(
    ['[default]Roastery/BgRorDeviationText'])[0].value
rc.clear_background()
res['ror_cleared'] = system.tag.readBlocking(
    ['[default]Roastery/BgRorDeviationText'])[0].value
RESULT = res
""")
    finally:
        P.write_tags([('[default]Roastery/CurrentBatch/'
                       'State', 'Idle')])
        R83.recover()
    check('HUNT-723 live: RoR deviation vs linear '
          'ghost reads +5ish F/min',
          out['ror_dev'].startswith('+')
          and abs(float(out['ror_dev'].split()[0])
                  - 5.0) < 1.5, out)
    check('HUNT-723 live: outside ghost, no live RoR, '
          'and cleared all dash',
          out['ror_outside'] == '--'
          and out['ror_nolive'] == '--'
          and out['ror_cleared'] == '--', out)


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
  return {sw: document.documentElement.scrollWidth,
          offs: offs,
          text: document.body.innerText.slice(0, 40000)};
}"""


def ui_compare(pw, width, theme):
    tag = 'compare %d %s' % (width, theme.lower())
    R83.recover()
    R83.curve_doc(8891, 'R93 Cmp', 0)
    R83.curve_doc(8892, 'R93 Cmp', 5)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1100})
        pg = ctx.new_page()
        pg.goto(BASE + '/log',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        btns = R81._buttons(pg)
        cmp_btn = [b for b in btns if b['t'] == 'Compare']
        if cmp_btn:
            R83._click(pg, cmp_btn[0])
            pg.wait_for_timeout(3000)
        if width == 360:
            for _ in range(3):
                btns = R81._buttons(pg)
                plus = [b for b in btns
                        if b['t'] == 'B +']
                if plus:
                    R83._click(pg, plus[0])
                    pg.wait_for_timeout(1500)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/r93-compare-%d-%s.png'
                      % (width, theme.lower()),
                      full_page=True)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-722 UI %s: offset row and metrics '
          'render, fits width' % tag,
          'BT OFFSET' in g['text'].upper()
          and 'Offset' in g['text']
          and 'RMSE BT' in g['text']
          and g['sw'] <= width + 1,
          (g['sw'], g['text'][-800:]))
    if width == 360:
        check('HUNT-722 UI %s: B + steps caption to '
              '+3F un-offset' % tag,
              'BT offset B +3F (RMSE un-offset)'
              in g['text'], g['text'][-800:])
    offs = g['offs']
    check('HUNT-722 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        hunter_checks()
        hunter_b_checks()
        dataset_checks()
        ghost_ror_checks()
        # Probe stays up through the UI section:
        # ui_compare recoveries probe reset/clear,
        # and a torn-down probe tag makes each
        # recovery wait out the 180 s probe timeout.
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_compare(pw, 360, 'Dark')
            ui_compare(pw, 320, 'Light')
    finally:
        R81.probe_teardown()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'System')])
    print('R93 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
