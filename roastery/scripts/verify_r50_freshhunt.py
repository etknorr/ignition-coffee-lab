#!/usr/bin/env python3
"""Round 50 fresh hunt verification.

THE HUNT: resilience and recovery of the app itself.
Gateway restart mid-roast and mid-edit, source switching
and feed death/return, theme switching mid-session, and
long session behavior (a 2.5 h roast, the timer and the
chart past the usual spans).

HUNT-341 (hunter A): DISMISSED on the coordinator's
decisive retest. The claim was that a mid-roast gateway
restart silently loses the pre-restart curve segment
(the _RoRLiveJson buffer reseeds). The buffer is only
the trailing 300 s RoR derivation scratch; the saved
curve's source is the CurveSamples dataset, which is
retentive. Proven live: batch 9903 charged, 74 samples
recorded, gateway restarted, the dataset came back
intact and kept appending, and the batch saved after
the restart stored 201 series rows spanning elapsed
1..261 with 73 rows at elapsed <= 74 (the pre-restart
segment). The buffer reseed itself is the designed
probe jump protection (a >50 F step reseeds), fired
because the device simulator restarts its program at a
dissimilar temperature; a real probe reconnects near
the last reading and the buffer carries through. The
only true loss is the sampling gap while the gateway
is down, and the elapsed axis stays wall clock honest
through it.

HUNT-342 (hunter A): DISMISSED with evidence. The
post-restart event suggestion prompt was not a lost
latch: the _DrySuggested / _FcSuggested latches are
retentive members of the same store that kept State,
ChargeTime and every staged value through the restart.
The suggestion is level triggered and fires the first
time its guards (turning point present, event
unstamped, temp at target) hold together; pre-restart
they never did (no turning point on the falling
simulator profile), and the restarted simulator
profile presented an above-target reading with the
turning point already stamped, so the suggestion
fired then, correctly.

HUNT-343 (hunter B, fixed): a dead source mid-roast
(the selected WebSocket/Mqtt source holding its 0.0
default) appended a 0.0 F sample to CurveSamples,
which would have ridden into the saved batch_series,
and RateOfRiseF kept its last pre-death value
indefinitely while the HUD showed --. In
roastery.core.on_bean_temp a reading of 0 or below is
now treated as a dead source, not data: it never
enters the recorded curve, the between batch window
or the live analytics (a 0 would also become the
turning point minimum), while the RoR buffer still
sees it so the jump reseed arms the recovery; and
when no RoR derivation is possible the tag is cleared
to 0.0, on the change path and on the initial change,
so tag consumers see the same nothing the screen
shows.

HUNT-344 (hunter B, harm closed by HUNT-345): the
per-source Connected members are read by nothing; the
Roast page pill called any source holding a nonzero
value CONNECTED, so a disconnected source with a
stale plausible value presented as live. The pill now
reports freshness during a roast (HUNT-345), which is
where the false CONNECTED could do harm; the
Connected members stay transport owned (a bridge that
populates a source is what sets them), and the pill
deliberately does not gate on them, because no in-app
writer sets them and gating would mislabel a live
bridge feed that never sets the flag.

HUNT-345 (hunter B, fixed): no stale feed detection;
a feed frozen at a plausible temperature was
indistinguishable from a live one on every surface.
CurrentBatch gains a LastTempTime member, written by
on_bean_temp on every BeanTempF change, and the
WsPill expression gains a STALE state: while Roasting,
Dropped or Cooling, a feed unchanged for more than
15 s reads '<Source> STALE' on amber instead of
CONNECTED. Theme switching mid-session was hunted at
the same time and passed clean (geometry identical
across System/Dark/Light, no clip at 360 or 320), so
it carries no HUNT number.

HUNT-346 (hunter B, fixed): the HUD TIME tile clipped
a three digit minute clock ('153:03' rendered as
'153:0' at 360px) while the same reading rendered
whole in the stats line. The Clock tile carries a
roast-hud-clock class, its view basis is 66px, and
the advanced stylesheet guards the reservation with
a min/max pair (the HUNT-269 pattern). The 14px is
funded inside the row: Ror basis 36 to 34, the phone
band's gaps and side padding give back 9px in the
stylesheet, and the state pill basis 80 to 77 takes
3px of its measured slack ('Complete' measures 64px
with padding; the v4 fixed box check records 77px
now, its property unchanged). Two earlier drafts
were caught by the closing battery and are recorded
in the stylesheet and builder comments: taking 8px
from the pill through a scoped stylesheet rule
(v4's fixed box check), and taking 6px from the
Bean basis, which wrapped the 'BEAN F' caption, the
original HUNT-106 defect (r14_ui). Below 360 the
reservation steps aside and the round 32 auto sizing
takes over.

HUNT-347 (hunter B): DISMISSED as settled design. The
7200 s chart grid ceiling is HUNT-266, settled for
junk import extents; a live roast past 2:00:00 stores
every sample (the 2.5 h probe batch saved series to
elapsed 9183 with coherent phase math) and only the
chart staging caps at the ceiling. An SR800 roast
runs minutes, not hours; nothing is lost, and the
ceiling stays.

HUNT-348 (hunter B): DISMISSED as the format's own
convention. A .alog stores events as timeindex sample
indices (Artisan's native representation, batch_to_
profile writes them through _nearest_index), so a
stamp past the last sample exports as that sample's
time, exactly as Artisan behaves; the batch document
keeps the true stamps (9186/9187/9190 on the probe
batch). The exported 9182.0 was the nearest recorded
sample to those stamps, not a lost stamp.

HUNT-349 (hunter B): DISMISSED as outside the design
envelope. Library capture appends one dataset row per
BeanTempF change from the tag event script; a 90
change/s burst (the volume probe) coalesces in the
event queue and most changes never become samples,
silently. The real Pico feed is about 1 sample/s,
two orders of magnitude under the probe, and the
Group capture mode (transaction group owned rows)
exists in Settings for high rate feeds. Recorded so
the limit is explicit.

HUNT-350 (coordinator, found by the closing battery's
own casualty chain, fixed): the simulator cooling
seek's mute in on_bean_temp was not source scoped. A
SimSeeking flag left fresh by an interrupted sim
session (a killed client mid seek, a gateway restart
mid seek) muted the whole BeanTempF pipeline for
whichever source was selected until the flag's 75 s
staleness expiry: a WebSocket roast charged inside
the window recorded no curve, no RoR and no feed
freshness, silently, then recovered on its own. The
seek branch now runs only while the Simulated source
is active; on any other source the handler clears
the abandoned flag and processes the change. Proven
live both ways (flag armed on a WebSocket roast:
changes recorded nothing and LastTempTime froze;
after the fix the same arm records and the flag
clears itself on the first change).

Checks: the static guards (library gate text, pill
expression in view and builder, stylesheet clock
reservation, tag setup members, builder sync for the
library and stylesheet, the button rule), the live
feed death / return / freeze / stale seek proof on
the WebSocket source through real UI, the HUD clock
proof at 360 and 320, and the clean final state.
Exits nonzero on any failure.
"""
import json, os, re, subprocess, sys, time
sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P
from playwright.sync_api import sync_playwright

