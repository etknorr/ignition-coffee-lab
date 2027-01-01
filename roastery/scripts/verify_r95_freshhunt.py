#!/usr/bin/env python3
"""Round 95 verification. Feature HUNT-745 playback
by BT (Artisan replayType). Fixes HUNT-746 ghost
generation cap, HUNT-747 aggregate backup caps at
every door, HUNT-748 ghost elapsed skip in Dropped
and Cooling, HUNT-749 latched ghost alarm kept on
regeneration, HUNT-750 junk alarm sets dropped by
name, HUNT-751 alarm note and staging minors,
HUNT-752 deviation and AUC guide dash at Drop,
HUNT-753 compare BT axis widens with offset.
Static guards, pure probes, live sequences, UI at
360 dark and 320 light, lab restore verified."""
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

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
SHOTS = LAB + '/r95-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
MODE_TAG = '[default]Roastery/PlaybackTriggerMode'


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
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-745 static: mode in library, builder, '
          'setup, backup spec',
          all(n in core and n in builder for n in (
              'HUNT-745', 'PLAYBACK_TRIGGER_TAG',
              'def playback_trigger_mode(',
              'def playback_aid_bt_text(',
              'def _playback_bt_read(',
              "('PlaybackTriggerMode', 'choice'"))
          and "mem('PlaybackTriggerMode', 'String', "
              "'Time'" in setup)
    view = json.load(open(VIEWS + '/SettingsPlayback'
                          '/view.json'))
    dd = find_all(view['root'], 'PbTriggerDropdown')
    ok = len(dd) == 1 and \
        dd[0]['type'] == 'ia.input.dropdown'
    if ok:
        bind = dd[0]['propConfig']['props.value'][
            'binding']
        ok = bind['config']['tagPath'] == MODE_TAG \
            and bind['config']['bidirectional'] \
            and [o['value'] for o in
                 dd[0]['props']['options']] == \
            ['Time', 'BT', 'Mixed']
    check('HUNT-745/985 static: trigger dropdown '
          'bound to root tag, Time/BT/Mixed options',
          ok, dd)
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    check('HUNT-746..753 static: fixes in library '
          'and builder',
          all(n in core and n in builder for n in (
              'HUNT-746', 'HUNT-747', 'HUNT-748',
              'HUNT-749', 'HUNT-750', 'HUNT-751',
              'HUNT-752', 'def _alarm_sets_scan(',
              'def _dash_post_drop_readouts(',
              'ALARM_DEFS_TEXT_MAX = 32768',
              'ALARM_SETS_TEXT_MAX = 262144'))
          and 'HUNT-753' in batches
          and 'HUNT-753' in builder)
    panel = json.load(open(VIEWS + '/BatchesPanel'
                           '/view.json'))
    charts = []
    for name in ('CompareChart', 'CompareChartPhone'):
        charts += find_all(panel['root'], name)
    check('HUNT-753 static: both compare charts on '
          'widened 120-490 BT axis, titles vertical',
          len(charts) == 2
          and all(
              c['props']['yAxis'][0]['min'] == 120
              and c['props']['yAxis'][0]['max'] == 490
              and c['props']['yAxis'][0]['title']
              ['rotation'] == -90
              for c in charts), panel['custom'])
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
rows = [(0, 5, 5, 390.0), (60, 5, 5, 250.0),
        (300, 6, 5, 300.0), (360, 6, 4, 320.0),
        (600, 6, 4, 400.0), (660, 6, 4, 420.0)]
res['evs'] = rc.build_background_events(rows, 630)
res['legacy'] = rc.build_background_events(
    [(0, 5, 5), (300, 6, 5)], 630)
res['junkbt'] = rc.build_background_events(
    [(0, 5, 5, 'hot'), (300, 6, 5, 0),
     (360, 6, 4, True), (420, 7, 4, 9999.0)], -1)
res['bt_read'] = [rc._playback_bt_read(v) for v in
                  (300, '300', True, 0, -5, 701, None)]  # HUNT-858 band 700
res['aid'] = [rc.playback_aid_bt_text('Fan', 6, 14.2),
              rc.playback_aid_bt_text('Drop', None, 0.2),
              rc.playback_aid_bt_text('Heat', 4, 10.0)]
res['read_junk_bt'] = rc._playback_event_read(
    {'t': 300, 'kind': 'Fan', 'level': 6,
     'bt': '300'})
res['read_bt'] = rc._playback_event_read(
    {'t': 300, 'kind': 'Fan', 'level': 6, 'bt': 301.5})
def _verdict(v):
    try:
        rc.validate_backup_settings(
            {'PlaybackTriggerMode': v})
        return 'ok'
    except Exception:
        return 'refused'
res['backup'] = [_verdict(v) for v in
                 ('BT', 'Time', 'bt', 1, True, None, '')]
RESULT = res
""")
    evs = out['evs']
    check('HUNT-745 pure: events stage ghost BT, drop '
          'interpolated',
          evs == [{'t': 300.0, 'kind': 'Fan', 'level': 6,
                   'bt': 300.0, 'from': 5},
                  {'t': 360.0, 'kind': 'Heat', 'level': 4,
                   'bt': 320.0, 'from': 5},
                  {'t': 630.0, 'kind': 'Drop',
                   'level': None, 'bt': 410.0}], evs)
    check('HUNT-745 pure: legacy rows stage no bt',
          all('bt' not in e for e in out['legacy'])
          and len(out['legacy']) == 2, out['legacy'])
    check('HUNT-745 pure: junk BT stages no bt, event '
          'still stages',
          len(out['junkbt']) == 3
          and all('bt' not in e for e in out['junkbt']),
          out['junkbt'])
    check('HUNT-745 pure: bt strict read',
          out['bt_read'] == [300.0, None, None, None,
                             None, None, None],
          out['bt_read'])
    check('HUNT-745 pure: aid degrees ceil, min 1',
          out['aid'] == ['In 15F: Fan 6', 'In 1F: Drop',
                         'In 10F: Heat 4'], out['aid'])
    check('HUNT-745 pure: junk bt loses trigger, not '
          'event',
          out['read_junk_bt'][4] is None
          and out['read_bt'][4] == 301.5, out)
    check('HUNT-745 pure: backup choice strict',
          out['backup'] == ['ok', 'ok', 'refused',
                            'refused', 'refused',
                            'refused', 'refused'],
          out['backup'])


def live_checks():
    R83.recover()
    P.write_tags([(MODE_TAG, 'BT')])
    try:
        out = probe(FAKE + """
