#!/usr/bin/env python3
"""Round 111 targeted verification. HUNT-969
Artisan .alrm alarm file import/export plus
load alarms from an .alog: plural-key JSON
around the HUNT-800 profile conversion,
strict whole-file refusals, skipped rows and
dropped beeps named, values in degrees F
(the file carries no unit), Settings Alarms
file row. Deploy, static guards, scratch
build byte-identical zero exclusions, pure
round-trip and junk doors in the gateway,
handler load with the live table restored,
UI 360 dark and 320 light with spacing
measured live. Not the full battery.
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
from api27m import api  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
SHOTS = LAB + '/r111-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R109.FAKE
GEO_JS = R110.GEO_JS


def deploy():
    R81.probe_setup()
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


def static_checks():
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    alarms = open(VIEWS + '/SettingsAlarms/view.json').read()
    check('HUNT-969 static: file row, upload types, '
          'note custom and unit copy in SettingsAlarms',
          all(n in alarms for n in (
              'AlFileRow', 'AlFileExportButton',
              'AlFileUpload', 'AlFileNoteLabel',
              'alarmFileNote', 'Export .alrm',
              'Load alarms from file'))
          and '"alrm"' in alarms and '"alog"' in alarms
          and 'carries no unit' in alarms
          and 'never ' in alarms
          and 'dropped silently' in alarms
          and 'one Artisan alarm string' in alarms)
    check('HUNT-969 static: doors in artisan library '
          'and builder mirror',
          all(n in artisan for n in (
              'def parse_alrm', 'def build_alrm_text',
              'def alarms_from_alrm_text',
              'def alarms_from_alog_text',
              'def alarm_file_download',
              'def alarm_file_upload',
              'HUNT-969'))
          and builder.count('HUNT-969') >= 3
          and 'def parse_alrm' in builder)
    changed = [BUILDER, R81.ARTISAN,
               VIEWS + '/SettingsAlarms/view.json',
               os.path.abspath(__file__)]
    dashed = [p for p in changed
              if b'\xe2\x80\x94' in open(p, 'rb').read()]
    check('no em dashes in changed files',
          not dashed, dashed)
    R81.scratch_build_check()


ROUNDTRIP = r'''
import roastery.artisan as ra
import roastery.core as rc

def mk(name, guard, off, source, cond, value, action,
       enabled=True):
    return {'name': name, 'enabled': enabled,
            'guard': guard, 'offsetSec': off,
            'source': source, 'cond': cond,
            'value': float(value), 'message': name,
            'action': action}

defs = [
    mk('High BT', 'None', 0, 'BT', '>=', 430.0,
       'Banner'),
    mk('RoR low', 'Charge', 30, 'RoR', '<=', 5.5,
       'Message'),
    mk('Dry timer', 'Dry End', 300, 'Time', '>=', 0.0,
       'Message'),
    mk('Equal BT', 'TP', 0, 'BT', '==', 400.0,
       'Banner'),
    mk('Not equal RoR', 'None', 0, 'RoR', '!=', 0.0,
       'Banner', enabled=False),
]
dep = mk('After high', 'FC Start', 10, 'BT', '>=',
         440.0, 'Message')
dep['guardAlarmKey'] = rc._alarm_guard_ref(defs[0])
dep['guardAlarmName'] = 'High BT'
defs.append(dep)
neg = mk('Before RoR low', 'None', 0, 'BT', '<=',
         400.0, 'Banner')
neg['guardAlarmKey'] = rc._alarm_guard_ref(defs[1])
neg['guardAlarmName'] = 'RoR low'
neg['guardAlarmNeg'] = True
defs.append(neg)
rel = mk('Rise after high', 'None', 60, 'BT', '>=',
         20.0, 'Message')
rel['guardAlarmKey'] = rc._alarm_guard_ref(defs[0])
rel['guardAlarmName'] = 'High BT'
rel['guardAlarmRel'] = True
defs.append(rel)

fn, text, note = ra.build_alrm_text(defs)
back, inote = ra.alarms_from_alrm_text(text)
RESULT = {
    'fn': fn, 'text': text, 'note': note,
    'inote': inote,
    'same': system.util.jsonEncode(back)
        == system.util.jsonEncode(defs),
    'back': back, 'defs': defs,
    'types': [type(v).__name__ for v in
              system.util.jsonDecode(
                  '{"a":[1,2.5,true,"x"]}'
              )['a']],
}
'''

JUNK = r'''
import roastery.artisan as ra
good = {
 'alarmflags':[1],'alarmguards':[-1],
 'alarmnegguards':[-1],'alarmtimes':[9],
 'alarmoffsets':[0],'alarmconds':[1],
 'alarmsources':[1],'alarmtemperatures':[430.0],
 'alarmactions':[0],'alarmbeep':[0],
 'alarmstrings':['High']}
import copy
cases = {}
cases['empty'] = ''
cases['not json'] = 'hello'
cases['array'] = '[1,2]'
d = copy.deepcopy(good); d['bogus'] = []
cases['unknown key'] = system.util.jsonEncode(d)
d = copy.deepcopy(good); del d['alarmtimes']
cases['missing array'] = system.util.jsonEncode(d)
d = copy.deepcopy(good); d['alarmflags'] = [1, 1]
cases['unequal lengths'] = system.util.jsonEncode(d)
d = copy.deepcopy(good); d['alarmflags'] = [1.5]
cases['fraction flag'] = system.util.jsonEncode(d)
d = copy.deepcopy(good); d['alarmflags'] = [True]
cases['bool flag'] = system.util.jsonEncode(d)
d = copy.deepcopy(good)
d['alarmtemperatures'] = ['430']
cases['string temp'] = system.util.jsonEncode(d)
d = copy.deepcopy(good); d['alarmstrings'] = [7]
cases['non-string string'] = system.util.jsonEncode(d)
cases['deep'] = '{"a":' * 30 + '1' + '}' * 30
cases['oversize'] = 'x' * (ra.ALRM_TEXT_MAX + 1)
out = {}
for name in cases:
    try:
        ra.alarms_from_alrm_text(cases[name])
        out[name] = 'ACCEPTED'
    except ValueError:
        import sys as _s
        out[name] = str(_s.exc_info()[1])
# older file without the two optional arrays
d = copy.deepcopy(good)
del d['alarmnegguards']; del d['alarmbeep']
defs, note = ra.alarms_from_alrm_text(
    system.util.jsonEncode(d))
out['legacy optional'] = [len(defs), note]
# Artisan-shaped file: ET row, COOL row, program
# action and a beep skip/drop by name, guard by
# index resolves.
art = {
 'alarmflags':[1,1,1,1,1],
 'alarmguards':[-1,0,-1,-1,-1],
 'alarmnegguards':[-1,-1,-1,-1,-1],
 'alarmtimes':[0,10,9,7,9],
 'alarmoffsets':[0,45,0,0,0],
 'alarmconds':[1,1,1,1,1],
 'alarmsources':[1,1,0,1,1],
 'alarmtemperatures':[385.0,15.0,400.0,400.0,400.0],
 'alarmactions':[0,0,0,0,1],
 'alarmbeep':[1,0,0,0,0],
 'alarmstrings':['FC watch','Rise','ET row',
                 'Cool row','Program row']}
defs, note = ra.alarms_from_alrm_text(
    system.util.jsonEncode(art))
out['artisan'] = [defs, note]
# .alog doors
try:
    ra.alarms_from_alog_text(
        "{'timex':[0,1],'temp2':[200.0,201.0]}")
    out['alog no alarms'] = 'ACCEPTED'
except ValueError:
    import sys as _s
    out['alog no alarms'] = str(_s.exc_info()[1])
alog = ("{'mode':'C','timex':[0,1],"
        "'temp2':[100.0,101.0],'alarmflag':[1],"
        "'alarmguard':[-1],'alarmnegguard':[-1],"
        "'alarmtime':[0],'alarmoffset':[0],"
        "'alarmcond':[1],'alarmsource':[1],"
        "'alarmtemperature':[200.0],"
        "'alarmaction':[0],'alarmbeep':[1],"
        "'alarmstrings':['Celsius alarm']}")
defs, note = ra.alarms_from_alog_text(alog)
out['alog C'] = [defs, note]
# export refusal on a junk table, and the
# distinct-name loss named
try:
    ra.build_alrm_text([{'name':'x','source':'ET'}])
    out['export junk'] = 'ACCEPTED'
except ValueError:
    import sys as _s
    out['export junk'] = str(_s.exc_info()[1])
fn, text, note = ra.build_alrm_text([{
    'name':'Short name','enabled':True,
    'guard':'None','offsetSec':0,'source':'BT',
    'cond':'>=','value':430.0,
    'message':'Longer message # note',
    'action':'Banner'}])
out['export loss'] = [text, note]
RESULT = out
'''

HANDLER = r'''
import java.lang
import roastery.artisan as ra
import roastery.core as rc

class Custom(object):
    pass

class View(object):
    pass

class Self(object):
    pass

class File(object):
    pass

class Event(object):
    pass

def upload(name, text):
    f = File()
    f.name = name
    raw = java.lang.String(text).getBytes('UTF-8')
    f.getBytes = lambda: raw
    ev = Event()
    ev.file = f
    s = Self()
    s.view = View()
    s.view.custom = Custom()
    note = ra.alarm_file_upload(s, ev)
    return note

before = rc.alarm_definitions()
junk_note = upload('bad.alrm', '{"alarmflags":[1]}')
mid = rc.alarm_definitions()
fn, text, enote = ra.build_alrm_text([{
    'name':'File alarm','enabled':True,
    'guard':'Charge','offsetSec':5,'source':'BT',
    'cond':'>=','value':400.0,
    'message':'File alarm','action':'Message'}])
good_note = upload('roastery-alarms.alrm', text)
after = rc.alarm_definitions()
wrong_note = upload('notes.txt', text)
RESULT = {'before': before, 'mid': mid,
          'after': after, 'junk': junk_note,
          'good': good_note, 'wrong': wrong_note}
'''


def pure_checks():
    r = probe(ROUNDTRIP)
    print('ALRM TEXT', r['text'])
    print('jsonDecode types', r['types'])
    check('HUNT-969 round trip lossless for '
          'expressible fields (guards, neg, rel, '
          'equal/not-equal, Time, disabled)',
          r['same'] and r['fn'] == 'roastery-alarms.alrm'
          and r['note'] == '' and r['inote'] == '',
          (r['note'], r['inote'], r['back']))
    data = json.loads(r['text'])
    check('HUNT-969 export shape is Artisan plural '
          'keys, alarmtime 10 for relative, guard '
          'indices by row',
          list(data.keys()) == [
              'alarmflags', 'alarmguards',
              'alarmnegguards', 'alarmtimes',
              'alarmoffsets', 'alarmconds',
              'alarmsources', 'alarmtemperatures',
              'alarmactions', 'alarmbeep',
              'alarmstrings']
          and data['alarmtimes'][7] == 10
          and data['alarmguards'][5] == 0
          and data['alarmnegguards'][6] == 1
          and data['alarmconds'][3] == 2
          and data['alarmconds'][4] == 3,
          data)
    j = probe(JUNK)
    for name in ('empty', 'not json', 'array',
                 'unknown key', 'missing array',
                 'unequal lengths', 'fraction flag',
                 'bool flag', 'string temp',
                 'non-string string', 'deep',
                 'oversize', 'alog no alarms',
                 'export junk'):
        print('REFUSAL', name, ':', j[name])
        check('HUNT-969 junk refuses whole: %s' % name,
              j[name] != 'ACCEPTED'
              and ('Nothing changed' in j[name]
                   or 'not exported' in j[name]),
              j[name])
    check('HUNT-969 legacy file without optional '
          'arrays loads',
          j['legacy optional'][0] == 1, j['legacy optional'])
    defs, note = j['artisan']
    print('ARTISAN NOTE', note)
    check('HUNT-969 Artisan file: ET, COOL and '
          'program rows skip by name, beep named, '
          'relative guard resolves by index',
          len(defs) == 2
          and 'ET or extra device source' in note
          and 'COOL guard' in note
          and 'program, button, slider or event' in note
          and 'beep was dropped' in note
          and defs[1].get('guardAlarmRel') is True
          and defs[1].get('guardAlarmName') == 'FC watch',
          (defs, note))
    defs, note = j['alog C']
    check('HUNT-969 load from .alog converts C '
          'mode and names the beep',
          len(defs) == 1
          and abs(defs[0]['value'] - 392.0) < 0.01
          and 'beep was dropped' in note,
          (defs, note))
    text, note = j['export loss']
    check('HUNT-969 export names distinct-name and '
          '# losses',
          'distinct name does not survive' in note
          and 'comment' in note, note)


def handler_checks():
    r = probe(HANDLER)
    print('HANDLER junk:', r['junk'])
    print('HANDLER good:', r['good'])
    print('HANDLER wrong:', r['wrong'])
    check('HUNT-969 handler junk upload refuses '
          'and leaves the live table untouched',
          r['before'] == r['mid']
          and 'Nothing changed' in r['junk'], r)
    check('HUNT-969 handler valid upload replaces '
          'the live table and names the file',
          len(r['after']) == 1
          and r['after'][0]['name'] == 'File alarm'
          and 'Loaded 1 alarm from the alarm file '
              'roastery-alarms.alrm' in r['good'], r)
    check('HUNT-969 handler wrong extension refuses',
          'not an Artisan .alrm or .alog file'
          in r['wrong'], r['wrong'])
    R110.targeted_recover()


def scroll_to(pg, text):
    pg.evaluate("""(t) => { for (const e of
      document.querySelectorAll('*')) {
      if ((e.innerText || '').trim() === t
          && e.children.length === 0) {
        e.scrollIntoView({block: 'center'});
        break; } } }""", text)
    pg.wait_for_timeout(1200)


def ui(pw, width, theme, shot, click_export=False):
    tag = 'settings %d %s' % (width, theme.lower())
    R110.targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode', theme)])
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + '/settings',
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        scroll_to(pg, 'Export .alrm')
        if click_export:
            btn = pg.get_by_role(
                'button', name='Export .alrm',
                exact=True)
            btn.first.click()
            pg.wait_for_timeout(2500)
            scroll_to(pg, 'Export .alrm')
        loc = pg.evaluate(GEO_JS)
        loc['file_row'] = pg.evaluate("""() => {
          const out = {};
          for (const e of document.querySelectorAll('*')) {
            const t = (e.innerText || '').trim();
            if ((t === 'Export .alrm'
                 || t === 'Load alarms from file')
                && e.children.length === 0) {
              const r = e.getBoundingClientRect();
              if (r.width > 0)
                out[t] = {x: r.x, y: r.y, w: r.width,
                          h: r.height};
            }
          }
          const ups = document.querySelectorAll(
            '.file-upload');
          let best = null;
          for (const u of ups) {
            const r = u.getBoundingClientRect();
            if (r.width <= 0) continue;
            if (!best || Math.abs(r.y - 682)
                < Math.abs(best.y - 682))
              best = {x: r.x, y: r.y, w: r.width,
                      h: r.height};
          }
          if (best) out.upload = best;
          return out;
        }""")
        pg.screenshot(path=SHOTS + '/' + shot)
    finally:
        browser.close()
        R110.targeted_recover()
    text = loc.get('text', '')
    check('HUNT-969 UI %s file row and copy render'
          % tag,
          'Export .alrm' in text
          and 'Load alarms from file' in text
          and 'carries no unit' in text,
          [ln for ln in text.splitlines()
           if 'alrm' in ln.lower()][:6])
    if click_export:
        check('HUNT-969 UI %s export click notes the '
              'count, unit and name loss' % tag,
              'Exported 3 alarms to '
              'roastery-alarms.alrm, values in '
              'degrees F.' in text
              and 'distinct name does not survive'
              in text,
              [ln for ln in text.splitlines()
               if 'Exported' in ln])
    btns = [b for b in loc.get('btns', [])
            if b['t'] in ('Export .alrm', 'All On',
                          'Clear All')]
    overlaps = []
    for i in range(len(btns)):
        for j in range(i + 1, len(btns)):
            a, b = btns[i], btns[j]
            if a['x'] < b['x'] + b['w'] - 1 \
                    and b['x'] < a['x'] + a['w'] - 1 \
                    and a['y'] < b['y'] + b['h'] - 1 \
                    and b['y'] < a['y'] + a['h'] - 1:
                overlaps.append((a['t'], b['t']))
    print('GEOMETRY %s file-row buttons=%s overlaps=%s'
          % (tag, [(b['t'], round(b['x']), round(b['y']),
                    round(b['w']), round(b['h']))
                   for b in btns], overlaps))
    check('UI %s alarm buttons no overlap' % tag,
          len(btns) >= 3 and not overlaps,
          (btns, overlaps))
    fr = loc.get('file_row', {})
    gaps = {}
    if 'Export .alrm' in fr and \
            'Load alarms from file' in fr:
        a = fr['Export .alrm']
        b = fr['Load alarms from file']
        gaps['export_to_label'] = b['x'] - (a['x'] + a['w'])
    if 'Export .alrm' in fr and 'upload' in fr:
        a = fr['Export .alrm']
        u = fr['upload']
        gaps['row_to_upload'] = u['y'] - (a['y'] + a['h'])
    print('GEOMETRY %s file-row gaps=%s rects=%s'
          % (tag, {k: round(v, 1)
                   for k, v in gaps.items()}, fr))
    check('UI %s file row spacing measured live '
          '(gap token 12)' % tag,
          gaps.get('export_to_label', 0) >= 8
          and gaps.get('row_to_upload', 0) >= 8,
          gaps)
    R110.geo_checks(tag, loc, width)


def main():
    static_checks()
    deploy()
    try:
        R109.capture_originals()
        R110.targeted_recover()
        pure_checks()
        handler_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui(pw, 360, 'Dark',
               'r111-settings-alarms-360-dark.png',
               click_export=True)
            ui(pw, 320, 'Light',
               'r111-settings-alarms-320-light.png')
    finally:
        R110.targeted_recover()
        R81.probe_teardown()
    print('R111 ALRM: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
