# -*- coding: utf-8 -*-
"""Polish round 48 fresh hunt suite.

Round 48 hunts the live roast path itself: the full
lifecycle under stress, press capture under burst
load, prompt collisions, the HUD and phase bar
through a whole roast, and the RoR math on jagged,
spiky and gappy feeds against Artisan. Nine fixes
and one dismissal:

HUNT-313: stamp_event and stamp_custom had no state
guard (the HUNT-27 family never covered them), so
stamps landed at Idle (elapsed -1), at Dropped (a
Dry End after Drop, with a real press row) and at
Complete (a fabricated FC Start at t=0 that Save
would persist). _stamp and stamp_custom now no-op
unless State is Roasting.

HUNT-314: re-stamping an already stamped event
silently overwrote the first stamp's time and temp
and wrote a second press row. _stamp now returns
the recorded value untouched when the event is
already stamped.

HUNT-315: charge() blocked only at Roasting, so a
replayed Charge press at Dropped or Cooling
silently abandoned the dropped roast (state back
to Roasting, Drop and Dry End stamps cleared,
orphan press rows the only trace). The guard is
now: any state but Idle and Complete refuses.

HUNT-316: a rapid stepper burst lost presses. The
transaction group runs every 250 ms reading LIVE
tags, so two presses inside one scan collapse into
a single row stamped with the later press's context
under the earlier press's counter, and the 16 slot
ring overwrote slots still inside the reconcile
grace, so reconcile never saw them: 24 presses in
under a second lost 6 rows outright and 5 more
carried stale context reconcile skipped because a
row existed. _record_press now flushes the entry a
press is about to evict from its ring slot before
overwriting it, and reconcile ensures EVERY slot
entry: insert when the counter has no row, rewrite
when the row's context disagrees with the slot
(new named query Events/UpdateByCounter; the count
goes 23 to 24). pressed_at is never rewritten.

HUNT-317: DISMISSED. Reconcile validated a slot
entry's types and ranges but never that its batch
exists, so a hand written slot naming batch 9999
could fabricate a batch_events row for a batch
that was never roasted, and this round first
shipped an existence gate (the workspace batch or
Batches/SelectById). The gate broke the reconcile
contract the round 29 and 36 suites' fixtures
stand on: they stage entries for a scratch batch
(9940) and expect recovery as written, because
the ring is the library's own internal state and
only record_press writes it in the app. A forged
slot needs tag write access to the gateway,
which carries far larger levers than one press
row. The gate was removed in this round; the
suite asserts the recovery contract instead (a
staged entry for a scratch batch lands).

HUNT-318: the playback prompt and the auto
suggestion share the prompt strip (playback wins
the strip), and a suggestion raised while a
playback prompt owned the strip was never
presented, yet its one shot latch was already
consumed, so the crossing was silently swallowed
for the whole roast (and the shared Dismiss then
cleared both). The latch is now consumed only
when the suggestion is actually presented (no
playback prompt active); raised behind one, it
survives, and after the Dismiss the next sample
raises the suggestion again, visibly. (An earlier
round 48 design deferred the evaluators behind
each other instead; the tier 2 suite's long
standing flow, which waits for the suggestion
while a ghost prompt may be showing, proved that
contract wrong, and the latch rule fixes the
harm without it.)

HUNT-319: the live phase bar's segment shares were
rounded independently (33/33/33 summed to 99,
29/43/29 to 101) and disagreed with the stats
line's shares_100 on the same page. The library
now publishes PhaseDrySharePct, PhaseMaiSharePct
and PhaseDevSharePct from the one _phase_splits
computation behind the stats line, and the bar's
detail labels read the published tags, falling
back to the raw share until the first publish.
The shares reset with the stats line.

HUNT-320: the offline RoR blanking blanked the
first min(10, len(points)) samples, which for a
series of 10 or fewer samples is every sample: a
short roast (an Artisan import, a quick test
roast) saved with no RoR at all while the live
path read the true rate. Artisan's rule keeps the
final sample (RoR_start = min(charge + 10,
len - 1)); the cap is now min(10, len - 1), and
the no-slope early return hands back the input
points instead of the truncated list.

HUNT-321: a feed gap corrupted RoR for about 28 s
after the feed resumed (a sag to 12.4 and a spike
to 35.2 on a true 20.0 line) because the decay
smoothing is sample count based: across a 60 s
hole the window mixed pre and post gap samples at
the wrong density. Artisan resamples onto a
regular grid first (fill_gaps); _fill_gaps now
interpolates any gap wider than 2.5x the median
interval at the median interval before smoothing,
in the one series function the live tag and the
offline paths share.

HUNT-322: DISMISSED. A spike on the FINAL sample
passes the median filter's clamped edge (the
repeated endpoint is its own median), so the
stored RoR at Drop read 38.0 on a true 20.0
curve. Reflecting the window at the edges was
built and measured in this round and rejected:
it bends every ramp at the tail (the filtered
endpoint drops a full sample step; the stored
tail read 20.8 delta and 13.3 SG against the
true 20.0, the round 25 suite's HUNT-184 checks),
a harm on every curve, where the final sample
spike is one point on a rare glitch, and
Artisan's own medfilt (util.py) clamps the same
way, so the edge case is inherent to the
algorithm Roastery mirrors. The clamp stays;
this suite asserts the ramp tail stays exact.

HUNT-323: DISMISSED. Hunter B measured the chart
canvas at 286 px at both 360 and 320 viewports and
suspected the plot stops growing below 360. It is
the round 32 design: below 360 the stylesheet
narrows the content padding 20 to 8 and the card
padding 16 to 8, so the card content lands at
286 px at both widths by construction (the
precision fit tables depend on it). This suite
records the canvas at 390 (about 316) as the
evidence the plot does grow with the viewport.

Also covered: hunter B's untested serial chain
(schedule a roast, run it live, save with the
stock deduction, the .alog, CSV and HTML exports
of the session batch in agreement, Roast Again),
builder sync, the button rule, and the clean
final state.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r5_detail_span as R5  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
BATCHES = (PROJ + '/ignition/script-python/roastery/batches'
           '/code.py')
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery/artisan'
           '/code.py')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
SETUP = REPO + '/roastery/scripts/setup_roastery_v4_tags.py'
VALIDATOR = REPO + '/roastery/scripts/validate_roastery_artisan.py'
DELCASCADE = (REPO + '/roastery/scripts/'
              'verify_roastery_deletecascade.py')
GW = ('/home/hatch/workspace/ignition-lab/gateway-2027-maker'
      '/data/projects/Roastery')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r48-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
CALC = '[default]Roastery/Calculator'
STOCKED = '[default]Roastery/StockEditor'
BLENDED = '[default]Roastery/BlendEditor'
SCHEDED = '[default]Roastery/ScheduleEditor'
SEL = '[default]Roastery/SelectedBatchNumber'
SLOTS = '[default]Roastery/PressSlots/Slot%02d'


def check(name, cond, detail=''):
    PASSES[0] += 1 if cond else 0
    print(('PASS' if cond else 'FAIL'), '|', name,
          ('| ' + str(detail)[:220]) if (detail and not cond)
          else '', flush=True)
    if not cond:
        FAILS.append(name)


def src(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def _jy(body):
    lines = body.strip('\n').splitlines()
    base = min((len(ln) - len(ln.lstrip(' '))
                for ln in lines if ln.strip()), default=0)
    out = []
    for ln in lines:
        n = max(0, len(ln) - len(ln.lstrip(' ')) - base)
        out.append('\t' * (1 + n // 4) + ln.lstrip(' '))
    return '\n'.join(out) + '\n'


def run_snippet(name, body):
    path = '/tmp/r48_%s.jy' % name
    with open(path, 'w', encoding='utf-8') as f:
        f.write(_jy(body))
    out = subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'scratch_run.py'), path],
        capture_output=True, text=True, timeout=300)
    lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError('snippet %s produced no output: %s'
                           % (name, out.stderr[-400:]))
    return json.loads(lines[-1])


def unstage_fixtures():
    P.psql('DELETE FROM batch_events WHERE batch_number '
           '>= 1049')
    P.psql('DELETE FROM batch_series WHERE batch_number '
           '>= 1049')
    P.psql('DELETE FROM batches WHERE batch_number >= 1049')
    P.psql('TRUNCATE bean_stock')
    P.psql('TRUNCATE blend_recipes')
    P.psql('TRUNCATE roast_schedule')


def run_cleanup():
    subprocess.run(
        [os.path.join(LAB, 'wsvenv/bin/python'),
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=300)
    P.write_tags([(B + '/BeanName', 'Ethiopia Guji'),
                  (B + '/ChargeWeightG', 200.0),
                  (CALC + '/BlendTotalG', 200.0),
                  (CALC + '/BlendPct1', 50.0),
                  (CALC + '/BlendPct2', 50.0),
                  (CALC + '/BlendPct3', 0.0),
                  (CALC + '/BlendName1', ''),
                  (CALC + '/BlendName2', ''),
                  (CALC + '/BlendName3', ''),
                  (BLENDED + '/Name', ''),
                  (STOCKED + '/Name', ''),
                  (STOCKED + '/Grams', 0.0),
                  (SCHEDED + '/Bean', ''),
                  (SCHEDED + '/TargetG', 0.0),
                  (SCHEDED + '/Note', ''),
                  (B + '/HarvestYear', 2025),
                  (B + '/RoasterHeating', 0),
                  (SEL, 1042),
                  # Polish round 59: the live sections below
                  # query press rows for batch 1042 by number,
                  # so the workspace number is pinned here
                  # (cleanup_workspace.py never restored it,
                  # and HUNT-420 makes a drifted number stick).
                  (B + '/BatchNumber', 1042),
                  (B + '/TargetPlanJson', ''),
                  (B + '/TargetChargeTempF', 200),
                  (B + '/TargetDryEndSec', 240),
                  (B + '/TargetDryEndTempF', 300),
                  (B + '/TargetFcSec', 510),
                  (B + '/TargetFcTempF', 385),
                  (B + '/TargetDropSec', 630),
                  (B + '/TargetDropTempF', 415)])
    run_snippet('ghostclear',
                "    from roastery import core\n"
                "    core.clear_background()\n"
                "    RESULT = 'cleared'\n")
    time.sleep(2)


def _builder_literal(name):
    import ast
    tree = ast.parse(src(BUILDER))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return ast.literal_eval(node.value)
    return None


def static_checks():
    b = src(BATCHES)
    c = src(CORE)
    a = src(ARTISAN)
    for label, rel, text in (
            ('batches', 'ignition/script-python/roastery'
             '/batches/code.py', b),
            ('core', 'ignition/script-python/roastery/core'
             '/code.py', c),
            ('artisan', 'ignition/script-python/roastery'
             '/artisan/code.py', a)):
        check('gateway copy identical to the repo (%s)'
              % label, src(os.path.join(GW, rel)) == text)
    check('builder sync: CORE_CODE, BATCHES_CODE and '
          'ARTISAN_CODE',
          _builder_literal('BATCHES_CODE') == b
          and _builder_literal('CORE_CODE') == c
          and _builder_literal('ARTISAN_CODE') == a)
    check('HUNT-313/314 shape: the stamp guards live in '
          '_stamp and stamp_custom',
          'HUNT-313' in c and 'HUNT-314' in c
          and "vals['State'] != 'Roasting'" in c)
    check('HUNT-315 shape: charge refuses outside Idle '
          'and Complete',
          'HUNT-315' in c
          and "not in ('Idle'," in c
          and "'Complete')" in c)
    check('HUNT-316 shape: the eviction flush and '
          'the row ensure; HUNT-317 dismissed, no '
          'batch existence gate',
          'def _press_flush_evicted' in c
          and 'def _press_ensure_row' in c
          and 'def _press_batch_known' not in c
          and 'NQ_EVENTS_UPDATE_BY_COUNTER' in c)
    check('HUNT-318 shape: a suggestion raised '
          'behind a playback prompt keeps its latch',
          'HUNT-318' in c
          and "pairs.append(('_DrySuggested', True))" in c
          and "pairs.append(('_FcSuggested', True))" in c)
    check('HUNT-319 shape: the shares publish from the '
          'one _phase_splits computation',
          'def _phase_splits' in c
          and 'def phase_share_pcts' in c
          and 'PhaseDrySharePct' in c)
    check('HUNT-320/321 shape: the gap fill and the '
          'Artisan blanking cap; HUNT-322 dismissed, '
          'the median clamp (HUNT-184) stays',
          'def _fill_gaps' in c
          and 'min(10, len(ts) - 1)' in c
          and 'window = [values[min(n - 1, max(0, j))]'
          in c and 'HUNT-322' in c)
    nq_rel = ('ignition/named-query/Roastery/Events/'
              'UpdateByCounter')
    check('named query 24: Events/UpdateByCounter in '
          'the repo and on the gateway, identical',
          src(os.path.join(PROJ, nq_rel, 'query.sql'))
          == src(os.path.join(GW, nq_rel, 'query.sql'))
          and os.path.exists(os.path.join(
              PROJ, nq_rel, 'resource.json')))
    check('named query count 24 kept in the validator '
          'and the delete cascade suite',
          "named_queries']) == 24" in src(VALIDATOR)
          and 'Events/UpdateByCounter' in src(DELCASCADE))
    view = src(PROJ + '/com.inductiveautomation.'
               'perspective/views/Views/PhasesBar/view.json')
    check('HUNT-319 shape: the bar detail labels read '
          'the published share tags',
          'PhaseDrySharePct' in view
          and 'PhaseMaiSharePct' in view
          and 'PhaseDevSharePct' in view)
    check('gateway PhasesBar identical to the repo',
          src(os.path.join(
              GW, 'com.inductiveautomation.perspective',
              'views/Views/PhasesBar/view.json')) == view)
    setup = src(SETUP)
    check('the share tags are RoastBatch UDT members',
          all(n in setup for n in ('PhaseDrySharePct',
                                   'PhaseMaiSharePct',
                                   'PhaseDevSharePct')))


def button_rule_checks():
    """Eric's standing rule (2026-11-25): all clickable
    controls must be native Ignition button components
    (ia.input.button), never labels or other display
    components with DOM event handlers faking a button.
    Scans every view in the project."""
    import glob
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    buttons = [0]
    handlers = [0]
    bad = []

    def walk(node, view):
        if isinstance(node, dict):
            t = node.get('type')
            if t:
                if t == 'ia.input.button':
                    buttons[0] += 1
                dom = (node.get('events') or {}).get('dom')
                if dom:
                    handlers[0] += len(dom)
                    if t != 'ia.input.button':
                        bad.append('%s:%s (%s: %s)' % (
                            view,
                            (node.get('meta') or {}
                             ).get('name', '?'), t,
                            ','.join(sorted(dom.keys()))))
            for v in node.values():
                walk(v, view)
        elif isinstance(node, list):
            for v in node:
                walk(v, view)

    for f in files:
        walk(json.loads(src(f)), os.path.basename(
            os.path.dirname(f)))
    check('button rule: no DOM handlers on non-button '
          'components (%d views, %d handlers)'
          % (len(files), handlers[0]), not bad, bad[:5])
    check('button rule: native buttons in use',
          buttons[0] >= 60, buttons[0])


SNIPPET_GUARDS = """
    import time
    from roastery import core
    CB = '[default]Roastery/CurrentBatch'
    r = system.tag.readBlocking
    w = system.tag.writeBlocking
    def m(name):
        return r([CB + '/' + name])[0].value
    out = {}
    out['state0'] = m('State')
    w([CB + '/CustomEvent1Name', CB + '/CustomEvent1Kind'],
      ['ProbeR48', ''])
    core.stamp_event('DryEnd', 'Dry End')
    out['idle_custom'] = core.stamp_custom(1)
    out['idle_dry'] = m('DryEndElapsedSec')
    out['idle_ce1'] = m('CustomEvent1ElapsedSec')
    w([CB + '/CustomEvent1Name', CB + '/CustomEvent1Kind'],
      ['', ''])
    core.charge()
    out['state1'] = m('State')
    time.sleep(2)
    core.stamp_event('DryEnd', 'Dry End')
    out['dry_first'] = m('DryEndElapsedSec')
    time.sleep(2)
    core.stamp_event('DryEnd', 'Dry End')
    out['dry_second'] = m('DryEndElapsedSec')
    core.drop()
    out['state2'] = m('State')
    out['drop_tag'] = m('DropElapsedSec')
    core.stamp_event('FirstCrackStart', 'FC Start')
    out['fc_tag'] = m('FirstCrackStartElapsedSec')
    out['counter_before'] = m('ActionCounter')
    core.charge()
    out['state3'] = m('State')
    out['drop_after_charge'] = m('DropElapsedSec')
    out['dry_after_charge'] = m('DryEndElapsedSec')
    out['counter_after'] = m('ActionCounter')
    core.finish()
    out['state4'] = m('State')
    core.stamp_event('FirstCrackStart', 'FC Start')
    out['fc_tag2'] = m('FirstCrackStartElapsedSec')
    RESULT = out
