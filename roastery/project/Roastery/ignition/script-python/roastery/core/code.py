# Roastery core library: roast flow control, RoR derivation, curve
# sampling, event stamping, overlay building, and form handling.
#
# Every Perspective component handler, view startup script and tag
# event script in this project is a thin call into this package (or
# roastery.batches). The logic lives here so it can be read and
# reused from any scope. The gateway scripting project is Roastery,
# so tag event scripts can import this module too.
#
# B is the one CurrentBatch UDT instance; tag paths are built from it
# in exactly one place.

LOG = system.util.getLogger('roastery.core')

B = '[default]Roastery/CurrentBatch'
EVENTS_LOG = '[default]Roastery/EventsLog'
CURVE_SAMPLES = '[default]Roastery/CurveSamples'
TARGET_DS = '[default]Roastery/TargetProfileDS'
BACKGROUND_DS = '[default]Roastery/BackgroundDS'
BACKGROUND_JSON = '[default]Roastery/BackgroundCurveJson'
BACKGROUND_DROP_TAG = '[default]Roastery/BackgroundDropSec'
BACKGROUND_EVENTS_TAG = '[default]Roastery/BackgroundEventsJson'
DETAIL_ANALYZER = '[default]Roastery/DetailAnalyzer'
MARKS_DS = '[default]Roastery/EventMarksDS'
BGROR_DS = '[default]Roastery/BackgroundRorDS'
LIVE_DS = '[default]Roastery/LiveCurveDS'
# fan and heat are Double in the chart dataset, matching the
# EventsLog doubles the v4 strip chart read; the stored
# CurveSamples keep Integer levels.
LIVE_COLS = ['t_stamp', 't_label', 't_sec', 'bean', 'ror',
             'fan', 'heat', 'bg', 'bgRor', 'plan', 'proj',
             'bandDry', 'bandMai', 'bandDev', 'bandCool']
SELECTED_TAG = '[default]Roastery/SelectedBatchNumber'
# HUNT-434 (polish round 61): the Roast Again staging
# pair. RoastAgainSource is the source batch number a
# Roast Again templated from (0 = no staging live);
# RoastAgainOutcome is its outcome line, computed by
# roastery.batches.roast_again_outcome_text at
# template time. Root memory tags beside
# SelectedBatchNumber, not CurrentBatch UDT members,
# so the 208 member UDT is untouched. Cleared by
# reset_batch, by a landed save, and by deleting the
# source batch.
ROAST_AGAIN_SOURCE_TAG = '[default]Roastery/RoastAgainSource'
ROAST_AGAIN_OUTCOME_TAG = '[default]Roastery/RoastAgainOutcome'
# HUNT-461 (polish round 65): the backup freshness pair.
# LastBackupAt is when the last whole-log backup download
# succeeded (null until the first one); LastBackupBatchCount
# is how many batches that backup carried. Root memory tags
# beside SelectedBatchNumber, the RoastAgainSource
# precedent, so the 208 member UDT is untouched. Written
# only by roastery.batches.backup_download on success; the
# BatchesPanel backup row reads them for its freshness line.
LAST_BACKUP_AT_TAG = '[default]Roastery/LastBackupAt'
LAST_BACKUP_COUNT_TAG = '[default]Roastery/LastBackupBatchCount'
# HUNT-472 (polish round 67): the unsaved finished roast
# discard arm. A destructive starter (dock Charge or
# Reset at Complete, New Roast, Roast Again, schedule
# Roast, Quick Stage) refuses while the workspace holds
# a finished roast whose batch number is not in the log,
# and arms this root memory tag; the Summary card's
# distinct Discard Unsaved button enables from it, so a
# replayed starter click can never confirm its own
# discard (the HUNT-27 platform behavior). Root memory
# beside SelectedBatchNumber, the RoastAgainSource
# precedent, so the 208 member UDT is untouched.
DISCARD_UNSAVED_ARMED_TAG = (
    '[default]Roastery/DiscardUnsavedArmed')
# HUNT-483 (polish round 69): guarded Abort Roast. Charge
# was the last major live-path tap with no recovery: an
# accidental charge, wrong bean, probe failure or roaster
# fault forced fake Dry End and FC Start stamps to unlock
# Drop, then Drop, Finish and Discard. Abort is Roasting
# only and two-step through this root memory arm, beside
# DiscardUnsavedArmed, so the 208 member UDT is untouched.
# The dock carries distinct Abort Roast and Confirm Abort
# buttons sharing one fixed half of UndoRow; a replayed
# first click cannot confirm itself (HUNT-27).
ABORT_ARMED_TAG = '[default]Roastery/AbortArmed'
# HUNT-486 (polish round 69): the press temp the
# PressEvents transaction group writes. The group read
# BeanTempF directly, so a press during the simulator
# cooling seek wrote the seek artifact even when
# record_press knew the real reading (HUNT-476's override
# only reached the ring slot). record_press stamps this
# root memory tag with the press temp on every captured
# press and the group reads it, the LastActionBatchNumber
# pattern, so the group row and the slot agree.
LAST_ACTION_TEMP_TAG = '[default]Roastery/LastActionTempF'
# HUNT-487 (polish round 69): which suggestion was
# showing at Drop, captured by drop() before the strip
# clears, so Undo Drop re-arms only that latch. Root
# memory beside AbortArmed, not a UDT member.
SUGGESTION_AT_DROP_TAG = (
    '[default]Roastery/SuggestionAtDropKind')
# HUNT-509 (polish round 73): Undo Finish. Every live
# transition was reversible except Finish, and in Cooling
# Finish is the sole full width lead dock action, so the
# Drop, Cool, Finish double tap chain lands on the same
# slot. finish() records the state it came from
# (Dropped or Cooling) in this root memory tag beside
# AbortArmed, so the 208 member UDT is untouched, and
# unstamp_last_event in Complete restores it. Cleared on
# charge, reset and abort (abort runs through
# reset_batch), and on the undo itself. Per roast
# staging, so it stays out of the backup settings
# allowlist.
FINISH_FROM_STATE_TAG = (
    '[default]Roastery/FinishFromState')
# HUNT-608 (polish round 82): numeric projection line
# text, root memory beside AbortArmed, UDT untouched.
PROJECTION_LINE_TAG = '[default]Roastery/ProjectionLineText'
NQ_EVENTS_INSERT = 'Roastery/Events/InsertPress'
NQ_EVENTS_SELECT_BY_COUNTER = 'Roastery/Events/SelectByCounter'
NQ_EVENTS_SELECT_BY_BATCH = 'Roastery/Events/SelectByBatch'
NQ_EVENTS_UPDATE_BY_COUNTER = 'Roastery/Events/UpdateByCounter'
NQ_BATCHES_SELECT_BY_ID = 'Roastery/Batches/SelectById'
NQ_BATCHES_SELECT_MAX = 'Roastery/Batches/SelectMaxNumber'
NQ_SERIES_SELECT_BY_BATCH = (
    'Roastery/Series/SelectByBatch')
APP_SETTINGS = '[default]Roastery/AppSettings'
PERISCOPE_AVAILABLE_TAG = APP_SETTINGS + '/PeriscopeAvailable'
# ------------------------------------------------------- elapsed axis
# Polish round 1, item 2: every chart dataset anchors its x
# values to this fixed instant instead of the Unix epoch. It is
# midnight in America/Denver (Eric's timezone) on 2000-01-01:
# 946710000000 ms (2000-01-01 07:00 UTC). A canvas time axis
# formats its tick labels in the BROWSER's timezone, so epoch
# anchored elapsed values (Date(0) + elapsed) read 17:02, 17:03
# on a Denver phone (epoch midnight UTC is 17:00 in Denver),
# which looks like a wall clock under the Elapsed (mm:ss)
# title. Anchored to a Denver local midnight instead, the same
# ticks read 00:00, 00:15 through the first hour of elapsed
# time, exactly the mm:ss reading the title promises. The
# anchor is a constant, never derived from the gateway clock,
# so every gateway and every dataset agrees on it. Datasets
# carry Date(AXIS_BASE_MS + elapsed); readers that need elapsed
# seconds back subtract AXIS_BASE_MS (roastery.batches
# _detail_points does).
AXIS_BASE_MS = 946710000000


def elapsed_ms(sec):
    """Elapsed seconds since charge as chart x milliseconds."""
    return AXIS_BASE_MS + long(float(sec) * 1000)


def elapsed_date(sec):
    """Elapsed seconds since charge as a chart x Date."""
    from java.util import Date
    return Date(elapsed_ms(sec))


# ------------------------------------------------- elapsed labels
# Polish round 3 (HUNT-23, reopened by Eric 2026-11-18: the
# axis "says 7:01 7:02... isn't it just 1:00 2:00?"). The
# canvas TIME axis formats dates in the browser's timezone
# and no configuration passthrough changes that on this
# build (round 2 probe, knowledge/notes/
# canvas-chart-timezone-axis.md), so the Denver anchor only
# ever read true in Denver. The charts now run on a
# CATEGORY axis whose category names are elapsed strings
# this library formats: the browser never formats a date,
# so the labels read true elapsed in every timezone
# (proven at Denver, Pacific and UTC in the round 3 axis
# probe and the timezone verification shots).
#
# Consequences, all worked through in the probe:
# - Categories are one per grid step (second_grid below),
#   so the axis stays time proportional and the auto label
#   interval thins the text to whatever fits the width,
#   which is the no overlap rule. Fixed tick steps are NOT
#   exposed by the component on this build (axisLabel
#   interval keys in both advanced and labels are silently
#   dropped, proven with a freshness control), so spacing
#   is Auto only, like Artisan's auto grid.
# - Polish round 6 (HUNT-51, Eric 2026-11-19: the axis must
#   read even increments like 15 30 45 1:00 1:15 1:30, and
#   30 s resolution is fine). The auto interval alone cannot
#   promise that: it samples every Nth category for N from
#   label width and plot width, and N lands on 51 s steps
#   on a full roast. The fix is in the category set itself:
#   second_grid now emits one row per AXIS_GRID_STEP_SEC
#   (30 s), so every category name is an even step and any
#   auto interval stride over them stays even (30, 60, 90,
#   120 s). The blanking shortcut was NOT used: the round 3
#   probe proved blank names merge into a single category
#   and scramble the line, so categories must stay unique
#   and non blank. The cost is quantization: samples,
#   overlays, bands and markers land on the nearest 30 s
#   bucket (at most 15 s off their true second), which Eric
#   accepted as 30 s resolution. Reference lines snap to
#   the same grid in _ref_items, because a line can only
#   draw on a category that exists.
# - Category names must be unique per second or ECharts
#   collapses the duplicates into one slot (proven: blank
#   names merged into a single category and scrambled the
#   line). That rules out blanking non tick seconds and
#   rules out a decimal minutes format (several seconds
#   round onto one name). The formats are m:ss (Artisan's
#   own) and mm:ss.
# - Reference lines take the category NAME as their value
#   (a numeric value is looked up as a name and draws
#   nothing, proven), so _ref_items emits label strings
#   from this same formatter and the two can never drift.


def axis_format():
    """The Display setting for the time axis labels:
    'm:ss' (Artisan style, the default) or 'mm:ss'."""
    try:
        fmt = read_members(['DispAxisFormat'])['DispAxisFormat']
    except Exception:
        fmt = None
    return fmt if fmt in ('m:ss', 'mm:ss') else 'm:ss'


def axis_label(sec, fmt=None):
    """Elapsed seconds since charge as a category name."""
    if fmt is None:
        fmt = axis_format()
    s = int(round(float(sec)))
    if s < 0:
        s = 0
    m, ss = divmod(s, 60)
    if fmt == 'mm:ss':
        return '%02d:%02d' % (m, ss)
    return '%d:%02d' % (m, ss)


# Polish round 6 (HUNT-51): the elapsed axis grid step in
# seconds. Every chart category is a multiple of this step,
# so every label the auto interval can show is an even
# increment (30, 60, 90, 120 s) at any width. 30 s is the
# step Eric named as fine; the grid is the same for the
# phone and desktop instances (they share one dataset tag),
# and the auto interval thins it per instance.
AXIS_GRID_STEP_SEC = 30

# HUNT-266 (polish round 40): the staged grid span ceiling.
# second_grid builds one row per step with no natural bound,
# and two of its callers stage from STORED data (stage_detail
# from the stored totalSec and series extent, compare_dataset
# from the bucketed series extent), so one far tail sample
# staged an unbounded grid: a foreign .alog whose timex tail
# reads 900000 (a glitch, or milliseconds written where
# seconds belong) imports with totalSec 900000 and staged
# 30,001 rows, and a 1e8 tail would stage about 3.3 million
# rows and hang the page. The editor already caps this
# failure mode at 7200 s (HUNT-129); the grid now caps at
# the same two hours, so a junk extent costs the tail past
# the ceiling, never the page. No real roast on Eric's
# SR800 runs anywhere near two hours.
GRID_SPAN_MAX_SEC = 7200


def grid_bucket(sec, step=AXIS_GRID_STEP_SEC):
    """Nearest grid step multiple for one elapsed second.
    Integer arithmetic (round half up) so the Jython library
    and the CPython suites agree exactly, including at half
    step boundaries where round() differs between the two.
    A value lands at most step / 2 from its true second."""
    s = int(round(float(sec)))
    return (s + step // 2) // step * step


def second_grid(placed, cols, max_sec, fmt=None,
                fill_cols=()):
    """Dataset rows for a category axis chart: one row per
    AXIS_GRID_STEP_SEC seconds, 0..max_sec, [Date, t_label,
    t_sec] plus one value per column in cols. Callers bucket
    their placed seconds to the grid step first (see
    grid_bucket), so a value lands on its nearest grid row
    and is null elsewhere (the series run connectNulls, so a
    gap of a few buckets bridges without warping the time
    scale), except the cols in fill_cols, which forward fill:
    fan and heat levels are constant between changes, so
    their fill is exact, and their step series need a value
    at every grid row to draw the steps. The grid extends
    past max_sec when a bucketed value lands beyond it, so
    no sample is ever dropped, up to the GRID_SPAN_MAX_SEC
    ceiling (HUNT-266): past two hours the tail is not
    staged at all. Every t_label is a multiple
    of the grid step (HUNT-51), so the auto interval can
    only ever show even increments.
    """
    from java.util import Date
    if fmt is None:
        fmt = axis_format()
    rows = []
    last = dict((c, None) for c in fill_cols)
    top = int(max_sec)
    for c in cols:
        keys = placed.get(c, {})
        if keys:
            top = max(top, max(keys))
    top = min(top, GRID_SPAN_MAX_SEC)
    for s in range(0, top + 1, AXIS_GRID_STEP_SEC):
        row = [Date(elapsed_ms(s)), axis_label(s, fmt), s]
        for c in cols:
            v = placed.get(c, {}).get(s)
            if c in last:
                if v is not None:
                    last[c] = v
                v = last[c]
            row.append(v)
        rows.append(row)
    return rows
# Tier 3 item 17: the target plan list lives in the TargetPlanJson
# member (JSON list of [sec, tempF] pairs); the editor staging
# tags follow the AlarmEditor precedent.
TARGET_EDITOR = '[default]Roastery/TargetEditor'
# Tier 3 item 20: between batch protocol staging (BT only). The
# scalar staging tags live in the Bbp folder (Calculator folder
# precedent) and the samples in their own dataset tag, so the
# window survives a batch save. Reset discards the window.
BBP_ROOT = '[default]Roastery/Bbp'
BBP_DS = '[default]Roastery/BbpSamplesDS'
BBP_COLS = ['t_offset_sec', 't_stamp', 'bean_temp_f']
BBP_SEED = [0.0, None, 0.0]

FORM_MEMBERS = ['BeanName', 'Origin', 'Region', 'Farm', 'Altitude',
                'Variety', 'Process', 'HarvestYear', 'MoisturePct',
                'DensityGL', 'ChargeWeightG', 'TargetDropTempF',
                'RoastLevel', 'OperatorName', 'Notes', 'WeightOutG',
                'RoastTitle', 'RoasterType', 'RoasterSizeKg',
                'RoasterHeating', 'Organization', 'VolumeInMl',
                'VolumeOutMl', 'DefectsWeightG', 'RoastedDensityGL',
                'BeanSizeMinMm', 'BeanSizeMaxMm', 'WholeColor',
                'GroundColor', 'ColorSystem', 'AmbientTempF',
                'AmbientHumidityPct', 'AmbientPressureHPa',
                'RoastedMoisturePct', 'GreensTempF', 'CuppingNotes',
                'DefectHeavyFC', 'DefectLowFC', 'DefectLightCut',
                'DefectDarkCut', 'DefectDrops', 'DefectOily',
                'DefectUneven', 'DefectTipping', 'DefectScorching',
                'DefectDivots']
# HUNT-371 (polish round 53): the labels the metadata
# forms show for the members above. The BatchDetail
# metadata table, the HTML summary metadata table and
# the Config popup's dropped field note all printed the
# raw member names (ChargeWeightG, DefectHeavyFC), which
# are developer names, not the app's own words; they read
# through this one map so the three surfaces agree with
# the forms.
FORM_LABELS = {
    'BeanName': 'Bean name', 'Origin': 'Origin',
    'Region': 'Region', 'Farm': 'Farm / station',
    'Altitude': 'Altitude', 'Variety': 'Variety',
    'Process': 'Process', 'HarvestYear': 'Harvest year',
    'MoisturePct': 'Moisture (%)',
    'DensityGL': 'Density (g/L)',
    'ChargeWeightG': 'Charge weight (g)',
    'TargetDropTempF': 'Target drop temp (F)',
    'RoastLevel': 'Roast level', 'OperatorName': 'Operator',
    'Notes': 'Notes', 'WeightOutG': 'Weight out (g)',
    'RoastTitle': 'Roast title', 'RoasterType': 'Roaster type',
    'RoasterSizeKg': 'Roaster size (kg)',
    'RoasterHeating': 'Roaster heating',
    'Organization': 'Organization',
    'VolumeInMl': 'Volume in (ml)',
    'VolumeOutMl': 'Volume out (ml)',
    'DefectsWeightG': 'Defects weight (g)',
    'RoastedDensityGL': 'Roasted density (g/L)',
    'BeanSizeMinMm': 'Bean size min (mm)',
    'BeanSizeMaxMm': 'Bean size max (mm)',
    'WholeColor': 'Whole bean color',
    'GroundColor': 'Ground color',
    'ColorSystem': 'Color system',
    'AmbientTempF': 'Ambient temp (F)',
    'AmbientHumidityPct': 'Ambient humidity (%)',
    'AmbientPressureHPa': 'Ambient pressure (hPa)',
    'RoastedMoisturePct': 'Roasted moisture (%)',
    'GreensTempF': 'Greens temp (F)',
    'CuppingNotes': 'Cupping notes',
    'DefectHeavyFC': 'Heavy FC', 'DefectLowFC': 'Low FC',
    'DefectLightCut': 'Light cut',
    'DefectDarkCut': 'Dark cut', 'DefectDrops': 'Drops',
    'DefectOily': 'Oily', 'DefectUneven': 'Uneven',
    'DefectTipping': 'Tipping',
    'DefectScorching': 'Scorching',
    'DefectDivots': 'Divots'}


def form_label(member):
    """The form label for a metadata member (HUNT-371);
    an unmapped member reads as itself."""
    return FORM_LABELS.get(member, member)
FORM_INTS = ('HarvestYear', 'RoasterHeating')
FORM_FLOATS = ('MoisturePct', 'DensityGL', 'ChargeWeightG',
               'TargetDropTempF', 'WeightOutG', 'RoasterSizeKg',
               'VolumeInMl', 'VolumeOutMl', 'DefectsWeightG',
               'RoastedDensityGL', 'BeanSizeMinMm', 'BeanSizeMaxMm',
               'WholeColor', 'GroundColor', 'AmbientTempF',
               'AmbientHumidityPct', 'AmbientPressureHPa',
               'RoastedMoisturePct', 'GreensTempF')
FORM_BOOLS = ('DefectHeavyFC', 'DefectLowFC', 'DefectLightCut',
              'DefectDarkCut', 'DefectDrops', 'DefectOily',
              'DefectUneven', 'DefectTipping', 'DefectScorching',
              'DefectDivots')

EVENT_STEMS = ('DryEnd', 'FirstCrackStart', 'FirstCrackEnd',
               'SecondCrackStart', 'SecondCrackEnd', 'Drop')
LOG_COLS = ['t_stamp', 'elapsedSec', 'kind', 'label', 'tempF', 'fan', 'heat']
CURVE_COLS = ['t_offset_sec', 't_stamp', 'bean_temp_f', 'rate_of_rise_f',
              'fan_level', 'heat_level']


def path(member):
    return B + '/' + member


def read_members(members):
    qvs = system.tag.readBlocking([path(m) for m in members])
    return dict((m, qvs[i].value) for i, m in enumerate(members))


def write_members(pairs):
    system.tag.writeBlocking([path(m) for m, _v in pairs],
                             [v for _m, v in pairs])


def _stored_batch_doc(number):
    """(status, document) for a batch number: status is
    'found', 'missing' or 'unknown' (HUNT-521, polish
    round 76). The document decodes defensively, the
    batches._doc_of rule: a non-object document reads
    as an empty document."""
    try:
        number = int(number)
    except:
        return ('unknown', None)
    try:
        ds = system.db.runNamedQuery(
            NQ_BATCHES_SELECT_BY_ID,
            {'batch_number': number})
    except:
        return ('unknown', None)
    if ds.rowCount == 0:
        return ('missing', None)
    cell = ds.getValueAt(0, 'data')
    try:
        if cell is None:
            return ('found', {})
        decoded = system.util.jsonDecode(
            cell if isinstance(cell, basestring)
            else str(cell))
    except:
        return ('found', {})
    return ('found',
            decoded if isinstance(decoded, dict) else {})


def _foreign_stored_identity(doc):
    """True when a stored document carries an identity
    a workspace save never writes (HUNT-531, polish
    round 76): an Artisan import identity, a manual
    entry flag, or a seeded record. Such a batch is
    not this workspace roast even when its roastStart
    lands in the same second as the workspace
    ChargeTime."""
    if not isinstance(doc, dict):
        return False
    if doc.get('manualEntry') or doc.get('seedNote') \
            or doc.get('seededFromRoastLog'):
        return True
    artisan = doc.get('artisan')
    if isinstance(artisan, dict):
        identity = artisan.get('identity')
        if isinstance(identity, dict) \
                and identity.get('roastUUID'):
            return True
        if artisan.get('roastUUID'):
            return True
    return False


def workspace_saved_identity(number):
    """How the log's batch under this number relates to
    the workspace roast (HUNT-522, polish round 76):
    'identity' when the stored roastStart is this
    workspace ChargeTime and the document carries no
    foreign identity, 'foreign' when a different roast
    holds the number, 'missing' when the log has no
    such batch, 'unknown' when the database did not
    answer. The re-save update (HUNT-515) already
    identity gates Save this way; the undo paths and
    the finished guard read the same answer."""
    status, doc = _stored_batch_doc(number)
    if status != 'found':
        return status
    if _foreign_stored_identity(doc):
        return 'foreign'
    try:
        charge = read_members(['ChargeTime'])['ChargeTime']
    except:
        return 'unknown'
    if charge is None or not doc.get('roastStart'):
        return 'foreign'
    iso = system.date.format(
        charge, "yyyy-MM-dd'T'HH:mm:ss")
    return 'identity' if doc.get('roastStart') == iso \
        else 'foreign'


def _doc_fingerprint(doc):
    """A stable fingerprint of a stored batch document
    (HUNT-537 and HUNT-538, polish round 77): canonical
    text (dict keys sorted, numbers through float) hashed,
    so the workspace save baseline and the editor opened
    snapshot can tell whether the stored document changed
    underneath them. Key order and int/float spelling from
    a JSON round trip do not move it."""
    # HUNT-561 (polish round 78): the canonical form
    # quoted nothing, so Notes 'a,Origin:Ethiopia' with
    # no Origin fingerprinted identically to Notes 'a'
    # plus Origin 'Ethiopia', and the string '200' read
    # as the number 200. A stale editor replay then
    # passed the HUNT-538 fingerprint check and
    # overwrote the newer document. Strings now carry
    # a type tag and JSON quoting, numbers and bools
    # their own tags, so distinct documents cannot
    # canon to the same text.
    def canon(v):
        if isinstance(v, dict):
            return '{' + ','.join(
                '%s:%s' % (canon(k), canon(v[k]))
                for k in sorted(v.keys(),
                                key=lambda k: unicode(k))) + '}'
        if isinstance(v, (list, tuple)):
            return '[' + ','.join(canon(x) for x in v) + ']'
        if isinstance(v, bool):
            return 'b:true' if v else 'b:false'
        if v is None:
            return 'null'
        if isinstance(v, basestring):
            return 's:' + system.util.jsonEncode(
                unicode(v))
        if _finite(v):
            return 'n:' + repr(float(v))
        return 's:' + system.util.jsonEncode(unicode(v))
    try:
        import hashlib
        return hashlib.sha1(
            canon(doc).encode('utf-8')).hexdigest()
    except:
        return None


# HUNT-537 (polish round 77): the stored document as the
# workspace last saved it, per batch number, in gateway
# memory. A BatchEdit change after an early save used to
# read as workspace dirt (the dirty check compares the
# workspace against the stored document, and the editor
# moved the stored side), so the guard blamed the
# workspace and a clean workspace re-save silently
# overwrote the editor change. The baseline separates
# the two sides: workspace changes measure against the
# baseline, editor changes measure stored against the
# baseline. Gateway memory only, no new tags: after a
# gateway restart there is no baseline and the guard
# falls back to the round 76 comparison, never worse.
_WORKSPACE_SAVE_BASELINE = {}


def record_workspace_save_baseline(number, doc):
    """Record the stored document a workspace save just
    wrote (HUNT-537), deep copied through JSON so later
    in-place edits of the caller's dict cannot move it."""
    try:
        number = int(number)
        copy = system.util.jsonDecode(
            system.util.jsonEncode(doc))
    except:
        return
    if isinstance(copy, dict):
        _WORKSPACE_SAVE_BASELINE[number] = {
            'roastStart': copy.get('roastStart'),
            'doc': copy,
            'fingerprint': _doc_fingerprint(copy)}


def workspace_save_baseline(number, doc):
    """The baseline for this number when it belongs to
    the same roast as doc (roastStart identity), else
    None (HUNT-537)."""
    try:
        base = _WORKSPACE_SAVE_BASELINE.get(int(number))
    except:
        return None
    if not base or not isinstance(doc, dict):
        return None
    if base.get('roastStart') != doc.get('roastStart'):
        return None
    return base


def stored_changed_since_workspace_save(number, doc):
    """True when a baseline exists and the stored
    document no longer matches it: something other than
    a workspace save (the Log editor) changed the batch
    since the workspace saved it (HUNT-537)."""
    base = workspace_save_baseline(number, doc)
    if base is None:
        return False
    fp = _doc_fingerprint(doc)
    # HUNT-561: compare against the baseline document
    # re-fingerprinted now, not the fingerprint stored
    # at record time, so a canon change across a deploy
    # does not read every saved batch as editor changed.
    base_fp = _doc_fingerprint(base.get('doc'))
    return fp is not None and base_fp is not None \
        and fp != base_fp


def clear_workspace_save_baseline(number):
    try:
        _WORKSPACE_SAVE_BASELINE.pop(int(number), None)
    except:
        pass


def _values_differ(a, b):
    """Workspace versus stored value comparison for the
    HUNT-521 dirty check: numbers compare numerically
    (a JSON round trip can change int to float), text
    compares stripped, bools compare as bools, and an
    absent value reads as the empty or zero the form
    tags carry."""
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) != bool(b)
    if _finite(a) and _finite(b):
        return abs(float(a) - float(b)) > 1e-9
    ta = a.strip() if isinstance(a, basestring) else a
    tb = b.strip() if isinstance(b, basestring) else b
    if ta in (None, '') and tb in (None, '', 0, 0.0):
        return False
    if tb in (None, '') and ta in (None, '', 0, 0.0):
        return False
    return ta != tb


def workspace_change_kind(number, doc):
    """How the workspace roast differs from its identity
    matched stored batch (HUNT-521, polish round 76;
    HUNT-549, polish round 77): 'clean', 'tail' or
    'dirty'. 'tail' is the passive cooling tail only:
    form, events and customs match the stored document,
    every stored-offset sample matches, and the only
    difference is curve samples past the stored maximum
    offset, which keep accruing at Complete after a save
    with no hand on the controls. A starter quietly
    re-saves that tail instead of arming the guard on
    samples nobody entered. Anything else (WeightOut,
    notes, metadata, bean, stamps, a corrected sample, a
    gap sample at or below the stored maximum) is
    'dirty'. An unreadable series reads dirty, the fail
    toward asking rule."""
    meta = doc.get('metadata')
    if not isinstance(meta, dict):
        meta = {}
    members = ['BeanName', 'DropTempF', 'DropElapsedSec']
    members += list(FORM_MEMBERS)
    for stem in EVENT_STEMS:
        members += [stem + 'ElapsedSec', stem + 'TempF']
    for i in (1, 2, 3, 4):
        members += ['CustomEvent%dElapsedSec' % i,
                    'CustomEvent%dTempF' % i]
    vals = read_members(members)
    if _values_differ(vals['BeanName'],
                      doc.get('beanName')):
        return 'dirty'
    for m in FORM_MEMBERS:
        if m == 'BeanName':
            continue
        if _values_differ(vals[m], meta.get(m)):
            return 'dirty'
    if _values_differ(vals['DropTempF'],
                      doc.get('dropTempF')):
        return 'dirty'
    if _values_differ(max(0, vals['DropElapsedSec'] or 0),
                      doc.get('totalSec')):
        return 'dirty'
    events = doc.get('events')
    if not isinstance(events, dict):
        events = {}
    for stem, key in (('DryEnd', 'dryEnd'),
                      ('FirstCrackStart', 'fcStart'),
                      ('FirstCrackEnd', 'fcEnd'),
                      ('SecondCrackStart', 'scStart'),
                      ('SecondCrackEnd', 'scEnd'),
                      ('Drop', 'drop')):
        e = events.get(key)
        e = e if isinstance(e, dict) else None
        elapsed = vals[stem + 'ElapsedSec']
        if elapsed is None or elapsed < 0:
            if e is not None and _finite(e.get('t')) \
                    and float(e['t']) >= 0:
                return 'dirty'
            continue
        if e is None or _values_differ(elapsed,
                                      e.get('t')) \
                or _values_differ(vals[stem + 'TempF'],
                                  e.get('tempF')):
            return 'dirty'
    customs = events.get('custom')
    stored_custom = {}
    if isinstance(customs, list):
        for c in customs:
            if isinstance(c, dict) \
                    and _finite(c.get('slot')):
                stored_custom[int(float(c['slot']))] = c
    for i in (1, 2, 3, 4):
        elapsed = vals['CustomEvent%dElapsedSec' % i]
        c = stored_custom.get(i)
        if elapsed is None or elapsed < 0:
            if c is not None:
                return 'dirty'
            continue
        if c is None or _values_differ(elapsed,
                                      c.get('t')) \
                or _values_differ(
                    vals['CustomEvent%dTempF' % i],
                    c.get('tempF')):
            return 'dirty'
    # HUNT-556 (polish round 78): a Fan or Heat stepper
    # press in Cooling after the early save, with no
    # following temp sample, read clean: form, events,
    # customs and curve all matched, the starter
    # proceeded, and the saved fanHeatTrace stayed
    # stale against the press log. The workspace trace
    # (stepper rows in the events log, the
    # batches._trace_summary read) is part of the
    # document, so a trace difference is a real change.
    try:
        _ds = system.tag.readBlocking([EVENTS_LOG])[0].value
        _trace = []
        if _ds is not None:
            for _r in range(_ds.rowCount):
                if _ds.getValueAt(_r, 'kind') == 'stepper':
                    _trace.append((
                        float(_ds.getValueAt(
                            _r, 'elapsedSec')),
                        _ds.getValueAt(_r, 'label'),
                        float(_ds.getValueAt(_r, 'fan')),
                        float(_ds.getValueAt(_r, 'heat'))))
    except:
        return 'dirty'
    _stored_trace = []
    for _e in doc.get('fanHeatTrace') or []:
        if isinstance(_e, dict) and _finite(_e.get('t')) \
                and _finite(_e.get('fan')) \
                and _finite(_e.get('heat')):
            _stored_trace.append((
                float(_e['t']), _e.get('label'),
                float(_e['fan']), float(_e['heat'])))
    if len(_trace) != len(_stored_trace):
        return 'dirty'
    for _a, _b in zip(_trace, _stored_trace):
        if abs(_a[0] - _b[0]) > 1e-9 or _a[1] != _b[1] \
                or abs(_a[2] - _b[2]) > 1e-9 \
                or abs(_a[3] - _b[3]) > 1e-9:
            return 'dirty'
    try:
        points = curve_points()
    except:
        return 'dirty'
    if not points:
        return 'clean'
    # HUNT-549 follow-up (polish round 77): two temp
    # changes inside one elapsed second append two rows
    # at the same offset (append_curve_sample dedupes
    # only an unchanged temp), and the save keeps the
    # last of them (the _insert_series shared offset
    # rule). Comparing every row read the earlier
    # same-second sample as a corrected sample, so a
    # roast saved in Dropped read dirty immediately,
    # before Cool or Finish, and the starter armed the
    # guard on a passive cooling tail the quiet update
    # exists to save. Collapse by offset, last wins,
    # the same read the save stores; a real correction
    # is the last row at its offset and still reads
    # dirty, and a gap sample still reads dirty.
    by_t = {}
    for p in points:
        by_t[p['t']] = p
    points = [by_t[t] for t in sorted(by_t)]
    try:
        ds = system.db.runNamedQuery(
            NQ_SERIES_SELECT_BY_BATCH,
            {'batch_number': int(number)})
    except:
        return 'dirty'
    stored = {}
    for r in range(ds.rowCount):
        t = ds.getValueAt(r, 't_offset_sec')
        bt = ds.getValueAt(r, 'bean_temp_f')
        if _finite(t) and _finite(bt):
            stored[int(float(t))] = float(bt)
    stored_max = max(stored) if stored else -1
    tail = False
    for p in points:
        if p['t'] in stored:
            if abs(stored[p['t']] - float(p['bt'])) > 0.05:
                return 'dirty'
        elif p['t'] > stored_max:
            # HUNT-549: a passive sample past the stored
            # maximum offset, the cooling tail.
            tail = True
        else:
            return 'dirty'
    return 'tail' if tail else 'clean'


def workspace_dirty_since_save(number, doc):
    """True when the workspace differs from its stored
    batch at all, tail included (HUNT-521): the boolean
    read of workspace_change_kind for callers that do
    not separate the passive tail."""
    return workspace_change_kind(number, doc) != 'clean'


def unsaved_finished_batch():
    """The finished roast in the workspace that a
    starter must not wipe, as {'number', 'bean',
    'unknown', 'dirty'}, or None (HUNT-472, polish
    round 67; HUNT-521, polish round 76). Complete
    with a Drop stamp and either no batch in the log
    under its number, or an identity matched saved
    batch the workspace has since changed (the early
    save in Cooling, then WeightOut and notes entered
    and Finish pressed: the number-only check read
    that as saved and the next Charge cleared the
    weighed output with no word). A foreign batch
    holding the number is not this roast saved, so
    the workspace roast is unsaved. A database fault
    reads as unknown, never as saved: the guard fails
    toward asking, because a silent wipe is the one
    outcome that cannot be undone. Dropped and
    Cooling are not this state; the starters already
    refuse live states, and Undo Drop (HUNT-471) owns
    Dropped."""
    vals = read_members(['State', 'DropElapsedSec',
                         'BatchNumber', 'BeanName'])
    drop = vals['DropElapsedSec']
    if vals['State'] != 'Complete' or drop is None \
            or drop < 0:
        return None
    number = vals['BatchNumber']
    status, doc = _stored_batch_doc(number)
    if status == 'unknown':
        return {'number': number, 'bean': vals['BeanName'],
                'unknown': True, 'dirty': False}
    if status == 'missing':
        return {'number': int(number),
                'bean': vals['BeanName'],
                'unknown': False, 'dirty': False}
    identity = workspace_saved_identity(number)
    if identity == 'unknown':
        return {'number': number, 'bean': vals['BeanName'],
                'unknown': True, 'dirty': False}
    if identity != 'identity':
        return {'number': int(number),
                'bean': vals['BeanName'],
                'unknown': False, 'dirty': False}
    # HUNT-537 and HUNT-549 (polish round 77): separate
    # the three ways workspace and stored can differ.
    # An editor change after the early save moves the
    # stored side only: with a clean workspace against
    # its save baseline, nothing in the workspace would
    # be lost by a starter and the editor change is safe
    # in the log, so no guard. A passive cooling tail
    # (samples past the stored maximum, nothing else)
    # is held as tailOnly so the guard can quietly
    # re-save it. Real workspace changes, alone or
    # beside an editor change, hold as dirty, and the
    # editorChanged flag keeps the note honest about
    # which side moved.
    kind = workspace_change_kind(number, doc)
    if stored_changed_since_workspace_save(number, doc):
        # HUNT-552 (polish round 78): both sides made
        # the identical change. The workspace matches
        # the stored document, so nothing would be lost
        # or overwritten; the old branch measured only
        # against the baseline and armed Discard over
        # agreement, with Save refusing too.
        if kind == 'clean':
            return None
        base = workspace_save_baseline(number, doc)
        base_kind = workspace_change_kind(
            number, base['doc'])
        if base_kind == 'clean':
            return None
        # HUNT-551 (polish round 78): an editor edit
        # beside a passive tail was a dead end. The
        # guard armed, the workspace save refused whole
        # (HUNT-537), and Discard destroyed true curve
        # samples. A tail is not a user change: held as
        # tailOnly with editorChanged, the guard appends
        # the tail series-only (batches.append_curve_
        # tail) and the editor edit stands untouched.
        if kind == 'tail' or base_kind == 'tail':
            return {'number': int(number),
                    'bean': vals['BeanName'],
                    'unknown': False, 'dirty': True,
                    'tailOnly': True,
                    'editorChanged': True}
        return {'number': int(number),
                'bean': vals['BeanName'],
                'unknown': False, 'dirty': True,
                'tailOnly': False,
                'editorChanged': True}
    if kind != 'clean':
        return {'number': int(number),
                'bean': vals['BeanName'],
                'unknown': False, 'dirty': True,
                'tailOnly': kind == 'tail',
                'editorChanged': False}
    return None


def workspace_batch_saved(number):
    """True when the log carries this batch number, False
    when it does not, None when the answer is unknown (an
    unparseable number or a faulted query). Callers fail
    toward protecting the workspace roast on None: the
    HUNT-472 guard asks before wiping, and Undo Drop
    (HUNT-473, polish round 68) refuses to reopen a roast
    that may already be saved."""
    try:
        number = int(number)
    except:
        return None
    try:
        ds = system.db.runNamedQuery(
            NQ_BATCHES_SELECT_BY_ID,
            {'batch_number': number})
        return ds.rowCount > 0
    except:
        return None


def set_discard_unsaved_armed(armed):
    """Write the HUNT-472 discard arm, best effort: a
    faulted tag write must never break the starter or
    the save that calls this."""
    try:
        system.tag.writeBlocking(
            [DISCARD_UNSAVED_ARMED_TAG], [bool(armed)])
    except:
        pass


def set_abort_armed(armed):
    """Write the HUNT-483 abort arm, best effort: a
    faulted tag write must never break the roast control
    that disarms it."""
    try:
        system.tag.writeBlocking(
            [ABORT_ARMED_TAG], [bool(armed)])
    except:
        pass


def abort_armed():
    """True only when the HUNT-483 abort arm reads True.
    A faulted or missing tag reads disarmed, so Confirm
    Abort fails toward keeping the roast."""
    try:
        return system.tag.readBlocking(
            [ABORT_ARMED_TAG])[0].value is True
    except:
        return False


def _suggestion_at_drop():
    try:
        return system.tag.readBlocking(
            [SUGGESTION_AT_DROP_TAG])[0].value or ''
    except:
        return ''


def _set_suggestion_at_drop(kind):
    try:
        system.tag.writeBlocking(
            [SUGGESTION_AT_DROP_TAG], [kind or ''])
    except:
        pass


def _finish_from_state():
    # HUNT-509: the state finish() came from, '' when
    # there is nothing to restore (a Complete workspace
    # staged by an older build, a restore, or a cleared
    # staging tag). A faulted or missing tag reads ''.
    try:
        return system.tag.readBlocking(
            [FINISH_FROM_STATE_TAG])[0].value or ''
    except:
        return ''


def _set_finish_from_state(state):
    # HUNT-509: best effort, like the abort arm; a
    # faulted tag write must never break Finish,
    # Charge or Reset.
    try:
        system.tag.writeBlocking(
            [FINISH_FROM_STATE_TAG], [state or ''])
    except:
        pass


def arm_abort_roast(self):
    """ControlDock Abort Roast button (HUNT-483): first
    step of the guarded abort, Roasting only. Arming
    records no press and changes no roast state; the
    distinct Confirm Abort button is the destructive
    step. Any roast-continuing control disarms (charge,
    stamps, customs, steppers, Drop, Cool, Finish,
    Reset, Save, unstamp), so an arm left behind by a
    change of mind cannot ride through the roast."""
    vals = read_members(['State', 'BatchNumber'])
    if vals['State'] != 'Roasting':
        set_abort_armed(False)
        show_toast(self,
                   'Nothing to abort: no roast is in '
                   'progress.', 'warning')
        return False
    set_abort_armed(True)
    show_toast(
        self,
        'Abort armed for batch %s. Press Confirm Abort '
        'to throw this roast away, or keep roasting to '
        'cancel.' % vals['BatchNumber'], 'warning')
    return True


def _saved_copy_note(number):
    """The HUNT-539 saved copy sentence, truthful
    about stock (HUNT-555, polish round 78): the note
    claimed a stock deduction stands even when the
    early save deducted nothing (no stock row then),
    so deleting removed only the copy while the note
    promised both. The deduction is named only when
    the stored document carries one or a pending
    settle."""
    _status, _doc = _stored_batch_doc(number)
    if _status == 'found' and isinstance(_doc, dict) \
            and (_doc.get('stockDeducted')
                 or _doc.get('stockSettlePending')):
        return (' Batch %s was already saved, so the '
                'saved copy and its stock deduction '
                'stand in the log; delete it from the '
                'Log tab to remove both.' % number)
    return (' Batch %s was already saved, so the '
            'saved copy stands in the log; delete it '
            'from the Log tab to remove it.' % number)


def confirm_abort_roast(self):
    """ControlDock Confirm Abort button (HUNT-483):
    throw away the live roast and return to a fresh
    Idle workspace through reset_batch, so events,
    curve, log, result members, BBP state, Roast Again
    staging, Fan and Heat defaults, simulator parking
    and number handling follow the established reset
    behavior. The batch number follows HUNT-86 reuse
    (reset advances only when the log already carries
    it) and no stock moves, because deduction happens
    only at save. The audit trail is append-only: an
    Abort press row, then reset_batch's Reset row. A
    schedule row checked off at roast start is not
    reopened (schedule_roast stores no link back to
    the workspace); reopening it stays manual. A stale
    Confirm click after disarm, or outside Roasting,
    is a truthful no-op."""
    vals = read_members(['State', 'BatchNumber'])
    if vals['State'] != 'Roasting' or not abort_armed():
        set_abort_armed(False)
        if vals['State'] != 'Roasting':
            note = ('Nothing aborted: no roast is in '
                    'progress.')
        else:
            note = ('Nothing aborted: Abort Roast was '
                    'not armed. Press Abort Roast first '
                    'if you want to throw this roast '
                    'away.')
        show_toast(self, note, 'warning')
        return False
    number = vals['BatchNumber']
    # HUNT-539 (polish round 77): aborting after Undo
    # Drop of an early saved roast throws away only the
    # workspace; the saved batch and its stock deduction
    # stand in the log. The note used to stay silent
    # about both, reading as if the roast were gone.
    saved_identity = workspace_saved_identity(number)
    set_abort_armed(False)
    record_press('Abort')
    reset_batch()
    note = ('Aborted batch %s. The workspace is ready '
            'for the next roast.' % number)
    if saved_identity == 'identity':
        note += _saved_copy_note(number)
    show_toast(self, note, 'info')
    return True


def _quiet_tail_update(self, number):
    """HUNT-549 (polish round 77): run the re-save update
    for a passive cooling tail so a starter can proceed.
    Returns True only when the update landed. The save
    runs through batches.save_current_batch on a shim
    carrying this session (for the toast) and a saveNote
    sink, because the starter's own view (a dock button,
    the Log page) may carry no saveNote prop. Any fault,
    refusal or non-update note reads False and the guard
    falls back to arming Discard Unsaved."""
    try:
        import roastery.batches as _batches

        class _Custom(object):
            pass

        class _View(object):
            pass

        class _Shim(object):
            pass

        shim = _Shim()
        shim.view = _View()
        shim.view.custom = _Custom()
        shim.view.custom.saveNote = ''
        shim.session = getattr(self, 'session', None)
        result = _batches.save_current_batch(shim)
        _note = shim.view.custom.saveNote or ''
        if result == number and _note.startswith(
                'Updated batch'):
            # HUNT-554 (polish round 78): the quiet
            # update can deduct stock (the row appeared
            # after the early save) and the shim note
            # carrying that word was discarded, so grams
            # moved with no word anywhere. Return the
            # stock part for the guard toast.
            _i = _note.find(' Stock:')
            return _note[_i:] if _i >= 0 else ''
        return None
    except:
        return None


def _quiet_tail_append(number):
    """HUNT-551 (polish round 78): append a passive
    cooling tail series-only when the Log editor also
    changed the batch. The full re-save would
    overwrite the editor change (HUNT-537 refuses it)
    and Discard would destroy true samples; the tail
    rows land through batches.append_curve_tail and
    the stored document is not touched."""
    try:
        import roastery.batches as _batches
        return bool(_batches.append_curve_tail(number))
    except:
        return False


def guard_unsaved_finished(self, action):
    """Refuse a destructive starter while an unsaved
    finished roast sits in the workspace (HUNT-472).
    Returns True when the caller must stop. The refusal
    arms the Summary card's distinct Discard Unsaved
    button: saving is one tap there, discarding is a
    different button than the one just pressed, so the
    platform's late click re-delivery (HUNT-27) cannot
    confirm its own discard. Saved workspaces and every
    other state pass untouched, so the between-batch
    Charge flow after a save is exactly as before.
    HUNT-549 (polish round 77): a passive cooling tail
    alone is quietly re-saved and the starter proceeds;
    only a failed quiet update arms the guard."""
    held = unsaved_finished_batch()
    if held is None:
        return False
    if held.get('tailOnly') \
            and not held.get('unknown'):
        if held.get('editorChanged'):
            # HUNT-551: series-only append, editor edit
            # untouched.
            if _quiet_tail_append(held['number']):
                show_toast(
                    self,
                    'Saved the cooling curve tail to '
                    'batch %s. The Log editor change '
                    'to it stands.' % held['number'],
                    'success')
                return False
        else:
            _stock_word = _quiet_tail_update(
                self, held['number'])
            if _stock_word is not None:
                show_toast(
                    self,
                    'Saved the cooling curve tail to '
                    'batch %s.%s'
                    % (held['number'], _stock_word),
                    'success')
                return False
        set_discard_unsaved_armed(True)
        show_toast(
            self,
            'Batch %s has cooling curve samples since '
            'it was saved, and saving them did not '
            'land, so %s was stopped. Save it from the '
            'Summary card to update the log, or press '
            'Discard Unsaved there to throw the tail '
            'away.' % (held['number'], action),
            'warning')
        return True
    set_discard_unsaved_armed(True)
    if held['unknown']:
        show_toast(
            self,
            'Batch %s is finished, and the database did '
            'not answer, so %s was stopped rather than '
            'risk discarding an unsaved roast. Save it '
            'from the Summary card, or press Discard '
            'Unsaved there to throw it away.'
            % (held['number'], action), 'warning')
    elif held.get('editorChanged'):
        # HUNT-537: the stored batch changed in the Log
        # editor after the workspace save, and the
        # workspace has changes of its own. A workspace
        # save would overwrite the editor change, so it
        # refuses (see batches._update_saved_batch); the
        # note names both sides instead of blaming the
        # workspace alone.
        show_toast(
            self,
            'Batch %s was changed in the Log editor '
            'since it was saved, and the workspace has '
            'changes too, so %s was stopped. Saving '
            'from the workspace would overwrite the '
            'editor change. Press Discard Unsaved on '
            'the Summary card to drop only the '
            'workspace changes.'
            % (held['number'], action), 'warning')
    elif held.get('dirty'):
        # HUNT-521: saved once, then changed in the
        # workspace; the starter would wipe only the
        # changes, and the note says exactly that.
        show_toast(
            self,
            'Batch %s has changes since it was saved, '
            'so %s was stopped. Save it from the '
            'Summary card to update the log, or press '
            'Discard Unsaved there to throw the '
            'changes away.'
            % (held['number'], action), 'warning')
    else:
        show_toast(
            self,
            'Batch %s is finished but not saved, so %s '
            'was stopped. Save it from the Summary card, '
            'or press Discard Unsaved there to throw it '
            'away.' % (held['number'], action), 'warning')
    return True


# ------------------------------------------------------- toasts
# Polish round 1 phase 3: one shot user feedback through the
# Embr Periscope module's native toasts (react-toastify on the
# client). Periscope toasts are NOT a component: Periscope
# injects its own toast container and exposes a client side JS
# global, fired through its scripting function
# system.perspective.runJavaScriptAsync with arguments passed
# as data (never string built, per the maintainer's guidance).
# This wrapper no-ops silently when the PeriscopeAvailable tag
# is False or anything throws, so a gateway without the module
# behaves exactly as before. The JS side guards on the global
# existing, so a missing module can never surface a client
# error either. Toasts fire only in the session that caused
# them (the default runJavaScriptAsync targeting): the phone
# is the remote control and the desktop is a separate session,
# and a toast is feedback for the person who acted.

TOAST_KINDS = ('success', 'info', 'warning', 'error')
TOAST_JS = ("(content, options) => { "
            "if (typeof periscope !== 'undefined' && periscope "
            "&& periscope.toast) { "
            "if (options && options.theme === 'system') { "
            "options.theme = (typeof window !== 'undefined' "
            "&& window.matchMedia && window.matchMedia("
            "'(prefers-color-scheme: dark)').matches) "
            "? 'dark' : 'light' } "
            "periscope.toast(content, options) } }")


def _toast_theme(self):
    """The react-toastify theme for this session (polish
    phase 4, HUNT-17). A session pinned to the built in dark
    or light theme passes that name straight through. Any
    other session theme (the roastsystem theme in System
    mode) resolves on the client: 'system' is handed to the
    JS side, which maps it through the device's
    prefers-color-scheme media query, the same query the
    roastsystem theme itself resolves with."""
    try:
        t = str(self.session.props.theme)
    except Exception:
        return 'system'
    if t in ('dark', 'light'):
        return t
    return 'system'


def _toast_text(message):
    """The toast message as real text (HUNT-428, polish
    round 60): str() on a unicode message byte encodes
    it in Jython, and the toast bridge renders each byte
    as a character, so a low stock warning for
    'Café Straße' arrived as mojibake while the same
    name rendered correctly in every bound label. Keep
    unicode as unicode; decode a byte string as UTF-8,
    the encoding Jython byte strings carry; anything
    else stringifies."""
    if isinstance(message, unicode):
        return message
    if isinstance(message, str):
        try:
            return message.decode('utf-8')
        except:
            pass
        # HUNT-442 (polish round 62): the old fallback,
        # unicode(message), decodes as UTF-8 in this
        # Jython and raises on the same bytes, and
        # show_toast's bare except then swallowed the
        # whole toast: the Roast Again outcome line
        # (a byte string carrying a raw middle dot
        # byte from chr(183)) never rendered for any
        # real batch. Latin 1 maps every byte, so a
        # stray byte string can no longer kill a toast.
        try:
            return message.decode('latin-1')
        except:
            return unicode(message)
    return unicode(message)


def show_toast(self, message, kind='info'):
    """Fire one Periscope toast in the caller's session. kind
    is success, info, warning or error. Never raises."""
    try:
        if not message:
            return
        qv = system.tag.readBlocking([PERISCOPE_AVAILABLE_TAG])[0]
        if not qv.value:
            return
        if kind not in TOAST_KINDS:
            kind = 'info'
        system.perspective.runJavaScriptAsync(
            TOAST_JS,
            {'content': _toast_text(message),
             'options': {'type': kind, 'autoClose': 5000,
                         'position': 'top-center',
                         'theme': _toast_theme(self),
                         'closeOnClick': True}})
    except:
        # Polish round 6, HUNT-48: runJavaScriptAsync goes
        # through Periscope to a page that may be closing,
        # and a Java throwable is not a Python Exception in
        # Jython (round 4, HUNT-36), so except Exception
        # does not catch it. Bare except keeps the Never
        # raises promise; a toast to a gone page is nothing
        # to log.
        pass


def elapsed_sec(start, now=None):
    if start is None:
        return -1
    if now is None:
        now = system.date.now()
    return int((now.getTime() - start.getTime()) / 1000)


def empty_dataset(cols):
    return system.dataset.toDataSet(cols, [])


# system.dataset.toDataSet with zero rows types every column as
# String, and a dataset tag initialized over REST has the same
# problem: every cell then round trips as text. Seeding one typed
# row and deleting it produces a dataset whose columns keep their
# real types (Double, Date, Integer), so build empties this way.
CURVE_SEED = [0.0, None, 0.0, 0.0, 0, 0]
LOG_SEED = [None, 0.0, '', '', 0.0, 0, 0]


def typed_empty_dataset(cols, seed):
    row = list(seed)
    for i, v in enumerate(row):
        if v is None:
            row[i] = system.date.now()
    ds = system.dataset.toDataSet(cols, [row])
    return system.dataset.deleteRow(ds, 0)


def empty_curve_dataset():
    return typed_empty_dataset(CURVE_COLS, CURVE_SEED)


def empty_live_dataset():
    # The seed row fixes the column types; it must carry one
    # value per LIVE_COLS entry (growing the columns without
    # growing the seed made charge() abort here, v4.4).
    return typed_empty_dataset(
        LIVE_COLS, [None, '', 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                    0.0, 0.0, 0.0, 0.0, 0.0, 0.0])


def empty_log_dataset():
    return typed_empty_dataset(LOG_COLS, LOG_SEED)


def coerce_ts(value):
    """Normalize a dataset timestamp cell to a java.util.Date.

    Cells read back from a string typed dataset arrive as unicode
    ('yyyy-MM-dd HH:mm:ss.SSS'); typed datasets give real Dates and
    some paths give epoch millis."""
    if value is None:
        return None
    import java.util.Date as _JDate
    if isinstance(value, _JDate):
        return value
    if isinstance(value, (int, long, float)):
        return _JDate(long(value))
    for fmt in ('yyyy-MM-dd HH:mm:ss.SSS', 'yyyy-MM-dd HH:mm:ss'):
        try:
            return system.date.parse(str(value), fmt)
        except Exception:
            pass
    return None


def append_log(kind, label, temp, elapsed, when, fan=None, heat=None):
    """Append one row to the EventsLog dataset (trace chart source)."""
    log = system.tag.readBlocking([EVENTS_LOG])[0].value
    if log is None or log.rowCount == 0:
        log = empty_log_dataset()
    log = system.dataset.addRow(log, [when, float(max(elapsed, 0)), kind,
                                      label, float(temp), fan, heat])
    system.tag.writeBlocking([EVENTS_LOG], [log])


# ---------------------------------------------------------------- RoR
# Artisan 5.0.0 parameterization, implemented from the Artisan
# source (~/workspace/artisan-src, src/artisanlib):
# - canvas.py tgraphcanvas.compute_ror / compute_ror_simple and
#   util.py computeDeltas / arrayRoR: RoR is a difference over a
#   time span, (T[i] - T[i-ds]) / (t[i] - t[i-ds]) * 60, deg/min.
# - Delta span: settings key DeltaSpan, deltaBTspan default 20 s
#   (UI 0 to 30), converted to samples by the sampling interval;
#   here the span is applied in seconds against real timestamps,
#   which is the same math on irregular (change driven) samples.
# - Temp smoothing BEFORE differentiation: curvefilter, UI default
#   1, internal 2x+1 = 3, trailing decay weights [1..internal].
# - RoR smoothing AFTER differentiation: deltafilter, UI default
#   3, internal 2x+1 = 7, trailing decay weights [1..round(7/2)] =
#   [1,2,3,4].
# - Left endpoint noise reduction (compute_ror_simple): the left
#   point is a 5 point (else 3 point) mean around the left index.
# - polyfitRoRcalc: least squares slope over the span window.
# - optimalSmoothing (needs polyfit): Hanning windows offline and
#   a Savitzky-Golay derivative (order 1) for the RoR itself.
# - filterDropOuts (Smooth Spikes, default on): OFFLINE ONLY in
#   Artisan: median filter k=5 on temps, k=3 on RoR.
# - RoRlimitFlag: offline RoR outside [RoRlimitm, RoRlimit] =
#   [-18, 81] deg F/min becomes None. Live values are not clipped
#   (Artisan nulls only the plotted live value).
# - Offline, the first 10 samples after charge are blanked
#   (smoothETBT passes RoR_start = charge index + 10).
# - Temps are the stored truth; RoR is always (re)calculated from
#   temps by THIS implementation: the live RateOfRiseF tag, the
#   saved batch series and ghost overlays all come from here.
# The v3 EMA (tau = RoRSmoothingSec) is superseded; the tag stays
# for compatibility and is no longer read.
#
# The pure functions below use only math and builtins so the exact
# shipping math can be exercised outside the gateway (proof script
# verify_roastery_ror.py).

import math


def _median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return None
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return (float(s[mid - 1]) + float(s[mid])) / 2.0


def _median_filter(values, k):
    if k <= 1 or len(values) < 3:
        return list(values)
    half = k // 2
    n = len(values)
    out = []
    for i in range(n):
        # HUNT-184 (polish round 25): the window used to
        # shrink at the edges, so the tail samples were
        # filtered from a truncated window and a linear
        # ramp bent flat there: with spikes on (the
        # default) the stored RoR at Drop read 18.3
        # (delta), 16.6 (polyfit) or 11.3 (SG) on a true
        # 20.0 F/min curve, while spikes off read exactly
        # 20.0 on all three. Artisan's medfilt (util.py)
        # extends the boundaries by repeating the
        # endpoints, which preserves a ramp exactly;
        # clamp the window indices to the ends the
        # same way.
        # HUNT-322 (polish round 48): DISMISSED. A spike
        # on the FINAL sample passes this clamp (the
        # repeated endpoint is its own median) and the
        # stored RoR at Drop read 38.0 on a true 20.0
        # curve; reflecting the window at the edges was
        # tried and rejected in the same round: it bends
        # every ramp at the tail (the filtered endpoint
        # drops a full sample step, and the stored tail
        # read 20.8 delta and 13.3 SG against the true
        # 20.0), a harm on every curve, where the final
        # sample spike is a single point on a rare
        # glitch, and Artisan's own medfilt clamps the
        # same way, so the edge case is inherent to the
        # algorithm Roastery mirrors.
        window = [values[min(n - 1, max(0, j))]
                  for j in range(i - half, i + half + 1)]
        out.append(_median(window))
    return out


def _finite(v):
    """True when v converts to a finite float. NaN and the
    infinities are not measurements: a probe glitch can put
    them on BeanTempF or in an imported array, and every
    numeric path has to treat them as missing instead of
    letting them propagate (HUNT-125)."""
    try:
        f = float(v)
    except Exception:
        return False
    return f == f and f not in (float('inf'), float('-inf'))


def _decay_weights(n):
    return [float(i + 1) for i in range(n)]


def _decay_avg_tail(values, weights):
    if not values:
        return None
    if not weights:
        # A filter set to 0 can yield an empty weight list (the
        # delta filter at UI 0: round(1/2) is 0 under CPython's
        # round-half-even; Jython rounds it to 1). Empty weights
        # mean no smoothing, never a division by zero.
        return values[-1]
    w = weights[-len(values):] if len(values) < len(weights) else weights
    seg = values[-len(w):]
    num = 0.0
    den = 0.0
    for v, wi in zip(seg, w):
        num += v * wi
        den += wi
    return num / den


def _decay_smooth_series(values, weights):
    out = []
    for i in range(len(values)):
        out.append(_decay_avg_tail(values[:i + 1], weights))
    return out


def _hanning_smooth_series(values, window):
    if window <= 1 or len(values) < 3:
        return list(values)
    w = [0.5 - 0.5 * math.cos(2 * math.pi * i / (window - 1))
         for i in range(window)]
    tot = sum(w)
    w = [x / tot for x in w]
    half = window // 2
    ext = [values[0]] * half + list(values) + [values[-1]] * half
    out = []
    for i in range(len(values)):
        acc = 0.0
        for j in range(window):
            acc += ext[i + j] * w[j]
        out.append(acc)
    return out


def _linreg_slope(pts):
    n = len(pts)
    if n < 2:
        return None
    mt = sum(p[0] for p in pts) / n
    mv = sum(p[1] for p in pts) / n
    num = 0.0
    den = 0.0
    for t, v in pts:
        num += (t - mt) * (v - mv)
        den += (t - mt) * (t - mt)
    if den <= 0:
        return None
    return num / den


def _left_value(sm, j):
    """Artisan compute_ror_simple left endpoint: 5 point mean
    around the left index when available, else 3 point, else raw."""
    n = len(sm)
    if j - 2 >= 0 and j + 2 < n:
        return sum(sm[j - 2:j + 3]) / 5.0
    if j - 1 >= 0 and j + 1 < n:
        return sum(sm[j - 1:j + 2]) / 3.0
    return sm[j]


def _sg_series(ts, sm, span):
    """Savitzky-Golay derivative (poly order 1) on a uniform grid,
    Artisan's optimal + polyfit path. Returns per point slopes in
    units per second, or None entries where undefined."""
    n = len(ts)
    if n < 3:
        return [None] * n
    diffs = [ts[i + 1] - ts[i] for i in range(n - 1) if ts[i + 1] > ts[i]]
    if not diffs:
        return [None] * n
    dt = _median(diffs)
    if not dt or dt <= 0:
        return [None] * n
    # linearize to the uniform grid (Artisan resamples first)
    grid_t = []
    t = ts[0]
    while t <= ts[-1] + 1e-9:
        grid_t.append(t)
        t += dt
    grid_v = []
    j = 0
    for gt in grid_t:
        while j < n - 2 and ts[j + 1] < gt:
            j += 1
        t0, t1 = ts[j], ts[j + 1]
        if t1 <= t0:
            grid_v.append(sm[j])
        else:
            grid_v.append(sm[j] + (sm[j + 1] - sm[j])
                          * (gt - t0) / (t1 - t0))
    samples = int(round(span / dt))
    if samples < 2:
        samples = 2
    if samples % 2 == 0:
        samples += 1
    half = samples // 2
    m = len(grid_v)
    # HUNT-179 (polish round 24): a span longer than the
    # whole series used to decline every point, and the
    # caller's fill then fabricated a flat 0.0 F/min.
    # Shrink the window to the largest odd window the
    # grid can hold and fit what exists; only a grid too
    # short for any window (under 3 points) has no RoR.
    if m <= 2 * half:
        if m < 3:
            return [None] * n
        half = (m - 1) // 2
    den = sum(float(k * k) for k in range(-half, half + 1))
    out_grid = []
    for i in range(m):
        c = min(max(i, half), m - 1 - half)
        num = 0.0
        for k in range(-half, half + 1):
            num += k * grid_v[c + k]
        out_grid.append(num / den / dt)
    out = []
    for t in ts:
        gi = int(round((t - ts[0]) / dt))
        gi = min(max(gi, 0), len(out_grid) - 1)
        out.append(out_grid[gi] if out_grid else None)
    return out


def _fill_gaps(ts, temps):
    """Fill feed gaps with interpolated samples (HUNT-321,
    polish round 48). Returns (ts, temps, back) where back
    maps each returned index to its input index, or -1 for
    an inserted sample.

    The smoothing in compute_ror_series is a trailing
    sample-count decay, and the delta window is a time
    span: a 60 s feed stall (the Pico/WebSocket dropout
    case) put one sample where sixty belonged, so the
    resume sample compressed a minute of rise into the
    trailing average (RoR sagged to 12.4 on a true 20.0
    line) and the delta window straddling the gap then
    overshot (35.2) for about 28 s after the resume.
    Artisan never sees this: smoothETBT resamples the
    temps onto a regular grid (linspace + fill_gaps)
    before any smoothing. The fill here is the same move,
    kept surgical: only a gap wider than 2.5x the median
    sample interval is filled, at the median interval,
    with straight line values between the bracketing
    samples, so a dense feed passes through untouched
    (every existing parity number is unchanged) and a
    flat stretch (no change samples, same temp both
    ends) fills flat. Inserted samples never reach the
    caller: the result maps back to the input points."""
    n = len(ts)
    diffs = sorted(ts[i + 1] - ts[i] for i in range(n - 1)
                   if ts[i + 1] > ts[i])
    if not diffs:
        return list(ts), list(temps), list(range(n))
    mid = len(diffs) // 2
    if len(diffs) % 2:
        dt = diffs[mid]
    else:
        dt = (diffs[mid - 1] + diffs[mid]) / 2.0
    if dt <= 0:
        return list(ts), list(temps), list(range(n))
    out_t = [ts[0]]
    out_v = [temps[0]]
    back = [0]
    for i in range(1, n):
        gap = ts[i] - ts[i - 1]
        if gap > 2.5 * dt:
            steps = int(gap / dt)
            if steps > 1800:
                steps = 1800
            for k in range(1, steps):
                ft = ts[i - 1] + dt * k
                if ft >= ts[i]:
                    break
                out_t.append(ft)
                out_v.append(temps[i - 1]
                             + (temps[i] - temps[i - 1])
                             * (ft - ts[i - 1]) / gap)
                back.append(-1)
        out_t.append(ts[i])
        out_v.append(temps[i])
        back.append(i)
    return out_t, out_v, back


def compute_ror_series(points, params, offline=False):
    """The one RoR implementation. points: [(t_sec, temp)] oldest
    first. params: the dict from ror_params(). Returns
    [(t_sec, ror_or_None)] aligned with the input."""
    if len(points) < 2:
        return [(t, None) for t, _v in points]
    ts = [float(p[0]) for p in points]
    # HUNT-125 (polish round 18): one NaN or Inf temp sample
    # used to poison the whole smoothing window (about 90 s
    # of NaN RoR live) because every smoothing and slope
    # step propagated it, and the offline clip never caught
    # it (NaN comparisons are all false). A non-finite temp
    # is a missing sample: it carries the last finite temp
    # (leading gaps take the first finite temp ahead), so
    # the slope math sees a flat spot instead of a poisoned
    # window. With no finite temp at all there is no curve
    # and every RoR is None.
    temps = []
    last = None
    for p in points:
        v = p[1]
        if _finite(v):
            last = float(v)
        temps.append(last)
    if last is None:
        return [(t, None) for t, _v in points]
    nxt = None
    for i in range(len(temps) - 1, -1, -1):
        if temps[i] is None:
            temps[i] = nxt
        else:
            nxt = temps[i]
    # HUNT-321: interpolate feed gaps onto the median
    # interval before any smoothing (see _fill_gaps);
    # _back maps the working series back to the input
    # points at the end.
    ts, temps, _back = _fill_gaps(ts, temps)
    if offline and params['spikes']:
        temps = _median_filter(temps, 5)
    curve_internal = 2 * params['curve_ui'] + 1
    if offline and params['optimal'] and params['polyfit']:
        sm = _hanning_smooth_series(temps, curve_internal)
    else:
        sm = _decay_smooth_series(temps, _decay_weights(curve_internal))
    span = float(params['span'])
    sg = offline and params['optimal'] and params['polyfit']
    sg_vals = _sg_series(ts, sm, span) if sg else None
    raw = []
    for i in range(len(ts)):
        if sg:
            raw.append(sg_vals[i] * 60.0 if sg_vals[i] is not None
                       else None)
        elif params['polyfit']:
            lo_t = ts[i] - span
            idx = [k for k in range(len(ts))
                   if lo_t - 1e-9 <= ts[k] <= ts[i]]
            # HUNT-179 (polish round 24): Artisan's polyfit
            # fits by sample count (the last max(2,
            # deltaTempSamples + 1) samples, canvas.py
            # compute_ror), never by time window alone. A
            # window holding only the sample itself (a
            # profile sampled slower than the delta span,
            # the normal shape of a recorded .alog) fit
            # nothing, and the delta fill below then
            # fabricated a flat 0.0 F/min that was stored
            # as the batch's RoR. Extend the window back
            # to the previous sample so the fit always has
            # the two points a slope needs.
            if len(idx) < 2 and i >= 1:
                idx = [i - 1, i]
            window = [(ts[k], sm[k]) for k in idx]
            slope = _linreg_slope(window)
            raw.append(slope * 60.0 if slope is not None else None)
        else:
            target = ts[i] - span
            j = -1
            for k in range(i, -1, -1):
                if ts[k] <= target + 1e-9:
                    j = k
                    break
            if j < 0:
                j = 0
            if j == i or ts[i] - ts[j] <= 0:
                raw.append(None)
            else:
                raw.append((sm[i] - _left_value(sm, j)) * 60.0
                           / (ts[i] - ts[j]))
    # delta smoothing (decay weights [1..round(internal/2)])
    delta_internal = 2 * params['delta_ui'] + 1
    filled = []
    last = None
    for r in raw:
        if r is None:
            filled.append(last if last is not None else 0.0)
        else:
            filled.append(r)
            last = r
    # HUNT-179: if no slope was computable anywhere, the
    # fill above has fabricated a flat 0.0 series out of
    # nothing. No RoR is the honest result (the stored
    # series then carries no rate_of_rise_f, and Detail,
    # Compare and the ghost draw no RoR line), never an
    # invented zero.
    if last is None:
        # HUNT-321: ts here is the gap filled working
        # series; the no-slope answer is the INPUT points.
        return [(t, None) for t, _v in points]
    if offline and params['optimal'] and params['polyfit']:
        smoothed = _hanning_smooth_series(filled, delta_internal)
    else:
        smoothed = _decay_smooth_series(
            filled, _decay_weights(int(round(delta_internal / 2.0))))
    if offline and params['spikes']:
        smoothed = _median_filter(smoothed, 3)
    aug = []
    for i in range(len(ts)):
        r = smoothed[i]
        if raw[i] is None and i == 0:
            r = None
        if offline:
            # HUNT-320 (polish round 48): the blanking
            # cap is len - 1, not len. Artisan's rule
            # (canvas.py) is RoR_start = min(charge + 10,
            # len - 1): the final sample always keeps its
            # RoR. The uncapped form blanked EVERY value
            # of a series with 10 or fewer samples, so a
            # sparse import (9 samples at 30 s spacing, a
            # whole 4 minute roast) saved with no RoR at
            # all on Detail, Compare, the ghost and the
            # .alog round trip, while the live path on
            # the same points read the true rate.
            if i < min(10, len(ts) - 1):
                r = None
            elif r is not None and (r < params['clip_lo']
                                    or r > params['clip_hi']):
                r = None
        aug.append(r)
    # HUNT-321: drop the inserted gap samples; the caller
    # gets exactly its own points back.
    out = []
    for k in range(len(ts)):
        if _back[k] >= 0:
            out.append((ts[k], aug[k]))
    return out


def ror_params():
    """Current RoR parameters from the batch tags, clamped to the
    Artisan UI ranges (span is allowed past the Artisan 30 s combo
    limit up to 120 s for slow home roasts; filters are not)."""
    vals = read_members(['RoRDeltaSpanSec', 'RoRCurveFilter',
                         'RoRDeltaFilter', 'RoRSmoothSpikes',
                         'RoRPolyfit', 'RoROptimalSmoothing',
                         'RoRClipLowF', 'RoRClipHighF'])

    def _clamp(v, lo, hi, dflt):
        try:
            v = int(v)
        except Exception:
            return dflt
        return max(lo, min(hi, v))

    lo = vals['RoRClipLowF']
    hi = vals['RoRClipHighF']
    # HUNT-122 (polish round 17): the Settings Ror clip
    # fields are plain numeric entries with no cross check,
    # so a transposed pair (low 50, high 40) reached the
    # tags as-is and the offline clip then rejected EVERY
    # RoR value (each one is below the low or above the
    # high), silently blanking the RoR curve on BatchDetail,
    # compare and ghost displays. The pair is ordered here,
    # the one place every consumer reads, so the band is
    # always the band the user meant.
    lo_f = float(lo) if lo is not None else -18.0
    hi_f = float(hi) if hi is not None else 81.0
    if lo_f > hi_f:
        lo_f, hi_f = hi_f, lo_f
    return {
        # HUNT-124 (polish round 18): the span clamp used to
        # allow 0, and a 0 s delta span collapses every slope
        # window onto its own point, so every raw slope came
        # back None and the None fill fabricated a flat 0.0
        # RoR on a curve actually rising 30 F/min (the SG
        # path disagreed and returned the true slope). The
        # Settings field is a plain numeric entry, so the
        # clamp here is the guard: a delta span is at least
        # one second.
        'span': _clamp(vals['RoRDeltaSpanSec'], 1, 120, 20),
        'curve_ui': _clamp(vals['RoRCurveFilter'], 0, 5, 1),
        'delta_ui': _clamp(vals['RoRDeltaFilter'], 0, 40, 3),
        'spikes': bool(vals['RoRSmoothSpikes']),
        'polyfit': bool(vals['RoRPolyfit']),
        'optimal': bool(vals['RoROptimalSmoothing']),
        'clip_lo': lo_f,
        'clip_hi': hi_f}


# Chart display ceiling for RoR (polish round 21, HUNT-160):
# every RoR chart in the project draws on a fixed axis
# (0 to 47 F/min on the Roast and BatchDetail charts, 0 to
# 40 on the Compare chart, set in the view definitions),
# and the canvas chart drops a segment whose endpoint sits
# outside its axis instead of clipping it at the edge, so
# an in-band RoR above the axis (a fast roast peaking at
# 54 F/min, inside the clip band) left a gap in the trace
# exactly where RoR was highest, and a trace that stayed
# above the axis drew nothing at all. Chart datasets clamp
# RoR into the axis range through chart_ror, so the line
# runs along the edge the way Artisan clips it. Display
# only: stored samples, the RateOfRiseF tag, the analyzer
# readouts and the phase table keep the true values.
ROR_CHART_MAX_F = 47.0
COMPARE_ROR_CHART_MAX_F = 40.0


def chart_ror(value, axis_max):
    """An RoR value clamped into a chart's fixed axis range
    for display (HUNT-160); None stays None."""
    if value is None:
        return None
    return min(axis_max, max(0.0, float(value)))


# Live RoR keeps a trailing buffer of (epoch ms, temp) samples in
# the _RoRLiveJson member (JSON), trimmed to the last 300 s. Every
# BeanTempF change recomputes the current RoR from the buffer with
# compute_ror_series, so the live value can never drift from the
# saved and ghost math.
ROR_BUFFER_MS = 300000


def _ror_buffer(temp, now_ms):
    raw = read_members(['_RoRLiveJson'])['_RoRLiveJson']
    samples = []
    if raw:
        try:
            samples = system.util.jsonDecode(raw)
        except:
            # HUNT-188 (polish round 26): bare except on
            # purpose, the HUNT-164 pattern. jsonDecode
            # throws a Java JSONException on malformed
            # JSON, which except Exception does not catch
            # in Jython, so a corrupt _RoRLiveJson raised
            # straight through this guard; and _live_ror
            # is called unguarded at the top of
            # on_bean_temp, so the whole temp change
            # handler died on every change. The same
            # widening is applied to every jsonDecode
            # guard in this module (alarm and playback
            # fired sets, alarm definitions, background
            # events, press slot contexts, target plan).
            samples = []
    # HUNT-201 (polish round 28): the decode guard above
    # only proves the text parsed; the decoded shape was
    # still trusted here, and a non-list ({"a": 1},
    # "hello", 123) or a junk entry ([123], [[now]],
    # [[now, "xyz"]]) raised out of _live_ror, which
    # on_bean_temp calls unguarded, on every temp change
    # for the rest of the roast (the raise lands before
    # the buffer rewrite below, so the corrupt value is
    # never overwritten and never heals mid-roast).
    # Sanitize with the HUNT-189 _bg_pairs rule: a
    # non-list reads as an empty buffer, and an entry
    # counts only when both its time and its temp read
    # as finite numbers.
    if not isinstance(samples, list):
        samples = []
    samples = [[float(s[0]), float(s[1])] for s in samples
               if isinstance(s, (list, tuple))
               and len(s) >= 2
               and _finite(s[0]) and _finite(s[1])]
    if samples and abs(temp - samples[-1][1]) > 50.0:
        # Probe jump (transport switch or simulator program wrap):
        # reseed instead of deriving a spike (kept from v3).
        samples = []
    samples.append([now_ms, float(temp)])
    cutoff = now_ms - ROR_BUFFER_MS
    samples = [s for s in samples if s[0] >= cutoff][-900:]
    system.tag.writeBlocking([path('_RoRLiveJson')],
                             [system.util.jsonEncode(samples)])
    return samples


def _live_ror(temp, now_ms):
    samples = _ror_buffer(temp, now_ms)
    if len(samples) < 2:
        return None
    t0 = samples[0][0]
    points = [((s[0] - t0) / 1000.0, s[1]) for s in samples]
    series = compute_ror_series(points, ror_params(), offline=False)
    for _t, r in reversed(series):
        if r is not None:
            return r
    return None


def on_weight_out(tag_path, current_value, initial_change):
    """WeightOutG valueChanged handler. The tag event
    script is a one line call to this function.

    HUNT-437 (polish round 62): the Summary card's
    Weight out field (HUNT-435) binds bidirectionally
    to the member, and a direct binding has no clamp:
    typing -30 wrote WeightOutG -30.0 straight to the
    tag and into the saved document, bypassing the
    HUNT-129 editor clamp and the HUNT-146 form clamp
    that zero a negative entry on every other path.
    The clamp lives here, at the member, so every
    writer gets it: a negative reading writes back as
    0, the unset value. The write back lands on 0,
    which is not negative, so the script settles."""
    if initial_change:
        return
    v = current_value.value
    if v is None:
        return
    try:
        neg = float(v) < 0
    except:
        return
    if neg:
        system.tag.writeBlocking([tag_path], [0.0])


def on_bean_temp(tag_path, current_value, initial_change):
    """BeanTempF valueChanged handler. The tag event script is a
    one line call to this function.

    Two jobs, both change driven (Eric, 2026-11-12):
    1. Derive RateOfRiseF with the Artisan parameterization
       (compute_ror_series over the live buffer).
    2. While a roast is active (State Roasting or Cooling), append
       one curve sample per temperature change to CurveSamples;
       roastery.batches writes those to batch_series at save time.
       In SeriesCaptureMode 'Group' a transaction group owns the
       series rows and this append is skipped.
    """
    temp = current_value.value
    if temp is None:
        return
    now = current_value.timestamp
    now_ms = long(now.getTime())
    if initial_change:
        _ror_buffer(temp, now_ms)
        # HUNT-343 (polish round 50): the initial change is
        # the one path that can leave RateOfRiseF holding a
        # value derived before a gateway restart while the
        # feed may never change again; clear it to the same
        # 0 the HUD's -- shows until a derivation exists.
        if read_members(['RateOfRiseF'])['RateOfRiseF']:
            write_members([('RateOfRiseF', 0.0)])
        write_members([('LastTempTime', now)])
        return
    if _sim_seeking(now_ms):
        # Cooling seek fast forward in progress (Simulated
        # source only): the device is racing through program
        # rows, so this change is a fast forward artifact, not
        # a roast sample. Advance the seek one step (its
        # landing reseeds the RoR buffer and opens the
        # deferred between batch window) and keep the live
        # pipeline muted until then, so sessions are not
        # flooded with chart rebuilds at the seek's tick rate
        # (polish round 3, HUNT-22: that flood, plus the old
        # blocking seek loop inside drop(), is the window in
        # which dock clicks were swallowed whole).
        if read_members(['ActiveSource'])['ActiveSource'] \
                == 'Simulated':
            sim_seek_advance()
            return
        # HUNT-350 (polish round 50): the seek mute leaked
        # across sources. A seek flag left fresh by an
        # interrupted sim session (a killed client, a
        # gateway restart mid seek) muted the whole
        # BeanTempF pipeline for whichever source was
        # selected until the flag's staleness expiry: a
        # WebSocket roast charged inside the window
        # recorded no curve, no RoR and no freshness for
        # its first minute-plus, silently. The seek belongs
        # to the simulator; on any other source the flag
        # is abandoned state, so clear it and process the
        # change normally.
        write_members([('SimSeeking', False),
                       ('SimSeekTargetSec', -1)])
    ror = _live_ror(temp, now_ms)
    vals = read_members(['State', 'StartTime', 'FanLevel', 'HeatLevel',
                         'SeriesCaptureMode', 'RateOfRiseF'])
    if ror is not None:
        write_members([('RateOfRiseF', ror),
                       ('LastTempTime', now)])
    else:
        # HUNT-343 (polish round 50): no derivation is
        # possible (the buffer reseeded on a probe jump or
        # a dead feed, or it has not filled yet). The old
        # code wrote nothing, so the tag held its last
        # pre-death value indefinitely while the HUD
        # showed --; clear it so tag consumers see the
        # same nothing the screen shows. LastTempTime
        # still advances: the change itself is the feed
        # freshness the Roast page pill reads (HUNT-345).
        pairs = [('LastTempTime', now)]
        if vals['RateOfRiseF']:
            pairs.append(('RateOfRiseF', 0.0))
        write_members(pairs)
    # HUNT-343 (polish round 50): a reading of 0 F or
    # below is a dead source, not data (a selected
    # WebSocket/Mqtt source with no feed holds exactly
    # 0.0, and a bean probe in a roast never reads
    # freezing). It must not enter the recorded curve,
    # the between batch window or the live analytics
    # (a 0 would also become the turning point minimum);
    # the RoR buffer above still sees it, so the jump
    # reseed arms the recovery when the feed returns.
    live = temp > 0
    if (live and vals['State'] in ('Roasting', 'Cooling')
            and vals['StartTime'] is not None
            and vals['SeriesCaptureMode'] != 'Group'):
        elapsed = int((now_ms - vals['StartTime'].getTime()) / 1000)
        append_curve_sample(elapsed, now, temp,
                            ror if ror is not None else 0.0,
                            vals['FanLevel'], vals['HeatLevel'])
    if not live:
        return
    try:
        # Between batch capture (Tier 3 item 20) rides the same
        # change path: after DROP, samples stage into the BBP
        # window until the next CHARGE finalizes them.
        _bbp_capture(float(temp), now, now_ms)
    except Exception:
        pass
    try:
        _live_analytics(float(temp), now_ms, ror)
    except Exception:
        # Turning point, AUC and alarms ride on the temp change;
        # a failure here must never break RoR or sampling.
        pass
    try:
        # Press capture tail (polish round 3, HUNT-22): the
        # last presses of a burst leave ring slots no later
        # press will reconcile, and invokeLater does not
        # fire in any scope on this build (proven in the round
        # 3 audit). The temp change path is the one always on
        # gateway rhythm, so it carries the tail; reconcile
        # self limits to slots past the grace age.
        reconcile_press_pending()
    except Exception:
        pass


# ------------------------------------------------------- display texts
# Polish round 1, items 4, 5 and 6: the HUD and the Roast page
# read three library published texts instead of computing
# their own values in view expression bindings (the pattern
# AnalyzerRorText and BgDeviationText already established).
# Each publisher writes only on change, so a steady roast does
# not churn the tags.

_SEP = u' \u00b7 '  # HUNT-605: unicode literal, not a chr(183) byte string
STATS_IDLE_TEXT = _SEP.join(['Dry --:-- --', 'Mai --:-- --',
                             'Dev --:-- --', 'DTR --'])


def _publish(member, text):
    cur = read_members([member])[member]
    if cur != text:
        write_members([(member, text)])


def ror_display_text(ror):
    """The HUD RoR reading under Artisan's live display
    convention (polish round 1 item 4; the Artisan source
    evidence is written up in docs/coffee-roaster-app.md).
    Artisan's delta LCD shows its '--' placeholder whenever
    the delta value is None or outside the RoR limits, and
    its plotted RoR holds no values before the roast's
    turning point region. So: before the turning point
    confirms, and whenever the true value falls outside
    [RoRClipLowF, RoRClipHighF], the HUD reads '--'. After
    the turning point it reads the true computed value. The
    RateOfRiseF tag and the stored samples always keep the
    true value; only this display text is gated."""
    vals = read_members(['State', 'TurningPointElapsedSec',
                         'RoRClipLowF', 'RoRClipHighF'])
    if vals['State'] not in ('Roasting', 'Dropped', 'Cooling',
                             'Complete'):
        return '--'
    tp = vals['TurningPointElapsedSec']
    if tp is None or tp < 0 or ror is None:
        return '--'
    lo = vals['RoRClipLowF']
    lo = float(lo) if lo is not None else -18.0
    hi = vals['RoRClipHighF']
    hi = float(hi) if hi is not None else 81.0
    # HUNT-391 (polish round 55): order the pair the way
    # ror_params does (HUNT-122); read unordered, a
    # transposed Settings entry blanked the HUD reading
    # for values inside the band the user meant.
    if lo > hi:
        lo, hi = hi, lo
    if ror < lo or ror > hi:
        return '--'
    return '%d' % int(round(float(ror)))


def update_ror_display(ror):
    try:
        _publish('RateOfRiseDisplayText', ror_display_text(ror))
    except Exception:
        pass


def phase_label():
    """The roast phase for the HUD (polish round 1 item 6),
    computed in roast order from State plus the stamped event
    elapsed tags. Second Crack is a sub state of Development:
    it shows only once FC Start is stamped too, so an early
    or stray SC stamp can never relabel a young roast. The
    old view expression checked the SC tag first and showed
    'Second Crack' at 03:08 of a roast with no first crack."""
    vals = read_members(['State', 'DryEndElapsedSec',
                         'FirstCrackStartElapsedSec',
                         'SecondCrackStartElapsedSec'])
    state = vals['State']
    if state == 'Idle':
        return 'Pre-charge'
    if state == 'Complete':
        return 'Complete'
    if state == 'Cooling':
        return 'Cooling'
    if state == 'Dropped':
        return 'Dropped'
    fc = vals['FirstCrackStartElapsedSec']
    fc = fc if fc is not None else -1
    sc = vals['SecondCrackStartElapsedSec']
    sc = sc if sc is not None else -1
    if sc >= 0 and fc >= 0:
        return 'Second Crack'
    if fc >= 0:
        return 'Development'
    dry = vals['DryEndElapsedSec']
    if dry is not None and dry >= 0:
        return 'Maillard'
    return 'Drying'


def update_phase_label():
    try:
        _publish('PhaseLabel', phase_label())
    except Exception:
        pass


def shares_100(durations, total):
    """Whole percent shares of durations that always sum to
    100 (HUNT-63). Largest remainder: floor every exact share,
    then hand the leftover points to the largest fractional
    parts (ties go to the longer duration). Independent
    rounding can sum to 99 or 101: a live roast read Dry 44,
    Mai 22, Dev 33. Returns ints aligned with durations, or
    Nones when the total is not positive. When the durations
    do not cover the total (a partial roast with phases still
    missing), the shares cannot sum to 100 by construction,
    so plain rounding is used instead."""
    if total is None or float(total) <= 0:
        return [None] * len(durations)
    total = float(total)
    # HUNT-286 (polish round 43): a negative stored
    # duration (a corrupt phases block) kept its
    # negative floor through the handout below, so the
    # BatchDetail stats line printed -12% beside the
    # 00:00 the same value clamps to in _mmss.
    # Durations are never negative by meaning
    # (HUNT-121); clamp at entry, so the clamped sum
    # drives both paths. Builtins only, per the
    # extraction contract noted at HUNT-268.
    durations = [max(0.0, float(d)) for d in durations]
    if abs(sum(durations) - total) > 1.0:
        return [int(round(float(d) * 100.0 / total))
                for d in durations]
    exact = [float(d) * 100.0 / total for d in durations]
    floors = [int(math.floor(e)) for e in exact]
    left = 100 - sum(floors)
    order = sorted(range(len(exact)),
                   key=lambda i: (exact[i] - floors[i], exact[i]),
                   reverse=True)
    # HUNT-250 (polish round 36): the handout stopped
    # after one pass over order, but when the durations
    # sum to less than the total (inside the 1.0 s
    # window above) the exact shares sum to less than
    # 100 and left can exceed the number of durations:
    # shares_100([10, 10], 21) returned [48, 48],
    # summing to 96 under a docstring that promises
    # 100, and the single pass also handed a point to
    # a zero duration ([10, 10, 0] read [48, 48, 1]).
    # The leftover now cycles over the nonzero
    # durations in the same largest remainder order
    # until it is spent; a zero duration never collects
    # a point. When the durations sum to the total the
    # leftover is smaller than the count and the cycle
    # never wraps, so the HUNT-63 result is unchanged.
    eligible = [i for i in order if float(durations[i]) > 0]
    k = 0
    while left > 0 and eligible:
        floors[eligible[k % len(eligible)]] += 1
        left -= 1
        k += 1
    # HUNT-268 (polish round 40): the over case HUNT-250
    # left behind. When the durations sum to slightly MORE
    # than the total (still inside the 1.0 s window), the
    # exact shares sum to more than 100, the floors can
    # already exceed 100 and left goes negative, and the
    # floors returned as-is: shares_100([10.4, 10.4], 20.0)
    # returned [52, 52] (104) and [6, 6, 6] of 17.5
    # returned [34, 34, 34] (102), against this function's
    # sum to 100 contract, on BatchDetail's stats line,
    # which feeds it the stored phase splits and totalSec
    # (float splits occur in foreign documents). Points
    # now come back off in the reverse remainder order
    # (smallest fractional part first, ties to the shorter
    # duration), one full pass at a time, and a share
    # never drops below zero. The correction is
    # self-contained (math and builtins only) because
    # several suites extract this function by name into a
    # bare namespace (the round 27 extraction contract).
    if left < 0:
        down = sorted(range(len(exact)),
                      key=lambda i: (exact[i] - floors[i],
                                     exact[i]))
        while left < 0:
            progressed = False
            for i in down:
                if left >= 0:
                    break
                if floors[i] > 0:
                    floors[i] -= 1
                    left += 1
                    progressed = True
            if not progressed:
                break
    return floors


def _stats_mmss(sec):
    sec = int(max(0, round(float(sec))))
    return '%d:%02d' % (sec // 60, sec % 60)


def _phase_splits():
    """The clamped phase durations and their total, shared
    by stats_line_text and phase_share_pcts (HUNT-319,
    polish round 48: the two must never describe different
    phases). Returns (durs, total, drop, fc_c) with None
    for a phase that has not happened, or None when there
    is no roast to split (Idle, or no StartTime).

    HUNT-121 (polish round 17): event stamps carry no
    ordering guard (a late Dry End can be stamped after FC
    Start, on the Controls buttons or by correcting a
    missed press), and the raw differences then read as a
    negative Maillard duration, a negative share and a
    negative DTR. A phase ends when the next phase
    starts, so the boundaries are made monotonic here:
    dry end clamps to FC start and to Drop, FC start
    clamps to Drop. Unstamped events keep the -1 sentinel
    and are never clamped against."""
    vals = read_members(['State', 'StartTime', 'DryEndElapsedSec',
                         'FirstCrackStartElapsedSec',
                         'DropElapsedSec'])
    state = vals['State']
    if state == 'Idle' or vals['StartTime'] is None:
        return None
    elapsed = float(elapsed_sec(vals['StartTime']))
    dry = vals['DryEndElapsedSec']
    dry = float(dry) if dry is not None else -1.0
    fc = vals['FirstCrackStartElapsedSec']
    fc = float(fc) if fc is not None else -1.0
    drop = vals['DropElapsedSec']
    drop = float(drop) if drop is not None else -1.0
    total = drop if drop >= 0 else elapsed
    dry_c = dry
    if fc >= 0 and dry_c >= 0:
        dry_c = min(dry_c, fc)
    if drop >= 0 and dry_c >= 0:
        dry_c = min(dry_c, drop)
    fc_c = fc
    if drop >= 0 and fc_c >= 0:
        fc_c = min(fc_c, drop)
    starts = [0.0, dry_c, fc_c]
    ends = [dry_c, fc_c, drop]
    # HUNT-497 (polish round 72): Drop closes the phase
    # in progress. The current phase extended only while
    # Roasting, so an early Drop (HUNT-493) collapsed the
    # live stats: pre Dry End every phase read --:--, pre
    # FC Start Maillard vanished, although Drop ended the
    # roast at a known total and the saved document splits
    # that total. The in-progress phase (Drying with no
    # Dry End, Maillard with Dry End and no FC Start)
    # closes at Drop; later phases stay absent, so Dev
    # and DTR still read -- with no FC Start stamp.
    current = 2 if fc_c >= 0 else 1 if dry_c >= 0 else 0
    durs = []
    for i in range(3):
        # HUNT-508 (polish round 73): a missed Dry End
        # with FC Start stamped. Drying extended to now
        # while Roasting, fabricating a phase whose end
        # was never stamped, then vanished at Drop. The
        # convention, here and on the saved surfaces:
        # Dry and Mai are absent when no Dry End stamp
        # exists and FC Start does, in Roasting and
        # after Drop alike; Dev and DTR stay real. The
        # HUNT-497 early Drop shape (no Dry End, no FC
        # Start) still closes Drying at Drop.
        if i == 0 and dry_c < 0 and fc_c >= 0:
            durs.append(None)
        elif ends[i] >= 0 and starts[i] >= 0:
            durs.append(ends[i] - starts[i])
        elif (state == 'Roasting' and starts[i] >= 0
                and (i == 0 or ends[i - 1] >= 0)):
            durs.append(max(0.0, elapsed - starts[i]))
        elif (drop >= 0 and i == current
                and starts[i] >= 0
                and (i == 0 or ends[i - 1] >= 0)):
            durs.append(max(0.0, drop - starts[i]))
        else:
            durs.append(None)
    return (durs, total, drop, fc_c)


def phase_share_pcts():
    """(dry, mai, dev) whole percent shares for the phase
    bar segment texts (HUNT-319, polish round 48). The
    bar's own view expressions rounded each segment's
    share independently, so a dropped roast read
    33/33/33 = 99 (or 29/43/29 = 101) while the stats
    line on the same page, using shares_100, summed to
    100: the two disagreed by a point on the same roast.
    The shares now come from here, the same clamped
    splits and the same shares_100 as the stats line,
    published to the PhaseDrySharePct, PhaseMaiSharePct
    and PhaseDevSharePct tags by update_stats_line; the
    bar reads them in its post Drop branch. -1 marks a
    phase with no duration (or no roast), which the bar
    reads as 'use the raw share', today's behavior for
    the shapes the splits do not cover."""
    splits = _phase_splits()
    if splits is None:
        return (-1, -1, -1)
    durs, total = splits[0], splits[1]
    shown = [d for d in durs if d is not None]
    shares = shares_100(shown, total)
    out = []
    k = 0
    for d in durs:
        if d is not None:
            s = shares[k]
            k += 1
            out.append(int(s) if s is not None else -1)
        else:
            out.append(-1)
    return tuple(out)


def stats_line_text():
    """The Roast page stats line (polish round 1 item 5),
    computed in the library so the durations and the
    percentages always describe the same phases. The old
    view expression took durations from the stamped events
    but percentages from the target plan splits, so an
    unstamped phase read '--:-- 43%'. Now: a completed phase
    shows its actual duration and its actual share of the
    total (the drop total once dropped, elapsed so far
    before that); the current phase shows its live duration
    and live share; future phases show -- for both; DTR
    shows -- until Drop, then the actual value."""
    splits = _phase_splits()
    if splits is None:
        return STATS_IDLE_TEXT
    durs, total, drop, fc_c = splits
    shown = [d for d in durs if d is not None]
    shares = shares_100(shown, total)
    share_by_idx = {}
    k = 0
    for i, d in enumerate(durs):
        if d is not None:
            share_by_idx[i] = shares[k]
            k += 1
    segs = []
    for i in range(3):
        if durs[i] is not None:
            segs.append((_stats_mmss(durs[i]),
                         ('%d%%' % share_by_idx[i])
                         if share_by_idx[i] is not None else '--'))
        else:
            segs.append(('--:--', '--'))
    if drop >= 0:
        # HUNT-367 (polish round 52): with no FC Start
        # stamp this line's development segment reads
        # '--:-- --' (unstamped, above), but DTR printed
        # 0% (the dev duration defaulted to 0 for the
        # ratio). On THIS line the phase is absent, so
        # its share is absent too: '--'. The stored
        # document is a different model (its splits
        # default FC Start to the drop per HUNT-134, so
        # development is a real zero length phase there
        # and its stored dtrPct stays 0.0); the '--'
        # rule is display side, here and in the
        # PhasesBar DTR label.
        if fc_c < 0:
            dtr = '--'
        else:
            dev_dur = drop - fc_c
            dtr = ('%.0f%%' % (dev_dur * 100.0 / drop)) \
                if drop > 0 else '--'
    else:
        dtr = '--'
    return _SEP.join(['Dry %s %s' % segs[0], 'Mai %s %s' % segs[1],
                      'Dev %s %s' % segs[2], 'DTR %s' % dtr])


def update_stats_line():
    try:
        _publish('StatsLineText', stats_line_text())
    except Exception:
        pass
    # HUNT-319: the phase bar's segment shares ride the
    # same publication cadence (see phase_share_pcts).
    try:
        pcts = phase_share_pcts()
        names = ['PhaseDrySharePct', 'PhaseMaiSharePct',
                 'PhaseDevSharePct']
        cur = read_members(names)
        want = [(names[i], pcts[i]) for i in range(3)]
        if any(cur[names[i]] != pcts[i] for i in range(3)):
            write_members(want)
    except Exception:
        pass


# ------------------------------------------------------- live analytics
# Turning point, AUC and the alarm table, all computed on the
# bean temp change path from the same stored samples and tags
# the rest of the app reads (single sensor: the one BT curve).

TP_RISE_F = 5.0


def _track_turning_point(temp, elapsed):
    """Live turning point: the running bean temp minimum after
    charge, confirmed once the temp has risen TP_RISE_F above
    that minimum. Artisan reads the TP off a finished curve as
    the minimum between charge and first crack (findTPint);
    live, the same point is published as soon as the rise
    confirms it, and a lower minimum before first crack moves
    it, matching the offline read."""
    vals = read_members(['_TpMinTempF', '_TpMinElapsedSec',
                         'TurningPointElapsedSec',
                         'TurningPointTempF'])
    min_t = vals['_TpMinTempF']
    min_e = vals['_TpMinElapsedSec']
    # HUNT-89: the old strict less-than kept the EARLIEST
    # sample holding the minimum; Artisan findTPint scans
    # backward, so the LATEST tied sample is the turning
    # point. Less-than-or-equal keeps the latest, matching
    # the offline read in _computed_for and _phase_analysis.
    if min_e is None or min_e < 0 or temp <= min_t:
        min_t, min_e = temp, elapsed
        write_members([('_TpMinTempF', min_t),
                       ('_TpMinElapsedSec', min_e)])
    if temp >= min_t + TP_RISE_F:
        if (vals['TurningPointElapsedSec'] != min_e
                or vals['TurningPointTempF'] != min_t):
            write_members([('TurningPointElapsedSec', int(min_e)),
                           ('TurningPointTempF', float(min_t))])
            build_marks()


def auc_between(points, begin_sec, base):
    """Trapezoid area between the bean curve and the base temp,
    from begin_sec on, in degree minutes. Segments are clipped
    to the range with an interpolated temp at begin_sec (the
    same shape as batches._auc_range): a segment straddling
    the begin event contributes only its part after the
    event, instead of being dropped whole. HUNT-62: the old
    form kept only points at or after begin_sec, so with the
    default fixed base of 212 F it undercounted the live AUC
    by the straddling segment (about 0.5 F-min on 1 s samples
    with a Dry End begin, about 8 F-min on a 30 s grid; the
    Artisan profileAUC shape counts the segment ending at
    the begin sample, the live updateAUC counts the newest
    segment each tick, and this clipped form is the exact
    integral from the begin second). Segments at or below
    the base contribute nothing. points: [(t_sec, temp)]
    oldest first."""
    if begin_sec is None:
        return 0.0
    pts = [(float(t), float(v)) for t, v in points]
    auc = 0.0
    for i in range(len(pts) - 1):
        t0, v0 = pts[i]
        t1, v1 = pts[i + 1]
        if t1 <= begin_sec or t1 <= t0:
            continue
        a = max(t0, float(begin_sec))
        va = v0 + (v1 - v0) * (a - t0) / (t1 - t0)
        avg = (va + v1) / 2.0
        if avg > base:
            auc += (avg - base) * (t1 - a) / 60.0
    return auc


def _auc_begin(vals):
    """Resolve the AUC begin setting to (begin_sec, base_temp).
    begin_sec is None while the chosen begin event has not
    happened yet. With AucBaseFromEvent the base is the bean
    temp at the begin event (Artisan's AUCbaseFlag)."""
    name = vals['AucBegin'] or 'TP'
    base = float(vals['AucBaseTempF'] or 0.0)
    # HUNT-131 (polish round 18): the fixed AUC base is a
    # plain Settings numeric entry with no validation, and
    # it is subtracted from every curve temp in the
    # integral, so a typo like -1000 inflated every AUC
    # readout about 20x with no sign anything was wrong.
    # The base is a bean temperature by meaning; clamp it
    # to the plausible bean temp band at this single read
    # point (the HUNT-122 pattern). The from-event override
    # below replaces it with a real recorded temp and is
    # not clamped.
    base = min(500.0, max(100.0, base))
    if name == 'Charge':
        if vals['AucBaseFromEvent']:
            base = float(vals['ChargeTempF'] or base)
        return 0, base
    if name == 'Dry End':
        sec, tmp = vals['DryEndElapsedSec'], vals['DryEndTempF']
    elif name == 'FC Start':
        sec, tmp = (vals['FirstCrackStartElapsedSec'],
                    vals['FirstCrackStartTempF'])
    else:
        sec, tmp = (vals['TurningPointElapsedSec'],
                    vals['TurningPointTempF'])
    if sec is None or sec < 0:
        return None, base
    if vals['AucBaseFromEvent']:
        base = float(tmp or base)
    return int(sec), base


def update_live_auc(ror):
    """Recompute the live AUC readouts from the recorded curve
    samples: temps are the truth, the integral is recomputed
    from them on every change and never accumulated, so it
    cannot drift. The guide projects when the AUC target is
    reached at the current RoR, solving Artisan's quadratic
    (RoR/2) t^2 + (BT - base) t + (AUC - target) = 0 for its
    smallest positive root (updateAUCguide)."""
    vals = read_members(['State', 'StartTime', 'AucBegin',
                         'AucBaseTempF', 'AucBaseFromEvent',
                         'AucTargetFMin', 'AucGuideEnabled',
                         'ChargeTempF', 'DryEndElapsedSec',
                         'DryEndTempF', 'FirstCrackStartElapsedSec',
                         'FirstCrackStartTempF',
                         'TurningPointElapsedSec',
                         'TurningPointTempF', 'DropElapsedSec',
                         'BeanTempF'])
    if vals['StartTime'] is None or vals['State'] == 'Idle':
        return
    begin_sec, base = _auc_begin(vals)
    points = [(float(p['t']), float(p['bt']))
              for p in curve_points()]
    drop_sec = vals['DropElapsedSec']
    if drop_sec is not None and drop_sec >= 0:
        # HUNT-361 (polish round 52): clip AT Drop with
        # an interpolated endpoint instead of dropping
        # the straddling segment whole. The saved AUC
        # (batches._doc_auc, the same definition)
        # integrates to the Drop second exactly; the
        # filter form stopped at the last sample before
        # Drop, so the live readout at Drop and the
        # saved value differed by the partial segment.
        clipped = []
        for p in points:
            if p[0] <= drop_sec:
                clipped.append(p)
            else:
                if clipped and clipped[-1][0] < drop_sec:
                    t0, v0 = clipped[-1]
                    frac = (float(drop_sec) - t0) / (p[0] - t0)
                    clipped.append((float(drop_sec),
                                    v0 + (p[1] - v0) * frac))
                break
        points = clipped
    auc = (auc_between(points, begin_sec, base)
           if begin_sec is not None else 0.0)
    fc_sec = vals['FirstCrackStartElapsedSec']
    since_fc = (auc_between(points, int(fc_sec), base)
                if fc_sec is not None and fc_sec >= 0 else 0.0)
    guide = -1
    target = float(vals['AucTargetFMin'] or 0.0)
    bt = float(vals['BeanTempF'] or 0.0)
    if (vals['AucGuideEnabled'] and ror is not None and ror > 0
            and 0 < auc < target):
        disc = (bt - base) ** 2 - 2.0 * ror * (auc - target)
        if disc >= 0:
            t_min = (-(bt - base) + math.sqrt(disc)) / ror
            if t_min > 0:
                guide = (elapsed_sec(vals['StartTime'])
                         + int(t_min * 60))
    write_members([('AucLiveFMin', auc),
                   ('AucSinceFcFMin', since_fc),
                   ('AucGuideElapsedSec', guide)])


ALARM_GUARD_MEMBERS = {'Dry End': 'DryEndElapsedSec',
                       'FC Start': 'FirstCrackStartElapsedSec',
                       'FC End': 'FirstCrackEndElapsedSec',
                       'SC Start': 'SecondCrackStartElapsedSec',
                       'SC End': 'SecondCrackEndElapsedSec',
                       'Drop': 'DropElapsedSec'}


def _text(v):
    """A stored text member read as text: the string
    itself, else '' (HUNT-226, polish round 33). The
    alarm definition consumers below trusted the text
    members of each definition dict; a container stored
    in one printed as its Python repr in the Settings
    table and rode into the editor staging tags."""
    return v if isinstance(v, basestring) else ''


def _alarm_enabled(a):
    """An alarm definition's enabled flag read strictly
    (HUNT-401, polish round 56): a real bool reads as
    itself, a number reads as nonzero, and the common
    false spellings ('false', '0', 'no', 'off', any case,
    padded) read as disabled; anything else, including a
    missing flag, reads as enabled, the documented
    default. evaluate_alarms used raw Python truthiness,
    so the string 'false' (a hand edited or imported
    AlarmDefsJson) was truthy and the alarm fired while
    its own Settings table showed it on; both readers
    now share this one coercion."""
    v = a.get('enabled', True)
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, long, float)):
        return v != 0
    if isinstance(v, basestring):
        return v.strip().lower() not in ('false', '0',
                                          'no', 'off')
    return True


def _alarm_offset(a):
    """An alarm definition's offsetSec as an int, or
    None when it does not read as a number at all
    (HUNT-403, polish round 56): the coercion goes
    through float, so a fractional offset reads the
    same however it was stored (10.9 and '10.5' both
    truncate to 10, '10' reads as 10). The evaluator
    used int() directly, so the string '10.5' raised
    and silently disabled the whole alarm while the
    same value as a JSON float worked. The table and
    the editor map None to 0 for display (the
    HUNT-181 rule: the table is where the user fixes
    the entry); the evaluator skips the alarm."""
    try:
        return int(float(a.get('offsetSec') or 0))
    except Exception:
        return None


def _alarm_choice(a, key, default, allowed):
    """An alarm definition's enumerated field (source,
    cond, action) read strictly (HUNT-402, polish
    round 56): missing or empty reads as the field's
    documented default, an exact allowed value reads
    as itself, and any other non-empty value returns
    None, which makes the evaluator skip the alarm.
    The evaluator used to improvise around junk: any
    cond that was not exactly '>=' compared as '<='
    (a 'GT' or '=' cond silently inverted the alarm),
    any source that was not exactly 'RoR' or 'Time'
    read the bean temp (a lowercase 'ror' or padded
    'BT ' became a BT alarm), and any action that was
    not exactly 'Message' behaved as Banner (a
    lowercase 'message' never latched). A definition
    the evaluator cannot read as written does not
    fire at all, the HUNT-181 skip-one rule applied
    to the enumerated fields."""
    v = _text(a.get(key))
    if not v:
        return default
    return v if v in allowed else None


def _join_texts(texts):
    """Join banner or toast texts, each distinct text
    once (HUNT-411, polish round 56): two definitions
    carrying the same message (byte identical
    duplicates, or two alarms that happen to share a
    message) printed it twice ('MSG | MSG') in
    AlarmText and in the AlarmMessageText toast,
    while the latch side already deduped by key.
    Display dedupes the same way; order is first
    occurrence order."""
    out = []
    for t in texts:
        if t not in out:
            out.append(t)
    return ' | '.join(out)


def alarm_definitions():
    """The alarm table from the AlarmDefsJson tag: a JSON list
    of Artisan style definitions {name, enabled, guard,
    offsetSec, source, cond, value, message, action}, where
    guard is an event the alarm arms after, source is BT, RoR
    or Time (elapsed seconds), cond is >= or <=, and action is
    Banner (shows while the condition holds) or Message
    (latches until the next charge or reset)."""
    raw = read_members(['AlarmDefsJson'])['AlarmDefsJson']
    if not raw:
        return []
    try:
        defs = system.util.jsonDecode(raw)
    except:
        # HUNT-188: bare except, see _ror_buffer (a Java
        # JSONException escapes except Exception).
        return []
    if not isinstance(defs, list):
        return []
    # HUNT-181 (polish round 24): a list entry that is not
    # a dict (a hand edited or corrupted AlarmDefsJson)
    # raised AttributeError out of every consumer's a.get,
    # and evaluate_alarms sits in the middle of
    # _live_analytics, so one junk entry silently stopped
    # the stats line, dock actions, analyzer, deviation,
    # playback and suggestions on every temp change for
    # the whole roast. Definitions are dicts; anything
    # else is not a definition.
    return [a for a in defs if isinstance(a, dict)]


def _alarm_key(a):
    """A Message alarm's latch identity (HUNT-255,
    polish round 37): a signature of the definition's
    CONDITION fields (guard, offset, source, cond,
    value, action), read through the coercion helpers,
    so the latch survives edits to OTHER rows of the
    alarm table. The fired set used to store the
    definition's list position; deleting or inserting
    a definition before a latched one shifted its
    index, the latched alarm read as never fired and
    latched again (a duplicate AlarmMessageSeq toast,
    the one shot HUNT-19 made sequence based so it
    cannot be missed), and the stale index could
    resurrect a different alarm's message in the
    Complete branch or dangle past the end of the
    list. Two definitions with identical fields share
    a key; they carry the same condition and message,
    so latching together is the same user outcome.
    HUNT-405 (polish round 56): the name and message
    are NOT part of the identity. They are the alarm's
    payload, not its condition, and including them
    made a text edit indistinguishable from a new
    alarm: editing a latched alarm's message mid-roast
    re-latched it (a second toast for the same
    physical alarm) and the same edit at Complete made
    the latched message vanish, because the stored key
    no longer matched any definition. With the payload
    out of the key, a text edit simply renames the
    showing latch, in the roast and on the Complete
    screen; editing a condition field still makes a
    new alarm, which is the distinction that matters.
    Two definitions that differ only in name or
    message now share a key: the first to latch shows
    both texts in the banner (the texts are read off
    the current definitions), and the toast carries
    the first one's message."""
    def num(v):
        return float(v) if _finite(v) else _text(v)
    return system.util.jsonEncode([
        _text(a.get('guard')),
        num(a.get('offsetSec')), _text(a.get('source')),
        _text(a.get('cond')), num(a.get('value')),
        _text(a.get('action'))])


def _playback_key(e):
    """A background playback event's fired identity
    (HUNT-255): the coerced (t, kind, level) triple,
    so restaging a ghost mid-roast cannot shift a
    fired event's position and re-fire its prompt,
    the positional defect the alarm latch had."""
    t = e.get('t')
    lvl = e.get('level')
    return system.util.jsonEncode([
        float(t) if _finite(t) else None,
        _text(e.get('kind')),
        float(lvl) if _finite(lvl) else _text(lvl)])


def _fired_keys(raw, items, keyfn):
    """Read a fired set tag as identity keys
    (HUNT-255). Entries written by this build are key
    strings and pass through; a numeric entry is a
    legacy list position and resolves against the
    CURRENT items (exact when the list has not changed
    since the latch, which is every latch written
    before this fix in an unedited table); anything
    else is junk and drops, the HUNT-187/202 non-list
    rule applied per entry. The decode itself keeps
    the HUNT-188 bare except and the HUNT-202
    non-list rule."""
    if not raw:
        return []
    try:
        fired = system.util.jsonDecode(raw)
    except:
        # HUNT-188: bare except, see _ror_buffer.
        return []
    if not isinstance(fired, list):
        return []
    out = []
    for entry in fired:
        if isinstance(entry, basestring):
            if entry not in out:
                out.append(entry)
        elif isinstance(entry, bool):
            continue
        elif isinstance(entry, (int, long, float)) \
                and float(entry) == int(float(entry)) \
                and 0 <= int(entry) < len(items):
            k = keyfn(items[int(entry)])
            if k not in out:
                out.append(k)
    return out


def _alarm_guard_elapsed(guard, vals):
    # HUNT-226 (polish round 33): a non-string guard (a
    # list or dict inside a hand edited or corrupted
    # AlarmDefsJson definition) raised TypeError:
    # unhashable type out of the ALARM_GUARD_MEMBERS.get
    # below, and evaluate_alarms sits in the middle of
    # _live_analytics, so one junk definition froze
    # every publisher behind it for the whole roast
    # (the HUNT-181/202 impact class). A guard that is
    # not a string reads as an unknown guard (the None
    # path: the alarm never arms), the outcome a
    # numeric guard already had.
    if guard is not None and not isinstance(guard, basestring):
        return None
    if guard in (None, '', 'None', 'Charge'):
        return 0
    if guard == 'TP':
        v = vals['TurningPointElapsedSec']
    else:
        member = ALARM_GUARD_MEMBERS.get(guard)
        if member is None:
            return None
        v = vals[member]
    if v is None or v < 0:
        return None
    return int(v)


def evaluate_alarms():
    """Evaluate the alarm table against the live tags and
    publish AlarmText / AlarmActive for the Roast page banner.
    An alarm arms only once its guard event has happened plus
    its offset seconds."""
    members = ['State', 'StartTime', 'BeanTempF', 'RateOfRiseF',
               '_AlarmFiredJson', 'TurningPointElapsedSec',
               'AlarmMessageSeq', 'DropTempF']
    members += list(ALARM_GUARD_MEMBERS.values())
    vals = read_members(members)
    if (vals['State'] not in ('Roasting', 'Dropped', 'Cooling')
            or vals['StartTime'] is None):
        if vals['State'] == 'Idle':
            write_members([('AlarmText', ''), ('AlarmActive', False)])
        elif vals['State'] == 'Complete':
            # HUNT-76: a Banner alarm fired during the roast
            # used to stay on the Complete screen forever (the
            # roast is over but nothing re-evaluates alarms in
            # Complete, so the text never cleared even after
            # the bean cooled below the threshold). The roast
            # is over, so Banner texts clear at Finish; a
            # latched Message alarm keeps showing, per its
            # documented rule (latched until the next charge
            # or reset). This branch runs on the Finish press
            # itself (finish records the press after writing
            # Complete) and on any later press or alarm edit
            # while Complete.
            # HUNT-255 (polish round 37): the latched
            # set reads as identity keys through
            # _fired_keys (which keeps the HUNT-188 bare
            # except decode and the HUNT-202 non-list
            # rule); the positional read here resurrected
            # whatever definition then sat at a latched
            # index after a mid-roast table edit.
            defs = alarm_definitions()
            fired = _fired_keys(vals['_AlarmFiredJson'],
                                defs, _alarm_key)
            texts = []
            for a in defs:
                # HUNT-404 (polish round 56): the
                # Complete branch never checked the
                # enabled flag, so a Message alarm the
                # user disabled mid-roast (its text
                # correctly gone for the rest of the
                # roast) reappeared on the Complete
                # screen at Finish. A disabled
                # definition stays off in every state;
                # the action reads through the same
                # strict choice as the live branch.
                if not _alarm_enabled(a):
                    continue
                if (_alarm_choice(a, 'action', 'Banner',
                                  ALARM_ACTIONS) == 'Message'
                        and _alarm_key(a) in fired):
                    # HUNT-239 (polish round 35): the
                    # message and name read through
                    # _text, the HUNT-226 treatment the
                    # table and editor already got; the
                    # evaluator itself was missed, so a
                    # container message or name raised
                    # TypeError in the join below and,
                    # through _live_analytics, froze
                    # every publisher behind alarm
                    # evaluation for the whole roast. A
                    # container reads as absent and the
                    # name / 'Alarm' fallbacks apply.
                    texts.append(_text(a.get('message'))
                                 or _text(a.get('name'))
                                 or 'Alarm')
            write_members([('AlarmText', _join_texts(texts)),
                           ('AlarmActive', bool(texts))])
        return
    elapsed = elapsed_sec(vals['StartTime'])
    # HUNT-255 (polish round 37): the fired set reads
    # as identity keys through _fired_keys (the
    # HUNT-188 bare except decode and the HUNT-202
    # non-list rule live there now); a positional set
    # corrupted the latch on any mid-roast table edit.
    defs = alarm_definitions()
    fired = _fired_keys(vals['_AlarmFiredJson'], defs,
                        _alarm_key)
    texts = []
    new_msgs = []
    fired_changed = False
    for a in defs:
        # HUNT-401 (polish round 56): the enabled flag
        # reads through _alarm_enabled; raw truthiness
        # fired an alarm stored as the string 'false'.
        if not _alarm_enabled(a):
            continue
        g = _alarm_guard_elapsed(a.get('guard'), vals)
        # HUNT-181: the value conversion below has always
        # been guarded (a bad value skips one alarm); the
        # offset conversion was not, so an offsetSec of
        # 'abc' raised ValueError out of the whole
        # evaluation and, through _live_analytics, froze
        # every live publisher for the rest of the roast.
        # A bad offset skips the one alarm, like a bad
        # value. HUNT-403 (polish round 56): the coercion
        # itself now lives in _alarm_offset and goes
        # through float, so a fractional offset stored
        # as a string ('10.5') truncates like the same
        # value stored as a number instead of silently
        # disabling the alarm.
        offset = _alarm_offset(a)
        if offset is None:
            continue
        if g is None or elapsed < g + offset:
            continue
        # HUNT-402 (polish round 56): the enumerated
        # fields read through _alarm_choice; a non-empty
        # value outside the allowed set skips the alarm
        # instead of silently becoming the opposite
        # comparison (cond), the bean temp (source), or
        # a banner (action).
        src = _alarm_choice(a, 'source', 'BT',
                            ALARM_SOURCES)
        cond = _alarm_choice(a, 'cond', '>=', ('>=', '<='))
        action = _alarm_choice(a, 'action', 'Banner',
                               ALARM_ACTIONS)
        if src is None or cond is None or action is None:
            continue
        if src == 'RoR':
            v = float(vals['RateOfRiseF'] or 0.0)
        elif src == 'Time':
            v = float(elapsed)
        else:
            # HUNT-501 (polish round 72): a press during a
            # simulator seek re-evaluates alarms here, and
            # raw BeanTempF is the seek artifact: a Dry End
            # stamped in the Undo Drop rewind latched a
            # BT <= 300 Message alarm at artifact 245.8 F
            # against a real 392 F, and it stayed latched
            # through Complete. BT alarms read the same
            # seek corrected temp the stamps and press
            # rows carry (HUNT-495).
            v = float(_seek_corrected_temp(
                vals['BeanTempF'], vals['DropTempF']) or 0.0)
        try:
            target = float(a.get('value'))
        except Exception:
            continue
        hit = (v >= target if cond == '>=' else v <= target)
        # HUNT-239: the message reads through _text,
        # see the Complete branch above.
        msg = _text(a.get('message')) or _text(a.get('name')) \
            or 'Alarm'
        if action == 'Message':
            key = _alarm_key(a)
            if hit and key not in fired:
                fired.append(key)
                fired_changed = True
                new_msgs.append(msg)
            if key in fired:
                texts.append(msg)
        elif hit:
            texts.append(msg)
    pairs = [('AlarmText', _join_texts(texts)),
             ('AlarmActive', bool(texts))]
    if fired_changed:
        pairs.append(('_AlarmFiredJson',
                      system.util.jsonEncode(fired)))
    if new_msgs:
        # Polish phase 3: the latched Message value the Roast
        # page watches to fire a one shot Periscope toast. Only
        # NEW latches write it, so the page's property change
        # script toasts once per latch, not per evaluation.
        # Polish phase 4 (HUNT-19): AlarmMessageSeq increments
        # on every new latch batch, and the page's toast
        # trigger watches the SEQUENCE, not the text: two
        # latches carrying identical message text write the
        # same AlarmMessageText twice (no value change, no
        # property change, a missed toast), while the
        # sequence always changes.
        pairs.append(('AlarmMessageText',
                      _join_texts(new_msgs)))
        pairs.append(('AlarmMessageSeq',
                      int(vals['AlarmMessageSeq'] or 0) + 1))
    write_members(pairs)


def _live_analytics(temp, now_ms, ror):
    try:
        # The deviation tile reads the variable length target
        # plan (Tier 3 item 17), which a view expression cannot
        # do; the library publishes the text instead, the same
        # pattern as BgDeviationText.
        update_plan_deviation(temp)
    except Exception:
        pass
    vals = read_members(['State', 'StartTime',
                         'FirstCrackStartElapsedSec'])
    state = vals['State']
    if (state not in ('Roasting', 'Cooling', 'Dropped')
            or vals['StartTime'] is None):
        try:
            update_projection_line(temp, 0, ror)
        except:
            pass
        return
    elapsed = int((now_ms - vals['StartTime'].getTime()) / 1000)
    if (state == 'Roasting'
            and (vals['FirstCrackStartElapsedSec'] or -1) < 0):
        _track_turning_point(temp, elapsed)
    update_live_auc(ror)
    evaluate_alarms()
    update_bg_deviation(temp, elapsed)
    # Tier 2 items 11, 13 and 14 ride the same temp change path.
    # Each is isolated: a failure in one must never break the
    # others or the RoR and sampling work above.
    for fn in (evaluate_playback, evaluate_suggestions):
        try:
            fn(temp, elapsed)
        except Exception:
            pass
    try:
        update_analyzer()
    except Exception:
        pass
    # Polish round 1 display texts ride the same path, after
    # the turning point tracking above so a TP confirmed by
    # this very sample is already visible to the RoR gate.
    update_ror_display(ror)
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    try:
        update_projection_line(temp, elapsed, ror)
    except:
        pass


def _reset_live_analytics():
    write_members([('TurningPointElapsedSec', -1),
                   ('TurningPointTempF', 0.0),
                   ('_TpMinTempF', 0.0), ('_TpMinElapsedSec', -1),
                   ('AucLiveFMin', 0.0), ('AucSinceFcFMin', 0.0),
                   ('AucGuideElapsedSec', -1),
                   ('AlarmText', ''), ('AlarmActive', False),
                   ('AlarmMessageText', ''),
                   ('_AlarmFiredJson', ''),
                   ('BgDeviationText', '--'),
                   ('PlaybackText', ''), ('PlaybackActive', False),
                   ('_PlaybackFiredJson', ''),
                   ('SuggestionText', ''),
                   ('SuggestionActive', False),
                   ('SuggestionKind', ''),
                   ('_DrySuggested', False),
                   ('_FcSuggested', False),
                   ('AnalyzerSec', -1),
                   ('AnalyzerTimeText', '--:--'),
                   ('AnalyzerBtText', '--'),
                   ('AnalyzerRorText', '--'),
                   ('AnalyzerBgText', '--'),
                   ('AnalyzerDevText', '--'),
                   ('AnalyzerHasBg', False),
                   ('RateOfRiseDisplayText', '--'),
                   ('PhaseLabel', 'Pre-charge'),
                   ('StatsLineText', STATS_IDLE_TEXT),
                   # HUNT-319 (polish round 48): the
                   # published phase shares reset with
                   # the stats line they mirror; -1
                   # reads as no shares on the bar.
                   ('PhaseDrySharePct', -1),
                   ('PhaseMaiSharePct', -1),
                   ('PhaseDevSharePct', -1)])
    try:
        system.tag.writeBlocking(
            [PROJECTION_LINE_TAG], ['Proj: --'])
    except:
        pass


def clear_roast_again_outcome():
    """HUNT-434 (polish round 61): clear the Roast
    Again staging pair. Called by reset_batch (every
    fresh workspace route passes through it, and
    roast_again writes its own values after its reset
    call), by save_current_batch once the repeat roast
    lands, and by confirm_delete when the deleted
    batch is the staged source."""
    system.tag.writeBlocking(
        [ROAST_AGAIN_SOURCE_TAG, ROAST_AGAIN_OUTCOME_TAG],
        [0, ''])


def clear_background(self=None):
    """Clear the staged background ghost (Settings Background
    Clear button): drop the staged points and label and
    rebuild the overlays. Pending playback prompts die with
    the ghost (Tier 2 item 11)."""
    system.tag.writeBlocking(
        [BACKGROUND_JSON, '[default]Roastery/BackgroundLabel',
         BACKGROUND_DROP_TAG, BACKGROUND_EVENTS_TAG],
        ['', '', -1.0, ''])
    write_members([('BgPhaseDrySec', -1), ('BgPhaseFcSec', -1),
                   ('BgPhaseDropSec', -1),
                   ('BgDeviationText', '--'),
                   ('PlaybackText', ''), ('PlaybackActive', False),
                   ('_PlaybackFiredJson', '')])
    build_overlays()
    if self is not None:
        show_toast(self, 'Background cleared', 'success')


# ------------------------------------------------------- alarm editor
# The Settings Alarms section edits the AlarmDefsJson table
# through these functions: a read only table dataset plus a
# per alarm editor on view custom props (the same custom prop
# plus library pattern the batch editor uses).

ALARM_EDITOR_COLS = ['idx', 'name', 'enabled', 'guard',
                     'offsetSec', 'source', 'cond', 'value',
                     'message', 'action']
ALARM_GUARDS = ['None', 'Charge', 'TP', 'Dry End', 'FC Start',
                'FC End', 'SC Start', 'SC End', 'Drop']
ALARM_SOURCES = ['BT', 'RoR', 'Time']
ALARM_ACTIONS = ['Banner', 'Message']


def alarms_table_dataset():
    rows = []
    for i, a in enumerate(alarm_definitions()):
        # HUNT-181 (polish round 24): the same unguarded
        # conversions as evaluate_alarms; a malformed
        # stored definition broke the Settings alarms
        # table outright. A bad offset reads as 0 and a
        # bad value as blank here: the table is where the
        # user fixes the entry, so it must render it, not
        # die on it.
        # HUNT-403 (polish round 56): the offset reads
        # through the evaluator's own _alarm_offset
        # (float coercion), so a stored '10.5' shows 10
        # here like it arms at 10; an offset that does
        # not read as a number at all shows 0, the
        # HUNT-181 display rule below.
        offset = _alarm_offset(a)
        if offset is None:
            offset = 0
        # The value column must be one type: seeded
        # definitions carry JSON ints (430) while the
        # editor always writes floats (430.0), and
        # toDataSet refuses the mix, throwing inside
        # _save_alarm_defs AFTER the definitions were
        # written, which silently ate the table refresh,
        # the note and the toast on every Add and on any
        # Save past the first row (polish round 3,
        # HUNT-30). Uniform Double here; the definitions
        # themselves keep their stored shape.
        try:
            value = (float(a.get('value'))
                     if a.get('value') is not None else None)
        except Exception:
            value = None
        # HUNT-226 (polish round 33): the text columns
        # read through _text; a container stored in one
        # either raised out of toDataSet (the guard
        # column) or printed as its Python repr (name,
        # source, message), in the very table the user
        # opens to fix the entry.
        rows.append([i, _text(a.get('name')),
                     _alarm_enabled(a),
                     _text(a.get('guard')) or 'None',
                     offset,
                     _text(a.get('source')) or 'BT',
                     _text(a.get('cond')) or '>=',
                     value,
                     _text(a.get('message')),
                     _text(a.get('action')) or 'Banner'])
    return system.dataset.toDataSet(ALARM_EDITOR_COLS, rows)


def alarms_startup(self):
    self.view.custom.alarmsDs = alarms_table_dataset()
    self.view.custom.alarmCount = len(alarm_definitions())
    if alarm_definitions():
        alarm_editor_load(self, 0)


ALARM_EDITOR = '[default]Roastery/AlarmEditor'
ALARM_EDITOR_FIELDS = ('Idx', 'Name', 'Message', 'Enabled',
                       'Guard', 'OffsetSec', 'Source', 'Cond',
                       'Value', 'Action')


def _ed_paths():
    return [ALARM_EDITOR + '/' + f for f in ALARM_EDITOR_FIELDS]


def alarm_editor_load(self, idx):
    defs = alarm_definitions()
    idx = int(idx)
    if idx < 0 or idx >= len(defs):
        return
    a = defs[idx]
    self.view.custom.alarmIdx = idx
    # HUNT-181: guarded like the table dataset; loading a
    # malformed definition into the editor must show it
    # (offset 0, value 0) so it can be fixed, not raise.
    # HUNT-403 (polish round 56): the offset reads
    # through _alarm_offset like the table and the
    # evaluator, None mapping to the 0 display value.
    offset = _alarm_offset(a)
    if offset is None:
        offset = 0
    try:
        value = float(a.get('value') or 0)
    except Exception:
        value = 0.0
    # HUNT-226 (polish round 33): the text fields read
    # through _text, the table dataset's rule; a
    # container stored in one rode into the editor
    # staging tags verbatim (the Guard tag ended up
    # holding the list itself).
    system.tag.writeBlocking(
        _ed_paths(),
        [idx, _text(a.get('name')), _text(a.get('message')),
         _alarm_enabled(a),
         _text(a.get('guard')) or 'None',
         offset, _text(a.get('source')) or 'BT',
         _text(a.get('cond')) or '>=', value,
         _text(a.get('action')) or 'Banner'])


def alarm_editor_load_idx(self):
    """Load whichever alarm the index dropdown currently
    shows (its value lives in the AlarmEditor/Idx tag)."""
    idx = system.tag.readBlocking(
        [ALARM_EDITOR + '/Idx'])[0].value
    alarm_editor_load(self, int(idx or 0))


def _alarm_editor_idx(self):
    idx = system.tag.readBlocking(
        [ALARM_EDITOR + '/Idx'])[0].value
    return int(idx or 0)


def _alarm_from_editor(self):
    # The editor fields are bound to the AlarmEditor staging
    # tags: view.custom property bindings push library values
    # into components but never write user edits back in this
    # build (proven in the Tier 1 verify round), while tag
    # bindings are the app's proven bidirectional path.
    vals = system.tag.readBlocking(_ed_paths())
    d = dict((f, v.value) for f, v in
             zip(ALARM_EDITOR_FIELDS, vals))
    return {'name': d.get('Name') or 'Alarm',
            'enabled': bool(d.get('Enabled')),
            'guard': d.get('Guard') or 'None',
            'offsetSec': int(d.get('OffsetSec') or 0),
            'source': d.get('Source') or 'BT',
            'cond': d.get('Cond') or '>=',
            'value': float(d.get('Value') or 0),
            'message': d.get('Message') or '',
            'action': d.get('Action') or 'Banner'}


def _save_alarm_defs(self, defs):
    system.tag.writeBlocking([path('AlarmDefsJson')],
                             [system.util.jsonEncode(defs)])
    self.view.custom.alarmsDs = alarms_table_dataset()
    self.view.custom.alarmCount = len(defs)
    try:
        evaluate_alarms()
    except Exception:
        pass


def alarm_editor_save(self):
    defs = alarm_definitions()
    idx = _alarm_editor_idx(self)
    entry = _alarm_from_editor(self)
    if 0 <= idx < len(defs):
        defs[idx] = entry
    else:
        defs.append(entry)
        idx = len(defs) - 1
    _save_alarm_defs(self, defs)
    self.view.custom.alarmIdx = idx
    self.view.custom.alarmNote = ('Saved alarm %d: %s'
                                  % (idx + 1, entry['name']))
    show_toast(self, 'Alarm saved: %s' % entry['name'], 'success')


def alarm_editor_add(self):
    defs = alarm_definitions()
    entry = _alarm_from_editor(self)
    defs.append(entry)
    _save_alarm_defs(self, defs)
    alarm_editor_load(self, len(defs) - 1)
    self.view.custom.alarmNote = ('Added alarm %d: %s'
                                  % (len(defs), entry['name']))
    # Polish round 3 (HUNT-28): Save toasted but Add and
    # Delete only wrote the note line; the editor's feedback
    # now goes through the toast choke point on all three.
    show_toast(self, 'Alarm added: %s' % entry['name'],
               'success')


def alarm_editor_delete(self):
    defs = alarm_definitions()
    idx = _alarm_editor_idx(self)
    if 0 <= idx < len(defs):
        gone = defs.pop(idx)
        _save_alarm_defs(self, defs)
        self.view.custom.alarmNote = ('Deleted alarm: %s'
                                      % (gone.get('name') or ''))
        show_toast(self, 'Alarm deleted: %s'
                   % (gone.get('name') or ''), 'success')
        if defs:
            alarm_editor_load(self, min(idx, len(defs) - 1))
    else:
        # HUNT-382 (polish round 53): with no alarm in
        # range (the last one already deleted, or a stale
        # editor index) the delete silently did nothing
        # and the old 'Deleted alarm' note stayed on
        # screen, claiming a deletion that never happened.
        # Refuse out loud, the way the target plan editor
        # does ('Pick a point to delete first.').
        self.view.custom.alarmNote = (
            'Select an alarm to delete first.')


# ------------------------------------------------- backup settings
# HUNT-461 (polish round 65): the standing settings a
# whole-log backup (bundle version 2, roastery.batches)
# carries beside the log, as one explicit allowlist of
# CurrentBatch members. Only configuration Eric sets in
# Settings and expects to survive a gateway rebuild is
# here: the alarm definitions, the phase and DTR targets,
# the legacy target points and the target plan, the RoR
# parameters, the AUC settings, the curve display options,
# the playback and suggestion switches, the custom event
# slot names, kinds and enabled flags, the compare
# alignment event and PhaseFromBg. Deliberately NOT here:
# State and every live or per-roast value (temps, event
# stamps, Fan and Heat, the metadata form staging, the
# batch number), ActiveSource and the source addresses
# (machine wiring, and switching a feed under a restore
# would be a surprise), the capture mode switches, the
# deprecated RoRSmoothingSec, the unused lite alarm tags,
# ThemeMode (a per-device display choice) and
# PeriscopeAvailable (never set by the app).
#
# Each spec row is (member, kind, low, high): kind int,
# float, bool, choice (low is the allowed tuple), text
# (high is the length cap), alarmdefs and targetplan (the
# two JSON string members, validated through the same
# rules their editors enforce). The numeric ranges are the
# editor and consumer clamps: ror_params for the RoR
# family, the dropdown option sets for display, the AUC
# base band _auc_begin clamps to, validate_target_plan's
# 50 to 500 F for target temps. A value outside its range
# in a FILE is refused by validate_backup_settings, never
# clamped into a different setting than the file asked
# for; backup_settings sanitizes what the app itself
# writes (HUNT-462), so its own backup always restores.

SETTINGS_BACKUP_SPEC = [
    ('AlarmDefsJson', 'alarmdefs', None, None),
    ('PhaseDryTargetSec', 'int', 0, 7200),
    ('PhaseMaillardTargetSec', 'int', 0, 7200),
    ('PhaseDevTargetSec', 'int', 0, 7200),
    ('DTRTargetPct', 'float', 0.0, 100.0),
    ('TargetChargeTempF', 'float', 50.0, 500.0),
    ('TargetDryEndSec', 'int', 0, 7200),
    ('TargetDryEndTempF', 'float', 50.0, 500.0),
    ('TargetFCSec', 'int', 0, 7200),
    ('TargetFCTempF', 'float', 50.0, 500.0),
    ('TargetDropSec', 'int', 0, 7200),
    ('TargetDropTempF', 'float', 50.0, 500.0),
    ('TargetPlanJson', 'targetplan', None, None),
    ('RoRDeltaSpanSec', 'int', 1, 120),
    ('RoRCurveFilter', 'int', 0, 5),
    ('RoRDeltaFilter', 'int', 0, 40),
    ('RoRSmoothSpikes', 'bool', None, None),
    ('RoRPolyfit', 'bool', None, None),
    ('RoROptimalSmoothing', 'bool', None, None),
    ('RoRClipLowF', 'float', -1000.0, 1000.0),
    ('RoRClipHighF', 'float', -1000.0, 1000.0),
    ('AucBegin', 'choice',
     ('Charge', 'TP', 'Dry End', 'FC Start'), None),
    ('AucBaseTempF', 'float', 100.0, 500.0),
    ('AucBaseFromEvent', 'bool', None, None),
    ('AucTargetFMin', 'float', 0.0, 100000.0),
    ('AucGuideEnabled', 'bool', None, None),
    ('ProjectionEnabled', 'bool', None, None),
    ('ProjectionMode', 'choice', ('Linear', 'Quadratic'),
     None),
    ('DisplaySmoothing', 'int', 0, 5),
    ('DispBtWidth', 'int', 1, 5),
    ('DispBtStyle', 'choice',
     ('solid', 'dashed', 'dotted'), None),
    ('DispRorWidth', 'int', 1, 5),
    ('DispRorStyle', 'choice',
     ('solid', 'dashed', 'dotted'), None),
    ('DispGhostWidth', 'int', 1, 5),
    ('DispGhostStyle', 'choice',
     ('solid', 'dashed', 'dotted'), None),
    ('DispRorFill', 'bool', None, None),
    ('DispMarkerSize', 'choice', (2, 4, 6, 8, 10), None),
    ('DispAxisFormat', 'choice', ('m:ss', 'mm:ss'), None),
    ('PlaybackEnabled', 'bool', None, None),
    ('PlaybackSound', 'bool', None, None),
    ('SuggestDryEndEnabled', 'bool', None, None),
    ('SuggestFcEnabled', 'bool', None, None),
]
for _slot in (1, 2, 3, 4):
    SETTINGS_BACKUP_SPEC += [
        ('CustomEvent%dName' % _slot, 'text', None, 200),
        ('CustomEvent%dKind' % _slot, 'text', None, 200),
        ('CustomEvent%dEnabled' % _slot, 'bool', None, None)]
SETTINGS_BACKUP_SPEC += [
    ('CompareAlignEvent', 'choice',
     ('charge', 'dryEnd', 'fcStart', 'fcEnd', 'scStart',
      'scEnd', 'drop'), None),
    ('PhaseFromBg', 'bool', None, None),
]


def _has_unpaired_surrogate(value):
    """True when any string inside a decoded value carries
    an unpaired UTF-16 surrogate (HUNT-468, polish round
    66). A whole-string lone surrogate in a backup file
    decodes into a Java string the plan used to pass, and
    the insert loop's jsonEncode then threw mid-restore,
    after earlier batches had landed, behind a refusal
    message. Jython indexes a unicode string by code
    point, so a valid surrogate pair (an emoji) is one
    character whose ord is past 0xFFFF and passes, while
    indexing a lone surrogate throws (iterating the
    string throws the same way, so the scan is by
    index); a defensive range check covers any runtime
    that hands the halves over separately. Pure ASCII
    text, most of a bundle, clears in one encode."""
    if isinstance(value, basestring):
        try:
            value.encode('ascii')
            return False
        except Exception:
            pass
        for i in range(len(value)):
            try:
                code = ord(value[i])
            except Exception:
                return True
            if 0xD800 <= code <= 0xDFFF:
                return True
        return False
    if isinstance(value, dict):
        for k in value:
            if _has_unpaired_surrogate(k) \
                    or _has_unpaired_surrogate(value[k]):
                return True
    if isinstance(value, (list, tuple)):
        for v in value:
            if _has_unpaired_surrogate(v):
                return True
    return False


def _clean_backup_text(text):
    """Text with NULs and unpaired surrogates removed
    (HUNT-462): the characters a restore refuses, dropped
    from what the app itself writes into a backup so its
    own file stays restorable."""
    kept = []
    for i in range(len(text)):
        try:
            ch = text[i]
            code = ord(ch)
        except Exception:
            continue
        if code == 0 or 0xD800 <= code <= 0xDFFF:
            continue
        kept.append(ch)
    return u''.join(kept)


def _sanitize_backup_value(kind, lo, hi, v):
    """One stored setting sanitized to its spec row for
    the backup bundle (HUNT-462), as (keep, value). The
    Settings editors do not enforce the restore ranges
    (clearing the RoR Span field writes 0), so the backup
    used to carry editor-reachable values restore then
    refused whole, batches included. Numbers clamp into
    range, text truncates to its cap with NULs and lone
    surrogates stripped, and a value with no restorable
    reading (null, non-numeric, non-finite, a non-bool
    bool, a choice outside its set, a JSON member its
    validator refuses) is omitted: a member the file
    does not carry is simply not restored."""
    if kind == 'bool':
        return (True, v) if isinstance(v, bool) \
            else (False, None)
    if kind in ('int', 'float'):
        if isinstance(v, bool) or not _finite(v):
            return (False, None)
        f = min(max(float(v), float(lo)), float(hi))
        return (True, int(f) if kind == 'int' else f)
    if kind == 'choice':
        if isinstance(v, bool):
            return (False, None)
        for opt in lo:
            if v == opt:
                return (True, opt)
        return (False, None)
    if kind == 'text':
        if not isinstance(v, basestring):
            return (False, None)
        return (True, _clean_backup_text(
            _clean_backup_text(v)[:hi]))
    if kind in ('alarmdefs', 'targetplan'):
        if not isinstance(v, basestring) \
                or _settings_has_nul(v) \
                or _has_unpaired_surrogate(v):
            return (False, None)
        try:
            if kind == 'alarmdefs':
                _validate_alarm_defs_text(v)
            else:
                _validate_target_plan_text(v)
        except:
            return (False, None)
        return (True, v)
    return (False, None)


def backup_settings():
    """The allowlisted standing settings as one dict for
    the version 2 backup bundle (HUNT-461), read in one
    tag read and sanitized to the spec (HUNT-462), so a
    backup the app writes always restores: values inside
    their ranges ride exactly as stored, byte for byte
    (the two JSON members included), and only a value the
    editors let out of range is clamped, truncated or
    omitted."""
    names = [row[0] for row in SETTINGS_BACKUP_SPEC]
    vals = read_members(names)
    out = {}
    for member, kind, lo, hi in SETTINGS_BACKUP_SPEC:
        keep, value = _sanitize_backup_value(
            kind, lo, hi, vals[member])
        # HUNT-546: a reserved custom name set straight
        # on the tag (the Settings fields bind the tags)
        # is omitted, the HUNT-462 rule: the app's own
        # backup must always restore, and restore
        # refuses a reserved name.
        if keep and member.startswith('CustomEvent') \
                and member.endswith('Name') \
                and reserved_custom_name(value):
            keep = False
        if keep:
            out[member] = value
    # HUNT-599 (polish round 82): the target family
    # rides as a set. A valid stored plan syncs the
    # scalars in the file; with no valid plan an
    # invalid legacy set is omitted whole, so the
    # app's own backup always restores.
    _pts = _stored_target_plan()
    # Only sync from a plan that itself rides in the
    # file: a stored plan the sanitizer omits (a string
    # point the plan reader coerces) must not stamp its
    # endpoints onto the scalars, or the file's legacy
    # set can order wrong and refuse its own restore.
    if _pts is not None and 'TargetPlanJson' in out:
        out['TargetChargeTempF'] = _pts[0][1]
        out['TargetDropSec'] = int(_pts[-1][0])
        out['TargetDropTempF'] = _pts[-1][1]
        if len(_pts) == 4:
            out['TargetDryEndSec'] = int(_pts[1][0])
            out['TargetDryEndTempF'] = _pts[1][1]
            out['TargetFCSec'] = int(_pts[2][0])
            out['TargetFCTempF'] = _pts[2][1]
    elif _legacy_target_violation(
            dict((m, out.get(m)) for m in
                 TARGET_SCALAR_RANGES)) is not None:
        for _m in list(TARGET_SCALAR_RANGES) + [
                'TargetPlanJson']:
            out.pop(_m, None)
    return out


def _settings_has_nul(value):
    """True when any string inside a decoded settings
    value carries a NUL character (HUNT-458's rule applied
    to settings: a NUL can never be written back to a tag
    or a text column, so it is refused in the plan)."""
    if isinstance(value, basestring):
        return u'\x00' in value
    if isinstance(value, dict):
        for k in value:
            if _settings_has_nul(k) \
                    or _settings_has_nul(value[k]):
                return True
    if isinstance(value, (list, tuple)):
        for v in value:
            if _settings_has_nul(v):
                return True
    return False


def _validate_alarm_defs_text(raw):
    """The AlarmDefsJson backup value checked strictly
    (HUNT-461): a JSON list of at most 100 definitions,
    each carrying the nine fields the alarm editor writes,
    with the editor's choice sets for guard, source, cond
    and action. The live readers tolerate junk by skipping
    a definition (HUNT-181 and friends); a restore must
    not, because it would replace a working alarm table
    with one whose junk rows silently never fire. Extra
    keys are allowed and ride verbatim. HUNT-467 (polish
    round 66): the whole text is capped, so an extra key
    cannot ride a megabyte into the tag and tax every
    alarm parse on every temp tick. HUNT-469: the parsed
    definitions are checked for NUL and unpaired
    surrogates, which ride the outer string as JSON
    escapes the settings walk cannot see."""
    if not isinstance(raw, basestring) or len(raw) > 32768:
        raise ValueError('the backup settings alarm '
                         'definitions are malformed.')
    if not raw.strip():
        return
    try:
        defs = system.util.jsonDecode(raw)
    except:
        raise ValueError('the backup settings alarm '
                         'definitions are not readable JSON.')
    if not isinstance(defs, list) or len(defs) > 100:
        raise ValueError('the backup settings alarm '
                         'definitions are malformed.')
    if _settings_has_nul(defs) \
            or _has_unpaired_surrogate(defs):
        raise ValueError('the backup settings alarm '
                         'definitions contain an invalid '
                         'character.')
    for a in defs:
        if not isinstance(a, dict):
            raise ValueError('an alarm definition in the '
                             'backup settings is malformed.')
        name = a.get('name')
        message = a.get('message')
        offset = a.get('offsetSec')
        value = a.get('value')
        if not isinstance(name, basestring) \
                or not name.strip() or len(name) > 200 \
                or not isinstance(message, basestring) \
                or len(message) > 500 \
                or not isinstance(a.get('enabled'), bool) \
                or a.get('guard') not in ALARM_GUARDS \
                or isinstance(offset, bool) \
                or isinstance(offset, basestring) \
                or not _finite(offset) \
                or float(offset) != int(float(offset)) \
                or int(float(offset)) < -86400 \
                or int(float(offset)) > 86400 \
                or a.get('source') not in ALARM_SOURCES \
                or a.get('cond') not in ('>=', '<=') \
                or isinstance(value, bool) \
                or isinstance(value, basestring) \
                or not _finite(value) \
                or abs(float(value)) > 100000.0 \
                or a.get('action') not in ALARM_ACTIONS:
            raise ValueError('an alarm definition in the '
                             'backup settings is malformed.')


def _validate_target_plan_text(raw):
    """The TargetPlanJson backup value checked through
    the designer's own validator (HUNT-461): empty means
    the legacy four points, anything else must decode to
    a point list validate_target_plan accepts."""
    if not isinstance(raw, basestring):
        raise ValueError('the backup settings target plan '
                         'is malformed.')
    if not raw.strip():
        return
    try:
        data = system.util.jsonDecode(raw)
    except:
        raise ValueError('the backup settings target plan '
                         'is not readable JSON.')
    if not isinstance(data, list):
        raise ValueError('the backup settings target plan '
                         'is malformed.')
    pts = []
    for p in data:
        if not isinstance(p, (list, tuple)) or len(p) != 2 \
                or isinstance(p[0], bool) \
                or isinstance(p[1], bool) \
                or isinstance(p[0], basestring) \
                or isinstance(p[1], basestring) \
                or not _finite(p[0]) or not _finite(p[1]):
            raise ValueError('the backup settings target '
                             'plan is malformed.')
        pts.append((float(p[0]), float(p[1])))
    err = validate_target_plan(pts)
    if err:
        raise ValueError('the backup settings target plan '
                         'is invalid: %s'
                         % err.replace(
                             ' Nothing was saved.', ''))


def validate_backup_settings(settings):
    """Validate a decoded bundle settings object COMPLETELY
    (HUNT-461) and return the (member, value) write pairs
    in allowlist order, or raise ValueError with a plain
    reason. Nothing is written here: the restore plan runs
    this before its first insert, so hostile settings
    refuse the whole bundle with zero writes. Only
    allowlisted members may appear; a member the file does
    not carry is simply not restored. Types are strict (a
    bool is not an int, a string is not a number), because
    the editors can only produce the strict shapes."""
    if not isinstance(settings, dict):
        raise ValueError('the backup settings are '
                         'malformed.')
    if _settings_has_nul(settings):
        raise ValueError('the backup settings contain an '
                         'invalid character.')
    known = dict((row[0], row)
                 for row in SETTINGS_BACKUP_SPEC)
    for key in settings:
        if key not in known:
            # HUNT-467: echo at most 40 characters with
            # control characters stripped, so a hostile
            # key cannot flood the toast or break the
            # note across lines.
            echo = []
            for ch in _clean_backup_text(key):
                if ord(ch) >= 32 and ord(ch) != 127:
                    echo.append(ch)
            raise ValueError(
                'the backup settings carry an unknown '
                'setting (%s).' % u''.join(echo)[:40])
    pairs = []
    for member, kind, lo, hi in SETTINGS_BACKUP_SPEC:
        if member not in settings:
            continue
        v = settings[member]
        bad = ValueError('the backup setting %s is '
                         'malformed.' % member)
        if kind == 'bool':
            if not isinstance(v, bool):
                raise bad
            pairs.append((member, v))
        elif kind == 'int':
            if isinstance(v, bool) \
                    or isinstance(v, basestring) \
                    or not _finite(v) \
                    or float(v) != int(float(v)) \
                    or int(float(v)) < lo \
                    or int(float(v)) > hi:
                raise bad
            pairs.append((member, int(float(v))))
        elif kind == 'float':
            if isinstance(v, bool) \
                    or isinstance(v, basestring) \
                    or not _finite(v) \
                    or float(v) < lo or float(v) > hi:
                raise bad
            pairs.append((member, float(v)))
        elif kind == 'choice':
            if v not in lo:
                raise bad
            pairs.append((member, v))
        elif kind == 'text':
            if not isinstance(v, basestring) \
                    or len(v) > hi:
                raise bad
            # HUNT-546: a reserved custom event name in
            # a backup would arm the press segmentation
            # collision on restore; refuse it in the
            # plan like every other hostile setting.
            if member.startswith('CustomEvent') \
                    and member.endswith('Name') \
                    and reserved_custom_name(v):
                raise ValueError(
                    'the backup setting %s carries a '
                    'reserved custom event name.'
                    % member)
            pairs.append((member, v))
        elif kind == 'alarmdefs':
            _validate_alarm_defs_text(v)
            pairs.append((member, v))
        elif kind == 'targetplan':
            _validate_target_plan_text(v)
            pairs.append((member, v))
    # HUNT-599 (polish round 82): the target family
    # validates as a set, merged with the standing
    # workspace for members the file does not carry.
    # An empty or absent plan means the legacy four
    # points must validate together; a partial scalar
    # restore over a stored plan must leave a valid
    # plan, with no order dependent silent drop.
    _restored = dict(pairs)
    _target_keys = [m for m in TARGET_SCALAR_RANGES
                    if m in _restored]
    if _target_keys or 'TargetPlanJson' in _restored:
        _plan_text = _restored.get('TargetPlanJson')
        if _plan_text:
            pass  # plan validated above; scalars sync
        elif _plan_text is not None or \
                _stored_target_plan() is None:
            _merged = read_members(
                list(TARGET_SCALAR_RANGES.keys()))
            for _m in _target_keys:
                _merged[_m] = _restored[_m]
            _bad = _legacy_target_violation(_merged)
            if _bad is not None:
                raise ValueError(
                    'the backup target settings do not '
                    'form a valid target plan (%s).'
                    % _bad[1])
        else:
            _cand = [list(p) for p in
                     _stored_target_plan()]
            _slot = {'TargetChargeTempF': (0, 1),
                     'TargetDropSec': (-1, 0),
                     'TargetDropTempF': (-1, 1)}
            if len(_cand) == 4:
                _slot.update({
                    'TargetDryEndSec': (1, 0),
                    'TargetDryEndTempF': (1, 1),
                    'TargetFCSec': (2, 0),
                    'TargetFCTempF': (2, 1)})
            for _m in _target_keys:
                if _m in _slot:
                    _i, _j = _slot[_m]
                    _cand[_i][_j] = float(_restored[_m])
            _err = validate_target_plan(
                [(p[0], p[1]) for p in _cand])
            if _err is not None:
                raise ValueError(
                    'the backup target settings do not '
                    'fit the standing target plan: %s'
                    % _err.replace(
                        ' Nothing was saved.', ''))
    return pairs


def apply_backup_settings(pairs):
    """Write validated backup settings in one tag write
    (HUNT-461) and refresh the publishers that read them,
    so alarms, the plan line, the dock custom buttons and
    the phase texts follow at once. The caller decides
    whether a roast is live; this never runs mid-roast."""
    if not pairs:
        return 0
    write_members(pairs)
    # HUNT-571 (polish round 80): the restore writes the
    # plan and the drop temp scalar as independent
    # settings, so a divergent pair in the file (or a
    # partial file carrying only one of them over a
    # workspace holding the other) landed a workspace
    # whose plan and scalar disagreed. A restored plan
    # is the snapshot's plan: set_target_plan re-syncs
    # the scalars from it. A restored scalar alone
    # follows into the workspace plan's last point,
    # the Quick Stage rule. An empty restored plan
    # leaves the legacy points ending at the scalar.
    # The re-sync runs only when the scalars disagree
    # with the plan endpoints: a consistent snapshot
    # (the HUNT-461 byte-identical restore) keeps its
    # stored plan text exactly as written, instead of
    # set_target_plan re-encoding the times as floats.
    # HUNT-582 widens this to every target scalar; see
    # the reconcile below.
    _restored = dict(pairs)
    # HUNT-582 (polish round 81): every restored target
    # scalar reconciles against the stored plan, not
    # only TargetDropTempF. A restored plan is the
    # snapshot truth: divergent scalars (endpoints, and
    # the Dry End and FC middles of a four point plan)
    # are overwritten from it by writing the scalar
    # members alone, so the plan text keeps its exact
    # restored bytes whether or not it was consistent.
    # A restored scalar with no plan in the file is the
    # intent: it follows into the workspace plan (the
    # HUNT-571 rule, now for charge temp, drop sec and
    # the four point middles too), and a scalar the
    # plan validator refuses reverts to the plan value,
    # plan wins. Dry End and FC under any other plan
    # length are suggestion thresholds (HUNT-579) and
    # stand as restored.
    if _restored.get('TargetPlanJson'):
        _pts = _stored_target_plan()
        if _pts is not None:
            _want = [('TargetChargeTempF', _pts[0][1]),
                     ('TargetDropSec', int(_pts[-1][0])),
                     ('TargetDropTempF', _pts[-1][1])]
            if len(_pts) == 4:
                _want += [
                    ('TargetDryEndSec', int(_pts[1][0])),
                    ('TargetDryEndTempF', _pts[1][1]),
                    ('TargetFCSec', int(_pts[2][0])),
                    ('TargetFCTempF', _pts[2][1])]
            _scalars = read_members(
                [m for m, _v in _want])
            _fix = [(m, v) for m, v in _want
                    if not _finite(_scalars[m])
                    or float(_scalars[m]) != float(v)]
            if _fix:
                write_members(_fix)
    elif 'TargetPlanJson' not in _restored:
        _pts = _stored_target_plan()
        if _pts is not None:
            # HUNT-599: apply the restored scalars to
            # the plan as one candidate set; a set the
            # validator refuses reverts every restored
            # target scalar to the plan value together,
            # never an order dependent partial sync.
            _cand = [list(p) for p in _pts]
            _slot = {'TargetChargeTempF': (0, 1),
                     'TargetDropSec': (-1, 0),
                     'TargetDropTempF': (-1, 1)}
            if len(_cand) == 4:
                _slot.update({
                    'TargetDryEndSec': (1, 0),
                    'TargetDryEndTempF': (1, 1),
                    'TargetFCSec': (2, 0),
                    'TargetFCTempF': (2, 1)})
            _applied = False
            for _m, (_i, _j) in _slot.items():
                if _m in _restored:
                    _cand[_i][_j] = float(_restored[_m])
                    _applied = True
            if _applied:
                if validate_target_plan(
                        [(p[0], p[1]) for p in _cand]) \
                        is None:
                    set_target_plan(
                        [(p[0], p[1]) for p in _cand])
                    for _m in _slot:
                        if _m in _restored:
                            write_members(
                                [(_m, _restored[_m])])
                else:
                    _want = {
                        'TargetChargeTempF': _pts[0][1],
                        'TargetDropSec': int(_pts[-1][0]),
                        'TargetDropTempF': _pts[-1][1]}
                    if len(_pts) == 4:
                        _want.update({
                            'TargetDryEndSec':
                                int(_pts[1][0]),
                            'TargetDryEndTempF':
                                _pts[1][1],
                            'TargetFCSec':
                                int(_pts[2][0]),
                            'TargetFCTempF': _pts[2][1]})
                    write_members(
                        [(_m, _want[_m]) for _m in _want
                         if _m in _restored])
    for refresh in (evaluate_alarms, build_overlays,
                    update_dock_actions, update_phase_label,
                    update_stats_line):
        try:
            refresh()
        except:
            pass
    return len(pairs)


# ---------------------------------------------------------------- press capture

# Polish round 3 (HUNT-22): exactly one batch_events row per
# press, guaranteed. The PressEvents group stays the writer in
# Group mode, but the group's design has a structural loss
# window: it reads the LastAction context tags at execution
# time, so when its execution lags behind a press (proven in
# the Tier 3 era at a 1 s scan, and again under the Drop
# cooling seek's render load), two counter edges collapse into
# one execution carrying only the latest action, and the
# earlier press's row is never written. The counter keyed
# reconcile below closes that window.
#
# Every press writes its own context into its own slot of a
# 16 slot ring (the PressSlots tags, slot = counter mod 16):
# one tag write, no read, so concurrent press handlers cannot
# overwrite each other's context. (The audit's first design
# kept the contexts in one shared JSON list, and a four click
# cluster landing inside 0.5 s lost exactly one entry to the
# list's read modify write race, the same press the group
# then collapsed. The ring removes the shared write.) The
# group now stores press_counter on every row it writes, and
# reconcile checks each slotted press against the row key
# (batch_number, press_counter): a press the group missed is
# inserted from its slot with its original context; a press
# the group wrote needs nothing. The unique index on
# (batch_number, press_counter) plus the named query's ON
# CONFLICT DO NOTHING make a double write impossible, whoever
# gets there first. Slots are never cleared; a slot is simply
# overwritten 16 presses later, long after the reconcile
# passes (the next press, the BeanTempF change tail, Charge,
# and Save Batch all run it) have verified it. The horizon
# below bounds the net: a press still missing ten minutes
# later belongs to a workspace the gateway lost anyway.
#
# Polish round 48 (HUNT-316): the paragraph above
# held for human paced presses and failed under a
# burst. The group executes at its 250 ms rate reading
# the LIVE tags, so presses landing inside one execution
# window collapse into a single row, and a row the group
# does write can carry a later press's context (its counter
# with another press's fan level). And a burst of more
# than 16 presses inside the grace age overwrote ring
# slots before any pass could see them: 24 stepper presses
# in under a second lost 6 rows outright, and 5 surviving
# group rows carried stale context the old reconcile never
# corrected (it skipped any counter with a row). The net
# is now complete in both directions: reconcile CORRECTS a
# group row whose context disagrees with its slot (the
# slot is the press time truth) through
# Events/UpdateByCounter, and record_press FLUSHES the
# entry it is about to evict from a ring slot (ensures its
# row, insert or correct) before overwriting it, so a
# burst can no longer outrun the ring. (HUNT-317, a
# batch existence gate on the same net, was tried and
# dismissed in this round; see _press_ensure_row.)
PRESS_RECONCILE_GRACE_SEC = 3.0
PRESS_RECONCILE_HORIZON_SEC = 600.0
PRESS_SLOT_COUNT = 16
PRESS_SLOTS = '[default]Roastery/PressSlots'
# Polish round 4 (HUNT-36): failure isolation. A named query
# call against a faulted database connection can block for a
# long timeout before it throws, so a reconcile pass that kept
# trying slot after slot could stall a press handler for many
# timeouts in a row, and a fault escaping record_press could
# abort the caller's state transition entirely (the round 3
# wedge: a Reset pressed into a faulted connection left
# LastAction 'Reset' with State still Roasting). Two bounds:
# a pass stops at its first database exception, and that
# exception arms a module level backoff deadline; passes that
# start before the deadline return at once with no database
# calls at all. Together they bound the cost of a faulted
# database to roughly one blocking call per backoff window
# across every caller (record_press, the BeanTempF tick tail,
# charge, and Save Batch), while the press ring keeps every
# press's context in tags, so healing is just the next
# successful pass inserting whatever the group missed.
PRESS_DB_BACKOFF_SEC = 15.0
_PRESS_DB_BACKOFF = {'until_ms': 0}


def _press_db_backoff_active(now_ms):
    return now_ms < _PRESS_DB_BACKOFF['until_ms']


def _press_db_backoff_arm():
    try:
        now_ms = system.date.toMillis(system.date.now())
    except Exception:
        return
    _PRESS_DB_BACKOFF['until_ms'] = (
        now_ms + long(PRESS_DB_BACKOFF_SEC * 1000))


def _press_slot_path(counter):
    return '%s/Slot%02d' % (PRESS_SLOTS,
                            int(counter) % PRESS_SLOT_COUNT)


def _press_slot_write(counter, entry):
    try:
        system.tag.writeBlocking(
            [_press_slot_path(counter)],
            [system.util.jsonEncode(entry)])
    except:
        # A missing tag tree (an older install) must not break
        # the press; the group path still applies there.
        pass


def _press_slot_contexts():
    """All ring contexts currently held, as entry dicts."""
    try:
        paths = ['%s/Slot%02d' % (PRESS_SLOTS, i)
                 for i in range(PRESS_SLOT_COUNT)]
        qvs = system.tag.readBlocking(paths)
    except:
        # HUNT-431 (polish round 61): bare except, the
        # _press_slot_write rule beside it; a tag read
        # fault surfaces as a Java throwable (HUNT-36)
        # and the designed answer is the empty list.
        return []
    out = []
    for qv in qvs:
        raw = qv.value
        if not raw:
            continue
        try:
            e = system.util.jsonDecode(raw)
        except:
            # HUNT-188: bare except, see _ror_buffer.
            continue
        if isinstance(e, dict) and 'c' in e and 'a' in e:
            out.append(e)
    return out


def _press_entry_coerce(e):
    """Normalize one raw ring entry to typed values, or
    return None when the entry is corrupt and must skip.
    Every guard the reconcile family learned the hard way
    lives here so the reconcile pass and the eviction
    flush (HUNT-316) share exactly one rule set:
    HUNT-208 (an 'at' that does not read as a finite
    number skips, instead of raising out of the pass),
    HUNT-247 (the identity numbers 'b' and 'c' coerce
    before any query try, so a junk number can never arm
    the database backoff), HUNT-276 (the same for 't'
    and 'a', the press's identity; an unreadable one
    skips the entry, while 'bt' and 'ror' are
    measurements and read as 0.0 when unreadable, the
    f/h neutral), and HUNT-284 (every integer is also
    range checked against Int4, because a finite 1e20
    converts happily and then throws at the typed
    binding, which the query tries read as a database
    fault)."""
    if not _finite(e.get('at')):
        return None
    if not (_finite(e.get('b')) and _finite(e.get('c'))):
        return None
    if not _finite(e.get('t')):
        return None
    if not isinstance(e.get('a'), basestring):
        return None
    b_num = int(float(e.get('b')))
    c_num = long(float(e.get('c')))
    t_num = int(float(e.get('t')))
    f_num = int(float(e.get('f'))) if _finite(e.get('f')) \
        else 0
    h_num = int(float(e.get('h'))) if _finite(e.get('h')) \
        else 0
    if not (-2147483648 <= b_num and b_num <= 2147483647
            and -2147483648 <= c_num
            and c_num <= 2147483647
            and -2147483648 <= t_num
            and t_num <= 2147483647
            and -2147483648 <= f_num
            and f_num <= 2147483647
            and -2147483648 <= h_num
            and h_num <= 2147483647):
        return None
    return {'b': b_num,
            'c': c_num,
            'a': e['a'],
            't': t_num,
            'bt': float(e.get('bt')) if _finite(e.get('bt'))
            else 0.0,
            'ror': float(e.get('ror'))
            if _finite(e.get('ror')) else 0.0,
            'f': f_num,
            'h': h_num,
            'at': long(float(e.get('at')))}


def _press_ensure_row(v):
    """Make batch_events hold press v's row with v's own
    context: insert when the group missed it, correct it
    when the group wrote it with collapsed or lagging
    context (HUNT-316), leave it when it already matches.
    Returns 'inserted', 'updated' or 'present'. Database
    exceptions propagate to the caller's backoff
    discipline.

    HUNT-317 (polish round 48): DISMISSED. A press
    entry naming a batch that does not exist is not
    gated out. The ring is the library's own internal
    state (only record_press writes it, always with
    the workspace batch of its moment), and the
    reconcile contract since HUNT-22 is to recover
    those captured presses as written; the round 29
    and 36 suites' fixtures stage entries for a
    scratch batch (9940) on exactly that contract.
    A hand forged slot needs tag write access to the
    gateway, which carries far larger levers than one
    press row, so existence gating bought nothing and
    broke the recovery contract."""
    b_num = v['b']
    f_num = v['f']
    h_num = v['h']
    rows = system.db.runNamedQuery(
        NQ_EVENTS_SELECT_BY_COUNTER, {
            'batch_number': b_num,
            'press_counter': v['c']})
    params = {'batch_number': b_num,
              'action': v['a'],
              't_offset_sec': v['t'],
              'bean_temp_f': v['bt'],
              'rate_of_rise_f': v['ror'],
              'fan_level': f_num,
              'heat_level': h_num,
              'press_counter': v['c']}
    if rows is None or rows.getRowCount() == 0:
        system.db.runNamedQuery(NQ_EVENTS_INSERT, params)
        return 'inserted'
    if (str(rows.getValueAt(0, 'action')) != v['a']
            or int(rows.getValueAt(0, 't_offset_sec')) != v['t']
            or float(rows.getValueAt(0, 'bean_temp_f')) != v['bt']
            or float(rows.getValueAt(0, 'rate_of_rise_f'))
            != v['ror']
            or int(rows.getValueAt(0, 'fan_level')) != v['f']
            or int(rows.getValueAt(0, 'heat_level')) != v['h']):
        system.db.runNamedQuery(
            NQ_EVENTS_UPDATE_BY_COUNTER, params)
        return 'updated'
    return 'present'


def _press_flush_evicted(counter):
    """HUNT-316 (polish round 48): before record_press
    overwrites the ring slot for counter, ensure the entry
    being evicted. A burst of more than 16 presses inside
    the reconcile grace age used to overwrite slots no
    pass had seen, losing those presses outright; the
    flush runs the same ensure the reconcile pass runs,
    synchronously, at the only moment the entry is about
    to disappear. Best effort under the HUNT-36
    discipline: inside the backoff window it does nothing
    (a faulted database already degrades capture to the
    group alone), a database exception arms the backoff,
    and nothing here ever raises into the press path."""
    try:
        now_ms = system.date.toMillis(system.date.now())
        if _press_db_backoff_active(now_ms):
            return
        qvs = system.tag.readBlocking(
            [_press_slot_path(counter)])
        raw = qvs[0].value if qvs else None
        if not raw:
            return
        try:
            e = system.util.jsonDecode(raw)
        except:
            # HUNT-188: bare except, see _ror_buffer.
            return
        if not isinstance(e, dict) or 'c' not in e \
                or 'a' not in e:
            return
        v = _press_entry_coerce(e)
        if v is None or v['c'] == long(counter):
            return
        age = (now_ms - v['at']) / 1000.0
        if age < 0 or age > PRESS_RECONCILE_HORIZON_SEC:
            return
        _press_ensure_row(v)
    except:
        _press_db_backoff_arm()


def reconcile_press_pending(min_age_sec=None):
    """Verify every slotted press landed in batch_events
    with its own context, inserting any the transaction
    group missed and correcting any it wrote with
    collapsed context (see the section note; the per entry
    work lives in _press_ensure_row, the corrupt entry
    rules in _press_entry_coerce). Entries younger than
    the grace age are skipped, because the group normally
    writes within a scan or two; entries older than the
    horizon are out of the net. Returns the number of rows
    inserted. Never raises: capture bookkeeping must not
    break a control.

    Failure isolation (polish round 4, HUNT-36): the pass
    fails fast. The first named query exception ends the
    pass (no further database calls in it) and arms the
    module level backoff; a pass that starts inside the
    backoff window returns 0 at once with no database calls.
    A pass that completes with no database exception clears
    the backoff."""
    if min_age_sec is None:
        min_age_sec = PRESS_RECONCILE_GRACE_SEC
    try:
        now_ms = system.date.toMillis(system.date.now())
        if _press_db_backoff_active(now_ms):
            return 0
        inserted = 0
        db_failed = False
        for e in _press_slot_contexts():
            v = _press_entry_coerce(e)
            if v is None:
                continue
            age = (now_ms - v['at']) / 1000.0
            if age < min_age_sec or age > PRESS_RECONCILE_HORIZON_SEC:
                continue
            try:
                if _press_ensure_row(v) == 'inserted':
                    inserted += 1
            except:
                _press_db_backoff_arm()
                db_failed = True
                break
        if not db_failed:
            _PRESS_DB_BACKOFF['until_ms'] = 0
        return inserted
    except:
        return 0


def _seek_corrected_temp(bean_temp, drop_temp=None):
    """The last real bean temp reading while the simulator
    is seeking (HUNT-495, polish round 71). During a seek
    BeanTempF races through the program and is an artifact,
    not a reading: the cooling seek after Drop and the
    rewind seek after Undo Drop both move it hundreds of
    degrees in seconds. HUNT-486 and HUNT-489 corrected
    the press row temp in _record_press_impl, but the
    event temps themselves (_stamp, stamp_custom, and
    Drop through _stamp) still wrote BeanTempF raw, so a
    Dry End, custom or re-Drop stamped one second into
    the rewind race stored 187.8 F against a real 392 F
    and the saved document carried the artifact. Worse,
    _stamp('Drop') wrote the artifact into DropTempF
    first, poisoning the very fallback the press row
    reads. One helper now owns the rule for every event
    and log temp: not seeking, the reading itself;
    seeking with a Drop temp, the Drop temp (the last
    real reading before the cooling seek); seeking with
    no Drop temp (Undo Drop cleared it, then rewound),
    LastActionTempF, which the Unstamp Drop press
    stamped with the drop temp and each corrected press
    restamps, so the chain holds. Callers stamping Drop
    itself pass drop_temp=None: DropTempF is the member
    being written and must never be its own source.

    HUNT-501 (polish round 72): the correction belongs
    to the simulator only. A seek flag left fresh when
    the source switches away from Simulated (HUNT-350
    clears it on the next BeanTempF change) corrected a
    WebSocket stamp to the stale LastActionTempF chain
    when the stamp landed before that change. On any
    other source the reading itself is the truth."""
    try:
        if read_members(['ActiveSource'])['ActiveSource'] \
                != 'Simulated':
            return bean_temp
    except:
        pass
    if not _sim_seeking(system.date.toMillis(
            system.date.now())):
        return bean_temp
    if drop_temp:
        return drop_temp
    try:
        last = system.tag.readBlocking(
            [LAST_ACTION_TEMP_TAG])[0].value
    except:
        last = None
    return last if last else bean_temp


def record_press(action, temp_override=None):
    """Capture one control button press. Never raises (polish
    round 4, HUNT-36): the state functions (charge, drop,
    cool, finish, reset_batch, the steppers, the stamps) call
    this in the middle of their transitions, and no capture
    failure may abort or skip a state write again. A failure
    is logged and the counter is returned when it is already
    known (the bump landed), else 0.

    The catch is a BARE except on purpose, here and in the
    other press path catches below: runNamedQuery throws a
    Java exception (FaultedDatabaseConnectionException) when
    the connection is faulted, and a Java throwable is not a
    Python Exception in Jython, so except Exception does not
    catch it. That is exactly how the round 3 wedge escaped
    the old code, proven by the gateway log tracebacks in
    the round 4 fault drill: the fault tore through every
    except Exception on the path and aborted the callers."""
    known = [0]
    try:
        return _record_press_impl(action, known,
                                  temp_override)
    except:
        try:
            import sys as _sys
            LOG.error('record_press failed for action %s: %s'
                      % (action, _sys.exc_info()[1]))
        except:
            pass
        return known[0]


def _record_press_impl(action, known, temp_override=None):
    """The record_press body (Eric, 2026-11-12: the button
    presses are the trigger). Every press bumps the
    ActionCounter trigger surface and stamps LastAction tags; in
    PressCaptureMode 'Library' the press row is also written to
    batch_events through the Events/InsertPress named query. In
    'Group' mode a SQLBridge transaction group bound to
    ActionCounter writes the row instead; the press also slots
    its context into the press ring for the reconcile net, so
    a group execution that lagged past the press cannot lose
    its row (polish round 3, HUNT-22; see the section note).
    Returns the counter. known is a one element holder the
    wrapper reads on failure: it is set the moment the counter
    is computed, before any write that could throw."""
    vals = read_members(['ActionCounter', 'BatchNumber', 'StartTime',
                         'BeanTempF', 'RateOfRiseF', 'FanLevel',
                         'HeatLevel', 'PressCaptureMode', 'State',
                         'DropTempF'])
    # HUNT-476 (polish round 68): a caller whose press
    # lands while BeanTempF is not a real reading (the
    # simulator cooling seek) names the temp the row
    # should carry; everyone else records the tag.
    # HUNT-486 (polish round 69) and HUNT-489 (polish
    # round 70): Save, Cool, Finish, Abort and Reset
    # pressed mid-seek had no override and wrote seek
    # artifacts, so the seek rule lives here for every
    # press, through the one _seek_corrected_temp helper
    # HUNT-495 (polish round 71) shared with the event
    # temps: DropTempF while seeking, else the
    # LastActionTempF chain after Undo Drop. An explicit
    # override still wins.
    if temp_override is not None:
        vals['BeanTempF'] = temp_override
    else:
        vals['BeanTempF'] = _seek_corrected_temp(
            vals['BeanTempF'], vals['DropTempF'])
    elapsed = elapsed_sec(vals['StartTime'])
    # HUNT-132 (polish round 18): capture is per batch, and
    # with no roast in progress there is no batch to capture
    # against: StartTime is unset and the elapsed reads -1.
    # The Fan and Heat steppers stay live at Idle (pre-setting
    # the next roast's levels is a normal phone move), and
    # every such press used to bump the counter, stamp the
    # LastAction tags with the staged saved batch's number
    # at offset -1, and land a junk row in that saved batch's
    # press log through the group (or the Library insert):
    # 32 rows on batch 1042 from idle stepper taps alone,
    # measured live. A press with no roast in progress
    # captures nothing and bumps nothing, so the transaction
    # group never sees it either. Charge is unaffected: it
    # writes StartTime before recording its own press, so
    # its elapsed is 0, and every stamp, stepper and state
    # press inside a roast has a StartTime.
    if elapsed < 0:
        return 0
    # HUNT-232 (polish round 34): the HUNT-132 guard keys on
    # StartTime, but finish() deliberately leaves StartTime
    # and BatchNumber in place at State 'Complete' (the
    # workspace stays on the finished roast until New Roast,
    # Reset or the next Charge), so a Fan or Heat stepper tap
    # after Finish, pre-setting the next roast's levels, the
    # exact phone move HUNT-132 blessed at Idle, was captured
    # as a press OF THE FINISHED BATCH: the counter bumped,
    # the LastAction tags stamped the finished batch's
    # number, and a batch_events row landed at a post roast
    # elapsed time in a possibly already saved batch's press
    # log. Capture is per roast, and the roast is over at
    # Complete, so a press there captures nothing. The
    # lifecycle presses are exempt: finish() records its
    # own 'Finish' press after writing Complete,
    # reset_batch records 'Reset' as the closing press of
    # the session it clears, and save_batch records
    # 'Save Batch' at the end of a successful save, which
    # runs from Complete; all three are the finished
    # roast's own audit entries, by design. (The Save
    # Batch exemption was added when the round 34 battery
    # caught the first cut blocking it: verify_roastery_v4
    # expects one batch_events row per press, Save Batch
    # included.) The steppers themselves still move the
    # levels, and presses at Dropped and Cooling still
    # capture: fan changes while the beans cool are part
    # of the roast.
    # HUNT-516 (polish round 75): the HUNT-515 re-save
    # update records 'Update Batch' from Complete, the
    # same finished-roast audit class as Save Batch;
    # without the exemption the press captured nothing
    # and the update left no audit row.
    if vals['State'] == 'Complete' and action not in (
            'Finish', 'Reset', 'Save Batch',
            'Update Batch'):
        return 0
    counter = int(vals['ActionCounter'] or 0) + 1
    # HUNT-503 (polish round 72): ActionCounter is a tag
    # and press rows are keyed (batch_number,
    # press_counter). A tag tree rebuild or gateway
    # restore that resets the counter while batch_events
    # keeps an earlier attempt under a reused number made
    # the saved attempt's presses collide with the old
    # rows: Library inserts died on ON CONFLICT DO
    # NOTHING (press log empty) and the Group reconcile
    # overwrote the aborted attempt's rows in place,
    # destroying the audit. A candidate counter that
    # already has a row for this batch is taken; step
    # past taken counters so this press gets its own.
    # Best effort: a faulted lookup proceeds with the
    # candidate, the HUNT-36 capture discipline.
    _batch_num = int(vals['BatchNumber'] or 0)
    # HUNT-505 (polish round 73): stepping one by one
    # past a sparse taken set interleaved the new
    # attempt's counters inside the old attempt's range,
    # so counter order segmentation mixed the attempts
    # and the saved press log read empty. When the
    # candidate is taken, jump past the largest taken
    # counter for this batch in one move, through the
    # existing Events/SelectByBatch query. A faulted
    # jump falls back to the HUNT-503 step loop.
    # HUNT-510 (polish round 74): the jump fired only
    # when the candidate itself was taken, so a reset
    # counter landing in a free gap below a sparse
    # maximum still interleaved: the new attempt pressed
    # freely until it reached the old attempt's range,
    # collided, jumped past it, and counter order then
    # split the saved attempt around the old rows (the
    # press log lost its Charge), and a lone foreign row
    # above the new attempt joined its segment whole.
    # Any candidate at or below the batch maximum jumps
    # past it, taken or not; in the normal monotonic
    # flow the candidate is already above every row the
    # batch carries and nothing moves.
    # HUNT-514 (polish round 74): the jump could land
    # past the Int4 ceiling when a foreign row carries
    # press_counter 2147483647, and an exhausted
    # ActionCounter tag produced a candidate past it
    # directly; either way the counter write faulted
    # and every later press for the batch lost capture.
    # At the ceiling the first free gap wins instead:
    # capture continuing beats perfect segmentation
    # against a hostile row.
    _max_counter = 2147483647
    _taken_set = None
    _batch_max = 0
    try:
        _all = system.db.runNamedQuery(
            NQ_EVENTS_SELECT_BY_BATCH, {
                'batch_number': _batch_num})
        _taken_set = set()
        for _r in range(_all.getRowCount()):
            _c = _all.getValueAt(_r, 'press_counter')
            if _c is not None and int(_c) > 0:
                _taken_set.add(int(_c))
                if int(_c) > _batch_max:
                    _batch_max = int(_c)
    except:
        _taken_set = None
    if _taken_set is not None:
        if counter > _max_counter:
            counter = (_batch_max + 1
                       if _batch_max < _max_counter
                       else 1)
        if counter <= _batch_max:
            if _batch_max < _max_counter:
                counter = _batch_max + 1
            else:
                # HUNT-517 (polish round 75): the gap
                # search had no ceiling stop. A candidate
                # at the ceiling and taken (or a dense
                # taken run ending there) incremented
                # past Int4, the ActionCounter write
                # faulted, and capture died for the batch
                # on every later press, the exact outcome
                # HUNT-514 claimed to close. Wrap to the
                # first free gap from 1 instead.
                while counter in _taken_set \
                        and counter < _max_counter:
                    counter += 1
                if counter in _taken_set:
                    counter = 1
                    while counter in _taken_set:
                        counter += 1
    else:
        # Faulted batch read: the HUNT-503 step loop
        # through SelectByCounter, as before.
        # HUNT-517: an over-ceiling candidate wraps to
        # 1 before the loop instead of breaking out to
        # an over-ceiling tag write.
        if counter > _max_counter:
            counter = 1
        for _try in range(10000):
            if counter > _max_counter:
                break
            try:
                _rows = system.db.runNamedQuery(
                    NQ_EVENTS_SELECT_BY_COUNTER, {
                        'batch_number': _batch_num,
                        'press_counter': counter})
            except:
                break
            if _rows is None \
                    or _rows.getRowCount() == 0:
                break
            counter += 1
    known[0] = counter
    write_members([('ActionCounter', counter), ('LastAction', action),
                   ('LastActionElapsedSec', elapsed),
                   ('LastActionBatchNumber',
                    int(vals['BatchNumber'] or 0)),
                   ('LastActionAt', system.date.now())])
    # HUNT-486: stamp the press temp where the
    # PressEvents group reads it (LAST_ACTION_TEMP_TAG),
    # in the same beat as the counter bump that triggers
    # the group, so its row carries this press's temp
    # instead of whatever BeanTempF reads at execution.
    # Best effort: an older tag tree without the root
    # tag must not break the press (the ring slot still
    # carries the context for reconcile).
    try:
        system.tag.writeBlocking(
            [LAST_ACTION_TEMP_TAG],
            [float(vals['BeanTempF'] or 0.0)])
    except:
        pass
    if vals['PressCaptureMode'] != 'Group':
        try:
            system.db.runNamedQuery(NQ_EVENTS_INSERT, {
                'batch_number': int(vals['BatchNumber'] or 0),
                'action': action,
                't_offset_sec': elapsed,
                'bean_temp_f': vals['BeanTempF'],
                'rate_of_rise_f': vals['RateOfRiseF'],
                'fan_level': int(vals['FanLevel'] or 0),
                'heat_level': int(vals['HeatLevel'] or 0),
                'press_counter': counter})
        except:
            # Capture must never break the control it rides on.
            pass
    else:
        # Flush the entry this press is about to evict
        # from its ring slot FIRST (HUNT-316, polish round
        # 48; see _press_flush_evicted): the one database
        # touch that has to precede the slot write, bounded
        # by the same backoff discipline as everything else
        # on this path. Then slot this press's own context
        # (polish round 4, HUNT-36): the slot write is a tag
        # write and cannot block on the database, so the
        # press's context is safe in the ring even if the
        # reconcile below stalls or fails on a faulted
        # connection. Then reconcile older slotted presses
        # (the BeanTempF tail, Charge and Save Batch run it
        # too); this press is inside the grace age, so the
        # pass leaves it for the group as usual.
        _press_flush_evicted(counter)
        _press_slot_write(counter, {
            'c': counter,
            'b': int(vals['BatchNumber'] or 0),
            'a': action,
            't': elapsed,
            'bt': vals['BeanTempF'],
            'ror': vals['RateOfRiseF'],
            'f': int(vals['FanLevel'] or 0),
            'h': int(vals['HeatLevel'] or 0),
            'at': system.date.toMillis(system.date.now())})
        reconcile_press_pending()
    try:
        # A press can move fan or heat between temperature
        # changes; refresh the chart dataset so the levels strip
        # shows the step at once (build_live_curve is also called
        # on every appended curve sample).
        build_live_curve()
    except Exception:
        pass
    try:
        # A press can stamp the event an alarm guards on; let
        # the table see it without waiting for a temp change.
        evaluate_alarms()
    except Exception:
        pass
    return counter


# ---------------------------------------------------------------- chart marks

MARK_TOP = 455.0
MARK_BOTTOM = 152.0
MARK_EVENTS = (('Charge', 'CHARGE'), ('DryEnd', 'DRY END'),
               ('FirstCrackStart', 'FC START'),
               ('FirstCrackEnd', 'FC END'),
               ('SecondCrackStart', 'SC START'),
               ('SecondCrackEnd', 'SC END'), ('Drop', 'DROP'))


MARK_COLS = ['t_stamp', 'charge', 'dryEnd', 'fcStart', 'fcEnd',
             'scStart', 'scEnd', 'drop', 'notes']
_MARK_COL_FOR = {'CHARGE': 'charge', 'DRY END': 'dryEnd',
                 'FC START': 'fcStart', 'FC END': 'fcEnd',
                 'SC START': 'scStart', 'SC END': 'scEnd',
                 'DROP': 'drop'}


def marks_dataset(evs):
    """Build the marker dataset shared by the live chart and the
    Log detail chart. One column per event: an event's line lives
    in its own column, so the chart can give it its own series,
    named in the legend. Bullet labels on XY line series do not
    render text in this build (proven live: neither a {label}
    field template nor static text appeared, with visible and
    invisible bullets, inside or below the plot area), so series
    naming is the labeling route. Each event contributes a top
    point (455 F), a bottom point (152 F) and an all null gap row
    in its column so consecutive events never connect.

    X values are ELAPSED dates (axis base + elapsed seconds,
    polish round 1 item 2), the v4.1 axis: every chart dataset
    is anchored to the roast's own zero, never to wall clock,
    and the axis formats them mm:ss."""
    idx = dict((c, i + 1) for i, c in enumerate(MARK_COLS[1:]))
    rows = []
    for e, lbl in sorted(evs):
        col = _MARK_COL_FOR.get(lbl, 'notes')
        ts = elapsed_date(e)
        top = [ts] + [None] * (len(MARK_COLS) - 1)
        top[idx[col]] = MARK_TOP
        bot = [ts] + [None] * (len(MARK_COLS) - 1)
        bot[idx[col]] = MARK_BOTTOM
        gap = [ts] + [None] * (len(MARK_COLS) - 1)
        rows += [top, bot, gap]
    return system.dataset.toDataSet(MARK_COLS, rows)


def _live_events():
    """The current roast's stamped events as (elapsed sec,
    label) pairs, charge first: the single source both marker
    representations read (the EventMarksDS dataset and the
    canvas charts' reference lines)."""
    members = ['StartTime', 'State', 'TurningPointElapsedSec']
    for stem, _lbl in MARK_EVENTS[1:]:
        members.append(stem + 'ElapsedSec')
    for i in (1, 2, 3, 4):
        members += ['CustomEvent%dElapsedSec' % i,
                    'CustomEvent%dName' % i]
    vals = read_members(members)
    evs = []
    if vals['StartTime'] is not None and vals['State'] != 'Idle':
        evs = [(0, 'CHARGE')]
        tp = vals['TurningPointElapsedSec']
        if tp is not None and tp >= 0:
            # 'TP' has no column of its own in MARK_COLS, so the
            # marks dataset files it under notes; the canvas
            # reference lines carry the label.
            evs.append((int(tp), 'TP'))
        for stem, lbl in MARK_EVENTS[1:]:
            e = vals[stem + 'ElapsedSec']
            if e is not None and e >= 0:
                evs.append((int(e), lbl))
        for i in (1, 2, 3, 4):
            e = vals['CustomEvent%dElapsedSec' % i]
            if e is not None and e >= 0:
                # HUNT-397 (polish round 55): the name
                # reads stripped, the way a person reads
                # it. A spaces-only Settings name is
                # truthy, so it used to pass the or test
                # and print as a visible blank label in
                # the chart's top band, consuming a label
                # slot and separation width while saying
                # nothing. Stripped to empty it takes the
                # CUSTOM fallback, the HUNT-254 rule the
                # detail chart already applies.
                nm = _text(vals['CustomEvent%dName' % i])
                nm = nm.strip() or 'CUSTOM'
                evs.append((int(e), nm.upper()))
    return evs


def build_marks():
    """Rebuild EventMarksDS from the stamped event tags, as a
    column-per-event marker dataset (marks_dataset). Kept as
    the marker record of the roast (the verification suite
    asserts it); the canvas charts render the same events from
    event_reference_lines instead."""
    ds = marks_dataset(_live_events())
    system.tag.writeBlocking([MARKS_DS], [ds])


# Marker band label geometry (HUNT-123, polish round 17):
# the clearance every top_gap was calibrated to, the
# estimated glyph width at the 11 px label size, and the
# breathing room kept between two label edges.
REF_LABEL_PX_PER_SEC = 60.0
REF_LABEL_PX_PER_CHAR = 7.0
REF_LABEL_PAD_PX = 4.0


def _ref_items(evs, top_gap=55.0, mid_gap=45.0, mid_top_gap=45.0,
               line_gap=None, grid_step=AXIS_GRID_STEP_SEC,
               color=None, span_sec=None, plot_px=None):
    """Canvas chart reference line items for (elapsed sec,
    label) events: native ECharts markLines through the
    component's series referenceLines. Polish phase 2 item 3:
    labels live in the reserved band at the top of the plot,
    above the curves. The charts' bean axis tops out at 520 F
    while no curve exceeds about 460 F, so the top band of the
    plot is empty by construction, and every label sits at the
    line end ('end', the top of the line) in that band,
    horizontal and readable.

    A two row stagger was tried first and the component
    cannot do it: 'insideEnd' labels render rotated vertical
    along the line inside the plot, and the label 'offset',
    'distance' and 'rotate' fields are not passed through by
    the component (all three proven live in the 360px spaced
    label screenshots). So there is ONE row, and top_gap is
    sized per chart so any two visible labels are guaranteed
    horizontal clearance: an event closer than top_gap to the
    previous labeled event keeps its line and drops its
    label rather than print touching text; the event strip
    under the chart always carries the name. (mid_gap and
    mid_top_gap remain in the signature for the existing
    callers and are ignored.) Values are category names on
    the elapsed category axis (polish round 3, HUNT-23):
    the axis_label string of the event's second, from the
    same formatter that names the categories.

    Polish round 6 (HUNT-51): the value snaps to the grid
    step first (grid_bucket), because a markLine can only
    draw on a category that exists, and the categories are
    now the 30 s grid steps. An event at 273 s draws its
    line at 270 s, at most 15 s from its true second; the
    exact time still lives in the events strip and the batch
    document. The gap and line thinning below run on the
    snapped seconds, since that is where the lines draw.

    line_gap (round 6, detail chart only) thins the LINES
    themselves: an unlabeled line closer than line_gap to
    the last kept line is dropped, so lines a second or two
    apart do not merge into a solid band at the left edge
    of a short batch. It is deliberately far smaller than
    top_gap (labels need tens of seconds of clearance,
    lines only need a few pixels): a labeled line is never
    dropped, and when a labeled line lands within line_gap
    of a kept unlabeled line the unlabeled one goes instead,
    so every visible label keeps its line. None keeps every
    line, which is the live chart's settled behavior.

    color (polish round 17) is the marker line and label
    color; None keeps the dark panel amber #f59e0b. The
    session aware wrappers pass mark_color(self) so Light
    sessions draw the darker amber that stays readable at
    11 px on the light panel.

    HUNT-123 (polish round 17): the gap decision is width
    aware. Every top_gap in the app was calibrated as about
    60 px of clearance, which covers the standard labels
    (CHARGE, DRY END, FC START: at most 8 chars, about 55 px
    at 11 px). A custom event name is free text from
    Settings with no length cap; an 18 char name is about
    125 px wide and labels are centered on their lines, so
    two long names one top_gap apart printed as one
    overlapping word on the phone detail chart. The
    required separation therefore grows with the estimated
    widths of the previous and current labels (about 7 px
    per char at 11 px) whenever that exceeds the plain
    top_gap; for standard labels the floor keeps the
    decision exactly as calibrated.

    HUNT-238 (polish round 34): the separation rule only
    measures a label against its predecessor; it never
    asked whether the label fits before the plot's right
    edge. Labels are centered on their lines, so a label
    whose second half reaches past the axis end prints
    off the plot and is cut mid-word: on the phone detail
    chart a 36 char custom name at 120 s of a 180 s span
    passed the separation test (120 s against a 118 s
    need) and rendered as one run with CHARGE, cut at
    'INTERLOCI'. When the caller passes span_sec and
    plot_px (the axis span and a conservative plot width
    for its chart instance), a label that cannot fit
    between its line and the right edge drops like a
    label that fails separation: the line stays, and the
    name lives in the events strip or timeline. Callers
    that pass neither keep the pre-HUNT-238 behavior.
    """
    items = []
    secs = []
    last_top = None
    last_lbl = None
    for sec, lbl in sorted(evs, key=lambda e: float(e[0])):
        sec = float(grid_bucket(sec, grid_step))
        need = float(top_gap)
        if last_top is not None and top_gap:
            width = (len(last_lbl) + len(lbl)) \
                * REF_LABEL_PX_PER_CHAR / 2.0 + REF_LABEL_PAD_PX
            need = max(need, width * float(top_gap)
                       / REF_LABEL_PX_PER_SEC)
        vis = last_top is None or sec - last_top >= need
        if vis and span_sec and plot_px:
            half = len(lbl) * REF_LABEL_PX_PER_CHAR / 2.0
            room = (float(span_sec) - sec) * float(plot_px) \
                / float(span_sec)
            if room < half:
                vis = False
        if vis:
            last_top = sec
            last_lbl = lbl
        secs.append(sec)
        items.append({
            'value': axis_label(sec),
            'orientation': 'vertical',
            'label': {'visible': vis, 'position': 'end',
                      'text': lbl, 'color': color or '#f59e0b',
                      'fontSize': 11, 'elementStyle': {}},
            'line': {'color': color or '#f59e0b', 'width': 1.5,
                     'type': 'dashed', 'opacity': 0.9}})
    if line_gap is not None:
        kept = []
        for sec, item in zip(secs, items):
            labeled = item['label']['visible']
            if kept and sec - kept[-1][0] < line_gap:
                if not labeled:
                    continue
                if not kept[-1][1]['label']['visible']:
                    kept.pop()
            kept.append([sec, item])
        items = [item for _sec, item in kept]
    return items


def _live_chart_span(evs):
    """The live chart's real axis span in seconds: the
    staged LiveCurveDS grid extent ((rows minus 1) times
    the grid step), at least the last event's grid
    second, and 720 when nothing is staged. HUNT-392
    (polish round 55): the two reference line wrappers
    below passed a hardcoded 720 s span into the
    HUNT-238 right edge rule, so on any roast longer
    than twelve minutes the room past an event computed
    negative and every later event (FC Start at 900 s,
    Drop at 1500 s, both proven) silently lost its
    label, however wide the chart and however much room
    it actually had. The detail chart has always passed
    its real staged span (batches._detail_reference
    _lines reads its grid the same way); the live chart
    reads its own grid now too."""
    span = 0
    ds = system.tag.readBlocking([LIVE_DS])[0].value
    if ds is not None and ds.rowCount > 0:
        span = (ds.rowCount - 1) * AXIS_GRID_STEP_SEC
    for sec, _lbl in evs:
        b = grid_bucket(sec)
        if b > span:
            span = b
    return span if span > 0 else 720


def _phase_temp_items(temps, color=None):
    """Watermark horizontal phase temp lines
    (round 82 spike): faint dotted lines at the
    Dry End, FC and Drop target temps, no labels,
    so nothing can overlap text."""
    # Neutral gray, not the amber marker color: these
    # are watermarks, and bright amber on the light
    # panel reads as a marker (HUNT-102 family).
    items = []
    for temp in temps:
        if not _finite(temp) or float(temp) <= 0:
            continue
        items.append({
            'value': float(temp),
            'orientation': 'horizontal',
            'label': {'visible': False, 'position': 'end',
                      'text': '', 'color': '#94a3b8',
                      'fontSize': 11, 'elementStyle': {}},
            'line': {'color': '#94a3b8',
                     'width': 1, 'type': 'dotted',
                     'opacity': 0.35}})
    return items


def event_reference_lines(self=None):
    """Reference line items for the live chart's bean series,
    bound through a script transform triggered by the
    EventMarksDS tag (rewritten on every press). The
    transform passes its component as self so the marker
    color follows the session brightness (mark_color);
    session-less callers (tag scripts, probes) keep the
    dark panel amber. HUNT-392: the span is the chart's
    real span (_live_chart_span), and the label gap
    scales with it past the 720 s calibration point, so
    the pixel clearance the 55 s gap bought at twelve
    minutes is the clearance it keeps at thirty."""
    evs = _live_events()
    span = _live_chart_span(evs)
    vals = read_members(['TargetDryEndTempF',
                         'TargetFCTempF',
                         'TargetDropTempF'])
    return _ref_items(evs, top_gap=max(55.0,
                                       55.0 * span / 720.0),
                      color=mark_color(self),
                      span_sec=span, plot_px=500) \
        + _phase_temp_items(
            [vals['TargetDryEndTempF'],
             vals['TargetFCTempF'],
             vals['TargetDropTempF']],
            mark_color(self))


def event_reference_lines_compact(self=None):
    """Phone variant of the marker labels: the phone chart
    squeezes a whole roast into about 215px, about 0.3 px
    per second, so two labels in the top band need roughly
    175 s of separation not to touch. An event closer than
    that to the previous labeled event keeps its line and
    drops its label; the name still lives in the events
    strip further down the phone scroll column and in the
    phase line, so nothing is lost. HUNT-392: the span is
    the chart's real span and the gap scales with it past
    720 s, as on the desktop variant."""
    evs = _live_events()
    span = _live_chart_span(evs)
    vals = read_members(['TargetDryEndTempF',
                         'TargetFCTempF',
                         'TargetDropTempF'])
    return _ref_items(evs, top_gap=max(175.0,
                                       175.0 * span / 720.0),
                      color=mark_color(self),
                      span_sec=span, plot_px=200) \
        + _phase_temp_items(
            [vals['TargetDryEndTempF'],
             vals['TargetFCTempF'],
             vals['TargetDropTempF']],
            mark_color(self))


def append_curve_sample(elapsed, t_stamp, temp, ror, fan, heat):
    """Append one curve sample (temp change capture). Dedupes only
    an unchanged second with an unchanged temp, so a steady probe
    cannot flood the dataset; every real change lands."""
    # HUNT-125 (polish round 18): a non-finite temp (a probe
    # glitch putting NaN on BeanTempF) is not a sample. It
    # used to be recorded verbatim, and at Save Batch the
    # series payload's jsonEncode collapsed the NaN item to
    # null, the insert threw, and the whole batch was
    # unsaveable. Skip it; the next real reading records as
    # usual. A non-finite RoR stores as 0.0, the same value
    # the RoR None fill uses.
    if not _finite(temp):
        return
    # HUNT-395 (polish round 55): a sample from before
    # Charge (negative elapsed) is not a curve sample;
    # _stamp refuses elapsed < 0 for events, and
    # curve_points drops such rows on read as well, so a
    # pre-charge reading can neither land nor be read
    # back into the charge bucket.
    if elapsed is None or float(elapsed) < 0:
        return
    if not _finite(ror):
        ror = 0.0
    ds = system.tag.readBlocking([CURVE_SAMPLES])[0].value
    if ds is None or ds.rowCount == 0:
        # An empty read also heals a legacy string typed dataset:
        # the tag value is replaced with a properly typed one.
        ds = empty_curve_dataset()
    if ds.rowCount > 0:
        last_t = ds.getValueAt(ds.rowCount - 1, 't_offset_sec')
        last_bt = ds.getValueAt(ds.rowCount - 1, 'bean_temp_f')
        if (last_t is not None and int(float(last_t)) == int(elapsed)
                and last_bt is not None
                and abs(float(last_bt) - float(temp)) < 0.05):
            return
    ds = system.dataset.addRow(ds, [float(elapsed), t_stamp, float(temp),
                                    float(ror), int(fan), int(heat)])
    system.tag.writeBlocking([CURVE_SAMPLES], [ds])
    build_live_curve()



# ------------------------------------------------------- Tier 2: projection
# BT projection lines (item 9) and live deviation from the
# background (item 10a).

PROJECTION_HORIZON_SEC = 120
PROJECTION_STEP_SEC = 15


def _projection_deltadelta(rors, t_last, ror_last):
    """Shared RoR trend (HUNT-608): slope over the
    last 60 seconds of RoR samples, in F/sec/sec,
    clamped to Artisan deltadeltalimit 0.002. The
    projection line and the numeric projection both
    read this helper so they agree."""
    old = None
    for i in range(len(rors) - 1, -1, -1):
        if rors[i][1] is not None \
                and rors[i][0] <= t_last - 30 \
                and rors[i][0] >= t_last - 90:
            old = rors[i]
            break
    if old is None:
        for i in range(len(rors) - 1, -1, -1):
            if rors[i][1] is not None \
                    and rors[i][0] <= t_last - 30:
                old = rors[i]
                break
    if old is None or old[1] <= 0 or ror_last <= 0 \
            or t_last <= old[0]:
        return 0.0
    dd = ((ror_last - old[1]) / 60.0) / (t_last - old[0])
    return max(-0.002, min(0.002, dd))


def projection_line_text(state, tp_elapsed, elapsed,
                         temp, ror, rors, milestones,
                         mode='Linear', enabled=True):
    """Numeric projection (HUNT-608): time to the
    next milestone temp by the same quadratic the
    projection line draws. milestones is a list of
    (label, tempF) in roast order; passed temps
    skip. Horizon cap 600 seconds."""
    if not enabled or state != 'Roasting' \
            or tp_elapsed is None or tp_elapsed < 0:
        return 'Proj: --'
    if ror is None or not _finite(ror) \
            or not _finite(temp):
        return 'Proj: --'
    target = None
    for label, temp_f in milestones:
        if _finite(temp_f) and float(temp) < float(temp_f):
            target = (label, float(temp_f))
            break
    if target is None:
        return 'Proj: --'
    label, temp_f = target
    if float(ror) <= 0.5:
        return 'Proj: flat RoR'
    dd = _projection_deltadelta(
        rors, float(elapsed), float(ror)) \
        if mode == 'Quadratic' \
        and float(elapsed) > 300 else 0.0
    # temp + ror/60 * t + dd/2 * t^2 = temp_f
    gap = temp_f - float(temp)
    rate = float(ror) / 60.0
    if abs(dd) < 1e-9:
        eta = gap / rate
    else:
        disc = rate * rate + 2.0 * dd * gap
        if disc < 0:
            return 'Proj: %s %.0fF not reached at this RoR' \
                % (label, temp_f)
        eta = (-rate + disc ** 0.5) / dd
        if eta < 0:
            eta = (-rate - disc ** 0.5) / dd
    if eta < 0 or not _finite(eta):
        return 'Proj: --'
    if eta > 600:
        return 'Proj: %s %.0fF over 10:00 away' \
            % (label, temp_f)
    eta = int(round(eta))
    return 'Proj: %s %.0fF in %d:%02d' % (
        label, temp_f, eta // 60, eta % 60)


def update_projection_line(temp, elapsed, ror):
    """Publish ProjectionLineText (HUNT-608)."""
    vals = read_members([
        'State', 'TurningPointElapsedSec',
        'DryEndElapsedSec', 'FirstCrackStartElapsedSec',
        'TargetDryEndTempF', 'TargetFCTempF',
        'TargetDropTempF', 'ProjectionEnabled',
        'ProjectionMode'])
    milestones = []
    if (vals['DryEndElapsedSec'] or -1) < 0:
        milestones.append(
            ('Dry', vals['TargetDryEndTempF']))
    if (vals['FirstCrackStartElapsedSec'] or -1) < 0:
        milestones.append(('FC', vals['TargetFCTempF']))
    milestones.append(('Drop', vals['TargetDropTempF']))
    rors = [(p['t'], p['ror']) for p in curve_points()]
    text = projection_line_text(
        vals['State'], vals['TurningPointElapsedSec'],
        elapsed, temp, ror, rors, milestones,
        vals['ProjectionMode'] or 'Linear',
        bool(vals['ProjectionEnabled']))
    cur = system.tag.readBlocking(
        [PROJECTION_LINE_TAG])[0].value
    if cur != text:
        system.tag.writeBlocking(
            [PROJECTION_LINE_TAG], [text])


def projection_points(points, rors):
    """BT projection, Artisan canvas.py updateProjection shape.
    Linear mode extends the curve forward at the current RoR.
    Quadratic mode (only after five minutes elapsed, as in
    Artisan) lets the RoR itself drift linearly: the RoR trend
    over the lookback window gives deltadelta in F/sec/sec,
    clamped to Artisan's deltadeltalimit of 0.002, and the
    projection integrates it step by step. points and rors are
    the aligned live curve lists from build_live_curve.
    Display only: the points merge into LiveCurveDS and are
    never stored. Returns [(t_sec, temp)] including the anchor
    point, or [] when projection is off, the roast is not
    running (Artisan draws projections only after CHARGE and
    before DROP), or the current RoR is zero or unknown."""
    vals = read_members(['ProjectionEnabled', 'ProjectionMode',
                         'State'])
    if not vals['ProjectionEnabled'] or vals['State'] != 'Roasting':
        return []
    if len(points) < 2:
        return []
    t_last, bt_last = points[-1]
    ror_last = None
    for _t, r in reversed(rors):
        if r is not None:
            ror_last = r
            break
    if ror_last is None or ror_last == 0:
        return []
    quad = ((vals['ProjectionMode'] or 'Linear') == 'Quadratic'
            and t_last > 300)
    deltadelta = 0.0
    if quad:
        deltadelta = _projection_deltadelta(
            rors, t_last, ror_last)
        if not deltadelta:
            quad = False
    out = [(t_last, bt_last)]
    temp = float(bt_last)
    delta_sec = ror_last / 60.0
    steps = PROJECTION_HORIZON_SEC // PROJECTION_STEP_SEC
    for k in range(1, steps + 1):
        temp += delta_sec * PROJECTION_STEP_SEC
        if quad:
            delta_sec += deltadelta * PROJECTION_STEP_SEC
        out.append((t_last + k * PROJECTION_STEP_SEC, temp))
    return out


def _bg_pairs(raw):
    """Decoded ghost pairs from a BackgroundCurveJson value:
    the [(t_sec, temp)] entries that honestly read as pairs,
    [] for malformed JSON or a non-list. HUNT-189 (polish
    round 26): both readers trusted the entries, so one junk
    entry in a valid list ('["junk"]', a short pair, a null
    temp, a dict) raised ValueError, IndexError or TypeError
    out of background_points and build_overlays into the
    deviation tile, the analyzer, BatchDetail and the
    overlay builder. A pair whose time or temp does not
    read as a finite number is not a ghost sample; skip it,
    the HUNT-181 entry rule. The decode itself sits under
    a bare except (HUNT-188)."""
    if not raw:
        return []
    try:
        data = system.util.jsonDecode(raw)
    except:
        return []
    if not isinstance(data, list):
        return []
    out = []
    for p in data:
        try:
            t = float(p[0])
            v = float(p[1])
        except:
            continue
        if not _finite(t) or not _finite(v):
            continue
        # HUNT-393 (polish round 55): the physical band
        # too. HUNT-310 put stored series temps outside
        # 0 to 700 F out of every series consumer ('a
        # sample outside the band is a missing sample'),
        # and stage_detail, _compare_points and
        # _detail_points all enforce it, but the ghost
        # path stopped at finite: a -500 F or 900 F ghost
        # sample staged verbatim into BackgroundDS, drew
        # off the chart's 520 F axis, and poisoned the
        # ghost RoR and every interp_at reader (deviation
        # tile, analyzer). The band is the _bt_reading
        # band, applied here at the one decode both ghost
        # readers share.
        if v < 0.0 or v > 700.0:
            continue
        out.append((t, v))
    return out


def background_points():
    """The staged ghost curve as sorted [(t_sec, temp)] pairs,
    from the BackgroundCurveJson tag both ghost routes write
    (saved batch via roastery.batches.set_background, file via
    roastery.artisan.stage_background_upload)."""
    raw = system.tag.readBlocking([BACKGROUND_JSON])[0].value
    out = _bg_pairs(raw)
    out.sort()
    return out


def interp_at(pairs, t):
    """Piecewise linear interpolation over sorted (t, v) pairs;
    None outside the covered range."""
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


def update_bg_deviation(temp, elapsed):
    """Live deviation from the background (Tier 2 item 10a):
    live BT minus the ghost BT at the same elapsed time,
    published as text on the BgDeviationText tag for the Roast
    page tile and summary. '--' when no ghost is staged or the
    elapsed time is outside the ghost's range."""
    bg = interp_at(background_points(), float(elapsed))
    text = '--' if bg is None else '%+.1f F' % (float(temp) - bg)
    write_members([('BgDeviationText', text)])


# ------------------------------------------------------- Tier 2 items 11 to 14
# Background playback prompts (11), display smoothing for the
# BT line (12), the analyzer crosshair readout (13) and auto
# event suggestions for Dry End and FC Start (14). All four are
# advisory or display only: nothing in this section ever writes
# FanLevel, HeatLevel or an event tag. Control stays manual.


def build_background_events(rows, drop_sec):
    """Derive the playback event list for a staged ghost from
    its per sample levels. rows: [(t_sec, fan, heat)] oldest
    first (batch_series rows for a saved batch, imported
    samples for an .alog). The first row sets the starting
    levels (no prompt: the roaster sets those before charge);
    every later change of Fan or Heat becomes one event, and
    the ghost DROP time becomes a Drop event when known.
    Returns [{'t': sec, 'kind': 'Fan'|'Heat'|'Drop',
    'level': int or None}] sorted by time. Both ghost staging
    routes (roastery.batches.set_background and
    roastery.artisan.stage_background_upload) store the result
    as JSON on the BackgroundEventsJson tag."""
    events = []
    prev_fan = prev_heat = None
    for t, fan, heat in sorted(rows):
        if fan is not None:
            fan = int(float(fan))
            if prev_fan is not None and fan != prev_fan:
                events.append({'t': float(t), 'kind': 'Fan',
                               'level': fan})
            prev_fan = fan
        if heat is not None:
            heat = int(float(heat))
            if prev_heat is not None and heat != prev_heat:
                events.append({'t': float(t), 'kind': 'Heat',
                               'level': heat})
            prev_heat = heat
    if drop_sec is not None and float(drop_sec) > 0:
        events.append({'t': float(drop_sec), 'kind': 'Drop',
                       'level': None})
    events.sort(key=lambda e: e['t'])
    return events


def background_events():
    """The staged ghost's playback events from the
    BackgroundEventsJson tag ([] when no ghost is staged)."""
    raw = system.tag.readBlocking([BACKGROUND_EVENTS_TAG])[0].value
    if not raw:
        return []
    try:
        evs = system.util.jsonDecode(raw)
    except:
        # HUNT-188: bare except, see _ror_buffer.
        return []
    # HUNT-187 (polish round 25): the entries were
    # trusted, so one non-dict entry raised
    # AttributeError out of evaluate_playback and
    # silently froze the analytics behind it for the
    # rest of the roast, the HUNT-181 shape in a
    # second JSON consumer. Filter to dict entries
    # here, the alarm_definitions rule.
    if not isinstance(evs, list):
        return []
    # HUNT-406 (polish round 56): the events come back
    # in TIME order. evaluate_playback fires the first
    # due unfired entry, so stored order was playback
    # order: a hand edited or otherwise out of order
    # BackgroundEventsJson (the app's own staging
    # routes sort, but the tag is a staging surface)
    # replayed the ghost backwards, prompting Drop
    # before an earlier Fan change that then never
    # showed at its moment. The sort is stable and
    # keys on the coerced time; an entry whose time
    # does not read as a finite number sorts last,
    # where the evaluator's per event guards skip it
    # anyway.
    def _tkey(e):
        try:
            t = float(e.get('t'))
        except Exception:
            return float('inf')
        if t != t or t in (float('inf'), float('-inf')):
            return float('inf')
        return t
    return sorted([e for e in evs
                   if isinstance(e, dict)], key=_tkey)


def evaluate_playback(temp, elapsed):
    """Background playback prompts (item 11). Artisan
    background.py / canvas.py playbackevent() replays the
    background profile's slider events by time, each exactly
    once (its replayedBackgroundEvents set), with DROP behind
    its own flag (backgroundPlaybackDROP); the
    backgroundReproduceBeep option beeps. Roastery keeps the
    by time, once each shape and the DROP event, but the
    prompt is ALL that happens: the suggested level is shown
    on the PlaybackText tag for the Roast page prompt strip
    and FanLevel / HeatLevel are never written from here.
    Sound: the PlaybackSound setting is stored and shown, but
    Perspective has no clean beep API reachable from the
    client scripting layer (no system.perspective audio call
    and no media component in this project), so the prompt
    itself is the signal; the flag changes nothing audible in
    this build, which the Settings section states plainly."""
    vals = read_members(['PlaybackEnabled', 'State',
                         '_PlaybackFiredJson', 'PlaybackActive'])
    if not vals['PlaybackEnabled']:
        # HUNT-408 (polish round 56): turning playback
        # off while a prompt is showing left the prompt
        # on the strip indefinitely, because the
        # evaluation returned before any clearing and
        # nothing else owns the strip mid-roast. The
        # off switch now takes its prompt down with it;
        # the fired set is kept, so turning playback
        # back on does not replay prompts already shown.
        if vals['PlaybackActive']:
            write_members([('PlaybackText', ''),
                           ('PlaybackActive', False)])
        return
    if vals['State'] != 'Roasting':
        return
    if vals['PlaybackActive']:
        # A prompt is already showing: later events queue
        # behind it instead of overwriting it, so each prompt
        # stays readable until it is dismissed (the next one
        # fires on the first temp change after the dismiss).
        return
    events = background_events()
    if not events:
        return
    # HUNT-255 (polish round 37): the fired set reads
    # as identity keys through _fired_keys (the
    # HUNT-187 non-list rule and the HUNT-188 bare
    # except decode live there now); a positional set
    # re-fired prompts after a mid-roast ghost restage
    # shifted the event list.
    fired = _fired_keys(vals['_PlaybackFiredJson'],
                        events, _playback_key)
    for e in events:
        if _playback_key(e) in fired:
            continue
        # HUNT-187: an unreadable event time or level
        # skips the one event, the HUNT-181 rule; the
        # valid events behind it still fire. Before,
        # float() on a string t and int() on a null
        # level raised out of the whole evaluation.
        # HUNT-417 (polish round 58): a MISSING time is
        # junk staging too. float(e.get('t') or 0)
        # coerced the missing time to 0, which is always
        # due, so a time-less event prompted at the
        # first evaluation and spent its fired key
        # ([null, kind, level]); background_events
        # already sorts such an entry last as unreadable
        # (HUNT-406), the evaluator now skips it the
        # same way. A boolean time is the HUNT-412
        # boolean level shape and skips too. A real 0
        # still reads as 0 and is due at charge, the way
        # a ghost event stamped at charge behaves.
        _raw_t = e.get('t')
        if _raw_t is None or isinstance(_raw_t, bool):
            continue
        try:
            et = float(_raw_t)
        except Exception:
            continue
        # HUNT-407 (polish round 56): a negative time is
        # junk staging, like an unreadable one; it used
        # to pass the due test at elapsed 0 and prompt
        # at charge for a moment that never exists in
        # the ghost.
        if et != et or et in (float('inf'), float('-inf')) \
                or et < 0 or et > elapsed:
            continue
        # HUNT-412 (polish round 57): the kind reads
        # through _text first and must be exactly one of
        # the three kinds build_background_events can
        # generate. The HUNT-251 text read kept a
        # container kind from printing its repr, but any
        # other non-empty text ('Bogus', lowercase
        # 'fan') was interpolated verbatim into the
        # prompt, an instruction the ghost never gave.
        kind = _text(e.get('kind'))
        if kind == 'Drop':
            text = 'Background: Drop now'
        elif kind not in ('Fan', 'Heat'):
            continue
        else:
            # HUNT-407 (polish round 56): the level must
            # read as a whole number. int() truncated a
            # stored 5.5 into a plausible looking
            # 'Background: Fan 5' prompt for a level the
            # ghost never used, while its fired key kept
            # the 5.5; SR800 levels are integers, so a
            # fractional level is junk staging and skips,
            # the null level rule. A string '5' still
            # coerces through float and fires.
            raw_level = e.get('level')
            # HUNT-412: a boolean is not a level either;
            # float(True) coerced to a whole 1.0 and
            # prompted 'Background: Fan 1'.
            if isinstance(raw_level, bool):
                continue
            try:
                lf = float(raw_level)
            except Exception:
                continue
            if lf != lf or lf in (float('inf'),
                                   float('-inf')) \
                    or lf != int(lf):
                continue
            lvl = int(lf)
            # HUNT-412: and the level must sit inside
            # the SR800 range the stepper clamps to
            # (1 to 9, the same domain the .alog import
            # maps onto). A staged -3 or 99 prompted
            # 'Background: Fan -3' / 'Fan 99', an
            # instruction no ghost on this roaster can
            # have given; out of range skips the event,
            # the HUNT-407 rule for fractional levels.
            if lvl < 1 or lvl > 9:
                continue
            text = 'Background: %s %d' % (kind, lvl)
        # Fire the earliest due event only; the next temp
        # change fires the next one, so prompts never stack.
        fired.append(_playback_key(e))
        write_members([('PlaybackText', text),
                       ('PlaybackActive', True),
                       ('_PlaybackFiredJson',
                        system.util.jsonEncode(fired))])
        return


def evaluate_suggestions(temp, elapsed):
    """Auto event suggestions (item 14). Artisan canvas.py
    checks on every sample: with autoDRYflag set, once CHARGE
    and the turning point exist and neither DRY nor FCs is
    stamped, BT at or above phases[1] marks DRY; with
    autoFCsFlag set, once FCs and FCe are unstamped, BT at or
    above phases[2] marks FCs (main.py findDryEnd locates the
    same crossing on a finished curve). Roastery's phase
    boundary temperatures are the Settings Targets temps
    (TargetDryEndTempF, TargetFCTempF). The Artisan build
    STAMPS the event; Roastery only suggests: the text lands
    on SuggestionText and Eric confirms with the normal event
    button, whose stamp path clears the suggestion. Each
    crossing suggests once per roast (the _DrySuggested /
    _FcSuggested latches, reset at charge)."""
    vals = read_members(['State', 'SuggestDryEndEnabled',
                         'SuggestFcEnabled', 'DryEndElapsedSec',
                         'FirstCrackStartElapsedSec',
                         'FirstCrackEndElapsedSec',
                         'TargetDryEndTempF', 'TargetFCTempF',
                         '_DrySuggested', '_FcSuggested',
                         'SuggestionActive', 'SuggestionKind',
                         'PlaybackActive',
                         'TurningPointElapsedSec'])
    if vals['SuggestionActive']:
        # HUNT-408 (polish round 56): turning a
        # suggestion kind off in Settings while its
        # suggestion is showing left the suggestion on
        # the strip, because the evaluation returned on
        # SuggestionActive before anything could clear
        # it. The off switch now takes its own
        # suggestion down; the latch keeps whatever
        # state it had (a presented suggestion's latch
        # stays consumed, the dismissal rule).
        kind = vals['SuggestionKind']
        if (kind == 'DryEnd'
                and not vals['SuggestDryEndEnabled']) \
                or (kind == 'FCStart'
                        and not vals['SuggestFcEnabled']):
            write_members([('SuggestionText', ''),
                           ('SuggestionActive', False),
                           ('SuggestionKind', '')])
        return
    if vals['State'] != 'Roasting':
        return
    # Turning point guard (the Artisan shape in the docstring
    # above, enforced 2026-11-17): no suggestion before the
    # turning point exists. Without it, a realistic charge
    # temp (the 392 F simulator plateau, above both phase
    # targets) suggested Dry End and FC Start in the first
    # seconds of the roast, and an early FC stamp also stops
    # turning point tracking. On a monotonic curve the guard
    # costs nothing: the TP confirms at the first clear rise
    # off the charge minimum.
    if (vals['TurningPointElapsedSec'] is None
            or vals['TurningPointElapsedSec'] < 0):
        return
    # HUNT-318 (polish round 48): the prompt strip shows
    # the playback text whenever a playback prompt is
    # active, so a suggestion raised behind one is never
    # presented. Its one shot latch is consumed only when
    # no playback prompt is active (the suggestion is
    # actually presented); raised behind one, the latch
    # survives, and when the shared Dismiss clears both
    # prompts the next sample raises the suggestion
    # again, this time visibly, instead of the crossing
    # being silently swallowed for the whole roast.
    # HUNT-410 (polish round 56): a suggestion target
    # that is not a positive finite temperature names
    # no crossing. A target cleared to 0 in Settings
    # (an easy slip on a numeric field) or set negative
    # made the branch's temp >= target true on the
    # first sample after the turning point, raising
    # 'BT crossed 0 F, stamp Dry End?' and spending the
    # one shot latch on a moment when nothing crossed;
    # the real crossing later in the roast then got no
    # suggestion. Such a target simply never suggests.
    dry_tgt = vals['TargetDryEndTempF']
    fc_tgt = vals['TargetFCTempF']
    if (vals['SuggestDryEndEnabled']
            and not vals['_DrySuggested']
            and (vals['DryEndElapsedSec'] or -1) < 0
            and (vals['FirstCrackStartElapsedSec'] or -1) < 0
            and _finite(dry_tgt) and float(dry_tgt) > 0
            and temp >= float(dry_tgt)):
        pairs = [('SuggestionText',
                  'BT crossed %g F, stamp Dry End?'
                  % float(vals['TargetDryEndTempF'])),
                 ('SuggestionActive', True),
                 ('SuggestionKind', 'DryEnd')]
        if not vals['PlaybackActive']:
            pairs.append(('_DrySuggested', True))
        write_members(pairs)
        return
    if (vals['SuggestFcEnabled']
            and not vals['_FcSuggested']
            and (vals['FirstCrackStartElapsedSec'] or -1) < 0
            # HUNT-409 (polish round 56): the Artisan
            # shape in this function's docstring checks
            # FCs and FCe both unstamped, but the code
            # only checked FC Start, so with FC End
            # already stamped (an out of order stamp is
            # a library path) the FC Start suggestion
            # still fired for a window that had already
            # closed.
            and (vals['FirstCrackEndElapsedSec'] or -1) < 0
            and _finite(fc_tgt) and float(fc_tgt) > 0
            and temp >= float(fc_tgt)):
        pairs = [('SuggestionText',
                  'BT crossed %g F, stamp FC Start?'
                  % float(vals['TargetFCTempF'])),
                 ('SuggestionActive', True),
                 ('SuggestionKind', 'FCStart')]
        if not vals['PlaybackActive']:
            pairs.append(('_FcSuggested', True))
        write_members(pairs)


def dismiss_prompt():
    """Prompt strip Dismiss button (thin handler target):
    clear whichever prompt is showing. A dismissed playback
    event stays fired (it does not re-prompt) and a dismissed
    suggestion stays latched for this roast; stamping the
    event is the other way a suggestion clears."""
    # HUNT-491 (polish round 70): Dismiss is a deliberate
    # keep-roasting tap, so it disarms a pending Abort
    # like every other roast-continuing control; the arm
    # toast promises keeping roasting cancels.
    set_abort_armed(False)
    write_members([('PlaybackText', ''), ('PlaybackActive', False),
                   ('SuggestionText', ''),
                   ('SuggestionActive', False),
                   ('SuggestionKind', '')])


def _clear_suggestion(kind):
    vals = read_members(['SuggestionActive', 'SuggestionKind'])
    if vals['SuggestionActive'] and vals['SuggestionKind'] == kind:
        write_members([('SuggestionText', ''),
                       ('SuggestionActive', False),
                       ('SuggestionKind', '')])


def display_smoothed(temps):
    """Display smoothing for the BT line (item 12). Artisan
    canvas.py smoothETBT smooths the DRAWN temperature curves
    with the curve filter, separate from the delta math.
    Roastery applies the same trailing decay filter family
    compute_ror_series uses (_decay_smooth_series) to the
    bean column of LiveCurveDS only, at the DisplaySmoothing
    level (0 is off, 1 to 5 map to internal windows 3 to 11).
    Stored CurveSamples stay raw and the RoR column is
    computed from the raw temps before this runs, so RoR and
    every saved value are untouched."""
    try:
        level = int(read_members(['DisplaySmoothing'])
                    ['DisplaySmoothing'] or 0)
    except Exception:
        level = 0
    level = max(0, min(5, level))
    if level <= 0 or len(temps) < 2:
        return list(temps)
    return _decay_smooth_series(
        [float(v) for v in temps],
        _decay_weights(2 * level + 1))


def _mmss(sec):
    sec = int(max(0, sec))
    return '%02d:%02d' % (sec // 60, sec % 60)


def analyzer_values(points, rors, t_sec):
    """Analyzer readout values at one elapsed time (item 13):
    BT and RoR interpolated over the curve's own samples and
    its one RoR implementation output, ghost BT interpolated
    over the staged background, and the deviation between
    them. points: [(t, bt)], rors: [(t, ror_or_None)] aligned
    with points. Returns a dict with None where a value does
    not exist at that time."""
    # HUNT-271 (polish round 41): the working pairs are
    # filtered to finite values before interpolation.
    # A NaN or Infinity sample (a probe glitch on the
    # live path, a stored series temp on the detail
    # path) interpolated to itself and _analyzer_write
    # published the literal text 'nan' / 'inf' as the
    # readout; a non-finite sample is a gap, and the
    # interpolation fills a gap honestly.
    bt = interp_at([(float(t), float(v)) for t, v in points
                    if _finite(v)], float(t_sec))
    ror_pairs = [(float(t), float(r)) for t, r in rors
                 if r is not None and _finite(r)]
    ror = interp_at(ror_pairs, float(t_sec)) if ror_pairs else None
    bg = interp_at(background_points(), float(t_sec))
    return {'t': float(t_sec), 'bt': bt, 'ror': ror, 'bg': bg,
            'dev': (bt - bg) if (bt is not None and bg is not None)
            else None}


def _analyzer_write(prefix_paths, vals):
    """Publish one analyzer readout to a set of tags. Paths are
    full tag paths (the live readout lives on CurrentBatch
    members, the detail readout on the DetailAnalyzer folder),
    so this takes an explicit path map."""
    def fmt(v, suffix=''):
        return '--' if v is None else '%.1f%s' % (v, suffix)
    system.tag.writeBlocking(
        [prefix_paths['timeText'], prefix_paths['btText'],
         prefix_paths['rorText'], prefix_paths['bgText'],
         prefix_paths['devText'], prefix_paths['btF'],
         prefix_paths['rorF'], prefix_paths['bgF'],
         prefix_paths['devF'], prefix_paths['hasBg']],
        [_mmss(vals['t']), fmt(vals['bt']), fmt(vals['ror']),
         fmt(vals['bg']),
         '--' if vals['dev'] is None else '%+.1f' % vals['dev'],
         float(vals['bt'] or 0.0), float(vals['ror'] or 0.0),
         float(vals['bg'] or 0.0), float(vals['dev'] or 0.0),
         vals['bg'] is not None])


def _live_analyzer_paths():
    names = {'timeText': 'AnalyzerTimeText', 'btText': 'AnalyzerBtText',
             'rorText': 'AnalyzerRorText', 'bgText': 'AnalyzerBgText',
             'devText': 'AnalyzerDevText', 'btF': 'AnalyzerBtF',
             'rorF': 'AnalyzerRorF', 'bgF': 'AnalyzerBgF',
             'devF': 'AnalyzerDevF', 'hasBg': 'AnalyzerHasBg'}
    return dict((k, path(v)) for k, v in names.items())


def update_analyzer():
    """Recompute the live analyzer readout (item 13) from the
    recorded curve samples. AnalyzerSec -1 means Latest: the
    readout follows the newest sample. Called on every temp
    change through _live_analytics and by the strip steppers.
    The readout is a fixed strip under the chart (values on
    tags the strip labels bind), never floating chart text,
    so it cannot collide with axis labels or marker labels
    and it fits 360px as four short fields."""
    points = curve_points()
    if not points:
        return
    pts = [(float(p['t']), float(p['bt'])) for p in points]
    rors = compute_ror_series(pts, ror_params(), offline=False)
    sec = read_members(['AnalyzerSec'])['AnalyzerSec']
    t = pts[-1][0] if sec is None or int(sec) < 0 else float(sec)
    t = max(pts[0][0], min(pts[-1][0], t))
    _analyzer_write(_live_analyzer_paths(),
                    analyzer_values(pts, rors, t))


def analyzer_step(delta):
    """Analyzer strip stepper (thin handler target): move the
    selected time by delta seconds, clamped to the recorded
    curve, and republish the readout."""
    points = curve_points()
    if not points:
        return
    sec = read_members(['AnalyzerSec'])['AnalyzerSec']
    base = float(points[-1]['t']) if sec is None or int(sec) < 0         else float(sec)
    new = max(float(points[0]['t']),
              min(float(points[-1]['t']), base + float(delta)))
    write_members([('AnalyzerSec', int(new))])
    update_analyzer()


def analyzer_latest():
    """Analyzer strip Latest button: back to following the
    newest sample."""
    write_members([('AnalyzerSec', -1)])
    update_analyzer()


# ------------------------------------------------------- Tier 3 items 15, 16
# Curve display options (item 15) and phases from background with
# phase band shading (item 16).
#
# Item 15 lives mostly in the chart prop bindings (the Settings
# Display tags bind straight onto the canvas series line width,
# line type, RoR area opacity and reference line endpoint size in
# the view), because series props are view data. The defaults on
# those tags (BT width 3 solid, RoR width 2 solid, ghost width 2
# solid, RoR fill off, marker size 4) reproduce the pre Tier 3
# look exactly. What the library owns for item 15 is the RoR fill
# and band AREA data below: the canvas line component honors a
# series area block (proven live in the 2026-11-17 probe round:
# a line series with an area block fills exactly like the area
# component), and the band series are dataset columns, composed
# here like every other overlay.
#
# Item 16 phase bands: the canvas line chart exposes no markArea
# config in this build (its series schema has visible, value,
# label, dataLabels, referenceLines, line, smooth, points and
# advanced only), so bands use the closest honest mechanism the
# app already uses for overlays: extra LiveCurveDS columns built
# here. Each band column holds the bean axis top (460 F) at every
# row inside its phase range and null outside it; the chart draws
# it as a width 0 series with a low opacity solid area fill, so
# the filled strip IS the band, behind the curves (the band
# series sit first in the series list). No text lives in the
# bands: the phase names are already in the PhasesBar, and band
# labels would collide at 360px.
#
# Band ranges follow the PhasesBar: stamped event times for the
# phases that have happened, and the effective targets for the
# phase still ahead. Effective targets are the saved Settings
# phase duration targets (PhaseDryTargetSec and friends), or,
# when PhaseFromBg is on and a ghost with ordered stamped events
# is staged, the ghost boundaries staged on the BgPhase tags by
# stage_bg_phases. The saved target tags are never written by
# the from background path: staging is session level only, and
# clearing the ghost clears the staged boundaries.

BAND_TOP_F = 460.0
BAND_COLS = ('bandDry', 'bandMai', 'bandDev', 'bandCool')


def stage_bg_phases(dry_sec, fc_sec, drop_sec):
    """Stage the loaded ghost phase boundaries (Tier 3 item 16)
    from its stamped event times, in elapsed seconds since its
    charge. Called by both ghost routes (roastery.batches
    set_background from the saved document events, and
    roastery.artisan stage_background_upload from the imported
    document events). -1 means the ghost has no such event.
    These are staged tags only: the saved SettingsTargets values
    are never touched here."""
    def _i(v):
        # HUNT-200 (polish round 27): float() converted
        # unguarded, so a ghost whose stored document
        # carried a string event time raised here and the
        # staging died (an infinite time raised in int()
        # the same way). An unreadable time is -1, this
        # function's own no such event value.
        if not _finite(v):
            return -1
        f = float(v)
        return int(f) if f >= 0 else -1
    write_members([('BgPhaseDrySec', _i(dry_sec)),
                   ('BgPhaseFcSec', _i(fc_sec)),
                   ('BgPhaseDropSec', _i(drop_sec))])


def phase_band_ranges():
    """The phase band ranges for the live chart, as
    [(column, start_sec, end_sec)] with elapsed seconds since
    charge. Drying runs charge to dry end, Maillard dry end to
    FC start, Development FC start to drop, and Cooling drop to
    a fixed horizon. A phase that has been stamped ends at
    its stamp; a phase still ahead ends at its effective target
    boundary (the ghost boundaries when phases from background
    is on and staged, else the saved phase duration targets).
    Polish round 1 item 1: no range here may depend on the
    latest sample or on now, so the ranges change only when a
    phase boundary changes (an event stamp, a target edit, a
    ghost staged or cleared), never on an ordinary tick. The
    cooling band used to run to the latest sample and grew
    every second; it now runs to the effective drop boundary,
    or two minutes past a drop stamped later than that.
    Empty when idle or when no samples exist yet."""
    points = curve_points()
    if not points:
        return []
    vals = read_members([
        'State', 'DryEndElapsedSec', 'FirstCrackStartElapsedSec',
        'DropElapsedSec', 'PhaseDryTargetSec',
        'PhaseMaillardTargetSec', 'PhaseDevTargetSec',
        'PhaseFromBg', 'BgPhaseDrySec', 'BgPhaseFcSec',
        'BgPhaseDropSec'])
    if vals['State'] == 'Idle':
        return []
    dry_s = vals['DryEndElapsedSec']
    dry_s = int(dry_s) if dry_s is not None else -1
    fc_s = vals['FirstCrackStartElapsedSec']
    fc_s = int(fc_s) if fc_s is not None else -1
    drop_s = vals['DropElapsedSec']
    drop_s = int(drop_s) if drop_s is not None else -1
    bg_dry = vals['BgPhaseDrySec'] or -1
    bg_fc = vals['BgPhaseFcSec'] or -1
    bg_drop = vals['BgPhaseDropSec'] or -1
    use_bg = (bool(vals['PhaseFromBg']) and bg_dry > 0
              and bg_fc > bg_dry and bg_drop > bg_fc)
    if use_bg:
        b_dry, b_fc, b_drop = bg_dry, bg_fc, bg_drop
    else:
        b_dry = int(vals['PhaseDryTargetSec'] or 0)
        b_fc = b_dry + int(vals['PhaseMaillardTargetSec'] or 0)
        b_drop = b_fc + int(vals['PhaseDevTargetSec'] or 0)
    dry_end = dry_s if dry_s >= 0 else b_dry
    fc_end = fc_s if fc_s >= 0 else b_fc
    if fc_end < dry_end:
        fc_end = dry_end
    if drop_s >= 0:
        # HUNT-396 (polish round 55): a stamped drop is
        # the end of the roast, full stop. The old code
        # raised drop_end up to fc_end instead, so with
        # stamps out of order (FC Start pressed before
        # Dry End, or an edited document) Drying shaded
        # past the actual drop, Maillard shaded into the
        # cooling strip, and bandCool overlapped both:
        # the bands rewrote the phase story instead of
        # following the stamps. Now every phase boundary
        # clamps at the drop stamp: phases the stamps
        # squeeze out collapse to nothing (their bands
        # are omitted below), and only Cooling runs past
        # the drop.
        dry_end = min(dry_end, drop_s)
        fc_end = min(fc_end, drop_s)
        drop_end = drop_s
    else:
        drop_end = b_drop
        if drop_end < fc_end:
            drop_end = fc_end
    out = []
    for col, s, e in (('bandDry', 0, dry_end),
                      ('bandMai', dry_end, fc_end),
                      ('bandDev', fc_end, drop_end)):
        if e > s:
            out.append((col, float(s), float(e)))
    if drop_s >= 0:
        cool_end = max(b_drop, drop_s + 120)
        if cool_end > drop_s:
            out.append(('bandCool', float(drop_s),
                        float(cool_end)))
    return out


def build_live_curve():
    """Rebuild LiveCurveDS, the dataset the Roast page charts
    actually draw, from the recorded CurveSamples (v4.1, Eric's
    live feedback 2026-11-12).

    Why not tag history: the v4 chart bound its bean and RoR
    series to a tag history query with a mostRecent 30 MIN
    window. A roast that finished more than 30 minutes before
    the screenshot fell entirely outside the window, so both
    lines vanished while the tag dataset overlays (target,
    markers) still drew, and the wall clock date axis compressed
    the roast into a sliver labelled with the date. The samples
    are the stored truth instead: one row per temperature change
    with its elapsed seconds, kept for the whole roast however
    long the page stays open.

    X values are elapsed seconds on the category axis
    (polish round 3, HUNT-23): every row carries its
    t_label category name from axis_label, one row per
    second, so the labels are true elapsed in any browser
    timezone. The t_stamp Date column stays for the
    readers that subtract the axis base.
    RoR is recomputed from the stored temps with
    compute_ror_series and the current parameters (live
    variant), the same math as RateOfRiseF and the saved
    batches, so the drawn curve can never disagree with them.
    Fan and heat ride along for the levels strip, same axis."""
    points = curve_points()
    pts = [(float(p['t']), p['bt']) for p in points]
    _params = ror_params()
    rors = compute_ror_series(pts, _params, offline=False)
    # Polish round 1 item 4 (Artisan display convention; the
    # evidence is written up in docs/coffee-roaster-app.md):
    # the DRAWN RoR column follows Artisan's live display
    # rules, not the raw series. Artisan holds no delta values
    # outside CHARGE..DROP, starts its RoR line a short span
    # after CHARGE, and (RoRlimitFlag, on by default) blanks
    # any displayed value outside the RoR limits. Roastery's
    # gate: samples before the confirmed turning point draw
    # nothing (the dip's steep negative slope is the charge
    # transient, not a roast signal), and any value outside
    # [RoRClipLowF, RoRClipHighF] draws nothing. The stored
    # samples, the RateOfRiseF tag and the offline
    # recomputation in saved batches keep the true values.
    _disp = read_members(['TurningPointElapsedSec'])
    _tp = _disp['TurningPointElapsedSec']
    _tp = float(_tp) if _tp is not None else -1.0
    # HUNT-391 (polish round 55): the clip band comes from
    # ror_params, the HUNT-122 ordered pair every other
    # consumer reads. This gate and ror_display_text used
    # to read the two tags unordered, so a transposed
    # Settings pair (low above high) rejected every value
    # here and on the HUD while Detail, Compare and the
    # ghost all drew correctly: the live RoR line vanished
    # with no error anywhere.
    _lo = _params['clip_lo']
    _hi = _params['clip_hi']
    # The projection is a forecast, not a display of the past:
    # it extends from the TRUE current RoR, so it is computed
    # from the ungated series before the gate is applied.
    proj_pts = projection_points(pts, rors)
    # HUNT-160 (polish round 21): surviving values clamp
    # into the chart axis range through chart_ror; the
    # canvas chart drops segments past its fixed 0 to 47
    # axis instead of clipping them, so an in-band peak
    # used to gap the drawn line.
    rors = [(t, chart_ror(r, ROR_CHART_MAX_F)
             if (r is not None and _tp >= 0 and t >= _tp
                 and _lo <= r <= _hi) else None)
            for t, r in rors]
    # The canvas line chart reads ONE wide dataset (v4.4
    # migration): the ghost and target overlays merge into
    # the same grid, each column null where its source has
    # no point at that grid row. The chart series set
    # connectNulls, so the merge nulls never break a line;
    # they are not data gaps. Columns bg, bgRor and plan
    # come from the overlay datasets build_overlays
    # maintains. (Before polish round 3 the merge keyed rows
    # by union timestamp on the time axis; the category axis
    # needs the regular grid second_grid builds, and a point
    # at a fractional second lands on its nearest grid
    # step, polish round 6 HUNT-51.)
    placed = {}
    max_sec = [-1]

    def put(sec, col, val):
        # Polish round 6 (HUNT-51): values land on the
        # nearest 30 s grid bucket, so the drawn position is
        # at most 15 s from the true second. The stored
        # samples keep the true seconds; only this drawn
        # grid quantizes.
        s = grid_bucket(sec)
        if s < 0:
            s = 0
        colmap = placed.get(col)
        if colmap is None:
            colmap = {}
            placed[col] = colmap
        colmap[s] = val
        if s > max_sec[0]:
            max_sec[0] = s

    # Display smoothing (item 12) shapes ONLY this bean column:
    # the samples and the RoR column above stay raw.
    display = display_smoothed([p['bt'] for p in points])
    for p, (_t, r), disp in zip(points, rors, display):
        put(p['t'], 'bean', disp)
        put(p['t'], 'ror', r)
        put(p['t'], 'fan', float(p['fan']) if p['fan'] is not None
            else None)
        put(p['t'], 'heat', float(p['heat'])
            if p['heat'] is not None else None)
    for t, v in proj_pts:
        put(t, 'proj', v)
    for path, col in ((BACKGROUND_DS, 'bg'), (BGROR_DS, 'bgRor'),
                      (TARGET_DS, 'plan')):
        ds = system.tag.readBlocking([path])[0].value
        if ds is None:
            continue
        for i in range(ds.rowCount):
            t = ds.getValueAt(i, 't_stamp')
            v = ds.getValueAt(i, col)
            if t is not None and v is not None:
                if col == 'bgRor':
                    # HUNT-160: the ghost RoR rides the same
                    # fixed axis; clamp it like the live RoR.
                    v = chart_ror(v, ROR_CHART_MAX_F)
                put((long(t.getTime()) - AXIS_BASE_MS) / 1000.0,
                    col, float(v))
    # Phase bands (Tier 3 item 16, polish round 1 item 1):
    # each band contributes ONLY its two boundary seconds.
    # The band series run connectNulls, so the two points
    # draw the full strip and the chart fills under these
    # width 0 series, shading the strip behind the curves.
    # The band columns change only when a phase boundary
    # changes, never on an ordinary tick.
    for col, s, e in phase_band_ranges():
        put(s, col, BAND_TOP_F)
        put(e, col, BAND_TOP_F)
    if max_sec[0] < 0:
        rows = []
    else:
        rows = second_grid(
            placed,
            ['bean', 'ror', 'fan', 'heat', 'bg', 'bgRor',
             'plan', 'proj', 'bandDry', 'bandMai', 'bandDev',
             'bandCool'],
            max_sec[0], fill_cols=('fan', 'heat'))
    system.tag.writeBlocking(
        [LIVE_DS], [system.dataset.toDataSet(LIVE_COLS, rows)])


def clear_curve_samples():
    system.tag.writeBlocking([CURVE_SAMPLES], [empty_curve_dataset()])
    system.tag.writeBlocking([LIVE_DS], [empty_live_dataset()])


def curve_points():
    """Recorded curve samples as a list of dicts, oldest first."""
    ds = system.tag.readBlocking([CURVE_SAMPLES])[0].value
    points = []
    if ds is None:
        return points
    # Dataset cells can round trip through the tag as strings on
    # this beta, so every numeric read coerces through float().
    for r in range(ds.rowCount):
        fan = ds.getValueAt(r, 'fan_level')
        heat = ds.getValueAt(r, 'heat_level')
        t = int(float(ds.getValueAt(r, 't_offset_sec')))
        # HUNT-395 (polish round 55): a pre-charge sample
        # (negative elapsed) is not part of the roast curve.
        # It used to survive into build_live_curve, whose
        # grid put clamps a negative bucket to 0, so the
        # pre-charge rise contaminated the charge bucket's
        # RoR and could overwrite the charge temp itself.
        # _stamp refuses elapsed < 0 for events; samples
        # get the same rule here, at the one read every
        # live consumer shares.
        if t < 0:
            continue
        points.append({
            't': t,
            'ts': coerce_ts(ds.getValueAt(r, 't_stamp')),
            'bt': float(ds.getValueAt(r, 'bean_temp_f')),
            'ror': float(ds.getValueAt(r, 'rate_of_rise_f')),
            'fan': int(float(fan)) if fan is not None else None,
            'heat': int(float(heat)) if heat is not None else None})
    # HUNT-394 (polish round 55): the docstring above has
    # always promised oldest first, but the rows came back
    # in dataset order and every consumer downstream
    # (compute_ror_series above all) assumes the promise.
    # A disordered dataset (a restore, a hand edit, a
    # capture race) fabricated flat 0.0 RoR values and
    # garbage rates on a clean ramp, the HUNT-179 shape
    # through ordering instead of data. Every sibling
    # path sorts (batches._series_rows, _compare_points,
    # the series query's ORDER BY); the live path sorts
    # here now. The sort is stable, so rows sharing a
    # second keep their dataset order and the last one
    # still wins its grid bucket, as before.
    points.sort(key=lambda p: p['t'])
    return points


# ---------------------------------------------------------------- events

def _stamp(stem, label):
    # State and idempotence guards (polish round 48,
    # HUNT-313 and HUNT-314): the HUNT-27 state guards
    # covered the lifecycle functions (charge, drop, cool,
    # finish) but never the stamps themselves, so a stale
    # or replayed event press wrote its event tags at any
    # state: stamp_event('DryEnd') at Idle stamped with
    # elapsed -1, at Dropped it landed fully (a Dry End
    # AFTER Drop, with a real press row, corrupting the
    # finished roast's phase math), and at Complete it
    # fabricated an FC Start at t=0 that Save Batch then
    # persisted. And a second stamp of an already stamped
    # event silently moved it (Dry End 0 s became 3 s)
    # with a second press row. A stamp is a roast event:
    # outside Roasting, or when the event already carries
    # a stamp, it is a no-op, exactly like a replayed Drop
    # outside Roasting. drop() is unaffected: it checks
    # Roasting itself and stamps before its state write.
    vals = read_members(['BeanTempF', 'StartTime', 'State',
                         'DropTempF', stem + 'ElapsedSec'])
    if vals['State'] != 'Roasting':
        return -1
    # HUNT-483: stamping means the roast continues.
    set_abort_armed(False)
    already = vals[stem + 'ElapsedSec']
    if already is not None and already >= 0:
        return already
    now = system.date.now()
    elapsed = elapsed_sec(vals['StartTime'], now)
    if elapsed < 0:
        return -1
    # HUNT-495: the event temp is seek corrected (see
    # _seek_corrected_temp). Drop passes no drop temp:
    # DropTempF is being written here and the press row
    # fallback reads it next, so it must land corrected.
    temp = _seek_corrected_temp(
        vals['BeanTempF'],
        None if stem == 'Drop' else vals['DropTempF'])
    write_members([(stem + 'Time', now), (stem + 'TempF', temp),
                   (stem + 'ElapsedSec', elapsed)])
    append_log('event', label, temp, elapsed, now)
    record_press(label)
    build_marks()
    # A stamp through the normal button is the confirmation an
    # auto suggestion (item 14) waits for: clear its prompt.
    if stem == 'DryEnd':
        _clear_suggestion('DryEnd')
    elif stem == 'FirstCrackStart':
        _clear_suggestion('FCStart')
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    return elapsed


def stamp_event(stem, label):
    """Record one standard roast event (Controls event buttons)."""
    _stamp(stem, label)


# ------------------------------------------------- event unstamp
# HUNT-447 (polish round 63): mid-roast event unstamp.
# A stamp was permanent for the life of the roast
# (_stamp is deliberately idempotent, HUNT-313 and
# HUNT-314), so a fat-fingered Dry End or FC Start
# from the phone left Eric roasting the rest of the
# batch against wrong phases, phase shares and DTR,
# or resetting and losing the roast. Unstamp clears
# the most recently stamped of the manual phase
# events so it can be re-stamped at the right moment.
# The press capture stays append-only, the batch_events
# rule: the correction is an 'Unstamp <event>' press
# row beside the original stamp row, never a deletion.
#
# HUNT-449 (polish round 64): Second Crack Start and
# End are in the set. Round 63 left them out, so with
# SC Start stamped (the actual latest stamp) Undo
# ignored it and cleared FC End beneath it: the phase
# label still read Second Crack (it needs only FC
# Start + SC Start) while the dock re-offered FC End,
# and a second Undo left an SC Start stamped with
# neither FC event in place, removable only by Reset
# and riding into the saved document. The Undo
# button's enable expression in ControlDock carries
# the same five elapsed members.

UNSTAMP_EVENTS = (('DryEnd', 'Dry End'),
                  ('FirstCrackStart', 'First Crack Start'),
                  ('FirstCrackEnd', 'First Crack End'),
                  ('SecondCrackStart', 'Second Crack Start'),
                  ('SecondCrackEnd', 'Second Crack End'))

# HUNT-471 (polish round 67): the custom event slots join
# the unstamp set, and Drop itself can be taken back
# while State is Dropped. A custom stamp was permanent
# for the life of the roast (stamp_custom is idempotent,
# HUNT-313 and HUNT-314), so a fat-fingered custom rode
# into the saved document with no correction path short
# of Reset. Drop was worse: it is the highest
# consequence tap in the app, tapped one-handed while
# dumping beans, and it was the only irreversible one in
# the live path. Artisan's main event buttons undo DROP
# too. The Undo button's enable expression in
# ControlDock carries the same members: the five phase
# elapsed members, the four custom elapsed members, and
# Dropped with a Drop stamp.
UNSTAMP_CUSTOM_STEMS = tuple(
    'CustomEvent%d' % i for i in (1, 2, 3, 4))


def _unstamp_drop(self, vals):
    """Take back an accidental Drop while State is
    Dropped (HUNT-471): clear the Drop stamp to the -1
    sentinel, return to Roasting, close the between
    batch window Drop opened (its samples describe a
    cooling that did not happen; the staged BBP metrics
    from the previous window are this batch's own and
    survive, the _bbp_start_window distinction), and
    rewind the simulator program when the Simulated
    source's cooling seek already raced it forward.
    The correction is an append-only 'Unstamp Drop'
    press row, never a deletion. Alarm and playback
    fired keys keep their per-roast latch (the round 64
    dismissal): a Drop-guarded alarm disarms with the
    stamp gone and its Message does not refire at the
    real drop. Samples were not appended while Dropped
    (on_bean_temp appends in Roasting and Cooling), so
    a slow undo leaves a gap in the curve; an immediate
    one, the fat-finger case, loses a second or two."""
    now = system.date.now()
    cur = read_members(['BeanTempF', 'StartTime',
                        'RateOfRiseF', 'DropTempF'])
    elapsed = elapsed_sec(cur['StartTime'], now)
    # HUNT-476 (polish round 68): while the simulator
    # cooling seek is fast forwarding, BeanTempF is a
    # seek artifact, not a reading; the Unstamp Drop
    # press row read 205.9 F one second after a 391.1 F
    # drop. The last real reading is the drop temp, so
    # the log and press row carry that while seeking.
    press_temp = _seek_corrected_temp(cur['BeanTempF'],
                                      cur['DropTempF'])
    write_members([('DropTime', None), ('DropTempF', 0.0),
                   ('DropElapsedSec', -1),
                   ('State', 'Roasting'),
                   ('Mode', 'Roast')])
    append_log('event', 'Unstamp Drop', press_temp,
               elapsed, now)
    # HUNT-483: taking Drop back continues the roast.
    set_abort_armed(False)
    record_press('Unstamp Drop', press_temp)
    _bbp_close_window()
    sim_rewind_roast(elapsed)
    # HUNT-477 (polish round 68): drop() dismisses the
    # prompt strip (HUNT-399) with the suggestion
    # latches already consumed, so a Dry End or FC
    # Start suggestion that was showing at the
    # accidental Drop never re-presented after the
    # undo, even with the event unstamped and the temp
    # still past target. HUNT-487 (polish round 69):
    # clearing BOTH latches also resurrected a
    # suggestion Eric had dismissed on purpose before
    # the Drop, breaking dismiss_prompt's rule that a
    # dismissed suggestion stays latched for the roast.
    # drop() now captures which suggestion was showing
    # into SuggestionAtDropKind before dismissing the
    # strip; only that latch re-arms here. The
    # suggestion guards already require the event
    # unstamped, so a re-armed latch can only
    # re-present a crossing that is still owed.
    _at_drop = _suggestion_at_drop()
    _set_suggestion_at_drop('')
    if _at_drop == 'DryEnd':
        write_members([('_DrySuggested', False)])
    elif _at_drop == 'FCStart':
        write_members([('_FcSuggested', False)])
    # HUNT-478 (polish round 68): drop() finalizes the
    # turning point from the tracked minimum
    # (HUNT-366); an early accidental Drop on a falling
    # curve published that falling sample as the TP,
    # and the undo kept it while the curve fell on to
    # the true minimum, so AUC read from the wrong
    # point and a quick re-drop saved a turning point
    # the series contradicts. With FC Start unstamped
    # the TP is still live tracking's to decide:
    # re-arm it exactly as an FC Start unstamp does.
    # With FC Start stamped the finalized TP stands.
    if (vals['FirstCrackStartElapsedSec'] or -1) < 0:
        _rearm_turning_point()
    update_live_auc(cur['RateOfRiseF'])
    build_marks()
    build_overlays()
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    show_toast(self,
               'Drop taken back. The roast is running '
               'again; stamp Drop at the right moment.',
               'info')
    return True


def _undo_saved_refusal(self, vals, action):
    """True when an undo must refuse because the log
    holds this number (HUNT-522, polish round 76).
    The number-only workspace_batch_saved check
    refused Undo Finish, Undo Cool and Undo Drop for
    the identity matched early saved roast itself,
    even though the re-save update (HUNT-515) makes
    reopening it safe: series capture resumes and the
    next Save updates the same batch. A foreign batch
    holding the number keeps the HUNT-473 refusal,
    and an unknown answer refuses too, the fail
    toward protecting shape."""
    identity = workspace_saved_identity(
        vals['BatchNumber'])
    if identity in ('identity', 'missing'):
        return False
    if identity == 'foreign':
        show_toast(
            self,
            'Batch %s is already saved, so its %s '
            'cannot be taken back.'
            % (vals['BatchNumber'], action), 'warning')
    else:
        show_toast(
            self,
            'The database did not answer, so the %s '
            'was not taken back rather than risk '
            'reopening a saved roast.' % action,
            'warning')
    return True


def _undo_cool(self, vals):
    """Take back Cool while State is Cooling (HUNT-494,
    polish round 71): return to Dropped with the Drop
    stamp untouched, so the existing Undo Drop works
    from there. Cool is the lead action in Dropped and
    the tap the thumb is already moving toward after
    Drop, so an accidental Drop followed by the habitual
    Cool tap closed the Undo Drop window one tap later
    than it needed to, with the roast stuck in Cooling
    and only Finish ahead. Round 67 scoped Undo Drop to
    Dropped only and recorded Undo Cool as skipped; that
    was scope discipline for that round, and this round
    deliberately supersedes it. The two step shape is
    the point: a stray Undo Cool tap is harmless (Cool
    restores Cooling, the Drop stamp never moved),
    where a direct Undo Drop from Cooling minutes into
    a real cooling would move the stamp on re-drop and
    corrupt total time and DTR. The correction is an
    append-only 'Undo Cool' press row, never a deletion.
    The between batch window is untouched: it opened at
    Drop and capture accepts Dropped and Cooling alike,
    so its samples and DropMs stay truthful across the
    state move, and Undo Drop still closes it. A saved
    roast's Cool stands, the HUNT-473 fail toward
    protecting shape: Save is live in Cooling, and
    reopening a saved roast's state only invites the
    Undo Drop refusal next."""
    drop = vals['DropElapsedSec']
    if drop is None or drop < 0:
        show_toast(self, 'Nothing to unstamp.', 'info')
        return False
    if _undo_saved_refusal(self, vals, 'Cool'):
        return False
    now = system.date.now()
    cur = read_members(['BeanTempF', 'StartTime',
                        'DropTempF'])
    elapsed = elapsed_sec(cur['StartTime'], now)
    # HUNT-495: seek corrected log temp, as in _stamp;
    # the press row correction in record_press reads
    # the same Drop temp.
    temp = _seek_corrected_temp(cur['BeanTempF'],
                                cur['DropTempF'])
    write_members([('State', 'Dropped')])
    append_log('state', 'Undo Cool', temp, elapsed, now)
    record_press('Undo Cool')
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    show_toast(self,
               'Cool taken back. The roast is Dropped '
               'again; press Cool to resume cooling, or '
               'Undo Stamp to take back the Drop.',
               'info')
    return True


def _undo_finish(self, vals):
    """Take back Finish while State is Complete
    (HUNT-509, polish round 73), mirroring _undo_cool:
    restore the state finish() recorded in
    FinishFromState (Dropped or Cooling) with the Drop
    stamp untouched, so Undo Cool and Undo Drop work
    from there and series capture resumes in Cooling.
    The correction is an append-only 'Undo Finish'
    press row plus a log row, never a deletion. The
    between batch window is untouched, as in Undo
    Cool. A saved roast's Finish stands, the HUNT-473
    fail toward protecting shape, and an empty prior
    state staging refuses truthfully rather than
    guessing Dropped or Cooling."""
    drop = vals['DropElapsedSec']
    if drop is None or drop < 0:
        show_toast(self, 'Nothing to unstamp.', 'info')
        return False
    if _undo_saved_refusal(self, vals, 'Finish'):
        return False
    prior = _finish_from_state()
    if prior not in ('Dropped', 'Cooling'):
        show_toast(
            self,
            'Finish cannot be taken back: the state '
            'before Finish was not recorded for this '
            'roast.', 'warning')
        return False
    now = system.date.now()
    cur = read_members(['BeanTempF', 'StartTime',
                        'DropTempF'])
    elapsed = elapsed_sec(cur['StartTime'], now)
    # HUNT-495: seek corrected log temp, as in _stamp;
    # the press row correction in record_press reads
    # the same Drop temp.
    temp = _seek_corrected_temp(cur['BeanTempF'],
                                cur['DropTempF'])
    write_members([('State', prior)])
    _set_finish_from_state('')
    # HUNT-513 (polish round 74): leaving Complete
    # spends the HUNT-472 discard arm. The arm survived
    # Undo Finish and a re-Finish, so Discard Unsaved
    # stayed enabled and discarded the roast with no
    # fresh refused starter, the one sequence the
    # distinct button exists to prevent; a starter
    # refused after the re-Finish re-arms it.
    set_discard_unsaved_armed(False)
    append_log('state', 'Undo Finish', temp, elapsed, now)
    record_press('Undo Finish')
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    if prior == 'Cooling':
        show_toast(
            self,
            'Finish taken back. The roast is Cooling '
            'again; press Finish when the beans are '
            'done, or Undo Stamp to take back the Cool.',
            'info')
    else:
        show_toast(
            self,
            'Finish taken back. The roast is Dropped '
            'again; press Cool or Finish, or Undo Stamp '
            'to take back the Drop.', 'info')
    return True


def unstamp_last_event(self):
    """ControlDock Undo Stamp button: clear the most
    recently stamped event so it can be re-stamped.
    While Roasting that is the latest of the manual
    phase events (Dry End, FC Start, FC End, SC Start,
    SC End) and the four custom events (HUNT-471);
    while Dropped it is the Drop itself, returning the
    workspace to Roasting; while Cooling it is the Cool
    itself, returning to Dropped (HUNT-494, the button
    reads Undo Cool there); while Complete it is the
    Finish itself, returning to the recorded prior
    state (HUNT-509, the button reads Undo Finish
    there). With
    nothing stamped the press is a plain no-op. The
    event's suggestion latch is cleared with it, so a
    fresh crossing can suggest the event again, and an
    FC Start unstamp re-arms turning point tracking
    (_rearm_turning_point). Marks, phase label, dock
    and stats line refresh through the same publishers
    the stamp path uses. Returns True when a stamp was
    cleared."""
    # HUNT-491: Undo Stamp is an enumerated disarm
    # control; a press with nothing stamped used to
    # leave a pending Abort armed. Disarm at entry,
    # before any guard can return.
    set_abort_armed(False)
    members = ['State', 'DropElapsedSec', 'BatchNumber'] + [
        stem + suffix
        for stem, _label in UNSTAMP_EVENTS
        for suffix in ('ElapsedSec', 'Time')] + [
        stem + suffix
        for stem in UNSTAMP_CUSTOM_STEMS
        for suffix in ('ElapsedSec', 'Time', 'Name')]
    vals = read_members(members)
    if vals['State'] == 'Dropped':
        drop = vals['DropElapsedSec']
        if drop is not None and drop >= 0:
            # HUNT-473 (polish round 68): Save Batch is
            # live while Dropped (it enables on the Drop
            # stamp), and Undo Drop never checked the
            # log. Save then Undo returned the workspace
            # to Roasting under a number the log already
            # carries, so the continued roast's save was
            # refused as a duplicate and the roast was
            # lost except press rows appended to the
            # saved batch. A saved roast's Drop stands;
            # an unknown answer refuses too, the same
            # fail toward protecting the roast as the
            # HUNT-472 guard.
            if _undo_saved_refusal(self, vals, 'Drop'):
                return False
            return _unstamp_drop(self, vals)
        show_toast(self, 'Nothing to unstamp.', 'info')
        return False
    if vals['State'] == 'Cooling':
        return _undo_cool(self, vals)
    if vals['State'] == 'Complete':
        return _undo_finish(self, vals)
    if vals['State'] != 'Roasting':
        show_toast(self,
                   'Nothing to unstamp: no roast is in '
                   'progress.', 'warning')
        return False
    stamped = []
    events = list(UNSTAMP_EVENTS)
    for i, stem in enumerate(UNSTAMP_CUSTOM_STEMS):
        name = vals[stem + 'Name']
        label = name.strip() if isinstance(
            name, basestring) and name.strip() else (
                'Custom event %d' % (i + 1))
        events.append((stem, label))
    for idx, (stem, label) in enumerate(events):
        e = vals[stem + 'ElapsedSec']
        if e is not None and e >= 0:
            t = vals[stem + 'Time']
            ms = -1
            if t is not None:
                try:
                    ms = long(t.getTime())
                except:
                    ms = -1
            stamped.append((int(e), ms, idx, stem, label))
    if not stamped:
        show_toast(self, 'Nothing to unstamp.', 'info')
        return False
    # Latest elapsed wins. HUNT-451 (polish round 64):
    # stamps are second-granular, so two stamps inside
    # one second tie on elapsed, and the old phase-order
    # tie break undid the EARLIER press in exactly the
    # out-of-order correction this feature exists for
    # (an FC Start fat-finger corrected by a Dry End
    # press a beat later in the same second: Undo
    # removed the FC Start, not the Dry End just
    # pressed). The stamp Time carries the true press
    # order at millisecond resolution, so an elapsed
    # tie goes to the later Time; phase order is only
    # the last resort when a Time is missing.
    stamped.sort()
    # HUNT-483: unstamping means the roast continues.
    set_abort_armed(False)
    _e, _ms, _idx, stem, label = stamped[-1]
    now = system.date.now()
    cur = read_members(['BeanTempF', 'StartTime',
                        'RateOfRiseF', 'DropTempF'])
    elapsed = elapsed_sec(cur['StartTime'], now)
    write_members([(stem + 'Time', None), (stem + 'TempF', 0.0),
                   (stem + 'ElapsedSec', -1)])
    # HUNT-562 (polish round 78): unstamping a reserved
    # custom pressed 'Unstamp Drop' or 'Unstamp First
    # Crack Start', byte-identical to the standard
    # Undo rows, while its stamp was namespaced
    # (HUNT-546). The unstamp press and log row carry
    # the same namespace.
    _press_label = label
    if stem in UNSTAMP_CUSTOM_STEMS \
            and reserved_custom_name(label):
        _press_label = 'Custom: ' + label
    # HUNT-495: the log temp is seek corrected like the
    # press row record_press already corrects.
    append_log('event', 'Unstamp ' + _press_label,
               _seek_corrected_temp(cur['BeanTempF'],
                                    cur['DropTempF']),
               elapsed, now)
    record_press('Unstamp ' + _press_label)
    if stem == 'DryEnd':
        write_members([('_DrySuggested', False)])
    elif stem == 'FirstCrackStart':
        write_members([('_FcSuggested', False)])
        _rearm_turning_point()
    # HUNT-450 (polish round 64): the unstamp publisher
    # set was missing update_live_auc, so the AUC
    # readouts kept integrating from the removed stamp
    # until the next BeanTempF change, which a steady
    # or stalled feed may not produce for a long
    # stretch. Republish with the rest, after the TP
    # re-arm so an FC Start unstamp's AUC reads the
    # re-derived turning point.
    update_live_auc(cur['RateOfRiseF'])
    build_marks()
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    show_toast(self,
               'Removed the %s stamp. Stamp it again at '
               'the right moment.' % label, 'info')
    return True

def _rearm_turning_point():
    """Rebuild the turning point state from the stored
    curve samples after an FC Start unstamp. TP tracking
    (_live_analytics) only runs while FC Start is
    unstamped, so the samples taken while it was stamped
    never reached the scratch minimum; the offline read
    (the minimum between charge and first crack, latest
    tied sample, the HUNT-89 shape) is recomputed over
    the samples on hand instead. The published TP is
    re-derived from that minimum: confirmed when the
    latest sample has risen TP_RISE_F above it, cleared
    back to the -1 sentinel otherwise. The next temp
    change resumes live tracking from this scratch."""
    pts = curve_points()
    if not pts:
        # HUNT-452 (polish round 64): no samples to
        # rebuild from is not the same as no turning
        # point. In SeriesCaptureMode 'Group' the
        # dataset append is skipped by design while TP
        # tracking still runs off the temp change path,
        # so a confirmed TP can sit over an empty
        # curve_points() for a whole roast, and the old
        # branch zeroed it and the live scratch minimum
        # with it, which also deadened the FC suggestion
        # (its guard needs a TP). The scratch minimum is
        # maintained independently of the dataset, so
        # re-derive the published TP from it exactly as
        # the sample path below does, and leave the
        # scratch itself untouched.
        vals = read_members(['_TpMinTempF',
                             '_TpMinElapsedSec', 'BeanTempF'])
        min_t = vals['_TpMinTempF']
        min_e = vals['_TpMinElapsedSec']
        if min_e is None or int(min_e) < 0 or not min_t:
            write_members([('TurningPointElapsedSec', -1),
                           ('TurningPointTempF', 0.0)])
            return
        if float(vals['BeanTempF'] or 0.0) >= float(min_t) \
                + TP_RISE_F:
            write_members([('TurningPointElapsedSec',
                            int(min_e)),
                           ('TurningPointTempF', float(min_t))])
        else:
            write_members([('TurningPointElapsedSec', -1),
                           ('TurningPointTempF', 0.0)])
        return
    min_t = None
    min_e = -1
    for p in pts:
        bt = float(p['bt'])
        if min_t is None or bt <= min_t:
            min_t, min_e = bt, int(p['t'])
    pairs = [('_TpMinTempF', float(min_t)),
             ('_TpMinElapsedSec', int(min_e))]
    if float(pts[-1]['bt']) >= min_t + TP_RISE_F:
        pairs += [('TurningPointElapsedSec', int(min_e)),
                  ('TurningPointTempF', float(min_t))]
    else:
        pairs += [('TurningPointElapsedSec', -1),
                  ('TurningPointTempF', 0.0)]
    write_members(pairs)


# HUNT-546 (polish round 77): press action names the
# segmentation and routing read as standard controls.
# A custom slot named Charge, Abort, Reset or Drop
# recorded its press under that exact action, so the
# press log segmentation opened or closed attempts on
# a custom stamp and a label routed dock press could
# fire the standard control. Display names stay free;
# a reserved name's press action is namespaced, and a
# backup carrying one is refused (validate_backup_
# settings) while the app's own backup omits it
# (_sanitize_backup_value), so its own file restores.
RESERVED_CUSTOM_NAMES = (
    'charge', 'abort', 'reset', 'drop', 'cool', 'finish',
    'dry end', 'fc start', 'fc end', 'sc start',
    'sc end', 'first crack start', 'first crack end',
    'second crack start', 'second crack end',
    'save batch', 'update batch', 'undo finish',
    'undo cool', 'unstamp drop', 'discard unsaved',
    'new roast', 'roast again',
    # HUNT-570 (polish round 79): the painted dock and
    # control labels themselves. Every other
    # DOCK_LABEL_KEYS label lowercases into the set
    # above; 'Reset / New Roast' did not, and the
    # ControlDock Abort pair was missing entirely, so
    # a custom carrying one of those labels pressed
    # the un-namespaced action.
    'reset / new roast', 'abort roast',
    'confirm abort')


def reserved_custom_name(name):
    """True when a custom slot name collides with a
    standard press action (HUNT-546), trimmed and case
    folded, including the stepper and unstamp shapes."""
    if not isinstance(name, basestring):
        return False
    key = name.strip().lower()
    if key in RESERVED_CUSTOM_NAMES:
        return True
    # HUNT-562 (polish round 78): a slot literally
    # named 'Custom: Charge' pressed the exact action
    # a reserved Charge custom presses. The prefix
    # itself is reserved, so that slot presses
    # 'Custom: Custom: Charge' and the two never meet.
    if key.startswith('custom:'):
        return True
    if key.startswith('unstamp ') or key.startswith('undo '):
        return True
    for stem in ('fan ', 'heat '):
        if key.startswith(stem):
            rest = key[len(stem):].strip()
            if rest[:1] in ('+', '-') \
                    and rest[1:].isdigit():
                return True
    return False


def stamp_custom(index):
    """Record one of the four customizable events. A custom
    whose CustomEventNEnabled member is off cannot be stamped
    at all (polish round 1 item 7): the guard lives here in
    the library, not only in the view, so no caller can
    bypass it. A missing Enabled member (an older tag tree)
    reads as enabled. A slot with a blank name cannot be
    stamped either (polish round 6): an unnamed slot has no
    button, so no caller should reach it, and stamping it
    would record an event with no label. Returns True when
    the stamp landed."""
    name_member = 'CustomEvent%dName' % index
    enabled_member = 'CustomEvent%dEnabled' % index
    vals = read_members(['BeanTempF', 'StartTime', name_member,
                         enabled_member, 'DropTempF'])
    enabled = vals[enabled_member]
    if enabled is not None and not enabled:
        return False
    # Polish round 6: a slot with no name is hidden, so it
    # cannot be stamped either. A name that is blank (or
    # only whitespace) means Eric has not given this slot
    # a name yet; stamping it would record an event with
    # no label and a press row with no key.
    name = vals[name_member]
    if name is None or not str(name).strip():
        return False
    # HUNT-313 and HUNT-314 (polish round 48): the same
    # state and idempotence guards as _stamp. A custom
    # stamped at Idle wrote its tags with elapsed -1, and
    # a repeat stamp moved the first one; a custom is a
    # roast event, so it stamps only while Roasting and
    # only once.
    state_vals = read_members(
        ['State', 'CustomEvent%dElapsedSec' % index])
    if state_vals['State'] != 'Roasting':
        return False
    # HUNT-490 (polish round 70): the custom button stays
    # on the dock after stamping, and a repeat press used
    # to return at the already-stamped guard below with
    # a pending Abort still armed, unlike re-stamp and
    # the stepper at its limit, which both disarm.
    # Pressing a roast control while Roasting means the
    # roast continues, stamped or not.
    set_abort_armed(False)
    already = state_vals['CustomEvent%dElapsedSec' % index]
    if already is not None and already >= 0:
        return False
    now = system.date.now()
    elapsed = elapsed_sec(vals['StartTime'], now)
    if elapsed < 0:
        return False
    stem = 'CustomEvent%d' % index
    # HUNT-483: stamping means the roast continues.
    set_abort_armed(False)
    # HUNT-495: seek corrected event temp, as in _stamp.
    temp = _seek_corrected_temp(vals['BeanTempF'],
                                vals['DropTempF'])
    write_members([(stem + 'Time', now), (stem + 'TempF', temp),
                   (stem + 'ElapsedSec', elapsed)])
    append_log('event', vals[name_member], temp, elapsed, now)
    # HUNT-546: a reserved display name keeps its label
    # everywhere except the press action, which is
    # namespaced so segmentation never reads a custom
    # stamp as a standard control.
    record_press(('Custom: ' + name.strip())
                 if reserved_custom_name(name)
                 else vals[name_member])
    build_marks()
    update_dock_actions()
    return True


def custom_name_submit(self, slot, value):
    """SettingsCustoms name edit (HUNT-604, polish
    round 82): the fields were direct bidirectional
    tag bindings, so a reserved name (Drop, Charge)
    landed on the tag and a stale dock click routed
    by its painted label to the standard control.
    The binding is read only now and edits land
    here: a reserved name refuses by toast and the
    field reverts; any other name writes and the
    dock rebuilds. Returns True when it stands."""
    text = value if isinstance(value, basestring) else ''
    if reserved_custom_name(text):
        msg = ('"%s" is a standard roast control '
               'name. Pick a different custom name; '
               'nothing changed.' % text.strip())
        try:
            self.view.custom.customNote = msg
        except:
            pass
        show_toast(self, msg, 'warning')
        return False
    write_members([('CustomEvent%dName' % int(slot),
                    text)])
    try:
        self.view.custom.customNote = ''
    except:
        pass
    update_dock_actions()
    return True


def dock_actions():
    """The phase aware dock contract (polish round 1 item 7):
    an ordered list of action descriptors computed from State
    and the stamped events, which the dock view renders in
    the next chunk. Each descriptor carries:
      key:   the action key record_press and the stamp
             functions use ('Charge', 'Dry End',
             'First Crack Start', ..., or a custom's name),
      label: the button text (customs use CustomEventNName;
             a slot whose name is blank is left out entirely,
             polish round 6),
      kind:  'primary', 'secondary', 'custom' or 'utility',
      lead:  True for the one action the phase leads with,
      customIndex: the custom slot (1 to 4) on customs, 0 on
      every other action. It is carried on ALL descriptors on
      purpose: a flex repeater reuses instance views when the
      set changes, and a param missing from the new instance
      keeps its previous value in the reused view, so a Drop
      instance recycled from a custom slot would otherwise
      inherit that slot's customIndex.
    Every key routes through the same library handler the
    current buttons call (charge, stamp_event with the same
    stem and label pairs, drop, cool, finish, reset_batch,
    stamp_custom), so press capture is unchanged: one
    batch_events row per press. Fan and Heat steppers are
    NOT part of the list; the dock keeps them as fixed
    elements.

    HUNT-264 (polish round 39): while Roasting, the phase
    actions always occupy exactly two slots. The repeater
    sizes instances by grow distribution over the whole
    set, so when the set grew from two items to three
    every persistent custom button after it shifted and
    shrank (a named custom moved 34px and lost 34px at
    360px). With two phase slots in every Roasting state
    the set's shape is constant through the whole roast,
    so a custom button's box never changes. The spacer's
    key and label are empty, which the press routing
    ignores, and the DockButton view renders it with the
    roast-reserve class (visibility hidden), the
    HUNT-245 pattern.

    HUNT-493 (polish round 71): Drop is offered before
    FC Start, in the second slot the spacer held before
    Dry End and before FC Start. The dock repeater is
    the only Drop surface, so a salvage drop (smoke,
    chaff trouble, a dead probe), a very light roast, or
    a drop after a missed FC Start tap was unreachable
    without fake Dry End and FC Start stamps first,
    corrupting phases and DTR in the saved document, or
    Abort and a lost batch. The gate made sense as
    accidental tap protection while Drop was
    irreversible; Undo Drop (HUNT-471) removed that
    cost. The backend already tolerates it: drop gates
    only on State, the phase splits and stats line read
    a missing FC Start as absent with DTR '--'
    (HUNT-367), and the document stores unstamped
    events as absent. The spacer stays only after SC
    End, where Drop is the lead. Slot geometry is
    unchanged: Drop takes the spacer's exact box, so
    nothing moves during the roast."""
    members = ['State', 'DryEndElapsedSec',
               'FirstCrackStartElapsedSec',
               'FirstCrackEndElapsedSec',
               'SecondCrackStartElapsedSec',
               'SecondCrackEndElapsedSec']
    for i in (1, 2, 3, 4):
        members += ['CustomEvent%dName' % i,
                    'CustomEvent%dEnabled' % i]
    vals = read_members(members)

    def act(key, label, kind, lead=False):
        return {'key': key, 'label': label, 'kind': kind,
                'lead': bool(lead), 'customIndex': 0}

    def spacer():
        # HUNT-264: the reserved second phase action slot
        # (see the docstring). Carries every param, like
        # every other descriptor, so a repeater instance
        # recycled into or out of this slot never inherits
        # a stale value.
        return {'key': '', 'label': '', 'kind': 'spacer',
                'lead': False, 'customIndex': 0}

    def customs():
        out = []
        for i in (1, 2, 3, 4):
            enabled = vals['CustomEvent%dEnabled' % i]
            if enabled is not None and not enabled:
                continue
            # Polish round 6: a slot with no name is hidden.
            # Eric names his own customs in Settings; since
            # polish round 43 (HUNT-287) the shipped defaults
            # name NO slot (the round 1 slot 1 default was a
            # feature the SR800 does not have, and Eric
            # rejected it on sight), so the dock shows no
            # custom button at all until he names one, and a
            # slot he clears in Settings drops off the
            # controls until he names it again.
            name = vals['CustomEvent%dName' % i]
            if name is None or not str(name).strip():
                continue
            # HUNT-604: a legacy reserved name paints
            # with its Custom prefix, so the label
            # fallback can never read it as the
            # standard control.
            _label = ('Custom: ' + name) if \
                reserved_custom_name(name) else name
            d = act(name, _label, 'custom')
            d['customIndex'] = i
            out.append(d)
        return out

    def stamped(member):
        v = vals[member]
        return v is not None and v >= 0

    state = vals['State']
    if state == 'Complete':
        # Charge stays on offer at Complete (polish phase 2
        # amendment): charging the next batch is what
        # finalizes an open between batch window into staged
        # metrics, while Reset discards it. With Reset as the
        # only action the between batch protocol could never
        # complete in the real button flow (found by the
        # tier 3c suite, whose roast 2 charges from Complete).
        return [act('Charge', 'Charge', 'primary', True),
                act('Reset', 'Reset / New Roast', 'utility')]
    if state == 'Dropped':
        return [act('Cool', 'Cool', 'primary', True),
                act('Finish', 'Finish', 'secondary')]
    if state == 'Cooling':
        return [act('Finish', 'Finish', 'primary', True)]
    if state != 'Roasting':
        return [act('Charge', 'Charge', 'primary', True)]
    if not stamped('DryEndElapsedSec'):
        return [act('Dry End', 'Dry End', 'primary', True),
                act('Drop', 'Drop', 'secondary')] + customs()
    if not stamped('FirstCrackStartElapsedSec'):
        return [act('First Crack Start', 'FC Start', 'primary',
                    True),
                act('Drop', 'Drop', 'secondary')] + customs()
    if not stamped('FirstCrackEndElapsedSec'):
        return [act('First Crack End', 'FC End', 'primary', True),
                act('Drop', 'Drop', 'secondary')] + customs()
    if not stamped('SecondCrackStartElapsedSec'):
        return [act('Second Crack Start', 'SC Start', 'primary',
                    True),
                act('Drop', 'Drop', 'secondary')] + customs()
    if not stamped('SecondCrackEndElapsedSec'):
        return [act('Second Crack End', 'SC End', 'primary',
                    True),
                act('Drop', 'Drop', 'secondary')] + customs()
    return [act('Drop', 'Drop', 'primary', True),
            spacer()] + customs()


def update_dock_actions():
    """Publish the current dock set to the DockActionsJson
    member (polish phase 2 item 1), following the PhaseLabel
    publish pattern: the dock views bind the JSON instead of
    calling scripts per render. Recomputed at the same points
    PhaseLabel is recomputed (the temp change path, event
    stamps, charge, drop, cool, finish, reset), and from the
    dock views' own startup so a customs rename or enable
    change made in Settings (a direct tag write, no library
    call) is picked up when the roast views load."""
    try:
        _publish('DockActionsJson',
                 system.util.jsonEncode(dock_actions()))
    except:
        # HUNT-588 (polish round 81): bare except, the
        # HUNT-36 rule; a tag write fault is a Java
        # throwable and dock publishing is best effort.
        pass


# Key to library handler routing for the dock views. Every
# entry is the same handler the pre phase 2 fixed buttons
# called, so press capture is unchanged: one batch_events
# row per press.
DOCK_EVENT_STEMS = {
    'Dry End': ('DryEnd', 'Dry End'),
    'First Crack Start': ('FirstCrackStart', 'First Crack Start'),
    'First Crack End': ('FirstCrackEnd', 'First Crack End'),
    'Second Crack Start': ('SecondCrackStart',
                           'Second Crack Start'),
    'Second Crack End': ('SecondCrackEnd', 'Second Crack End'),
}


def _dock_route_key(key):
    """Route one standard dock key to its handler. Returns True
    when the key routed, False for an empty or unknown key."""
    if key == 'Charge':
        charge()
    elif key in DOCK_EVENT_STEMS:
        stem, label = DOCK_EVENT_STEMS[key]
        stamp_event(stem, label)
    elif key == 'Drop':
        drop()
    elif key == 'Cool':
        cool()
    elif key == 'Finish':
        finish()
    elif key == 'Reset':
        reset_batch()
    else:
        return False
    return True


# Button label to descriptor key, for the dock_press fallback
# below: the label is the text painted on the button.
DOCK_LABEL_KEYS = {
    'Charge': 'Charge',
    'Dry End': 'Dry End',
    'FC Start': 'First Crack Start',
    'FC End': 'First Crack End',
    'SC Start': 'Second Crack Start',
    'SC End': 'Second Crack End',
    'Drop': 'Drop',
    'Cool': 'Cool',
    'Finish': 'Finish',
    'Reset / New Roast': 'Reset'}


def _dock_press_by_label(params):
    """Fallback routing for a dock click whose descriptor key
    did not route (polish round 3, HUNT-22). The rapid press
    audit caught a press reaching the session during the Drop
    cooling seek's render load with its key param not yet
    applied; the old dispatch then fell through and the press
    vanished without a trace. The painted label is what the
    user saw and tapped, so route by it: standard labels map
    through DOCK_LABEL_KEYS, and a custom's label is its name,
    matched back to its slot. Anything else is ignored, exactly
    as an unknown key was before."""
    label = str(params.get('label') or '')
    if not label:
        return
    key = DOCK_LABEL_KEYS.get(label)
    if key is not None:
        _dock_route_key(key)
        return
    members = ['CustomEvent%dName' % i for i in (1, 2, 3, 4)]
    vals = read_members(members)
    for i in (1, 2, 3, 4):
        _name = vals['CustomEvent%dName' % i]
        if _name == label or (
                _name and reserved_custom_name(_name)
                and 'Custom: ' + _name == label):
            stamp_custom(i)
            return


def dock_press(self):
    """One thin dispatch for every dock button (Views/DockButton
    carries the descriptor as view params). Customs route by
    customIndex; standard keys route by key. A click whose key
    did not route falls back to routing by its painted label
    (polish round 3, HUNT-22)."""
    params = self.view.params
    try:
        idx = int(params.get('customIndex') or 0)
    except Exception:
        idx = 0
    # Customs route by slot, but only when the descriptor kind
    # says custom: standard keys always win, so a recycled
    # repeater instance carrying a stale customIndex can never
    # stamp the wrong event.
    if params.get('kind') == 'custom' and idx:
        stamp_custom(idx)
        return
    key = str(params.get('key') or '')
    # HUNT-472 (polish round 67): dock Charge and Reset
    # at Complete are the two taps that wipe a finished
    # roast, and the between-batch flow leads with
    # Charge, so an unsaved roast was one habitual tap
    # from gone. The guard resolves the intended key
    # through the label fallback too, so a click whose
    # key param had not applied is guarded the same way
    # it would have routed. Saved workspaces pass
    # untouched; the refusal arms the Summary card's
    # Discard Unsaved button.
    intended = key if key in ('Charge', 'Reset') else \
        DOCK_LABEL_KEYS.get(str(params.get('label') or ''))
    # HUNT-475 (polish round 68): dock Reset was the one
    # dock handler with no live state guard. Charge,
    # Drop, the stamps, Cool and Finish all refuse
    # outside their states (HUNT-27, HUNT-315), and
    # every sibling starter refuses a live roast, but a
    # stale or re-delivered Reset click (the platform
    # re-delivers clicks late, the documented reason
    # for those guards) arriving while Roasting,
    # Dropped or Cooling wiped the roast silently. The
    # guard lives here, at the dock routing layer, not
    # in reset_batch: the library callers (New Roast,
    # Roast Again, schedule, Discard Unsaved) run their
    # own guards first and reset legitimately.
    if intended == 'Reset' and read_members(
            ['State'])['State'] in (
            'Roasting', 'Dropped', 'Cooling'):
        # HUNT-491: the refused Reset press still
        # disarms a pending Abort, like every other
        # enumerated control press.
        set_abort_armed(False)
        note = ('Reset was stopped: a roast is in '
                'progress. Finish it, or save it, '
                'before starting over.')
        # HUNT-539: after Undo Drop of an early saved
        # roast the saved copy and its stock deduction
        # stand whatever happens to the workspace; say
        # so instead of implying Reset could undo them.
        _num = read_members(['BatchNumber'])['BatchNumber']
        if workspace_saved_identity(_num) == 'identity':
            note += _saved_copy_note(_num)
        show_toast(self, note, 'warning')
        return
    if intended in ('Charge', 'Reset') \
            and guard_unsaved_finished(
                self, 'Charge' if intended == 'Charge'
                else 'Reset'):
        return
    # HUNT-423 (polish round 59): a Charge routed here is
    # the one moment a low stock warning can still change
    # what Eric does (he is standing at the scale). Watch
    # for the state actually becoming Roasting, which only
    # charge() does, so the key route and the label
    # fallback are covered the same way, and a no-op press
    # never warns.
    was_state = read_members(['State'])['State']
    if not _dock_route_key(key):
        _dock_press_by_label(params)
    if was_state != 'Roasting' \
            and read_members(['State'])['State'] == 'Roasting':
        try:
            # Deferred import: batches imports core at
            # module level, so core cannot import it back
            # at the top; by the time any dock press runs,
            # both modules are loaded (the DockButton
            # handler imports batches before calling
            # this), and this only fetches it.
            import roastery.batches as _batches
            warn = _batches.stock_charge_warning()
            if warn:
                show_toast(self, warn, 'warning')
        except:
            # A stock warning must never break a charge.
            pass


# ---------------------------------------------------------------- theme
# Polish phase 2 item 7. The ThemeMode memory tag lives in
# [default]Roastery/AppSettings (setup_roastery_v4_tags.py).
# Light and Dark set the built in session themes directly.
# System sets the session theme to 'roastsystem', a gateway
# theme resource that layers the built in dark variables and
# palette over the built in light theme under a
# prefers-color-scheme: dark media query, so the BROWSER
# resolves the device preference (and restyles live when the
# OS theme changes mid session). Stock Perspective has no
# session property for the browser color scheme and
# system.perspective.runJavaScriptAsync is an Embr Periscope
# module function that is not installed on this gateway, so
# the theme resource is the route that works; see the docs
# section for the full investigation.

THEME_MODE_TAG = '[default]Roastery/AppSettings/ThemeMode'
SYSTEM_THEME = 'roastsystem'
THEME_MODES = ('System', 'Light', 'Dark')


def theme_mode():
    try:
        v = system.tag.readBlocking([THEME_MODE_TAG])[0].value
    except:
        # HUNT-431 (polish round 61): bare except; a tag
        # read fault surfaces as a Java throwable
        # (HUNT-36) and the designed fallback is the
        # System default below.
        v = None
    return v if v in THEME_MODES else 'System'


def apply_theme(self):
    """Set this session's theme from the ThemeMode tag."""
    mode = theme_mode()
    target = {'Light': 'light', 'Dark': 'dark'}.get(mode,
                                                    SYSTEM_THEME)
    try:
        if str(self.session.props.theme) != target:
            self.session.props.theme = target
    except Exception:
        pass
    return target


def set_theme_mode(self, mode):
    """App Settings mode buttons: write the tag (the choice is
    remembered across sessions) and apply to this session at
    once."""
    if mode not in THEME_MODES:
        return
    system.tag.writeBlocking([THEME_MODE_TAG], [mode])
    apply_theme(self)


def on_theme_mode_change(self):
    """HudBar watcher (round 5, HUNT-38): the HudBar view
    carries a themeMode custom prop bound to the ThemeMode
    tag with this onChange script, and the HudBar top dock
    is mounted on every page, so a ThemeMode write from
    anywhere (another session's App Settings buttons, a
    direct tag write) re-applies the theme in this already
    open session without a reload. apply_theme stays the
    single apply path; the brightness re-report refreshes
    the chart probe for the System case. Idempotent: the
    session's own button writes fire it too, after
    set_theme_mode already applied."""
    apply_theme(self)
    report_brightness(self)


def page_startup(self):
    """Every page view's startup: come up in the right theme."""
    apply_theme(self)
    init_chart_dark(self)
    report_brightness(self)


# ------------------------------------------------ app settings dock
# Polish round 3, HUNT-32 (Eric, 2026-11-19: "the popups
# need to be very smooth, instead of real popups this
# should use css to slide in from the side and slide
# out"). App Settings was the app's only real popup; it
# is now a right dock on every page, the BatchEdit
# slide over pattern: the platform animates the dock in
# and out, the gear toggles it, and the panel's own Close
# button slides it away. Every control inside the view is
# unchanged.

APP_SETTINGS_DOCK = 'appSettings'


def toggle_app_settings(self):
    """Gear buttons: slide the App Settings panel in or
    out."""
    system.perspective.toggleDock(APP_SETTINGS_DOCK)


def close_app_settings(self):
    """App Settings Close button: slide the panel out."""
    system.perspective.closeDock(APP_SETTINGS_DOCK)


# ------------------------------------------------ chart dark mode
# Polish round 3, HUNT-31 (Eric, 2026-11-18: in dark mode
# "the shading is dark and hard to see and the numbers in
# the axes are dark so you can't use it in dark"). Root
# cause, proven in the lab: the canvas chart's axis label
# and title colors default (empty string) to a dark gray
# that does NOT follow the session theme, in pinned Dark
# exactly as in System on a dark device, while the legend
# and grid lines do follow the theme. A CSS var() string
# in a chart text color is dropped by the component (the
# round 3 probe: labels stayed dark under the dark theme
# layer), so the colors are explicit literals switched by
# the session's effective brightness:
# - pinned Light or Dark: session.props.theme is exact;
# - System (the roastsystem theme): the browser resolves
#   prefers-color-scheme and the gateway cannot see it, so
#   a small script run at startup (the same Periscope
#   runJavaScriptAsync channel the toasts use) reads
#   matchMedia on the client and clicks one of two hidden
#   probe buttons in the shared HudBar dock; the buttons
#   set the session custom prop chartDark, and a media
#   change listener re-reports when the OS theme flips
#   mid session. Every chart axis color and the band
#   opacity bind to that prop through the script
#   transforms below (the app's established dynamic prop
#   pattern, null safe where a bare expression binding
#   died on the unset prop in the probe).
# If the script never runs (Periscope unavailable), pinned
# modes still work and System keeps today's rendering.

CHART_TEXT_ON_DARK = '#e2e8f0'
CHART_TEXT_ON_LIGHT = '#475569'
CHART_POINTER_BG_DARK = '#111827'
CHART_POINTER_BG_LIGHT = '#f8fafc'
# Event marker lines and labels (polish round 17): the
# amber that reads on the dark panel washes out at 11 px
# on the light panel (about 2.2 to 1 against the panel),
# so Light sessions use the darker amber (about 4.6 to 1).
MARK_COLOR_ON_DARK = '#f59e0b'
MARK_COLOR_ON_LIGHT = '#b45309'
# The probe buttons carry no text (a text label spills
# past the 1px button box and trips the phone layout's
# overflow checks); the script finds them by their style
# class in DOM order: index 0 is BrightDarkBtn, index 1
# is BrightLightBtn (HudBar child order).
BRIGHTNESS_JS = (
    "() => { const mq = window.matchMedia("
    "'(prefers-color-scheme: dark)'); const report = () => {"
    " const bs = document.querySelectorAll("
    "'.psc-roast-brightness-probe'); const btn = "
    "bs[mq.matches ? 0 : 1]; if (btn) btn.click(); }; "
    "report(); setTimeout(report, 600); "
    "setTimeout(report, 1800); if (mq.addEventListener) "
    "mq.addEventListener('change', report); }")


def init_chart_dark(self):
    """Default the session's chartDark prop to False so the
    chart color bindings have a value from the first paint;
    the brightness report overwrites it a moment later in
    System mode. Never raises."""
    try:
        if self.session.custom.chartDark is None:
            self.session.custom.chartDark = False
    except Exception:
        pass


def set_chart_dark(self, dark):
    """HudBar probe buttons: record this session's resolved
    brightness for the chart bindings."""
    try:
        self.session.custom.chartDark = bool(dark)
    except Exception:
        pass


def report_brightness(self):
    """Ask the client to report its color scheme (System
    mode) through the probe buttons. Harmless in pinned
    modes: the bindings key off the pinned theme first.
    Never raises."""
    try:
        qv = system.tag.readBlocking(
            [PERISCOPE_AVAILABLE_TAG])[0]
        if not qv.value:
            return
        system.perspective.runJavaScriptAsync(
            BRIGHTNESS_JS, {})
    except:
        # Polish round 6, HUNT-48: the brightness probe goes
        # through Periscope to a page that may be closing
        # (the themeMode onChange fires in every open
        # session on a ThemeMode write), and a Java
        # throwable is not a Python Exception in Jython
        # (round 4, HUNT-36), so except Exception does not
        # catch it and the onChange logs an error. Bare
        # except keeps the Never raises promise; the theme
        # itself was already applied by apply_theme, so a
        # missed re-probe costs nothing.
        pass


def chart_dark(self):
    """This session's effective chart brightness: True when
    the charts sit on a dark background."""
    try:
        theme = str(self.session.props.theme)
    except Exception:
        theme = ''
    if theme == 'dark':
        return True
    if theme == 'light':
        return False
    try:
        return bool(self.session.custom.chartDark)
    except Exception:
        return False


def chart_text_color(self, _value=None):
    """Binding transform: axis label and title color for
    the session's brightness (literal hex; chart props
    never take CSS var() strings)."""
    return (CHART_TEXT_ON_DARK if chart_dark(self)
            else CHART_TEXT_ON_LIGHT)


def chart_pointer_bg(self, _value=None):
    """Binding transform: axis pointer label background."""
    return (CHART_POINTER_BG_DARK if chart_dark(self)
            else CHART_POINTER_BG_LIGHT)


def mark_color(self):
    """Event marker line and label color for the calling
    session's brightness (polish round 17, the round 16
    polish candidate): the reference line builders take
    the transform's component as self, the same plumbing
    as chart_text_color. A None self (tag event scripts
    and probes have no session) keeps the dark panel
    amber, exactly what those callers drew before."""
    if self is None:
        return MARK_COLOR_ON_DARK
    return (MARK_COLOR_ON_DARK if chart_dark(self)
            else MARK_COLOR_ON_LIGHT)


def chart_band_opacity(self, _value=None):
    """Binding transform: phase band fill opacity. 0.12
    reads clearly on the light panel; on the dark panel
    the same hues need 0.30 to separate (HUNT-31)."""
    return 0.30 if chart_dark(self) else 0.12


def toggle_all_cols(self):
    """Phone column sets (polish round 2, HUNT-13): flip the
    calling view's showAllCols custom prop. The wide tables
    (Log, Alarms, Phase Analysis) carry a reduced phone set
    and a full set in a phone only wrapper; its toggle button
    swaps which one shows. The advanced stylesheet never
    renders the wrapper at desktop widths, so this only ever
    fires from a phone width session."""
    try:
        cur = self.view.custom.showAllCols
    except Exception:
        cur = False
    self.view.custom.showAllCols = not bool(cur)



def _clear_events():
    """Clear every event stamp member (polish round 1 item 6
    audit): all six EVENT_STEMS events (DryEnd, FirstCrackStart,
    FirstCrackEnd, SecondCrackStart, SecondCrackEnd, Drop)
    times, temps and elapsed seconds, plus the four customs.
    Charge is deliberately NOT cleared here because charge()
    stamps ChargeTime and ChargeTempF immediately before
    calling this; reset_batch clears ChargeTime and
    ChargeTempF in its own write. There are no Cool event
    members on the UDT (cool() is a state change plus a press
    row only), so nothing Cool related can go stale."""
    pairs = []
    for stem in EVENT_STEMS:
        pairs += [(stem + 'Time', None), (stem + 'TempF', 0.0),
                  (stem + 'ElapsedSec', -1)]
    for i in (1, 2, 3, 4):
        stem = 'CustomEvent%d' % i
        pairs += [(stem + 'Time', None), (stem + 'TempF', 0.0),
                  (stem + 'ElapsedSec', -1)]
    write_members(pairs)


def _clear_log():
    system.tag.writeBlocking([EVENTS_LOG], [empty_log_dataset()])


# ------------------------------------------------------- simulator sync
# RoasterSim is a stepped simulator program (one static BeanTemp
# row per program second; see scripts/setup_roastery_v4_tags.py
# for the curve model and the capability evidence). The device
# exposes meta nodes under [Controls] that the app reaches
# through the Roastery level Sim* OPC tags:
# - Reset: writing True restarts the program at interval 0
#   (the 392 F charge plateau) and the node clears itself.
# - Pause: True freezes the program at its current interval.
# - BaseRate: milliseconds per program interval. For a STEPPED
#   program this is a clean speed control (500 ms plays the
#   curve at twice wall speed, 2000 ms at half), which is how
#   Fan and Heat levels move the curve: more heat plays it
#   faster, more fan slower. (For the old ramp() program this
#   did not work: ramp progress is wall clock anchored while
#   segment boundaries follow the counter, so the segments
#   jumped. Proven on a scratch device, 2026-11-17.)
# - Program Counter: read only on this device build. Writes
#   while running and while paused are both ignored (proven
#   live, polish round 2), so the Drop cooling seek below
#   cannot jump the counter; it fast forwards through the
#   Base Rate instead.
# All of this is Simulated source only and fully guarded: on a
# real transport (WebSocket, MQTT) or if the Sim tags are
# missing, every call is a no-op and the roast flow is untouched.

SIM_RESET = '[default]Roastery/SimReset'
SIM_PAUSE = '[default]Roastery/SimPause'
SIM_BASE_RATE = '[default]Roastery/SimBaseRate'
SIM_COUNTER = '[default]Roastery/SimProgramCounter'
SIM_CHARGE_TEMP_F = 392.0


def _sim_is_simulated():
    # HUNT-431 (polish round 61): every guard in this
    # simulator section is bare except now. The helpers
    # are best effort by design (a sim failure must
    # never break the roast flow that calls them), and
    # they wrap tag reads and writes, whose faults
    # surface as Java throwables that except Exception
    # does not catch (HUNT-36): a faulted read escaped
    # sim_apply_rate into the stepper and Charge paths
    # instead of degrading to the designed no-op.
    try:
        return read_members(['ActiveSource'])['ActiveSource'] \
            == 'Simulated'
    except:
        return False


def _sim_rate_ms(fan, heat):
    """Base rate for the current Fan and Heat levels: the speed
    factor is 1.0 at the 5/5 defaults, plus 6 percent per heat
    level above 5 (minus below), minus 3.5 percent per fan level
    above 5 (plus below), clamped so a roast can run at most
    about 1.45x or 0.6x real time."""
    speed = 1.0 + 0.06 * (int(heat or 5) - 5) \
        - 0.035 * (int(fan or 5) - 5)
    speed = max(0.6, min(1.45, speed))
    ms = int(round(1000.0 / speed / 10.0) * 10)
    return max(650, min(1700, ms))


def sim_apply_rate():
    """Publish the Fan/Heat driven Base Rate to the simulator.
    Called at Charge and on every Fan or Heat step."""
    if not _sim_is_simulated():
        return
    try:
        vals = read_members(['FanLevel', 'HeatLevel'])
        ms = _sim_rate_ms(vals['FanLevel'], vals['HeatLevel'])
        cur = system.tag.readBlocking([SIM_BASE_RATE])[0].value
        if cur is None or int(cur) != ms:
            system.tag.writeBlocking([SIM_BASE_RATE], [ms])
    except:
        pass


def sim_align_charge():
    """Restart the simulator program so its interval 0 (the
    charge plateau and the start of the dip) lands on the app
    Charge press, then wait briefly for the probe tag to show
    the plateau, so ChargeTempF and the first curve samples are
    the program start and not whatever the free running cycle
    was showing. The wait is bounded (about 3 s worst case) and
    any failure leaves the normal charge flow to proceed."""
    if not _sim_is_simulated():
        return
    try:
        # A fresh program starts here, so any seek flag left
        # over from an interrupted seek clears with it.
        write_members([('SimSeeking', False),
                       ('SimSeekTargetSec', -1)])
        vals = read_members(['FanLevel', 'HeatLevel'])
        system.tag.writeBlocking(
            [SIM_BASE_RATE, SIM_PAUSE, SIM_RESET],
            [_sim_rate_ms(vals['FanLevel'], vals['HeatLevel']),
             False, True])
    except:
        return
    try:
        from java.lang import Thread
        for _i in range(20):
            qvs = system.tag.readBlocking(
                [SIM_COUNTER, path('BeanTempF')])
            pc, bt = qvs[0].value, qvs[1].value
            if (pc is not None and int(pc) <= 2) or (
                    bt is not None
                    and abs(float(bt) - SIM_CHARGE_TEMP_F) <= 10.0):
                break
            Thread.sleep(150)
    except:
        pass


# ------------------------------------------------------- cooling seek
# Polish round 2: on DROP the stepped program has no seek of
# its own, so a Drop pressed far from the program drop anchor
# (720 s) used to leave the probe following the roast schedule,
# rising to the anchor peak before it cooled. The seek aligns
# the program with the actual drop: it fast forwards (two
# stage, 25 ms per interval then a 250 ms approach)
# from the current counter to the cooling row aligned with the
# actual bean temp at drop, then restores the Fan and Heat
# rate. The declining cooling segment (program seconds 720 to
# 785, temps below from the generator in
# scripts/setup_roastery_v4_tags.py at 5 s steps) declines
# monotonically, so the aligned row is the first row at or
# below the drop temp; a drop temp below the segment bottom
# (342.9 F) clamps to the bottom row. The fast forward is
# two stage (bulk, then a slow approach) because the counter
# can only be polled; see sim_seek_cooling. The seek is a
# state machine, not a blocking loop: drop() arms it and
# returns at once, sim_seek_advance steps it on each
# BeanTempF change, and the between batch window opens when
# the seek lands (drop() defers it), so the capture opens on
# the aligned cooling curve and never sees the fast forward.
# It is a tag write sequence, not a press, so the PressEvents
# group still writes exactly one batch_events row for the
# Drop press. Simulated source only, fully guarded like the
# rest of the simulator glue.

SIM_DROP_ANCHOR_SEC = 720
SIM_COOL_BOTTOM_SEC = 785
SIM_COOL_POINTS = [(720, 417.3), (725, 411.1), (730, 402.8),
                   (735, 395.3), (740, 387.3), (745, 378.5),
                   (750, 370.0), (755, 363.1), (760, 358.3),
                   (765, 355.4), (770, 351.9), (775, 349.2),
                   (780, 344.8), (785, 342.9)]
SIM_SEEK_FAST_RATE_MS = 5
SIM_SEEK_FAST_WINDOW = 200
SIM_SEEK_RATE_MS = 25
SIM_SEEK_APPROACH_RATE_MS = 150
SIM_SEEK_APPROACH_STEPS = 45
SIM_SEEK_TIMEOUT_SEC = 60


def _sim_cool_target_sec(drop_temp):
    """Program second in the declining cooling segment aligned
    with drop_temp: the first second whose program temp is at
    or below it (linear between the 5 s table rows), clamped
    to the segment ends."""
    try:
        dt = float(drop_temp)
    except:
        return SIM_DROP_ANCHOR_SEC
    pts = SIM_COOL_POINTS
    if dt >= pts[0][1]:
        return pts[0][0]
    for i in range(len(pts) - 1):
        t0, v0 = pts[i]
        t1, v1 = pts[i + 1]
        if v1 <= dt <= v0:
            for s in range(t0, t1 + 1):
                v = v0 + (v1 - v0) * float(s - t0) / float(t1 - t0)
                if v <= dt:
                    return s
            return t1
    return SIM_COOL_BOTTOM_SEC


def _sim_seeking(now_ms):
    """True while sim_seek_cooling is fast forwarding the
    simulator program (polish round 3, HUNT-22). The flag
    carries a staleness expiry (the seek timeout plus a
    margin) so a seek interrupted mid flight, by a gateway
    restart for instance, can never mute the BeanTempF
    pipeline for good."""
    try:
        qv = system.tag.readBlocking([path('SimSeeking')])[0]
        if not qv.value:
            return False
        age = now_ms - long(qv.timestamp.getTime())
        return age < (SIM_SEEK_TIMEOUT_SEC + 15) * 1000
    except:
        return False


def sim_seek_cooling(drop_temp):
    """Arm the cooling seek (see the section note): fast
    forward the simulator program to the cooling row aligned
    with drop_temp WITHOUT blocking the caller, and return
    True when a seek started. No-op (False) on real
    transports, when the program is already at or past the
    aligned row, or on any failure.

    Polish round 3 (HUNT-22): this used to run as a blocking
    poll loop inside drop(), holding the pressing session's
    handler for the seek's whole 10 to 25 s. The rapid press
    audit proved the cost: dock clicks landing during the
    block were delivered late or dropped outright by the
    client, one press in the post Drop cluster in most runs.
    The state machine form keeps every press handler at
    milliseconds; sim_seek_advance does the stepping on the
    BeanTempF change rhythm the gateway already runs."""
    if not _sim_is_simulated():
        return False
    try:
        target = _sim_cool_target_sec(drop_temp)
        cur = system.tag.readBlocking([SIM_COUNTER])[0].value
        if cur is None or int(cur) >= target:
            return False
        # Mute the BeanTempF pipeline for the fast forward
        # (the ticks are artifacts; on_bean_temp advances the
        # seek instead of processing them) and start at the
        # device floor, 5 ms per interval (about 150 per
        # second): the old blocking poller could not track
        # that rate and overshot by hundreds of intervals
        # (polish round 2), but the state machine advances on
        # the ticks themselves and stages the rate down as
        # the target nears, so the fast stage is safe here
        # and keeps the seek, and its session render load,
        # as short as possible.
        write_members([('SimSeekTargetSec', int(target)),
                       ('SimSeeking', True)])
        system.tag.writeBlocking(
            [SIM_PAUSE, SIM_BASE_RATE],
            [False, SIM_SEEK_FAST_RATE_MS])
        return True
    except:
        return False


def sim_seek_advance():
    """Advance the cooling seek one step: called on every
    BeanTempF change while SimSeeking. The base rate stages
    down as the target nears (5 ms bulk, 25 ms inside the
    fast window, then the 150 ms approach crawl at about 6
    intervals per second, so tick latency costs only an
    interval or two of overshoot). At the target, or when
    the seek has run past its timeout, finish: restore the
    Fan and Heat base rate, reseed the live RoR buffer (the
    fast forward filled it with compressed time samples;
    the same reseed charge() performs), and open the
    between batch window drop() deferred, so the window
    still opens on the aligned cooling curve."""
    try:
        vals = read_members(['SimSeekTargetSec', 'FanLevel',
                             'HeatLevel'])
        target = vals['SimSeekTargetSec']
        pc = system.tag.readBlocking([SIM_COUNTER])[0].value
        qv = system.tag.readBlocking([path('SimSeeking')])[0]
        age_ms = (system.date.toMillis(system.date.now())
                  - long(qv.timestamp.getTime()))
        done = (target is not None and int(target) >= 0
                and pc is not None and int(pc) >= int(target))
        if not done and age_ms < SIM_SEEK_TIMEOUT_SEC * 1000:
            if (target is not None and int(target) >= 0
                    and pc is not None):
                remaining = int(target) - int(pc)
                if remaining <= SIM_SEEK_APPROACH_STEPS:
                    want = SIM_SEEK_APPROACH_RATE_MS
                elif remaining <= SIM_SEEK_FAST_WINDOW:
                    want = SIM_SEEK_RATE_MS
                else:
                    want = SIM_SEEK_FAST_RATE_MS
                cur_rate = system.tag.readBlocking(
                    [SIM_BASE_RATE])[0].value
                if cur_rate != want:
                    system.tag.writeBlocking(
                        [SIM_BASE_RATE], [want])
            return
        restore_ms = _sim_rate_ms(vals['FanLevel'],
                                  vals['HeatLevel'])
        system.tag.writeBlocking([SIM_BASE_RATE], [restore_ms])
        write_members([('SimSeeking', False),
                       ('SimSeekTargetSec', -1),
                       ('_RoRLiveJson', '')])
        state = read_members(['State'])['State']
        # HUNT-568: Idle included, the _bbp_capture
        # rule: a Quick Stage during the cooling seek
        # moved the workspace to Idle for the next
        # roast, and the deferred window still opens
        # on the aligned cooling curve. Reset clears
        # SimSeeking with the window, so a reset
        # workspace never reaches this landing.
        if state in ('Dropped', 'Cooling', 'Complete',
                     'Idle'):
            if not _bbp_read(['WindowActive'])['WindowActive']:
                _bbp_start_window()
    except:
        pass


def sim_rewind_roast(elapsed):
    """Rewind the simulator program to the roast's elapsed
    second after Undo Drop (HUNT-471, Simulated source
    only). Drop armed the cooling seek, which fast
    forwarded the program into the cooling segment; the
    counter cannot jump backward (writes are ignored,
    proven polish round 2), so the program restarts and
    the same seek state machine fast forwards it to the
    elapsed second, muted the whole way, reseeding the
    RoR buffer on landing. sim_seek_advance opens the
    between batch window only in Dropped, Cooling or
    Complete, and Undo Drop already returned the state
    to Roasting, so the landing opens nothing. A real
    transport is untouched: the beans never left the
    roaster, so there is nothing to rewind."""
    if not _sim_is_simulated():
        return False
    try:
        target = int(elapsed or 0)
        if target < 0:
            target = 0
        if target > SIM_COOL_BOTTOM_SEC:
            target = SIM_COOL_BOTTOM_SEC
        # HUNT-476 (polish round 68): the rewind armed
        # the seek at the 5 ms device floor whatever
        # the target, and a roast elapsed target is
        # often seconds, not the cooling segment's
        # 720. BeanTempF events lag and coalesce at
        # that rate, so sim_seek_advance staged the
        # approach only after the counter had already
        # raced 14 to 97 program seconds past the
        # target, landing the probe hundreds of
        # degrees down the program with the base rate
        # still at seek speed. Stage the opening rate
        # by the distance to travel, the same windows
        # sim_seek_advance stages by remaining: the
        # approach crawl for a short rewind, the mid
        # rate inside the fast window, the floor only
        # for a long one.
        if target <= SIM_SEEK_APPROACH_STEPS:
            rate = SIM_SEEK_APPROACH_RATE_MS
        elif target <= SIM_SEEK_FAST_WINDOW:
            rate = SIM_SEEK_RATE_MS
        else:
            rate = SIM_SEEK_FAST_RATE_MS
        write_members([('SimSeekTargetSec', target),
                       ('SimSeeking', True),
                       ('_RoRLiveJson', '')])
        system.tag.writeBlocking(
            [SIM_BASE_RATE, SIM_PAUSE, SIM_RESET],
            [rate, False, True])
        return True
    except:
        return False


def sim_hold_idle():
    """Park the simulator on its charge plateau while the
    workspace is Idle: restart the program and pause it at
    interval 0 in the same write (proven on a scratch device:
    the counter holds at 0 and the probe reads the plateau), so
    the idle console shows a steady preheat reading instead of
    a free running roast cycle, and the next Charge starts
    from a known state."""
    if not _sim_is_simulated():
        return
    try:
        system.tag.writeBlocking(
            [SIM_BASE_RATE, SIM_RESET, SIM_PAUSE],
            [1000, True, True])
    except:
        pass


# ---------------------------------------------------------------- flow

def charge():
    # State guard (polish round 3, HUNT-27): Charge is only
    # offered at Idle and Complete, and a second charge while
    # Roasting is never meaningful. The rapid press audit
    # caught the platform re-delivering the sequence's first
    # Charge event seconds late, after the workspace had been
    # reset to Idle and even after the test session closed;
    # without this guard that replay re-charged the workspace
    # and stamped a phantom press. With it, a replayed Charge
    # is a no-op, and it never reaches record_press.
    # HUNT-315 (polish round 48): the guard blocked only
    # Roasting, so a replayed Charge at Dropped or Cooling
    # silently abandoned the dropped roast: state went back
    # to Roasting, the Drop and Dry End stamps cleared, and
    # the unfinished roast vanished with no Finish, no Reset
    # and only orphaned press rows to show it ever existed.
    # Charge is now a no-op everywhere except Idle and
    # Complete, the two states its button is enabled in.
    # HUNT-483: a Charge press means a roast is
    # starting or continuing, never aborting.
    set_abort_armed(False)
    _charge_state = read_members(['State'])['State']
    if _charge_state not in ('Idle', 'Complete'):
        return
    # HUNT-472: a charge that runs has passed the
    # unsaved guard (or a library caller bypassed it);
    # either way the discard arm is spent.
    set_discard_unsaved_armed(False)
    # HUNT-509: a fresh roast has no Finish to undo.
    _set_finish_from_state('')
    # HUNT-420 (polish round 59): charging claims the
    # workspace number for a real roast. Charging from
    # Complete after the finished batch was saved (the
    # between batch flow's own lead action) kept the saved
    # number, and the roast ran under a number the log
    # already had; take the next untaken one first. An
    # unsaved number is untaken by the HUNT-86 rule and
    # is reused exactly as before.
    _advance_number_if_taken()
    # Settle any press rows the transaction group missed in
    # the previous workspace before this batch's presses start
    # (polish round 3, HUNT-22): charging is the natural close
    # of the between batch story.
    reconcile_press_pending()
    # Align the simulator first (Simulated source only): its
    # program restarts at the charge plateau, so the temp the
    # BBP finalize and the Charge stamp read below is the
    # program's charge moment, and the RoR buffer reseeds so
    # the live RoR is derived from this roast's samples only.
    sim_align_charge()
    write_members([('_RoRLiveJson', '')])
    # Finalize any open between batch window FIRST (Tier 3
    # item 20): the metrics stage on the Bbp tags and ride into
    # this batch document at Save Batch. With no open window
    # this clears any stale staged metrics instead.
    _bbp_finalize_charge()
    vals = read_members(['BeanTempF', 'FanLevel', 'HeatLevel'])
    now = system.date.now()
    write_members([('State', 'Roasting'), ('StartTime', now),
                   ('ChargeTime', now), ('ChargeTempF', vals['BeanTempF']),
                   ('Mode', 'Roast')])
    # HUNT-484 (polish round 69): HUNT-482 made
    # reset_batch clear RESULT_MEMBERS, but the
    # between-batch lead action is dock Charge at
    # Complete, and charge cleared only WeightOutG.
    # Notes, cupping notes, roasted measurements and
    # defect flags survived into the next roast and its
    # saved document verbatim. Charge starts a fresh
    # roast for result members exactly as Reset does;
    # bean identity and charge setup persist.
    write_members([(m, _result_default(m))
                   for m in RESULT_MEMBERS])
    if _charge_state == 'Complete':
        # HUNT-583 (polish round 81): GreensTempF and
        # RoastTitle describe the finished roast (the
        # greens reading feeds the drying gain math,
        # the title exports as the .alog title), so a
        # Charge from Complete clears them with the
        # results. They are not RESULT_MEMBERS: a
        # title or greens temp staged at Idle for the
        # roast about to charge must survive Charge.
        write_members([('GreensTempF', 0.0),
                       ('RoastTitle', '')])
    _clear_events()
    _reset_live_analytics()
    clear_curve_samples()
    _clear_log()
    append_log('event', 'Charge', vals['BeanTempF'], 0, now,
               float(vals['FanLevel']), float(vals['HeatLevel']))
    record_press('Charge')
    build_overlays()
    build_marks()
    update_phase_label()
    update_dock_actions()
    update_stats_line()



def drop():
    # State guard (HUNT-27, see charge): a replayed or stale
    # Drop outside Roasting would restamp the drop and re-run
    # the cooling seek over a finished workspace.
    if read_members(['State'])['State'] != 'Roasting':
        return
    # HUNT-487: capture which suggestion is showing
    # before dismiss_prompt clears the strip below, so
    # Undo Drop re-arms only that latch and never a
    # suggestion dismissed on purpose earlier.
    _sug = read_members(['SuggestionActive',
                         'SuggestionKind'])
    _set_suggestion_at_drop(
        _sug['SuggestionKind']
        if _sug['SuggestionActive'] else '')
    _stamp('Drop', 'Drop')
    # HUNT-366 (polish round 52): finalize the turning
    # point at Drop. The live tracker publishes a TP only
    # once the temp has risen TP_RISE_F above the minimum
    # (the confirmation a live readout needs), so a curve
    # that never rises 5 F (a falling or flat roast)
    # ended with no TP at all: the live tags and the
    # saved document said none while BatchDetail and the
    # .alog export computed one from the curve, and the
    # TP-begin AUC stayed 0 live and in the document.
    # Artisan reads the TP off the finished curve; at
    # Drop the tracked minimum IS that read (tracking
    # runs only before FC Start, the findTPint window,
    # and keeps the latest tied sample), so publish it
    # when no confirmation ever fired.
    _tpv = read_members(['TurningPointElapsedSec',
                         '_TpMinElapsedSec', '_TpMinTempF'])
    if (_tpv['TurningPointElapsedSec'] is None
            or _tpv['TurningPointElapsedSec'] < 0) \
            and _tpv['_TpMinElapsedSec'] is not None \
            and _tpv['_TpMinElapsedSec'] >= 0:
        write_members([('TurningPointElapsedSec',
                        int(_tpv['_TpMinElapsedSec'])),
                       ('TurningPointTempF',
                        float(_tpv['_TpMinTempF']))])
        build_marks()
    write_members([('State', 'Dropped'), ('Mode', 'Cool')])
    # HUNT-399 (polish round 55): the prompts die at
    # Drop. A playback prompt ('Background: Drop now')
    # or a suggestion showing when the roast drops has
    # done its job; nothing cleared either on the state
    # change, so the strip stayed up through Cooling and
    # Complete still telling Eric to drop a roast that
    # was already finished, covering the chart card's
    # header the whole time. dismiss_prompt is the
    # strip's own clear; Drop is downstream of every
    # state the strip serves, so clearing here covers
    # Cooling and Complete too.
    dismiss_prompt()
    # Align the simulator cooling curve with this actual drop
    # (Simulated source only, no-op otherwise). When a seek
    # starts, the between batch window opens when the seek
    # lands (sim_seek_advance), so the window captures the
    # aligned cooling and never the seek fast forward;
    # otherwise it opens here, at DROP (Tier 3 item 20).
    # HUNT-500 (polish round 72): the cooling seek aligns
    # on the stamped DropTempF, not raw BeanTempF. A
    # re-Drop inside the Undo Drop rewind race stamped
    # the corrected 392 F (HUNT-495) but armed the seek
    # from artifact 245.8 F, landing the cooling program
    # (and the deferred BBP window) on the wrong row.
    if not sim_seek_cooling(
            read_members(['DropTempF'])['DropTempF']):
        _bbp_start_window()
    build_overlays()
    update_phase_label()
    update_dock_actions()
    update_stats_line()



def cool():
    # HUNT-491 (polish round 70): disarm before the
    # guard, like Charge and Save; a guard-refused
    # replay of an enumerated disarm control is still a
    # press of that control and must not leave a pending
    # Abort armed.
    set_abort_armed(False)
    # State guard (HUNT-27, see charge).
    if read_members(['State'])['State'] != 'Dropped':
        return
    vals = read_members(['BeanTempF', 'StartTime',
                         'DropTempF'])
    write_members([('State', 'Cooling')])
    # HUNT-495: seek corrected log temp, as in _stamp.
    append_log('state', 'Cooling',
               _seek_corrected_temp(vals['BeanTempF'],
                                    vals['DropTempF']),
               elapsed_sec(vals['StartTime']), system.date.now())
    record_press('Cool')
    update_phase_label()
    update_dock_actions()
    update_stats_line()



def finish():
    # HUNT-491: disarm before the guard, see cool().
    set_abort_armed(False)
    # State guard (HUNT-27, see charge).
    _prior = read_members(['State'])['State']
    if _prior not in ('Dropped', 'Cooling'):
        return
    vals = read_members(['BeanTempF', 'StartTime',
                         'DropTempF'])
    # HUNT-509: record where Finish came from before
    # the state moves, so Undo Finish can restore it.
    _set_finish_from_state(_prior)
    write_members([('State', 'Complete')])
    # HUNT-495: seek corrected log temp, as in _stamp.
    append_log('state', 'Finished',
               _seek_corrected_temp(vals['BeanTempF'],
                                    vals['DropTempF']),
               elapsed_sec(vals['StartTime']), system.date.now())
    record_press('Finish')
    update_phase_label()
    update_dock_actions()
    update_stats_line()



def _next_untaken_number(cur, max_db):
    """The HUNT-86 rule (polish round 12), shared by every
    path that claims a batch number: the current number is
    reused while it is above every batch in the log (no
    batch carries it yet); once it is taken, the next
    number is one past the larger of the log's maximum
    and the current tag."""
    cur = int(cur or 0)
    max_db = int(max_db or 0)
    if cur > max_db:
        return cur
    return max(max_db, cur) + 1


def _advance_number_if_taken():
    """HUNT-420 (polish round 59): move BatchNumber to the
    next untaken number when the log already carries the
    current one. The dock's Complete state offers 'Reset /
    New Roast' and a lead Charge, and neither reset_batch
    nor charge advanced the number, so after saving batch
    N the phone flow ran the next roast as batch N again
    and its save was refused ('Batch N is already in the
    log') with the roast already done. New Roast, Roast
    Again and the schedule Roast always took a fresh
    number through this same rule; the two paths that
    skipped it were the trap. A database failure leaves
    the number alone: advancing on a guess could skip a
    number the log never took."""
    try:
        ds = system.db.runNamedQuery(NQ_BATCHES_SELECT_MAX,
                                     {})
        max_db = int(ds.getValueAt(0, 'max_number') or 0)
    except:
        # HUNT-426 (polish round 60): a faulted named query
        # throws a Java throwable, which except Exception
        # does not catch in Jython (round 4, HUNT-36); the
        # escape broke the promise above, Charge threw bare
        # and the roast never started. Bare except keeps
        # the database failure silent, as designed.
        return
    cur = read_members(['BatchNumber'])['BatchNumber']
    nxt = _next_untaken_number(cur, max_db)
    if nxt != int(cur or 0):
        write_members([('BatchNumber', nxt)])


# HUNT-482 (polish round 68): the result members of a
# finished roast. reset_batch cleared the events, curve
# and log but none of these, so a fresh workspace
# inherited the previous roast's Notes, cupping notes,
# defect flags and roasted measurements, and the next
# save stored them as its own. Roast Again already
# refused to copy exactly this set from a template
# (batches.ROAST_AGAIN_SKIP); a reset workspace is the
# same fresh start. Bean identity and charge setup
# persist on purpose (the between batch flow).
# HUNT-574 (polish round 80): DefectsWeightG joins the
# set. It is weighed off the finished roast like
# WeightOutG, but the enumerated tuple missed it, so a
# reset, Charge or transition carried the last roast's
# defects weight into the next workspace and its save
# stored a defects loss nobody measured.
RESULT_MEMBERS = ('WeightOutG', 'VolumeOutMl',
                  'DefectsWeightG',
                  'RoastedDensityGL', 'RoastedMoisturePct',
                  'WholeColor', 'GroundColor',
                  'CuppingNotes', 'Notes') + FORM_BOOLS


def _result_default(member):
    if member in FORM_BOOLS:
        return False
    if member in ('CuppingNotes', 'Notes'):
        return ''
    return 0.0


def reset_batch():
    # HUNT-483: a reset workspace holds no live roast
    # to abort.
    set_abort_armed(False)
    _set_suggestion_at_drop('')
    # HUNT-509: a reset workspace (abort included,
    # through confirm_abort_roast) has no Finish to
    # undo.
    _set_finish_from_state('')
    record_press('Reset')
    # HUNT-472: a reset workspace holds no unsaved
    # finished roast, so the discard arm clears with it.
    set_discard_unsaved_armed(False)
    # HUNT-434 (polish round 61): a fresh workspace is
    # not a Roast Again staging anymore; the outcome
    # line clears with the reset. roast_again calls
    # this first and writes its staging after.
    clear_roast_again_outcome()
    # HUNT-357 (polish round 51): a fresh workspace starts at
    # the shipped Fan 5 / Heat 5 defaults (the UDT defaults and
    # the cleanup baseline); before this, levels stepped during
    # one roast silently carried into the next workspace.
    # HUNT-489 (polish round 70): aborting (or any reset)
    # during the Undo Drop simulator rewind left
    # SimSeeking and SimSeekTargetSec set at Idle, with
    # BeanTempF frozen because sim_hold_idle parks the
    # program paused so no temp change advances the
    # seek. A fresh workspace is not seeking.
    write_members([('SimSeeking', False),
                   ('SimSeekTargetSec', -1)])
    write_members([('State', 'Idle'), ('Mode', 'Off'), ('StartTime', None),
                   ('ChargeTime', None), ('ChargeTempF', 0.0),
                   ('RateOfRiseF', 0.0),
                   ('FanLevel', 5), ('HeatLevel', 5),
                   ('_RoRPrevTempF', 0.0), ('_RoRPrevMs', 0),
                   ('_RoRLiveJson', '')])
    # HUNT-482: results of the last roast do not carry
    # into the fresh workspace (see RESULT_MEMBERS).
    # HUNT-583: GreensTempF and RoastTitle clear here
    # too (abort included); see charge().
    write_members([(m, _result_default(m))
                   for m in RESULT_MEMBERS])
    write_members([('GreensTempF', 0.0),
                   ('RoastTitle', '')])
    _clear_events()
    _reset_live_analytics()
    clear_curve_samples()
    _clear_log()
    # Park the simulator on its charge plateau (Simulated only).
    sim_hold_idle()
    # Reset discards an open between batch window and any
    # staged BBP metrics (Tier 3 item 20, documented decision):
    # a reset workspace starts a fresh between batch story.
    _bbp_clear_all()
    write_members([('PlanDeviationText', '--')])
    build_marks()
    update_dock_actions()
    # HUNT-420: a reset workspace is a NEW roast workspace
    # (the dock label says so: 'Reset / New Roast'); when
    # the number it held was saved, it takes the next
    # untaken one here. The library callers that compute
    # their own next number (new_roast, roast_again,
    # schedule_roast) write the same value again after
    # this, by the same rule from the same inputs.
    _advance_number_if_taken()



def stepper(member, delta, label):
    """Fan and Heat steppers (SR800 levels 1 to 9), with trace log.
    A press that actually moves the level is a captured press."""
    vals = read_members([member, 'BeanTempF', 'StartTime', 'FanLevel',
                         'HeatLevel', 'State', 'DropTempF'])
    # HUNT-483: touching Fan or Heat mid-roast means
    # the roast continues, even at the level limit.
    if vals['State'] == 'Roasting':
        set_abort_armed(False)
    new = max(1, min(9, int(vals[member]) + int(delta)))
    if new == vals[member]:
        return
    write_members([(member, new)])
    # A level change retimes the simulator program (Simulated
    # only): more heat plays the curve faster, more fan slower.
    sim_apply_rate()
    # HUNT-569 (polish round 79): a stepper tap at
    # Complete is pre-setting the next roast's levels,
    # the Idle preset's between-batch twin. It used to
    # append a trace row to the finished roast's log,
    # so a saved-clean workspace read dirty, the next
    # starter armed Discard Unsaved, and the toast's
    # Save remedy wrote the post-finish step into the
    # saved fanHeatTrace. The level alone moves; it
    # survives the HUNT-568 Quick Stage transition and
    # Charge from Complete alike, and no trace or
    # press row records it (record_press already
    # refused at Complete, HUNT-232). Dropped and
    # Cooling steps still trace (HUNT-556).
    if vals['State'] == 'Complete':
        return
    fan = new if member == 'FanLevel' else vals['FanLevel']
    heat = new if member == 'HeatLevel' else vals['HeatLevel']
    # HUNT-495: seek corrected log temp, as in _stamp.
    append_log('stepper', label,
               _seek_corrected_temp(vals['BeanTempF'],
                                    vals['DropTempF']),
               elapsed_sec(vals['StartTime']), system.date.now(),
               float(fan), float(heat))
    record_press('%s %+d' % (label, int(delta)))



# ---------------------------------------------------------------- overlays

def _plan_at(pts, s):
    for i in range(len(pts) - 1):
        t0, v0 = pts[i]
        t1, v1 = pts[i + 1]
        if s <= t1:
            if t1 <= t0:
                return v1
            return v0 + (v1 - v0) * (s - t0) / (t1 - t0)
    return pts[-1][1]


def build_overlays():
    """Rebuild the TargetProfileDS and BackgroundDS overlay datasets
    on the current roast's timeline. The background points come from
    the BackgroundCurveJson tag ([seconds, temp] pairs), which
    roastery.batches fills from the batch_series table."""
    vals = read_members(['StartTime'])
    start = vals['StartTime']
    if start is None:
        return
    # The plan is the variable length list from
    # target_plan_points (Tier 3 item 17): the JSON list when
    # one is stored, else the legacy four point tags.
    pts = target_plan_points()
    # X values are elapsed dates (axis base + offset seconds,
    # polish round 1 item 2), the v4.1 axis shared by every
    # chart dataset; StartTime only gates whether a roast
    # timeline exists at all.
    rows = []
    s = 0.0
    while s < pts[-1][0]:
        rows.append([elapsed_date(s), _plan_at(pts, s)])
        s += 15.0
    rows.append([elapsed_date(pts[-1][0]), pts[-1][1]])
    bg_rows = []
    bg_json = system.tag.readBlocking([BACKGROUND_JSON])[0].value
    # HUNT-189: the ghost pairs come from _bg_pairs, so a
    # junk entry or malformed JSON can no longer raise out
    # of this builder mid Charge or Drop (it had no guard
    # at all, and charge()/drop() call it unguarded).
    pairs = _bg_pairs(bg_json)
    for t, v in pairs:
        bg_rows.append([elapsed_date(t), v])
    system.tag.writeBlocking(
        [TARGET_DS, BACKGROUND_DS],
        [system.dataset.toDataSet(['t_stamp', 'plan'], rows),
         system.dataset.toDataSet(['t_stamp', 'bg'], bg_rows)])
    bg_ror_rows = []
    if bg_rows:
        for t, r in compute_ror_series(pairs, ror_params(),
                                       offline=True):
            if r is not None:
                bg_ror_rows.append([elapsed_date(t), r])
    system.tag.writeBlocking(
        [BGROR_DS],
        [system.dataset.toDataSet(['t_stamp', 'bgRor'], bg_ror_rows)])
    # The live chart dataset merges the overlays in (v4.4);
    # refresh it so a ghost or target change lands at once.
    build_live_curve()



# ------------------------------------------------------- target plan
# Full profile designer for the target plan (Tier 3 item 17,
# Artisan designer.py point by point editing).
#
# Storage choice: the plan is a JSON list of [sec, tempF] pairs
# on the TargetPlanJson member of CurrentBatch. It survives
# restarts like every other standing tag, has no length limit
# the four fixed tags imposed, and both readers (the plan line
# in build_overlays and the deviation tile through
# update_plan_deviation) go through target_plan_points, so a
# longer list changes nothing else. When the JSON tag is empty
# or invalid, the plan falls back to the legacy four point tags
# (charge, dry end, FC, drop), which are also the migration
# source: the existing four points ARE the default list, with
# no separate migration step. Saving a plan through the
# designer writes the JSON list and syncs two legacy tags for
# the readers that still use them as scalars: the first point
# temp to TargetChargeTempF and the last point to TargetDropSec
# and TargetDropTempF (the drop target the alarms and metadata
# use). The dry end and FC legacy tags are NOT synced: they
# also carry the suggestion thresholds, which are their own
# settings.
#
# Validation (Artisan designer shape, and the BatchEdit ordered
# time pattern): at least 2 and at most 12 points, the first
# point anchored at 0 seconds (charge), times strictly
# increasing, temps between 50 and 500 F. A violation is
# REJECTED with a visible note and nothing is saved; the plan
# is never silently sorted.

TARGET_PLAN_MAX = 12
TARGET_PLAN_COLS = ['idx', 'timeSec', 'timeText', 'tempF']


def _stored_target_plan():
    """The TargetPlanJson list as [(sec, tempF)] when it
    parses and validates, else None. Distinct from
    target_plan_points, whose legacy fallback cannot tell
    a stored plan from the four scalar tags; the
    HUNT-571 sync below must only rewrite a plan that
    actually exists, never materialize one from the
    scalars."""
    raw = read_members(['TargetPlanJson'])['TargetPlanJson']
    pts = []
    if raw:
        try:
            data = system.util.jsonDecode(raw)
        except:
            # HUNT-188: bare except, see _ror_buffer.
            data = None
        if isinstance(data, list):
            try:
                pts = [(float(p[0]), float(p[1])) for p in data]
            except Exception:
                pts = []
    if pts and validate_target_plan(pts) is None:
        return pts
    return None


def target_plan_points():
    """The current target plan as [(sec, tempF)] oldest first:
    the TargetPlanJson list when it parses and validates, else
    the legacy four point tags."""
    pts = _stored_target_plan()
    if pts is not None:
        return pts
    vals = read_members(['TargetChargeTempF', 'TargetDryEndSec',
                         'TargetDryEndTempF', 'TargetFCSec',
                         'TargetFCTempF', 'TargetDropSec',
                         'TargetDropTempF'])
    return [(0.0, float(vals['TargetChargeTempF'] or 0.0)),
            (float(vals['TargetDryEndSec'] or 0),
             float(vals['TargetDryEndTempF'] or 0.0)),
            (float(vals['TargetFCSec'] or 0),
             float(vals['TargetFCTempF'] or 0.0)),
            (float(vals['TargetDropSec'] or 0),
             float(vals['TargetDropTempF'] or 0.0))]


def validate_target_plan(points):
    """None when the plan is valid, else the rejection message
    (the caller shows it and saves nothing)."""
    if len(points) < 2:
        return ('The target plan needs at least 2 points. '
                'Nothing was saved.')
    if len(points) > TARGET_PLAN_MAX:
        return ('The target plan holds at most %d points. '
                'Nothing was saved.' % TARGET_PLAN_MAX)
    if float(points[0][0]) != 0.0:
        return ('The first target point must be at 0 seconds '
                '(charge). Nothing was saved.')
    for i in range(len(points)):
        # HUNT-600 (polish round 82): bool points and
        # fractional or over long times validate no
        # longer; scalar spec is integral, at most 7200.
        if isinstance(points[i][0], bool) \
                or isinstance(points[i][1], bool):
            return ('Target plan points must be numbers. '
                    'Nothing was saved.')
        t, v = float(points[i][0]), float(points[i][1])
        # HUNT-190 (polish round 26): the range and order
        # checks below are blind to NaN (every comparison
        # with NaN is false) and an infinite time passes
        # the order check, so a NaN point validated, then
        # jsonEncode nulled it in set_target_plan and the
        # stored plan silently read back as the legacy
        # fallback while the editor showed success; an
        # infinite time validated and then raised a raw
        # OverflowError at the TargetDropSec sync. Every
        # sibling validator went non-finite aware in
        # HUNT-163/173/182; this choke point was missed.
        if not _finite(t) or not _finite(v):
            # HUNT-380 (polish round 53): 'finite' is
            # developer vocabulary in a note the user
            # reads; the refusal says the same thing in
            # plain words.
            return ('Target plan points must be numbers. '
                    'Nothing was saved.')
        if v < 50.0 or v > 500.0:
            return ('Target temps must be between 50 and 500 F. '
                    'Nothing was saved.')
        if t != int(t) or t < 0 or t > 7200:
            return ('Target point times must be whole '
                    'seconds up to 7200. Nothing was saved.')
        if i > 0 and t <= float(points[i - 1][0]):
            return ('Target point times must be strictly '
                    'increasing. Nothing was saved.')
    return None


def set_target_plan(points):
    """Validate and store a plan; returns the rejection message
    or None. On success the JSON list is written, the charge
    and drop legacy tags are synced (see the section note), and
    the overlays rebuild so the plan line moves at once."""
    pts = [(float(t), float(v)) for t, v in points]
    err = validate_target_plan(pts)
    if err:
        return err
    _pairs = [
        ('TargetPlanJson',
         system.util.jsonEncode([[t, v] for t, v in pts])),
        ('TargetChargeTempF', pts[0][1]),
        ('TargetDropSec', int(pts[-1][0])),
        ('TargetDropTempF', pts[-1][1])]
    # HUNT-591/602 (polish round 82): a four point plan
    # also syncs its Dry End and FC middles into the
    # scalar tags, so plan, scalars and the saved
    # document can never disagree.
    if len(pts) == 4:
        _pairs += [('TargetDryEndSec', int(pts[1][0])),
                   ('TargetDryEndTempF', pts[1][1]),
                   ('TargetFCSec', int(pts[2][0])),
                   ('TargetFCTempF', pts[2][1])]
    write_members(_pairs)
    try:
        build_overlays()
    except:
        # HUNT-588: bare except (HUNT-36); the plan
        # write above already landed, the overlay
        # rebuild is best effort.
        pass
    return None


def sync_target_plan_drop_temp(temp):
    """Follow a direct TargetDropTempF write into a
    stored target plan (HUNT-571, polish round 80).
    Quick Stage and the config form write the scalar
    member, but build_document stores target.points
    from the plan and target.dropTempF from the scalar,
    so staging a new drop temp over a designed plan
    saved a document whose plan still ended at the old
    temp, and the plan line never moved. When a valid
    plan is stored, its last point takes the new temp
    through set_target_plan, times preserved; with no
    stored plan the legacy points already end at the
    scalar and nothing is materialized. Returns True
    when the workspace is consistent after the call
    (synced, already equal, or no stored plan), False
    when the plan validator refuses the temp (outside
    50 to 500 F): the caller then refuses or drops the
    scalar write rather than leave the two apart."""
    if isinstance(temp, bool) or not _finite(temp):
        return False
    pts = _stored_target_plan()
    if pts is None:
        return True
    if pts[-1][1] == float(temp):
        return True
    pts[-1] = (pts[-1][0], float(temp))
    return set_target_plan(pts) is None


def sync_target_plan_charge_temp(temp):
    """Follow a direct TargetChargeTempF write into a
    stored target plan's first point (HUNT-579, polish
    round 81), the sync_target_plan_drop_temp sibling.
    Returns True when consistent after the call, False
    when the plan validator refuses the temp."""
    if isinstance(temp, bool) or not _finite(temp):
        return False
    pts = _stored_target_plan()
    if pts is None:
        return True
    if pts[0][1] == float(temp):
        return True
    pts[0] = (pts[0][0], float(temp))
    return set_target_plan(pts) is None


def sync_target_plan_drop_sec(sec):
    """Follow a direct TargetDropSec write into a
    stored target plan's last point time (HUNT-579),
    the sync_target_plan_drop_temp sibling. A second
    that breaks strictly increasing times is refused
    by the plan validator and returns False."""
    if isinstance(sec, bool) or not _finite(sec):
        return False
    pts = _stored_target_plan()
    if pts is None:
        return True
    if int(pts[-1][0]) == int(float(sec)):
        return True
    pts[-1] = (float(sec), pts[-1][1])
    return set_target_plan(pts) is None


def _sync_target_plan_middle(index, sec, temp):
    """Follow a Dry End or FC scalar into a stored
    four point plan's middle point (HUNT-579). Other
    plan lengths have no dry or FC point to sync: the
    scalars are then suggestion thresholds only and
    this returns True without touching the plan."""
    pts = _stored_target_plan()
    if pts is None or len(pts) != 4:
        return True
    t, v = pts[index]
    if sec is not None:
        t = float(sec)
    if temp is not None:
        v = float(temp)
    if pts[index] == (t, v):
        return True
    pts[index] = (t, v)
    return set_target_plan(pts) is None


# HUNT-579: the seven SettingsTargets scalars and the
# ranges the backup spec already enforces for them
# (SETTINGS_BACKUP_SPEC): temps 50 to 500 F, times 0
# to 7200 sec. The fields used to be direct
# bidirectional tag bindings with no bounds, so an
# edit wrote the scalar alone and left a stored plan
# (and the next saved document) disagreeing with it,
# and a junk value saved invalid legacy points.
TARGET_SCALAR_RANGES = {
    'TargetChargeTempF': (50.0, 500.0, 'Charge temp', 'F'),
    'TargetDryEndSec': (0, 7200, 'Dry end time', 'sec'),
    'TargetDryEndTempF': (50.0, 500.0, 'Dry end temp', 'F'),
    'TargetFCSec': (0, 7200, 'First crack time', 'sec'),
    'TargetFCTempF': (50.0, 500.0, 'First crack temp', 'F'),
    'TargetDropSec': (0, 7200, 'Drop time', 'sec'),
    'TargetDropTempF': (50.0, 500.0, 'Drop temp', 'F')}


def _legacy_target_violation(vals, edited=None):
    """First invalid legacy target member as
    (member, label) or None (HUNT-603): ranges first,
    then ordering, so a refusal names the field that
    is actually wrong, not the field being edited."""
    for member in ('TargetChargeTempF', 'TargetDryEndSec',
                   'TargetDryEndTempF', 'TargetFCSec',
                   'TargetFCTempF', 'TargetDropSec',
                   'TargetDropTempF'):
        lo, hi, label, _unit = TARGET_SCALAR_RANGES[member]
        v = vals.get(member)
        if isinstance(v, bool) or not _finite(v) \
                or float(v) < lo or float(v) > hi \
                or (member.endswith('Sec')
                    and float(v) != int(float(v))):
            return (member, label)
    if float(vals['TargetDryEndSec']) <= 0:
        return ('TargetDryEndSec', 'Dry end time')
    if float(vals['TargetFCSec']) <= float(
            vals['TargetDryEndSec']):
        return (edited, TARGET_SCALAR_RANGES[edited][2]) \
            if edited in ('TargetDryEndSec',
                          'TargetFCSec') else \
            ('TargetDryEndSec', 'Dry end time')
    if float(vals['TargetDropSec']) <= float(
            vals['TargetFCSec']):
        return (edited, TARGET_SCALAR_RANGES[edited][2]) \
            if edited in ('TargetFCSec',
                          'TargetDropSec') else \
            ('TargetFCSec', 'First crack time')
    return None


def target_scalar_submit(self, member, value,
                         previous='__unset__'):
    """SettingsTargets scalar edit (HUNT-579, widened
    HUNT-591/600/603 polish round 82). Range checked
    by name, synced into a stored plan, and the scalar
    tag always writes after a successful sync (the
    four point middles used to move only the plan).
    An edit equal to the scalar heals a diverged plan
    toward the scalar instead of echoing past it. An
    invalid stored plan JSON clears and rebuilds from
    the legacy scalars. With no stored plan the legacy
    set validates together and a refusal names the
    actually invalid field. Fractional seconds refuse
    by name. Returns True when the value stands."""
    spec = TARGET_SCALAR_RANGES.get(member)
    if spec is None:
        return False
    lo, hi, label, unit = spec

    def _refuse(msg):
        try:
            self.view.custom.targetPlanNote = msg
            self.view.custom.targetPlanDs = \
                target_plan_dataset()
            self.view.custom.targetPlanCount = len(
                target_plan_points())
        except:
            pass
        show_toast(self, msg, 'warning')
        return False

    def _done():
        try:
            self.view.custom.targetPlanDs = \
                target_plan_dataset()
            self.view.custom.targetPlanCount = len(
                target_plan_points())
            self.view.custom.targetPlanNote = (
                '%s set to %s %s.' % (label, v, unit))
        except:
            pass
        return True

    if isinstance(value, bool) \
            or isinstance(value, basestring) \
            or not _finite(value):
        return _refuse(
            '%s must be a number between %s and %s %s. '
            'Nothing changed.' % (label, lo, hi, unit))
    v = float(value)
    if v < lo or v > hi:
        return _refuse(
            '%s must be between %s and %s %s. '
            'Nothing changed.' % (label, lo, hi, unit))
    if member.endswith('Sec'):
        if v != int(v):
            return _refuse(
                '%s must be a whole number of seconds. '
                'Nothing changed.' % label)
        v = int(v)
    # HUNT-603: an invalid stored plan clears here so
    # the legacy scalars rebuild the plan honestly.
    _raw_plan = read_members(
        ['TargetPlanJson'])['TargetPlanJson']
    pts = _stored_target_plan()
    if _raw_plan and pts is None:
        write_members([('TargetPlanJson', '')])
    current = read_members([member])[member]
    # A pure binding echo (scalar and plan already
    # agree) stays silent; only a diverged echo heals
    # and notes it (HUNT-603).
    if _finite(current) and float(current) == float(v):
        # Binding load echo: previous is None or the
        # component default 0, never a displayed scalar
        # (every range starts above 0). Healing a load
        # echo stomps diverged scalars through
        # set_target_plan; a user re-entry carries the
        # displayed value as previous and still heals.
        if previous is None or previous == 0:
            return True
        if pts is None:
            _vals = read_members(
                list(TARGET_SCALAR_RANGES.keys()))
            if _legacy_target_violation(_vals) is None:
                return True
        else:
            _agree = {
                'TargetChargeTempF': pts[0][1],
                'TargetDropSec': pts[-1][0],
                'TargetDropTempF': pts[-1][1]}
            if len(pts) == 4:
                _agree.update({
                    'TargetDryEndSec': pts[1][0],
                    'TargetDryEndTempF': pts[1][1],
                    'TargetFCSec': pts[2][0],
                    'TargetFCTempF': pts[2][1]})
            if member not in _agree \
                    or float(_agree[member]) == float(v):
                return True
    # Load echo guard: a field binding refresh can fire
    # onChange with the stale plan value and no previous
    # value; healing then would revert a scalar written
    # outside the view. A real edit carries a previous.
    if pts is not None and previous is None:
        _agree = {
            'TargetChargeTempF': pts[0][1],
            'TargetDropSec': pts[-1][0],
            'TargetDropTempF': pts[-1][1]}
        if len(pts) == 4:
            _agree.update({
                'TargetDryEndSec': pts[1][0],
                'TargetDryEndTempF': pts[1][1],
                'TargetFCSec': pts[2][0],
                'TargetFCTempF': pts[2][1]})
        if member in _agree \
                and float(_agree[member]) == float(v) \
                and _finite(current) \
                and float(current) != float(v):
            return True
    if pts is not None:
        if member == 'TargetChargeTempF':
            ok = sync_target_plan_charge_temp(v)
        elif member == 'TargetDropTempF':
            ok = sync_target_plan_drop_temp(v)
        elif member == 'TargetDropSec':
            ok = sync_target_plan_drop_sec(v)
        elif member == 'TargetDryEndSec':
            ok = _sync_target_plan_middle(1, v, None)
        elif member == 'TargetDryEndTempF':
            ok = _sync_target_plan_middle(1, None, v)
        elif member == 'TargetFCSec':
            ok = _sync_target_plan_middle(2, v, None)
        else:
            ok = _sync_target_plan_middle(2, None, v)
        if not ok:
            return _refuse(
                '%s does not fit the target plan '
                '(times must increase, temps 50 to '
                '500 F). Nothing changed.' % label)
        # HUNT-591: the scalar always writes, middles
        # and heal-equal edits included.
        write_members([(member, v)])
        return _done()
    vals = read_members(list(TARGET_SCALAR_RANGES.keys()))
    vals[member] = v
    bad = _legacy_target_violation(vals, member)
    if bad is not None:
        if bad[0] == member:
            return _refuse(
                '%s does not fit the target plan '
                '(times must increase, temps 50 to '
                '500 F). Nothing changed.' % label)
        return _refuse(
            '%s is outside the target plan range or '
            'order. Fix %s first; nothing changed.'
            % (bad[1], bad[1]))
    write_members([(member, v)])
    try:
        build_overlays()
    except:
        pass
    return _done()



def source_endpoint_submit(self, kind, value):
    """SettingsRoaster endpoint edit (HUNT-585, polish
    round 81): the WebSocket and MQTT fields are read
    only bindings whose onChange lands here. The
    WebSocket field used to write Sources/WebSocket/
    WsUrl directly while nothing wrote the WsUrl
    member, so the config form submit mirrored the
    stale member back over the real Pico endpoint.
    An edit now writes every copy at once: the member,
    the source WsUrl and the Address summary. MQTT
    broker and topic edits likewise refresh the Mqtt
    Address the Active source line reads. An edit
    equal to the stored value is the binding echo."""
    text = value if isinstance(value, basestring) else ''
    if kind == 'websocket':
        current = system.tag.readBlocking(
            [B + '/Sources/WebSocket/WsUrl'])[0].value
        if text == (current or ''):
            # Still heal a diverged member or Address.
            member = read_members(['WsUrl'])['WsUrl'] or ''
            addr = system.tag.readBlocking(
                [B + '/Sources/WebSocket/Address'])[0].value
            if member == text and (addr or '') == text:
                return True
        write_members([('WsUrl', text)])
        system.tag.writeBlocking(
            [B + '/Sources/WebSocket/WsUrl',
             B + '/Sources/WebSocket/Address'],
            [text, text])
        return True
    if kind in ('mqtt-broker', 'mqtt-topic'):
        broker = system.tag.readBlocking(
            [B + '/Sources/Mqtt/BrokerUrl'])[0].value or ''
        topic = system.tag.readBlocking(
            [B + '/Sources/Mqtt/Topic'])[0].value or ''
        if kind == 'mqtt-broker':
            broker = text
        else:
            topic = text
        address = (broker + ' ' + topic).strip()
        system.tag.writeBlocking(
            [B + '/Sources/Mqtt/BrokerUrl',
             B + '/Sources/Mqtt/Topic',
             B + '/Sources/Mqtt/Address'],
            [broker, topic, address])
        return True
    return False


def target_plan_dataset():
    rows = []
    for i, (t, v) in enumerate(target_plan_points()):
        rows.append([i, int(t),
                     '%d:%02d' % (int(t) // 60, int(t) % 60), v])
    return system.dataset.toDataSet(TARGET_PLAN_COLS, rows)


def _target_editor_paths():
    return [TARGET_EDITOR + '/' + f
            for f in ('Idx', 'TimeSec', 'TempF')]


def target_editor_load(self, idx):
    pts = target_plan_points()
    idx = max(0, min(int(idx), len(pts) - 1))
    t, v = pts[idx]
    system.tag.writeBlocking(_target_editor_paths(),
                             [idx, int(t), float(v)])
    self.view.custom.targetPlanDs = target_plan_dataset()
    self.view.custom.targetPlanCount = len(pts)


def target_editor_load_idx(self):
    idx = system.tag.readBlocking(
        [TARGET_EDITOR + '/Idx'])[0].value
    target_editor_load(self, int(idx or 0))


def _target_editor_values():
    vals = system.tag.readBlocking(_target_editor_paths())
    return (int(vals[0].value or 0), int(vals[1].value or 0),
            float(vals[2].value or 0.0))


def _target_note(self, msg):
    self.view.custom.targetPlanNote = msg
    self.view.custom.targetPlanDs = target_plan_dataset()
    self.view.custom.targetPlanCount = len(target_plan_points())


def target_editor_save(self):
    """Save the editor values over the selected plan point."""
    idx, sec, temp = _target_editor_values()
    pts = target_plan_points()
    if idx < 0 or idx >= len(pts):
        _target_note(self, 'Pick a point to edit first.')
        return
    pts[idx] = (float(sec), float(temp))
    err = set_target_plan(pts)
    _target_note(self, err if err else
                 'Saved target point %d: %d sec, %.0f F.'
                 % (idx + 1, sec, temp))


def target_editor_add(self):
    """Append the editor values as a new last plan point. The
    time must be after the current last point (validation in
    set_target_plan rejects it otherwise, with the note)."""
    _idx, sec, temp = _target_editor_values()
    pts = target_plan_points()
    pts.append((float(sec), float(temp)))
    err = set_target_plan(pts)
    if err:
        _target_note(self, err)
    else:
        target_editor_load(self, len(pts) - 1)
        _target_note(self, 'Added target point %d: %d sec, '
                     '%.0f F.' % (len(pts), sec, temp))


def target_editor_delete(self):
    """Delete the selected plan point. The charge point (index
    0) anchors the plan and cannot be deleted."""
    idx, _sec, _temp = _target_editor_values()
    pts = target_plan_points()
    if idx <= 0:
        _target_note(self, 'The charge point (point 1) anchors '
                     'the plan and cannot be deleted.')
        return
    if idx >= len(pts):
        _target_note(self, 'Pick a point to delete first.')
        return
    gone = pts.pop(idx)
    err = set_target_plan(pts)
    if err:
        _target_note(self, err)
    else:
        target_editor_load(self, min(idx, len(pts) - 1))
        _target_note(self, 'Deleted target point %d (%d sec).'
                     % (idx + 1, int(gone[0])))


def target_plan_reset(self):
    """Reset the plan to the legacy four points: clearing the
    JSON tag makes target_plan_points fall back to them."""
    write_members([('TargetPlanJson', '')])
    try:
        build_overlays()
    except:
        # HUNT-603: bare except (HUNT-36).
        pass
    target_editor_load(self, 0)
    _target_note(self, 'Plan reset to the four points from the '
                 'fields above.')


def targets_startup(self):
    self.view.custom.targetPlanDs = target_plan_dataset()
    self.view.custom.targetPlanCount = len(target_plan_points())
    target_editor_load(self, 0)


def update_plan_deviation(temp):
    """Deviation tile text (Tier 3 item 17): live BT minus the
    target plan interpolated at the elapsed seconds, over the
    variable length plan. Published on PlanDeviationText; the
    tile binds that tag. Two dashes outside a roast, the same
    contract the old four point view expression had."""
    vals = read_members(['State', 'StartTime'])
    if vals['State'] != 'Roasting' or vals['StartTime'] is None:
        text = '--'
    else:
        elapsed = elapsed_sec(vals['StartTime'])
        dev = float(temp) - _plan_at(target_plan_points(),
                                     float(elapsed))
        text = '%+.1f F' % dev
    cur = read_members(['PlanDeviationText'])['PlanDeviationText']
    if cur != text:
        write_members([('PlanDeviationText', text)])


# ------------------------------------------------------- between batch
# Between batch protocol, BT only subset (Tier 3 item 20,
# Artisan main.py calcBBPMetrics). The ET half is skipped:
# the SR800 has one bean temp probe.
#
# Window: from the previous roast DROP to the next CHARGE.
# drop() opens the window (first sample is the drop temp at
# t = 0); every BeanTempF change while the state is Dropped,
# Cooling or Complete stages a sample into BbpSamplesDS
# (t_offset_sec is float seconds since DROP, so the window
# keeps sub second resolution). The staging tags live outside
# the batch workspace (the Bbp folder plus the dataset tag),
# so the window survives Save Batch for the roast that just
# dropped. charge() closes the window: it appends the final
# sample at the charge temp and moment, computes the metrics,
# and stages them on the Bbp tags; batches.build_document
# writes them into the next batch document as its bbp
# subdocument at Save Batch. Reset discards the window and
# any staged metrics (documented decision above, in
# reset_batch): a reset workspace starts fresh.
#
# Metrics, all from the staged samples S = [(t, BT)]:
# - time_sec: t of the last sample minus t of the first (the
#   DROP to CHARGE duration).
# - bottom_temp_f: the minimum BT in S; the bottom is the
#   FIRST sample holding that minimum, at time t_b.
# - ror_in_f_min: the average slope from the first sample
#   (DROP) to the bottom, (bottom - BT at t_first) times 60
#   divided by (t_b - t_first); 0.0 when the bottom is the
#   first sample (no approach exists). HUNT-87: this used to
#   be the slope over the RoR delta span before the bottom;
#   Artisan calcBBPMetrics averages the whole leg, so it does
#   now too.
# - ror_out_f_min: the average slope from the bottom to the
#   last sample (CHARGE), (BT at t_last - bottom) times 60
#   divided by (t_last - t_b); 0.0 when the bottom is the
#   last sample.


def _bbp_read(members):
    qvs = system.tag.readBlocking(
        [BBP_ROOT + '/' + m for m in members])
    return dict((m, qvs[i].value) for i, m in enumerate(members))


def _bbp_write(pairs):
    system.tag.writeBlocking(
        [BBP_ROOT + '/' + m for m, _v in pairs],
        [v for _m, v in pairs])


def empty_bbp_dataset():
    return typed_empty_dataset(BBP_COLS, BBP_SEED)


def bbp_samples():
    """Staged between batch samples as [(t_sec, tempF)] with
    float seconds since DROP, oldest first."""
    ds = system.tag.readBlocking([BBP_DS])[0].value
    out = []
    if ds is None:
        return out
    for r in range(ds.rowCount):
        t = ds.getValueAt(r, 't_offset_sec')
        v = ds.getValueAt(r, 'bean_temp_f')
        if t is not None and v is not None:
            out.append((float(t), float(v)))
    out.sort()
    return out


def _bbp_start_window():
    now = system.date.now()
    temp = read_members(['BeanTempF'])['BeanTempF']
    # Only the window state is (re)started here. The staged
    # metrics are NOT cleared: they belong to the batch that
    # is running now (finalized at its CHARGE) and must
    # survive until its Save Batch, which consumes them
    # (bbp_clear_staged). This window is for the NEXT batch.
    _bbp_write([('SampleCount', 1),
                ('DropMs', float(now.getTime())),
                ('WindowActive', True)])
    ds = empty_bbp_dataset()
    ds = system.dataset.addRow(ds, [0.0, now, float(temp or 0.0)])
    system.tag.writeBlocking([BBP_DS], [ds])


def _bbp_close_window():
    """Close the open between batch window without
    touching the staged metrics (HUNT-471): Undo Drop
    returns the workspace to Roasting, so the window
    Drop opened describes a cooling that did not happen
    and its samples go, while the staged metrics belong
    to the running batch (finalized at its Charge) and
    must survive until its Save Batch, the
    _bbp_start_window distinction. The next real Drop
    opens a fresh window."""
    _bbp_write([('WindowActive', False), ('DropMs', 0.0),
                ('SampleCount', 0)])
    system.tag.writeBlocking([BBP_DS],
                             [empty_bbp_dataset()])


def _bbp_capture(temp, now, now_ms):
    vals = _bbp_read(['WindowActive', 'DropMs'])
    if not vals['WindowActive'] or not vals['DropMs']:
        return
    state = read_members(['State'])['State']
    # HUNT-568 (polish round 79): Idle joins the
    # capture states. A Quick Stage at Complete moves
    # the workspace to Idle for the next roast while
    # the between-batch window stays open (the Charge
    # from Complete precedent), and the window's
    # samples must keep accruing until that Charge
    # finalizes them; an open window at Idle exists
    # only through that transition, because every
    # reset route clears the window with the state.
    if state not in ('Dropped', 'Cooling', 'Complete',
                     'Idle'):
        return
    t = (now_ms - float(vals['DropMs'])) / 1000.0
    if t < 0:
        return
    ds = system.tag.readBlocking([BBP_DS])[0].value
    if ds is None or ds.rowCount == 0:
        ds = empty_bbp_dataset()
    if ds.rowCount > 0:
        last_t = ds.getValueAt(ds.rowCount - 1, 't_offset_sec')
        last_bt = ds.getValueAt(ds.rowCount - 1, 'bean_temp_f')
        if (last_t is not None and int(float(last_t)) == int(t)
                and last_bt is not None
                and abs(float(last_bt) - float(temp)) < 0.05):
            return
    ds = system.dataset.addRow(ds, [float(t), now, float(temp)])
    system.tag.writeBlocking([BBP_DS], [ds])
    _bbp_write([('SampleCount', ds.rowCount)])


def bbp_compute(points):
    """The four BBP metrics from staged samples (definitions
    in the section note), or None when the window cannot
    support them (fewer than 2 samples or no duration).
    HUNT-87: the RoRs used to be span slopes (the last 20 s
    before the bottom and the first 20 s after it). Artisan
    calcBBPMetrics and the profile quality BBP report compute
    both as full-leg averages over the whole leg, so that is
    what these are now: ror_in is the average slope from the
    first sample (DROP) to the bottom, ror_out from the bottom
    to the last sample (CHARGE). On a realistic cool-down the
    two definitions differ by an order of magnitude (a 415 F
    drop to a 180 F bottom at 120 s reads -117.5 F/min as a
    full-leg average, about -30 as a 20 s span slope)."""
    if len(points) < 2:
        return None
    t_first = points[0][0]
    t_last = points[-1][0]
    if t_last <= t_first:
        return None
    # HUNT-97: the bottom search used to run over every sample
    # including the last one (the CHARGE sample finalize
    # appends) and kept the EARLIEST sample holding the
    # minimum. Artisan finds the BBP bottom with findTPint
    # over a fake timeindex whose CHARGE index caps the scan,
    # so the scan runs over the samples BEFORE charge and
    # scans backward with a strict less-than, keeping the
    # LATEST tied sample. The search below mirrors that:
    # points[:-1] (everything before the charge sample),
    # latest tied minimum. On a flat-bottomed window the old
    # form put the bottom at the first sample; Artisan puts
    # it at the last sample before charge, and the two RoR
    # legs change with it.
    search = points[:-1]
    bottom = min(v for _t, v in search)
    t_b = [t for t, v in search if v == bottom][-1]
    if t_b > t_first:
        ror_in = ((bottom - points[0][1]) * 60.0
                  / (t_b - t_first))
    else:
        ror_in = 0.0
    if t_last > t_b:
        ror_out = ((points[-1][1] - bottom) * 60.0
                   / (t_last - t_b))
    else:
        ror_out = 0.0
    return {'time_sec': t_last - t_first,
            'bottom_temp_f': bottom,
            'bottom_sec': t_b,
            'ror_in_f_min': ror_in,
            'ror_out_f_min': ror_out}


def _bbp_finalize_charge():
    """Close the window at CHARGE: append the final sample,
    compute the metrics and stage them for the batch document.
    With no open window, stale staged metrics are cleared so a
    later save can never inherit an old window."""
    vals = _bbp_read(['WindowActive'])
    if not vals['WindowActive']:
        _bbp_write([('HasMetrics', False), ('TimeSec', 0.0),
                    ('BottomTempF', 0.0), ('BottomSec', 0.0),
                    ('RorInFMin', 0.0), ('RorOutFMin', 0.0),
                    ('SampleCount', 0)])
        return None
    now = system.date.now()
    temp = read_members(['BeanTempF'])['BeanTempF']
    try:
        _bbp_capture(float(temp or 0.0), now, long(now.getTime()))
    except Exception:
        pass
    points = bbp_samples()
    metrics = bbp_compute(points)
    _bbp_write([('WindowActive', False),
                ('SampleCount', len(points))])
    system.tag.writeBlocking([BBP_DS], [empty_bbp_dataset()])
    if metrics is None:
        _bbp_write([('HasMetrics', False)])
        return None
    _bbp_write([('HasMetrics', True),
                ('TimeSec', float(metrics['time_sec'])),
                ('BottomTempF', float(metrics['bottom_temp_f'])),
                ('BottomSec', float(metrics['bottom_sec'])),
                ('RorInFMin', float(metrics['ror_in_f_min'])),
                ('RorOutFMin', float(metrics['ror_out_f_min']))])
    return metrics


def _bbp_clear_all():
    _bbp_write([('WindowActive', False), ('DropMs', 0.0),
                ('HasMetrics', False), ('TimeSec', 0.0),
                ('BottomTempF', 0.0), ('BottomSec', 0.0),
                ('RorInFMin', 0.0), ('RorOutFMin', 0.0),
                ('SampleCount', 0)])
    system.tag.writeBlocking([BBP_DS], [empty_bbp_dataset()])


def bbp_clear_staged():
    """Consume the staged metrics after a successful save:
    they have been written into that batch document, and a
    later save must never inherit them. The open window and
    its samples are untouched (they belong to the next
    batch). Called by roastery.batches.save_current_batch."""
    _bbp_write([('HasMetrics', False), ('TimeSec', 0.0),
                ('BottomTempF', 0.0), ('BottomSec', 0.0),
                ('RorInFMin', 0.0), ('RorOutFMin', 0.0)])


def bbp_staged_metrics():
    """The staged BBP metrics for the batch document, as the
    five value bbp subdocument, or None when no window was
    finalized at this batch charge. HUNT-98: the subdocument
    used to carry only four values; BottomSec was computed,
    staged on the tag and then dropped here, so a saved
    batch lost when its bottom happened (Artisan's BBP
    report prints the begin to bottom time beside the bottom
    temp). The staged BottomSec rides into the document now."""
    vals = _bbp_read(['HasMetrics', 'TimeSec', 'BottomTempF',
                      'BottomSec', 'RorInFMin', 'RorOutFMin'])
    if not vals['HasMetrics']:
        return None
    return {'time_sec': float(vals['TimeSec'] or 0.0),
            'bottom_temp_f': float(vals['BottomTempF'] or 0.0),
            'bottom_sec': float(vals['BottomSec'] or 0.0),
            'ror_in_f_min': float(vals['RorInFMin'] or 0.0),
            'ror_out_f_min': float(vals['RorOutFMin'] or 0.0)}


# ---------------------------------------------------------------- forms

def coerce(member, value):
    """Form payloads carry numbers as strings; coerce per member.
    HUNT-542 (polish round 77): the text branch was
    str(value), which byte encodes a unicode name in
    Jython, so an accented bean name staged through
    Quick Stage, the config form, the editor or Roast
    Again stored as mojibake. Text stays unicode; a
    byte string decodes as UTF-8, the _toast_text rule."""
    if member in FORM_BOOLS:
        if isinstance(value, bool):
            return value
        return unicode(value).strip().lower() in (
            'true', '1', 'yes', 'on')
    if member in FORM_INTS:
        return int(float(value))
    if member in FORM_FLOATS:
        return float(value)
    if isinstance(value, unicode):
        return value
    if isinstance(value, str):
        try:
            return value.decode('utf-8')
        except:
            return value.decode('latin-1')
    return unicode(value)


PERCENT_FORM_FIELDS = ('MoisturePct', 'RoastedMoisturePct',
                       'AmbientHumidityPct')


def clamp_form_value(member, value):
    """Numeric guards for form writes (HUNT-146, polish
    round 20). The slide over editor has clamped negative
    entries for the nonneg fields since HUNT-129, but the
    live Config popup (config_submit, the form actually
    used during a roast) wrote its payload verbatim, so a
    -500 g charge weight or a 250 percent moisture went
    straight to the CurrentBatch tags and into the saved
    document. Percent members also cap at 100 on both
    paths: a percent over 100 is a typo, and the loss math
    stored it verbatim. Returns the value clamped;
    anything non-numeric passes through untouched."""
    try:
        v = float(value)
    except Exception:
        return value
    # HUNT-163 (polish round 22): a non-finite entry
    # (nan or inf typed into a field) reached the clamps
    # below, whose comparisons are NaN blind in opposite
    # directions per branch (a NaN moisture came back as
    # 100.0, a NaN charge weight as 0.0). The editor
    # path refuses non-finite values outright; here the
    # neutral reading is 0, the unset value.
    if v != v or v in (float('inf'), float('-inf')):
        if member in FORM_INTS:
            return 0
        if member in FORM_FLOATS:
            return 0.0
        return value
    if member in PERCENT_FORM_FIELDS:
        v = max(0.0, min(100.0, v))
    elif member == 'HarvestYear' or (
            member in FORM_FLOATS and member not in
            ('AmbientTempF', 'GreensTempF')):
        v = max(0.0, v)
    elif member in FORM_INTS:
        # No field clamp of its own (RoasterHeating);
        # the Int4 cap below still applies.
        pass
    else:
        return value
    if member in FORM_INTS:
        # HUNT-296 (polish round 45): cap at the range
        # of the Int4 member tags. An oversized int
        # passed every clamp above (a stored harvest
        # year of 1e30, templated by Roast Again) and
        # then failed the Int4 tag write, which
        # writeBlocking reports only in the quality
        # codes no caller reads: the member silently
        # kept its old value behind a success toast.
        # Capped to the tag's own range, the clamped
        # write lands like every other clamped value.
        v = max(-2147483648.0, min(2147483647.0, v))
        return int(v)
    if member in FORM_FLOATS:
        return float(v)
    return value


def config_form_data():
    """Prefill payload for the Config popup metadata form."""
    vals = read_members(FORM_MEMBERS)
    data = {}
    for m in FORM_MEMBERS:
        v = vals[m]
        if v is None:
            v = (False if m in FORM_BOOLS else
                 0 if m in FORM_INTS else (0.0 if m in FORM_FLOATS else ''))
        else:
            v = coerce(m, v)
        data[m] = v
    return data


def config_submit(self, event):
    """Config popup form submit: coerce the payload onto the batch
    tags and mirror the WebSocket URL into the WebSocket source."""
    paths = []
    values = []
    dropped = []
    # HUNT-444 (polish round 63): the workspace bean name,
    # read before any write lands, for the Roast Again
    # staging clear after the writes below. The full
    # Settings form is a staging path just like Quick
    # Stage, and HUNT-439's clear was only wired into
    # quick_stage_submit, so a bean change here left the
    # MetaCard pairing the new bean with the Roast Again
    # source batch's outcome line.
    current_bean = read_members(['BeanName'])['BeanName']
    # HUNT-592 (polish round 82): standing descriptive
    # values, read before any write, so a bean change
    # can tell an untouched form field (still holding
    # the previous bean value) from an explicit edit.
    _descriptive = (QUICK_STAGE_CLEAR_ON_BEAN_CHANGE
                    + QUICK_STAGE_ZERO_ON_BEAN_CHANGE
                    + ('HarvestYear',))
    _standing = read_members(list(_descriptive))
    submitted_bean = []
    for k in FORM_MEMBERS:
        if k not in event:
            continue
        v = event[k]
        if v is None:
            continue
        try:
            v = coerce(k, v)
        except Exception:
            # HUNT-308 (polish round 47): a value coerce
            # cannot read at all (a mistyped harvest year,
            # a '1e999' whose infinity makes int() raise)
            # was skipped in silence while the submit still
            # announced 'Batch details saved.', so the field
            # kept its old value behind a success message
            # and the stale value rode into the next saved
            # batch document. The readable writes still
            # land; the dropped fields are named in the
            # saved note and the toast instead.
            dropped.append(k)
            continue
        # HUNT-146: the editor's numeric guards, applied
        # here too (see clamp_form_value).
        v = clamp_form_value(k, v)
        paths.append(path(k))
        values.append(v)
        if k == 'BeanName':
            submitted_bean.append(v)
    # HUNT-571 (polish round 80): a TargetDropTempF
    # correction (the Complete metadata correction
    # included) follows into a stored target plan's
    # last point, so the saved document's target.points
    # and target.dropTempF agree. The sync runs before
    # the write below: a temp the plan validator
    # refuses (outside 50 to 500 F, which the form's
    # 200 to 500 range allows) drops this field by
    # name through the HUNT-308 note instead of landing
    # a scalar the plan contradicts. With no stored
    # plan the sync is a no-op and the scalar lands.
    # HUNT-592: a fold different bean change carries
    # or clears descriptive members exactly like
    # Quick Stage. A payload field still holding the
    # previous bean standing value is untouched and
    # takes the carry or clear; a field the user
    # explicitly edited in this submit wins.
    _carry_note = ''
    if submitted_bean and bean_identity_key(
            submitted_bean[0]) != bean_identity_key(
                current_bean):
        _carry, _sources = _bean_carry(submitted_bean[0])
        _want = {}
        for _m in QUICK_STAGE_CLEAR_ON_BEAN_CHANGE:
            _want[_m] = _carry[_m] if _carry \
                and _m in _carry else ''
        for _m in QUICK_STAGE_ZERO_ON_BEAN_CHANGE:
            _want[_m] = _carry[_m] if _carry \
                and _m in _carry else 0.0
        if _carry and 'HarvestYear' in _carry:
            _want['HarvestYear'] = _carry['HarvestYear']
        elif _standing.get('HarvestYear') != 2025:
            # The standing year was the previous
            # bean's, not the default; it clears.
            _want['HarvestYear'] = 0
        for _m, _v in _want.items():
            _p = path(_m)
            if _p in paths:
                _i = paths.index(_p)
                _cur = _standing.get(_m)
                _same = values[_i] == _cur or (
                    _finite(values[_i])
                    and _finite(_cur)
                    and float(values[_i]) == float(_cur))
                if _same:
                    values[_i] = _v
            else:
                paths.append(_p)
                values.append(_v)
        if _sources:
            _carry_note = ' ' + _carry_source_text(
                _sources)
    if path('TargetDropTempF') in paths:
        _i = paths.index(path('TargetDropTempF'))
        # HUNT-601: one 500 F cap on every path, plan
        # or no plan; the field drops by name.
        if not _finite(values[_i]) or not (
                50.0 <= float(values[_i]) <= 500.0) \
                or not sync_target_plan_drop_temp(
                    values[_i]):
            paths.pop(_i)
            values.pop(_i)
            dropped.append('TargetDropTempF')
    if paths:
        system.tag.writeBlocking(paths, values)
    if submitted_bean:
        # HUNT-444: the quick_stage_submit comparison
        # shape (HUNT-439): the submitted name against
        # the pre-submit workspace name, stripped on
        # both sides. A changed bean supersedes a Roast
        # Again staging; a charge-only submit (no
        # BeanName in the payload) never reaches here
        # and keeps the staging, as before.
        new_bean = submitted_bean[0]
        # HUNT-592: fold compare, so a case only
        # change keeps the Roast Again outcome.
        bean_changed = bean_identity_key(
            new_bean) != bean_identity_key(current_bean)
        if bean_changed:
            clear_roast_again_outcome()
    # HUNT-585 (polish round 81): no WsUrl mirror here.
    # The SettingsRoaster field writes the member, the
    # source WsUrl and the Address together through
    # source_endpoint_submit; mirroring the member on
    # every config submit reverted a real Pico
    # endpoint edited there back to the stale member
    # default. The source is the truth; heal the
    # member and Address from it instead.
    _ws_src = system.tag.readBlocking(
        [B + '/Sources/WebSocket/WsUrl'])[0].value or ''
    if (read_members(['WsUrl'])['WsUrl'] or '') != _ws_src:
        write_members([('WsUrl', _ws_src)])
    system.tag.writeBlocking(
        [B + '/Sources/WebSocket/Address'], [_ws_src])
    if dropped:
        # HUNT-371 (polish round 53): the dropped fields
        # are named by their form labels, not the raw
        # member names, and the sentence agrees in number
        # when more than one field dropped.
        names = [form_label(k) for k in dropped]
        if len(names) == 1:
            note = ('Saved, but %s did not read as a valid '
                    'value and kept the previous setting.'
                    % names[0])
        else:
            note = ('Saved, but these fields did not read '
                    'as valid values and kept the previous '
                    'settings: %s.' % ', '.join(names))
        self.view.custom.formSaved = note
        show_toast(self, note, 'warning')
    else:
        self.view.custom.formSaved = (
            'Batch details saved.' + _carry_note)
        show_toast(self, 'Batch details saved'
                   + _carry_note, 'success')


# ---------------------------------------------------------------- session

# ------------------------------------------------------- quick stage
# HUNT-433 (polish round 61): staging the next roast's
# bean used to mean leaving the Roast page for the
# full 45 member Settings form (the MetaCard Edit
# button navigates to /settings). The per roast
# decisions are three: the bean, the charge weight,
# and the target drop temp (it drives the drop
# approaching alarm). Quick Stage is a right dock on
# the Roast page with a three field form over exactly
# those members, submitting through the same coerce
# and clamp machinery as config_submit (whose skip
# absent rule makes a subset payload a supported
# shape). Everything else stays Edit's job. Artisan
# has no equivalent (its only route is the full Roast
# Properties dialog); the divergence is deliberate,
# for the phone as remote workflow, and the
# schedule_roast staging (bean + charge weight only)
# is the in app precedent that those fields alone are
# a complete staging write.

QUICK_STAGE_MEMBERS = ('BeanName', 'ChargeWeightG',
                       'TargetDropTempF')
# The previous bean's descriptive green side members,
# cleared when a stage changes the bean: without the
# clear, a two field stage silently attached the old
# bean's origin, farm and moisture to the new name,
# and build_document saved the false metadata.
# HUNT-583 (polish round 81): RoastTitle and
# RoastLevel join the clear. The title is the
# previous roast's own name; RoastLevel is judged a
# per bean intention, not a standing target like
# TargetDropTempF, so a different bean starts with
# no level (Roast Again, same bean, still copies it,
# and a reset keeps it as between batch setup).
QUICK_STAGE_CLEAR_ON_BEAN_CHANGE = (
    'Origin', 'Region', 'Farm', 'Altitude', 'Variety',
    'Process', 'RoastTitle', 'RoastLevel')
# HUNT-438 (polish round 62): the numeric green side
# members cleared the same way (zeroed, the unset
# reading, like MoisturePct and DensityGL below).
# HarvestYear and the bean size range are properties
# of the green bean, not of the roast, and round 61's
# enumerated set missed them: a staged 2024 harvest
# year and 15/18 mm sizes rode into the new bean's
# saved document, the HUNT-369 hazard in numeric form.
# HUNT-574 (polish round 80): VolumeInMl joins the set
# (the schedule Roast shares this tuple). The green
# volume is a property of the previous bean's charge,
# but the enumerated tuple missed it, so staging a
# different bean kept it and the next save computed
# volume gain and green density from the old bean's
# volume.
# HUNT-583: GreensTempF zeroes on a bean change; it
# is a per roast measurement that feeds the drying
# gain and RoR math, never a bean property to carry.
QUICK_STAGE_ZERO_ON_BEAN_CHANGE = (
    'MoisturePct', 'DensityGL', 'BeanSizeMinMm',
    'BeanSizeMaxMm', 'VolumeInMl', 'GreensTempF')


def quick_stage_form_data():
    """Prefill payload for the Quick Stage form: the
    config_form_data subset for the staged members."""
    data = config_form_data()
    return dict((m, data[m]) for m in QUICK_STAGE_MEMBERS)


def open_quick_stage(self):
    """MetaCard Stage button: open the quickStage dock.
    Refused while a roast is live, the new_roast /
    roast_again / schedule_roast guard: staging writes
    the shared workspace, and a second session can
    browse the Roast page mid roast. The button also
    disables outside Idle and Complete; this guard is
    the safety behind it."""
    state = read_members(['State'])['State']
    if state not in ('Idle', 'Complete'):
        show_toast(
            self,
            'A roast is in progress. Finish or reset it '
            'before staging the next one.', 'warning')
        return
    system.perspective.openDock('quickStage')
    system.perspective.sendMessage(
        'roastery-quickstage-open', {}, scope='session')


def quick_stage_refresh(self):
    """Refill the Quick Stage form from the workspace.
    Runs from the QuickStage view onStartup and from
    its 'roastery-quickstage-open' message handler:
    a docked view loads once per page, so onStartup
    alone goes stale after the first open (the
    BatchEdit editor_refresh lesson)."""
    root = self.getChild('QuickStageRoot')
    if root is None:
        root = self.view.getChild('QuickStageRoot')
    if root is None:
        return
    self.view.custom.stageNote = ''
    root.getChild('QuickStageForm').props.data = \
        quick_stage_form_data()


def bean_identity_key(name):
    """The bean identity fold (HUNT-564, polish round
    78): trimmed, NFC, case folded, sharp s folded,
    the batches._stock_key rule mirrored here because
    batches imports core. A case or normalization
    variant of the staged bean is the same bean, so
    Quick Stage and schedule Roast keep its
    descriptive metadata instead of clearing it as a
    bean change."""
    if not isinstance(name, basestring):
        return ''
    key = name.strip()
    try:
        import unicodedata
        key = unicodedata.normalize('NFC', key)
    except Exception:
        pass
    key = key.lower()
    try:
        key = key.replace(u'\u00df', u'ss')
        import unicodedata
        key = unicodedata.normalize('NFC', key)
    except Exception:
        pass
    return key


def _transition_complete_to_next():
    """Move a saved-clean Complete workspace to the
    next roast's Idle workspace (HUNT-568, polish
    round 79), the targeted transition Quick Stage
    runs before writing its staged pairs. The caller
    has passed guard_unsaved_finished, so nothing in
    the workspace is owed to the log: the finished
    roast is saved (or was never dropped), and what
    clears here is only its workspace shadow: state,
    charge identity, event stamps, result members,
    curve, log, live analytics and the undo staging
    tags, then the next untaken number (the HUNT-420
    rule Charge and Reset already follow).

    What deliberately survives is the between-batch
    setup Charge from Complete preserves, because
    staging then charging is that same flow with a
    form in the middle: the Fan and Heat levels
    (including a HUNT-569 preset stepped at
    Complete), the open between-batch window and any
    staged BBP metrics (Charge finalizes the window;
    _bbp_capture keeps sampling at Idle), the
    background ghost, the bean identity and
    descriptive members the staged pairs then
    overwrite or clear, the custom slot definitions,
    the target plan, and the simulator program
    (Charge aligns it; parking it here would jump
    the probe to the charge plateau inside the BBP
    window). reset_batch resets the Fan and Heat
    levels, clears the between-batch window and parks
    the simulator program (the ghost, bean identity,
    customs and target plan survive a reset too),
    which is right for Reset, New Roast and the
    schedule Roast (a fresh story) and wrong here.
    No press row records the transition: staging at
    Idle records none, and the next Charge opens the
    next attempt in the press log."""
    set_abort_armed(False)
    set_discard_unsaved_armed(False)
    _set_suggestion_at_drop('')
    _set_finish_from_state('')
    write_members([('State', 'Idle'), ('Mode', 'Off'),
                   ('StartTime', None),
                   ('ChargeTime', None),
                   ('ChargeTempF', 0.0),
                   ('RateOfRiseF', 0.0),
                   ('_RoRPrevTempF', 0.0),
                   ('_RoRPrevMs', 0),
                   ('_RoRLiveJson', '')])
    write_members([(m, _result_default(m))
                   for m in RESULT_MEMBERS])
    # HUNT-583: the next roast starts with no greens
    # temp or title from the finished one.
    write_members([('GreensTempF', 0.0),
                   ('RoastTitle', '')])
    _clear_events()
    _reset_live_analytics()
    clear_curve_samples()
    _clear_log()
    write_members([('PlanDeviationText', '--')])
    build_marks()
    update_dock_actions()
    _advance_number_if_taken()


def discard_finished_workspace():
    """Throw away the finished workspace roast for
    batches.discard_unsaved (HUNT-572, polish round
    80), preserving the between-batch setup the
    HUNT-568 transition preserves. Discard is the
    guard's remedy in the staging flow: Quick Stage
    refused, Discard Unsaved pressed, Quick Stage
    again, then Charge. The plain reset_batch it used
    to run destroyed the open between-batch window
    and its samples, the Fan and Heat preset stepped
    at Complete, and the deferred cooling seek (the
    simulator parked, so the window Drop deferred
    never opened), while the saved-clean staging path
    beside it preserved all three. The discard is
    still a reset in the press log and still clears a
    Roast Again staging, the two reset_batch duties
    the transition does not carry; everything else is
    the transition: Idle, results and stamps cleared,
    the number advanced only when taken (a dirty saved
    batch moves on, an unsaved whole batch's number is
    reused). reset_batch itself is unchanged for
    Reset, New Roast, Roast Again and the schedule."""
    record_press('Reset')
    clear_roast_again_outcome()
    _transition_complete_to_next()


def _carry_source_text(sources):
    """Truthful carry toast fragment (HUNT-593)."""
    if not sources:
        return ''
    if isinstance(sources, (int, float)):
        sources = [int(sources)]
    nums = [str(int(n)) for n in sources]
    if len(nums) == 1:
        return 'Details from batch %s.' % nums[0]
    return 'Details from batches %s.' % (
        ' and '.join([', '.join(nums[:-1]), nums[-1]])
        if len(nums) > 2 else ' and '.join(nums))


def _bean_carry(bean):
    try:
        import roastery.batches as _rb
        return _rb.latest_bean_metadata(bean)
    except:
        return (None, None)


def quick_stage_submit(self, event):
    """Quick Stage form submit: stage the bean, charge
    weight and target drop temp onto the workspace,
    through config_submit's coerce and clamp path."""
    # The state guard again at submit (open_quick_stage
    # guards the open): a dock left open in one session
    # must not stage over a roast another session has
    # since started.
    state = read_members(['State'])['State']
    if state not in ('Idle', 'Complete'):
        self.view.custom.stageNote = (
            'A roast is in progress. Finish or reset it '
            'before staging the next one.')
        return
    # HUNT-472 (polish round 67): Quick Stage stages the
    # NEXT roast, so at Complete with an unsaved finished
    # roast in the workspace a bean change rewrote that
    # roast's identity (and cleared its descriptive
    # members) before Save could record it. Refuse and
    # arm the Summary card's Discard Unsaved button; the
    # full metadata form stays the way to correct the
    # finished roast's own fields before saving.
    if guard_unsaved_finished(self, 'Quick Stage'):
        held = unsaved_finished_batch()
        if held and held.get('editorChanged'):
            # HUNT-537: name the editor side, not a
            # blanket not saved.
            self.view.custom.stageNote = (
                'Batch %s was changed in the Log '
                'editor since it was saved, and the '
                'workspace has changes too. Press '
                'Discard Unsaved on the Summary card '
                'to drop the workspace changes before '
                'staging the next roast.'
                % held['number'])
        elif held and held.get('dirty'):
            self.view.custom.stageNote = (
                'Batch %s has changes since it was '
                'saved. Save it from the Summary card, '
                'or press Discard Unsaved there, '
                'before staging the next roast.'
                % held['number'])
        else:
            self.view.custom.stageNote = (
                'Batch %s is finished but not saved. '
                'Save it from the Summary card, or '
                'press Discard Unsaved there, before '
                'staging the next roast.'
                % (held['number'] if held else '?'))
        return
    # HUNT-369's rule, the batches._bean_name_blank
    # check: a carried blank bean name refuses the
    # stage outright; the form's own required message
    # does not stop the submit.
    if 'BeanName' in event:
        v = event['BeanName']
        if not (isinstance(v, basestring) and v.strip()):
            self.view.custom.stageNote = (
                'Type the bean name to stage.')
            return
    pairs = []
    dropped = []
    for k in QUICK_STAGE_MEMBERS:
        if k not in event:
            continue
        v = event[k]
        if v is None:
            continue
        try:
            v = coerce(k, v)
        except Exception:
            # The HUNT-308 rule: a value coerce cannot
            # read is named in the note, never silently
            # dropped behind a success message.
            dropped.append(k)
            continue
        if k == 'BeanName' and isinstance(v, basestring):
            # HUNT-440 (polish round 62): the staged
            # name is stored stripped. A retype of the
            # same bean with a stray trailing space
            # compared unequal to the staged name, ran
            # the full descriptive clear, and stored
            # the padded name into the saved document.
            v = v.strip()
        pairs.append((k, clamp_form_value(k, v)))
    if dropped:
        names = [form_label(k) for k in dropped]
        self.view.custom.stageNote = (
            'Not staged: %s did not read as a valid '
            'value.' % ', '.join(names))
        return
    # HUNT-441 (polish round 62): the form declares
    # its limits (charge weight max 2000, target drop
    # temp 200 to 500 since HUNT-601), but the shared clamp only
    # guards at 0 for these members, so a library
    # level submit staged a 99999 F target behind a
    # success toast. The submit enforces the form's
    # declared range itself and refuses by name.
    out_of_range = []
    for k, v in pairs:
        if not _finite(v):
            continue
        if k == 'ChargeWeightG' and float(v) > 2000:
            out_of_range.append(k)
        if k == 'TargetDropTempF' and not (
                200.0 <= float(v) <= 500.0):
            out_of_range.append(k)
    if out_of_range:
        names = [form_label(k) for k in out_of_range]
        self.view.custom.stageNote = (
            'Not staged: %s is outside the range the '
            'form allows.' % ', '.join(names))
        return
    if not pairs:
        # An empty payload took the success path and
        # toasted a staging that never happened.
        self.view.custom.stageNote = (
            'Nothing to stage: fill in at least one '
            'field.')
        return
    staged = dict(pairs)
    current = read_members(['BeanName'])['BeanName']
    # HUNT-564: identity through the fold, not the
    # exact string.
    bean_changed = 'BeanName' in staged and \
        bean_identity_key(staged['BeanName']) != \
        bean_identity_key(current)
    carry_source = None
    if bean_changed:
        # HUNT-577/593: descriptive metadata carries
        # forward merged per member from saved batches
        # of the same bean; the toast names the
        # source batch or batches truthfully.
        # GreensTempF, RoastTitle and RoastLevel never
        # carry; VolumeInMl stays zeroed. HarvestYear
        # writes only when a source year exists, so a
        # blank source year never replaces the
        # standing default (HUNT-593).
        carry, carry_source = _bean_carry(
            staged['BeanName'])
        for m in QUICK_STAGE_CLEAR_ON_BEAN_CHANGE:
            pairs.append((m, carry[m]
                          if carry and m in carry
                          else ''))
        for m in QUICK_STAGE_ZERO_ON_BEAN_CHANGE:
            pairs.append((m, carry[m]
                          if carry and m in carry
                          else 0.0))
        if carry and 'HarvestYear' in carry:
            pairs.append(('HarvestYear',
                          carry['HarvestYear']))
        elif read_members(['HarvestYear'])[
                'HarvestYear'] != 2025:
            pairs.append(('HarvestYear', 0))
    else:
        # HUNT-594 (polish round 82): restaging the
        # same bean fills blank descriptive members
        # from the carry source; a non blank standing
        # value is a user edit and stands.
        _bean = staged.get('BeanName', current)
        carry, carry_source = _bean_carry(_bean)
        if carry:
            _standing = read_members(
                list(carry.keys()))
            _filled = False
            for m, v in carry.items():
                cur = _standing.get(m)
                blank = cur is None or (
                    isinstance(cur, basestring)
                    and not cur.strip()) or (
                    not isinstance(cur, basestring)
                    and _finite(cur)
                    and float(cur) == 0)
                if blank:
                    pairs.append((m, v))
                    _filled = True
            if not _filled:
                carry_source = None
    # HUNT-571 (polish round 80): a staged drop temp
    # follows into a stored target plan's last point
    # (sync_target_plan_drop_temp), before the
    # transition and the staged write, so the plan
    # line, the scalar and the next saved document
    # agree. A temp the plan validator refuses (the
    # form allows 200 to 500 since HUNT-601)
    # refuses the stage by name, the HUNT-441 shape,
    # rather than stage a scalar the plan contradicts;
    # with no stored plan any form temp stages.
    if 'TargetDropTempF' in staged and not \
            sync_target_plan_drop_temp(
                staged['TargetDropTempF']):
        self.view.custom.stageNote = (
            'Not staged: %s is outside the range the '
            'target plan allows (50 to 500 F).'
            % form_label('TargetDropTempF'))
        return
    # HUNT-568 (polish round 79): staging at Complete
    # used to write the next bean, weight, target and
    # descriptive clear onto the finished batch's own
    # workspace, State and saved number untouched.
    # The workspace then read dirty against the saved
    # batch, so dock Charge armed Discard Unsaved and
    # its Save remedy overwrote the saved batch's
    # identity and settled stock across beans; Undo
    # Finish, Cool and Drop reopened the saved roast
    # under the staged bean; and a second Quick Stage
    # back was refused by this function's own guard.
    # The guard above has already refused every
    # workspace that still owes the log anything, so
    # a Complete workspace here is saved-clean (a
    # passive tail was quietly re-saved by the guard)
    # and staging is purely the next roast's setup:
    # transition to that roast's Idle workspace first
    # (bean_changed above was computed against the
    # finished roast's bean, the descriptive clear's
    # reference), then write the staged pairs onto
    # it. Staging at Idle is unchanged.
    if state == 'Complete':
        _transition_complete_to_next()
    if pairs:
        write_members(pairs)
    if bean_changed:
        # HUNT-439 (polish round 62): a Quick Stage of
        # a different bean supersedes a Roast Again
        # staging, the same family as the reset, save
        # and source delete clears. Without this, the
        # MetaCard paired the new bean with the source
        # batch's outcome line.
        clear_roast_again_outcome()
    try:
        system.perspective.closeDock('quickStage')
    except:
        # A page closing under the submit must not eat
        # the staged toast below; the write has landed
        # either way.
        pass
    now = read_members(['BeanName', 'ChargeWeightG'])
    grams = now['ChargeWeightG']
    if _finite(grams) and float(grams) == int(float(grams)):
        grams = int(float(grams))
    if carry_source:
        show_toast(
            self,
            'Staged %s, %s g. %s'
            % (now['BeanName'], grams,
               _carry_source_text(carry_source)),
            'success')
    elif bean_changed:
        show_toast(
            self,
            'Staged %s, %s g. Other bean details '
            'cleared; use Edit for the full form.'
            % (now['BeanName'], grams), 'success')
    else:
        show_toast(
            self,
            'Staged %s, %s g.' % (now['BeanName'], grams),
            'success')


def main_startup(self):
    # Kept as the Roast page startup entry: theme from the
    # ThemeMode tag (polish phase 2 item 7). The old
    # theme_toggle is gone with the TabBar theme button.
    apply_theme(self)
