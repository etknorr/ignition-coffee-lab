#!/usr/bin/env python3
"""Round 94 verification. Features HUNT-731 alarm sets
and HUNT-732 alarms from ghost. Static guards, pure
probes, live tag round trips, Settings UI clicks at
360 dark and 320 light."""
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
SHOTS = LAB + '/r94-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE

SETS_TAG = '[default]Roastery/AlarmSetsJson'
SETNAME_TAG = '[default]Roastery/AlarmEditor/SetName'
DEFS_TAG = '[default]Roastery/CurrentBatch/AlarmDefsJson'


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
    check('HUNT-731 static: alarm sets in library, '
          'builder and setup',
          all(n in core and n in builder for n in (
              'HUNT-731', 'def alarm_sets(',
              'def alarm_set_save(',
              'def alarm_set_load(',
              'def alarm_set_delete(',
              'def _validate_alarm_sets_text(',
              'AlarmSetsJson'))
          and "mem('AlarmSetsJson'" in setup
          and "mem('SetName'" in setup)
    check('HUNT-732 static: ghost alarms in library '
          'and builder',
          all(n in core and n in builder for n in (
              'HUNT-732', 'def ghost_alarm_defs(',
              'def alarms_from_ghost(')))
    view = json.load(open(VIEWS + '/SettingsAlarms/view.json'))
    for name in ('AlSetSaveButton', 'AlSetLoadButton',
                 'AlSetDeleteButton', 'AlGhostButton'):
        btns = find_all(view['root'], name)
        check('HUNT-731 static: %s native button' % name,
              len(btns) == 1
              and btns[0]['type'] == 'ia.input.button',
              btns)
    check('HUNT-731 static: set custom props default',
          view['custom'].get('alarmSetsLabel') == ''
          and view['custom'].get('alarmSetNote') == '',
          view['custom'])
    R81.scratch_build_check()


def pure_checks():
    out = probe(FAKE + """
res = {}
res['ghost'] = rc.ghost_alarm_defs(240, 510, 630)
res['ghost_partial'] = rc.ghost_alarm_defs(
    None, 510, 500)
res['ghost_junk'] = rc.ghost_alarm_defs(
    '240', True, float('nan'))
res['ghost_none'] = rc.ghost_alarm_defs(-1, -1, -1)
res['names'] = [rc._alarm_set_name(v) for v in
                ('  Espresso ', '', '   ', None, 42,
                 'x' * 101)]
# Backup validator: good set passes, junk refuses.
good = [{'name': 'A', 'defs': [
    {'name': 'Hi', 'enabled': True, 'guard': 'None',
     'offsetSec': 0, 'source': 'BT', 'cond': '>=',
     'value': 430, 'message': 'm',
     'action': 'Banner'}]}]
import json as _j
def _verdict(v):
    try:
        rc._validate_alarm_sets_text(_j.dumps(v))
        return 'ok'
    except Exception as e:
        return 'refused'
res['valid'] = _verdict(good)
res['dup'] = _verdict(good + [{'name': 'a',
                               'defs': []}])
res['baddef'] = _verdict(
    [{'name': 'B', 'defs': [{'name': 'x'}]}])
res['notlist'] = _verdict({'name': 'B'})
res['empty'] = _verdict([])
RESULT = res
""")
    g = out['ghost']
    check('HUNT-732 pure: ghost alarms generated',
          [d['name'] for d in g] == [
              'Ghost Dry End', 'Ghost FC Start',
              'Ghost Drop']
          and [d['value'] for d in g] == [240.0, 510.0,
                                          630.0]
          and all(d['guard'] == 'Charge'
                  and d['source'] == 'Time'
                  and d['action'] == 'Message'
                  for d in g), out)
    check('HUNT-732 pure: partial and junk drop by '
          'name, order enforced',
          [d['name'] for d in out['ghost_partial']]
          == ['Ghost FC Start']
          and out['ghost_junk'] == []
          and out['ghost_none'] == [], out)
    check('HUNT-731 pure: set name normalization',
          out['names'] == ['Espresso', '', '', '', '',
                           ''], out)
    check('HUNT-731 pure: backup validator verdicts',
          out['valid'] == 'ok'
          and out['dup'] == 'refused'
          and out['baddef'] == 'refused'
          and out['notlist'] == 'refused'
          and out['empty'] == 'ok', out)


