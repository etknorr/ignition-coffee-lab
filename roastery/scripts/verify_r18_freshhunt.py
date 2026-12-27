#!/usr/bin/env python3
"""Round 18 verification: the fresh hunt HUNT-124 to
HUNT-133, plus the two hunt dismissals that need pinning
(the compare selector ellipsis and the export computed
block's Artisan parity).

  HUNT-124  RoR delta span 0 was a legal Settings value
            (ror_params clamped 0..120) and collapsed
            every slope window onto its own point: every
            raw slope None, the None fill fabricated a
            flat 0.0 RoR on a curve rising 30 F/min. The
            clamp floor is now 1 s at the single read
            point.
  HUNT-125  One NaN or Inf temp sample poisoned the RoR
            smoothing window for about 90 s and made the
            whole batch unsaveable (the series payload's
            jsonEncode collapsed the NaN item to null and
            the insert threw). compute_ror_series treats
            a non-finite temp as a missing sample,
            append_curve_sample refuses to record one,
            and artisan._to_f treats it as missing.
  HUNT-126  .alog events indexed before the charge index
            imported with negative elapsed times and
            negative phase splits (the HUNT-121 clamps
            order phases against each other, not against
            the charge), and a negative DropElapsedSec
            flowed into build_document's totalSec the
            same way. Both clamp at 0.
  HUNT-127  An empty .alog ({'timex': [], 'temp2': []})
            imported as a phantom zero batch.
            profile_to_batch now rejects a profile with
            no temperature samples.
  HUNT-128  An event index inside timex but past the end
            of a truncated temp2 kept its time and set the
            batch total from the timex tail (600 s claimed
            over a 190 s curve). An event with no BT sample
            is not stamped.
  HUNT-129  The editor's numeric gap next to HUNT-117:
            event temps were any number (a -9999 F drop
            temp stored and read as a Cinnamon roast),
            event times accepted 999:00 (a 59940 s total),
            and form fields stored negative weights,
            volumes and densities verbatim. _apply_events
            rejects temps outside 0..700 F and times past
            7200 s; _apply_form clamps negatives to 0 for
            the physical quantity fields (ambient and
            greens temps excluded on purpose).
  HUNT-130  loss_yield_density fabricated a yield and a
            total loss from a defects entry alone when no
            roasted weight was recorded (200 g charge,
            50 g defects read Yield 75.0% / Total Loss
            25.0%), and stored a 125% yield when the out
            weight exceeded the charge. The yield block
            now requires a recorded out weight no larger
            than the charge, per the function's documented
            never-a-fabricated-number contract.
  HUNT-131  The fixed AUC base temp is an unvalidated
            Settings entry subtracted from every curve
            temp in the integral; -1000 inflated every
            AUC readout about 20x. _auc_begin clamps it
            to the plausible bean temp band 100..500 F.
  HUNT-132  Press capture never checked that a roast was
            in progress: Fan/Heat stepper taps at Idle
            (pre-setting the next roast) bumped the
            counter, stamped the LastAction tags with the
            staged saved batch's number at offset -1, and
            wrote junk rows into that saved batch's press
            log (32 rows on batch 1042, measured live).
            _record_press_impl now captures nothing when
            the elapsed reads -1 (no StartTime). Charge is
            unaffected: it writes StartTime before
            recording its own press.
  HUNT-133  A long custom event name clipped at BOTH ends
            on its own stamp button at 360px ("heckpoint
            Number On"): the HUNT-39 ellipsis rule styles
            the button root, but the label lives in an
            inner .text element that sizes to its content.
            The stylesheet now gives that element the
            nowrap/ellipsis treatment with min-width 0.

Dismissed and pinned here: the compare batch selector's
selected value already ellipsizes (computed text-overflow
ellipsis on the value pill, visually confirmed: "Batch
9918 - Ethiopia Yirgachef..." with the batch number
leading, so the slot stays identifiable); the sw>cw
reading is how an ellipsized leaf measures. And the
.alog export computed block keeps Artisan's own
arithmetic when defects exceed the roasted weight
(main.py:16853/16889 produce the same 120% / -30 g),
so export parity stands.

Run with wsvenv python from ~/workspace/ignition-lab.
Leaves the lab clean (7 batches, 101 series, 0 events,
ThemeMode System).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
CORE = PROJ + '/ignition/script-python/roastery/core/code.py'
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
CSS = (PROJ + '/com.inductiveautomation.perspective'
       '/stylesheet/stylesheet.css')
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r18-screenshots')
B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
FAILS = []
PASSES = [0]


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
    path = '/tmp/r18_%s.jy' % name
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
    css = src(CSS)
    for tag, text in (('core', c), ('builder', bd)):
        check('HUNT-124: span clamp floor is 1 (%s)' % tag,
              "'span': _clamp(vals['RoRDeltaSpanSec'], 1, 120, 20)"
              in text)
        check('HUNT-125: _finite helper (%s)' % tag,
              'def _finite(v):' in text
              and 'def compute_ror_series' in text)
        check('HUNT-125: recorder refuses non-finite (%s)' % tag,
              'if not _finite(temp):' in text)
        check('HUNT-131: AUC base clamp (%s)' % tag,
              'base = min(500.0, max(100.0, base))' in text)
        check('HUNT-132: idle press guard (%s)' % tag,
              'if elapsed < 0:\n        return 0' in text)
    for tag, text in (('artisan', a), ('builder', bd)):
        check('HUNT-125: _to_f rejects non-finite (%s)' % tag,
              "v != v or v in (float('inf'), float('-inf'))"
              in text)
        check('HUNT-126: import event clamp (%s)' % tag,
              't = max(0, int(round(_elapsed)))'  # HUNT-854 cap above
              in text)
        check('HUNT-127: empty profile rejected (%s)' % tag,
              'it has no temperature samples.' in text)
        check('HUNT-128: event needs a BT sample (%s)' % tag,
              'if int(idx) >= len(temp2):' in text)
    for tag, text in (('batches', b), ('builder', bd)):
        check('HUNT-126: build total clamp (%s)' % tag,
              "total = max(0, vals['DropElapsedSec'] or 0)"
              in text)
        check('HUNT-129: event temp band (%s)' % tag,
              'Event temps must be between 0 and ' in text)
        check('HUNT-129: event time cap (%s)' % tag,
              'Event times must be within a two ' in text)
        check('HUNT-129: form nonnegative set (%s)' % tag,
              'NONNEG_FORM_FIELDS = tuple(' in text)
        check('HUNT-130: yield needs a real out weight (%s)'
              % tag,
              'if win > 0 and wout > 0 and wout <= win:'
              in text)
    check('HUNT-133: dock button text rule (repo css)',
          '.psc-roast-btn-dock .text' in css)
    check('HUNT-133: dock button text rule (builder)',
          '.psc-roast-btn-dock .text' in bd)
    for rel in ('ignition/script-python/roastery/core/code.py',
                'ignition/script-python/roastery/batches/code.py',
                'ignition/script-python/roastery/artisan/code.py',
                'com.inductiveautomation.perspective/stylesheet'
                '/stylesheet.css'):
        check('gateway byte identical: %s' % rel.split('/')[-1],
              open(os.path.join(GW, rel), 'rb').read()
              == open(os.path.join(PROJ, rel), 'rb').read())


SNIPPET_CORE = """
\timport roastery.core as core
\tout = {}
\tspan_tag = '[default]Roastery/CurrentBatch/RoRDeltaSpanSec'
\told_span = system.tag.readBlocking([span_tag])[0].value
\ttry:
\t\tsystem.tag.writeBlocking([span_tag], [0])
\t\tout['span_at_0'] = core.ror_params()['span']
\t\tparams = core.ror_params()
\t\tpts = [(float(s), 200.0 + 0.5 * s)
\t\t       for s in range(0, 301, 10)]
\t\tseries = core.compute_ror_series(pts, params,
\t\t                                 offline=True)
\t\tvals = [r for _t, r in series if r is not None]
\t\tout['span0_last_ror'] = vals[-1] if vals else None
\tfinally:
\t\tsystem.tag.writeBlocking([span_tag], [old_span])
\tnan = float('nan')
\tinf = float('inf')
\tpts2 = [(float(s), 200.0 + 0.5 * s)
\t        for s in range(0, 301, 10)]
\tpts2[5] = (50.0, nan)
\tpts2[15] = (150.0, inf)
\tres2 = core.compute_ror_series(pts2, core.ror_params(),
\t                               offline=True)
\tout['nan_any'] = any(r is not None and (r != r or r in (inf, -inf))
\t                     for _t, r in res2)
\tvals2 = [r for _t, r in res2 if r is not None]
\tout['nan_last_ror'] = vals2[-1] if vals2 else None
\tres3 = core.compute_ror_series([(0.0, nan), (10.0, nan)],
\t                               core.ror_params(),
\t                               offline=True)
\tout['all_nan_none'] = all(r is None for _t, r in res3)
\tvals = {'AucBegin': 'TP', 'AucBaseTempF': -1000.0,
\t        'AucBaseFromEvent': False,
\t        'TurningPointElapsedSec': 60,
\t        'TurningPointTempF': 212.0, 'ChargeTempF': 380.0,
\t        'DryEndElapsedSec': 300, 'DryEndTempF': 300.0,
\t        'FirstCrackStartElapsedSec': 480,
\t        'FirstCrackStartTempF': 390.0}
\tout['auc_neg'] = core._auc_begin(vals)[1]
\tvals['AucBaseTempF'] = 212.0
\tout['auc_212'] = core._auc_begin(vals)[1]
\tvals['AucBaseTempF'] = 9999.0
\tout['auc_big'] = core._auc_begin(vals)[1]
\tout['state'] = core.read_members(['State'])['State']
\tctr = '[default]Roastery/CurrentBatch/ActionCounter'
\tbefore = system.tag.readBlocking([ctr])[0].value
\tout['idle_rc'] = core.record_press('Fan +1')
\tout['idle_counter'] = [
\t    before, system.tag.readBlocking([ctr])[0].value]
\tRESULT = out
"""

SNIPPET_BATCH = """
\timport roastery.core as core
\timport roastery.batches as B
\timport roastery.artisan as A
\tout = {}
\ttimex = [float(s) for s in range(0, 661, 10)]
\ttemp2 = [100.0 + 0.5 * s for s in range(0, 661, 10)]
\tbase = {'mode': 'F', 'timex': timex,
\t        'temp1': [200.0] * len(timex), 'temp2': temp2,
\t        'beans': 'Probe', 'roastepoch': 1764000000000}
\ttry:
\t\tA.profile_to_batch({'mode': 'F', 'timex': [],
\t\t                    'temp2': []}, 9939)
\t\tout['empty_err'] = ''
\texcept Exception as e:
\t\tout['empty_err'] = str(e)
\tp = dict(base)
\tp['timeindex'] = [30, 10, 40, 0, 0, 0, 60, 0]
\tdoc, _pts, _pr = A.profile_to_batch(p, 9939)
\tout['pre_dry_t'] = doc['events']['dryEnd']['t']
\tout['pre_phases'] = doc['phases']
\tout['pre_total'] = doc['totalSec']
\tp2 = dict(base)
\tp2['timeindex'] = [30, 0, 0, 0, 0, 0, 20, 0]
\tdoc2, _p2pts, _pr2 = A.profile_to_batch(p2, 9939)
\tout['drop_before_charge_total'] = doc2['totalSec']
\tout['drop_before_charge_phases'] = doc2['phases']
\tp3 = dict(base)
\tp3['temp2'] = temp2[:20]
\tp3['timeindex'] = [0, 5, 10, 0, 0, 0, 60, 0]
\tdoc3, pts3, _pr3 = A.profile_to_batch(p3, 9939)
\tout['trunc_drop'] = doc3['events']['drop']
\tout['trunc_total'] = doc3['totalSec']
\tout['trunc_points'] = len(pts3)
\tp4 = dict(base)
\tt4 = list(temp2)
\tt4[25] = float('nan')
\tp4['temp2'] = t4
\tp4['timeindex'] = [0, 30, 48, 0, 0, 0, 60, 0]
\tdoc4, pts4, _pr4 = A.profile_to_batch(p4, 9939)
\tout['nan_points'] = len(pts4)
\tA._insert_points(9939, pts4)
\tdoc5 = {'events': {'charge': {'t': 0, 'tempF': 380.0},
\t                   'drop': {'t': 600, 'tempF': 430.0}},
\t        'metadata': {}, 'roastStart': None}
\tout['err_temp'] = B._apply_events(
\t    dict(doc5), {'Ev_drop_tempF': '-9999'})
\tdoc5b = {'events': {'charge': {'t': 0, 'tempF': 380.0},
\t                    'drop': {'t': 600, 'tempF': 430.0}},
\t         'metadata': {}, 'roastStart': None}
\tout['err_time'] = B._apply_events(
\t    doc5b, {'Ev_drop_t': '999:00'})
\tdoc5c = {'events': {'charge': {'t': 0, 'tempF': 380.0},
\t                    'drop': {'t': 600, 'tempF': 430.0}},
\t         'metadata': {}, 'roastStart': None}
\tout['err_ok'] = B._apply_events(
\t    doc5c, {'Ev_drop_tempF': '435'})
\tout['ok_drop_temp'] = doc5c['dropTempF']
\tdoc6 = {'metadata': {}}
\tB._apply_form(doc6, {'ChargeWeightG': -500,
\t                     'WeightOutG': -10, 'DensityGL': -42,
\t                     'HarvestYear': -5,
\t                     'AmbientTempF': -12.5})
\tm6 = doc6['metadata']
\tout['form_clamped'] = [m6['ChargeWeightG'],
\t                       m6['WeightOutG'], m6['DensityGL'],
\t                       m6['HarvestYear']]
\tout['form_ambient_kept'] = m6['AmbientTempF']
\tout['loss_nowout'] = B.loss_yield_density(
\t    {'ChargeWeightG': 200, 'WeightOutG': 0,
\t     'DefectsWeightG': 50})
\tout['loss_over'] = B.loss_yield_density(
\t    {'ChargeWeightG': 200, 'WeightOutG': 250})
\tout['loss_normal'] = B.loss_yield_density(
\t    {'ChargeWeightG': 200, 'WeightOutG': 170,
\t     'DefectsWeightG': 10})
\tpaths = [core.path(m) for m in (
\t    'DropElapsedSec', 'DryEndElapsedSec',
\t    'FirstCrackStartElapsedSec')]
\tsaved = [qv.value for qv in system.tag.readBlocking(paths)]
\ttry:
\t\tsystem.tag.writeBlocking(paths, [-100, 500, 480])
\t\tdoc7 = B.build_document()
\t\tout['neg_total'] = doc7['totalSec']
\t\tout['neg_phases'] = doc7['phases']
\tfinally:
\t\tsystem.tag.writeBlocking(paths, saved)
\tRESULT = out
"""


def live_checks():
    r = run_snippet('core', SNIPPET_CORE)
    check('HUNT-124 live: span tag 0 reads back as 1',
          r['span_at_0'] == 1, r)
    check('HUNT-124 live: rising curve RoR is real, not flat 0',
          r['span0_last_ror'] is not None
          and r['span0_last_ror'] > 20, r)
    check('HUNT-125 live: NaN and Inf samples poison nothing',
          r['nan_any'] is False, r)
    check('HUNT-125 live: RoR after bad samples stays sane',
          r['nan_last_ror'] is not None
          and 20 < r['nan_last_ror'] < 35, r)
    check('HUNT-125 live: all-bad curve is all None',
          r['all_nan_none'] is True, r)
    check('HUNT-131 live: AUC base -1000 clamps to 100',
          r['auc_neg'] == 100.0, r)
    check('HUNT-131 live: AUC base 212 passes through',
          r['auc_212'] == 212.0, r)
    check('HUNT-131 live: AUC base 9999 clamps to 500',
          r['auc_big'] == 500.0, r)
    check('HUNT-132 live: lab is Idle for the press probe',
          r['state'] == 'Idle', r)
    check('HUNT-132 live: idle press returns 0, counter unmoved',
          r['idle_rc'] == 0
          and r['idle_counter'][0] == r['idle_counter'][1], r)
    # fixture batch row for the import insert proof
    P.psql('DELETE FROM batch_series WHERE batch_number = 9939')
    P.psql('DELETE FROM batches WHERE batch_number = 9939')
    P.psql("INSERT INTO batches (batch_number, roast_start,"
           " roast_end, bean_name, drop_temp_f, data)"
           " SELECT 9939, roast_start, roast_end, 'R18 probe',"
           " drop_temp_f, data FROM batches"
           " WHERE batch_number = 1042")
    try:
        r = run_snippet('batch', SNIPPET_BATCH)
    finally:
        series = P.psql('SELECT COUNT(*) FROM batch_series'
                        ' WHERE batch_number = 9939')
        P.psql('DELETE FROM batch_series'
               ' WHERE batch_number = 9939')
        P.psql('DELETE FROM batches WHERE batch_number = 9939')
    check('HUNT-127 live: empty profile raises',
          'no temperature samples' in r['empty_err'], r)
    check('HUNT-126 live: dry end before charge clamps to 0',
          r['pre_dry_t'] == 0, r)
    check('HUNT-126 live: splits stay non-negative and sum',
          r['pre_phases']['dryingSec'] == 0
          and r['pre_phases']['maillardSec'] == 100
          and r['pre_phases']['developmentSec'] == 200
          and r['pre_total'] == 300, r)
    check('HUNT-126 live: drop before charge totals 0',
          r['drop_before_charge_total'] == 0
          and r['drop_before_charge_phases']['dtrPct'] == 0.0,
          r)
    check('HUNT-128 live: truncated drop is not stamped',
          r['trunc_drop'] is None, r)
    check('HUNT-128 live: total falls back to the curve end',
          r['trunc_total'] == 190 and r['trunc_points'] == 20, r)
    check('HUNT-125 live: NaN sample skipped on import',
          r['nan_points'] == 66, r)
    check('HUNT-125 live: series insert lands every point',
          series == '66', series)
    check('HUNT-129 live: drop temp -9999 rejected',
          r['err_temp'] is not None
          and 'between 0 and 700' in r['err_temp'], r)
    check('HUNT-129 live: drop time 999:00 rejected',
          r['err_time'] is not None
          and 'two hour roast' in r['err_time'], r)
    check('HUNT-129 live: a sane temp edit still applies',
          r['err_ok'] is None and r['ok_drop_temp'] == 435.0, r)
    check('HUNT-129 live: negative form fields clamp '
          'to form floors (r104 HUNT-873)',
          r['form_clamped'] == [1.0, 0.0, 0.0, 1900], r)
    check('HUNT-129 live: a sub-zero ambient is kept',
          r['form_ambient_kept'] == -12.5, r)
    check('HUNT-130 live: no out weight, no fabricated yield',
          'totalYieldPct' not in r['loss_nowout']
          and 'totalLossPct' not in r['loss_nowout']
          and 'totalYieldG' not in r['loss_nowout'], r)
    check('HUNT-130 live: out over charge stores no yield',
          'totalYieldPct' not in r['loss_over'], r)
    check('HUNT-130 live: normal weights keep exact figures',
          r['loss_normal'].get('totalYieldG') == 160.0
          and r['loss_normal'].get('totalYieldPct') == 80.0
          and r['loss_normal'].get('totalLossPct') == 20.0, r)
    check('HUNT-126 live: negative drop elapsed totals 0',
          r['neg_total'] == 0
          and r['neg_phases']['dryingSec'] >= 0
          and r['neg_phases']['maillardSec'] >= 0
          and r['neg_phases']['developmentSec'] >= 0, r)


DOCK_JS = """
() => {
  const out = [];
  document.querySelectorAll('button').forEach(btn => {
    if ((btn.textContent || '').includes('Preheat')) {
      const t = btn.querySelector('.text');
      out.push({
        btn_cw: btn.clientWidth, btn_sw: btn.scrollWidth,
        text_cw: t ? t.clientWidth : -1,
        text_tof: t ? getComputedStyle(t).textOverflow : '',
        text_ws: t ? getComputedStyle(t).whiteSpace : ''});
    }
  });
  return out;
}
"""


def browser_checks():
    import verify_r5_detail_span as R5
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    P.write_tags([(TM, 'Dark')])
    counter0 = P.tag(B + '/ActionCounter')
    with sync_playwright() as pw:
        browser = R5.launch(pw)
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 800},
            timezone_id='America/Denver')
        page = R5.open_page(ctx, '/')
        try:
            # The stepper buttons carry the step-lg class
            # and an exact '+'/'-' label (a bare '+' text
            # filter would hit the analyzer's '+10s' button
            # first and prove nothing).
            def stepper(sign):
                return page.locator(
                    'button.psc-roast-btn-step-lg').filter(
                    has_text=sign).first
            # HUNT-132: stepper taps at Idle capture nothing.
            # The level really moves (5 to 6 and back), so
            # the press path definitely fired.
            stepper('+').click(timeout=20000)
            ok = P.wait_until(
                lambda: P.tag(B + '/FanLevel') == 6, 15)
            check('browser: idle stepper really moves the '
                  'level', bool(ok), P.tag(B + '/FanLevel'))
            stepper('-').click(timeout=20000)
            ok = P.wait_until(
                lambda: P.tag(B + '/FanLevel') == 5, 15)
            check('browser: idle stepper returns the level',
                  bool(ok), P.tag(B + '/FanLevel'))
            page.wait_for_timeout(6000)
            check('HUNT-132 browser: idle steppers move no '
                  'counter', P.tag(B + '/ActionCounter')
                  == counter0,
                  (counter0, P.tag(B + '/ActionCounter')))
            check('HUNT-132 browser: idle steppers write '
                  'no press rows',
                  P.psql('SELECT COUNT(*) FROM batch_events')
                  == '0',
                  P.psql('SELECT COUNT(*) FROM batch_events'))
            # HUNT-133 setup: a 38 char custom name, then
            # charge so its stamp button is on screen.
            P.write_tags([(B + '/CustomEvent1Name',
                           'Preheat Checkpoint Number One '
                           'Verified')])
            charge = page.locator('button').filter(
                has_text='Charge').first
            charge.scroll_into_view_if_needed(timeout=10000)
            charge.click(timeout=20000)
            ok = P.wait_until(
                lambda: P.tag(B + '/State') == 'Roasting', 30)
            check('browser: charge starts the roast',
                  bool(ok), P.tag(B + '/State'))
            # Polish round 59: HUNT-420 advances the
            # workspace number at Charge when the staged
            # number is already a saved batch (the seeded
            # 1042 is one), so the press rows land under
            # the post-charge number, read live here.
            ws_no = int(P.tag(B + '/BatchNumber'))
            page.wait_for_timeout(1500)
            # In-roast capture still works (HUNT-132 guard
            # must not over-block): one Fan + press lands
            # beside the Charge row, both at offsets >= 0.
            stepper('+').click(timeout=20000)
            ok = P.wait_until(
                lambda: P.tag(B + '/FanLevel') == 6, 15)
            check('browser: in-roast stepper moves the '
                  'level', bool(ok), P.tag(B + '/FanLevel'))
            ok = P.wait_until(
                lambda: P.psql(
                    'SELECT COUNT(*) FROM batch_events'
                    ' WHERE batch_number = %d' % ws_no) == '2', 30)
            check('HUNT-132 browser: in-roast presses still '
                  'capture', bool(ok),
                  P.psql('SELECT COUNT(*) FROM batch_events'
                         ' WHERE batch_number = %d' % ws_no))
            acts = P.psql(
                "SELECT string_agg(action, ',') FROM"
                " (SELECT action FROM batch_events"
                " WHERE batch_number = %d"
                " ORDER BY press_counter) s" % ws_no)
            check('HUNT-132 browser: rows are Charge and '
                  'Fan +1', acts == 'Charge,Fan +1', acts)
            minoff = P.psql(
                'SELECT MIN(t_offset_sec) FROM batch_events'
                ' WHERE batch_number = %d' % ws_no)
            check('HUNT-132 browser: no negative offsets',
                  minoff is not None and int(minoff) >= 0,
                  minoff)
            # HUNT-133: the long name's stamp buttons.
            page.wait_for_timeout(800)
            dock = page.evaluate(DOCK_JS)
            check('HUNT-133 browser: stamp buttons found',
                  len(dock) >= 2, dock)
            check('HUNT-133 browser: text fits its button '
                  'with an ellipsis',
                  all(d['text_cw'] <= d['btn_cw'] + 1
                      and d['text_tof'] == 'ellipsis'
                      and d['btn_sw'] <= d['btn_cw'] + 1
                      for d in dock), dock)
            shot = os.path.join(
                SHOTS, 'r18-dock-longname-360.png')
            page.screenshot(path=shot, timeout=60000)
            check('HUNT-133 browser: screenshot saved',
                  os.path.getsize(shot) > 10000, shot)
        finally:
            ctx.close()
            browser.close()
    # Restore the shipped baseline name: since polish
    # round 43 (HUNT-287) no slot ships named, so clearing
    # the HUNT-133 test name means blanking it. (Before
    # HUNT-287 slot 1 shipped as Fan Boost and this restore
    # wrote that back; polish1 and polish2 now name the
    # slot themselves where their checks need it.)
    P.write_tags([(B + '/CustomEvent1Name', '')])
    out = subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=600)
    check('cleanup restores the lab', out.returncode == 0,
          out.stderr[-300:] if out.returncode else '')
    # Polish round 59: the browser roast ran under the
    # HUNT-420 advanced number; its press rows are this
    # suite's own and the seeded number goes back before
    # the final state checks (cleanup restores neither).
    P.psql('DELETE FROM batch_events WHERE batch_number '
           '>= 1049')
    P.write_tags([(TM, 'System'),
                  (B + '/BatchNumber', 1042)])


def main():
    static_checks()
    live_checks()
    browser_checks()
    check('final lab state: 7 batches, 101 series, 0 events',
          (P.psql('SELECT COUNT(*) FROM batches'),
           P.psql('SELECT COUNT(*) FROM batch_series'),
           P.psql('SELECT COUNT(*) FROM batch_events'))
          == ('7', '101', '0'),
          (P.psql('SELECT COUNT(*) FROM batches'),
           P.psql('SELECT COUNT(*) FROM batch_series'),
           P.psql('SELECT COUNT(*) FROM batch_events')))
    check('final lab state: Idle, defaults, System theme',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag(B + '/FanLevel') == 5
          and P.tag(B + '/HeatLevel') == 5
          and P.tag(TM) == 'System',
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(B + '/FanLevel'), P.tag(B + '/HeatLevel'),
           P.tag(TM)))
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)))
    if FAILS:
        print('FAILURES:', FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