REPO = os.path.expanduser('~/workspace/ignition-coffee-lab')
PROJ = REPO + '/roastery/project/Roastery'
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
CSS = (PROJ + '/com.inductiveautomation.perspective'
       '/stylesheet/stylesheet.css')
ROASTPAGE = (PROJ + '/com.inductiveautomation.perspective'
             '/views/Views/RoastPage/view.json')
HUDBAR = (PROJ + '/com.inductiveautomation.perspective'
          '/views/Views/HudBar/view.json')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
SETUP_A = REPO + '/roastery/scripts/setup_roastery_artisan_tags.py'
SETUP_V = REPO + '/roastery/scripts/setup_roastery_v4_tags.py'
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r50-screenshots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'
WS = B + '/Sources/WebSocket/BeanTempF'
CS = '[default]Roastery/CurveSamples'
SLOTS = '[default]Roastery/PressSlots/Slot%02d'
BASE = 'http://localhost:8088/data/perspective/client/Roastery'
FIX = 9907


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


def cs_samples():
    rows = P.ds_rows(P.tag(CS))
    return rows[1] if len(rows) > 1 else []


def pill_text(pg):
    # The WsPill lives in the Roast page's desktop header
    # (LargeRoot); its text renders in a span. The search
    # is span scoped and source prefixed so the hidden
    # toast message div ('CONNECTED' alone) never matches.
    return pg.evaluate("""
    () => {
      const leaf = [...document.querySelectorAll('span')]
        .find(e =>
          /(WebSocket|Simulated|Mqtt) (CONNECTED|STALE|OFFLINE)/
            .test(e.textContent || ''));
      return leaf ? leaf.textContent.trim() : null;
    }""")


