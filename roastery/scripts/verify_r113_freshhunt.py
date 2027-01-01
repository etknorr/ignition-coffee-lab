#!/usr/bin/env python3
"""Round 113 verification. HUNT-993 playback
per-kind due prompt enable with editable lead
(Artisan specialeventplayback gates the replay
per event type while specialeventplaybackaid
stays independent; detectBackgroundEventTime is
the aid lead seconds, spin range 1 to 60, shipped
Roastery default 30 preserved). Deploy (new tags,
project sync, scan), static guards and scratch
build byte identical zero exclusions, lead reader
and stepper doors, due off consumption in ghost
order across Time, BT and blocked shapes,
standing prompt clear, ramp widened window over
the editable lead, backup strict carry and junk
refusal, UI 360 dark and 320 light with spacing
and centering measured live, lab restore. AUC
Show Area was not built this round: it needs a
new dataset column in both producers plus chart
series in the verbatim views and an area baseline
the canvas fill does not expose, so it stays at
the queue top. Not the full battery.

Fixer checks HUNT-994 to 1010 run in
fixer_checks() beside the HUNT-993 checks.
"""
import glob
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
import verify_r112_freshhunt as R112  # noqa: E402
from api27m import api  # noqa: E402

BUILDER = R81.BUILDER
BASE = R81.BASE
B = R81.B
R = '[default]Roastery/'
SHOTS = LAB + '/r113-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R109.FAKE
NEW_TAGS = [('PlaybackDueFan', 'Boolean', True),
            ('PlaybackDueHeat', 'Boolean', True),
            ('PlaybackDueDrop', 'Boolean', True),
            ('PlaybackAidLeadSec', 'Int4', 30)]

# Own geometry helper (visual QA skill: do not
# alias an earlier round helper unchanged). Keeps
# the btns, offs, sw and text fields the shared
# geo_checks reads, and adds sibling gaps around
# the new Warning lead stepper measured edge to
# edge from bounding boxes: caption bottom to
# stepper top (roast-gap-8, token --roast-space-2
# is 8px) and minus button right to plus button
# left (value basis 52px plus two 8px gaps).
GEO_JS = """() => {
  const btns = []; const offs = [];
  for (const b of document.querySelectorAll('button')) {
    const r = b.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    btns.push({t: (b.innerText || '').trim(),
               x: r.x, y: r.y, w: r.width,
               h: r.height});
    const t = b.querySelector('.text');
    if (!t || !(b.innerText || '').trim()
        || r.height < 28) continue;
    const tr = t.getBoundingClientRect();
    offs.push({label: (b.innerText || '').trim()
                    .slice(0, 28),
               off: Math.abs((tr.y + tr.height / 2)
                             - (r.y + r.height / 2))});
  }
  let cap = null;
  for (const e of document.querySelectorAll('*')) {
    if ((e.innerText || '').trim().toUpperCase()
        === 'WARNING LEAD'
        && e.children.length === 0) {
      const r = e.getBoundingClientRect();
      if (r.width > 0) cap = r;
    }
  }
  let gaps = null;
  if (cap) {
    const near = btns.filter(b =>
      (b.t === '-' || b.t === '+')
      && b.y >= cap.y && b.y < cap.y + 200
      && Math.abs(b.x - cap.x) < 260)
      .sort((a, b) => a.x - b.x);
    if (near.length >= 2) {
      const minus = near[0];
      const plus = near[near.length - 1];
      gaps = {
        cap_to_stepper: minus.y - (cap.y + cap.height),
        minus_to_plus: plus.x - (minus.x + minus.w),
        minus_w: minus.w, plus_w: plus.w};
    }
  }
  return {btns: btns, offs: offs, gaps: gaps,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 90000)};
}"""


def targeted_recover():
    # Playback checks leave State Roasting; park
    # it Idle first so the recover reset records
    # no Reset press row on batch 1042.
    try:
        P.write_tags([(B + 'State', 'Idle'),
                      (B + 'PlaybackActive', False),
                      (B + 'PlaybackText', '')])
    except Exception:
        pass
    # Let the Idle park land before the recover
    # reset, or reset_batch records a Reset press
    # row on 1042 at the stepper test elapsed.
    time.sleep(0.8)
    R112.targeted_recover()
    try:
        P.write_tags(
            [(R + 'PlaybackDueFan', True),
             (R + 'PlaybackDueHeat', True),
             (R + 'PlaybackDueDrop', True),
             (R + 'PlaybackAidLeadSec', 30),
             (R + 'PlaybackAidFan', True),
             (R + 'PlaybackAidHeat', True),
             (R + 'PlaybackAidDrop', True),
             (R + 'PlaybackRampFan', False),
             (R + 'PlaybackRampHeat', False),
             (R + 'PlaybackRampLookaheadSec', 0),
             (R + 'PlaybackTriggerMode', 'Time')])
    except Exception as exc:
        print('r113 recover writes:', exc)
    time.sleep(0.4)