"""

SNIPPET_BURST = """
    from roastery import core
    CB = '[default]Roastery/CurrentBatch'
    r = system.tag.readBlocking
    def m(name):
        return r([CB + '/' + name])[0].value
    out = {}
    core.charge()
    out['base'] = m('ActionCounter')
    for i in range(24):
        core.stepper('FanLevel', 1 if i % 2 == 0 else -1,
                     'Fan')
    out['after'] = m('ActionCounter')
    out['fan'] = m('FanLevel')
    RESULT = out
"""

SNIPPET_RECONCILE = """
    from roastery import core
    core.reconcile_press_pending(0)
    RESULT = 'done'
"""

SNIPPET_PROMPTS = """
    from roastery import core
    CB = '[default]Roastery/CurrentBatch'
    r = system.tag.readBlocking
    w = system.tag.writeBlocking
    def m(name):
        return r([CB + '/' + name])[0].value
    out = {}
    core.charge()
    w(['[default]Roastery/BackgroundEventsJson'],
      ['[{"t": 10, "kind": "Heat", "level": 3}]'])
    w([CB + '/PlaybackEnabled',
       CB + '/_PlaybackFiredJson',
       CB + '/TurningPointElapsedSec',
       CB + '/TargetDryEndTempF',
       CB + '/TargetFCTempF',
       CB + '/SuggestDryEndEnabled',
       CB + '/SuggestFcEnabled',
       CB + '/_DrySuggested',
       CB + '/_FcSuggested'],
      [True, '[]', 5, 300, 300, True, True,
       False, False])
    core.evaluate_playback(350.0, 100)
    out['pb1'] = m('PlaybackActive')
    out['pb_text'] = m('PlaybackText')
    core.evaluate_suggestions(350.0, 100)
    out['sug_behind_pb'] = m('SuggestionActive')
    out['dry_latch'] = m('_DrySuggested')
    core.dismiss_prompt()
    out['after_dismiss'] = [m('PlaybackActive'),
                            m('SuggestionActive')]
    core.evaluate_suggestions(350.0, 100)
    out['sug_presented'] = m('SuggestionActive')
    out['dry_latch2'] = m('_DrySuggested')
    out['sug_kind'] = m('SuggestionKind')
    core.dismiss_prompt()
    core.evaluate_suggestions(350.0, 100)
    out['sug_latched'] = m('SuggestionActive')
    core.evaluate_suggestions(350.0, 100)
    out['fc_kind'] = m('SuggestionKind')
    out['fc_active'] = m('SuggestionActive')
    w([CB + '/_PlaybackFiredJson'], ['[]'])
    core.evaluate_playback(350.0, 100)
    out['pb_behind_sug'] = m('PlaybackActive')
    core.dismiss_prompt()
    w([CB + '/PlaybackEnabled'], [True])
    RESULT = out