res = {}
res['mode'] = rc.playback_trigger_mode()
res['backup_mode'] = rc.backup_settings().get(
    'PlaybackTriggerMode')
rc.reset_batch()
evs = [{'t': 600, 'kind': 'Fan', 'level': 6,
        'bt': 300.0},
       {'t': 660, 'kind': 'Heat', 'level': 4,
        'bt': 290.0},
       {'t': 720, 'kind': 'Drop', 'level': None,
        'bt': 415.0}]
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(evs)])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True),
                  ('TurningPointElapsedSec', 90),
                  ('FanLevel', 5), ('HeatLevel', 5)])
seq = []
def snap(tag):
    v = rc.read_members(['PlaybackText',
                         'PlaybackActive',
                         'FanLevel', 'HeatLevel'])
    seq.append([tag, v['PlaybackText'],
                v['PlaybackActive'], v['FanLevel'],
                v['HeatLevel']])
rc.evaluate_playback(280.0, 100); snap('beyond')
rc.evaluate_playback(286.0, 110); snap('aid')
rc.dismiss_prompt(); snap('dismissed')
rc.evaluate_playback(295.0, 120); snap('blocked')
rc.evaluate_playback(301.0, 130); snap('fan_due')
rc.dismiss_prompt()
rc.evaluate_playback(301.0, 140); snap('heat_due')
rc.dismiss_prompt()
rc.evaluate_playback(405.0, 150); snap('drop_aid')
rc.evaluate_playback(416.0, 160); snap('drop_due')
res['seq'] = seq
# Already passed at TP: due on first evaluation.
rc.reset_batch()
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(
        [{'t': 600, 'kind': 'Fan', 'level': 6,
          'bt': 300.0}])])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True),
                  ('TurningPointElapsedSec', 90)])
rc.evaluate_playback(320.0, 95)
res['passed'] = rc.read_members(
    ['PlaybackText'])['PlaybackText']
# Pre-TP fallback to time even past the BT.
rc.reset_batch()
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(
        [{'t': 60, 'kind': 'Fan', 'level': 6,
          'bt': 300.0}])])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True),
                  ('TurningPointElapsedSec', -1)])
rc.evaluate_playback(350.0, 30)
res['pretp_aid'] = rc.read_members(
    ['PlaybackText'])['PlaybackText']
rc.evaluate_playback(350.0, 60)
res['pretp_due'] = rc.read_members(
    ['PlaybackText'])['PlaybackText']
# Missing and junk bt fall back to time after TP.
for tag, ev in (('missing', {'t': 60, 'kind': 'Fan',
                            'level': 6}),
                ('junk', {'t': 60, 'kind': 'Fan',
                          'level': 6, 'bt': '300'})):
    rc.reset_batch()
    system.tag.writeBlocking(
        [rc.BACKGROUND_EVENTS_TAG],
        [system.util.jsonEncode([ev])])
    rc.write_members([('State', 'Roasting'),
                      ('PlaybackEnabled', True),
                      ('TurningPointElapsedSec', 90)])
    rc.evaluate_playback(350.0, 30)
    res[tag] = rc.read_members(
        ['PlaybackText'])['PlaybackText']
# Junk live temp: no BT firing, no throw.
rc.reset_batch()
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(
        [{'t': 600, 'kind': 'Fan', 'level': 6,
          'bt': 300.0}])])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True),
                  ('TurningPointElapsedSec', 90)])
for bad in (None, 'hot', float('nan'), True):
    rc.evaluate_playback(bad, 100)
res['junk_temp'] = rc.read_members(
    ['PlaybackText', 'PlaybackActive'])
RESULT = res
""")
        seq = dict((r[0], r[1]) for r in out['seq'])
        check('HUNT-745 live: mode reads BT, rides '
              'backup',
              out['mode'] == 'BT'
              and out['backup_mode'] == 'BT', out)
        check('HUNT-745 live: BT aid degrees, dismiss, '
              'non-monotonic block, order kept',
              seq['beyond'] == ''
              and seq['aid'] == 'In 14F: Fan 6'
              and seq['dismissed'] == ''
              and seq['blocked'] == ''
              and seq['fan_due'] == 'Background: Fan 6'
              and seq['heat_due'] == 'Background: Heat 4',
              out['seq'])
        check('HUNT-745 live: Drop by BT aid and due',
              seq['drop_aid'] == 'In 10F: Drop'
              and seq['drop_due'] ==
              'Background: Drop now', out['seq'])
        check('HUNT-745 live: Fan/Heat never written',
              all(r[3] == 5 and r[4] == 5
                  for r in out['seq']), out['seq'])
        check('HUNT-745 live: already passed at TP '
              'prompts at once',
              out['passed'] == 'Background: Fan 6', out)
        check('HUNT-745 live: pre-TP falls back to '
              'time',
              out['pretp_aid'] == 'In 30s: Fan 6'
              and out['pretp_due'] ==
              'Background: Fan 6', out)
        check('HUNT-745 live: missing/junk bt falls '
              'back to time',
              out['missing'] == 'In 30s: Fan 6'
              and out['junk'] == 'In 30s: Fan 6', out)
        check('HUNT-745 live: junk live temp inert',
              out['junk_temp']['PlaybackText'] == ''
              and not out['junk_temp']['PlaybackActive'],
              out)
        # Time mode regression plus junk mode tag.
        P.write_tags([(MODE_TAG, 'Time')])
        out2 = probe(FAKE + """