def deploy():
    missing = []
    for name, dtype, val in NEW_TAGS:
        st, out = api('GET', '/tags/read',
                      body=json.dumps(
                          {'tags': [R + name]}))
        res = (out.get('results') or [{}])[0] \
            if st == 200 else {}
        q = (res.get('quality') or {}).get('code', 0)
        if st != 200 or q < 0:
            missing.append((name, dtype, val))
    print('missing tags:', [m[0] for m in missing])
    R81.probe_setup()
    if missing:
        defs = [{'name': n, 'tagType': 'AtomicTag',
                 'valueSource': 'memory',
                 'dataType': d, 'value': v}
                for n, d, v in missing]
        out = probe(
            "import system\n"
            "r = system.tag.configure("
            "'[default]Roastery', %r, 'm')\n"
            "RESULT = [str(x) for x in r]\n" % (defs,))
        print('configure:', out)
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
    check('HUNT-993 static: number, readers and '
          'tags in library, builder mirror and '
          'setup, backup rows strict',
          'HUNT-993' in core and 'HUNT-993' in builder
          and all(n in core and n in builder
                  and ("mem('%s'" % n) in setup
                  for n, _d, _v in NEW_TAGS)
          and "('PlaybackAidLeadSec', 'int', 1, 60)"
              in core
          and 'playback_due_enabled' in core
          and 'playback_aid_lead_sec' in core)
    view = json.load(open(VIEWS + '/SettingsPlayback'
                          '/view.json'))
    names = ('PbDueFanCheck', 'PbDueHeatCheck',
             'PbDueDropCheck', 'PbLeadMinusButton',
             'PbLeadPlusButton', 'PbLeadVal')
    found = dict((n, find_all(view['root'], n))
                 for n in names)
    text = json.dumps(view)
    check('HUNT-993 static view: due checkboxes, '
          'native lead stepper buttons, copy names '
          'Artisan semantics and deviations',
          all(len(found[n]) == 1 for n in names)
          and found['PbLeadMinusButton'][0]['type']
              == 'ia.input.button'
          and found['PbLeadPlusButton'][0]['type']
              == 'ia.input.button'
          and 'Fan due prompt' in text
          and 'Warning lead' in text
          and 'detectBackgroundEventTime' in text
          and 'specialeventplayback' in text
          and 'fixed 15 F' in text)
    files = sorted(glob.glob(VIEWS + '/*/view.json'))
    bad = []
    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        for o in R81.walk_dicts(doc):
            if isinstance(o, dict) and 'type' in o:
                dom = (o.get('events') or {}).get('dom')
                if dom and o.get('type') \
                        != 'ia.input.button':
                    bad.append(
                        o.get('meta', {}).get('name'))
    check('BUTTON RULE: no non-button component '
          'carries a DOM event, views stay 30',
          not bad and len(files) == 30,
          (bad[:5], len(files)))
    changed = [BUILDER, R81.CORE,
               REPO + '/roastery/scripts/'
                      'setup_roastery_v4_tags.py',
               VIEWS + '/SettingsPlayback/view.json',
               os.path.abspath(__file__)]
    dashed = [p for p in changed
              if b'\xe2\x80\x94' in open(p, 'rb').read()]
    check('no em dashes in changed files',
          not dashed, dashed)
    R81.scratch_build_check()


SETUP = """
res = {}
def setup(events, mode='Time', lead=30,
          due=(True, True, True),
          aid=(True, True, True), ramp=False,
          look=0, fan=5, heat=5):
    system.tag.writeBlocking(
        [rc.BACKGROUND_EVENTS_TAG,
         rc.PLAYBACK_TRIGGER_TAG,
         rc.PLAYBACK_AID_LEAD_TAG,
         rc.PLAYBACK_DUE_TAGS['Fan'],
         rc.PLAYBACK_DUE_TAGS['Heat'],
         rc.PLAYBACK_DUE_TAGS['Drop'],
         rc.PLAYBACK_AID_TAGS['Fan'],
         rc.PLAYBACK_AID_TAGS['Heat'],
         rc.PLAYBACK_AID_TAGS['Drop'],
         rc.PLAYBACK_RAMP_TAGS['Fan'],
         rc.PLAYBACK_RAMP_LOOKAHEAD_TAG],
        [system.util.jsonEncode(events), mode, lead,
         due[0], due[1], due[2],
         aid[0], aid[1], aid[2], ramp, look])
    rc.write_members([
        ('PlaybackEnabled', True),
        ('State', 'Roasting'),
        ('_PlaybackFiredJson', ''),
        ('PlaybackActive', False),
        ('PlaybackText', ''),
        ('FanLevel', fan), ('HeatLevel', heat),
        ('TurningPointElapsedSec', 60)])
def text():
    return rc.read_members(
        ['PlaybackText'])['PlaybackText']
def fired():
    raw = rc.read_members(
        ['_PlaybackFiredJson'])['_PlaybackFiredJson']
    return system.util.jsonDecode(raw) if raw else []
FAN300 = {'t': 300.0, 'kind': 'Fan', 'level': 6,
          'from': 5, 'bt': 350.0}
HEAT310 = {'t': 310.0, 'kind': 'Heat', 'level': 7,
           'from': 5, 'bt': 355.0}
DROP600 = {'t': 600.0, 'kind': 'Drop',
           'level': None, 'bt': 410.0}
"""


def lead_checks():
    targeted_recover()
    out = probe(FAKE + SETUP + """
# Shipped defaults: lead 30, due on.
setup([FAN300])
rc.evaluate_playback(320.0, 280)
res['def_aid'] = text()
setup([FAN300])
rc.evaluate_playback(320.0, 300)
res['def_due'] = text()
# Lead 10: silent at 20 s out, counts at 5 s.
setup([FAN300], lead=10)
rc.evaluate_playback(320.0, 280)
res['lead10_far'] = text()
setup([FAN300], lead=10)
rc.evaluate_playback(320.0, 295)
res['lead10_near'] = text()
# Lead 60: counts 50 s out.
setup([FAN300], lead=60)
rc.evaluate_playback(320.0, 250)
res['lead60'] = text()
# Reader doors: junk label reads shipped 30,
# finite clamps to the Artisan spin range.
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [30])
res['labels'] = [
    rc.playback_aid_lead_label('30'),
    rc.playback_aid_lead_label(True),
    rc.playback_aid_lead_label(None),
    rc.playback_aid_lead_label(0),
    rc.playback_aid_lead_label(999),
    rc.playback_aid_lead_label(45.9)]
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [999])
res['tag_clamp_hi'] = rc.playback_aid_lead_sec()
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [0])
res['tag_clamp_lo'] = rc.playback_aid_lead_sec()
# Stepper clamps and re-evaluates live: lead 10
# shows nothing 20 s out, stepping up brings the
# countdown, stepping down takes it away.
setup([FAN300], lead=10)
rc.evaluate_playback(320.0, 280)
res['step_before'] = text()
rc.write_members([('StartTime',
    system.date.addSeconds(system.date.now(),
                           -280))])
res['step_up'] = rc.playback_aid_lead_step(25)
res['step_shown'] = text()
res['step_down'] = rc.playback_aid_lead_step(-30)
res['step_cleared'] = text()
res['step_floor'] = rc.playback_aid_lead_step(-100)
res['step_ceil'] = rc.playback_aid_lead_step(100)
rc.write_members([('State', 'Idle'),
                  ('StartTime', None),
                  ('PlaybackActive', False),
                  ('PlaybackText', '')])
RESULT = res
""")
    check('HUNT-993 defaults preserve shipped: '
          'lead 30 countdown and due prompt exact',
          out['def_aid'] == 'In 20s: Fan 6'
          and out['def_due'] == 'Background: Fan 6',
          out)
    check('HUNT-993 editable lead: 10 s silent at '
          '20 s out and counts at 5 s, 60 s counts '
          '50 s out',
          out['lead10_far'] == ''
          and out['lead10_near'] == 'In 5s: Fan 6'
          and out['lead60'] == 'In 50s: Fan 6', out)
    check('HUNT-993 lead doors: junk reads 30, '
          'finite clamps 1..60 in label and tag '
          'reader, never fabricated',
          out['labels'] == ['30 s', '30 s', '30 s',
                            '1 s', '60 s', '45 s']
          and out['tag_clamp_hi'] == 60
          and out['tag_clamp_lo'] == 1, out)
    check('HUNT-993 lead stepper: clamps 1..60 '
          'and a standing countdown follows the '
          'new lead at once both ways',
          out['step_before'] == ''
          and out['step_up'] == 35
          and out['step_shown'] == 'In 20s: Fan 6'
          and out['step_down'] == 5
          and out['step_cleared'] == ''
          and out['step_floor'] == 1
          and out['step_ceil'] == 60, out)
    targeted_recover()