"""

SNIPPET_ROR = """
    from roastery import core
    p = core.ror_params()
    out = {}
    sparse = [(float(t) * 30.0, 200.0 + 20.0 * t)
              for t in range(9)]
    res = core.compute_ror_series(sparse, p, offline=True)
    out['sparse_nonnull'] = len(
        [1 for _t, r in res if r is not None])
    out['sparse_last'] = res[-1][1]
    pts = [(float(t), 200.0 + 20.0 * t / 60.0)
           for t in range(0, 101)]
    pts += [(float(t), 200.0 + 20.0 * t / 60.0)
            for t in range(161, 261)]
    g = dict(core.compute_ror_series(pts, p,
                                     offline=True))
    out['gap_161'] = g.get(161.0)
    out['gap_182'] = g.get(182.0)
    out['gap_200'] = g.get(200.0)
    dense = [(float(t), 200.0 + 20.0 * t / 60.0)
             for t in range(0, 301)]
    d = core.compute_ror_series(dense, p, offline=True)
    out['ramp_last'] = d[-1][1]
    out['ramp_prev'] = d[-2][1]
    live = core.compute_ror_series(pts, p,
                                   offline=False)
    lv = [r for _t, r in live if r is not None]
    out['live_gap_last'] = lv[-1] if lv else None
    RESULT = out