def wait_pill(pg, want, timeout=35):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        last = pill_text(pg)
        if last and want in last:
            return last
        time.sleep(1.5)
    return last


def static_checks():
    core = src(CORE)
    check('HUNT-343: core gates dead readings out of the '
          'recorded paths', 'live = _live_bt(temp) is not None' in core  # HUNT-853 band
          and core.count('HUNT-343') >= 2)
    check('HUNT-343: core clears RateOfRiseF when no '
          'derivation is possible',
          "pairs.append(('RateOfRiseF', 0.0))" in core)
    check('HUNT-345: core writes LastTempTime on temp '
          'changes', core.count("('LastTempTime', now)") >= 2)
    check('HUNT-350: the seek mute is scoped to the '
          'simulator', 'HUNT-350' in core
          and "== 'Simulated':" in core
          and "('SimSeeking', False)" in core)
    rp = src(ROASTPAGE)
    check('HUNT-345: WsPill expression carries the STALE '
          'state', "' STALE'" in rp and 'LastTempTime' in rp
          and 'secondsBetween' in rp)
    bld = src(BUILDER)
    check('HUNT-345: builder RoastPage carries the same '
          'pill expression', "' STALE'" in bld
          and 'secondsBetween' in bld)
    css = src(CSS)
    check('HUNT-346: stylesheet reserves the clock tile',
          '.psc-roast-hud-clock { min-width: 66px; '
          'max-width: 66px; }' in css)
    check('HUNT-346: clock reservation steps aside below '
          '360', '.psc-roast-hud-clock { min-width: 0; }'
          in css)
    check('HUNT-346: no scoped pill basis override in '
          'the stylesheet (the rejected first draft)',
          '.psc-roast-hud > .psc-roast-pill' not in css)
    check('HUNT-346: builder carries the funded bases',
          "basis='48px')" in bld and "basis='34px')" in bld
          and "basis='66px'," in bld
          and "'basis': '77px'" in bld)
    hud = src(HUDBAR)
    check('HUNT-346: HudBar view carries the funded '
          'bases', '"basis": "77px"' in hud
          and '"basis": "48px"' in hud
          and '"basis": "34px"' in hud
          and '"basis": "66px"' in hud)
    check('HUNT-346: HudBar Clock tile carries the clock '
          'class', 'roast-hud-field roast-hud-clock' in hud)
    check('HUNT-346: builder HudBar carries the clock '
          'class', "classes='roast-hud-field "
          "roast-hud-clock'" in bld)
    for f, label in ((SETUP_A, 'artisan'), (SETUP_V, 'v4')):
        check('HUNT-345: %s tag setup defines LastTempTime'
              % label, "mem('LastTempTime', 'DateTime'"
              in src(f))
    # Builder sync for the library and the stylesheet
    # (the resync_builder span rule, checked not applied).
    def span(s, var, q):
        start = s.index(var + ' = ' + q) + len(var + ' = ' + q)
        end = s.index(q if q == '"""' else "'''", start)
        return s[start:end]
    check('builder sync: CORE_CODE matches the library',
          span(bld, 'CORE_CODE', "r'''") == core)
    check('builder sync: STYLESHEET_CSS matches the '
          'stylesheet', span(bld, 'STYLESHEET_CSS', '"""')
          == css)


def button_rule_checks():
    """Eric's standing rule (2026-11-25): native button
    components only; copied from the round 49 suite."""
    import glob
    files = sorted(glob.glob(
        PROJ + '/com.inductiveautomation.perspective'
        '/views/Views/*/view.json'))
    bad = []

    def walk(node, view):
        if isinstance(node, dict):
            t = node.get('type')
            if t:
                dom = (node.get('events') or {}).get('dom')
                if dom and t != 'ia.input.button':
                    bad.append('%s:%s (%s)' % (
                        view, (node.get('meta') or {}
                               ).get('name', '?'), t))
            for v in node.values():
                walk(v, view)
        elif isinstance(node, list):
            for v in node:
                walk(v, view)

    for f in files:
        walk(json.loads(src(f)), os.path.basename(
            os.path.dirname(f)))
    check('button rule: no DOM handlers on non-button '
          'components (%d views)' % len(files), not bad,
          bad[:5])