def due_checks():
    targeted_recover()
    out = probe(FAKE + SETUP + """
# Due off, aid on: warning counts, due moment
# passes silently, event consumed.
setup([FAN300, HEAT310], due=(False, True, True))
rc.evaluate_playback(320.0, 290)
res['warn'] = text()
rc.evaluate_playback(320.0, 300)
res['silent'] = text()
res['fired1'] = fired()
rc.evaluate_playback(330.0, 310)
res['next_due'] = text()
# Same evaluation: due off Fan and due on Heat
# at one second, Heat prompts at once.
heat300 = dict(HEAT310)
heat300['t'] = 300.0
setup([FAN300, heat300], due=(False, True, True))
rc.evaluate_playback(320.0, 300)
res['same_eval'] = text()
# Drop due off consumed, later Fan prompts.
drop300 = dict(DROP600)
drop300['t'] = 300.0
setup([drop300, FAN300], due=(True, True, False))
rc.evaluate_playback(400.0, 300)
res['drop_silent_fan'] = text()
# Both off: invisible, later kind still prompts.
setup([FAN300, HEAT310], due=(False, True, True),
      aid=(False, True, True))
rc.evaluate_playback(320.0, 290)
res['both_off_warn'] = text()
rc.evaluate_playback(320.0, 300)
res['both_off_due'] = text()
rc.evaluate_playback(330.0, 310)
res['both_off_next'] = text()
# Standing prompt: turning its kind off takes
# it down and the queue behind fires; another
# kind off leaves it standing.
setup([FAN300, HEAT310])
rc.evaluate_playback(320.0, 300)
res['standing'] = text()
system.tag.writeBlocking(
    [rc.PLAYBACK_DUE_TAGS['Heat']], [False])
rc.evaluate_playback(320.0, 310)
res['standing_other_off'] = text()
system.tag.writeBlocking(
    [rc.PLAYBACK_DUE_TAGS['Fan']], [False],
    )
system.tag.writeBlocking(
    [rc.PLAYBACK_DUE_TAGS['Heat']], [True])
rc.evaluate_playback(330.0, 310)
res['standing_cleared_next'] = text()
# BT mode: due off consumed on BT crossing,
# degree aid lead fixed 15 F whatever the
# seconds lead says.
setup([FAN300, HEAT310], mode='BT', lead=5,
      due=(False, True, True))
rc.evaluate_playback(340.0, 200)
res['bt_aid'] = text()
rc.evaluate_playback(355.0, 200)
res['bt_silent'] = text()
rc.evaluate_playback(360.0, 200)
res['bt_next'] = text()
# Blocked due off waits in ghost order behind
# a BT event beyond its degree lead: the Heat
# event is due by BT and due off, but the Fan
# event ahead of it has not crossed, so nothing
# is consumed until the Fan prompt clears.
fan_bt = {'t': 300.0, 'kind': 'Fan', 'level': 6,
          'from': 5, 'bt': 400.0}
heat_bt = {'t': 310.0, 'kind': 'Heat', 'level': 7,
           'from': 5, 'bt': 335.0}
setup([fan_bt, heat_bt], mode='BT',
      due=(True, False, True))
rc.evaluate_playback(340.0, 310)
res['blocked_text'] = text()
res['blocked_fired'] = fired()
rc.evaluate_playback(405.0, 320)
res['blocked_fan_due'] = text()
rc.write_members([('PlaybackText', ''),
                  ('PlaybackActive', False)])
rc.evaluate_playback(405.0, 320)
res['blocked_then_silent'] = text()
res['blocked_fired2'] = fired()
RESULT = res
""")
    check('HUNT-993 due off aid on: warning '
          'counts, due passes silently consumed '
          'with the next countdown showing, next '
          'kind prompts',
          out['warn'] == 'In 10s: Fan 6'
          and out['silent'] == 'In 10s: Heat 7'
          and len(out['fired1']) == 1
          and out['next_due']
              == 'Background: Heat 7', out)
    check('HUNT-993 due off same evaluation: '
          'later due prompt fires at once, Drop '
          'due off consumed before Fan',
          out['same_eval'] == 'Background: Heat 7'
          and out['drop_silent_fan']
              == 'Background: Fan 6', out)
    check('HUNT-993 aid and due both off: no '
          'Fan warning or prompt, later kind '
          'countdown and prompt intact',
          out['both_off_warn'] == 'In 20s: Heat 7'
          and out['both_off_due'] == 'In 10s: Heat 7'
          and out['both_off_next']
              == 'Background: Heat 7', out)
    check('HUNT-993 standing prompt: other kind '
          'off leaves it, its kind off takes it '
          'down and the queue behind fires',
          out['standing'] == 'Background: Fan 6'
          and out['standing_other_off']
              == 'Background: Fan 6'
          and out['standing_cleared_next']
              == 'Background: Heat 7', out)
    check('HUNT-993 BT mode: due off consumed on '
          'BT crossing with the next due prompt '
          'firing same evaluation, degree aid '
          'inside fixed 15 F at lead 5 s',
          out['bt_aid'] == 'In 10F: Fan 6'
          and out['bt_silent']
              == 'Background: Heat 7'
          and out['bt_next'] == 'Background: Heat 7',
          out)
    check('HUNT-993 blocked due off waits in '
          'ghost order behind a BT event beyond '
          'its lead, consumed only after the '
          'blocker prompt clears',
          out['blocked_text'] == ''
          and out['blocked_fired'] == []
          and out['blocked_fan_due']
              == 'Background: Fan 6'
          and out['blocked_then_silent'] == ''
          and len(out['blocked_fired2']) == 2, out)
    targeted_recover()


