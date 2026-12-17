# Roastery batch persistence: full CRUD for previous batches in
# Postgres, through NAMED QUERIES only. This module is the only
# caller of the batch named queries; no view binding or handler
# carries SQL.
#
# Data model (docs: roastery/docs/coffee-roaster-app.md):
# - batches: surrogate id PK, batch_number UNIQUE (the human batch
#   number), relational columns only for listing and sorting
#   (roast_start, roast_end, bean_name, drop_temp_f), and a `data`
#   JSONB column with the complete batch document (metadata, events
#   with times and temps, phase durations, DTR, AUC, weights, roast
#   degree, target profile, notes), so the batch schema can evolve
#   without migrations.
# - batch_series: one row per curve sample keyed by batch_number
#   (FK, ON DELETE CASCADE): t_offset_sec, sample_ts, bean_temp_f,
#   rate_of_rise_f, fan_level, heat_level. Written at save time from
#   the CurveSamples dataset roastery.core records during the roast,
#   through Series/InsertBatch (one call; the points travel as a
#   JSON array parameter unpacked in SQL). View as Background reads
#   the series back through Series/SelectByBatch, so every batch
#   carries its own curve like an Artisan roast file.
# - batch_events: one row per control press keyed by batch_number,
#   written live during a roast by the PressEvents transaction
#   group (and the library reconcile) through Events/InsertPress.
#   It deliberately has NO foreign key to batches: presses are
#   captured for the working batch number before any batches row
#   exists (the row lands only at Save Batch), so an FK would
#   break live press capture. Deleting a batch therefore removes
#   its press rows explicitly in delete_batch (HUNT-35, polish
#   round 4): the saved batch document already snapshots the
#   press events at save time, and no surface reads batch_events
#   rows for a batch that no longer exists, so rows left behind
#   would be pure orphans.

import java.lang
import math
import threading

import roastery.core as core

NQ_SELECT_ALL = 'Roastery/Batches/SelectAll'
NQ_SELECT_BY_ID = 'Roastery/Batches/SelectById'
NQ_INSERT = 'Roastery/Batches/Insert'
NQ_UPDATE = 'Roastery/Batches/Update'
NQ_DELETE = 'Roastery/Batches/Delete'
NQ_SERIES_INSERT = 'Roastery/Series/InsertBatch'
NQ_SERIES_SELECT = 'Roastery/Series/SelectByBatch'
NQ_EVENTS_SELECT = 'Roastery/Events/SelectByBatch'
NQ_EVENTS_DELETE = 'Roastery/Events/DeleteByBatch'
NQ_MAX_NUMBER = 'Roastery/Batches/SelectMaxNumber'
NQ_STOCK_SELECT = 'Roastery/Stock/SelectAll'
NQ_STOCK_SET = 'Roastery/Stock/Set'
NQ_STOCK_ADJUST = 'Roastery/Stock/Adjust'
NQ_STOCK_DELETE = 'Roastery/Stock/Delete'
STOCK_EDITOR = '[default]Roastery/StockEditor'
STOCK_COLS = ['bean', 'grams', 'batches', 'status']
NQ_BLEND_SELECT = 'Roastery/Blends/SelectAll'
NQ_BLEND_SET = 'Roastery/Blends/Set'
NQ_BLEND_DELETE = 'Roastery/Blends/Delete'
BLEND_EDITOR = '[default]Roastery/BlendEditor'
BLEND_COLS = ['recipe', 'total', 'mix']
NQ_SCHED_SELECT = 'Roastery/Schedule/SelectAll'
NQ_SCHED_INSERT = 'Roastery/Schedule/Insert'
NQ_SCHED_SET_DONE = 'Roastery/Schedule/SetDone'
NQ_SCHED_DELETE = 'Roastery/Schedule/Delete'
SCHEDULE_EDITOR = '[default]Roastery/ScheduleEditor'
SCHEDULE_COLS = ['id', 'bean', 'target', 'note', 'state']
# HUNT-301 (polish round 45): one roast's charge weight
# in grams; a plan entry above this is a typo or a
# corrupt row, never a real SR800 batch.
SCHEDULE_TARGET_MAX_G = 100000.0
# One SR800 batch of green coffee, the unit the stock
# card counts remaining stock in (about 200 g batches).
STOCK_BATCH_G = 200.0

SELECTED_TAG = '[default]Roastery/SelectedBatchNumber'
EDITOR_CREATE_TAG = '[default]Roastery/EditorCreateMode'
DETAIL_DS = '[default]Roastery/DetailDS'
DETAIL_MARKS = '[default]Roastery/DetailMarksDS'
DETAIL_JSON = '[default]Roastery/DetailDocJson'
DETAIL_REFRESH_MESSAGE = 'roastery-detail-refresh'
# Detail chart minimum x span in seconds (polish round 2
# item 6): the canvas time axis picks its tick label format
# from the axis span, and a very short batch (the seeded
# batch 1042 spans about 20 s) landed in the hour:minute:
# second regime while the live chart reads minute:second.
# detail_startup floors the chart max at this span so short
# batches render in the same regime as the live chart;
# longer batches keep their natural end. Sized empirically
# against the rendered ticks on batch 1042.
DETAIL_MIN_SPAN_SEC = 600
# Short batch span floor in seconds (polish round 5,
# HUNT-37): a batch shorter than DETAIL_MIN_SPAN_SEC no
# longer pads all the way to 600, which left a 43 s batch
# plotted in the first tenth of the axis. _detail_span
# floors the staged grid at the larger of this floor and
# the batch extent, and _detail_top_gap scales the event
# label gap down by the same proportion, so short batches
# fill the chart and their later events can carry labels.
# Batches at or over DETAIL_MIN_SPAN_SEC stage exactly as
# before: natural extent, 55 s label gap.
DETAIL_SHORT_FLOOR_SEC = 180
# Event label gap in seconds on a full span detail chart
# (the round 3 settlement detail_reference_lines used as a
# bare 55.0 before HUNT-37).
DETAIL_REF_GAP_SEC = 55.0
# Minimum separation between DRAWN reference lines, as a
# fraction of the staged span (polish round 6, item 3):
# the label gap drops labels for close events but keeps
# every dashed line, so on a short batch the six events in
# the first 10 s of fixture 9919 drew as a solid band at
# the left edge, lines 1.4 px apart on the roughly 250 px
# phone plot. 0.03 of span is about 7.5 px on that plot
# and about 30 px on desktop, enough for 1.5 px dashed
# lines to read as separate lines. It is deliberately far
# smaller than the label gap: thinning lines by the label
# gap would drop real lines on a normal batch (fixture
# 9920's FC END and SC END sit 30 s from their neighbors,
# under the 55 s label gap), while 0.03 keeps them (21.6 s
# at the 720 s span) and keeps the real batches' 9 s
# CHARGE to DROP gaps (5.4 s at the 180 s floor). The
# events strip under the chart still names every event,
# so a dropped line loses no information.
DETAIL_LINE_GAP_FRAC = 0.03

BACKGROUND_LABEL = '[default]Roastery/BackgroundLabel'
ROASTLOG_TAG = '[default]Roastery/RoastLog'
REFRESH_MESSAGE = 'roastery-batches-refresh'
# HUNT-528 (polish round 76): one gateway-wide lock
# around the save and editor submit paths. Two
# concurrent Save presses (phone and desktop, or a
# late click re-delivery racing the first) both read
# no existing batch, both deducted stock and both
# appended the series tail. The library module is
# shared across sessions in gateway scope, so a
# module level lock serializes every caller; the
# second save then sees the first save's batch and
# takes the identity matched update path, which
# settles a zero delta and dedupes the tail.
_SAVE_LOCK = threading.RLock()


def _send_all_sessions(message_type):
    """Deliver a Perspective message to every live session
    (HUNT-387, polish round 54). sendMessage has no all
    sessions scope: its widest scope is the caller's own
    session, which was exactly the defect, one session's
    Log never hearing about another session's create or
    delete. The documented cross session pattern is a per
    session send over getSessionInfo. Designer sessions
    appear in that list and can refuse the send, so each
    send is guarded; when the loop delivers nothing (no
    sessions listed, or every send refused), a plain
    session scoped send still covers the caller."""
    delivered = False
    # HUNT-588 (polish round 81): bare except at all
    # three sites in this function, the HUNT-36 rule
    # the fallback below already follows; session
    # faults are Java throwables.
    try:
        sessions = system.perspective.getSessionInfo()
    except:
        sessions = None
    if sessions:
        for info in sessions:
            try:
                sid = info['id']
            except:
                sid = None
            if not sid:
                continue
            try:
                system.perspective.sendMessage(
                    message_type, {}, scope='session',
                    sessionId=sid)
                delivered = True
            except:
                pass
    if not delivered:
        try:
            system.perspective.sendMessage(
                message_type, {}, scope='session')
        except:
            # HUNT-425 (polish round 59): the fallback
            # send was the one unguarded send in this
            # function. A headless caller (a tag script, a
            # test probe) has no session to cover, and the
            # throw is a Java throwable, so it escaped
            # every except Exception on the way out: a
            # headless save_current_batch landed fully,
            # then reported itself as failed partway
            # because this send threw after the work was
            # done. Bare except, the HUNT-36 convention
            # for Java throwables in this library.
            pass


def _broadcast_refresh(detail=False):
    """The HUNT-387 refresh broadcast: the batches changed
    message to every session, plus the detail changed
    message when the caller also restaged the detail
    staging (editor saves and deletes do; creates and
    roast saves do not)."""
    _send_all_sessions(REFRESH_MESSAGE)
    if detail:
        _send_all_sessions(DETAIL_REFRESH_MESSAGE)


def _run(path, params=None):
    return system.db.runNamedQuery(path, params or {})


def _iso(dt):
    if dt is None:
        return None
    return system.date.format(dt, "yyyy-MM-dd'T'HH:mm:ss")


def _doc_of(cell):
    """SelectById returns the JSONB document as JSON text."""
    if cell is None:
        return {}
    if isinstance(cell, basestring):
        decoded = system.util.jsonDecode(cell)
    else:
        decoded = system.util.jsonDecode(str(cell))
    # HUNT-198 (polish round 27): a row whose JSONB is not
    # an object at all (a hand restore or a foreign writer
    # can leave '[1, 2]' behind) decoded to a list, and
    # every consumer's .get raised on it: the detail page,
    # the summary export, and artisan._already_imported's
    # scan, which runs before every .alog import, so one
    # corrupt row took down imports for the whole log. A
    # non-object document reads as an empty document.
    return decoded if isinstance(decoded, dict) else {}


def _dict_or(v):
    """A stored document member read as a dict: anything
    that is not a dict (a number, a string, a list left by
    a hand restore or a foreign writer) reads as empty,
    so one malformed member cannot break its batch's
    surfaces (HUNT-197, polish round 27)."""
    return v if isinstance(v, dict) else {}


def _text(v):
    """A stored text member read as text: the string
    itself, else '' (HUNT-228, polish round 33; the
    batches twin of the artisan HUNT-217 helper). A
    container stored in a text member printed as its
    Python repr in the CSV header, the HTML summary and
    the detail title; a junk text member costs the
    field, not the batch."""
    return v if isinstance(v, basestring) else ''


def _scalar_or(v):
    """A stored member read as a printable scalar: a
    string or a number passes, a container reads as
    absent (None) (HUNT-228). The metadata tables print
    text and numeric members through one path, and a
    container in either printed as its Python repr."""
    if isinstance(v, (basestring, int, long, float)):
        return v
    return None


def _event_t(events, key):
    """A stored event's time: the entry's t when the entry
    is a dict, else None (unstamped) (HUNT-197)."""
    e = events.get(key) if isinstance(events, dict) else None
    return e.get('t') if isinstance(e, dict) else None


def _fc_start_present(doc):
    """Whether the document's development phase is real:
    an FC Start stamp, or a seeded batch whose stored
    splits are the truth with no event times (HUNT-65).
    HUNT-498 (polish round 72): an early Drop before FC
    Start (HUNT-493) stores developmentSec 0 and dtrPct
    0.0 by the HUNT-134 split default, and the saved
    surfaces printed that as a measured 0.0% DTR and a
    0:00 development phase while the live surfaces read
    DTR -- (HUNT-367). Display surfaces gate on this;
    the stored document is unchanged."""
    doc = _dict_or(doc)
    if doc.get('seededFromRoastLog'):
        return True
    t = _event_t(_dict_or(doc.get('events')), 'fcStart')
    return core._finite(t) and float(t) >= 0


def _dry_end_present(doc):
    """Whether the document's Dry End stamp is real:
    a Dry End stamp, or a seeded batch whose stored
    splits are the truth with no event times
    (HUNT-65). HUNT-504 (polish round 73): the stored
    split defaults an unstamped Dry End to 0, so a
    pre Dry End early drop stored the whole roast as
    Maillard and every saved surface contradicted the
    live Dry 100% read. HUNT-508: with FC Start
    stamped and Dry End missed, the stored Maillard
    swallowed charge to FC Start. Display surfaces
    gate on this beside _fc_start_present; the stored
    document is unchanged."""
    doc = _dict_or(doc)
    if doc.get('seededFromRoastLog'):
        return True
    t = _event_t(_dict_or(doc.get('events')), 'dryEnd')
    return core._finite(t) and float(t) >= 0


# ---------------------------------------------------------------- document

def roast_degree(drop_temp_f):
    # HUNT-136 (polish round 19): a batch with no Drop (an
    # aborted or in-progress roast, or a drop-less .alog
    # import) has no drop temp, and the old 'or 0.0' turned
    # that into 0 F, which read as a real 'Cinnamon' degree
    # on the detail page subtitle. No drop temp means no
    # degree, the blank the editor create path already uses.
    if drop_temp_f is None:
        return ''
    t = float(drop_temp_f)
    # HUNT-163 (polish round 22): NaN fails every <
    # comparison below and fell through to the last
    # label, so a NaN drop temp read 'Italian'. A
    # non-finite temp is no temp, the HUNT-136 rule.
    if t != t or t in (float('inf'), float('-inf')):
        return ''
    if t <= 0:
        return ''
    if t < 390:
        return 'Cinnamon'
    if t < 396:
        return 'New England'
    if t < 401:
        return 'American'
    if t < 406:
        return 'City'
    if t < 411:
        return 'City+'
    if t < 416:
        return 'Full City'
    if t < 421:
        return 'Full City+'
    if t < 426:
        return 'Vienna'
    if t < 436:
        return 'French'
    return 'Italian'


def curve_auc(points, charge_temp_f, end_sec=None):
    """Trapezoid area between the bean curve and the charge temp, in
    degree F minutes (same definition as the v2 roast log save).
    HUNT-112 (polish round 16): when end_sec is given the area
    stops there, with the crossing segment clipped by linear
    interpolation. build_document passes the Drop elapsed time:
    curve capture keeps appending through Cooling, and the saved
    AUC used to include that post Drop tail while the live AUC
    (core.update_live_auc) and the Artisan export both end at
    Drop, so the BatchDetail AUC tile disagreed with both."""
    auc = 0.0
    # HUNT-143 (polish round 20): a missing charge temp (a
    # probe gap at the exact charge sample on import) used
    # to fall to a 0 F base and integrate the whole area
    # under the curve (1352.8 F-min stored where the honest
    # figure was 12.3). The base is the charge temp; when
    # it is unknown, the first real sample is the honest
    # base, the value the curve actually started from.
    # HUNT-258 (polish round 38): the base reads through
    # a finite coercion first (a local helper, like
    # _phase_analysis's _fin, because the suites extract
    # curve_auc on its own). The raw stored charge temp
    # reached this call unconverted from _update_submit,
    # and in Jython's Python 2 ordering a number is never
    # greater than a string or a list, so any string base
    # (even the numeric '350' every sibling consumer
    # coerces) silently zeroed every segment, and one
    # editor save overwrote a correct stored AUC with
    # 0.0. A base that does not read as a finite number
    # reads as absent and takes the HUNT-143 first
    # sample fallback; a numeric string coerces.
    def _fin(v):
        try:
            f = float(v)
        except Exception:
            return None
        if f != f or f in (float('inf'), float('-inf')):
            return None
        return f

    _base = _fin(charge_temp_f)
    base = _base if _base else (
        points[0]['bt'] if points else 0.0)
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        t1, t2, bt2 = a['t'], b['t'], b['bt']
        if end_sec is not None:
            if t1 >= end_sec:
                continue
            if t2 > end_sec:
                frac = (float(end_sec) - t1) / float(t2 - t1)
                bt2 = a['bt'] + (b['bt'] - a['bt']) * frac
                t2 = end_sec
        dt_min = (t2 - t1) / 60.0
        if dt_min <= 0:
            continue
        avg = (a['bt'] + bt2) / 2.0
        if avg > base:
            auc += (avg - base) * dt_min
    return auc


def _doc_auc(points, doc, end_sec):
    """The saved headline AUC (HUNT-361, polish round
    52): the LIVE definition, recomputed from the batch's
    own points, so the number on BatchDetail, in the CSV
    and HTML headers and in the JSON document is the
    number the Roast page showed for the same roast.
    Before this, build_document stored curve_auc (the
    area above the CHARGE temp from t=0, a v2 roast log
    definition) while the live readout integrates from
    the AucBegin event above AucBaseTempF (or the event
    temp with AucBaseFromEvent): one roast read 905
    F-min live and 3 F-min on its own detail page, and
    the .alog computed block (Artisan's definition, the
    live one in C-min) disagreed with both. The begin
    and base resolve from the document's aucDetail
    exactly the way core._auc_begin resolves them from
    the live tags (the fixed base clamped to the bean
    temp band, HUNT-131; the from-event override
    unclamped), and the integral is _auc_range's exact
    clipped trapezoid to Drop.

    A document with NO aucDetail (seeded batches and
    documents stored before the settings were recorded)
    keeps the legacy curve_auc: it is the only
    definition those documents were ever stored under,
    and there are no recorded settings to recompute
    from. points: [(t_sec, temp)] oldest first."""
    def _fin(v):
        try:
            f = float(v)
        except Exception:
            return None
        if f != f or f in (float('inf'), float('-inf')):
            return None
        return f

    detail = doc.get('aucDetail')
    if not isinstance(detail, dict):
        charge_ev = _dict_or(doc.get('events')).get(
            'charge')
        charge_temp = charge_ev.get('tempF') \
            if isinstance(charge_ev, dict) else None
        # HUNT-529: the legacy base reads the same
        # negative stamp gate.
        if isinstance(charge_ev, dict):
            _ct = _fin(charge_ev.get('t'))
            if _ct is not None and _ct < 0:
                charge_temp = None
        return curve_auc(
            [{'t': t, 'bt': v} for t, v in points],
            charge_temp, end_sec)
    name = detail.get('begin') or 'TP'
    base = _fin(detail.get('baseF'))
    if base is not None:
        base = min(500.0, max(100.0, base))
    events = _dict_or(doc.get('events'))

    def _ev(key):
        e = events.get(key)
        if not isinstance(e, dict):
            return (None, None)
        # HUNT-529 (polish round 76): a negative stamp
        # reads unstamped here too, the HUNT-518 rule
        # _phase_analysis applies through ev_temp. A
        # negative Dry End begin integrated AUC from
        # before charge above its temp, and a negative
        # charge stamp fed its temp as the base.
        t = _fin(e.get('t'))
        if t is not None and t < 0:
            return (None, None)
        return (t, _fin(e.get('tempF')))

    charge_t, charge_temp = _ev('charge')
    if name == 'Charge':
        begin, ev_temp = 0.0, charge_temp
    elif name == 'Dry End':
        begin, ev_temp = _ev('dryEnd')
    elif name == 'FC Start':
        begin, ev_temp = _ev('fcStart')
    else:
        tp = _dict_or(doc.get('turningPoint'))
        begin, ev_temp = (_fin(tp.get('t')),
                          _fin(tp.get('tempF')))
        # HUNT-529: a negative turning point stamp is
        # no turning point, the same gate.
        if begin is not None and begin < 0:
            begin, ev_temp = None, None
    if begin is None:
        return 0.0
    if detail.get('fromEvent') and ev_temp is not None:
        base = ev_temp
    if base is None:
        base = charge_temp
    if base is None and points:
        base = _fin(points[0][1])
    if base is None:
        return 0.0
    end = _fin(end_sec)
    if end is None:
        end = _fin(points[-1][0]) if points else None
    if end is None:
        return 0.0
    auc = _auc_range([(float(t), float(v))
                      for t, v in points],
                     float(begin), float(end),
                     float(base))
    return auc if auc is not None else 0.0


def _event_doc(vals, stem):
    elapsed = vals[stem + 'ElapsedSec']
    if elapsed is None or elapsed < 0:
        return None
    return {'t': elapsed, 'ts': _iso(vals[stem + 'Time']),
            'tempF': vals[stem + 'TempF']}


def _trace_summary():
    ds = system.tag.readBlocking([core.EVENTS_LOG])[0].value
    out = []
    if ds is None:
        return out
    for r in range(ds.rowCount):
        if ds.getValueAt(r, 'kind') == 'stepper':
            out.append({'t': float(ds.getValueAt(r, 'elapsedSec')),
                        'label': ds.getValueAt(r, 'label'),
                        'fan': float(ds.getValueAt(r, 'fan')),
                        'heat': float(ds.getValueAt(r, 'heat'))})
    return out


def build_document():
    """Assemble the JSONB batch document from the CurrentBatch tags."""
    members = ['BatchNumber', 'BeanName', 'ChargeTime', 'DropTime',
               'ChargeTempF', 'DropTempF', 'DropElapsedSec',
               'ActiveSource']
    members += list(core.FORM_MEMBERS)
    for stem in ('DryEnd', 'FirstCrackStart', 'FirstCrackEnd',
                 'SecondCrackStart', 'SecondCrackEnd', 'Drop'):
        members += [stem + 'Time', stem + 'TempF', stem + 'ElapsedSec']
    for i in (1, 2, 3, 4):
        members += ['CustomEvent%dName' % i, 'CustomEvent%dKind' % i,
                    'CustomEvent%dTime' % i, 'CustomEvent%dTempF' % i,
                    'CustomEvent%dElapsedSec' % i]
    members += ['TargetChargeTempF', 'TargetDryEndSec',
                'TargetDryEndTempF', 'TargetFCSec', 'TargetFCTempF',
                'TargetDropSec', 'TargetDropTempF']
    members += ['TurningPointElapsedSec', 'TurningPointTempF',
                'AucLiveFMin', 'AucSinceFcFMin', 'AucBaseTempF',
                'AucBegin', 'AucTargetFMin', 'AucBaseFromEvent']
    vals = core.read_members(members)
    # HUNT-126 (polish round 18): a negative DropElapsedSec
    # (reachable from a foreign or hand edited tag state)
    # used to flow straight into totalSec, and the HUNT-121
    # clamps then dragged FC and Dry End negative with it,
    # storing negative phase splits. The total is a
    # duration: clamp it at zero, the same rule
    # profile_to_batch now applies to imported events.
    total = max(0, vals['DropElapsedSec'] or 0)
    dry = vals['DryEndElapsedSec']
    dry = dry if dry is not None and dry >= 0 else 0
    fc = vals['FirstCrackStartElapsedSec']
    fc = fc if fc is not None and fc >= 0 else total
    # HUNT-121 (polish round 17): stamps carry no ordering
    # guard, so a Dry End stamped after FC Start (or either
    # stamped after Drop, during cooling) stored a negative
    # Maillard or Development split and a negative DTR in
    # the document. A phase ends when the next phase
    # starts: FC clamps to the total and Dry End clamps to
    # FC, so the splits are never negative and always sum
    # to the total. The events themselves stay as stamped.
    fc = min(fc, total)
    dry = min(dry, fc)
    charge_w = vals['ChargeWeightG'] or 0.0
    # HUNT-584 (polish round 81): the Summary Weight
    # out field was a direct binding with no minimum,
    # so a negative entry saved verbatim. The field
    # now carries a minimum and the document clamps
    # here too, the editor and import rule: a weight
    # out below zero is unset.
    if not core._finite(vals['WeightOutG']) \
            or float(vals['WeightOutG']) < 0:
        vals['WeightOutG'] = 0.0
    out_w = vals['WeightOutG'] or 0.0
    lossd = loss_yield_density(vals)
    loss = lossd.get('weightLossPct')
    if loss is None:
        # HUNT-74: the old fallback did the raw arithmetic
        # ((green - roasted) / green), which goes negative
        # when the roasted weight exceeds the green weight
        # (a bad scale entry: WeightOutG 250 on a 200 g
        # charge read -25%). Artisan weight_loss returns 0
        # in exactly that case, and _weight_loss is that
        # function, so the fallback uses it. The out_w guard
        # stays: with no roasted weight recorded the loss is
        # 0, not 100%.
        loss = (_weight_loss(charge_w, out_w)
                if out_w > 0 and charge_w > 0 else 0.0)
    doc = {
        'batchNumber': vals['BatchNumber'],
        'beanName': vals['BeanName'],
        'roastStart': _iso(vals['ChargeTime']),
        'roastEnd': _iso(vals['DropTime']),
        'dropTempF': vals['DropTempF'],
        'roastDegree': roast_degree(vals['DropTempF']),
        'totalSec': total,
        'phases': {'dryingSec': dry, 'maillardSec': fc - dry,
                   'developmentSec': total - fc,
                   'dtrPct': ((total - fc) * 100.0 / total) if total > 0 else 0.0},
        # (no 'auc' key here: HUNT-361 assigns it after
        # the literal, from the assembled document)
        'aucDetail': {'valueFMin': vals['AucLiveFMin'],
                      'sinceFcFMin': vals['AucSinceFcFMin'],
                      'baseF': vals['AucBaseTempF'],
                      'begin': vals['AucBegin'],
                      # HUNT-88: the export needs the flag to
                      # write AUCfromeventflag and the event
                      # base correctly; seeded documents lack
                      # aucDetail entirely and default to a
                      # fixed TP base on export.
                      'fromEvent': bool(vals['AucBaseFromEvent']),
                      'targetFMin': vals['AucTargetFMin']},
        'turningPoint': (
            {'t': vals['TurningPointElapsedSec'],
             'tempF': vals['TurningPointTempF']}
            if vals['TurningPointElapsedSec'] is not None
            and vals['TurningPointElapsedSec'] >= 0 else None),
        'weightLossPct': loss,
        'source': vals['ActiveSource'],
        'metadata': dict((m, vals[m]) for m in core.FORM_MEMBERS),
        'events': {
            'charge': {'t': 0, 'ts': _iso(vals['ChargeTime']),
                       'tempF': vals['ChargeTempF']},
            'dryEnd': _event_doc(vals, 'DryEnd'),
            'fcStart': _event_doc(vals, 'FirstCrackStart'),
            'fcEnd': _event_doc(vals, 'FirstCrackEnd'),
            'scStart': _event_doc(vals, 'SecondCrackStart'),
            'scEnd': _event_doc(vals, 'SecondCrackEnd'),
            'drop': _event_doc(vals, 'Drop'),
            'custom': [
                # HUNT-280 (polish round 43): each entry
                # carries its slot. The list is compacted
                # (unstamped slots are absent), so without
                # the slot a reader cannot tell a slot 3
                # stamp from a slot 2 one, and Roast Again
                # enumerated list position as the slot and
                # templated customs into the wrong buttons.
                # HUNT-481 (polish round 68): a slot
                # renamed or cleared after stamping
                # saved its stamp under the cleared
                # name, so the document carried an
                # empty name while the press row kept
                # the stamped one, and Roast Again had
                # no name to template back. The
                # unstamp path already falls back to
                # Custom event N; the document does
                # the same.
                {'name': ((vals['CustomEvent%dName' % i]
                           or '').strip()
                          or 'Custom event %d' % i),
                 'kind': vals['CustomEvent%dKind' % i],
                 'slot': i,
                 't': vals['CustomEvent%dElapsedSec' % i],
                 'tempF': vals['CustomEvent%dTempF' % i]}
                for i in (1, 2, 3, 4)
                if vals['CustomEvent%dElapsedSec' % i] is not None
                and vals['CustomEvent%dElapsedSec' % i] >= 0]},
        'target': {'chargeTempF': vals['TargetChargeTempF'],
                   'dryEndSec': vals['TargetDryEndSec'],
                   'dryEndTempF': vals['TargetDryEndTempF'],
                   'fcSec': vals['TargetFCSec'],
                   'fcTempF': vals['TargetFCTempF'],
                   'dropSec': vals['TargetDropSec'],
                   'dropTempF': vals['TargetDropTempF']},
        'fanHeatTrace': _trace_summary()}
    # Between batch protocol (Tier 3 item 20, BT only): the
    # metrics staged at this batch CHARGE from the previous
    # roast DROP window, when a window was finalized. Batches
    # with no preceding drop carry no bbp key at all.
    _bbp = core.bbp_staged_metrics()
    if _bbp is not None:
        doc['bbp'] = _bbp
    # The saved target document carries the full variable
    # length plan (Tier 3 item 17) beside the legacy fields.
    doc['target']['points'] = [
        [float(t), float(v)] for t, v in core.target_plan_points()]
    doc['loss'] = lossd
    pts = [(float(p['t']), float(p['bt'])) for p in core.curve_points()]
    # HUNT-361 (polish round 52): the headline AUC is
    # the live definition recomputed from the assembled
    # document (its aucDetail carries the settings this
    # roast ran under), replacing the curve_auc literal
    # the document used to be born with. It is assigned
    # here, after the literal, because _doc_auc reads
    # the document's own aucDetail, events and turning
    # point.
    doc['auc'] = _doc_auc(pts, doc, vals['DropElapsedSec'])
    doc['phaseAnalysis'] = phase_analysis(doc, pts)
    return doc


# ---------------------------------------------------------------- CRUD

def _batch_number_or_none(v):
    """A batch number read strictly (HUNT-328, polish
    round 49): the value as an int when it is integral
    and inside the INTEGER range, else None. get_batch
    and delete_batch used bare int(), which TRUNCATES:
    get_batch(9903.9) returned batch 9903 and
    delete_batch(9903.9) deleted it, where the staged
    selection readers have applied the integral-or-miss
    rule since HUNT-297 (_staged_int). A fractional,
    non-finite, boolean or non-numeric value is a miss,
    never a truncation onto the batch below it."""
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except Exception:
        return None
    if f != f or f in (float('inf'), float('-inf')):
        return None
    if f != int(f):
        return None
    n = int(f)
    if n < -2147483648 or n > 2147483647:
        return None
    return n


def get_batch(batch_number):
    # HUNT-183 (polish round 24): an out of INTEGER range
    # number (a mistyped staged number, a future caller)
    # reached the Int4 query parameter and escaped as a
    # bare Java throwable, the HUNT-36 shape, instead of
    # the None every caller already handles for a missing
    # batch. The create path validates its number
    # (HUNT-172); the read path now confines the same
    # junk to a plain miss.
    # HUNT-328 (polish round 49): the conversion itself
    # is strict now (_batch_number_or_none); a fractional
    # float no longer truncates onto a real batch.
    number = _batch_number_or_none(batch_number)
    if number is None:
        return None
    ds = _run(NQ_SELECT_BY_ID, {'batch_number': number})
    if ds.rowCount == 0:
        return None
    return {'id': ds.getValueAt(0, 'id'),
            'batchNumber': ds.getValueAt(0, 'batch_number'),
            'roastStart': ds.getValueAt(0, 'roast_start'),
            'roastEnd': ds.getValueAt(0, 'roast_end'),
            'beanName': ds.getValueAt(0, 'bean_name'),
            'dropTempF': ds.getValueAt(0, 'drop_temp_f'),
            'document': _doc_of(ds.getValueAt(0, 'data'))}


# HUNT-577 (polish round 81): the descriptive green
# side members a bean change stages from the most
# recent saved batch of the same bean. Exactly the
# Quick Stage clear and zero descriptive set minus
# the per roast members: GreensTempF, RoastTitle and
# RoastLevel never carry (HUNT-583), VolumeInMl stays
# zeroed, and weight out, defects, notes, cupping,
# target and charge weight are not descriptive.
DESCRIPTIVE_MEMBERS = (
    'Origin', 'Region', 'Farm', 'Altitude', 'Variety',
    'Process', 'MoisturePct', 'DensityGL',
    'BeanSizeMinMm', 'BeanSizeMaxMm', 'HarvestYear')


# HUNT-598 (polish round 82): carry numeric gates,
# the editor validator ranges. A bool or a string is
# not a measurement; an out of range magnitude is
# junk, not a bean property.
CARRY_RANGES = {
    'MoisturePct': (0.0, 100.0),
    'DensityGL': (0.0, 2000.0),
    'BeanSizeMinMm': (0.0, 30.0),
    'BeanSizeMaxMm': (0.0, 30.0),
    'HarvestYear': (1900, 2100)}


def _carry_value(member, v):
    """One descriptive member value fit to carry, or
    None when blank or junk (HUNT-593/598)."""
    if member in CARRY_RANGES:
        if isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not core._finite(v):
            return None
        lo, hi = CARRY_RANGES[member]
        f = float(v)
        if f <= 0 or f < lo or f > hi:
            return None
        return int(f) if member == 'HarvestYear' else f
    text = _text(v).strip()
    return text if text else None


def latest_bean_metadata(bean):
    """(members, source_batch_numbers) merged per
    member from the saved batches of this bean,
    newest first (HUNT-577, merged HUNT-593 polish
    round 82): the first non blank value per member
    wins, so a blank or partial newest batch no
    longer blanks known values from older batches.
    The source list names every batch that supplied
    a member, for a truthful toast. The SelectAll
    bean_name ' (short record)' suffix strips only
    when the document carries a seedNote (HUNT-596),
    so a bean literally named with that suffix
    matches itself. (None, None) on no match or no
    usable member."""
    key = core.bean_identity_key(bean)
    if not key:
        return (None, None)
    ds = _run(NQ_SELECT_ALL)
    suffix = ' (short record)'
    out = {}
    sources = []
    for r in range(ds.rowCount):
        if len(out) >= len(DESCRIPTIVE_MEMBERS):
            break
        name = ds.getValueAt(r, 'bean_name')
        if not isinstance(name, basestring):
            continue
        stripped = name[:-len(suffix)] \
            if name.endswith(suffix) else name
        # SelectAll appends the suffix for seeded
        # rows, so a seeded literal suffix name
        # arrives doubled; the prefilter allows both.
        stripped2 = stripped[:-len(suffix)] \
            if stripped.endswith(suffix) else stripped
        if key not in (
                core.bean_identity_key(name),
                core.bean_identity_key(stripped),
                core.bean_identity_key(stripped2)):
            continue
        number = ds.getValueAt(r, 'batch_number')
        batch = get_batch(number)
        if batch is None:
            continue
        doc = _dict_or(batch.get('document'))
        # HUNT-596: the suffix is the seed marker only
        # on a seeded short record.
        effective = stripped if (
            name.endswith(suffix)
            and _text(doc.get('seedNote'))) else name
        if core.bean_identity_key(effective) != key:
            continue
        meta = _dict_or(doc.get('metadata'))
        used = False
        for m in DESCRIPTIVE_MEMBERS:
            if m in out:
                continue
            v = _carry_value(m, meta.get(m))
            if v is not None:
                out[m] = v
                used = True
        if used and int(number) not in sources:
            sources.append(int(number))
    if not out:
        return (None, None)
    return (out, sources)



def delete_batch(batch_number, settle_stock=True):
    # HUNT-536 (polish round 77): the delete takes the
    # same lock as Save Batch and the editor submit. A
    # delete interleaved during a re-save update used to
    # refund the deduction while the save went on to
    # settle stock a second time and announce success
    # for a batch that no longer existed. Serialized,
    # the delete runs wholly before or after the save,
    # and each settles exactly once. The lock is
    # reentrant, so a caller already holding it (a save
    # compensation) cannot deadlock itself.
    _SAVE_LOCK.acquire()
    try:
        return _delete_batch_locked(batch_number,
                                    settle_stock)
    finally:
        _SAVE_LOCK.release()


def _delete_batch_locked(batch_number, settle_stock=True):
    """Delete a saved batch and everything keyed by its number.

    Series rows cascade in Postgres (batch_series has a real FK
    ON DELETE CASCADE). Press rows cannot cascade that way:
    batch_events has no FK to batches, because presses are
    written during a roast for a batch_number that has no
    batches row until Save Batch, so an FK would break live
    press capture. They are deleted explicitly here, first,
    through Events/DeleteByBatch (HUNT-35, polish round 4).
    The decision to cascade rather than keep an audit trail:
    the saved batch document already snapshots the press
    events at save time, and no surface reads batch_events
    rows for a batch that no longer exists, so orphaned rows
    would be pure leftovers; the snapshotted events die with
    the batch row itself. If the events delete throws, the
    error propagates and the batch is NOT deleted, rather
    than deleting the batch and stranding the rows silently.

    Stock settlement (HUNT-324, polish round 49): saving a
    batch deducts its charge weight from green bean stock
    (round 41), and the delete used to keep the deduction
    forever, so the stock table silently diverged from the
    log in grams nobody could account for. A real delete
    now refunds the batch's recorded charge weight to its
    recorded bean through stock_refund (best effort, and
    only onto a stock row that still exists, so a delete
    can never fabricate stock). HUNT-363 (polish round
    52): the refund runs only when the batch's document
    records that its save actually deducted
    (stockDeducted); batches that never went through
    save_current_batch's deduction (editor created,
    imported, seeded) settle nothing. Callers deleting a
    row that was never stock deducted (the .alog import
    compensation for a just inserted batch) pass
    settle_stock=False.
    """
    # HUNT-183: the same Int4 range guard as get_batch; an
    # out of range number names nothing that can exist, so
    # the delete is a no-op rather than a Java throwable.
    # HUNT-328: the strict integral read, as in get_batch.
    number = _batch_number_or_none(batch_number)
    if number is None:
        return 0
    batch = get_batch(number) if settle_stock else None
    _run(NQ_EVENTS_DELETE, {'batch_number': number})
    deleted = _run(NQ_DELETE, {'batch_number': number})
    if deleted:
        core.clear_workspace_save_baseline(number)
    if deleted and batch is not None:
        doc = _dict_or(batch.get('document'))
        # HUNT-363 (polish round 52): refund only a
        # deduction the batch's own save recorded.
        # HUNT-535 and HUNT-543 (polish round 77): the
        # refund is the standing position only, actual
        # grams on the bean that actually deducted. A
        # pending settle whose refund already landed
        # (the deduction for the new bean never did)
        # refunds nothing here; the old code refunded
        # the document's bean and full charge weight,
        # fabricating a deduction that never landed,
        # and a floored deduction refunded grams the
        # floor never took. Owed refunds pay too.
        position = _stock_position(doc)
        if position is not None:
            if position.get('bean') \
                    and position.get('grams'):
                stock_refund(position['bean'],
                             position['grams'])
            for item in position.get('owedRefunds') \
                    or []:
                stock_refund(item['bean'],
                             item['grams'])
    return deleted


def _insert_series(batch_number, points):
    """Write the curve points to batch_series. The stored
    rate_of_rise_f is DERIVED: recomputed here from the stored
    temps by roastery.core.compute_ror_series (offline path), so
    the saved RoR always matches the one implementation.

    HUNT-526 and HUNT-527 (polish round 76): the tail
    append computed RoR over the tail alone, so the
    first tail sample stored NULL and the next
    delta-span slopes read the tail as a fresh curve
    instead of the full roast, disagreeing with every
    recomputed surface at the seam; a same-second
    corrected sample at the stored maximum offset was
    dropped; and a SeriesCaptureMode switch to Group
    between saves skipped the workspace dataset tail
    entirely, losing samples that existed only there.
    The insert now merges the incoming points with the
    stored curve (incoming wins a shared offset),
    computes RoR over the merged curve, and writes
    only the incoming points that are new, corrected,
    or carrying a stored RoR the merged curve
    disagrees with. Series/InsertBatch replaces rows
    at the offsets it writes, so a correction lands
    as one row and a re-save never duplicates. The
    capture mode no longer gates the write: dataset
    samples survive a mode switch, and offsets the
    transaction group already wrote dedupe away."""
    clean = []
    for p in points or []:
        if not isinstance(p, dict):
            continue
        if not core._finite(p.get('t')) \
                or not core._finite(p.get('bt')):
            continue
        q = dict(p)
        q['t'] = int(float(p['t']))
        q['bt'] = float(p['bt'])
        for k in ('fan', 'heat'):
            if q.get(k) is not None:
                if core._finite(q.get(k)):
                    q[k] = int(float(q[k]))
                else:
                    q.pop(k)
        clean.append(q)
    # HUNT-235 (polish round 34): the payload contract
    # above is enforced here and in
    # artisan._insert_points, its only two callers. A
    # point whose t or bt does not read as a finite
    # number is dropped (a junk point costs the point,
    # never the batch's whole curve), and a fractional
    # or junk fan/heat is coerced or dropped the same
    # way. Within one payload a shared offset keeps
    # the last point, the curve_points order rule.
    by_t = {}
    for q in clean:
        by_t[q['t']] = q
    clean = [by_t[t] for t in sorted(by_t)]
    ds = _run(NQ_SERIES_SELECT,
              {'batch_number': int(batch_number)})
    stored = {}
    for r in range(ds.rowCount):
        t = ds.getValueAt(r, 't_offset_sec')
        bt = ds.getValueAt(r, 'bean_temp_f')
        if core._finite(t) and core._finite(bt):
            ror = ds.getValueAt(r, 'rate_of_rise_f')
            stored[int(float(t))] = (
                float(bt),
                float(ror) if core._finite(ror) else None)
    if not clean:
        return ds.rowCount
    merged = dict((t, bt) for t, (bt, _r)
                  in stored.items())
    for q in clean:
        merged[q['t']] = q['bt']
    temps = [(t, merged[t]) for t in sorted(merged)]
    rors = core.compute_ror_series(temps, core.ror_params(),
                                   offline=True)
    ror_by_t = dict((int(float(t)), r) for t, r in rors)
    payload = []
    for p in clean:
        # HUNT-362 (polish round 52): where the one
        # implementation computes no RoR (the warm up
        # samples, a value outside the clip band), the
        # stored column is NULL, the same nothing
        # Detail, Compare and the ghost show for those
        # samples.
        ror = ror_by_t.get(p['t'])
        old = stored.get(p['t'])
        if old is not None \
                and abs(old[0] - p['bt']) <= 0.05 \
                and ((old[1] is None and ror is None)
                     or (old[1] is not None
                         and ror is not None
                         and abs(old[1] - ror) <= 1e-6)):
            continue
        item = {'t': p['t'], 'bt': p['bt'], 'ror': ror}
        if p.get('ts') is not None:
            item['ts'] = system.date.format(p['ts'], "yyyy-MM-dd'T'HH:mm:ss.SSSZ")
        if p.get('fan') is not None:
            item['fan'] = p['fan']
        if p.get('heat') is not None:
            item['heat'] = p['heat']
        payload.append(item)
    if not payload:
        return ds.rowCount
    return _run(NQ_SERIES_INSERT, {
        'batch_number': int(batch_number),
        'points': system.util.jsonEncode(payload)})


def append_curve_tail(number):
    """HUNT-551 (polish round 78): append the
    workspace curve samples past the stored maximum
    offset, series only, for the editor-plus-tail
    guard path. The stored document is not read for
    writing and never overwritten, so a Log editor
    change stands while the passive cooling tail is
    saved. Identity is proven the workspace way
    (stored roastStart is this ChargeTime, no foreign
    identity) and the save lock serializes against
    saves and deletes. Returns True when the tail
    landed (or there was nothing past the maximum)."""
    _SAVE_LOCK.acquire()
    try:
        if core.workspace_saved_identity(number) \
                != 'identity':
            return False
        ds = _run(NQ_SERIES_SELECT,
                  {'batch_number': int(number)})
        stored_max = -1
        for r in range(ds.rowCount):
            t = ds.getValueAt(r, 't_offset_sec')
            if core._finite(t):
                stored_max = max(stored_max,
                                 int(float(t)))
        tail = [p for p in core.curve_points()
                if core._finite(p.get('t'))
                and int(float(p['t'])) > stored_max]
        if tail:
            _insert_series(number, tail)
        return True
    except:
        return False
    finally:
        _SAVE_LOCK.release()



def discard_unsaved(self):
    """Summary card Discard Unsaved button (HUNT-472,
    polish round 67): throw away the finished but
    unsaved roast in the workspace, on purpose. The
    button enables only after a destructive starter was
    refused and armed it (core.guard_unsaved_finished),
    and this handler re-checks both the arm and the
    unsaved state, so a stale or replayed press on a
    saved or empty workspace discards nothing. The
    reset is core.discard_finished_workspace
    (HUNT-572): press rows for the discarded roast
    stay in batch_events under its number, the
    append-only capture rule, the number itself is
    reused by the next roast under the HUNT-86 rule
    when it was never saved, and the between-batch
    setup (BBP window, Fan and Heat preset, ghost,
    deferred seek) survives for the staging flow this
    button remedies."""
    try:
        armed = system.tag.readBlocking(
            [core.DISCARD_UNSAVED_ARMED_TAG])[0].value
    except:
        armed = False
    held = core.unsaved_finished_batch()
    if not armed or held is None:
        core.set_discard_unsaved_armed(False)
        # HUNT-480 (polish round 68): the note must say
        # which nothing happened. A held roast behind an
        # unarmed press is waiting, and saying none is
        # waiting sends Eric hunting for a roast the
        # guard is still protecting.
        if held is not None and held.get('editorChanged'):
            # HUNT-537: name the editor side.
            note = ('Nothing discarded: batch %s was '
                    'changed in the Log editor since '
                    'it was saved, and the workspace '
                    'has changes too, and Discard '
                    'Unsaved was not armed.'
                    % held['number'])
        elif held is not None and held.get('dirty'):
            # HUNT-521: the held roast is saved with
            # unsaved changes, not unsaved whole.
            note = ('Nothing discarded: batch %s has '
                    'changes since it was saved, and '
                    'Discard Unsaved was not armed. '
                    'Save it from the Summary card to '
                    'update the log.' % held['number'])
        elif held is not None:
            note = ('Nothing discarded: batch %s is '
                    'finished but not saved, and Discard '
                    'Unsaved was not armed. Save it from '
                    'the Summary card.' % held['number'])
        elif core.read_members(['State'])['State'] in (
                'Roasting', 'Dropped', 'Cooling'):
            # HUNT-513 (polish round 74): a stale Discard
            # press after Undo Finish landed in Cooling
            # and read 'no unsaved finished roast is
            # waiting' over the unsaved roast sitting
            # there. The roast is not finished; say so.
            note = ('Nothing discarded: the roast is '
                    'not finished. Finish and save it, '
                    'or keep roasting.')
        else:
            note = ('Nothing to discard: no unsaved '
                    'finished roast is waiting.')
        try:
            self.view.custom.saveNote = note
        except:
            pass
        core.show_toast(self, note, 'info')
        return False
    number = held['number']
    core.discard_finished_workspace()
    if held['unknown']:
        # HUNT-480: under a database fault the held
        # roast may already be saved (the starter was
        # refused on unknown, the fail toward asking
        # rule), so the note cannot call it unsaved.
        # The workspace copy is discarded either way; a
        # saved batch stays in the log.
        note = ('Discarded the finished workspace '
                'batch %s. The database did not answer, '
                'so if it was saved it is still in the '
                'log. The workspace is ready for the '
                'next roast.' % number)
    elif held.get('dirty'):
        # HUNT-521: only the post-save changes go; the
        # saved batch stays in the log as it was.
        note = ('Discarded the unsaved changes to '
                'batch %s. The saved batch is still '
                'in the log, and the workspace is '
                'ready for the next roast.' % number)
    else:
        note = ('Discarded unsaved batch %s. The '
                'workspace is ready for the next roast.'
                % number)
    try:
        self.view.custom.saveNote = note
    except:
        pass
    core.show_toast(self, note, 'info')
    return True


def _restage_detail_if_staged(number):
    """Restage BatchDetail when the staged detail batch
    is the one just written (HUNT-523, polish round
    76): a second session sitting on BatchDetail kept
    showing the pre-update document after a workspace
    re-save, because the update broadcast only the Log
    refresh and never restaged. Mirrors the BatchEdit
    submit, which restages and broadcasts detail.
    Returns True when it restaged."""
    try:
        staged = _batch_number_or_none(
            system.tag.readBlocking([SELECTED_TAG])[0].value)
    except:
        staged = None
    if staged is not None and staged == int(number):
        try:
            return bool(stage_detail(number))
        except:
            return False
    return False


def _sync_doc_target_drop(doc):
    """Sync a document's target drop scalars from its
    metadata TargetDropTempF (HUNT-571, polish round
    80): target.dropTempF and the last target.points
    temp take the metadata value, times and every
    other target field preserved. A document with no
    target dict stays targetless. Returns True when
    the document is consistent after the call.

    HUNT-580 (polish round 81): the sync validated
    nothing, so an editor correction of 550 or 99999
    stored invalid points, and junk points were left
    untouched while the scalars moved. The resulting
    points now validate through
    core.validate_target_plan: unparseable points
    (a string, a bool, a non-finite, a wrong shape)
    drop out, and when the cleaned points still do
    not validate they are removed rather than stored
    invalid. A metadata temp the plan refuses (a
    stored plan exists and the temp is outside 50 to
    500 F, or the cleaned points cannot take it)
    drops the field: metadata and target keep the
    previous drop temp and the caller names it."""
    meta = _dict_or(doc.get('metadata'))
    if not core._finite(meta.get('TargetDropTempF')) \
            or isinstance(meta.get('TargetDropTempF'),
                          bool):
        return True
    temp = float(meta['TargetDropTempF'])
    # HUNT-601: one 500 F cap even with no points
    # and no target dict; the field drops and the
    # caller names it.
    if temp < 50.0 or temp > 500.0:
        return False
    if not isinstance(doc.get('target'), dict):
        return True
    target = dict(doc['target'])
    pts = target.get('points')
    cleaned = None
    if isinstance(pts, list) and pts:
        cleaned = []
        for p in pts:
            if isinstance(p, (list, tuple)) \
                    and len(p) == 2 \
                    and not isinstance(p[0], bool) \
                    and not isinstance(p[1], bool) \
                    and not isinstance(p[0], basestring) \
                    and not isinstance(p[1], basestring) \
                    and core._finite(p[0]) \
                    and core._finite(p[1]):
                cleaned.append([float(p[0]),
                                float(p[1])])
        if cleaned:
            candidate = [list(p) for p in cleaned]
            candidate[-1][1] = temp
            if core.validate_target_plan(
                    [(p[0], p[1]) for p in candidate]) \
                    is not None:
                if core.validate_target_plan(
                        [(p[0], p[1])
                         for p in cleaned]) is None:
                    # The correction cannot land on a
                    # valid stored plan; field drops.
                    return False
                # The stored points were junk or
                # invalid: rebuild the legacy four
                # from the target scalars with the
                # correction as the drop temp, and
                # keep them only when they validate.
                _legacy = [
                    [0.0, target.get('chargeTempF')],
                    [target.get('dryEndSec'),
                     target.get('dryEndTempF')],
                    [target.get('fcSec'),
                     target.get('fcTempF')],
                    [target.get('dropSec'), temp]]
                _rebuilt = []
                for _p in _legacy:
                    if core._finite(_p[0]) \
                            and core._finite(_p[1]) \
                            and not isinstance(
                                _p[0], bool) \
                            and not isinstance(
                                _p[1], bool):
                        _rebuilt.append(
                            [float(_p[0]),
                             float(_p[1])])
                if len(_rebuilt) == 4 and \
                        core.validate_target_plan(
                            [(p[0], p[1])
                             for p in _rebuilt]) is None:
                    cleaned = _rebuilt
                else:
                    target.pop('points', None)
                    doc['target'] = target
                    return False
            else:
                cleaned = candidate
        else:
            cleaned = None
    if cleaned:
        target['points'] = cleaned
    elif isinstance(pts, list) and pts:
        # Every point was junk; no plan survives.
        target.pop('points', None)
    target['dropTempF'] = temp
    doc['target'] = target
    return True

def _update_saved_batch(self, vals, existing, partial=None):
    """HUNT-515 (polish round 75): re-save update. Save
    Batch is live in Dropped and Cooling, so an early
    save is a reasonable habit (insurance against a
    crash or walking away), but the workspace keeps
    changing after it: WeightOut is weighed during
    cooling, notes and defect flags land, and curve
    samples append through Cooling. Before this, the
    second Save was refused as already in the log, the
    Log tab editor could not recover workspace-only
    values or the series tail, and the next Charge
    cleared RESULT_MEMBERS, so the weighed output was
    silently lost while the Summary card had shown its
    loss and yield. The caller has already proven
    identity (the stored roastStart is this workspace
    ChargeTime), so this rebuilds the document from
    the workspace and writes it through Batches/Update.
    Stored-only keys the first save consumed or
    recorded (bbp staged metrics, stockDeducted) carry
    over when the rebuilt document lacks them. Stock
    settles through _stock_settle_edit when the first
    save deducted; when it did not (no stock row then),
    the update tries the deduction the first save
    could not make. The series tail appends only
    samples past the stored maximum offset, so no
    Series delete query is needed and the named query
    count stays 24; in Group capture mode the group
    already wrote those rows live. HUNT-537 (polish
    round 77) supersedes the round 75 decision here: a
    BatchEdit change made from the Log tab after the
    early save is no longer overwritten by a workspace
    re-save. The save baseline (core) proves the stored
    document moved since the workspace saved it, and
    the update refuses with a truthful note instead.
    Series appends before the document update, so a
    fault between them leaves only extra true samples
    and a retry finishes cleanly."""
    number = vals['BatchNumber']
    if partial is None:
        partial = {}
    core.reconcile_press_pending(1.0)
    stored = _dict_or(existing.get('document'))
    if core.stored_changed_since_workspace_save(
            number, stored):
        # HUNT-537: the Log editor changed this batch
        # after the workspace saved it. Rebuilding from
        # the workspace would silently overwrite that
        # change (and settle its stock from stale
        # values), so refuse and name the way out.
        note = ('Batch %d was changed in the Log editor '
                'since it was saved from the workspace, '
                'so the workspace save was stopped '
                'rather than overwrite that change. '
                'Edit the batch from the Log tab, or '
                'press Discard Unsaved to drop the '
                'workspace changes.' % number)
        try:
            self.view.custom.saveNote = note
        except:
            pass
        core.show_toast(self, note, 'warning')
        return number
    pending = stored.get('stockSettlePending')
    pending = pending if isinstance(pending, dict) else None
    if pending is not None:
        # HUNT-525: a settle a previous update could
        # not finish is recorded on the stored
        # document; finish that settle, from its own
        # old bean and weight, not from the document
        # the failed update already overwrote.
        old_bean = _text(pending.get('oldBean'))
        old_w = _stock_grams(pending.get('oldGrams'))
        pending_state = pending.get('state')
    else:
        old_bean = _text(stored.get('beanName')) \
            or _text(existing.get('beanName'))
        old_w = _stock_grams(_dict_or(
            stored.get('metadata')).get('ChargeWeightG'))
        pending_state = None
    doc = build_document()
    # HUNT-531 (polish round 76): stored-only keys
    # carry over. The rebuild used to strip every key
    # the workspace does not write (an artisan
    # identity, manualEntry, seedNote, extra metadata
    # a restore or editor left), and it rewrote the
    # roast-time settings (aucDetail settings, target
    # plan, source, custom event names) with save-time
    # settings, so changing a setting after the early
    # save rewrote the roast's own record.
    for _k, _v in stored.items():
        if _k not in doc:
            doc[_k] = _v
    _stored_meta = _dict_or(stored.get('metadata'))
    for _k, _v in _stored_meta.items():
        if _k not in doc['metadata']:
            doc['metadata'][_k] = _v
    _stored_auc = stored.get('aucDetail')
    if isinstance(_stored_auc, dict) \
            and isinstance(doc.get('aucDetail'), dict):
        for _k in ('baseF', 'begin', 'fromEvent',
                   'targetFMin'):
            if _k in _stored_auc:
                doc['aucDetail'][_k] = _stored_auc[_k]
    if 'target' in stored:
        doc['target'] = stored['target']
        # HUNT-571 (polish round 80): the carried
        # roast-time target kept its drop temp while
        # the rebuilt metadata carried a Complete
        # correction, so the re-saved document's
        # metadata, target.dropTempF and target.points
        # disagreed. The correction wins for the drop
        # scalar and last point; the stored plan's
        # times and other fields stand (HUNT-531).
        if not _sync_doc_target_drop(doc):
            # HUNT-580: the workspace correction the
            # stored plan refuses drops; the document
            # keeps the stored drop temp everywhere.
            _old_drop = _dict_or(
                stored.get('target')).get('dropTempF')
            if core._finite(_old_drop):
                doc['metadata']['TargetDropTempF'] = \
                    float(_old_drop)
    if 'source' in stored:
        doc['source'] = stored['source']
    _stored_custom = {}
    _sc = _dict_or(stored.get('events')).get('custom')
    if isinstance(_sc, list):
        for _c in _sc:
            if isinstance(_c, dict) \
                    and core._finite(_c.get('slot')):
                _stored_custom[int(float(_c['slot']))] = _c
    for _c in doc['events'].get('custom') or []:
        _old_c = _stored_custom.get(_c.get('slot'))
        if _old_c is not None:
            if _old_c.get('name'):
                _c['name'] = _old_c['name']
            if _old_c.get('kind'):
                _c['kind'] = _old_c['kind']
    _pts = [(float(p['t']), float(p['bt']))
            for p in core.curve_points()]
    if _pts:
        # The headline AUC and phase analysis recompute
        # under the carried roast-time aucDetail, not
        # the save-time settings build_document read.
        _drop_elapsed = core.read_members(
            ['DropElapsedSec'])['DropElapsedSec']
        doc['auc'] = _doc_auc(_pts, doc, _drop_elapsed)
        doc['phaseAnalysis'] = phase_analysis(doc, _pts)
    else:
        for _k in ('auc', 'phaseAnalysis',
                   'fanHeatTrace'):
            if _k in stored and not doc.get(_k):
                doc[_k] = stored[_k]
    flagged = bool(stored.get('stockDeducted')) \
        or pending is not None
    # HUNT-533 to HUNT-535: the standing deduction,
    # bean and actual grams, before anything mutates.
    position = _stock_position(stored)
    new_bean = _text(doc.get('beanName'))
    new_w = _stock_grams(_dict_or(
        doc.get('metadata')).get('ChargeWeightG'))
    settle_needed = flagged and (
        pending is not None
        or _stock_key(old_bean) != _stock_key(new_bean)
        or (old_w or 0.0) != (new_w or 0.0))
    stock_note = ''
    pre_deducted = 0.0
    # HUNT-526 and HUNT-527: the whole workspace curve
    # goes through _insert_series, which dedupes by
    # offset against the stored curve, replaces a
    # same-second correction, computes tail RoR with
    # full-curve context, and writes dataset samples
    # whatever the capture mode reads now. Series
    # lands before the document update, so a fault
    # between them leaves only true samples and a
    # retry finishes cleanly.
    _insert_series(number, core.curve_points())
    partial['series'] = True
    if flagged:
        doc['stockDeducted'] = True
        if position and position.get('grams'):
            doc['stockDeductedGrams'] = position['grams']
        if settle_needed:
            # HUNT-525 and HUNT-533: the pending settle
            # records in the same document update that
            # overwrites the old bean and weight, with
            # the pre-settle position tied to bean and
            # actual grams, so a fault after it leaves
            # a retry that settles exactly what stands.
            doc['stockSettlePending'] = _pending_record(
                old_bean, old_w, position)
        else:
            doc.pop('stockSettlePending', None)
            stock_note = (' Stock: deduction already '
                          'recorded.')
    else:
        doc.pop('stockSettlePending', None)
        # HUNT-525: when the first save could not
        # deduct, the update deducts BEFORE the
        # document update and records the flag in that
        # same update, so the flag persist cannot
        # strand a landed deduction the way the old
        # deduct-then-best-effort-update order did.
        pre_deducted = stock_deduct(new_bean, new_w) \
            or 0.0
        if pre_deducted:
            doc['stockDeducted'] = True
            doc['stockDeductedGrams'] = pre_deducted
            left = None
            try:
                row = _stock_resolve(new_bean)
                if row is not None:
                    left = row['grams']
            except:
                left = None
            if pre_deducted < (new_w or 0.0):
                stock_note = (
                    ' Stock: deducted %s g (only %s g '
                    'was in stock).'
                    % (_g_label(pre_deducted),
                       _g_label(pre_deducted)))
            elif left is not None:
                stock_note = (' Stock: deducted %s g, '
                              '%s g left.'
                              % (_g_label(new_w),
                                 _g_label(left)))
            else:
                stock_note = (' Stock: deducted %s g.'
                              % _g_label(new_w))
    try:
        _rows = _run(NQ_UPDATE, {
            'batch_number': number,
            'bean_name': vals['BeanName'],
            'drop_temp_f': float(vals['DropTempF'])
                if core._finite(vals['DropTempF']) else None,
            'roast_end': vals['DropTime'],
            'data': system.util.jsonEncode(doc)})
        if isinstance(_rows, (int, long)) and _rows == 0:
            # HUNT-536: the batch was deleted under the
            # save (a direct delete outside the lock, or
            # the row went between the read and here).
            # Nothing updated, so settle nothing and
            # fail truthfully instead of announcing an
            # update to a vanished batch.
            if pre_deducted and not stock_refund(
                    new_bean, pre_deducted):
                partial['deducted_unrecorded'] = True
            partial['vanished'] = True
            raise ValueError('batch vanished')
    except ValueError:
        raise
    except:
        if pre_deducted:
            # The deduction landed and its record did
            # not; return the actual grams so a retry
            # deducts exactly once, and say so if the
            # return itself does not land.
            if not stock_refund(new_bean, pre_deducted):
                partial['deducted_unrecorded'] = True
        raise
    partial['updated'] = True
    if settle_needed:
        outcome = _stock_settle_edit(
            old_bean, old_w, doc, pending_state,
            position=position)
        stock_note = outcome.get('note') or ''
        if outcome.get('pending'):
            doc['stockSettlePending'] = {
                'oldBean': old_bean,
                'oldGrams': old_w,
                'oldActualGrams': (position or {}).get(
                    'grams'),
                'state': outcome.get('state') or {}}
        else:
            doc.pop('stockSettlePending', None)
        try:
            _rows = _run(NQ_UPDATE, {
                'batch_number': number,
                'bean_name': vals['BeanName'],
                'drop_temp_f': float(vals['DropTempF'])
                    if core._finite(vals['DropTempF'])
                    else None,
                'roast_end': vals['DropTime'],
                'data': system.util.jsonEncode(doc)})
            if isinstance(_rows, (int, long)) \
                    and _rows == 0:
                raise ValueError('batch vanished')
        except:
            # HUNT-533: the settle landed but its record
            # write faulted. The pending record from the
            # first update still carries the pre-settle
            # position, so reverse the legs that landed
            # and that record is truthful again; the
            # advised retry then settles exactly once
            # instead of refunding and deducting twice.
            _comp_ok, _reversed = \
                _compensate_settle_partial(
                    outcome.get('legs'))
            if _comp_ok:
                stock_note = (
                    ' Stock: the settle record could '
                    'not be saved, so the stock move '
                    'was reversed; save again to '
                    'finish it.')
            else:
                # HUNT-557 (polish round 78): a failed
                # compensation left the pending record
                # describing a position that no longer
                # stood, and every path double-counted a
                # leg (retry refunded and deducted again,
                # delete stranded the new deduction).
                # Record the true post-compensation
                # position in the pending record and
                # write it again; the retry then settles
                # exactly what stands.
                doc['stockDeducted'] = True
                doc['stockSettlePending'] = {
                    'oldBean': old_bean,
                    'oldGrams': old_w,
                    'oldActualGrams': (
                        position or {}).get('grams'),
                    'state':
                        _true_state_after_compensation(
                            outcome, _reversed)}
                try:
                    _rows = _run(NQ_UPDATE, {
                        'batch_number': number,
                        'bean_name': vals['BeanName'],
                        'drop_temp_f': float(
                            vals['DropTempF'])
                            if core._finite(
                                vals['DropTempF'])
                            else None,
                        'roast_end': vals['DropTime'],
                        'data': system.util.jsonEncode(
                            doc)})
                    if isinstance(_rows, (int, long)) \
                            and _rows == 0:
                        raise ValueError(
                            'batch vanished')
                    stock_note = (
                        ' Stock: the settle record '
                        'could not be saved and the '
                        'stock move could not be fully '
                        'reversed, so the standing '
                        'position was recorded; save '
                        'again to finish it.')
                except:
                    stock_note += (
                        ' The stock settle record could '
                        'not be saved and the stock move '
                        'could not be reversed; check '
                        'the stock card before saving '
                        'again.')
    # HUNT-537: the stored document as this save left
    # it is the new baseline, read back so a compensated
    # settle record fault baselines the pending document
    # the retry will actually meet.
    try:
        _saved = get_batch(number)
        if _saved is not None:
            core.record_workspace_save_baseline(
                number, _dict_or(_saved.get('document')))
        else:
            # HUNT-553 (polish round 78): a faulted or
            # empty read-back kept the pre-update
            # baseline, so the workspace's own update
            # read as a Log editor change forever and
            # every later save refused blaming an editor
            # who never touched the batch. Clear it: the
            # documented no-baseline fallback (round 76
            # comparison) is never worse.
            core.clear_workspace_save_baseline(number)
    except:
        core.clear_workspace_save_baseline(number)
    core.record_press('Update Batch')
    note = ('Updated batch %d in the log from the '
            'workspace.' % number) + stock_note
    self.view.custom.saveNote = note
    core.set_discard_unsaved_armed(False)
    core.show_toast(self, 'Batch %d updated' % number,
                    'success')
    core.clear_roast_again_outcome()
    # HUNT-523: restage and broadcast detail when the
    # updated batch is the staged detail batch.
    detail = _restage_detail_if_staged(number)
    _broadcast_refresh(detail=detail)
    return number

def save_current_batch(self):
    # HUNT-528 (polish round 76): serialize saves
    # gateway-wide; see _SAVE_LOCK.
    _SAVE_LOCK.acquire()
    try:
        """Summary view Save button: persist the finished roast through
        the Insert named query, then its recorded curve through
        Series/InsertBatch.

        Failure containment (polish round 4, HUNT-36): the whole
        database section is wrapped, so a faulted connection does
        not throw out of the handler. The failure is reported in
        the save note and as an error toast, and the function
        returns None. The first call (get_batch) throws before
        any write when the fault is already present at entry, so
        nothing is half written in that case and a retry once the
        connection heals saves completely; when a save did land,
        the already saved guard below still answers the retry."""
        number = None
        # HUNT-373 (polish round 53): 'inserted' tracks how
        # far the save got, so the failure note below can say
        # what actually happened; the old note blamed the
        # database connection and claimed nothing was written
        # for EVERY failure in this block, including failures
        # before any write and, in Group capture mode, a
        # series readback failure after the Insert had landed
        # (the batch was in the log while the note said it
        # was not, and the already saved guard then blocked
        # the retry the note advised).
        partial = {'kept': False, 'inserted': False,
                       'updated': False, 'series': False,
                       'deducted_unrecorded': False}
        # HUNT-483: a Save press is never an abort confirm;
        # it disarms a pending abort either way.
        core.set_abort_armed(False)
        try:
            vals = core.read_members(['BatchNumber', 'BeanName', 'ChargeTime',
                                      'DropTime', 'DropTempF', 'State',
                                      'DropElapsedSec'])
            number = vals['BatchNumber']
            # HUNT-485 (polish round 69): Save Batch had no
            # state guard. The button enables on the Drop
            # stamp, but every sibling handler is guarded
            # against the platform's late click re-delivery
            # (HUNT-27) and Save was not: a stale Save while
            # Roasting saved a document with totalSec 0 and
            # no Drop, the finished roast's real save was
            # then refused as already in the log, and at
            # Idle Save created a phantom batch. Refuse
            # unless the roast has dropped; Save while
            # Dropped or Cooling stays allowed (HUNT-473).
            _drop = vals['DropElapsedSec']
            if vals['State'] not in ('Dropped', 'Cooling',
                                     'Complete') \
                    or _drop is None or _drop < 0:
                if vals['State'] == 'Roasting':
                    note = ('Nothing saved: batch %s has '
                            'not dropped yet. Save Batch '
                            'works after Drop.'
                            % vals['BatchNumber'])
                else:
                    note = ('Nothing saved: no dropped '
                            'roast is waiting. Charge, '
                            'roast and drop first.')
                self.view.custom.saveNote = note
                core.show_toast(self, note, 'warning')
                return None
            existing = get_batch(vals['BatchNumber'])
            if existing is not None:
                # HUNT-515 (polish round 75): the number in
                # the log is this workspace roast itself when
                # the stored roastStart is the workspace
                # ChargeTime (an early save in Dropped or
                # Cooling); Save then updates that batch from
                # the workspace instead of refusing and
                # losing the weighed output, notes, and
                # cooling series tail. A different roast
                # holding the number keeps the refusal.
                stored_doc = _dict_or(existing.get('document'))
                stored_start = stored_doc.get('roastStart')
                if vals['ChargeTime'] is not None \
                        and stored_start is not None \
                        and stored_start == _iso(
                            vals['ChargeTime']) \
                        and not core._foreign_stored_identity(
                            stored_doc):
                    return _update_saved_batch(
                        self, vals, existing, partial)
                if vals['ChargeTime'] is not None \
                        and stored_start is not None \
                        and stored_start == _iso(
                            vals['ChargeTime']):
                    # HUNT-531: same-second roastStart but
                    # the stored document carries an
                    # imported, manual or seeded identity a
                    # workspace save never writes. Fail
                    # closed instead of overwriting that
                    # record and settling its stock.
                    core.set_discard_unsaved_armed(False)
                    self.view.custom.saveNote = (
                        'Batch %d is already in the log as '
                        'an imported or manual record, so '
                        'the workspace roast was not saved '
                        'over it. Start a New Roast for a '
                        'fresh batch number.'
                        % vals['BatchNumber'])
                    return vals['BatchNumber']
                # HUNT-472: the workspace roast is in the log,
                # so the discard arm is spent.
                core.set_discard_unsaved_armed(False)
                self.view.custom.saveNote = (
                    'Batch %d is already in the log. Start a New Roast for '
                    'a fresh batch number, or edit the saved batch from '
                    'the Log tab.' % vals['BatchNumber'])
                return vals['BatchNumber']
            # A saved batch's press rows must be complete: settle any
            # press the transaction group missed before the document
            # lands (polish round 3, HUNT-22). A short grace is enough
            # here; the group writes inside a second in the normal
            # case, and Save follows the last press by seconds.
            core.reconcile_press_pending(1.0)
            doc = build_document()
            # Polish round 41: deduct this batch's charge
            # weight from green bean stock (the _stock_key
            # bean name match, best effort; see stock_deduct).
            # HUNT-363 (polish round 52): only a recorded
            # deduction is ever settled by a later delete or
            # edit. HUNT-525 (polish round 76): the deduction
            # now lands BEFORE the Insert and the flag rides
            # in the inserted document, so the record is
            # atomic with the batch. The old order deducted
            # after the Insert and persisted the flag with a
            # best effort Update; a fault on that Update
            # stranded the deduction unrecorded, and a retry
            # through the re-save update deducted a second
            # time. A faulted Insert or series write below
            # refunds the deduction as compensation.
            _charge_w = _dict_or(doc.get('metadata')).get(
                'ChargeWeightG')
            # HUNT-543: the actual grams that came off
            # the row (the Adjust floors at zero), or
            # 0.0 when nothing was taken.
            _deducted = stock_deduct(
                vals['BeanName'], _charge_w) or 0.0
            if _deducted:
                doc['stockDeducted'] = True
                doc['stockDeductedGrams'] = _deducted
            try:
                _run(NQ_INSERT, {
                    'batch_number': vals['BatchNumber'],
                    'roast_start': vals['ChargeTime'],
                    'roast_end': vals['DropTime'],
                    'bean_name': vals['BeanName'],
                    'drop_temp_f': vals['DropTempF'],
                    'data': system.util.jsonEncode(doc)})
            except:
                if _deducted and not stock_refund(
                        vals['BeanName'], _deducted):
                    partial['deducted_unrecorded'] = True
                raise
            partial['inserted'] = True
            # HUNT-111 (polish round 16): a fault DURING the
            # series write used to leave the batch row in
            # the log with no curve while the note below
            # claimed nothing was written, and the already
            # saved guard then blocked every retry. In
            # library capture mode a failure there deletes
            # the just inserted row again (best effort) and
            # refunds the deduction, so a retry saves
            # cleanly. In Group capture mode the transaction
            # group may hold rows the dataset does not, so
            # the batch stays and the identity matched
            # re-save update finishes the tail on retry
            # (HUNT-515, HUNT-527).
            _mode = core.read_members(
                ['SeriesCaptureMode'])['SeriesCaptureMode']
            if _mode == 'Group':
                _insert_series(vals['BatchNumber'],
                               core.curve_points())
                partial['series'] = True
            else:
                try:
                    _insert_series(vals['BatchNumber'],
                                   core.curve_points())
                    partial['series'] = True
                except:
                    try:
                        _run(NQ_DELETE, {
                            'batch_number': vals['BatchNumber']})
                        # HUNT-373: the compensation landed,
                        # so the batch is NOT in the log; the
                        # failure note must not claim it is.
                        partial['inserted'] = False
                        if _deducted and not stock_refund(
                                vals['BeanName'], _deducted):
                            partial['deducted_unrecorded'] = True
                    except:
                        partial['kept'] = True
                    raise
            # The staged BBP metrics were written into this batch
            # document by build_document; consume them so a later
            # save cannot inherit them (Tier 3 item 20).
            core.bbp_clear_staged()
            core.record_press('Save Batch')
            # HUNT-423 (polish round 59): the note names the
            # stock outcome when the save deducted. Before
            # this, the deduction was invisible at the moment
            # it happened (the only sign was the Log stock
            # card, later), so a save against a mistyped bean
            # name drained nothing and said nothing either
            # way.
            note = ('Saved batch %d to the database.'
                    % vals['BatchNumber'])
            if _deducted:
                w = _dict_or(doc.get('metadata')).get(
                    'ChargeWeightG')
                left = None
                try:
                    row = _stock_resolve(vals['BeanName'])
                    if row is not None:
                        left = row['grams']
                except:
                    # HUNT-431 (polish round 61): bare
                    # except; the resolve reads the database
                    # through _run (HUNT-36), so a fault left
                    # the balance off the note the same way,
                    # but only a bare guard guarantees it.
                    left = None
                if _deducted < (_stock_grams(w) or 0.0):
                    # HUNT-543: the row ran out partway;
                    # the note names what actually came
                    # off it, not the full charge.
                    note += (' Stock: deducted %s g '
                             '(only %s g was in stock), '
                             '%s g left.'
                             % (_g_label(_deducted),
                                _g_label(_deducted),
                                _g_label(left or 0)))
                elif left is not None:
                    note += (' Stock: deducted %s g, %s g '
                             'left.' % (_g_label(w),
                                        _g_label(left)))
                else:
                    note += (' Stock: deducted %s g.'
                             % _g_label(w))
            self.view.custom.saveNote = note
            # HUNT-537: baseline the stored document as
            # saved, so a later editor change reads as
            # an editor change, not workspace dirt.
            core.record_workspace_save_baseline(
                vals['BatchNumber'], doc)
            # HUNT-472: saved, so the discard arm is spent.
            core.set_discard_unsaved_armed(False)
            core.show_toast(self, 'Batch %d saved' % vals['BatchNumber'],
                            'success')
            # HUNT-434 (polish round 61): the repeat roast is
            # saved now; the Roast Again outcome line has
            # done its job and clears with the save.
            core.clear_roast_again_outcome()
            # HUNT-387 (polish round 54): a roast saved here is
            # a create for every other session's Log; this path
            # sent no refresh at all, so a desktop sitting on
            # the Log never saw the phone's saved roast until it
            # navigated.
            detail = _restage_detail_if_staged(
                vals['BatchNumber'])
            _broadcast_refresh(detail=detail)
            return vals['BatchNumber']
        except:
            # Bare except on purpose (polish round 4, HUNT-36):
            # runNamedQuery throws a Java exception on a faulted
            # connection, which except Exception does not catch
            # in Jython (see roastery.core.record_press).
            if partial.get('vanished'):
                # HUNT-536: the row was deleted under the
                # save; nothing was updated or settled.
                msg = ('Save failed: batch %s was '
                       'deleted from the log while '
                       'saving, so nothing was updated. '
                       'Save again to put it back.'
                       % (number if number is not None
                          else '?'))
            elif partial.get('updated'):
                # HUNT-525: the update landed before the
                # failure; the old note claimed nothing was
                # written for update path failures too.
                msg = ('Save failed partway: batch %s was '
                       'updated in the log, but the save '
                       'did not finish. Save again to '
                       'finish it.'
                       % (number if number is not None
                          else '?'))
            elif partial['kept']:
                msg = ('Save failed partway: batch %s is in the log '
                       'without its curve. Delete it from the Log '
                       'tab, then save again.'
                       % (number if number is not None else '?'))
            elif partial.get('series') \
                    and not partial['inserted']:
                msg = ('Save failed partway: curve samples '
                       'for batch %s were written, but the '
                       'batch document was not updated. '
                       'Save again to finish it.'
                       % (number if number is not None
                          else '?'))
            elif partial['inserted']:
                # HUNT-373: the batch row landed but a later
                # step failed (in Group mode the series
                # readback is the step that can); say so,
                # instead of claiming nothing was written.
                msg = ('Save failed partway: batch %s is in the '
                       'log, but the save did not finish. Delete '
                       'it from the Log tab, then save again.'
                       % (number if number is not None else '?'))
            else:
                # HUNT-373: nothing was written, and no cause
                # is claimed: the failure can be a tag read,
                # the document build, or the database, and
                # the note does not guess which.
                msg = ('Save failed: batch %s was not saved. '
                       'Nothing was written. Try again.'
                       % (number if number is not None else '?'))
                if partial.get('deducted_unrecorded'):
                    msg = ('Save failed: batch %s was not '
                           'saved, and the stock deduction '
                           'could not be returned. Check '
                           'the stock card before saving '
                           'again.'
                           % (number if number is not None
                              else '?'))
            try:
                self.view.custom.saveNote = msg
            except:
                pass
            core.show_toast(self, msg, 'error')
            return None
    finally:
        _SAVE_LOCK.release()


# ------------------------------------------------------- green bean stock
# Polish round 41: green bean stock, the local lite take on
# Artisan Plus stock (item 46 of the 2026-11-17 inventory
# skipped the full cloud inventory system as a separate
# system; this is one table and one card). One row per bean
# name in bean_stock, grams on hand, reached only through
# the Roastery/Stock named queries. Saving a roast deducts
# its charge weight from the row for the same bean name
# (the _stock_key match, in save_current_batch above); the
# editor row under the
# Log page stock table sets, adds to and removes rows
# through the StockEditor staging tags, the AlarmEditor
# precedent.

def _stock_grams(v):
    """Finite float or None: the stock paths take tag and
    query values that can arrive as numeric strings, and
    a NaN stock would poison every later read."""
    try:
        f = float(v)
    except Exception:
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _g_label(v):
    # HUNT-307 (polish round 46): the stock and
    # schedule editor notes announced their amounts
    # with %.0f, so a fractional entry read rounded
    # ('Stock set: X at 200 g' for 199.6 g, 'at 0 g'
    # for 0.001 g) while the stored value stayed
    # exact. State the amount the way it was
    # entered: whole grams with no decimals, a
    # fraction with its own digits.
    f = _stock_grams(v)
    if f is None:
        return '0'
    if f == int(f) or abs(f) >= 1e15:
        return '%.0f' % f
    if abs(f) >= 1e6:
        # HUNT-368 (polish round 52): %.10f spends
        # fractional digits the float does not have at
        # this magnitude (123456789.123 printed as
        # 123456789.1229999959 in the stock and schedule
        # notes). Four decimals is beyond any scale's
        # honesty at a tonne scale and stays exact at
        # the precision the value carries.
        return ('%.4f' % f).rstrip('0').rstrip('.')
    return ('%.10f' % f).rstrip('0').rstrip('.')


def stock_rows():
    ds = _run(NQ_STOCK_SELECT)
    out = []
    for r in range(ds.rowCount):
        name = ds.getValueAt(r, 'bean_name')
        if name is None:
            continue
        g = _stock_grams(ds.getValueAt(r, 'stock_g'))
        # HUNT-418 (polish round 58): the name passes
        # through as the text the dataset returned, the
        # blend component and schedule reads' shape. The
        # bare str() byte encoded a non-ASCII name (the
        # dataset value is unicode; str() on it produces
        # its UTF-8 bytes as a byte string), and every
        # downstream carrier of that byte string, the
        # named query parameter, the tag write, the JSON
        # encode, re-read the bytes one char at a time:
        # the stored 'Café ...' came back 'CafÃ© ...',
        # so a unicode bean's stock deduction silently
        # matched no row, its editor Remove failed, and
        # Roast Again staged the mangled name onto the
        # Roast page. ASCII names were never affected,
        # which is why the seeded flows all passed.
        out.append({'bean': name if isinstance(
            name, basestring) else str(name),
                    'grams': g if g is not None else 0.0})
    return out


def _stock_batch_g():
    """The charge weight the stock card counts in
    (HUNT-423, polish round 59): the workspace's staged
    ChargeWeightG, so 'batches remaining' and the Low
    threshold mean charges of the size Eric is actually
    roasting. Before this the card always counted 200 g
    units (STOCK_BATCH_G), so a 150 g or 227 g charge
    made both numbers wrong. A staged weight that is
    missing, junk or not positive falls back to the
    shipped 200 g unit."""
    try:
        w = _stock_grams(core.read_members(
            ['ChargeWeightG'])['ChargeWeightG'])
    except Exception:
        w = None
    if w is None or w <= 0:
        return STOCK_BATCH_G
    return w


def stock_dataset():
    rows = []
    batch_g = _stock_batch_g()
    for s in stock_rows():
        g = s['grams']
        if g <= 0:
            status = 'Out'
        elif g < 2 * batch_g:
            status = 'Low'
        else:
            status = 'OK'
        rows.append([s['bean'], round(g, 1),
                     round(g / batch_g, 1), status])
    return system.dataset.toDataSet(STOCK_COLS, rows)


def _staged_bean_charge():
    """The staged bean name (trimmed text) and charge
    weight the Roast page is set up for, read defensively:
    a junk charge weight reads as the shipped unit."""
    vals = core.read_members(['BeanName', 'ChargeWeightG'])
    bean = _text(vals['BeanName']).strip()
    charge = _stock_grams(vals['ChargeWeightG'])
    if charge is None or charge <= 0:
        charge = STOCK_BATCH_G
    return bean, charge


def stock_line_text():
    """The MetaCard stock line (HUNT-423, polish round
    59): what the staged bean's stock looks like at the
    staged charge weight, in one short line. Stock lived
    only on the Log page, so at setup time (and at the
    scale) nothing said whether the bean about to be
    roasted was short. An untracked bean says so plainly;
    no row is not an error, it just means this bean's
    stock is not being counted."""
    bean, charge = _staged_bean_charge()
    if not bean:
        return 'Set a bean to see stock.'
    try:
        row = _stock_resolve(bean)
    except:
        # HUNT-426 (polish round 60): a faulted stock query
        # throws a Java throwable, which except Exception
        # does not catch in Jython (round 4, HUNT-36); the
        # escape faulted the MetaCard binding instead of
        # showing this fallback. Bare except, as designed.
        return 'Stock unavailable.'
    if row is None:
        return 'Not tracked in stock.'
    g = row['grams']
    if g < charge:
        return ('%s g on hand, short of a %s g charge.'
                % (_g_label(g), _g_label(charge)))
    full = int(g // charge)
    return ('%s g on hand, %d full charge%s at %s g.'
            % (_g_label(g), full,
               '' if full == 1 else 's', _g_label(charge)))


def stock_charge_warning():
    """The Charge time stock warning (HUNT-423): the
    toast text when the staged bean has a stock row and
    it cannot cover the staged charge, else ''. Warn,
    never block: a short stock row can be a stale row,
    and the roast in front of Eric is real either way.
    An untracked bean warns nothing (its stock is not
    being counted, the MetaCard line says that instead).
    Read fresh by core.dock_press at the charge that
    actually starts the roast."""
    bean, charge = _staged_bean_charge()
    if not bean:
        return ''
    try:
        row = _stock_resolve(bean)
    except:
        # HUNT-426 (polish round 60): bare except, for the
        # Java throwable reason at stock_line_text above;
        # a faulted lookup warns nothing, as designed.
        return ''
    if row is None:
        return ''
    if row['grams'] >= charge:
        return ''
    return ('Low stock: %s g of %s on hand for a %s g '
            'charge.' % (_g_label(row['grams']), bean,
                         _g_label(charge)))


def refresh_stock(self):
    # HUNT-431 (polish round 61): a faulted stock read
    # leaves the card's last dataset in place (the
    # refresh_table count rule) instead of escaping
    # bare out of the editor actions and the panel
    # startup that call this; _run throws a Java
    # throwable on a faulted query (HUNT-36).
    try:
        ds = stock_dataset()
    except:
        return
    self.view.custom.stockDs = ds
    # HUNT-377 (polish round 53): the stock table's
    # empty state label binds on this count.
    self.view.custom.stockCount = \
        self.view.custom.stockDs.getRowCount()


def _stock_editor_values():
    vals = system.tag.readBlocking(
        [STOCK_EDITOR + '/Name', STOCK_EDITOR + '/Grams'])
    name = vals[0].value
    if not isinstance(name, basestring):
        name = '' if name is None else str(name)
    return name.strip(), _stock_grams(vals[1].value)


def _stock_resolve(name):
    """The stored stock row whose name matches on the
    _stock_key rule, or None (HUNT-283, polish round
    43). The editor writes through this, the way
    stock_deduct reads through it: without it, Set
    'Ethiopia Guji' and Set 'ethiopia guji' created
    two rows for one bean (the table keys on the exact
    string), deductions drained only the sort-first
    twin, and a delete by one spelling left the other
    row on the card."""
    want = _stock_key(name)
    if not want:
        return None
    rows = stock_rows()
    # HUNT-290 (polish round 44): an exact stored name
    # wins over a key match. Case twins can exist in a
    # real database (the round 41 editor created them
    # before HUNT-283), and the first key match in sort
    # order is not necessarily the row the user named:
    # a delete or set typed with one twin's exact name
    # removed the other twin and left the named row
    # standing.
    for s in rows:
        if s['bean'] == name:
            return s
    for s in rows:
        if _stock_key(s['bean']) == want:
            return s
    return None


def stock_editor_set(self):
    # HUNT-559 (polish round 78): stock editor
    # writes serialize with saves under the save
    # lock. Unlocked, a delete landing inside a
    # settle refund recreated the removed row at
    # the refund grams (Adjust is an upsert), and
    # a set landing inside a deduction made the
    # recorded actual grams exceed what came off
    # the row, fabricating grams on the refund.
    _SAVE_LOCK.acquire()
    try:
        _stock_editor_set_locked(self)
    finally:
        _SAVE_LOCK.release()


def _stock_editor_set_locked(self):
    name, grams = _stock_editor_values()
    if not name:
        self.view.custom.stockNote = (
            'Type a bean name first, then Set Stock.')
        return
    if grams is None or grams < 0:
        self.view.custom.stockNote = (
            'Stock grams must be 0 or more.')
        return
    # HUNT-431 (polish round 61): the resolve and the
    # write are guarded bare, the stock_editor_add
    # (HUNT-291) shape; a faulted query throws a Java
    # throwable (HUNT-36) and escaped this handler as a
    # dead button with no note.
    try:
        row = _stock_resolve(name)
        if row is not None:
            # One bean, one row: a differently cased or
            # padded spelling updates the stored row under
            # its stored name instead of splitting it.
            name = row['bean']
        _run(NQ_STOCK_SET, {'bean_name': name,
                            'stock_g': grams})
    except:
        self.view.custom.stockNote = (
            'Set failed: the database did not answer. '
            'Nothing was changed.')
        core.show_toast(self, 'Stock set failed', 'error')
        return
    refresh_stock(self)
    self.view.custom.stockNote = (
        'Stock set: %s at %s g.' % (name, _g_label(grams)))
    core.show_toast(self, 'Stock set: %s' % name, 'success')


def stock_editor_add(self):
    # HUNT-559 (polish round 78): stock editor
    # writes serialize with saves under the save
    # lock. Unlocked, a delete landing inside a
    # settle refund recreated the removed row at
    # the refund grams (Adjust is an upsert), and
    # a set landing inside a deduction made the
    # recorded actual grams exceed what came off
    # the row, fabricating grams on the refund.
    _SAVE_LOCK.acquire()
    try:
        _stock_editor_add_locked(self)
    finally:
        _SAVE_LOCK.release()


def _stock_editor_add_locked(self):
    name, grams = _stock_editor_values()
    if not name:
        self.view.custom.stockNote = (
            'Type a bean name first, then Add.')
        return
    if grams is None or grams <= 0:
        self.view.custom.stockNote = (
            'Add grams must be above 0.')
        return
    row = _stock_resolve(name)
    if row is not None:
        # HUNT-283: adjust the stored row under its
        # stored name, never a case twin.
        name = row['bean']
    try:
        _run(NQ_STOCK_ADJUST, {'bean_name': name,
                               'delta_g': grams})
    except:
        # HUNT-291 (polish round 44): the Adjust query
        # adds in SQL, so an add onto an already huge
        # balance overflows the Postgres double and the
        # error escapes _run as a bare Java throwable
        # (the HUNT-36 shape), which faulted this
        # handler with no note and no refresh. Report
        # it the way the other refusals do instead.
        self.view.custom.stockNote = (
            'Add failed: that amount is out of range '
            'for %s. Nothing was added.' % name)
        core.show_toast(
            self, 'Stock add failed: %s' % name, 'error')
        return
    refresh_stock(self)
    self.view.custom.stockNote = (
        'Added %s g to %s.' % (_g_label(grams), name))
    core.show_toast(self, 'Stock added: %s' % name, 'success')


def stock_editor_delete(self):
    # HUNT-559 (polish round 78): stock editor
    # writes serialize with saves under the save
    # lock. Unlocked, a delete landing inside a
    # settle refund recreated the removed row at
    # the refund grams (Adjust is an upsert), and
    # a set landing inside a deduction made the
    # recorded actual grams exceed what came off
    # the row, fabricating grams on the refund.
    _SAVE_LOCK.acquire()
    try:
        _stock_editor_delete_locked(self)
    finally:
        _SAVE_LOCK.release()


def _stock_editor_delete_locked(self):
    name, _grams = _stock_editor_values()
    if not name:
        self.view.custom.stockNote = (
            'Type the bean name to remove first.')
        return
    # HUNT-431 (polish round 61): guarded bare, the
    # stock_editor_set shape; a faulted query escaped
    # this handler as a dead button (HUNT-36).
    try:
        row = _stock_resolve(name)
        if row is not None:
            # HUNT-283: delete the stored row under its
            # stored name; a case twin no longer survives
            # the delete and reappears on the card.
            name = row['bean']
        _run(NQ_STOCK_DELETE, {'bean_name': name})
    except:
        self.view.custom.stockNote = (
            'Remove failed: the database did not answer. '
            'Nothing was changed.')
        core.show_toast(self, 'Stock remove failed',
                        'error')
        return
    refresh_stock(self)
    self.view.custom.stockNote = 'Removed %s from stock.' % name
    core.show_toast(self, 'Stock removed: %s' % name, 'success')


def _nfc(text):
    """A name in Unicode NFC (HUNT-460, polish round
    65): the composed spelling of accented letters.
    The same bean name can arrive composed (NFC, what
    most keyboards and this app store) or decomposed
    (NFD, what macOS filesystems and some paste sources
    produce); the two read identically and compare
    unequal byte for byte. Identity keys normalize
    through here; stored display names never change.
    unicodedata is present in this Jython (verified
    live round 65); the fallback keeps the raw text if
    a future runtime drops it."""
    if not isinstance(text, basestring):
        return text
    try:
        import unicodedata
        return unicodedata.normalize('NFC', text)
    except Exception:
        return text


def _stock_key(name):
    """The stock match key: the name trimmed and case
    folded. The editor strips its name before writing
    (see _stock_editor_values), so stored rows are
    trimmed; the roast side reads BeanName raw from the
    form, and HUNT-275 (polish round 42) was the silent
    miss when the same bean was typed with a trailing
    space or different case in Roast Setup. The match
    stays exact, no fuzzy or partial matching; only
    case and surrounding whitespace are ignored.
    HUNT-460 (polish round 65): canonical equivalence
    joins the fold through _nfc, so the NFC and NFD
    spellings of one accented bean name key the same
    and a restore no longer duplicates the batch and
    its stock row."""
    if not isinstance(name, basestring):
        return ''
    key = _nfc(name.strip()).lower()
    # HUNT-292 (polish round 44): lower() is not the
    # case fold this key promises. It leaves the German
    # sharp s unchanged while SS lowers to ss, so the
    # two spellings of one name ('STRASSE' stored,
    # 'Strasse' typed with a sharp s) keyed differently and never met:
    # a silent deduct miss and twin rows, the failures
    # this key exists to prevent. Folding the sharp s to ss after
    # the lower is the one casefold difference a bean
    # or blend name can realistically carry.
    try:
        key = key.replace(u'\u00df', u'ss')
    except Exception:
        pass
    return _nfc(key)


def stock_deduct(bean_name, weight_g):
    """Best effort deduction of one saved batch's charge
    weight from the stock row for the same bean (the
    _stock_key match). Floors at zero in the Adjust SQL.
    Any failure is swallowed whole: stock is advisory
    and must never break a batch save. Returns the grams
    that actually came off the row (HUNT-543, polish
    round 77): the Adjust floors at zero, so deducting
    200 g from a 50 g row took 50 g, and the old True
    let a later refund of the full charge fabricate the
    other 150 g. The actual amount is recorded on the
    batch document (stockDeductedGrams) and every
    refund and settle caps at it. 0.0 means a row exists
    but held nothing (or no row, or no usable weight);
    None means the stock read or write faulted, so a
    settle can tell an empty row from a failed leg and
    keep its pending record (HUNT-533). Callers that
    only need landed-or-not read the amount's truth."""
    try:
        want = _stock_key(bean_name)
        if not want:
            return 0.0
        g = _stock_grams(weight_g)
        if g is None or g <= 0:
            return 0.0
        rows = stock_rows()
        # HUNT-290 (polish round 44): prefer the row
        # whose stored name is exactly the batch's bean
        # name; only fall back to the key match (the
        # case twin rule in _stock_resolve).
        match = None
        for s in rows:
            if s['bean'] == bean_name:
                match = s
                break
        if match is None:
            for s in rows:
                if _stock_key(s['bean']) == want:
                    match = s
                    break
        if match is not None:
            # HUNT-543: the actual take is capped at
            # what the row holds; the Adjust parameter
            # is the STORED name, as before.
            have = _stock_grams(match.get('grams')) or 0.0
            actual = min(g, max(have, 0.0))
            if actual <= 0:
                return 0.0
            _run(NQ_STOCK_ADJUST,
                 {'bean_name': match['bean'],
                  'delta_g': -actual})
            return actual
        return 0.0
    except:
        return None


def stock_refund(bean_name, weight_g):
    """Best effort return of one batch's charge weight to
    the stock row for the same bean (HUNT-324, polish
    round 49): the inverse of stock_deduct, run when a
    saved batch is deleted or its edit settles a smaller
    charge weight. The Adjust query is an upsert, so the
    refund applies ONLY when a matching row already
    exists (the same resolution stock_deduct uses: exact
    stored name first, then the _stock_key match); a
    refund onto no row would fabricate grams for a bean
    the user may have deliberately removed from stock.
    Any failure is swallowed whole, as in stock_deduct:
    stock is advisory and must never break a delete or
    a save. Returns True when a refund actually landed
    (HUNT-525, polish round 76), so the settle paths
    can tell a landed refund from a faulted or
    rowless one and keep the pending record."""
    try:
        want = _stock_key(bean_name)
        if not want:
            return False
        g = _stock_grams(weight_g)
        if g is None or g <= 0:
            return False
        rows = stock_rows()
        match = None
        for s in rows:
            if s['bean'] == bean_name:
                match = s
                break
        if match is None:
            for s in rows:
                if _stock_key(s['bean']) == want:
                    match = s
                    break
        if match is not None:
            _run(NQ_STOCK_ADJUST,
                 {'bean_name': match['bean'],
                  'delta_g': g})
            return True
    except:
        pass
    return False



# ------------------------------------------------------- saved blends
#
# Polish round 43: saved blend recipes, completing the
# round 41 blend calculator. The calculator tags hold
# one working blend; a recipe persists it (name, total
# and the three component names and percents) in the
# blend_recipes table, reached only through the
# Roastery/Blends named queries, and recall writes it
# back into the calculator tags. The editor row under
# the BatchDetail blend table works through the
# BlendEditor staging tag, the StockEditor precedent.
# Recipe names match on the _stock_key rule (trimmed,
# case folded, never fuzzy), and the Set and Delete
# parameters are always the STORED name, so a recipe
# typed in different case still recalls and deletes
# the row it means.

def _blend_num(v):
    """Finite float or None, the _stock_grams reader
    under a blend name: the calculator tags and the
    recipe rows both take values that can arrive as
    numeric strings, and a NaN percent would poison
    every later recall."""
    return _stock_grams(v)


def blend_rows():
    ds = _run(NQ_BLEND_SELECT)
    out = []
    for r in range(ds.rowCount):
        name = ds.getValueAt(r, 'recipe_name')
        if name is None:
            continue
        # HUNT-418 (polish round 58): the recipe name
        # passes through as text, like this function's
        # own component name reads below; the bare str()
        # byte encoded a non-ASCII recipe name, the
        # stock_rows defect (see there).
        row = {'recipe': name if isinstance(
            name, basestring) else str(name)}
        total = _blend_num(ds.getValueAt(r, 'total_g'))
        row['total'] = total if total is not None else 0.0
        for i in (1, 2, 3):
            n = ds.getValueAt(r, 'name%d' % i)
            row['name%d' % i] = (
                n if isinstance(n, basestring)
                else ('' if n is None else str(n)))
            p = _blend_num(ds.getValueAt(r, 'pct%d' % i))
            row['pct%d' % i] = p if p is not None else 0.0
        out.append(row)
    return out


def blends_dataset():
    rows = []
    for b in blend_rows():
        mix = '%g / %g / %g' % (b['pct1'], b['pct2'],
                                b['pct3'])
        rows.append([b['recipe'], round(b['total'], 1),
                     mix])
    return system.dataset.toDataSet(BLEND_COLS, rows)


def refresh_blends(self):
    # HUNT-431 (polish round 61): a faulted blends read
    # leaves the last dataset in place, the refresh_stock
    # rule; _run throws a Java throwable (HUNT-36).
    try:
        ds = blends_dataset()
    except:
        return
    self.view.custom.blendsDs = ds
    # HUNT-377 (polish round 53): the saved blends
    # table's empty state label binds on this count.
    self.view.custom.blendsCount = \
        self.view.custom.blendsDs.getRowCount()


def _blend_editor_name():
    v = system.tag.readBlocking(
        [BLEND_EDITOR + '/Name'])[0].value
    if not isinstance(v, basestring):
        v = '' if v is None else str(v)
    return v.strip()


def _blend_resolve(name):
    """The stored recipe row whose name matches on the
    _stock_key rule, or None."""
    want = _stock_key(name)
    if not want:
        return None
    rows = blend_rows()
    # HUNT-290 (polish round 44): an exact stored name
    # wins over a key match, the _stock_resolve rule;
    # with case twins in the table the first key match
    # in sort order recalled and deleted the wrong
    # twin.
    for b in rows:
        if b['recipe'] == name:
            return b
    for b in rows:
        if _stock_key(b['recipe']) == want:
            return b
    return None


def blend_editor_save(self):
    name = _blend_editor_name()
    if not name:
        self.view.custom.blendNote = (
            'Type a blend name first, then Save Blend.')
        return
    paths = [CALC_TAG + '/BlendTotalG']
    for i in (1, 2, 3):
        paths.append(CALC_TAG + '/BlendName%d' % i)
        paths.append(CALC_TAG + '/BlendPct%d' % i)
    vals = [q.value for q in
            system.tag.readBlocking(paths)]
    total = _blend_num(vals[0])
    if total is None or total < 0:
        self.view.custom.blendNote = (
            'Blend total must be 0 or more.')
        return
    params = {'recipe_name': name, 'total_g': total}
    for i in (1, 2, 3):
        n = vals[1 + (i - 1) * 2]
        p = _blend_num(vals[2 + (i - 1) * 2])
        if p is None:
            self.view.custom.blendNote = (
                'Blend percents must be numbers.')
            return
        # HUNT-289 (polish round 44): a percent is a
        # share of the blend, so a saved recipe keeps
        # every percent inside 0 to 100. The live
        # calculator tolerates out-of-range typing
        # (its gram tags clamp for display and the sum
        # readout shows the raw total, the round 41
        # design), but a persisted recipe at 50 / -25 /
        # 175 recalled into surfaces that disagreed
        # with each other: the dataset printed the raw
        # mix, the sum read 200, and the clamped gram
        # readouts summed to 300 g against a 200 g
        # total. Refuse the save, the negative-total
        # pattern above.
        if p < 0 or p > 100:
            self.view.custom.blendNote = (
                'Blend percents must be between 0 '
                'and 100.')
            return
        params['name%d' % i] = (
            n if isinstance(n, basestring)
            else ('' if n is None else str(n)))
        params['pct%d' % i] = p
    # HUNT-431 (polish round 61): the resolve, the
    # retire and the save are guarded bare; a faulted
    # query throws a Java throwable (HUNT-36) and
    # escaped this handler as a dead button.
    try:
        old = _blend_resolve(name)
        if old is not None and old['recipe'] != name:
            # Same recipe under a differently cased stored
            # name: retire the old row so the save renames
            # instead of duplicating.
            _run(NQ_BLEND_DELETE,
                 {'recipe_name': old['recipe']})
        _run(NQ_BLEND_SET, params)
    except:
        self.view.custom.blendNote = (
            'Save failed: the database did not answer. '
            'Nothing was saved.')
        core.show_toast(self, 'Blend save failed', 'error')
        return
    refresh_blends(self)
    self.view.custom.blendNote = (
        'Blend saved: %s.' % name)
    core.show_toast(self, 'Blend saved: %s' % name,
                    'success')


def blend_editor_recall(self):
    name = _blend_editor_name()
    if not name:
        self.view.custom.blendNote = (
            'Type the blend name to recall first.')
        return
    # HUNT-431 (polish round 61): the resolve is
    # guarded bare; a faulted query escaped this
    # handler as a dead button (HUNT-36).
    try:
        row = _blend_resolve(name)
    except:
        self.view.custom.blendNote = (
            'Recall failed: the database did not answer.')
        return
    if row is None:
        self.view.custom.blendNote = (
            'No saved blend named %s.' % name)
        return
    writes = [(CALC_TAG + '/BlendTotalG', row['total'])]
    for i in (1, 2, 3):
        writes.append((CALC_TAG + '/BlendName%d' % i,
                       row['name%d' % i]))
        writes.append((CALC_TAG + '/BlendPct%d' % i,
                       row['pct%d' % i]))
    writes.append((BLEND_EDITOR + '/Name', row['recipe']))
    system.tag.writeBlocking(
        [p for p, _v in writes], [v for _p, v in writes])
    self.view.custom.blendNote = (
        'Recalled blend: %s.' % row['recipe'])
    core.show_toast(self,
                    'Blend recalled: %s' % row['recipe'],
                    'success')


def blend_editor_delete(self):
    name = _blend_editor_name()
    if not name:
        self.view.custom.blendNote = (
            'Type the blend name to delete first.')
        return
    # HUNT-431 (polish round 61): guarded bare, the
    # blend_editor_save shape (HUNT-36).
    try:
        row = _blend_resolve(name)
        if row is not None:
            _run(NQ_BLEND_DELETE,
                 {'recipe_name': row['recipe']})
    except:
        self.view.custom.blendNote = (
            'Delete failed: the database did not answer. '
            'Nothing was deleted.')
        core.show_toast(self, 'Blend delete failed',
                        'error')
        return
    if row is None:
        self.view.custom.blendNote = (
            'No saved blend named %s.' % name)
        return
    refresh_blends(self)
    self.view.custom.blendNote = (
        'Blend deleted: %s.' % row['recipe'])
    core.show_toast(self,
                    'Blend deleted: %s' % row['recipe'],
                    'success')



# ------------------------------------------------------- roast schedule
#
# Polish round 45: roast schedule lite, a manual
# to-roast list on the Log page, under the stock card.
# One row per planned roast (bean, target charge
# weight, a free note, a done flag) in the
# roast_schedule table, reached only through the
# Roastery/Schedule named queries. Rows carry a
# surrogate id: the same bean can be planned twice,
# so the stock and blend name key does not apply.
# The Add row works through the ScheduleEditor
# staging tags (the StockEditor precedent); the row
# actions (Roast, Done, Remove) work on the panel's
# own staged selection, the batches table pattern.
# Roast is the one tap path into a fresh workspace:
# it seeds bean and charge weight the way Roast
# Again seeds its template, minus a source batch
# (no metadata, no plan, no ghost), takes the next
# untaken number (the HUNT-86 rule) and checks the
# row off: the saved batch becomes the record from
# there. Lite by design: no dates, no reminders, no
# automation.

def _schedule_key(bean, target, note):
    """A schedule row's identity for restore dedupe
    (HUNT-464, polish round 66): the bean in the stock
    match fold (trimmed, case folded, NFC), the target
    grams, and the note in NFC."""
    return (_stock_key(bean), float(target),
            _nfc(note or ''))


def schedule_rows():
    ds = _run(NQ_SCHED_SELECT)
    out = []
    for r in range(ds.rowCount):
        rid = _staged_int(ds.getValueAt(r, 'id'))
        if rid <= 0:
            continue
        g = _stock_grams(ds.getValueAt(r, 'target_g'))
        out.append({'id': rid,
                    'bean': _text(ds.getValueAt(r, 'bean_name')),
                    'target': g if g is not None else 0.0,
                    'note': _text(ds.getValueAt(r, 'note')),
                    'done': bool(ds.getValueAt(r, 'done'))})
    return out


def schedule_dataset():
    rows = []
    for s in schedule_rows():
        rows.append([s['id'], s['bean'], round(s['target'], 0),
                     s['note'],
                     'Done' if s['done'] else 'To roast'])
    return system.dataset.toDataSet(SCHEDULE_COLS, rows)


def refresh_schedule(self):
    # HUNT-431 (polish round 61): a faulted schedule
    # read leaves the last dataset in place, the
    # refresh_stock rule; _run throws a Java throwable
    # (HUNT-36).
    try:
        ds = schedule_dataset()
    except:
        return
    self.view.custom.schedDs = ds
    # HUNT-377 (polish round 53): the schedule table's
    # empty state label binds on this count.
    self.view.custom.schedCount = \
        self.view.custom.schedDs.getRowCount()


def _schedule_editor_values():
    vals = system.tag.readBlocking(
        [SCHEDULE_EDITOR + '/Bean',
         SCHEDULE_EDITOR + '/TargetG',
         SCHEDULE_EDITOR + '/Note'])
    bean = vals[0].value
    if not isinstance(bean, basestring):
        bean = '' if bean is None else str(bean)
    note = vals[2].value
    if not isinstance(note, basestring):
        note = '' if note is None else str(note)
    return (bean.strip(), _stock_grams(vals[1].value),
            note.strip())


def schedule_editor_add(self):
    bean, target, note = _schedule_editor_values()
    if not bean:
        self.view.custom.schedNote = (
            'Type a bean name first, then Add.')
        return
    if target is None or target <= 0:
        self.view.custom.schedNote = (
            'Target weight must be above 0.')
        return
    if target > SCHEDULE_TARGET_MAX_G:
        self.view.custom.schedNote = (
            'Target weight is too large; enter the '
            'grams for one roast.')
        return
    # HUNT-431 (polish round 61): guarded bare; a
    # faulted insert throws a Java throwable (HUNT-36)
    # and escaped this handler as a dead button.
    try:
        _run(NQ_SCHED_INSERT, {'bean_name': bean,
                               'target_g': target,
                               'note': note})
    except:
        self.view.custom.schedNote = (
            'Add failed: the database did not answer. '
            'Nothing was scheduled.')
        core.show_toast(self, 'Schedule add failed',
                        'error')
        return
    refresh_schedule(self)
    self.view.custom.schedNote = (
        'Scheduled: %s at %s g.' % (bean, _g_label(target)))
    core.show_toast(self, 'Scheduled: %s' % bean, 'success')


def schedule_select_row(self, event):
    """Schedule table row click: stage the row id on the
    panel (the batches select_row pattern); the Roast,
    Done and Remove buttons act on the staged row."""
    # HUNT-304 (polish round 45): a row click carrying
    # no value (a deselection) raised out of the handler
    # when the fallback read the row again, and an
    # unreadable or fractional id staged a safe 0 behind
    # a label and note that still claimed a selection.
    # Read defensively, and only label a selection that
    # actually staged.
    row = getattr(event, 'value', None)
    raw = None
    bean = ''
    try:
        if row is not None:
            raw = row.get('id')
            bean = row.get('bean') or ''
    except Exception:
        raw = None
        bean = ''
    rid = _staged_int(raw)
    self.view.custom.schedSelId = rid
    # HUNT-384: the Done button's label follows the
    # selected row's state (Done for an open row, Reopen
    # for a done one); no selection reads Done.
    _state = None
    try:
        _state = row.get('state') if row is not None else None
    except Exception:
        _state = None
    self.view.custom.schedSelDone = bool(
        rid > 0 and _state == 'Done')
    if rid > 0:
        # HUNT-383 (polish round 53): the label named the
        # internal row id ('Row 3 - Ethiopia Guji'); the
        # user knows the row by its bean and target, the
        # batch selection label's pattern.
        _tgt = None
        try:
            _tgt = row.get('target')
        except Exception:
            _tgt = None
        if core._finite(_tgt):
            self.view.custom.schedSelLabel = (
                '%s - %s g' % (bean, _g_label(float(_tgt))))
        else:
            self.view.custom.schedSelLabel = bean
        self.view.custom.schedNote = (
            'Selected %s. Roast it, check it off, or '
            'remove it.' % (bean,))
    else:
        self.view.custom.schedSelLabel = ''
        self.view.custom.schedNote = (
            'Tap a row in the schedule to select it.')


def _schedule_selected(self):
    """The staged schedule row, resolved fresh from the
    table: a staged id whose row was deleted elsewhere
    is a miss, not an action on a phantom row.

    HUNT-431 (polish round 61): a faulted read resolves
    as a miss too. schedule_rows reaches the database
    through _run, whose fault throws a Java throwable
    (HUNT-36); unguarded, it escaped the Roast, Done
    and Remove handlers as dead buttons. A miss under
    a fault reports 'select a row first', which is the
    wrong reason but a live button; the fault is
    transient and the row is still on the card."""
    rid = 0
    if hasattr(self.view.custom, 'schedSelId'):
        rid = _staged_int(self.view.custom.schedSelId)
    if rid <= 0:
        return None
    try:
        rows = schedule_rows()
    except:
        return None
    for s in rows:
        if s['id'] == rid:
            return s
    return None


def schedule_toggle_done(self):
    row = _schedule_selected(self)
    if row is None:
        self.view.custom.schedNote = (
            'Select a schedule row first.')
        return
    # HUNT-431 (polish round 61): guarded bare; a
    # faulted write escaped this handler as a dead
    # button (HUNT-36).
    try:
        _run(NQ_SCHED_SET_DONE,
             {'id': row['id'],
              'done': 0 if row['done'] else 1})
    except:
        self.view.custom.schedNote = (
            'Update failed: the database did not answer. '
            'Nothing changed.')
        core.show_toast(self, 'Schedule update failed',
                        'error')
        return
    refresh_schedule(self)
    # HUNT-384 (polish round 53): keep the Done button's
    # label prop on the row's new state, so the button
    # reads Reopen for a row that is now done.
    self.view.custom.schedSelDone = not row['done']
    self.view.custom.schedNote = (
        '%s %s.' % (row['bean'],
                    'reopened' if row['done'] else 'done'))
    core.show_toast(
        self, 'Schedule updated: %s' % row['bean'], 'success')


def schedule_delete(self):
    row = _schedule_selected(self)
    if row is None:
        self.view.custom.schedNote = (
            'Select a schedule row first.')
        return
    # HUNT-431 (polish round 61): guarded bare, the
    # schedule_toggle_done shape (HUNT-36).
    try:
        _run(NQ_SCHED_DELETE, {'id': row['id']})
    except:
        self.view.custom.schedNote = (
            'Remove failed: the database did not answer. '
            'Nothing changed.')
        core.show_toast(self, 'Schedule remove failed',
                        'error')
        return
    self.view.custom.schedSelId = 0
    self.view.custom.schedSelLabel = ''
    self.view.custom.schedSelDone = False
    refresh_schedule(self)
    self.view.custom.schedNote = (
        'Removed %s from the schedule.' % row['bean'])
    core.show_toast(
        self, 'Schedule removed: %s' % row['bean'], 'success')


def schedule_roast(self):
    """ROAST action on a schedule row: start the planned
    roast. Refuses while a roast is live, the roast_again
    rule (a second session can browse the Log mid roast,
    and starting would reset that roast away). At Idle
    or Complete: reset, the next untaken number (the
    HUNT-86 rule, shared with new_roast), the row's bean
    and target as the charge weight, no ghost (there is
    no source curve), the row checked off, and
    navigation to the Roast page."""
    row = _schedule_selected(self)
    if row is None:
        self.view.custom.schedNote = (
            'Select a schedule row first.')
        return
    # HUNT-298 to HUNT-301 (polish round 45): the add
    # path validates its entry, but a row written
    # straight into the table (or corrupted since)
    # reached this path unchecked: a non-finite target
    # reads as 0.0 and silently started a 200 g default
    # roast that checked itself off, an empty bean
    # overwrote the workspace bean, a done row
    # re-roasted with no protection, and a 1e308 target
    # flowed uncapped into ChargeWeightG. Validate the
    # resolved row before anything is reset.
    bean = row['bean'].strip()
    if row['done']:
        self.view.custom.schedNote = (
            'That row is already done. Press Done to '
            'reopen it before roasting it again.')
        return
    if not bean:
        self.view.custom.schedNote = (
            'That schedule row has no bean name; '
            'remove it and add it again.')
        return
    if not row['target'] or row['target'] <= 0:
        self.view.custom.schedNote = (
            'That schedule row has no usable target '
            'weight; remove it and add it again.')
        return
    if row['target'] > SCHEDULE_TARGET_MAX_G:
        self.view.custom.schedNote = (
            'That schedule row target is too large to '
            'be grams; remove it and add it again.')
        return
    state = core.read_members(['State'])['State']
    if state not in ('Idle', 'Complete'):
        core.show_toast(
            self,
            'A roast is in progress. Finish or reset it '
            'before starting another.', 'warning')
        return
    # HUNT-472 (polish round 67): a finished but unsaved
    # roast in the workspace is not wiped by a starter;
    # the guard arms the Summary card's Discard Unsaved
    # button and this row stays open, unchecked.
    if core.guard_unsaved_finished(self, 'the schedule roast'):
        return
    try:
        ds = _run(NQ_MAX_NUMBER)
        max_db = int(ds.getValueAt(0, 'max_number') or 0)
    except:
        # HUNT-426 (polish round 60): a faulted named query
        # throws a Java throwable, which except Exception
        # does not catch in Jython (round 4, HUNT-36); the
        # escape threw out of New Roast, Roast Again and
        # the schedule Roast instead of taking this
        # fallback. Bare except, as designed.
        max_db = 0
    cur = core.read_members(['BatchNumber'])['BatchNumber'] or 0
    if int(cur) > max_db:
        nxt = int(cur)
    else:
        nxt = max(max_db, int(cur)) + 1
    # HUNT-545 (polish round 77): staging a different
    # bean carried the previous bean's descriptive
    # metadata (origin, farm, moisture, harvest year,
    # density, bean size) into the scheduled roast, and
    # its save stored the false description. Clear the
    # same set Quick Stage clears on a bean change
    # (HUNT-438); the same bean keeps its details.
    _current_bean = core.read_members(
        ['BeanName'])['BeanName']
    # HUNT-564: a case or normalization variant of the
    # staged bean is the same bean; its descriptive
    # metadata stands.
    _bean_changed = _stock_key(bean) != \
        _stock_key(_current_bean)
    _standing = core.read_members(
        list(core.QUICK_STAGE_CLEAR_ON_BEAN_CHANGE)
        + list(core.QUICK_STAGE_ZERO_ON_BEAN_CHANGE)
        + ['HarvestYear'])
    core.reset_batch()
    pairs = [('BatchNumber', nxt), ('BeanName', bean),
             ('ChargeWeightG',
              core.clamp_form_value(
                  'ChargeWeightG', row['target']))]
    _carry_source = None
    if _bean_changed:
        # HUNT-577: descriptive metadata carries
        # forward from the most recent saved batch
        # of this bean, the Quick Stage rule; no
        # match or a fault falls back to the clear.
        _carry = None
        try:
            _carry, _carry_source = \
                latest_bean_metadata(bean)
        except:
            _carry = None
            _carry_source = None
        for _m in core.QUICK_STAGE_CLEAR_ON_BEAN_CHANGE:
            pairs.append((_m, _carry[_m]
                          if _carry and _m in _carry
                          else ''))
        for _m in core.QUICK_STAGE_ZERO_ON_BEAN_CHANGE:
            pairs.append((_m, _carry[_m]
                          if _carry and _m in _carry
                          else 0.0))
        # HUNT-593: a blank source year never
        # replaces the standing default.
        if _carry and 'HarvestYear' in _carry:
            pairs.append(('HarvestYear',
                          _carry['HarvestYear']))
        elif _standing.get('HarvestYear') != 2025:
            pairs.append(('HarvestYear', 0))
    else:
        # HUNT-594: same bean schedule fills blank
        # descriptive members from the carry source.
        _carry, _carry_source = (None, None)
        try:
            _carry, _carry_source = \
                latest_bean_metadata(bean)
        except:
            _carry, _carry_source = (None, None)
        if _carry:
            _filled = False
            for _m, _v in _carry.items():
                _cur = _standing.get(_m)
                _blank = _cur is None or (
                    isinstance(_cur, basestring)
                    and not _cur.strip()) or (
                    not isinstance(_cur, basestring)
                    and core._finite(_cur)
                    and float(_cur) == 0)
                if _blank:
                    pairs.append((_m, _v))
                    _filled = True
            if not _filled:
                _carry_source = None
    core.write_members(pairs)
    core.clear_background()
    # HUNT-431 (polish round 61): the check off is the
    # one write in this function that used to stand
    # unguarded AFTER the workspace was already reset
    # and staged, so a faulted SetDone (a Java
    # throwable, HUNT-36) killed the handler mid flow:
    # the roast was staged but there was no navigation
    # and no toast, and the row stayed open. The roast
    # in front of Eric is real either way, so a failed
    # check off now only changes the toast: the flow
    # completes and the row stays on the list, where
    # Done checks it off by hand.
    checked_off = True
    try:
        _run(NQ_SCHED_SET_DONE, {'id': row['id'],
                                 'done': 1})
    except:
        checked_off = False
    self.view.custom.schedSelId = 0
    self.view.custom.schedSelLabel = ''
    self.view.custom.schedSelDone = False
    refresh_schedule(self)
    system.perspective.navigate(page='/')
    if checked_off and _carry_source:
        core.show_toast(
            self,
            'Batch %d started for %s. %s'
            % (nxt, bean,
               core._carry_source_text(_carry_source)),
            'success')
    elif checked_off:
        core.show_toast(
            self,
            'Batch %d started for %s.' % (nxt, bean),
            'success')
    else:
        core.show_toast(
            self,
            'Batch %d started for %s, but the schedule '
            'row could not be checked off.' % (nxt, bean),
            'warning')



# ---------------------------------------------------------------- edit form

def _recompute_loss(doc):
    """Recompute the weight loss figures from the document's
    current metadata (HUNT-75): the slide over editor used to
    save edited weights without touching doc['weightLossPct']
    or doc['loss'], so the BatchDetail Weight Loss tile kept
    the save-time value while the Loss section (recomputed
    live from metadata in detail_startup) showed the new one.
    Same guarded math as build_document, so an edit that
    pushes the roasted weight over the green weight reads 0,
    not a negative loss (HUNT-74)."""
    # HUNT-207 (polish round 29): a non-dict metadata
    # member reads as empty, the _dict_or rule; the raw
    # read passed a string or list member straight into
    # loss_yield_density, which raised on its .get reads.
    meta = _dict_or(doc.get('metadata'))
    lossd = loss_yield_density(meta)
    doc['loss'] = lossd
    win = 0.0
    wout = 0.0
    try:
        win = float(meta.get('ChargeWeightG') or 0.0)
        wout = float(meta.get('WeightOutG') or 0.0)
    except Exception:
        pass
    loss = lossd.get('weightLossPct')
    if loss is None:
        loss = (_weight_loss(win, wout)
                if wout > 0 and win > 0 else 0.0)
    doc['weightLossPct'] = loss


# HUNT-129 (polish round 18): form members that are
# physical quantities and can never be negative (weights,
# volumes, densities, sizes, percents, the harvest year).
# AmbientTempF and GreensTempF are excluded on purpose: a
# cold roastery can honestly read below 0 F. _apply_form
# clamps a negative entry for these to 0 (unset) instead
# of storing it, the same silent treatment a failed
# coerce already gets; a stored -500 g charge weight or
# -42 g/L density otherwise displayed verbatim and fed
# the loss math.
NONNEG_FORM_FIELDS = tuple(
    f for f in core.FORM_FLOATS
    if f not in ('AmbientTempF', 'GreensTempF')) + ('HarvestYear',)


def _apply_form(doc, payload):
    # HUNT-580: the stored target drop temp, captured
    # before the payload lands, is what a refused
    # correction reverts to.
    _stored_target_drop = _dict_or(
        doc.get('metadata')).get('TargetDropTempF')
    if not core._finite(_stored_target_drop):
        _tgt = _dict_or(doc.get('target'))
        _stored_target_drop = _tgt.get('dropTempF') \
            if core._finite(_tgt.get('dropTempF')) \
            else None
    # HUNT-207: dict() of a non-dict stored member raised
    # (ValueError on a string, TypeError on a list); a
    # junk metadata member reads as empty and the save
    # rewrites a well-formed document.
    meta = dict(_dict_or(doc.get('metadata')))
    for k in core.FORM_MEMBERS:
        if k not in payload:
            continue
        v = payload[k]
        if v is None:
            continue
        # HUNT-329 and HUNT-330 (polish round 49): the
        # text members (everything that is not a bool,
        # int or float member) reached core.coerce raw,
        # and coerce's text branch is str(value), so a
        # container payload stored its Python repr as
        # the bean name (the HUNT-282 leak, still open
        # on this path) and a padded name stored its
        # padding verbatim into the bean_name column the
        # Log displays, where the stock row for the same
        # bean is trimmed and the two never read alike.
        # A non-string text value now reads as absent
        # (the stored value stands, the _text rule every
        # other consumer follows) and a string is
        # trimmed on save, the way the stock, schedule
        # and blend editors already trim theirs.
        if k not in core.FORM_BOOLS \
                and k not in core.FORM_INTS \
                and k not in core.FORM_FLOATS:
            if not isinstance(v, basestring):
                continue
            v = v.strip()
        try:
            cv = core.coerce(k, v)
        except Exception:
            continue
        # HUNT-163 (polish round 22): float('nan') and
        # float('inf') coerce successfully, and every
        # comparison clamp below is blind to NaN (NaN < 0
        # and NaN > 100 are both False), so a non-finite
        # entry stored verbatim and the loss math then
        # fabricated values from it (a NaN moisture read
        # as a 98 percent moisture loss). Treat a
        # non-finite number like a failed coerce: keep
        # the stored value.
        if isinstance(cv, float) and (
                cv != cv or cv in (float('inf'),
                                   float('-inf'))):
            continue
        meta[k] = cv
        if k in NONNEG_FORM_FIELDS:
            try:
                if float(meta[k]) < 0:
                    meta[k] = (0 if k in core.FORM_INTS
                               else 0.0)
            except Exception:
                pass
        # HUNT-146 (polish round 20): the nonneg clamp had
        # no upper bound, so a percent field accepted 500
        # and the loss math stored it verbatim (a 490
        # percent moisture loss on BatchDetail). Percent
        # members cap at 100 here and in core.config_submit.
        if k in core.PERCENT_FORM_FIELDS:
            try:
                if float(meta[k]) > 100:
                    meta[k] = 100.0
            except Exception:
                pass
        # HUNT-302 (polish round 45): the two Int4 form
        # members had no cap on this path at all (the
        # nonneg and percent clamps do not bound them
        # above), so the editor stored a 1e30 harvest
        # year verbatim; that is exactly the oversized
        # stored value the HUNT-296 clamp defends the
        # tag writes against. Run the int members
        # through the same clamp the config and Roast
        # Again paths use.
        if k in core.FORM_INTS:
            meta[k] = core.clamp_form_value(k, meta[k])
    # HUNT-571 (polish round 80): the editor's
    # TargetDropTempF field writes metadata only, so
    # correcting it left the document's target.dropTempF
    # and target.points ending at the old temp, the
    # stored twin of the Quick Stage divergence. The
    # correction follows into both, times preserved. A
    # document with no target at all (a manual create)
    # stays targetless: its metadata is the only target
    # record, and Roast Again syncs from it.
    doc['metadata'] = meta
    if 'TargetDropTempF' in payload:
        # HUNT-580: a correction the stored plan
        # refuses drops the field by name (the config
        # form shape): the previous metadata value
        # stands and the submit note names it through
        # the transient flag, popped before any save.
        if not _sync_doc_target_drop(doc):
            _old = _stored_target_drop
            if _old is not None:
                meta['TargetDropTempF'] = _old
            doc['_targetDropDropped'] = True
    if meta.get('BeanName'):
        doc['beanName'] = meta['BeanName']
    return doc


EVENT_FORM_KEYS = ('charge', 'dryEnd', 'fcStart', 'fcEnd',
                   'scStart', 'scEnd', 'drop')


def _mmss(t):
    if t is None:
        return ''
    # HUNT-121 (polish round 17): a negative duration used
    # to render as nonsense ('-1:10' for -50 s, from floor
    # division). Durations are never negative by meaning;
    # clamp at zero so a bad input reads 00:00 instead.
    t = max(0, int(t))
    return '%02d:%02d' % (t // 60, t % 60)


def edit_form_data_for(self):
    """Slide over editor prefill (called from the editor view
    onStartup). Mode and target come from the EditorCreateMode and
    SelectedBatchNumber tags. In create mode the form starts blank
    except the bean defaults; in edit mode it comes from the stored
    batch document (SelectById), metadata plus event times (mm:ss
    from charge) and event temps."""
    create = system.tag.readBlocking([EDITOR_CREATE_TAG])[0].value
    if create:
        data = {}
        for m in core.FORM_MEMBERS:
            if m in core.FORM_BOOLS:
                data[m] = False
            elif m in core.FORM_INTS:
                data[m] = 0
            elif m in core.FORM_FLOATS:
                data[m] = 0.0
            else:
                data[m] = ''
        data.update({'HarvestYear': 2025, 'ChargeWeightG': 200.0,
                     'TargetDropTempF': 415.0,
                     'RoasterType': 'FreshRoast SR800',
                     'RoasterSizeKg': 0.25, 'BatchNumber': 0})
        return data
    number = int(system.tag.readBlocking([SELECTED_TAG])[0].value or 0)
    batch = get_batch(number)
    if batch is None:
        return {}
    doc = batch['document']
    # HUNT-207: the editor is the surface that repairs a
    # damaged batch, so its prefill reads the stored
    # members through _dict_or like every other consumer;
    # a junk metadata or events member (or a non-dict
    # event entry) used to raise here and the editor
    # could not open on the batch that needed it.
    meta = dict(_dict_or(doc.get('metadata')))
    # Polish round 1 item 0: a member the stored document does
    # not carry falls back to the standing tag value, NOT to a
    # hard 0. Seeded and legacy documents carry sparse metadata
    # (batch 1042 has no HarvestYear and no TargetDropTempF),
    # and a hard 0 violates those form fields' enabled
    # constraints (HarvestYear min 1900, TargetDropTempF min
    # 200), which left the form permanently invalid, so its
    # Save Batch button (autoDisable) never enabled no matter
    # what was typed into the event fields. The tag values are
    # the same standing values create mode starts from, and
    # they are always inside the field constraints.
    fallback = core.config_form_data()
    data = {}
    for m in core.FORM_MEMBERS:
        v = meta.get(m)
        if v is None:
            v = fallback.get(m)
        if v is None:
            v = (False if m in core.FORM_BOOLS else
                 0 if m in core.FORM_INTS else
                 (0.0 if m in core.FORM_FLOATS else ''))
        data[m] = v
        # HUNT-302 (polish round 45): an oversized
        # stored int (a 1e30 harvest year written
        # before the save path clamped) prefills
        # capped, so what the editor shows is what a
        # save will keep; a value that cannot be read
        # as a number stays as stored for the form to
        # reject.
        if m in core.FORM_INTS:
            try:
                data[m] = core.clamp_form_value(m, v)
            except Exception:
                pass
    data['BatchNumber'] = batch['batchNumber']
    events = _dict_or(doc.get('events'))
    for key in EVENT_FORM_KEYS:
        e = _dict_or(events.get(key))
        # HUNT-216 (polish round 31): the stored time is
        # checked with core._finite before _mmss, the
        # guard detail_startup already had; a junk string
        # time raised int() inside _mmss and the editor
        # could not open on the very batch that needed
        # repair. An unreadable time prefills blank
        # (unstamped); a numeric string still prefills
        # its mm:ss.
        _et = e.get('t') if e else None
        data['Ev_%s_t' % key] = _mmss(_et) \
            if core._finite(_et) else ''
        tv = e.get('tempF') if e else None
        # HUNT-370 (polish round 53): a stored event temp
        # prefilled at full float precision (a computed
        # 251.91833333333335 for batch 1042's drop), where
        # the detail timeline prints the same temp whole
        # and the CSV export prints one decimal. A finite
        # temp prefills at one decimal, the export's
        # precision; an unreadable one stays as stored
        # for the form to reject, the HUNT-302 pattern.
        if core._finite(tv):
            tv = round(float(tv), 1)
        data['Ev_%s_tempF' % key] = tv if tv is not None else ''
    return data



def _set_edit_note(self, text, kind=''):
    """Set the editor note and its kind together (HUNT-338,
    polish round 49): the EditNoteLabel rendered every note
    in the success class, so a refusal ('FC Start must come
    before Drop. Nothing was saved.') showed in the same
    green as a save. kind is 'ok', 'error' or '' (neutral);
    the label's style classes bind on the editNoteKind view
    prop. The prop write is guarded so a session still
    holding a pre round 49 editor view (which lacks the
    prop) sets the text exactly as before."""
    self.view.custom.editNote = text
    try:
        self.view.custom.editNoteKind = kind
    except Exception:
        pass


def _stock_position(doc):
    """The deduction that actually stands for a stored
    document, as {'bean', 'grams', 'chargeGrams',
    'owedRefunds'} or None (HUNT-533 to HUNT-535 and
    HUNT-543, polish round 77). grams is the ACTUAL
    amount taken (stockDeductedGrams; a legacy flagged
    document with no amount reads as its full charge
    weight, the pre round 77 deduction), chargeGrams
    the charge weight that position corresponds to, and
    owedRefunds the refunds a faulted settle still owes
    other beans. A pending settle's state is the truth
    when present: it records the position after the
    legs that landed, tied to bean and grams, so a
    retry, a bean change before the retry, or a delete
    settles exactly what stands and nothing that never
    landed. Legacy pending states (the refunded and
    deducted booleans) read through the same lens."""
    doc = _dict_or(doc)
    pending = doc.get('stockSettlePending')
    pending = pending if isinstance(pending, dict) else None
    if pending is not None:
        state = pending.get('state')
        state = state if isinstance(state, dict) else {}
        owed = []
        for item in state.get('owedRefunds') or []:
            if isinstance(item, dict) \
                    and _text(item.get('bean')) \
                    and (_stock_grams(item.get('grams'))
                         or 0) > 0:
                owed.append({
                    'bean': _text(item.get('bean')),
                    'grams': _stock_grams(
                        item.get('grams'))})
        if 'positionBean' in state:
            bean = _text(state.get('positionBean'))
            grams = _stock_grams(
                state.get('positionGrams')) or 0.0
            charge = _stock_grams(
                state.get('settledChargeGrams'))
            if bean and grams > 0:
                return {'bean': bean, 'grams': grams,
                        'chargeGrams': charge,
                        'owedRefunds': owed}
            if owed:
                return {'bean': None, 'grams': 0.0,
                        'chargeGrams': charge,
                        'owedRefunds': owed}
            return None
        # Legacy boolean legs.
        if state.get('deducted'):
            bean = _text(doc.get('beanName'))
            grams = _stock_grams(
                doc.get('stockDeductedGrams'))
            if grams is None:
                grams = _stock_grams(_dict_or(
                    doc.get('metadata')).get(
                        'ChargeWeightG')) or 0.0
            return {'bean': bean, 'grams': grams,
                    'chargeGrams': _stock_grams(_dict_or(
                        doc.get('metadata')).get(
                            'ChargeWeightG')),
                    'owedRefunds': owed}
        if state.get('refunded'):
            return None
        bean = _text(pending.get('oldBean'))
        grams = _stock_grams(
            pending.get('oldActualGrams'))
        if grams is None:
            grams = _stock_grams(
                pending.get('oldGrams')) or 0.0
        if bean and grams > 0:
            return {'bean': bean, 'grams': grams,
                    'chargeGrams': _stock_grams(
                        pending.get('oldGrams')),
                    'owedRefunds': owed}
        return None
    if not doc.get('stockDeducted'):
        return None
    bean = _text(doc.get('beanName'))
    charge = _stock_grams(_dict_or(
        doc.get('metadata')).get('ChargeWeightG'))
    grams = _stock_grams(doc.get('stockDeductedGrams'))
    if grams is None:
        # HUNT-543 migration: a flagged document from
        # before the actual amount was recorded deducted
        # its full charge weight, as far as any record
        # can tell.
        grams = charge or 0.0
    if not bean or grams <= 0:
        return None
    return {'bean': bean, 'grams': grams,
            'chargeGrams': charge, 'owedRefunds': []}


def _pending_record(old_bean, old_w, position):
    """The stockSettlePending record written with the
    document update that overwrites the old bean and
    weight (HUNT-525; HUNT-533, polish round 77): the
    pre-settle position, tied to bean and actual grams,
    so a fault after this write leaves a retry that
    settles exactly what stands."""
    state = {'owedRefunds': list(
        (position or {}).get('owedRefunds') or [])}
    if position and position.get('bean'):
        state['positionBean'] = position['bean']
        state['positionGrams'] = position['grams']
        state['settledChargeGrams'] = position.get(
            'chargeGrams')
    else:
        state['positionBean'] = None
        state['positionGrams'] = 0.0
        state['settledChargeGrams'] = (
            position or {}).get('chargeGrams')
    return {'oldBean': old_bean, 'oldGrams': old_w,
            'oldActualGrams': (position or {}).get(
                'grams'),
            'state': state}


def _compensate_settle(legs):
    """Undo settle legs that landed when their record
    write faulted (HUNT-533, polish round 77): the
    pending record on the stored document still carries
    the pre-settle position, so reversing the legs
    makes that record truthful again and the advised
    retry settles exactly once. Returns True when every
    leg reversed."""
    return _compensate_settle_partial(legs)[0]


def _compensate_settle_partial(legs):
    """_compensate_settle with the reversed legs
    reported (HUNT-557, polish round 78), in the order
    they reversed, so a partial compensation can record
    the true standing position."""
    ok = True
    reversed_legs = []
    for leg in reversed(legs or []):
        if leg['kind'] == 'refund':
            moved = stock_deduct(leg['bean'],
                                 leg['grams'])
            if moved:
                reversed_legs.append(leg)
            else:
                ok = False
        else:
            if stock_refund(leg['bean'],
                            leg['grams']):
                reversed_legs.append(leg)
            else:
                ok = False
    return ok, reversed_legs


def _true_state_after_compensation(outcome,
                                   reversed_legs):
    """The standing stock position after a settle and
    a partial compensation (HUNT-557): start from the
    settle outcome state and undo each reversed leg.
    A reversed deduct clears the position it stood on;
    a reversed refund is a standing deduction again,
    the position when that is empty and an owed refund
    beside it when another bean's deduction also
    stands. The retry and delete paths settle exactly
    this, so no leg double-counts."""
    state = dict(outcome.get('state') or {})
    pos_bean = state.get('positionBean')
    pos_grams = state.get('positionGrams') or 0.0
    owed = [dict(x) for x in
            state.get('owedRefunds') or []]
    for leg in reversed_legs:
        if leg['kind'] == 'deduct':
            if pos_bean and _stock_key(pos_bean) == \
                    _stock_key(leg['bean']):
                pos_bean = None
                pos_grams = 0.0
            else:
                owed = [x for x in owed
                        if not (_stock_key(x['bean'])
                                == _stock_key(
                                    leg['bean'])
                                and abs(x['grams']
                                        - leg['grams'])
                                < 1e-9)]
        else:
            if not pos_bean:
                pos_bean = leg['bean']
                pos_grams = leg['grams']
            elif _stock_key(pos_bean) == \
                    _stock_key(leg['bean']):
                pos_grams += leg['grams']
            else:
                owed.append({'bean': leg['bean'],
                             'grams': leg['grams']})
    state['positionBean'] = pos_bean
    state['positionGrams'] = pos_grams
    state['owedRefunds'] = owed
    return state


_POSITION_UNSET = object()


def _stock_settle_edit(old_bean, old_w, new_doc,
                       pending_state=None,
                       position=_POSITION_UNSET):
    """Settle green bean stock for a saved batch edit
    or workspace re-save (HUNT-332, polish round 49;
    rewritten HUNT-533 to HUNT-535 and HUNT-543, polish
    round 77). The settle is position based: position
    is the deduction that actually stands (bean and
    ACTUAL grams, from _stock_position on the stored
    document before the caller mutated it), and the
    desired position is the new document's bean and
    charge weight. A bean change refunds the standing
    actual grams and deducts the new charge (capped at
    what the row holds); a same bean weight change
    settles only the charge delta against the standing
    position, so a floored deduction never refunds more
    than it took. Owed refunds from a faulted earlier
    settle pay first. Every leg that lands is recorded
    in the outcome state tied to its bean and grams, so
    a retry after a fault, even with the bean changed
    again before the retry, finishes exactly the legs
    that did not land and never repeats one that did.
    The caller persists the outcome: pending state on
    the document when a leg did not land, the corrected
    flag and stockDeductedGrams when it settled."""
    state_in = pending_state if isinstance(
        pending_state, dict) else {}
    if position is _POSITION_UNSET:
        # A caller that did not read the standing
        # position (legacy direct calls) settles from
        # the old bean and weight, but only for a
        # flagged document (HUNT-550, polish round 77
        # casualty rerun): inventing the old position
        # for an unflagged document defeated the
        # HUNT-363 flag gate below, so an edit settle
        # on a restored batch (flag cleared and grams
        # stripped by HUNT-457 and HUNT-540) refunded
        # grams restore never deducted. An unflagged
        # document has no standing position, the same
        # reading _stock_position gives it. Callers
        # that pass position=None mean it: no
        # deduction stands (HUNT-534, the refund
        # landed and the deduct faulted), and
        # inventing the old position here refunded
        # the old bean a second time on retry.
        if new_doc.get('stockDeducted'):
            position = {'bean': old_bean,
                        'grams': old_w or 0.0,
                        'chargeGrams': old_w,
                        'owedRefunds': list(
                            state_in.get('owedRefunds')
                            or [])}
        else:
            position = {'bean': None, 'grams': 0.0,
                        'chargeGrams': old_w,
                        'owedRefunds': list(
                            state_in.get('owedRefunds')
                            or [])}
    elif position is None:
        position = {'bean': None, 'grams': 0.0,
                    'chargeGrams': state_in.get(
                        'settledChargeGrams'),
                    'owedRefunds': list(
                        state_in.get('owedRefunds')
                        or [])}
    pos_bean = position.get('bean')
    pos_grams = position.get('grams') or 0.0
    settled_charge = position.get('chargeGrams')
    if settled_charge is None:
        settled_charge = old_w
    owed = [dict(x) for x in
            position.get('owedRefunds') or []]
    outcome = {'moved': False, 'pending': False,
               'note': '', 'state': {}, 'legs': []}
    notes = []
    try:
        if not new_doc.get('stockDeducted') \
                and not pos_bean and not owed:
            outcome['state'] = {
                'positionBean': None,
                'positionGrams': 0.0,
                'settledChargeGrams': settled_charge,
                'owedRefunds': []}
            return outcome
        new_bean = _text(new_doc.get('beanName'))
        new_w = _stock_grams(_dict_or(
            new_doc.get('metadata')).get(
                'ChargeWeightG')) or 0.0
        # Owed refunds first: grams a faulted settle
        # still owes beans the batch no longer names.
        still_owed = []
        for item in owed:
            if stock_refund(item['bean'],
                            item['grams']):
                outcome['moved'] = True
                outcome['legs'].append({
                    'kind': 'refund',
                    'bean': item['bean'],
                    'grams': item['grams']})
                notes.append(
                    ' Stock: refunded %s g to %s.'
                    % (_g_label(item['grams']),
                       item['bean']))
            else:
                still_owed.append(item)
                outcome['pending'] = True
                # HUNT-560 (polish round 78): the owed
                # retry was silent. The first failure
                # named the refund that did not land;
                # every later edit re-attempted it behind
                # a plain Saved note, so the pending
                # record was invisible until delete
                # dropped it. A still-owed refund says
                # so on every attempt.
                notes.append(
                    ' Stock: the refund to %s still '
                    'has not landed.' % item['bean'])
        owed = still_owed
        same_bean = pos_bean is not None and \
            _stock_key(pos_bean) == _stock_key(new_bean)
        if pos_bean and not same_bean:
            # Bean change (or no charge weight left):
            # refund the standing actual grams.
            if stock_refund(pos_bean, pos_grams):
                outcome['moved'] = True
                outcome['legs'].append({
                    'kind': 'refund', 'bean': pos_bean,
                    'grams': pos_grams})
                notes.append(
                    ' Stock: refunded %s g to %s.'
                    % (_g_label(pos_grams), pos_bean))
                pos_bean = None
                pos_grams = 0.0
            else:
                owed.append({'bean': pos_bean,
                             'grams': pos_grams})
                pos_bean = None
                pos_grams = 0.0
                outcome['pending'] = True
                notes.append(
                    ' Stock: the refund to %s did not '
                    'land.' % owed[-1]['bean'])
            same_bean = False
        if new_w <= 0:
            if pos_bean:
                # Same bean, charge weight cleared.
                if stock_refund(pos_bean, pos_grams):
                    outcome['moved'] = True
                    outcome['legs'].append({
                        'kind': 'refund',
                        'bean': pos_bean,
                        'grams': pos_grams})
                    notes.append(
                        ' Stock: refunded %s g to %s; '
                        'no charge weight, so nothing '
                        'was deducted.'
                        % (_g_label(pos_grams),
                           pos_bean))
                    pos_bean = None
                    pos_grams = 0.0
                else:
                    owed.append({'bean': pos_bean,
                                 'grams': pos_grams})
                    pos_bean = None
                    pos_grams = 0.0
                    outcome['pending'] = True
            settled_charge = new_w
        elif same_bean:
            delta = new_w - (settled_charge or 0.0)
            if delta > 0:
                actual = stock_deduct(new_bean, delta)
                if actual is None:
                    outcome['pending'] = True
                    notes.append(
                        ' Stock: the extra %s g could '
                        'not be deducted.'
                        % _g_label(delta))
                else:
                    if actual > 0:
                        outcome['moved'] = True
                        outcome['legs'].append({
                            'kind': 'deduct',
                            'bean': new_bean,
                            'grams': actual})
                        pos_grams += actual
                    settled_charge = new_w
                    if actual >= delta:
                        notes.append(
                            ' Stock: deducted %s g '
                            'more.' % _g_label(delta))
                    elif actual > 0:
                        notes.append(
                            ' Stock: deducted %s g more '
                            '(only %s g was in stock).'
                            % (_g_label(actual),
                               _g_label(actual)))
                    else:
                        notes.append(
                            ' Stock: no grams were left '
                            'to deduct the extra %s g.'
                            % _g_label(delta))
            elif delta < 0:
                # Refund capped at what actually stands.
                refund_g = min(-delta, pos_grams)
                if refund_g <= 0:
                    settled_charge = new_w
                elif stock_refund(new_bean, refund_g):
                    outcome['moved'] = True
                    outcome['legs'].append({
                        'kind': 'refund',
                        'bean': new_bean,
                        'grams': refund_g})
                    pos_grams -= refund_g
                    if pos_grams <= 0:
                        pos_bean = None
                        pos_grams = 0.0
                    settled_charge = new_w
                    notes.append(
                        ' Stock: refunded %s g.'
                        % _g_label(refund_g))
                else:
                    outcome['pending'] = True
                    notes.append(
                        ' Stock: the %s g refund did '
                        'not land.' % _g_label(refund_g))
            else:
                settled_charge = new_w
        else:
            # No standing position on the desired bean:
            # deduct the charge, capped at the row.
            row = None
            row_fault = False
            try:
                row = _stock_resolve(new_bean)
            except:
                row_fault = True
            if row_fault:
                outcome['pending'] = True
                notes.append(
                    ' Stock: the deduction for %s did '
                    'not land; save again to finish '
                    'the stock settle.' % new_bean)
            elif row is None:
                # HUNT-524: no deduction stands for the
                # new bean, so no deduction is recorded.
                if not notes:
                    notes.append(
                        ' Stock: no stock row for %s, '
                        'so nothing was deducted.'
                        % new_bean)
                else:
                    notes.append(
                        ' Stock: no stock row for %s, '
                        'so nothing was deducted.'
                        % new_bean)
                settled_charge = new_w
            else:
                actual = stock_deduct(new_bean, new_w)
                if actual is None:
                    outcome['pending'] = True
                    notes.append(
                        ' Stock: the deduction for %s '
                        'did not land; save again to '
                        'finish the stock settle.'
                        % new_bean)
                elif actual > 0:
                    outcome['moved'] = True
                    outcome['legs'].append({
                        'kind': 'deduct',
                        'bean': new_bean,
                        'grams': actual})
                    pos_bean = new_bean
                    pos_grams = actual
                    settled_charge = new_w
                    left = None
                    try:
                        row = _stock_resolve(new_bean)
                        if row is not None:
                            left = row['grams']
                    except:
                        left = None
                    if actual < new_w:
                        notes.append(
                            ' Stock: deducted %s g '
                            '(only %s g was in stock).'
                            % (_g_label(actual),
                               _g_label(actual)))
                    elif left is not None:
                        notes.append(
                            ' Stock: deducted %s g, '
                            '%s g left.'
                            % (_g_label(new_w),
                               _g_label(left)))
                    else:
                        notes.append(
                            ' Stock: deducted %s g.'
                            % _g_label(new_w))
                else:
                    settled_charge = new_w
                    notes.append(
                        ' Stock: the row for %s was '
                        'empty, so nothing was '
                        'deducted.' % new_bean)
        if owed:
            outcome['pending'] = True
    except:
        outcome['pending'] = True
    # The document records exactly what stands now.
    if pos_bean and pos_grams > 0:
        new_doc['stockDeducted'] = True
        new_doc['stockDeductedGrams'] = pos_grams
    elif owed or outcome['pending']:
        # A deduction or refund still stands somewhere;
        # the flag stays so delete and retry settle it.
        new_doc['stockDeducted'] = True
        if pos_grams > 0:
            new_doc['stockDeductedGrams'] = pos_grams
        else:
            new_doc.pop('stockDeductedGrams', None)
    else:
        new_doc['stockDeducted'] = False
        new_doc.pop('stockDeductedGrams', None)
    outcome['state'] = {
        'positionBean': pos_bean,
        'positionGrams': pos_grams,
        'settledChargeGrams': settled_charge,
        'owedRefunds': owed}
    outcome['note'] = ''.join(notes)
    return outcome


def _editor_carried(self):
    """The editor state THIS session opened with, recorded
    by editor_refresh on the BatchEdit view's custom props
    (HUNT-386, polish round 54): 'create', 'edit:<number>',
    or '' when this session's editor was never refreshed.
    The submits prefer it over the EditorCreateMode and
    SelectedBatchNumber tags, which are gateway state a
    second session can move under an open editor."""
    try:
        v = getattr(self.view.custom, 'editorCarried', '')
    except Exception:
        return ''
    return v if isinstance(v, basestring) else ''


def batch_edit_submit(self, event):
    """Slide over editor form submit for both modes.
    HUNT-528 (polish round 76): under the same lock as
    Save Batch, so an editor settle cannot race a
    workspace save settle on the same batch."""
    _SAVE_LOCK.acquire()
    try:
        _batch_edit_submit_locked(self, event)
    finally:
        _SAVE_LOCK.release()


def _batch_edit_submit_locked(self, event):
    # HUNT-386: the mode and the target come from this
    # session's carried editor state when it exists; the
    # tag reads remain only as the fallback for a submit
    # whose view never ran editor_refresh.
    carried = _editor_carried(self)
    if carried == 'create':
        _create_submit(self, event)
    elif carried.startswith('edit:'):
        # HUNT-538 (polish round 77): the carried state
        # is edit:<number>:<opened fingerprint> when
        # editor_refresh recorded one; the plain
        # edit:<number> shape (an older session) carries
        # no snapshot and submits as before.
        _parts = carried[5:].split(':')
        _update_submit(
            self, event, _staged_int(_parts[0]),
            _parts[1] if len(_parts) > 1 else None)
    else:
        create = system.tag.readBlocking([EDITOR_CREATE_TAG])[0].value
        if create:
            _create_submit(self, event)
        else:
            _update_submit(self, event)


def _bean_name_blank(event):
    """True when the editor payload carries a BeanName
    that reads blank (HUNT-369, polish round 53): the
    form marks Bean name required and shows its own
    'Please fill out this field.' message, but the
    submit still fired, _apply_form kept the stored
    name behind the scenes (and blanked the metadata
    member), and the save announced success next to the
    form's complaint. The submits refuse a carried
    blank name outright; a payload with no BeanName at
    all is untouched, the pre round 53 behavior."""
    if 'BeanName' not in event:
        return False
    v = event['BeanName']
    return not (isinstance(v, basestring) and v.strip())




def _derive_event_temps(doc, payload, batch_number):
    """Event temp derivation (HUNT-578, edges
    HUNT-597 polish round 82). A moved or newly added
    stamp whose temp is blank or still equals the
    stored temp (within the form one decimal
    precision, so an explicit 0.4 F edit wins)
    derives from the stored curve. No derivation
    across a sample gap over 120 seconds, a derived
    temp outside 0 to 700 F keeps the entered temp
    with a note instead of refusing the submit, a
    null time row or bool temp costs only its row,
    and a NaN or bool submitted temp reads as blank.
    Returns (payload, notes)."""
    labels = {'dryEnd': 'Dry End', 'fcStart': 'FC Start',
              'fcEnd': 'FC End', 'scStart': 'SC Start',
              'scEnd': 'SC End', 'drop': 'Drop'}
    events = _dict_or(doc.get('events'))
    out = dict(payload)
    notes = []
    pending = []
    for key in ('dryEnd', 'fcStart', 'fcEnd', 'scStart',
                'scEnd', 'drop'):
        tkey = 'Ev_%s_t' % key
        fkey = 'Ev_%s_tempF' % key
        if tkey not in payload or fkey not in payload:
            continue
        try:
            new_t = parse_mmss(payload.get(tkey))
        except Exception:
            continue
        if new_t is None:
            continue
        raw_temp = payload.get(fkey)
        submitted = None
        if raw_temp not in (None, '') \
                and not isinstance(raw_temp, bool):
            try:
                submitted = float(raw_temp)
            except Exception:
                submitted = None
            if submitted is not None and (
                    submitted != submitted
                    or submitted in (float('inf'),
                                     float('-inf'))):
                submitted = None
        stored = events.get(key)
        stored_t = stored.get('t') if isinstance(
            stored, dict) else None
        stored_temp = stored.get('tempF') if isinstance(
            stored, dict) else None
        added = not core._finite(stored_t) or isinstance(
            stored_t, bool)
        moved = added or int(round(float(stored_t))) \
            != int(new_t)
        if not moved:
            continue
        if submitted is not None:
            if core._finite(stored_temp) and not \
                    isinstance(stored_temp, bool) and \
                    abs(submitted
                        - float(stored_temp)) <= 0.051:
                pass  # untouched temp, derive
            elif added and False:
                pass
            else:
                continue  # explicit temp edit wins
        pending.append((key, int(new_t), submitted))
    if not pending:
        return (out, notes)
    points = []
    try:
        ds = _run(NQ_SERIES_SELECT,
                  {'batch_number': batch_number})
        for r in range(ds.rowCount):
            bt = ds.getValueAt(r, 'bean_temp_f')
            t = ds.getValueAt(r, 't_offset_sec')
            if bt is None or t is None \
                    or isinstance(bt, bool) \
                    or isinstance(t, bool) \
                    or not core._finite(bt) \
                    or not core._finite(t):
                continue
            points.append((float(t), float(bt)))
    except:
        points = []
    points.sort(key=lambda p: p[0])
    for key, new_t, submitted in pending:
        derived = None
        gap = False
        if points and points[0][0] <= new_t \
                <= points[-1][0]:
            for i in range(len(points) - 1):
                t0, v0 = points[i]
                t1, v1 = points[i + 1]
                if t0 <= new_t <= t1:
                    if new_t == t0:
                        derived = v0
                    elif new_t == t1:
                        derived = v1
                    elif t1 - t0 > 120:
                        gap = True
                    elif t1 > t0:
                        derived = v0 + (v1 - v0) * \
                            (new_t - t0) / (t1 - t0)
                    break
            if derived is None and not gap \
                    and len(points) == 1 \
                    and points[0][0] == new_t:
                derived = points[0][1]
        entered = ('%.0f' % submitted) \
            if submitted is not None else '--'
        if derived is None:
            notes.append(
                '%s temp kept as entered (%s F): no '
                'curve sample at %s.'
                % (labels[key], entered, _mmss(new_t)))
        elif derived < 0 or derived > 700:
            notes.append(
                '%s temp kept as entered (%s F): the '
                'curve sample at %s is outside the '
                'readable range.'
                % (labels[key], entered, _mmss(new_t)))
        else:
            derived = round(float(derived), 1)
            out['Ev_%s_tempF' % key] = derived
            notes.append(
                '%s temp set from the curve: %.0f F.'
                % (labels[key], derived))
    return (out, notes)



def _update_submit(self, event, carried_number=None,
                   opened_fingerprint=None):
    # HUNT-386 (polish round 54): the target is the batch
    # this session's editor opened on (carried_number,
    # from batch_edit_submit) when it carries one; the
    # SelectedBatchNumber tag is only the fallback. The
    # tag read alone let a second session's row click
    # retarget this save onto its batch.
    if carried_number is not None and carried_number > 0:
        batch_number = carried_number
    else:
        batch_number = int(system.tag.readBlocking(
            [SELECTED_TAG])[0].value or 0)
    batch = get_batch(batch_number)
    if batch is None:
        _set_edit_note(
            self, 'Batch %d no longer exists.' % batch_number,
            'error')
        return
    if opened_fingerprint:
        # HUNT-538: the form carries every field as it
        # read when the editor opened. If the stored
        # document changed underneath (a workspace
        # re-save after an early save, another editor),
        # submitting would replay the stale fields over
        # the newer record, stock settle included.
        # Refuse and make the reopen show the truth.
        _now_fp = core._doc_fingerprint(
            _dict_or(batch.get('document')))
        if _now_fp is not None \
                and _now_fp != opened_fingerprint:
            _set_edit_note(
                self,
                'Batch %d changed since you opened '
                'the editor, so nothing was saved. '
                'Close and reopen the editor to see '
                'the current batch.' % batch_number,
                'error')
            return
    if _bean_name_blank(event):
        # HUNT-369: refuse here, before _apply_form can
        # keep the old name silently; no save, no toast.
        _set_edit_note(
            self, 'Bean name is required. Batch %d was '
                  'not saved.' % batch_number, 'error')
        return
    # HUNT-332: capture the stored bean and charge
    # weight BEFORE _apply_form runs; it mutates the
    # document in place, so these are the deduction's
    # identity only while the document is untouched.
    _old_doc = _dict_or(batch.get('document'))
    _old_bean = _text(_old_doc.get('beanName')) \
        or _text(batch.get('beanName'))
    _old_w = _stock_grams(_dict_or(
        _old_doc.get('metadata')).get('ChargeWeightG'))
    # HUNT-525: a pending settle recorded by a faulted
    # update finishes from its own old bean and weight.
    _pending = _old_doc.get('stockSettlePending')
    _pending = _pending if isinstance(_pending, dict) \
        else None
    _pending_state = None
    if _pending is not None:
        _old_bean = _text(_pending.get('oldBean'))
        _old_w = _stock_grams(_pending.get('oldGrams'))
        _pending_state = _pending.get('state')
    # HUNT-533 to HUNT-535: the standing deduction
    # before _apply_form mutates the document.
    _position = _stock_position(_old_doc)
    # HUNT-578: derive event temps for time only
    # edits before the form and events apply; the
    # notes ride the saved note below.
    event, _derive_notes = _derive_event_temps(
        _old_doc, event, batch_number)
    doc = _apply_form(batch['document'], event)
    _target_drop_dropped = bool(
        doc.pop('_targetDropDropped', False))
    err = _apply_events(doc, event)
    if err:
        # Reject nonsense with a visible message; nothing is saved.
        _set_edit_note(self, err, 'error')
        return
    _recompute_loss(doc)
    # HUNT-155 (polish round 21): an event edit recomputed
    # phases, total and degree but left the stored
    # phaseAnalysis and auc describing the pre edit roast,
    # so the detail AUC tile, the JSON export and the .alog
    # computed block (fcs_ror reads phaseAnalysis) all
    # contradicted the edited events. Reload the stored
    # series the way stage_detail does and recompute both
    # from the edited document: phase_analysis is the one
    # implementation, and the AUC clips at the edited Drop
    # (the HUNT-112 rule) or runs to the total when Drop is
    # unstamped. A batch with no stored curve keeps its
    # stored values; there is nothing to recompute from.
    series_ds = _run(NQ_SERIES_SELECT,
                     {'batch_number': batch_number})
    series_pts = []
    for r in range(series_ds.rowCount):
        bt_v = series_ds.getValueAt(r, 'bean_temp_f')
        if bt_v is not None:
            series_pts.append((
                float(series_ds.getValueAt(r, 't_offset_sec')),
                float(bt_v)))
    if series_pts:
        doc['phaseAnalysis'] = phase_analysis(doc, series_pts)
        drop_ev = (doc.get('events') or {}).get('drop') or {}
        end_v = drop_ev.get('t')
        if end_v is None:
            end_v = doc.get('totalSec')
        # HUNT-361 (polish round 52): the recompute is
        # _doc_auc, the live definition from the edited
        # document's own aucDetail, events and turning
        # point (legacy curve_auc for documents with no
        # aucDetail), where this used to re-derive the
        # charge base curve_auc and reintroduce the
        # live-versus-saved split on every event edit.
        doc['auc'] = _doc_auc(series_pts, doc, end_v)
    # HUNT-116 (polish round 16): the Update query never
    # maintained the relational roast_end, so an edit that
    # moved Drop left the JSON export header (build_json_text
    # reads the relational columns) showing the pre edit end.
    # The document is the source of truth after _apply_events:
    # a present roastEnd wins, an explicit None (Drop cleared)
    # clears the column, and a document without the key keeps
    # the stored value.
    end_param = batch['roastEnd']
    if doc.get('roastEnd'):
        try:
            end_param = system.date.parse(
                doc['roastEnd'], "yyyy-MM-dd'T'HH:mm:ss")
        except:
            # HUNT-164 (polish round 22): bare except on
            # purpose (a Java ParseException escapes
            # except Exception in Jython); a malformed
            # stored roastEnd keeps the previously
            # stored end.
            pass
    elif 'roastEnd' in doc:
        end_param = None
    # HUNT-267 (polish round 40): the bean name and drop
    # temp reached the Update query raw. _apply_form syncs
    # doc['beanName'] from the stored metadata verbatim and
    # doc['dropTempF'] keeps its stored value whenever the
    # submit does not touch the Drop event, so a container
    # in either reached the query: a list dropTempF raised
    # ClassCastException out of the handler (no editNote,
    # nothing saved, the HUNT-36 shape on the one save path
    # that lacked the guard) and a list bean name saved as
    # its Python repr in the bean_name column the Log
    # displays. Both read through the module coercions
    # first (an unreadable drop temp reads as no drop
    # temp), and the Update is guarded the way
    # _create_submit's Insert is (HUNT-172), so a database
    # rejection surfaces as an editNote instead of escaping
    # the submit.
    _dtf = doc.get('dropTempF')
    _new_bean = _text(doc.get('beanName'))
    _new_w = _stock_grams(_dict_or(
        doc.get('metadata')).get('ChargeWeightG'))
    # HUNT-558 (polish round 78): the editor settle
    # required the deducted flag, so once a settle
    # cleared it (bean changed to an unstocked bean, or
    # charge weight cleared) a later editor change back
    # onto a stocked bean deducted nothing and delete
    # refunded nothing, while the workspace re-save of
    # the identical sequence deducted correctly. A
    # bean or weight change onto a charge weight
    # settles whether or not a deduction stands; the
    # settle itself records the flag truthfully (no
    # row, no flag).
    _bean_or_weight_changed = (
        _stock_key(_old_bean) != _stock_key(_new_bean)
        or (_old_w or 0.0) != (_new_w or 0.0))
    # HUNT-567 (polish round 78): a blank bean name
    # cannot carry a deduction, so with nothing
    # standing the HUNT-558 clause must not settle
    # onto it (the note named an empty bean). A
    # standing position still settles, refunding.
    _settle_needed = (
        _pending is not None
        or (bool(doc.get('stockDeducted'))
            and _bean_or_weight_changed)
        or (_bean_or_weight_changed
            and (_new_w or 0.0) > 0
            and bool(_stock_key(_new_bean))))
    if _settle_needed and not doc.get('stockDeducted'):
        # Let the settle run its deduct path; its
        # outcome rewrites the flag from what stands.
        doc['stockDeducted'] = True
    if _settle_needed:
        # HUNT-525 and HUNT-533: record the pending
        # settle in the same update that overwrites the
        # old bean and weight, carrying the pre-settle
        # position, the _update_saved_batch rule.
        doc['stockSettlePending'] = _pending_record(
            _old_bean, _old_w, _position)
        if _position and _position.get('grams'):
            doc['stockDeductedGrams'] = _position['grams']
    try:
        _rows = _run(NQ_UPDATE, {
            'batch_number': batch_number,
            'bean_name': _text(doc.get('beanName')),
            'drop_temp_f': float(_dtf)
                if core._finite(_dtf) else None,
            'roast_end': end_param,
            'data': system.util.jsonEncode(doc)})
        if isinstance(_rows, (int, long)) and _rows == 0:
            # HUNT-536: deleted under the submit; settle
            # nothing against a vanished batch.
            _set_edit_note(
                self,
                'Batch %d no longer exists.' % batch_number,
                'error')
            return
    except:
        # Bare except on purpose (the HUNT-172 pattern): a
        # database rejection surfaces in Jython as a Java
        # exception that except Exception does not catch.
        _set_edit_note(
            self, 'Save failed for batch %d.' % batch_number,
            'error')
        return
    # HUNT-332 (polish round 49): settle the stock
    # deduction against the edited bean and charge
    # weight now that the update has landed.
    # HUNT-524 and HUNT-525 (polish round 76): the
    # settle outcome persists back onto the document
    # (the corrected stockDeducted flag when the new
    # bean has no stock row, or the pending record
    # when a leg did not land), and the note names
    # the stock outcome instead of a bare Saved.
    _stock_note = ''
    if _settle_needed:
        _outcome = _stock_settle_edit(
            _old_bean, _old_w, doc, _pending_state,
            position=_position)
        _stock_note = _outcome.get('note') or ''
        if _outcome.get('pending'):
            doc['stockSettlePending'] = {
                'oldBean': _old_bean,
                'oldGrams': _old_w,
                'oldActualGrams': (_position or {}).get(
                    'grams'),
                'state': _outcome.get('state') or {}}
        else:
            doc.pop('stockSettlePending', None)
        try:
            _rows = _run(NQ_UPDATE, {
                'batch_number': batch_number,
                'bean_name': _text(doc.get('beanName')),
                'drop_temp_f': float(_dtf)
                    if core._finite(_dtf) else None,
                'roast_end': end_param,
                'data': system.util.jsonEncode(doc)})
            if isinstance(_rows, (int, long)) \
                    and _rows == 0:
                raise ValueError('batch vanished')
        except:
            # HUNT-533: reverse the landed legs so the
            # pending record from the first update is
            # truthful again; the retry settles once.
            _comp_ok, _reversed = \
                _compensate_settle_partial(
                    _outcome.get('legs'))
            if _comp_ok:
                _stock_note = (
                    ' Stock: the settle record could '
                    'not be saved, so the stock move '
                    'was reversed; save again to '
                    'finish it.')
            else:
                # HUNT-557: record the true standing
                # position, the _update_saved_batch rule.
                doc['stockDeducted'] = True
                doc['stockSettlePending'] = {
                    'oldBean': _old_bean,
                    'oldGrams': _old_w,
                    'oldActualGrams': (
                        _position or {}).get('grams'),
                    'state':
                        _true_state_after_compensation(
                            _outcome, _reversed)}
                try:
                    _rows = _run(NQ_UPDATE, {
                        'batch_number': batch_number,
                        'bean_name': _text(
                            doc.get('beanName')),
                        'drop_temp_f': float(_dtf)
                            if core._finite(_dtf)
                            else None,
                        'roast_end': end_param,
                        'data': system.util.jsonEncode(
                            doc)})
                    if isinstance(_rows, (int, long)) \
                            and _rows == 0:
                        raise ValueError(
                            'batch vanished')
                    _stock_note = (
                        ' Stock: the settle record '
                        'could not be saved and the '
                        'stock move could not be fully '
                        'reversed, so the standing '
                        'position was recorded; save '
                        'again to finish it.')
                except:
                    _stock_note += (
                        ' The stock settle record could '
                        'not be saved and the stock move '
                        'could not be reversed; check '
                        'the stock card before saving '
                        'again.')
    # HUNT-538: this session's editor now stands on the
    # document it just saved; refresh the opened
    # snapshot so a second submit from the same open
    # editor is not refused as stale against itself.
    try:
        _saved = get_batch(batch_number)
        if _saved is not None:
            _fp = core._doc_fingerprint(
                _dict_or(_saved.get('document')))
            if _fp:
                self.view.custom.editorCarried = (
                    'edit:%d:%s' % (batch_number, _fp))
    except:
        pass
    _extra_notes = list(_derive_notes)
    if _target_drop_dropped:
        # HUNT-580: name the dropped field.
        _extra_notes.append(
            'Target drop temp kept its previous value: '
            'it does not fit the stored target plan '
            '(50 to 500 F).')
    _set_edit_note(
        self,
        'Saved batch %d.' % batch_number + _stock_note
        + ((' ' + ' '.join(_extra_notes))
           if _extra_notes else ''),
        'ok')
    core.show_toast(
        self,
        'Batch %d saved' % batch_number
        + (('. ' + ' '.join(_extra_notes))
           if _extra_notes else ''), 'success')
    stage_detail(batch_number)
    # HUNT-387 (polish round 54): the refresh goes to
    # every session, not just this one. The sends used to
    # be session scoped, so a second session's Log kept
    # listing a batch this session deleted (and never
    # learned about one it created) until it navigated:
    # the tables' query bindings do not poll, this message
    # is their only refresh. The handlers only re-run
    # bindings and counts, so receiving one is harmless in
    # a session that did not cause it.
    _broadcast_refresh(detail=True)



def _create_submit(self, event):
    # HUNT-172 (polish round 23): the number was read
    # as int(float(...)) behind only a not-number
    # guard, so a negative number created a real batch
    # (-9933 sorted before everything and the next
    # number arithmetic never accounted for it), a
    # fractional one silently truncated (9934.9 created
    # 9934, not the number typed), and an out of
    # INTEGER range number escaped the submit as a
    # bare Java exception with no editNote at all, the
    # HUNT-36 shape. Validate the typed value itself:
    # whole, positive, in range, each refusal a visible
    # note; the insert below is guarded the same way.
    try:
        _fnum = float(event['BatchNumber'])
    except Exception:
        _fnum = 0.0
    if _fnum != _fnum or _fnum in (float('inf'),
                                   float('-inf')):
        _fnum = 0.0
    if not _fnum:
        _set_edit_note(self, 'Enter a batch number to create.', 'error')
        return
    if _fnum != int(_fnum):
        _set_edit_note(self, 'Batch number must be a whole number.', 'error')
        return
    number = int(_fnum)
    if number < 0:
        _set_edit_note(self, 'Batch number must be positive.', 'error')
        return
    if number > 2147483647:
        _set_edit_note(self, 'Batch number is too large.', 'error')
        return
    if get_batch(number) is not None:
        _set_edit_note(self, 'Batch %d already exists.' % number, 'error')
        return
    # HUNT-479 (polish round 68): the workspace roast's
    # claimed number is taken too, the HUNT-453 rule
    # restore already applies. Creating a past batch
    # under the live or finished unsaved workspace
    # number put a different roast in the log under
    # it, so the HUNT-472 guard read the workspace as
    # saved, Save refused as a duplicate, and the
    # next starter wiped the real roast with no word.
    _ws = core.read_members(['State', 'BatchNumber'])
    if _ws['State'] != 'Idle' and int(
            _ws['BatchNumber'] or 0) == number:
        _set_edit_note(
            self,
            'Batch %d is the roast in the workspace. '
            'Pick another number.' % number, 'error')
        return
    if _bean_name_blank(event):
        # HUNT-369: the create form requires a bean name
        # too; a blank one created a nameless batch behind
        # a success toast.
        _set_edit_note(
            self, 'Bean name is required. The batch was '
                  'not created.', 'error')
        return
    doc = {'batchNumber': number, 'beanName': '', 'roastDegree': '',
           'totalSec': 0, 'phases': {}, 'events': {}, 'metadata': {},
           'manualEntry': True}
    doc = _apply_form(doc, event)
    _create_drop_dropped = bool(
        doc.pop('_targetDropDropped', False))
    # HUNT-116 (polish round 16): a created batch carried no
    # roastStart at all, so _apply_events could not derive the
    # event timestamps or roastEnd from the typed times, and
    # the insert below stamped roast_start = roast_end = the
    # creation instant next to a typed totalSec. Seed the
    # start as the creation moment BEFORE the events are
    # applied; the insert then carries the derived end.
    now = system.date.now()
    doc['roastStart'] = _iso(now)
    # HUNT-80: the create path never applied the event fields
    # the form invites the user to type, so a manually created
    # batch with typed event times saved with no events, no
    # total time, no phases and drop_temp_f 0.0. The update
    # path applies them through _apply_events; create does the
    # same, and the insert carries the edited drop temp. With
    # no events typed nothing changes: _apply_events leaves
    # the phases empty and the total at 0.
    err = _apply_events(doc, event)
    if err:
        _set_edit_note(self, err, 'error')
        return
    _recompute_loss(doc)
    end_param = now
    if doc.get('roastEnd'):
        try:
            end_param = system.date.parse(
                doc['roastEnd'], "yyyy-MM-dd'T'HH:mm:ss")
        except:
            # HUNT-164 (polish round 22): bare except on
            # purpose (a Java ParseException escapes
            # except Exception in Jython); a malformed
            # derived roastEnd falls back to the
            # creation moment.
            end_param = now
    # HUNT-172: bare except on purpose (the HUNT-36
    # pattern): a database rejection surfaces in
    # Jython as a Java exception that except Exception
    # does not catch, and it used to escape the submit
    # with no note shown at all.
    try:
        _run(NQ_INSERT, {
            'batch_number': number, 'roast_start': now,
            'roast_end': end_param,
            'bean_name': doc.get('beanName') or '',
            'drop_temp_f': doc.get('dropTempF') or 0.0,
            'data': system.util.jsonEncode(doc)})
    except:
        _set_edit_note(self, 'Batch %d could not be created.' % number, 'error')
        return
    _set_edit_note(
        self,
        'Created batch %d.' % number
        + (' Target drop temp kept its previous '
           'value: it does not fit the stored target '
           'plan (50 to 500 F).'
           if _create_drop_dropped else ''), 'ok')
    core.show_toast(self, 'Batch %d created' % number, 'success')
    # HUNT-387: every session refreshes, see _update_submit.
    _broadcast_refresh()


# ---------------------------------------------------------------- Batches page

def select_row(self, event):
    """Batches table row click: remember the selection in view
    custom props (the action buttons act on it) and in the
    SelectedBatchNumber tag (detail view, slide over editor and
    ghost actions read it from any page)."""
    # HUNT-304 (polish round 45): the same defensive
    # read as schedule_select_row; a click with no value
    # raised out of this handler, and a fractional or
    # junk batch number staged a safe 0 behind a label
    # that still claimed the selection.
    row = getattr(event, 'value', None)
    raw = None
    bean = ''
    try:
        if row is not None:
            raw = row.get('batch_number')
            bean = row.get('bean_name') or ''
    except Exception:
        raw = None
        bean = ''
    # HUNT-297 (polish round 45): the staged selection
    # and the tag write go through _staged_int, so a
    # fractional value arriving in the row data reads
    # as no selection instead of truncating onto the
    # batch below it. Integer rows stage exactly as
    # before.
    number = _staged_int(raw)
    # HUNT-389 (polish round 54): a row this session's
    # table rendered before another session deleted the
    # batch stages a selection for a batch that is gone,
    # and the label below cheerfully offered Edit, Delete
    # and Ghost on it. A click on a batch that no longer
    # exists stages nothing, says so, and refreshes this
    # session's tables so the row goes away. The shared
    # selection tag is left alone: it may already carry
    # the other session's newer selection.
    if number > 0 and get_batch(number) is None:
        self.view.custom.selBatchNumber = 0
        self.view.custom.selLabel = ''
        self.view.custom.selNote = (
            'Batch %d no longer exists.' % number)
        self.view.custom.confirmDelete = False
        refresh_table(self)
        return
    self.view.custom.selBatchNumber = number
    if number > 0:
        self.view.custom.selLabel = (
            'Batch %s - %s' % (number, bean))
        self.view.custom.selNote = (
            'Selected batch %s (%s). Edit it, delete '
            'it, or view it as a background.'
            % (number, bean))
    else:
        self.view.custom.selLabel = ''
        self.view.custom.selNote = (
            'Tap a row in the table to select a batch.')
    self.view.custom.confirmDelete = False
    system.tag.writeBlocking([SELECTED_TAG], [number])



def _filter_fold(v):
    """The Log filter's fold, applied to the typed text and
    to the names it searches: trim, lower, and the sharp s
    fold from _stock_key, so a bean finds itself however it
    was typed. Only the fold is shared with _stock_key;
    the match here is a substring match, not the stock
    key's equality. HUNT-460: the _nfc fold joins too,
    so an NFD-typed filter finds the NFC-stored name."""
    if not isinstance(v, basestring):
        return ''
    key = _nfc(v.strip()).lower()
    try:
        key = key.replace(u'\u00df', u'ss')
    except Exception:
        pass
    return _nfc(key)


def filter_batches_dataset(self, ds):
    """Script transform on the three batch tables'
    SelectAll bindings (HUNT-422, polish round 59): narrow
    the loaded rows to the ones the panel's filter text
    names, by bean name substring or batch number
    substring. The Log had no search at all: at a few
    hundred batches, finding one meant sorting and paging
    (a 300 batch library took four pager clicks without
    reaching a named batch, and 57 rows shared one bean
    name). The query stays the plain SelectAll (1.52 ms
    at 307 batches, round 58); the filter runs on the
    already loaded dataset, per session, because the
    filter text is a view custom prop, not a tag: two
    sessions filter independently. Non matching rows are
    deleted from the binding's own dataset copy, highest
    index first, so column types are the query's own.
    The shown count lands on view.custom.batchesShown for
    the no-match label; the unfiltered total stays on
    batchesCount (refresh_table), which the empty library
    labels read. A transform must not raise: any failure
    returns the dataset untouched."""
    try:
        needle = _filter_fold(self.view.custom.filterText)
    except Exception:
        needle = ''
    if ds is None:
        return ds
    try:
        total = ds.getRowCount()
    except Exception:
        return ds
    out = ds
    shown = total
    if needle:
        try:
            drop = []
            for r in range(total):
                bean = _filter_fold(ds.getValueAt(
                    r, 'bean_name'))
                num = ds.getValueAt(r, 'batch_number')
                if needle in bean \
                        or needle in _filter_fold(
                            '' if num is None else str(num)):
                    continue
                drop.append(r)
            for r in reversed(drop):
                out = system.dataset.deleteRow(out, r)
            shown = out.getRowCount()
        except:
            # HUNT-431 (polish round 61): bare except; a
            # dataset op can surface a Java throwable
            # (HUNT-36), and a binding transform must not
            # raise, so the unfiltered dataset is the
            # fallback for every failure shape.
            out = ds
            shown = total
    try:
        if self.view.custom.batchesShown != shown:
            self.view.custom.batchesShown = shown
    except Exception:
        pass
    return out


def filter_text_changed(self, text):
    """The Log filter field's change script (HUNT-422):
    record the typed text on the view and re-run the
    tables' bindings so the filter transform narrows the
    rows. The text lives in a view custom prop, never a
    tag: filtering is one session's business, and two
    sessions filter independently (the round 54 rule for
    session state)."""
    try:
        self.view.custom.filterText = text or ''
    except Exception:
        pass
    try:
        # HUNT-429 (polish round 60): the text also lands
        # on a session custom prop, the chartDark pattern,
        # so it survives the page navigation a view prop
        # cannot: the Log to BatchDetail to Back to Log
        # round trip rebuilt the view and dropped the
        # search. compare_startup restores it from here.
        # A session prop is still per session, so the
        # round 59 rule stands.
        self.session.custom.logFilter = text or ''
    except:
        pass
    refresh_table(self)
    _drop_hidden_selection(self)


def _drop_hidden_selection(self):
    """HUNT-430 (polish round 60): when the filter hides
    the batch this panel has selected, clear the staged
    selection. The panel's action buttons act on the
    staged number (_staged_number), and the round 59
    filter left a hidden batch fully actionable: Details
    opened it and Delete deleted it, a row the user
    could not see next to a table showing other batches.
    The shared selection tag is left alone (the HUNT-389
    rule: it may carry another session's selection); the
    panel's own staging is what its buttons act on. A
    filter keystroke never raises: any failure keeps the
    selection as it was."""
    try:
        number = _staged_int(
            self.view.custom.selBatchNumber)
        if number <= 0:
            return
        batch = get_batch(number)
        if batch is None:
            # HUNT-432 (polish round 61): a selection
            # whose batch no longer exists clears too,
            # filter or no filter. The round 60 shape
            # returned here, so a batch deleted in
            # another session stayed selected behind a
            # non matching filter, and Confirm Delete
            # then announced a delete that deleted
            # nothing (the D6 half of this fix is in
            # confirm_delete, which now checks the
            # delete's own count).
            self.view.custom.selBatchNumber = 0
            self.view.custom.selLabel = ''
            self.view.custom.selNote = (
                'Batch %d no longer exists, so the '
                'selection was cleared.' % number)
            self.view.custom.confirmDelete = False
            return
        needle = _filter_fold(self.view.custom.filterText)
        if not needle:
            return
        if needle in _filter_fold(batch.get('beanName')) \
                or needle in _filter_fold(str(number)):
            return
        self.view.custom.selBatchNumber = 0
        self.view.custom.selLabel = ''
        self.view.custom.selNote = (
            'The filter hides batch %d, so the selection '
            'was cleared.' % number)
        self.view.custom.confirmDelete = False
    except:
        pass


def refresh_table(self):
    """Re-run the tables' SelectAll bindings. Called by the panel's
    refresh message handler (self is the panel root) and by panel
    actions such as confirm_delete (self is a component in the
    panel); resolve the panel either way. Note: self.view.root is
    not a valid path in this scripting model.

    HUNT-334 (polish round 49): the panel carries THREE batch
    tables (the desktop BatchTable and, inside
    BatchTablePhoneWrap, BatchTablePhone and
    BatchTableFullPhone, swapped by width), and this refreshed
    only the desktop one, so on a phone the visible table kept
    a deleted batch as a live, selectable, editable row long
    after the delete landed (the note said deleted, the
    database agreed, the phone table disagreed). Every table
    present is refreshed now."""
    root = self
    if root.getChild('BatchTable') is None:
        # getChild returns None (does not raise) when the child is
        # not under this component; resolve from the view root.
        root = self.view.getChild('BatchesPanelRoot')
    if root is None:
        return
    tables = [root.getChild('BatchTable')]
    wrap = root.getChild('BatchTablePhoneWrap')
    if wrap is not None:
        tables.append(wrap.getChild('BatchTablePhone'))
        tables.append(wrap.getChild('BatchTableFullPhone'))
    for table in tables:
        if table is not None:
            table.refreshBinding('props.data')
    # HUNT-377 (polish round 53): the batch tables'
    # empty state labels bind on this count; a failed
    # count leaves the last known value in place.
    try:
        self.view.custom.batchesCount = \
            _run(NQ_SELECT_ALL).getRowCount()
    except:
        # HUNT-431 (polish round 61): bare except, the
        # HUNT-36 rule round 60 applied to the round 59
        # guards: a faulted SelectAll throws a Java
        # throwable, which except Exception does not
        # catch, so the count guard escaped bare out of
        # the refresh message handler, confirm_delete
        # and filter_text_changed instead of leaving the
        # last known count in place.
        pass


def open_editor(self, create=False):
    """Open the slide over batch editor (right dock 'batchEditor',
    configured on the Log pages). The editor view reads its target
    from the SelectedBatchNumber and EditorCreateMode tags, so any
    page can open it for the staged batch."""
    if create:
        system.tag.writeBlocking([EDITOR_CREATE_TAG], [True])
    else:
        number = int(system.tag.readBlocking(
            [SELECTED_TAG])[0].value or 0)
        if number <= 0:
            return
        # HUNT-325 (polish round 49): a stale selection
        # (the batch deleted in another session) opened
        # the editor on a blank form with no explanation,
        # because the form fill reads a missing batch as
        # empty. Refuse the open the way _update_submit
        # refuses the save.
        # HUNT-431 (polish round 61): the lookup itself
        # is guarded bare; a faulted query throws a Java
        # throwable (HUNT-36) and killed the Edit button
        # with no word at all, where a plain miss refuses
        # out loud below.
        try:
            batch = get_batch(number)
        except:
            core.show_toast(
                self,
                'The database did not answer. Try again.',
                'error')
            return
        if batch is None:
            core.show_toast(
                self, 'Batch %d no longer exists.' % number,
                'error')
            return
        system.tag.writeBlocking([EDITOR_CREATE_TAG], [False])
    system.perspective.openDock('batchEditor')
    system.perspective.sendMessage('roastery-editor-open', {},
                                   scope='session')


def editor_refresh(self):
    """Refill the slide over editor for the staged batch. Runs
    from the editor view onStartup and from its
    'roastery-editor-open' message handler: a docked view loads
    once per page, so onStartup alone goes stale after the first
    open. The title is set here in the library because an
    expression binding cannot concatenate the batch number onto
    text in this build (it evaluated to null with bad quality)."""
    create = bool(system.tag.readBlocking([EDITOR_CREATE_TAG])[0].value)
    number = int(system.tag.readBlocking([SELECTED_TAG])[0].value or 0)
    self.view.custom.editorTitle = ('New Batch' if create else
                                    'Edit Batch %d' % number)
    # HUNT-386 (polish round 54): carry the mode and the
    # target in THIS session's view props. The submits act
    # on the carried values, never on the tags above: the
    # tags are gateway state, and a second session moving
    # its own selection (or opening its own editor) while
    # this editor sits open used to retarget this editor's
    # save onto the other session's batch, or flip its
    # mode, with a success note naming the wrong batch.
    try:
        if create:
            self.view.custom.editorCarried = 'create'
        else:
            # HUNT-538: carry the opened document's
            # fingerprint beside the number, so the
            # submit can refuse a stale full-form replay
            # over a batch changed underneath.
            _fp = None
            try:
                _batch = get_batch(number)
                if _batch is not None:
                    _fp = core._doc_fingerprint(
                        _dict_or(_batch.get('document')))
            except:
                _fp = None
            self.view.custom.editorCarried = (
                'edit:%d:%s' % (number, _fp) if _fp
                else 'edit:%d' % number)
    except Exception:
        pass
    self.view.custom.editNote = ''
    # HUNT-338: a reopened editor starts from a neutral
    # note kind, never the last submit's color.
    try:
        self.view.custom.editNoteKind = ''
    except Exception:
        pass
    # HUNT-340 (polish round 49): the create form disables
    # its Save button until the required fields validate,
    # and the only cue used to be the red asterisk on the
    # bean name, so an empty create read as a dead button
    # with no explanation. The requirement is stated up
    # front, in the neutral note kind.
    if create:
        self.view.custom.editNote = (
            'A batch number and a bean name are required '
            'to create the batch.')
    root = self.getChild('BatchEditRoot')
    if root is None:
        root = self.view.getChild('BatchEditRoot')
    root.getChild('BatchForm').props.data = edit_form_data_for(self)



def arm_delete(self):
    # HUNT-281 (polish round 43): the staged selection
    # reads through _staged_number; the raw int() here
    # crashed the button on a junk staged value.
    number = _staged_number(self)
    if number <= 0:
        return
    self.view.custom.confirmDelete = True
    self.view.custom.selNote = ('Delete batch %d, its curve and its '
                                'press log? Press Confirm Delete to '
                                'proceed.' % number)


def cancel_delete(self):
    self.view.custom.confirmDelete = False
    self.view.custom.selNote = 'Delete cancelled.'


def confirm_delete(self):
    # HUNT-281: staged read, see arm_delete.
    number = _staged_number(self)
    if number <= 0:
        return
    # HUNT-431 (polish round 61): the delete is guarded
    # bare; a faulted query throws a Java throwable
    # (HUNT-36) and escaped this handler, leaving the
    # confirm banner armed with no note. A fault keeps
    # the banner armed so the press can be retried;
    # the events first ordering inside delete_batch
    # makes the retry safe.
    try:
        deleted = delete_batch(number)
    except:
        self.view.custom.selNote = (
            'Could not delete batch %d. The database '
            'did not answer; nothing was deleted.'
            % number)
        return
    self.view.custom.confirmDelete = False
    self.view.custom.selBatchNumber = 0
    self.view.custom.selLabel = ''
    # HUNT-432 (polish round 61): the note tells the
    # truth about the count. A batch another session
    # already deleted deleted 0 rows here, and the old
    # note announced 'Deleted batch N.' for it anyway;
    # the sibling surfaces refuse the same case out
    # loud (Details HUNT-389, Edit HUNT-325).
    if deleted:
        self.view.custom.selNote = 'Deleted batch %d.' % number
    else:
        self.view.custom.selNote = (
            'Batch %d no longer exists.' % number)
    # HUNT-325 (polish round 49): the delete cleared only
    # this view's staged props, and every app level staging
    # for the batch survived it: the SelectedBatchNumber
    # tag still named the deleted batch, DetailDocJson and
    # DetailDS still staged it (BatchDetail opened titling
    # the deleted batch, and its export buttons then
    # raised 'Batch N is not in the log.' out of their
    # handlers), and a ghost staged from it still drew the
    # deleted curve (HUNT-333: a later batch reusing the
    # number opened with the dead roast as its
    # background). A delete now unstages the batch
    # everywhere it was staged.
    try:
        selected = system.tag.readBlocking(
            [SELECTED_TAG])[0].value
    except Exception:
        selected = None
    if selected == number:
        system.tag.writeBlocking([SELECTED_TAG], [0])
    staged_for_deleted = (selected == number)
    if not staged_for_deleted:
        try:
            raw = system.tag.readBlocking([DETAIL_JSON])[0].value
            if raw:
                staged_doc = system.util.jsonDecode(raw)
                staged_for_deleted = isinstance(
                    staged_doc, dict) and _scalar_or(
                        staged_doc.get('batchNumber')) == number
        except:
            # Bare except on purpose: a malformed staged
            # document cannot name the deleted batch, and
            # the detail startup already reads it
            # defensively (HUNT-203).
            staged_for_deleted = False
    if staged_for_deleted:
        system.tag.writeBlocking(
            [DETAIL_JSON, DETAIL_DS, DETAIL_MARKS],
            ['', system.dataset.toDataSet(
                ['t_stamp', 't_label', 't_sec', 'bt', 'ror'],
                []),
             core.marks_dataset([])])
        try:
            system.tag.writeBlocking(
                [core.DETAIL_ANALYZER + '/Sec'], [-1])
        except Exception:
            pass
    try:
        bg_label = system.tag.readBlocking(
            [BACKGROUND_LABEL])[0].value or ''
    except Exception:
        bg_label = ''
    if bg_label == 'Batch %d' % number \
            or bg_label.startswith('Batch %d - ' % number):
        core.clear_background()
    # HUNT-434 (polish round 61): a deleted Roast Again
    # source takes its outcome line with it, the
    # HUNT-325 unstage rule applied to the round 61
    # staging: the MetaCard row names a batch that is
    # no longer in the log otherwise.
    try:
        ra_source = system.tag.readBlocking(
            [core.ROAST_AGAIN_SOURCE_TAG])[0].value
    except Exception:
        ra_source = None
    if ra_source == number:
        core.clear_roast_again_outcome()
    # Refresh through the panel's message handler (self is the
    # panel root there), the same path the edit popup saves use.
    # HUNT-387 (polish round 54): every session refreshes,
    # see _update_submit. HUNT-388: the detail refresh goes
    # too; a delete that only refreshed the tables left an
    # open BatchDetail in another session rendering the
    # deleted batch in full, its buttons live, because that
    # view re-reads its staging only on this message.
    _broadcast_refresh(detail=True)


def set_background(self):
    """Use as Ghost: read the selected batch's curve from the
    batch_series table (Series/SelectByBatch) and stage it as the
    Roast page background overlay, then navigate to the console.
    roastery.core.build_overlays recomputes the ghost RoR from the
    staged temps with the current RoR parameters."""
    # HUNT-281 (polish round 43): the batch resolves
    # through _selected_batch_number. The raw int() here
    # raised on a junk staged selBatchNumber, and in
    # Roast Again (which calls this in its ghost step,
    # after the reset and the template copies) the throw
    # left the workspace templated, the stale ghost
    # staged and no toast; the guarded resolver falls
    # back to the selection tag, the batch roast_again
    # itself resolved.
    batch_number = _selected_batch_number(self)
    if batch_number <= 0:
        return
    # HUNT-326 (polish round 49): a stale selection for a
    # deleted batch staged an EMPTY ghost (label 'Batch N',
    # curve '[]', drop -1) and navigated to the Roast page
    # as if a background had loaded, because the only
    # check was positive. Refuse the way Roast Again does
    # (its own existence check below is the pattern).
    if get_batch(batch_number) is None:
        core.show_toast(
            self, 'Batch %d no longer exists.' % batch_number,
            'error')
        return
    ds = _run(NQ_SERIES_SELECT, {'batch_number': batch_number})
    pairs = []
    levels = []
    for r in range(ds.rowCount):
        pairs.append([ds.getValueAt(r, 't_offset_sec'),
                      ds.getValueAt(r, 'bean_temp_f')])
        levels.append((ds.getValueAt(r, 't_offset_sec'),
                       ds.getValueAt(r, 'fan_level'),
                       ds.getValueAt(r, 'heat_level')))
    batch = get_batch(batch_number)
    label = 'Batch %d' % batch_number
    if batch is not None and batch['beanName']:
        label += ' - ' + batch['beanName']
    drop_sec = -1.0
    if batch is not None:
        _events = _dict_or(batch['document'].get('events'))
        ev = _events.get('drop')
        # HUNT-200 (polish round 27): the drop time
        # converted with unguarded float(), so a stored
        # document carrying a string event time (the
        # HUNT-197 family) raised here and the Use as
        # Ghost button died before staging anything. An
        # unreadable time reads as unstamped, the
        # stage_bg_phases contract for missing events.
        # HUNT-252 (polish round 37): the totalSec
        # fallback HUNT-200 guarded is GONE. For a batch
        # with no stamped drop, totalSec is the last
        # sample time, so the fallback fabricated a
        # ghost Drop playback event at the final sample
        # and a phantom BackgroundDropSec the detail
        # similarity alignment then trusted. No stamped
        # drop means no ghost drop (-1), the same answer
        # stage_bg_phases gives for the same document.
        if isinstance(ev, dict) and core._finite(ev.get('t')):
            drop_sec = float(ev['t'])
    # Playback events for Tier 2 item 11 ride along with the
    # ghost: the Fan and Heat changes in its own series plus
    # its drop time, derived by roastery.core.
    events = core.build_background_events(levels, drop_sec)
    # Phase boundaries for Tier 3 item 16 stage with the ghost
    # too, from its stamped document events (session level
    # staging tags; the saved Settings targets stay untouched).
    if batch is not None:
        core.stage_bg_phases(
            _event_t(_events, 'dryEnd'),
            _event_t(_events, 'fcStart'),
            _event_t(_events, 'drop'))
    system.tag.writeBlocking(
        [core.BACKGROUND_JSON, BACKGROUND_LABEL,
         core.BACKGROUND_DROP_TAG, core.BACKGROUND_EVENTS_TAG],
        [system.util.jsonEncode(pairs), label, drop_sec,
         system.util.jsonEncode(events)])
    core.build_overlays()
    system.perspective.navigate(page='/')



# ---------------------------------------------------------------- compare
# Multi curve comparison on the Log page (Tier 1 item 2): up to
# three saved batches overlaid on one canvas chart, BT solid and
# RoR dashed per batch. RoR is recomputed from each batch's
# stored temps with the current parameters, the same offline
# path stage_detail uses, so compared curves can never disagree
# with the detail view.

COMPARE_COLS = ['t_stamp', 't_label', 't_sec', 'btA', 'rorA',
                'btB', 'rorB', 'btC', 'rorC']
COMPARE_SLOTS = ('A', 'B', 'C')

# Polish round 8 (HUNT-56): event-based compare alignment,
# after Artisan 5.0.0's alignEvent (src/artisanlib/canvas.py
# timealign for the background, comparator.py realign for
# the comparator). Artisan's align names are CHARGE, TP,
# DRY, FCs, FCe, SCs, SCe, DROP (comparator.py alignnames,
# indices 0-7); its background alignEvent adds ALL (7),
# which tries DROP, then SCe, SCs, FCe, FCs, DRY, CHARGE
# in that order. realign anchors the TOP profile to its
# CHARGE (delta = startTime, refTime 0 for CHARGE) and
# shifts every other profile by delta = eventTime -
# refTime, where eventTime is that profile's chosen event
# read off its own timex; a profile missing the event is
# NOT aligned (it falls back to its CHARGE / first
# reading), and a vertical align line draws at refTime.
# This build offers the seven stamped events (no TP: the
# turning point is derived, not a stamped event in the
# batch document; no ALL: the comparator needs one
# explicit event). The tag value is the stored key below;
# the dropdowns show the Artisan short label.
COMPARE_ALIGN_EVENTS = [
    ('charge', 'CHARGE'), ('dryEnd', 'DRY'),
    ('fcStart', 'FCs'), ('fcEnd', 'FCe'),
    ('scStart', 'SCs'), ('scEnd', 'SCe'),
    ('drop', 'DROP')]
COMPARE_ALIGN_LABELS = dict(COMPARE_ALIGN_EVENTS)
COMPARE_ALIGN_TAG = '[default]Roastery/CurrentBatch/CompareAlignEvent'


def compare_align_event():
    """The Display setting for compare alignment: the tag
    value, or 'charge' for anything missing or unknown
    (same fallback shape as core.axis_format). Both the
    Settings Display dropdown and the Log compare row
    dropdown bind this one tag, so they always agree."""
    try:
        v = core.read_members(['CompareAlignEvent'])['CompareAlignEvent']
    except Exception:
        v = None
    return v if v in COMPARE_ALIGN_LABELS else 'charge'


def _compare_events(doc):
    """A batch document's stamped event seconds, keyed by
    align key; None where the batch never stamped the
    event (the seeded stubs, for example, carry only
    charge, dryEnd, fcStart and drop)."""
    # HUNT-210 (polish round 30): the member itself was
    # still trusted to be a dict, the one events read the
    # shape rounds missed; a string or list events member
    # (a hand restored or foreign written document)
    # raised AttributeError on the .get calls below and
    # broke Compare for every selection including that
    # batch. Read it through _dict_or like every other
    # consumer: a junk member is no stamped events.
    events = _dict_or((doc or {}).get('events'))
    out = {}
    for key, _lbl in COMPARE_ALIGN_EVENTS:
        e = events.get(key)
        t = e.get('t') if isinstance(e, dict) else None
        # HUNT-193 (polish round 26): the time was coerced
        # with an unguarded float(), so one batch document
        # carrying a string or NaN event time (a hand
        # edited or foreign written JSONB document) raised
        # out of compare_dataset and broke Compare for
        # every selection including that batch. An
        # unreadable time is an unstamped event, this
        # function's own None convention; core._finite
        # does the conversion test.
        # HUNT-529 (polish round 76): a negative stamp
        # reads unstamped, the HUNT-518 rule; Compare
        # aligned a curve on a Dry End at -50 s while
        # every other surface read the event absent.
        out[key] = float(t) if core._finite(t) \
            and float(t) >= 0 else None
    return out


def align_compare_slots(slot_data, align_key):
    """Pure alignment math over staged slot data (no tag or
    database reads, so the suite can drive it through the
    same library functions build_compare calls). slot_data
    is a list in slot order (A first, the Artisan top
    profile) of dicts with slot, number, bean, points
    [(t_sec, bean_temp_f)], rors {t_sec: ror_or_None} and
    events {align_key: t_sec_or_None}.
    Returns placed {column: {grid_sec: value}}, max_sec,
    ref_sec (the displayed, grid-snapped reference event
    second), ref_label, fallbacks [(slot, number)] for
    every slot that lacked the event, shifts {slot:
    snapped_shift_sec} and offset_sec.
    Shifts are Artisan's delta (own event minus the
    reference event) snapped to the 30 s library grid
    (HUNT-51): a shift lands on a grid step, so the
    aligned event lands within 15 s of the reference,
    the same quantization the grid already applies to
    every sample. A slot missing the event falls back to
    aligning its charge to the reference event (its t=0
    lands on ref_sec), Artisan's fallback: realign's last
    branch reads a profile missing the event at its CHARGE
    as its event time. The reference slot itself never
    shifts. When the reference slot itself lacks the event
    there is no Artisan reference point (realign returns
    without aligning); this build falls back to charge
    alignment for all slots instead and says so in the
    caption, so Compare never leaves curves unaligned
    without saying why. Aligned seconds can go
    negative (aligning on DROP pulls every charge left
    of zero); the category grid starts at 0, so the
    whole overlay translates right by offset_sec, a grid
    multiple, and the reference line moves with it.
    Artisan instead shows negative times; the translate
    keeps every sample visible on this grid at the cost
    of the reference no longer reading its raw second,
    which the caption states by naming the event."""
    if align_key not in COMPARE_ALIGN_LABELS:
        align_key = 'charge'
    ref = slot_data[0]
    ref_t = ref['events'].get(align_key)
    fallbacks = []
    if ref_t is None:
        # HUNT-84: the reference slot itself lacked the event,
        # so this branch used to append it to fallbacks AND the
        # loop below appended it again, and the caption named
        # slot A twice ("A has no FCe, charge aligned, A has no
        # FCe, charge aligned"). The loop records every slot
        # lacking the event, the reference included, so this
        # branch only falls back the reference time.
        ref_t = 0.0
    shifts = {}
    for sd in slot_data:
        own = sd['events'].get(align_key)
        if own is None:
            own = 0.0
            fallbacks.append((sd['slot'], sd['number']))
        shifts[sd['slot']] = core.grid_bucket(own - ref_t)
    buckets = {}
    min_bucket = None
    max_bucket = 0
    for sd in slot_data:
        rows = []
        for t, bt in sd['points']:
            b = core.grid_bucket(t - shifts[sd['slot']])
            rows.append((b, bt, sd['rors'].get(t)))
            if min_bucket is None or b < min_bucket:
                min_bucket = b
            if b > max_bucket:
                max_bucket = b
        buckets[sd['slot']] = rows
    offset = (-min_bucket if min_bucket is not None
              and min_bucket < 0 else 0)
    placed = {}
    for sd in slot_data:
        for b, bt, ror in buckets[sd['slot']]:
            s = b + offset
            placed.setdefault('bt' + sd['slot'], {})[s] = bt
            # HUNT-160 (polish round 21): same display clamp
            # as the detail chart, at the Compare chart's
            # 0 to 40 axis.
            placed.setdefault('ror' + sd['slot'], {})[s] = \
                core.chart_ror(ror,
                               core.COMPARE_ROR_CHART_MAX_F)
    return {'placed': placed, 'max_sec': max_bucket + offset,
            'ref_sec': core.grid_bucket(ref_t) + offset,
            'ref_label': COMPARE_ALIGN_LABELS[align_key],
            'fallbacks': fallbacks, 'shifts': shifts,
            'offset_sec': offset, 'align_key': align_key}


def compare_dataset(chosen, align_key=None, self=None):
    """Build a compare overlay for chosen [(slot, number)]
    in A/B/C order. Returns (rows, caption, ref_items,
    info): rows for second_grid's dataset shape, the
    caption naming each slot plus the alignment, the
    single ALIGN reference line item for the reference
    event (core._ref_items, so the line snaps to the
    grid like every other reference line), and the
    align_compare_slots info dict. Empty when nothing
    stages. A chosen batch with no curve data stages
    nothing but is still named in the caption
    (HUNT-61): ' | Batch <n> has no curve data.' The
    optional self is the Compare button's component,
    passed by build_compare so the ALIGN line and label
    follow the session brightness (core.mark_color,
    polish round 17); None keeps the dark panel amber."""
    if align_key is None:
        align_key = compare_align_event()
    elif align_key not in COMPARE_ALIGN_LABELS:
        align_key = 'charge'
    slot_data = []
    captions = []
    no_curve = []
    for slot, number in chosen:
        if number <= 0:
            continue
        points = _compare_points(number)
        if not points:
            no_curve.append(number)
            continue
        rors = core.compute_ror_series(points, core.ror_params(),
                                       offline=True)
        batch = get_batch(number)
        bean = (batch['beanName'] if batch else '') or ''
        doc = (batch or {}).get('document') or {}
        slot_data.append({'slot': slot, 'number': number,
                          'bean': bean, 'points': points,
                          'rors': dict((t, r) for t, r in rors),
                          'events': _compare_events(doc)})
        captions.append('%s = Batch %d %s' % (slot, number, bean))
    if not slot_data:
        caption = 'Pick at least one batch to compare.'
        for n in no_curve:
            caption += ' | Batch %d has no curve data.' % n
        return [], caption, [], {
            'placed': {}, 'max_sec': 0, 'ref_sec': 0,
            'ref_label': COMPARE_ALIGN_LABELS.get(align_key,
                                                  'CHARGE'),
            'fallbacks': [], 'shifts': {}, 'offset_sec': 0,
            'align_key': align_key}
    info = align_compare_slots(slot_data, align_key)
    rows = core.second_grid(
        info['placed'], ['btA', 'rorA', 'btB', 'rorB', 'btC',
                         'rorC'], info['max_sec'])
    caption = (' - '.join(captions) + ' - Aligned on '
               + info['ref_label'])
    if info['fallbacks']:
        caption += (' (' + ', '.join(
            '%s has no %s, charge aligned' % (s, info['ref_label'])
            for s, _n in info['fallbacks']) + ')')
    for n in no_curve:
        caption += ' | Batch %d has no curve data.' % n
    ref_items = core._ref_items(
        [(info['ref_sec'], 'ALIGN ' + info['ref_label'])],
        top_gap=55.0, color=core.mark_color(self))
    return rows, caption, ref_items, info


def compare_options():
    """Dropdown options for the compare pickers, from the
    SelectAll named query (the table's own source)."""
    ds = _run(NQ_SELECT_ALL)
    out = [{'value': 0, 'label': 'None'}]
    for r in range(ds.rowCount):
        n = ds.getValueAt(r, 'batch_number')
        bean = ds.getValueAt(r, 'bean_name') or ''
        out.append({'value': int(n),
                    'label': 'Batch %s - %s' % (n, bean)})
    return out


def compare_startup(self):
    """BatchesPanel onStartup: fill the three compare pickers
    and default A and B to the two newest batches."""
    # HUNT-431 (polish round 61): a faulted SelectAll at
    # panel startup escaped bare (a Java throwable,
    # HUNT-36) and the whole panel init died with it,
    # stock and schedule cards included. The pickers
    # fall back to the None option only; the rest of
    # the startup runs.
    try:
        opts = compare_options()
    except:
        opts = [{'value': 0, 'label': 'None'}]
    root = self.getChild('BatchesPanelRoot')
    if root is None:
        root = self.view.getChild('BatchesPanelRoot')
    for slot in COMPARE_SLOTS:
        root.getChild('CompareRow').getChild(
            'Cmp' + slot).props.options = opts
    nums = [o['value'] for o in opts if o['value']]
    c = self.view.custom
    if len(nums) >= 2:
        c.cmpA, c.cmpB = nums[0], nums[1]
    elif nums:
        c.cmpA = nums[0]
        c.cmpB = 0
    else:
        # HUNT-358 (polish round 51): with no batches left
        # the picks are cleared outright. The session
        # restores the view's custom props across a reload,
        # so without this the pickers kept naming deleted
        # batches over an empty table.
        c.cmpA, c.cmpB = 0, 0
    # HUNT-358: the third pick is never defaulted, so it
    # gets the same reconciliation: a pick naming a batch
    # that no longer exists is cleared.
    try:
        if int(c.cmpC or 0) not in nums:
            c.cmpC = 0
    except Exception:
        c.cmpC = 0
    # Polish round 41: the green bean stock card at the
    # foot of the panel reads on the same startup.
    # HUNT-377 (polish round 53): the batch count for
    # the tables' empty state labels starts here (the
    # picker options are the batch list); refresh_table
    # keeps it current after deletes and imports.
    c.batchesCount = len(nums)
    try:
        refresh_stock(self)
    except:
        pass
    # Polish round 45: the roast schedule card under
    # the stock card reads on the same startup.
    try:
        refresh_schedule(self)
    except:
        pass
    # HUNT-429 (polish round 60): restore the Log filter
    # text from the session prop filter_text_changed
    # keeps (the view's own props survive a reload but
    # not the page navigation to BatchDetail and back),
    # put it back in the field, and re-run the tables so
    # the transform narrows on arrival. Then the
    # HUNT-430 rule: a selection the restored filter
    # hides does not stay actionable.
    try:
        saved_filter = self.session.custom.logFilter
    except:
        saved_filter = None
    if saved_filter and saved_filter != c.filterText:
        c.filterText = saved_filter
        try:
            root.getChild('FilterRow').getChild(
                'BatchFilterIn').props.text = saved_filter
        except:
            pass
        try:
            refresh_table(self)
        except:
            pass
    _drop_hidden_selection(self)


def _bt_reading(v):
    """A stored bean temp that can be a real reading: a
    finite number inside the 0 to 700 F physical band
    (HUNT-310, polish round 47). The import path has
    enforced the band since HUNT-182 and the analyzer
    the finite half since HUNT-271, but stage_detail
    and _compare_points filtered only None, so one out
    of band glitch sample (a -500 F spike written
    before a drop) staged verbatim into the detail
    dataset and the compare overlay, and fed the .alog
    export's turning point scan. A sample outside the
    band is a missing sample at every series consumer."""
    if not core._finite(v):
        return False
    f = float(v)
    return 0.0 <= f <= 700.0


def _compare_points(batch_number):
    # HUNT-413 (polish round 58): the batch number reads
    # strictly, like get_batch since HUNT-328; the bare
    # int() truncated a fractional number onto the batch
    # below and let an out of range number escape as a
    # Java ClassCastException from the query parameter.
    # A junk number is a miss (no points).
    number = _batch_number_or_none(batch_number)
    if number is None:
        return []
    ds = _run(NQ_SERIES_SELECT, {'batch_number': number})
    points = []
    for r in range(ds.rowCount):
        bt = ds.getValueAt(r, 'bean_temp_f')
        if bt is not None and _bt_reading(bt):
            points.append((float(ds.getValueAt(r, 't_offset_sec')),
                           float(bt)))
    # HUNT-414 (polish round 58): sort on the time only,
    # stable, the _series_rows order. Sorting the (t, bt)
    # tuples put duplicate second samples in temp order,
    # so the same stored curve presented its duplicates
    # in a different sample order here than in the
    # exports; the query's (t_offset_sec, id) order is
    # the one order every consumer now shares.
    points.sort(key=lambda p: p[0])
    return points


def build_compare(self):
    """Compare button: build the wide compare dataset on the
    elapsed category axis (grid rows 30 s apart, nulls
    elsewhere, the live chart's merge shape; polish round 3,
    HUNT-23; polish round 6, HUNT-51: the rows are the even
    grid steps, so the shown labels are even increments),
    the caption naming each slot and the alignment, and the
    single ALIGN reference line on the reference event.
    Alignment is Artisan's alignEvent (polish round 8,
    HUNT-56): the curves shift so the chosen event (the
    CompareAlignEvent tag, CHARGE by default) lands on the
    same grid step for every batch, slot A as the reference;
    see align_compare_slots for the shift, fallback and
    translate rules."""
    c = self.view.custom
    # HUNT-303 (polish round 45): the compare slots
    # are view custom props, the staged surface
    # HUNT-297 hardened for the selection props; a
    # raw int() here truncated cmpA 1042.9 onto batch
    # 1042 and raised on a junk string. Read them
    # through _staged_int like every other staged
    # number.
    chosen = [('A', _staged_int(getattr(c, 'cmpA', None))),
              ('B', _staged_int(getattr(c, 'cmpB', None))),
              ('C', _staged_int(getattr(c, 'cmpC', None)))]
    # HUNT-358 (polish round 51): a pick naming a batch
    # deleted since it was made is dropped here, not only
    # in compare_startup: a session can restore this view
    # across a reload without rerunning the panel startup,
    # and the Compare press then captioned the deleted
    # batches as curve-less instead of simply unpicked.
    # The cleared picks are written back to the props so
    # the dropdowns agree with the caption.
    try:
        live = set(o['value'] for o in compare_options())
    except:
        # HUNT-431 (polish round 61): bare except, the
        # compare_startup rule; a faulted options read
        # leaves the picks as staged (live = None skips
        # the reconciliation) instead of escaping.
        live = None
    if live is not None:
        fixed = []
        for slot, num in chosen:
            if num and num not in live:
                fixed.append((slot, 0))
                setattr(c, 'cmp' + slot, 0)
            else:
                fixed.append((slot, num))
        chosen = fixed
    rows, caption, ref_items, _info = compare_dataset(
        chosen, self=self)
    c.compareDs = system.dataset.toDataSet(COMPARE_COLS, rows)
    c.compareCaption = caption
    c.compareRefLines = ref_items


# ---------------------------------------------------------------- event editing

def parse_mmss(text):
    """'mm:ss' (or plain seconds) -> int seconds; None when blank.
    Raises ValueError on garbage."""
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    if ':' in s:
        parts = s.split(':')
        if len(parts) != 2:
            raise ValueError('bad time')
        minutes = int(parts[0])
        seconds = float(parts[1])
        # HUNT-117 (polish round 16): range check the parts.
        # '04:90' used to parse as 330 (silently read as 5:30)
        # and '-1:30' as -30, and the create path has no charge
        # anchor, so a negative event time could be saved.
        if minutes < 0 or seconds < 0 or seconds >= 60:
            raise ValueError('bad time')
        return minutes * 60 + int(seconds)
    total = int(float(s))
    if total < 0:
        raise ValueError('bad time')
    return total


def _apply_events(doc, payload):
    """Apply the slide over event edits to the document and
    RECOMPUTE the derived data so the document stays self
    consistent: phase durations and DTR from the event times,
    total time from drop, roast degree from the (possibly edited)
    drop temp, event timestamps from roast start + offset.
    Returns an error string, or None on success. On error the
    caller saves nothing."""
    # HUNT-197 (polish round 27): the stored events member
    # itself is read defensively: a non-dict member used to
    # raise in dict() before any validation could run.
    def _fin(v):
        # Local finite coercion (the HUNT-193 rule).
        # _phase_analysis and _apply_events are extracted
        # on their own by the verification suites, so
        # they cannot lean on the module's helpers or on
        # core._finite; the coercion travels with them.
        try:
            f = float(v)
        except Exception:
            return None
        if f != f or f in (float('inf'), float('-inf')):
            return None
        return f

    _ev_in = doc.get('events')
    events = dict(_ev_in) if isinstance(_ev_in, dict) else {}
    order = ['charge', 'dryEnd', 'fcStart', 'fcEnd', 'scStart',
             'scEnd', 'drop']
    labels = {'charge': 'Charge', 'dryEnd': 'Dry End',
              'fcStart': 'FC Start', 'fcEnd': 'FC End',
              'scStart': 'SC Start', 'scEnd': 'SC End', 'drop': 'Drop'}
    new_events = {}
    cleared_temps = set()
    for key in order:
        tkey = 'Ev_%s_t' % key
        fkey = 'Ev_%s_tempF' % key
        if tkey not in payload and fkey not in payload:
            # HUNT-197: an untouched entry is carried only
            # when it is a dict with a readable time (its
            # time coerced to int, so the saved document is
            # self consistent); anything else reads as
            # unstamped. A non-dict entry used to be
            # carried verbatim and crashed the ordering
            # scan below with a raw 'unsubscriptable'
            # error instead of saving or refusing cleanly.
            _e = events.get(key)
            if isinstance(_e, dict) \
                    and _fin(_e.get('t')) is not None:
                _e = dict(_e)
                _e['t'] = int(float(_e['t']))
                # HUNT-257 (polish round 38): the carried
                # tempF rode verbatim, and the drop branch
                # below feeds a carried Drop temp to
                # roast_degree's bare float(), so a stored
                # junk temp ('abc', a list) on an event the
                # edit never touched raised out of the
                # submit with nothing saved. The carried
                # temp now reads through the same finite
                # and band guards the payload branch
                # applies: a temp that does not read as a
                # finite number inside 0 to 700 F carries
                # as no temp.
                _tf = _fin(_e.get('tempF'))
                _e['tempF'] = _tf if (_tf is not None
                                      and 0 <= _tf <= 700) \
                    else None
                new_events[key] = _e
            else:
                new_events[key] = None
            continue
        old = events.get(key)
        if not isinstance(old, dict):
            old = {}
        try:
            t = parse_mmss(payload.get(tkey)) if tkey in payload                 else old.get('t')
        except Exception:
            return ('Event times must be mm:ss (for example 04:30). '
                    'Nothing was saved.')
        temp = old.get('tempF')
        if fkey in payload and payload.get(fkey) in (None, ''):
            # HUNT-158 (polish round 21): a blank temp field
            # used to be ignored, so clearing a mistyped event
            # temp saved successfully and kept the old value
            # (and for Drop kept feeding dropTempF and the
            # roast degree). A blank temp clears the temp,
            # the same way a blank time field clears the
            # stamp; the drop branch below clears the
            # document level copies for Drop.
            temp = None
            cleared_temps.add(key)
        elif fkey in payload:
            try:
                temp = float(payload[fkey])
            except Exception:
                return ('Event temps must be numbers. '
                        'Nothing was saved.')
        else:
            # HUNT-263 (polish round 39): the payload
            # edited only the event's time, so the stored
            # temp rides on. It read raw here, and in
            # Python 2 ordering any string reads as over
            # 700, so a time only edit on a batch whose
            # stored temp is a numeric string ('410') was
            # refused by the band check below for a temp
            # the user never touched. The stored temp
            # reads through the same finite and band
            # guards the HUNT-257 carry branch applies:
            # a temp that does not read as a finite
            # number inside 0 to 700 F carries as no
            # temp, and the edit saves.
            _tf = _fin(temp)
            temp = _tf if (_tf is not None
                           and 0 <= _tf <= 700) else None
        # HUNT-129 (polish round 18): event temps were any
        # number at all, so a typo stored a drop temp of
        # -9999 F and the batch read as a Cinnamon roast
        # with that temp on its detail page. Event temps
        # are bean temps: keep them inside the physical
        # band a bean can be at during a roast.
        # HUNT-163 (polish round 22): the band check was
        # NaN blind (NaN < 0 and NaN > 700 are both
        # False), so a 'nan' temp saved, and jsonEncode
        # then nulled the event (a nested NaN) or the
        # whole document (a top level NaN) on the way to
        # the Update query, deleting a stamped event or
        # crashing the save. Non-finite is outside the
        # band.
        if temp is not None and (temp != temp
                                 or temp in (float('inf'),
                                             float('-inf'))
                                 or temp < 0 or temp > 700):
            return ('Event temps must be between 0 and '
                    '700 F. Nothing was saved.')
        if key == 'charge':
            t = 0
        if t is None:
            new_events[key] = None
        else:
            new_events[key] = {'t': int(t), 'ts': old.get('ts'),
                               'tempF': temp}
    _custom_in = events.get('custom')
    new_events['custom'] = _custom_in \
        if isinstance(_custom_in, list) else []
    seq = [(k, new_events[k]['t']) for k in order if new_events.get(k)]
    for _k, _t in seq:
        if _t < 0:
            return ('Event times cannot be negative. '
                    'Nothing was saved.')
        # HUNT-129 (polish round 18): parse_mmss range
        # checks the seconds component (HUNT-117) but the
        # minutes are unbounded, so 999:00 saved a 59940 s
        # total and the detail chart staged a two thousand
        # row grid for it. No roast this app records runs
        # past two hours; cap the edited times there.
        if _t > 7200:
            return ('Event times must be within a two '
                    'hour roast. Nothing was saved.')
    for i in range(len(seq) - 1):
        # HUNT-544 (polish round 77): equal adjacent
        # stamps are live producible (FC Start and Drop
        # pressed in the same second) and the strictly
        # increasing check made such a batch uneditable:
        # every editor save refused on stamps the editor
        # itself carried. Equal is allowed; decreasing
        # still refuses.
        if seq[i][1] > seq[i + 1][1]:
            return ('%s must come before %s. Nothing was saved.'
                    % (labels[seq[i][0]], labels[seq[i + 1][0]]))
    doc['events'] = new_events
    # Whether this submit stamped, moved or cleared any
    # event time (the HUNT-154 trigger below).
    # The stored side reads through a coercing helper: a
    # malformed stored entry (HUNT-197) compares as
    # unstamped instead of raising on .get, and a stored
    # numeric string time compares equal to the int the
    # carry above coerced it to, so a temp only edit on
    # such a batch keeps the HUNT-85 guard.
    def _stored_t(key):
        _e = events.get(key)
        if not isinstance(_e, dict):
            return None
        _f = _fin(_e.get('t'))
        return int(_f) if _f is not None else None

    times_changed = any(
        (new_events.get(k) or {}).get('t')
        != _stored_t(k) for k in order)

    def _t(key):
        e = new_events.get(key)
        return e['t'] if e else None

    dry = _t('dryEnd')
    fc = _t('fcStart')
    drop_t = _t('drop')
    if drop_t is not None:
        doc['totalSec'] = drop_t
        # HUNT-134 (polish round 19): the splits required
        # BOTH bounding events, so clearing Dry End or FC
        # Start in the editor (a missed stamp during the
        # roast) zeroed the Maillard split and the phases
        # summed to a fraction of the total. Use the same
        # defaults build_document and profile_to_batch use:
        # an unstamped Dry End is 0 and an unstamped FC
        # Start is the total, with the HUNT-121 clamps, so
        # the splits always sum to the total.
        dry_v = dry if dry is not None else 0
        fc_v = fc if fc is not None else drop_t
        fc_v = min(fc_v, drop_t)
        dry_v = min(dry_v, fc_v)
        dev = drop_t - fc_v
        doc['phases'] = {
            'dryingSec': dry_v,
            'maillardSec': fc_v - dry_v,
            'developmentSec': dev,
            'dtrPct': (dev * 100.0 / drop_t) if drop_t > 0 else 0.0}
        drop_ev = new_events.get('drop') or {}
        if drop_ev.get('tempF') is not None:
            doc['dropTempF'] = drop_ev['tempF']
            doc['roastDegree'] = roast_degree(drop_ev['tempF'])
        elif 'drop' in cleared_temps:
            # HUNT-158: the drop temp was cleared in this
            # submit; the document level copies go with it
            # (the degree of no temp is '', HUNT-136).
            doc['dropTempF'] = None
            doc['roastDegree'] = ''
    else:
        # HUNT-85: clearing a stamped Drop used to leave the
        # derived data stale (totalSec, phases and roastEnd
        # all kept the dropped values even though the event
        # was gone), so the detail page showed a 10:00 total
        # for a batch whose last event was FC Start at 08:00.
        # Recompute from the remaining events: the total is
        # the last stamped event and there is no roast end
        # (the phase splits follow the HUNT-145 rule below). dropTempF and
        # roastDegree keep the tag's drop temp, the same
        # convention build_document uses for a live save with
        # no drop stamped. Guarded on a drop having been
        # stamped before the edit, so a batch that never had
        # a drop keeps its stored total and phases exactly.
        if events.get('drop') is not None:
            last = [new_events[k]['t'] for k in order
                    if new_events.get(k)]
            doc['totalSec'] = max(last) if last else 0
            # HUNT-145 (polish round 20): this branch set
            # the total to the last stamped event but kept
            # development at 0 and Maillard at (fc - dry)
            # or 0, so a batch with SC Start stamped after
            # FC Start (total 540, splits 240 + 240 + 0) or
            # with FC Start cleared under a later stamp
            # (240 + 0 + 0) stored phases that did not sum
            # to the total it showed. Same rule as
            # build_document and the drop branch above: the
            # total is the roast end, an unstamped FC Start
            # is the total, and the last phase runs to the
            # total, so the splits always sum. The HUNT-85
            # case is unchanged: when FC Start is the last
            # stamp, development is total - fc = 0.
            total_v = doc['totalSec']
            dry_v = dry if dry is not None else 0
            fc_v = fc if fc is not None else total_v
            fc_v = min(fc_v, total_v)
            dry_v = min(dry_v, fc_v)
            dev_v = total_v - fc_v
            doc['phases'] = {
                'dryingSec': dry_v,
                'maillardSec': fc_v - dry_v,
                'developmentSec': dev_v,
                'dtrPct': (dev_v * 100.0 / total_v)
                if total_v > 0 else 0.0}
            doc['roastEnd'] = None
        elif times_changed or (not doc.get('phases') and any(
                new_events.get(k) and new_events[k]['t'] > 0
                for k in order)):
            # HUNT-154 (polish round 21): a batch that never
            # had a Drop stamped fell outside both recompute
            # branches, so event edits saved the new times
            # and left totalSec and phases describing the old
            # events (a manually created batch with Charge,
            # Dry End and FC Start typed showed a 0:00 total
            # and no phases anywhere; an imported drop-less
            # batch kept its pre edit splits after FC Start
            # moved). Recompute with the same defaults: the
            # total is the stored total (the curve end for an
            # imported batch) or the last stamped event when
            # that runs later, an unstamped Dry End is 0 and
            # an unstamped FC Start is the total, so the
            # splits always sum to the total. The trigger is
            # an event time actually stamped, moved or
            # cleared by this edit (or phases missing
            # entirely): a temp only edit on a never dropped
            # batch keeps its stored total and phases
            # exactly, the HUNT-85 guard, which the first
            # version of this branch broke for a stored
            # total of 0 with stamped events. A create with
            # nothing typed still skips this: no time
            # changed and the phases stay empty, as before.
            last = [new_events[k]['t'] for k in order
                    if new_events.get(k)]
            # HUNT-199 (polish round 27): the stored total
            # joined the max unconverted, so a string
            # totalSec poisoned the recompute. An unreadable
            # total reads as 0, the fallback the rest of the
            # module uses.
            _ts = _fin(doc.get('totalSec'))
            total_v = max([int(_ts)
                           if _ts is not None else 0] + last)
            doc['totalSec'] = total_v
            dry_v = dry if dry is not None else 0
            fc_v = fc if fc is not None else total_v
            fc_v = min(fc_v, total_v)
            dry_v = min(dry_v, fc_v)
            dev_v = total_v - fc_v
            doc['phases'] = {
                'dryingSec': dry_v,
                'maillardSec': fc_v - dry_v,
                'developmentSec': dev_v,
                'dtrPct': (dev_v * 100.0 / total_v)
                if total_v > 0 else 0.0}
    start_iso = doc.get('roastStart')
    if start_iso:
        try:
            start_dt = system.date.parse(
                start_iso, "yyyy-MM-dd'T'HH:mm:ss")
            for key in order:
                e = new_events.get(key)
                if e:
                    e['ts'] = _iso(system.date.addSeconds(
                        start_dt, int(e['t'])))
            if drop_t is not None:
                doc['roastEnd'] = _iso(system.date.addSeconds(
                    start_dt, int(drop_t)))
        except:
            # HUNT-164 (polish round 22): bare except on
            # purpose, the HUNT-36 pattern. system.date
            # .parse throws a Java ParseException, which
            # except Exception does not catch in Jython,
            # so a stored document with a malformed
            # roastStart crashed every editor save
            # instead of skipping the timestamp
            # derivation.
            pass
    return None


# ---------------------------------------------------------------- detail + new roast

def _detail_span(end_sec):
    """Staged detail grid span in seconds for a batch whose
    extent (last event or curve point) is end_sec. At or
    over DETAIL_MIN_SPAN_SEC the span is the natural extent,
    unchanged from the round 2 and 3 behavior. Under it the
    span floors at the larger of DETAIL_SHORT_FLOOR_SEC and
    the extent (HUNT-37), so a short batch fills a sensible
    share of the axis instead of the first tenth of a 600 s
    grid."""
    end_sec = int(end_sec)
    if end_sec >= DETAIL_MIN_SPAN_SEC:
        return end_sec
    return max(DETAIL_SHORT_FLOOR_SEC, end_sec)


def _detail_top_gap(span):
    """Event label gap in seconds for a detail chart staged
    at span seconds: DETAIL_REF_GAP_SEC at the full span,
    scaled in proportion under it (55 s at 600 scales to
    16.5 s at the 180 s floor), so events a few seconds
    apart on a short batch still drop their labels while
    events tens of seconds apart earn them.
    HUNT-398 (polish round 55): the proportion runs past
    the full span too. The gap used to stop scaling at
    DETAIL_MIN_SPAN_SEC (a flat 55 s at any longer span),
    but the plot does not get wider as the span grows, so
    the pixel separation shrank with the span: on a
    1800 s batch at desktop width, FC START and FC END
    60 s apart printed as one run of touching text. The
    gap now scales linearly at every span (165 s at
    1800), which keeps the pixel clearance the 55 s
    bought at 600; labels that no longer fit drop to
    their lines, and the events strip names them all."""
    span = int(span)
    return DETAIL_REF_GAP_SEC * float(span) / float(
        DETAIL_MIN_SPAN_SEC)


def _unstage_detail():
    """Clear every staged detail surface (the writes the
    HUNT-325 delete path makes when the staged batch is
    deleted): the staged document, the detail grid and
    marks datasets, the selection tag and the analyzer
    position."""
    system.tag.writeBlocking(
        [DETAIL_JSON, DETAIL_DS, DETAIL_MARKS],
        ['', system.dataset.toDataSet(
            ['t_stamp', 't_label', 't_sec', 'bt', 'ror',
             'fit'],
            []),
         core.marks_dataset([])])
    system.tag.writeBlocking([SELECTED_TAG], [0])
    try:
        system.tag.writeBlocking(
            [core.DETAIL_ANALYZER + '/Sec'], [-1])
    except:
        # HUNT-588: bare except (HUNT-36); unstage is
        # best effort on the analyzer position.
        pass


def _unstage_detail_if_gone():
    """Unstage the detail state when the batch it names
    no longer exists (HUNT-416, polish round 58). The
    app's own delete unstages as it goes (HUNT-325), but
    a batch removed outside the app, the restore to an
    earlier backup shape, leaves DetailDocJson staged,
    and detail_startup renders from it whenever it is
    non-empty (its unstaged reset runs only when the tag
    is empty, HUNT-388), so BatchDetail opened on the
    phantom batch in full. A healthy staged batch is
    never touched: the staged number must read strictly
    and its batch must be gone before anything clears."""
    staged = None
    try:
        staged = _batch_number_or_none(
            system.tag.readBlocking([SELECTED_TAG])[0].value)
    except Exception:
        staged = None
    if staged is None:
        try:
            raw = system.tag.readBlocking(
                [DETAIL_JSON])[0].value
            if raw:
                doc = system.util.jsonDecode(raw)
                if isinstance(doc, dict):
                    staged = _batch_number_or_none(
                        _scalar_or(doc.get('batchNumber')))
        except:
            # Bare except on purpose (the HUNT-325 staged
            # doc read): a malformed staged document names
            # no batch, and detail_startup already reads
            # it defensively (HUNT-203).
            staged = None
    if staged is not None and staged > 0:
        # HUNT-431 (polish round 61): the existence check
        # is guarded bare; a faulted query (a Java
        # throwable, HUNT-36) reads as 'cannot prove it
        # is gone' and the staging stands, the same
        # conservative direction stage_detail takes.
        try:
            gone = get_batch(staged) is None
        except:
            gone = False
        if gone:
            _unstage_detail()


def stage_detail(batch_number):
    """Stage everything the Log detail view binds for one batch:
    DetailDS (bean temp + RoR recomputed from the stored temps
    with the CURRENT RoR parameters, the way Artisan recalculates
    a loaded profile), DetailMarksDS (event marker lines) and
    DetailDocJson. Returns True when the batch exists."""
    from java.util import Date
    # HUNT-413 (polish round 58): the number reads
    # strictly, like get_batch since HUNT-328; the bare
    # int() truncated a fractional number onto the batch
    # below (staging the wrong batch under the requested
    # number) and let an out of range number escape as a
    # Java throwable.
    number = _batch_number_or_none(batch_number)
    # HUNT-431 (polish round 61): the batch read is
    # guarded bare. A faulted query throws a Java
    # throwable (HUNT-36) and escaped out of
    # open_detail and out of the editor's _update_submit
    # AFTER its save had landed and its note was set.
    # A fault is not a miss: the stage fails without
    # unstaging (the batch may well exist; the HUNT-416
    # clear is only for a proven miss).
    try:
        batch = get_batch(number) if number is not None else None
    except:
        return False
    if batch is None:
        # HUNT-416: a failed stage is the last line of
        # defense against a phantom staged batch (one
        # deleted outside the app); clear the staging
        # when the batch it names is gone.
        _unstage_detail_if_gone()
        return False
    doc = batch['document']
    system.tag.writeBlocking(
        [SELECTED_TAG, DETAIL_JSON],
        [number, system.util.jsonEncode(doc)])
    # HUNT-431 (polish round 61): a faulted series read
    # stages the batch with an empty curve instead of
    # escaping half staged (the document tags above
    # written, the datasets stale); detail_startup's
    # own reads are guarded the same way and fill what
    # they can.
    try:
        ds = _run(NQ_SERIES_SELECT, {'batch_number': number})
    except:
        ds = None
    points = []
    if ds is not None:
        for r in range(ds.rowCount):
            bt = ds.getValueAt(r, 'bean_temp_f')
            if bt is not None and _bt_reading(bt):
                points.append((float(ds.getValueAt(r, 't_offset_sec')),
                               float(bt)))
    rors = core.compute_ror_series(points, core.ror_params(),
                                   offline=True)
    # X values are elapsed seconds on the category axis
    # (polish round 3, HUNT-23): the detail chart reads
    # exactly like the live chart, true elapsed labels in
    # any browser timezone, and no longer depends on the
    # batch having a stored roast_start wall clock (the
    # generated fixture batches have none, and their detail
    # curves used to stage empty). The grid span comes from
    # _detail_span (the round 2 tick span fix, which used to
    # bind the axis max from detail_startup; the padded grid
    # now carries the span itself, floored by HUNT-37 for
    # short batches). A stored point at a fractional second
    # lands on its nearest grid step (HUNT-51: the grid
    # rows are 30 s apart, so a stored point buckets to its
    # nearest row; the stored series keeps true seconds).
    placed = {'bt': {}, 'ror': {}, 'fit': {}}
    # HUNT-607: the default x2 segment fit rides the
    # DetailDS fit column; the mode buttons rewrite
    # it through segment_fit_select.
    try:
        _seg = segment_analysis(doc, points, rors, 'x2')
        for _t, _v in _seg['fit']:
            placed['fit'][core.grid_bucket(_t)] = _v
    except:
        pass
    for (t, bt), (_t2, ror) in zip(points, rors):
        s = core.grid_bucket(t)
        placed['bt'][s] = bt
        # HUNT-160 (polish round 21): clamp the drawn RoR
        # into the detail chart's fixed 0 to 47 axis; the
        # canvas chart drops segments past its axis instead
        # of clipping them, so an in-band peak (54 F/min
        # inside the clip band) used to gap the trace. The
        # analyzer and phase table read the stored points
        # and keep the true values.
        placed['ror'][s] = core.chart_ror(
            ror, core.ROR_CHART_MAX_F)
    # HUNT-199 (polish round 27): the stored total
    # converted unguarded, so a string totalSec raised
    # here and the detail page never staged. An unreadable
    # total reads as absent and the span falls back to the
    # curve extent below.
    _tv = doc.get('totalSec')
    end_sec = int(float(_tv)) if core._finite(_tv) else 0
    if points:
        end_sec = max(end_sec, int(round(points[-1][0])))
    rows = core.second_grid(
        placed, ['bt', 'ror', 'fit'],
        _detail_span(end_sec))
    evs = []
    # HUNT-197 (polish round 27): a stored event entry
    # that is not a dict (a number where the Charge dict
    # belongs, a junk string in the custom list) raised on
    # .get and the detail page never staged; an entry
    # whose time cannot be read raised on float(). An
    # unreadable entry reads as unstamped, the HUNT-193
    # rule applied to every consumer of the stored
    # events.
    events = _dict_or(doc.get('events'))
    for key, lbl in (('charge', 'CHARGE'), ('dryEnd', 'DRY END'),
                     ('fcStart', 'FC START'), ('fcEnd', 'FC END'),
                     ('scStart', 'SC START'), ('scEnd', 'SC END'),
                     ('drop', 'DROP')):
        e = events.get(key)
        # HUNT-519 (polish round 75): a negative stamp
        # reads unstamped on detail too (HUNT-512/518);
        # it used to draw a marker and reference line
        # before charge while the phase table on the
        # same screen read the event absent.
        if isinstance(e, dict) and core._finite(e.get('t')) \
                and float(e['t']) >= 0:
            evs.append((float(e['t']), lbl))
    _custom = events.get('custom')
    if isinstance(_custom, list):
        for c in _custom:
            if isinstance(c, dict) \
                    and core._finite(c.get('t')) \
                    and float(c['t']) >= 0:
                # HUNT-254 (polish round 37): the name
                # reads through _text, the HUNT-224 rule
                # for this member; str() printed a
                # container name's Python repr.
                evs.append((float(c['t']),
                            (_text(c.get('name')).strip()
                                or 'CUSTOM').upper()))
    system.tag.writeBlocking(
        [DETAIL_DS, DETAIL_MARKS],
        [system.dataset.toDataSet(
            ['t_stamp', 't_label', 't_sec', 'bt', 'ror',
             'fit'], rows),
         core.marks_dataset(evs)])
    # The detail analyzer (Tier 2 item 13) restages with the
    # batch: selection back to Latest, readout recomputed.
    system.tag.writeBlocking(
        [core.DETAIL_ANALYZER + '/Sec'], [-1])
    detail_analyzer_refresh()
    return True


# ------------------------------------------------------- detail analyzer
# Tier 2 item 13 on BatchDetail: the same crosshair readout as
# the live chart, computed over the staged DetailDS (stored
# temps with RoR recomputed on read by stage_detail, the one
# implementation) plus the staged ghost for the ghost BT and
# deviation columns. Values publish to the DetailAnalyzer
# tags the detail strip binds; selection moves through the
# strip steppers, never through floating chart text.

def _detail_analyzer_paths():
    names = {'timeText': 'TimeText', 'btText': 'BtText',
             'rorText': 'RorText', 'bgText': 'BgText',
             'devText': 'DevText', 'btF': 'BtF', 'rorF': 'RorF',
             'bgF': 'BgF', 'devF': 'DevF', 'hasBg': 'HasBg'}
    return dict((k, core.DETAIL_ANALYZER + '/' + v)
                for k, v in names.items())


def _detail_points():
    """Points for the BatchDetail analyzer: the staged batch's
    stored series (true seconds), NOT the DetailDS grid.
    Polish round 6 (HUNT-51): the DetailDS grid is one row
    per 30 s for display, so interpolating over it reads up
    to 7 F off on a steep section; the analyzer is a precision
    readout and must use the stored samples, the same source
    stage_detail staged from. RoR is recomputed by the one
    implementation (offline), as stage_detail does."""
    try:
        n = int(system.tag.readBlocking([SELECTED_TAG])[0].value)
    except Exception:
        return [], []
    rows = _series_rows(n)
    # HUNT-271 (polish round 41): a NaN or Infinity
    # series temp passed the None filter and reached
    # the analyzer verbatim, which published the
    # literal text 'nan' / 'inf' as the readout. The
    # finite filter is the HUNT-204 rule; the point
    # costs its sample and the interpolation fills the
    # gap honestly, the way a NULL temp already did.
    # HUNT-310 (polish round 47): the filter is
    # _bt_reading, the finite rule plus the HUNT-182
    # physical band, shared with stage_detail and
    # _compare_points.
    points = [(float(r['t']), float(r['bt'])) for r in rows
              if r['t'] is not None and _bt_reading(r['bt'])]
    rors = core.compute_ror_series(points, core.ror_params(),
                                   offline=True)
    return points, rors


def _detail_analyzer_clear():
    """Publish the shipped empty readout to the DetailAnalyzer
    tags (HUNT-360, polish round 51): with no batch staged,
    the strip used to keep the previously staged batch's
    values, because detail_analyzer_refresh returned early
    on an empty point set and nothing ever rewrote the
    readout tags."""
    p = _detail_analyzer_paths()
    system.tag.writeBlocking(
        [p['timeText'], p['btText'], p['rorText'], p['bgText'],
         p['devText'], p['btF'], p['rorF'], p['bgF'], p['devF'],
         p['hasBg']],
        ['--:--', '--', '--', '--', '--',
         0.0, 0.0, 0.0, 0.0, False])


def detail_analyzer_refresh():
    """Recompute the BatchDetail analyzer readout at the
    selected time (DetailAnalyzer/Sec, -1 is Latest)."""
    points, rors = _detail_points()
    if not points:
        _detail_analyzer_clear()
        return
    sec = system.tag.readBlocking(
        [core.DETAIL_ANALYZER + '/Sec'])[0].value
    t = points[-1][0] if sec is None or int(sec) < 0 else float(sec)
    t = max(points[0][0], min(points[-1][0], t))
    core._analyzer_write(
        _detail_analyzer_paths(),
        core.analyzer_values(points, rors, t))


def detail_analyzer_step(delta):
    """Detail analyzer stepper (thin handler target)."""
    points, _rors = _detail_points()
    if not points:
        return
    sec = system.tag.readBlocking(
        [core.DETAIL_ANALYZER + '/Sec'])[0].value
    base = points[-1][0] if sec is None or int(sec) < 0         else float(sec)
    new = max(points[0][0], min(points[-1][0],
                                base + float(delta)))
    system.tag.writeBlocking(
        [core.DETAIL_ANALYZER + '/Sec'], [int(new)])
    detail_analyzer_refresh()


def detail_analyzer_latest():
    """Detail analyzer Latest button."""
    system.tag.writeBlocking(
        [core.DETAIL_ANALYZER + '/Sec'], [-1])
    detail_analyzer_refresh()


def _detail_reference_lines(gap_fn, self=None, plot_px=None):
    """Shared body for detail_reference_lines and its compact
    variant: reference line items for the staged batch's
    events, from the DetailDocJson document stage_detail
    wrote (custom event names intact). The label gap comes
    from gap_fn(span): the span is read back from the staged
    DetailDS grid itself (one row per grid step, so
    (rowCount minus 1) times the step is the span
    stage_detail built), which keeps the gap in exact step
    with the grid; when no grid is staged the span falls back
    to the document extent through
    _detail_span. The same span also sets the line gap
    (DETAIL_LINE_GAP_FRAC of span), so desktop and phone
    draw the same lines and differ only in labels. The
    marker color follows the calling session's brightness
    through core.mark_color (polish round 17); a None self
    keeps the dark panel amber."""
    raw = system.tag.readBlocking([DETAIL_JSON])[0].value
    if not raw:
        return []
    try:
        doc = system.util.jsonDecode(raw)
    except:
        # HUNT-203 (polish round 28): bare except, the
        # pattern of HUNT-164 and HUNT-188. A
        # brace-malformed staged document throws a Java
        # JSONException out of jsonDecode, which except
        # Exception does not catch in Jython; the
        # HUNT-188 widening covered every decode in
        # core but missed the two batches sites. A
        # failed decode reads as an empty document.
        doc = {}
    if not isinstance(doc, dict):
        doc = {}
    # HUNT-197 / HUNT-199 (polish round 27): the staged
    # document's events and total get the same defensive
    # reads as stage_detail; an unreadable entry or total
    # reads as unstamped / absent instead of raising in
    # the chart transform.
    events = _dict_or(doc.get('events'))
    evs = []
    for key, lbl in (('charge', 'CHARGE'), ('dryEnd', 'DRY END'),
                     ('fcStart', 'FC START'), ('fcEnd', 'FC END'),
                     ('scStart', 'SC START'), ('scEnd', 'SC END'),
                     ('drop', 'DROP')):
        e = events.get(key)
        # HUNT-519 (polish round 75): a negative stamp
        # reads unstamped on detail too (HUNT-512/518);
        # it used to draw a marker and reference line
        # before charge while the phase table on the
        # same screen read the event absent.
        if isinstance(e, dict) and core._finite(e.get('t')) \
                and float(e['t']) >= 0:
            evs.append((float(e['t']), lbl))
    _custom = events.get('custom')
    if isinstance(_custom, list):
        for c in _custom:
            if isinstance(c, dict) \
                    and core._finite(c.get('t')) \
                    and float(c['t']) >= 0:
                # HUNT-254 (polish round 37): the chart
                # marker label built the custom name with
                # raw str(), the member HUNT-224 fixed in
                # detail_startup and the summary via
                # _text; a container name printed its
                # Python repr on both detail charts and
                # fed core._ref_items' width estimate.
                # A name that does not read as text falls
                # back to 'CUSTOM'. HUNT-397 (polish round
                # 55): the name is stripped first, so a
                # spaces-only name takes the same fallback
                # instead of printing a blank label.
                evs.append((float(c['t']),
                            (_text(c.get('name')).strip()
                                or 'CUSTOM').upper()))
    span = None
    ds = system.tag.readBlocking([DETAIL_DS])[0].value
    if ds is not None and ds.rowCount > 0:
        span = (ds.rowCount - 1) * core.AXIS_GRID_STEP_SEC
    if span is None:
        _tv = doc.get('totalSec')
        end_sec = int(float(_tv)) if core._finite(_tv) else 0
        for _t, _lbl in evs:
            end_sec = max(end_sec, int(_t))
        span = _detail_span(end_sec)
    _target = _dict_or(doc.get('target'))
    return core._ref_items(evs, top_gap=gap_fn(span),
                           line_gap=DETAIL_LINE_GAP_FRAC * span,
                           color=core.mark_color(self),
                           span_sec=span, plot_px=plot_px) \
        + core._phase_temp_items(
            [_target.get('dryEndTempF'),
             _target.get('fcTempF'),
             _target.get('dropTempF')],
            core.mark_color(self))


def detail_reference_lines(self=None):
    """Reference line items for the staged batch's events.
    Bound on the desktop detail chart's bean series through
    a script transform triggered by DetailMarksDS. The label
    gap scales with the staged span (HUNT-37): 55 s at the
    600 s span, proportionally less under it. The plot width
    is a conservative 420 px for the HUNT-238 right edge fit
    check (core._ref_items)."""
    return _detail_reference_lines(_detail_top_gap, self,
                                   plot_px=420)


def detail_reference_lines_compact(self=None):
    """Phone variant of the detail reference lines (round 5,
    HUNT-41): the phone detail chart squeezes the span into
    about 250 px, so two labels in the top band need about
    65 px of clearance not to touch, which is 0.26 of the
    span in seconds. The desktop gap (16.5 s at the 180 s
    floor) let batch 1042's CHARGE and DROP print as one
    word, CHARGEDROP, and batch 9919's CHARGE and LATE NOTE
    as CHARGELATE NOTE at 360 px; the compact gap drops the
    second label instead (the events strip under the chart
    always names every event). Bound on the phone detail
    chart instance, the same paired instance pattern as the
    live chart and the HUNT-13 phone tables. The plot width
    is a conservative 190 px for the HUNT-238 right edge
    fit check (core._ref_items): the phone plot measures
    about 195 px between its two axes at 320 and 360."""
    return _detail_reference_lines(
        lambda span: 0.26 * float(span), self, plot_px=190)


def open_detail(self):
    """Batches panel Details button: stage the selected batch and
    navigate to the detail page."""
    # HUNT-281: staged read, see arm_delete.
    number = _staged_number(self)
    if number <= 0:
        return
    if stage_detail(number):
        system.perspective.navigate(page='/log/detail')
        # The detail view re-runs detail_startup on this message,
        # which also gives the presses query a second, warm chance
        # on a cold connection. HUNT-387 (polish round 54):
        # the staging is gateway state, so the refresh goes
        # to every session, not just this one.
        _send_all_sessions(DETAIL_REFRESH_MESSAGE)
    else:
        # HUNT-389 (polish round 54): the batch vanished
        # between this session's table render and the click
        # (deleted in another session). Say so, the way
        # open_editor does, instead of a silent no-op that
        # reads as a dead button.
        core.show_toast(
            self, 'Batch %d no longer exists.' % number,
            'error')


# Tier 2 items 7, 8 and 10b: phase analytics completion, loss /
# yield / density, and the BT similarity score. Definitions are
# Artisan 5.0.0 main.py: RoR(TP_index, dryEndIndex),
# computedProfileInformation() (phase RoRs, delta temps, total
# RoR, fcs_ror, per phase AUC through ts(), cool phase time from
# calcStatistics), weight_loss(), volume_increase(), and
# curveSimilarity() (BT half).


def _weight_loss(green, roasted):
    """Artisan weight_loss: percent, 0 when green is 0 or the
    roasted weight exceeds the green weight."""
    green = float(green or 0.0)
    roasted = float(roasted or 0.0)
    if green == 0.0 or green < roasted:
        return 0.0
    return 100.0 * ((green - roasted) / green)


def _volume_increase(green, roasted):
    """Artisan volume_increase: percent, 0 when green is 0 or
    the roasted volume is smaller than the green volume."""
    green = float(green or 0.0)
    roasted = float(roasted or 0.0)
    if green == 0.0 or green > roasted:
        return 0.0
    return 100.0 * ((roasted - green) / green)


def loss_yield_density(meta):
    """The full Artisan loss, yield and density set from the
    batch metadata (Tier 1 item 3 fields). Every value is
    guarded: when an input is absent or the Artisan formula
    would divide by zero or read a negative yield, the key is
    simply not stored, never a fabricated number. Keys:
    weightLossPct, defectsLossPct, totalLossPct, totalYieldG,
    totalYieldPct, volumeGainPct, moistureLossPct,
    organicLossPct, greenDensityGL, roastedDensityGL.
    Densities are weight over volume in g per L (Artisan
    converts weight to g and volume to L; Roastery stores g
    and ml, so density is weight * 1000 / volume_ml).
    totalYieldG is Artisan's computed total_yield (the yield
    weight in grams, weight out minus defects); totalYieldPct
    is the same yield as a percent of the green weight."""
    # HUNT-207: a non-dict meta reads as empty (the
    # _dict_or rule) instead of raising on the .get reads
    # below; _recompute_loss and detail_startup both pass
    # stored members through here.
    meta = _dict_or(meta)
    out = {}

    def _f(key):
        v = meta.get(key)
        try:
            f = float(v) if v is not None else 0.0
        except Exception:
            return 0.0
        # HUNT-163 (polish round 22): a NaN input passed
        # float() and then poisoned the clamps below
        # (max(0.0, min(100.0, nan)) resolves to 100.0 in
        # this Jython, so a NaN greens moisture
        # fabricated a 98 percent moisture loss on the
        # detail page). A non-finite input is an absent
        # input, like an unparseable one.
        if f != f or f in (float('inf'), float('-inf')):
            return 0.0
        return f

    win = _f('ChargeWeightG')
    wout = _f('WeightOutG')
    defects = _f('DefectsWeightG')
    vin = _f('VolumeInMl')
    vout = _f('VolumeOutMl')
    # HUNT-146 (polish round 20): the moisture percents
    # are read clamped to 0..100, so a document written
    # before the form caps (or imported with an out of
    # range moisture) cannot store a moisture loss above
    # 100 percent.
    gmoist = max(0.0, min(100.0, _f('MoisturePct')))
    rmoist = max(0.0, min(100.0, _f('RoastedMoisturePct')))
    wl = _weight_loss(win, wout) if win > 0 and wout > 0 else 0.0
    if wl > 0:
        out['weightLossPct'] = wl
    if wout > 0 and defects > 0 and defects < wout:
        dl = _weight_loss(wout, wout - defects)
        if dl > 0:
            out['defectsLossPct'] = dl
    if vin > 0 and vout > 0:
        vg = _volume_increase(vin, vout)
        if vg > 0:
            out['volumeGainPct'] = vg
    if gmoist > 0 and rmoist > 0:
        # HUNT-73: both losses are Artisan dialog shapes, not
        # raw subtraction. The dialog blanks a moisture loss
        # at or below zero (roast_properties moisture_percent)
        # and clamps the organic loss to 0..100
        # (calc_organic_loss), so inconsistent metadata (a
        # roasted moisture above the green one, or a moisture
        # loss bigger than the weight loss) can no longer show
        # a negative loss on BatchDetail. Artisan's stored
        # computed block keeps the raw subtraction; the detail
        # page is the dialog side, so it follows the dialog.
        ml = gmoist - rmoist
        if ml > 0:
            out['moistureLossPct'] = ml
            if wl > 0:
                out['organicLossPct'] = max(
                    0.0, min(100.0, wl - ml))
    if win > 0 and wout > 0 and wout <= win:
        # HUNT-130 (polish round 18): the yield block used
        # to fall back to (win - defects) when no roasted
        # weight was recorded, fabricating a yield and a
        # total loss out of the defects entry alone (200 g
        # charge, no out weight, 50 g defects read Yield
        # 75.0% and Total Loss 25.0% on BatchDetail), and
        # with an out weight over the charge it stored a
        # yield over 100% next to a blank weight loss. The
        # docstring contract for this function is that an
        # absent or impossible input stores no key, so the
        # block now requires a recorded out weight no
        # larger than the charge.
        res = wout - defects
        if res > 0:
            out['totalYieldG'] = res
            out['totalYieldPct'] = res * 100.0 / win
            tl = _weight_loss(win, res)
            if tl > 0:
                out['totalLossPct'] = tl
    if win > 0 and vin > 0:
        out['greenDensityGL'] = win * 1000.0 / vin
    if wout > 0 and vout > 0:
        out['roastedDensityGL'] = wout * 1000.0 / vout
    return out


def _auc_range(points, start, end, base):
    """Trapezoid area between the bean curve and the base temp
    over [start, end] only, in degree F minutes (Artisan ts()
    per phase shape, calcAUC trapezoids). Segments are clipped
    to the range with interpolated endpoint temps."""
    if end is None or start is None or end <= start or not points:
        return None
    auc = 0.0
    for i in range(len(points) - 1):
        t0, v0 = points[i]
        t1, v1 = points[i + 1]
        if t1 <= start or t0 >= end or t1 <= t0:
            continue
        a = max(t0, start)
        b = min(t1, end)
        va = v0 + (v1 - v0) * (a - t0) / (t1 - t0)
        vb = v0 + (v1 - v0) * (b - t0) / (t1 - t0)
        avg = (va + vb) / 2.0
        if avg > base:
            auc += (avg - base) * (b - a) / 60.0
    return auc


def _interp_pairs(pairs, t):
    if not pairs or t < pairs[0][0] or t > pairs[-1][0]:
        return None
    for i in range(len(pairs) - 1):
        t0, v0 = pairs[i]
        t1, v1 = pairs[i + 1]
        if t0 <= t <= t1:
            if t1 <= t0:
                return v1
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return pairs[-1][1]


def bt_similarity(fg_points, fg_drop_t, bg_points, bg_drop_t,
                  fg_dry_t=None):
    """BT similarity against the background, Artisan main.py
    curveSimilarity() BT half only (the dbt value): the RMSE
    in F between the foreground BT and the background BT
    interpolated at the same times, over the stretch from
    DRY to DROP, with the background time axis shifted so the
    two DROP times align (dropTimeDelta). The ET half is
    skipped (single sensor). Roastery adaptation: Artisan
    locates its dry index by scanning back from DROP for the
    phases dry boundary temperature; Roastery uses its
    recorded Dry End event as the same phase boundary.
    Returns None when either curve lacks a DROP or there is
    no overlap to compare."""
    if (not fg_points or not bg_points or fg_drop_t is None
            or bg_drop_t is None):
        return None
    start = float(fg_dry_t) if fg_dry_t is not None else 0.0
    shift = float(fg_drop_t) - float(bg_drop_t)
    sq = []
    for t, bt in fg_points:
        if t < start or t > float(fg_drop_t):
            continue
        b = _interp_pairs(bg_points, t - shift)
        if b is None:
            continue
        sq.append((float(bt) - b) ** 2)
    if not sq:
        return None
    return math.sqrt(sum(sq) / len(sq))


def phase_analysis(doc, points):
    """Structured phase analytics for the saved document
    (Tier 2 item 7): per phase duration, share, delta temp,
    average RoR and AUC, plus fcsRorFMin, totalRorFMin and
    coolSec. Only values the data actually supports are
    stored. See _phase_analysis for the definitions."""
    rows, _tp_text, extra = _phase_analysis(doc, points)
    out = {'phases': {}}
    for name, vals in extra['phases'].items():
        out['phases'][name] = vals
    if extra.get('fcsRor') is not None:
        out['fcsRorFMin'] = extra['fcsRor']
    if extra.get('totalRor') is not None:
        out['totalRorFMin'] = extra['totalRor']
    if extra.get('coolSec') is not None:
        out['coolSec'] = extra['coolSec']
    return out


def _phase_analysis(doc, points):
    """Analyzer style phase readouts for the detail view,
    aligned to Artisan's computed block (Tier 2 item 7):
    per phase duration and share (dry phase time still runs
    charge to dry end, as in Artisan calcStatistics), the per
    phase delta temp and average RoR from Artisan RoR() (the
    DRY phase RoR and delta are measured from the TURNING
    POINT, or from the greens temp when one is recorded, not
    from charge), per phase AUC (Artisan ts() ranges: charge
    to dry, dry to FC start, FC start to drop, above the AUC
    base), the RoR at FC START (fcs_ror, the RoR series value
    at the FC sample), the total RoR (TP to drop), and a cool
    phase line (drop to the cool end: the imported Artisan
    COOL time when present, else the last stored sample).
    Seeded batches (HUNT-65) carry stored phase splits but
    no event times; for those, and only those, a phase with
    no events still gets a row with its stored duration and
    share and '--' for gain, RoR and AUC, so the table
    agrees with the stats line instead of showing only the
    Cool row.
    Returns (table rows, turning point text, extra dict)."""
    # HUNT-197 (polish round 27): the stored members are
    # read through the local _d and ev() returns a finite
    # number or None: a non-dict event entry used to raise
    # on .get, and a junk field value (a string temp)
    # raised in the arithmetic below. An unreadable entry
    # or field reads as unstamped / unrecorded, the
    # HUNT-193 rule. HUNT-199: the total coerces the same
    # way; a string totalSec used to reach the share
    # division and raise.
    def _fin(v):
        # Local finite coercion (the HUNT-193 rule).
        # _phase_analysis and _apply_events are extracted
        # on their own by the verification suites, so
        # they cannot lean on the module's helpers or on
        # core._finite; the coercion travels with them.
        try:
            f = float(v)
        except Exception:
            return None
        if f != f or f in (float('inf'), float('-inf')):
            return None
        return f

    def _d(v):
        return v if isinstance(v, dict) else {}

    doc = _d(doc)
    events = _d(doc.get('events'))
    meta = _d(doc.get('metadata'))

    def ev(key, field):
        e = events.get(key)
        if not isinstance(e, dict):
            return None
        return _fin(e.get(field))

    _tv = _fin(doc.get('totalSec'))
    # HUNT-311 (polish round 47): a non-positive stored
    # total is corrupt by construction (a roast cannot
    # last -100 s) but is truthy, so it used to win over
    # the curve extent fallback and the shares and the
    # total RoR divided by it. It reads as absent, the
    # HUNT-199 fallback.
    total = _tv if (_tv is not None and _tv > 0) \
        else (points[-1][0] if points else 0)
    dry_t = ev('dryEnd', 't')
    fc_t = ev('fcStart', 't')
    drop_t = ev('drop', 't')
    # HUNT-311: elapsed event times are seconds since
    # charge, so a negative stamp is corrupt the same
    # way (the live save path refuses one in
    # _event_doc; a foreign or hand restored document
    # can still carry one). The HUNT-121 clamps order
    # the events against each other but never against
    # charge, so a -50 s Dry End fabricated a Maillard
    # phase spanning -50 to FC Start. Event times clamp
    # at charge.
    # HUNT-512 (polish round 74): clamping a negative
    # Dry End to 0 still fabricated the Maillard row
    # spanning charge to FC Start, while detail, the
    # stats line and the Roast Again outcome read Dry
    # and Mai absent through _dry_end_present (t >= 0),
    # breaking the round 73 one phase story for exactly
    # the foreign shape HUNT-311 handles. A negative
    # stamp reads as unstamped here too, so the
    # HUNT-504/508 bounds below decide the rows.
    if dry_t is not None and dry_t < 0:
        dry_t = None
    if fc_t is not None and fc_t < 0:
        fc_t = None
    if drop_t is not None and drop_t < 0:
        drop_t = None
    # HUNT-548 (polish round 77): a foreign document
    # whose totalSec disagrees with its Drop stamp (a
    # hand restored or imported total shorter than the
    # event span) divided phase durations by the short
    # total and printed shares over 100%. The Drop stamp
    # is the roast's end; when it exists the total is
    # the event span, and without one the total never
    # reads shorter than the last phase bound.
    if drop_t is not None and drop_t > 0:
        total = drop_t
    else:
        for _bound in (dry_t, fc_t):
            if _bound is not None and _bound > total:
                total = _bound
    # HUNT-518 (polish round 75): HUNT-512 nulled the
    # negative times but their temps still fed the
    # gain and RoR columns, so an early drop with a
    # negative Dry End read Drying gain to the Dry End
    # temp instead of the Drop temp, and a negative
    # FC Start temp bounded Maillard. A negative
    # stamp reads unstamped for its temp too, here
    # and in the AUC base below.
    def ev_temp(key):
        t = ev(key, 't')
        if t is not None and t < 0:
            return None
        return ev(key, 'tempF')

    saved_tp = _d(doc.get('turningPoint'))
    tp = None
    if (_fin(saved_tp.get('t')) is not None
            and _fin(saved_tp.get('t')) >= 0
            and _fin(saved_tp.get('tempF')) is not None):
        # The live detected turning point, saved with the batch
        # (roastery.core._track_turning_point); it wins over the
        # offline curve scan below.
        tp = (float(saved_tp['t']), float(saved_tp['tempF']))
    else:
        # HUNT-118 (polish round 16): the scan used to stop
        # at Dry End (or at half the roast with no Dry End) and
        # skip the charge sample, so a monotonic imported curve
        # (minimum at charge) found no turning point at all on
        # the detail page while the same batch's .alog export
        # reported the charge point. Artisan findTPint scans
        # charge to FC Start, capped at Drop, charge sample
        # included; mirror that, as _computed_for already does.
        cap = drop_t
        if fc_t is not None:
            cap = fc_t if cap is None else min(cap, fc_t)
        for (t, bt) in points:
            if cap is not None and t > cap:
                break
            # HUNT-89: less-than-or-equal keeps the LATEST
            # sample holding the minimum, matching Artisan
            # findTPint (the old strict less-than kept the
            # earliest tied sample).
            if tp is None or bt <= tp[1]:
                tp = (t, bt)
    # AUC base: the saved AUC detail base when present, else
    # the charge temp (the base curve_auc uses for the batch).
    # HUNT-99: this used to read baseF unconditionally, so
    # with AucBaseFromEvent set the phase AUCs were computed
    # above the fixed base while the live AUC and the .alog
    # export used the bean temp at the begin event (Artisan
    # AUCbaseFlag: the base is the BT at the begin event).
    # The base below resolves the same way _computed_for
    # does, from the recorded event temps: Charge, Dry End
    # and FC Start from their event temps, TP from the saved
    # turning point temp, falling back to the fixed base and
    # then the charge temp when the event temp is missing.
    auc_detail = _d(doc.get('aucDetail'))
    base = None
    if auc_detail.get('fromEvent'):
        _begin = auc_detail.get('begin') or 'TP'
        if _begin == 'Charge':
            base = ev_temp('charge')
        elif _begin == 'Dry End':
            base = ev_temp('dryEnd')
        elif _begin == 'FC Start':
            base = ev_temp('fcStart')
        else:
            # HUNT-197: the saved TP temp reads through
            # the same finite coercion as ev(); a junk
            # stored value used to reach the AUC call's
            # float() and raise.
            base = _fin(saved_tp.get('tempF'))
            if base is None:
                base = tp[1] if tp is not None else None
    if base is None:
        base = _fin(auc_detail.get('baseF'))
    if base is None:
        base = ev_temp('charge')
    if base is None and points:
        # HUNT-214 (polish round 31): an imported batch
        # carries no aucDetail member at all, and a
        # missing charge sample (Artisan's -1 marker at
        # charge) leaves the charge temp None, so the
        # phase AUCs integrated above a 0 F base and
        # summed to roughly six times the batch's own
        # AUC (542.5 against 92.5 on the probe curve).
        # curve_auc got the honest base in HUNT-143: the
        # first real sample, the value the curve actually
        # started from. Mirror it here.
        base = _fin(points[0][1])
    if base is None:
        base = 0.0
    greens = _fin(meta.get('GreensTempF'))
    if greens is None:
        # HUNT-285 (polish round 43): the greens read
        # was a bare float() in a try, but float()
        # accepts 'inf' and '1e999' without raising, so
        # a stored non-finite greens temp ran the
        # Drying branch on infinity and the row printed
        # -inf gain and RoR in the table and the HTML
        # summary. Through _fin, like every other temp
        # here, a non-finite value reads as absent.
        greens = 0.0
    dry_temp = ev_temp('dryEnd')
    # HUNT-121 (polish round 17): with out-of-order event
    # stamps (an imported .alog whose Dry End was pressed
    # after FC Start), the raw bounds double counted the
    # overlap: Drying ran 0 to the late Dry End while
    # Development also ran from the earlier FC Start, so
    # the phase shares summed to 103%. A phase ends when
    # the next phase starts, the same rule the document
    # splits now use: the dry end clamps to FC Start and
    # to Drop, and FC Start clamps to Drop. Normal roasts
    # are already in order, so their bounds are unchanged.
    # HUNT-135 (polish round 19): the bounds were the raw
    # event times, so a real batch that missed a Dry End or
    # FC Start stamp (a button not pressed during the roast)
    # got a blank or partial table: no Dry End removed the
    # Maillard row entirely and no pair removed every row,
    # while the stats line above the table showed the
    # splits. Real batches use the document defaults (an
    # unstamped Dry End is 0; an unstamped FC Start is the
    # drop, or the total when there is no drop), then the
    # HUNT-121 clamps. Seeded batches keep the raw bounds:
    # their stored splits are the only truth and the
    # fallback below renders them.
    seeded = bool(doc.get('seededFromRoastLog'))
    dry_b = dry_t
    fc_b = fc_t
    if not seeded:
        # HUNT-504 (polish round 73): no Dry End and no
        # FC Start means Drop closed the in-progress
        # Drying phase, the live HUNT-497 read; the old
        # dry_b 0 default attributed the whole roast to
        # Maillard here and in the HTML summary.
        # HUNT-508: no Dry End with FC Start stamped
        # means Dry and Mai are absent, the live
        # convention; dry_b stays None so both bounds
        # rows skip and Development stays real. The
        # stored document keeps its split defaults.
        if dry_b is None and fc_b is None:
            dry_b = drop_t if drop_t is not None else total
        if fc_b is None:
            fc_b = drop_t if drop_t is not None else total
    if fc_b is not None and drop_t is not None:
        fc_b = min(fc_b, drop_t)
    if fc_b is not None and dry_b is not None:
        dry_b = min(dry_b, fc_b)
    if drop_t is not None and dry_b is not None:
        dry_b = min(dry_b, drop_t)
    # Drying delta and RoR, Artisan RoR() first two branches.
    dry_gain = None
    dry_ror = None
    if dry_temp is not None and greens > 0:
        dry_gain = dry_temp - greens
        if dry_b:
            dry_ror = dry_gain / (dry_b / 60.0)
    elif dry_temp is not None and tp is not None and dry_b is not None and dry_b > tp[0]:
        dry_gain = dry_temp - tp[1]
        dry_ror = dry_gain / ((dry_b - tp[0]) / 60.0)
    bounds = (('Drying', 0, dry_b, dry_gain, dry_ror),
              ('Maillard', dry_b, fc_b, None, None),
              ('Development', fc_b, drop_t, None, None))
    # Seeded batches (HUNT-65) carry stored phase splits in
    # doc['phases'] but no event times, so the event derived
    # rows below vanish while the stats line shows the same
    # splits. Only the migration source carries event-less
    # splits: a real roast with unstamped events has no phase
    # at all, and its stored splits are 0/total sentinels,
    # so the fallback is gated on seededFromRoastLog.
    seeded = bool(doc.get('seededFromRoastLog'))
    stored = _d(doc.get('phases'))
    stored_sec = {'Drying': stored.get('dryingSec'),
                  'Maillard': stored.get('maillardSec'),
                  'Development': stored.get('developmentSec')}
    # HUNT-563 (polish round 78): seeded shares divided
    # by the raw totalSec, bypassing the HUNT-548
    # normalization (no Drop stamp to normalize from),
    # so splits summing past the total printed shares
    # over 100 percent in sum. With no event bounds the
    # splits sum is the only total that shape carries.
    if seeded and dry_t is None and fc_t is None \
            and drop_t is None:
        _split_sum = sum(
            float(v) for v in stored_sec.values()
            if _fin(v) is not None and float(v) > 0)
        if _split_sum > 0:
            total = _split_sum
    phases = {}
    rows = []
    entries = []
    for name, ta, tb, gain, ror in bounds:
        if ta is None or tb is None or tb <= ta:
            if seeded:
                s = stored_sec.get(name)
                if _fin(s) is not None \
                        and float(s) > 0:
                    dur = float(s)
                    entries.append((name, dur, None, None, None))
                    phases[name] = {'sec': dur,
                                    'sharePct': (dur * 100.0 / total)
                                    if total else None,
                                    'deltaF': None, 'rorFMin': None,
                                    'aucFMin': None}
            continue
        dur = tb - ta
        if gain is None:
            fa = _interp_pairs(points, float(ta))
            fb = _interp_pairs(points, float(tb))
            # Event temps are the recorded truth when present;
            # the curve interpolation is the fallback.
            ea = ev_temp('charge' if name == 'Drying' else
                         'dryEnd' if name == 'Maillard'
                         else 'fcStart')
            eb = ev_temp('dryEnd' if name == 'Drying' else
                         'fcStart' if name == 'Maillard'
                         else 'drop')
            if ea is not None:
                fa = ea
            if eb is not None:
                fb = eb
            gain = (fb - fa) if (fa is not None
                                 and fb is not None) else None
            ror = (gain / (dur / 60.0)) if gain is not None else None
        auc = _auc_range(points, float(ta), float(tb), float(base))
        phases[name] = {'sec': dur,
                        'sharePct': (dur * 100.0 / total)
                        if total else None,
                        'deltaF': gain, 'rorFMin': ror,
                        'aucFMin': auc}
        entries.append((name, dur, gain, ror, auc))
    # HUNT-63: the phase shares are largest remainder shares
    # of the shown durations, so they always sum to 100 on a
    # complete roast instead of 99 or 101 by independent
    # rounding.
    shares = core.shares_100([e[1] for e in entries], total)
    for (name, dur, gain, ror, auc), share in zip(entries,
                                                  shares):
        rows.append([name, _mmss(dur),
                     ('%d%%' % share) if share is not None else '--',
                     ('%+.0f F' % gain) if gain is not None
                     else '--',
                     ('%.1f F/min' % ror) if ror is not None
                     else '--',
                     ('%.0f' % auc) if auc is not None else '--'])
    # Cool phase: drop to cool end. HUNT-72: the Cool row used
    # to carry a share on a different basis (cool seconds over
    # the roast plus cool span), so the Share column summed to
    # 105 on batch 1042 (26/37/37 plus Cool 5) while the stats
    # line above it sums to 100. Cool is not a roast phase and
    # Artisan does not include it in the phase shares, so its
    # share cell reads '--' like its gain, RoR and AUC cells,
    # and the column now sums to 100.
    cool_sec = None
    cool_end = None
    sub = _d(_d(doc.get('artisan')).get('events'))
    if _fin(sub.get('coolEndSec')) is not None:
        cool_end = float(sub['coolEndSec'])
    elif points and drop_t is not None and points[-1][0] > drop_t:
        cool_end = float(points[-1][0])
    if cool_end is not None and drop_t is not None and cool_end > drop_t:
        cool_sec = cool_end - drop_t
        rows.append(['Cool', _mmss(cool_sec),
                     '--', '--', '--', '--'])
    # RoR at FC START from the one RoR implementation.
    fcs_ror = None
    if fc_t is not None and points:
        rors = core.compute_ror_series(points, core.ror_params(),
                                       offline=True)
        best = None
        for t, r in rors:
            if r is None:
                continue
            if best is None or abs(t - fc_t) < abs(best[0] - fc_t):
                best = (t, r)
        if best is not None:
            fcs_ror = best[1]
    total_ror = None
    drop_temp = ev_temp('drop')
    if (tp is not None and drop_t is not None and drop_temp is not None
            and drop_t > tp[0]):
        total_ror = (drop_temp - tp[1]) / ((drop_t - tp[0]) / 60.0)
    extra = {'phases': phases, 'fcsRor': fcs_ror,
             'totalRor': total_ror, 'coolSec': cool_sec}
    tp_text = ('%.0f F at %s' % (tp[1], _mmss(tp[0]))) if tp         else '--'
    return rows, tp_text, extra


def _press_log_attempt(rows, start_ms, end_ms, total_sec):
    """The saved roast's own press rows out of every row
    keyed by its batch number (HUNT-488, polish round
    70; HUNT-496, polish round 71).

    Press rows are keyed by batch number alone and the
    number is reused after an abort, a discard or a
    reset (HUNT-86), so one number can carry several
    attempts: an aborted attempt, the saved attempt, a
    foreign attempt under a restored or imported
    document, leftover rows from a deleted batch. The
    round 70 filter anchored on the row id of the last
    Charge press within 120 s of roastStart, and three
    shapes broke it. A Charge row the reconcile net
    inserted late carries a fresh id after every later
    press, so it became the boundary and filtered the
    whole saved attempt out. A backup restored onto a
    just aborted number admitted the aborted rows
    through the roastEnd plus 2 hours fallback window.
    And when the saved attempt's own Charge row was the
    one capture lost, the aborted attempt's Charge,
    inside the 120 s window on a quick abort and
    recharge, became the boundary and resurrected the
    aborted attempt.

    One segmentation covers all three. Rows order by
    press_counter, the press order truth (id is insert
    order, pressed_at is write time, and a reconcile
    insert is late on both); counterless legacy rows
    order by pressed_at after the counted ones. A
    Charge press opens an attempt, an Abort or Reset
    press closes one, and rows after a close open the
    next attempt even with no Charge row of their own,
    which is the lost saved Charge shape. The saved
    attempt is then the one that matches the document:
    a Charge pressed within 120 s of roastStart, a
    Drop whose offset matches the document total, a
    Drop pressed near roastEnd, Finish and Save rows,
    and presses overlapping the roast window all score,
    and an attempt carrying an Abort press never
    qualifies, because a saved roast was not aborted.
    Scoring the whole attempt, not filtering row by
    row, keeps a legit Finish or Save pressed long
    after roastEnd, while a foreign attempt pressed
    inside the old fallback window scores nothing that
    qualifies and stays out whole. No qualifying
    attempt reads as an empty press log, the truthful
    surface for a restore or import whose own presses
    were never captured here. No readable roastStart
    keeps the legacy all rows read. Kept rows return
    in the query's roast order, not press order.

    HUNT-502 (polish round 72): four shapes broke the
    scoring. A discarded finished attempt under a
    restored document a day older qualified on Drop
    offset plus Finish alone, with no press anywhere
    near the document window: an attempt with readable
    press times must overlap the window to qualify at
    all. A later foreign attempt tied the saved attempt
    and won on >=; the earlier attempt keeps a tie.
    Counterless legacy rows mixed into a counted attempt
    ordered after every counted row, so a counterless
    Charge or Fan fell out of its own attempt; they now
    join the attempt their press time belongs to. And
    an attempt that lost both Charge and Drop rows but
    kept Finish, Save and window overlap is the saved
    attempt, not an empty log.

    HUNT-506 (polish round 73): a counterless Charge,
    Abort or Reset pressed before an attempt's first
    counted press joined that attempt through the
    lo minus 120 s window, so a prior attempt's Abort
    poisoned the saved attempt and its Charge could
    resurrect it. Closing and starting rows before the
    first counted press do not join that attempt; they
    attach to the preceding attempt or stand alone.
    HUNT-507: the overlap window ran to roastEnd plus
    2 hours, so a foreign attempt pressed inside that
    tail qualified on overlap. Overlap now means a
    press inside the roast window proper, start minus
    120 s to end plus 120 s (a Charge near start or a
    Drop near end is inside that by construction);
    a late Finish or Save still rides along once the
    attempt qualifies on its in-window presses.
    HUNT-511 (polish round 74): a counterless Charge,
    Abort or Reset inside a counted attempt's range
    stands alone instead of joining it (a foreign
    Abort emptied the log); a counterless press inside
    the document window joins a sparse counted attempt
    even minutes before its first counted row; and an
    attempt with no Drop, Finish or Save row never
    qualifies, so a standalone counterless Charge
    cannot outscore the saved attempt.
    """
    if start_ms is None or not rows:
        return rows

    def order_key(row):
        counter = row.get('counter')
        try:
            counter = int(counter) if counter else 0
        except:
            counter = 0
        rid = row.get('id') or 0
        if counter > 0:
            return (0, counter, rid)
        return (1, row.get('at_ms') or 0, rid)

    def counter_of(row):
        try:
            return int(row.get('counter')) \
                if row.get('counter') else 0
        except:
            return 0

    counted = [row for row in rows if counter_of(row) > 0]
    counterless = [row for row in rows
                   if counter_of(row) <= 0]
    attempts = []
    current = None
    closed = True
    for row in sorted(counted or rows, key=order_key):
        if row['action'] == 'Charge' or current is None \
                or closed:
            current = []
            attempts.append(current)
            closed = False
        current.append(row)
        if row['action'] in ('Abort', 'Reset'):
            closed = True
    if counted and counterless:
        # HUNT-502: a counterless row joins the counted
        # attempt its press time belongs to: inside the
        # attempt's press time range, or just before it
        # (the counterless Charge shape). A closing row
        # after an attempt's last press does not join it,
        # so a foreign Reset cannot close the saved
        # attempt from outside. Unmatched rows form their
        # own attempt and score on their own.
        _ranges = []
        for attempt in attempts:
            times = [r.get('at_ms') for r in attempt
                     if r.get('at_ms') is not None]
            _ranges.append((min(times), max(times))
                           if times else None)
        for row in sorted(counterless, key=order_key):
            at_ms = row.get('at_ms')
            home = None
            home_dist = None
            if at_ms is not None:
                for attempt, _rng in zip(attempts,
                                         _ranges):
                    if _rng is None:
                        continue
                    lo, hi = _rng
                    eligible = False
                    if lo <= at_ms <= hi:
                        # HUNT-511 (polish round 74): a
                        # starting or closing row inside
                        # a counted attempt's range joined
                        # it at dist 0. A foreign
                        # counterless Abort mid window
                        # disqualified the saved attempt
                        # outright (empty press log), and
                        # a Charge or Reset appended
                        # inside the roast. None of the
                        # three can be the saved
                        # attempt's own press inside its
                        # range: Charge opens an attempt,
                        # Abort or Reset ends one, and
                        # the saved roast was neither
                        # aborted nor reset mid window.
                        # They stand alone, the HUNT-506
                        # rule extended inside the range.
                        if row['action'] in (
                                'Charge', 'Abort',
                                'Reset'):
                            continue
                        dist = 0
                    elif at_ms < lo:
                        # HUNT-506: a starting or closing
                        # row before the first counted
                        # press is not this attempt's;
                        # it belongs to the preceding
                        # attempt or stands alone.
                        if row['action'] in (
                                'Charge', 'Abort',
                                'Reset'):
                            continue
                        dist = lo - at_ms
                        # HUNT-511: a counterless press
                        # inside the document window
                        # belongs to the attempt even
                        # when the counted rows are
                        # sparse (only Drop, Finish and
                        # Save survived, so a Fan press
                        # near charge sat minutes
                        # before the first counted row
                        # and fell out of the log). The
                        # window gate keeps a prior
                        # attempt's presses, before
                        # start minus 120 s, out.
                        # HUNT-532 (polish round 76):
                        # eligibility and home choice
                        # are separate. The cap used to
                        # overwrite dist, so a counterless
                        # row minutes from the saved
                        # attempt and seconds from a
                        # foreign one tied at the cap and
                        # joined the earlier attempt.
                        # The actual distance chooses the
                        # home; the cap only admits.
                        if (dist > 120000
                                and at_ms
                                >= start_ms - 120000):
                            eligible = True
                    elif row['action'] == 'Charge':
                        # A Charge after an attempt starts
                        # the next one; it never joins
                        # the attempt before it.
                        continue
                    elif row['action'] in ('Abort',
                                           'Reset'):
                        # A closing row after an attempt
                        # joins it only when a later
                        # attempt follows, so it closes
                        # the preceding attempt instead
                        # of poisoning the saved one from
                        # outside (the HUNT-502 rule for
                        # a trailing foreign Reset).
                        if not any(
                                r is not None
                                and r[0] > at_ms
                                for r in _ranges):
                            continue
                        dist = at_ms - hi
                    else:
                        dist = at_ms - hi
                        # HUNT-520 (polish round 75): the
                        # HUNT-511 sparse cap was
                        # asymmetric. Counterless rows
                        # after the counted range fell
                        # out past 120 s, so a legacy
                        # Finish and Save pressed after a
                        # normal cooling wait left the
                        # log, and counted Charge plus
                        # Fan with counterless Drop,
                        # Finish and Save collapsed to a
                        # lone Drop under the ended
                        # gate. Mirror the cap on the
                        # after side, bounded to 30
                        # minutes past roastEnd so a
                        # later foreign attempt's rows
                        # stay out.
                        _win_end = end_ms \
                            if end_ms is not None \
                            else start_ms
                        if (dist > 120000
                                and at_ms
                                <= _win_end + 1800000
                                and lo
                                <= _win_end + 120000):
                            eligible = True
                    if (dist <= 120000 or eligible) \
                            and (home_dist is None
                                 or dist < home_dist):
                        home = attempt
                        home_dist = dist
            if home is not None:
                home.append(row)
            else:
                attempts.append([row])
    window_end = end_ms if end_ms is not None else start_ms
    best = None
    best_score = 0
    for attempt in attempts:
        actions = [row['action'] for row in attempt]
        if 'Abort' in actions:
            continue
        score = 0
        _scored = set()
        for row in attempt:
            at_ms = row.get('at_ms')
            if row['action'] == 'Charge' \
                    and at_ms is not None \
                    and abs(at_ms - start_ms) <= 120000 \
                    and 'charge' not in _scored:
                _scored.add('charge')
                score += 4
            if row['action'] == 'Drop':
                if total_sec is not None \
                        and row.get('t') is not None \
                        and 'drop_t' not in _scored:
                    try:
                        if abs(float(row['t'])
                               - float(total_sec)) <= 2:
                            _scored.add('drop_t')
                            score += 4
                    except:
                        pass
                if end_ms is not None \
                        and at_ms is not None \
                        and abs(at_ms - end_ms) <= 120000 \
                        and 'drop_at' not in _scored:
                    _scored.add('drop_at')
                    score += 2
            # HUNT-532: an Update Batch row is a save
            # surface press like Save Batch (HUNT-515);
            # it scored nothing, so an attempt whose
            # Finish and Save rows were lost but whose
            # Update survived could not qualify.
            if row['action'] in ('Finish', 'Save Batch',
                                 'Update Batch') \
                    and row['action'] not in _scored:
                _scored.add(row['action'])
                score += 1
            # HUNT-507: overlap is the roast window
            # proper, not roastEnd plus 2 hours.
            if at_ms is not None \
                    and start_ms - 120000 <= at_ms \
                    <= window_end + 120000 \
                    and 'overlap' not in _scored:
                _scored.add('overlap')
                score += 1
        # HUNT-502: overlap is a qualification, not just
        # a point, when press times are readable; Finish
        # plus Save plus overlap qualifies without Charge
        # or Drop; a tie keeps the earlier attempt.
        _overlap = 'overlap' in _scored
        _has_at = any(row.get('at_ms') is not None
                      for row in attempt)
        # HUNT-511 (polish round 74): a standalone
        # counterless Charge near roastStart (the
        # HUNT-506 shape) scored 5 and outscored the
        # saved attempt when its Drop row was lost and
        # it qualified only through Finish plus Save
        # plus overlap at 3, so the press log read the
        # lone Charge. A saved roast dropped, finished
        # and saved; an attempt showing none of Drop,
        # Finish or Save Batch is not its press log,
        # whatever it scores.
        _ended = any(a in actions for a in (
            'Drop', 'Finish', 'Save Batch',
            'Update Batch'))
        _qualifies = _ended and (score >= 4 or (
            _overlap and 'Finish' in _scored
            and ('Save Batch' in _scored
                 or 'Update Batch' in _scored)))
        if _has_at and not _overlap:
            _qualifies = False
        if _qualifies and score > best_score:
            best = attempt
            best_score = score
    if best is None:
        return []
    keep = set(id(row) for row in best)
    return [row for row in rows if id(row) in keep]


def detail_startup(self):
    core.apply_theme(self)
    """BatchDetail view onStartup: fill the view custom props from
    the staged document (DetailDocJson) and the captured presses
    (Events/SelectByBatch, named query)."""
    raw = system.tag.readBlocking([DETAIL_JSON])[0].value
    number = int(system.tag.readBlocking([SELECTED_TAG])[0].value or 0)
    self.view.custom.batchNumber = number
    # Polish round 43: the Saved Blends card in the
    # Calculator card refreshes on every detail open,
    # staged batch or not; a database built before the
    # round has no blend_recipes table, and the card
    # then reads empty instead of faulting the page
    # (the compare_startup stock guard shape).
    try:
        refresh_blends(self)
    except:
        pass
    if not raw:
        self.view.custom.titleText = 'No batch staged'
        # HUNT-388 (polish round 54): the unstaged reset is
        # complete, not just the title. This path used to
        # set the title and the analyzer and stop, so a
        # detail view that had already rendered a batch
        # kept showing that batch's subtitle, tiles, seed
        # note, events, metadata and presses after the
        # batch was deleted in another session and the
        # detail refresh re-ran this startup: the delete
        # unstages the tags (HUNT-332), but the view props
        # are this session's copy and only this path can
        # clear them. The values are the view's own
        # unstaged defaults.
        try:
            c = self.view.custom
            c.subText = ''
            c.dSeedNote = ''
            c.dPhases = ''
            c.dStatsLine = ''
            c.dBbp = ''
            for prop in ('dTotal', 'dDtr', 'dDropTemp',
                         'dLoss', 'dAuc', 'dSource', 'dTp',
                         'dFcsRor', 'dTotalRor', 'dCool',
                         'dDefectsLoss', 'dTotalLoss',
                         'dVolumeGain', 'dMoistureLoss',
                         'dOrganicLoss', 'dGreenDensity',
                         'dRoastedDensity', 'dYield',
                         'dSimilarity'):
                setattr(c, prop, '--')
            c.eventsDs = None
            c.metaDs = None
            c.pressDs = None
            c.analysisDs = None
            c.hasPresses = False
            c.segMode = 'x2'
            c.segSummary = ''
            c.segDs = None
            c.closestText = ''
            c.closestNumber = 0
        except Exception:
            pass
        # HUNT-360 (polish round 51): an unstaged detail
        # page clears the analyzer readout, which otherwise
        # keeps the last staged batch's values.
        try:
            _detail_analyzer_clear()
        except Exception:
            pass
        return
    try:
        doc = system.util.jsonDecode(raw)
    except:
        # HUNT-203 (polish round 28): bare except, see
        # _detail_reference_lines; a brace-malformed
        # staged document threw a Java JSONException
        # out of this startup before any prop was set.
        doc = {}
    # HUNT-197 (polish round 27): the staged document is
    # decoded here directly, so it gets the same defensive
    # reads as the library consumers (_dict_or members,
    # finite totals, HUNT-199); a malformed staged
    # document must not throw the view startup.
    if not isinstance(doc, dict):
        doc = {}
    meta = _dict_or(doc.get('metadata'))
    phases = _dict_or(doc.get('phases'))
    calculator_seed(doc)
    # HUNT-203 (polish round 28): a staged document that
    # reads as empty (foreign or corrupt) has no
    # batchNumber of its own; the header falls back to
    # the selected batch number instead of printing
    # 'Batch None'.
    # HUNT-228 (polish round 33): the bean name reads
    # through _text; a container stored as the name
    # printed here as its Python repr.
    # HUNT-249 (polish round 36): the batch number reads
    # through _scalar_or for the same reason; a container
    # batchNumber is truthy, so the HUNT-203 fallback
    # never applied and the title printed 'Batch ['x']',
    # the surface HUNT-244 fixed for the HTML summary
    # but missed here. A container reads as absent and
    # the selected number applies.
    self.view.custom.titleText = 'Batch %s - %s' % (
        _scalar_or(doc.get('batchNumber')) or number,
        _text(doc.get('beanName')))
    # HUNT-205 (polish round 29): the tile values below
    # trusted the stored types the way the summary
    # builder did (HUNT-204): a string numeric raised on
    # the % formats, a string phase seconds raised in
    # shares_100, and a numeric roastStart raised on
    # this slice. Every formatted value now follows the
    # finite pattern the total already uses in this same
    # function: it formats when it reads as a finite
    # number and reads as the missing marker otherwise.
    _rs = doc.get('roastStart')
    if not isinstance(_rs, basestring):
        _rs = ''
    # HUNT-234 (polish round 34): the subtitle's roastDegree
    # reads through _text too; a container stored there
    # printed its Python repr inside the subtitle.
    self.view.custom.subText = '%s - %s' % (
        _rs[:16].replace('T', ' '),
        _text(doc.get('roastDegree')))
    # HUNT-24 (polish round 2 hunt): a seeded stub batch carries
    # a seedNote in its document (HUNT-16); surface it on the
    # detail page so the stub analytics are not read as a real
    # roast. Empty for normal batches, and the label hides.
    # HUNT-234 (polish round 34): the seedNote reads through
    # _text like the title and tables (HUNT-228); a container
    # stored here printed its Python repr in the header.
    self.view.custom.dSeedNote = _text(doc.get('seedNote'))
    _tv = doc.get('totalSec')
    self.view.custom.dTotal = _mmss(
        float(_tv) if core._finite(_tv) else None)
    _fc_present = _fc_start_present(doc)
    _dry_present = _dry_end_present(doc)
    self.view.custom.dDtr = ('%.1f%%' % float(phases['dtrPct'])
                             if _fc_present
                             and core._finite(phases.get('dtrPct'))
                             else '--')
    dt = doc.get('dropTempF')
    self.view.custom.dDropTemp = ('%.0f F' % float(dt)) \
        if core._finite(dt) else '--'
    loss = doc.get('weightLossPct')
    self.view.custom.dLoss = ('%.1f%%' % float(loss)) \
        if core._finite(loss) else '--'
    auc = doc.get('auc')
    # HUNT-376 (polish round 53): one decimal, matching
    # the CSV header and the live Summary readout; the
    # whole number here read 1 for a batch whose export
    # says 1.2.
    self.view.custom.dAuc = ('%.1f' % float(auc)) \
        if core._finite(auc) else '--'
    # HUNT-234 (polish round 34): through _text, as above; a
    # non-string source reads as the '--' missing marker.
    self.view.custom.dSource = _text(doc.get('source')) \
        or '--'
    _tot = float(doc['totalSec']) \
        if core._finite(doc.get('totalSec')) else 0.0
    # HUNT-504 and HUNT-508 (polish round 73): the
    # display durations gate on the stamps, beside the
    # HUNT-498 FC Start gate. No Dry End and no FC
    # Start: Drying closed at Drop, so it reads the
    # total and Maillard is absent. No Dry End with FC
    # Start stamped: Dry and Mai are absent and Dev is
    # real. The stored splits are unchanged.
    def _stored_sec(key):
        v = phases.get(key)
        return float(v) if core._finite(v) else None
    if _dry_present:
        _disp = [_stored_sec('dryingSec'),
                 _stored_sec('maillardSec'),
                 _stored_sec('developmentSec')
                 if _fc_present else None]
    elif _fc_present:
        _disp = [None, None,
                 _stored_sec('developmentSec')]
    else:
        _disp = [_tot if _tot > 0 else None, None, None]
    self.view.custom.dPhases = (
        'Drying %s - Maillard %s - Development %s' % (
            _mmss(_disp[0]) or '--:--',
            _mmss(_disp[1]) or '--:--',
            _mmss(_disp[2]) or '--:--'))
    # Statistics summary line (Tier 3 item 19): the same phase
    # values in the compact under chart form, percents of the
    # total roast time. No new math: the phase seconds and the
    # DTR percent come straight from the document phases block.
    # HUNT-63: the three shares are largest remainder shares
    # of the stored phase splits, so they always sum to 100
    # instead of 99 or 101 by independent rounding.
    # HUNT-504/508: shares run over the display
    # durations above, absent phases as 0.
    _shares = core.shares_100(
        [d if d is not None else 0.0 for d in _disp], _tot)

    def _share(idx, sec):
        if not _tot or sec is None:
            return '--'
        v = _shares[idx]
        return ('%d%%' % v) if v is not None else '--'
    def _ms(sec):
        # Polish round 1 item 5: a phase the document does not
        # have reads --:--, matching its -- share, never 0:00.
        # HUNT-205: a stored value that does not read as a
        # finite number is the same missing case.
        if not core._finite(sec):
            return '--:--'
        sec = int(max(0, float(sec)))
        return '%d:%02d' % (sec // 60, sec % 60)
    _sep = u' \u00b7 '  # HUNT-605
    self.view.custom.dStatsLine = _sep.join([
        'Dry %s %s' % (_ms(_disp[0]),
                       _share(0, _disp[0])),
        'Mai %s %s' % (_ms(_disp[1]),
                       _share(1, _disp[1])),
        'Dev %s %s' % (_ms(_disp[2]),
                       _share(2, _disp[2])),
        'DTR %s' % (('%.0f%%' % float(phases['dtrPct']))
                    if _fc_present
                    and core._finite(phases.get('dtrPct'))
                    else '--')])
    pts = []
    try:
        sds = _run(NQ_SERIES_SELECT, {'batch_number': number})
        for r in range(sds.rowCount):
            bt = sds.getValueAt(r, 'bean_temp_f')
            if bt is not None:
                pts.append((float(sds.getValueAt(r,
                                                 't_offset_sec')),
                            float(bt)))
    except:
        # HUNT-431 (polish round 61): bare except; a
        # faulted series query throws a Java throwable
        # (HUNT-36) and killed the whole detail startup
        # mid init, leaving the props set before this
        # block live and everything after it unset. The
        # designed fallback is the empty point list.
        pts = []
    pts.sort()
    # Detail chart span (polish round 2 item 6, moved in
    # round 3): the span floor at DETAIL_MIN_SPAN_SEC used
    # to bind the axis max through a detailMaxMs custom
    # prop; on the category axis the padded grid
    # stage_detail builds carries the span itself, and the
    # view's axis max is simply auto.
    seg_rows, tp_text, extra = _phase_analysis(doc, pts)
    self.view.custom.analysisDs = system.dataset.toDataSet(
        ['phase', 'time', 'share', 'gain', 'avgRor', 'auc'],
        seg_rows)
    self.view.custom.dTp = tp_text
    fcs = extra.get('fcsRor')
    self.view.custom.dFcsRor = ('%.1f F/min' % fcs)         if fcs is not None else '--'
    tror = extra.get('totalRor')
    self.view.custom.dTotalRor = ('%.1f F/min' % tror)         if tror is not None else '--'
    cool = extra.get('coolSec')
    self.view.custom.dCool = _mmss(cool)         if cool is not None else '--'
    lossd = _dict_or(doc.get('loss')) or loss_yield_density(meta)
    def _pct(key):
        v = lossd.get(key)
        return ('%.1f%%' % float(v)) if core._finite(v) else '--'
    def _dens(key):
        v = lossd.get(key)
        return ('%.0f g/L' % float(v)) if core._finite(v) else '--'
    self.view.custom.dDefectsLoss = _pct('defectsLossPct')
    self.view.custom.dTotalLoss = _pct('totalLossPct')
    self.view.custom.dVolumeGain = _pct('volumeGainPct')
    self.view.custom.dMoistureLoss = _pct('moistureLossPct')
    self.view.custom.dOrganicLoss = _pct('organicLossPct')
    self.view.custom.dGreenDensity = _dens('greenDensityGL')
    self.view.custom.dRoastedDensity = _dens('roastedDensityGL')
    yld = lossd.get('totalYieldPct')
    self.view.custom.dYield = ('%.1f%%' % float(yld))         if core._finite(yld) else '--'
    # BT similarity against the currently staged ghost
    # (Tier 2 item 10b), when the ghost carries a drop time.
    sim = None
    try:
        bg_pairs = core.background_points()
        bg_drop = system.tag.readBlocking(
            [core.BACKGROUND_DROP_TAG])[0].value
        evs = doc.get('events') or {}
        drop_ev = evs.get('drop') or {}
        dry_ev = evs.get('dryEnd') or {}
        if bg_pairs and bg_drop is not None and float(bg_drop) >= 0:
            sim = bt_similarity(pts, drop_ev.get('t'), bg_pairs,
                                float(bg_drop), dry_ev.get('t'))
    except Exception:
        sim = None
    self.view.custom.dSimilarity = ('%.1f F RMSE' % sim)         if sim is not None else '--'
    # Between batch line (Tier 3 item 20): one line carrying
    # the four BBP values when the document has them, and an
    # empty string when it does not, so batches with no
    # preceding drop show nothing.
    _bbp_doc = _dict_or(doc.get('bbp'))
    if _bbp_doc:
        # HUNT-98: the line now names the bottom time from
        # the saved bbp subdocument (bottom_sec, restored to
        # the document by the same fix), so the detail page
        # shows when the bottom happened, not just how hot
        # it was. Older saved batches carry no bottom_sec
        # and read '--' here, which is the honest gap, not
        # a measured time.
        # HUNT-224 (polish round 33): _dict_or guards the
        # container shape only; the values inside were
        # converted bare (float() on the temps and RoRs,
        # _mmss's int() on the times), so one junk scalar
        # in the stored bbp ('abc', a list) raised out of
        # this startup and the page rendered its empty
        # shell, the HUNT-205 failure shape one member
        # later. Every value now reads through the finite
        # pattern the rest of this function uses: an
        # unreadable temp or RoR reads as 0 and an
        # unreadable time as the '--' marker, while a
        # numeric string still coerces (the HUNT-204 rule).
        _bt = _bbp_doc.get('bottom_temp_f')
        _ri = _bbp_doc.get('ror_in_f_min')
        _ro = _bbp_doc.get('ror_out_f_min')
        _ts = _bbp_doc.get('time_sec')
        _bs = _bbp_doc.get('bottom_sec')
        self.view.custom.dBbp = (
            'Between batch (BBP): %s, bottom %.0f F at %s, '
            'RoR in %.1f F/min, RoR out %.1f F/min' % (
                _mmss(_ts if core._finite(_ts) else None)
                or '--',
                float(_bt) if core._finite(_bt) else 0.0,
                _mmss(_bs if core._finite(_bs) else None)
                or '--',
                float(_ri) if core._finite(_ri) else 0.0,
                float(_ro) if core._finite(_ro) else 0.0))
    else:
        self.view.custom.dBbp = ''
    # HUNT-609 (polish round 82): event RoR from the
    # offline RoR series at each event time.
    _ev_rors = core.compute_ror_series(
        pts, core.ror_params(), offline=True)
    _ev_ror_pairs = [(t, r) for t, r in _ev_rors
                     if r is not None]
    def _ev_ror(t):
        if not core._finite(t):
            return '--'
        v = core.interp_at(_ev_ror_pairs, float(t))
        return ('%.1f' % v) if v is not None else '--'
    ev_rows = []
    # HUNT-197: the events table reads each entry the
    # same defensive way as stage_detail; an unreadable
    # entry is skipped and an unreadable time or temp
    # reads as the missing markers.
    events = _dict_or(doc.get('events'))
    for key, lbl in (('charge', 'Charge'), ('dryEnd', 'Dry End'),
                     ('fcStart', 'FC Start'), ('fcEnd', 'FC End'),
                     ('scStart', 'SC Start'), ('scEnd', 'SC End'),
                     ('drop', 'Drop')):
        e = events.get(key)
        # HUNT-519: negative stamp, no events table row
        # (it read Dry End 00:00 with its temp while
        # the phase story read it absent).
        if isinstance(e, dict) and not (
                core._finite(e.get('t'))
                and float(e['t']) < 0):
            _tf = e.get('tempF')
            ev_rows.append([lbl,
                            _mmss(e.get('t')
                                  if core._finite(e.get('t'))
                                  else None),
                            # HUNT-261 (polish round 39):
                            # core._finite accepts a numeric
                            # string, so the guard passed and
                            # the % format then applied to the
                            # raw string and raised TypeError,
                            # killing this startup. The temp
                            # formats through float(), like
                            # the dDropTemp site above.
                            ('%.0f F' % float(_tf))
                            if core._finite(_tf) else '--',
                            _ev_ror(e.get('t'))])
    _custom = events.get('custom')
    if isinstance(_custom, list):
        for c in _custom:
            if not isinstance(c, dict):
                continue
            # HUNT-519: negative custom stamp, no row.
            if core._finite(c.get('t')) \
                    and float(c['t']) < 0:
                continue
            _tf = c.get('tempF')
            # HUNT-224 (polish round 33): the name reads
            # through _text; a container stored as a
            # custom event name raised TypeError out of
            # the toDataSet below (Unable to convert row
            # to type String) and killed this startup,
            # the same empty shell as the bbp site above.
            ev_rows.append([_text(c.get('name')) or 'Custom',
                            _mmss(c.get('t')
                                  if core._finite(c.get('t'))
                                  else None),
                            ('%.0f F' % float(_tf))
                            if core._finite(_tf) else '--',
                            _ev_ror(c.get('t'))])
    self.view.custom.eventsDs = system.dataset.toDataSet(
        ['event', 'time', 'temp', 'ror'], ev_rows)
    # HUNT-607/610: segment fit (default x2) and
    # closest prior batch for the Summary card.
    try:
        segment_fit_select(self, 'x2')
    except:
        pass
    try:
        _cn, _crmse = closest_prior_batch(doc, pts,
                                          _ev_rors)
    except:
        _cn, _crmse = (None, None)
    self.view.custom.closestNumber = _cn or 0
    self.view.custom.closestText = (
        'Closest prior: batch %d (RMSE %.1f)'
        % (_cn, _crmse)) if _cn else \
        'Closest prior: none found'
    meta_rows = []
    for m in core.FORM_MEMBERS:
        # HUNT-228 (polish round 33): a container stored
        # in a metadata member printed here as its Python
        # repr (str() on a list); it reads as unrecorded
        # and the row is skipped, the summary export's
        # rule. A scalar passes through unicode(), the
        # HUNT-165 rule.
        _mv = _scalar_or(meta.get(m))
        if _mv in (None, ''):
            continue
        # HUNT-371 (polish round 53): the field column
        # reads the form label, not the raw member name,
        # and a defect flag (a FORM_BOOLS member) shows
        # only when set, as 'Yes', instead of printing
        # True and False down the table.
        if m in core.FORM_BOOLS:
            if _mv:
                meta_rows.append([core.form_label(m), 'Yes'])
        else:
            meta_rows.append([core.form_label(m),
                              unicode(_mv)])
    self.view.custom.metaDs = system.dataset.toDataSet(
        ['field', 'value'], meta_rows)
    press_rows = []
    try:
        pds = _run(NQ_EVENTS_SELECT, {'batch_number': number})
        try:
            _cols = list(pds.columnNames)
        except:
            _cols = []
        raw_press = []
        for r in range(pds.rowCount):
            _at = pds.getValueAt(r, 'pressed_at')
            raw_press.append({
                'id': pds.getValueAt(r, 'id'),
                'action': pds.getValueAt(r, 'action'),
                't': pds.getValueAt(r, 't_offset_sec'),
                'tempF': pds.getValueAt(r, 'bean_temp_f'),
                'fan': pds.getValueAt(r, 'fan_level'),
                'heat': pds.getValueAt(r, 'heat_level'),
                'at': _at,
                'at_ms': (system.date.toMillis(_at)
                          if _at is not None else None),
                # HUNT-496: the press order truth for
                # attempt segmentation. A query built
                # before this round carries no counter
                # column; those rows segment by
                # pressed_at instead of faulting here.
                'counter': (pds.getValueAt(
                    r, 'press_counter')
                    if 'press_counter' in _cols else None)})
        # HUNT-488 (polish round 70) and HUNT-496
        # (polish round 71): only the saved attempt's
        # rows belong in this log; _press_log_attempt
        # segments the number's attempts and picks the
        # one matching the document.
        start_dt = _parse_ts(doc.get('roastStart'))
        if start_dt is not None and raw_press:
            start_ms = system.date.toMillis(start_dt)
            end_dt = _parse_ts(doc.get('roastEnd'))
            end_ms = (system.date.toMillis(end_dt)
                      if end_dt is not None else None)
            _total = doc.get('totalSec')
            total_sec = (float(_total)
                         if core._finite(_total) else None)
            if end_ms is None and total_sec is not None:
                end_ms = start_ms + int(total_sec * 1000)
            raw_press = _press_log_attempt(
                raw_press, start_ms, end_ms, total_sec)
        for row in raw_press:
            press_rows.append([
                row['action'], _mmss(row['t']),
                row['tempF'], row['fan'], row['heat']])
    except:
        # HUNT-431 (polish round 61): bare except, the
        # series read above; a faulted events query left
        # hasPresses unset instead of taking the empty
        # fallback.
        press_rows = []
    self.view.custom.pressDs = system.dataset.toDataSet(
        ['action', 'time', 'tempF', 'fan', 'heat'], press_rows)
    self.view.custom.hasPresses = len(press_rows) > 0


# ------------------------------------------------------- segment analysis
# HUNT-607 (polish round 82): Artisan segment analysis
# with curve fits on BatchDetail (analysisfitCurves,
# curveSimilarity2, lnRegression in the Artisan
# source). Pure functions over stored points; the
# view state lives in BatchDetail custom props.

def _solve_linear(matrix, rhs):
    n = len(rhs)
    a = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n),
                  key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-12:
            return None
        a[col], a[piv] = a[piv], a[col]
        div = a[col][col]
        a[col] = [x / div for x in a[col]]
        for r in range(n):
            if r != col and a[r][col]:
                factor = a[r][col]
                a[r] = [x - factor * y
                        for x, y in zip(a[r], a[col])]
    return [a[i][n] for i in range(n)]


def _poly_fit(points, degree):
    """Least squares polynomial with time centered
    and scaled; returns (coeffs, center, scale)."""
    ts = [p[0] for p in points]
    center = sum(ts) / len(ts)
    scale = max(1.0, (max(ts) - min(ts)) / 2.0)
    n = degree + 1
    matrix = [[0.0] * n for _ in range(n)]
    rhs = [0.0] * n
    for t, v in points:
        x = (t - center) / scale
        powers = [x ** k for k in range(2 * degree + 1)]
        for i in range(n):
            rhs[i] += v * powers[i]
            for j in range(n):
                matrix[i][j] += powers[i + j]
    coeffs = _solve_linear(matrix, rhs)
    if coeffs is None:
        return None
    return (coeffs, center, scale)


def _poly_value(fit, t):
    coeffs, center, scale = fit
    x = (t - center) / scale
    return sum(c * x ** k
               for k, c in enumerate(coeffs))


def _poly_ror(fit, t):
    coeffs, center, scale = fit
    x = (t - center) / scale
    return 60.0 / scale * sum(
        k * c * x ** (k - 1)
        for k, c in enumerate(coeffs) if k)


def _ln_fit(points):
    """a * log(b * t + c) + d by damped
    Gauss-Newton, multi-start over b, capped
    iterations; (a, b, c, d, t0) or None."""
    import math
    t0 = points[0][0]
    pts = [(t - t0 + 60.0, v) for t, v in points]
    best = None
    for b0 in (0.001, 0.01, 0.05):
        fit = _ln_fit_start(pts, b0)
        if fit is None:
            continue
        sse = 0.0
        for t, v in pts:
            arg = fit[1] * t + fit[2]
            if arg <= 0:
                sse = None
                break
            r = fit[0] * math.log(arg) + fit[3] - v
            sse += r * r
        if sse is not None and (best is None
                                or sse < best[0]):
            best = (sse, fit)
    if best is None:
        return None
    a, b, c, d = best[1]
    return (a, b, c, d, t0)


def _ln_fit_start(pts, b0):
    import math
    a = max(10.0, pts[-1][1] - pts[0][1])
    b = b0
    c = 1.0
    d = pts[0][1] - a * math.log(b * pts[0][0] + c)
    def sse_of(a, b, c, d):
        total = 0.0
        for t, v in pts:
            arg = b * t + c
            if arg <= 0:
                return None
            r = a * math.log(arg) + d - v
            total += r * r
        return total
    cur = sse_of(a, b, c, d)
    if cur is None:
        return None
    lam = 1e-3
    for _step in range(60):
        jtj = [[0.0] * 4 for _i in range(4)]
        jtr = [0.0] * 4
        for t, v in pts:
            arg = b * t + c
            if arg <= 0:
                return None
            r = a * math.log(arg) + d - v
            jac = [math.log(arg), a * t / arg,
                   a / arg, 1.0]
            for i in range(4):
                jtr[i] += jac[i] * r
                for j in range(4):
                    jtj[i][j] += jac[i] * jac[j]
        improved = False
        for _try in range(12):
            damped = [row[:] for row in jtj]
            for i in range(4):
                damped[i][i] += lam * (jtj[i][i] or 1.0)
            delta = _solve_linear(
                damped, [-v for v in jtr])
            if delta is None:
                lam *= 10.0
                continue
            na, nb, nc, nd = (a + delta[0],
                              b + delta[1],
                              c + delta[2],
                              d + delta[3])
            if nb <= 0:
                lam *= 10.0
                continue
            nsse = sse_of(na, nb, nc, nd)
            if nsse is not None and nsse < cur:
                a, b, c, d = na, nb, nc, nd
                done = cur - nsse < 1e-9
                cur = nsse
                lam = max(1e-9, lam * 0.3)
                improved = True
                if done:
                    return (a, b, c, d)
                break
            lam *= 10.0
            if lam > 1e12:
                break
        if not improved:
            break
    if b <= 0 or not core._finite(a + b + c + d):
        return None
    return (a, b, c, d)


def _ln_value(fit, t):
    import math
    a, b, c, d, t0 = fit
    arg = b * (t - t0 + 60.0) + c
    if arg <= 0:
        return None
    return a * math.log(arg) + d


def _ln_ror(fit, t):
    a, b, c, d, t0 = fit
    arg = b * (t - t0 + 60.0) + c
    if arg <= 0:
        return None
    return 60.0 * a * b / arg


def _segment_interval(doc, points):
    events = _dict_or(doc.get('events'))
    def _t(key):
        e = events.get(key)
        if isinstance(e, dict) and core._finite(
                e.get('t')) and float(e['t']) >= 0:
            return float(e['t'])
        return None
    drop = _t('drop')
    if drop is None:
        return None
    dry = _t('dryEnd')
    fc = _t('fcStart')
    if dry is not None and dry < drop:
        start = dry
    elif fc is not None:
        start = max(0.0, fc - 120.0)
    else:
        tp = _dict_or(doc.get('turningPoint'))
        start = float(tp['t']) if core._finite(
            tp.get('t')) else 0.0
    return (start, drop)


def _ror_segments(rors):
    """Artisan sign run segmentation of the RoR
    series with merge thresholds: a segment whose
    RoR swing is under 1.08 F/min or whose duration
    is under 3x the median sample interval merges
    into its neighbor."""
    pts = [(t, r) for t, r in rors if r is not None]
    if len(pts) < 3:
        return []
    intervals = sorted(
        pts[i + 1][0] - pts[i][0]
        for i in range(len(pts) - 1))
    median = intervals[len(intervals) // 2] or 1.0
    runs = []
    start = 0
    sign = 0
    for i in range(1, len(pts)):
        delta = pts[i][1] - pts[i - 1][1]
        s = 1 if delta > 0 else (-1 if delta < 0 else 0)
        if s and sign and s != sign:
            runs.append([start, i - 1])
            start = i - 1
            sign = s
        elif s:
            sign = s
    runs.append([start, len(pts) - 1])
    def _swing(run):
        vals = [pts[i][1]
                for i in range(run[0], run[1] + 1)]
        return max(vals) - min(vals)
    def _dur(run):
        return pts[run[1]][0] - pts[run[0]][0]
    changed = True
    while changed and len(runs) > 1:
        changed = False
        for i, run in enumerate(runs):
            if _swing(run) < 1.08 or _dur(run) < 3 * median:
                if i == 0:
                    runs[1][0] = run[0]
                else:
                    runs[i - 1][1] = run[1]
                runs.pop(i)
                changed = True
                break
    rows = []
    for run in runs:
        seg = pts[run[0]:run[1] + 1]
        dur = seg[-1][0] - seg[0][0]
        if dur <= 0:
            continue
        area = 0.0
        for i in range(len(seg) - 1):
            t0, r0 = seg[i]
            t1, r1 = seg[i + 1]
            chord0 = seg[0][1] + (seg[-1][1]
                                  - seg[0][1]) * (
                t0 - seg[0][0]) / dur
            chord1 = seg[0][1] + (seg[-1][1]
                                  - seg[0][1]) * (
                t1 - seg[0][0]) / dur
            area += (abs(r0 - chord0)
                     + abs(r1 - chord1)) / 2.0 * (t1 - t0)
        rows.append([
            _mmss(seg[0][0]), _mmss(dur),
            '%.1f' % max(r for _t, r in seg),
            '%.1f' % _swing(run),
            '%.2f' % (area / dur)])
    return rows


def segment_analysis(doc, points, rors, mode='x2',
                     ghost_points=None,
                     ghost_rors=None):
    """Segment fit summary for BatchDetail.
    Returns dict with summary text, segment rows,
    fit pairs and the interval, truthful notes for
    short curves, no Drop, no ghost and fit
    failure."""
    import math
    interval = _segment_interval(doc, points)
    if interval is None:
        return {'summary': 'Segment fit needs a Drop '
                'stamp.', 'rows': [], 'fit': [],
                'interval': None}
    start, end = interval
    pts = [(t, v) for t, v in points
           if start <= t <= end]
    rr = [(t, r) for t, r in rors
          if start <= t <= end and r is not None]
    if len(pts) < 20:
        return {'summary': 'Segment fit needs at '
                'least 20 samples between %s and %s.'
                % (_mmss(start), _mmss(end)),
                'rows': [], 'fit': [],
                'interval': interval}
    fit_fn = None
    ror_fn = None
    label = mode
    if mode in ('x2', 'x3'):
        fit = _poly_fit(pts, 2 if mode == 'x2' else 3)
        if fit is not None:
            fit_fn = lambda t: _poly_value(fit, t)
            ror_fn = lambda t: _poly_ror(fit, t)
    elif mode == 'ln':
        fit = _ln_fit(pts)
        if fit is not None:
            fit_fn = lambda t: _ln_value(fit, t)
            ror_fn = lambda t: _ln_ror(fit, t)
    elif mode == 'ghost':
        if not ghost_points:
            return {'summary': 'No ghost staged. Use '
                    'Use as Ghost on a batch first.',
                    'rows': _ror_segments(rr),
                    'fit': [], 'interval': interval}
        fit_fn = lambda t: core.interp_at(
            ghost_points, t)
        ror_fn = lambda t: core.interp_at(
            [(t2, r) for t2, r in (ghost_rors or [])
             if r is not None], t)
    if fit_fn is None:
        return {'summary': '%s fit did not converge '
                'on this curve.' % label,
                'rows': _ror_segments(rr), 'fit': [],
                'interval': interval}
    pairs = []
    se_bt = 0.0
    n_bt = 0
    mean_bt = sum(v for _t, v in pts) / len(pts)
    ss_tot = sum((v - mean_bt) ** 2 for _t, v in pts)
    for t, v in pts:
        fv = fit_fn(t)
        if fv is None or not core._finite(fv):
            continue
        pairs.append((t, fv))
        se_bt += (v - fv) ** 2
        n_bt += 1
    if not n_bt:
        return {'summary': '%s fit has no overlap '
                'with this curve.' % label,
                'rows': _ror_segments(rr), 'fit': [],
                'interval': interval}
    rmse_bt = math.sqrt(se_bt / n_bt)
    r2 = 1.0 - se_bt / ss_tot if ss_tot > 0 else 0.0
    se_ror = 0.0
    n_ror = 0
    for t, r in rr:
        fv = ror_fn(t) if ror_fn else None
        if fv is None or not core._finite(fv):
            continue
        se_ror += (r - fv) ** 2
        n_ror += 1
    rmse_ror = math.sqrt(se_ror / n_ror) if n_ror else None
    events = _dict_or(doc.get('events'))
    fc = events.get('fcStart')
    fc_delta = None
    if isinstance(fc, dict) and core._finite(fc.get('t')):
        actual = core.interp_at(rr, float(fc['t']))
        fitted = ror_fn(float(fc['t'])) if ror_fn else None
        if actual is not None and fitted is not None:
            fc_delta = fitted - actual
    summary = ('%s %s-%s: RMSE BT %.1f F, RoR %s, '
               'R2 %.3f%s' % (
                   label, _mmss(start), _mmss(end),
                   rmse_bt,
                   ('%.1f' % rmse_ror)
                   if rmse_ror is not None else '--',
                   r2,
                   (', RoR at FC %+.1f' % fc_delta)
                   if fc_delta is not None else ''))
    return {'summary': summary,
            'rows': _ror_segments(rr), 'fit': pairs,
            'interval': interval,
            'rmseBt': rmse_bt, 'rmseRor': rmse_ror,
            'r2': r2, 'fcDelta': fc_delta}


def _detail_doc_points():
    raw = system.tag.readBlocking([DETAIL_JSON])[0].value
    doc = {}
    if raw:
        try:
            doc = system.util.jsonDecode(raw)
        except:
            doc = {}
    if not isinstance(doc, dict):
        doc = {}
    points, rors = _detail_points()
    return doc, points, rors


def segment_fit_select(self, mode):
    """BatchDetail segment fit buttons (HUNT-607):
    recompute in the chosen mode, publish the
    summary and segment rows to view props, and
    rewrite the DetailDS fit column."""
    doc, points, rors = _detail_doc_points()
    ghost = core.background_points()
    ghost_rors = core.compute_ror_series(
        ghost, core.ror_params(), offline=True) \
        if ghost else []
    result = segment_analysis(
        doc, points, rors, mode, ghost, ghost_rors)
    c = self.view.custom
    c.segMode = mode
    c.segSummary = result['summary']
    c.segDs = system.dataset.toDataSet(
        ['start', 'dur', 'max', 'swing', 'abc'],
        result['rows'])
    _write_detail_fit(result['fit'])
    return result


def _write_detail_fit(pairs):
    ds = system.tag.readBlocking([DETAIL_DS])[0].value
    if ds is None:
        return
    cols = list(ds.columnNames)
    placed = {}
    for t, v in pairs or []:
        placed[core.grid_bucket(t)] = v
    rows = []
    for r in range(ds.rowCount):
        row = [ds.getValueAt(r, col) for col in cols]
        sec = ds.getValueAt(r, 't_sec')
        fit = placed.get(int(sec)) if sec is not None \
            else None
        if 'fit' in cols:
            row[cols.index('fit')] = fit
        else:
            row.append(fit)
        rows.append(row)
    if 'fit' not in cols:
        cols = cols + ['fit']
    system.tag.writeBlocking(
        [DETAIL_DS],
        [system.dataset.toDataSet(cols, rows)])


def closest_prior_batch(doc, points, rors):
    """HUNT-610: same bean prior batch nearest by
    BT plus RoR RMSE over the segment interval,
    at most 8 candidates. Returns (number, rmse)
    or (None, None)."""
    import math
    bean = _text(doc.get('beanName')) or _text(
        _dict_or(doc.get('metadata')).get('BeanName'))
    key = core.bean_identity_key(bean)
    interval = _segment_interval(doc, points)
    if not key or interval is None:
        return (None, None)
    start, end = interval
    mine = [(t, v) for t, v in points
            if start <= t <= end]
    my_ror = [(t, r) for t, r in rors
              if start <= t <= end and r is not None]
    if len(mine) < 20:
        return (None, None)
    current = _batch_number_or_none(
        doc.get('batchNumber'))
    ds = _run(NQ_SELECT_ALL)
    suffix = ' (short record)'
    best = (None, None)
    tried = 0
    for r in range(ds.rowCount):
        if tried >= 8:
            break
        number = ds.getValueAt(r, 'batch_number')
        if current is not None and int(number) == current:
            continue
        name = ds.getValueAt(r, 'bean_name')
        if not isinstance(name, basestring):
            continue
        stripped = name[:-len(suffix)] \
            if name.endswith(suffix) else name
        # SelectAll appends the suffix for seeded
        # rows, so a seeded literal suffix name
        # arrives doubled; the prefilter allows both.
        stripped2 = stripped[:-len(suffix)] \
            if stripped.endswith(suffix) else stripped
        if key not in (
                core.bean_identity_key(name),
                core.bean_identity_key(stripped),
                core.bean_identity_key(stripped2)):
            continue
        batch = get_batch(number)
        if batch is None:
            continue
        cdoc = _dict_or(batch.get('document'))
        effective = stripped if (
            name.endswith(suffix)
            and _text(cdoc.get('seedNote'))) else name
        if core.bean_identity_key(effective) != key:
            continue
        tried += 1
        rows = _series_rows(number)
        cpts = [(float(x['t']), float(x['bt']))
                for x in rows
                if x['t'] is not None
                and _bt_reading(x['bt'])]
        if len(cpts) < 20:
            continue
        crors = core.compute_ror_series(
            cpts, core.ror_params(), offline=True)
        se = 0.0
        n = 0
        for t, v in mine:
            cv = core.interp_at(cpts, t)
            if cv is not None:
                se += (v - cv) ** 2
                n += 1
        for t, rv in my_ror:
            cv = core.interp_at(
                [(t2, r2) for t2, r2 in crors
                 if r2 is not None], t)
            if cv is not None:
                se += (rv - cv) ** 2
                n += 1
        if not n:
            continue
        rmse = math.sqrt(se / n)
        if best[1] is None or rmse < best[1]:
            best = (int(number), rmse)
    return best


def ghost_closest(self):
    """Ghost closest button (HUNT-610): stage the
    closest prior batch through set_background."""
    number = _staged_int(
        self.view.custom.closestNumber)
    if number <= 0:
        core.show_toast(
            self, 'No closest prior batch found.',
            'info')
        return
    staged = self.view.custom.batchNumber
    self.view.custom.selBatchNumber = number
    try:
        set_background(self)
    finally:
        self.view.custom.selBatchNumber = staged


def new_roast(self):
    """NEW ROAST action: zero the workspace, take the next batch
    number (max of the database and the current tag, plus one),
    and land on the Roast page.

    HUNT-421 (polish round 59): this action had no state
    guard at all, while its siblings (roast_again,
    schedule_roast) refuse outside Idle and Complete for
    exactly the reason in their docstrings: the Log page
    is browsable from a second session mid roast, and
    starting here resets the workspace. A stray New Roast
    tap from the desktop session while the phone was mid
    roast wiped the live roast's workspace (reproduced at
    the library level: State Roasting went to Idle and
    the batch number advanced under the running roast).
    The guard is the siblings' guard, with their wording.

    HUNT-86 (polish round 12): a second call while the
    workspace still holds an untaken number must reuse it.
    The platform re-delivers button clicks (HUNT-27
    precedent), and the old unconditional +1 turned one
    re-delivered New Roast press into two numbers: the
    round 12 battery took 1049, then saved as 1050 because
    the tag had already moved. A number counts as taken
    when the current tag is above every batch in the
    database, which means no batch with that number exists
    yet; a saved batch always raises max_db to at least the
    tag, so a genuine next roast still increments."""
    state = core.read_members(['State'])['State']
    if state not in ('Idle', 'Complete'):
        core.show_toast(
            self,
            'A roast is in progress. Finish or reset it '
            'before starting another.', 'warning')
        return
    # HUNT-472: see schedule_roast; New Roast does not
    # wipe an unsaved finished roast either.
    if core.guard_unsaved_finished(self, 'New Roast'):
        return
    try:
        ds = _run(NQ_MAX_NUMBER)
        max_db = int(ds.getValueAt(0, 'max_number') or 0)
    except:
        # HUNT-426 (polish round 60): a faulted named query
        # throws a Java throwable, which except Exception
        # does not catch in Jython (round 4, HUNT-36); the
        # escape threw out of New Roast, Roast Again and
        # the schedule Roast instead of taking this
        # fallback. Bare except, as designed.
        max_db = 0
    cur = core.read_members(['BatchNumber'])['BatchNumber'] or 0
    if int(cur) > max_db:
        nxt = int(cur)
    else:
        nxt = max(max_db, int(cur)) + 1
    core.reset_batch()
    core.write_members([('BatchNumber', nxt)])
    system.perspective.navigate(page='/')



# ------------------------------------------------------- roast again
# Polish round 42: Roast Again, after Artisan Plus
# getTemplate (src/plus/roast.py) and the dashboard
# recent roasts list: start a new roast templated on a
# saved batch. The source batch's green side metadata,
# its target plan and its stamped custom event
# definitions move into the fresh workspace, and its
# curve stages as the ghost through the set_background
# route, so a repeat roast starts from the last one
# instead of a blank form. Results never copy: no event
# stamps, no curve samples, and none of the roasted side
# form members below, because those describe the
# finished roast, not the next one. A source with no
# stored curve stages no ghost (any stale ghost from an
# earlier staging is cleared instead).

# Roasted side form members: measured or observed on
# the FINISHED roast (out weight and volume, roasted
# density and moisture, colors, defect flags, cupping
# and free notes). FORM_BOOLS is exactly the defect
# flags.
# HUNT-574 (polish round 80): DefectsWeightG joins the
# set, the core.RESULT_MEMBERS twin: templating it
# copied the source roast's defects weight into the
# repeat roast, whose save then stored its defects
# loss.
# HUNT-583 (polish round 81): GreensTempF and
# RoastTitle join the skip; templating copied the
# source roast's greens reading and title into the
# repeat roast. RoastLevel still copies: a repeat
# roast of the same bean keeps its intended level.
ROAST_AGAIN_SKIP = ('WeightOutG', 'VolumeOutMl',
                    'DefectsWeightG',
                    'RoastedDensityGL', 'RoastedMoisturePct',
                    'WholeColor', 'GroundColor',
                    'GreensTempF', 'RoastTitle',
                    'CuppingNotes', 'Notes') + core.FORM_BOOLS


def _staged_int(v):
    """A staged number read strictly (HUNT-297, polish
    round 45): the value as an int when it is integral,
    else 0. The selection readers used int() directly,
    which TRUNCATES: a staged selBatchNumber of 9901.9
    resolved to batch 9901 and the panel acted on a
    batch nobody selected (proven live in the round 44
    hunt). A fractional, non-finite or non-numeric
    staged value is junk under the HUNT-281 rule (a
    miss, not a crash), so it reads as no selection and
    the caller falls back or refuses the way it does
    for any other junk. The SelectedBatchNumber tag
    itself is Int4 and can never carry a fraction; only
    the view staged props can."""
    try:
        if isinstance(v, bool):
            return 0
        f = float(v)
    except Exception:
        return 0
    if f != f or f in (float('inf'), float('-inf')):
        return 0
    if f != int(f):
        return 0
    return int(f)


def _selected_batch_number(self):
    """The batch the Log and BatchDetail actions act on:
    the view's staged selection when it carries one, else
    the Log selection tag (the set_background resolution,
    read defensively: a junk staged value is a miss, not
    a crash)."""
    n = 0
    if hasattr(self.view.custom, 'selBatchNumber'):
        n = _staged_int(self.view.custom.selBatchNumber)
    if n <= 0:
        try:
            n = _staged_int(system.tag.readBlocking(
                [SELECTED_TAG])[0].value)
        except:
            # HUNT-588: bare except (HUNT-36); a tag
            # read fault reads as no selection.
            n = 0
    return n


def _staged_number(self):
    """The view's staged selection only, read defensively
    (HUNT-281, polish round 43): a junk staged value is a
    miss, not a crash. Actions that act on the panel's
    own staging (the delete arm and confirm, open
    detail) use this and keep their staged-only
    semantics; actions that act on the app selection
    use _selected_batch_number and its tag fallback."""
    if hasattr(self.view.custom, 'selBatchNumber'):
        return _staged_int(self.view.custom.selBatchNumber)
    return 0


def roast_again_outcome_text(doc):
    """HUNT-434 (polish round 61): the source batch's
    outcome as one line for the Roast Again toast and
    the MetaCard's Source outcome row: how the roast
    being repeated actually turned out, from the
    stored document fields build_document computed at
    save (dropTempF, totalSec, phases, weightLossPct,
    auc). Every segment is gated on its value being a
    finite stored number, the detail_startup rule: a
    segment whose source is missing is omitted, never
    printed as a fabricated zero. The loss segment
    also needs a recorded weight out (a stored
    weightLossPct of 0.0 with WeightOutG equal to the
    charge is an unmeasured roast, not a measured zero
    loss). All segments missing returns ''."""
    doc = _dict_or(doc)
    phases = _dict_or(doc.get('phases'))
    meta = _dict_or(doc.get('metadata'))
    parts = []
    total = doc.get('totalSec')
    drop_temp = doc.get('dropTempF')
    if core._finite(total) and core._finite(drop_temp):
        parts.append('dropped %.0f F at %s'
                     % (float(drop_temp), _mmss(total)))
    dry = phases.get('dryingSec')
    mai = phases.get('maillardSec')
    dev = phases.get('developmentSec')
    if core._finite(total) and float(total) > 0 \
            and core._finite(dry) and core._finite(mai) \
            and core._finite(dev):
        # HUNT-504 and HUNT-508 (polish round 73): the
        # shares gate on the stamps like detail_startup.
        # No Dry End and no FC Start reads 100/--/--;
        # no Dry End with FC Start reads --/--/Dev.
        if _dry_end_present(doc):
            _disp = [float(dry), float(mai),
                     float(dev)
                     if _fc_start_present(doc) else None]
        elif _fc_start_present(doc):
            _disp = [None, None, float(dev)]
        else:
            _disp = [float(total), None, None]
        shares = core.shares_100(
            [d if d is not None else 0.0 for d in _disp],
            float(total))
        _cells = [('--' if _disp[i] is None
                   or shares[i] is None
                   else '%d' % shares[i])
                  for i in range(3)]
        if any(c != '--' for c in _cells):
            parts.append('Dry/Mai/Dev %s' % '/'.join(_cells))
    dtr = phases.get('dtrPct')
    if _fc_start_present(doc) and core._finite(dtr):
        parts.append('DTR %.1f%%' % float(dtr))
    loss = doc.get('weightLossPct')
    wout = meta.get('WeightOutG')
    # A positive stored loss is part of the gate, not
    # just a present weight out: batch 1048 stores
    # weightLossPct 0.0 with WeightOutG equal to its
    # charge (the scale reading was never taken), and
    # the first cut of this gate printed 'loss 0.0%'
    # for it, a measured-looking zero for an unmeasured
    # roast (the r61 suite caught it).
    if core._finite(loss) and float(loss) > 0 \
            and core._finite(wout) \
            and float(wout) > 0:
        parts.append('loss %.1f%%' % float(loss))
    auc = doc.get('auc')
    if core._finite(auc) and float(auc) > 0:
        parts.append('AUC %.1f' % float(auc))
    # HUNT-442 (polish round 62): join with a unicode
    # separator. chr(183) in a byte string puts a raw
    # 0xB7 byte in the result, and core._toast_text
    # could not decode it as UTF-8, so the templating
    # toast was silently dropped for every batch with
    # two or more segments (every real batch). The
    # parts are ASCII formatted numbers, so the
    # unicode join is exact.
    return u' \u00b7 '.join(parts)


def roast_again(self):
    """ROAST AGAIN action: template a fresh workspace on
    the selected saved batch (see the section note).
    Refuses while a roast is live (Roasting, Dropped or
    Cooling): the button sits on the Log and BatchDetail
    pages, which a second session can browse mid roast,
    and templating would reset that roast away. At Idle
    or Complete it behaves like New Roast plus the
    template: reset, the next untaken number (the
    HUNT-86 rule, shared with new_roast), the copied
    metadata and plan, the ghost, and navigation to the
    Roast page."""
    number = _selected_batch_number(self)
    if number <= 0:
        core.show_toast(
            self, 'Select a batch first, then Roast Again.',
            'info')
        return
    state = core.read_members(['State'])['State']
    if state not in ('Idle', 'Complete'):
        core.show_toast(
            self,
            'A roast is in progress. Finish or reset it '
            'before starting another.', 'warning')
        return
    # HUNT-472: see schedule_roast; templating does not
    # wipe an unsaved finished roast either.
    if core.guard_unsaved_finished(self, 'Roast Again'):
        return
    # HUNT-431 (polish round 61): the source read is
    # guarded bare; a faulted query throws a Java
    # throwable (HUNT-36) and killed the Roast Again
    # buttons with no word at all.
    try:
        batch = get_batch(number)
    except:
        core.show_toast(
            self,
            'The database did not answer. Try again.',
            'error')
        return
    if batch is None:
        core.show_toast(
            self, 'Batch %d no longer exists.' % number,
            'error')
        return
    doc = _dict_or(batch.get('document'))
    meta = _dict_or(doc.get('metadata'))
    # HUNT-434 (polish round 61): the source's outcome
    # line, computed from the document already in hand
    # BEFORE the reset below (reset_batch clears the
    # staging tags; this function's own writes land
    # after the reset and before the ghost step).
    outcome = roast_again_outcome_text(doc)
    try:
        ds = _run(NQ_MAX_NUMBER)
        max_db = int(ds.getValueAt(0, 'max_number') or 0)
    except:
        # HUNT-426 (polish round 60): a faulted named query
        # throws a Java throwable, which except Exception
        # does not catch in Jython (round 4, HUNT-36); the
        # escape threw out of New Roast, Roast Again and
        # the schedule Roast instead of taking this
        # fallback. Bare except, as designed.
        max_db = 0
    cur = core.read_members(['BatchNumber'])['BatchNumber'] or 0
    if int(cur) > max_db:
        nxt = int(cur)
    else:
        nxt = max(max_db, int(cur)) + 1
    core.reset_batch()
    pairs = [('BatchNumber', nxt)]
    for m in core.FORM_MEMBERS:
        if m in ROAST_AGAIN_SKIP or m not in meta:
            continue
        v = meta[m]
        if v is None:
            continue
        # HUNT-282 (polish round 43): a text member fed
        # to core.coerce falls through to str(), so a
        # container stored as the bean name templated
        # in as its Python repr ("['Ethiopia', 'Guji']")
        # and a later save stored the repr as the real
        # name. Every other stored-document consumer
        # reads text through _text (HUNT-228), under
        # which a non-string reads as absent; the copy
        # now does the same and skips the member, so the
        # fresh default stands.
        if m not in core.FORM_INTS \
                and m not in core.FORM_FLOATS \
                and not isinstance(v, basestring):
            continue
        # HUNT-602: a bool is not a numeric member.
        if isinstance(v, bool) and (
                m in core.FORM_INTS
                or m in core.FORM_FLOATS):
            continue
        try:
            v = core.coerce(m, v)
        except Exception:
            continue
        pairs.append((m, core.clamp_form_value(m, v)))
    # The bean name column is the display truth when the
    # document metadata lost it (a stripped or foreign
    # document may carry the column only). HUNT-282: a
    # non-string metadata name reads as absent here too
    # (_text), so the fallback fires instead of leaving
    # the reset default in place.
    # HUNT-595 (polish round 82): a sparse source
    # clears absent descriptive members and zeroes
    # volume instead of keeping the previous bean
    # values standing in the workspace.
    for _m in DESCRIPTIVE_MEMBERS + ('RoastLevel',):
        if _m not in meta or meta.get(_m) is None:
            pairs.append((_m, '' if _m not in
                          core.FORM_FLOATS
                          and _m not in core.FORM_INTS
                          else 0))
    if 'VolumeInMl' not in meta \
            or meta.get('VolumeInMl') is None:
        pairs.append(('VolumeInMl', 0.0))
    if not _text(meta.get('BeanName')) \
            and batch.get('beanName'):
        pairs.append(
            ('BeanName', _text(batch['beanName'])))
    core.write_members(pairs)
    # Stamped custom event definitions ride along: the
    # repeat roast offers the same custom buttons the
    # source roast actually used. Slots with no stamped
    # definition keep the workspace's current names.
    # HUNT-280 (polish round 43): the stored list is
    # compacted, so position is not identity; each entry
    # carries its slot (build_document) and lands back
    # in that slot. A legacy entry with no usable slot
    # (documents stored before the round) takes the
    # first unclaimed slot in order, the old positional
    # read, and a slot claimed twice is honored once.
    customs = _dict_or(doc.get('events')).get('custom')
    if isinstance(customs, list):
        pairs = []
        claimed = set()
        for c in customs:
            if not isinstance(c, dict):
                continue
            nm = c.get('name')
            if not isinstance(nm, basestring) \
                    or not nm.strip():
                continue
            slot = c.get('slot')
            if isinstance(slot, bool) \
                    or not isinstance(slot, (int, float)) \
                    or int(slot) != slot:
                slot = None
            else:
                slot = int(slot)
                if slot < 1 or slot > 4 or slot in claimed:
                    slot = None
            if slot is None:
                for cand in (1, 2, 3, 4):
                    if cand not in claimed:
                        slot = cand
                        break
            if slot is None:
                continue
            claimed.add(slot)
            pairs.append(('CustomEvent%dName' % slot, nm))
            kd = c.get('kind')
            pairs.append(
                ('CustomEvent%dKind' % slot,
                 kd if isinstance(kd, basestring) else ''))
        if pairs:
            core.write_members(pairs)
    # Target plan: the variable length points when they
    # validate, else the legacy scalars, else leave the
    # workspace plan alone (nothing to copy). The legacy
    # members are written first either way (they are the
    # source's own), and set_target_plan then re-syncs
    # the charge and drop pair from the points.
    target = _dict_or(doc.get('target'))
    _target_applied = False
    if target:
        legacy = [('TargetChargeTempF', 'chargeTempF'),
                  ('TargetDryEndSec', 'dryEndSec'),
                  ('TargetDryEndTempF', 'dryEndTempF'),
                  ('TargetFCSec', 'fcSec'),
                  ('TargetFCTempF', 'fcTempF'),
                  ('TargetDropSec', 'dropSec'),
                  ('TargetDropTempF', 'dropTempF')]
        pairs = []
        for member, key in legacy:
            v = target.get(key)
            # HUNT-602: legacy scalar writes gate
            # bools, string numbers, fractional
            # seconds, negatives and huge values,
            # the HUNT-581 points gate for scalars.
            if isinstance(v, bool) \
                    or isinstance(v, basestring) \
                    or not core._finite(v):
                continue
            _lo, _hi = (0, 7200) if member.endswith(
                'Sec') else (50.0, 500.0)
            if float(v) < _lo or float(v) > _hi:
                continue
            if member.endswith('Sec') and float(v) \
                    != int(float(v)):
                continue
            pairs.append((member, float(v)))
        if pairs:
            core.write_members(pairs)
        pts = []
        raw_pts = target.get('points')
        if isinstance(raw_pts, list):
            try:
                pts = [(float(p[0]), float(p[1]))
                       for p in raw_pts]
            except Exception:
                pts = []
        if pts and core.validate_target_plan(pts) is None:
            core.set_target_plan(pts)
            _target_applied = True
        elif pairs:
            # Legacy only source: clear any variable
            # length plan the workspace carried so
            # target_plan_points falls back to these
            # scalars, the source's actual plan.
            core.write_members([('TargetPlanJson', '')])
            _target_applied = True
    if not _target_applied:
        # HUNT-571 (polish round 80): a source with no
        # usable target record (a manual create carries
        # its drop temp in metadata only) templated that
        # scalar over whatever plan the workspace held,
        # leaving plan and scalar apart. The templated
        # scalar follows into the workspace plan's last
        # point; a scalar the plan validator refuses
        # clears the plan instead, so the legacy points
        # end at the source's temp.
        _scalar = core.read_members(
            ['TargetDropTempF'])['TargetDropTempF']
        if not core.sync_target_plan_drop_temp(_scalar):
            core.write_members([('TargetPlanJson', '')])
    # HUNT-434 (polish round 61): stage the outcome
    # line on its tags (the MetaCard's Source outcome
    # row binds them) BEFORE the ghost step below: the
    # ghost step navigates, and a throw there (the
    # HUNT-281 shape) must not eat the staging the way
    # it once ate the toast. An empty outcome (a
    # source with no recorded result) stages empty, so
    # the row hides.
    system.tag.writeBlocking(
        [core.ROAST_AGAIN_SOURCE_TAG,
         core.ROAST_AGAIN_OUTCOME_TAG],
        [number, outcome])
    # Ghost: the set_background route when the source
    # has a stored curve; a curveless source clears any
    # stale ghost instead, then lands on the Roast page
    # the way New Roast does.
    try:
        has_curve = _run(
            NQ_SERIES_SELECT,
            {'batch_number': number}).rowCount > 0
    except:
        # HUNT-431 (polish round 61): bare except; a
        # faulted series read throws a Java throwable
        # (HUNT-36) and escaped after the workspace was
        # already templated, leaving the stale ghost
        # staged and no toast (the HUNT-281 shape). A
        # fault reads as no curve: the ghost clears and
        # the flow completes.
        has_curve = False
    if has_curve:
        set_background(self)
    else:
        core.clear_background()
        system.perspective.navigate(page='/')
    if outcome:
        core.show_toast(
            self,
            'Batch %d templated on batch %d. Last time: '
            '%s.' % (nxt, number, outcome), 'success')
    else:
        core.show_toast(
            self,
            'Batch %d templated on batch %d.' % (nxt, number),
            'success')


# ---------------------------------------------------------------- seed

def seed_from_roastlog():
    """One time migration: copy the legacy RoastLog dataset tag rows
    into the batches and batch_series tables. All seven legacy rows
    carry batch number 1042 (v2 test saves), so duplicates are
    renumbered in chronological order and each document records
    seededFromRoastLog and originalBatchNumber. Curve points come
    from the stored curveJson ([seconds, temp] pairs); rate of rise
    is derived by finite difference; fan and heat were not recorded
    in v2 and stay null. Returns the number of batches inserted.

    HUNT-16 (polish round 2): stub rows gain a seedNote. A source
    row is a stub when totalSec is under 60 and drySec is 0: it
    never recorded even the first phase, so it is a short test
    artifact from early development, not a full roast record.
    Rows 4 to 7 of the legacy tag are exactly that (9 s each,
    drySec 0, the same drop temp repeated); rows 1 to 3 are short
    test roasts too (18 to 19 s) but carry complete phase splits
    and distinct curves, so the stub note would be false for them
    and they do not gain one. No fuller source for the stub rows
    survives anywhere: the RoastLog backup file is identical in
    content to the tag, and the original records were lost with
    the pre-rebuild database. Seeded values stay truthful to the
    source; nothing plausible is fabricated."""
    from java.util import Date
    ds = system.tag.readBlocking([ROASTLOG_TAG])[0].value
    if ds is None or ds.rowCount == 0:
        return 0
    existing = set()
    all_ds = _run(NQ_SELECT_ALL)
    for r in range(all_ds.rowCount):
        existing.add(all_ds.getValueAt(r, 'batch_number'))
    rows = []
    for r in range(ds.rowCount):
        rows.append(dict((c, ds.getValueAt(r, c)) for c in ds.columnNames))
    rows.sort(key=lambda d: d['roastDate'])
    inserted = 0
    next_number = 1042
    for row in rows:
        while next_number in existing:
            next_number += 1
        number = next_number
        existing.add(number)
        total = row['totalSec'] or 0.0
        end = row['roastDate']
        start = Date(long(end.getTime() - total * 1000)) if end is not None else None
        charge_g = row['chargeG'] or 0.0
        loss = row['weightLossPct'] or 0.0
        doc = {
            'batchNumber': number,
            'beanName': row['bean'],
            'roastStart': _iso(start),
            'roastEnd': _iso(end),
            'dropTempF': row['dropTempF'],
            'roastDegree': row['level'],
            'totalSec': total,
            'phases': {'dryingSec': row['drySec'],
                       'maillardSec': row['maillardSec'],
                       'developmentSec': row['devSec'],
                       'dtrPct': row['dtrPct']},
            'auc': row['auc'],
            'weightLossPct': loss,
            'seededFromRoastLog': True,
            'originalBatchNumber': row['batch'],
            'metadata': {'BeanName': row['bean'], 'Origin': row['origin'],
                         'ChargeWeightG': charge_g,
                         'WeightOutG': charge_g * (1.0 - loss / 100.0)},
            'events': {'charge': {'t': 0, 'ts': _iso(start),
                                  'tempF': None},
                       'drop': {'t': total, 'ts': _iso(end),
                                'tempF': row['dropTempF']}}}
        if total < 60 and (row['drySec'] or 0) == 0:
            # HUNT-372 (polish round 53): the old note
            # was developer language ('RoastLog stub
            # row', 'totalSec', 'test artifact',
            # 'pre-rebuild database') on a user surface.
            # The same fact in plain words.
            doc['seedNote'] = (
                'Short early record: only %g seconds were '
                'logged, so there is no full roast record '
                'for this batch.' % total)
        _run(NQ_INSERT, {
            'batch_number': number, 'roast_start': start,
            'roast_end': end, 'bean_name': row['bean'],
            'drop_temp_f': row['dropTempF'],
            'data': system.util.jsonEncode(doc)})
        pairs = system.util.jsonDecode(row['curveJson'] or '[]')
        by_sec = {}
        for sec, temp in pairs:
            by_sec[int(round(sec))] = temp
        secs = sorted(by_sec.keys())
        points = []
        for i, sec in enumerate(secs):
            if 0 < i < len(secs) - 1:
                ror = (by_sec[secs[i + 1]] - by_sec[secs[i - 1]]) * 60.0 / (secs[i + 1] - secs[i - 1])
            elif len(secs) > 1 and i == 0:
                ror = (by_sec[secs[1]] - by_sec[secs[0]]) * 60.0 / max(secs[1] - secs[0], 1)
            elif len(secs) > 1:
                ror = (by_sec[secs[-1]] - by_sec[secs[-2]]) * 60.0 / max(secs[-1] - secs[-2], 1)
            else:
                ror = 0.0
            ts = Date(long(start.getTime() + sec * 1000)) if start is not None else None
            points.append({'t': sec, 'ts': ts, 'bt': by_sec[sec],
                           'ror': ror})
        _insert_series(number, points)
        inserted += 1
    return inserted

# ---------------------------------------------------------------- Tier 3
# Item 18: batch export beyond .alog (CSV, JSON, printable HTML
# summary), and item 21: the yield and conversion calculator
# seeding. The export builders are pure library functions over
# the stored document (SelectById) and the stored series
# (Series/SelectByBatch, named queries only); the download
# handlers are thin one purpose wrappers around
# system.perspective.download, exactly like the .alog export in
# roastery.artisan. Ranking and production reports are skipped,
# per the Tier 3 inventory.

CALC_TAG = '[default]Roastery/Calculator'


def _series_rows(batch_number):
    """Stored series for one batch as plain dicts, in time order.
    RoR, fan and heat are the stored columns (RoR was derived by
    the one implementation at save time)."""
    # HUNT-413 (polish round 58): the number reads
    # strictly, like get_batch since HUNT-328; the bare
    # int() silently returned the batch below for a
    # fractional number (90000.5 read batch 90000's
    # curve) and let an out of range number escape as a
    # Java ClassCastException from the query parameter.
    # A junk number is a miss (no rows), the shape every
    # caller already handles for a batch with no curve.
    number = _batch_number_or_none(batch_number)
    if number is None:
        return []
    ds = _run(NQ_SERIES_SELECT, {'batch_number': number})
    rows = []
    for r in range(ds.rowCount):
        rows.append({
            't': ds.getValueAt(r, 't_offset_sec'),
            'bt': ds.getValueAt(r, 'bean_temp_f'),
            'ror': ds.getValueAt(r, 'rate_of_rise_f'),
            'fan': ds.getValueAt(r, 'fan_level'),
            'heat': ds.getValueAt(r, 'heat_level')})
    rows.sort(key=lambda row: (row['t'] is None, row['t']))
    return rows


def _fmt_num(v, places=2):
    # HUNT-243 (polish round 35): the failure fallback
    # used to be str(v), so a container stored in a
    # numeric member printed as its Python repr in
    # the CSV header ('# Drop temp F,['x']'), the
    # HUNT-228 defect one helper over, and a NaN or
    # infinity formatted as the literal text 'nan' or
    # 'inf'. A value that does not read as a finite
    # number now formats as the empty (missing)
    # marker, the summary's finite rule; string
    # numerics still coerce, so a clean batch's
    # export is byte-identical.
    if v is None:
        return ''
    try:
        f = float(v)
    except Exception:
        return ''
    if f != f or f in (float('inf'), float('-inf')):
        return ''
    return ('%.' + str(places) + 'f') % f


def _csv_cell(v):
    # HUNT-165 (polish round 22): str() on a unicode
    # value produces a Jython byte string, and the
    # assembled text then double encoded on download
    # (an e acute arrived as two character mojibake in
    # the file). Keep the text unicode end to end, the
    # way the JSON export already is; _html_escape
    # below had the same str() and the same garbling.
    s = '' if v is None else unicode(v)
    # HUNT-174 (polish round 23): a text cell whose
    # first character is =, +, - or @ is a live formula
    # when the file is opened in a spreadsheet (the CSV
    # injection class). Bean names and origins arrive
    # from .alog imports as well as from typing, so the
    # text is not all the user's own. Prefix text cells
    # with an apostrophe, the standard neutralization;
    # real numbers are not text and keep their form.
    # HUNT-273 (polish round 41): the detection also
    # runs on the value with leading spaces, tabs, CR
    # and LF stripped. HUNT-212 flattens CR and LF in
    # header values to spaces before this function sees
    # them, so a bean name stored as "\r=2+5+cmd"
    # arrived as " =2+5+cmd", first character a space,
    # and passed unprefixed: the flattening silently
    # undid the injection guard for exactly the padded
    # shapes the OWASP guidance lists (spreadsheet
    # importers strip or ignore the padding). The raw
    # first character triggers stay, so every value
    # HUNT-174 caught is still caught.
    _stripped = s.lstrip(' \t\r\n')
    if isinstance(v, basestring) \
            and (s[:1] in ('=', '+', '-', '@', '\t')
                 or _stripped[:1] in ('=', '+', '-', '@')):
        s = "'" + s
    # HUNT-177 (polish round 23): a bare carriage
    # return is a line break to several readers
    # (splitlines, some CSV parsers), so an unquoted CR
    # in a name split the header line in two. Quote on
    # chr(13) as well as chr(10).
    if ',' in s or '"' in s or chr(10) in s or chr(13) in s:
        return '"' + s.replace('"', '""') + '"'
    return s


def _html_escape(v):
    s = '' if v is None else unicode(v)
    return (s.replace('&', '&amp;').replace('<', '&lt;')
             .replace('>', '&gt;'))


def build_csv_text(batch_number):
    """CSV export (Tier 3 item 18): a metadata header section
    (comment lines prefixed with # carrying the batch document
    key fields), then the series table with elapsed seconds,
    elapsed mm:ss, bean temp, RoR, fan and heat."""
    # HUNT-413 (polish round 58): get_batch applies the
    # strict number read itself (HUNT-328); the bare
    # int() here truncated a fractional number onto the
    # batch below before get_batch ever saw it.
    batch = get_batch(batch_number)
    if batch is None:
        raise ValueError('Batch %s is not in the log.' % batch_number)
    doc = batch['document']
    # HUNT-204 (polish round 29): the stored members read
    # through _dict_or, the rule stage_detail and the
    # summary builder already follow (HUNT-197); a string
    # or list metadata member raised AttributeError on
    # the header reads below and killed the CSV export.
    meta = _dict_or(doc.get('metadata'))
    lines = []
    # HUNT-228 (polish round 33): the header's text
    # members read through _text and its one raw numeric
    # member (Total sec) through _scalar_or; a container
    # stored in any of them printed as its Python repr
    # ('# Bean,['Evil Bean']', '# Total sec,[600]').
    # Scalars pass unchanged, so a clean batch's header
    # is byte-identical.
    header = [
        # HUNT-243: the Batch entry reads through
        # _scalar_or like Total sec; the raw document
        # member printed a container as its repr.
        ('Batch', _scalar_or(doc.get('batchNumber'))),
        ('Bean', _text(doc.get('beanName'))),
        ('Origin', _text(meta.get('Origin'))),
        ('Roast start', _text(doc.get('roastStart'))),
        ('Roast end', _text(doc.get('roastEnd'))),
        ('Roast degree', _text(doc.get('roastDegree'))),
        # HUNT-376 (polish round 53): whole degrees, the
        # format every other surface prints for a drop
        # temp (415 F); the header carried 415.0.
        ('Drop temp F', _fmt_num(doc.get('dropTempF'), 0)),
        ('Total sec', _scalar_or(doc.get('totalSec'))),
        ('Charge weight g', _fmt_num(meta.get('ChargeWeightG'), 1)),
        ('Weight out g', _fmt_num(meta.get('WeightOutG'), 1)),
        ('Weight loss pct', _fmt_num(doc.get('weightLossPct'), 1)),
        ('AUC', _fmt_num(doc.get('auc'), 1)),
        ('Source', _text(doc.get('source'))),
    ]
    lines.append('# Roastery batch export')
    for k, v in header:
        if v not in (None, ''):
            # HUNT-212 (polish round 30): the header lines
            # are comments, not CSV records, so the
            # HUNT-177 quoting cannot contain a line break
            # here: a newline inside a text value (a bean
            # name, from typing or from an .alog import)
            # split the comment and landed in the file as
            # a bare line ahead of the real header, shaped
            # exactly like a series data row to a consumer
            # that skips '#' lines. Flatten CR and LF to
            # spaces in header values; the series rows
            # below are genuine records and keep the
            # quoting.
            if isinstance(v, basestring):
                v = v.replace(chr(13), ' ').replace(
                    chr(10), ' ')
            lines.append('# ' + _csv_cell(k) + ',' + _csv_cell(v))
    lines.append('')
    lines.append('time_sec,time_mmss,bean_temp_f,'
                 'rate_of_rise_f_per_min,fan_level,heat_level')
    for row in _series_rows(batch_number):
        # HUNT-415 (polish round 58): the band gate
        # (HUNT-310) joins the export. _bt_reading's
        # contract is that an out of band sample is a
        # missing sample at EVERY series consumer, but
        # the CSV iterated the stored rows raw, so one
        # 999 F glitch sample the detail and compare
        # pages treat as missing exported as a real
        # data row. The row costs its sample here too.
        if row['bt'] is not None and not _bt_reading(row['bt']):
            continue
        t = row['t']
        fan = row['fan']
        heat = row['heat']
        lines.append(','.join([
            _fmt_num(t, 1),
            _mmss(t) if t is not None else '',
            _fmt_num(row['bt']),
            _fmt_num(row['ror']),
            (('%d' % int(fan)) if fan is not None else ''),
            (('%d' % int(heat)) if heat is not None else '')]))
    return 'roastery-batch-%d.csv' % batch['batchNumber'], chr(10).join(lines) + chr(10)


def build_json_text(batch_number):
    """JSON export (Tier 3 item 18): the full batch document
    plus the full stored series, one object."""
    # HUNT-413 (polish round 58): get_batch applies the
    # strict number read itself (HUNT-328); the bare
    # int() here truncated a fractional number onto the
    # batch below before get_batch ever saw it.
    batch = get_batch(batch_number)
    if batch is None:
        raise ValueError('Batch %s is not in the log.' % batch_number)
    payload = {
        'batchNumber': batch['batchNumber'],
        'beanName': batch['beanName'],
        'roastStart': _iso(batch['roastStart']),
        'roastEnd': _iso(batch['roastEnd']),
        'dropTempF': batch['dropTempF'],
        'document': batch['document'],
        # HUNT-415 (polish round 58): the band gate, as
        # in the CSV export; an out of band sample is a
        # missing sample at every series consumer
        # (HUNT-310), not real data in the JSON either.
        'series': [r for r in _series_rows(batch_number)
                   if r['bt'] is None or _bt_reading(r['bt'])]}
    return ('roastery-batch-%d.json' % batch['batchNumber'],
            system.util.jsonEncode(payload))


def build_summary_html(batch_number):
    """Printable summary (Tier 3 item 18): a standalone HTML
    file that reads well printed, with the batch metadata, the
    summary and phase analysis, the loss block, the events
    timeline and simple series statistics. Inline CSS lives in
    the generated file only (it is a print document, not a
    Perspective view, so the style class rule does not apply)."""
    # HUNT-413 (polish round 58): get_batch applies the
    # strict number read itself (HUNT-328); the bare
    # int() here truncated a fractional number onto the
    # batch below before get_batch ever saw it.
    batch = get_batch(batch_number)
    if batch is None:
        raise ValueError('Batch %s is not in the log.' % batch_number)
    doc = batch['document']
    # HUNT-197 (polish round 27): the stored members read
    # through _dict_or, so a malformed member cannot raise
    # on .get below; the events timeline further down
    # guards each entry the same way.
    meta = _dict_or(doc.get('metadata'))
    phases = _dict_or(doc.get('phases'))
    rows = _series_rows(batch_number)
    # HUNT-272 (polish round 41): the points build
    # filtered None but not finiteness, so one Infinity
    # series temp printed 'Max bean temp: inf F' in the
    # Curve Statistics while every other numeric cell
    # in this function reads through core._finite (the
    # HUNT-204 rule). A non-finite temp is a missing
    # sample here too.
    # HUNT-415 (polish round 58): the filter is
    # _bt_reading, the finite rule plus the physical
    # band; a finite but impossible temp (999 F) passed
    # the finite half and printed as the summary's Max
    # bean temp and a phase analysis point, the sample
    # every other consumer treats as missing (HUNT-310).
    pts = [(float(r['t']), float(r['bt'])) for r in rows
           if r['t'] is not None and _bt_reading(r['bt'])]
    seg_rows, tp_text, extra = _phase_analysis(doc, pts)
    lossd = _dict_or(doc.get('loss')) or loss_yield_density(meta)
    max_bt = max([bt for _t, bt in pts]) if pts else None
    dur = pts[-1][0] if pts else None
    e = _html_escape
    out = []
    out.append('<!DOCTYPE html>')
    out.append('<html><head><meta charset="utf-8">')
    # HUNT-244 (polish round 35): the title and the
    # h1 below format the batch ROW's number, not the
    # stored document member; a container stored as
    # the document batchNumber printed there as its
    # Python repr ('Batch ['x']'), while the export
    # filename and every caller already use the row
    # number.
    out.append('<title>Roastery Batch %s Summary</title>' % e(batch['batchNumber']))
    out.append('<style>body{font-family:Arial,sans-serif;margin:32px;'
               'color:#111}h1{font-size:22px;margin:0 0 4px}'
               'h2{font-size:15px;margin:24px 0 8px;color:#0c7bb3}'
               # HUNT-419 (polish round 58): the table
               # min-width below was 320px, which with the
               # 32px body margins put the document at
               # 398px on a phone: the Phase Analysis
               # table's Avg RoR column ran off the right
               # edge of a 360px screen. Tables now cap at
               # the content width, and a narrow screen
               # media query (this is a standalone print
               # document, so the app stylesheet rules do
               # not reach it) shrinks the margins, cell
               # padding and type until the widest table
               # fits a 320px phone.
               'table{border-collapse:collapse;max-width:100%}'
               'td,th{border:1px solid #999;padding:5px 10px;'
               'font-size:13px;text-align:left}'
               '.sub{color:#555;font-size:13px}'
               '@media (max-width:480px){body{margin:8px}'
               'td,th{padding:4px 6px;font-size:12px}'
               'h1{font-size:19px}}</style></head><body>')
    # HUNT-228 (polish round 33): the bean name, roast
    # degree and source below read through _text; a
    # container stored in any of them printed here as
    # its Python repr.
    out.append('<h1>Batch %s - %s</h1>' % (e(batch['batchNumber']), e(_text(doc.get('beanName')))))
    # HUNT-204 (polish round 29): a non-string roastStart
    # (a number in a hand restored document) raised on
    # the slice below; it reads as no date. The numeric
    # cells in the summary table and the loss table
    # follow the finite pattern of the total time cell:
    # a value that reads as a finite number formats (a
    # stored string numeric coerces), any other stored
    # type reads as unrecorded ('--', or the row is
    # skipped) instead of raising out of the export.
    _rs = doc.get('roastStart')
    if not isinstance(_rs, basestring):
        _rs = ''
    out.append('<p class="sub">%s - %s</p>' % (
        e(_rs[:16].replace('T', ' ')),
        e(_text(doc.get('roastDegree')))))
    out.append('<h2>Summary</h2><table>')
    # HUNT-175 (polish round 23): the Drop temp, Weight
    # loss and AUC cells tested truthiness, so a real
    # measured 0.0 (an out weight equal to the in
    # weight, a 0 drop temp on an unstamped batch)
    # printed '--', the missing value marker, while the
    # CSV export of the same batch carried the 0. Test
    # for None, the way the DTR cell already does.
    summary = [
        # HUNT-199: an unreadable total reads as the curve
        # duration (dur, computed above), the fallback
        # stage_detail uses, instead of raising in _mmss.
        ('Total time', _mmss(
            float(doc['totalSec'])
            if core._finite(doc.get('totalSec')) else dur)),
        ('Drop temp', ('%.0f F' % float(doc['dropTempF'])) if core._finite(doc.get('dropTempF')) else '--'),
        ('Weight loss', ('%.1f%%' % float(doc['weightLossPct'])) if core._finite(doc.get('weightLossPct')) else '--'),
        ('Dev ratio (DTR)', ('%.1f%%' % float(phases['dtrPct'])) if _fc_start_present(doc) and core._finite(phases.get('dtrPct')) else '--'),
        # HUNT-376 (polish round 53): AUC carries its
        # unit and one decimal here, the live Summary's
        # 'AUC (F min)' and the CSV header's one decimal;
        # this row printed a bare whole number, so the
        # same batch read 905 here and 905.4 in its own
        # export (and a small AUC read 1 against 1.2).
        ('AUC (F min)', ('%.1f' % float(doc['auc'])) if core._finite(doc.get('auc')) else '--'),
        ('Turning point', tp_text),
        ('RoR at FC start', ('%.1f F/min' % extra['fcsRor']) if extra.get('fcsRor') is not None else '--'),
        ('Total RoR (TP to drop)', ('%.1f F/min' % extra['totalRor']) if extra.get('totalRor') is not None else '--'),
        ('Source', _text(doc.get('source')) or '--'),
    ]
    for k, v in summary:
        out.append('<tr><td>%s</td><td>%s</td></tr>' % (e(k), e(v)))
    out.append('</table>')
    loss_labels = {'weightLossPct': 'Weight loss',
                   'defectsLossPct': 'Defects loss',
                   'totalLossPct': 'Total loss',
                   'totalYieldPct': 'Total yield',
                   'volumeGainPct': 'Volume gain',
                   'moistureLossPct': 'Moisture loss',
                   'organicLossPct': 'Organic loss',
                   'greenDensityGL': 'Green density',
                   'roastedDensityGL': 'Roasted density'}
    if lossd:
        out.append('<h2>Loss, Yield and Density</h2><table>')
        for k in ('weightLossPct', 'defectsLossPct', 'totalLossPct',
                  'totalYieldPct', 'volumeGainPct', 'moistureLossPct',
                  'organicLossPct'):
            if core._finite(lossd.get(k)):
                out.append('<tr><td>%s</td><td>%.1f%%</td></tr>' % (e(loss_labels.get(k, k)), float(lossd[k])))
        for k in ('greenDensityGL', 'roastedDensityGL'):
            if core._finite(lossd.get(k)):
                out.append('<tr><td>%s</td><td>%.0f g/L</td></tr>' % (e(loss_labels.get(k, k)), float(lossd[k])))
        out.append('</table>')
    out.append('<h2>Phase Analysis</h2><table>')
    out.append('<tr><th>Phase</th><th>Time</th><th>Share</th>'
               '<th>Gain</th><th>Avg RoR</th>'
               '<th>AUC (F min)</th></tr>')
    for r in seg_rows:
        out.append('<tr>' + ''.join('<td>%s</td>' % e(c) for c in r) + '</tr>')
    out.append('</table>')
    out.append('<h2>Events</h2><table>')
    out.append('<tr><th>Event</th><th>Time</th><th>Temp</th></tr>')
    events = _dict_or(doc.get('events'))
    for key, lbl in (('charge', 'Charge'), ('dryEnd', 'Dry End'),
                     ('fcStart', 'FC Start'), ('fcEnd', 'FC End'),
                     ('scStart', 'SC Start'), ('scEnd', 'SC End'),
                     ('drop', 'Drop')):
        ev = events.get(key)
        # HUNT-519: HTML events table, same rule.
        if isinstance(ev, dict) and not (
                core._finite(ev.get('t'))
                and float(ev['t']) < 0):
            _tf = ev.get('tempF')
            out.append('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                e(lbl),
                e(_mmss(ev.get('t')
                        if core._finite(ev.get('t')) else None)),
                # HUNT-262 (polish round 39): the same
                # uncoerced % format as HUNT-261; a numeric
                # string temp raised TypeError out of the
                # HTML summary, the one export that died on
                # the shape. Formats through float().
                e(('%.0f F' % float(_tf))
                  if core._finite(_tf) else '--')))
    _custom = events.get('custom')
    if isinstance(_custom, list):
        for c in _custom:
            if not isinstance(c, dict):
                continue
            # HUNT-519: negative custom stamp, no row.
            if core._finite(c.get('t')) \
                    and float(c['t']) < 0:
                continue
            _tf = c.get('tempF')
            out.append('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                e(_text(c.get('name')) or 'Custom'),
                e(_mmss(c.get('t')
                        if core._finite(c.get('t')) else None)),
                e(('%.0f F' % float(_tf))
                  if core._finite(_tf) else '--')))
    out.append('</table>')
    out.append('<h2>Metadata</h2><table>')
    for m in core.FORM_MEMBERS:
        # HUNT-228 (polish round 33): a container stored
        # in a metadata member printed here as its Python
        # repr; it reads as unrecorded and the row is
        # skipped, the detail page's rule.
        _mv = _scalar_or(meta.get(m))
        if _mv in (None, ''):
            continue
        # HUNT-371 (polish round 53): the label is the
        # form label, not the raw member name, and a
        # defect flag prints only when set, as 'Yes',
        # the detail page's rule.
        if m in core.FORM_BOOLS:
            if _mv:
                out.append('<tr><td>%s</td><td>Yes</td></tr>'
                           % e(core.form_label(m)))
        else:
            out.append('<tr><td>%s</td><td>%s</td></tr>'
                       % (e(core.form_label(m)), e(_mv)))
    out.append('</table>')
    out.append('<h2>Curve Statistics</h2><table>')
    stats = [
        ('Samples', str(len(pts))),
        ('Duration', _mmss(dur) if dur is not None else '--'),
        # HUNT-376: whole degrees, like every other temp
        # this summary prints; this one cell carried a
        # decimal (432.4 F next to Drop temp 415 F).
        ('Max bean temp', ('%.0f F' % max_bt) if max_bt is not None else '--'),
    ]
    for k, v in stats:
        out.append('<tr><td>%s</td><td>%s</td></tr>' % (e(k), e(v)))
    out.append('</table>')
    out.append('</body></html>')
    return ('roastery-batch-%d-summary.html' % batch['batchNumber'],
            chr(10).join(out))


def export_csv_download(self):
    """BatchDetail Export CSV button (thin)."""
    number = system.tag.readBlocking([SELECTED_TAG])[0].value
    if not number:
        return
    # HUNT-325 (polish round 49): the builders raise
    # ValueError for a batch that is not in the log, and
    # a stale selection tag (the batch deleted in another
    # session) let that escape the handler as an uncaught
    # fault. The delete path now unstages its batch
    # (confirm_delete); the handlers are guarded as well,
    # so any remaining stale path answers with a toast.
    try:
        filename, text = build_csv_text(int(number))
    except:
        core.show_toast(
            self, 'Batch %d is not in the log.' % int(number),
            'error')
        return
    system.perspective.download(filename, text)
    core.show_toast(self, 'Batch %d CSV downloaded' % int(number),
                    'success')


def export_json_download(self):
    """BatchDetail Export JSON button (thin)."""
    number = system.tag.readBlocking([SELECTED_TAG])[0].value
    if not number:
        return
    try:
        filename, text = build_json_text(int(number))
    except:
        core.show_toast(
            self, 'Batch %d is not in the log.' % int(number),
            'error')
        return
    system.perspective.download(filename, text)
    core.show_toast(self, 'Batch %d JSON downloaded' % int(number),
                    'success')


def export_summary_download(self):
    """BatchDetail Print Summary button (thin): downloads the
    printable HTML summary; open it and print from the browser."""
    number = system.tag.readBlocking([SELECTED_TAG])[0].value
    if not number:
        return
    try:
        filename, text = build_summary_html(int(number))
    except:
        core.show_toast(
            self, 'Batch %d is not in the log.' % int(number),
            'error')
        return
    system.perspective.download(filename, text)
    core.show_toast(self, 'Batch %d summary downloaded' % int(number),
                    'success')


def calculator_seed(doc):
    """Tier 3 item 21: seed the calculator tags from the staged
    batch, so the calculator on BatchDetail starts from this
    batch's own weights. The math itself lives on expression
    tags in the Calculator folder (expected out, actual loss,
    and the F/C and g/oz conversions), so the readouts update
    live as the bidirectional tag bound inputs are edited."""
    meta = _dict_or((doc or {}).get('metadata'))
    writes = []
    # HUNT-278 (polish round 42): the reads used bare
    # float(), which accepts the strings 'inf' and
    # '1e999', so a stored infinite weight seeded
    # Infinity into the Calculator tags and the
    # expression readouts showed inf until another
    # batch reseeded. Read through core._finite like
    # the summary and export readers of the same
    # members: a non-finite stored weight is a missing
    # one. (A stored NaN was safe by accident before:
    # nan > 0 is False.)
    raw = meta.get('ChargeWeightG')
    charge = float(raw) if core._finite(raw) else 0.0
    raw = meta.get('WeightOutG')
    out_w = float(raw) if core._finite(raw) else 0.0
    if charge > 0:
        writes.append((CALC_TAG + '/ChargeG', charge))
        writes.append((CALC_TAG + '/ConvG', charge))
    if out_w > 0:
        writes.append((CALC_TAG + '/OutG', out_w))
    if writes:
        system.tag.writeBlocking([p for p, _v in writes],
                                 [v for _p, v in writes])


# ---------------------------------------------------------------- HUNT-448
# Whole-log backup and restore (polish round 63): one JSON
# file carrying every batch (full document plus its series
# rows), the bean_stock rows, the blend_recipes rows and
# the roast_schedule rows, downloaded from and restored on
# the Log page (the BatchesPanel backup row). The bundle is
# one JSON object:
#   {'roasteryBackup': 2, 'exportedAt': <ts text>,
#    'batches': [<build_json_text payload per batch, with
#                millisecond roastStart/roastEnd and the
#                full stored series incl. sample timestamps>],
#    'beanStock': [{'beanName': ..., 'stockG': ...}],
#    'blendRecipes': [<blend_rows() dict per recipe>],
#    'roastSchedule': [{'beanName': ..., 'targetG': ...,
#                       'note': ...}],
#    'settings': {<allowlisted standing settings>}}
# The marker value IS the format version. Version 2
# (HUNT-461, polish round 65) adds the optional settings
# object: core.SETTINGS_BACKUP_SPEC is the explicit
# allowlist (alarm definitions, phase and DTR targets,
# target plan, RoR parameters, AUC settings, display
# options, playback and suggestion switches, custom slot
# names, kinds and enabled flags, CompareAlignEvent,
# PhaseFromBg), validated in the whole-bundle plan before
# any write and applied only when no roast is live.
# Version 1 files restore exactly as before, with no
# settings touched. Any other marker value (or no marker)
# is refused.
#
# Restore guard semantics (the .alog import precedents,
# generalized): the WHOLE bundle is validated and planned
# before anything is inserted, so a malformed file writes
# nothing. A batch whose roastUUID already exists in the
# log is skipped (never duplicated, never overwritten); a
# batch with no UUID whose number is held by the SAME
# roast (same bean and roast start/end, the fingerprint)
# is likewise a duplicate and skipped. A batch whose
# number is taken by a DIFFERENT roast is inserted at the
# next free number (its document batchNumber follows).
# Series rows land with their batch, exactly as stored
# (the stored RoR and sample timestamps ride the payload
# through Series/InsertBatch; nothing is recomputed).
# Side tables: bean_stock merges by bean name with the
# EXISTING row winning (a restore never changes grams
# already on hand); blend recipes are skipped when a
# recipe with the same name exists (the _blend_resolve
# rule); schedule rows append as not-done unless an
# identical row is already on the schedule (HUNT-464).

BACKUP_MARKER = 'roasteryBackup'
BACKUP_VERSION = 2
BACKUP_VERSIONS = (1, 2)
_TS_FMT = "yyyy-MM-dd'T'HH:mm:ss.SSSZ"
_TS_PATTERNS = ("yyyy-MM-dd'T'HH:mm:ss.SSSZ",
                "yyyy-MM-dd'T'HH:mm:ss.SSS",
                "yyyy-MM-dd'T'HH:mm:ss")


def _ts_text(dt):
    """A stored timestamp as backup text, milliseconds
    kept: the per-batch JSON export's _iso drops them, and
    a restore from second-precision text would shift every
    roast_start and sample_ts in the database."""
    if dt is None:
        return None
    return system.date.format(dt, _TS_FMT)


def _parse_ts(text):
    """Backup timestamp text back to a Date, or None when
    the value is absent or unreadable (an unreadable
    timestamp costs the timestamp, never the batch)."""
    if not isinstance(text, basestring) or not text:
        return None
    for pattern in _TS_PATTERNS:
        try:
            return system.date.parse(text, pattern)
        except:
            pass
    return None


def _has_nul(value):
    """True when any string inside a decoded bundle value
    carries a NUL character (HUNT-458, polish round 65).
    Postgres text and JSONB reject NUL outright, so a
    bundle carrying one in a document string, a bean or
    stock name, a blend or schedule field, or the
    settings used to throw mid-restore, after earlier
    batches had already landed, behind a refusal message
    claiming nothing was written. The plan walks the
    whole bundle through here before any insert."""
    if isinstance(value, basestring):
        return u'\x00' in value
    if isinstance(value, dict):
        for k in value:
            if _has_nul(k) or _has_nul(value[k]):
                return True
    if isinstance(value, (list, tuple)):
        for v in value:
            if _has_nul(v):
                return True
    return False


def _has_unpaired_surrogate(value):
    """True when any string in the bundle carries an
    unpaired UTF-16 surrogate (HUNT-468, polish round
    66), the _has_nul twin in roastery.core: a
    whole-string lone surrogate decodes cleanly, passes
    every other plan check, and then throws inside the
    insert loop's jsonEncode after earlier batches have
    landed. The plan refuses it whole, with a plain
    message; a valid pair (an emoji) passes."""
    return core._has_unpaired_surrogate(value)


def _valid_backup_ts(text):
    """True when backup timestamp text is a real calendar
    instant in the exported ISO shape (HUNT-458, polish
    round 65): YYYY-MM-DDTHH:MM:SS with optional
    fractional seconds and an optional Z or numeric
    offset, a year inside 1970 to 2100, a day that exists
    in its month (leap years counted), and hour, minute,
    second and offset inside their clock ranges. The
    Series/InsertBatch regex passes 2026-02-30, month 13,
    hour 99 and year 0000 straight to the timestamptz
    cast, which throws mid-restore; and the Java parser
    behind _parse_ts is lenient, silently rolling
    February 30 into March. Neither is a stored sample
    timestamp, so the plan refuses it whole."""
    if not isinstance(text, basestring) or len(text) < 19:
        return False
    if text[4] != '-' or text[7] != '-' or text[10] != 'T' \
            or text[13] != ':' or text[16] != ':':
        return False
    fields = (text[0:4], text[5:7], text[8:10],
              text[11:13], text[14:16], text[17:19])
    for f in fields:
        if not f.isdigit():
            return False
    year, month, day, hour, minute, second = (
        int(f) for f in fields)
    if year < 1970 or year > 2100 or month < 1 \
            or month > 12 or hour > 23 or minute > 59 \
            or second > 59:
        return False
    leap = (year % 4 == 0
            and (year % 100 != 0 or year % 400 == 0))
    days = (31, 29 if leap else 28, 31, 30, 31, 30, 31,
            31, 30, 31, 30, 31)
    if day < 1 or day > days[month - 1]:
        return False
    rest = text[19:]
    if rest.startswith('.'):
        i = 1
        while i < len(rest) and rest[i].isdigit():
            i += 1
        if i == 1:
            return False
        rest = rest[i:]
    if rest in ('', 'Z'):
        return True
    if len(rest) in (5, 6) and rest[0] in '+-':
        off = rest[1:].replace(':', '')
        return len(off) == 4 and off.isdigit() \
            and int(off[0:2]) <= 15 \
            and int(off[2:4]) <= 59
    return False


def _iso_shaped(text):
    """True when text has the ISO date-time skeleton
    (digits and separators in the exported positions),
    whatever its calendar validity: the roast start and
    end fields keep their old unreadable-means-dropped
    rule for junk that is not timestamp shaped at all,
    while a shaped but impossible date (February 30)
    refuses instead of rolling into March (HUNT-458)."""
    return isinstance(text, basestring) and len(text) >= 19 \
        and text[4] == '-' and text[7] == '-' \
        and text[10] == 'T' and text[13] == ':' \
        and text[16] == ':'


def _series_rows_full(batch_number):
    """Stored series for one batch as plain dicts INCLUDING
    the sample timestamp, in time order: _series_rows
    drops sample_ts, and a backup built from it could not
    restore the series byte for byte."""
    number = _batch_number_or_none(batch_number)
    if number is None:
        return []
    ds = _run(NQ_SERIES_SELECT, {'batch_number': number})
    rows = []
    for r in range(ds.rowCount):
        rows.append({
            't': ds.getValueAt(r, 't_offset_sec'),
            'ts': _ts_text(ds.getValueAt(r, 'sample_ts')),
            'bt': ds.getValueAt(r, 'bean_temp_f'),
            'ror': ds.getValueAt(r, 'rate_of_rise_f'),
            'fan': ds.getValueAt(r, 'fan_level'),
            'heat': ds.getValueAt(r, 'heat_level')})
    rows.sort(key=lambda row: (row['t'] is None, row['t']))
    return rows


def _backup_bundle():
    """The whole log as one bundle dict (see the HUNT-448
    header). Per-batch entries reuse build_json_text's
    payload shape; only the timestamps and the series are
    widened to the full stored precision."""
    ds = _run(NQ_SELECT_ALL)
    numbers = []
    for r in range(ds.rowCount):
        n = _batch_number_or_none(
            ds.getValueAt(r, 'batch_number'))
        if n is not None:
            numbers.append(n)
    numbers.sort()
    entries = []
    for n in numbers:
        _fname, text = build_json_text(n)
        entry = system.util.jsonDecode(text)
        batch = get_batch(n)
        entry['roastStart'] = _ts_text(batch['roastStart'])
        entry['roastEnd'] = _ts_text(batch['roastEnd'])
        entry['series'] = _series_rows_full(n)
        entries.append(entry)
    return {
        BACKUP_MARKER: BACKUP_VERSION,
        'exportedAt': _ts_text(system.date.now()),
        'batches': entries,
        'beanStock': [{'beanName': s['bean'],
                       'stockG': s['grams']}
                      for s in stock_rows()],
        'blendRecipes': blend_rows(),
        'roastSchedule': [{'beanName': s['bean'],
                           'targetG': s['target'],
                           'note': s['note']}
                          for s in schedule_rows()],
        # HUNT-461: the allowlisted standing settings
        # (core.SETTINGS_BACKUP_SPEC), so a backup is the
        # whole app state a fresh gateway needs, not
        # only the log.
        'settings': core.backup_settings()}


def build_backup_text():
    """Whole-log backup (HUNT-448): (filename, JSON text)
    for the bundle, the build_json_text return shape."""
    bundle = _backup_bundle()
    stamp = system.date.format(system.date.now(),
                               'yyyyMMdd-HHmmss')
    return ('roastery-backup-%s.json' % stamp,
            system.util.jsonEncode(bundle))


def _backup_fingerprint(bean_name, start_text, end_text):
    """A roast's identity when it carries no roastUUID:
    bean plus roast start, the start normalized through
    the parse/format round trip so a stored row and a
    backup entry for the same roast compare equal.

    HUNT-454 (polish round 64): when the start is
    missing the fingerprint is None, no identity at
    all, so distinct no-UUID roasts never share a
    fingerprint through absent timestamps.

    HUNT-541 (polish round 77): the end left the
    fingerprint. A re-save update (or an editor Drop
    edit) legitimately moves roastEnd after a backup
    was taken, and the old bean+start+end fingerprint
    then restored the earlier backup as a second copy
    of the same roast instead of skipping it. One
    roaster charges one roast at a time, so bean plus
    start second is the identity; the seeded batches
    carry distinct starts, and restore_backup_text
    disables the fingerprint skip when a bundle itself
    carries two entries with one fingerprint and
    different ends, the one shape where two distinct
    roasts could collide."""
    start = _ts_text(_parse_ts(start_text))
    if start is None:
        return None
    # HUNT-460: the bean half of the identity reads in
    # NFC, so the same roast named in the decomposed
    # spelling still fingerprints as itself and skips
    # instead of renumbering in as a second roast. Case
    # and padding stay significant here, as before: this
    # is a roast identity, not the stock match.
    return (_nfc(bean_name or ''), start)


def _plan_backup(bundle):
    """Validate a decoded bundle COMPLETELY and build the
    restore plan, or raise ValueError with a plain reason.
    Nothing is written here: restore_backup_text runs this
    before its first insert, so a malformed file (not an
    object, no marker, wrong version, any malformed entry)
    is refused with zero writes."""
    if not isinstance(bundle, dict):
        raise ValueError('the file is not a Roastery backup '
                         '(no backup object).')
    if BACKUP_MARKER not in bundle:
        raise ValueError('the file is not a Roastery backup '
                         '(no roasteryBackup marker).')
    if bundle.get(BACKUP_MARKER) not in BACKUP_VERSIONS:
        raise ValueError('unsupported backup version %s; '
                         'this app reads versions 1 and 2.'
                         % bundle.get(BACKUP_MARKER))
    for key in ('batches', 'beanStock', 'blendRecipes',
                'roastSchedule'):
        if not isinstance(bundle.get(key), list):
            raise ValueError('the backup is missing its %s '
                             'list.' % key)
    # HUNT-458 (polish round 65): a NUL character anywhere
    # in the bundle (a document string, a bean, stock,
    # blend or schedule name, the settings) is a value
    # Postgres refuses at insert time. Refuse it here,
    # in the plan, so the refusal writes nothing and
    # says so plainly instead of surfacing a raw
    # Postgres error after partial writes.
    if _has_nul(bundle):
        raise ValueError('the backup contains an invalid '
                         'character (a NUL) and cannot be '
                         'restored.')
    # HUNT-468: the same whole-bundle walk for unpaired
    # surrogates, before any insert (see
    # _has_unpaired_surrogate).
    if _has_unpaired_surrogate(bundle):
        raise ValueError('the backup contains an invalid '
                         'character and cannot be '
                         'restored.')
    plan = {'batches': [], 'stock': [], 'blends': [],
            'schedule': [], 'settings': None,
            'settingsV1Ignored': False}
    # HUNT-461: version 2 settings validate in the plan,
    # through core's allowlist and editor clamps, before
    # any write; hostile settings refuse the whole
    # bundle. A version 1 file carries no settings and
    # restores exactly as it always has; HUNT-465: one
    # that does carry a settings member says so in the
    # result instead of dropping it silently.
    if bundle.get(BACKUP_MARKER) == 2 \
            and 'settings' in bundle:
        plan['settings'] = core.validate_backup_settings(
            bundle.get('settings'))
    elif bundle.get(BACKUP_MARKER) == 1 \
            and 'settings' in bundle:
        plan['settingsV1Ignored'] = True
    for entry in bundle['batches']:
        if not isinstance(entry, dict):
            raise ValueError('a batch entry in the backup '
                             'is malformed.')
        number = _batch_number_or_none(
            entry.get('batchNumber'))
        if number is None or number <= 0:
            raise ValueError('a batch entry in the backup '
                             'has no valid batch number.')
        doc = entry.get('document')
        if not isinstance(doc, dict):
            raise ValueError('batch %d in the backup has '
                             'no document.' % number)
        series = entry.get('series')
        if not isinstance(series, list):
            raise ValueError('batch %d in the backup has '
                             'no series list.' % number)
        rows = []
        for row in series:
            if not isinstance(row, dict) \
                    or not core._finite(row.get('t')) \
                    or not core._finite(row.get('bt')):
                raise ValueError('batch %d in the backup '
                                 'has a malformed series '
                                 'row.' % number)
            # HUNT-455 (polish round 64): the structural
            # half of the series contract. A negative
            # elapsed is 'not recorded' everywhere else
            # in the app, and the SR800 Fan and Heat
            # levels live in 0 to 9, so a row outside
            # those is not a stored series row, it is a
            # malformed one. The bean temp itself is
            # deliberately NOT band-checked here: a
            # stored series can legitimately carry a
            # glitch sample, every consumer already
            # treats an out-of-band temp as a missing
            # sample (HUNT-310), and a backup must
            # reproduce the stored series exactly.
            if int(float(row['t'])) < 0:
                raise ValueError('batch %d in the backup '
                                 'has a malformed series '
                                 'row.' % number)
            # HUNT-459 (polish round 65): the upper half
            # of the same contract. Series/InsertBatch
            # silently filters a t past the INTEGER
            # maximum out of its WHERE guard, so the row
            # vanished while the restore reported full
            # success. Refuse it in the plan like the
            # negative case. (The other integer fields
            # need no twin: batch numbers already read
            # through _batch_number_or_none's INTEGER
            # guard, and Fan and Heat are band checked
            # 0 to 9 below.)
            if float(row['t']) > 2147483647:
                raise ValueError('batch %d in the backup '
                                 'has a malformed series '
                                 'row.' % number)
            clean = {'t': int(float(row['t'])),
                     'bt': float(row['bt'])}
            if core._finite(row.get('ror')):
                clean['ror'] = float(row['ror'])
            for k in ('fan', 'heat'):
                if core._finite(row.get(k)):
                    lv = float(row[k])
                    if lv < 0 or lv > 9:
                        raise ValueError(
                            'batch %d in the backup has '
                            'a malformed series row.'
                            % number)
                    clean[k] = int(lv)
            if row.get('ts') is not None \
                    and row.get('ts') != '':
                # HUNT-458: a sample timestamp must be a
                # real calendar instant in the exported
                # shape. Anything else either throws at
                # the timestamptz cast mid-restore
                # (2026-02-30, month 13, hour 99, year
                # 0000) or is silently nulled by the
                # InsertBatch regex; both break the
                # whole-bundle contract, so the plan
                # refuses it before any insert.
                if not _valid_backup_ts(row.get('ts')):
                    raise ValueError(
                        'batch %d in the backup has a '
                        'series timestamp that is not a '
                        'real date and time.' % number)
                clean['ts'] = row['ts']
            rows.append(clean)
        bean = _text(entry.get('beanName')) \
            or _text(doc.get('beanName'))
        # HUNT-455 (polish round 64): a batch with no
        # readable bean name is not well formed. Both
        # name fields non-text used to restore a row
        # with an EMPTY bean_name column (and the number
        # stored as the document beanName), and an empty
        # {} document restored as a ghost row; every app
        # path that creates a batch requires a bean name
        # (HUNT-369 refuses the editor save without one).
        if not bean.strip():
            raise ValueError('batch %d in the backup has '
                             'no bean name.' % number)
        # HUNT-455: the drop temperature is a relational
        # column the Log cards print; a value outside
        # the readable band (HUNT-310) is one no save
        # path can produce.
        if core._finite(entry.get('dropTempF')) \
                and not _bt_reading(entry.get('dropTempF')):
            raise ValueError('batch %d in the backup has '
                             'a drop temperature outside '
                             'the readable band.' % number)
        # HUNT-458: the same calendar rule for the roast
        # start and end when they are timestamp shaped;
        # the lenient Java parser would otherwise roll
        # an impossible date into a different roast day
        # without a word. Unshaped junk keeps the old
        # rule (the timestamp is dropped, never the
        # batch).
        for field in ('roastStart', 'roastEnd'):
            stamp = entry.get(field)
            if _iso_shaped(stamp) \
                    and not _valid_backup_ts(stamp):
                raise ValueError(
                    'batch %d in the backup has a %s '
                    'that is not a real date and time.'
                    % (number, field))
        uuid = _text(_dict_or(_dict_or(
            doc.get('artisan')).get('identity')).get(
                'roastUUID')) or None
        drop = entry.get('dropTempF')
        plan['batches'].append({
            'number': number, 'document': doc,
            'series': rows, 'beanName': bean,
            'uuid': uuid,
            'roastStart': _parse_ts(entry.get('roastStart')),
            'roastEnd': _parse_ts(entry.get('roastEnd')),
            'dropTempF': float(drop)
            if core._finite(drop) else None,
            'fingerprint': _backup_fingerprint(
                bean, entry.get('roastStart'),
                entry.get('roastEnd'))})
    for row in bundle['beanStock']:
        if not isinstance(row, dict):
            raise ValueError('a bean stock entry in the '
                             'backup is malformed.')
        name = _text(row.get('beanName'))
        grams = _stock_grams(row.get('stockG'))
        # HUNT-455 (polish round 64): the stock editor's
        # range rule joins the plan (stock_editor_set
        # refuses grams below 0); a negative stock row
        # used to land verbatim and print on the Log.
        if not name.strip() or grams is None or grams < 0:
            raise ValueError('a bean stock entry in the '
                             'backup is malformed.')
        plan['stock'].append({'beanName': name,
                              'stockG': grams})
    for row in bundle['blendRecipes']:
        if not isinstance(row, dict):
            raise ValueError('a blend recipe entry in the '
                             'backup is malformed.')
        name = _text(row.get('recipe'))
        if not name.strip():
            raise ValueError('a blend recipe entry in the '
                             'backup has no name.')
        item = {'recipe': name}
        # HUNT-455 (polish round 64): the blend editor's
        # rules join the plan (blend_editor_save refuses
        # a non-numeric or negative total and any percent
        # that is not a number inside 0 to 100,
        # HUNT-289). The old plan silently coerced a
        # non-numeric field to 0.0, so a corrupt recipe
        # restored as a plausible 0 g / 0% recipe, and a
        # total of -200 with percents of -25 / 175 / 250
        # landed verbatim.
        total = _blend_num(row.get('total'))
        if total is None or total < 0:
            raise ValueError('a blend recipe entry in '
                             'the backup is malformed.')
        item['total'] = total
        for i in (1, 2, 3):
            item['name%d' % i] = _text(row.get('name%d' % i))
            p = _blend_num(row.get('pct%d' % i))
            if p is None or p < 0 or p > 100:
                raise ValueError('a blend recipe entry '
                                 'in the backup is '
                                 'malformed.')
            item['pct%d' % i] = p
        plan['blends'].append(item)
    for row in bundle['roastSchedule']:
        if not isinstance(row, dict):
            raise ValueError('a schedule entry in the '
                             'backup is malformed.')
        bean = _text(row.get('beanName'))
        target = _stock_grams(row.get('targetG'))
        # HUNT-455 (polish round 64): the schedule
        # editor's range joins the plan (schedule_editor_
        # add refuses a target at or below 0 and above
        # SCHEDULE_TARGET_MAX_G); targets of -200, 0 and
        # 200000 used to land verbatim.
        if not bean.strip() or target is None \
                or target <= 0 \
                or target > SCHEDULE_TARGET_MAX_G:
            raise ValueError('a schedule entry in the '
                             'backup is malformed.')
        plan['schedule'].append({
            'beanName': bean, 'targetG': target,
            'note': _text(row.get('note'))})
    return plan


def _insert_series_exact(batch_number, rows):
    """Write backup series rows exactly as stored, through
    Series/InsertBatch only: the stored RoR and sample
    timestamps ride the payload, nothing is recomputed and
    the live capture mode switch does not apply (the
    artisan._insert_points precedent for imports)."""
    if not rows:
        return 0
    payload = []
    for row in rows:
        item = {'t': row['t'], 'bt': row['bt']}
        if row.get('ror') is not None:
            item['ror'] = row['ror']
        if row.get('ts') is not None:
            item['ts'] = row['ts']
        if row.get('fan') is not None:
            item['fan'] = row['fan']
        if row.get('heat') is not None:
            item['heat'] = row['heat']
        payload.append(item)
    return _run(NQ_SERIES_INSERT, {
        'batch_number': int(batch_number),
        'points': system.util.jsonEncode(payload)})


def restore_backup_text(text):
    """Restore a whole-log backup from its JSON text
    (HUNT-448). Returns (counts, message). Raises
    ValueError with a plain reason for a malformed bundle,
    before any insert runs. Counts keys: restored,
    skipped, renumbered, stockAdded, stockKept,
    blendsAdded, blendsKept, scheduleAdded, scheduleKept
    (HUNT-464: identical rows already on the schedule),
    settingsApplied, settingsSkipped (HUNT-461: how many
    allowlisted settings the bundle carried and whether
    they landed or were held back for a live roast)."""
    try:
        bundle = system.util.jsonDecode(text)
    except:
        raise ValueError('the file is not JSON.')
    plan = _plan_backup(bundle)
    counts = {'restored': 0, 'skipped': 0, 'renumbered': 0,
              'stockAdded': 0, 'stockKept': 0,
              'blendsAdded': 0, 'blendsKept': 0,
              'scheduleAdded': 0, 'scheduleKept': 0,
              'settingsApplied': 0,
              'settingsSkipped': 0}
    # The existing log's identities, read once: roastUUIDs,
    # fingerprints, and the taken numbers.
    uuid_seen = {}
    fp_seen = {}
    _log_start_counts = {}
    taken = set()
    ds = _run(NQ_SELECT_ALL)
    numbers = []
    for r in range(ds.rowCount):
        n = _batch_number_or_none(
            ds.getValueAt(r, 'batch_number'))
        if n is not None:
            numbers.append(n)
    for n in numbers:
        taken.add(n)
        b = get_batch(n)
        if b is None:
            continue
        doc = _dict_or(b.get('document'))
        uuid = _text(_dict_or(_dict_or(
            doc.get('artisan')).get('identity')).get(
                'roastUUID'))
        if uuid:
            uuid_seen[uuid] = n
        fp = _backup_fingerprint(
            _text(b.get('beanName'))
            or _text(doc.get('beanName')),
            _ts_text(b.get('roastStart')),
            _ts_text(b.get('roastEnd')))
        if fp is not None:
            fp_seen[fp] = n
            # HUNT-565 (polish round 78): count log
            # roasts by start second alone, for the
            # renamed-bean skip below.
            _log_start_counts[fp[1]] = \
                _log_start_counts.get(fp[1], 0) + 1
    # HUNT-453 (polish round 64): the live workspace's
    # claimed number is taken too. It is not in the
    # database until Save (the HUNT-420 advance at
    # Charge claims it in the tags only), so a bundle
    # carrying that number restored straight into it,
    # and the finished roast's own save was then refused
    # as a duplicate, losing the roast and stranding its
    # press rows under the restored batch's number.
    # While a roast is in progress (Roasting, Dropped,
    # Cooling) the number is seeded into the taken set
    # and a colliding entry renumbers around it like any
    # other conflict. At Complete with the number absent
    # from the log the workspace holds a finished roast
    # that has not been saved yet, and it gets the same
    # protection, with one exemption: when the bundle
    # entry at that number IS this roast (same bean,
    # charge and drop instants), the backup, delete,
    # restore round trip must land byte-identical at its
    # own number, and a later Save Batch press is then
    # correctly answered 'already in the log'.
    ws = core.read_members(['State', 'BatchNumber',
                            'BeanName', 'ChargeTime',
                            'DropTime'])
    live_n = _batch_number_or_none(ws['BatchNumber'])
    if live_n is not None and ws['State'] in (
            'Roasting', 'Dropped', 'Cooling'):
        taken.add(live_n)
    elif live_n is not None and ws['State'] == 'Complete' \
            and live_n not in taken:
        same_roast = False
        for item in plan['batches']:
            if item['number'] == live_n \
                    and item['beanName'] == (
                        ws['BeanName'] or '') \
                    and _ts_text(item['roastStart']) == \
                        _ts_text(ws['ChargeTime']) \
                    and _ts_text(item['roastEnd']) == \
                        _ts_text(ws['DropTime']):
                same_roast = True
        if not same_roast:
            taken.add(live_n)
    # HUNT-463 (polish round 66): the settings hold is
    # decided here, beside the HUNT-453 workspace read
    # and against the log as it stands before this
    # restore writes. Live states hold as before, and so
    # does Complete with a batch number not in the log:
    # that workspace is a finished roast not yet saved,
    # and build_document reads the custom slot names,
    # targets and AUC settings from the tags at Save, so
    # applying settings would rewrite what Save stores.
    # Complete with the number already saved applies.
    settings_hold = ws['State'] in (
        'Roasting', 'Dropped', 'Cooling') or (
        ws['State'] == 'Complete'
        and live_n not in numbers)
    # HUNT-464: the schedule rows already on hand, read
    # before the first insert like every other identity,
    # so a faulted read refuses before any write and an
    # identical row is kept instead of appended. The
    # settings skip note instructs a second restore when
    # idle; without this it duplicated every schedule
    # row the first restore added.
    sched_seen = set()
    for row in schedule_rows():
        sched_seen.add(_schedule_key(
            row['bean'], row['target'], row['note']))
    next_free = (max(taken) + 1) if taken else 1
    # HUNT-456 (polish round 64): decide every batch's
    # fate BEFORE the first insert. The old loop assigned
    # renumber targets as it inserted, so a conflict at
    # the INTEGER maximum computed 2147483648, the
    # Insert query threw a raw ClassCastException
    # mid-restore, and earlier batches from the same
    # bundle stayed written behind a 'Restore refused'
    # message. This pass walks the same skip and
    # renumber rules in memory first; a renumber with no
    # legal target is a plain validation refusal with
    # zero writes.
    # HUNT-541: a bundle carrying two entries with one
    # bean+start fingerprint and different ends holds
    # two roasts the fingerprint cannot tell apart;
    # those entries restore on number and UUID only,
    # never skip against each other or the log.
    _fp_ends = {}
    for item in plan['batches']:
        if item['fingerprint'] is not None:
            _fp_ends.setdefault(
                item['fingerprint'], set()).add(
                    _ts_text(item['roastEnd']))
    _fp_ambiguous = set(
        fp for fp, ends in _fp_ends.items()
        if len(ends) > 1)
    # HUNT-565: bundle entries by start second alone.
    _bundle_start_counts = {}
    for item in plan['batches']:
        if item['fingerprint'] is not None:
            _st = item['fingerprint'][1]
            _bundle_start_counts[_st] = \
                _bundle_start_counts.get(_st, 0) + 1
    jobs = []
    for item in plan['batches']:
        if item['uuid'] and item['uuid'] in uuid_seen:
            counts['skipped'] += 1
            continue
        if item['fingerprint'] is not None \
                and item['fingerprint'] not in _fp_ambiguous \
                and item['fingerprint'] in fp_seen:
            counts['skipped'] += 1
            continue
        # HUNT-565: the bean was renamed (or recased)
        # in the editor after the backup, so the
        # bean+start fingerprint missed and the roast
        # restored as a second copy, the HUNT-541 shape
        # on the bean half. One roaster charges one
        # roast at a time: a start second unique in
        # both the log and the bundle is the same
        # roast whatever the bean now reads. Ambiguous
        # starts restore as before.
        if item['fingerprint'] is not None:
            _st = item['fingerprint'][1]
            if _log_start_counts.get(_st) == 1 \
                    and _bundle_start_counts.get(
                        _st) == 1:
                counts['skipped'] += 1
                continue
        number = item['number']
        renumbered = False
        if number in taken:
            while next_free in taken:
                next_free += 1
            if next_free > 2147483647:
                raise ValueError(
                    'the backup cannot be restored: '
                    'batch %d conflicts with an existing '
                    'batch and no free batch number '
                    'remains.' % item['number'])
            number = next_free
            renumbered = True
        taken.add(number)
        if item['uuid']:
            uuid_seen[item['uuid']] = number
        if item['fingerprint'] is not None \
                and item['fingerprint'] not in _fp_ambiguous:
            fp_seen[item['fingerprint']] = number
        jobs.append((item, number, renumbered))
    for item, number, renumbered in jobs:
        doc = dict(item['document'])
        doc['batchNumber'] = number
        # HUNT-457 (polish round 65): a restore does not
        # deduct stock, so the inserted document must not
        # claim a deduction this log never made. The flag
        # rode in verbatim from the source log's save,
        # and delete_batch and _stock_settle_edit settle
        # exactly on it: deleting a restored batch
        # refunded its charge weight onto the stock row
        # (the post-deduction balance the same backup
        # carried), fabricating grams on every
        # restore-and-delete loop, and an edit refunded
        # a delta never deducted. Clearing the flag
        # beside the batchNumber rewrite makes the
        # document describe this log. (The rest of the
        # document is restore-consistent as stored: the
        # roastUUID is the identity the skip rule wants,
        # and no other field records a side effect this
        # log did not perform.)
        if doc.get('stockDeducted'):
            doc['stockDeducted'] = False
        # HUNT-540 (polish round 77): the pending settle
        # record rode in too and was never cleared, so a
        # restored batch carried a settle this log never
        # owed; the next edit or delete settled it
        # against this log's stock. Strip it and the
        # actual grams beside the flag (HUNT-543).
        doc.pop('stockSettlePending', None)
        doc.pop('stockDeductedGrams', None)
        _run(NQ_INSERT, {
            'batch_number': number,
            'roast_start': item['roastStart'],
            'roast_end': item['roastEnd'],
            'bean_name': item['beanName'],
            'drop_temp_f': item['dropTempF'],
            'data': system.util.jsonEncode(doc)})
        try:
            _insert_series_exact(number, item['series'])
        except:
            # HUNT-111 precedent: a faulted series write
            # must not strand a batch row with no curve
            # (its fingerprint would then refuse every
            # retry as a duplicate). Best effort delete,
            # never stock settled (restores do not deduct).
            try:
                delete_batch(number, settle_stock=False)
            except:
                pass
            raise
        counts['restored'] += 1
        if renumbered:
            counts['renumbered'] += 1
    for row in plan['stock']:
        # Existing row wins: a restore never changes the
        # grams already recorded for a bean.
        if _stock_resolve(row['beanName']) is not None:
            counts['stockKept'] += 1
            continue
        _run(NQ_STOCK_SET, {'bean_name': row['beanName'],
                            'stock_g': row['stockG']})
        counts['stockAdded'] += 1
    for row in plan['blends']:
        if _blend_resolve(row['recipe']) is not None:
            counts['blendsKept'] += 1
            continue
        _run(NQ_BLEND_SET, {
            'recipe_name': row['recipe'],
            'total_g': row['total'],
            'name1': row['name1'], 'pct1': row['pct1'],
            'name2': row['name2'], 'pct2': row['pct2'],
            'name3': row['name3'], 'pct3': row['pct3']})
        counts['blendsAdded'] += 1
    for row in plan['schedule']:
        # HUNT-464: an identical row (same bean in the
        # stock fold, same target, same note), whether
        # already on the schedule or added earlier in
        # this same restore, is kept, not appended.
        key = _schedule_key(row['beanName'],
                            row['targetG'], row['note'])
        if key in sched_seen:
            counts['scheduleKept'] += 1
            continue
        # Schedule rows append as not-done (the Insert
        # query carries no done flag; the column defaults
        # to not done).
        _run(NQ_SCHED_INSERT, {
            'bean_name': row['beanName'],
            'target_g': row['targetG'],
            'note': row['note']})
        sched_seen.add(key)
        counts['scheduleAdded'] += 1
    # HUNT-461: the settings apply last, and only when
    # no roast is live. Roasting, Dropped and Cooling
    # read the targets, alarms, RoR parameters and
    # custom slots as the roast's own configuration;
    # swapping them mid-roast would move the phase bar,
    # re-arm alarms and rename dock buttons under the
    # operator's thumb (the HUNT-453 live-workspace
    # rule). HUNT-463: Complete with an unsaved batch
    # number holds the same way (settings_hold, decided
    # before the inserts). The batches and side tables
    # still restore; the result says plainly that the
    # settings were skipped, so a second restore at Idle
    # completes the job. HUNT-465: an empty settings
    # object carried nothing, so it earns no note either
    # way, and a version 1 file's settings member is
    # named as ignored instead of vanishing silently.
    settings_note = ''
    if plan['settings']:
        if settings_hold:
            counts['settingsSkipped'] = len(plan['settings'])
            settings_note = (
                ' Settings were not restored because a '
                'roast is in progress; restore again '
                'when idle to apply them.')
        else:
            counts['settingsApplied'] = \
                core.apply_backup_settings(plan['settings'])
            settings_note = ' Settings restored.'
    elif plan['settingsV1Ignored']:
        settings_note = (
            ' Settings in a version 1 backup file were '
            'ignored.')
    message = (
        'Backup restored: %d batches restored, %d skipped '
        'as duplicates, %d renumbered; %d stock rows added '
        '(%d already on hand), %d blend recipes added '
        '(%d already saved), %d schedule rows added '
        '(%d already on the schedule).'
        % (counts['restored'], counts['skipped'],
           counts['renumbered'], counts['stockAdded'],
           counts['stockKept'], counts['blendsAdded'],
           counts['blendsKept'], counts['scheduleAdded'],
           counts['scheduleKept']))
    return counts, message + settings_note


def backup_download(self):
    """Log page Backup Log button (thin): download the
    whole-log backup JSON, the export handler pattern."""
    try:
        filename, text = build_backup_text()
        bundle = system.util.jsonDecode(text)
        count = len(bundle.get('batches') or [])
    except:
        core.show_toast(
            self, 'Backup failed: the log could not be '
                  'read.', 'error')
        return
    system.perspective.download(filename, text)
    # HUNT-461: the freshness pair records a backup that
    # actually downloaded, and only that: the build above
    # failing returns before here, so a failed backup
    # never reads as a fresh one on the Log page. Best
    # effort beside the download itself; a tag write
    # fault must not eat the success toast.
    try:
        system.tag.writeBlocking(
            [core.LAST_BACKUP_AT_TAG,
             core.LAST_BACKUP_COUNT_TAG],
            [system.date.now(), count])
    except:
        pass
    core.show_toast(
        self, 'Log backup downloaded: %d batches' % count,
        'success')


def restore_stage_upload(self, event):
    """Log page backup FileUpload onFileReceived handler
    (thin): stage the file's text on the view; the Restore
    Backup button does the restore, so picking a file
    never writes anything by itself."""
    note = ''
    toast = None
    try:
        f = event.file
        if f is None:
            raise ValueError('No file arrived with the '
                             'event.')
        raw = f.getBytes()
        # Unicode end to end (the HUNT-165 rule): decode
        # the bytes as UTF-8 into a unicode string, never
        # a byte string, so non-ASCII bean names survive.
        text = unicode(java.lang.String(raw, 'UTF-8'))
        self.view.custom.backupText = text
        self.view.custom.backupName = f.name or 'file'
        note = ('Backup file %s staged. Press Restore '
                'Backup to restore it.' % (f.name or 'file'))
        toast = (note, 'info')
    except:
        import sys as _sys
        e = _sys.exc_info()[1]
        note = 'Backup upload failed: %s' % e
        toast = (note, 'error')
    try:
        self.view.custom.backupNote = note
    except Exception:
        pass
    if toast is not None:
        core.show_toast(self, toast[0], toast[1])
    return note


def restore_backup(self):
    """Log page Restore Backup button (thin): restore the
    staged backup text with the HUNT-448 guards. A
    malformed file is refused plainly with no writes (the
    plan validates the whole bundle first)."""
    text = ''
    try:
        text = self.view.custom.backupText or ''
    except Exception:
        text = ''
    if not text:
        note = 'Choose a backup file first.'
        try:
            self.view.custom.backupNote = note
        except Exception:
            pass
        core.show_toast(self, note, 'warning')
        return
    try:
        counts, message = restore_backup_text(text)
    except:
        import sys as _sys
        e = _sys.exc_info()[1]
        note = 'Restore refused: %s' % e
        try:
            self.view.custom.backupNote = note
        except Exception:
            pass
        core.show_toast(self, note, 'error')
        return
    try:
        self.view.custom.backupNote = message
    except Exception:
        pass
    core.show_toast(self, message, 'success')
    _broadcast_refresh()
    refresh_stock(self)
    refresh_blends(self)
    refresh_schedule(self)
    return counts