rc.reset_batch()
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(
        [{'t': 60, 'kind': 'Fan', 'level': 6,
          'bt': 300.0}])])
rc.write_members([('State', 'Roasting'),
                  ('PlaybackEnabled', True),
                  ('TurningPointElapsedSec', 90)])
rc.evaluate_playback(400.0, 30)
RESULT = rc.read_members(['PlaybackText'])[
    'PlaybackText']
""")
        check('HUNT-745 live: Time mode ignores BT',
              out2 == 'In 30s: Fan 6', out2)
        P.write_tags([(MODE_TAG, 'bt')])
        out3 = probe(FAKE + """
RESULT = rc.playback_trigger_mode()
""")
        check('HUNT-745 live: junk mode reads Time',
              out3 == 'Time', out3)
        # Backup apply round trip writes the root tag.
        out4 = probe(FAKE + """
pairs = rc.validate_backup_settings(
    {'PlaybackTriggerMode': 'BT'})
n = rc.apply_backup_settings(pairs)
RESULT = [n, rc.playback_trigger_mode()]
""")
        check('HUNT-745 live: backup apply writes root '
              'tag', out4 == [1, 'BT'], out4)
    finally:
        P.write_tags([(MODE_TAG, 'Time')])
        R83.recover()


GEO_JS = R94.GEO_JS


def ui_settings(pw, width, theme):
    tag = 'settings %d %s' % (width, theme.lower())
    R83.recover()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme), (MODE_TAG, 'Time')])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    picked = None
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1200})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(7000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        # Component paths are index paths; resolve
        # the trigger dropdown's path from its value
        # pill, then click by that path (R83 rule).
        dd_path = pg.evaluate("""() => {
          for (const e of document.querySelectorAll(
              '.iaDropdownCommon_value')) {
            if ((e.innerText || '').trim()
                === 'By time (elapsed)')
              return e.closest('[data-component-path]')
                .getAttribute('data-component-path');
          }
          return null;
        }""")
        assert dd_path, 'trigger dropdown not found'
        dd = pg.locator(
            '[data-component-path="%s"]' % dd_path).first
        dd.scroll_into_view_if_needed()
        pg.wait_for_timeout(800)
        dd.click(timeout=20000)
        pg.wait_for_timeout(1200)
        opt = pg.get_by_text('By BT (ghost temp)',
                             exact=True).last
        opt.click(timeout=20000)
        pg.wait_for_timeout(2000)
        picked = P.read_tags([MODE_TAG])[0] \
            if hasattr(P, 'read_tags') else \
            R81.tag(MODE_TAG)
        g = pg.evaluate(GEO_JS)
        dd.scroll_into_view_if_needed()
        pg.wait_for_timeout(600)
        pg.screenshot(
            path=SHOTS + '/r95-settings-%d-%s.png'
            % (width, theme.lower()))
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System'),
                      (MODE_TAG, 'Time')])
        R83.recover()
    check('HUNT-745 UI %s: trigger dropdown picks BT, '
          'section renders, fits width' % tag,
          picked == 'BT'
          and 'BACKGROUND PLAYBACK' in g['text']
          and 'By BT (ghost temp)' in g['text']
          and g['sw'] <= width + 1,
          (picked, g['sw'], g['text'][-800:]))
    offs = g['offs']
    check('HUNT-745 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def ui_roast_strip(pw):
    R83.recover()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark'),
                  (MODE_TAG, 'BT'),
                  (B + 'State', 'Roasting'),
                  (B + 'PlaybackEnabled', True),
                  (B + 'PlaybackText', 'In 14F: Fan 6'),
                  (B + 'PlaybackActive', True)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(BASE + '/',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(7000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS +
                      '/r95-roast-360-dark.png')
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System'),
                      (MODE_TAG, 'Time')])
        R83.recover()
    check('HUNT-745 UI roast 360 dark: BT aid on '
          'prompt strip, fits width',
          'In 14F: Fan 6' in g['text']
          and g['sw'] <= 361,
          (g['sw'], g['text'][:800]))


ALARM_FAKE = FAKE + """
class C: pass
def mk_alarm():
    s = C(); s.view = C(); s.view.custom = C()
    s.view.custom.alarmsDs = None
    s.view.custom.alarmCount = 0
    s.view.custom.alarmIdx = 0
    s.view.custom.alarmNote = ''
    s.view.custom.alarmSetsLabel = ''
    s.view.custom.alarmSetNote = ''
    return s
def ordinary(name):
    return {'name': name, 'enabled': True,
            'guard': 'None', 'offsetSec': 0,
            'source': 'BT', 'cond': '>=',
            'value': 430.0, 'message': 'm',
            'action': 'Banner'}
def set_table(s, defs):
    rc._save_alarm_defs(s, defs)
def ghost(dry, fc, drop):
    rc.write_members([('BgPhaseDrySec', dry),
                      ('BgPhaseFcSec', fc),
                      ('BgPhaseDropSec', drop)])
def stage_editor(name, message, idx=0):
    system.tag.writeBlocking(
        rc._ed_paths(),
        [idx, name, message, True, 'None', 0, 'BT',
         '>=', 430.0, 'Banner', -1, '', '', False,
         False])
def editor_staging():
    vals = system.tag.readBlocking(rc._ed_paths())
    return [v.value for v in vals]