def ramp_backup_checks():
    targeted_recover()
    out = probe(FAKE + SETUP + """
# Ramp widened window follows the editable
# lead: lead 10 plus lookahead 10 shows the
# glide 15 s out past an earlier beyond lead
# event, the HUNT-891 shape at the new lead.
fan200 = {'t': 200.0, 'kind': 'Fan', 'level': 6,
          'from': 7, 'bt': 300.0}
heat1000 = {'t': 1000.0, 'kind': 'Heat',
            'level': 7, 'from': 5, 'bt': 420.0}
fan400 = {'t': 400.0, 'kind': 'Fan', 'level': 5,
          'from': 6, 'bt': 380.0}
setup([fan200, heat1000, fan400], lead=10,
      ramp=True, look=10)
rc.write_members([('_PlaybackFiredJson',
    system.util.jsonEncode(
        [rc._playback_key(fan200)]))])
rc.evaluate_playback(370.0, 385)
res['ramp'] = text()
# Backup carry strict: due toggles and lead
# ride, junk refuses whole.
system.tag.writeBlocking(
    [rc.PLAYBACK_DUE_TAGS['Fan'],
     rc.PLAYBACK_AID_LEAD_TAG], [False, 45])
carried = rc.backup_settings()
res['carried'] = [carried.get('PlaybackDueFan'),
                  carried.get('PlaybackDueHeat'),
                  carried.get('PlaybackAidLeadSec')]
res['pairs'] = rc.validate_backup_settings(
    {'PlaybackDueDrop': False,
     'PlaybackAidLeadSec': 45})
res['junk'] = []
for bad in ({'PlaybackAidLeadSec': 0},
            {'PlaybackAidLeadSec': 61},
            {'PlaybackAidLeadSec': '30'},
            {'PlaybackAidLeadSec': True},
            {'PlaybackDueFan': 'false'}):
    try:
        rc.validate_backup_settings(bad)
        res['junk'].append('accepted')
    except ValueError:
        res['junk'].append('refused')
# Sanitizer: a stored out of range lead rides
# clamped so the app backup restores itself.
system.tag.writeBlocking(
    [rc.PLAYBACK_AID_LEAD_TAG], [999])
res['sanitized'] = rc.backup_settings().get(
    'PlaybackAidLeadSec')
RESULT = res
""")
    check('HUNT-993 ramp window: lead 10 plus '
          'lookahead 10 shows the glide 15 s out '
          'past a beyond lead blocker',
          out['ramp'] == 'In 15s: Fan ramp 5.1 to 5',
          out)
    check('HUNT-993 backup: due toggles and lead '
          'carry and validate, junk lead and due '
          'values refuse whole, stored 999 '
          'sanitizes to 60',
          out['carried'] == [False, True, 45]
          and sorted(out['pairs'])
              == [['PlaybackAidLeadSec', 45],
                  ['PlaybackDueDrop', False]]
          and out['junk'] == ['refused'] * 5
          and out['sanitized'] == 60, out)
    targeted_recover()