def hunter_b_checks():
    out = probe(FAKE + """
res = {}
minimal = {'name': 'M', 'enabled': True, 'value': 420,
           'message': 'm', 'action': 'Message'}
editor_shape = {'name': 'M', 'enabled': True,
                'guard': 'None', 'offsetSec': 0,
                'source': 'BT', 'cond': '>=',
                'value': 420.0, 'message': 'm',
                'action': 'Message'}
res['key_same'] = (rc._alarm_key(minimal)
                   == rc._alarm_key(editor_shape))
frac = dict(editor_shape, offsetSec=420.9)
trunc = dict(editor_shape, offsetSec=420)
res['key_frac'] = (rc._alarm_key(frac)
                   == rc._alarm_key(trunc))
charge = dict(editor_shape, guard='Charge')
res['key_guard'] = (rc._alarm_key(charge)
                    == rc._alarm_key(editor_shape))
RESULT = res
""")
    check('HUNT-733 pure: latch key normalized '
          'across shapes',
          out['key_same'] and out['key_frac']
          and out['key_guard'], out)


def hunter_a_checks():
    out = probe(FAKE + """
res = {}
doc = {'events': {'fcStart': {'t': True},
                  'dryEnd': {'t': 999999},
                  'drop': {'t': 630}}}
res['events'] = rb._compare_events(doc)
rows = rb.compare_metrics_rows(
    [{'slot': 'A', 'number': 1, 'bean': 'X',
      'doc': {'totalSec': 0.4,
              'events': {'drop': {'t': 0.4,
                                  'tempF': 415}}}}],
    {})
res['rows'] = dict((r[0], r[1:]) for r in rows)
res['basis_bool'] = (
    rb._auc_basis({'aucDetail': {'baseF': True}})
    == rb._auc_basis({'aucDetail': {}}))
RESULT = res
""")
    check('HUNT-742 pure: bool and huge stamps '
          'read absent in alignment',
          out['events']['fcStart'] is None
          and out['events']['dryEnd'] is None
          and out['events']['drop'] == 630.0, out)
    check('HUNT-744 pure: sub-precision durations '
          'dash, bool baseF basis matches absent',
          out['rows']['Total'][0] == '--'
          and out['rows']['Drop'][0] == '--'
          and out['basis_bool'], out)