def set_name(name):
    system.tag.writeBlocking(
        ['[default]Roastery/AlarmEditor/SetName'],
        [name])
"""


def fixer_ghost_checks():
    R83.recover()
    try:
        out = probe(ALARM_FAKE + """
res = {}
s = mk_alarm()
rc.reset_batch()
# A1: 100 table refuses, 97 lands exactly 100.
set_table(s, [ordinary('A%d' % i) for i in range(100)])
ghost(240, 510, 630)
rc.alarms_from_ghost(s)
res['cap_note'] = s.view.custom.alarmSetNote
res['cap_count'] = len(rc.alarm_definitions())
res['cap_backup'] = 'AlarmDefsJson' in rc.backup_settings()
set_table(s, [ordinary('A%d' % i) for i in range(97)])
rc.alarms_from_ghost(s)
res['fit_count'] = len(rc.alarm_definitions())
res['fit_backup'] = 'AlarmDefsJson' in rc.backup_settings()
# A3: Dropped and Cooling all-past set nothing.
for state in ('Dropped', 'Cooling'):
    set_table(s, [ordinary('User')])
    rc.write_members([('State', state),
                      ('StartTime', system.date.addSeconds(
                          system.date.now(), -700)),
                      ('AlarmText', ''),
                      ('AlarmActive', False)])
    seq = rc.read_members(['AlarmMessageSeq'])[
        'AlarmMessageSeq']
    rc.alarms_from_ghost(s)
    res[state] = [s.view.custom.alarmSetNote,
                  len(rc.alarm_definitions()),
                  rc.read_members(['AlarmText'])['AlarmText'],
                  rc.read_members(['AlarmMessageSeq'])[
                      'AlarmMessageSeq'] == seq]
# Complete prep unchanged: all three set.
rc.write_members([('State', 'Complete')])
rc.alarms_from_ghost(s)
res['complete_names'] = [d['name'] for d in
                         rc.alarm_definitions()]
# A4: latched Dry End survives regeneration.
rc.reset_batch()
set_table(s, [ordinary('User')])
ghost(240, 510, 630)
rc.write_members([('State', 'Roasting'),
                  ('StartTime', system.date.addSeconds(
                      system.date.now(), -100))])
rc.alarms_from_ghost(s)
rc.write_members([('StartTime', system.date.addSeconds(
    system.date.now(), -400))])
rc.evaluate_alarms()
res['latched_text'] = rc.read_members(
    ['AlarmText'])['AlarmText']
rc.alarms_from_ghost(s)
defs = rc.alarm_definitions()
res['regen_names'] = [d['name'] for d in defs]
res['regen_note'] = s.view.custom.alarmSetNote
res['regen_text'] = rc.read_members(
    ['AlarmText'])['AlarmText']
import json as _j
fired = _j.loads(rc.read_members(
    ['_AlarmFiredJson'])['_AlarmFiredJson'] or '[]')
keys = [rc._alarm_key(d) for d in defs]
res['orphans'] = [k for k in fired if k not in keys]
# A6: partial ghost names missing FC; elapsed
# partial names the passed phase.
rc.reset_batch()
set_table(s, [])
ghost(200, -1, 600)
rc.alarms_from_ghost(s)
res['partial_note'] = s.view.custom.alarmSetNote
res['partial_names'] = [d['name'] for d in
                        rc.alarm_definitions()]
set_table(s, [])
ghost(240, 510, 630)
rc.write_members([('State', 'Roasting'),
                  ('StartTime', system.date.addSeconds(
                      system.date.now(), -400))])
rc.alarms_from_ghost(s)
res['passed_note'] = s.view.custom.alarmSetNote
res['passed_names'] = [d['name'] for d in
                       rc.alarm_definitions()]
RESULT = res
""")
    finally:
        P.write_tags([(B + 'State', 'Idle')])
        R83.recover()
    check('HUNT-746 live: ghost generation refuses '
          'over 100, table backup-valid',
          '103 alarms is over the 100 limit'
          in out['cap_note']
          and out['cap_count'] == 100
          and out['cap_backup']
          and out['fit_count'] == 100
          and out['fit_backup'], out)
    check('HUNT-748 live: Dropped and Cooling '
          'generation skips elapsed, no latch/toast',
          all('already passed' in out[st][0]
              and out[st][1] == 1 and out[st][2] == ''
              and out[st][3]
              for st in ('Dropped', 'Cooling')), out)
    check('HUNT-748 live: Complete generation still '
          'preps all three',
          out['complete_names'][-3:] == [
              'Ghost Dry End', 'Ghost FC Start',
              'Ghost Drop'], out)
    check('HUNT-749 live: latched ghost alarm kept '
          'on regeneration, banner stands, no orphan',
          'Ghost Dry End at 4:00' in out['latched_text']
          and 'Ghost Dry End' in out['regen_names']
          and 'Kept latched Ghost Dry End'
          in out['regen_note']
          and 'Ghost Dry End at 4:00' in out['regen_text']
          and out['orphans'] == [], out)
    check('HUNT-751 live: partial ghost names missing '
          'and passed phases',
          'No FC Start in the ghost' in out['partial_note']
          and out['partial_names'] == [
              'Ghost Dry End', 'Ghost Drop']
          and 'Ghost Dry End already passed'
          in out['passed_note']
          and out['passed_names'] == [
              'Ghost FC Start', 'Ghost Drop'], out)


def fixer_aggregate_checks():
    R83.recover()
    try:
        out = probe(ALARM_FAKE + """
res = {}
s = mk_alarm()
rc.reset_batch()
maxdef = ordinary('N' * 200)
maxdef['message'] = 'M' * 500
# Editor add: largest table one max row cannot join.
defs = []
while len(system.util.jsonEncode(defs + [maxdef])) <= 32768:
    defs.append(dict(maxdef))