def fixer_checks():
    # HUNT-994 to 1010 hunter fixes, one check
    # per fix, hunter repro shapes.
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    check('HUNT-994 to 1010 static: markers in '
          'library and builder mirror, Settings '
          'copy names the ghost level',
          all(('HUNT-%d' % n) in builder
              for n in range(994, 1011))
          and all(('HUNT-%d' % n) in core
                  for n in (994, 995, 996, 997,
                            998, 999, 1000, 1001,
                            1003, 1010))
          and all(('HUNT-%d' % n) in batches
                  for n in (995, 1001, 1002,
                            1006, 1007))
          and all(('HUNT-%d' % n) in artisan
                  for n in (1001, 1004, 1005,
                            1008, 1009))
          and 'ghost level before it' in builder
          and 'standing on' not in src(
              VIEWS + '/SettingsPlayback/view.json'))
    targeted_recover()
    out = probe(FAKE + """
res = {}
times = [0.0, 300.0, 600.0]
bt = [200.0, 350.0, 410.0]
ror = [20.0, 15.0, 8.0]
hole = [(0.0, 200.0), (60.0, 220.0),
        (600.0, 400.0), (660.0, 410.0)]
d, n = rc.plotter_series(
    ['bFCs', 'B2{bFCs}', 'b{bFCs}', 'B2']
    + [''] * 5, times, bt, ror,
    ghost_bt=hole, ghost_events={'FCs': 330.0})
res['hole'] = [d[0], d[1], n]
gg = [(float(i * 60), 200.0 + i * 20.0)
      for i in range(12)]
d, n = rc.plotter_series(
    ['bCOOL'] + [''] * 8, times, bt, ror,
    ghost_bt=gg, ghost_events={'COOL': 1500.0})
res['outside'] = [d[0], n]
d, n = rc.plotter_series(
    ['bFCs'] + [''] * 8, times, bt, ror,
    ghost_bt=[], ghost_events={'FCs': 480.0})
res['nocurve'] = [d[0], n]
d, n = rc.plotter_series(
    ['bFCs', 'B2{bFCs}'] + [''] * 7, times, bt,
    ror, ghost_bt=gg, ghost_events={'FCs': 480.0})
res['wired'] = [d[0], d[1], n]
# HUNT-995 foreground junk and far outside.
res['fg'] = []
for ev in ({'DROP': 1500.0}, {'FCs': True},
           {'FCs': '480'}, {'FCs': 99999.0},
           {'FCs': -50.0}):
    d, n = rc.plotter_series(
        ['FCs', 'DROP', 'Y2{DROP}'] + [''] * 6,
        times, bt, ror, ghost_bt=gg, events=ev)
    res['fg'].append([d[0], d[1], d[2]])
d, n = rc.plotter_series(
    ['FCs', 'Y2{FCs}', 'dFCs'] + [''] * 6,
    times, bt, ror, events={'FCs': 300.0})
res['fg_ok'] = [d[0], d[1], d[2]]
# HUNT-1010 fractional index, digits, bit.
d, n = rc.plotter_series(
    ['round(Y2, 1.9)', 'bit(1.9, 2)',
     'bit(1, 2.5)', 'Y2{0.5}', 'Y2{1.0}',
     'round(Y2, 1)', 'bit(1, 2)'] + [''] * 2,
    [0.0, 60.0, 120.0], [200.25, 250.0, 300.0],
    [10.0] * 3)
res['frac'] = [d[:7], n]
# HUNT-1000 BgPhase fallback past dict junk.
rc.write_members([('BgPhaseDrySec', 240),
                  ('BgPhaseFcSec', 480),
                  ('BgPhaseDropSec', 600)])
res['fallback'] = []
for raw in ('not json', '{}', '{"FCs":"480"}',
            '{"FCs":true}', '{"FCs":500}'):
    system.tag.writeBlocking(
        [rc.BACKGROUND_MAIN_EVENTS_TAG], [raw])
    res['fallback'].append(
        rc.background_main_events())
system.tag.writeBlocking(
    [rc.BACKGROUND_MAIN_EVENTS_TAG], [''])
rc.write_members([('BgPhaseDrySec', -1),
                  ('BgPhaseFcSec', -1),
                  ('BgPhaseDropSec', -1)])
RESULT = res
""")
    check('HUNT-994 ghost hole: event 270 s from '
          'the nearest ghost sample reads -1 '
          'with the staged wording, outside span '
          'and no curve the same, wired event '
          'still indexes its sample',
          out['hole'][0] == [-1.0] * 3
          and all(v is None for v in out['hole'][1])
          and 'staged ghost event has no ghost '
              'sample within 120 s'
              in out['hole'][2][0]
          and 'staged ghost event'
              in out['outside'][1][0]
          and 'no staged ghost event'
              not in out['outside'][1][0]
          and 'staged ghost event'
              in out['nocurve'][1][0]
          and out['wired'][0] == [8.0] * 3
          and out['wired'][1] == [360.0] * 3
          and out['wired'][2] == [], out)
    check('HUNT-995 foreground events: far '
          'outside, bool, string, huge and '
          'negative stamps read -1 and gap '
          'Y2{DROP}, a real stamp still indexes',
          all(row == [[-1.0] * 3, [-1.0] * 3,
                      [None] * 3]
              for row in out['fg'])
          and out['fg_ok'] == [[1.0] * 3,
                               [350.0] * 3,
                               [0.0, 0.0, 300.0]], out)
    check('HUNT-1010 fractional plotter args: '
          'round digits, bit index and value and '
          'Y2 index gap with notes, whole args '
          'draw as shipped',
          all(all(v is None for v in slot)
              for slot in out['frac'][0][:4])
          and out['frac'][0][4] == [250.0] * 3
          and out['frac'][0][5][0] == 200.2
          and out['frac'][0][6] == [1.0] * 3
          and len(out['frac'][1]) == 4, out)
    check('HUNT-1000 BgPhase fallback: junk '
          'dict shapes fall back to the phase '
          'seconds, one readable stamp keeps '
          'the dict whole',
          out['fallback'][:4] == [
              {'DRY': 240.0, 'FCs': 480.0,
               'DROP': 600.0}] * 4
          and out['fallback'][4] == {'FCs': 500.0},
          out)
    targeted_recover()
    out = probe(FAKE + SETUP + """
# HUNT-996 direction off the ghost from level.
dec = [{'t': 300.0, 'kind': 'Fan', 'level': 5,
        'from': 7, 'bt': 350.0}]
setup(dec, mode='Mixed', fan=7)
rc.evaluate_playback(340.0, 400)
res['dec_warn'] = text()
rc.write_members([('FanLevel', 5)])
rc.evaluate_playback(340.0, 400)
res['dec_followed'] = text()
inc = [{'t': 310.0, 'kind': 'Heat', 'level': 7,
        'from': 5, 'bt': 355.0}]
setup(inc, mode='Mixed', heat=8)
rc.evaluate_playback(300.0, 400)
res['inc_overshot'] = text()
# HUNT-997 firstKnown by time.
fk = [{'t': 200.0, 'kind': 'Fan', 'level': 3,
       'firstKnown': True, 'bt': 300.0}]
setup(fk, mode='Mixed', fan=5)
rc.evaluate_playback(310.0, 100)
res['fk_early'] = text()
setup(fk, mode='Mixed', fan=5)
rc.evaluate_playback(250.0, 180)
res['fk_warn'] = text()
setup(fk, mode='Mixed', fan=5)
rc.evaluate_playback(250.0, 300)
res['fk_due'] = text()
# HUNT-998 Drop due past a stuck decreasing
# BT event, aid dismissed and junk temp too;
# a Fan due behind it still waits.
stuck = [{'t': 300.0, 'kind': 'Fan', 'level': 5,
          'from': 7, 'bt': 450.0},
         {'t': 600.0, 'kind': 'Drop',
          'level': None, 'bt': 410.0}]
setup(stuck, mode='Mixed', fan=7)
rc.evaluate_playback(400.0, 650)
res['drop_past'] = text()
setup(stuck, mode='Mixed', fan=7)
rc.write_members([('_PlaybackFiredJson',
    system.util.jsonEncode(
        ['aid:' + rc._playback_key(stuck[0])]))])
rc.evaluate_playback(400.0, 650)
res['drop_dismissed'] = text()
setup(stuck, mode='Mixed', fan=7)
rc.evaluate_playback(None, 650)
res['drop_junk_temp'] = text()
fan_behind = [stuck[0],
              {'t': 400.0, 'kind': 'Heat',
               'level': 7, 'from': 5,
               'bt': 380.0}]
setup(fan_behind, mode='Mixed', fan=7, heat=5)
rc.evaluate_playback(340.0, 500)
res['heat_waits'] = text()
# HUNT-999 widened time ramp glide past the
# BT beyond lead event; ordinary countdown
# behind it still waits.
setup(fan_behind, mode='Mixed', fan=7, heat=5,
      look=60)
system.tag.writeBlocking(
    [rc.PLAYBACK_RAMP_TAGS['Heat']], [True])
rc.evaluate_playback(340.0, 320)
res['glide'] = text()
setup(fan_behind, mode='Mixed', fan=7, heat=5)
rc.evaluate_playback(340.0, 380)
res['plain_waits'] = text()
RESULT = res
""")
    check('HUNT-996 Mixed direction: following '
          'a decreasing prompt does not flip it '
          'time due, overshooting an increasing '
          'change keeps its time due prompt',
          out['dec_warn'] == 'In 10F: Fan 5'
          and out['dec_followed'] == 'In 10F: Fan 5'
          and out['inc_overshot']
              == 'Background: Heat 7', out)
    check('HUNT-997 firstKnown Mixed: no BT '
          'prompt before its second, seconds '
          'countdown and due by time',
          out['fk_early'] == ''
          and out['fk_warn']
              == 'In 20s: Fan 3, first recorded'
          and out['fk_due']
              == 'Background: Fan 3, first '
                 'recorded', out)
    check('HUNT-998 Drop by time in Mixed '
          'prompts past a never crossing '
          'decreasing BT event, aid dismissed '
          'and junk temp included, while a '
          'Heat due behind it still waits',
          out['drop_past'] == 'Background: Drop now'
          and out['drop_dismissed']
              == 'Background: Drop now'
          and out['drop_junk_temp']
              == 'Background: Drop now'
          and out['heat_waits'] == '', out)
    check('HUNT-999 widened time ramp glide '
          'shows past a BT beyond lead event, '
          'plain countdown behind it waits',
          out['glide']
              == 'In 80s: Heat ramp 6.9 to 7'
          and out['plain_waits'] == '', out)
    targeted_recover()
    out = probe(FAKE + """
res = {}
system.tag.writeBlocking(
    [rc.PLOTTER_TAG],
    [system.util.jsonEncode(['B2'] + [''] * 8)])
rb.stage_detail(1042)
res['before'] = rc.plotter_read_state('detail')
s = mk()
s.view.custom.selBatchNumber = 1043
try:
    rb.set_background(s)
except:
    pass
res['ghosted'] = rc.plotter_read_state('detail')
rc.clear_background()
res['cleared'] = rc.plotter_read_state('detail')
fn, alog = ra.build_alog_text(1043)
class _F(object):
    name = fn
    def getBytes(self):
        import java.lang
        return java.lang.String(
            alog).getBytes('UTF-8')
class _E(object):
    file = _F()
s2 = mk()
s2.view.custom.bgNote = ''
res['upload_note'] = ra.stage_background_upload(
    s2, _E())
res['uploaded'] = rc.plotter_read_state('detail')
rc.clear_background()
res['cleared2'] = rc.plotter_read_state('detail')
system.tag.writeBlocking(
    [rc.PLOTTER_TAG],
    [system.util.jsonEncode([''] * 9)])
rb.stage_detail(1042)
RESULT = res
""")
    check('HUNT-1001 ghost restage: detail B2 '
          'draws after set_background and after '
          'a background upload, and comes down '
          'after each clear, no manual restage',
          out['before']['drawn'][0] is False
          and out['ghosted']['drawn'][0] is True
          and out['cleared']['drawn'][0] is False
          and out['uploaded']['drawn'][0] is True
          and out['cleared2']['drawn'][0] is False,
          out)
    targeted_recover()
    out = probe(FAKE + """
res = {}
def bundle(meta):
    return {'roasteryBackup': 2,
            'batches': [{'batchNumber': 5,
                         'beanName': 'X',
                         'document': {
                             'beanName': 'X',
                             'metadata': meta},
                         'series': []}],
            'beanStock': [], 'blendRecipes': [],
            'roastSchedule': []}
res['amounts'] = []
for meta in ({'ChargeWeightG': 1e308},
             {'ChargeWeightG': True},
             {'ChargeWeightG': '999999'},
             {'MoisturePct': 5000},
             {'DensityGL': -5},
             {'ChargeWeightG': 200.0}):
    try:
        rb._plan_backup(bundle(meta))
        res['amounts'].append('planned')
    except ValueError:
        res['amounts'].append('refused')
b = bundle({})
b['sanitizedNotes'] = ['x' * 100000] * 20
plan = rb._plan_backup(b)
res['notes_total'] = sum(
    len(n) for n in plan['sanitizedNotes'])
res['notes_count'] = len(plan['sanitizedNotes'])
b = bundle({})
b['blendRecipes'] = [
    {'recipe': 'R', 'total': 100,
     'name1': 'y' * 100000, 'pct1': 50,
     'name2': '', 'pct2': 0,
     'name3': '', 'pct3': 0}]
try:
    rb._plan_backup(b)
    res['blend_plan'] = 'planned'
except ValueError:
    res['blend_plan'] = 'refused'
san = rb._sanitize_backup_bundle(
    system.util.jsonDecode(
        system.util.jsonEncode(b)))
res['blend_sanitized'] = [
    len(san['blendRecipes'][0]['name1']),
    san.get('sanitizedNotes')]
b2 = bundle({})
b2['sanitizedNotes'] = ['x' * 100000] * 20
san2 = rb._sanitize_backup_bundle(b2)
res['san_notes'] = [
    len(san2['sanitizedNotes']),
    sum(len(n) for n in san2['sanitizedNotes']),
    san2['sanitizedNotes'][-1]]
# HUNT-1003 curve_points junk cells.
rows = [['junk', None, '300', '10', '5', '5'],
        ['60.9', None, '300', None, '5.9', '5'],
        ['30', None, '250', '10', '5', '5']]
ds = system.dataset.toDataSet(rc.CURVE_COLS, rows)
system.tag.writeBlocking([rc.CURVE_SAMPLES], [ds])
res['curve'] = [
    (p['t'], p['bt'], p['ror'], p['fan'],
     p['heat']) for p in rc.curve_points()]
rc.clear_curve_samples()
# HUNT-1006 derive duplicate second last wins
# through the real series of a staged batch
# shape: dedupe_pairs is the shared door.
res['dedupe'] = rc.dedupe_pairs(
    [(0.0, 200.0), (60.0, 250.0),
     (60.0, 400.0), (120.0, 450.0)])
# HUNT-1004 fan heat bisect shapes.
p = {'etypes': ['Fan', 'Drum', 'Damper',
                'Burner', '--'],
     'specialevents': [0, 10, 10, 20],
     'specialeventstype': [0, 0, 0, 3],
     'specialeventsvalue': [0, 6, 3.5, 6]}
fe, he, level_at, trace = ra._fan_heat_series(
    p, [float(i) for i in range(30)], 0.0, 'F')
res['fanheat'] = [
    level_at(fe, -1), level_at(fe, 0),
    level_at(fe, 9), level_at(fe, 10),
    level_at(he, 19), level_at(he, 20),
    [(t['t'], t['label']) for t in trace]]
# HUNT-1005 export caps and gates.
def mkbatch(meta, curves=None):
    doc = {'metadata': meta, 'events': {},
           'artisan': {
               'curves': curves or {
                   'mode': 'F',
                   'timex': [0.0, 60.0, 120.0],
                   'temp1': [-1.0] * 3,
                   'temp2': [200.0, 250.0, 300.0],
                   'chargeIndex': 0},
               'identity': {'roastbatchpos': 1,
                            'roastUUID': 'abc'},
               'settings': {}}}
    return {'batchNumber': 7, 'document': doc,
            'roastStart': None}
meta = {'ChargeWeightG': 1e308,
        'WeightOutG': 500.0, 'DensityGL': 1e308,
        'MoisturePct': 5000.0,
        'VolumeInMl': 1e308,
        'AmbientTempF': 1e308,
        'RoasterSizeKg': 1e308,
        'WholeColor': 1e308,
        'BeanSizeMinMm': 1e308, 'BeanName': 'x'}
prof = ra.batch_to_profile(mkbatch(meta))
res['export'] = [
    prof.get('weight'), prof.get('density'),
    prof.get('moisture_greens'),
    prof.get('volume'),
    prof.get('ambientTemp'),
    prof.get('roastersize'),
    prof.get('whole_color'),
    prof.get('beansize_min')]
curves = {'mode': 'X', 'timex': [0.0, 60.0],
          'temp1': [-1.0, -1.0],
          'temp2': [200.0, 250.0],
          'chargeIndex': 0,
          'samplinginterval': 'junk'}
prof2 = ra.batch_to_profile(mkbatch({}, curves))
curves2 = dict(curves)
curves2['mode'] = ['F']
curves2['samplinginterval'] = -5
prof3 = ra.batch_to_profile(mkbatch({}, curves2))
res['export_gates'] = [
    prof2['mode'], prof2['samplinginterval'],
    prof3['mode'], prof3['samplinginterval']]
# HUNT-1008 and 1009 alarm file shapes.
def alrm(**kw):
    base = {'alarmflags': [1],
            'alarmguards': [-1],
            'alarmnegguards': [-1],
            'alarmtimes': [-1],
            'alarmoffsets': [0],
            'alarmconds': [1],
            'alarmsources': [1],
            'alarmtemperatures': [400.0],
            'alarmactions': [0],
            'alarmbeep': [0],
            'alarmstrings': ['Hi']}
    base.update(kw)
    return system.util.jsonEncode(base)
defs, note = ra.alarms_from_alrm_text(
    alrm(alarmstrings=['x' * 300]))
res['alrm_long'] = [
    len(defs[0]['name']), len(defs[0]['message']),
    note, ra.build_alrm_text(defs)[2]]
defs, note = ra.alarms_from_alrm_text(
    alrm(alarmstrings=['']))
res['alrm_empty'] = [defs[0]['name'],
                     defs[0]['message'], note]
dup = '{"alarmflags":[0,0,0],' + alrm()[1:]
try:
    ra.alarms_from_alrm_text(dup)
    res['alrm_dup'] = 'loaded'
except ValueError:
    import sys as _sys
    res['alrm_dup'] = str(_sys.exc_info()[1])
RESULT = res
""")
    check('HUNT-1002 backup plan amounts: '
          'over-cap, bool, string, percent and '
          'negative metadata amounts refuse '
          'whole, an in-cap amount plans',
          out['amounts'] == ['refused'] * 5
          + ['planned'], out)
    check('HUNT-1007 backup message flood: '
          'plan notes cap at 20 by 500 chars, '
          'blend component name refuses in the '
          'plan and truncates named in the '
          'sanitizer, carried notes bound too',
          out['notes_total'] <= 10000
          and out['notes_count'] == 20
          and out['blend_plan'] == 'refused'
          and out['blend_sanitized'][0] == 500
          and any('component name' in n
                  for n in out['blend_sanitized'][1])
          and out['san_notes'][0] <= 20
          and out['san_notes'][1] <= 10000
          and out['san_notes'][2]
              == 'sanitized notes truncated', out)
    check('HUNT-1003 curve_points junk cells: '
          'junk t row skipped, fractional t '
          'rounds to the nearest second, junk '
          'ror and fractional fan read None, '
          'numeric strings still coerce',
          out['curve'] == [
              [30, 250.0, 10.0, 5, 5],
              [61, 300.0, None, None, 5]], out)
    check('HUNT-1006 duplicate second dedupe '
          'last wins at the shared door the '
          'derive read now uses',
          out['dedupe'] == [[0.0, 200.0],
                            [60.0, 400.0],
                            [120.0, 450.0]], out)
    check('HUNT-1004 fan heat bisect: levels '
          'before, at and after events and the '
          'trace last press labels unchanged',
          out['fanheat'][:6]
              == [5, 1, 1, 3, 5, 5]
          and out['fanheat'][6] == [
              [0.0, 'Fan 0%'], [10.0, 'Fan 25%'],
              [20.0, 'Heat 50%']], out)
    check('HUNT-1005 alog export amounts cap '
          'at the top level like the computed '
          'block, junk mode reads F and junk '
          'samplinginterval reads the median '
          'delta',
          out['export'] == [[0.0, 500.0, 'g'],
                            None, None, None, None,
                            0.0, None, None]
          and out['export_gates']
              == ['F', 60.0, 'F', 60.0], out)
    check('HUNT-1008 alrm long and empty '
          'strings: name truncation named at '
          'load with no false distinct name '
          'export note, empty string loads '
          'generated name named',
          out['alrm_long'][0] == 200
          and out['alrm_long'][1] == 300
          and 'name was shortened'
              in out['alrm_long'][2]
          and out['alrm_long'][3] == ''
          and out['alrm_empty'][0] == 'Alarm 1'
          and out['alrm_empty'][1] == ''
          and 'empty alarm string'
              in out['alrm_empty'][2], out)
    check('HUNT-1009 alrm duplicate JSON keys '
          'refuse by name instead of keeping '
          'the last array silently',
          'duplicate key alarmflags'
              in out['alrm_dup'], out)
    targeted_recover()


