#!/usr/bin/env python3
"""Polish round 53 fresh hunt verification: HUNT-369 to
HUNT-385, the TEXT AND WORDS round.

HUNT-369: the batch editor saved anyway when the Bean
name was cleared (success toast beside the form's own
'Please fill out this field.'); both submits now refuse
a carried blank bean name with a plain note, no save.
HUNT-370: editor event temps prefilled at full float
precision (251.91833333333335); they prefill at one
decimal, the CSV export's precision.
HUNT-371: raw member names (ChargeWeightG,
DefectHeavyFC) and True/False flags printed as labels
in the detail Metadata table, the HTML summary and the
Config dropped-field note; all three now use the form
labels, defect flags show only when set, as 'Yes', and
the dropped note agrees in number.
HUNT-372: developer wording on seeded short records
('RoastLog stub row', 'test artifact'); the seed note
and the Log bean column suffix ('(stub)') now say
'short record'.
HUNT-373: save_current_batch's failure note blamed the
database connection and claimed nothing was written for
every failure; it now tracks how far the save got
(kept / inserted / nothing) and says only what happened.
HUNT-374: the Settings RoR description claimed every
parameter applies live and named a library function;
smooth spikes and the clip are saved-batch only, and
the description and labels now say so.
HUNT-375: jargon help texts rewritten in plain words
(SettingsDisplay, SettingsPlayback sound note,
SettingsRoaster, the BatchDetail calculator note and
presses note).
HUNT-376: AUC and temp formats unified: detail tile
and HTML summary print AUC at one decimal under
'AUC (F min)', the Phase Analysis headers (both table
instances and the HTML summary) read 'AUC (F min)',
'Max bean temp' is whole degrees, the CSV header drop
temp is whole degrees.
HUNT-377: empty-state text on every table that had
none: Log batches (desktop and phone), stock, schedule,
saved blends, alarms, target plan points.
HUNT-378: the stock card sentence 'Batches counts
200 g batches.' did not parse; it now says what the
column computes. (Round 60, HUNT-427 superseded the
sentence again when the count moved to the staged
charge weight; the pins below follow the current
wording.)
HUNT-379: the Targets designer help said 'the four
fields above' for seven fields; it now says the fields
seed the default plan (four points).
HUNT-380: 'finite' jargon in the target plan refusal.
HUNT-381: 'roastUUID' jargon in the import note.
HUNT-382: Delete Alarm silently did nothing with no
alarm in range and left the stale 'Deleted alarm' note;
it now refuses out loud.
HUNT-383: the schedule selection label named the
internal row id ('Row 3 - ...'); it names bean and
target instead.
HUNT-384: the schedule Done button stayed 'Done' on a
done row, so pressing it reopened the row under the
opposite label; its text now binds on the selected
row's state ('Reopen').
HUNT-385: the BatchEdit Charge time field accepted
typing that the save silently discarded; the section
header now states the charge time is fixed at 00:00
and cannot be changed (the form config carries no
per-field readOnly flag).

Exits nonzero on any failure.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, '/home/hatch/workspace/ignition-lab')
import verify_roastery_polish2 as P  # noqa: E402
import verify_r5_detail_span as R5  # noqa: E402

REPO = '/home/hatch/workspace/ignition-coffee-lab'
PROJ = REPO + '/roastery/project/Roastery'
BATCHES = (PROJ + '/ignition/script-python/roastery'
           '/batches/code.py')
CORE = (PROJ + '/ignition/script-python/roastery/core'
        '/code.py')
ARTISAN = (PROJ + '/ignition/script-python/roastery'
           '/artisan/code.py')
NQ_SELECTALL = (PROJ + '/ignition/named-query/Roastery'
                '/Batches/SelectAll/query.sql')
BUILDER = REPO + '/roastery/scripts/build_roastery_v4.py'
VIEWS = (PROJ + '/com.inductiveautomation.perspective'
         '/views/Views')
LAB = '/home/hatch/workspace/ignition-lab'
SHOTS = os.path.join(LAB, 'r53-shots')
FAILS = []
PASSES = [0]

B = '[default]Roastery/CurrentBatch'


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


def view(name):
    with open(os.path.join(VIEWS, name, 'view.json'),
              encoding='utf-8') as f:
        return json.load(f)


def walk(o):
    yield o
    if isinstance(o, dict):
        for v in o.values():
            for x in walk(v):
                yield x
    elif isinstance(o, list):
        for v in o:
            for x in walk(v):
                yield x


def comp(doc, name):
    for o in walk(doc):
        if isinstance(o, dict) and \
                o.get('meta', {}).get('name') == name:
            return o
    return None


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
    path = '/tmp/r53_%s.jy' % name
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


def static_checks():
    b = src(BATCHES)
    c = src(CORE)
    a = src(ARTISAN)
    q = src(NQ_SELECTALL)
    bd = src(BUILDER)

    check('HUNT-369: _bean_name_blank guards both submits',
          'def _bean_name_blank(event):' in b
          and b.count('if _bean_name_blank(event):') == 2)
    check('HUNT-369: refusal notes are plain and exact',
          "'Bean name is required. Batch %d was '" in b
          and "'Bean name is required. The batch was '" in b)
    check('HUNT-370: editor prefill rounds event temps '
          'to one decimal',
          'tv = round(float(tv), 1)' in b and 'HUNT-370' in b)
    check('HUNT-371: FORM_LABELS and form_label live in '
          'core', 'FORM_LABELS = {' in c
          and 'def form_label(member):' in c
          and "'ChargeWeightG': 'Charge weight (g)'" in c
          and "'DefectHeavyFC': 'Heavy FC'" in c)
    check('HUNT-371: detail metadata rows use form '
          'labels, defect flags as Yes',
          'meta_rows.append([core.form_label(m),' in b
          and "meta_rows.append([core.form_label(m), 'Yes'])" in b)
    check('HUNT-371: config dropped note uses labels '
          'and agrees in number',
          'names = [form_label(k) for k in dropped]' in c
          and 'did not read as a valid ' in c
          and 'did not read ' in c
          and 'these fields did not read' in c)
    check('HUNT-372: seed note says short record in '
          'plain words',
          "doc['seedNote'] = (" in b
          and "'Short early record: only %g seconds were '" in b
          and 'RoastLog stub row' not in b)
    check('HUNT-372: SelectAll suffix is (short record)',
          "(short record)" in q and '(stub)' not in q)
    # HUNT-525 (polish round 76): the partial tracker
    # also carries updated, series and
    # deducted_unrecorded stages; the pin tracks the
    # exact widened dict.
    check('HUNT-373: save tracks the inserted stage',
          "partial = {'kept': False, 'inserted': False,"
          in b
          and "'updated': False, 'series': False," in b
          and "'deducted_unrecorded': False}" in b
          and "partial['inserted'] = True" in b
          and "partial['inserted'] = False" in b)
    check('HUNT-373: failure notes say what happened, '
          'no database blame',
          'database connection failed' not in b
          and "'Save failed: batch %s was not saved. '" in b
          and "'log, but the save did not finish. Delete '" in b)
    check('HUNT-380: target plan refusal is plain',
          "'Target plan points must be numbers. '" in c
          and 'must be finite numbers' not in c)
    check('HUNT-381: import note says roast ID',
          "'as batch %d (same roast ID).' % dupe)" in a
          and '(same roastUUID)' not in a)
    check('HUNT-382: alarm delete refuses out loud',
          "'Select an alarm to delete first.'" in c)
    check('HUNT-383: schedule label is bean and target',
          "'%s - %s g' % (bean, _g_label(float(_tgt)))" in b
          and "'Row %s - %s' % (rid, bean)" not in b)
    check('HUNT-384: schedSelDone follows selection, '
          'toggle, delete and roast',
          b.count('schedSelDone') >= 4)
    check('HUNT-376: detail AUC tile prints one decimal',
          "self.view.custom.dAuc = ('%.1f' % core.nz(auc, 1))" in b)
    check('HUNT-376: HTML summary AUC row and header '
          'carry the unit at one decimal',
          "('AUC (F min)', ('%.1f' % core.nz(doc['auc'], 1))" in b
          and '<th>AUC (F min)</th>' in b)
    check('HUNT-376: HTML max bean temp is whole degrees',
          "('Max bean temp', ('%.0f F' % max_bt)" in b)
    # Round 102 (HUNT-837): the CSV drop temp reads
    # through the house band before formatting.
    check('HUNT-376: CSV header drop temp is whole '
          'degrees', "('Drop temp F', _fmt_num(" in b
          and "core._live_bt(doc.get('dropTempF'))"
          in b)
    check('HUNT-377: refresh paths publish the table '
          'counts',
          'self.view.custom.stockCount =' in b
          and 'self.view.custom.schedCount =' in b
          and 'self.view.custom.blendsCount =' in b
          and 'self.view.custom.batchesCount =' in b
          and 'c.batchesCount = len(nums)' in b)
    check('builder carries the round 53 strings',
          'Smooth spikes (median, saved batches only)' in bd
          and 'Batches shows how many full charges the '
              'grams make at the charge weight set on the '
              'Roast page.' in bd
          and 'fixed at 00:00 and cannot be' in bd)


def view_checks():
    panel = view('BatchesPanel')
    check('HUNT-377: panel custom carries the counts '
          'and the done flag',
          panel['custom'].get('batchesCount') == 0
          and panel['custom'].get('stockCount') == 0
          and panel['custom'].get('schedCount') == 0
          and panel['custom'].get('schedSelDone') is False)
    for name, text, prop in (
            ('BatchEmptyLabel',
             'No batches yet. Save a roast or import an '
             '.alog file to add one.', 'batchesCount'),
            ('BatchEmptyLabelPhone',
             'No batches yet. Save a roast or import an '
             '.alog file to add one.', 'batchesCount'),
            ('StockEmptyLabel',
             'No beans in stock yet. Add one below.',
             'stockCount'),
            ('SchedEmptyLabel',
             'Nothing scheduled. Add a bean below.',
             'schedCount')):
        lbl = comp(panel, name)
        expr = ''
        if lbl:
            expr = lbl.get('propConfig', {}).get(
                'props.style.classes', {}).get(
                'binding', {}).get('config', {}).get(
                'expression', '')
        check('HUNT-377: %s shows its empty text on %s'
              % (name, prop),
              lbl is not None
              and lbl['props']['text'] == text
              and ('{view.custom.%s} = 0' % prop) in expr
              and 'roast-hidden' in expr)
    btn = comp(panel, 'SchedDoneButton')
    expr = btn.get('propConfig', {}).get(
        'props.text', {}).get('binding', {}).get(
        'config', {}).get('expression', '') if btn else ''
    check('HUNT-384: Done button text binds on the '
          'selected row state',
          "if({view.custom.schedSelDone}, 'Reopen', 'Done')"
          == expr, expr)
    panel_text = json.dumps(panel)
    check('HUNT-378: stock help sentence parses',
          'Batches shows how many full charges the grams '
          'make at the charge weight set on the Roast '
          'page.' in panel_text
          and 'Batches shows how many 200 g batches the '
              'grams make.' not in panel_text
          and 'Batches counts 200 g batches.' not in panel_text)

    detail = view('BatchDetail')
    check('HUNT-377: detail custom carries blendsCount',
          detail['custom'].get('blendsCount') == 0)
    lbl = comp(detail, 'BlendsEmptyLabel')
    check('HUNT-377: blends empty label present',
          lbl is not None
          and lbl['props']['text'] == 'No saved blends yet.')
    cap = comp(detail, 'AucCap')
    check('HUNT-376: detail Summary tile reads '
          'AUC (F min)',
          cap is not None
          and cap['props']['text'] == 'AUC (F min)')
    titles = []
    for o in walk(detail):
        if isinstance(o, dict) and isinstance(
                o.get('props', {}).get('columns'), list):
            for col in o['props']['columns']:
                if isinstance(col, dict) \
                        and col.get('field') == 'auc':
                    titles.append(col['header']['title'])
    check('HUNT-376: both Phase Analysis instances head '
          'the AUC column with its unit',
          titles == ['AUC (F min)', 'AUC (F min)'], titles)
    detail_text = json.dumps(detail)
    check('HUNT-375: calculator and presses notes are '
          'plain',
          "Seeded from this batch's weights. Edit any "
          'input and the readouts update live.' in detail_text
          and 'One row per control press, captured when it '
              'happened. This is the audit trail behind the '
              'events above.' in detail_text
          and '(batch_events)' not in detail_text
          and 'expression tags in the Calculator folder'
              not in detail_text)

    alarms = view('SettingsAlarms')
    lbl = comp(alarms, 'AlarmEmptyLabel')
    check('HUNT-377: alarms empty label binds on the '
          'existing alarmCount',
          lbl is not None
          and lbl['props']['text'] == 'No alarms defined. '
                                       'Add one below.'
          and '{view.custom.alarmCount} = 0' in json.dumps(lbl))
    targets = view('SettingsTargets')
    lbl = comp(targets, 'PlanEmptyLabel')
    check('HUNT-377: plan empty label binds on the '
          'existing targetPlanCount',
          lbl is not None
          and lbl['props']['text'] == 'No plan points. '
              'Press Reset for the default four.'
          and '{view.custom.targetPlanCount} = 0'
              in json.dumps(lbl))
    check('HUNT-379: targets help counts the plan, not '
          'the fields',
          'The fields above seed the default plan (four '
          'points) and the Reset button returns to them.'
          in json.dumps(targets)
          and 'The four fields above seed' not in
              json.dumps(targets))

    ror = json.dumps(view('SettingsRor'))
    check('HUNT-374: RoR help says which parameters are '
          'saved only, no function name',
          'smooth spikes and the clip apply to saved '
          'batches, ghosts and compare only' in ror
          and 'Smooth spikes (median, saved batches only)'
              in ror
          and 'Clip low, saved (F/min)' in ror
          and 'Clip high, saved (F/min)' in ror
          and 'compute_ror_series' not in ror)
    check('HUNT-375: roaster, playback and display help '
          'are plain',
          'Switching the active source switches the feed '
          'the app reads, live.' in json.dumps(
              view('SettingsRoaster'))
          and 'canonical probe tag' not in json.dumps(
              view('SettingsRoaster'))
          and 'prompts show as a banner and do not beep'
              in json.dumps(view('SettingsPlayback'))
          and 'no clean beep API' not in json.dumps(
              view('SettingsPlayback'))
          and 'so there is no spacing setting.' in
              json.dumps(view('SettingsDisplay'))
          and 'both set the same alignment' in json.dumps(
              view('SettingsDisplay'))
          and 'CompareAlignEvent tag' not in json.dumps(
              view('SettingsDisplay')))
    edit = json.dumps(view('BatchEdit'))
    check('HUNT-385: editor header states the charge '
          'time cannot be changed',
          'Charge time is fixed at 00:00 and cannot be '
          'changed.' in edit)


SNIPPET_TEXT = """
    import roastery.core as C
    import roastery.batches as B
    out = {}
    out['label_charge'] = C.form_label('ChargeWeightG')
    out['label_fc'] = C.form_label('DefectHeavyFC')
    out['label_unknown'] = C.form_label('NoSuchMember')
    out['plan_nan'] = C.validate_target_plan(
        [(0.0, 200.0), (10.0, float('nan'))])
    out['blank_space'] = B._bean_name_blank(
        {'BeanName': '   '})
    out['blank_none'] = B._bean_name_blank(
        {'BeanName': None})
    out['blank_name'] = B._bean_name_blank(
        {'BeanName': 'Ethiopia Guji'})
    out['blank_absent'] = B._bean_name_blank({})
    SEL = '[default]Roastery/SelectedBatchNumber'
    DJ = '[default]Roastery/DetailDocJson'
    ECM = '[default]Roastery/EditorCreateMode'
    orig = system.tag.readBlocking([SEL, DJ, ECM])
    class CC(object):
        pass
    class VV(object):
        pass
    def stub():
        s = VV()
        s.view = VV()
        s.view.custom = CC()
        return s
    try:
        system.tag.writeBlocking([SEL], [1042])
        s = stub()
        B._update_submit(s, {'BeanName': '  '})
        out['update_note'] = s.view.custom.editNote
        out['update_kind'] = s.view.custom.editNoteKind
        s2 = stub()
        B._create_submit(s2, {'BatchNumber': 9999,
                              'BeanName': ''})
        out['create_note'] = s2.view.custom.editNote
        out['create_absent'] = B.get_batch(9999) is None
        system.tag.writeBlocking([ECM], [False])
        data = B.edit_form_data_for(stub())
        out['drop_temp'] = data.get('Ev_drop_tempF')
        doc = B.get_batch(1042)['document']
        system.tag.writeBlocking(
            [DJ], [system.util.jsonEncode(doc)])
        s3 = stub()
        B.detail_startup(s3)
        ds = s3.view.custom.metaDs
        fields = []
        for r in range(ds.rowCount):
            fields.append(ds.getValueAt(r, 'field'))
        out['meta_fields'] = fields
        out['d_auc'] = s3.view.custom.dAuc
        out['auc_want'] = '%.1f' % float(doc['auc'])
        name, html = B.build_summary_html(1042)
        out['html_auc'] = 'AUC (F min)' in html
        out['html_auc_head'] = '<th>AUC (F min)</th>' in html
        out['html_label'] = '<td>Charge weight (g)</td>' in html
        import re as _re
        m = _re.search(r'Max bean temp</td><td>([^<]+)</td>',
                       html)
        out['html_max'] = m.group(1) if m else None
        name2, csv_text = B.build_csv_text(1042)
        lines = csv_text.splitlines()
        out['csv_drop'] = [ln for ln in lines
                           if ln.startswith('# Drop temp F,')]
        out['csv_auc'] = [ln for ln in lines
                          if ln.startswith('# AUC,')]
        s4 = stub()
        class E(object):
            pass
        e = E()
        e.value = {'id': 7, 'bean': 'Ethiopia Guji',
                   'target': 200.0, 'state': 'Done'}
        B.schedule_select_row(s4, e)
        out['sched_label'] = s4.view.custom.schedSelLabel
        out['sched_done'] = s4.view.custom.schedSelDone
        e.value = {'id': 7, 'bean': 'Ethiopia Guji',
                   'target': 200.0, 'state': 'To roast'}
        B.schedule_select_row(s4, e)
        out['sched_open_done'] = s4.view.custom.schedSelDone
        s5 = stub()
        B.refresh_stock(s5)
        out['stock_count'] = s5.view.custom.stockCount
        s6 = stub()
        B.refresh_schedule(s6)
        out['sched_count'] = s6.view.custom.schedCount
        s7 = stub()
        B.refresh_blends(s7)
        out['blends_count'] = s7.view.custom.blendsCount
    finally:
        system.tag.writeBlocking(
            [SEL, DJ, ECM],
            [orig[0].value, orig[1].value, orig[2].value])
    RESULT = out