set_table(s, defs)
res['add_base'] = [len(defs),
                   len(system.util.jsonEncode(defs))]
stage_editor('N' * 200, 'M' * 500)
rc.alarm_editor_add(s)
res['add_note'] = s.view.custom.alarmNote
res['add_count'] = len(rc.alarm_definitions())
res['add_backup'] = 'AlarmDefsJson' in rc.backup_settings()
# Editor save: growing the small row crosses.
set_table(s, defs + [ordinary('small')])
stage_editor('N' * 200, 'M' * 500, idx=len(defs))
rc.alarm_editor_save(s)
res['save_note'] = s.view.custom.alarmNote
res['save_row'] = rc.alarm_definitions()[-1]['name']
# Generation size refusal under the count cap.
ghost(240, 510, 630)
rc.alarms_from_ghost(s)
res['gen_note'] = s.view.custom.alarmSetNote
res['gen_count'] = len(rc.alarm_definitions())
# Set save aggregate: fill sets until one more crosses.
row = ordinary('S')
row['message'] = 'x' * 120
table = [dict(row) for _i in range(40)]
set_table(s, table)
sets = []
while len(system.util.jsonEncode(
        sets + [{'name': 'T%d' % len(sets),
                 'defs': table}])) <= 262144:
    sets.append({'name': 'T%d' % len(sets),
                 'defs': table})
system.tag.writeBlocking([rc.ALARM_SETS_TAG],
                         [system.util.jsonEncode(sets)])
res['sets_base'] = [len(sets),
                    len(system.util.jsonEncode(sets))]
set_name('OneMore')
rc.alarm_set_save(s)
res['set_note'] = s.view.custom.alarmSetNote
res['set_count'] = len(rc.alarm_sets())
res['set_backup'] = 'AlarmSetsJson' in rc.backup_settings()
# Set save from over-count table names the cause.
set_table(s, [ordinary('A%d' % i) for i in range(101)])
set_name('Over')
rc.alarm_set_save(s)
res['over_note'] = s.view.custom.alarmSetNote
RESULT = res
""")
    finally:
        R83.recover()
        P.write_tags([('[default]Roastery/AlarmSetsJson',
                       '[]')])
    check('HUNT-747 live: editor add refuses past '
          'aggregate text cap, backup carries table',
          out['add_note'].startswith('Not added:')
          and '32768' in out['add_note']
          and out['add_count'] == out['add_base'][0]
          and out['add_backup'], out)
    check('HUNT-747 live: editor save refuses growth '
          'past aggregate cap, row unchanged',
          out['save_note'].startswith('Not saved:')
          and out['save_row'] == 'small', out)
    check('HUNT-747 live: ghost generation refuses '
          'past aggregate size under count cap',
          'Ghost alarms not set' in out['gen_note']
          and '32768' in out['gen_note']
          and out['gen_count'] == out['add_base'][0] + 1,
          out)
    check('HUNT-747 live: set save refuses past sets '
          'aggregate cap, backup carries sets',
          out['set_note'].startswith('Not saved:')
          and '262144' in out['set_note']
          and out['set_count'] == out['sets_base'][0]
          and out['set_backup'], out)
    check('HUNT-746 live: set save over-count note '
          'names count, not junk definition',
          '101 alarms is over the 100 limit'
          in out['over_note'], out)


def fixer_sets_checks():
    R83.recover()
    try:
        out = probe(ALARM_FAKE + """
import json as _j
res = {}
s = mk_alarm()
rc.reset_batch()
good = {'name': 'Good', 'defs': [ordinary('One')]}
big = {'name': 'Big',
       'defs': [ordinary('B%d' % i) for i in range(150)]}
junkdef = {'name': ['x'], 'enabled': True,
           'guard': 'Bogus', 'offsetSec': 'abc',
           'source': 'ror', 'cond': '=', 'value': 1,
           'message': 'm', 'action': 'message'}
junk = {'name': 'Junk', 'defs': [junkdef]}
also = {'name': 'Also',
        'defs': [ordinary('Two'), ordinary('Three')]}
system.tag.writeBlocking(
    [rc.ALARM_SETS_TAG],
    [system.util.jsonEncode([good, big, junk, also])])
res['names'] = [e['name'] for e in rc.alarm_sets()]
res['label'] = rc.alarm_sets_label()
set_table(s, [ordinary('Standing')])
set_name('Big')
rc.alarm_set_load(s)
res['big_note'] = s.view.custom.alarmSetNote
res['big_table'] = [d['name'] for d in
                    rc.alarm_definitions()]
set_name('Good')
rc.alarm_set_load(s)
res['good_note'] = s.view.custom.alarmSetNote
res['good_table'] = [d['name'] for d in
                     rc.alarm_definitions()]
settings = rc.backup_settings()
res['backup_sets'] = settings.get('AlarmSetsJson') or ''
# 51 valid sets: 51st named, delete rewrites honestly.
many = [{'name': 'S%02d' % i, 'defs': []}
        for i in range(51)]
system.tag.writeBlocking([rc.ALARM_SETS_TAG],
                         [system.util.jsonEncode(many)])
res['many_count'] = len(rc.alarm_sets())
res['many_label'] = rc.alarm_sets_label()
set_name('S00')
rc.alarm_set_delete(s)
res['many_delete_note'] = s.view.custom.alarmSetNote
res['many_after'] = len(rc.alarm_sets())
# Typed name honesty.
system.tag.writeBlocking([rc.ALARM_SETS_TAG], ['[]'])
for tag, nm in (('long', 'x' * 101), ('blank', '  '),
                ('comma', 'A, B')):
    set_name(nm)
    rc.alarm_set_save(s)
    res[tag + '_save'] = s.view.custom.alarmSetNote
    rc.alarm_set_load(s)
    res[tag + '_load'] = s.view.custom.alarmSetNote