def ui(pw, width, theme, page, shot, scroll=None):
    targeted_recover()
    P.write_tags([(R + 'AppSettings/ThemeMode',
                   theme)])
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 1400})
        pg = ctx.new_page()
        pg.goto(BASE + page,
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(8000)
        R81._dismiss(pg)
        pg.wait_for_timeout(1500)
        if scroll:
            R110.scroll_to(pg, scroll)
        loc = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/' + shot)
    finally:
        browser.close()
        targeted_recover()
    R110.geo_checks('%s %d %s' % (page, width,
                                  theme.lower()),
                    loc, width)
    return loc


def gap_checks(tag, loc):
    gaps = loc.get('gaps') or {}
    check('UI %s Warning lead spacing measured '
          'live: caption to stepper %s px, minus '
          'to plus %s px' % (
              tag, gaps.get('cap_to_stepper'),
              gaps.get('minus_to_plus')),
          gaps.get('cap_to_stepper') is not None
          and 6 <= gaps['cap_to_stepper'] <= 10
          and 60 <= gaps['minus_to_plus'] <= 76
          and gaps.get('minus_w', 0) >= 40,
          gaps)
    print('GAPS %s %s' % (tag, gaps))


def restore_checks():
    targeted_recover()
    probe(FAKE + "rb.stage_detail(1042)\n"
          "rc.build_live_curve()\nRESULT = 1\n")
    time.sleep(0.5)
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [B + 'State', B + 'BatchNumber',
             B + 'SimSeeking',
             R + 'PlaybackDueFan',
             R + 'PlaybackDueHeat',
             R + 'PlaybackDueDrop',
             R + 'PlaybackAidLeadSec',
             R + 'PlaybackAidFan',
             R + 'PlaybackRampFan',
             R + 'PlaybackRampLookaheadSec',
             R + 'PlaybackTriggerMode',
             R + 'AucLcdDelta',
             R + 'BackgroundCurveJson',
             R + 'BackgroundMainEventsJson',
             R + 'SelectedBatchNumber']
    vals = dict(zip(paths, R81.read_tags(paths)))
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    check('restore: batches 1042-1048, Idle 1042, '
          'due toggles on, lead 30, ramp off, '
          'lookahead 0, trigger Time, ghost '
          'cleared, custom slots unnamed',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
              == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[B + 'SimSeeking'] is False
          and vals[R + 'PlaybackDueFan'] is True
          and vals[R + 'PlaybackDueHeat'] is True
          and vals[R + 'PlaybackDueDrop'] is True
          and vals[R + 'PlaybackAidLeadSec'] == 30
          and vals[R + 'PlaybackRampFan'] is False
          and vals[R + 'PlaybackRampLookaheadSec'] == 0
          and vals[R + 'PlaybackTriggerMode'] == 'Time'
          and vals[R + 'AucLcdDelta'] is False
          and vals[R + 'BackgroundCurveJson'] in ('', None)
          and vals[R + 'BackgroundMainEventsJson']
              in ('', None)
          and vals[R + 'SelectedBatchNumber'] == 1042
          and customs == [''] * 4,
          (counts, nums, vals, customs))


def main():
    static_checks()
    deploy()
    try:
        R109.capture_originals()
        targeted_recover()
        for _try in range(10):
            warm = probe(FAKE + "RESULT = {'warm': 1}\n")
            if warm == {'warm': 1}:
                break
            time.sleep(1.0)
        lead_checks()
        due_checks()
        ramp_backup_checks()
        fixer_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            loc = ui(pw, 360, 'Dark', '/settings',
                     'r113-settings-360-dark.png',
                     scroll='WARNING LEAD')
            text = (loc.get('text') or '').lower()
            check('UI settings copy names due '
                  'prompt switches, warning lead '
                  'and Artisan semantics',
                  'fan due prompt' in text
                  and 'warning lead' in text
                  and 'detectbackgroundeventtime'
                      in text
                  and 'specialeventplayback' in text,
                  [ln for ln in text.splitlines()
                   if 'due prompt' in ln
                   or 'warning lead' in ln][:4])
            gap_checks('settings 360 dark', loc)
            ui(pw, 360, 'Dark', '/',
               'r113-roast-360-dark.png')
            loc = ui(pw, 320, 'Light', '/settings',
                     'r113-settings-320-light.png',
                     scroll='WARNING LEAD')
            gap_checks('settings 320 light', loc)
            ui(pw, 320, 'Light', '/',
               'r113-roast-320-light.png')
        restore_checks()
    finally:
        targeted_recover()
        R81.probe_teardown()
    print('R113 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