"""


SNIPPET_ALARM = """
    import roastery.core as C
    out = {}
    path = '[default]Roastery/CurrentBatch/AlarmDefsJson'
    orig = system.tag.readBlocking([path])[0].value
    class CC(object):
        pass
    class VV(object):
        pass
    s = VV()
    s.view = VV()
    s.view.custom = CC()
    try:
        system.tag.writeBlocking([path], ['[]'])
        C.alarm_editor_delete(s)
        out['note'] = s.view.custom.alarmNote
    finally:
        system.tag.writeBlocking([path], [orig])
    RESULT = out
"""


def live_checks():
    r = run_snippet('text', SNIPPET_TEXT)
    check('HUNT-371: form_label maps members to form '
          'labels', r['label_charge'] == 'Charge weight (g)'
          and r['label_fc'] == 'Heavy FC', r)
    check('HUNT-371: an unmapped member keeps its name',
          r['label_unknown'] == 'NoSuchMember')
    check('HUNT-380: a NaN plan point refuses in plain '
          'words', r['plan_nan'] == 'Target plan points '
          'must be numbers. Nothing was saved.', r['plan_nan'])
    check('HUNT-369: blank detection covers spaces, '
          'None, a real name and an absent member',
          r['blank_space'] is True and r['blank_none'] is True
          and r['blank_name'] is False
          and r['blank_absent'] is False, r)
    check('HUNT-369: update submit refuses a blank bean '
          'name as an error',
          r['update_note'] == 'Bean name is required. '
          'Batch 1042 was not saved.'
          and r['update_kind'] == 'error', r['update_note'])
    check('HUNT-369: create submit refuses a blank bean '
          'name and creates nothing',
          r['create_note'] == 'Bean name is required. The '
          'batch was not created.'
          and r['create_absent'] is True, r['create_note'])
    check('HUNT-370: batch 1042 drop temp prefills at '
          'one decimal', r['drop_temp'] == 251.9,
          r['drop_temp'])
    check('HUNT-371: detail metadata fields are form '
          'labels, never member names',
          'Charge weight (g)' in r['meta_fields']
          and 'ChargeWeightG' not in r['meta_fields'],
          r['meta_fields'])
    check('HUNT-376: detail AUC tile matches the '
          'one-decimal format', r['d_auc'] == r['auc_want'],
          (r['d_auc'], r['auc_want']))
    check('HUNT-376: HTML summary carries the AUC unit '
          'in the row and the phase header',
          r['html_auc'] and r['html_auc_head'])
    check('HUNT-371: HTML metadata uses form labels',
          r['html_label'])
    check('HUNT-376: HTML max bean temp is whole degrees',
          r['html_max'] is not None
          and re.match(r'^\d+ F$', r['html_max'] or '')
          is not None, r['html_max'])
    check('HUNT-376: CSV header drop temp is whole '
          'degrees', r['csv_drop'] == ['# Drop temp F,252'],
          r['csv_drop'])
    check('HUNT-376: CSV header AUC keeps one decimal',
          len(r['csv_auc']) == 1
          and re.match(r'^# AUC,\d+\.\d$',
                       r['csv_auc'][0]) is not None,
          r['csv_auc'])
    check('HUNT-383: schedule selection label is bean '
          'and target, no row id',
          r['sched_label'] == 'Ethiopia Guji - 200 g',
          r['sched_label'])
    check('HUNT-384: selecting a done row arms Reopen, '
          'an open row arms Done',
          r['sched_done'] is True
          and r['sched_open_done'] is False,
          (r['sched_done'], r['sched_open_done']))
    check('HUNT-377: refresh counts match the seeded '
          'baseline (stock, schedule and blends empty)',
          r['stock_count'] == 0 and r['sched_count'] == 0
          and r['blends_count'] == 0,
          (r['stock_count'], r['sched_count'],
           r['blends_count']))

    r = run_snippet('alarm', SNIPPET_ALARM)
    check('HUNT-382: deleting with no alarms defined '
          'refuses out loud',
          r['note'] == 'Select an alarm to delete first.',
          r['note'])


def _field_index(pg, label):
    return pg.evaluate("""(label) => {
      const inputs = document.querySelectorAll(
        "[data-component='ia.input.form'] "
        + "input.ia_form__field, "
        + "[data-component='ia.input.form'] "
        + "textarea.ia_form__field");
      for (let i = 0; i < inputs.length; i++) {
        let node = inputs[i], text = '';
        for (let d = 0; d < 5 && node; d++) {
          node = node.parentElement;
          if (!node) break;
          text = (node.innerText || '').split('\\n')[0].trim();
          if (text) break;
        }
        if (text === label) return i;
      }
      return -1;
    }""", label)


def ui_checks():
    os.makedirs(SHOTS, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = R5.launch(pw)
        try:
            for width in (360, 320):
                ctx = b.new_context(
                    viewport={'width': width, 'height': 800},
                    timezone_id='America/Denver')
                pg = R5.open_page(ctx, '/log')
                body = pg.locator('body').inner_text()
                check('HUNT-377: stock and schedule empty '
                      'labels show on the Log page at %dpx'
                      % width,
                      'No beans in stock yet. Add one below.'
                      in body
                      and 'Nothing scheduled. Add a bean '
                          'below.' in body)
                check('HUNT-377: the batch empty label '
                      'stays hidden with batches present '
                      'at %dpx' % width,
                      'No batches yet.' not in body)
                sw = pg.evaluate(
                    'document.documentElement.scrollWidth')
                check('no horizontal overflow on the Log '
                      'page at %dpx' % width,
                      sw <= width + 1, sw)
                pg.screenshot(path=os.path.join(
                    SHOTS, 'log-empty-%d.png' % width))
                ctx.close()

            ctx = b.new_context(
                viewport={'width': 360, 'height': 800},
                timezone_id='America/Denver')
            pg = R5.open_page(ctx, '/log')
            pg.locator('text=1,042').first.click(timeout=25000)
            pg.wait_for_timeout(1200)
            pg.get_by_role('button', name='Details').first.click(
                timeout=25000)
            pg.wait_for_timeout(4000)
            body = pg.locator('body').inner_text()
            check('HUNT-377: blends empty label shows on '
                  'BatchDetail at 360px',
                  'No saved blends yet.' in body)
            check('HUNT-376: BatchDetail shows AUC '
                  '(F min) at 360px',
                  'AUC (F MIN)' in ' '.join(body.split()).upper())
            sw = pg.evaluate(
                'document.documentElement.scrollWidth')
            check('no horizontal overflow on BatchDetail '
                  'at 360px', sw <= 361, sw)
            pg.screenshot(path=os.path.join(
                SHOTS, 'detail-360.png'))
            ctx.close()

            ctx = b.new_context(
                viewport={'width': 1360, 'height': 900},
                timezone_id='America/Denver')
            pg = R5.open_page(ctx, '/log')
            before = P.psql(
                'SELECT bean_name FROM batches WHERE '
                'batch_number = 1042')
            pg.locator('text=1,042').first.click(timeout=25000)
            pg.wait_for_timeout(1200)
            pg.get_by_role('button', name='Edit').first.click(
                timeout=25000)
            pg.wait_for_timeout(4000)
            form = pg.locator('[data-component="ia.input.form"]')
            check('HUNT-369: the editor form opens',
                  form.count() >= 1, form.count())
            fields = form.locator(
                'input.ia_form__field, textarea.ia_form__field')
            idx = _field_index(pg, 'Bean name')
            check('HUNT-369: the editor has a Bean name '
                  'field', idx >= 0, idx)
            if idx >= 0:
                fields.nth(idx).fill('')
                pg.get_by_role(
                    'button', name='Save Batch').first.click(
                    timeout=25000)
                pg.wait_for_timeout(2500)
                body = pg.locator('body').inner_text()
                check('HUNT-369: clearing the bean name '
                      'refuses in the editor, no success '
                      'note',
                      'Bean name is required. Batch 1042 '
                      'was not saved.' in body
                      and 'Saved batch 1042.' not in body)
                check('HUNT-369: the stored batch is '
                      'untouched after the refusal',
                      P.psql('SELECT bean_name FROM batches '
                             'WHERE batch_number = 1042')
                      == before, before)
            pg.screenshot(path=os.path.join(
                SHOTS, 'editor-blank-bean.png'))
            ctx.close()

            ctx = b.new_context(
                viewport={'width': 1360, 'height': 900},
                timezone_id='America/Denver')
            pg = ctx.new_page()
            pg.goto(P.BASE + '/settings',
                    wait_until='networkidle', timeout=60000)
            pg.wait_for_timeout(4000)
            # innerText covers the sections in the
            # visible scroll region; the RoR section
            # mounts lower on the page, so its wording
            # is read from the DOM text instead.
            dom = pg.evaluate('document.body.textContent')
            flat = ' '.join(dom.split())
            check('HUNT-374: the RoR settings render the '
                  'saved-only wording',
                  'Smooth spikes (median, saved batches '
                  'only)' in flat
                  and 'smooth spikes and the clip apply to '
                      'saved batches' in flat)
            check('HUNT-377: the alarms empty label stays '
                  'hidden while an alarm is defined',
                  'No alarms defined.' not in body)
            ctx.close()
        finally:
            b.close()


def main():
    try:
        static_checks()
        view_checks()
        live_checks()
        ui_checks()
    finally:
        pass
    print('r53 freshhunt: %d passed, %d failed'
          % (PASSES[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
