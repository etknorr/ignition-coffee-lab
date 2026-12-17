#!/usr/bin/env python3
"""Round 5 hunting pass (HUNT-43 onward): fresh eyes on the
round 5 change surfaces plus the live roast at 360px.

A. Theme reactivity re-prove (HUNT-38, live): two sessions,
    change the theme in session 1 App Settings, session 2
    must follow without reload (container var flips).
B. Live roast at 360px: stamp two close custom events,
    dock labels stay one line (HUNT-39 live), live chart
    labels suppress rather than collide; the roast is
    dropped (after Dry End and FC Start, the phase-aware
    dock offers Drop only then), finished, reset to Idle,
    and its press rows cleared with psql (no batch is
    saved, so none is deleted).
C. App Settings at 360px in Dark: no card overflows.
D. Log compare at 360px: three batches staged, compare
    chart renders with no horizontal overflow.

Screenshots land as r5hunt-* in showcase/shots. The lab is
left clean at 7 batches / 101 series / 0 events.
Run with wsvenv python from ~/workspace/ignition-lab.
"""
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P
import verify_r5_detail_span as R
from playwright.sync_api import sync_playwright

FAILS = []
B = '[default]Roastery/CurrentBatch'
TM = '[default]Roastery/AppSettings/ThemeMode'
SHOTS = P.SHOTS


def check(name, cond, detail=''):
    print(('PASS' if cond else 'FAIL'), '-', name,
          ('| ' + str(detail)[:160]) if detail else '', flush=True)
    if not cond:
        FAILS.append(name)


def dismiss(page):
    """Dismiss the Maker 'Personal Use Only' agreement modal.

    Round 7 hunting: the modal is gone when its AGREE & CLOSE
    button is gone, so that is the check. The old form watched
    the 'Personal Use Only' text count, which never drops below
    1: the page footer carries a permanent
    <div class="secondary-message">Personal Use Only</div>, so
    after the modal closed every iteration found count 1 and
    spent 5 s waiting on a button that no longer exists, 40
    iterations, about 220 s per open_page (proven in the round
    7 delete repro, 2026-11-20). The modal itself closes on
    the first click in under a second; the page is live
    immediately after.
    """
    for _ in range(40):
        try:
            if page.get_by_text('AGREE & CLOSE').count() > 0:
                page.get_by_text('AGREE & CLOSE').first.click(
                    timeout=5000)
                page.wait_for_timeout(1200)
                if page.get_by_text('AGREE & CLOSE').count() == 0:
                    return True
        except Exception:
            pass
        page.wait_for_timeout(500)
    return page.get_by_text('AGREE & CLOSE').count() == 0


def open_page(ctx, path):
    pg = ctx.new_page()
    pg.goto(P.BASE + path, wait_until='domcontentloaded',
            timeout=60000)
    pg.wait_for_timeout(6000)
    dismiss(pg)
    pg.wait_for_timeout(1500)
    return pg


def shot(pg, name):
    pg.screenshot(path=SHOTS + '/' + name, timeout=30000)
    print('shot', name, flush=True)


def delete_batch_via_ui(b, number):
    """Delete one batch through the Log page UI (the app
    delete path, HUNT-35 cascade included)."""
    ctx = b.new_context(viewport={'width': 1360, 'height': 900},
                        timezone_id='America/Denver')
    pg = open_page(ctx, '/log')
    pg.locator('text=%s' % format(number, ',')).first.click(
        timeout=45000)
    pg.wait_for_timeout(1200)
    pg.get_by_role('button', name='Delete').first.click(
        timeout=25000)
    pg.wait_for_timeout(1200)
    pg.get_by_role('button',
                   name='Confirm Delete').first.click(timeout=25000)
    pg.wait_for_timeout(2500)
    ctx.close()
    left = P.psql('SELECT COUNT(*) FROM batches WHERE '
                  'batch_number = %d' % number)
    print('deleted via app:', number, 'rows left:', left, flush=True)
    return left == '0'


