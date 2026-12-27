#!/usr/bin/env python3
"""Round 98 verification. Features HUNT-775
segment polyfit degree x1/x4, HUNT-776 compare
align on TP, HUNT-777 RoR-target fit, HUNT-778
roast of the day session position, HUNT-779
ghost RoR and phase band display toggles,
HUNT-780 playback per-kind aid toggles. Static
guards, pure probes, live sequences, UI at 360
dark and 320 light, lab restore verified."""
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
import verify_r94_freshhunt as R94  # noqa: E402
import verify_r95_freshhunt as R95  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
SHOTS = LAB + '/r98-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
TOGGLES = ('ShowGhostRor', 'ShowPhaseBands',
           'PlaybackAidFan', 'PlaybackAidHeat',
           'PlaybackAidDrop')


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
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-775..780 static: features in '
          'library and builder',
          all(n in batches and n in builder for n in (
              'HUNT-775', 'HUNT-776', 'HUNT-777',
              'HUNT-778', 'def roast_of_day_pos(',
              "'fitRor'"))
          and all(n in core and n in builder for n in (
              'HUNT-779', 'HUNT-780',
              'def playback_aid_enabled(',
              'SHOW_GHOST_ROR_TAG'))
          and 'HUNT-778' in artisan
          and all(("mem('%s'" % t) in setup
                  for t in TOGGLES))
    view = json.load(open(VIEWS + '/BatchDetail'
                          '/view.json'))
    labels = []
    for name in ('SegX1Button', 'SegX4Button',
                 'SegRorButton'):
        hit = find_all(view['root'], name)
        labels.append(
            hit[0]['props']['text'] if hit else None)
    fit_ror = []
    def walk(n):
        if isinstance(n, dict):
            if n.get('label') == 'Fit RoR':
                fit_ror.append(n)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(view)
    check('HUNT-775/777 static: x1 x4 RoR native '
          'buttons, Fit RoR series both charts',
          labels == ['x1', 'x4', 'RoR']
          and len(fit_ror) == 2
          and all(s.get('value') == 'fitRor'
                  and s.get('advanced', {}).get(
                      'yAxis') == 1
                  for s in fit_ror),
          (labels, len(fit_ror)))
    R81.scratch_build_check()


PURE = FAKE + """
res = {}
doc = {'events': {
    'charge': {'t': 0, 'tempF': 200},
    'dryEnd': {'t': 240, 'tempF': 300},
    'fcStart': {'t': 510, 'tempF': 385},
    'drop': {'t': 630, 'tempF': 415}},
    'turningPoint': {'t': 90, 'tempF': 185}}
pts = [(float(t), 200.0 + 0.34 * t)
       for t in range(0, 631, 10)]
rors = [(float(t), 30.0 - 0.02 * t)
        for t in range(0, 631, 10)]
for mode in ('x1', 'x4', 'ror'):
    r = rb.segment_analysis(doc, pts, rors, mode)
    res[mode] = [r['summary'], len(r['fit']),
                 len(r['fitRor']), r['rmseRor']]
# TP align events door.
res['tp'] = rb._compare_events(doc).get('tp')
for name, tp in (('tp0', 0), ('tpdrop', 630),
                 ('tpbool', True), ('tpjunk', 'x')):
    d = dict(doc)
    d['turningPoint'] = {'t': tp, 'tempF': 185}
    res[name] = rb._compare_events(d).get('tp')
res['align_keys'] = [k for k, _l in
                     rb.COMPARE_ALIGN_EVENTS]
# Roast of day session chain: gaps 3600, 5400
# (in), 5401 (reset), junk rows ignored.
rows = [(1, 100000), (2, 103600), (3, 109000),
        (4, 114401), (5, 115000), (6, None),
        ('x', 115100), (7, 'junk')]
res['rod'] = [rb.roast_of_day_pos(n, rows)
              for n in (1, 2, 3, 4, 5, 6, 99)]
res['rod_text'] = [rb.roast_of_day_text(n, rows)
                   for n in (2, 4, 99)]
res['rod_iso'] = rb.roast_of_day_pos(2, [
    (1, '2026-12-20T10:00:00'),
    (2, '2026-12-20T11:00:00')])
# Hunter fixes HUNT-781..786.
info = {'slot_events': {
    'A': {'charge': 0, 'dryEnd': 240, 'drop': 900},
    'B': {'charge': 0, 'dryEnd': 245, 'drop': 630},
    'C': {'charge': 0, 'dryEnd': 240, 'drop': 630}},
    'shifts': {'A': 0, 'B': 0, 'C': 0},
    'offset_sec': 0, 'max_sec': 900,
    'ref_sec': 0, 'ref_label': 'CHARGE'}
marks = rb.compare_event_marks(info, ['A', 'B', 'C'], 'C')
res['marks'] = dict((slot, [
    (m['label']['text'], m['label']['visible'],
     m['line']['color'], m['line']['opacity'])
    for m in items]) for slot, items in marks.items())
# Grid extent follows stamped events (HUNT-784).
sd = [{'slot': 'A', 'number': 1, 'bean': 'x',
       'points': [(0, 200.0), (630, 415.0)],
       'rors': {}, 'events': {'charge': 0,
                              'drop': 900}}]
res['grid_max'] = rb.align_compare_slots(
    sd, 'charge')['max_sec']
# Sub-second non-charge stamp absent (HUNT-786).
d2 = {'events': {'charge': {'t': 0},
                 'dryEnd': {'t': 0.4}}}
res['subsec'] = rb._compare_events(d2)
# Scored span qualifier (HUNT-785): short plan.
plan = [(240.0, 300.0), (540.0, 390.0)]
r = rb.segment_analysis(doc, pts, rors, 'plan',
                        plan_points=plan)
res['plan_summary'] = r['summary']
RESULT = res
"""


