#!/usr/bin/env python3
"""Round 106 verification. Feature HUNT-890 event
annotation templates and marker styling. Fixes
HUNT-891 to 904: ramp widened window past an
earlier beyond-lead event, AUC delta span
coverage and stale delta doors, BT fallback ramp
copy, same-second collapse no-change drop,
dismiss ramp identity, alog literal-only parse,
import caps over editor caps, stored phase print
caps, FC/Dry present metric door, backup bundle
bounds, loss/yield/density door, coerce junk
refusal, segment merge container normalize.
Targeted lab restore, the r105 shape."""
import glob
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
R = '[default]Roastery/'
SHOTS = LAB + '/r106-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src
probe = R81.probe
FAKE = R81.FAKE
GEO_JS = R94.GEO_JS
PLOT_TAG = R + 'PlotterEquationsJson'
ANNO_DEFAULTS = []
for _kind, _show in (('Fan', False), ('Heat', False),
                     ('Custom', True)):
    ANNO_DEFAULTS += [
        (_kind + 'AnnoTemplate', ''),
        (_kind + 'AnnoShow', _show),
        (_kind + 'AnnoColor', 'default'),
        (_kind + 'AnnoWidth', 1.5),
        (_kind + 'AnnoOpacity', 0.9)]


def find_all(node, name, out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get('meta', {}).get('name') == name:
            out.append(node)
        for ch in node.get('children', []) or []:
            find_all(ch, name, out)
    return out


def targeted_recover():
    try:
        probe(FAKE + "rc.reset_batch()\n"
              "rc.clear_background()\nRESULT = 1\n",
              timeout=60)
    except Exception as exc:
        print('targeted recover probe:', exc)
    R83.cleanup83()
    P.write_tags([
        (PLOT_TAG, '[]'),
        (R + 'PlotterLiveStateJson', '{}'),
        (R + 'PlotterDetailStateJson', '{}'),
        (R + 'PlaybackRampFan', False),
        (R + 'PlaybackRampHeat', False),
        (R + 'PlaybackRampLookaheadSec', 0),
        (R + 'AucLcdDelta', False),
        (R + 'AucDeltaText', '--'),
        (R + 'PlaybackTriggerMode', 'Time'),
        (R + 'AlarmSetsJson', '[]'),
        (R + 'PlaybackAidFan', True),
        (R + 'PlaybackAidHeat', True),
        (R + 'PlaybackAidDrop', True),
        (R + 'BackgroundCurveJson', ''),
        (R + 'BackgroundEventsJson', ''),
        (R + 'AppSettings/ThemeMode', 'System'),
        (B + 'State', 'Idle'),
        (B + 'BatchNumber', 1042),
        (B + 'FanLevel', 5), (B + 'HeatLevel', 5),
        (B + 'AucBegin', 'TP'),
        (B + 'AucBaseTempF', 212.0),
        (B + 'AucBaseFromEvent', False)]
        + [(R + n, v) for n, v in ANNO_DEFAULTS]
        + [(B + 'CustomEvent%dName' % i, '')
           for i in (1, 2, 3, 4)]
        + [(B + 'CustomEvent%dKind' % i, '')
           for i in (1, 2, 3, 4)]
        + [(B + 'CustomEvent%dEnabled' % i, True)
           for i in (1, 2, 3, 4)]
        + [(R + 'PressSlots/Slot%02d' % i, '')
           for i in range(16)])


def static_checks():
    core = src(R81.CORE)
    batches = src(R81.BATCHES)
    artisan = src(R81.ARTISAN)
    builder = src(BUILDER)
    setup = src(REPO + '/roastery/scripts/'
                'setup_roastery_v4_tags.py')
    check('HUNT-890 static: annotation engine, '
          'editor and 15 tags in builder, core, '
          'setup',
          all(n in core for n in (
              'HUNT-890', 'render_anno',
              'anno_template_error', 'anno_preview',
              'AnnoTemplate', 'AnnoOpacity'))
          and all(n in setup for n in (
              'FanAnnoTemplate', 'HeatAnnoShow',
              'CustomAnnoColor', 'CustomAnnoWidth',
              'CustomAnnoOpacity'))
          and 'Event Annotations' in builder)
    check('HUNT-891 to 904 static: fixer markers',
          all(('HUNT-%d' % n) in core
              for n in (891, 892, 893, 894, 895,
                        896, 901, 903))
          and all(('HUNT-%d' % n) in batches
                  for n in (899, 900, 901, 902, 904))
          and all(('HUNT-%d' % n) in artisan
                  for n in (897, 898))
          and 'data = eval(' not in artisan)
    view = json.load(open(VIEWS + '/SettingsDisplay'
                          '/view.json'))
    reset = find_all(view['root'], 'AnnoResetButton')
    fields = [find_all(view['root'], n) for n in (
        'FanAnnoTemplateIn', 'HeatAnnoTemplateIn',
        'CustomAnnoTemplateIn', 'FanAnnoShowCheck',
        'CustomAnnoColorDrop')]
    check('HUNT-890 static: editor fields and '
          'native Reset button',
          len(reset) == 1
          and reset[0]['type'] == 'ia.input.button'
          and all(len(f) == 1 for f in fields))
    playback = json.dumps(json.load(open(
        VIEWS + '/SettingsPlayback/view.json')))
    check('HUNT-894 static: BT fallback ramp copy '
          'honest in Settings',
          'falling back to time' in playback
          and 'ramps by' in playback
          and 'lookahead' in playback)
    # Button rule and inline spacing, whole project:
    # every onClick rides a native button, every
    # style carries classes only.
    bad_btn = []
    bad_style = []
    for path in glob.glob(VIEWS + '/*/view.json'):
        doc = json.load(open(path))

        def walk(node):
            if isinstance(node, dict):
                events = node.get('events') or {}
                if 'onClick' in json.dumps(events) \
                        and node.get('type') \
                        != 'ia.input.button':
                    bad_btn.append(
                        (path, node.get('type')))
                props = node.get('props') or {}
                style = props.get('style') or {}
                if isinstance(style, dict):
                    for key in style:
                        if key != 'classes':
                            bad_style.append(
                                (path, key))
                for ch in node.get('children', []) \
                        or []:
                    walk(ch)
        walk(doc['root'])
    check('static: button rule, onClick only on '
          'ia.input.button', not bad_btn, bad_btn[:5])
    check('static: no inline spacing, style '
          'classes only', not bad_style,
          bad_style[:5])
    R81.scratch_build_check()


def anno_checks():
    out = probe(FAKE + """
ctx = {'kind': 'Fan', 'value': 7, 'descr': 'Fan 7',
       'bt': 340.4, 'ror': 33.36, 't': 340, 'fc': 299}
pre = dict(ctx, t=180)
res = {}
res['placeholders'] = rc.render_anno(
    '{type} {value} {BT}F {RoR} {time} {DTR}% {ET}', ctx)
res['artisan'] = rc.render_anno(
    '~type ~E ~Y2 ~R2 ~dFCs_ms ~DTR ~Y1', ctx)
res['cond_post'] = rc.render_anno(
    "'pre'\\"post\\"`win` ~E", ctx)
res['cond_pre'] = rc.render_anno(
    "'pre'\\"post\\"`win` ~E", pre)
res['cond_win'] = rc.render_anno(
    "'pre'\\"post\\"`win` ~E", dict(ctx, t=250))
res['nominal'] = rc.render_anno('{7High|5Mid} fan', ctx)
res['nominal_miss'] = rc.render_anno(
    '{5Mid} fan', dict(ctx, value=6))
res['math'] = rc.render_anno('~E*10 ~Y2-40 ~E/0', ctx)
res['unknown'] = rc.render_anno('~ZZ {nope}', ctx)
res['cap'] = rc.render_anno('x' * 40, ctx)
res['empty_label'] = rc.anno_label(
    'Fan', {'template': ''}, ctx)
res['custom_label'] = rc.anno_label(
    'Custom', {'template': ''},
    dict(ctx, kind='Custom', value=None, descr='  '))
res['preview'] = rc.anno_preview('Fan', '')
res['preview_tpl'] = rc.anno_preview(
    'Heat', '{type} {value} at {BT}')
res['err_long'] = rc.anno_template_error('x' * 121)
res['err_nul'] = rc.anno_template_error('a\\x00b')
res['err_ctrl'] = rc.anno_template_error('a\\nb')
res['err_ok'] = rc.anno_template_error('~E {BT}')
spec = dict((r[0], r[1]) for r in rc.SETTINGS_BACKUP_SPEC)
names = ['FanAnnoTemplate', 'FanAnnoShow',
         'HeatAnnoColor', 'CustomAnnoWidth',
         'CustomAnnoOpacity']
res['spec'] = [spec.get(k) for k in names]
res['roots'] = [rc.ROOT_SETTING_TAGS.get(k)
                for k in names]
res['bad'] = {}
for key, val in [('FanAnnoTemplate', 'x' * 121),
                 ('FanAnnoTemplate', 'a\\x00b'),
                 ('FanAnnoColor', 'chartreuse'),
                 ('FanAnnoWidth', 7.0),
                 ('FanAnnoShow', 'yes')]:
    try:
        rc.validate_backup_settings({key: val})
        res['bad'][key + str(val)[:6]] = 'accepted'
    except ValueError:
        res['bad'][key + str(val)[:6]] = 'refused'
res['good'] = rc.validate_backup_settings(
    {'FanAnnoTemplate': '{type} {value}',
     'FanAnnoShow': True,
     'CustomAnnoColor': '#db2777',
     'CustomAnnoWidth': 2.0,
     'CustomAnnoOpacity': 0.6})
res['carried'] = dict(
    (k, rc.backup_settings().get(k)) for k in names)
RESULT = res
""")
    check('HUNT-890 placeholders, artisan fields, '
          'ET dash',
          out['placeholders']
          == 'Fan 7 340F 33.4 5:40 12.1% --'
          and out['artisan'].startswith('Fan 7 340')
          and out['artisan'].endswith(' --'), out)
    check('HUNT-890 conditional sections pre, '
          'window, post',
          out['cond_post'] == 'post 7'
          and out['cond_pre'] == 'pre 7'
          and out['cond_win'] == 'prewin 7', out)
    check('HUNT-890 nominal map, miss, math, '
          'unknown literal, 32 cap',
          out['nominal'] == 'High fan'
          and out['nominal_miss'] == 'fan'
          and out['math'] == '70 300.4 --'
          and out['unknown'] == '~ZZ {nope}'
          and len(out['cap']) == 32
          and out['cap'].endswith('..'), out)
    check('HUNT-890 defaults unchanged, preview '
          'plugs, junk refusal',
          out['empty_label'] == 'FAN 7'
          and out['custom_label'] == 'CUSTOM'
          and out['preview'] == 'FAN 7'
          and out['preview_tpl'] == 'Heat 6 at 340'
          and out['err_long'] and out['err_nul']
          and out['err_ctrl']
          and out['err_ok'] is None, out)
    check('HUNT-890 backup carry and junk '
          'refuses whole',
          out['spec'] == ['annotemplate', 'bool',
                          'choice', 'choice', 'choice']
          and all(out['roots'])
          and all(v == 'refused'
                  for v in out['bad'].values())
          and len(out['good']) == 5
          and out['carried']['FanAnnoTemplate'] == ''
          and out['carried']['CustomAnnoWidth'] == 1.5,
          out)


def anno_live_checks():
    targeted_recover()
    members = ['State', 'StartTime',
               'FirstCrackStartElapsedSec',
               'CustomEvent1ElapsedSec',
               'CustomEvent1Name',
               'CustomEvent1TempF']
    base = dict(zip(members, R81.read_tags(
        [B + m for m in members])))
    snap = probe(
        "import system\n"
        "ds = system.tag.readBlocking("
        "['[default]Roastery/EventsLog'])[0].value\n"
        "rows = []\n"
        "if ds is not None:\n"
        "    for r in range(ds.rowCount):\n"
        "        rows.append([str(ds.getValueAt(r, c))"
        " for c in ds.columnNames])\n"
        "RESULT = rows\n")
    try:
        P.write_tags([
            (R + 'FanAnnoShow', True),
            (R + 'FanAnnoTemplate',
             '{type} {value} @{BT}'),
            (R + 'FanAnnoColor', '#db2777'),
            (R + 'HeatAnnoShow', True),
            (R + 'CustomAnnoTemplate',
             '{descr} {time}')])
        out = probe(
            "import system\nimport roastery.core as rc\n"
            "now = system.date.now()\n"
            "start = system.date.addSeconds(now, -700)\n"
            "rc.write_members([('State', 'Roasting'),"
            " ('StartTime', start),"
            " ('FirstCrackStartElapsedSec', 500),"
            " ('CustomEvent1ElapsedSec', 300),"
            " ('CustomEvent1Name', 'Note'),"
            " ('CustomEvent1TempF', 350.0)])\n"
            "rows = [[start, 200.0, 'stepper', 'Fan',"
            " 320.0, 7.0, 5.0],"
            " [start, 260.0, 'stepper', 'Heat',"
            " 335.0, 7.0, 6.0],"
            " [start, 265.0, 'stepper', 'Fan',"
            " 336.0, 8.0, 6.0]]\n"
            "ds = system.dataset.toDataSet("
            "rc.LOG_COLS, rows)\n"
            "system.tag.writeBlocking("
            "[rc.EVENTS_LOG], [ds])\n"
            "RESULT = {'items':"
            " rc.event_reference_lines(None),"
            " 'compact':"
            " rc.event_reference_lines_compact(None)}\n")
        texts = [i['label']['text']
                 for i in out['items']]
        check('HUNT-890 live staged labels, Fan '
              'template color, Heat shipped, '
              'Custom template',
              'Fan 7 @320' in texts
              and 'HEAT 6' in texts
              and 'Note 5:00' in texts
              and any(i['label']['color'] == '#db2777'
                      for i in out['items']), texts)
        check('HUNT-890 clearance: crowded labels '
              'drop in compact',
              sum(1 for i in out['compact']
                  if i['label']['visible'])
              <= sum(1 for i in out['items']
                     if i['label']['visible']),
              [(i['label']['text'],
                i['label']['visible'])
               for i in out['compact']])
        P.write_tags([
            (R + 'FanAnnoShow', False),
            (R + 'HeatAnnoShow', False),
            (R + 'FanAnnoTemplate', ''),
            (R + 'CustomAnnoTemplate', ''),
            (R + 'FanAnnoColor', 'default')])
        out2 = probe(
            "import roastery.core as rc\n"
            "RESULT = rc.event_reference_lines(None)\n")
        texts2 = [i['label']['text'] for i in out2]
        check('HUNT-890 defaults reproduce shipped '
              'chart',
              'NOTE' in texts2
              and not any(t.startswith('FAN')
                          or t.startswith('HEAT')
                          for t in texts2), texts2)
        P.write_tags([(R + 'CustomAnnoShow', False)])
        out3 = probe(
            "import roastery.core as rc\n"
            "RESULT = rc.event_reference_lines(None)\n")
        note = [i for i in out3
                if i['label']['text'] == 'NOTE']
        check('HUNT-890/965 custom hide drops '
              'line and label',
              len(note) == 0,
              out3)
    finally:
        P.write_tags(
            [(B + m, base[m]) for m in members
             if base[m] is not None]
            + [(R + n, v) for n, v in ANNO_DEFAULTS])
        probe(
            "import system\nimport roastery.core as rc\n"
            "rows = %r\n"
            "out = []\n"
            "for r in rows:\n"
            "    out.append([system.date.parse(r[0],"
            " 'yyyy-MM-dd HH:mm:ss.SSS')"
            " if r[0] != 'None' else None,"
            " float(r[1]), r[2], r[3], float(r[4]),"
            " float(r[5]), float(r[6])])\n"
            "ds = system.dataset.toDataSet("
            "rc.LOG_COLS, out) if out else "
            "rc.empty_log_dataset()\n"
            "system.tag.writeBlocking("
            "[rc.EVENTS_LOG], [ds])\n"
            "RESULT = ds.rowCount\n" % (snap,))
        if base['StartTime'] is None:
            probe("import roastery.core as rc\n"
                  "rc.write_members("
                  "[('StartTime', None)])\n"
                  "RESULT = 1\n")
        targeted_recover()


FIXER = FAKE + r'''
import roastery.artisan as ra
import copy
R = '[default]Roastery/'
res = {}

def trial(fn):
    try:
        return fn()
    except Exception as e:
        return 'EXC %s: %s' % (type(e).__name__, e)

def setup(events, mode='Time', ramp_fan=True,
          ramp_heat=False, look=60, aid_fan=True,
          aid_heat=True, aid_drop=True, fired=None,
          tp=60):
    system.tag.writeBlocking(
        [rc.BACKGROUND_EVENTS_TAG,
         R + 'PlaybackTriggerMode',
         R + 'PlaybackRampFan', R + 'PlaybackRampHeat',
         R + 'PlaybackRampLookaheadSec',
         R + 'PlaybackAidFan', R + 'PlaybackAidHeat',
         R + 'PlaybackAidDrop'],
        [system.util.jsonEncode(events), mode,
         ramp_fan, ramp_heat, look, aid_fan,
         aid_heat, aid_drop])
    rc.write_members([('State', 'Roasting'),
                      ('PlaybackEnabled', True),
                      ('PlaybackActive', False),
                      ('PlaybackText', ''),
                      ('_PlaybackFiredJson',
                       system.util.jsonEncode(
                           fired or [])),
                      ('TurningPointElapsedSec', tp),
                      ('FanLevel', 5),
                      ('HeatLevel', 5)])

def ev(temp, elapsed):
    rc.evaluate_playback(temp, elapsed)
    v = rc.read_members(['PlaybackText',
                         'PlaybackActive',
                         '_PlaybackFiredJson',
                         'FanLevel', 'HeatLevel'])
    return [v['PlaybackText'], v['PlaybackActive'],
            v['_PlaybackFiredJson'], v['FanLevel'],
            v['HeatLevel']]

def aidkey(e):
    return 'aid:' + rc._playback_key(e)

FAN210 = {'t': 210.0, 'kind': 'Fan', 'level': 7,
          'from': 5}
HEAT200 = {'t': 200.0, 'kind': 'Heat', 'level': 6,
           'from': 9}
DROP200 = {'t': 200.0, 'kind': 'Drop', 'level': None}
# HUNT-891 hunter A1 shapes
setup([HEAT200, FAN210])
res['a1'] = ev(300.0, 130)
setup([HEAT200, FAN210], aid_heat=False)
res['a1_aid_off'] = ev(300.0, 130)
setup([HEAT200, FAN210], fired=[aidkey(HEAT200)])
res['a1_dismissed'] = ev(300.0, 130)
setup([DROP200, FAN210], aid_drop=False)
res['a1_drop_off'] = ev(300.0, 130)
setup([HEAT200, FAN210], ramp_heat=True)
res['a1_heat_ramps'] = ev(300.0, 130)
# due order: earlier Heat due first at 200
setup([HEAT200, FAN210])
res['a1_due_order'] = ev(300.0, 200)
# BT order: earlier BT event beyond degree lead,
# later time fallback ramp must not jump it
setup([{'t': 200.0, 'kind': 'Heat', 'level': 6,
        'from': 9, 'bt': 380.0}, FAN210], mode='BT')
res['a1_bt_order'] = ev(320.0, 130)
# HUNT-894 BT fallback ramps by time + lookahead
FB = {'t': 200.0, 'kind': 'Fan', 'level': 7,
      'from': 5, 'bt': 350.0}
setup([FB], mode='BT', tp=-1)
res['a4_pre_tp'] = ev(300.0, 130)
setup([FAN210], mode='BT', tp=60)
res['a4_no_bt'] = ev(300.0, 130)
setup([FB], mode='BT', tp=60)
res['a4_bt_true'] = ev(320.0, 130)
# HUNT-895 collapse
res['collapse464'] = rc.build_background_events(
    [(0, 4, 9, 200.0), (100, 6, 9, 300.0),
     (100, 4, 9, 301.0), (200, 4, 9, 350.0)],
    500, 415.0)
res['collapse467'] = rc.build_background_events(
    [(0, 4, 9, 200.0), (100, 6, 9, 300.0),
     (100, 7, 9, 301.0), (200, 7, 9, 350.0)],
    500, 415.0)
setup(res['collapse464'], look=60)
res['collapse_aid'] = ev(300.0, 80)
res['collapse_due'] = ev(300.0, 100)
# HUNT-896 stale dismiss + normal dismiss
setup([{'t': 200.0, 'kind': 'Fan', 'level': 7,
        'from': 5}], look=0)
res['stale_showing'] = ev(300.0, 180)
system.tag.writeBlocking(
    [rc.BACKGROUND_EVENTS_TAG],
    [system.util.jsonEncode(
        [{'t': 400.0, 'kind': 'Fan', 'level': 8,
          'from': 5},
         {'t': 500.0, 'kind': 'Drop',
          'level': None}])])
rc.dismiss_prompt()
res['stale_fired'] = rc.read_members(
    ['_PlaybackFiredJson'])['_PlaybackFiredJson']
setup([{'t': 200.0, 'kind': 'Fan', 'level': 7,
        'from': 5},
       {'t': 210.0, 'kind': 'Heat', 'level': 6,
        'from': 9}], look=0)
res['dismiss_showing'] = ev(300.0, 180)
rc.dismiss_prompt()
res['dismiss_fired'] = rc.read_members(
    ['_PlaybackFiredJson'])['_PlaybackFiredJson']
res['dismiss_next'] = ev(300.0, 180)
res['dismiss_due'] = ev(300.0, 200)
# HUNT-892 AUC coverage
def ghost(pairs):
    system.tag.writeBlocking(
        [rc.BACKGROUND_JSON],
        [system.util.jsonEncode(pairs)])
ghost([[0, 300.0], [100, 300.0], [400, 300.0],
       [500, 300.0]])
res['hole_mid'] = rc.auc_delta_text(
    660.0, 0, 212.0, 450)
res['hole_before_begin'] = rc.auc_delta_text(
    146.7, 400, 212.0, 500)
res['begin_in_hole'] = rc.auc_delta_text(
    200.0, 250, 212.0, 450)
ghost([[0, 300.0], [100, 300.0], [220, 300.0],
       [300, 300.0]])
res['gap_120'] = rc.auc_delta_text(440.0, 0, 212.0, 300)
ghost([[0, 300.0], [100, 300.0], [221, 300.0],
       [300, 300.0]])
res['gap_121'] = rc.auc_delta_text(440.0, 0, 212.0, 300)
ghost([[200, 300.0], [300, 300.0]])
res['late_start'] = rc.auc_delta_text(
    440.0, 0, 212.0, 300)
ghost([[300, 380.0]])
res['single'] = rc.auc_delta_text(500.0, 0, 212.0, 300)
ghost([[0, 300.0], [60, 300.0], [120, 300.0],
       [180, 300.0], [240, 300.0], [300, 300.0]])
res['covered'] = rc.auc_delta_text(440.0, 0, 212.0, 300)
res['begin_after'] = rc.auc_delta_text(
    0.0, 510, 212.0, 300)
# HUNT-893 stale delta doors
system.tag.writeBlocking([R + 'AucDeltaText'], ['+50'])
rc.write_members([('State', 'Complete')])
ghost([[0, 300.0], [100, 300.0]])
rc.dash_bg_deviation()
res['restage_dash'] = system.tag.readBlocking(
    [R + 'AucDeltaText'])[0].value
system.tag.writeBlocking([R + 'AucDeltaText'], ['+50'])
rc._dash_post_drop_readouts()
res['post_drop_dash'] = system.tag.readBlocking(
    [R + 'AucDeltaText'])[0].value
system.tag.writeBlocking([R + 'AucDeltaText'], ['+50'])
rc.apply_backup_settings([('AucBegin', 'Charge')])
res['backup_dash'] = system.tag.readBlocking(
    [R + 'AucDeltaText'])[0].value
# HUNT-897 alog literal only
res['alog_attr'] = trial(lambda: ra.parse_alog(
    "{'timex':[0],'temp2':[200],"
    "'x':(1).__class__.__name__}"))
res['alog_call'] = trial(lambda: ra.parse_alog(
    "{'timex':[0],'temp2':[200],"
    "'x':().__class__.__base__.__subclasses__()}"))
res['alog_arith'] = trial(lambda: ra.parse_alog(
    "{'timex':[0],'temp2':[200],'x':1+2}"))
_p = ra.parse_alog(
    "{'timex':[0,60],'temp2':[200.0,-1],"
    "'t':(1,2),'s':{3,4},'b':True,'n':None,"
    "'i':inf,'ni':-inf,'nan':nan,'neg':-5}")
res['alog_shapes'] = [
    _p['t'], sorted(_p['s']), _p['b'], _p['n'],
    str(_p['i']), str(_p['ni']),
    _p['nan'] != _p['nan'], _p['neg']]
# HUNT-898 import caps
def prof(**kw):
    p = {'mode': 'F',
         'timex': [0, 60, 120, 180, 240, 300, 360,
                   420, 480, 540, 600, 630],
         'temp2': [200, 180, 190, 220, 260, 300,
                   340, 380, 400, 410, 415, 415],
         'temp1': [-1] * 12,
         'timeindex': [0, 5, 7, 0, 0, 0, 11, 0],
         'beans': 'Bean'}
    p.update(kw)
    doc, pts, params = ra.profile_to_batch(p, 9999)
    m = doc['metadata']
    return [m.get('ChargeWeightG'),
            m.get('WeightOutG'),
            m.get('DefectsWeightG'),
            m.get('VolumeInMl'),
            m.get('VolumeOutMl'),
            doc.get('weightLossPct'),
            doc.get('loss')]
res['import_w'] = prof(weight=[5000, 4300, 'g'])
res['import_vol'] = prof(volume=[500000, 600000, 'ml'])
res['import_defects'] = prof(
    weight=[200, 170, 'g'], defects_weight=6000)
# HUNT-899 outcome caps
def doc(**kw):
    d = {'events': {'charge': {'t': 0},
                    'dryEnd': {'t': 240},
                    'fcStart': {'t': 510},
                    'drop': {'t': 630}},
         'metadata': {'WeightOutG': 170},
         'totalSec': 630, 'dropTempF': 415,
         'phases': {'dryingSec': 240,
                    'maillardSec': 270,
                    'developmentSec': 120,
                    'dtrPct': 19.0},
         'weightLossPct': 15.0, 'auc': 2100.0}
    for k, v in kw.items():
        if k == 'phases':
            d['phases'].update(v)
        else:
            d[k] = v
    return d
res['out_ok'] = rb.roast_again_outcome_text(doc())
res['out_dtr135'] = rb.roast_again_outcome_text(
    doc(phases={'dtrPct': 135.0}))
res['out_dtr_bool'] = rb.roast_again_outcome_text(
    doc(phases={'dtrPct': True}))
res['out_dtr_str'] = rb.roast_again_outcome_text(
    doc(phases={'dtrPct': '19'}))
res['out_splits_neg'] = rb.roast_again_outcome_text(
    doc(phases={'dryingSec': -240,
                'maillardSec': 750}))
res['out_splits_huge'] = len(
    rb.roast_again_outcome_text(
        doc(phases={'dryingSec': 1e308})))
res['out_loss_huge'] = len(
    rb.roast_again_outcome_text(
        doc(weightLossPct=1e308)))
res['out_total_bool'] = rb.roast_again_outcome_text(
    doc(totalSec=True))
# HUNT-900 present door
def slot(number, fc_t):
    pts = [(float(t), 200.0 + 0.35 * t)
           for t in range(0, 631, 10)]
    d = doc()
    d['beanName'] = 'Bean'
    d['events'] = {
        'charge': {'t': 0, 'tempF': 200},
        'dryEnd': {'t': 240, 'tempF': 300},
        'fcStart': {'t': fc_t, 'tempF': 385},
        'drop': {'t': 630, 'tempF': 415}}
    d['metadata'] = {'ChargeWeightG': 200,
                     'WeightOutG': 170}
    return {'slot': 'A' if number == 1 else 'B',
            'number': number, 'bean': 'Bean',
            'points': pts, 'rors': {},
            'events': {'CHARGE': 0, 'DROP': 630},
            'doc': d}
for label, fc in [('fc_ok', 510), ('fc_bool', True),
                  ('fc_huge', 999999),
                  ('fc_frac', 0.4), ('fc_str', '510')]:
    def go(fc=fc):
        rows = rb.compare_metrics_rows(
            [slot(1, fc), slot(2, 510)], {},
            {'A': 0, 'B': 0})
        return dict((r[0], r[1]) for r in rows
                    if r[0] in ('FC Start', 'Dev',
                                'DTR'))
    res[label] = trial(go)
res['dry_junk'] = [
    rb._dry_end_present(
        {'events': {'dryEnd': {'t': v}}})
    for v in (240, True, '240', 0.4, 999999)]
# HUNT-901 backup bounds
def plan(bundle):
    p = rb._plan_backup(bundle)
    return [len(p['batches']), len(p['stock']),
            [len(b['series']) for b in p['batches']][:3],
            [k for k, v in (p['settings'] or [])]]
base = {'roasteryBackup': 2, 'batches': [],
        'beanStock': [], 'blendRecipes': [],
        'roastSchedule': []}
b = copy.deepcopy(base)
b['settings'] = {
    'TargetPlanJson': '[[0,200],[630,415]]'
    + ' ' * 2000000}
res['bk_targetplan'] = trial(lambda: plan(b))
b = copy.deepcopy(base)
b['settings'] = {'TargetPlanJson': '[[0,200],[630,415]]'}
res['bk_targetplan_ok'] = trial(lambda: plan(b))
b = copy.deepcopy(base)
b['batches'] = [{'batchNumber': 1,
                 'beanName': 'x' * 1000000,
                 'document': {'beanName': 'Bean',
                              'notes': 'y' * 1000000},
                 'series': [{'t': i, 'bt': 200.0}
                            for i in range(200000)]}]
b['beanStock'] = [{'beanName': 'Bean%d' % i,
                   'stockG': 1}
                  for i in range(50000)]
res['bk_counts'] = trial(lambda: plan(b))
b = copy.deepcopy(base)
b['batches'] = [{'batchNumber': 1,
                 'beanName': 'Bean',
                 'document': {'beanName': 'Bean'},
                 'series': [{'t': i, 'bt': 200.0}
                            for i in range(200000)]}]
res['bk_series'] = trial(lambda: plan(b))
b = copy.deepcopy(base)
b['batches'] = [{'batchNumber': 1,
                 'beanName': 'x' * 501,
                 'document': {'beanName': 'Bean'},
                 'series': []}]
res['bk_name'] = trial(lambda: plan(b))
res['bk_text_cap'] = trial(
    lambda: rb.restore_backup_text(
        'x' * (rb.BACKUP_TEXT_MAX + 1)))
# sanitize truncates so own backup restores
b = copy.deepcopy(base)
b['batches'] = [{'batchNumber': 1,
                 'beanName': 'x' * 1000,
                 'document': {'beanName': 'Bean',
                              'notes': 'y' * 30000},
                 'series': [{'t': i, 'bt': 200.0}
                            for i in range(20000)]}]
b['beanStock'] = [{'beanName': 'Bean%d' % i,
                   'stockG': 1}
                  for i in range(6000)]
_san = rb._sanitize_backup_bundle(b)
res['bk_sanitize'] = [
    len(_san['batches'][0]['beanName']),
    len(_san['batches'][0]['document']['notes']),
    len(_san['batches'][0]['series']),
    len(_san['beanStock']),
    len(_san.get('sanitizedNotes') or []),
    trial(lambda: plan(_san))]
# HUNT-902 loss yield density
res['lyd_neg'] = rb.loss_yield_density(
    {'ChargeWeightG': 200, 'WeightOutG': 170,
     'DefectsWeightG': -100})
res['lyd_inf_dens'] = rb.loss_yield_density(
    {'ChargeWeightG': 1e308, 'VolumeInMl': 1e-308})
res['lyd_vol'] = rb.loss_yield_density(
    {'VolumeInMl': 1e-9, 'VolumeOutMl': 1e9})
res['lyd_inf_yield'] = rb.loss_yield_density(
    {'ChargeWeightG': 1e308, 'WeightOutG': 1e307})
res['lyd_ok'] = rb.loss_yield_density(
    {'ChargeWeightG': 200, 'WeightOutG': 170,
     'VolumeInMl': 400, 'VolumeOutMl': 600})
# HUNT-903 coerce
res['coerce_bool_w'] = trial(
    lambda: rc.coerce('ChargeWeightG', True))
res['coerce_list_bean'] = trial(
    lambda: rc.coerce('BeanName', ['x']))
res['coerce_bool_bean'] = trial(
    lambda: rc.coerce('BeanName', True))
res['coerce_str_w'] = rc.coerce('ChargeWeightG', '200')
res['apply_bool'] = trial(lambda: rb._apply_form(
    {'beanName': 'Bean', 'metadata': {}},
    {'WeightOutG': True, 'BeanName': ['x']}))
# HUNT-904 segment merge
pts = [(float(t), 200.0 + 0.35 * t)
       for t in range(0, 631, 10)]
sdoc = {'events': {'charge': {'t': 0},
                   'dryEnd': {'t': 240},
                   'fcStart': {'t': 510},
                   'drop': {'t': 630}}}
res['merge_list'] = trial(lambda: rb.segment_analysis(
    sdoc, pts, [], 'x2', merge=['x'])['summary'])
res['merge_dict'] = trial(lambda: rb.segment_analysis(
    sdoc, pts, [], 'x2', merge={'x': 1})['summary'])
res['mode_list'] = trial(lambda: rb.segment_analysis(
    sdoc, pts, [], ['x2'])['summary'])
RESULT = res
'''


def fixer_checks():
    targeted_recover()
    try:
        out = probe(FIXER, timeout=180)
    finally:
        targeted_recover()
    ramp = 'In 80s: Fan ramp 6.8 to 7'
    check('HUNT-891 later ramp shows past '
          'earlier beyond-lead, aid-off, '
          'dismissed and Drop blockers',
          out['a1'][0] == ramp
          and out['a1_aid_off'][0] == ramp
          and out['a1_dismissed'][0] == ramp
          and out['a1_drop_off'][0] == ramp, out)
    check('HUNT-891 ghost order kept: earlier '
          'ramp first, due first, BT order',
          out['a1_heat_ramps'][0]
          == 'In 70s: Heat ramp 6.2 to 6'
          and out['a1_due_order'][0]
          == 'Background: Heat 6'
          # HUNT-999 pin move: the widened time ramp
          # glide shows past a BT beyond lead event.
          and out['a1_bt_order'][0]
          == 'In 80s: Fan ramp 6.8 to 7', out)
    check('HUNT-894 BT fallback ramps by time, '
          'BT triggered does not widen',
          out['a4_pre_tp'][0]
          == 'In 70s: Fan ramp 6.9 to 7'
          and out['a4_no_bt'][0] == ramp
          and out['a4_bt_true'][0] == '', out)
    check('HUNT-895 collapse to original drops '
          'no-change event',
          len(out['collapse464']) == 1
          and out['collapse464'][0]['kind'] == 'Drop'
          and out['collapse467'][0]['level'] == 7
          and out['collapse_aid'][0] == ''
          and out['collapse_due'][0] == '', out)
    check('HUNT-896 dismiss matches ramp '
          'destination, stale restage silences '
          'nothing',
          out['stale_showing'][0]
          == 'In 20s: Fan ramp 6.8 to 7'
          and out['stale_fired'] == '[]'
          and 'aid:[200.0' in out['dismiss_fired']
          and out['dismiss_next'][0]
          == 'In 30s: Heat 6'
          and out['dismiss_due'][0]
          == 'Background: Fan 7', out)
    check('HUNT-892 AUC delta span coverage',
          out['hole_mid'] == '--'
          and out['hole_before_begin'] == '+0'
          and out['begin_in_hole'] == '--'
          and out['gap_120'] == '+0'
          and out['gap_121'] == '--'
          and out['late_start'] == '--'
          and out['single'] == '--'
          and out['covered'] == '+0'
          and out['begin_after'] == '--', out)
    check('HUNT-893/961 stale delta dashes at '
          'restage and backup apply, stands '
          'post-drop',
          out['restage_dash'] == '--'
          and out['post_drop_dash'] == '+50'
          and out['backup_dash'] == '--',
          (out['restage_dash'],
           out['post_drop_dash'],
           out['backup_dash']))
    check('HUNT-897 alog non-literal refuses, '
          'literal shapes parse',
          all(str(out[k]).startswith('EXC ValueError')
              for k in ('alog_attr', 'alog_call',
                        'alog_arith'))
          and out['alog_shapes']
          == [[1, 2], [3, 4], True, None, 'inf',
              '-inf', True, -5], out)
    fixture = open(
        LAB + '/artisan-fixtures/sample-roast.alog',
        encoding='utf-8').read()
    fout = probe(
        "import roastery.artisan as ra\n"
        "p = ra.parse_alog(%r)\n"
        "RESULT = [len(p), len(p['timex']), "
        "len(p['temp2']), p['mode']]\n" % fixture)
    check('HUNT-897 real .alog fixture parses',
          fout[0] > 100 and fout[1] == fout[2] == 226
          and fout[3] == 'F', fout)
    check('HUNT-898 import caps govern, loss '
          '14 percent on 5000/4300',
          out['import_w'][:2] == [5000.0, 4300.0]
          and abs(out['import_w'][5] - 14.0) < 0.01
          and out['import_vol'][3:5]
          == [500000.0, 600000.0]
          and out['import_defects'][2] == 6000.0,
          out)
    check('HUNT-899 outcome caps, bool and '
          'string reject, shares sane',
          'DTR 19.0%' in out['out_ok']
          and 'DTR' not in out['out_dtr135']
          and 'DTR' not in out['out_dtr_bool']
          and 'DTR' not in out['out_dtr_str']
          and 'Dry/Mai/Dev' not in
          out['out_splits_neg']
          and out['out_splits_huge'] < 100
          and out['out_loss_huge'] < 100
          and 'dropped' not in out['out_total_bool']
          and '24000' not in out['out_total_bool'],
          out)
    check('HUNT-900 FC/Dry present metric door',
          out['fc_ok']['DTR'] == '19.0%'
          and all(out[k]['DTR'] == '--'
                  and out[k]['Dev'] == '--'
                  and out[k]['FC Start'] == '--'
                  for k in ('fc_bool', 'fc_huge',
                            'fc_frac', 'fc_str'))
          and out['dry_junk']
          == [True, False, False, False, False],
          out)
    check('HUNT-901 backup bounds named, '
          'sanitize truncates to restorable',
          'target plan is malformed'
          in str(out['bk_targetplan'])
          and out['bk_targetplan_ok'][3]
          == ['TargetPlanJson']
          and 'over the 5000 row limit'
          in str(out['bk_counts'])
          and 'series rows' in str(out['bk_series'])
          and 'beanName over' in str(out['bk_name'])
          and 'character limit'
          in str(out['bk_text_cap'])
          and out['bk_sanitize'][:4]
          == [500, 20000, 10000, 5000]
          and out['bk_sanitize'][4] >= 3
          and out['bk_sanitize'][5][0] == 1, out)
    check('HUNT-902 loss yield density door',
          out['lyd_neg']['totalYieldPct'] == 85.0
          and out['lyd_inf_dens'] == {}
          and out['lyd_vol'] == {}
          and out['lyd_inf_yield'] == {}
          and out['lyd_ok']['volumeGainPct'] == 50.0
          and out['lyd_ok']['greenDensityGL'] == 500.0,
          out)
    check('HUNT-903 coerce junk refuses, form '
          'string still coerces',
          all(str(out[k]).startswith('EXC ValueError')
              for k in ('coerce_bool_w',
                        'coerce_list_bean',
                        'coerce_bool_bean'))
          and out['coerce_str_w'] == 200.0
          and out['apply_bool']['metadata'] == {},
          out)
    check('HUNT-904 segment merge container '
          'normalizes like mode',
          out['merge_list'] == out['mode_list']
          and out['merge_dict'] == out['mode_list']
          and 'RMSE' in out['merge_list'], out)


LOCATE_JS = """() => {
  const caps = {};
  const want = {'EVENT ANNOTATIONS':'Event Annotations',
    'FAN SHOW':'Fan show','FAN TEMPLATE':'Fan template',
    'FAN COLOR':'Fan color','HEAT TEMPLATE':'Heat template',
    'CUSTOM TEMPLATE':'Custom template',
    'CUSTOM OPACITY':'Custom opacity'};
  for (const e of document.querySelectorAll('*')) {
    const t = (e.innerText || '').trim();
    if (want[t] && e.children.length === 0) {
      const r = e.getBoundingClientRect();
      if (r.width > 0) caps[want[t]] = {x: r.x, y: r.y,
        w: r.width, h: r.height};
    }
  }
  const btns = [];
  for (const b of document.querySelectorAll('button')) {
    const r = b.getBoundingClientRect();
    if (r.width > 0 && r.height > 0)
      btns.push({t: (b.innerText || '').trim(),
                 x: r.x, y: r.y, w: r.width, h: r.height});
  }
  const inputs = [];
  for (const e of document.querySelectorAll('input')) {
    const r = e.getBoundingClientRect();
    if (r.width > 40 && r.height > 0)
      inputs.push({x: r.x, y: r.y, w: r.width,
                   h: r.height, v: e.value,
                   ph: e.placeholder || ''});
  }
  return {caps: caps, btns: btns, inputs: inputs,
          sw: document.documentElement.scrollWidth,
          text: document.body.innerText.slice(0, 90000)};
}"""


def ui_settings(pw, width, theme):
    tag = 'settings %d %s' % (width, theme.lower())
    tpl = R + 'FanAnnoTemplate'
    P.write_tags([
        (R + 'AppSettings/ThemeMode', theme),
        (tpl, '')])
    time.sleep(0.4)
    browser = pw.chromium.launch(
        args=['--no-sandbox'], timeout=60000)
    loc = {}
    g = {}
    edited = False
    reset = False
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
        pg.evaluate("""() => { for (const e of
          document.querySelectorAll('*')) {
          if ((e.innerText || '').trim()
              === 'EVENT ANNOTATIONS'
              && e.children.length === 0) {
            e.scrollIntoView({block: 'start'});
            break; } } }""")
        pg.wait_for_timeout(1200)
        loc = pg.evaluate(LOCATE_JS)
        cap = loc['caps'].get('Fan template')
        if cap:
            cands = [i for i in loc['inputs']
                     if i['ph']
                     == 'Empty: shipped label']
            cands.sort(key=lambda i: abs(
                i['y'] - cap['y'])
                + abs(i['x'] - cap['x']))
            if cands:
                i = cands[0]
                pg.mouse.click(i['x'] + i['w'] / 2,
                               i['y'] + i['h'] / 2)
                pg.keyboard.type(
                    '{type} {value} at {BT}')
                pg.keyboard.press('Tab')
                pg.wait_for_timeout(1800)
                edited = R81.tag(tpl) \
                    == '{type} {value} at {BT}'
        loc = pg.evaluate(LOCATE_JS)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(
            path=SHOTS + '/r106-settings-%d-%s.png'
            % (width, theme.lower()), full_page=True)
        pg.evaluate("""() => { for (const e of
          document.querySelectorAll('button')) {
          if ((e.innerText || '').trim()
              === 'Reset annotations') {
            e.scrollIntoView({block: 'center'});
            break; } } }""")
        pg.wait_for_timeout(800)
        loc2 = pg.evaluate(LOCATE_JS)
        btns = [x for x in loc2['btns']
                if x['t'] == 'Reset annotations']
        if btns:
            b = btns[0]
            pg.mouse.click(b['x'] + b['w'] / 2,
                           b['y'] + b['h'] / 2)
            pg.wait_for_timeout(1800)
            reset = R81.tag(tpl) == ''
    finally:
        browser.close()
        P.write_tags([
            (R + 'AppSettings/ThemeMode', 'System'),
            (tpl, '')])
    caps = loc.get('caps', {})
    check('HUNT-890 UI %s: annotations editor '
          'renders, fits width' % tag,
          all(k in caps for k in (
              'Event Annotations', 'Fan show',
              'Fan template', 'Fan color',
              'Heat template', 'Custom template',
              'Custom opacity'))
          and loc.get('sw', 9999) <= width + 1,
          (sorted(caps), loc.get('sw')))
    check('HUNT-890 UI %s: template edit lands, '
          'preview renders, Reset restores' % tag,
          edited and reset
          and 'Preview: Fan 7 at 340'
          in loc.get('text', ''),
          (edited, reset))
    offs = g.get('offs', [])
    check('HUNT-890 UI %s: button labels centered '
          'within 1px (%d buttons)'
          % (tag, len(offs)),
          len(offs) >= 8
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])
    gaps = []
    if 'Fan template' in caps \
            and 'Heat template' in caps:
        gaps.append(caps['Heat template']['y']
                    - caps['Fan template']['y'])
    if 'Heat template' in caps \
            and 'Custom template' in caps:
        gaps.append(caps['Custom template']['y']
                    - caps['Heat template']['y'])
    check('HUNT-890 UI %s: kind row spacing '
          'measured live, no overlap' % tag,
          len(gaps) == 2
          and all(x > 40 for x in gaps), gaps)