def live_checks():
    R83.recover()
    orig_defs = P.read_tags([DEFS_TAG])[0]
    try:
        out = probe(FAKE + """
import json as _j
class C: pass
s = C(); s.view = C(); s.view.custom = C()
s.view.custom.alarmsDs = None
s.view.custom.alarmCount = 0
s.view.custom.alarmIdx = 0
s.view.custom.alarmNote = ''
s.view.custom.alarmSetsLabel = ''
s.view.custom.alarmSetNote = ''
res = {}
base_defs = rc.alarm_definitions()
res['base_count'] = len(base_defs)
# Save a set from the standing table.
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    ['R94 Set'])
rc.alarm_set_save(s)
res['label'] = s.view.custom.alarmSetsLabel
res['note'] = s.view.custom.alarmSetNote
# Wipe the table, load the set back.
rc._save_alarm_defs(s, [])
res['wiped'] = len(rc.alarm_definitions())
rc.alarm_set_load(s)
res['loaded'] = len(rc.alarm_definitions())
res['load_note'] = s.view.custom.alarmSetNote
# Ghost alarms replace prior Ghost alarms only.
rc.write_members([('BgPhaseDrySec', 240),
                  ('BgPhaseFcSec', 510),
                  ('BgPhaseDropSec', 630)])
rc.alarms_from_ghost(s)
names1 = [d['name'] for d in rc.alarm_definitions()]
rc.write_members([('BgPhaseDrySec', 250)])
rc.alarms_from_ghost(s)
defs2 = rc.alarm_definitions()
res['ghost_names'] = [d['name'] for d in defs2]
res['ghost_dry_value'] = [
    d['value'] for d in defs2
    if d['name'] == 'Ghost Dry End']
res['kept_base'] = len(
    [d for d in defs2
     if not d['name'].startswith('Ghost ')])
# No ghost staged refuses, writes nothing.
rc.write_members([('BgPhaseDrySec', -1),
                  ('BgPhaseFcSec', -1),
                  ('BgPhaseDropSec', -1)])
before = len(rc.alarm_definitions())
rc.alarms_from_ghost(s)
res['refused_note'] = s.view.custom.alarmSetNote
res['refused_count'] = (
    before, len(rc.alarm_definitions()))
# Delete the set, loading it then refuses by name.
rc.alarm_set_delete(s)
res['after_delete_label'] = s.view.custom.alarmSetsLabel
rc.alarm_set_load(s)
res['load_gone_note'] = s.view.custom.alarmSetNote
# Backup round trip carries the sets member.
system.tag.writeBlocking(
    ['[default]Roastery/AlarmEditor/SetName'],
    ['R94 Backup'])
rc.alarm_set_save(s)
settings = rc.backup_settings()
res['backup_has_sets'] = 'AlarmSetsJson' in settings
pairs = dict(rc.validate_backup_settings(
    {'AlarmSetsJson': settings.get('AlarmSetsJson')}))
res['backup_pairs'] = 'AlarmSetsJson' in pairs
rc.alarm_set_delete(s)
RESULT = res
""")
    finally:
        R83.recover()
        P.write_tags([(SETS_TAG, '[]'),
                      (SETNAME_TAG, ''),
                      (DEFS_TAG, orig_defs)])
    check('HUNT-731 live: save, wipe, load round trip',
          out['wiped'] == 0
          and out['loaded'] == out['base_count']
          and 'R94 Set' in out['label']
          and 'Loaded alarm set R94 Set'
          in out['load_note'], out)
    check('HUNT-732 live: ghost alarms replace, base '
          'kept, new dry value lands',
          out['ghost_names'].count('Ghost Dry End') == 1
          and out['ghost_dry_value'] == [250.0]
          and out['kept_base'] == out['base_count'],
          out)
    check('HUNT-732 live: no ghost refuses, no write',
          'No ghost phases staged'
          in out['refused_note']
          and out['refused_count'][0]
          == out['refused_count'][1], out)
    check('HUNT-731 live: delete then load refuses, '
          'backup carries sets',
          'No alarm set named R94 Set'
          in out['load_gone_note']
          and out['backup_has_sets']
          and out['backup_pairs'], out)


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
          text: document.body.innerText.slice(0, 60000)};
}"""


def ui_settings(pw, width, theme):
    tag = 'settings %d %s' % (width, theme.lower())
    R83.recover()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme),
                  (SETNAME_TAG, 'R94 UI')])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(7000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        # Scroll the alarms section into view and save
        # a set through the real button.
        btns = R81._buttons(pg)
        save = [b for b in btns if b['t'] == 'Save Set']
        if save:
            R83._click(pg, save[0])
            pg.wait_for_timeout(2500)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r94-settings-%d-%s.png'
            % (width, theme.lower()), full_page=True)
    finally:
        browser.close()
        P.write_tags([('[default]Roastery/AppSettings/'
                       'ThemeMode', 'System'),
                      (SETS_TAG, '[]'),
                      (SETNAME_TAG, '')])
        R83.recover()
    check('HUNT-731 UI %s: set row renders, save '
          'lands, fits width' % tag,
          'Save Set' in g['text']
          and 'Alarms from Ghost' in g['text']
          and 'R94 UI' in g['text']
          and g['sw'] <= width + 1,
          (g['sw'], g['text'][-1000:]))
    offs = g['offs']
    check('HUNT-731 UI %s: button labels centered '
          'within 1px (%d buttons)' % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])


def main():
    static_checks()
    R81.probe_setup()
    try:
        pure_checks()
        hunter_b_checks()
        hunter_a_checks()
        live_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light')
    finally:
        R81.probe_teardown()
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'System'),
                  (SETS_TAG, '[]'), (SETNAME_TAG, '')])
    print('R94 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