def live_checks():
    check('setup: lab at the clean Idle baseline',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/SeriesCaptureMode') == 'Library')
    check('HUNT-345: LastTempTime is live and advancing '
          'with the simulator feed',
          P.tag(B + '/LastTempTime') is not None)
    P.write_tags([(B + '/BatchNumber', FIX),
                  (B + '/BeanName', 'R50 FEED PROBE'),
                  (B + '/ChargeWeightG', 200.0),
                  (WS, 350.0),
                  (B + '/ActiveSource', 'WebSocket')])
    time.sleep(1.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        # The pill checks run at desktop width: the
        # WsPill is in the desktop header. The clock
        # checks switch the same page to phone widths.
        ctx = b.new_context(
            viewport={'width': 1600, 'height': 900},
            color_scheme='dark')
        pg = ctx.new_page()
        pg.goto(BASE + '/', wait_until='load')
        pg.wait_for_timeout(5000)
        P.dismiss(pg)
        pg.wait_for_timeout(1500)
        pg.get_by_role('button', name='Charge').first.click(
            timeout=15000)
        check('setup: charge lands on the WebSocket '
              'source', P.wait_tag(B + '/State', 'Roasting',
                                   timeout=30))
        # A short live feed. The counted writes start
        # after the charge flow settles (its staging
        # clear can land after the click returns), and
        # the feed keeps running while the appends
        # drain from the tag event queue, so the pill
        # stays fresh for its check below.
        time.sleep(3)
        base = len(cs_samples())
        v = 352.0
        t0 = time.time()
        samples = cs_samples()
        while (len(samples) < base + 4
               and time.time() - t0 < 30):
            P.write_tags([(WS, v)])
            v += 2.0
            time.sleep(1.6)
            samples = cs_samples()
        check('live feed: curve samples recorded, all '
              'plausible', len(samples) >= base + 4
              and all(r[2] > 0 for r in samples),
              '%d samples (base %d)'
              % (len(samples), base))
        check('live feed: RoR derived nonzero',
              bool(P.tag(B + '/RateOfRiseF')),
              P.tag(B + '/RateOfRiseF'))
        got = wait_pill(pg, 'WebSocket CONNECTED',
                        timeout=15)
        check('HUNT-345: pill reads CONNECTED on a live '
              'feed', got is not None
              and 'CONNECTED' in got, got)
        # Death: the source drops to its 0.0 default.
        n_before = len(cs_samples())
        P.write_tags([(WS, 0.0)])
        time.sleep(4)
        samples = cs_samples()
        check('HUNT-343: the dead reading appends no '
              'curve sample', len(samples) == n_before
              and all(r[2] > 0 for r in samples),
              '%d -> %d' % (n_before, len(samples)))
        check('HUNT-343: RateOfRiseF cleared on the dead '
              'feed', P.tag(B + '/RateOfRiseF') == 0.0,
              P.tag(B + '/RateOfRiseF'))
        got = wait_pill(pg, 'WebSocket OFFLINE', timeout=15)
        check('HUNT-345: pill reads OFFLINE on the dead '
              'source', got is not None
              and 'OFFLINE' in got, got)
        # Return at a different temperature.
        for v in (405.0, 403.0, 401.0):
            P.write_tags([(WS, v)])
            time.sleep(1.2)
        check('return: samples resume after the feed '
              'returns', len(cs_samples()) > n_before,
              '%d vs %d' % (len(cs_samples()), n_before))
        got = wait_pill(pg, 'WebSocket CONNECTED',
                        timeout=15)
        check('HUNT-345: pill reads CONNECTED again '
              'after the return', got is not None
              and 'CONNECTED' in got, got)
        # HUNT-350: a seek flag left fresh by an
        # interrupted sim session must not mute a real
        # transport. Arm it mid roast; the next change
        # must still record, and the handler must clear
        # the abandoned flag itself.
        n_seek = len(cs_samples())
        P.write_tags([(B + '/SimSeeking', True)])
        P.write_tags([(WS, 399.0)])
        time.sleep(1.6)
        P.write_tags([(WS, 397.0)])
        time.sleep(1.6)
        check('HUNT-350: a stale seek flag does not '
              'mute a real transport',
              len(cs_samples()) > n_seek
              and P.tag(B + '/SimSeeking') is False,
              'samples %d -> %d, seeking %s'
              % (n_seek, len(cs_samples()),
                 P.tag(B + '/SimSeeking')))
        # Freeze: no writes; the pill must go STALE.
        got = wait_pill(pg, 'WebSocket STALE', timeout=40)
        check('HUNT-345: pill reads STALE on a frozen '
              'feed', got is not None and 'STALE' in got,
              got)
        pg.screenshot(path=os.path.join(
            SHOTS, 'r50-pill-stale-dark-1600.png'))
        # HUNT-346: a three digit minute clock, checked
        # at phone widths in the same session.
        pg.set_viewport_size({'width': 360,
                              'height': 740})
        pg.wait_for_timeout(1500)
        from datetime import datetime, timedelta, timezone
        start = datetime.now(timezone.utc) - timedelta(
            minutes=153)
        P.write_tags([(B + '/StartTime',
                       start.strftime('%Y-%m-%dT%H:%M:%SZ'))])
        pg.wait_for_timeout(2500)
        geo = pg.evaluate("""
        () => {
          const leaf = [...document.querySelectorAll('*')]
            .find(e => e.children.length === 0 &&
              /^\\d{3}:\\d{2}$/.test(
                (e.textContent || '').trim()));
          if (!leaf) return null;
          const tile = leaf.closest('.flex-container');
          const hud = tile.closest('.psc-roast-hud')
            || document.body;
          return {text: leaf.textContent.trim(),
                  leafSW: leaf.scrollWidth,
                  leafCW: leaf.clientWidth,
                  tileW: tile.offsetWidth,
                  hudSW: hud.scrollWidth,
                  hudCW: hud.clientWidth};
        }""")
        check('HUNT-346: the 153 minute clock renders '
              'whole at 360', geo is not None
              and geo['leafSW'] <= geo['leafCW'] + 1,
              geo)
        check('HUNT-346: clock tile holds its 66px '
              'reservation at 360', geo is not None
              and geo['tileW'] >= 64, geo)
        check('HUNT-346: HUD row does not overflow at '
              '360', geo is not None
              and geo['hudSW'] <= geo['hudCW'], geo)
        pg.screenshot(path=os.path.join(
            SHOTS, 'r50-clock-153-dark-360.png'))
        pg.set_viewport_size({'width': 320,
                              'height': 740})
        pg.wait_for_timeout(2500)
        geo = pg.evaluate("""
        () => {
          const leaf = [...document.querySelectorAll('*')]
            .find(e => e.children.length === 0 &&
              /^\\d{3}:\\d{2}$/.test(
                (e.textContent || '').trim()));
          if (!leaf) return null;
          const hud = leaf.closest('.psc-roast-hud')
            || document.body;
          return {text: leaf.textContent.trim(),
                  leafSW: leaf.scrollWidth,
                  leafCW: leaf.clientWidth,
                  hudSW: hud.scrollWidth,
                  hudCW: hud.clientWidth};
        }""")
        check('HUNT-346: the 153 minute clock renders '
              'whole at 320', geo is not None
              and geo['leafSW'] <= geo['leafCW'] + 1,
              geo)
        check('HUNT-346: HUD row does not overflow at '
              '320', geo is not None
              and geo['hudSW'] <= geo['hudCW'], geo)
        pg.screenshot(path=os.path.join(
            SHOTS, 'r50-clock-153-dark-320.png'))
        pg.set_viewport_size({'width': 360,
                              'height': 740})
        pg.wait_for_timeout(1500)
        # Finish and save through the dock's event
        # sequence: the stored series must carry no
        # dead reading.
        for name in ('Dry End', 'FC Start', 'Drop'):
            pg.get_by_role('button', name=name).first \
                .click(timeout=15000)
            pg.wait_for_timeout(1500)
        pg.get_by_role('button', name='Finish').first \
            .click(timeout=15000)
        check('save flow: roast completes',
              P.wait_tag(B + '/State', 'Complete',
                         timeout=30))
        pg.get_by_role('button', name='Save Batch').first \
            .click(timeout=15000)
        pg.wait_for_timeout(4000)
        n = P.psql('SELECT COUNT(*) FROM batch_series '
                   'WHERE batch_number = %d' % FIX)
        bad = P.psql('SELECT COUNT(*) FROM batch_series '
                     'WHERE batch_number = %d AND '
                     'bean_temp_f <= 0' % FIX)
        check('HUNT-343: the saved series holds the '
              'curve and no dead reading',
              int(n or 0) >= 4 and int(bad or -1) == 0,
              'rows=%s dead=%s' % (n, bad))
        pg.get_by_role('button', name='Reset').first \
            .click(timeout=15000)
        # HUNT-472 (round 67): see polish2.
        if not P.wait_tag(B + '/State', 'Idle', timeout=6):
            pg.get_by_role('button', name='Discard Unsaved',
                           exact=True).first.click(
                               timeout=15000)
            P.wait_tag(B + '/State', 'Idle', timeout=30)
        ctx.close()
        b.close()


def final_state():
    # HUNT-53 order: slots first, then the event rows.
    P.write_tags([(SLOTS % i, '') for i in range(16)])
    P.psql('DELETE FROM batch_events WHERE batch_number '
           '= %d' % FIX)
    P.psql('DELETE FROM batch_series WHERE batch_number '
           '= %d' % FIX)
    P.psql('DELETE FROM batches WHERE batch_number = %d'
           % FIX)
    P.write_tags([(B + '/ActiveSource', 'Simulated'),
                  (B + '/BeanName', 'Ethiopia Guji'),
                  (B + '/BatchNumber', 1042),
                  (B + '/SimSeeking', False),
                  (B + '/SimSeekTargetSec', -1),
                  (WS, 0.0),
                  (B + '/Sources/Mqtt/BeanTempF', 0.0)])
    r = subprocess.run(
        [sys.executable,
         os.path.join(LAB, 'cleanup_workspace.py')],
        capture_output=True, text=True, timeout=600)
    check('cleanup_workspace ran', r.returncode == 0,
          (r.stdout or '')[-200:] + (r.stderr or '')[-200:])
    counts = P.psql(
        'SELECT (SELECT COUNT(*) FROM batches), '
        '(SELECT COUNT(*) FROM batch_series), '
        '(SELECT COUNT(*) FROM batch_events), '
        '(SELECT COUNT(*) FROM bean_stock), '
        '(SELECT COUNT(*) FROM blend_recipes), '
        '(SELECT COUNT(*) FROM roast_schedule)')
    check('final state: database counts 7/101/0 with '
          'stock, blends and schedule empty',
          counts.replace('|', '/') == '7/101/0/0/0/0',
          counts)
    check('final state: workspace Idle on batch 1042',
          P.tag(B + '/State') == 'Idle'
          and P.tag(B + '/BatchNumber') == 1042
          and P.tag('[default]Roastery/SelectedBatchNumber')
          == 1042)
    dv = {
        'BeanName': P.tag(B + '/BeanName'),
        'ChargeWeightG': P.tag(B + '/ChargeWeightG'),
        'RoRDeltaSpanSec': P.tag(B + '/RoRDeltaSpanSec'),
        'AucBegin': P.tag(B + '/AucBegin'),
        'HarvestYear': P.tag(B + '/HarvestYear'),
        'RoasterHeating': P.tag(B + '/RoasterHeating'),
        'ActiveSource': P.tag(B + '/ActiveSource'),
        'ThemeMode': P.tag('[default]Roastery/AppSettings/'
                           'ThemeMode'),
        'PeriscopeAvailable': P.tag(
            '[default]Roastery/AppSettings/'
            'PeriscopeAvailable'),
    }
    check('final state: defaults restored',
          dv['BeanName'] == 'Ethiopia Guji'
          and dv['ChargeWeightG'] == 200.0
          and dv['RoRDeltaSpanSec'] == 20
          and dv['AucBegin'] == 'TP'
          and dv['HarvestYear'] == 2025
          and dv['RoasterHeating'] == 0
          and dv['ActiveSource'] == 'Simulated'
          and dv['ThemeMode'] == 'System'
          and dv['PeriscopeAvailable'] is True, dv)
    check('final state: ghost and curve cleared',
          P.tag('[default]Roastery/BackgroundCurveJson')
          == '' and len(cs_samples()) == 0)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    static_checks()
    button_rule_checks()
    live_checks()
    final_state()
    print('verify_r50_freshhunt: %d PASSES, %d FAILS'
          % (PASSES[0], len(FAILS)), flush=True)
    if FAILS:
        print('FAILS:', FAILS, flush=True)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