def pure_checks():
    out = probe(PURE)
    check('HUNT-775 pure: x1 and x4 fit the line',
          out['x1'][0].startswith('x1 04:00-10:30:')
          and 'RMSE BT 0.0 F' in out['x1'][0]
          and out['x4'][0].startswith(
              'x4 04:00-10:30:')
          and out['x1'][1] > 20 and out['x1'][2] == 0,
          out['x1'])
    check('HUNT-777 pure: RoR fit scored on RoR, '
          'fitRor pairs, BT fit empty',
          out['ror'][0].startswith(
              'RoR x2 04:00-10:30: RMSE RoR 0.0')
          and out['ror'][1] == 0
          and out['ror'][2] > 20
          and out['ror'][3] < 0.01, out['ror'])
    check('HUNT-776 pure: TP reads stored turning '
          'point, junk and drop-side read absent',
          out['tp'] == 90.0 and out['tp0'] is None
          and out['tpdrop'] is None
          and out['tpbool'] is None
          and out['tpjunk'] is None
          and out['align_keys'][:3] == [
              'charge', 'tp', 'dryEnd'], out)
    check('HUNT-782/783 pure: coincident marks '
          'dedupe with combined label, focus '
          'owns color, unfocused faded',
          any(t == 'A/B/C DRY' for t, _v, _c, _o
              in out['marks']['C'])
          and not any(t == 'A DRY'
                      for t, _v, _c, _o
                      in out['marks']['A'])
          and all(o == 0.3 for _t, _v, _c, o
                  in out['marks']['A'])
          and all(o == 0.55 for _t, _v, _c, o
                  in out['marks']['C']), out['marks'])
    check('HUNT-784/786 pure: grid extent '
          'follows drop stamp, sub-second '
          'dryEnd absent, charge 0 real',
          out['grid_max'] == 900
          and out['subsec'].get('dryEnd') is None
          and out['subsec'].get('charge') == 0.0,
          out)
    check('HUNT-785 pure: short plan summary '
          'names scored span',
          ', scored 04:00-09:00' in
          out['plan_summary'], out['plan_summary'])
    check('HUNT-778 pure: session chain positions, '
          '5400 in, 5401 resets, junk ignored',
          out['rod'] == [1, 2, 3, 1, 2, None, None]
          and out['rod_text'] == [
              '2nd Roast of the Day',
              '1st Roast of the Day', '']
          and out['rod_iso'] == 2, out)