"""

SNIPPET_CHAIN = """
    import time
    from roastery import core, batches
    class C(object):
        pass
    def fake_self(v=0):
        s = C()
        s.view = C()
        s.view.custom = C()
        s.view.custom.selBatchNumber = v
        return s
    w = system.tag.writeBlocking
    r = system.tag.readBlocking
    ED = '[default]Roastery/ScheduleEditor'
    SE = '[default]Roastery/StockEditor'
    CB = '[default]Roastery/CurrentBatch'
    out = {}
    s = fake_self()
    w([SE + '/Name', SE + '/Grams'],
      ['Chain Bean', 1000.0])
    batches.stock_editor_set(s)
    w([ED + '/Bean', ED + '/TargetG', ED + '/Note'],
      ['Chain Bean', 150.0, 'r48 chain'])
    batches.schedule_editor_add(s)
    row = batches.schedule_rows()[0]
    s.view.custom.schedSelId = row['id']
    batches.schedule_roast(s)
    vals = r([CB + '/BatchNumber', CB + '/BeanName',
              CB + '/ChargeWeightG'])
    out['ws'] = unicode([q.value for q in vals])
    n = int(vals[0].value)
    out['batch'] = n
    core.charge()
    time.sleep(2)
    core.stamp_event('DryEnd', 'Dry End')
    time.sleep(1)
    core.stamp_event('FirstCrackStart', 'FC Start')
    time.sleep(1)
    core.drop()
    core.finish()
    out['save_ret'] = batches.save_current_batch(s)
    srows = [x for x in batches.stock_rows()
             if x['bean'] == 'Chain Bean']
    out['stock_after'] = srows[0]['grams']
    RESULT = out