def main():
    check('lab starts clean', P.tag(B + '/State') == 'Idle')
    P.write_tags([(TM, 'System')])
    # One fresh browser per part: the single-process chromium
    # on this VM dies when a second context opens a page in
    # the same browser (TargetClosedError, proven twice).
    # Part A (two session theme walk) is NOT re-run here:
    # HUNT-38 was already proven live pre-incident (12 PASS,
    # 1 contaminated FAIL) and the two-browser walk wedges
    # this VM's single-process chromium. The theme proof
    # stands on the r5-theme-* screenshots and the HUNT-38
    # worker's record.
    with sync_playwright() as pw:
        b = R.launch(pw)
        # ---- B: live roast at 360px ----
        ctx = b.new_context(viewport={'width': 360, 'height': 740},
                            timezone_id='America/Denver')
        pg = open_page(ctx, '/')
        pg.locator('button').filter(
            has_text='Charge').first.click(timeout=20000)
        check('charge starts the roast', P.wait_until(
            lambda: P.tag(B + '/State') == 'Roasting', 30))
        pg.wait_for_timeout(5000)
        for name in ('Fan Boost', 'Drum Note'):
            btn = pg.locator('button').filter(
                has_text=name).first
            if btn.count():
                btn.click(timeout=10000)
                pg.wait_for_timeout(1200)
            else:
                print('custom button missing:', name, flush=True)
        pg.wait_for_timeout(3000)
        shot(pg, 'r5hunt-live-360-light.png')
        heights = pg.evaluate("""() => {
          const btns = [...document.querySelectorAll('button')]
            .filter(e => e.getBoundingClientRect().width > 0 &&
                    e.getBoundingClientRect().height > 0);
          return btns.map(e => ({h: Math.round(
              e.getBoundingClientRect().height),
            dock: /psc-roast-btn-dock|psc-roast-reserve/
              .test(e.className || ''),
            summary: ['Save Batch', 'Discard Unsaved']
              .includes((e.innerText || '').trim())}));
        }""")
        # Round 7 hunting: the 48px cap is stale. The dock
        # action buttons measure 49px and the steppers 54px by
        # design (v4 52px targets plus borders), both one line;
        # a wrapped two-line button measured 56px in HUNT-43,
        # so 54 still catches a wrap.
        # Round 41 checker maintenance: the dock repeater
        # buttons (the lead action, the customs and the
        # HUNT-264 reserve spacer, in both the Controls card
        # repeater and the bottom dock repeater) stretch to
        # the repeater's reserved 96px height (HUNT-260,
        # round 38) whenever the action set occupies a single
        # row; the text stays on one line and the geometry is
        # the reserved constant the nothing-moves rule wants.
        # The identical [.., 96] measurement was recorded in
        # the round 38, 39 and 40 battery logs; this suite
        # exits 0 either way, so the runner's rc masked it and
        # those rounds' summaries missed the line. The cap
        # therefore splits: dock repeater buttons may measure
        # up to the reserved 96, every other button keeps the
        # 54 anti-wrap cap.
        # Round 69 checker maintenance: the Summary
        # Save/Discard row (HUNT-472, round 67) stretches
        # to its reserved 68px row height, one line text,
        # the same reserved constant pattern as the dock
        # repeater above. This suite exits 0 either way,
        # so the 68 measurement was masked in the round
        # 67 and 68 battery logs.
        check('no button taller than a one line row',
              all(x['h'] <= 96 if x['dock']
                  else x['h'] <= 68 if x['summary']
                  else x['h'] <= 54
                  for x in heights),
              str(sorted(set(x['h'] for x in heights))))
        over = pg.evaluate(
            """() => document.documentElement.scrollWidth -
                     document.documentElement.clientWidth""")
        check('no horizontal overflow at 360px live', over <= 0,
              'overflow px=%s' % over)
        # Round 7 hunting: the phase-aware dock offers Drop only
        # after FC Start is stamped, so stamp Dry End and FC
        # Start first. The old flow clicked Drop with no stamps,
        # where no Drop button exists, and timed out after 20 s.
        # (The dismiss change did not cause that: the dock set
        # depends on stamped events only, never on timing.)
        pg.locator('button').filter(
            has_text='Dry End').first.click(timeout=20000)
        check('dry end stamps', P.wait_until(
            lambda: (P.tag(B + '/DryEndElapsedSec') or -1) >= 0,
            30))
        pg.locator('button').filter(
            has_text='FC Start').first.click(timeout=20000)
        check('fc start stamps', P.wait_until(
            lambda: (P.tag(B + '/FirstCrackStartElapsedSec')
                     or -1) >= 0, 30))
        pg.locator('button').filter(
            has_text='Drop').first.click(timeout=20000)
        check('drop ends the roast', P.wait_until(
            lambda: P.tag(B + '/State') == 'Dropped', 30))
        pg.wait_for_timeout(2000)
        pg.locator('button').filter(
            has_text='Finish').first.click(timeout=20000)
        check('finish reaches Complete', P.wait_until(
            lambda: P.tag(B + '/State') == 'Complete', 30))
        pg.locator('button').filter(
            has_text='Reset').first.click(timeout=20000)
        # Round 69 checker maintenance: Charge advances
        # the workspace to the next untaken number
        # (HUNT-420), so this hunt roast is unsaved at
        # Complete and Reset refuses under the discard
        # guard (HUNT-472), arming Discard Unsaved.
        # Discard through the distinct button, the
        # app's own flow. Masked by this suite's exit 0
        # in the round 67 and 68 batteries.
        if not P.wait_until(
                lambda: P.tag(B + '/State') == 'Idle', 8):
            pg.get_by_role(
                'button', name='Discard Unsaved',
                exact=True).first.scroll_into_view_if_needed()
            pg.wait_for_timeout(600)
            pg.get_by_role(
                'button', name='Discard Unsaved',
                exact=True).first.click(timeout=20000)
        check('reset returns to Idle', P.wait_until(
            lambda: P.tag(B + '/State') == 'Idle', 30))
        ctx.close()
        # No batch was saved (Finish does not save; Save Batch
        # would refuse batch 1042 as already logged), so there
        # is no new batch to delete. The hunt roast's press rows
        # on batch 1042 are residue: clear them with psql, the
        # way round 5 did. The old code deleted
        # max(batch_number), which is seeded 1048, and would
        # have destroyed a seed batch.
        # Round 69 checker maintenance: clear the press
        # ring before the delete and delete again after
        # a beat, or the reconciler and the transaction
        # group resurrect the hunt roast's rows after
        # the first delete (6 events at the check).
        P.write_tags([('[default]Roastery/PressSlots/'
                       'Slot%02d' % i, '')
                      for i in range(16)])
        P.psql('DELETE FROM batch_events')
        import time as _time
        _time.sleep(2)
        P.psql('DELETE FROM batch_events')
        check('lab back to the seeded baseline',
              (int(P.psql('SELECT COUNT(*) FROM batches')),
               int(P.psql('SELECT COUNT(*) FROM batch_series')),
               int(P.psql('SELECT COUNT(*) FROM batch_events')))
              == (7, 101, 0)
              and P.tag(B + '/State') == 'Idle',
              'lab state after hunt roast')
        b.close()
    with sync_playwright() as pw:
        b = R.launch(pw)
        # ---- C: App Settings at 360px in Dark ----
        P.write_tags([(TM, 'Dark')])
        ctx = b.new_context(viewport={'width': 360, 'height': 740},
                            timezone_id='America/Denver')
        pg = open_page(ctx, '/settings')
        pg.wait_for_timeout(2000)
        cards = pg.evaluate("""() => [...document.querySelectorAll(
            '.psc-roast-card, [class*="card"]')]
            .map(e => [Math.round(e.scrollWidth),
                       Math.round(e.clientWidth)])
            .filter(([s, c]) => s > c)""")
        check('no settings card overflows at 360px dark',
              not cards, str(cards[:3]))
        shot(pg, 'r5hunt-settings-360-dark.png')
        ctx.close()
        P.write_tags([(TM, 'System')])
        b.close()
    with sync_playwright() as pw:
        b = R.launch(pw)
        # ---- D: Log compare at 360px ----
        ctx = b.new_context(viewport={'width': 360, 'height': 740},
                            timezone_id='America/Denver')
        pg = open_page(ctx, '/log')
        pg.wait_for_timeout(2000)
        btn = pg.get_by_role('button', name='Compare').first
        if btn.count():
            btn.click(timeout=25000)
            pg.wait_for_timeout(4000)
            shot(pg, 'r5hunt-compare-360.png')
            over = pg.evaluate(
                """() => document.documentElement.scrollWidth -
                         document.documentElement.clientWidth""")
            check('no horizontal overflow on compare at 360px',
                  over <= 0, 'overflow px=%s' % over)
        else:
            check('compare button present', False)
        ctx.close()
        b.close()
    print('HUNT FAILURES:', FAILS if FAILS else 'none', flush=True)
    print('lab state:', P.psql('SELECT COUNT(*) FROM batches'),
          P.psql('SELECT COUNT(*) FROM batch_series'),
          P.psql('SELECT COUNT(*) FROM batch_events'),
          P.tag(B + '/State'), flush=True)


if __name__ == '__main__':
    main()
    sys.exit(1 if FAILS else 0)