def live_checks():
    R83.recover()
    R83.curve_doc(8891, 'R98 Seg', 0)
    R83.curve_doc(8892, 'R98 Seg', 5)
    try:
        out = probe(FAKE + """
rb.stage_detail(8891)
s = mk()
c = s.view.custom
c.segMode = 'x2'
c.segStart = 'dry'
c.segFitStart = 'dry'
c.segMerge = 'std'
rb.segment_fit_select(s, 'ror')
ds = system.tag.readBlocking(
    ['[default]Roastery/DetailDS'])[0].value
cols = list(ds.columnNames)
fit_vals = [ds.getValueAt(r, 'fit')
            for r in range(ds.rowCount)]
ror_vals = [ds.getValueAt(r, 'fitRor')
            for r in range(ds.rowCount)]
res = {'summary': c.segSummary, 'cols': cols,
       'fit_nonnull': len([v for v in fit_vals
                           if v is not None]),
       'fitror_nonnull': len([v for v in ror_vals
                              if v is not None])}
rb.segment_fit_select(s, 'x4')
ds = system.tag.readBlocking(
    ['[default]Roastery/DetailDS'])[0].value
res['x4_summary'] = c.segSummary
res['x4_fitror_nonnull'] = len([
    ds.getValueAt(r, 'fitRor')
    for r in range(ds.rowCount)
    if ds.getValueAt(r, 'fitRor') is not None])
res['x4_fit_nonnull'] = len([
    ds.getValueAt(r, 'fit')
    for r in range(ds.rowCount)
    if ds.getValueAt(r, 'fit') is not None])
# Compare align TP through build_compare.
system.tag.writeBlocking(
    ['[default]Roastery/CurrentBatch/'
     'CompareAlignEvent'], ['tp'])
s2 = mk()
c2 = s2.view.custom
c2.cmpA = 8891
c2.cmpB = 8892
c2.cmpC = 0
for slot in ('A', 'B', 'C'):
    setattr(c2, 'cmpShow' + slot, True)
    setattr(c2, 'cmpOff' + slot, 0)
c2.cmpFocus = ''
c2.cmpShowMarks = False
rb.build_compare(s2)
res['tp_caption'] = c2.compareCaption
res['align_read'] = rb.compare_align_event()
# Backup carries toggles and tp choice.
settings = rc.backup_settings()
res['backup_toggles'] = [
    settings.get(t) for t in (
        'ShowGhostRor', 'ShowPhaseBands',
        'PlaybackAidFan', 'PlaybackAidHeat',
        'PlaybackAidDrop')]
res['backup_align'] = settings.get(
    'CompareAlignEvent')
RESULT = res
""")
        check('HUNT-777 live: RoR select writes '
              'fitRor only, x4 clears it back',
              out['summary'].startswith('RoR x2 ')
              and 'fitRor' in out['cols']
              and out['fit_nonnull'] == 0
              and out['fitror_nonnull'] > 5
              and out['x4_summary'].startswith('x4 ')
              and out['x4_fitror_nonnull'] == 0
              and out['x4_fit_nonnull'] > 5, out)
        check('HUNT-776 live: TP alignment captions '
              'and backup choice',
              out['align_read'] == 'tp'
              and 'TP' in out['tp_caption']
              and out['backup_align'] == 'tp', out)
        check('HUNT-779/780 live: toggles ride '
              'settings backup default on',
              out['backup_toggles'] == [True] * 5,
              out['backup_toggles'])
        # Display toggles omit ink in live curve.
        P.write_tags([
            ('[default]Roastery/ShowGhostRor', False),
            ('[default]Roastery/ShowPhaseBands',
             False)])
        time.sleep(0.4)
        out2 = probe(FAKE + """
rc.build_live_curve()
ds = system.tag.readBlocking(
    ['[default]Roastery/LiveCurveDS'])[0].value
res = {}
for col in ('bgRor', 'bandDry', 'bandMai'):
    res[col] = len([
        ds.getValueAt(r, col)
        for r in range(ds.rowCount)
        if ds.getValueAt(r, col) is not None])
res['aid'] = [rc.playback_aid_enabled(k)
              for k in ('Fan', 'Heat', 'Drop',
                        'Junk')]
RESULT = res
""")
        check('HUNT-779 live: toggles off draw no '
              'ghost RoR or bands',
              out2['bgRor'] == 0
              and out2['bandDry'] == 0
              and out2['bandMai'] == 0, out2)
        check('HUNT-780 live: aid kinds default on, '
              'junk kind on',
              out2['aid'] == [True] * 4, out2)
    finally:
        P.write_tags(
            [('[default]Roastery/' + t, True)
             for t in TOGGLES]
            + [('[default]Roastery/CurrentBatch/'
                'CompareAlignEvent', 'charge')])
        R83.recover()


def ui_detail(pw, width, theme):
    tag = '%d %s' % (width, theme.lower())
    R83.recover()
    R83.curve_doc(8891, 'R98 Seg', 0)
    probe(FAKE + "rb.stage_detail(8891)\nRESULT=1\n")
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/log/detail',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        seen = {}
        for label, needle in (('x4', 'x4 04:00'),
                              ('RoR', 'RoR x2')):
            btns = R81._buttons(pg)
            hit = [b for b in btns if b['t'] == label]
            seen[label] = len(hit)
            if hit:
                R83._click(pg, hit[0])
                pg.wait_for_timeout(2500)
            g = pg.evaluate(GEO_JS)
            seen[label + '_summary'] = needle in g['text']
            pg.screenshot(
                path=SHOTS + '/r98-detail-%s-%d-%s.png'
                % (label.lower(), width,
                   theme.lower()), full_page=True)
        btns = R81._buttons(pg)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-775/777 UI detail %s: x4 and RoR '
          'clicks summarize, fits width' % tag,
          seen.get('x4') == 2 and seen.get('RoR') == 1  # HUNT-845 degree row
          and seen.get('x4_summary')
          and seen.get('RoR_summary')
          and g['sw'] <= width + 1
          and not R81._overlaps(btns),
          (seen, g['sw']))
    offs = g['offs']
    check('HUNT-775/777 UI detail %s: button labels '
          'centered within 1px (%d buttons)'
          % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        live_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_detail(pw, 360, 'Dark')
            ui_detail(pw, 320, 'Light')
        R95.restore_lab()
        R95.restore_check()
        P.write_tags(
            [('[default]Roastery/' + t, True)
             for t in TOGGLES])
        check('HUNT-779/780 restore: toggles on',
              all(R81.tag('[default]Roastery/' + t)
                  is True for t in TOGGLES),
              [R81.tag('[default]Roastery/' + t)
               for t in TOGGLES])
    finally:
        R81.probe_teardown()
    print('R98 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