"""

SNIPPET_CHAIN2 = """
    from roastery import batches, artisan
    class C(object):
        pass
    def fake_self(v=0):
        s = C()
        s.view = C()
        s.view.custom = C()
        s.view.custom.selBatchNumber = v
        return s
    r = system.tag.readBlocking
    CB = '[default]Roastery/CurrentBatch'
    out = {}
    n = int(r([CB + '/BatchNumber'])[0].value)
    out['batch'] = n
    alog = artisan.build_alog_text(n)[1]
    out['alog_has_bean'] = 'Chain Bean' in alog
    csv = batches.build_csv_text(n)[1]
    out['csv_has_bean'] = 'Chain Bean' in csv
    html = batches.build_summary_html(n)[1]
    out['html_has_bean'] = 'Chain Bean' in html
    batches.roast_again(fake_self(n))
    vals = r([CB + '/BatchNumber', CB + '/BeanName',
              CB + '/ChargeWeightG'])
    out['again_ws'] = unicode([q.value for q in vals])
    out['again_bg'] = r(
        ['[default]Roastery/BackgroundLabel'])[0].value
    RESULT = out
"""


def live_checks():
    unstage_fixtures()
    run_cleanup()
    g = run_snippet('guards', SNIPPET_GUARDS)
    # Polish round 59: HUNT-420 advances the workspace
    # number at Charge when the staged number is already
    # a saved batch (the seeded 1042 is one), so this
    # section's press rows land under the post-charge
    # number, read live here and before the burst query.
    ws_no = int(P.tag(B + '/BatchNumber'))
    check('HUNT-313: stamps at Idle are no-ops',
          g['state0'] == 'Idle'
          and g['idle_custom'] is False
          and g['idle_dry'] == -1 and g['idle_ce1'] == -1,
          g)
    check('HUNT-314: a re-stamp keeps the first stamp '
          'and writes no second row',
          g['state1'] == 'Roasting' and g['dry_first'] >= 0
          and g['dry_second'] == g['dry_first'], g)
    dry_rows = (P.psql(
        "SELECT count(*) FROM batch_events WHERE "
        "batch_number=%d AND action='Dry End'" % ws_no)
        or '').strip()
    check('HUNT-314: exactly one Dry End press row',
          dry_rows == '1', dry_rows)
    check('HUNT-313: a stamp at Dropped is a no-op',
          g['state2'] == 'Dropped'
          and g['fc_tag'] == -1, g)
    check('HUNT-315: Charge at Dropped refuses and the '
          'dropped roast is untouched',
          g['state3'] == 'Dropped'
          and g['drop_after_charge'] == g['drop_tag']
          and g['dry_after_charge'] == g['dry_first']
          and g['counter_after'] == g['counter_before'],
          g)
    check('HUNT-313: a stamp at Complete is a no-op',
          g['state4'] == 'Complete'
          and g['fc_tag2'] == -1, g)
    run_cleanup()

    b = run_snippet('burst', SNIPPET_BURST)
    base = b['base']
    check('burst setup: 24 stepper presses moved the '
          'counter by 24 past the post-charge base and '
          'the fan is back at 5',
          b['after'] == base + 24 and b['fan'] == 5, b)
    time.sleep(14)
    run_snippet('collect', SNIPPET_RECONCILE)
    ws_no = int(P.tag(B + '/BatchNumber'))
    raw_rows = (P.psql(
        "SELECT press_counter, fan_level, heat_level "
        "FROM batch_events WHERE batch_number=%d "
        "AND action LIKE 'Fan %%' "
        "ORDER BY press_counter" % ws_no) or '').strip()
    fan_rows = [[int(x) for x in line.split('|')]
                for line in raw_rows.splitlines()
                if line.strip()]
    counters = [row[0] for row in fan_rows]
    expect = list(range(base + 1, base + 25))
    check('HUNT-316: all 24 burst presses have a row',
          counters == expect,
          (len(fan_rows), counters[:5], counters[-3:]))
    levels_ok = len(fan_rows) == 24 and all(
        row[1] == (6 if i % 2 == 0 else 5)
        and row[2] == 5
        for i, row in enumerate(fan_rows))
    check('HUNT-316: every burst row carries its own '
          'press context (alternating fan, heat 5)',
          levels_ok, fan_rows[:4])
    slots = {}
    for i in range(16):
        raw = P.tag(SLOTS % i)
        if raw:
            e = json.loads(raw)
            slots[int(e['c'])] = [int(e['f']),
                                  int(e['h'])]
    slot_ok = all(
        [row[1], row[2]] == slots[row[0]]
        for row in fan_rows if row[0] in slots)
    check('HUNT-316: rows still in the ring match '
          'their slot entries exactly',
          slot_ok and len(slots) == 16,
          (len(slots),))
    import time as _time
    fixture = json.dumps(
        {'c': 999999002, 'b': 9940, 'a': 'Fan +1',
         't': 100, 'bt': 300.0, 'ror': 20.0, 'f': 6,
         'h': 5,
         'at': int(_time.time() * 1000) - 10000})
    P.write_tags([(SLOTS % 0, fixture)])
    run_snippet('forge',
                "    from roastery import core\n"
                "    core.reconcile_press_pending(0)\n"
                "    RESULT = 'done'\n")
    n9940 = (P.psql(
        'SELECT count(*) FROM batch_events WHERE '
        'batch_number=9940') or '').strip()
    check('HUNT-317 dismissed: reconcile recovers a '
          'staged entry for a scratch batch as '
          'written (the round 29 and 36 contract)',
          n9940 == '1', n9940)
    P.psql('DELETE FROM batch_events WHERE '
           'batch_number=9940')
    P.write_tags([(SLOTS % 0, '')])
    run_cleanup()

    pr = run_snippet('prompts', SNIPPET_PROMPTS)
    check('HUNT-318: the playback prompt fires first',
          pr['pb1'] is True
          and 'Heat 3' in (pr['pb_text'] or ''), pr)
    check('HUNT-318: the suggestion raised behind '
          'the playback prompt keeps its one shot '
          'latch',
          pr['sug_behind_pb'] is True
          and pr['dry_latch'] is False, pr)
    # HUNT-670 (round 88): dismiss clears only
    # playback; the suggestion stands presented
    # and consumes its latch at presentation.
    check('HUNT-318: after the shared Dismiss the '
          'suggestion presents again and consumes '
          'its latch',
          pr['after_dismiss'] == [False, True]
          and pr['sug_presented'] is True
          and pr['dry_latch2'] is True
          and pr['sug_kind'] == 'DryEnd', pr)
    check('HUNT-318: the consumed latch holds (the '
          'next presentation is FC, not Dry again), '
          'and playback still fires while a '
          'suggestion is showing (the strip '
          'preempts, nothing is deferred)',
          pr['fc_active'] is True
          and pr['fc_kind'] == 'FCStart'
          and pr['pb_behind_sug'] is True, pr)
    run_cleanup()

    rr = run_snippet('ror', SNIPPET_ROR)
    check('HUNT-320: a 9 sample series keeps RoR '
          'values and the final sample reads the true '
          'rate',
          rr['sparse_nonnull'] >= 1
          and rr['sparse_last'] is not None
          and abs(rr['sparse_last'] - 40.0) <= 2.0, rr)
    check('HUNT-321: a 60 s gap no longer sags or '
          'spikes the RoR after the feed resumes',
          all(rr[k] is not None
              and abs(rr[k] - 20.0) <= 0.6
              for k in ('gap_161', 'gap_182', 'gap_200')),
          rr)
    check('HUNT-321: the live path reads the same '
          'post gap rate',
          rr['live_gap_last'] is not None
          and abs(rr['live_gap_last'] - 20.0) <= 0.6,
          rr)
    check('HUNT-322 dismissed: with Smooth Spikes '
          'on, the clamped median filter keeps a '
          'dense ramp exact through the final '
          'sample (the HUNT-184 property)',
          rr['ramp_last'] is not None
          and abs(rr['ramp_last'] - 20.0) <= 0.3
          and rr['ramp_prev'] is not None
          and abs(rr['ramp_prev'] - 20.0) <= 0.3, rr)
    run_cleanup()

    ch = run_snippet('chain', SNIPPET_CHAIN)
    ch2 = run_snippet('chain2', SNIPPET_CHAIN2)
    ch.update(ch2)
    check('chain: the schedule stages the bean and '
          'weight on the next untaken number',
          "'Chain Bean'" in ch['ws']
          and '150' in ch['ws'], ch)
    saved = (P.psql(
        'SELECT count(*) FROM batches WHERE '
        'batch_number=%d' % ch['batch']) or '').strip()
    check('chain: the live roast saved and the stock '
          'deducted exactly once (1000 to 850)',
          saved == '1' and ch['stock_after'] == 850.0,
          (saved, ch))
    check('chain: the .alog, CSV and HTML exports of '
          'the session batch agree on the bean',
          ch['alog_has_bean'] and ch['csv_has_bean']
          and ch['html_has_bean'], ch)
    check('chain: Roast Again restages the bean on a '
          'fresh number with the ghost staged',
          "'Chain Bean'" in ch['again_ws']
          and str(ch['batch']) not in ch['again_ws']
          and bool(ch['again_bg']), ch)
    unstage_fixtures()
    run_cleanup()


_BAR_JS = r"""
() => {
  const out = [];
  const walk = document.createTreeWalker(
    document.body, NodeFilter.SHOW_FILTER_TEXT);
  let n;
  while (n = walk.nextNode()) {
    const t = (n.textContent || '').trim();
    if (/^\d{2}:\d{2} \u00B7 \d+%$/.test(t)
        && n.parentElement
        && n.parentElement.tagName === 'SPAN')
      out.push(t);
  }
  const canvases = Array.from(
    document.querySelectorAll('canvas')).map(
    c => Math.round(c.getBoundingClientRect().width));
  return {details: out.slice(0, 3),
          canvas: canvases.length ? Math.max.apply(
            null, canvases) : 0,
          docW: document.documentElement.scrollWidth,
          vw: window.innerWidth};
}
"""

SNIPPET_UI_STAMP = """
    from roastery import core
    CB = '[default]Roastery/CurrentBatch'
    r = system.tag.readBlocking
    def m(name):
        return r([CB + '/' + name])[0].value
    out = {}
    core.drop()
    out['shares'] = [m('PhaseDrySharePct'),
                     m('PhaseMaiSharePct'),
                     m('PhaseDevSharePct')]
    out['stats'] = m('StatsLineText')
    out['state'] = m('State')
    RESULT = out