def restore_checks():
    targeted_recover()
    counts = R81._counts()
    nums = P.psql(
        "SELECT string_agg(batch_number::text, ',' "
        "ORDER BY batch_number) FROM batches")
    paths = [
        PLOT_TAG, R + 'AlarmSetsJson',
        R + 'PlaybackRampFan', R + 'PlaybackRampHeat',
        R + 'PlaybackRampLookaheadSec',
        R + 'AucLcdDelta', R + 'AucDeltaText',
        R + 'BackgroundCurveJson',
        R + 'BackgroundEventsJson',
        R + 'AppSettings/ThemeMode',
        B + 'State', B + 'BatchNumber']
    vals = dict(zip(paths, R81.read_tags(paths)))
    anno = dict(zip(
        [n for n, _v in ANNO_DEFAULTS],
        R81.read_tags([R + n for n, _v
                       in ANNO_DEFAULTS])))
    press = R81.read_tags(
        [R + 'PressSlots/Slot%02d' % i
         for i in range(16)])
    customs = R81.read_tags(
        [B + 'CustomEvent%dName' % i
         for i in (1, 2, 3, 4)])
    check('restore: batches 1042-1048, 0 events, '
          'Idle 1042, ghost cleared, ramp off, '
          'lookahead 0, delta off, plotter and '
          'alarm sets empty, custom unnamed, '
          'PressSlots empty, 15 anno defaults',
          counts == R81.BASE_COUNTS
          and str(nums).strip()
          == '1042,1043,1044,1045,1046,1047,1048'
          and vals[B + 'State'] == 'Idle'
          and vals[B + 'BatchNumber'] == 1042
          and vals[R + 'BackgroundCurveJson']
          in ('', None)
          and vals[R + 'BackgroundEventsJson']
          in ('', None)
          and vals[R + 'PlaybackRampFan'] is False
          and vals[R + 'PlaybackRampHeat'] is False
          and vals[R + 'PlaybackRampLookaheadSec'] == 0
          and vals[R + 'AucLcdDelta'] is False
          and vals[PLOT_TAG] == '[]'
          and vals[R + 'AlarmSetsJson'] == '[]'
          and all(v in ('', None) for v in customs)
          and all(v in ('', None) for v in press)
          and all(anno[n] == v
                  for n, v in ANNO_DEFAULTS),
          (counts, nums, vals, anno))


def main():
    static_checks()
    R81.probe_setup()
    try:
        anno_checks()
        anno_live_checks()
        fixer_checks()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            ui_settings(pw, 360, 'Dark')
            ui_settings(pw, 320, 'Light')
        restore_checks()
    finally:
        R81.probe_teardown()
    print('R106 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