# Comma/newline staged name label sanitized.
weird = {'name': 'A, B\\nC', 'defs': [ordinary('One')]}
system.tag.writeBlocking([rc.ALARM_SETS_TAG],
                         [system.util.jsonEncode([weird])])
res['weird_label'] = rc.alarm_sets_label()
# Singular save/delete notes.
system.tag.writeBlocking([rc.ALARM_SETS_TAG], ['[]'])
set_table(s, [ordinary('One')])
set_name('Solo')
rc.alarm_set_save(s)
res['solo_save'] = s.view.custom.alarmSetNote
rc.alarm_set_delete(s)
res['solo_delete'] = s.view.custom.alarmSetNote
# Empty set load clears staging; Add cannot resurrect.
empty = {'name': 'Empty', 'defs': []}
system.tag.writeBlocking([rc.ALARM_SETS_TAG],
                         [system.util.jsonEncode([empty])])
set_table(s, [ordinary('Stale')])
stage_editor('Stale', 'old message', idx=0)
set_name('Empty')
rc.alarm_set_load(s)
res['empty_staging'] = editor_staging()
res['empty_count'] = len(rc.alarm_definitions())
rc.alarm_editor_add(s)
res['empty_added'] = [(d['name'], d['message'])
                      for d in rc.alarm_definitions()]
# Startup over empty table clears staging.
set_table(s, [])
stage_editor('Stale', 'old message', idx=0)
rc.alarms_startup(s)
res['startup_staging'] = editor_staging()
RESULT = res
""")
    finally:
        R83.recover()
        P.write_tags([('[default]Roastery/AlarmSetsJson',
                       '[]'),
                      ('[default]Roastery/AlarmEditor/'
                       'SetName', '')])
    check('HUNT-750 live: junk and 150-def sets dropped '
          'by name, valid sets survive',
          out['names'] == ['Good', 'Also']
          and 'Ignored invalid alarm sets: Big, Junk'
          in out['label'], out)
    check('HUNT-750 live: invalid set load refused by '
          'name, table untouched, backup carries valid',
          'Alarm set Big is invalid and was not loaded'
          in out['big_note']
          and out['big_table'] == ['Standing']
          and out['good_table'] == ['One']
          and 'Good' in out['backup_sets']
          and 'Also' in out['backup_sets']
          and 'Big' not in out['backup_sets'], out)
    check('HUNT-750 live: 51st set named ignored, '
          'delete rewrite names the drop',
          out['many_count'] == 50
          and 'S50' in out['many_label']
          and 'Dropped invalid alarm set: S50'
          in out['many_delete_note']
          and out['many_after'] == 49, out)
    check('HUNT-751 live: long, blank and comma set '
          'names refused honestly',
          'Set name too long (101 chars, limit 100)'
          in out['long_save']
          and 'too long' in out['long_load']
          and out['blank_save'] == 'Type a set name first.'
          and 'cannot contain commas' in out['comma_save'],
          out)
    check('HUNT-751 live: label sanitizes comma and '
          'newline names, singular notes',
          'A B C (1)' in out['weird_label']
          and '\n' not in out['weird_label']
          and '(1 alarm)' in out['solo_save']
          and '(1 alarm)' in out['solo_delete']
          and '(1 alarm)' in out['good_note'], out)
    check('HUNT-751 live: empty load and startup clear '
          'staging, Add does not resurrect',
          out['empty_staging'][1] == ''
          and out['empty_staging'][2] == ''
          and out['empty_count'] == 0
          and out['empty_added'] == [['Alarm', '']]
          and out['startup_staging'][1] == ''
          and out['startup_staging'][2] == '', out)


def fixer_deviation_checks():
    R83.recover()
    try:
        out = probe(ALARM_FAKE + """
import json as _j
res = {}
pts = [[t, 200.0 + t / 3.0] for t in range(0, 631, 10)]
system.tag.writeBlocking(
    ['[default]Roastery/BackgroundCurveJson'],
    [_j.dumps(pts)])
now = system.date.now()
rc.write_members([('State', 'Roasting'),
                  ('StartTime', system.date.addSeconds(
                      now, -300))])
rc.update_bg_deviation(320.0, 300, 25.0)
res['roasting'] = rc.read_members(
    ['BgDeviationText'])['BgDeviationText']
res['roasting_ror'] = system.tag.readBlocking(
    ['[default]Roastery/BgRorDeviationText'])[0].value
for state in ('Dropped', 'Cooling'):
    rc.write_members([('State', state),
                      ('AucGuideElapsedSec', 704)])
    rc.update_bg_deviation(320.0, 400, 25.0)
    rc.update_live_auc(25.0)
    res[state] = [
        rc.read_members(['BgDeviationText',
                         'AucGuideElapsedSec']),
        system.tag.readBlocking(
            ['[default]Roastery/BgRorDeviationText']
            )[0].value]
# Complete tick dashes frozen values.
rc.write_members([('State', 'Complete'),
                  ('BgDeviationText', '+9.9 F'),
                  ('AucGuideElapsedSec', 704)])
system.tag.writeBlocking(
    ['[default]Roastery/BgRorDeviationText'],
    ['+9.9 F/min'])
rc._live_analytics(300.0, system.date.now().getTime(),
                   25.0)
res['complete'] = [
    rc.read_members(['BgDeviationText',
                     'AucGuideElapsedSec']),
    system.tag.readBlocking(
        ['[default]Roastery/BgRorDeviationText']
        )[0].value]