"""


def ui_checks():
    """HUNT-319 live proof: a real roast driven
    through charge, dry end, FC and drop, then the
    phase bar read in the browser at 360 dark and
    320 light: its three percentages are the
    library's published shares, they sum to 100,
    and they match the stats line on the same page.
    HUNT-323 evidence: the chart canvas at 390."""
    import re
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    run_cleanup()
    try:
        run_snippet('uicharge',
                    "    from roastery import core\n"
                    "    core.charge()\n"
                    "    RESULT = 'charged'\n")
        time.sleep(2)
        run_snippet('uidry',
                    "    from roastery import core\n"
                    "    core.stamp_event('DryEnd', "
                    "'Dry End')\n"
                    "    RESULT = 'dry'\n")
        time.sleep(2)
        run_snippet('uifc',
                    "    from roastery import core\n"
                    "    core.stamp_event("
                    "'FirstCrackStart', 'FC Start')\n"
                    "    RESULT = 'fc'\n")
        time.sleep(2)
        fin = run_snippet('uidrop', SNIPPET_UI_STAMP)
        shares = fin['shares']
        check('HUNT-319: the library publishes shares '
              'summing to 100 at Drop',
              fin['state'] == 'Dropped'
              and all(isinstance(s, int) and s >= 0
                      for s in shares)
              and sum(shares) == 100, fin)
        stats_pcts = [int(x) for x in re.findall(
            r'(\d+)%', fin['stats'] or '')][:3]
        check('HUNT-319: the published shares match '
              'the stats line shares',
              stats_pcts == shares,
              (fin['stats'], shares))
        with sync_playwright() as pw:
            for theme, width in (('Dark', 360),
                                 ('Light', 320)):
                P.write_tags([(TM, theme)])
                browser = R5.launch(pw)
                ctx = browser.new_context(
                    viewport={'width': width,
                              'height': 900},
                    timezone_id='America/Denver')
                try:
                    pg = R5.open_page(ctx, '/')
                    pg.wait_for_timeout(2500)
                    m = pg.evaluate(_BAR_JS)
                    bar_pcts = []
                    for t in m['details']:
                        mm = re.search(r'(\d+)%$', t)
                        bar_pcts.append(
                            int(mm.group(1)) if mm else -1)
                    check('HUNT-319 %s %d: the phase '
                          'bar shows the published '
                          'shares, summing to 100'
                          % (theme, width),
                          bar_pcts == shares
                          and sum(bar_pcts) == 100,
                          (m, shares))
                    check('HUNT-319 %s %d: no page '
                          'overflow'
                          % (theme, width),
                          m['docW'] <= m['vw'], m)
                    pg.screenshot(
                        path=os.path.join(
                            SHOTS,
                            'r48-phases-%s-%d.png'
                            % (theme.lower(), width)),
                        timeout=60000)
                finally:
                    ctx.close()
                    browser.close()
            P.write_tags([(TM, 'Dark')])
            browser = R5.launch(pw)
            ctx = browser.new_context(
                viewport={'width': 390, 'height': 900},
                timezone_id='America/Denver')
            try:
                pg = R5.open_page(ctx, '/')
                pg.wait_for_timeout(2500)
                m = pg.evaluate(_BAR_JS)
                check('HUNT-323 dismissed: the chart '
                      'canvas grows with the viewport '
                      '(about 316 at 390, vs 286 at '
                      '360 and 320 by the round 32 '
                      'padding design)',
                      m['canvas'] >= 308, m)
                pg.screenshot(
                    path=os.path.join(
                        SHOTS, 'r48-chart-dark-390.png'),
                    timeout=60000)
            finally:
                ctx.close()
                browser.close()
    finally:
        P.write_tags([(TM, 'System')])
        run_snippet('uifinish',
                    "    from roastery import core\n"
                    "    core.finish()\n"
                    "    RESULT = 'finished'\n")
        run_cleanup()


def final_state_checks():
    counts = {}
    for label, q in (
            ('batches', 'SELECT count(*) FROM batches'),
            ('series', 'SELECT count(*) FROM '
             'batch_series'),
            ('events', 'SELECT count(*) FROM '
             'batch_events'),
            ('stock', 'SELECT count(*) FROM bean_stock'),
            ('blends', 'SELECT count(*) FROM '
             'blend_recipes'),
            ('schedule', 'SELECT count(*) FROM '
             'roast_schedule')):
        counts[label] = (P.psql(q) or '').strip()
    check('final state: 7 batches, 101 series, 0 '
          'events, stock, blends and schedule empty',
          counts == {'batches': '7', 'series': '101',
                     'events': '0', 'stock': '0',
                     'blends': '0', 'schedule': '0'},
          counts)
    slots_empty = all(not P.tag(SLOTS % i)
                      for i in range(16))
    check('final state: workspace tags at defaults, '
          'shares unpublished, press slots empty',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag(SEL) == 1042
          and P.tag(TM) == 'System'
          and P.tag(B + '/RoRDeltaSpanSec') == 20
          and P.tag(B + '/AucBegin') == 'TP'
          and P.tag(B + '/BeanName') == 'Ethiopia Guji'
          and P.tag(B + '/FanLevel') == 5
          and P.tag(B + '/HeatLevel') == 5
          and P.tag(B + '/PhaseDrySharePct') == -1
          and P.tag(B + '/PhaseMaiSharePct') == -1
          and P.tag(B + '/PhaseDevSharePct') == -1
          and P.tag(B + '/CustomEvent1Name') == ''
          and P.tag(B + '/CustomEvent2Name') == ''
          and P.tag(B + '/CustomEvent3Name') == ''
          and P.tag(B + '/CustomEvent4Name') == ''
          and P.tag(B + '/ChargeWeightG') == 200.0
          and P.tag(B + '/HarvestYear') == 2025
          and P.tag(B + '/RoasterHeating') == 0
          and P.tag(B + '/TargetPlanJson') == ''
          and P.tag(B + '/PlaybackActive') is False
          and P.tag(B + '/PlaybackEnabled') is True
          and P.tag(B + '/SuggestionActive') is False
          and P.tag('[default]Roastery/BackgroundLabel')
          == ''
          and slots_empty,
          (P.tag(B + '/State'), P.tag(B + '/BatchNumber'),
           P.tag(SEL), P.tag(TM), P.tag(B + '/BeanName'),
           P.tag(B + '/PhaseDrySharePct'),
           P.tag('[default]Roastery/BackgroundLabel'),
           slots_empty))
    check('final state: calculator, editors at '
          'defaults including ScheduleEditor',
          P.tag(CALC + '/BlendTotalG') == 200.0
          and P.tag(CALC + '/BlendPct1') == 50.0
          and P.tag(CALC + '/BlendPct2') == 50.0
          and P.tag(CALC + '/BlendPct3') == 0.0
          and P.tag(CALC + '/BlendName1') == ''
          and P.tag(BLENDED + '/Name') == ''
          and P.tag(STOCKED + '/Name') == ''
          and P.tag(STOCKED + '/Grams') == 0.0
          and P.tag(SCHEDED + '/Bean') == ''
          and P.tag(SCHEDED + '/TargetG') == 0.0
          and P.tag(SCHEDED + '/Note') == '',
          (P.tag(CALC + '/BlendTotalG'),
           P.tag(BLENDED + '/Name'),
           P.tag(STOCKED + '/Name'),
           P.tag(SCHEDED + '/Bean'),
           P.tag(SCHEDED + '/TargetG')))


def main():
    static_checks()
    button_rule_checks()
    live_checks()
    ui_checks()
    final_state_checks()
    print('TOTAL %d PASS, %d FAIL'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