# Back to Roasting recomputes (Undo Drop shape).
rc.write_members([('State', 'Roasting')])
rc.update_bg_deviation(320.0, 300, 25.0)
res['again'] = rc.read_members(
    ['BgDeviationText'])['BgDeviationText']
RESULT = res
""")
    finally:
        P.write_tags([(B + 'State', 'Idle')])
        R83.recover()
    check('HUNT-752 live: deviation reads while '
          'Roasting and again after Undo Drop shape',
          out['roasting'] == '+20.0 F'
          and out['again'] == '+20.0 F', out)
    check('HUNT-752 live: deviation, ghost RoR and AUC '
          'guide dash in Dropped and Cooling',
          all(out[st][0]['BgDeviationText'] == '--'
              and out[st][0]['AucGuideElapsedSec'] == -1
              and out[st][1] == '--'
              for st in ('Dropped', 'Cooling')), out)
    check('HUNT-752 live: Complete shows dash, never '
          'frozen Finish values',
          out['complete'][0]['BgDeviationText'] == '--'
          and out['complete'][0]['AucGuideElapsedSec'] == -1
          and out['complete'][1] == '--', out)


def fixer_compare_checks():
    R83.recover()
    R83.curve_doc(8891, 'R95 Cmp', 0)
    R83.curve_doc(8892, 'R95 Cmp', 5)
    try:
        out = probe(ALARM_FAKE + """
res = {}
rows, caption, refs, info = rb.compare_dataset(
    [('A', 8891), ('B', 8892)],
    offsets={'A': 30, 'B': -30})
res['axis'] = [info['axis_min'], info['axis_max']]
res['caption'] = caption
res['metrics'] = info['metrics']
res['rmse'] = info['rmse']
rows2, caption2, refs2, info2 = rb.compare_dataset(
    [('A', 8891), ('B', 8892)])
res['axis_plain'] = [info2['axis_min'],
                     info2['axis_max']]
res['rmse_plain'] = info2['rmse']
rows3, caption3, refs3, info3 = rb.compare_dataset(
    [('A', 8891), ('B', 8892)],
    offsets={'C': 30})
res['axis_unchosen'] = [info3['axis_min'],
                        info3['axis_max']]
s = mk_alarm()
c = s.view.custom
c.cmpA, c.cmpB, c.cmpC = 8891, 8892, 0
c.cmpShowA = c.cmpShowB = c.cmpShowC = True
c.cmpOffA, c.cmpOffB, c.cmpOffC = 30, -30, 0
rb.build_compare(s)
res['built_caption'] = c.compareCaption
RESULT = res
""")
    finally:
        R83.recover()
    check('HUNT-753 live: widened axis covers the '
          'largest staged offset in every shape',
          out['axis'] == [120, 490]
          and out['axis_plain'] == [120, 490]
          and out['axis_unchosen'] == [120, 490], out)
    check('HUNT-753 live: caption names axis and '
          'offset, metrics and RMSE unchanged',
          'BT axis 120-490F' in out['caption']
          and 'BT axis 120-490F' in out['built_caption']
          and ['Offset', '+30F', '-30F', '--']
          in out['metrics']
          and out['rmse'] == out['rmse_plain']
          and 'BT offset A +30F, B -30F' in out['caption'],
          out)


def ui_compare(pw, width, theme):
    tag = 'compare %d %s' % (width, theme.lower())
    R83.recover()
    R83.curve_doc(8891, 'R95 Cmp', 0)
    R83.curve_doc(8892, 'R95 Cmp', 5)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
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
        for _ in range(3):
            btns = R81._buttons(pg)
            plus = [b for b in btns if b['t'] == 'B +']
            if plus:
                R83._click(pg, plus[0])
                pg.wait_for_timeout(1500)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/r95-compare-%d-%s.png'
                      % (width, theme.lower()),
                      full_page=True)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System')])
        R83.recover()
    check('HUNT-753 UI %s: offset compare renders, '
          'caption names offset, fits width' % tag,
          'BT offset B +3F' in g['text']
          and 'RMSE BT' in g['text']
          and g['sw'] <= width + 1,
          (g['sw'], g['text'][-800:]))
    offs = g['offs']
    check('HUNT-753 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def ui_settings_alarms(pw):
    R83.recover()
    import json as _json
    junk = [{'name': 'Good', 'defs': []},
            {'name': 'Big', 'defs': [
                {'name': 'x'} for _i in range(150)]}]
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'Dark'),
                  ('[default]Roastery/AlarmSetsJson',
                   _json.dumps(junk))])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': 360, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(7000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r95-settings-alarms-360-dark.png',
            full_page=True)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System'),
                      ('[default]Roastery/AlarmSetsJson',
                       '[]')])
        R83.recover()
    check('HUNT-750 UI settings 360 dark: invalid set '
          'named on label, fits width',
          'Ignored invalid alarm set: Big' in g['text']
          and g['sw'] <= 361,
          (g['sw'], g['text'][-800:]))


def restore_lab():
    P.write_tags([(B + 'State', 'Idle')])
    R83.recover()
    time.sleep(2)
    P.psql('DELETE FROM batch_events WHERE '
           'batch_number BETWEEN 1042 AND 1048')
    P.write_tags([
        ('[default]Roastery/AppSettings/ThemeMode',
         'System'),
        (MODE_TAG, 'Time'),
        ('[default]Roastery/AlarmSetsJson', '[]'),
        ('[default]Roastery/AlarmEditor/SetName', ''),
        (B + 'AlarmDefsJson', R81.ALARM_BASELINE),
        (B + 'PlaybackEnabled', True),
        (B + 'SimSeeking', False),
        (B + 'CompareAlignEvent', 'charge'),
        (B + 'SeriesCaptureMode', 'Library'),
        (B + 'PressCaptureMode', 'Group'),
        ('[default]Roastery/ProjectionLineText',
         'Proj: --'),
        ('[default]Roastery/PhaseGainLineText',
         'Dry -- \u00b7 Mai -- \u00b7 Dev --'),
        ('[default]Roastery/BgRorDeviationText', '--'),
        (B + 'BgDeviationText', '--'),
        (B + 'RoRDeltaSpanSec', 20),
        (B + 'AucBegin', 'TP'),
        (B + 'ChargeWeightG', 200.0),
        ('[default]Roastery/PlanCorridorF', 5.0),
        (B + 'PhaseFromBg', False),
        ('[default]Roastery/AucTargetFromBg', False),
        ('[default]Roastery/LastBackupBatchCount', 0),
        ('[default]Roastery/DiscardUnsavedArmed', False),
        ('[default]Roastery/AbortArmed', False),
        (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5),
        (B + 'BgPhaseDrySec', -1),
        (B + 'BgPhaseFcSec', -1),
        (B + 'BgPhaseDropSec', -1)]
        + [(B + 'CustomEvent%dName' % i, '')
           for i in (1, 2, 3, 4)]
        + [(B + 'CustomEvent%dKind' % i, '')
           for i in (1, 2, 3, 4)]
        + [(B + 'CustomEvent%dEnabled' % i, True)
           for i in (1, 2, 3, 4)]
        + [('[default]Roastery/PressSlots/Slot%02d' % i,
            '') for i in range(16)])
    # Editor staging back to baseline alarm 1 and
    # LastBackupAt unset, through the library.
    probe(ALARM_FAKE + """
s = mk_alarm()
rc.alarms_startup(s)
system.tag.writeBlocking(
    ['[default]Roastery/LastBackupAt'], [None])
RESULT = 1
""")
    time.sleep(0.6)


def restore_check():
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [
        '[default]Roastery/AlarmSetsJson',
        '[default]Roastery/AlarmEditor/SetName',
        B + 'AlarmDefsJson', MODE_TAG,
        B + 'PlaybackEnabled', B + 'SimSeeking',
        B + 'CompareAlignEvent',
        B + 'SeriesCaptureMode', B + 'PressCaptureMode',
        '[default]Roastery/ProjectionLineText',
        '[default]Roastery/PhaseGainLineText',
        '[default]Roastery/BgRorDeviationText',
        B + 'RoRDeltaSpanSec', B + 'AucBegin',
        B + 'ChargeWeightG',
        '[default]Roastery/PlanCorridorF',
        B + 'PhaseFromBg',
        '[default]Roastery/AucTargetFromBg',
        '[default]Roastery/LastBackupAt',
        '[default]Roastery/LastBackupBatchCount',
        '[default]Roastery/DiscardUnsavedArmed',
        '[default]Roastery/AbortArmed',
        B + 'State', B + 'BatchNumber',
        B + 'BgPhaseDrySec', B + 'BgPhaseFcSec',
        B + 'BgPhaseDropSec']
    vals = dict(zip(paths, R81.read_tags(paths)))
    press = R81.read_tags(
        ['[default]Roastery/PressSlots/Slot%02d' % i
         for i in range(16)])
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    ok = (counts == R81.BASE_COUNTS
          and str(nums).strip() == '1042,1043,1044,'
          '1045,1046,1047,1048'
          and vals['[default]Roastery/AlarmSetsJson']
          == '[]'
          and vals['[default]Roastery/AlarmEditor/'
                   'SetName'] == ''
          and vals[B + 'AlarmDefsJson']
          == R81.ALARM_BASELINE
          and vals[MODE_TAG] == 'Time'
          and vals[B + 'PlaybackEnabled'] is True
          and vals[B + 'SimSeeking'] is False
          and vals[B + 'CompareAlignEvent'] == 'charge'
          and vals[B + 'SeriesCaptureMode'] == 'Library'
          and vals[B + 'PressCaptureMode'] == 'Group'
          and vals['[default]Roastery/'
                   'ProjectionLineText'] == 'Proj: --'
          and 'Dry --' in vals[
              '[default]Roastery/PhaseGainLineText']
          and vals['[default]Roastery/'
                   'BgRorDeviationText'] == '--'
          and vals[B + 'RoRDeltaSpanSec'] == 20
          and vals[B + 'AucBegin'] == 'TP'
          and float(vals[B + 'ChargeWeightG']) == 200.0
          and float(vals['[default]Roastery/'
                         'PlanCorridorF']) == 5.0
          and vals[B + 'PhaseFromBg'] is False
          and vals['[default]Roastery/'
                   'AucTargetFromBg'] is False
          and vals['[default]Roastery/LastBackupAt']
          is None
          and vals['[default]Roastery/'
                   'LastBackupBatchCount'] == 0
          and vals['[default]Roastery/'
                   'DiscardUnsavedArmed'] is False
          and vals['[default]Roastery/AbortArmed']
          is False
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[B + 'BgPhaseDrySec'] == -1
          and vals[B + 'BgPhaseFcSec'] == -1
          and vals[B + 'BgPhaseDropSec'] == -1
          and all(v == '' for v in press)
          and all(v == '' for v in customs))
    check('lab restore: counts, batches, tags, ghost '
          'cleared, Idle 1042', ok,
          (counts, nums, vals, press, customs))



def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        live_checks()
        fixer_ghost_checks()
        fixer_aggregate_checks()
        fixer_sets_checks()
        fixer_deviation_checks()
        fixer_compare_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark')
            ui_roast_strip(pw)
            ui_settings(pw, 320, 'Light')
            ui_compare(pw, 360, 'Dark')
            ui_compare(pw, 320, 'Light')
            ui_settings_alarms(pw)
        restore_lab()
        restore_check()
    finally:
        R81.probe_teardown()
    print('R95 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
