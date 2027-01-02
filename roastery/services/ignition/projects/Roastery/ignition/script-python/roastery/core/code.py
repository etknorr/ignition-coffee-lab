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
# HUNT-984 (round 112): staged ghost main event
# seconds {CHARGE..COOL: sec} for the symbolic
# bCHARGE..bCOOL variables, written by both ghost
# routes beside BackgroundEventsJson and cleared
# with the ghost. Per-ghost staging, never in a
# backup, the BackgroundEventsJson rule.
BACKGROUND_MAIN_EVENTS_TAG = (
    '[default]Roastery/BackgroundMainEventsJson')
# HUNT-800 (round 100): per-batch alarm store. The
# staged ghost's stored alarm table rides beside the
# ghost curve as a JSON wrapper {source, defs, note}:
# defs is the ghost batch document's alarms list, or
# null when that batch stored none, and note carries
# the document's alarmStoreNote (a partial Artisan
# conversion, or a snapshot refused at save). Both
# ghost routes write it, clear_background clears it,
# and Settings Load Ghost Alarms is the explicit door
# into the standing table. Root tag, UDT untouched;
# staging state, never in a backup.
BG_ALARMS_TAG = '[default]Roastery/BgAlarmsJson'
# HUNT-865 (round 104): math plotter equations P1 to
# P9, a standing setting like Artisan's application
# settings plotcurves. Root tag, UDT untouched;
# backup carried through SETTINGS_BACKUP_SPEC.
PLOTTER_TAG = '[default]Roastery/PlotterEquationsJson'
# HUNT-881 (round 105): per-chart plotter evaluation
# state (equations, notes, which slots drew a point),
# written by build_live_curve and stage_detail so the
# editor note names unavailable variables and a slot
# with no points hides its series and legend like an
# empty slot. Derived staging state, never backed up.
PLOTTER_LIVE_STATE_TAG = (
    '[default]Roastery/PlotterLiveStateJson')
PLOTTER_DETAIL_STATE_TAG = (
    '[default]Roastery/PlotterDetailStateJson')
DETAIL_ANALYZER = '[default]Roastery/DetailAnalyzer'
MARKS_DS = '[default]Roastery/EventMarksDS'
BGROR_DS = '[default]Roastery/BackgroundRorDS'
LIVE_DS = '[default]Roastery/LiveCurveDS'
# fan and heat are Double in the chart dataset, matching the
# EventsLog doubles the v4 strip chart read; the stored
# CurveSamples keep Integer levels.
# HUNT-641 (polish round 86): bgDelta, bean minus
# ghost, appended last so every existing column keeps
# its index; LiveCurveDS goes 18 to 19 columns.
# HUNT-698 (round 89): phaseRor, the per phase
# average RoR step column, appended last the same
# way; LiveCurveDS goes 19 to 20 columns.
# HUNT-712 (round 91): rorProj, the delta RoR
# projection column, appended last the same way;
# LiveCurveDS goes 20 to 21 columns.
# HUNT-864 (round 104): plot1 to plot9, the math
# plotter slot columns, appended last the same way;
# LiveCurveDS goes 21 to 30 columns. Every producer
# carries them (build_live_curve and
# empty_live_dataset through LIVE_COLS).
# HUNT-1011 (round 114): aucBase and aucArea, the
# AUC Show Area stack pair, appended last the
# same way; LiveCurveDS goes 30 to 32 columns.
LIVE_COLS = ['t_stamp', 't_label', 't_sec', 'bean', 'ror',
             'fan', 'heat', 'bg', 'bgRor', 'plan', 'proj',
             'bandDry', 'bandMai', 'bandDev', 'bandCool',
             'planHi', 'planLo', 'planRor', 'bgDelta',
             'phaseRor', 'rorProj', 'plot1', 'plot2',
             'plot3', 'plot4', 'plot5', 'plot6', 'plot7',
             'plot8', 'plot9', 'aucBase', 'aucArea']
# HUNT-434 (polish round 61): the Roast Again staging
# pair. RoastAgainSource is the source batch number a
# Roast Again templated from (0 = no staging live);
# RoastAgainOutcome is its outcome line, computed by
# roastery.batches.roast_again_outcome_text at
# template time. Root memory tags at the root,
# not CurrentBatch UDT members,
# so the 208 member UDT is untouched. Cleared by
# reset_batch, by a landed save, and by deleting the
# source batch.
ROAST_AGAIN_SOURCE_TAG = '[default]Roastery/RoastAgainSource'
ROAST_AGAIN_OUTCOME_TAG = '[default]Roastery/RoastAgainOutcome'
# HUNT-461 (polish round 65): the backup freshness pair.
# LastBackupAt is when the last whole-log backup download
# succeeded (null until the first one); LastBackupBatchCount
# is how many batches that backup carried. Root memory tags
# at the root, the RoastAgainSource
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
# at the root, the RoastAgainSource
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
# HUNT-630 (polish round 85): live phase gain and
# average RoR line text, root memory like the
# projection line, UDT untouched.
PHASE_GAIN_LINE_TAG = '[default]Roastery/PhaseGainLineText'
# HUNT-627 (polish round 84): curve identity for the
# analyzer marks. Charge and reset bump this root
# counter (clear_curve_samples), so a mark pair from
# a discarded roast reads stale even when the batch
# number is reused (HUNT-86), which the batch guard
# alone cannot see. Session props cannot be reached
# from charge or reset; the epoch can.
CURVE_EPOCH_TAG = '[default]Roastery/CurveEpoch'
# HUNT-656 (round 87): history identity for the
# MetaCard charge guidance and stock lines. Their
# bindings trigger on BeanName plus BatchNumber or
# ChargeWeightG, so a prior batch saved, edited or
# deleted (or a stock row changed) in another
# session left an open page guiding from stale
# history. batches._broadcast_refresh and the stock
# writes bump this root counter, and both binding
# expressions read it, the CurveEpoch pattern.
HISTORY_EPOCH_TAG = '[default]Roastery/HistoryEpoch'
# HUNT-682 (round 88): phase temp targets from the
# staged ghost's Dry End and FC Start event temps
# (Artisan loadbackground phasesfromBackground sets
# phases[1] and phases[2] from the background BT at
# those events). Root memory tags beside the
# BgPhase seconds members, so the RoastBatch UDT
# does not grow; 0 means the ghost staged no such
# temp. Suggestion thresholds and projection
# milestones read them while PhaseFromBg is on;
# the saved target scalars are never written.
BG_PHASE_DRY_TEMP_TAG = '[default]Roastery/BgPhaseDryTempF'
BG_PHASE_FC_TEMP_TAG = '[default]Roastery/BgPhaseFcTempF'
# HUNT-723 (round 93): live RoR minus ghost RoR text,
# a root tag so the UDT does not grow (HUNT-682 rule).
BG_ROR_DEVIATION_TAG = '[default]Roastery/BgRorDeviationText'
# HUNT-684 (round 88): plan corridor half width in
# F, a root memory tag for the same UDT reason.
# plan_corridor_f reads it clamped to 1..15 with
# the old constant 5.0 as the absent or junk
# default; the Settings Targets stepper writes it
# through corridor_step and it rides the settings
# backup as a root special (SETTINGS_BACKUP_SPEC).
PLAN_CORRIDOR_TAG = '[default]Roastery/PlanCorridorF'
# HUNT-701 (round 89): AUC guide target from the
# staged ghost (Artisan AUCtargetFlag reads the
# background AUC as the guide target). Root memory
# tag beside PlanCorridorF, the same UDT reason;
# off reads the typed AucTargetFMin as before. It
# rides the settings backup as a root special.
AUC_TARGET_FROM_BG_TAG = (
    '[default]Roastery/AucTargetFromBg')
# Batch size from the ghost (Artisan
# setBatchSizeFromBackground): with the toggle on,
# loading a ghost while no roast is in progress
# sets the current ChargeWeightG to the ghost
# batch or profile charge weight. Root memory tag
# beside AucTargetFromBg, the same UDT reason;
# default off, junk reads off. It rides the
# settings backup as a root special.
BATCH_SIZE_FROM_BG_TAG = (
    '[default]Roastery/BatchSizeFromBg')
# HUNT-879 (round 105): AUC LCD delta mode
# (Artisan AUCdeltaFlag, canvas.py:664 and
# main.py:7791): the Roast page AUC tile reads
# the live AUC minus the staged ghost AUC at the
# same elapsed second instead of the live AUC
# alone. The toggle is a root memory tag riding
# the settings backup; the signed delta text is
# per-roast state on its own root tag, written
# by update_live_auc beside AucLiveFMin and
# dashed on reset and ghost clear, never in a
# backup. Default off; junk reads off, the
# shipped tile.
AUC_LCD_DELTA_TAG = '[default]Roastery/AucLcdDelta'
AUC_DELTA_TEXT_TAG = '[default]Roastery/AucDeltaText'
# HUNT-1011 (round 114): AUC Show Area shading
# (Artisan AUCshowFlag, statistics.py Show Area
# checkbox, canvas.py drawAUC). Root memory tag
# beside AucLcdDelta, UDT untouched; default off
# preserves the shipped charts exactly, junk
# reads off. It rides the settings backup as a
# root special.
AUC_SHOW_AREA_TAG = '[default]Roastery/AucShowArea'
# HUNT-1021 (round 115): comparator curve-kind
# visibility (Artisan compareBT, compareDeltaBT
# and compareMainEvents, canvas.py:958-961,
# comparator.py flagChanged and
# curve_visibilities ET/BT/DeltaET/DeltaBT/
# events). Single probe: ET and DeltaET have no
# channel and stay skipped, so the kinds are BT,
# RoR (DeltaBT) and Events (main event marks).
# Root memory tags, UDT untouched; BT and RoR
# default on and junk reads on, Events defaults
# off and junk reads off, so the shipped compare
# drawing is exact at defaults (Artisan defaults
# main events on; Roastery's marks shipped off
# in round 97 and that default stands). All
# three ride the settings backup as root
# specials. Display only: metrics, RMSE and the
# alignment math keep every kind either way.
COMPARE_SHOW_TAGS = {
    'bt': '[default]Roastery/CompareShowBt',
    'ror': '[default]Roastery/CompareShowRor',
    'events': '[default]Roastery/CompareShowEvents'}
# HUNT-731 (round 94): named alarm sets, a root
# memory tag holding a JSON list of
# {'name': str, 'defs': [alarm definitions]} so the
# RoastBatch UDT does not grow. It rides the
# settings backup as a root special, validated
# through the same per definition rules as
# AlarmDefsJson.
ALARM_SETS_TAG = '[default]Roastery/AlarmSetsJson'
# HUNT-787 (round 99): alarm guard-by-alarm (Artisan
# If Alarm). The trigger latch is a root memory tag
# holding a JSON list of _alarm_key identities that
# have triggered this roast, Banner and Message
# alike; _reset_live_analytics clears it on charge
# and reset beside _AlarmFiredJson. Root tag so the
# RoastBatch UDT does not grow. It is per-roast
# state, never in a backup.
ALARM_TRIGGERED_TAG = (
    '[default]Roastery/AlarmTriggeredJson')
# HUNT-827 (round 102): relative If Alarm baselines,
# a root memory tag holding a JSON object of guard
# identity reference to [elapsed, bt, ror] captured
# when that alarm first triggered this roast. A
# relative dependent measures its delta and its
# offset trigger from that capture. Per-roast state
# like the trigger latch, cleared beside it, never
# in a backup.
ALARM_TRIGGER_BASE_TAG = (
    '[default]Roastery/AlarmTriggerBaseJson')
# HUNT-745 (round 95): playback trigger mode, Time
# or BT (Artisan replayType 0 or 1), a root memory
# tag for the same UDT reason. It rides the
# settings backup as a root special; junk reads
# Time, the shipped default. HUNT-985 (round
# 112) adds Mixed, Artisan replayType 3.
PLAYBACK_TRIGGER_TAG = (
    '[default]Roastery/PlaybackTriggerMode')
# HUNT-779/780 (round 98): display and aid
# toggles, root memory tags for the UDT reason.
# ShowGhostRor / ShowPhaseBands are display only
# (Artisan DeltaBTBflag / watermarksflag): the
# deviation tile, phase targets and suggestions
# keep reading the ghost either way.
# PlaybackAidFan/Heat/Drop gate only the aid
# countdown per kind (Artisan
# specialeventplaybackaid). HUNT-993 (round 113)
# adds PlaybackDueFan/Heat/Drop gating the due
# prompt per kind (Artisan specialeventplayback,
# which gates the replay itself while the aid
# stays independent) and PlaybackAidLeadSec, the
# editable aid lead seconds (Artisan
# detectBackgroundEventTime, spin range 1 to 60;
# the shipped Roastery lead was 30, so 30 is the
# default, not Artisan's 20). All toggles default
# on; junk reads on and lead 30, the shipped
# behavior exactly.
SHOW_GHOST_ROR_TAG = '[default]Roastery/ShowGhostRor'
# LCD decimal places (Artisan LCDdecimalplaces):
# on reads the live BT and RoR tiles and the HUD
# with one decimal, off with whole numbers.
# Display only; stored temps, RoR math, alarms
# and playback never read it. Default off, the
# shipped HUD and RoR tile reading; the BT tile
# joins the whole number reading until the
# toggle is switched on. Junk reads off.
# Chart and panel switches on the Settings Chart tab. Views
# bind them directly; the library only backs them up.
DISPLAY_SWITCH_TAGS = dict(
    (_name, '[default]Roastery/' + _name) for _name in (
        'ShowBtProjection', 'ShowTargetLines',
        'ShowPhaseRor', 'ShowAnalyzer',
        'ShowFanHeatChart', 'ShowMoreReadouts',
        'ShowGhostDelta'))
LCD_DECIMAL_PLACES_TAG = (
    '[default]Roastery/LcdDecimalPlaces')
# Ghost display options (Artisan background
# show, BT, events, details and full flags):
# root memory tags beside ShowGhostRor.
# Show, BT and Full default on, the shipped
# drawing; Events and Annotations default
# off, ghost lines never drew. Display only:
# playback, deviation and phase math keep
# reading the staged ghost either way. The
# bean minus ghost delta strip follows Show
# and BT, so hiding the ghost never leaves
# its delta describing hidden ink.
GHOST_DISPLAY_TAGS = {
    'show': '[default]Roastery/ShowGhost',
    'bt': '[default]Roastery/ShowGhostBt',
    'events': '[default]Roastery/ShowGhostEvents',
    'annotations':
        '[default]Roastery/ShowGhostAnnotations',
    'full': '[default]Roastery/ShowGhostFull'}
GHOST_DISPLAY_DEFAULT_ON = ('show', 'bt', 'full')
SHOW_PHASE_BANDS_TAG = (
    '[default]Roastery/ShowPhaseBands')
# HUNT-815 (round 101): live time guide line
# (Artisan showtimeguide, default on): a vertical
# reference line at the live elapsed time on the
# roast chart while a roast is live. Display only;
# junk reads on, the shipped behavior.
SHOW_TIME_GUIDE_TAG = '[default]Roastery/ShowTimeGuide'
PLAYBACK_AID_TAGS = {
    'Fan': '[default]Roastery/PlaybackAidFan',
    'Heat': '[default]Roastery/PlaybackAidHeat',
    'Drop': '[default]Roastery/PlaybackAidDrop'}
# HUNT-993: due prompt toggles and aid lead, root
# memory tags for the UDT reason, riding the
# settings backup as root specials.
PLAYBACK_DUE_TAGS = {
    'Fan': '[default]Roastery/PlaybackDueFan',
    'Heat': '[default]Roastery/PlaybackDueHeat',
    'Drop': '[default]Roastery/PlaybackDueDrop'}
PLAYBACK_AID_LEAD_TAG = (
    '[default]Roastery/PlaybackAidLeadSec')
# HUNT-878 (round 105): playback ramp with
# lookahead (Artisan specialeventplaybackramp
# per event type plus ramp_lookahead seconds,
# background.py:491-522 and canvas.py:6209-6400
# playbackevent ramping). Artisan drives the
# slider to the value interpolated between the
# last replayed event and the succeeding event,
# taken at a positive time offset. Roastery
# playback never writes Fan or Heat, so the ramp
# is guidance text only: inside the aid window
# the countdown line shows the interpolated
# target and where it heads instead of only the
# step value. Fan and Heat only; Drop has no
# level to ramp and keeps its step warning.
# Root memory tags for the UDT reason, riding
# the settings backup as root specials. Default
# off and lookahead 0, the shipped step prompts;
# junk reads off and 0.
PLAYBACK_RAMP_TAGS = {
    'Fan': '[default]Roastery/PlaybackRampFan',
    'Heat': '[default]Roastery/PlaybackRampHeat'}
PLAYBACK_RAMP_LOOKAHEAD_TAG = (
    '[default]Roastery/PlaybackRampLookaheadSec')
# HUNT-890 (round 106): event annotation format
# templates and marker styling (Artisan
# specialeventannotations, specialeventanno-
# visibilities, EvalueColor, Evaluelinethickness
# and Evaluealpha, canvas.py parseSpecialevent-
# annotation). Roastery's special events are the
# Fan and Heat stepper presses and the custom
# event stamps, so one template, visibility,
# color, line width and opacity per kind, on
# root memory tags for the UDT reason. Defaults
# preserve the shipped chart exactly: empty
# templates read the current labels, Fan and
# Heat annotations start hidden (their presses
# drew no marker line before), Custom labels
# start shown in the theme marker amber at the
# shipped 1.5 width and 0.9 opacity. All fifteen
# ride the settings backup as root specials.
ANNO_KINDS = ('Fan', 'Heat', 'Custom')
ANNO_TEMPLATE_MAX = 120
ANNO_LABEL_MAX = 32
ANNO_COLORS = ('default', '#d97706', '#0284c7',
               '#16a34a', '#9333ea', '#dc2626',
               '#0d9488', '#db2777')
ANNO_WIDTHS = (1.0, 1.5, 2.0, 3.0)
ANNO_OPACITIES = (0.4, 0.6, 0.9, 1.0)
ANNO_DEFAULT_SHOW = {'Fan': False, 'Heat': False,
                     'Custom': True}
ANNO_DEFAULT_COLOR = {'Fan': '#0284c7',
                      'Heat': '#16a34a'}
ANNO_TAGS = dict(
    (kind, dict(
        (field, '[default]Roastery/%sAnno%s'
         % (kind, field))
        for field in ('Template', 'Show', 'Color',
                      'Width', 'Opacity')))
    for kind in ANNO_KINDS)
# HUNT-905 (round 107): rename the BT label and
# set the BT axis range, Artisan BTname plus the
# temp axis limits (curves.py renameBTLine). One
# probe, so there is no ET label to rename; the
# Settings copy says so and nothing fabricates
# an ET. Root memory tags for the UDT reason,
# riding the settings backup as root specials.
# The label defaults to BT, caps at 12 characters
# of letters, numbers, spaces, hyphens and
# underscores, and junk reads BT. The axis range
# defaults to the shipped 150 to 520 F; the
# roast and detail canvas charts take bound
# changes live (spiked round 107: title text,
# series label and yAxis min/max all update in
# an open session without a remount). The
# compare chart keeps its fixed 120 to 490
# mount-only axis (HUNT-753) whatever range is
# set here, so offset curves still fit; that
# deviation is named in Settings instead of
# faking a live widening. HUNT-925: a curve
# outside the set range gaps where it leaves
# the axis (the canvas drops segments past the
# edge, HUNT-160) and Settings names that gap
# instead of clamping the measured BT line
# into a flat plateau it never recorded; the
# phase bands fill to the axis max and rebuild
# on an axis edit, so they never gap.
BT_LABEL_TAG = '[default]Roastery/BtLabel'
BT_AXIS_MIN_TAG = '[default]Roastery/BtAxisMinF'
BT_AXIS_MAX_TAG = '[default]Roastery/BtAxisMaxF'
BT_LABEL_MAX = 12
BT_AXIS_MIN_DEFAULT = 150.0
BT_AXIS_MAX_DEFAULT = 520.0
BT_AXIS_MIN_RANGE = (-50.0, 400.0)
BT_AXIS_MAX_RANGE = (200.0, 700.0)
BT_AXIS_SPAN_MIN = 50.0
# HUNT-934 (round 109): RoR axis range auto and
# manual, Artisan delta axis style (axis.py
# zlimit_min and zlimit with the Auto deltaBT
# checkbox, main.py calcAutoDeltaAxis and
# autoAdjustAxis). One probe, so BT RoR only:
# there is no DeltaET axis to fit. Manual is
# the shipped chart exactly, 0 to 47 F/min on
# the roast and detail charts (Artisan default
# max is 45; Roastery raised it to 47 for the
# event label band, so 47 is the default here
# and the auto recording pin). Auto adjusts
# only the max, the Artisan rule: int(max BT
# RoR) + 1 over the drawn curve from Charge
# on, ghost RoR included on the roast chart
# (calcAutoDeltaAxisBackground), while a roast
# is live the max pins to 47 so nothing moves
# mid-roast (Artisan returns its default while
# recording). Deviations, named in Settings:
# no usable RoR reads the shipped 47 instead
# of Artisan min + 1, the auto max floors at
# min + span and caps at 200, the detail chart
# fits its own saved curve, and the compare
# chart stays fixed at 0 to 40. Measured RoR
# is no longer clamped into the axis for
# drawing (HUNT-160 retired for roast and
# detail, kept on compare): a curve outside
# the set range gaps where it leaves the axis,
# the HUNT-925 rule, and a raised max shows
# the true peak instead of a 47 plateau.
ROR_AXIS_AUTO_TAG = '[default]Roastery/RorAxisAuto'
ROR_AXIS_MIN_TAG = '[default]Roastery/RorAxisMin'
ROR_AXIS_MAX_TAG = '[default]Roastery/RorAxisMax'
ROR_AXIS_MIN_DEFAULT = 0.0
ROR_AXIS_MAX_DEFAULT = 47.0
ROR_AXIS_MIN_RANGE = (-100.0, 95.0)
ROR_AXIS_MAX_RANGE = (-95.0, 200.0)
ROR_AXIS_SPAN_MIN = 5.0
# HUNT-952 (round 110): BT and RoR symbolic
# functions, Artisan BTfunction and
# DeltaBTfunction (canvas.py:1108-1113, defaults
# empty). One probe, so no ETfunction or
# DeltaETfunction. Empty is identity, the
# shipped chart exactly. Root memory tags for
# the UDT reason, riding the settings backup
# as root specials. The transform shapes the
# drawn BT and RoR curves on the roast and
# detail charts only: stored samples, tiles,
# analyzer, alarms, AUC, phase step, event
# temps, ghost and compare keep the raw probe
# values, named in Settings. Artisan instead
# transforms at acquisition and records the
# transformed channel, raw lost; Roastery
# keeps the raw truth and transforms the
# drawing, so clearing a function restores
# the shipped curve exactly.
BT_FUNCTION_TAG = '[default]Roastery/BtFunction'
DELTA_BT_FUNCTION_TAG = (
    '[default]Roastery/DeltaBtFunction')
# HUNT-978 (round 111): the live Cool stamp. There
# is no Cool member on the UDT (cool() is a state
# change plus a press row), so COOL and dCOOL read
# the -1 / 0 missing forms live while detail read
# the stored cool event. This root memory tag is
# the live stamp: cool() writes the elapsed,
# Undo Cool and every event clear reset it to -1.
COOL_ELAPSED_TAG = '[default]Roastery/CoolElapsedSec'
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


# Chart tooltips print the dataset value as it is, so the
# charts are staged with whole degrees and one decimal of
# rate of rise. Statistics read the samples, not these.
CHART_TEMP_COLS = ('bean', 'bg', 'plan', 'proj', 'bt', 'fit',
                   'btA', 'btB', 'btC')
CHART_RATE_COLS = ('ror', 'bgRor', 'planRor', 'phaseRor',
                   'rorProj', 'bgDelta', 'fitRor',
                   'rorA', 'rorB', 'rorC')


def chart_round(col, value):
    """One chart value at the precision its tooltip shows."""
    if not _finite(value):
        return value
    if col in CHART_TEMP_COLS:
        return float(round(value))
    if col in CHART_RATE_COLS:
        return round(float(value), 1)
    return value


def second_grid(placed, cols, max_sec, fmt=None,
                fill_cols=(), no_extend_cols=()):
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
        # HUNT-1023 (round 115): a no-extend
        # column (the AUC stack pair) never
        # stretches the grid past the curve it
        # describes, the bgDelta intent the
        # producers claimed while this top read
        # every column's keys. Its values past
        # the grid top simply do not stage.
        if c in no_extend_cols:
            continue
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
            row.append(chart_round(c, v))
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


def summary_needs_save():
    """True while the Summary card should offer Save: the
    roast is not finished yet, or it is finished and not
    fully in the log. A cooling tail alone saves itself."""
    if read_members(['State'])['State'] != 'Complete':
        return True
    held = unsaved_finished_batch()
    return held is not None and (
        bool(held.get('unknown'))
        or not held.get('tailOnly'))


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
# the two sides: Roast page changes measure against the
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
    # re-save it. Real Roast page changes, alone or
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
        'Press Confirm Abort '
        'to throw batch %s away, or keep roasting to '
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
                    'not pressed first; press Abort Roast first '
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
    note = ('Aborted batch %s; the Roast page is ready '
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
                    'batch %s; the Log editor change '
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
            'Batch %s has new cooling samples that '
            'did not save, so %s was stopped; save '
            'from the Summary card or press Discard '
            'Unsaved.' % (held['number'], action),
            'warning')
        return True
    set_discard_unsaved_armed(True)
    if held['unknown']:
        show_toast(
            self,
            'Batch %s is finished but the database '
            'did not answer, so %s was stopped; save '
            'from the Summary card or press Discard '
            'Unsaved.'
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
            'Batch %s changed in the Log editor and '
            'on the Roast page, so %s was stopped; '
            'press Discard Unsaved on the Summary '
            'card to drop the Roast page changes.'
            % (held['number'], action), 'warning')
    elif held.get('dirty'):
        # HUNT-521: saved once, then changed in the
        # workspace; the starter would wipe only the
        # changes, and the note says exactly that.
        show_toast(
            self,
            'Batch %s has changes since it was saved, '
            'so %s was stopped; save it from the '
            'Summary card to update the log, or press '
            'Discard Unsaved there to throw the '
            'changes away.'
            % (held['number'], action), 'warning')
    else:
        show_toast(
            self,
            'Batch %s is finished but not saved, so %s '
            'was stopped; save it from the Summary card, '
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
                    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                    0.0, 0.0, 0.0, 0.0,
                    # HUNT-864: plot1 to plot9 seed values.
                    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                    0.0,
                    # HUNT-1011: aucBase, aucArea seeds.
                    0.0, 0.0])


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
# shipping math can be exercised outside the gateway.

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


# HUNT-930/931 (round 108): one carry bound set
# for a batch document and an imported Artisan
# profile, shared by the import doors and the
# backup plan. Sized against the house caps: a
# 7200 s roast at one sample a second is 7201
# curve points and the backup series cap is
# 10000 rows, so a 20000 item array still covers
# sub-second sampling over the whole roast; the
# text cap is the backup notes cap; the value
# cap covers every curve and settings array a
# real profile carries at those bounds. Past a
# bound the door refuses by name instead of
# storing a flood inside the upload limit.
CARRY_ARRAY_MAX = 20000
CARRY_TEXT_MAX = 20000
CARRY_NODE_MAX = 250000
CARRY_DEPTH_MAX = 100
# HUNT-941: an integer past this magnitude is
# junk no roast value carries (epoch millis
# sit near 1e12); 10**400 stored clean and
# then killed the .alog export hash in
# float() conversion.
CARRY_INT_MAX = 1000000000000000


def has_nonfinite(value):
    """True when any float inside a decoded
    bundle or document value is inf or nan
    (HUNT-931), the _has_nul whole walk shape.
    Iterative, so a deeply nested foreign value
    cannot exhaust the stack here. Strict JSON
    has no such numbers and Postgres JSONB
    refuses them at insert, so the backup plan
    refuses them before any write."""
    stack = [value]
    while stack:
        v = stack.pop()
        if isinstance(v, float):
            if v != v or v in (float('inf'),
                               float('-inf')):
                return True
        elif isinstance(v, dict):
            for k in v:
                stack.append(k)
                stack.append(v[k])
        elif isinstance(v, (list, tuple, set)):
            stack.extend(v)
    return False


def carry_refusal(value):
    """Why a document or profile carry is over
    the HUNT-930/931 bounds, or None when it
    stands. Iterative walk counting every value
    and key; non-finite floats are not judged
    here (the import sanitizer nulls them with a
    note, the backup plan refuses them through
    has_nonfinite)."""
    stack = [(value, 0)]
    nodes = 0
    while stack:
        v, depth = stack.pop()
        nodes += 1
        if nodes > CARRY_NODE_MAX:
            return ('over the %d value limit'
                    % CARRY_NODE_MAX)
        if depth > CARRY_DEPTH_MAX:
            return ('nested over %d levels deep'
                    % CARRY_DEPTH_MAX)
        if isinstance(v, basestring):
            if len(v) > CARRY_TEXT_MAX:
                return ('a text field over the %d '
                        'character limit'
                        % CARRY_TEXT_MAX)
        elif isinstance(v, (int, long)) \
                and not isinstance(v, bool):
            # HUNT-941: bound integer magnitude
            # at the same door, so import, the
            # sanitizer path and the backup plan
            # all refuse it by name.
            if v > CARRY_INT_MAX \
                    or v < -CARRY_INT_MAX:
                return ('an integer past the %d '
                        'limit' % CARRY_INT_MAX)
        elif isinstance(v, dict):
            for k in v:
                stack.append((k, depth + 1))
                stack.append((v[k], depth + 1))
        elif isinstance(v, (list, tuple, set)):
            if len(v) > CARRY_ARRAY_MAX:
                return ('an array over the %d item '
                        'limit' % CARRY_ARRAY_MAX)
            for item in v:
                stack.append((item, depth + 1))
    return None


def nz(v, digits=1):
    """HUNT-665 (round 87): a value normalized for
    printing at the given precision. A small
    negative that rounds to zero at that precision
    printed as -0 or -0.0 (phase gain line, mark
    delta, deviation tiles, segment summary, saved
    phase rows), a sign with no magnitude. The
    printf rounding itself decides: when the
    formatted value is zero, the value reads 0.0.
    Non-finite values pass through untouched."""
    try:
        f = float(v)
    except Exception:
        return v
    if f != f or f in (float('inf'), float('-inf')):
        return f
    if float('%.*f' % (digits, f)) == 0.0:
        return 0.0
    return f


def _decay_weights(n):
    return [float(i + 1) for i in range(n)]


def _decay_smooth_series(values, weights):
    """Trailing decay-weighted average of a series.

    The weights are the linear ramp _decay_weights
    builds, oldest lightest, so each output is a
    windowed sum that two sliding sums (of the
    values and of index times value) answer in
    constant time per sample. That keeps smoothing a long
    curve linear in its length instead of
    length times window, which matters because
    the live curve rebuilds every tick. Early
    samples take the tail of the ramp, exactly
    as a short window always has. Empty weights
    (a filter set to 0) mean no smoothing.
    """
    if not weights:
        return list(values)
    span = len(weights)
    if weights != _decay_weights(span):
        # Not the linear ramp: keep the direct
        # weighted average rather than assume.
        out = []
        for i in range(len(values)):
            lo = i + 1 - span
            if lo < 0:
                lo = 0
            seg = values[lo:i + 1]
            w = weights[-len(seg):]
            num = 0.0
            den = 0.0
            for v, wi in zip(seg, w):
                num += v * wi
                den += wi
            out.append(num / den if den else seg[-1])
        return out
    full_den = span * (span + 1) / 2.0
    out = []
    window_sum = 0.0
    window_weighted = 0.0
    for i in range(len(values)):
        v = values[i]
        window_sum += v
        window_weighted += i * v
        if i >= span:
            old_v = values[i - span]
            window_sum -= old_v
            window_weighted -= (i - span) * old_v
            den = full_den
        else:
            den = full_den - (span - i - 1) * (span - i) / 2.0
        num = window_weighted + (span - i) * window_sum
        out.append(num / den)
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


def compute_ror_series(points, params, offline=False,
                       gap_none=False, keep_all=False):
    """The one RoR implementation. points: [(t_sec, temp)] oldest
    first. params: the dict from ror_params(). Returns
    [(t_sec, ror_or_None)] aligned with the input.
    HUNT-972: gap_none gaps the RoR at a sample whose
    input temp is missing (a BtFunction gap), instead
    of the carry-last flat spot fabricating a rate
    there; the stored probe gap path keeps the
    HUNT-125 carry exactly. HUNT-973: keep_all skips
    the offline blanking and clip, the raw RoR a
    channel function door reads; the drawn detail
    column still gates afterwards."""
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
    _missing = []
    last = None
    for p in points:
        v = p[1]
        if _finite(v):
            last = float(v)
            _missing.append(False)
        else:
            _missing.append(True)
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
    if params['polyfit'] and not sg:
        from bisect import bisect_left, bisect_right
    for i in range(len(ts)):
        if sg:
            raw.append(sg_vals[i] * 60.0 if sg_vals[i] is not None
                       else None)
        elif params['polyfit']:
            lo_t = ts[i] - span
            # HUNT-932: the window bounds bisect the
            # sorted working series (oldest first is
            # the input contract, and gap filling
            # preserves it) instead of scanning
            # every sample per point. bisect_right
            # keeps future duplicates at ts[i] in
            # the window, the old scan's answer.
            _lo = bisect_left(ts, lo_t - 1e-9)
            _hi = bisect_right(ts, ts[i])
            idx = range(_lo, _hi)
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
        if offline and not keep_all:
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
            _r = aug[k]
            if gap_none and _missing[_back[k]]:
                _r = None
            out.append((ts[k], _r))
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
# the canvas chart drops a segment whose endpoint sits
# outside its axis instead of clipping it at the edge, so
# an in-band RoR above the axis (a fast roast peaking at
# 54 F/min, inside the clip band) gaps in the trace
# exactly where RoR was highest. HUNT-934: the roast and
# detail charts now carry a settable RoR axis, so their
# datasets draw the true RoR and gap outside the set
# range, the HUNT-925 rule; clamping measured values to
# 47 would plateau a true peak and hide it from the auto
# fit. The compare chart keeps its fixed 0 to 40 axis
# and its HUNT-160 clamp, the named deviation. Display
# only either way: stored samples, the RateOfRiseF tag,
# the analyzer readouts and the phase table keep the
# true values.
ROR_CHART_MAX_F = 47.0
COMPARE_ROR_CHART_MAX_F = 40.0


def chart_ror(value, axis_max):
    """An RoR value clamped into the compare chart's
    fixed axis range for display (HUNT-160, compare
    only since HUNT-934); None stays None."""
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
    # HUNT-853: the whole house band gates here,
    # the HUNT-836 _live_bt read. A 5000 F spike
    # passed temp > 0 and entered the recorded
    # curve, the live AUC and the between batch
    # window as a real sample.
    live = _live_bt(temp) is not None
    if (live and vals['State'] in ('Roasting', 'Cooling')
            and vals['StartTime'] is not None
            and vals['SeriesCaptureMode'] != 'Group'):
        elapsed = int((now_ms - vals['StartTime'].getTime()) / 1000)
        try:
            append_curve_sample(
                elapsed, now, temp,
                ror if ror is not None else 0.0,
                vals['FanLevel'], vals['HeatLevel'])
        except:
            # HUNT-970: a display rebuild fault in
            # the append path must never freeze
            # AUC, alarms, deviation, analyzer,
            # phase and stats behind it on every
            # tick. The sample write itself is
            # inside; analytics below still run.
            pass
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


def lcd_decimal_places():
    """True when the LCD decimal places toggle is
    on; junk or a faulted read is off, the shipped
    whole number HUD and RoR tile reading."""
    try:
        value = system.tag.readBlocking(
            [LCD_DECIMAL_PLACES_TAG])[0].value
    except Exception:
        return False
    return value is True


def ror_display_text(ror):
    """The HUD RoR reading under Artisan's live display
    convention.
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
    if lcd_decimal_places():
        return '%.1f' % float(ror)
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
    # HUNT-839: a junk, non-finite or overflowing
    # total or duration reads as no shares instead
    # of raising out of the phase table (a stored
    # drop at 1e308 overflowed the exact share
    # arithmetic and killed BatchDetail).
    try:
        total_f = float(total)
    except Exception:
        return [None] * len(durations)
    if total is None or isinstance(total, bool) \
            or total_f != total_f \
            or total_f in (float('inf'),
                           float('-inf')) \
            or total_f <= 0:
        return [None] * len(durations)
    total = total_f
    # HUNT-286 (polish round 43): a negative stored
    # duration (a corrupt phases block) kept its
    # negative floor through the handout below, so the
    # BatchDetail stats line printed -12% beside the
    # 00:00 the same value clamps to in _mmss.
    # Durations are never negative by meaning
    # (HUNT-121); clamp at entry, so the clamped sum
    # drives both paths. Builtins only, per the
    # extraction contract noted at HUNT-268.
    try:
        durations = [max(0.0, float(d))
                     for d in durations]
    except Exception:
        return [None] * len(durations)
    if any(d != d or d in (float('inf'),
                           float('-inf'))
           for d in durations):
        return [None] * len(durations)
    if abs(sum(durations) - total) > 1.0:
        return [int(round(float(d) / total * 100.0))
                for d in durations]
    exact = [float(d) / total * 100.0
             for d in durations]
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
    # HUNT-630: the phase gain line rides the same
    # publication cadence as the stats line.
    try:
        update_phase_gain_line()
    except Exception:
        pass


PHASE_GAIN_IDLE_TEXT = _SEP.join(
    ['Dry --', 'Mai --', 'Dev --'])


def phase_avg_ror_segments(state, elapsed, bt, greens,
                           tp_t, tp_temp, dry_t, dry_temp,
                           fc_t, fc_temp, drop_t,
                           drop_temp):
    """Numeric sibling of phase_gain_line_text
    (HUNT-698, round 89): the three phase segments
    as (label, start_sec, end_sec, gain_f,
    avg_ror_f_min), gain and average None for an
    absent phase. The live chart phaseRor step
    series and the gain line read this one math, so
    the drawn step and the printed average can never
    disagree. Drying measures from the greens temp
    at second 0 when recorded, else from the
    turning point; the phase in progress measures
    to the live bean temp at the elapsed second; a
    dropped roast measures to the Drop stamp. No
    Dry End with FC Start stamped leaves Dry and
    Mai absent, the _phase_splits convention.
    Pure: every input is a plain number or None."""
    absent = [('Dry', None, None, None, None),
              ('Mai', None, None, None, None),
              ('Dev', None, None, None, None)]
    if state in (None, 'Idle'):
        return absent

    def _n(v):
        # HUNT-642 (polish round 86): a bool is not a
        # stamp or a temp (True read as 1 second and
        # 1 F), the validator rule everywhere else.
        if isinstance(v, bool):
            return None
        return float(v) if _finite(v) else None

    def _temp(v):
        # HUNT-642: event temps carry the 0 sentinel
        # when unstamped, and a stamp taken with the
        # probe dead records that 0 beside a real
        # elapsed second; greens and the live bean
        # temp share the 0 sentinel. Read raw, a 0 F
        # FC temp printed Mai -300F and Dev +415F,
        # a dead probe printed Mai -300F live, and a
        # junk 5000 F greens temp printed Dry -4700F
        # instead of falling back to the turning
        # point. Temps outside the 0 to 700 F series
        # band (HUNT-393) are absent here too, so the
        # segment reads absent or the TP fallback.
        t = _n(v)
        if t is None or t <= 0.0 or t > 700.0:
            return None
        return t

    elapsed = _n(elapsed)
    bt = _temp(bt)
    greens = _temp(greens)
    tp_t, tp_temp = _n(tp_t), _temp(tp_temp)
    dry_t, dry_temp = _n(dry_t), _temp(dry_temp)
    fc_t, fc_temp = _n(fc_t), _temp(fc_temp)
    drop_t, drop_temp = _n(drop_t), _temp(drop_temp)
    if dry_t is not None and dry_t < 0:
        dry_t, dry_temp = None, None
    if fc_t is not None and fc_t < 0:
        fc_t, fc_temp = None, None
    if drop_t is not None and drop_t < 0:
        drop_t, drop_temp = None, None
    # HUNT-121 clamps: a phase ends when the next
    # starts, the _phase_splits rule.
    # HUNT-920 (round 107): a clamp that moves a
    # boundary orphans its stamped temp (Dry End
    # 540 s at 380 F clamped to FC 510 s reported
    # the 380 F gain over the clamped 510 s), so
    # the moved boundary temp reads absent and
    # the gain dashes instead of mixing a clamped
    # time with an unclamped temp.
    if dry_t is not None and fc_t is not None:
        if fc_t < dry_t:
            dry_temp = None
        dry_t = min(dry_t, fc_t)
    if dry_t is not None and drop_t is not None:
        if drop_t < dry_t:
            dry_temp = None
        dry_t = min(dry_t, drop_t)
    if fc_t is not None and drop_t is not None:
        if drop_t < fc_t:
            fc_temp = None
        fc_t = min(fc_t, drop_t)
    if drop_t is not None:
        now_t, now_temp = drop_t, drop_temp
    elif state == 'Roasting':
        now_t, now_temp = elapsed, bt
    else:
        now_t, now_temp = None, None

    def seg(label, start_t, start_temp, end_t,
            end_temp):
        if start_t is None or start_temp is None \
                or end_t is None or end_temp is None \
                or end_t <= start_t:
            return (label, start_t, end_t, None, None)
        gain = end_temp - start_temp
        avg = gain / ((end_t - start_t) / 60.0)
        return (label, start_t, end_t, gain, avg)

    if fc_t is not None and dry_t is None:
        dry_seg = ('Dry', None, None, None, None)
        mai_seg = ('Mai', None, None, None, None)
    else:
        if greens is not None and greens > 0:
            d_start = (0.0, greens)
        elif tp_t is not None and tp_temp is not None \
                and tp_t >= 0:
            d_start = (tp_t, tp_temp)
        else:
            d_start = (None, None)
        if dry_t is not None:
            d_end = (dry_t, dry_temp)
        else:
            d_end = (now_t, now_temp)
        dry_seg = seg('Dry', d_start[0], d_start[1],
                      d_end[0], d_end[1])
        if dry_t is None:
            mai_seg = ('Mai', None, None, None, None)
        elif fc_t is not None:
            mai_seg = seg('Mai', dry_t, dry_temp,
                          fc_t, fc_temp)
        else:
            mai_seg = seg('Mai', dry_t, dry_temp,
                          now_t, now_temp)
    if fc_t is None:
        dev_seg = ('Dev', None, None, None, None)
    elif drop_t is not None:
        dev_seg = seg('Dev', fc_t, fc_temp,
                      drop_t, drop_temp)
    else:
        dev_seg = seg('Dev', fc_t, fc_temp,
                      now_t, now_temp)
    return [dry_seg, mai_seg, dev_seg]


def phase_gain_line_text(state, elapsed, bt, greens,
                         tp_t, tp_temp, dry_t, dry_temp,
                         fc_t, fc_temp, drop_t,
                         drop_temp):
    """Live phase gain and average RoR (HUNT-630),
    the Artisan phase statistics the detail table
    already shows for a saved batch
    (batches._phase_analysis), live on the Roast
    page: per phase temp gain and gain over duration
    in F per minute. The math lives in
    phase_avg_ror_segments (HUNT-698), shared with
    the chart phaseRor step series. Pure: every
    input is a plain number or None."""
    if state in (None, 'Idle'):
        return PHASE_GAIN_IDLE_TEXT
    parts = []
    for label, _st, _et, gain, avg in \
            phase_avg_ror_segments(
                state, elapsed, bt, greens, tp_t,
                tp_temp, dry_t, dry_temp, fc_t,
                fc_temp, drop_t, drop_temp):
        if gain is None or avg is None:
            parts.append(label + ' --')
        else:
            parts.append('%s %+.0fF %.0f/m' % (
                label, nz(gain, 0), nz(avg, 0)))
    return _SEP.join(parts)

def update_phase_gain_line():
    """Publish PhaseGainLineText (HUNT-630)."""
    vals = read_members([
        'State', 'StartTime', 'BeanTempF', 'GreensTempF',
        'TurningPointElapsedSec', 'TurningPointTempF',
        'DryEndElapsedSec', 'DryEndTempF',
        'FirstCrackStartElapsedSec',
        'FirstCrackStartTempF', 'DropElapsedSec',
        'DropTempF'])
    elapsed = None
    if vals['StartTime'] is not None:
        elapsed = elapsed_sec(vals['StartTime'])
    text = phase_gain_line_text(
        vals['State'], elapsed, vals['BeanTempF'],
        vals['GreensTempF'],
        vals['TurningPointElapsedSec'],
        vals['TurningPointTempF'],
        vals['DryEndElapsedSec'], vals['DryEndTempF'],
        vals['FirstCrackStartElapsedSec'],
        vals['FirstCrackStartTempF'],
        vals['DropElapsedSec'], vals['DropTempF'])
    cur = system.tag.readBlocking(
        [PHASE_GAIN_LINE_TAG])[0].value
    if cur != text:
        system.tag.writeBlocking(
            [PHASE_GAIN_LINE_TAG], [text])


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


def auc_segment(va, vb, dt_sec, base):
    """Exact area above base for one linear
    segment va to vb over dt_sec, degree
    minutes (HUNT-916, round 107). The old
    whole-or-none average rule dropped a segment
    crossing the base whole ((0,180) to (60,244)
    over base 212 read 0, exact 8.0) and counted
    a dipping segment whole ((0,200) to (60,260)
    read 18, exact 19.2 with the below-base
    triangle excluded and the above-base part a
    trapezoid). Clip at the crossing: both above
    is the trapezoid, one above is the triangle
    on the above side, neither is zero."""
    if dt_sec is None or float(dt_sec) <= 0:
        return 0.0
    a = float(va) - float(base)
    b = float(vb) - float(base)
    dt = float(dt_sec) / 60.0
    if a <= 0 and b <= 0:
        return 0.0
    if a > 0 and b > 0:
        return (a + b) / 2.0 * dt
    if a > 0:
        return a * a / (2.0 * (a - b)) * dt
    return b * b / (2.0 * (b - a)) * dt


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
        auc += auc_segment(va, v1, t1 - a, base)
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


def auc_show_area_on():
    """HUNT-1011: the AUC Show Area toggle read
    strictly; only an explicit True reads on, so
    junk or a missing tag reads off, the shipped
    chart exactly (Artisan AUCshowFlag defaults
    False, canvas.py:669)."""
    try:
        v = system.tag.readBlocking(
            [AUC_SHOW_AREA_TAG])[0].value
    except:
        return False
    return v is True


def auc_area_points(points, begin_sec, base,
                    drop_sec):
    """HUNT-1011: the AUC Show Area stack points
    as [(t, base, delta)] from the begin second
    to Drop, delta the drawn BT above the base
    clipped at zero, so the stacked fill is
    exactly the region auc_between integrates.
    Begin and Drop endpoints interpolate the
    bracketing samples, the auc_between clip
    shape; a begin before the first sample or a
    Drop past the last starts or ends at that
    sample instead of fabricating one. Junk
    doors: bool, string or non-finite begin,
    base or Drop, and Drop at or before begin,
    read no shading; junk point cells skip and
    duplicate seconds read last wins, the house
    rule. Measured values are never clamped:
    delta is the true BT minus base where BT is
    above it. Pure."""
    def _num(v):
        if isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not _finite(v):
            return None
        return float(v)
    begin = _num(begin_sec)
    base_f = _num(base)
    drop = _num(drop_sec)
    if begin is None or base_f is None \
            or drop is None or drop <= begin:
        return []
    by_t = {}
    for p in points or []:
        try:
            t = _num(p[0])
            v = _num(p[1])
        except:
            continue
        if t is None or v is None or t < 0:
            continue
        by_t[t] = v
    pts = sorted(by_t.items())
    if not pts:
        return []
    def _interp(t):
        if t <= pts[0][0]:
            return pts[0][1] if t == pts[0][0] \
                else None
        if t >= pts[-1][0]:
            return pts[-1][1] if t == pts[-1][0] \
                else None
        for i in range(len(pts) - 1):
            t0, v0 = pts[i]
            t1, v1 = pts[i + 1]
            if t0 <= t <= t1:
                if t1 <= t0:
                    return v1
                return v0 + (v1 - v0) \
                    * (t - t0) / (t1 - t0)
        return None
    out = []
    bv = _interp(begin)
    if bv is not None:
        out.append((begin, bv))
    for t, v in pts:
        if begin < t < drop:
            out.append((t, v))
    dv = _interp(drop)
    if dv is not None and drop > begin:
        out.append((drop, dv))
    if len(out) < 2:
        return []
    return [(t, base_f, max(v - base_f, 0.0))
            for t, v in out]


def _auc_area_bt(points, begin_sec, drop_sec):
    """The auc_area_points window as raw
    (t, bt) pairs before the base clip, for the
    dense grid interpolation in auc_area_columns:
    the same window and junk doors with a base
    below every bean temp, so delta plus base
    reconstructs bt exactly, negative transformed
    values included. Pure."""
    return [(t, d - 1000000.0)
            for t, _b, d in auc_area_points(
                points, begin_sec, -1000000.0,
                drop_sec)]


def auc_area_columns(points, begin_sec, base,
                     drop_sec):
    """HUNT-1011: the stack pair dense on the
    chart grid as (aucBase map, aucArea map):
    every grid bucket inside the sampled stack
    window carries the base and the interpolated
    BT above it. Sparse sample buckets left null
    rows between points and the canvas area fill
    dropped to the axis floor at each null,
    drawing sawtooth triangles instead of the
    region (proven live round 114); connectNulls
    bridges the line, not the fill. HUNT-1023
    (round 115): buckets run only over the
    auc_area_points window (first to last stack
    second, grid quantized like every drawn
    column), never begin to Drop flat past the
    samples: a Drop after the feed stalled
    shaded hundreds of fabricated seconds the
    AUC tile never integrated. HUNT-1022: the
    bucket span caps at the house 7200 s (a junk
    DropElapsedSec at the int32 span built about
    71 million buckets inside build_live_curve)
    and the interpolation bisects through
    interp_at instead of linear scanning per
    bucket. Placed directly by the producers and
    passed as no_extend_cols to second_grid, so
    the shading cannot extend the grid past the
    curve it describes. Pure."""
    stack = auc_area_points(points, begin_sec,
                            base, drop_sec)
    if not stack:
        return {}, {}
    raw = _auc_area_bt(points, begin_sec, drop_sec)
    if not raw:
        return {}, {}
    base_f = float(base)
    first = max(0, grid_bucket(stack[0][0]))
    last = min(GRID_SPAN_MAX_SEC,
               grid_bucket(stack[-1][0]))
    if last < first:
        return {}, {}
    base_map = {}
    area_map = {}
    bucket = first
    while bucket <= last:
        # Grid quantization can land a bucket up
        # to half a step outside the stack
        # window; the endpoint value there is
        # the same quantization the bean column
        # carries, never a span extension.
        t = min(max(float(bucket), raw[0][0]),
                raw[-1][0])
        bt = interp_at(raw, t)
        if bt is None:
            bt = raw[0][1] if t <= raw[0][0] \
                else raw[-1][1]
        base_map[bucket] = base_f
        area_map[bucket] = max(bt - base_f, 0.0)
        bucket += AXIS_GRID_STEP_SEC
    return base_map, area_map

def auc_target_fmin(vals, begin_sec, base):
    """The AUC guide target in F min (HUNT-701,
    round 89): with AucTargetFromBg on and a ghost
    staged with a drop second, the ghost AUC
    (Artisan AUCtargetFlag: the guide target is
    AUCbackground, roast to the ghost integral),
    computed with auc_between over the ghost points
    clipped at BackgroundDropSec and the same begin
    second and base the live AUC reads, so the two
    integrals share one definition. Off, no ghost,
    no ghost drop, no begin event yet, or a ghost
    AUC of zero reads the typed AucTargetFMin, the
    fallback the typed field has always been."""
    typed = float(vals['AucTargetFMin'] or 0.0)
    try:
        on = system.tag.readBlocking(
            [AUC_TARGET_FROM_BG_TAG])[0].value
    except:
        return typed
    if not on or begin_sec is None:
        return typed
    try:
        drop = system.tag.readBlocking(
            [BACKGROUND_DROP_TAG])[0].value
    except:
        return typed
    if not _finite(drop) or float(drop) < 0:
        return typed
    drop = float(drop)
    # HUNT-1017: the HUNT-892 coverage rule over
    # the whole begin to drop span. A partial
    # ghost starting after the begin second
    # read a target off the covered tail alone
    # (690 against a typed 1152), and a hole
    # ghost read a target while the AUC delta
    # dashed over the same hole. No coverage,
    # no ghost target: the typed value stands.
    if isinstance(begin_sec, bool) \
            or isinstance(begin_sec, basestring) \
            or not _finite(begin_sec) \
            or float(begin_sec) > drop:
        return typed
    ghost = background_points()
    if not ghost \
            or interp_covered(
                ghost, float(begin_sec)) is None \
            or interp_covered(ghost, drop) is None:
        return typed
    for _i in range(len(ghost) - 1):
        _t0 = ghost[_i][0]
        _t1 = ghost[_i + 1][0]
        if _t1 > float(begin_sec) and _t0 < drop \
                and _t1 - _t0 > 120.0:
            return typed
    clipped = []
    for t, v in ghost:
        if t <= drop:
            clipped.append((t, v))
        else:
            if clipped and clipped[-1][0] < drop:
                t0, v0 = clipped[-1]
                frac = (drop - t0) / (t - t0)
                clipped.append(
                    (drop, v0 + (v - v0) * frac))
            break
    if not clipped:
        return typed
    ghost_auc = auc_between(clipped, begin_sec, base)
    return ghost_auc if ghost_auc > 0 else typed


def _write_auc_delta(text):
    # HUNT-879: the delta text root tag write,
    # the _write_bg_ror_deviation shape: a fault
    # costs the readout, never the caller.
    try:
        system.tag.writeBlocking(
            [AUC_DELTA_TEXT_TAG], [text])
    except:
        pass


def auc_delta_text(auc, begin_sec, base, elapsed):
    """The signed live minus ghost AUC at the
    same elapsed second (HUNT-879), or '--' when
    no honest delta exists: no begin event yet,
    no staged ghost, or a ghost curve that does
    not cover the elapsed second (the covered
    rule: a delta across a hole in the ghost
    would compare two different roast lengths).
    Both integrals share the live begin second
    and base, the auc_target_fmin definition, so
    the delta is one definition read twice. The
    ghost integral clips at the elapsed second
    with an interpolated endpoint, the live
    Drop clip shape. Pure over background_points
    and interp_covered."""
    # HUNT-892 (round 106): coverage over the
    # whole integral span begin..elapsed under
    # the 120 s bracket rule. Only the elapsed
    # second was checked, so a ghost hole in
    # the middle, a begin inside a hole, or a
    # ghost starting after the begin second
    # compared integrals over different spans
    # and printed a fabricated delta. A hole
    # entirely before begin is fine.
    if begin_sec is None or elapsed is None \
            or isinstance(begin_sec, bool) \
            or isinstance(elapsed, bool) \
            or isinstance(begin_sec, basestring) \
            or isinstance(elapsed, basestring) \
            or not _finite(begin_sec) \
            or not _finite(elapsed) \
            or not _finite(auc) or not _finite(base) \
            or float(elapsed) < float(begin_sec):
        return '--'
    ghost = background_points()
    if not ghost:
        return '--'
    if interp_covered(ghost, float(begin_sec)) is None \
            or interp_covered(ghost,
                              float(elapsed)) is None:
        return '--'
    for _i in range(len(ghost) - 1):
        _t0 = ghost[_i][0]
        _t1 = ghost[_i + 1][0]
        if _t1 > float(begin_sec) \
                and _t0 < float(elapsed) \
                and _t1 - _t0 > 120.0:
            return '--'
    clipped = []
    for t, v in ghost:
        if t <= elapsed:
            clipped.append((t, v))
        else:
            if clipped and clipped[-1][0] < elapsed:
                t0, v0 = clipped[-1]
                frac = (float(elapsed) - t0) / (t - t0)
                clipped.append(
                    (float(elapsed),
                     v0 + (v - v0) * frac))
            break
    ghost_auc = auc_between(clipped, begin_sec, base)
    delta = int(round(auc - ghost_auc))
    return '%+d' % delta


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
    target = auc_target_fmin(vals, begin_sec, base)
    bt = float(vals['BeanTempF'] or 0.0)
    # HUNT-752 (round 95): the guide is a live
    # roast projection; past Drop it dashes like
    # the HUNT-620 projection line instead of
    # projecting a future guide second for a roast
    # already dropped, then freezing at Complete.
    # The AUC integrals themselves keep computing
    # (clipped at Drop) in every state.
    # HUNT-697 (round 89): Artisan updateAUCguide
    # guides only while BT is above the base. Below
    # the base the quadratic counts negative area
    # before the crossing that auc_between clips to
    # zero, so the guide read late (about 11 s in
    # the hunt shape) against the integral it
    # predicts. No guide until BT crosses the base.
    if (vals['State'] == 'Roasting'
            and vals['AucGuideEnabled']
            and ror is not None and ror > 0
            and bt > base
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
    # HUNT-879: the delta text rides the same
    # recompute, at the newest sample second (or
    # the Drop second the integral clipped at),
    # so the tile delta and AucLiveFMin always
    # describe the same moment.
    _elapsed = None
    if points:
        _elapsed = points[-1][0]
    _write_auc_delta(auc_delta_text(
        auc, begin_sec, base, _elapsed))


# HUNT-828 (round 102): Artisan equal and not equal
# alarm conditions join the choice set. Equal reads
# within half a unit of the value (the whole degree
# resolution a bean temp reading carries), not equal
# outside it, so a float reading can actually meet
# an equal condition; documented deviation from an
# exact float compare no live probe would hit.
ALARM_CONDS = ('>=', '<=', '==', '!=')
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
    # HUNT-877 (round 104): the live reader takes the
    # validator and editor bounds. A bool offset read
    # as 1 and an offset past a day armed a gate the
    # backup validator refuses whole; both read
    # unreadable here, so the evaluator skips the
    # alarm and Settings names it, the HUNT-181 rule.
    if isinstance(a.get('offsetSec'), bool):
        return None
    try:
        offset = int(float(a.get('offsetSec') or 0))
    except Exception:
        return None
    if offset < -86400 or offset > 86400:
        return None
    return offset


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


def _newest_text(found):
    """The message of the alarm that triggered last, from
    (elapsed seconds or None, message) pairs. None is an
    alarm with no stored trigger time yet, so it is the
    newest."""
    if not found:
        return ''
    best = found[0]
    for item in found[1:]:
        if item[0] is None or (best[0] is not None
                               and item[0] >= best[0]):
            best = item
    return best[1]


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
    or Time (elapsed seconds), cond is >=, <=, == or !=
    (HUNT-828), and action is
    Banner (shows while the condition holds) or Message
    (latches until the next charge or reset). HUNT-787: a
    definition may also carry guardAlarmKey plus
    guardAlarmName, the If Alarm guard: the target alarm's
    _alarm_key identity and a display name snapshot, never a
    list index, so deleting or reordering other rows cannot
    re-point the guard. The alarm then arms only after that
    alarm has triggered this roast. HUNT-827: a
    definition may also carry guardAlarmRel true
    beside the pair, the relative If Alarm mode
    (Artisan alarmtime 10): the value is a delta
    from the source reading captured when the guard
    triggered, and a positive offset is itself a
    trigger that many seconds after the guard
    triggered, whichever comes first. Absent reads
    absolute, the HUNT-787 gate rule."""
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


# HUNT-802 (round 100): the guard key cap is the
# aggregate table text cap, not 200. A round 99
# dependent stored its guard's full identity key,
# and a guarded guard's key nests its own guard
# key escaped, so the fourth chain hop stored a
# 297 char guard key the read door called junk
# (never arms, status falsely missing) and the
# backup validator refused whole, silently
# omitting AlarmDefsJson from backups for an
# editor-built table. New guards store a fixed
# size digest reference instead (below), so
# dependent identity stays bounded at any chain
# depth; legacy full keys still match, and the
# cap only needs to admit any key that fits the
# aggregate cap the editor doors already enforce,
# so no editor-reachable table is backup
# unrepresentable.
ALARM_GUARD_KEY_MAX = 32768
ALARM_GUARD_JUNK_KEY = '__junk__'
ALARM_GUARD_REF_PREFIX = 'g:sha1:'


def _alarm_key_ref(key):
    """A fixed size reference to an alarm identity
    key (HUNT-802): the stored form of a new If
    Alarm guard. Digest of the target's _alarm_key,
    so a dependent of a dependent stores the same
    47 chars at any chain depth instead of nesting
    the escaped key one level deeper each hop."""
    import hashlib
    return ALARM_GUARD_REF_PREFIX + hashlib.sha1(
        key.encode('utf-8')).hexdigest()


def _alarm_guard_ref(target):
    """The stored If Alarm reference for a target
    definition (HUNT-802), the editor and Artisan
    conversion write door."""
    return _alarm_key_ref(_alarm_key(target))


def _alarm_guard_matches(guard_key, key):
    """Whether a stored guard reference names the
    alarm identity key (HUNT-802): the digest form
    new guards store, or the legacy full key a
    round 99 or stored-table guard carries. Both
    resolve, so stored tables and standing latches
    survive the migration."""
    return guard_key == key or \
        guard_key == _alarm_key_ref(key)


def _alarm_guard_alarm(a):
    """A definition's If Alarm guard as (key, name)
    (HUNT-787), sanitized at the read door like every
    other alarm field. Absent or both empty reads as
    no guard ('', ''). A usable key is bounded text;
    the name snapshot is bounded text or ''. Anything
    else (a container or number key, a name with
    no key) reads as the junk sentinel
    key with whatever name snapshot survived: the
    dependent never arms and Settings names it,
    instead of the junk silently reading as unguarded
    and firing early. The sentinel is backup-valid
    shape, so an editor save that keeps an unresolved
    guard cannot make the table backup
    unrepresentable (the HUNT-747 rule)."""
    raw_key = a.get('guardAlarmKey')
    name = _text(a.get('guardAlarmName')).replace(
        u'\x00', '').strip()[:200]
    # HUNT-816 (round 101): guard polarity. A
    # guardAlarmNeg that is not a bool, or True
    # with no usable guard pair, is junk polarity:
    # which way the gate runs is unreadable, so
    # the dependent never arms and Settings names
    # it, instead of silently reading positive
    # (fires late) or negative (fires early).
    # HUNT-827: guardAlarmRel takes the same rule;
    # junk relative, or relative with no pair, is
    # unreadable the same way.
    raw_neg = a.get('guardAlarmNeg')
    raw_rel = a.get('guardAlarmRel')
    if (raw_neg is not None
            and not isinstance(raw_neg, bool)) \
            or (raw_rel is not None
                and not isinstance(raw_rel, bool)):
        return (ALARM_GUARD_JUNK_KEY, name)
    if isinstance(raw_key, basestring):
        key = raw_key.replace(u'\x00', '').strip()
        if key and len(key) <= ALARM_GUARD_KEY_MAX:
            return (key, name)
        if not key and not name and not raw_neg \
                and not raw_rel:
            return ('', '')
        return (ALARM_GUARD_JUNK_KEY, name)
    if raw_key is None and not name and not raw_neg \
            and not raw_rel:
        return ('', '')
    return (ALARM_GUARD_JUNK_KEY, name)


def _alarm_guard_neg(a):
    """True when the definition's If Alarm guard
    is negative (HUNT-816, Artisan alarmnegguard):
    the dependent arms only while the guard alarm
    has NOT triggered this roast. Only an explicit
    True beside a guard pair counts; junk polarity
    already read as the junk sentinel above."""
    # Not `is True`: a definition decoded from
    # JSON carries a Java Boolean, which is a bool
    # instance but not the Python True singleton.
    raw = a.get('guardAlarmNeg')
    return isinstance(raw, bool) and bool(raw) \
        and bool(_alarm_guard_alarm(a)[0])


def _alarm_guard_rel(a):
    """True when the definition's If Alarm guard
    is relative (HUNT-827, Artisan alarmtime 10):
    the value is a delta from the guard trigger
    reading and a positive offset triggers that
    many seconds after the guard triggered. Only
    an explicit True beside a guard pair counts;
    junk relative already read as the sentinel."""
    raw = a.get('guardAlarmRel')
    return isinstance(raw, bool) and bool(raw) \
        and bool(_alarm_guard_alarm(a)[0])


def _alarm_guard_neg_shown(a):
    """Whether readers name this guard negative
    (HUNT-833): a real If Not, or junk polarity
    that tried to be one. The table, editor load
    and status line share this read, so junk
    polarity keeps its If Not identity instead of
    reading as a plain guard whose snapshot then
    looks deleted. Evaluation still never arms
    the sentinel either way."""
    if _alarm_guard_neg(a):
        return True
    raw = a.get('guardAlarmNeg')
    return raw is not None \
        and not isinstance(raw, bool) \
        and bool(_alarm_guard_alarm(a)[0])


def _alarm_guard_rel_shown(a):
    """The relative twin of _alarm_guard_neg_shown
    (HUNT-833): real relative, or junk relative
    beside a guard pair."""
    if _alarm_guard_rel(a):
        return True
    raw = a.get('guardAlarmRel')
    return raw is not None \
        and not isinstance(raw, bool) \
        and bool(_alarm_guard_alarm(a)[0])


def _alarm_base_key(a):
    """The identity without the guard pair,
    polarity or relative mode (HUNT-830): the
    condition identity a guard reference names
    when an imported ring through an If Not edge
    cannot carry the full circular identity."""
    base = dict(a)
    base.pop('guardAlarmKey', None)
    base.pop('guardAlarmName', None)
    base.pop('guardAlarmNeg', None)
    base.pop('guardAlarmRel', None)
    return _alarm_key(base)


def _alarm_match_index(defs, keys=None, refs=None):
    """Guard reference lookup built once per
    evaluation or status render (HUNT-850): full
    identities and digests in one map, base
    identities and digests in another, with the
    base list beside them. A long relative chain
    recomputed every base identity (a JSON encode
    per row) on every match, seconds per temp
    tick at 100 alarms; the maps make each match
    a dict lookup."""
    if keys is None:
        keys = [_alarm_key(d) for d in defs]
    if refs is None:
        refs = [_alarm_key_ref(k) for k in keys]
    bases = [_alarm_base_key(d) for d in defs]
    base_refs = [_alarm_key_ref(k) for k in bases]
    full = {}
    base = {}
    for i in range(len(defs)):
        for k in (keys[i], refs[i]):
            full.setdefault(k, []).append(i)
        for k in (bases[i], base_refs[i]):
            base.setdefault(k, []).append(i)
    return {'full': full, 'base': base,
            'bases': bases, 'base_refs': base_refs}


def _alarm_guard_match_indices(guard_key, defs,
                               keys=None, refs=None,
                               index=None):
    """Row indices a stored guard reference names
    (HUNT-830): the full identity or its digest,
    plus its base identity or digest. The base form is
    how an imported ring through a negative edge
    resolves: the negative dependent keys to the
    target's full identity and the positive side
    of the ring keys back to the negative alarm's
    base, since the full circular digest pair has
    no finite spelling. Condition edits still
    change the base, so an edited guard still
    orphans its dependents by name.
    HUNT-847: exact full identity matches win
    outright; the base form is a fallback only
    when no row carries the full identity. The
    old union widened a guard to every row
    sharing its condition: a dependent guarding
    on one BT >= 300 row also armed off a second
    BT >= 300 row guarded by something else, so
    disabling the real guard still fired it, the
    editor staged the wrong row and a save
    repointed the guard, and export named the
    wrong row. The negative ring shape carries
    no full match, so its base fallback stands."""
    if not guard_key:
        return []
    if index is None:
        index = _alarm_match_index(defs, keys, refs)
    full = index['full'].get(guard_key)
    if full:
        return list(full)
    return list(index['base'].get(guard_key, []))


def _alarm_guard_triggered(guard_key, defs, keys,
                           refs, triggered,
                           index=None,
                           trig_refs=None):
    """Whether the guard a reference names has
    triggered this roast (HUNT-830): the reference
    itself in the latch, or a matched row whose
    full identity is in the latch (the base form
    an imported negative ring carries)."""
    if not guard_key or not triggered:
        return False
    if guard_key in triggered:
        return True
    if trig_refs is None:
        trig_refs = [_alarm_key_ref(k)
                     for k in triggered]
    if guard_key in trig_refs:
        return True
    for i in _alarm_guard_match_indices(
            guard_key, defs, keys, refs, index):
        if keys[i] in triggered \
                or refs[i] in trig_refs:
            return True
    return False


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
    # HUNT-733 (round 94): the key reads through the
    # same coercions the evaluator uses. Raw text
    # keyed a minimal-shape definition differently
    # from its editor load-and-save-unchanged shape
    # (guard '' vs 'None', source '' vs 'BT', offset
    # 420.9 vs the editor's truncated 420), so the
    # save re-latched it mid-roast or vanished it at
    # Complete, the HUNT-405 failure one field
    # family over. Guard '', 'None' and 'Charge' all
    # arm at elapsed 0 and collapse to 'Charge'; a
    # junk enum keys as its raw text, distinct from
    # every readable alarm, since it never fires.
    guard = _text(a.get('guard'))
    if guard in ('', 'None', 'Charge'):
        guard = 'Charge'
    offset = _alarm_offset(a)
    def num(v):
        # HUNT-877: a bool or out of bound value keys
        # as its raw text, distinct from every readable
        # alarm, the junk enum rule below. True keyed
        # as 1.0, the identity of a real 1 unit alarm.
        if isinstance(v, bool) or not _finite(v) \
                or abs(float(v)) > 100000.0:
            return _text(v)
        return float(v)
    parts = [
        guard,
        float(offset) if offset is not None
        else _text(a.get('offsetSec')),
        _alarm_choice(a, 'source', 'BT',
                      ('BT', 'RoR', 'Time'))
        or _text(a.get('source')),
        _alarm_choice(a, 'cond', '>=', ALARM_CONDS)
        or _text(a.get('cond')),
        num(a.get('value')),
        _alarm_choice(a, 'action', 'Banner',
                      ('Banner', 'Message'))
        or _text(a.get('action'))]
    # HUNT-787: the If Alarm guard is a condition
    # field, so it joins the identity, but only when
    # present: an unguarded alarm keeps its exact
    # pre-round-99 key, so a standing Message latch
    # and every stored guard target survive the
    # upgrade. Editing a dependent's guard makes it a
    # new alarm; editing the TARGET's condition
    # changes the target key, which is what makes the
    # dependent read as guard-edited and never arm.
    guard_key = _alarm_guard_alarm(a)[0]
    if guard_key:
        # HUNT-816: polarity is a condition field
        # too. Positive keeps the exact round 99
        # part, so standing latches and stored
        # guard targets survive; negative keys as
        # its own alarm. HUNT-827: relative mode
        # joins the same part, so absolute alarms
        # keep their exact earlier keys and a
        # relative dependent keys as its own alarm.
        _kind = 'ifnot' if _alarm_guard_neg(a) \
            else 'if'
        if _alarm_guard_rel(a):
            _kind += 'rel'
        parts.append([_kind, guard_key])
    return system.util.jsonEncode(parts)


def _alarm_readable(a):
    """True when evaluate_alarms can fire this
    definition as written (HUNT-787): the offset,
    the enumerated fields and the value all read
    through the evaluator's own coercions. A guard
    target that is not readable can never trigger,
    so its dependents never arm either."""
    if _alarm_offset(a) is None:
        return False
    if _alarm_choice(a, 'source', 'BT',
                     ('BT', 'RoR', 'Time')) is None:
        return False
    if _alarm_choice(a, 'cond', '>=',
                     ALARM_CONDS) is None:
        return False
    if _alarm_choice(a, 'action', 'Banner',
                     ('Banner', 'Message')) is None:
        return False
    # HUNT-805 (round 100): the event guard field
    # joins the read. A target stored with guard
    # Bogus (or a container) read readable, so its
    # dependent showed no problem while the
    # evaluator's _alarm_guard_elapsed returned
    # None forever and the dependent silently
    # never armed. The allowed set is exactly
    # what _alarm_guard_elapsed can arm on.
    guard = a.get('guard')
    if guard is not None and guard not in \
            ('',) + tuple(ALARM_GUARDS):
        return False
    # HUNT-877: value takes the editor and validator
    # bound too; True and 1e308 read readable and
    # the first fired at 1 unit.
    value = a.get('value')
    return not isinstance(value, bool) \
        and _finite(value) \
        and abs(float(value)) <= 100000.0


def _alarm_trigger_bases():
    """The relative baseline store (HUNT-827) as
    {guard reference: [elapsed, bt, ror]}; a
    missing or junk tag reads as no baselines, so
    a relative dependent whose guard triggered
    before its baseline existed never arms and
    Settings names it, instead of measuring a
    delta from a reading nobody captured."""
    try:
        raw = system.tag.readBlocking(
            [ALARM_TRIGGER_BASE_TAG])[0].value
    except:
        return {}
    if not raw:
        return {}
    try:
        data = system.util.jsonDecode(raw)
    except:
        return {}
    if not isinstance(data, dict):
        return {}
    out = {}
    for ref, base in data.items():
        # HUNT-848: a bool component is junk, not a
        # reading. [True, True, True] read as a
        # baseline of 1 s, 1 F and 1 F/min and a
        # delta fired from 1 F. An out of band BT
        # or RoR component reads missing (None)
        # and the status line names it below,
        # instead of the silent shape a 5000 F
        # baseline carried.
        if not isinstance(ref, basestring) \
                or not isinstance(base, list) \
                or not base \
                or isinstance(base[0], bool) \
                or not _finite(base[0]) \
                or not 0 <= float(base[0]) <= 86400:
            continue
        bt = base[1] if len(base) > 1 else None
        ror = base[2] if len(base) > 2 else None
        out[ref] = [
            float(base[0]),
            float(bt) if _finite(bt)
            and not isinstance(bt, bool)
            and 0 < float(bt) <= 700 else None,
            float(ror) if _finite(ror)
            and not isinstance(ror, bool)
            and abs(float(ror)) <= 1000.0
            else None]
    return out


def _alarm_rel_baseline(a, defs, keys, refs, bases,
                        index=None):
    """The captured baseline a relative dependent
    measures from (HUNT-827), or None: the store
    entry under the guard reference itself, or
    under a matched guard row identity (the base
    form an imported negative ring carries)."""
    if not bases:
        return None
    guard_key = _alarm_guard_alarm(a)[0]
    if guard_key in bases:
        return bases[guard_key]
    for i in _alarm_guard_match_indices(
            guard_key, defs, keys, refs, index):
        if refs[i] in bases:
            return bases[refs[i]]
        if keys[i] in bases:
            return bases[keys[i]]
    return None


def _alarm_rel_baseline_missed(a, defs, keys, refs,
                               triggered, bases,
                               index=None,
                               trig_refs=None):
    """True when a positive relative dependent's
    guard already triggered this roast with no
    baseline captured (HUNT-827): created or
    loaded after the guard fired, so its delta
    has no anchor and it cannot arm this roast."""
    if not _alarm_guard_rel(a) \
            or _alarm_guard_neg(a):
        return False
    guard_key = _alarm_guard_alarm(a)[0]
    return _alarm_guard_triggered(
        guard_key, defs, keys, refs, triggered,
        index, trig_refs) \
        and _alarm_rel_baseline(
            a, defs, keys, refs, bases,
            index) is None


def _alarm_rel_component_missed(a, defs, keys, refs,
                                triggered, bases,
                                index=None,
                                trig_refs=None,
                                charge_bt='unknown'):
    """The source component ('BT' or 'RoR') whose
    relative baseline reading was never captured
    (HUNT-848), or None. The guard triggered while
    that reading was dead (BT 0, RoR NaN), so the
    captured baseline carries None there and the
    delta can never measure: later readings do
    not recapture the component, because a delta
    from a later anchor is not the delta from
    the guard the user wrote. The dependent
    never arms on its delta, its offset can
    still trigger it, and the status line names
    the missing component instead of the old
    silent never-fire. A negative relative
    dependent measures BT from the charge temp,
    so a dead charge temp is its missing
    component the same way."""
    if not _alarm_guard_rel(a):
        return None
    src = _alarm_choice(a, 'source', 'BT',
                        ('BT', 'RoR', 'Time'))
    if src not in ('BT', 'RoR'):
        return None
    if _alarm_guard_neg(a):
        if src == 'RoR':
            return None
        if charge_bt == 'unknown':
            try:
                charge_bt = read_members(
                    ['ChargeTempF'])['ChargeTempF']
            except:
                charge_bt = None
        return 'BT' if _live_bt(charge_bt) is None \
            else None
    guard_key = _alarm_guard_alarm(a)[0]
    if not _alarm_guard_triggered(
            guard_key, defs, keys, refs, triggered,
            index, trig_refs):
        return None
    base = _alarm_rel_baseline(
        a, defs, keys, refs, bases, index)
    if base is None:
        return None
    comp = base[1] if src == 'BT' else base[2]
    return src if comp is None else None


def _alarm_target_dead_this_roast(d, idx, defs, keys,
                                  refs, triggered,
                                  bases, index=None,
                                  trig_refs=None,
                                  charge_bt='unknown'):
    """True when a guard target can no longer
    trigger this roast for a latch reason
    (HUNT-831): it sits behind an If Not gate
    that already shut, or it is a positive
    relative dependent whose baseline was
    missed. Its own dependents inherit the dead
    end instead of reading as merely waiting."""
    if triggered is None or keys[idx] in triggered:
        return False
    guard_key = _alarm_guard_alarm(d)[0]
    if not guard_key:
        return False
    if _alarm_guard_neg(d):
        if _alarm_guard_triggered(
                guard_key, defs, keys, refs,
                triggered, index, trig_refs):
            return True
        # HUNT-848: a negative relative target
        # whose charge temp baseline is missing
        # and whose offset cannot trigger it
        # never triggers either.
        return _alarm_rel_component_missed(
            d, defs, keys, refs, triggered, bases,
            index, trig_refs, charge_bt) is not None \
            and not (_alarm_offset(d) or 0) > 0
    if _alarm_rel_baseline_missed(
            d, defs, keys, refs, triggered, bases,
            index, trig_refs):
        return True
    return _alarm_rel_component_missed(
        d, defs, keys, refs, triggered, bases,
        index, trig_refs, charge_bt) is not None \
        and not (_alarm_offset(d) or 0) > 0


def _alarm_guard_problem(a, defs, keys=None,
                         seen=None, cache=None,
                         triggered=None, bases=None,
                         charge_bt='unknown'):
    """Why this definition's If Alarm guard can never
    let it arm (HUNT-787), or None when it has no
    guard or the guard can trigger: 'self' (the key
    is its own identity), 'missing' (no definition
    carries the key: the guard was deleted, or edited
    so its identity changed), 'disabled' (every
    definition carrying the key is off), 'invalid'
    (enabled but unreadable as written), 'cycle'
    (guards chase each other in a ring, so none can
    trigger first) and 'blocked' (the guard itself
    never arms for one of the reasons above). The
    evaluator and the Settings status line share this
    one read, so what Settings says is what arms."""
    guard_key = _alarm_guard_alarm(a)[0]
    if not guard_key:
        return None
    neg = _alarm_guard_neg(a)
    if keys is None:
        keys = [_alarm_key(d) for d in defs]
    # HUNT-803 (round 100): one evaluation shares a
    # memo cache. Identical-condition copies share
    # an identity, and the recursion explored every
    # copy branch at every level: 33 copies at 3
    # levels over a blocked bottom took 0.45 s in
    # CPython and over 2 s in Jython, per temp tick
    # and per status render. The cache key carries
    # the guard reference, the base identity (the
    # self read differs per dependent) and the seen
    # path (the cycle read), so identical branches
    # collapse to one walk per level and no result
    # leaks across different paths. The digest
    # references of every key ride the cache too,
    # hashed once per evaluation.
    if cache is None:
        cache = {}
    if 'refs' not in cache:
        cache['refs'] = [_alarm_key_ref(k) for k in keys]
    refs = cache['refs']
    # HUNT-850: the match index (full and base
    # identities) builds once and rides the cache
    # with the refs, so a long guard chain does
    # not re-encode every base identity at every
    # level of every dependent.
    if 'index' not in cache:
        cache['index'] = _alarm_match_index(
            defs, keys, refs)
    index = cache['index']
    # Self reads against the identity without the
    # guard pair: a guard pointing at this alarm's
    # own condition (or an identical duplicate,
    # which identity cannot tell apart from itself)
    # names exactly the base key, in digest or
    # legacy full form (HUNT-802). The editor
    # refuses creating one; stored data reads self
    # and never arms.
    _base_cache = cache.setdefault('base_of', {})
    if id(a) not in _base_cache:
        _base_cache[id(a)] = _alarm_base_key(a)
    base_key = _base_cache[id(a)]
    if _alarm_guard_matches(guard_key, base_key):
        return 'self'
    # HUNT-816: a negative dependent arms while
    # its guard has not triggered, so a guard
    # that can never trigger (missing, disabled,
    # unreadable, itself blocked, or in a ring)
    # does not stop it: the gate is open until
    # the guard actually triggers, which the
    # evaluator reads off the latch. The status
    # line names a guard that will never block.
    # Only self (above) and the junk sentinel
    # (no identity to watch the latch for) never
    # arm. A negative edge also breaks a guard
    # ring: the negative dependent can go first,
    # so the recursion below never runs for it
    # and a ring through it is not a deadlock.
    if neg:
        if guard_key == ALARM_GUARD_JUNK_KEY:
            return 'missing'
        return None
    # HUNT-827: a positive relative dependent
    # whose guard triggered with no baseline
    # captured cannot arm this roast; the status
    # line names that shape in its own words
    # before this generic blocked read.
    if triggered is not None \
            and _alarm_rel_baseline_missed(
                a, defs, keys, refs, triggered,
                bases or {}, index):
        return 'blocked'
    # HUNT-848: a relative delta whose baseline
    # component was never captured cannot arm;
    # with no positive offset to trigger it the
    # dependent is blocked, and its own
    # dependents inherit that instead of waiting
    # on a trigger that cannot happen. The
    # status line names the component.
    if triggered is not None \
            and _alarm_rel_component_missed(
                a, defs, keys, refs, triggered,
                bases or {}, index,
                charge_bt=charge_bt) is not None \
            and not (_alarm_offset(a) or 0) > 0:
        return 'blocked'
    seen = seen or []
    cache_key = (guard_key, base_key, tuple(seen))
    if cache_key in cache:
        return cache[cache_key]
    target_idx = _alarm_guard_match_indices(
        guard_key, defs, keys, refs, index)
    targets = [defs[i] for i in target_idx]
    if not targets:
        result = 'missing'
    else:
        enabled = [i for i in target_idx
                   if _alarm_enabled(defs[i])]
        if not enabled:
            result = 'disabled'
        else:
            readable = [i for i in enabled
                        if _alarm_readable(defs[i])]
            if not readable:
                result = 'invalid'
            elif guard_key in seen:
                result = 'cycle'
            else:
                reasons = []
                result = None
                for i in readable:
                    # HUNT-831: a target behind a
                    # shut If Not gate (or with a
                    # missed relative baseline) is
                    # dead this roast, so this
                    # dependent is blocked, not
                    # merely waiting on a guard
                    # that can still trigger.
                    if _alarm_target_dead_this_roast(
                            defs[i], i, defs, keys,
                            refs, triggered, bases,
                            index,
                            charge_bt=charge_bt):
                        reasons.append('blocked')
                        continue
                    reason = _alarm_guard_problem(
                        defs[i], defs, keys,
                        seen + [guard_key], cache,
                        triggered, bases, charge_bt)
                    if reason is None:
                        result = None
                        break
                    reasons.append(reason)
                else:
                    result = ('cycle' if 'cycle' in reasons
                              else 'blocked')
    cache[cache_key] = result
    return result


def _alarm_neg_guard_dead_reason(a, defs, keys=None,
                                 cache=None,
                                 triggered=None,
                                 bases=None,
                                 charge_bt='unknown'):
    """Why a negative guard will never block its
    dependent (HUNT-816), or None when the guard
    can still trigger: 'missing', 'disabled',
    'invalid', 'cycle' or 'blocked', the
    _alarm_guard_problem vocabulary read on the
    guard target itself. The dependent arms
    either way; Settings names the dead guard so
    an If Not gate that cannot shut is never
    silent. A junk sentinel guard returns None
    here: that dependent never arms and the
    problem read already names it."""
    guard_key = _alarm_guard_alarm(a)[0]
    if not guard_key \
            or guard_key == ALARM_GUARD_JUNK_KEY:
        return None
    if keys is None:
        keys = [_alarm_key(d) for d in defs]
    if cache is None:
        cache = {}
    if 'refs' not in cache:
        cache['refs'] = [_alarm_key_ref(k)
                         for k in keys]
    refs = cache['refs']
    if 'index' not in cache:
        cache['index'] = _alarm_match_index(
            defs, keys, refs)
    index = cache['index']
    target_idx = _alarm_guard_match_indices(
        guard_key, defs, keys, refs, index)
    targets = [defs[i] for i in target_idx]
    if not targets:
        return 'missing'
    enabled = [i for i in target_idx
               if _alarm_enabled(defs[i])]
    if not enabled:
        return 'disabled'
    readable = [i for i in enabled
                if _alarm_readable(defs[i])]
    if not readable:
        return 'invalid'
    reasons = []
    for i in readable:
        # HUNT-831: the chained dead end. A guard
        # behind a shut If Not gate never triggers,
        # so this If Not gate never blocks either,
        # and Settings must name it like the direct
        # dead guard shapes.
        if _alarm_target_dead_this_roast(
                defs[i], i, defs, keys, refs,
                triggered, bases, index,
                charge_bt=charge_bt):
            reasons.append('blocked')
            continue
        reason = _alarm_guard_problem(
            defs[i], defs, keys, cache=cache,
            triggered=triggered, bases=bases,
            charge_bt=charge_bt)
        if reason is None:
            return None
        reasons.append(reason)
    return ('cycle' if 'cycle' in reasons
            else 'blocked')


def _alarm_display_name(raw, fallback):
    """An alarm or guard name as the one-line Settings
    status may print it (HUNT-787): control
    characters and quotes read as spaces, capped so
    one long name cannot flood the line."""
    out = []
    for ch in _text(raw):
        out.append(ch if ord(ch) >= 32
                   and ord(ch) != 127 and ch != '"'
                   else ' ')
    text = ' '.join(u''.join(out).split())[:60].strip()
    return text or fallback


def _alarm_guard_resolved_name(a, defs, keys=None,
                               refs=None, index=None):
    """The guard name a reader may print for this
    dependent (HUNT-807, round 100): the resolved
    target's current name, so renaming a guard
    stops leaving the old snapshot in the table
    and status line forever. Identical copies
    share the identity, so a snapshot naming any
    surviving copy stands; only when it names none
    of them does the first copy's name print. An
    unresolved guard keeps its snapshot, the only
    name it has."""
    guard_key, guard_name = _alarm_guard_alarm(a)
    if not guard_key:
        return guard_name
    if keys is None:
        keys = [_alarm_key(d) for d in defs]
    if refs is None:
        refs = [_alarm_key_ref(k) for k in keys]
    names = []
    for i in _alarm_guard_match_indices(
            guard_key, defs, keys, refs, index):
        names.append(_text(
            defs[i].get('name')).strip())
    if not names or guard_name in names:
        return guard_name
    return names[0] or guard_name


def _alarm_triggered_keys(defs):
    """The trigger latch identities (HUNT-808,
    round 100), read like evaluate_alarms reads
    them; a missing or junk tag reads as nothing
    triggered."""
    try:
        raw = system.tag.readBlocking(
            [ALARM_TRIGGERED_TAG])[0].value
    except:
        return []
    return _fired_keys(raw, defs, _alarm_key)


def _prune_stale_trigger_latch(defs):
    """Clear trigger latch entries a loaded table
    cannot stand behind (HUNT-822): a loaded alarm
    whose guard is missing, cyclic or otherwise
    never-arming under the loaded table, yet whose
    identity matches a latch entry from the table
    it replaced, read in Settings as already
    triggered this roast, and a dependent guarding
    on it could arm on a trigger that never
    happened under these alarms. Those entries clear
    before the load writes, so no evaluation sees
    them; charge still clears the whole latch, and
    an alarm that can arm under the loaded table
    keeps its entry, so nothing refires. Returns
    how many loaded alarms were pruned."""
    triggered = _alarm_triggered_keys(defs)
    if not triggered:
        return 0
    keys = [_alarm_key(d) for d in defs]
    cache = {'refs': [_alarm_key_ref(k) for k in keys]}
    stale = []
    stale_idx = []
    for i, d in enumerate(defs):
        if keys[i] in triggered and \
                _alarm_guard_problem(
                    d, defs, keys, cache=cache):
            stale.append(keys[i])
            stale_idx.append(i)
    if not stale:
        return 0
    refs = [_alarm_key_ref(k) for k in stale]
    keep = [k for k in triggered
            if k not in stale and k not in refs]
    try:
        system.tag.writeBlocking(
            [ALARM_TRIGGERED_TAG],
            [system.util.jsonEncode(keep)])
    except:
        pass
    # HUNT-851: the pruned identities lose their
    # relative baselines with the latch. Capture
    # is once-only, so a guard that re-triggers
    # under the loaded table measured its delta
    # from the stale baseline the replaced table
    # captured. Every spelling of the identity
    # (full, digest, base, base digest) clears.
    bases = _alarm_trigger_bases()
    if bases:
        index = cache.get('index') or \
            _alarm_match_index(defs, keys,
                               cache['refs'])
        drop = set()
        for i in stale_idx:
            drop.add(keys[i])
            drop.add(cache['refs'][i])
            drop.add(index['bases'][i])
            drop.add(index['base_refs'][i])
        kept = dict((k, v) for k, v in bases.items()
                    if k not in drop)
        if len(kept) != len(bases):
            try:
                system.tag.writeBlocking(
                    [ALARM_TRIGGER_BASE_TAG],
                    [system.util.jsonEncode(kept)
                     if kept else ''])
            except:
                pass
    return len(stale)


def alarm_guard_status_text(defs=None):
    """The Settings If Alarm line (HUNT-787): every
    dependent whose guard can never let it arm, named
    with its guard snapshot and the reason, or the
    standing explanation of the feature, including
    that the offset stays a gate counted from the
    event guard, never a delay after the If Alarm
    trigger and never an alternative trigger.
    HUNT-816: a negative (If Not Alarm) dependent
    is named too when its guard will never block
    it, when the guard has already triggered and
    shut the gate, and when it already triggered
    before its guard shut it."""
    if defs is None:
        defs = alarm_definitions()
    keys = [_alarm_key(d) for d in defs]
    refs = [_alarm_key_ref(k) for k in keys]
    # HUNT-850: one match index and one latch
    # digest set for the whole render.
    index = _alarm_match_index(defs, keys, refs)
    cache = {'refs': refs, 'index': index}
    triggered = _alarm_triggered_keys(defs)
    trig_refs = set(_alarm_key_ref(k)
                    for k in triggered)
    bases = _alarm_trigger_bases()
    # HUNT-848: the charge temp a negative
    # relative delta measures from, read once
    # when any such dependent stands.
    charge_bt = 'unknown'
    if any(_alarm_guard_rel(d)
           and _alarm_guard_neg(d) for d in defs):
        try:
            charge_bt = read_members(
                ['ChargeTempF'])['ChargeTempF']
        except:
            charge_bt = None
    why = {'self': 'is itself',
           'missing': 'is missing (deleted or edited)',
           'disabled': 'is disabled',
           'invalid': 'cannot fire as written',
           'cycle': 'forms a guard cycle',
           'blocked': 'itself never triggers'}
    lines = []
    for i, a in enumerate(defs):
        guard_key, guard_name = _alarm_guard_alarm(a)
        if not guard_key:
            continue
        # HUNT-806 (round 100): a dependent the user
        # switched off is not a problem to name.
        if not _alarm_enabled(a):
            continue
        # HUNT-833: junk polarity or relative
        # reads as the sentinel; name it as the
        # guard it tried to be.
        neg = _alarm_guard_neg_shown(a)
        rel = _alarm_guard_rel_shown(a)
        kind = 'If Not Alarm' if neg else 'If Alarm'
        if rel:
            kind += ' relative'
        shown_name = _alarm_guard_resolved_name(
            a, defs, keys, refs, index)
        dep_name = _alarm_display_name(
            a.get('name'), 'Alarm')
        g_name = _alarm_display_name(
            shown_name, 'unnamed alarm')
        guard_hit = _alarm_guard_triggered(
            guard_key, defs, keys, refs, triggered,
            index, trig_refs)
        # HUNT-827: a relative dependent created
        # after its guard triggered has no baseline
        # to measure from; name that shape in its
        # own words instead of the generic blocked
        # read below.
        if keys[i] not in triggered \
                and _alarm_rel_baseline_missed(
                    a, defs, keys, refs, triggered,
                    bases, index, trig_refs):
            lines.append(
                '"%s" will not trigger this roast: its '
                'If Alarm relative guard "%s" '
                'triggered before its starting value was '
                'recorded.' % (dep_name, g_name))
            continue
        reason = _alarm_guard_problem(
            a, defs, keys, cache=cache,
            triggered=triggered, bases=bases,
            charge_bt=charge_bt)
        # HUNT-848: a relative delta whose
        # baseline component was never captured
        # names the component. With a positive
        # offset the alarm can still trigger on
        # the offset alone; without one it will
        # not arm this roast. A shut negative
        # gate keeps its own naming below.
        _comp = _alarm_rel_component_missed(
            a, defs, keys, refs, triggered, bases,
            index, trig_refs, charge_bt)
        if _comp and keys[i] not in triggered \
                and not (neg and guard_hit) \
                and reason in (None, 'blocked'):
            if (_alarm_offset(a) or 0) > 0:
                lines.append(
                    '"%s" will not trigger this roast: '
                    'its %s guard "%s" has no %s '
                    'starting value, so only its '
                    'offset can trigger it.'
                    % (dep_name, kind, g_name,
                       _comp))
            else:
                lines.append(
                    '"%s" will not trigger this roast: '
                    'its %s guard "%s" has no %s '
                    'starting value recorded.'
                    % (dep_name, kind, g_name,
                       _comp))
            continue
        if reason is not None:
            # HUNT-816: a junk negative guard is
            # unreadable, not missing; the snapshot
            # may name a real alarm the polarity
            # junk cut it off from.
            text_why = why[reason]
            if neg and reason == 'missing':
                text_why = 'is unreadable as written'
            # HUNT-808 (round 100): an alarm that
            # already triggered this roast did arm;
            # Settings must not retroactively say it
            # never arms when its guard is then
            # deleted, disabled or edited.
            if keys[i] in triggered:
                lines.append(
                    '"%s" already triggered this '
                    'roast; its %s guard "%s" %s.'
                    % (dep_name, kind, g_name,
                       text_why))
            else:
                lines.append(
                    '"%s" never triggers: its %s guard '
                    '"%s" %s.'
                    % (dep_name, kind, g_name,
                       text_why))
            continue
        if not neg:
            continue
        # HUNT-852: the negative lines carry the
        # kind, so a negative relative guard
        # keeps the word relative the table
        # already showed (not rel); the hardcoded
        # If Not Alarm wording dropped it.
        # HUNT-816 negative naming. The gate shuts
        # when the guard triggers: a dependent
        # that has not triggered will not newly
        # arm, and one that has keeps its Message
        # latch while a Banner stops showing.
        if guard_hit:
            if keys[i] in triggered:
                lines.append(
                    '"%s" already triggered this '
                    'roast; its %s guard '
                    '"%s" has since triggered, so a '
                    'Banner no longer shows and the '
                    'Message stays.'
                    % (dep_name, kind, g_name))
            else:
                lines.append(
                    '"%s" will not trigger this roast: '
                    'its %s guard "%s" '
                    'has already triggered.'
                    % (dep_name, kind, g_name))
            continue
        dead = _alarm_neg_guard_dead_reason(
            a, defs, keys, cache=cache,
            triggered=triggered, bases=bases,
            charge_bt=charge_bt)
        if dead:
            # HUNT-835: a dependent that already
            # triggered did arm; the present tense
            # arms-without wording after its guard
            # is deleted reads as if it still will.
            if keys[i] in triggered:
                lines.append(
                    '"%s" already triggered this '
                    'roast; its %s guard '
                    '"%s" will never block it now: '
                    'that guard %s.'
                    % (dep_name, kind, g_name,
                       why[dead]))
            else:
                lines.append(
                    '"%s" triggers without its %s '
                    'guard "%s" ever blocking '
                    'it: that guard %s.'
                    % (dep_name, kind, g_name,
                       why[dead]))
    if lines:
        shown = lines[:6]
        if len(lines) > 6:
            shown.append('And %d more guard notes.'
                         % (len(lines) - 6))
        return ' '.join(shown)
    return ''


def _alarm_guard_note_suffix(defs):
    """A short orphan warning for editor, delete and
    ghost notes (HUNT-787): deleting or editing a
    guard, or regenerating ghost alarms over one,
    can leave dependents that never arm; the note
    says so at once and the status line names them.
    HUNT-816: a negative dependent whose guard
    will never block it counts too, in its own
    words, so deleting a guard cannot silently
    turn an If Not gate into no gate."""
    keys = [_alarm_key(d) for d in defs]
    refs = [_alarm_key_ref(k) for k in keys]
    index = _alarm_match_index(defs, keys, refs)
    cache = {'refs': refs, 'index': index}
    triggered = _alarm_triggered_keys(defs)
    trig_refs = set(_alarm_key_ref(k)
                    for k in triggered)
    bases = _alarm_trigger_bases()
    n = 0
    m = 0
    for i, a in enumerate(defs):
        # HUNT-806/808: disabled dependents and
        # already-triggered dependents are not
        # never-arming alarms to count.
        if not _alarm_enabled(a) \
                or keys[i] in triggered \
                or not _alarm_guard_alarm(a)[0]:
            continue
        if _alarm_guard_problem(
                a, defs, keys, cache=cache,
                triggered=triggered, bases=bases):
            n += 1
        elif _alarm_guard_neg(a):
            guard_key = _alarm_guard_alarm(a)[0]
            if not _alarm_guard_triggered(
                    guard_key, defs, keys, refs,
                    triggered, index, trig_refs) \
                    and _alarm_neg_guard_dead_reason(
                        a, defs, keys, cache=cache,
                        triggered=triggered,
                        bases=bases):
                m += 1
    out = ''
    if n:
        out += (' %d alarm%s never arm%s, see the If '
                'Alarm line.'
                % (n, '' if n == 1 else 's',
                   's' if n == 1 else ''))
    if m:
        out += (' %d If Not Alarm guard%s will '
                'never block, see the If Alarm line.'
                % (m, '' if m == 1 else 's'))
    return out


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


def _live_bt(v):
    """A live bean temp reading, or None when it
    is no reading (HUNT-836): non-finite, the 0 F
    dead probe sentinel, or outside the 0 to 700 F
    house band. A spike to 5000 F or infinity is a
    probe glitch, not a roast temp; alarms,
    deviation tiles and suggestions read it as
    missing instead of firing or printing it."""
    if isinstance(v, bool) or not _finite(v):
        return None
    f = float(v)
    return f if 0.0 < f <= 700.0 else None


def _alarm_cond_hit(cond, v, target):
    """One alarm condition compare (HUNT-828):
    >= and <= as written; == within half a unit
    and != outside it, the whole degree resolution
    a live reading carries."""
    if cond == '>=':
        return v >= target
    if cond == '<=':
        return v <= target
    if cond == '==':
        return abs(v - target) <= 0.5
    return abs(v - target) > 0.5


def _alarm_done(a, ref, bases, vals):
    """True when an alarm has done its job, so its text
    clears. A first crack alarm is done at FC Start. Any
    alarm that first triggered before Drop is done at
    Drop. One that triggers after Drop, such as a cooling
    reminder, still shows."""
    fc = vals['FirstCrackStartElapsedSec']
    if fc is not None and fc >= 0:
        words = '%s %s' % (_text(a.get('name')),
                           _text(a.get('message')))
        if 'first crack' in words.lower() \
                and _alarm_choice(a, 'guard', 'None',
                                  ALARM_GUARDS) in (
                                      'None', 'Charge', 'TP',
                                      'Dry End'):
            return True
    drop = vals['DropElapsedSec']
    if vals['State'] == 'Roasting' or drop is None:
        return False
    base = bases.get(ref)
    return bool(base) and base[0] < drop


def evaluate_alarms():
    """Evaluate the alarm table against the live tags and
    publish AlarmText / AlarmActive for the Roast page banner.
    An alarm arms only once its guard event has happened plus
    its offset seconds."""
    members = ['State', 'StartTime', 'BeanTempF', 'RateOfRiseF',
               '_AlarmFiredJson', 'TurningPointElapsedSec',
               'AlarmMessageSeq', 'DropTempF', 'ChargeTempF']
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
            # Message alarm that triggered after Drop keeps
            # showing until the next charge or reset. This branch runs on the Finish press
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
            bases = _alarm_trigger_bases()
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
                        and _alarm_key(a) in fired
                        and not _alarm_done(
                            a, _alarm_key_ref(_alarm_key(a)),
                            bases, vals)):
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
                    base = bases.get(
                        _alarm_key_ref(_alarm_key(a)))
                    texts.append((base[0] if base else None,
                                  _text(a.get('message'))
                                  or _text(a.get('name'))
                                  or 'Alarm'))
            write_members([('AlarmText', _newest_text(texts)),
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
    # HUNT-787 (round 99): the trigger latch, every
    # alarm identity that has triggered this roast,
    # Banner and Message alike, so an If Alarm
    # dependent can arm after a Banner guard whose
    # condition has since dropped. It reads like the
    # fired set; a missing or junk tag reads as
    # nothing triggered, so dependents wait instead
    # of firing early. Cleared on charge and reset in
    # _reset_live_analytics.
    try:
        raw_triggered = system.tag.readBlocking(
            [ALARM_TRIGGERED_TAG])[0].value
    except:
        raw_triggered = ''
    triggered = _fired_keys(raw_triggered, defs,
                            _alarm_key)
    keys = [_alarm_key(a) for a in defs]
    # A dependent of a self, missing, disabled,
    # unreadable, cyclic or itself-blocked guard
    # never arms, even if the latch still carries the
    # old key from before the guard was deleted,
    # edited or switched off: the problem read runs
    # before the latch read, the same read Settings
    # prints by name.
    # HUNT-803: one memo cache for the whole
    # evaluation; HUNT-802: the latch match reads
    # digest references beside full keys, so a
    # dependent stored in either form arms on the
    # same trigger.
    refs = [_alarm_key_ref(k) for k in keys]
    # HUNT-850: one match index, one latch set
    # and one latch digest set per evaluation;
    # the fixpoint passes below read them, and
    # a new trigger joins both sets as it lands.
    index = _alarm_match_index(defs, keys, refs)
    _cache = {'refs': refs, 'index': index}
    bases = _alarm_trigger_bases()
    base_changed = False
    start_triggered = list(triggered)
    trig_set = set(triggered)
    trig_refs = set(_alarm_key_ref(k)
                    for k in triggered)
    problems = [_alarm_guard_problem(
                    a, defs, keys, cache=_cache,
                    triggered=start_triggered,
                    bases=bases,
                    charge_bt=vals['ChargeTempF'])
                for a in defs]
    guard_idx = [_alarm_guard_match_indices(
                     _alarm_guard_alarm(a)[0],
                     defs, keys, refs, index)
                 for a in defs]
    bt_live = _live_bt(_seek_corrected_temp(
        vals['BeanTempF'], vals['DropTempF']))
    ror_live = (float(vals['RateOfRiseF'])
                if _finite(vals['RateOfRiseF'])
                and not isinstance(
                    vals['RateOfRiseF'], bool)
                else None)
    hit_now = []
    trig_changed = False
    # Fixpoint passes: a chain (C waits on B waits on
    # A) arms in one evaluation whatever order the
    # table lists it in, instead of one link per temp
    # tick. Each pass can only add triggered keys, so
    # len(defs) + 2 passes always settle, the extra
    # pass for the HUNT-829 deferral below.
    prev_grew = True
    for _pass in range(len(defs) + 3):
        grew = False
        deferred = False
        for i, a in enumerate(defs):
            if i in hit_now:
                continue
            # HUNT-808 (round 100): a dependent that
            # already triggered this roast stands on
            # its latch like a Message dependent. A
            # pending dependent (never triggered)
            # keeps the round 99 rule and never arms
            # on a broken guard; the condition itself
            # must still hold below, so the banner
            # keeps its continuous semantics, and
            # disabling the dependent itself still
            # clears it (HUNT-404).
            if problems[i] and keys[i] not in triggered:
                continue
            if not _alarm_enabled(a):
                continue
            guard_key = _alarm_guard_alarm(a)[0]
            neg = bool(guard_key) \
                and _alarm_guard_neg(a)
            guard_hit = _alarm_guard_triggered(
                guard_key, defs, keys, refs,
                trig_set, index, trig_refs) \
                if guard_key else False
            if neg:
                # HUNT-816: the negative gate. The
                # dependent arms only while the
                # guard has not triggered this
                # roast; once the guard triggers it
                # must not newly arm, and a showing
                # Banner stops showing. A latched
                # Message stands below on the fired
                # set. Same tick, list order
                # decides: a dependent listed before
                # its guard can fire in the
                # evaluation its guard fires.
                if guard_hit:
                    continue
                # HUNT-829: a dependent listed
                # AFTER its guard must not newly
                # arm in the evaluation its guard
                # triggers, even when the guard
                # chain sits after it in the list
                # and only triggers in a later
                # fixpoint pass. It defers until a
                # pass where nothing new triggered,
                # so the guard chain settles first;
                # if the guard triggered by then,
                # the gate above blocks it.
                if keys[i] not in start_triggered \
                        and prev_grew \
                        and any(j < i
                                for j in guard_idx[i]):
                    deferred = True
                    continue
            elif guard_key and not guard_hit \
                    and keys[i] not in triggered:
                continue
            offset = _alarm_offset(a)
            if offset is None:
                continue
            src = _alarm_choice(a, 'source', 'BT',
                                ALARM_SOURCES)
            cond = _alarm_choice(a, 'cond', '>=',
                                 ALARM_CONDS)
            action = _alarm_choice(a, 'action', 'Banner',
                                   ALARM_ACTIONS)
            if src is None or cond is None \
                    or action is None:
                continue
            # HUNT-877: the evaluator's own value read
            # takes the same bound as _alarm_readable.
            if isinstance(a.get('value'), bool):
                continue
            try:
                target = float(a.get('value'))
            except Exception:
                continue
            if not _finite(target) \
                    or abs(target) > 100000.0:
                continue
            if guard_key and _alarm_guard_rel(a):
                # HUNT-827: relative mode. The
                # value is a delta from the source
                # reading captured when the guard
                # triggered, and a positive offset
                # is itself a trigger that many
                # seconds after the guard
                # triggered, whichever comes first
                # (Artisan alarmtime 10, whose time
                # and temperature conditions are a
                # disjunction). The event guard
                # does not gate a relative alarm:
                # Artisan carries one From field,
                # and here it is the guard alarm.
                # A negative relative dependent
                # measures from charge (elapsed 0,
                # the charge temp, RoR 0), the
                # anchor its open gate starts at;
                # it must fire before its guard
                # triggers, like every If Not.
                if neg:
                    base = [0.0,
                            _live_bt(
                                vals['ChargeTempF']),
                            0.0]
                else:
                    base = _alarm_rel_baseline(
                        a, defs, keys, refs, bases,
                        index)
                if base is None:
                    continue
                if src == 'BT':
                    delta = (bt_live - base[1]
                             if bt_live is not None
                             and base[1] is not None
                             else None)
                elif src == 'RoR':
                    delta = (ror_live - base[2]
                             if ror_live is not None
                             and base[2] is not None
                             else None)
                else:
                    delta = float(elapsed) - base[0]
                hit = (offset > 0
                       and elapsed >= base[0] + offset) \
                    or (delta is not None
                        and _alarm_cond_hit(
                            cond, delta, target))
                if not hit:
                    continue
            else:
                g = _alarm_guard_elapsed(
                    a.get('guard'), vals)
                # HUNT-181/403: a bad offset skips
                # the one alarm. The absolute offset
                # stays a gate counted from the
                # guard event: an If Alarm
                # dependent still waits for guard
                # event plus offset AND its own
                # condition. Relative mode above is
                # the opt-in Artisan shape.
                if g is None or elapsed < g + offset:
                    continue
                if src == 'RoR':
                    v = ror_live
                elif src == 'Time':
                    v = float(elapsed)
                else:
                    # HUNT-501: BT alarms read the
                    # seek corrected temp.
                    # HUNT-836: an out of band or
                    # non-finite temp is no reading,
                    # so a spike neither fires nor
                    # latches the alarm.
                    v = bt_live
                if v is None:
                    continue
                if not _alarm_cond_hit(cond, v, target):
                    continue
            hit_now.append(i)
            if keys[i] not in triggered:
                triggered.append(keys[i])
                trig_set.add(keys[i])
                trig_refs.add(refs[i])
                grew = True
                trig_changed = True
                # HUNT-827: capture the baseline a
                # relative dependent will measure
                # from, at the trigger moment, once.
                if refs[i] not in bases:
                    bases[refs[i]] = [float(elapsed),
                                      bt_live, ror_live]
                    base_changed = True
        prev_grew = grew
        # A pass that only deferred (its guard chain
        # never triggered, a disabled guard say) still
        # owes the deferred dependent one settled
        # pass in this same evaluation.
        if not grew and not deferred and _pass >= 1:
            break
    # HUNT-829: an already triggered negative
    # Banner dependent stops showing in the
    # evaluation its guard triggers, even when the
    # guard chain triggers in a later pass than the
    # one that re-hit the banner. A latched Message
    # stands on the fired set below either way.
    hit_now = [i for i in hit_now
               if not (_alarm_guard_neg(defs[i])
                       and keys[i] in start_triggered
                       and _alarm_guard_triggered(
                           _alarm_guard_alarm(
                               defs[i])[0],
                           defs, keys, refs,
                           trig_set, index, trig_refs)
                       and not _alarm_guard_triggered(
                           _alarm_guard_alarm(
                               defs[i])[0],
                           defs, keys, refs,
                           start_triggered, index))]
    texts = []
    new_msgs = []
    fired_changed = False
    for i, a in enumerate(defs):
        if not _alarm_enabled(a):
            continue
        action = _alarm_choice(a, 'action', 'Banner',
                               ALARM_ACTIONS)
        # HUNT-239: the message reads through _text;
        # a container reads as absent and the name /
        # 'Alarm' fallbacks apply.
        msg = _text(a.get('message')) \
            or _text(a.get('name')) or 'Alarm'
        done = _alarm_done(a, refs[i], bases, vals)
        base = bases.get(refs[i])
        shown = (base[0] if base else None, msg)
        if action == 'Message':
            if i in hit_now and keys[i] not in fired:
                fired.append(keys[i])
                fired_changed = True
                if not done:
                    new_msgs.append(msg)
            # A latched Message stands for the roast
            # even if its If Alarm guard is deleted,
            # edited or disabled afterwards: it already
            # fired, and the latch rule outranks the
            # guard. A disabled dependent itself still
            # clears above (HUNT-404).
            if keys[i] in fired and not done:
                texts.append(shown)
        elif action == 'Banner' and i in hit_now \
                and not done:
            texts.append(shown)
    pairs = [('AlarmText', _newest_text(texts)),
             ('AlarmActive', bool(texts))]
    if fired_changed:
        pairs.append(('_AlarmFiredJson',
                      system.util.jsonEncode(fired)))
    if new_msgs:
        # Polish phase 3/4 (HUNT-19): the toast
        # watches AlarmMessageSeq, which increments on
        # every new latch batch, so identical message
        # text still toasts once per latch.
        pairs.append(('AlarmMessageText',
                      _join_texts(new_msgs)))
        pairs.append(('AlarmMessageSeq',
                      int(vals['AlarmMessageSeq'] or 0) + 1))
    write_members(pairs)
    # The trigger latch writes only when it grew;
    # writing the same list every temp tick would tax
    # the tag for nothing. Bare except: a missing tag
    # on an older gateway must not freeze evaluation.
    if trig_changed:
        try:
            system.tag.writeBlocking(
                [ALARM_TRIGGERED_TAG],
                [system.util.jsonEncode(triggered)])
        except:
            pass
    # HUNT-827: baselines write only when a new
    # trigger captured one, the latch rule.
    if base_changed:
        try:
            system.tag.writeBlocking(
                [ALARM_TRIGGER_BASE_TAG],
                [system.util.jsonEncode(bases)])
        except:
            pass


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
        # HUNT-752: Complete (and Idle) show the
        # deviation and AUC guide dashed, never a
        # value frozen at the Finish press.
        try:
            _dash_post_drop_readouts(True)
        except:
            pass
        return
    elapsed = int((now_ms - vals['StartTime'].getTime()) / 1000)
    # HUNT-694 (round 89): a stamp at second 0 is
    # stamped, the HUNT-621 read. The old or -1
    # form read an FC stamp in the charge second
    # as unstamped and turning point tracking ran
    # on past it.
    if (state == 'Roasting'
            and (vals['FirstCrackStartElapsedSec'] is None
                 or vals['FirstCrackStartElapsedSec'] < 0)):
        _track_turning_point(temp, elapsed)
    update_live_auc(ror)
    evaluate_alarms()
    update_bg_deviation(temp, elapsed, ror)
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
    _write_bg_ror_deviation('--')
    _write_auc_delta('--')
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
    # HUNT-787: the If Alarm trigger latch clears
    # with the fired set above, on every charge and
    # reset route through here, so a dependent waits
    # for its guard to trigger again in the new
    # roast. Bare except like the root tags below.
    try:
        system.tag.writeBlocking(
            [ALARM_TRIGGERED_TAG], [''])
    except:
        pass
    # HUNT-827: relative baselines clear with the
    # trigger latch they anchor.
    try:
        system.tag.writeBlocking(
            [ALARM_TRIGGER_BASE_TAG], [''])
    except:
        pass
    try:
        system.tag.writeBlocking(
            [PROJECTION_LINE_TAG], ['Proj: --'])
    except:
        pass
    try:
        system.tag.writeBlocking(
            [PHASE_GAIN_LINE_TAG],
            [PHASE_GAIN_IDLE_TEXT])
    except:
        pass


def clear_roast_again_outcome(reset_levels=False):
    """HUNT-434 (polish round 61): clear the Roast
    Again staging pair. Called by reset_batch (every
    fresh workspace route passes through it, and
    roast_again writes its own values after its reset
    call), by save_current_batch once the repeat roast
    lands, and by confirm_delete when the deleted
    batch is the staged source."""
    _was_live = False
    if reset_levels:
        try:
            _was_live = bool(system.tag.readBlocking(
                [ROAST_AGAIN_SOURCE_TAG])[0].value)
        except:
            _was_live = False
    system.tag.writeBlocking(
        [ROAST_AGAIN_SOURCE_TAG, ROAST_AGAIN_OUTCOME_TAG],
        [0, ''])
    if reset_levels and _was_live:
        # HUNT-639 (polish round 85): levels staged by
        # Roast Again are bean specific staging like
        # the outcome; a bean change that supersedes
        # the staging returns Fan and Heat to the 5
        # and 5 defaults instead of silently keeping
        # the source roast's start for a new bean.
        write_members([('FanLevel', 5), ('HeatLevel', 5)])
        sim_apply_rate()


def _restage_selected_detail():
    """Ask every open detail page to
    restage its own batch, so a ghost clear or
    restage redraws the detail plotter columns
    (B2, bCHARGE..bCOOL) beside the live overlays
    instead of leaving the previous ghost drawn on
    BatchDetail. A fault costs the refresh, never
    the ghost change that already landed."""
    try:
        import roastery.batches as _batches
        _batches.detail_refresh_broadcast()
    except:
        pass


def clear_background(self=None):
    """Clear the staged background ghost (Settings Background
    Clear button): drop the staged points and label and
    rebuild the overlays. Pending playback prompts die with
    the ghost (Tier 2 item 11)."""
    system.tag.writeBlocking(
        [BACKGROUND_JSON, '[default]Roastery/BackgroundLabel',
         BACKGROUND_DROP_TAG, BACKGROUND_EVENTS_TAG,
         BG_ALARMS_TAG],
        ['', '', -1.0, '', ''])
    write_members([('BgPhaseDrySec', -1), ('BgPhaseFcSec', -1),
                   ('BgPhaseDropSec', -1),
                   ('BgDeviationText', '--'),
                   ('PlaybackText', ''), ('PlaybackActive', False),
                   ('_PlaybackFiredJson', '')])
    # HUNT-984: ghost main events die with the
    # ghost; guarded so a gateway predating the
    # tag still clears.
    try:
        system.tag.writeBlocking(
            [BACKGROUND_MAIN_EVENTS_TAG], [''])
    except:
        pass
    _write_auc_delta('--')
    # HUNT-682: the staged phase temps die with the
    # ghost, the BgPhase seconds rule.
    try:
        system.tag.writeBlocking(
            [BG_PHASE_DRY_TEMP_TAG, BG_PHASE_FC_TEMP_TAG],
            [0.0, 0.0])
    except:
        pass
    _write_bg_ror_deviation('--')
    # HUNT-692 (round 89): a standing suggestion
    # raised at a ghost threshold comes down with
    # the ghost; one raised at the saved scalar
    # stands, it never read the ghost.
    _clear_stale_suggestion()
    build_overlays()
    # The live analyzer ghost fields follow the
    # staged ghost at once; at Idle or Complete
    # no temp tick may ever refresh them.
    update_analyzer()
    # HUNT-1001: the detail plotter read the
    # cleared ghost; restage it like
    # plotter_submit does.
    _restage_selected_detail()
    if self is not None:
        show_toast(self, 'Ghost cleared', 'success')


# ------------------------------------------------------- alarm editor
# The Settings Alarms section edits the AlarmDefsJson table
# through these functions: a read only table dataset plus a
# per alarm editor on view custom props (the same custom prop
# plus library pattern the batch editor uses).

# HUNT-787: guardAlarm joins the table dataset (the
# If Alarm guard's name snapshot); every producer of
# this dataset is alarms_table_dataset below, and the
# SettingsAlarms view columns carry the same field.
ALARM_EDITOR_COLS = ['idx', 'name', 'enabled', 'guard',
                     'guardAlarm',
                     'offsetSec', 'offsetText', 'source',
                     'cond', 'value', 'valueText',
                     'message', 'action']


def format_ms(sec):
    """Seconds as m:ss for display and entry (the
    simplicity batch: times read m:ss, never raw
    seconds). Stored values stay seconds; only the
    text changes. A negative offset keeps its sign
    (-1:30), a fractional second keeps its fraction
    (8:30.5), and junk reads 0:00, the table display
    rule."""
    if isinstance(sec, bool) or not _finite(sec):
        return '0:00'
    v = float(sec)
    sign = '-' if v < 0 else ''
    v = abs(v)
    minutes = int(v // 60)
    rest = v - minutes * 60
    if rest == int(rest):
        return '%s%d:%02d' % (sign, minutes, int(rest))
    text = ('%05.2f' % rest).rstrip('0').rstrip('.')
    return '%s%d:%s' % (sign, minutes, text)


def _plain_number(text):
    """A strict plain number from typed text, or
    None: digits with one optional decimal point and
    an optional sign. Exponents, inf and nan
    spellings refuse, the parse_mmss garbage rule."""
    if isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        return float(text) if _finite(text) else None
    s = _text(text).strip()
    if s[:1] in ('-', '+'):
        s = s[1:]
    if not s or s.count('.') > 1:
        return None
    digits = s.replace('.', '')
    if not digits or not all(
            ch in '0123456789' for ch in digits):
        return None
    try:
        return float(_text(text).strip())
    except Exception:
        return None


def parse_ms(text, allow_negative=False):
    """Typed m:ss (or plain seconds) as seconds, or
    None on garbage. The seconds part must be under
    60, so 1:90 refuses instead of reading 2:30.
    A sign only stands when allow_negative (alarm
    offsets and Time values); target times are
    after Charge and refuse one."""
    if isinstance(text, (int, float)) \
            and not isinstance(text, bool):
        v = float(text) if _finite(text) else None
        if v is None or (v < 0 and not allow_negative):
            return None
        return v
    s = _text(text).strip()
    sign = 1.0
    if s[:1] in ('-', '+'):
        if s[0] == '-' and not allow_negative:
            return None
        sign = -1.0 if s[0] == '-' else 1.0
        s = s[1:].strip()
    if ':' in s:
        parts = s.split(':')
        if len(parts) != 2 \
                or not parts[0] \
                or not all(ch in '0123456789'
                           for ch in parts[0]):
            return None
        rest = _plain_number(parts[1])
        if rest is None or rest < 0 or rest >= 60:
            return None
        return sign * (int(parts[0]) * 60 + rest)
    v = _plain_number(s)
    return None if v is None else sign * v


def _value_text(value, source):
    """An alarm value as typed text: m:ss for a
    Time alarm, a plain number otherwise, blank
    when the stored value does not read."""
    if value is None:
        return ''
    if source == 'Time':
        return format_ms(value)
    if float(value) == int(float(value)):
        return str(int(float(value)))
    return ('%f' % float(value)).rstrip('0').rstrip('.')
ALARM_GUARDS = ['None', 'Charge', 'TP', 'Dry End', 'FC Start',
                'FC End', 'SC Start', 'SC End', 'Drop']
ALARM_SOURCES = ['BT', 'RoR', 'Time']
ALARM_ACTIONS = ['Banner', 'Message']
# HUNT-746/747 (round 95): the backup validator's
# aggregate caps, named once so every door that can
# grow the table or the sets (editor add and save,
# set save, ghost generation) refuses BEFORE the
# data becomes backup-unrepresentable, instead of
# backup_settings silently omitting the whole
# member. The validators below read the same
# constants, so door and backup can never drift.
ALARM_MAX = 100
ALARM_DEFS_TEXT_MAX = 32768
ALARM_SETS_TEXT_MAX = 262144


def _alarm_encoded_len(value):
    try:
        return len(system.util.jsonEncode(value))
    except:
        return ALARM_SETS_TEXT_MAX + 1


def _alarm_table_aggregate_refusal(defs):
    """Why a candidate table breaks the aggregate
    backup caps (HUNT-746/747), or None. Count and
    encoded size only: the editor is the fix-it
    surface for a junk row, so a pre-existing junk
    definition must not trap one-by-one repairs;
    the doors that are not fix-it surfaces use
    _alarm_table_backup_refusal whole."""
    if len(defs) > ALARM_MAX:
        return ('%d alarms is over the %d limit a '
                'backup carries; delete alarms first'
                % (len(defs), ALARM_MAX))
    size = _alarm_encoded_len(defs)
    if size > ALARM_DEFS_TEXT_MAX:
        return ('%d chars is over the %d char limit '
                'a backup carries; shorten alarm '
                'names or messages'
                % (size, ALARM_DEFS_TEXT_MAX))
    return None


def _alarm_table_backup_refusal(defs):
    """Why a candidate table would not ride in a
    backup whole (HUNT-746/747), or None: the
    aggregate caps first (so the note names the
    real cause, not a junk definition), then the
    backup validator itself."""
    refusal = _alarm_table_aggregate_refusal(defs)
    if refusal:
        return refusal
    try:
        _validate_alarm_defs_text(
            system.util.jsonEncode(defs))
    except:
        return ('the table holds a definition a '
                'backup would refuse')
    return None


def _alarm_count_text(n):
    # HUNT-751: singular form, no '(1 alarms)'.
    return '%d alarm%s' % (n, '' if n == 1 else 's')


def alarms_table_dataset():
    rows = []
    defs = alarm_definitions()
    _keys = [_alarm_key(d) for d in defs]
    _refs = [_alarm_key_ref(k) for k in _keys]
    _index = _alarm_match_index(defs, _keys, _refs)
    for i, a in enumerate(defs):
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
        # HUNT-787: the If Alarm column shows the
        # guard name snapshot, so a dependent reads as
        # waiting on that alarm in the table itself; a
        # junk pair shows its surviving snapshot (or a
        # marker) instead of reading as unguarded.
        _gkey, _gname = _alarm_guard_alarm(a)
        # HUNT-807: the If Alarm column prints the
        # resolved target's current name, not the
        # stale snapshot. HUNT-804 (round 100): the
        # # column is 1-based, matching the editor
        # index and If Alarm dropdown labels (Alarm
        # 1 is row # 1); the 0-based # beside
        # 1-based picker labels silently wired the
        # wrong guard.
        _gname = _alarm_guard_resolved_name(
            a, defs, _keys, _refs, _index)
        # HUNT-816: a negative guard reads not
        # plus the name in the If Alarm column, so
        # the table cannot be misread as waiting
        # on that alarm. HUNT-833: junk polarity
        # keeps that naming, and HUNT-827 relative
        # reads rel plus the name (not rel for
        # both), so the mode is visible in the
        # table itself.
        if _gkey:
            _prefix = ''
            if _alarm_guard_neg_shown(a):
                _prefix += 'not '
            if _alarm_guard_rel_shown(a):
                _prefix += 'rel '
            if _prefix:
                _gname = _prefix + (_gname or '(guard)')
        _source = _text(a.get('source')) or 'BT'
        rows.append([i + 1, _text(a.get('name')),
                     _alarm_enabled(a),
                     _text(a.get('guard')) or 'None',
                     (_gname or '(guard)') if _gkey else '',
                     offset, format_ms(offset),
                     _source,
                     _text(a.get('cond')) or '>=',
                     value, _value_text(value, _source),
                     _text(a.get('message')),
                     _text(a.get('action')) or 'Banner'])
    return system.dataset.toDataSet(ALARM_EDITOR_COLS, rows)


def alarms_startup(self):
    # List first: the editor opens only on a row
    # pick or Add alarm, and Confirm Clear only
    # after Clear All arms it.
    self.view.custom.alarmEditorOpen = False
    self.view.custom.alarmEditorTitle = ''
    self.view.custom.alarmClearArmed = 0
    self.view.custom.alarmClearKey = ''
    self.view.custom.alarmsDs = alarms_table_dataset()
    self.view.custom.alarmCount = len(alarm_definitions())
    # HUNT-731: the set list line reads on open.
    self.view.custom.alarmSetsLabel = alarm_sets_label()
    # HUNT-787: the If Alarm status line reads on open.
    self.view.custom.alarmGuardLabel = \
        alarm_guard_status_text()
    if alarm_definitions():
        alarm_editor_load(self, 0)
    else:
        # HUNT-751 (round 95): startup over an empty
        # table clears the editor staging; the stale
        # previous alarm stood there and Add as New
        # resurrected it.
        _alarm_editor_clear(self)


ALARM_EDITOR = '[default]Roastery/AlarmEditor'
ALARM_EDITOR_FIELDS = ('Idx', 'Name', 'Message', 'Enabled',
                       'Guard', 'OffsetSec', 'Source', 'Cond',
                       'Value', 'Action',
                       # HUNT-787: If Alarm staging. The
                       # dropdown stages a table position
                       # only while editing (GuardAlarmIdx:
                       # -1 none, -2 keep the staged
                       # unresolved pair, else the picked
                       # alarm); save resolves it to the
                       # target key plus name snapshot, so
                       # the stored definition never carries
                       # an index. Key and Name stage the
                       # loaded pair for the -2 keep path.
                       'GuardAlarmIdx', 'GuardAlarmKey',
                       'GuardAlarmName',
                       # HUNT-816: guard polarity
                       # staging, the If Not checkbox.
                       'GuardAlarmNeg',
                       # HUNT-827: relative mode
                       # staging, the Relative checkbox.
                       'GuardAlarmRel',
                       # m:ss entry staging: the typed
                       # offset and value text. Save
                       # parses them back to the stored
                       # seconds and number, so the
                       # definition shape never changes.
                       'OffsetText', 'ValueText')


def _ed_paths():
    return [ALARM_EDITOR + '/' + f for f in ALARM_EDITOR_FIELDS]


def _alarm_editor_clear(self=None):
    """Blank editor staging (HUNT-751): empty-set
    load, startup over an empty table and deleting
    the last alarm all leave no alarm selected, so
    the staging must not keep showing the previous
    one for Add as New to resurrect."""
    system.tag.writeBlocking(
        _ed_paths(),
        [0, '', '', True, 'None', 0, 'BT', '>=', 0.0,
         'Banner', -1, '', '', False, False,
         '0:00', '0'])
    if self is not None:
        self.view.custom.alarmIdx = 0


def alarm_editor_load(self, idx):
    defs = alarm_definitions()
    idx = int(idx)
    if idx < 0 or idx >= len(defs):
        return
    a = defs[idx]
    if self is not None:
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
    # HUNT-737 (round 94): junk enums map to the
    # field default on load, the offset and value
    # precedent. Verbatim junk (guard Bogus, source
    # ror) saved back unchanged, so the fix-it table
    # could not fix a never-firing definition.
    def _enum(key, default, allowed):
        v = _text(a.get(key))
        return v if v in allowed else default
    # HUNT-787: stage the If Alarm guard. A guard key
    # that still matches another row stages that row
    # for the dropdown; a self, deleted or edited
    # guard stages -2 (keep) with its snapshot, so
    # saving an unrelated edit cannot silently drop
    # the guard and let the alarm fire early. The
    # status line names why it never arms.
    guard_key, guard_name = _alarm_guard_alarm(a)
    guard_idx = -1
    if guard_key:
        guard_idx = -2
        _keys = [_alarm_key(d) for d in defs]
        _refs = [_alarm_key_ref(k) for k in _keys]
        for j in _alarm_guard_match_indices(
                guard_key, defs, _keys, _refs,
                _alarm_match_index(defs, _keys,
                                   _refs)):
            if j != idx:
                guard_idx = j
                break
    system.tag.writeBlocking(
        _ed_paths(),
        [idx, _text(a.get('name')), _text(a.get('message')),
         _alarm_enabled(a),
         _enum('guard', 'None', ALARM_GUARDS),
         offset,
         _enum('source', 'BT', ALARM_SOURCES),
         _enum('cond', '>=', ALARM_CONDS),
         value,
         _enum('action', 'Banner', ALARM_ACTIONS),
         guard_idx, guard_key, guard_name,
         # HUNT-833: junk polarity or relative
         # stages as the tick it tried to be, so
         # an unrelated save keeps the sentinel
         # with its mode instead of storing it
         # plain and falsely naming the guard
         # missing.
         _alarm_guard_neg_shown(a),
         _alarm_guard_rel_shown(a),
         format_ms(offset),
         _value_text(value,
                     _enum('source', 'BT',
                           ALARM_SOURCES))])


ALARM_SOURCE_WORDS = {'BT': 'bean temp',
                      'RoR': 'rate of rise',
                      'Time': 'roast time'}
ALARM_COND_WORDS = {'>=': 'reaches', '<=': 'drops to',
                    '==': 'is exactly', '!=': 'is not'}
ALARM_GUARD_WORDS = {
    'Charge': 'Charge', 'TP': 'the turning point',
    'Dry End': 'dry end', 'FC Start': 'first crack',
    'FC End': 'the end of first crack',
    'SC Start': 'second crack',
    'SC End': 'the end of second crack', 'Drop': 'Drop'}


def _alarm_row_dicts(ds):
    """The alarms table dataset as a list of dicts, empty
    when there is none yet."""
    try:
        return [dict((c, ds.getValueAt(i, c))
                     for c in ALARM_EDITOR_COLS)
                for i in range(ds.getRowCount())]
    except AttributeError:
        return []


def alarm_rows(ds):
    """Settings Alarms list: one row per alarm with its
    condition as a sentence."""
    out = []
    for r in _alarm_row_dicts(ds):
        unit = {'BT': ' F', 'RoR': ' F/min'}.get(
            r['source'], '')
        text = 'When %s %s %s%s' % (
            ALARM_SOURCE_WORDS.get(r['source'],
                                   r['source']),
            ALARM_COND_WORDS.get(r['cond'], r['cond']),
            r['valueText'], unit)
        late = r['offsetSec'] not in (None, 0)
        if r['guard'] in ALARM_GUARD_WORDS:
            text += ', %s%s' % (
                ('from %s after ' % r['offsetText'])
                if late else 'after ',
                ALARM_GUARD_WORDS[r['guard']])
        elif late:
            text += ', from %s' % r['offsetText']
        if r['guardAlarm']:
            text += ', if alarm: %s' % r['guardAlarm']
        out.append({'idx': r['idx'] - 1,
                    'title': '%d. %s' % (
                        r['idx'],
                        r['name'] or r['message']
                        or 'Alarm'),
                    'sentence': text + '.',
                    'on': bool(r['enabled'])})
    return out


def alarm_pick_options(ds):
    """Choices for an alarm that waits on another alarm.
    Keep (-2) holds a pick whose alarm is gone."""
    return ([{'value': -1, 'label': 'Does not matter'},
             {'value': -2,
              'label': 'Keep the missing alarm'}]
            + [{'value': r['idx'] - 1,
                'label': '%d. %s' % (r['idx'],
                                     r['name'] or 'Alarm')}
               for r in _alarm_row_dicts(ds)])


def alarm_row_action(self, payload):
    """Edit, Copy or the on switch of one alarm row."""
    idx = int(payload['idx'])
    act = payload['act']
    defs = alarm_definitions()
    if not 0 <= idx < len(defs):
        return
    if act == 'edit':
        self.view.custom.alarmNote = ''
        alarm_editor_load(self, idx)
        _alarm_editor_show(
            self, 'Edit alarm %d' % (idx + 1))
    elif act == 'copy':
        self.view.custom.alarmNote = ''
        alarm_editor_load(self, idx)
        system.tag.writeBlocking(
            [ALARM_EDITOR + '/Idx',
             ALARM_EDITOR + '/Name'],
            [len(defs), (_text(defs[idx].get('name'))
                         + ' copy').strip()])
        self.view.custom.alarmIdx = len(defs)
        _alarm_editor_show(self, 'New alarm')
    elif act in ('on', 'off'):
        defs[idx]['enabled'] = act == 'on'
        junk = _save_alarm_defs(self, defs)
        self.view.custom.alarmNote = (
            'Alarm %d is %s.' % (idx + 1, act)
            + _alarm_guard_note_suffix(defs)
            + _alarm_junk_dropped_note(junk))


def _alarm_editor_show(self, title):
    """Open the editor. More conditions starts open only
    when this alarm already uses one of them."""
    vals = system.tag.readBlocking(
        [ALARM_EDITOR + '/' + n for n in (
            'Guard', 'OffsetSec', 'GuardAlarmIdx',
            'Action')])
    self.view.custom.alarmMoreOpen = (
        vals[0].value not in (None, 'None')
        or vals[1].value not in (None, 0)
        or vals[2].value not in (None, -1)
        or vals[3].value == 'Message')
    self.view.custom.alarmEditorTitle = title
    self.view.custom.alarmEditorOpen = True


def alarm_editor_load_idx(self):
    """Load whichever alarm the staged index shows
    (its value lives in the AlarmEditor/Idx tag)
    and open the editor on it."""
    idx = system.tag.readBlocking(
        [ALARM_EDITOR + '/Idx'])[0].value
    idx = int(idx or 0)
    if 0 <= idx < len(alarm_definitions()):
        alarm_editor_load(self, idx)
        _alarm_editor_show(
            self, 'Edit alarm %d' % (idx + 1))


def alarm_editor_new(self):
    """Add alarm: open the editor blank. The staged
    index sits one past the last alarm, so Save adds
    it and a blank editor can never overwrite
    alarm 1."""
    _alarm_editor_clear(self)
    system.tag.writeBlocking(
        [ALARM_EDITOR + '/Idx'],
        [len(alarm_definitions())])
    self.view.custom.alarmIdx = len(alarm_definitions())
    self.view.custom.alarmNote = ''
    _alarm_editor_show(self, 'New alarm')


def alarm_editor_close(self):
    """Close the editor back to the list. Staged
    edits stay staged; picking a row reloads."""
    self.view.custom.alarmEditorOpen = False


def alarm_clear_cancel(self):
    """Cancel a standing Clear All arm: Confirm
    Clear hides again and every alarm is kept."""
    self.view.custom.alarmClearArmed = 0
    self.view.custom.alarmClearKey = ''
    self.view.custom.alarmNote = (
        'Clear cancelled; alarms kept.')


def alarm_source_change(self, current, previous):
    """The Value text means m:ss for a Time alarm
    and a plain number otherwise, so switching
    Source rewrites the staged text to the same
    value in the new reading (430 BT becomes 7:10
    Time). Unreadable text stands for Save to
    refuse by name."""
    if current == previous \
            or current not in ALARM_SOURCES \
            or previous not in ALARM_SOURCES:
        return
    text = system.tag.readBlocking(
        [ALARM_EDITOR + '/ValueText'])[0].value
    if previous == 'Time':
        sec = parse_ms(text, True)
        if sec is not None:
            system.tag.writeBlocking(
                [ALARM_EDITOR + '/ValueText'],
                [_value_text(sec, 'BT')])
    elif current == 'Time':
        num = _plain_number(text)
        if num is not None:
            system.tag.writeBlocking(
                [ALARM_EDITOR + '/ValueText'],
                [format_ms(num)])


def _alarm_editor_idx(self):
    idx = system.tag.readBlocking(
        [ALARM_EDITOR + '/Idx'])[0].value
    return int(idx or 0)


def _alarm_from_editor(self, defs, self_idx):
    # HUNT-787: defs and self_idx resolve the staged
    # If Alarm pick. Returns (entry, refusal): a pick
    # of the alarm being saved, or of a row that no
    # longer exists, refuses out loud instead of
    # storing a self guard or silently dropping to
    # unguarded. Add as New passes self_idx past the
    # end, so any existing alarm can be its guard.
    # The editor fields are bound to the AlarmEditor staging
    # tags: view.custom property bindings push library values
    # into components but never write user edits back in this
    # build (proven in the Tier 1 verify round), while tag
    # bindings are the app's proven bidirectional path.
    vals = system.tag.readBlocking(_ed_paths())
    d = dict((f, v.value) for f, v in
             zip(ALARM_EDITOR_FIELDS, vals))
    # HUNT-734 (round 94): the editor enforces the
    # backup validator's bounds at its own door. A
    # whitespace name, an overlong text, an offset
    # or value out of band used to save fine and
    # then silently drop the WHOLE alarm table (and
    # every alarm set) from backups. Name strips
    # and falls back, texts cap, numbers clamp.
    # HUNT-747: NULs strip like the backup text
    # rule; a pasted NUL saved fine and then
    # dropped the whole table from backups.
    name = _text(d.get('Name')).replace(
        u'\x00', '').strip()[:200]
    # The offset and value are typed as text: the
    # offset always m:ss, the value m:ss for a Time
    # alarm and a plain number otherwise. Garbage
    # refuses by name instead of saving 0 over the
    # alarm the user meant to keep. A staging pair
    # with no text at all (a door that staged only
    # the numeric tags) falls back to those numbers.
    _source = _text(d.get('Source'))
    if _source not in ALARM_SOURCES:
        _source = 'BT'
    if _text(d.get('OffsetText')).strip():
        _off = parse_ms(d.get('OffsetText'), True)
        if _off is None:
            return None, ('Offset must be m:ss, '
                          'like 1:30 or -0:30.')
        offset = int(_off)
    else:
        try:
            offset = int(float(d.get('OffsetSec') or 0))
        except Exception:
            offset = 0
    if _text(d.get('ValueText')).strip():
        if _source == 'Time':
            value = parse_ms(d.get('ValueText'), True)
            if value is None:
                return None, ('Value must be m:ss, '
                              'like 7:00, for a '
                              'Time alarm.')
        else:
            value = _plain_number(d.get('ValueText'))
            if value is None:
                return None, 'Value must be a number.'
    else:
        try:
            value = float(d.get('Value') or 0)
        except Exception:
            value = 0.0
    if not _finite(value):
        value = 0.0
    # HUNT-747: the enum staging reads through the
    # load door's defaults; a junk staged enum
    # saved verbatim and dropped the whole table
    # from backups (the HUNT-737 shape at the save
    # door instead of the load door).
    def _enum(key, default, allowed):
        v = _text(d.get(key))
        return v if v in allowed else default
    # HUNT-787: resolve the If Alarm staging to the
    # stored pair. -1 is none, -2 keeps the staged
    # unresolved pair sanitized through the read door,
    # a row pick stores that alarm's identity key and
    # name snapshot at save time. Junk staging reads
    # as none only when it carries no pair at all.
    try:
        guard_idx = int(float(d.get('GuardAlarmIdx')))
    except Exception:
        guard_idx = -1
    # HUNT-816: polarity staging. Only an explicit
    # True tick counts; ticking If Not with no
    # guard picked refuses out loud instead of
    # saving silently unguarded or positive.
    # HUNT-827: Relative takes the same refusal.
    guard_neg = isinstance(
        d.get('GuardAlarmNeg'), bool) \
        and bool(d.get('GuardAlarmNeg'))
    guard_rel = isinstance(
        d.get('GuardAlarmRel'), bool) \
        and bool(d.get('GuardAlarmRel'))
    # HUNT-832: a junk guard index below the -2
    # keep mark saved silently unguarded (with If
    # Not ticked, a success note over a dropped
    # gate). Refuse out loud, the no-guard-picked
    # rule for every unreadable pick.
    if guard_idx < -2:
        return None, ('That If Alarm guard pick is '
                      'unreadable; pick a guard alarm '
                      'or choose No alarm guard.')
    if guard_neg and guard_idx == -1:
        return None, ('Pick the other alarm first, or '
                      'turn off Only if it has not '
                      'gone off.')
    if guard_rel and guard_idx == -1:
        return None, ('Pick the other alarm first, or '
                      'turn off Count from that '
                      'alarm.')
    guard_pair = ('', '')
    if guard_idx == -2:
        # HUNT-832: keep with no staged pair at
        # all refuses before sanitizing; with If
        # Not or Relative ticked the sanitizer
        # manufactured the junk sentinel and
        # bypassed the HUNT-809 refusal.
        if not _text(d.get('GuardAlarmKey')).strip() \
                and not _text(
                    d.get('GuardAlarmName')).strip():
            return None, ('There is no unresolved '
                          'If Alarm guard to keep; '
                          'pick a guard alarm or '
                          'choose No alarm guard.')
        guard_pair = _alarm_guard_alarm({
            'guardAlarmKey': d.get('GuardAlarmKey'),
            'guardAlarmName': d.get('GuardAlarmName'),
            'guardAlarmNeg': guard_neg,
            'guardAlarmRel': guard_rel})
        # HUNT-809 (round 100): Keep unresolved
        # guard with no staged pair (a fresh alarm,
        # or after loading an unguarded one) saved
        # silently unguarded. Refuse out loud; the
        # option is always in the dropdown.
        if not guard_pair[0]:
            return None, ('There is no unresolved '
                          'If Alarm guard to keep; '
                          'pick a guard alarm or '
                          'choose No alarm guard.')
    elif guard_idx >= 0:
        if guard_idx == self_idx:
            return None, ('An alarm cannot wait on '
                          'itself; pick a different '
                          'If Alarm guard.')
        if guard_idx >= len(defs):
            return None, ('That If Alarm guard alarm '
                          'no longer exists; pick '
                          'again or choose No alarm '
                          'guard.')
        target = defs[guard_idx]
        # HUNT-802: a new pick stores the fixed
        # size digest reference. HUNT-807: a pick
        # resolving to the guard this alarm already
        # carries keeps the stored pair verbatim,
        # so an unrelated save neither rewrites the
        # snapshot to an identical copy's name nor
        # changes the dependent identity (and its
        # latch) under a legacy full key.
        _existing = defs[self_idx] \
            if 0 <= self_idx < len(defs) else {}
        _existing_pair = _alarm_guard_alarm(_existing)
        if _existing_pair[0] and _alarm_guard_matches(
                _existing_pair[0], _alarm_key(target)):
            guard_pair = _existing_pair
        else:
            guard_pair = (
                _alarm_guard_ref(target),
                _text(target.get('name')).replace(
                    u'\x00', '').strip()[:200]
                or 'Alarm')
    entry = {'name': name or _text(
                d.get('Message')).replace(
                u'\x00', '').strip()[:200] or 'Alarm',
            'enabled': bool(d.get('Enabled')),
            'guard': _enum('Guard', 'None', ALARM_GUARDS),
            'offsetSec': max(-86400,
                             min(86400, offset)),
            'source': _enum('Source', 'BT', ALARM_SOURCES),
            'cond': _enum('Cond', '>=', ALARM_CONDS),
            'value': max(-100000.0,
                         min(100000.0, value)),
            'message': _text(d.get('Message')).replace(
                u'\x00', '')[:500],
            'action': _enum('Action', 'Banner',
                            ALARM_ACTIONS)}
    if guard_pair[0]:
        # An identical-condition target carries this
        # entry's own base identity, which the guard
        # read cannot tell apart from waiting on
        # itself; refuse at the door instead of
        # storing a guard that reads self forever.
        # HUNT-809 (round 100): a stored self or
        # identical guard kept unchanged, with the
        # condition fields unchanged, saves: the
        # refusal blocked an unrelated message edit
        # until the guard itself was fixed, while a
        # merely missing guard kept fine. The status
        # line still names it never-arming. Editing
        # a condition field into identical still
        # refuses, and a fresh self pick still
        # refuses above.
        _existing = defs[self_idx] \
            if 0 <= self_idx < len(defs) else {}
        _existing_pair = _alarm_guard_alarm(_existing)
        _existing_base = dict(_existing)
        _existing_base.pop('guardAlarmKey', None)
        _existing_base.pop('guardAlarmName', None)
        _existing_base.pop('guardAlarmNeg', None)
        _existing_base.pop('guardAlarmRel', None)
        _unchanged = bool(
            _existing_pair[0]
            and _existing_pair[0] == guard_pair[0]
            and _alarm_guard_neg(_existing)
            == guard_neg
            and _alarm_guard_rel(_existing)
            == guard_rel
            and _existing
            and _alarm_key(_existing_base)
            == _alarm_key(entry))
        if not _unchanged and _alarm_guard_matches(
                guard_pair[0], _alarm_key(entry)):
            return None, ('That If Alarm guard is '
                          'this alarm itself or an '
                          'identical alarm; change a '
                          'condition field or pick a '
                          'different guard.')
        entry['guardAlarmKey'] = guard_pair[0]
        entry['guardAlarmName'] = guard_pair[1]
        # HUNT-816: only the negative polarity is
        # stored; absent reads positive, so every
        # pre-round-101 definition keeps its exact
        # identity. HUNT-827: relative stores the
        # same way; absent reads absolute.
        if guard_neg:
            entry['guardAlarmNeg'] = True
        if guard_rel:
            entry['guardAlarmRel'] = True
    return entry, None


def _alarm_junk_dropped_note(junk):
    """The dropped unreadable entries by
    count (HUNT-992), or '': every table
    write rebuilds the tag from the readable
    definitions alone, so unreadable entries
    a hand edit left in AlarmDefsJson used
    to vanish silent under All On, All Off
    and every other save."""
    if not junk:
        return ''
    return (' %d unreadable alarm row%s '
            'dropped.'
            % (junk, ' was' if junk == 1
               else 's were'))


def _write_alarm_defs(defs):
    # HUNT-800: the tag write alone, for doors whose
    # view is not SettingsAlarms (BatchDetail Load
    # Alarms has no alarmsDs custom prop to refresh).
    # HUNT-992: returns the unreadable entry
    # count the write drops, read from the
    # standing table before it is replaced, so
    # every caller can name the loss.
    junk = _alarm_table_identity()[2]
    system.tag.writeBlocking([path('AlarmDefsJson')],
                             [system.util.jsonEncode(defs)])
    try:
        evaluate_alarms()
    except Exception:
        pass
    return junk


def _save_alarm_defs(self, defs):
    # HUNT-971: any alarm table write through the
    # Settings door disarms a standing Clear All
    # arm; the arm also carries the table identity
    # (alarm_clear_all), so writes from other doors
    # (Load Set, file load, All Off elsewhere)
    # refuse at confirm instead of clearing a
    # table the user did not see.
    try:
        self.view.custom.alarmClearArmed = 0
        self.view.custom.alarmClearKey = ''
    except:
        pass
    junk = _write_alarm_defs(defs)
    self.view.custom.alarmsDs = alarms_table_dataset()
    self.view.custom.alarmCount = len(defs)
    # HUNT-787: every table write (save, add, delete,
    # set load, ghost generation) refreshes the If
    # Alarm status line, so orphaning a dependent by
    # deleting or editing its guard is named at once.
    try:
        self.view.custom.alarmGuardLabel = \
            alarm_guard_status_text(defs)
    except Exception:
        pass
    return junk


def _alarm_editor_moved(self):
    """True, with a note, when another screen has opened a
    different alarm since this one did. The editor fields are
    shared, so saving or deleting now would hit that alarm."""
    if _alarm_editor_idx(self) == self.view.custom.alarmIdx:
        return False
    note = ('Another screen opened a different alarm. '
            'Tap Cancel, then open yours again.')
    self.view.custom.alarmNote = note
    show_toast(self, note, 'warning')
    return True


def alarm_editor_save(self):
    if _alarm_editor_moved(self):
        return
    if self.view.custom.alarmEditorTitle == 'New alarm':
        alarm_editor_add(self)
        return
    defs = alarm_definitions()
    idx = _alarm_editor_idx(self)
    # HUNT-736 (round 94): Save refuses out of
    # range instead of appending. Delete the last
    # alarm and tap Save and the deleted alarm
    # resurrected from staging; Add as New is the
    # append path its label promises.
    if not 0 <= idx < len(defs):
        self.view.custom.alarmNote = (
            'Select an alarm to save first.')
        return
    entry, refusal = _alarm_from_editor(self, defs, idx)
    if refusal:
        self.view.custom.alarmNote = refusal
        show_toast(self, refusal, 'warning')
        return
    defs[idx] = entry
    # HUNT-747: growing one row can cross the
    # aggregate text cap; refuse before writing.
    refusal = _alarm_table_aggregate_refusal(defs)
    if refusal:
        note = 'Not saved: %s.' % refusal
        self.view.custom.alarmNote = note
        show_toast(self, note, 'warning')
        return
    _junk = _save_alarm_defs(self, defs)
    alarm_editor_load(self, idx)
    self.view.custom.alarmEditorOpen = False
    _survival = ''
    if not entry['enabled']:
        _survival = _alarm_identical_survival_note(
            [d for j, d in enumerate(defs) if j != idx],
            _alarm_key(entry))
    self.view.custom.alarmNote = (
        'Saved alarm %d: %s' % (idx + 1, entry['name'])
        + _survival
        + _alarm_guard_note_suffix(defs)
        + _alarm_junk_dropped_note(_junk))
    show_toast(self, 'Alarm saved: %s' % entry['name'], 'success')


def alarm_editor_add(self):
    defs = alarm_definitions()
    # HUNT-734: the validator's 100 definition cap
    # at the editor door, refused out loud.
    if len(defs) >= ALARM_MAX:
        self.view.custom.alarmNote = (
            'Alarm limit reached (%d); '
            'delete one first.' % ALARM_MAX)
        return
    entry, refusal = _alarm_from_editor(
        self, defs, len(defs))
    if refusal:
        self.view.custom.alarmNote = refusal
        show_toast(self, refusal, 'warning')
        return
    defs.append(entry)
    # HUNT-747: max-size rows cross the aggregate
    # text cap near 39 alarms, long before the
    # count cap; refuse before the table becomes
    # backup-unrepresentable.
    refusal = _alarm_table_aggregate_refusal(defs)
    if refusal:
        note = 'Not added: %s.' % refusal
        self.view.custom.alarmNote = note
        show_toast(self, note, 'warning')
        return
    _junk = _save_alarm_defs(self, defs)
    alarm_editor_load(self, len(defs) - 1)
    self.view.custom.alarmEditorOpen = False
    # HUNT-809: Add carries the orphan suffix
    # Save, Delete and ghost generation already
    # had; adding a dependent of a disabled or
    # blocked guard noted plain success.
    self.view.custom.alarmNote = (
        'Added alarm %d: %s'
        % (len(defs), entry['name'])
        + _alarm_guard_note_suffix(defs)
        + _alarm_junk_dropped_note(_junk))
    # Polish round 3 (HUNT-28): Save toasted but Add and
    # Delete only wrote the note line; the editor's feedback
    # now goes through the toast choke point on all three.
    show_toast(self, 'Alarm added: %s' % entry['name'],
               'success')


def _alarm_identical_survival_note(defs, key):
    """Note when deleting or disabling one copy
    leaves an identical alarm carrying the If
    Alarm dependents (HUNT-807, round 100): the
    dependent keeps arming on the surviving copy,
    which identity cannot tell apart, and the
    note says so instead of leaving the snapshot
    naming the gone copy unexplained."""
    if not any(_alarm_key(d) == key
               and _alarm_enabled(d) for d in defs):
        return ''
    for a in defs:
        guard_key = _alarm_guard_alarm(a)[0]
        if guard_key and _alarm_guard_matches(
                guard_key, key):
            return (' An identical alarm still '
                    'carries its If Alarm '
                    'dependents.')
    return ''


def alarm_editor_delete(self):
    if _alarm_editor_moved(self):
        return
    defs = alarm_definitions()
    idx = _alarm_editor_idx(self)
    if 0 <= idx < len(defs):
        gone = defs.pop(idx)
        _junk = _save_alarm_defs(self, defs)
        self.view.custom.alarmNote = (
            'Deleted alarm: %s' % (gone.get('name') or '')
            + _alarm_identical_survival_note(
                defs, _alarm_key(gone))
            + _alarm_guard_note_suffix(defs)
            + _alarm_junk_dropped_note(_junk))
        show_toast(self, 'Alarm deleted: %s'
                   % (gone.get('name') or ''), 'success')
        self.view.custom.alarmEditorOpen = False
        if defs:
            alarm_editor_load(self, min(idx, len(defs) - 1))
        else:
            # HUNT-751: deleting the last alarm
            # clears staging, the empty-set rule.
            _alarm_editor_clear(self)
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


def alarm_all_enabled(self, enabled):
    """HUNT-922 (round 108): Artisan All On and
    All Off (alarms.py alarmsAllOn/Off). Every
    definition's enabled flag flips together;
    every other field rides verbatim, guard
    pairs included, because _alarm_key reads
    condition fields only, so dependents keep
    naming the same guard alarm. Only a real
    True enables, the guard tick rule. An empty
    table and a table already in the asked
    state refuse out loud with no tag write.
    Only the editor's staged Enabled tick
    refreshes after a flip, so it cannot
    resurrect the old state on the next Save
    and unsaved editor edits stand (HUNT-944:
    the full editor reload discarded them)."""
    enabled = enabled is True
    defs = alarm_definitions()
    if not defs:
        # HUNT-992: a junk-only table is not an
        # empty one, and All On or Off must
        # not delete the unreadable entries
        # it cannot flip.
        _junk = _alarm_table_identity()[2]
        if _junk:
            self.view.custom.alarmNote = (
                'No readable alarms; %d '
                'unreadable alarm row%s left '
                'unchanged.'
                % (_junk,
                   ' was' if _junk == 1
                   else 's were'))
        else:
            self.view.custom.alarmNote = (
                'No alarms yet.')
        return
    changed = 0
    for a in defs:
        if isinstance(a, dict) \
                and _alarm_enabled(a) != enabled:
            a['enabled'] = enabled
            changed += 1
    word = 'on' if enabled else 'off'
    if not changed:
        _junk = _alarm_table_identity()[2]
        self.view.custom.alarmNote = (
            'All %d alarms already %s.'
            % (len(defs), word)
            + ((' %d unreadable alarm row%s '
                'left unchanged.'
                % (_junk,
                   ' was' if _junk == 1
                   else 's were'))
               if _junk else ''))
        return
    _junk = _save_alarm_defs(self, defs)
    idx = _alarm_editor_idx(self)
    if 0 <= idx < len(defs):
        # HUNT-944: refresh only the Enabled
        # staging from the flipped definition;
        # every other staged field may carry
        # unsaved edits the flip must not eat.
        system.tag.writeBlocking(
            [ALARM_EDITOR + '/Enabled'], [enabled])
    note = ('All alarms %s: %d of %d changed.'
            % (word, changed, len(defs))
            + _alarm_guard_note_suffix(defs)
            + _alarm_junk_dropped_note(_junk))
    self.view.custom.alarmNote = note
    show_toast(self, 'All alarms %s' % word,
               'success')


def _alarm_table_identity():
    """(identity, defs, junk_count) for the standing
    alarm table (HUNT-971): identity is a digest of
    the raw AlarmDefsJson text, so any change to
    the table, same count included, reads as a
    different table; junk_count counts stored
    entries that are not definitions (or 1 for
    unreadable table text), which a clear would
    delete and the arm must name."""
    import hashlib
    raw = read_members(['AlarmDefsJson'])['AlarmDefsJson']
    text = raw if type(raw).__name__ in ('str', 'unicode') else ''
    identity = hashlib.sha1(
        text.encode('utf-8')).hexdigest()
    defs = alarm_definitions()
    junk = 0
    if text.strip() and text.strip() != '[]':
        try:
            data = system.util.jsonDecode(text)
        except:
            data = None
        if isinstance(data, list):
            junk = len([e for e in data
                        if not isinstance(e, dict)])
        else:
            junk = 1
    return identity, defs, junk


def _prune_cleared_alarm_latches(defs):
    """Clear the fired, trigger and baseline latch
    entries for the cleared identities (HUNT-976):
    Clear All used to leave them, so re-adding an
    identical alarm resurrected its fired Message
    with the condition false. Non-clear edits keep
    the HUNT-255 latch preservation; only the
    identities this clear removes are pruned, in
    every spelling (full key, digest, base forms)."""
    if not defs:
        return
    keys = [_alarm_key(d) for d in defs]
    refs = [_alarm_key_ref(k) for k in keys]
    drop = set(keys) | set(refs)
    try:
        index = _alarm_match_index(defs, keys, refs)
        drop |= set(index['bases'])
        drop |= set(index['base_refs'])
    except:
        pass
    try:
        raw = read_members(
            ['_AlarmFiredJson'])['_AlarmFiredJson']
        fired = _fired_keys(raw, defs, _alarm_key)
        keep = [k for k in fired if k not in drop]
        if len(keep) != len(fired):
            write_members([(
                '_AlarmFiredJson',
                system.util.jsonEncode(keep)
                if keep else '')])
    except:
        pass
    try:
        raw = system.tag.readBlocking(
            [ALARM_TRIGGERED_TAG])[0].value
        triggered = _fired_keys(raw, defs, _alarm_key)
        keep = [k for k in triggered if k not in drop]
        if len(keep) != len(triggered):
            system.tag.writeBlocking(
                [ALARM_TRIGGERED_TAG],
                [system.util.jsonEncode(keep)
                 if keep else ''])
    except:
        pass
    try:
        bases = _alarm_trigger_bases()
        kept = dict((k, v) for k, v in bases.items()
                    if k not in drop)
        if len(kept) != len(bases):
            system.tag.writeBlocking(
                [ALARM_TRIGGER_BASE_TAG],
                [system.util.jsonEncode(kept)
                 if kept else ''])
    except:
        pass


def alarm_clear_all(self, confirm=False):
    """HUNT-953 (round 110): clear every alarm
    definition, Artisan clearalarms
    (alarms.py:401) with the confirm shape the
    queue asked for: Artisan's Reset button
    clears at once, here the first press only
    arms and names the count, and the distinct
    Confirm Clear button clears, so a replayed
    first click can never confirm itself (the
    HUNT-27 rule). HUNT-971: the arm carries the
    table identity (a digest of the raw table
    text) beside the count, so a confirm over a
    changed table, same count included (replace,
    delete plus add, Load Set, All Off), refuses
    and re-arms on the table now standing instead
    of clearing alarms the user did not see; junk
    entries the clear would delete are named in
    the arm. Any Settings table write also
    disarms (_save_alarm_defs). HUNT-976: the
    clear prunes the cleared identities' latches,
    so a re-added identical alarm starts unfired.
    An empty table refuses out loud with no write.
    Named alarm sets and the staged ghost alarms
    are kept, named in the note; Artisan also
    clears its alarms file name and set label,
    which have no Roastery counterpart to clear.
    The editor staging clears with the table, the
    HUNT-751 rule, so Add as New cannot resurrect
    a cleared alarm."""
    identity, defs, junk = _alarm_table_identity()
    total = len(defs) + junk
    if not total:
        try:
            self.view.custom.alarmClearArmed = 0
            self.view.custom.alarmClearKey = ''
        except:
            pass
        self.view.custom.alarmNote = (
            'No alarms defined; nothing to clear.')
        return False
    armed = 0
    armed_key = ''
    try:
        armed = int(self.view.custom.alarmClearArmed
                    or 0)
        armed_key = self.view.custom.alarmClearKey \
            or ''
    except:
        armed = 0
        armed_key = ''
    if confirm is not True or armed != total \
            or armed_key != identity:
        try:
            self.view.custom.alarmClearArmed = total
            self.view.custom.alarmClearKey = identity
        except:
            pass
        note = ('Clear all %d alarms? Press Confirm '
                'clear to clear the alarms; named '
                'alarm sets are kept.' % len(defs))
        if junk and not defs:
            # HUNT-992: a junk-only clear names
            # what it clears, not 0 alarms.
            note = ('Clear %d unreadable table '
                    'entr%s; press Confirm clear '
                    'to clear the alarms; named '
                    'alarm sets are kept.'
                    % (junk,
                       '' if junk == 1 else 's'))
        elif junk:
            note = ('Clear all %d alarms and %d '
                    'unreadable alarm row%s? Press '
                    'Confirm clear to clear the '
                    'alarms; named alarm sets are '
                    'kept.'
                    % (len(defs), junk,
                       '' if junk == 1 else 's'))
        if confirm is True and armed:
            note = ('The alarm table changed since '
                    'Clear all was pressed; nothing '
                    'was cleared; ' + note)
        self.view.custom.alarmNote = note
        return False
    try:
        self.view.custom.alarmClearArmed = 0
        self.view.custom.alarmClearKey = ''
    except:
        pass
    _prune_cleared_alarm_latches(defs)
    _save_alarm_defs(self, [])
    _alarm_editor_clear(self)
    try:
        self.view.custom.alarmEditorOpen = False
    except Exception:
        pass
    # HUNT-992: the completion counts the
    # unreadable entries too; a junk-only
    # clear used to report 0 alarms cleared.
    if junk and not defs:
        self.view.custom.alarmNote = (
            '%d unreadable alarm row%s cleared; '
            'named alarm sets are kept.'
            % (junk, ' was' if junk == 1
               else 's were'))
    elif junk:
        self.view.custom.alarmNote = (
            'All %d alarms and %d unreadable '
            'alarm row%s cleared; named alarm '
            'sets are kept.'
            % (len(defs), junk,
               '' if junk == 1 else 's'))
    else:
        self.view.custom.alarmNote = (
            'All %d alarms cleared; named alarm sets '
            'are kept.' % len(defs))
    show_toast(self, 'All alarms cleared', 'success')
    return True

# HUNT-731 (round 94): alarm sets, the Artisan
# alarm set idea in Roastery shape. A set is a
# named snapshot of the whole alarm table on the
# AlarmSetsJson root tag; Save Set stores the
# current definitions under the typed name
# (replacing a same name set, case insensitive),
# Load Set replaces the live table with the set,
# Delete Set removes it. The typed name rides the
# AlarmEditor/SetName staging tag (the BlendEditor
# precedent: one name field drives save, recall
# and delete). Junk staging reads as no sets, the
# alarm_definitions rule, so a hand edited tag
# cannot break the Settings page; the backup
# validator is the strict door.
ALARM_SET_NAME_TAG = ALARM_EDITOR + '/SetName'
ALARM_SET_MAX = 50
ALARM_SET_NAME_MAX = 100


def _alarm_set_key(name):
    """An alarm set identity key (HUNT-843): the
    name trimmed, NFC folded and case folded, the
    _stock_key rule (HUNT-460). The composed and
    decomposed spellings of one accented set name
    read identically and keyed differently under
    lower() alone, so twins coexisted and load,
    save and delete picked by spelling."""
    if not isinstance(name, basestring):
        return ''
    text = name.strip()
    try:
        import unicodedata
        text = unicodedata.normalize('NFC', text)
    except Exception:
        pass
    key = text.lower()
    try:
        key = key.replace(u'\u00df', u'ss')
    except Exception:
        pass
    return key


def _alarm_set_name(raw):
    """A typed alarm set name normalized, or '' when
    it carries nothing usable (blank, overlong, or
    not text)."""
    name = _text(raw).strip()
    if not name or len(name) > ALARM_SET_NAME_MAX:
        return ''
    return name


def _alarm_set_label_name(name):
    """A set name as the one-line label and notes
    may print it (HUNT-751): commas and control
    characters (a pasted newline) read as spaces,
    so one set never garbles into what looks like
    extra sets or a broken line. The stored name
    itself is untouched; backup and restore carry
    it verbatim."""
    out = []
    for ch in _text(name):
        out.append(ch if ord(ch) >= 32
                   and ord(ch) != 127 and ch != ','
                   else ' ')
    return ' '.join(u''.join(out).split()) or 'unnamed'


def _alarm_sets_scan():
    """The stored alarm sets split into (valid,
    dropped_names) (HUNT-750, round 95). The load
    door validates like the backup door: a set
    whose definitions fail the AlarmDefsJson
    validator whole (junk fields, over the 100
    count, over the text cap) is dropped by name
    instead of loading half broken into the live
    table and poisoning both backup members. A
    duplicate name and a valid set past the
    ALARM_SET_MAX cap drop by name too; the 51st
    set used to vanish silently on the next
    rewrite. Dropped names print through
    _alarm_set_label_name."""
    try:
        raw = system.tag.readBlocking(
            [ALARM_SETS_TAG])[0].value
    except:
        return [], []
    if not raw or not isinstance(raw, basestring):
        return [], []
    try:
        data = system.util.jsonDecode(raw)
    except:
        return [], []
    if not isinstance(data, list):
        return [], []
    out = []
    dropped = []
    seen = []
    for entry in data:
        if not isinstance(entry, dict):
            dropped.append('unnamed')
            continue
        name = _alarm_set_name(entry.get('name'))
        defs = entry.get('defs')
        if not name:
            dropped.append(_alarm_set_label_name(
                entry.get('name')))
            continue
        if _alarm_set_key(name) in seen:
            dropped.append(_alarm_set_label_name(name))
            continue
        if not isinstance(defs, list):
            dropped.append(_alarm_set_label_name(name))
            continue
        try:
            _validate_alarm_defs_text(
                system.util.jsonEncode(defs))
        except:
            dropped.append(_alarm_set_label_name(name))
            continue
        if len(out) >= ALARM_SET_MAX:
            dropped.append(_alarm_set_label_name(name))
            continue
        seen.append(_alarm_set_key(name))
        out.append({'name': name, 'defs': defs})
    return out, dropped


def alarm_sets():
    """The stored alarm sets as [{'name', 'defs'}],
    invalid entries dropped whole (HUNT-750: the
    backup validator's rules, not just list-of-
    dicts shape)."""
    return _alarm_sets_scan()[0]


def _write_alarm_sets(sets):
    system.tag.writeBlocking(
        [ALARM_SETS_TAG],
        [system.util.jsonEncode(sets)])


def alarm_sets_label():
    """One line naming the stored sets for the
    Settings Alarms section. HUNT-750: dropped
    invalid or over-cap sets are named on the
    line instead of vanishing silently; HUNT-751:
    names print comma and newline safe."""
    sets, dropped = _alarm_sets_scan()
    if sets:
        text = 'Alarm sets: ' + ', '.join(
            '%s (%d)' % (_alarm_set_label_name(e['name']),
                         len(e['defs']))
            for e in sets)
    else:
        text = 'No alarm sets saved.'
    if dropped:
        text += (' Ignored invalid alarm set%s: %s.'
                 % ('' if len(dropped) == 1 else 's',
                    ', '.join(dropped)))
    return text


def _alarm_set_typed_name(self):
    raw = system.tag.readBlocking(
        [ALARM_SET_NAME_TAG])[0].value
    return _alarm_set_name(raw)


def _alarm_set_name_refusal(self, for_save=False):
    """Why the typed set name cannot be used, or
    None (HUNT-751): blank and overlong are
    different refusals (a 101-char name used to
    read 'Type a set name first.'), and Save
    refuses commas and control characters so a
    new set name can never garble the label;
    Load and Delete still accept such a name
    typed exactly, for sets a restore carried."""
    raw = system.tag.readBlocking(
        [ALARM_SET_NAME_TAG])[0].value
    name = _text(raw).strip()
    if not name:
        return 'Type a set name first.'
    if len(name) > ALARM_SET_NAME_MAX:
        return ('Set name too long (%d chars, limit '
                '%d); shorten it.'
                % (len(name), ALARM_SET_NAME_MAX))
    if for_save and any(ord(ch) < 32 or ord(ch) == 127
                        or ch == ',' for ch in name):
        return ('Set names cannot contain commas or '
                'line breaks.')
    return None


def _alarm_set_note(self, text):
    self.view.custom.alarmSetNote = text
    self.view.custom.alarmSetsLabel = alarm_sets_label()


def alarm_set_save(self):
    refusal = _alarm_set_name_refusal(self, for_save=True)
    if refusal:
        _alarm_set_note(self, refusal)
        return
    name = _alarm_set_typed_name(self)
    # HUNT-738: a set never stores definitions the
    # backup validator would refuse; one junk row
    # would drop every set from backups (HUNT-734).
    # HUNT-746/747: the note names the real cause
    # (count, aggregate size, or a junk row).
    defs = alarm_definitions()
    refusal = _alarm_table_backup_refusal(defs)
    if refusal:
        note = 'Fix the alarm table first: %s.' % refusal
        _alarm_set_note(self, note)
        show_toast(self, note, 'warning')
        return
    sets, dropped = _alarm_sets_scan()
    entry = {'name': name, 'defs': defs}
    for i, e in enumerate(sets):
        if _alarm_set_key(e['name']) == _alarm_set_key(name):
            sets[i] = entry
            break
    else:
        if len(sets) >= ALARM_SET_MAX:
            _alarm_set_note(
                self, 'Alarm set limit reached (%d); '
                'delete a set first.' % ALARM_SET_MAX)
            return
        sets.append(entry)
    # HUNT-747: the sets aggregate cap at the save
    # door. Thirty ordinary sets crossed 262144
    # chars while every save noted success, and
    # backups then omitted every set silently.
    size = _alarm_encoded_len(sets)
    if size > ALARM_SETS_TEXT_MAX:
        note = ('Not saved: the alarm sets would be '
                'too large for a backup (%d chars, '
                'limit %d); delete a set or shorten '
                'alarm names or messages first.'
                % (size, ALARM_SETS_TEXT_MAX))
        _alarm_set_note(self, note)
        show_toast(self, note, 'warning')
        return
    _write_alarm_sets(sets)
    note = ('Saved alarm set %s (%s).'
            % (_alarm_set_label_name(name),
               _alarm_count_text(len(entry['defs']))))
    if dropped:
        # HUNT-750: the rewrite drops invalid
        # staged sets; say so by name.
        note += (' Dropped invalid alarm set%s: %s.'
                 % ('' if len(dropped) == 1 else 's',
                    ', '.join(dropped)))
    _alarm_set_note(self, note)
    show_toast(self, 'Alarm set saved: %s'
               % _alarm_set_label_name(name), 'success')


def alarm_set_load(self):
    refusal = _alarm_set_name_refusal(self)
    if refusal:
        _alarm_set_note(self, refusal)
        return
    name = _alarm_set_typed_name(self)
    sets, dropped = _alarm_sets_scan()
    for e in sets:
        if _alarm_set_key(e['name']) == _alarm_set_key(name):
            # HUNT-750: e passed the backup
            # validator in the scan, so the loaded
            # table is always backup-valid.
            # HUNT-822: stale latch entries the
            # loaded table cannot stand behind
            # clear before the write evaluates.
            _pruned = _prune_stale_trigger_latch(
                list(e['defs']))
            _junk = _save_alarm_defs(
                self, list(e['defs']))
            if e['defs']:
                alarm_editor_load(self, 0)
            else:
                # HUNT-751: an empty set clears the
                # editor staging with the table.
                _alarm_editor_clear(self)
            # HUNT-809: set load carries the orphan
            # suffix; loading a set with an orphan
            # dependent noted plain success.
            _alarm_set_note(
                self, 'Loaded alarm set %s (%s).'
                % (_alarm_set_label_name(e['name']),
                   _alarm_count_text(len(e['defs'])))
                + ((' Cleared old triggers for %d '
                    'loaded alarm%s that cannot '
                    'run with these alarms.' % (_pruned,
                                '' if _pruned == 1
                                else 's'))
                   if _pruned else '')
                + _alarm_guard_note_suffix(
                    list(e['defs']))
                + _alarm_junk_dropped_note(_junk))
            show_toast(
                self, 'Alarm set loaded: %s'
                % _alarm_set_label_name(e['name']),
                'success')
            return
    if _alarm_set_label_name(name) in dropped:
        note = ('Alarm set %s is invalid and was '
                'not loaded.'
                % _alarm_set_label_name(name))
        _alarm_set_note(self, note)
        show_toast(self, note, 'warning')
        return
    _alarm_set_note(
        self, 'No alarm set named %s.'
        % _alarm_set_label_name(name))


def alarm_set_delete(self):
    refusal = _alarm_set_name_refusal(self)
    if refusal:
        _alarm_set_note(self, refusal)
        return
    name = _alarm_set_typed_name(self)
    sets, dropped = _alarm_sets_scan()
    kept = [e for e in sets
            if _alarm_set_key(e['name']) != _alarm_set_key(name)]
    if len(kept) == len(sets):
        if _alarm_set_label_name(name) in dropped:
            # HUNT-750: deleting an invalid staged
            # set rewrites the valid ones, so the
            # invalid entry is gone for real.
            _write_alarm_sets(kept)
            note = ('Deleted invalid alarm set %s.'
                    % _alarm_set_label_name(name))
            _alarm_set_note(self, note)
            show_toast(self, note, 'success')
            return
        _alarm_set_note(
            self, 'No alarm set named %s.'
            % _alarm_set_label_name(name))
        return
    gone = [e for e in sets
            if _alarm_set_key(e['name']) == _alarm_set_key(name)][0]
    _write_alarm_sets(kept)
    note = ('Deleted alarm set %s (%s).'
            % (_alarm_set_label_name(name),
               _alarm_count_text(len(gone['defs']))))
    if dropped:
        note += (' Dropped invalid alarm set%s: %s.'
                 % ('' if len(dropped) == 1 else 's',
                    ', '.join(dropped)))
    _alarm_set_note(self, note)
    show_toast(self, 'Alarm set deleted: %s'
               % _alarm_set_label_name(name), 'success')


# HUNT-732 (round 94): alarms from the ghost, the
# Artisan alarms from background idea. The staged
# ghost's Dry End, FC Start and Drop seconds (the
# BgPhase staging both ghost routes write) become
# Message time alarms guarded on Charge, so the
# roast calls out when the ghost reached each
# phase. Regenerating replaces the previous
# Ghost alarms and keeps every other definition,
# so it is safe to press after loading a new
# ghost. No ghost phases staged refuses out loud
# and writes nothing. Nothing here writes Fan or
# Heat; alarms only announce.
GHOST_ALARM_PREFIX = 'Ghost '


def bg_phase_readout(value=None):
    """Settings staged ghost phases line
    (HUNT-964). The old view expression gated
    on Dry End alone and printed the -1
    sentinel of a missing FC Start or Drop
    as a negative time. Each boundary reads
    staged only as a finite second inside
    the ghost alarm band, in order; staged
    boundaries list with their times and
    missing ones are named, the
    alarms_from_ghost partial rule."""
    vals = read_members(['BgPhaseDrySec',
                         'BgPhaseFcSec',
                         'BgPhaseDropSec'])
    staged = []
    missing = []
    last = 0
    for label, member in (
            ('Dry End', 'BgPhaseDrySec'),
            ('FC Start', 'BgPhaseFcSec'),
            ('Drop', 'BgPhaseDropSec')):
        sec = vals.get(member)
        if sec is None or isinstance(sec, bool) \
                or isinstance(sec, basestring) \
                or not _finite(sec) \
                or int(float(sec)) <= last \
                or int(float(sec)) > 7200:
            missing.append(label)
            continue
        last = int(float(sec))
        staged.append('%s %s' % (
            label, _mark_mmss(last)))
    if not staged:
        return ('No ghost phase times loaded; '
                'load a ghost first.')
    text = ('Ghost phases set: %s.'
            % ', '.join(staged))
    if missing:
        text += (' No %s in the ghost.'
                 % ' or '.join(missing))
    return text


def ghost_alarm_defs(dry_sec, fc_sec, drop_sec):
    """The generated definitions from staged ghost
    phase seconds. Pure: a second that is missing,
    junk, out of band or out of order drops its
    alarm by name, the plan from curve rule, so a
    partial ghost still yields its honest alarms."""
    out = []
    last = 0
    for label, sec in (('Dry End', dry_sec),
                       ('FC Start', fc_sec),
                       ('Drop', drop_sec)):
        if sec is None or isinstance(sec, bool) \
                or isinstance(sec, basestring) \
                or not _finite(sec):
            continue
        sec = int(float(sec))
        if sec <= last or sec > 7200:
            continue
        last = sec
        out.append({
            'name': GHOST_ALARM_PREFIX + label,
            'enabled': True, 'guard': 'Charge',
            'offsetSec': 0, 'source': 'Time',
            'cond': '>=', 'value': float(sec),
            'message': 'Ghost %s at %s'
                       % (label, _mark_mmss(sec)),
            'action': 'Message'})
    return out


def _alarm_staging_capture(existing):
    """HUNT-960: the editor staging identity
    before a table rewrite: the staged alarm
    (key plus name) and the staged guard pick
    the same way, each None when staging
    points nowhere valid."""
    def _ident(idx):
        if isinstance(idx, bool) \
                or not isinstance(idx, (int, long)) \
                or idx < 0 or idx >= len(existing):
            return None
        d = existing[idx]
        return (_alarm_key(d), _text(d.get('name')))
    try:
        idx = _alarm_editor_idx(None)
    except:
        idx = -1
    try:
        gidx = system.tag.readBlocking(
            [ALARM_EDITOR + '/GuardAlarmIdx']
        )[0].value
        gidx = int(gidx)
    except:
        gidx = -1
    return (idx, _ident(idx), gidx, _ident(gidx))


def _alarm_staging_follow(self, candidate, capture):
    """HUNT-960: after alarms_from_ghost
    rewrites the table, the editor staging
    follows the staged alarm identity to its
    new index, unsaved edits preserved, and
    the guard pick follows its identity the
    same way (a gone guard stages the -2
    keep pair, never a different alarm). A
    staged alarm that did not survive reloads
    index 0, or clears over an empty table,
    so Save can never land the old staging
    on whichever alarm inherited the index."""
    _idx, ident, gidx, gident = capture
    found = None
    if ident is not None:
        for j, d in enumerate(candidate):
            if (_alarm_key(d),
                    _text(d.get('name'))) == ident:
                found = j
                break
    if found is None:
        if candidate:
            alarm_editor_load(self, 0)
        else:
            _alarm_editor_clear(self)
        return
    writes = [(ALARM_EDITOR + '/Idx', found)]
    if gidx >= 0 and gident is not None:
        gfound = None
        for j, d in enumerate(candidate):
            if j != found and (_alarm_key(d),
                    _text(d.get('name'))) == gident:
                gfound = j
                break
        if gfound is not None:
            writes.append(
                (ALARM_EDITOR + '/GuardAlarmIdx',
                 gfound))
        else:
            writes.append(
                (ALARM_EDITOR + '/GuardAlarmIdx',
                 -2))
            writes.append(
                (ALARM_EDITOR + '/GuardAlarmKey',
                 _alarm_key_ref(gident[0])))
            writes.append(
                (ALARM_EDITOR + '/GuardAlarmName',
                 gident[1]))
    try:
        system.tag.writeBlocking(
            [p for p, _v in writes],
            [v for _p, v in writes])
    except:
        pass
    try:
        self.view.custom.alarmIdx = found
    except:
        pass


def alarms_from_ghost(self):
    vals = read_members(['BgPhaseDrySec',
                         'BgPhaseFcSec',
                         'BgPhaseDropSec'])
    made_all = ghost_alarm_defs(vals['BgPhaseDrySec'],
                                vals['BgPhaseFcSec'],
                                vals['BgPhaseDropSec'])
    if not made_all:
        _alarm_set_note(
            self, 'No ghost phases loaded; load a '
            'ghost first.')
        return
    # HUNT-751: a partial ghost names the phase it
    # does not carry, so a missing FC Start is not
    # easy to miss in the success note.
    made_names = [d['name'] for d in made_all]
    missing = [label for label in
               ('Dry End', 'FC Start', 'Drop')
               if GHOST_ALARM_PREFIX + label
               not in made_names]
    missing_note = ''
    if missing:
        missing_note = (' No %s in the ghost.'
                        % ' or '.join(missing))
    # HUNT-738 + HUNT-748 (round 95): generating
    # while a roast is live skips ghost seconds
    # already elapsed, so past phases do not latch
    # and toast on the spot for moments already
    # gone. Dropped and Cooling are live states
    # evaluate_alarms runs in, so the skip applies
    # there exactly as in Roasting; Idle and
    # Complete generation is prep for the next
    # roast and sets every phase.
    vals2 = read_members(['State', 'StartTime',
                          '_AlarmFiredJson'])
    live = vals2['State'] in ('Roasting', 'Dropped',
                              'Cooling')
    made = made_all
    passed = []
    if live:
        elapsed = elapsed_sec(vals2['StartTime'])
        made = [d for d in made_all
                if d['value'] > elapsed]
        passed = [d['name'] for d in made_all
                  if d['value'] <= elapsed]
        if not made:
            _alarm_set_note(
                self, 'Ghost phases already passed '
                'in this roast; no alarms set.'
                + missing_note)
            return
    existing = alarm_definitions()
    # HUNT-749 (round 95): mid-roast regeneration
    # keeps a latched generated alarm's definition
    # verbatim, so its banner keeps showing and
    # its fired key is never orphaned. This is
    # the all-past case's behavior (that path
    # returns before touching the table) applied
    # to the partial-past case; an unlatched
    # generated alarm is replaced as before, and
    # Idle or Complete regeneration replaces all
    # three for the next roast. A kept name is
    # not re-made, even if its new ghost second
    # is still ahead (it latched early).
    preserved = []
    if live:
        fired = _fired_keys(vals2['_AlarmFiredJson'],
                            existing, _alarm_key)
        preserved = [d for d in existing
                     if _text(d.get('name')) in (
                         'Ghost Dry End',
                         'Ghost FC Start', 'Ghost Drop')
                     and _alarm_key(d) in fired]
        kept_names = [_text(d.get('name'))
                      for d in preserved]
        made = [d for d in made
                if d['name'] not in kept_names]
    else:
        kept_names = []
    # HUNT-738 (round 94): regeneration replaces
    # exactly the three generated names, never a
    # user alarm that happens to start with Ghost.
    kept = [d for d in existing
            if _text(d.get('name')) not in (
                'Ghost Dry End', 'Ghost FC Start',
                'Ghost Drop')]
    candidate = kept + preserved + made
    # HUNT-746/747: generation respects the same
    # aggregate caps as every other door and the
    # resulting table is backup-valid whole, or
    # nothing is written and the note and toast
    # name the cause. A 100-alarm table plus three
    # ghost alarms used to land at 103 and drop
    # out of backups silently.
    refusal = _alarm_table_backup_refusal(candidate)
    if refusal:
        note = ('Ghost alarms not set: %s; '
                'nothing changed.' % refusal)
        _alarm_set_note(self, note)
        show_toast(self, note, 'warning')
        return
    _capture = _alarm_staging_capture(existing)
    _junk = _save_alarm_defs(self, candidate)
    _alarm_staging_follow(self, candidate, _capture)
    note = ('Alarms from ghost: %s.'
            % ', '.join(d['name'] for d in made)
            if made else 'Alarms from ghost: none new.')
    passed_unkept = [n for n in passed
                     if n not in kept_names]
    if passed_unkept:
        note += (' %s already passed.'
                 % ', '.join(passed_unkept))
    if kept_names:
        note += (' Kept %s on.'
                 % ', '.join(
                     [n for i, n in enumerate(kept_names)
                      if n not in kept_names[:i]]))
    note += missing_note
    # HUNT-787: regenerating over a guard alarm
    # orphans its dependents; name the count here,
    # the status line names each one.
    note += _alarm_guard_note_suffix(candidate)
    note += _alarm_junk_dropped_note(_junk)
    _alarm_set_note(self, note)
    show_toast(self, 'Ghost alarms set (%d).'
               % len(made), 'success')


# HUNT-800 (round 100): per-batch alarm store with
# load-from-ghost table, Artisan parity in Roastery
# shape. Artisan stores the alarm arrays in every
# profile and can load them back from a profile or a
# background (loadalarmsfromprofile and
# loadalarmsfrombackground, both off by default
# there). Roastery saves the standing table into the
# batch document as doc['alarms'] at save time, the
# snapshot the roast actually ran under, and loading
# is always the explicit button: Settings Load Ghost
# Alarms for the staged ghost, BatchDetail Load
# Alarms for the viewed batch. Nothing auto-loads on
# ghost staging, Roast Again or import, and no load
# ever merges: the stored table replaces the
# standing one whole, the alarm set load rule.
# A snapshot the backup validator would refuse (a
# junk row, over the aggregate caps) is not stored
# and not silently dropped either: the document
# carries alarmStoreNote naming the refusal, and
# every load door repeats it. Stored definitions
# validate whole at the load door, guard pairs
# included, so an unresolved If Alarm guard loads
# as never-arming and named, never dropped.


def batch_alarm_snapshot():
    """The standing table as a batch document may
    store it (HUNT-800): (defs, '') when the table
    rides in a backup whole, else (None, note)
    naming why no snapshot was stored. An empty
    table is a real snapshot and stores as [].
    HUNT-822: an unreadable or non-list
    AlarmDefsJson snapshots as no defs with the
    note naming it, never as a stored empty table,
    and non-definition entries the reader filters
    out are named in the note beside the defs that
    do store; both used to vanish silently, so a
    batch claimed the empty table the roast never
    ran under."""
    raw = read_members(['AlarmDefsJson'])['AlarmDefsJson']
    if raw:
        try:
            parsed = system.util.jsonDecode(raw)
        except:
            parsed = None
        if not isinstance(parsed, list):
            return None, ('Alarms were not stored '
                          'with this batch: the '
                          'standing alarm table is '
                          'unreadable as written.')
        junk = len([a for a in parsed
                    if not isinstance(a, dict)])
    else:
        junk = 0
    defs = alarm_definitions()
    refusal = _alarm_table_backup_refusal(defs)
    if refusal:
        return None, ('Alarms were not stored with '
                      'this batch: %s.' % refusal)
    if junk:
        return defs, ('%d non-definition entr%s in '
                      'the standing alarm table '
                      'w%s not stored with this '
                      'batch.'
                      % (junk,
                         'y' if junk == 1 else 'ies',
                         'as' if junk == 1 else 'ere'))
    return defs, ''


def stored_alarms_of(doc):
    """A batch document's stored alarms as
    (defs_or_None, note) (HUNT-800). No alarms key
    reads as (None, note): the batch predates the
    store, or its snapshot was refused at save and
    the note says so. A present but malformed or
    over-cap list reads as (None, refusal), never
    as a partial table. A valid list returns whole
    with whatever note the document carries (a
    partial Artisan conversion names its skipped
    rows there)."""
    if not isinstance(doc, dict):
        return None, ''
    note = _text(doc.get('alarmStoreNote'))[:500]
    if 'alarms' not in doc:
        return None, note
    defs = doc.get('alarms')
    if not isinstance(defs, list):
        return None, ('the stored alarms are '
                      'malformed')
    refusal = _alarm_table_backup_refusal(defs)
    if refusal:
        return None, refusal
    return defs, note


def stage_bg_alarms(doc, source):
    """Stage a ghost's stored alarms beside the
    ghost curve (HUNT-800), both ghost routes. The
    wrapper carries the document's alarms verbatim
    (the load door validates whole) plus its note;
    a foreign document's oversized list stages as
    no defs with the refusal in the note instead of
    taxing the tag."""
    defs = doc.get('alarms') if isinstance(doc, dict) \
        else None
    note = _text(doc.get('alarmStoreNote'))[:500] \
        if isinstance(doc, dict) else ''
    if defs is not None and _alarm_encoded_len(defs) \
            > ALARM_DEFS_TEXT_MAX:
        defs = None
        note = ('the stored alarms are over the %d '
                'char limit a backup carries'
                % ALARM_DEFS_TEXT_MAX)
    system.tag.writeBlocking(
        [BG_ALARMS_TAG],
        [system.util.jsonEncode(
            {'source': source, 'defs': defs,
             'note': note})])


def apply_stored_alarms(defs, note, source):
    """Replace the standing table with a stored one
    (HUNT-800), the one load door behind Settings
    and BatchDetail. Returns (ok, message): a
    refusal writes nothing and names the cause, a
    load names the count, the source, any document
    note, and any dependent the loaded table leaves
    never-arming."""
    if defs is None:
        msg = '%s has no stored alarms.' % (
            source[:1].upper() + source[1:])
        if note:
            msg += ' ' + note
        return False, msg
    refusal = _alarm_table_backup_refusal(defs)
    if refusal:
        return False, ('Stored alarms not loaded: '
                       '%s; nothing changed.'
                       % refusal)
    # HUNT-822: stale latch entries clear before
    # the write evaluates, and the load note names
    # the clear; status must not claim a loaded
    # never-arming alarm already triggered under
    # these alarms.
    pruned = _prune_stale_trigger_latch(list(defs))
    _junk = _write_alarm_defs(list(defs))
    msg = 'Loaded %s from %s.' % (
        _alarm_count_text(len(defs)), source)
    msg += _alarm_junk_dropped_note(_junk)
    if pruned:
        msg += (' Cleared old triggers for %d '
                'loaded alarm%s that cannot '
                'run with these alarms.'
                % (pruned, '' if pruned == 1
                   else 's'))
    if note:
        msg += ' ' + note
    msg += _alarm_guard_note_suffix(defs)
    return True, msg


def alarms_load_from_ghost(self):
    """Settings Load Ghost Alarms (HUNT-800): the
    staged ghost's stored table replaces the
    standing one, the Artisan load alarms from
    background door. No ghost, a ghost with no
    stored alarms, and a malformed stored table all
    refuse out loud and write nothing."""
    try:
        raw = system.tag.readBlocking(
            [BG_ALARMS_TAG])[0].value
    except:
        raw = ''
    if not raw or not isinstance(raw, basestring):
        _alarm_set_note(
            self, 'No ghost loaded. Load one first.')
        return
    try:
        staged = system.util.jsonDecode(raw)
    except:
        staged = None
    if not isinstance(staged, dict):
        _alarm_set_note(
            self, 'The loaded ghost alarms are '
            'unreadable; load the ghost again.')
        return
    source = _text(staged.get('source')) \
        or 'the ghost'
    defs = staged.get('defs')
    note = _text(staged.get('note'))[:500]
    if defs is not None and not isinstance(defs, list):
        defs = None
        note = note or 'the stored alarms are malformed'
    ok, msg = apply_stored_alarms(defs, note, source)
    if ok:
        loaded = alarm_definitions()
        self.view.custom.alarmsDs = \
            alarms_table_dataset()
        self.view.custom.alarmCount = len(loaded)
        try:
            self.view.custom.alarmGuardLabel = \
                alarm_guard_status_text(loaded)
        except Exception:
            pass
        if loaded:
            alarm_editor_load(self, 0)
        else:
            _alarm_editor_clear(self)
    _alarm_set_note(self, msg)
    show_toast(self, msg, 'success' if ok else 'warning')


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

# Settings that older backups may carry and the app no longer
# has. A restore accepts the name and skips it.
RETIRED_BACKUP_MEMBERS = (
    'PlaybackSound', 'PhaseDryTargetSec',
    'PhaseMaillardTargetSec', 'PhaseDevTargetSec',
    'DTRTargetPct')

SETTINGS_BACKUP_SPEC = [
    ('AlarmDefsJson', 'alarmdefs', None, None),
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
     ('charge', 'tp', 'dryEnd', 'fcStart', 'fcEnd',
      'scStart', 'scEnd', 'drop'), None),
    ('PhaseFromBg', 'bool', None, None),
    # HUNT-684: root tag special, not a CurrentBatch
    # member; backup_settings and apply_backup_settings
    # route it to PLAN_CORRIDOR_TAG.
    ('PlanCorridorF', 'float', 1.0, 15.0),
    # HUNT-701: root tag special the same way,
    # routed to AUC_TARGET_FROM_BG_TAG.
    ('AucTargetFromBg', 'bool', None, None),
    # Batch size from ghost toggle, root tag
    # special routed to BATCH_SIZE_FROM_BG_TAG.
    ('BatchSizeFromBg', 'bool', None, None),
    # HUNT-731: alarm sets, root tag special
    # routed to ALARM_SETS_TAG.
    ('AlarmSetsJson', 'alarmsets', None, None),
    # HUNT-745: playback trigger mode, root tag
    # special routed to PLAYBACK_TRIGGER_TAG; the
    # choice validator refuses anything but the
    # two modes whole, the strict backup rule.
    # HUNT-985: Mixed joins the strict choice.
    ('PlaybackTriggerMode', 'choice',
     ('Time', 'BT', 'Mixed'), None),
    ('ShowGhostRor', 'bool', None, None),
    ('LcdDecimalPlaces', 'bool', None, None),
    ('ShowGhost', 'bool', None, None),
    ('ShowGhostBt', 'bool', None, None),
    ('ShowGhostEvents', 'bool', None, None),
    ('ShowGhostAnnotations', 'bool', None, None),
    ('ShowGhostFull', 'bool', None, None),
    ('ShowPhaseBands', 'bool', None, None),
    ('ShowBtProjection', 'bool', None, None),
    ('ShowTargetLines', 'bool', None, None),
    ('ShowPhaseRor', 'bool', None, None),
    ('ShowAnalyzer', 'bool', None, None),
    ('ShowFanHeatChart', 'bool', None, None),
    ('ShowGhostDelta', 'bool', None, None),
    ('ShowMoreReadouts', 'bool', None, None),
    ('ShowTimeGuide', 'bool', None, None),
    ('PlaybackAidFan', 'bool', None, None),
    ('PlaybackAidHeat', 'bool', None, None),
    ('PlaybackAidDrop', 'bool', None, None),
    # HUNT-993: due prompt toggles and the aid
    # lead, root tag specials; the lead range is
    # the Artisan spin range and the reader
    # clamp, so a file value outside 1..60
    # refuses whole like every other out of
    # range setting.
    ('PlaybackDueFan', 'bool', None, None),
    ('PlaybackDueHeat', 'bool', None, None),
    ('PlaybackDueDrop', 'bool', None, None),
    ('PlaybackAidLeadSec', 'int', 1, 60),
    # HUNT-878: playback ramp toggles and
    # lookahead, root tag specials; the lookahead
    # range is the reader clamp, so a file value
    # outside 0..60 refuses whole like every
    # other out of range setting.
    ('PlaybackRampFan', 'bool', None, None),
    ('PlaybackRampHeat', 'bool', None, None),
    ('PlaybackRampLookaheadSec', 'int', 0, 60),
    # HUNT-879: AUC LCD delta toggle, root tag
    # special the same way.
    ('AucLcdDelta', 'bool', None, None),
    # HUNT-1011: AUC Show Area toggle, root tag
    # special; a non-bool file value refuses
    # whole, the strict backup rule.
    ('AucShowArea', 'bool', None, None),
    # HUNT-1021: comparator curve-kind toggles,
    # root tag specials; a non-bool file value
    # refuses whole, the strict backup rule.
    ('CompareShowBt', 'bool', None, None),
    ('CompareShowRor', 'bool', None, None),
    ('CompareShowEvents', 'bool', None, None),
    # HUNT-865: plotter equations, root tag special
    # routed to PLOTTER_TAG, the AlarmSetsJson shape.
    ('PlotterEquationsJson', 'plotter', None, None),
]
# HUNT-890: annotation settings per kind, root
# tag specials routed through ROOT_SETTING_TAGS
# below. Templates validate through
# anno_template_error (cap, no NUL or control
# characters); colors, widths and opacities are
# choice sets, so a file value outside them
# refuses whole.
for _kind in ANNO_KINDS:
    SETTINGS_BACKUP_SPEC += [
        (_kind + 'AnnoTemplate', 'annotemplate',
         None, ANNO_TEMPLATE_MAX),
        (_kind + 'AnnoShow', 'bool', None, None),
        (_kind + 'AnnoColor', 'choice',
         ANNO_COLORS, None),
        (_kind + 'AnnoWidth', 'choice',
         ANNO_WIDTHS, None),
        (_kind + 'AnnoOpacity', 'choice',
         ANNO_OPACITIES, None)]
# HUNT-905: BT label and axis range, root tag
# specials. The label validates through
# bt_label_error; the axis floats carry their
# editor ranges, and the pair span rule is
# checked merged in the validator and omitted
# whole by the sanitizer when stored junk would
# make the app backup refuse itself.
SETTINGS_BACKUP_SPEC += [
    ('BtLabel', 'btlabel', None, BT_LABEL_MAX),
    ('BtAxisMinF', 'float',
     BT_AXIS_MIN_RANGE[0], BT_AXIS_MIN_RANGE[1]),
    ('BtAxisMaxF', 'float',
     BT_AXIS_MAX_RANGE[0], BT_AXIS_MAX_RANGE[1]),
    # HUNT-934: RoR axis auto flag and range,
    # root specials the same way; the pair span
    # rule merges in the validator and the
    # sanitizer omits a junk stored pair whole.
    ('RorAxisAuto', 'bool', None, None),
    ('RorAxisMin', 'float',
     ROR_AXIS_MIN_RANGE[0], ROR_AXIS_MIN_RANGE[1]),
    ('RorAxisMax', 'float',
     ROR_AXIS_MAX_RANGE[0], ROR_AXIS_MAX_RANGE[1]),
    # HUNT-952: symbolic channel functions, root
    # specials; the chanfn kind validates
    # through chanfn_error, the btlabel rule, so
    # a refused function in a file refuses the
    # whole bundle and stored junk is omitted
    # by the sanitizer.
    ('BtFunction', 'chanfn', None, 300),
    ('DeltaBtFunction', 'chanfn', None, 300),
]

# HUNT-701: the root tag specials in one map, so
# backup_settings and apply_backup_settings route
# every root setting the same way instead of one
# hand written branch per tag.
ROOT_SETTING_TAGS = {
    'PlanCorridorF': PLAN_CORRIDOR_TAG,
    'AucTargetFromBg': AUC_TARGET_FROM_BG_TAG,
    'BatchSizeFromBg': BATCH_SIZE_FROM_BG_TAG,
    'AlarmSetsJson': ALARM_SETS_TAG,
    'PlaybackTriggerMode': PLAYBACK_TRIGGER_TAG,
    'ShowGhostRor': SHOW_GHOST_ROR_TAG,
    'LcdDecimalPlaces': LCD_DECIMAL_PLACES_TAG,
    'ShowGhost': GHOST_DISPLAY_TAGS['show'],
    'ShowGhostBt': GHOST_DISPLAY_TAGS['bt'],
    'ShowGhostEvents': GHOST_DISPLAY_TAGS['events'],
    'ShowGhostAnnotations':
        GHOST_DISPLAY_TAGS['annotations'],
    'ShowGhostFull': GHOST_DISPLAY_TAGS['full'],
    'ShowPhaseBands': SHOW_PHASE_BANDS_TAG,
    'ShowTimeGuide': SHOW_TIME_GUIDE_TAG,
    'PlaybackAidFan': PLAYBACK_AID_TAGS['Fan'],
    'PlaybackAidHeat': PLAYBACK_AID_TAGS['Heat'],
    'PlaybackAidDrop': PLAYBACK_AID_TAGS['Drop'],
    'PlaybackDueFan': PLAYBACK_DUE_TAGS['Fan'],
    'PlaybackDueHeat': PLAYBACK_DUE_TAGS['Heat'],
    'PlaybackDueDrop': PLAYBACK_DUE_TAGS['Drop'],
    'PlaybackAidLeadSec': PLAYBACK_AID_LEAD_TAG,
    'PlaybackRampFan': PLAYBACK_RAMP_TAGS['Fan'],
    'PlaybackRampHeat': PLAYBACK_RAMP_TAGS['Heat'],
    'PlaybackRampLookaheadSec':
        PLAYBACK_RAMP_LOOKAHEAD_TAG,
    'AucLcdDelta': AUC_LCD_DELTA_TAG,
    'AucShowArea': AUC_SHOW_AREA_TAG,
    'CompareShowBt': COMPARE_SHOW_TAGS['bt'],
    'CompareShowRor': COMPARE_SHOW_TAGS['ror'],
    'CompareShowEvents': COMPARE_SHOW_TAGS['events'],
    'PlotterEquationsJson': PLOTTER_TAG,
    'BtLabel': BT_LABEL_TAG,
    'BtAxisMinF': BT_AXIS_MIN_TAG,
    'BtAxisMaxF': BT_AXIS_MAX_TAG,
    'RorAxisAuto': ROR_AXIS_AUTO_TAG,
    'RorAxisMin': ROR_AXIS_MIN_TAG,
    'RorAxisMax': ROR_AXIS_MAX_TAG,
    'BtFunction': BT_FUNCTION_TAG,
    'DeltaBtFunction': DELTA_BT_FUNCTION_TAG,
}
ROOT_SETTING_TAGS.update(DISPLAY_SWITCH_TAGS)
for _kind in ANNO_KINDS:
    for _field in ('Template', 'Show', 'Color',
                   'Width', 'Opacity'):
        ROOT_SETTING_TAGS[_kind + 'Anno' + _field] = \
            ANNO_TAGS[_kind][_field]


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
    # HUNT-949: iterative walk, so a bundle
    # nested thousands deep reaches the carry
    # depth refusal by name instead of raising
    # a raw recursion RuntimeError here first.
    stack = [value]
    while stack:
        v = stack.pop()
        if isinstance(v, basestring):
            try:
                v.encode('ascii')
                continue
            except Exception:
                pass
            for i in range(len(v)):
                try:
                    code = ord(v[i])
                except Exception:
                    return True
                if 0xD800 <= code <= 0xDFFF:
                    return True
        elif isinstance(v, dict):
            for k in v:
                stack.append(k)
                stack.append(v[k])
        elif isinstance(v, (list, tuple)):
            stack.extend(v)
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
    if kind == 'annotemplate':
        # HUNT-890: a stored template the editor
        # would refuse is omitted, so the app's
        # own backup always restores.
        if not isinstance(v, basestring) \
                or anno_template_error(v) is not None:
            return (False, None)
        return (True, v)
    if kind == 'btlabel':
        # HUNT-905: carry the canonical stripped
        # label; stored junk is omitted, the
        # annotemplate rule, so the app backup
        # always restores and junk reads BT.
        if not isinstance(v, basestring):
            return (False, None)
        text = v.strip()
        if bt_label_error(text) is not None:
            return (False, None)
        return (True, text)
    if kind == 'chanfn':
        # HUNT-952: a stored function the editor
        # would refuse is omitted, the btlabel
        # rule, so the app backup always
        # restores and junk reads identity.
        # HUNT-977: strip canonical first, the
        # btlabel shape; a stored edge-space
        # function applies and reads out stripped,
        # so the backup carries it stripped
        # instead of omitting a live function.
        if not isinstance(v, basestring):
            return (False, None)
        text = v.strip()
        if chanfn_error(text) is not None:
            return (False, None)
        return (True, text)
    if kind in ('alarmdefs', 'targetplan',
                'alarmsets', 'plotter'):
        if not isinstance(v, basestring) \
                or _settings_has_nul(v) \
                or _has_unpaired_surrogate(v):
            return (False, None)
        try:
            if kind == 'alarmdefs':
                _validate_alarm_defs_text(v)
            elif kind == 'alarmsets':
                _validate_alarm_sets_text(v)
            elif kind == 'plotter':
                _validate_plotter_text(v)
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
    # HUNT-684: PlanCorridorF is a root tag, not a
    # member; it joins vals from its own read.
    # HUNT-701: every root special joins the same
    # way through ROOT_SETTING_TAGS.
    names = [row[0] for row in SETTINGS_BACKUP_SPEC
             if row[0] not in ROOT_SETTING_TAGS]
    vals = read_members(names)
    for _name, _path in ROOT_SETTING_TAGS.items():
        try:
            vals[_name] = system.tag.readBlocking(
                [_path])[0].value
        except:
            vals[_name] = None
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
    # HUNT-905: the axis pair rides whole or not
    # at all. Each float sanitizes into its own
    # range above, but a stored pair the span
    # rule refuses would make the app backup
    # refuse itself on restore, so both members
    # are omitted and the standing range stands.
    if 'BtAxisMinF' in out or 'BtAxisMaxF' in out:
        if _bt_axis_pair(vals.get('BtAxisMinF'),
                         vals.get('BtAxisMaxF')) \
                is None:
            out.pop('BtAxisMinF', None)
            out.pop('BtAxisMaxF', None)
    # HUNT-934: the RoR axis pair rides whole or
    # not at all, the BtAxis rule above. The
    # auto flag sanitizes on its own bool row.
    if 'RorAxisMin' in out or 'RorAxisMax' in out:
        if _ror_axis_pair(vals.get('RorAxisMin'),
                          vals.get('RorAxisMax')) \
                is None:
            out.pop('RorAxisMin', None)
            out.pop('RorAxisMax', None)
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
    # HUNT-750 (round 95): a hand-junked
    # AlarmSetsJson used to omit every set from
    # the backup, valid ones included. The valid
    # sets the load door sees ride instead; the
    # invalid ones are named on the Settings
    # label, not silently carried or silently
    # taking the valid sets down with them.
    if 'AlarmSetsJson' not in out:
        cleaned = alarm_sets()
        if cleaned:
            text = system.util.jsonEncode(cleaned)
            if len(text) <= ALARM_SETS_TEXT_MAX:
                out['AlarmSetsJson'] = text
    return out


def _settings_has_nul(value):
    """True when any string inside a decoded settings
    value carries a NUL character (HUNT-458's rule applied
    to settings: a NUL can never be written back to a tag
    or a text column, so it is refused in the plan)."""
    # HUNT-949: iterative, the _has_nul rule.
    stack = [value]
    while stack:
        v = stack.pop()
        if isinstance(v, basestring):
            if u'\x00' in v:
                return True
        elif isinstance(v, dict):
            for k in v:
                stack.append(k)
                stack.append(v[k])
        elif isinstance(v, (list, tuple)):
            stack.extend(v)
    return False


def _validate_alarm_defs_text(raw):
    """The AlarmDefsJson backup value checked strictly
    (HUNT-461): a JSON list of at most 100 definitions,
    each carrying the nine fields the alarm editor writes,
    with the editor's choice sets for guard, source, cond
    and action, plus the optional HUNT-787 If Alarm pair
    (guardAlarmKey bounded non-empty text with a bounded
    guardAlarmName snapshot; an unresolved key is valid
    shape and rides verbatim, so a dependent whose guard
    was deleted restores as never-arming, named in
    Settings, instead of dropping the whole table). The live readers tolerate junk by skipping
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
    if not isinstance(raw, basestring) \
            or len(raw) > ALARM_DEFS_TEXT_MAX:
        raise ValueError('the backup settings alarm '
                         'definitions are malformed.')
    if not raw.strip():
        return
    try:
        defs = system.util.jsonDecode(raw)
    except:
        raise ValueError('the backup settings alarm '
                         'definitions are not readable JSON.')
    if not isinstance(defs, list) or len(defs) > ALARM_MAX:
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
        guard_key = a.get('guardAlarmKey')
        guard_name = a.get('guardAlarmName')
        guard_neg = a.get('guardAlarmNeg')
        guard_rel = a.get('guardAlarmRel')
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
                or a.get('cond') not in ALARM_CONDS \
                or isinstance(value, bool) \
                or isinstance(value, basestring) \
                or not _finite(value) \
                or abs(float(value)) > 100000.0 \
                or a.get('action') not in ALARM_ACTIONS \
                or ((guard_key is not None
                     or guard_name is not None
                     or guard_neg is not None
                     or guard_rel is not None)
                    and not (isinstance(guard_key,
                                        basestring)
                             and guard_key.strip()
                             and len(guard_key)
                             <= ALARM_GUARD_KEY_MAX
                             and isinstance(guard_name,
                                            basestring)
                             and len(guard_name) <= 200
                             # HUNT-816: polarity
                             # rides only as a bool
                             # beside a valid pair;
                             # junk polarity refuses
                             # whole, the junk pair
                             # rule.
                             and (guard_neg is None
                                  or isinstance(
                                      guard_neg,
                                      bool))
                             # HUNT-827: relative
                             # rides only as a bool
                             # beside a valid pair,
                             # the polarity rule.
                             and (guard_rel is None
                                  or isinstance(
                                      guard_rel,
                                      bool)))):
            raise ValueError('an alarm definition in the '
                             'backup settings is malformed.')


def _validate_alarm_sets_text(raw):
    """The AlarmSetsJson backup value checked
    strictly (HUNT-731): a JSON list of at most
    ALARM_SET_MAX sets, each a name (1 to
    ALARM_SET_NAME_MAX chars, unique case
    insensitive) plus a defs list that passes the
    AlarmDefsJson rules whole. The whole text is
    capped like the definitions text, scaled for
    sets."""
    if not isinstance(raw, basestring) \
            or len(raw) > ALARM_SETS_TEXT_MAX:
        raise ValueError('the backup settings alarm '
                         'sets are malformed.')
    if not raw.strip():
        return
    try:
        sets = system.util.jsonDecode(raw)
    except:
        raise ValueError('the backup settings alarm '
                         'sets are not readable JSON.')
    if not isinstance(sets, list) \
            or len(sets) > ALARM_SET_MAX:
        raise ValueError('the backup settings alarm '
                         'sets are malformed.')
    if _settings_has_nul(sets) \
            or _has_unpaired_surrogate(sets):
        raise ValueError('the backup settings alarm '
                         'sets contain an invalid '
                         'character.')
    seen = []
    for entry in sets:
        if not isinstance(entry, dict):
            raise ValueError('an alarm set in the '
                             'backup settings is '
                             'malformed.')
        name = entry.get('name')
        if not isinstance(name, basestring) \
                or not name.strip() \
                or len(name.strip()) \
                > ALARM_SET_NAME_MAX \
                or _alarm_set_key(name) in seen:
            raise ValueError('an alarm set in the '
                             'backup settings is '
                             'malformed.')
        seen.append(_alarm_set_key(name))
        defs = entry.get('defs')
        if not isinstance(defs, list):
            raise ValueError('an alarm set in the '
                             'backup settings is '
                             'malformed.')
        _validate_alarm_defs_text(
            system.util.jsonEncode(defs))


def _validate_target_plan_text(raw):
    """The TargetPlanJson backup value checked through
    the designer's own validator (HUNT-461): empty means
    the legacy four points, anything else must decode to
    a point list validate_target_plan accepts."""
    # HUNT-901 (round 106): the whole text is
    # capped like the alarm and plotter texts.
    # Twelve points encode in a few hundred
    # characters; a two megabyte whitespace
    # padded plan rode into the tag. The
    # sanitizer omits an oversize stored plan,
    # so the app backup still restores.
    if not isinstance(raw, basestring) \
            or len(raw) > TARGET_PLAN_TEXT_MAX:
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
    # HUNT-662: the shared strict parser, the same
    # shapes this validator always refused.
    pts = strict_plan_points(data)
    if pts is None:
        raise ValueError('the backup settings target '
                         'plan is malformed.')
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
        if key in RETIRED_BACKUP_MEMBERS:
            continue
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
            # HUNT-814 (round 100): a choice matches
            # in shape as well as value. DispMarkerSize
            # 4.0 planned as a float pair and True
            # equals an int option; the editors only
            # produce the option's own type. The pair
            # carries the matched option itself.
            matched = None
            for opt in lo:
                if v == opt and isinstance(
                        v, bool) == isinstance(
                        opt, bool) and (
                        not isinstance(opt, (int, long))
                        or isinstance(v, (int, long))):
                    matched = opt
                    break
            if matched is None:
                raise bad
            pairs.append((member, matched))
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
        elif kind == 'alarmsets':
            _validate_alarm_sets_text(v)
            pairs.append((member, v))
        elif kind == 'plotter':
            _validate_plotter_text(v)
            pairs.append((member, v))
        elif kind == 'annotemplate':
            # HUNT-890: strict, the editor rule.
            if anno_template_error(v) is not None:
                raise bad
            pairs.append((member, v))
        elif kind == 'btlabel':
            # HUNT-905: strict, the editor rule,
            # canonical stripped form included.
            if bt_label_error(v) is not None:
                raise bad
            pairs.append((member, v))
        elif kind == 'chanfn':
            # HUNT-952: strict, the editor rule,
            # canonical stripped form included; a
            # refused function refuses the whole
            # bundle, never a silent identity.
            if chanfn_error(v) is not None:
                raise bad
            pairs.append((member, v))
    # HUNT-905: the axis range validates as a
    # pair, merged with the standing tags for a
    # member the file does not carry, so a
    # partial restore cannot land a range the
    # chart reader would have to refuse.
    _axis = dict(pairs)
    if 'BtAxisMinF' in _axis or 'BtAxisMaxF' in _axis:
        _standing = _bt_axis_standing()
        _pair = _bt_axis_pair(
            _axis.get('BtAxisMinF', _standing[0]),
            _axis.get('BtAxisMaxF', _standing[1]))
        if _pair is None:
            raise ValueError(
                'the backup bean temp axis range '
                'is not valid.')
    # HUNT-934: the RoR axis range validates as
    # a pair merged with the standing tags, the
    # BtAxis rule; the auto flag is a strict
    # bool on its spec row above.
    if 'RorAxisMin' in _axis or 'RorAxisMax' in _axis:
        _rstanding = _ror_axis_standing()
        _rpair = _ror_axis_pair(
            _axis.get('RorAxisMin', _rstanding[1]),
            _axis.get('RorAxisMax', _rstanding[2]))
        if _rpair is None:
            raise ValueError(
                'the backup RoR axis range is not '
                'valid.')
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
    # HUNT-684: the corridor pair writes its root
    # tag; build_overlays below redraws the band.
    # HUNT-701: every root special writes its root
    # tag through ROOT_SETTING_TAGS.
    _member_pairs = [(m, v) for m, v in pairs
                     if m not in ROOT_SETTING_TAGS]
    if _member_pairs:
        write_members(_member_pairs)
    _restored_root = dict(pairs)
    for _name, _path in ROOT_SETTING_TAGS.items():
        if _name in _restored_root:
            try:
                system.tag.writeBlocking(
                    [_path], [_restored_root[_name]])
            except:
                pass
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
    # HUNT-893: a restored AucBegin or base
    # changes what the standing delta means;
    # dash it, the next live tick recomputes
    # under the restored definition.
    if any(_m in _restored for _m in
           ('AucBegin', 'AucBaseTempF',
            'AucBaseFromEvent')):
        _write_auc_delta('--')
        # HUNT-1032 (round 115): recompute the
        # AUC tile under the restored definition
        # at once, the auc_setting_submit rule.
        # Restore applies at Complete, where no
        # tick recomputes, so the tile kept the
        # pre-restore number beside shading drawn
        # under the new definition. Idle or no
        # start time keeps the dash above.
        try:
            _ror = read_members(
                ['RateOfRiseF'])['RateOfRiseF']
            update_live_auc(
                float(_ror) if _finite(_ror)
                else None)
        except:
            pass
    # A restored LCD decimal places toggle
    # reformats the RoR tile and HUD at once; the
    # BT readings ride expression bindings and
    # follow the tag on their own. No chart ink
    # moves, so no curve rebuild rides this.
    if 'LcdDecimalPlaces' in _restored:
        try:
            _ror = read_members(
                ['RateOfRiseF'])['RateOfRiseF']
            update_ror_display(
                float(_ror) if _finite(_ror)
                else None)
        except:
            pass
    # HUNT-952: restored symbolic functions
    # redraw both charts at once, the submit
    # refresh shape; a fault costs the refresh,
    # never the restore that already landed.
    # HUNT-954: restored axis members and the
    # ghost RoR / phase band toggles redraw the
    # same way; their ink is baked into both
    # datasets (plotter k/o, band tops, bgRor
    # column), so a restore that only wrote the
    # tags left the old axis drawn, the
    # HUNT-889 plotter rule.
    if any(_m in _restored for _m in
           ('BtFunction', 'DeltaBtFunction',
            'BtAxisMinF', 'BtAxisMaxF',
            'RorAxisAuto', 'RorAxisMin',
            'RorAxisMax', 'ShowGhostRor',
            'ShowGhost', 'ShowGhostBt',
            'ShowGhostEvents',
            'ShowGhostAnnotations',
            'ShowGhostFull',
            'ShowPhaseBands',
            # HUNT-1011: the Show Area toggle and
            # the AUC begin and base it shades
            # under redraw both charts, the
            # HUNT-954 rule.
            'AucShowArea', 'AucBegin',
            'AucBaseTempF', 'AucBaseFromEvent')):
        try:
            build_live_curve()
        except:
            pass
        # A restored ghost display toggle moves
        # the analyzer ghost fields with the ink.
        try:
            update_analyzer()
        except:
            pass
        try:
            import roastery.batches as _batches
            _batches.detail_refresh_broadcast()
        except:
            pass
    # HUNT-989: a restored alarm table refreshes
    # or clears the editor staging tags with it.
    # The restore replaced the table and left
    # the previous alarm staged, so Save wrote
    # it over the restored row at the staged
    # index and Add as New resurrected it. The
    # staging tags are the state; no view rides
    # this door, so the load and clear run
    # tag-only (self None).
    if 'AlarmDefsJson' in _restored:
        try:
            if alarm_definitions():
                alarm_editor_load(None, 0)
            else:
                _alarm_editor_clear(None)
        except:
            pass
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
    # caught the first cut blocking it: the app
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
    for _ev in sorted(evs):
        # HUNT-890: annotated events carry a third
        # style member; the marks record reads the
        # second and label only.
        e, lbl = _ev[0], _ev[1]
        col = _MARK_COL_FOR.get(lbl, 'notes')
        ts = elapsed_date(e)
        top = [ts] + [None] * (len(MARK_COLS) - 1)
        top[idx[col]] = MARK_TOP
        bot = [ts] + [None] * (len(MARK_COLS) - 1)
        bot[idx[col]] = MARK_BOTTOM
        gap = [ts] + [None] * (len(MARK_COLS) - 1)
        rows += [top, bot, gap]
    return system.dataset.toDataSet(MARK_COLS, rows)


def _live_events(annotate=False, self=None):
    """The current roast's stamped events as (elapsed sec,
    label) pairs, charge first: the single source both marker
    representations read (the EventMarksDS dataset and the
    canvas charts' reference lines). HUNT-890: with
    annotate set (the chart wrappers only, never the
    marks dataset record), custom stamps carry their
    annotation label and style as a third tuple member
    and shown Fan and Heat presses join from the
    EventsLog stepper rows with theirs. At the shipped
    defaults the annotated list draws exactly the old
    chart: Fan and Heat hidden, custom labels the
    upper case names in the theme amber."""
    members = ['StartTime', 'State', 'TurningPointElapsedSec']
    for stem, _lbl in MARK_EVENTS[1:]:
        members.append(stem + 'ElapsedSec')
    for i in (1, 2, 3, 4):
        members += ['CustomEvent%dElapsedSec' % i,
                    'CustomEvent%dName' % i]
        if annotate:
            members.append('CustomEvent%dTempF' % i)
    vals = read_members(members)
    anno = {}
    ror_samples = []
    if annotate:
        for kind in ANNO_KINDS:
            anno[kind] = anno_settings(kind)
        if anno['Fan']['show'] or anno['Heat']['show'] \
                or anno['Custom']['template'].strip():
            # HUNT-914: RoR recomputes from the
            # stored temps, the detail read, instead
            # of the stored rate_of_rise_f column,
            # whose 0.0 sentinel for not yet
            # computable printed as a real RoR 0.
            try:
                ds = system.tag.readBlocking(
                    [CURVE_SAMPLES])[0].value
                _pts = []
                if ds is not None:
                    for r in range(ds.rowCount):
                        _t = ds.getValueAt(
                            r, 't_offset_sec')
                        _bt = _live_bt(ds.getValueAt(
                            r, 'bean_temp_f'))
                        if _finite(_t) \
                                and _bt is not None:
                            _pts.append(
                                (float(_t), _bt))
                _pts.sort(key=lambda q: q[0])
                ror_samples = anno_ror_samples(
                    compute_ror_series(
                        _pts, ror_params(),
                        offline=True))
            except:
                ror_samples = []
    fc = vals.get('FirstCrackStartElapsedSec')
    fc = fc if fc is not None and fc >= 0 else None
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
                # HUNT-965: Custom show off drops
                # the line and label, the Fan and
                # Heat rule. HUNT-890 made
                # visibility per kind; the label
                # only Custom behavior was the
                # anno_style label_visible side
                # effect, not a documented intent.
                # The marks record (annotate off)
                # keeps the stamp.
                if annotate and \
                        not anno['Custom']['show']:
                    continue
                if annotate:
                    ctx = {'kind': 'Custom',
                           'value': None,
                           'descr': nm,
                           'bt': vals[
                               'CustomEvent%dTempF'
                               % i],
                           'ror': _anno_ror_at(
                               ror_samples, e),
                           't': int(e), 'fc': fc}
                    evs.append((int(e), anno_label(
                        'Custom', anno['Custom'], ctx),
                        anno_style('Custom',
                                   anno['Custom'],
                                   self)))
                else:
                    evs.append((int(e), nm.upper()))
        if annotate and (anno['Fan']['show']
                         or anno['Heat']['show']):
            try:
                log = system.tag.readBlocking(
                    [EVENTS_LOG])[0].value
            except:
                log = None
            if log is not None:
                for r in range(log.rowCount):
                    if log.getValueAt(r, 'kind') \
                            != 'stepper':
                        continue
                    kind = log.getValueAt(r, 'label')
                    if kind not in ('Fan', 'Heat') \
                            or not anno[kind]['show']:
                        continue
                    t = log.getValueAt(
                        r, 'elapsedSec')
                    if not _finite(t) or float(t) < 0:
                        continue
                    level = log.getValueAt(
                        r, kind.lower())
                    ctx = {'kind': kind,
                           'value': level,
                           'descr': anno_default_label(
                               kind, level, ''),
                           'bt': log.getValueAt(
                               r, 'tempF'),
                           'ror': _anno_ror_at(
                               ror_samples, t),
                           't': float(t), 'fc': fc}
                    evs.append((float(t), anno_label(
                        kind, anno[kind], ctx),
                        anno_style(kind, anno[kind],
                                   self)))
    return evs


def build_marks():
    """Rebuild EventMarksDS from the stamped event tags, as a
    column-per-event marker dataset (marks_dataset). Kept as
    the marker record of the roast (the verification suite
    asserts it); the canvas charts render the same events from
    event_reference_lines instead."""
    ds = marks_dataset(_live_events())
    system.tag.writeBlocking([MARKS_DS], [ds])


# ------------------------------------------- event annotations
# HUNT-890 (round 106): Artisan special event
# annotations in Roastery shape. Artisan keeps
# one format string and one visibility per event
# type E1..E4 plus a color, marker, line
# thickness and alpha per type (canvas.py
# specialeventannotations and friends), parsed
# by parseSpecialeventannotation for the
# foreground, background and preview branches.
# Roastery has three special event kinds: Fan
# presses, Heat presses and custom stamps. The
# template syntax keeps Artisan's ~fields, its
# conditional sections (single quotes before FC
# start, double quotes after, backticks inside
# 90 s before) and its nominal value maps
# ({7High|5Mid}), and adds {placeholder} aliases
# ({value}, {BT}, {RoR}, {time}, {DTR}) because
# they read plainer in a phone text field. The
# single SR800 probe has no ET, so ~Y1, ~R1,
# {ET} and {ETRoR} read '--', named in Settings,
# never fabricated. Math suffixes (~E*10) are
# computed directly, never evaluated. An empty
# template is the shipped label, so the default
# chart is byte for byte the old one. Rendered
# labels cap at ANNO_LABEL_MAX characters and
# still pass the _ref_items clearance rule, so
# a long template drops crowded labels instead
# of printing overlapping text at 320 px.

def anno_template_error(text):
    """Why a template refuses, or None when it
    stands: text, at most ANNO_TEMPLATE_MAX
    characters, no NUL, control character or
    unpaired surrogate. The editor, the backup
    validator and the reader share this rule."""
    if not isinstance(text, basestring):
        return 'the template is not text'
    if len(text) > ANNO_TEMPLATE_MAX:
        return ('the template is longer than %d '
                'characters' % ANNO_TEMPLATE_MAX)
    for i in range(len(text)):
        try:
            code = ord(text[i])
        except Exception:
            return 'the template has an invalid character'
        if code == 0 or code < 32 or code == 127 \
                or 0xD800 <= code <= 0xDFFF:
            return 'the template has an invalid character'
    return None


def anno_settings(kind):
    """One kind's annotation settings, sanitized:
    a junk template reads empty (the shipped
    label), Fan and Heat show only on an exact
    True while Custom hides only on an exact
    False (the defaults either way), and color,
    width and opacity outside their choice sets
    read the defaults."""
    out = {'template': '',
           'show': ANNO_DEFAULT_SHOW.get(kind, False),
           'color': 'default', 'width': 1.5,
           'opacity': 0.9}
    tags = ANNO_TAGS.get(kind)
    if not tags:
        return out
    try:
        vals = system.tag.readBlocking(
            [tags[f] for f in ('Template', 'Show',
                               'Color', 'Width',
                               'Opacity')])
        raw = dict((f, vals[i].value) for i, f in
                   enumerate(('Template', 'Show',
                              'Color', 'Width',
                              'Opacity')))
    except:
        return out
    if anno_template_error(raw['Template']) is None:
        out['template'] = raw['Template']
    if kind == 'Custom':
        out['show'] = raw['Show'] is not False
    else:
        out['show'] = raw['Show'] is True
    if raw['Color'] in ANNO_COLORS:
        out['color'] = raw['Color']
    for field, choices in (('width', ANNO_WIDTHS),
                           ('opacity',
                            ANNO_OPACITIES)):
        v = raw[field.capitalize()]
        if not isinstance(v, bool) \
                and _finite(v):
            for opt in choices:
                if float(v) == opt:
                    out[field] = opt
    return out


def anno_style(kind, settings, self=None):
    """The _ref_items style for one kind: the
    chosen literal hex, or the kind default
    (darkened Artisan blue for Fan, green for
    Heat, the theme marker amber for Custom so
    the shipped custom label is unchanged), the
    line width, the opacity, and whether the
    label may print at all."""
    color = settings['color']
    if color == 'default':
        color = ANNO_DEFAULT_COLOR.get(
            kind) or mark_color(self)
    return {'color': color,
            'width': settings['width'],
            'opacity': settings['opacity'],
            'label_visible': settings['show']}


def _anno_num(v, places=1):
    """A template number: trimmed decimal, '--'
    for a missing or non-finite value."""
    if isinstance(v, bool) or not _finite(v):
        return '--'
    text = ('%%.%df' % places) % float(v)
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def _anno_mmss(sec):
    """Elapsed seconds as m:ss, '*' when the
    anchor event is not stamped (Artisan's
    missing mark for the FC relative fields)."""
    if isinstance(sec, bool) or not _finite(sec):
        return '*'
    sec = int(round(float(sec)))
    sign = '-' if sec < 0 else ''
    sec = abs(sec)
    return '%s%d:%02d' % (sign, sec / 60, sec % 60)


def _anno_fields(ctx):
    """The substitution table for one event, as
    (text fields, numeric fields). ctx carries
    kind, value, descr, bt, ror, t and fc (the
    FC start second or None). ET fields are
    '--': one probe, nothing invented."""
    t = ctx.get('t')
    fc = ctx.get('fc')
    have_t = _finite(t) and not isinstance(t, bool)
    have_fc = _finite(fc) \
        and not isinstance(fc, bool)
    post = have_t and have_fc and float(t) > float(fc)
    dtr = 0.0
    if post and float(t) > 0:
        dtr = 100.0 * (float(t) - float(fc)) \
            / float(t)
    dfcs = (float(t) - float(fc)) \
        if have_t and have_fc else None
    prefcs = (float(fc) - float(t)) \
        if have_t and have_fc \
        and float(t) < float(fc) else None
    value = ctx.get('value')
    # HUNT-914 (round 107): plug honesty. The BT
    # plug reads through _live_bt, so the 0 F
    # dead probe sentinel, a spike and junk text
    # dash instead of printing; a Fan or Heat
    # level outside the 1 to 9 house band (a
    # stored 99) dashes instead of naming a level
    # the roaster does not have; a non-finite or
    # bool RoR dashes. Every ctx producer (live,
    # detail, preview) shares this one door.
    bt = _live_bt(ctx.get('bt'))
    if isinstance(value, bool) \
            or not _finite(value) \
            or not 1.0 <= float(value) <= 9.0:
        value = None
    ror = ctx.get('ror')
    if isinstance(ror, bool) or not _finite(ror):
        ror = None
    deg = u'\u00b0'
    text = {
        'E': _anno_num(value, 0),
        'Y1': '--',
        'Y2': _anno_num(bt, 0),
        'DESCR': _text(ctx.get('descr')),
        'TYPE': _text(ctx.get('kind')),
        'SLDRUNIT': '',
        'DCHARGE_MS': _anno_mmss(t),
        'DFCS_MS': _anno_mmss(dfcs),
        'DCHARGE': _anno_num(t, 0),
        'DFCS': _anno_num(dfcs, 0)
            if dfcs is not None else '*',
        'PREFCS_MS': _anno_mmss(prefcs),
        'PREFCS': _anno_num(prefcs, 0)
            if prefcs is not None else '*',
        'DTR': _anno_num(dtr, 1),
        'MODE': 'F',
        'DEGMODE': deg + 'F',
        'DEGMIN': deg + 'F/min',
        'DEG': deg,
        'R1DEGMIN': '--',
        'R2DEGMIN': (_anno_num(ror, 1) + deg
                     + 'F/min')
            if _finite(ror) else '--',
        'R1': '--',
        'R2': _anno_num(ror, 1),
        'SQUOT': "'",
        'QUOT': '"',
        'VALUE': _anno_num(value, 0),
        'BT': _anno_num(bt, 0),
        'ET': '--',
        'ROR': _anno_num(ror, 1),
        'ETROR': '--',
        'TIME': _anno_mmss(t),
        'SEC': _anno_num(t, 0),
        'NAME': _text(ctx.get('descr')),
    }
    numeric = {'E': value, 'VALUE': value,
               'Y2': bt, 'BT': bt, 'R2': ror,
               'ROR': ror, 'DCHARGE': t,
               'SEC': t, 'DFCS': dfcs,
               'PREFCS': prefcs, 'DTR': dtr}
    return text, numeric, post, have_t, have_fc


def render_anno(template, ctx):
    """One event label from a template (pure).
    Conditional sections, nominal maps,
    {placeholder} and ~field substitutions with
    optional math suffixes, in Artisan's order.
    Unknown fields stay literal so a typo shows
    in the Settings preview instead of vanishing.
    The result strips and caps at ANNO_LABEL_MAX
    characters with a two dot tail.

    HUNT-910 (round 107): three rescans fixed in
    this one renderer. Inserted field text is
    protected, so a custom name of ~BT printed
    through {descr} stays ~BT instead of
    rescanning into the bean temp (and a name
    carrying ~descr or braces stays literal);
    nominal map words are template authored and
    still expand, so {7~E} keeps working.
    Conditional sections run as Artisan's three
    sequential passes (single quotes, then
    double, then backticks) instead of one mixed
    scan, so nested sections resolve the way
    Artisan resolves them, and an empty section
    (two quotes with nothing between) stays
    literal, the Artisan nonempty rule. A math
    suffix with a second dot (~E*1.2.3) is junk:
    the whole suffix stays literal instead of
    printing 8.4.3."""
    if not isinstance(template, basestring):
        return ''
    text, numeric, post, have_t, have_fc = \
        _anno_fields(ctx)
    t = ctx.get('t')
    fc = ctx.get('fc')
    fcs_window = have_t and have_fc and not post \
        and float(fc) - float(t) < 90
    out = template.replace('\n', '').replace(
        '\r', '')
    # Conditional sections: three sequential
    # passes, Artisan order and delimiters.
    for delim, show in (("'", not post),
                        ('"', post),
                        ('`', fcs_window)):
        kept = []
        i = 0
        while i < len(out):
            if out[i] == delim:
                j = out.find(delim, i + 1)
                if j > i + 1:
                    if show:
                        kept.append(out[i + 1:j])
                    i = j + 1
                    continue
            kept.append(out[i])
            i += 1
        out = u''.join(kept)
    # Segments: (text, protected). Placeholder
    # field values are protected data; nominal
    # map words are authored template and stay
    # open to the ~field pass.
    segs = []
    kept = []
    i = 0
    while i < len(out):
        if out[i] == '{':
            j = out.find('}', i + 1)
            if j > i:
                inner = out[i + 1:j]
                name = inner.strip().upper()
                if name in text and '|' not in inner:
                    if kept:
                        segs.append((u''.join(kept),
                                     False))
                        kept = []
                    segs.append((text[name], True))
                    i = j + 1
                    continue
                entries = inner.split('|')
                nominal = []
                ok = len(entries) > 0
                for entry in entries:
                    k = 0
                    while k < len(entry) \
                            and entry[k].isdigit():
                        k += 1
                    if k == 0 or k == len(entry):
                        ok = False
                        break
                    nominal.append(
                        (entry[:k], entry[k:]))
                if ok:
                    repl = ''
                    for num, word in nominal:
                        if num == text['E']:
                            repl = word
                            break
                    kept.append(repl)
                    i = j + 1
                    continue
        kept.append(out[i])
        i += 1
    if kept:
        segs.append((u''.join(kept), False))
    # ~fields, longest name first so ~R2degmin
    # wins over ~R2, with an optional math suffix
    # on numeric fields (Artisan ~E*10). Protected
    # segments pass through untouched.
    names = sorted(text.keys(),
                   key=lambda n: -len(n))
    parts = []
    for seg, protected in segs:
        if protected:
            parts.append(seg)
            continue
        kept = []
        i = 0
        while i < len(seg):
            if seg[i] == '~':
                hit = None
                for name in names:
                    part = seg[i + 1:
                               i + 1 + len(name)]
                    if part.upper() == name:
                        hit = name
                        break
                if hit is not None:
                    j = i + 1 + len(hit)
                    repl = text[hit]
                    if hit in numeric \
                            and j < len(seg) \
                            and seg[j] in '/*+-':
                        k = j + 1
                        seen_digit = False
                        dots = 0
                        while k < len(seg) and (
                                seg[k].isdigit()
                                or seg[k] == '.'):
                            seen_digit = \
                                seen_digit or \
                                seg[k].isdigit()
                            if seg[k] == '.':
                                dots += 1
                            k += 1
                        if seen_digit and dots > 1:
                            # Junk math: keep the
                            # suffix literal so the
                            # typo shows.
                            repl = repl + seg[j:k]
                            j = k
                        elif seen_digit:
                            base = numeric[hit]
                            operand = float(
                                seg[j + 1:k])
                            if isinstance(
                                    base, bool) \
                                    or not _finite(
                                        base) \
                                    or (seg[j] == '/'
                                        and operand
                                        == 0):
                                repl = '--'
                            else:
                                if seg[j] == '*':
                                    val = float(
                                        base) \
                                        * operand
                                elif seg[j] == '/':
                                    val = float(
                                        base) \
                                        / operand
                                elif seg[j] == '+':
                                    val = float(
                                        base) \
                                        + operand
                                else:
                                    val = float(
                                        base) \
                                        - operand
                                repl = _anno_num(
                                    val, 1)
                            j = k
                    kept.append(repl)
                    i = j
                    continue
            kept.append(seg[i])
            i += 1
        parts.append(u''.join(kept))
    out = u''.join(parts).strip()
    if len(out) > ANNO_LABEL_MAX:
        out = out[:ANNO_LABEL_MAX - 2] + '..'
    return out


def anno_default_label(kind, value, descr):
    """The shipped label for one special event:
    FAN 6, HEAT 6, or the custom name upper
    case with the CUSTOM fallback."""
    if kind in ('Fan', 'Heat'):
        return ('%s %s' % (kind.upper(),
                           _anno_num(value, 0)))
    return (_text(descr).strip() or 'CUSTOM').upper()


def anno_label(kind, settings, ctx):
    """The label one event prints: the rendered
    template, or the shipped label when the
    template is empty. A template that renders
    empty prints nothing (the line stays)."""
    if not settings['template'].strip():
        return anno_default_label(
            kind, ctx.get('value'),
            ctx.get('descr'))
    return render_anno(settings['template'], ctx)


def anno_preview(kind, template=None):
    """The Settings preview label (Artisan's
    preview branch): plug values at 5:40, BT
    340 F, RoR 33.4, just past FC start, so
    conditional sections and DTR read the way
    they will mid roast."""
    if template is None:
        template = anno_settings(kind)['template']
    ctx = {'kind': kind,
           'value': {'Fan': 7, 'Heat': 6}.get(kind),
           'descr': 'Custom' if kind == 'Custom'
                    else '%s %d' % (
                        kind,
                        {'Fan': 7, 'Heat': 6}[kind]),
           'bt': 340.0, 'ror': 33.4, 't': 340,
           'fc': 299}
    if not isinstance(template, basestring) \
            or not template.strip():
        return anno_default_label(
            kind, ctx['value'], ctx['descr'])
    if anno_template_error(template) is not None:
        return '(template refused)'
    return render_anno(template, ctx) or '(blank)'


def anno_preview_pre(kind, template=None):
    """The pre-FC Settings preview (HUNT-911,
    round 107): plug values at 4:00, BT 320 F,
    RoR 28.5, 59 s before FC start, inside the
    backtick window. Artisan previews both sides
    of FC; with only the post-FC preview a
    single-quoted or backtick section, and
    ~preFCs_ms, rendered invisible in Settings
    and a typo there never showed."""
    if template is None:
        template = anno_settings(kind)['template']
    ctx = {'kind': kind,
           'value': {'Fan': 7, 'Heat': 6}.get(kind),
           'descr': 'Custom' if kind == 'Custom'
                    else '%s %d' % (
                        kind,
                        {'Fan': 7, 'Heat': 6}[kind]),
           'bt': 320.0, 'ror': 28.5, 't': 240,
           'fc': 299}
    if not isinstance(template, basestring) \
            or not template.strip():
        return anno_default_label(
            kind, ctx['value'], ctx['descr'])
    if anno_template_error(template) is not None:
        return '(template refused)'
    return render_anno(template, ctx) or '(blank)'


def anno_preview_text(kind, value=None):
    """Binding transform for the Settings preview
    labels; value is the raw template tag. Both
    previews print, post-FC first (the shipped
    line) then pre-FC, so conditional sections
    on either side of FC start show."""
    return ('Preview: ' + anno_preview(kind, value)
            + ' | pre-FC: '
            + anno_preview_pre(kind, value))


def anno_template_submit(self, kind, value):
    """Settings template edit (HUNT-890): the
    fields bind read only and edits land here,
    the custom_name_submit shape. A refused
    template toasts, names itself on the section
    note and writes nothing, so the field
    reverts to the standing template."""
    text = value if isinstance(
        value, basestring) else ''
    err = anno_template_error(text)
    if kind not in ANNO_KINDS or err is not None:
        msg = ('%s annotation template refused: '
               '%s; nothing changed.'
               % (kind, err or 'unknown kind'))
        try:
            self.view.custom.annoNote = msg
        except:
            pass
        show_toast(self, msg, 'warning')
        return False
    try:
        system.tag.writeBlocking(
            [ANNO_TAGS[kind]['Template']], [text])
    except:
        return False
    try:
        self.view.custom.annoNote = ''
    except:
        pass
    return True


def anno_reset(self):
    """Reset annotations button: every kind back
    to the shipped defaults in one write."""
    paths = []
    values = []
    for kind in ANNO_KINDS:
        tags = ANNO_TAGS[kind]
        paths += [tags['Template'], tags['Show'],
                  tags['Color'], tags['Width'],
                  tags['Opacity']]
        values += ['', ANNO_DEFAULT_SHOW[kind],
                   'default', 1.5, 0.9]
    try:
        system.tag.writeBlocking(paths, values)
    except:
        return False
    try:
        self.view.custom.annoNote = ''
    except:
        pass
    show_toast(self, 'Event annotations reset to '
               'normal.', 'success')
    return True


# ------------------------------------------------- BT label and axis
# HUNT-905 (round 107): Artisan BTname rename
# (curves.py renameBTLine: strip, empty reads
# BT) plus the temp axis range. The single
# SR800 probe has no ET, so there is no ET
# label here and nothing fabricates one. The
# label is a display name only: alarm sources,
# plotter variables and .alog keys stay BT.
# Every chart axis title, legend series name,
# main tile and analyzer caption binds the
# BtLabel tag through bt_label_text, so junk
# on the tag reads BT everywhere at once and a
# Settings edit redraws live (spiked: canvas
# title text, series label and yAxis min/max
# update in an open session, no remount). The
# compare chart takes the label live too but
# keeps its fixed 120 to 490 mount-only axis
# whatever range is set (HUNT-753, HUNT-925).
# HUNT-926: the generated captions that name
# the probe (compare caption and metrics,
# segment summary, suggestion text) and the
# similarity and compare offset captions read
# the same label, so a rename reaches every
# surface that prints it.

def bt_label_error(text):
    """Why a BT label refuses, or None when it
    stands: text in canonical stripped form, 1
    to BT_LABEL_MAX characters, letters, numbers,
    spaces, hyphens and underscores only, with
    at least one letter or number. The editor,
    the backup validator and the reader share
    this rule, so a label that could break the
    320 px legend or carry control characters
    never lands."""
    if not isinstance(text, basestring):
        return 'the label is not text'
    if text != text.strip():
        return 'the label has edge spaces'
    if not text:
        return 'the label is empty'
    if len(text) > BT_LABEL_MAX:
        return ('the label is longer than %d '
                'characters' % BT_LABEL_MAX)
    has_alnum = False
    for i in range(len(text)):
        try:
            ch = text[i]
            code = ord(ch)
        except Exception:
            return 'the label has an invalid character'
        if (48 <= code <= 57 or 65 <= code <= 90
                or 97 <= code <= 122):
            has_alnum = True
        elif ch not in (' ', '-', '_'):
            return ('the label may use letters, '
                    'numbers, spaces, hyphens and '
                    'underscores only')
    if not has_alnum:
        return 'the label needs a letter or number'
    return None


def bt_label(value=None):
    """The standing BT label, sanitized: a valid
    stored label stands stripped, anything else
    (junk, empty, non-text, unreadable tag)
    reads BT, the Artisan empty rule."""
    if value is None:
        try:
            value = system.tag.readBlocking(
                [BT_LABEL_TAG])[0].value
        except:
            return 'BT'
    if isinstance(value, basestring):
        text = value.strip()
        if bt_label_error(text) is None:
            return text
    return 'BT'


def bt_label_text(value, prefix='', suffix=''):
    """Binding transform for axis titles, legend
    series names, tiles and captions: the
    sanitized label between the builder literal
    prefix and suffix (Background BT, A BT, BT
    (deg F))."""
    pre = prefix if isinstance(
        prefix, basestring) else ''
    suf = suffix if isinstance(
        suffix, basestring) else ''
    return pre + bt_label(value) + suf


def _bt_axis_pair(minv, maxv):
    """A validated BT axis range as (min, max)
    floats, or None: both finite numbers (bool
    and text refuse, the house door), min inside
    BT_AXIS_MIN_RANGE, max inside
    BT_AXIS_MAX_RANGE, span at least
    BT_AXIS_SPAN_MIN so the curve never renders
    into a sliver or an inverted axis."""
    for v in (minv, maxv):
        if isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not _finite(v):
            return None
    lo = float(minv)
    hi = float(maxv)
    if lo < BT_AXIS_MIN_RANGE[0] \
            or lo > BT_AXIS_MIN_RANGE[1] \
            or hi < BT_AXIS_MAX_RANGE[0] \
            or hi > BT_AXIS_MAX_RANGE[1] \
            or hi - lo < BT_AXIS_SPAN_MIN:
        return None
    return (lo, hi)


def _bt_axis_standing():
    """The raw stored axis pair, (None, None)
    when unreadable. The backup validator merges
    against this, never against the defaults, so
    a partial file over junk standing tags
    refuses instead of landing half a range."""
    try:
        vals = system.tag.readBlocking(
            [BT_AXIS_MIN_TAG, BT_AXIS_MAX_TAG])
        return (vals[0].value, vals[1].value)
    except:
        return (None, None)


def bt_axis_pair():
    """The standing BT axis range: the stored
    pair when it validates, else the shipped
    150 to 520 F defaults, so junk on either
    tag can never invert or collapse the axis."""
    pair = _bt_axis_pair(*_bt_axis_standing())
    if pair is None:
        return (BT_AXIS_MIN_DEFAULT,
                BT_AXIS_MAX_DEFAULT)
    return pair


def bt_axis_bound(which, value=None):
    """Binding transform for the chart yAxis min
    and max: the validated standing bound. The
    bound tag value rides in as value, but the
    pair validates whole, so one junk tag reads
    the default pair on both sides. The top rounds up
    to the next 50, so its label never sits on the
    one below it."""
    pair = bt_axis_pair()
    if which == 'min':
        return pair[0]
    return -(-float(pair[1]) // 50.0) * 50.0


def _bt_axis_note(self, msg):
    try:
        self.view.custom.btAxisNote = msg
    except:
        pass


def bt_label_submit(self, value):
    """Settings BT label edit (HUNT-905): the
    field binds read only and edits land here,
    the anno_template_submit shape. Empty resets
    to BT, the Artisan rule; a refused label
    toasts, names itself on the section note and
    writes nothing, so the field reverts."""
    # HUNT-927 (round 108): non-text junk (True,
    # 123, None, a container) coerced to empty
    # and reset the label to BT, a write the
    # editor never asked for. Only empty or
    # whitespace TEXT resets, the Artisan rule;
    # anything else refuses by name and writes
    # nothing.
    if not isinstance(value, basestring):
        msg = ('Bean temp label refused: the label is '
               'not text; nothing changed.')
        _bt_axis_note(self, msg)
        show_toast(self, msg, 'warning')
        return False
    text = value.strip()
    if not text:
        text = 'BT'
    err = bt_label_error(text)
    if err is not None:
        msg = ('Bean temp label refused: %s; '
               'nothing changed.' % err)
        _bt_axis_note(self, msg)
        show_toast(self, msg, 'warning')
        return False
    try:
        system.tag.writeBlocking(
            [BT_LABEL_TAG], [text])
    except:
        return False
    _bt_axis_note(self, '')
    return True


def _axis_refresh():
    """HUNT-925: an axis edit rebuilds the live
    curve dataset so the phase bands fill to
    the new axis max at once, instead of
    standing at the old top (or gapping past a
    lowered max) until the next temp tick.
    HUNT-954: the staged detail restages too,
    and RoR axis edits refresh the same way.
    The plotter k/o columns and the phase
    bands are baked into both datasets, so an
    axis edit that only moved the chart bounds
    left them mapped to the old axis until the
    next rebuild or restage. A refresh fault
    costs the refresh, never the axis edit
    that already landed."""
    try:
        build_live_curve()
    except:
        pass
    try:
        import roastery.batches as _batches
        _batches.detail_refresh_broadcast()
    except:
        pass


def bt_axis_submit(self, which, value):
    """Settings BT axis bound edit (HUNT-905):
    one bound at a time, validated against the
    standing other bound. Junk, out of range and
    span refusals toast, name themselves on the
    section note and write nothing."""
    standing = _bt_axis_standing()
    pair = _bt_axis_pair(
        value if which == 'min' else standing[0],
        value if which == 'max' else standing[1])
    if which not in ('min', 'max') or pair is None:
        msg = ('Bean temp axis %s refused: the range '
               'must span at least %g F with min '
               '%g to %g and max %g to %g; '
               'nothing changed.'
               % (which, BT_AXIS_SPAN_MIN,
                  BT_AXIS_MIN_RANGE[0],
                  BT_AXIS_MIN_RANGE[1],
                  BT_AXIS_MAX_RANGE[0],
                  BT_AXIS_MAX_RANGE[1]))
        _bt_axis_note(self, msg)
        show_toast(self, msg, 'warning')
        return False
    tag = BT_AXIS_MIN_TAG if which == 'min' \
        else BT_AXIS_MAX_TAG
    try:
        system.tag.writeBlocking(
            [tag], [float(value)])
    except:
        return False
    _bt_axis_note(self, '')
    _axis_refresh()
    return True


# Shipped values for each group on the Advanced tab. Keep
# them equal to the tag defaults. The groups not listed here
# have their own reset function.
SETTINGS_GROUP_DEFAULTS = {
    'ror': [('CurrentBatch/RoRDeltaSpanSec', 20),
            ('CurrentBatch/RoRCurveFilter', 1),
            ('CurrentBatch/RoRDeltaFilter', 3),
            ('CurrentBatch/RoRSmoothSpikes', True),
            ('CurrentBatch/RoRPolyfit', False),
            ('CurrentBatch/RoROptimalSmoothing', False),
            ('CurrentBatch/RoRClipLowF', -18.0),
            ('CurrentBatch/RoRClipHighF', 81.0)],
    'lead': [('CurrentBatch/ProjectionMode', 'Linear')],
    'smoothing': [('CurrentBatch/DisplaySmoothing', 0)],
    'prompts': [('PlaybackTriggerMode', 'Time'),
                ('PlaybackAidLeadSec', 30),
                ('PlaybackRampFan', False),
                ('PlaybackRampHeat', False),
                ('PlaybackRampLookaheadSec', 0)],
    'auc': [('CurrentBatch/AucBegin', 'TP'),
            ('CurrentBatch/AucBaseTempF', 212.0),
            ('CurrentBatch/AucBaseFromEvent', False),
            ('CurrentBatch/AucTargetFMin', 1152.0),
            ('CurrentBatch/AucGuideEnabled', True),
            ('AucTargetFromBg', False),
            ('AucLcdDelta', False),
            ('AucShowArea', False)],
    'lines': [('CurrentBatch/DispBtWidth', 3),
              ('CurrentBatch/DispBtStyle', 'solid'),
              ('CurrentBatch/DispRorWidth', 2),
              ('CurrentBatch/DispRorStyle', 'solid'),
              ('CurrentBatch/DispGhostWidth', 2),
              ('CurrentBatch/DispGhostStyle', 'solid'),
              ('CurrentBatch/DispMarkerSize', 4),
              ('CurrentBatch/DispAxisFormat', 'm:ss'),
              ('CurrentBatch/CompareAlignEvent', 'charge'),
              ('CurrentBatch/DispRorFill', False),
              ('ShowTimeGuide', True),
              ('LcdDecimalPlaces', False)]}


def settings_group_reset(self, group):
    """Reset to defaults for one Advanced group: write the
    shipped values, then redraw the charts."""
    pairs = SETTINGS_GROUP_DEFAULTS[group]
    system.tag.writeBlocking(
        ['[default]Roastery/' + p for p, _v in pairs],
        [v for _p, v in pairs])
    _axis_refresh()
    try:
        ror = read_members(['RateOfRiseF'])['RateOfRiseF']
        ror = float(ror) if _finite(ror) else None
        update_ror_display(ror)
        update_live_auc(ror)
    except:
        pass
    show_toast(self, 'Reset to defaults.', 'success')


def bt_axis_reset(self):
    """Reset button: label BT and the shipped
    150 to 520 F axis in one write."""
    try:
        system.tag.writeBlocking(
            [BT_LABEL_TAG, BT_AXIS_MIN_TAG,
             BT_AXIS_MAX_TAG],
            ['BT', BT_AXIS_MIN_DEFAULT,
             BT_AXIS_MAX_DEFAULT])
    except:
        return False
    _bt_axis_note(self, '')
    _axis_refresh()
    show_toast(self, 'Bean temp label and axis reset to '
               'normal.', 'success')
    return True



# --------------------------------------- RoR axis range
# HUNT-934 (round 109): Artisan delta axis
# (axis.py zlimit_min, zlimit, autodeltaxBT;
# main.py calcAutoDeltaAxis, calcAutoDelta and
# autoAdjustAxis), BT RoR only because there
# is one probe. Manual defaults are the
# shipped 0 to 47 F/min. Auto adjusts only
# the max: int(max drawn BT RoR from Charge
# on) + 1, ghost RoR included on the roast
# chart, the saved curve on the detail chart.
# While a roast is live the auto max pins to
# 47, Artisan recording behavior, so the axis
# never moves mid-roast. Editing the max by
# hand turns auto off, the Artisan
# zlimitChanged rule; editing the min leaves
# auto on, the zlimitMinChanged rule. Junk
# on the tags reads manual 0 to 47, so a bad
# pair can never invert or collapse the axis.

def _ror_axis_pair(minv, maxv):
    """A validated RoR axis range as (min, max)
    floats, or None: both finite numbers (bool
    and text refuse, the house door), min
    inside ROR_AXIS_MIN_RANGE, max inside
    ROR_AXIS_MAX_RANGE, span at least
    ROR_AXIS_SPAN_MIN."""
    for v in (minv, maxv):
        if isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not _finite(v):
            return None
    lo = float(minv)
    hi = float(maxv)
    if lo < ROR_AXIS_MIN_RANGE[0] \
            or lo > ROR_AXIS_MIN_RANGE[1] \
            or hi < ROR_AXIS_MAX_RANGE[0] \
            or hi > ROR_AXIS_MAX_RANGE[1] \
            or hi - lo < ROR_AXIS_SPAN_MIN:
        return None
    return (lo, hi)


def _ror_axis_standing():
    """The raw stored (auto, min, max),
    (None, None, None) when unreadable. The
    backup validator merges against this,
    never against the defaults, the BtAxis
    rule."""
    try:
        vals = system.tag.readBlocking(
            [ROR_AXIS_AUTO_TAG, ROR_AXIS_MIN_TAG,
             ROR_AXIS_MAX_TAG])
        return (vals[0].value, vals[1].value,
                vals[2].value)
    except:
        return (None, None, None)


def ror_axis_settings():
    """The standing RoR axis settings as
    (auto, min, max): auto only when the tag
    holds the bool True, the pair when it
    validates, else the shipped manual 0 to
    47. A junk pair also reads manual, so the
    chart never fits against a range the
    editor would refuse."""
    auto, minv, maxv = _ror_axis_standing()
    pair = _ror_axis_pair(minv, maxv)
    if pair is None:
        return (False, ROR_AXIS_MIN_DEFAULT,
                ROR_AXIS_MAX_DEFAULT)
    return (auto is True, pair[0], pair[1])


def _ror_axis_dmax(chart, detail_ds=None):
    """The max drawn BT RoR from Charge on for
    one chart, or None: the live ror and ghost
    bgRor columns of LiveCurveDS for the roast
    chart (Artisan foreground plus background),
    the saved ror column of the detail view's own
    grid for the detail chart. Rows before Charge (t_sec
    under 0) never count, the calcAutoDelta
    window start; plan, phase and projection
    RoR never count, only measured BT RoR.
    Junk cells are skipped, never coerced."""
    if chart == 'detail':
        cols = ('ror',)
        ds = detail_ds
    else:
        cols = ('ror', 'bgRor')
        try:
            ds = system.tag.readBlocking(
                [LIVE_DS])[0].value
        except:
            return None
    if ds is None:
        return None
    best = None
    try:
        names = list(ds.columnNames)
    except:
        return None
    for col in cols:
        if col not in names or 't_sec' not in names:
            continue
        for i in range(ds.rowCount):
            try:
                t = ds.getValueAt(i, 't_sec')
                v = ds.getValueAt(i, col)
            except:
                continue
            if isinstance(t, bool) \
                    or isinstance(v, bool) \
                    or isinstance(t, basestring) \
                    or isinstance(v, basestring) \
                    or not _finite(t) \
                    or not _finite(v) \
                    or float(t) < 0:
                continue
            if best is None or float(v) > best:
                best = float(v)
    return best


def _ror_axis_fit(auto, lo, hi, chart, dmax):
    if not auto:
        return (lo, hi)
    floor = lo + ROR_AXIS_SPAN_MIN
    if chart != 'detail':
        try:
            state = read_members(['State'])['State']
        except:
            state = None
        if state in ('Roasting', 'Dropped',
                     'Cooling'):
            return (lo, max(floor,
                            ROR_AXIS_MAX_DEFAULT))
    if dmax is None:
        return (lo, max(floor,
                        ROR_AXIS_MAX_DEFAULT))
    fitted = float(int(dmax) + 1)
    return (lo, min(ROR_AXIS_MAX_RANGE[1],
                    max(floor, fitted)))


def ror_axis_pair(chart='roast', detail_ds=None):
    """The effective RoR axis range for one
    chart as (min, max). Manual reads the
    standing pair. Auto keeps the standing
    min and fits the max Artisan style,
    int(dmax) + 1, floored at min + span and
    capped at the editor max; no usable RoR
    and a live roast both read the shipped
    47 max (floored the same way), so turning
    auto on at Idle restores the shipped axis
    and the axis never moves mid-roast."""
    auto, lo, hi = ror_axis_settings()
    return _ror_axis_fit(
        auto, lo, hi, chart,
        _ror_axis_dmax(chart, detail_ds)
        if auto else None)


def ror_axis_pair_for(chart, pair_lists):
    """HUNT-956: the effective pair fitted from
    the points a producer is about to stage,
    not from the dataset it is replacing.
    pair_lists holds (t, value) iterables of
    the drawn RoR columns being staged (live
    ror plus shown ghost bgRor, or the detail
    ror); the dmax rule matches
    _ror_axis_dmax (Charge on, finite, junk
    skipped). The plotter k/o the producer
    bakes in then maps the axis the chart
    will draw for THIS curve under auto,
    where ror_axis_pair read the previous
    curve still standing in the dataset."""
    auto, lo, hi = ror_axis_settings()
    best = None
    if auto:
        for pairs in pair_lists or []:
            for t, v in pairs or []:
                if isinstance(t, bool) \
                        or isinstance(v, bool) \
                        or isinstance(
                            t, basestring) \
                        or isinstance(
                            v, basestring) \
                        or not _finite(t) \
                        or not _finite(v) \
                        or float(t) < 0:
                    continue
                if best is None \
                        or float(v) > best:
                    best = float(v)
    return _ror_axis_fit(auto, lo, hi, chart, best)


def ror_axis_bound(which, chart='roast',
                   value=None, detail_ds=None):
    """Binding transform for the chart RoR
    yAxis min and max: the effective bound
    for that chart. The trigger carries every
    axis tag plus the curve identity, so a
    junk pair, a repair edit, a mode flip or
    a new curve redraws both bounds in an
    open session, the HUNT-924 rule."""
    pair = ror_axis_pair(chart, detail_ds)
    return pair[0] if which == 'min' else pair[1]


def ror_axis_readout(value=None):
    """Settings readout line: the effective
    roast and detail ranges and the mode, so
    the fitted auto max is never a mystery
    number on the chart."""
    auto, lo, hi = ror_axis_settings()
    roast = ror_axis_pair('roast')
    detail = ror_axis_pair('detail')
    return ('Axis now: roast %g to %g, detail '
            '%g to %g F/min (%s).'
            % (roast[0], roast[1], detail[0],
               detail[1],
               'auto max' if auto else 'manual'))


def _ror_axis_note(self, msg):
    try:
        self.view.custom.rorAxisNote = msg
    except:
        pass


def ror_axis_submit(self, which, value):
    """Settings RoR axis bound edit: one bound
    at a time, validated against the standing
    other bound. Junk, out of range and span
    refusals toast, name themselves on the
    section note and write nothing, never
    clamp. A max edit also turns auto off in
    the same write, Artisan zlimitChanged; a
    min edit leaves auto as it stands."""
    standing = _ror_axis_standing()
    pair = _ror_axis_pair(
        value if which == 'min' else standing[1],
        value if which == 'max' else standing[2])
    if which not in ('min', 'max') or pair is None:
        msg = ('RoR axis %s refused: the range '
               'must span at least %g F/min with '
               'min %g to %g and max %g to %g; '
               'nothing changed.'
               % (which, ROR_AXIS_SPAN_MIN,
                  ROR_AXIS_MIN_RANGE[0],
                  ROR_AXIS_MIN_RANGE[1],
                  ROR_AXIS_MAX_RANGE[0],
                  ROR_AXIS_MAX_RANGE[1]))
        _ror_axis_note(self, msg)
        show_toast(self, msg, 'warning')
        return False
    tags = [ROR_AXIS_MIN_TAG if which == 'min'
            else ROR_AXIS_MAX_TAG]
    vals = [float(value)]
    if which == 'max':
        tags.append(ROR_AXIS_AUTO_TAG)
        vals.append(False)
    try:
        system.tag.writeBlocking(tags, vals)
    except:
        return False
    _ror_axis_note(self, '')
    _axis_refresh()
    return True


def ror_axis_auto_submit(self, value):
    """Settings RoR axis auto toggle: only a
    real bool lands; junk toasts, names
    itself and writes nothing."""
    if not isinstance(value, bool):
        msg = ('RoR axis auto refused: the '
               'toggle is not on or off; '
               'nothing changed.')
        _ror_axis_note(self, msg)
        show_toast(self, msg, 'warning')
        return False
    try:
        system.tag.writeBlocking(
            [ROR_AXIS_AUTO_TAG], [value])
    except:
        return False
    _ror_axis_note(self, '')
    _axis_refresh()
    return True


def ror_axis_reset(self):
    """Reset button: manual mode and the
    shipped 0 to 47 F/min axis in one write."""
    try:
        system.tag.writeBlocking(
            [ROR_AXIS_AUTO_TAG, ROR_AXIS_MIN_TAG,
             ROR_AXIS_MAX_TAG],
            [False, ROR_AXIS_MIN_DEFAULT,
             ROR_AXIS_MAX_DEFAULT])
    except:
        return False
    _ror_axis_note(self, '')
    _axis_refresh()
    show_toast(self, 'RoR axis reset to 0 to 47 F/min.',
               'success')
    return True



# --------------------------------------- symbolic channel functions
# HUNT-952 (round 110): BT and RoR symbolic
# functions, Artisan BTfunction and
# DeltaBTfunction. Artisan semantics
# (canvas.py:4667 and 4812, devices.py Symbolic
# Assignments, curves.py Rate of Rise Symbolic
# Assignments): both default empty, empty is
# identity; BTfunction evaluates per sample
# with x and Y2 the raw BT reading, before
# filtering, smoothing and recording, so the
# recorded channel is the transformed one;
# DeltaBTfunction evaluates with x and R2 the
# computed RoR, after compute_ror and before
# delta smoothing, and the RoR display limits
# read the transformed value. Offline,
# DeltaBTfunction reapplies whenever deltas
# recompute (util.py computeDeltas,
# roast_properties.py) while BTfunction only
# rewrites a loaded profile through the
# explicit Update profile button
# (main.py updateSymbolicETBT, where x reads
# -1, an Artisan quirk).
# Roastery design, deviations named in
# Settings: the functions shape the drawn BT
# and RoR curves on the roast and detail
# charts, live and saved alike, and nothing
# else. Stored samples, tiles, analyzer,
# alarms, AUC, phase step, event temps, ghost
# and compare keep raw probe values, so no
# surface claims a transformed reading as the
# measured one and clearing a function
# restores the shipped curve exactly. There
# is no Update profile rewrite and no
# ETfunction or DeltaETfunction (one probe).
# RoR derives from the transformed BT, the
# Artisan order, then DeltaBTfunction applies
# before the display gate and clip, so a
# scaled RoR can come back inside the limits.
# The math plotter reads the transformed BT
# and RoR as Y2 and R2, the recorded channel
# Artisan's plotter reads. Variables: x (the
# channel reading), Y2 (raw BT in the BT
# function, transformed BT in the RoR
# function), R2 (raw RoR in the BT function,
# pre-function RoR in the RoR function), t
# (charge-relative seconds), k and o (the
# axis map), pi, e, TEMPunit, the event
# indexes and dCHARGE style elapsed reads,
# shifts and indexes on t, Y2 and R2 over the
# raw series. HUNT-984: the ghost event
# indexes bCHARGE..bCOOL stand too, -1 when
# no ghost or no such ghost event is staged,
# the Artisan absent value; B2 and RB2 still
# refuse (a channel function shapes one
# channel, it does not read the ghost curve).
# ET, extra device, plotter slot, fan, heat,
# AUC and ambient variables refuse by name at
# the editor instead of gapping silently. Evaluation is
# the plotter safe evaluator, no eval; a
# sample that cannot evaluate gaps, values
# past the plotter cap gap, and the 300
# character Artisan eval limit caps the text.

_CHANFN_EVENTS = ('CHARGE', 'DRY', 'FCs', 'FCe',
                  'SCs', 'SCe', 'DROP', 'COOL')
_CHANFN_VARS = ('t', 'x', 'Y2', 'R2', 'k', 'o',
                'pi', 'e', 'TEMPunit') \
    + _CHANFN_EVENTS + tuple(
        'd' + _e for _e in _CHANFN_EVENTS) \
    + tuple('b' + _e for _e in _CHANFN_EVENTS)


def chanfn_error(text):
    """Why one symbolic function refuses, or
    None when it stands: canonical stripped
    text, empty (identity) or a parseable
    equation over the channel variables, at
    most 300 characters, no control
    characters. The editor, the backup
    validator and the reader share this rule,
    the bt_label_error shape."""
    if not isinstance(text, basestring):
        return 'the function is not text'
    if text != text.strip():
        return 'the function has edge spaces'
    if not text:
        return None
    if len(text) > 300:
        return ('the function is longer than 300 '
                'characters')
    for i in range(len(text)):
        try:
            code = ord(text[i])
        except Exception:
            return ('the function has an invalid '
                    'character')
        if (code < 32 and code != 9) or code == 127 \
                or 0xD800 <= code <= 0xDFFF:
            return ('the function has a control '
                    'character')
    if text.startswith('$') or text.startswith('#'):
        return ('$ and # are math plotter slot '
                'markers, not channel functions')
    if text.startswith('annotate('):
        return 'annotate() is not supported'
    if text.startswith('beans'):
        return 'beans is not supported'
    if text.startswith('{'):
        return ('{program} blocks are not '
                'supported (no arbitrary code)')
    try:
        tree = _plotter_parse(text)
    except _PlotterError:
        import sys as _sys
        return str(_sys.exc_info()[1])
    except Exception:
        return 'does not parse'
    for kind, name in _plotter_names(tree):
        if name not in _CHANFN_VARS:
            return ('%s is not available in a '
                    'channel function (single '
                    'probe; use x, Y2, R2, t, k, '
                    'o, event and b event '
                    'indexes)' % name)
        if kind in ('shift', 'index') \
                and name not in ('t', 'Y2', 'R2'):
            return ('%s shifted or indexed access '
                    'is not supported (use t, Y2 '
                    'or R2)' % name)
    return None


def _chanfn_raw():
    """The raw stored (BT, delta) function
    texts, (None, None) when unreadable."""
    try:
        vals = system.tag.readBlocking(
            [BT_FUNCTION_TAG,
             DELTA_BT_FUNCTION_TAG])
        return (vals[0].value, vals[1].value)
    except:
        return (None, None)


def chanfn_settings():
    """The standing (BT, delta) functions: a
    valid stored function stands stripped,
    anything else (junk, empty, non-text,
    unreadable tag) reads empty, identity, so
    junk on a tag can never bend the curve."""
    out = []
    for value in _chanfn_raw():
        text = value.strip() \
            if isinstance(value, basestring) else ''
        out.append(text if text
                   and chanfn_error(text) is None
                   else '')
    return (out[0], out[1])


_CHANFN_CACHE = {}
_CHANFN_LOCAL_VARS = ('t', 'x', 'Y2', 'R2', 'k',
                      'o', 'pi', 'e', 'TEMPunit')


def _chanfn_local(fn):
    """True when the function reads only per-sample
    local variables (HUNT-975): no shifts, indexes
    or event reads, so a sample's value cannot
    change when later samples append and a cached
    prefix stays true."""
    try:
        tree = _plotter_parse(fn)
    except:
        return False
    for kind, name in _plotter_names(tree):
        if kind != 'var' \
                or name not in _CHANFN_LOCAL_VARS:
            return False
    return True


def _chanfn_eval(fn, times, bt, ror, x_values,
                 events, chart, ghost_bt=None,
                 ghost_events=None):
    """One function over aligned sample lists
    through the plotter safe evaluator, as a
    float-or-None list. A fault returns None
    whole, so the caller keeps the identity
    curve instead of a half bent one.
    HUNT-975: a long legal function made every
    live rebuild seconds (a 294 char min() at
    601 samples). The compiled tree caches per
    text (_plotter_parse), and a local function
    (per-sample variables only) reuses its cached
    prefix: the live tick appends one sample and
    evaluates that sample, not the whole curve.
    The 300 char cap stands. A changed axis, a
    changed prefix sample or a non-local function
    evaluates whole, exactly as before."""
    try:
        bt_axis = bt_axis_pair()
        ror_axis = ror_axis_pair(chart)
        local = _chanfn_local(fn)
        key = (fn, chart, bt_axis, ror_axis)
        start = 0
        prefix = []
        if local:
            cached = _CHANFN_CACHE.get(key)
            if cached is not None:
                c_times, c_bt, c_ror, c_x, c_out = \
                    cached
                n0 = len(c_times)
                if len(times) < n0 \
                        and c_times[:len(times)] \
                        == list(times) \
                        and c_bt[:len(times)] \
                        == list(bt) \
                        and c_ror[:len(times)] \
                        == list(ror) \
                        and c_x[:len(times)] \
                        == list(x_values):
                    return list(c_out[:len(times)])
                if n0 <= len(times) \
                        and list(times[:n0]) == c_times \
                        and list(bt[:n0]) == c_bt \
                        and list(ror[:n0]) == c_ror \
                        and list(x_values[:n0]) == c_x:
                    start = n0
                    prefix = list(c_out)
                    if start == len(times):
                        return prefix
        drawn, _notes = plotter_series(
            [fn] + [''] * 8, times[start:],
            bt[start:], ror[start:],
            ghost_bt=ghost_bt,
            events=events or {},
            ghost_events=ghost_events or {},
            bt_axis=bt_axis,
            ror_axis=ror_axis,
            x_values=x_values[start:])
        out = prefix + list(drawn[0])
        if local:
            if len(_CHANFN_CACHE) >= 8 \
                    and key not in _CHANFN_CACHE:
                _CHANFN_CACHE.clear()
            _CHANFN_CACHE[key] = (
                list(times), list(bt), list(ror),
                list(x_values), list(out))
        return out
    except:
        return None


def cool_elapsed_sec():
    """The live Cool stamp in elapsed seconds, or
    None when unstamped or unreadable (HUNT-978).
    A missing tag on an older gateway reads
    unstamped, never a fault."""
    try:
        v = system.tag.readBlocking(
            [COOL_ELAPSED_TAG])[0].value
    except:
        return None
    if isinstance(v, bool) or not _finite(v) \
            or float(v) < 0:
        return None
    return float(v)


def _set_cool_elapsed(value):
    try:
        system.tag.writeBlocking(
            [COOL_ELAPSED_TAG], [float(value)])
    except:
        pass


def chanfn_bt(fn, times, bt, ror, events=None,
              chart='roast', ghost_bt=None,
              ghost_events=None):
    """The drawn BT list under BTfunction: x
    and Y2 read the raw BT, R2 the raw RoR.
    Empty or faulted reads the raw list
    exactly, the shipped curve."""
    if not fn:
        return list(bt)
    out = _chanfn_eval(fn, times, bt, ror, bt,
                       events, chart,
                       ghost_bt=ghost_bt,
                       ghost_events=ghost_events)
    return list(bt) if out is None else out


def chanfn_ror(fn, times, bt, ror, events=None,
               chart='roast', ghost_bt=None,
               ghost_events=None):
    """The drawn RoR list under
    DeltaBTfunction: x and R2 read the
    pre-function RoR, Y2 the BT the chart
    draws (transformed when BTfunction
    stands). Empty or faulted reads the
    pre-function list exactly."""
    if not fn:
        return list(ror)
    out = _chanfn_eval(fn, times, bt, ror, ror,
                       events, chart,
                       ghost_bt=ghost_bt,
                       ghost_events=ghost_events)
    return list(ror) if out is None else out


def chanfn_readout(value=None):
    """Settings readout line: the standing
    functions, or the stored junk named as
    reading identity, so a hand written bad
    tag is never a silent no-op."""
    parts = []
    for label, raw in zip(
            ('BT function', 'RoR function'),
            _chanfn_raw()):
        text = raw.strip() \
            if isinstance(raw, basestring) else ''
        if text and chanfn_error(text) is None:
            parts.append('%s: %s' % (label, text))
        elif text or (raw is not None
                      and not isinstance(
                          raw, basestring)):
            parts.append(
                '%s: stored value refused, reads '
                'as empty' % label)
        else:
            parts.append('%s: empty (same value)'
                         % label)
    return '. '.join(parts) + '.'


def _chanfn_note(self, msg):
    try:
        self.view.custom.chanfnNote = msg
    except:
        pass


def _chanfn_refresh():
    """A function edit redraws both charts at
    once: the live curve rebuilds and the
    detail pages restage, the plotter_submit
    shape. Layout never moves; only the drawn
    series values change, mid-roast included.
    A fault costs the refresh, never the edit
    that already landed."""
    try:
        build_live_curve()
    except:
        pass
    try:
        import roastery.batches as _batches
        _batches.detail_refresh_broadcast()
    except:
        pass


def chanfn_submit(self, which, value):
    """Settings symbolic function edit: the
    field binds read only and edits land
    here, the bt_label_submit shape. Empty
    clears to identity; a refused function
    toasts, names itself on the section note
    and writes nothing, so the field reverts
    to the standing function."""
    label = ('BT function' if which == 'bt'
             else 'RoR function')
    if which not in ('bt', 'delta') \
            or not isinstance(value, basestring):
        msg = ('%s refused: the function is not '
               'text; nothing changed.' % label)
        _chanfn_note(self, msg)
        show_toast(self, msg, 'warning')
        return False
    text = value.strip()
    err = chanfn_error(text)
    if err is not None:
        msg = ('%s refused: %s; nothing '
               'changed.' % (label, err))
        _chanfn_note(self, msg)
        show_toast(self, msg, 'warning')
        return False
    tag = BT_FUNCTION_TAG if which == 'bt' \
        else DELTA_BT_FUNCTION_TAG
    try:
        system.tag.writeBlocking([tag], [text])
    except:
        return False
    _chanfn_note(self, '')
    _chanfn_refresh()
    return True


def chanfn_reset(self):
    """Reset button: both functions empty,
    identity, the shipped chart, in one
    write."""
    try:
        system.tag.writeBlocking(
            [BT_FUNCTION_TAG,
             DELTA_BT_FUNCTION_TAG], ['', ''])
    except:
        return False
    _chanfn_note(self, '')
    _chanfn_refresh()
    show_toast(self, 'Symbolic functions cleared; '
               'the normal curve stands.',
               'success')
    return True


# --------------------------------------- calculator units and volume
# HUNT-906 (round 107): Artisan calculator weight
# and volume conversion (calculator.py, util.py
# convertWeight and convertVolume tables copied
# factor for factor) plus the volume calculator
# from unit weight (roast_properties.py
# volumeCalculatorDlg: volume = weight in grams
# times unit volume in ml over the unit weight
# in grams, green and roasted). Deviations,
# deliberate: no scale input (no scale is wired
# to Roastery), the weights are the calculator
# charge and weight out above instead of roast
# properties fields, and calculator state does
# not ride the whole-log backup, the same rule
# every existing calculator input already has.
# Junk doors: bool, text, negative, non-finite
# and overflow inputs read dashes, never a
# fabricated conversion.
CALC_TAG_ROOT = '[default]Roastery/Calculator/'
CALC_TEMP_UNITS = ('F', 'C')
CALC_WEIGHT_UNITS = ('g', 'kg', 'lb', 'oz')
CALC_VOLUME_UNITS = ('l', 'gal', 'qt', 'pt',
                     'cup', 'ml')
CALC_WEIGHT_TABLE = (
    (1.0, 0.001, 2.20462262185 / 1000,
     (2.20462262185 * 16) / 1000),
    (1000.0, 1.0, 2.20462262185,
     2.20462262185 * 16),
    (1 / (2.20462262185 / 1000),
     1 / 2.20462262185, 1.0, 16.0),
    (1000 / (2.20462262185 * 16),
     1 / (2.20462262185 * 16), 1.0 / 16, 1.0))
CALC_VOLUME_TABLE = (
    (1.0, 0.26417205, 1.05668821, 2.11337643,
     4.22675284, 1000.0),
    (3.78541181, 1.0, 4.0, 8.0, 16.0,
     3785.4117884),
    (0.94635294, 0.25, 1.0, 2.0, 4.0,
     946.352946),
    (0.47317647, 0.125, 0.5, 1.0, 2.0,
     473.176473),
    (0.23658823, 0.0625, 0.25, 0.5, 1.0,
     236.5882365),
    (0.001, 2.6417205e-4, 1.05668821e-3,
     2.11337641e-3, 4.2267528e-3, 1.0))
CALC_INPUT_MAX = 1000000000.0
CALC_RESULT_MAX = 1000000000000.0


def _calc_number(value, positive=False):
    """A calculator input as a float, or None:
    bool, text, non-finite, negative (zero too
    when positive) and astronomical inputs
    refuse, the house door."""
    if isinstance(value, bool) \
            or isinstance(value, basestring) \
            or not _finite(value):
        return None
    v = float(value)
    if v < 0 or v > CALC_INPUT_MAX:
        return None
    if positive and v <= 0:
        return None
    return v


def _calc_convert(value, from_unit, to_unit,
                  units, table):
    v = _calc_number(value)
    if v is None or from_unit not in units \
            or to_unit not in units:
        return None
    out = v * table[units.index(from_unit)][
        units.index(to_unit)]
    if not _finite(out) or out > CALC_RESULT_MAX:
        return None
    return out


def convert_weight(value, from_unit, to_unit):
    """Artisan convertWeight with unit names:
    g, kg, lb, oz. None on junk."""
    return _calc_convert(value, from_unit, to_unit,
                         CALC_WEIGHT_UNITS,
                         CALC_WEIGHT_TABLE)


def convert_volume(value, from_unit, to_unit):
    """Artisan convertVolume with unit names:
    l, gal, qt, pt, cup, ml. None on junk."""
    return _calc_convert(value, from_unit, to_unit,
                         CALC_VOLUME_UNITS,
                         CALC_VOLUME_TABLE)


def convert_temp(value, from_unit, to_unit):
    """Temp between F and C, either way. A temp
    can sit below zero, so the door is finite
    and inside the cap, not positive. None on
    junk or an unknown unit."""
    if isinstance(value, bool) \
            or isinstance(value, basestring) \
            or not _finite(value) \
            or from_unit not in CALC_TEMP_UNITS \
            or to_unit not in CALC_TEMP_UNITS:
        return None
    v = float(value)
    if abs(v) > CALC_INPUT_MAX:
        return None
    if from_unit == to_unit:
        return v
    if from_unit == 'F':
        return (v - 32) * 5.0 / 9.0
    return v * 9.0 / 5.0 + 32


def volume_from_unit_weight(weight_g,
                            unit_volume_ml,
                            unit_weight_g):
    """Artisan volume calculator math: the
    volume in ml of weight_g grams when
    unit_weight_g grams fill unit_volume_ml.
    None unless every input is a positive
    finite number inside the caps."""
    w = _calc_number(weight_g, positive=True)
    uv = _calc_number(unit_volume_ml,
                      positive=True)
    uw = _calc_number(unit_weight_g,
                      positive=True)
    if w is None or uv is None or uw is None:
        return None
    out = w * uv / uw
    if not _finite(out) or out > CALC_RESULT_MAX:
        return None
    return out


def _calc_format(value):
    """Artisan float2floatWeightVolume digits:
    1 decimal at 1000 and up, 2 at 100, 3 at
    10, else 4, trailing zeros trimmed.
    HUNT-1020: a tiny nonzero that rounds to
    zero at the displayed precision reads the
    less than form (<0.0001, >-0.0001) instead
    of a fabricated 0; 0.01 g in kg is 0.00001
    and printed 0. A named parity deviation:
    Artisan prints the 0. Genuine zero is
    unchanged."""
    v = abs(value)
    if v >= 1000:
        digits = 1
    elif v >= 100:
        digits = 2
    elif v >= 10:
        digits = 3
    else:
        digits = 4
    text = '%.*f' % (digits, value)
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    if text in ('', '0', '-0'):
        if value == 0:
            return '0'
        _unit = '%.*f' % (digits, 10.0 ** -digits)
        return ('<' + _unit) if value > 0 \
            else ('>-' + _unit)
    return text


def _calc_read(names):
    try:
        vals = system.tag.readBlocking(
            [CALC_TAG_ROOT + n for n in names])
        return dict((n, vals[i].value)
                    for i, n in enumerate(names))
    except:
        return {}


def calc_swap_units(kind):
    """Swap units button: From and To trade places. kind is
    Temp, Weight or Volume."""
    tags = [CALC_TAG_ROOT + kind + 'ConvFrom',
            CALC_TAG_ROOT + kind + 'ConvTo']
    old = [q.value for q in system.tag.readBlocking(tags)]
    system.tag.writeBlocking(tags, [old[1], old[0]])


def calc_temp_text(value=None):
    """Readout transform: converted temp with
    its unit, dashes on junk."""
    vals = _calc_read(['TempConvValue',
                       'TempConvFrom',
                       'TempConvTo'])
    out = convert_temp(vals.get('TempConvValue'),
                       vals.get('TempConvFrom'),
                       vals.get('TempConvTo'))
    if out is None:
        return '--'
    return '%s %s' % (_calc_format(out),
                      vals['TempConvTo'])


def calc_weight_text(value=None):
    """Readout transform: converted weight with
    its unit, dashes on junk."""
    vals = _calc_read(['WeightConvValue',
                       'WeightConvFrom',
                       'WeightConvTo'])
    out = convert_weight(vals.get('WeightConvValue'),
                         vals.get('WeightConvFrom'),
                         vals.get('WeightConvTo'))
    if out is None:
        return '--'
    return '%s %s' % (_calc_format(out),
                      vals['WeightConvTo'])


def calc_volume_text(value=None):
    """Readout transform: converted volume with
    its unit, dashes on junk."""
    vals = _calc_read(['VolumeConvValue',
                       'VolumeConvFrom',
                       'VolumeConvTo'])
    out = convert_volume(vals.get('VolumeConvValue'),
                         vals.get('VolumeConvFrom'),
                         vals.get('VolumeConvTo'))
    if out is None:
        return '--'
    return '%s %s' % (_calc_format(out),
                      vals['VolumeConvTo'])


def calc_unit_volume_text(which, value=None):
    """Readout transform: green volume from the
    calculator charge weight, roasted volume
    from the weight out, in ml or l. Dashes on
    junk, an unknown side or an unknown unit."""
    vals = _calc_read(['ChargeG', 'OutG',
                       'UnitVolumeMl',
                       'GreenUnitWeightG',
                       'RoastedUnitWeightG',
                       'VolumeCalcUnit'])
    if which == 'green':
        ml = volume_from_unit_weight(
            vals.get('ChargeG'),
            vals.get('UnitVolumeMl'),
            vals.get('GreenUnitWeightG'))
    elif which == 'roasted':
        ml = volume_from_unit_weight(
            vals.get('OutG'),
            vals.get('UnitVolumeMl'),
            vals.get('RoastedUnitWeightG'))
    else:
        return '--'
    unit = vals.get('VolumeCalcUnit')
    if ml is None or unit not in ('ml', 'l'):
        return '--'
    out = convert_volume(ml, 'ml', unit)
    if out is None:
        return '--'
    return '%s %s' % (_calc_format(out), unit)


def anno_ror_samples(pairs):
    """(sec, ror) pairs with the leading filled
    zeros read as missing (HUNT-914, round 107):
    compute_ror_series fills RoR before the first
    computable slope with 0.0, and the stored live
    column carried that sentinel, so an early
    event printed RoR 0 instead of dashing. The
    leading zero run becomes None; a later real
    0.0 stands."""
    out = []
    leading = True
    for sec, ror in pairs or []:
        if leading and _finite(ror) \
                and float(ror) == 0.0:
            out.append((sec, None))
            continue
        if _finite(ror):
            leading = False
        out.append((sec, ror))
    return out


def _anno_ror_at(samples, t):
    """RoR at an event second from (sec, ror)
    samples: the newest sample at or before the
    event, else None. HUNT-914: never a future
    sample; an event before the first RoR sample
    dashes instead of borrowing the RoR it had
    not reached yet."""
    if isinstance(t, bool) or not _finite(t):
        return None
    best = None
    for sec, ror in samples or []:
        if isinstance(ror, bool):
            continue
        if _finite(sec) and _finite(ror):
            if float(sec) <= float(t):
                best = float(ror)
            else:
                break
    return best


# Marker band label geometry (HUNT-123, polish round 17):
# the clearance every top_gap was calibrated to, the
# estimated glyph width at the 11 px label size, and the
# breathing room kept between two label edges.
REF_LABEL_PX_PER_SEC = 60.0
REF_LABEL_PX_PER_CHAR = 7.0
REF_LABEL_PAD_PX = 4.0
# HUNT-913 (round 107): the left gutter a label
# centered near second 0 may borrow from the
# axis label column, so CHARGE at 0 still prints
# while a 32 char label at 0 or 30 s drops
# instead of clipping off the plot's left edge.
REF_LABEL_LEFT_GUTTER_PX = 28.0


def _ref_items(evs, top_gap=55.0, mid_gap=45.0, mid_top_gap=45.0,
               line_gap=None, grid_step=AXIS_GRID_STEP_SEC,
               color=None, span_sec=None, plot_px=None,
               named_only=False):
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

    named_only (the live charts) spaces labels by their real
    width on this chart and does not draw a line whose name
    has no room, so no line is left unexplained. Drop wins
    over the label before it. A custom event whose label is
    hidden in Settings keeps its line.
    """
    items = []
    secs = []
    last_top = None
    last_lbl = None
    for _ev in sorted(evs, key=lambda e: float(e[0])):
        sec, lbl = _ev[0], _ev[1]
        # HUNT-890: an annotated event carries its
        # kind style as a third member; plain pairs
        # keep the shipped amber, width and opacity.
        _style = _ev[2] if len(_ev) > 2 else None
        sec = float(grid_bucket(sec, grid_step))
        need = float(top_gap)
        if last_top is not None and top_gap:
            width = (len(last_lbl) + len(lbl)) \
                * REF_LABEL_PX_PER_CHAR / 2.0 + REF_LABEL_PAD_PX
            need = max(need, width * float(top_gap)
                       / REF_LABEL_PX_PER_SEC)
            if named_only:
                need = width * float(span_sec) / plot_px
        vis = last_top is None or sec - last_top >= need
        if named_only and not vis and lbl in ('DROP', 'Drop') \
                and items and items[-1]['label']['visible']:
            items.pop()
            secs.pop()
            vis = True
        if _style is not None and (
                not _style.get('label_visible', True)
                or not lbl):
            # A hidden annotation label keeps its
            # line and consumes no clearance slot.
            vis = False
        if vis and span_sec and plot_px:
            half = len(lbl) * REF_LABEL_PX_PER_CHAR / 2.0
            room = (float(span_sec) - sec) * float(plot_px) \
                / float(span_sec)
            if named_only:
                room += REF_LABEL_LEFT_GUTTER_PX
            if room < half:
                vis = False
            # HUNT-913: the left edge mirror. The
            # gutter allowance keeps CHARGE at
            # second 0 printing; a long label whose
            # left half reaches past plot plus
            # gutter drops, line stays.
            room_left = sec * float(plot_px) \
                / float(span_sec) \
                + REF_LABEL_LEFT_GUTTER_PX
            if room_left < half:
                vis = False
        if vis:
            last_top = sec
            last_lbl = lbl
        elif named_only and (
                _style is None
                or _style.get('label_visible', True)):
            continue
        secs.append(sec)
        _color = (_style or {}).get('color') \
            or color or '#f59e0b'
        items.append({
            'value': axis_label(sec),
            'orientation': 'vertical',
            'label': {'visible': vis, 'position': 'end',
                      'format': lbl, 'color': _color,
                      'fontSize': 11, 'elementStyle': {}},
            'color': _color,
            'lineWidth': (_style or {}).get('width', 1.5),
            'lineStyle': 'dashed',
            'opacity': (_style or {}).get('opacity', 0.9)})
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
    if span > 0:
        # The staged grid is the axis. A ghost
        # stamp past its end cannot draw, and
        # counting it inflated the label gap
        # until on-chart labels dropped.
        return span
    for _ev in evs:
        b = grid_bucket(_ev[0])
        if b > span:
            span = b
    return span if span > 0 else 720


def _phase_temp_items(temps):
    """Watermark horizontal phase temp lines
    (round 82 spike): faint dotted lines at the
    Dry End, FC and Drop target temps, no labels,
    so nothing can overlap text. HUNT-624 (round
    83): the color parameter is gone; it was
    accepted and ignored, so callers passed the
    marker color expecting it to apply. Equal
    target temps draw one line, not a stack."""
    # Neutral gray, not the amber marker color: these
    # are watermarks, and bright amber on the light
    # panel reads as a marker (HUNT-102 family).
    # Part of the target curve, so its switch hides them.
    if not system.tag.readBlocking(
            [DISPLAY_SWITCH_TAGS['ShowTargetLines']])[0].value:
        return []
    items = []
    seen = set()
    for temp in temps:
        if not _finite(temp) or float(temp) <= 0:
            continue
        if float(temp) in seen:
            continue
        seen.add(float(temp))
        items.append({
            'value': float(temp),
            'orientation': 'horizontal',
            'label': {'visible': False, 'position': 'end',
                      'format': '', 'color': '#94a3b8',
                      'fontSize': 11, 'elementStyle': {}},
            'color': '#94a3b8', 'lineWidth': 1,
            'lineStyle': 'dotted', 'opacity': 0.35})
    return items


def analyzer_mark_items(self=None, evs=None, top_gap=55.0):
    """Analyzer A/B chart lines (HUNT-702, round
    89): vertical reference items at the session
    analyzer marks, labeled A and B in violet so
    they never read as event markers. The marks
    are view custom props, so the items read them
    off the calling component view and stay per
    session; clearing the marks (the clear button,
    the batch and epoch guard) clears the lines
    with them, and a session-less caller draws
    none. The chart binding expression triggers
    on the two mark props, so a capture, a clear
    and a guard clearing all redraw at once."""
    items = []
    try:
        custom = self.view.custom
    except:
        return items
    # HUNT-714 (round 91): A/B labels shared the top
    # band with event labels and each other with no
    # separation check, so capturing A at FC Start (a
    # natural use) printed A over FC START, and A
    # equals B printed both at one spot. A mark label
    # within clearance of an event bucket drops (the
    # line stays, the delta text still names it), and
    # coincident marks draw one A/B label.
    # HUNT-912 (round 107): clearance is width
    # aware and hidden labels do not repel. A
    # 32 char annotation label needs far more
    # than the bucket clearance the old check
    # used, so A printed over its tail; a hidden
    # Fan label (line only) pushed A off a spot
    # with nothing printed there. The need grows
    # with the event label length on the
    # _ref_items calibration (7 px per char,
    # top_gap per 60 px).
    _ev_buckets = []
    for _ev in (evs or []):
        try:
            _style = _ev[2] if len(_ev) > 2 else None
            if _style is not None and (
                    not _style.get(
                        'label_visible', True)
                    or not _ev[1]):
                continue
            _need = max(
                max(30.0,
                    float(top_gap or 55.0) * 0.55),
                ((len(_ev[1]) + 1)
                 * REF_LABEL_PX_PER_CHAR / 2.0
                 + REF_LABEL_PAD_PX)
                * float(top_gap or 55.0)
                / REF_LABEL_PX_PER_SEC)
            _ev_buckets.append(
                (float(grid_bucket(_ev[0])), _need))
        except Exception:
            pass
    _clear = max(30.0, float(top_gap or 55.0) * 0.55)
    _seen_buckets = {}
    for which in ('A', 'B'):
        try:
            sec = int(getattr(
                custom, 'analyzerMark' + which, -1))
        except Exception:
            sec = -1
        if sec < 0:
            continue
        _bucket = float(grid_bucket(sec))
        _vis = all(abs(_bucket - _b) >= _need
                   for _b, _need in _ev_buckets)
        # HUNT-729 (round 93 hunter): the same
        # clearance between the A and B labels
        # themselves; marks 30 s apart printed over
        # each other on the phone chart. The line
        # stays, the delta text names the mark.
        if _vis and _seen_buckets and all(
                abs(_bucket - _b) < _clear
                and _bucket != _b
                for _b in _seen_buckets):
            _vis = False
        _text = which
        if _bucket in _seen_buckets:
            _prev = _seen_buckets[_bucket]
            _prev['label']['format'] = 'A/B'
            _vis = False
        _item = {
            'value': axis_label(grid_bucket(sec)),
            'orientation': 'vertical',
            'label': {'visible': _vis,
                      'position': 'end',
                      'format': _text,
                      'color': '#a855f7',
                      'fontSize': 11,
                      'elementStyle': {}},
            'color': '#a855f7', 'lineWidth': 1.5,
            'lineStyle': 'dashed', 'opacity': 0.9}
        _seen_buckets[_bucket] = _item
        items.append(_item)
    return items


def time_guide_items(self=None):
    """The live time guide line (HUNT-815, Artisan
    showtimeguide): one vertical reference line at
    the live elapsed time while a roast is live
    (Roasting, Dropped or Cooling), solid width 1
    at half opacity in Artisan's timeguide blue
    on the light panel and a brighter literal hex
    on the dark panel, where #0a5c90 sinks into
    the background. No label: Artisan names it
    only in the legend, and a top band label at
    the moving edge would collide with event
    labels at 360px and 320px. The category axis
    snaps it to the 30 s grid bucket like every
    reference line (HUNT-51), so it steps bucket
    to bucket as the roast runs and nothing else
    moves. Idle and Complete draw none (Artisan
    hides it when recording stops); the Settings
    Display toggle defaults on and junk reads on.
    Display only: no sample, event or alarm reads
    it. The chart binding trigger carries the
    elapsed bucket and the toggle, so the line
    advances on time alone, not only on a temp
    change or press."""
    try:
        if not _root_bool_on(SHOW_TIME_GUIDE_TAG):
            return []
        vals = read_members(['State', 'StartTime'])
        if vals['State'] not in ('Roasting',
                                 'Dropped',
                                 'Cooling') \
                or vals['StartTime'] is None:
            return []
        elapsed = elapsed_sec(vals['StartTime'])
        if elapsed < 0:
            return []
        # HUNT-834: the guide category must exist
        # on the staged grid. Past Drop the samples
        # stop and the grid top stands still while
        # elapsed runs on, so the guide named a
        # category the chart does not carry and
        # silently vanished in states it claims to
        # draw in; a roast past the 7200 s grid cap
        # did the same. Clamp to the staged grid
        # top (and the cap), so the line parks at
        # the right edge instead of disappearing.
        bucket = grid_bucket(elapsed)
        top = GRID_SPAN_MAX_SEC
        ds = system.tag.readBlocking([LIVE_DS])[0].value
        if ds is not None and ds.rowCount > 0:
            top = min(top, (ds.rowCount - 1)
                      * AXIS_GRID_STEP_SEC)
        if bucket > top:
            bucket = top
        color = '#0a5c90'
        if self is not None and chart_dark(self):
            color = '#38bdf8'
        return [{
            'value': axis_label(bucket),
            'orientation': 'vertical',
            'label': {'visible': False,
                      'position': 'end', 'format': '',
                      'color': color, 'fontSize': 11,
                      'elementStyle': {}},
            'color': color, 'lineWidth': 1,
            'lineStyle': 'solid', 'opacity': 0.5}]
    except:
        # Bare except: a guide read fault costs the
        # guide line, never the event markers.
        return []


def _sized_markers(items):
    """Give every live chart reference line the Settings
    marker size at both ends. The chart component keeps
    the endpoint size on each line, so a binding on one
    shared property cannot reach it. A junk or missing
    size leaves the component default of 4."""
    size = read_members(['DispMarkerSize'])['DispMarkerSize']
    if isinstance(size, bool) or not _finite(size) \
            or float(size) <= 0:
        return items
    for item in items:
        item['endpoints'] = {
            'visible': True,
            'start': {'size': int(size), 'shape': 'circle'},
            'end': {'size': int(size), 'shape': 'circle'}}
    return items


# Event names short enough to sit side by side on a phone.
PHONE_EVENT_NAMES = {
    'DRY END': 'DE', 'FC START': 'FCs', 'FC END': 'FCe',
    'SC START': 'SCs', 'SC END': 'SCe', 'DROP': 'Drop'}


def _phone_event(ev):
    """One event with its phone name; ghost events keep the
    G in front."""
    name = ev[1] or ''
    ghost = name.startswith('G ')
    short = PHONE_EVENT_NAMES.get(name[2:] if ghost else name)
    if short is None:
        return ev
    return (ev[0], ('G ' if ghost else '') + short) \
        + tuple(ev[2:])


def event_reference_lines(self=None):
    """HUNT-907 and HUNT-909: value-changing
    annotation
    triggers plus EventsLog count (builder
    ANNO_TRIGGER). Reference line items for the
    live chart's bean series,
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
    evs = _live_events(annotate=True, self=self) \
        + ghost_ref_events()
    span = _live_chart_span(evs)
    vals = read_members(['TargetDryEndTempF',
                         'TargetFCTempF',
                         'TargetDropTempF'])
    return _sized_markers(_ref_items(evs, top_gap=max(55.0,
                                       55.0 * span / 720.0),
                      color=mark_color(self),
                      span_sec=span, plot_px=500,
                      named_only=True) \
        + _phase_temp_items(
            [vals['TargetDryEndTempF'],
             vals['TargetFCTempF'],
             vals['TargetDropTempF']]) \
        + analyzer_mark_items(
            self, evs, max(55.0, 55.0 * span / 720.0)) \
        + time_guide_items(self))


def event_reference_lines_compact(self=None):
    """Phone variant of the marker labels: short names, and
    no line for Charge, which is the left edge of the chart.
    HUNT-392: the span is the chart's real span."""
    evs = [_phone_event(e) for e in
           _live_events(annotate=True, self=self)
           + ghost_ref_events() if e[1] != 'CHARGE']
    span = _live_chart_span(evs)
    vals = read_members(['TargetDryEndTempF',
                         'TargetFCTempF',
                         'TargetDropTempF'])
    return _sized_markers(_ref_items(evs, top_gap=max(175.0,
                                       175.0 * span / 720.0),
                      color=mark_color(self),
                      span_sec=span, plot_px=200,
                      named_only=True) \
        + _phase_temp_items(
            [vals['TargetDryEndTempF'],
             vals['TargetFCTempF'],
             vals['TargetDropTempF']]) \
        + analyzer_mark_items(
            self, evs, max(175.0, 175.0 * span / 720.0)) \
        + time_guide_items(self))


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
    # HUNT-853: the house band at the capture
    # door too, so a direct caller cannot record
    # the spike or the 0 F dead sentinel the
    # temp change path now refuses.
    if _live_bt(temp) is None:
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
    try:
        build_live_curve()
    except:
        # HUNT-970: the sample is recorded; a
        # drawn-curve fault (a display function
        # shape) costs the redraw, never the
        # capture or the analytics behind it.
        pass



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
        # HUNT-622 (round 83): the fallback sample is
        # at most 120 seconds old. An ancient sample
        # (a long probe gap) described a roast phase
        # that no longer exists, and its slope bent
        # the projection on stale evidence.
        for i in range(len(rors) - 1, -1, -1):
            if rors[i][1] is not None \
                    and rors[i][0] <= t_last - 30 \
                    and rors[i][0] >= t_last - 120:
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
    # HUNT-621 (round 83): a passed milestone closes
    # every earlier one too. With non-monotonic
    # targets (Dry 300, FC 290) at 295 F the old scan
    # still projected to Dry End, a phase the FC
    # target says is already over; the search now
    # starts after the last passed milestone.
    start = 0
    for i, (_lbl, _tf) in enumerate(milestones):
        if _finite(_tf) and float(temp) >= float(_tf):
            start = i + 1
    target = None
    for label, temp_f in milestones[start:]:
        if _finite(temp_f) and float(temp) < float(temp_f):
            target = (label, float(temp_f))
            break
    if target is None:
        # Past every target, Drop included: say so
        # instead of the idle dash, which read as
        # projection off.
        if milestones:
            return 'Proj: past %s target' % (
                milestones[-1][0],)
        return 'Proj: --'
    label, temp_f = target
    if float(ror) < -0.5:
        return 'Proj: RoR falling'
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
    # HUNT-617 (round 83): disabled or not roasting
    # returns before the curve read. This runs on
    # every temp change, and the old body rebuilt
    # the RoR list from CurveSamples even at Idle
    # with projection off, only to publish the dash.
    if not vals['ProjectionEnabled'] \
            or vals['State'] != 'Roasting':
        cur = system.tag.readBlocking(
            [PROJECTION_LINE_TAG])[0].value
        if cur != 'Proj: --':
            system.tag.writeBlocking(
                [PROJECTION_LINE_TAG], ['Proj: --'])
        return
    milestones = []
    # HUNT-682: ghost phase temps while PhaseFromBg
    # is on, the suggestion threshold rule.
    _bg_dry, _bg_fc = bg_phase_temps()
    # HUNT-621: a stamp at elapsed 0 is stamped.
    # The or -1 read turned Dry End at charge into
    # an open milestone and projected to a phase
    # already closed; None is the only unstamped.
    if vals['DryEndElapsedSec'] is None \
            or vals['DryEndElapsedSec'] < 0:
        milestones.append(
            ('Dry', _bg_dry if _bg_dry is not None
             else vals['TargetDryEndTempF']))
    if vals['FirstCrackStartElapsedSec'] is None \
            or vals['FirstCrackStartElapsedSec'] < 0:
        milestones.append(
            ('FC', _bg_fc if _bg_fc is not None
             else vals['TargetFCTempF']))
    milestones.append(('Drop', vals['TargetDropTempF']))
    # HUNT-617: the RoR history feeds only the
    # Quadratic trend past 300 seconds (the
    # projection_line_text gate); Linear mode and
    # the first five minutes never read the curve.
    rors = []
    if (vals['ProjectionMode'] or 'Linear') == 'Quadratic' \
            and _finite(elapsed) and float(elapsed) > 300:
        rors = [(p['t'], p['ror'])
                for p in curve_points()]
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


def _projection_setup(points, rors):
    """Shared projection gates and trend (HUNT-712):
    the BT projection and the delta RoR projection
    read one setup so the two drawn lines can never
    disagree about mode, anchor or drift. Returns
    (t_last, bt_last, ror_last, quad, deltadelta)
    or None when projection is off, not roasting,
    or the current RoR is zero or unknown."""
    vals = read_members(['ProjectionEnabled',
                         'ProjectionMode', 'State'])
    if not vals['ProjectionEnabled'] \
            or vals['State'] != 'Roasting':
        return None
    if len(points) < 2:
        return None
    # HUNT-970: anchor on the last finite drawn
    # point. A BtFunction that gaps the latest
    # sample (sqrt(380-x) past 380) left points[-1]
    # None and float(None) crashed the rebuild.
    t_last = bt_last = None
    for _t, _bt in reversed(points):
        if _finite(_t) and _finite(_bt):
            t_last, bt_last = float(_t), float(_bt)
            break
    if t_last is None:
        return None
    ror_last = None
    for _t, r in reversed(rors):
        if r is not None and _finite(r) \
                and _finite(_t) \
                and float(_t) <= t_last:
            ror_last = r
            break
    if ror_last is None:
        for _t, r in reversed(rors):
            if r is not None and _finite(r):
                ror_last = r
                break
    if ror_last is None or ror_last == 0:
        return None
    quad = ((vals['ProjectionMode'] or 'Linear')
            == 'Quadratic' and t_last > 300)
    deltadelta = 0.0
    if quad:
        deltadelta = _projection_deltadelta(
            rors, t_last, ror_last)
        if not deltadelta:
            quad = False
    return (t_last, bt_last, ror_last, quad,
            deltadelta)


def ror_projection_points(points, rors):
    """Delta RoR projection (HUNT-712), Artisan's
    DeltaBT projection endpoint drawn as a line:
    the RoR the BT projection integrates, flat in
    Linear mode and drifting by deltadelta in
    Quadratic mode, same horizon and step. A
    projected RoR at or below
    zero reads null there, not flat on the floor."""
    setup = _projection_setup(points, rors)
    if setup is None:
        return []
    t_last, _bt, ror_last, quad, deltadelta = setup
    out = [(t_last, float(ror_last))]
    delta_sec = ror_last / 60.0
    steps = PROJECTION_HORIZON_SEC // PROJECTION_STEP_SEC
    for k in range(1, steps + 1):
        if quad:
            delta_sec += deltadelta * PROJECTION_STEP_SEC
        out.append((t_last + k * PROJECTION_STEP_SEC,
                    delta_sec * 60.0))
    return out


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
    setup = _projection_setup(points, rors)
    if setup is None:
        return []
    t_last, bt_last, ror_last, quad, deltadelta = setup
    out = [(t_last, bt_last)]
    # HUNT-872 (round 104): exact quadratic per step,
    # the same integral projection_line_text solves
    # for its ETA. The Euler walk added the step's
    # starting rate for the whole 15 s, so the drawn
    # line lagged the numeric ETA by about 6 s at the
    # horizon (412.0 drawn against 413.8 exact).
    rate = ror_last / 60.0
    steps = PROJECTION_HORIZON_SEC // PROJECTION_STEP_SEC
    for k in range(1, steps + 1):
        dt = k * PROJECTION_STEP_SEC
        temp = float(bt_last) + rate * dt
        if quad:
            temp += 0.5 * deltadelta * dt * dt
        out.append((t_last + dt, temp))
    return out


def dedupe_pairs(pairs):
    """Sorted (t, v) pairs with duplicate times
    collapsed, last recorded wins (HUNT-883, round
    105, the HUNT-869 viewed-points rule). The ghost
    decode sorted by (t, v) tuple, so at a duplicated
    second the larger temp always ended last and
    every interp reader read the max, whatever was
    recorded last; plotter B2 and segment ghost mode
    each had their own duplicate answer. One rule at
    every ghost door: stable sort by time only, then
    the last sample at a second replaces earlier
    ones. Conflicting duplicates are defined by
    recorded order, the same definition everywhere."""
    by_t = {}
    for pair in pairs or []:
        by_t[float(pair[0])] = (float(pair[0]),
                                 pair[1])
    return [by_t[t] for t in sorted(by_t)]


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
        # HUNT-646 (polish round 86): a bool pair
        # ([true, 200]) floated to a 1 second sample,
        # and a negative or overlong time staged a
        # ghost row the grid cannot carry (bucketed
        # onto 0, or past the GRID_SPAN_MAX_SEC
        # ceiling); the delta strip then interpolated
        # against samples nobody recorded. Bools and
        # times outside 0 to the grid ceiling are not
        # ghost samples, the curve_points rule.
        if isinstance(p, (list, tuple)) and len(p) >= 2 \
                and (isinstance(p[0], bool)
                     or isinstance(p[1], bool)):
            continue
        try:
            t = float(p[0])
            v = float(p[1])
        except:
            continue
        if t < 0.0 or t > GRID_SPAN_MAX_SEC:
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
        # HUNT-651 (round 87): 0 F is the dead probe
        # sentinel, not a ghost sample (the HUNT-642
        # event temp rule). The band read v < 0, so
        # a 0 sample drew the ghost line to zero and
        # the deviation tile read the full bean temp
        # while the delta strip, which already
        # rejected v <= 0, interpolated across it:
        # three surfaces, three stories. One band
        # at the shared decode drops it everywhere.
        if v <= 0.0 or v > 700.0:
            continue
        out.append((t, v))
    # HUNT-696 (round 89): sort at the shared
    # decode door. background_points and the delta
    # strip sorted their own reads, but
    # build_overlays fed the raw order into
    # BackgroundDS and the ghost RoR, so a hand
    # edited unsorted BackgroundCurveJson drew a
    # zigzag ghost with a wrong tail RoR while
    # every other ghost surface read the sorted
    # curve. One sorted decode for every reader.
    # HUNT-883: dedupe last-wins, never tuple sort.
    return dedupe_pairs(out)


def background_points():
    """The staged ghost curve as sorted [(t_sec, temp)] pairs,
    from the BackgroundCurveJson tag both ghost routes write
    (saved batch via roastery.batches.set_background, file via
    roastery.artisan.stage_background_upload)."""
    raw = system.tag.readBlocking([BACKGROUND_JSON])[0].value
    return _bg_pairs(raw)


# HUNT-984 (round 112): ghost main event staging
# for bCHARGE..bCOOL. Artisan canvas.py
# eval_math_expression sets each b variable to
# the background sample index of that event
# (timeindexB), or -1 when the background has no
# such event; the help names CHARGE..DROP and
# the code adds COOL. Roastery stages the event
# seconds from the ghost document (both routes)
# and the evaluator resolves the nearest staged
# ghost sample index, the foreground CHARGE..
# COOL rule. No staged ghost, no such event, or
# junk staging reads -1, never a fabricated
# index. The index counts staged ghost curve
# samples (charge relative, valid temps only),
# not Artisan recording samples before charge,
# so B2{bFCs} and b{bFCs} read the ghost temp
# and second at FC start on this roaster.
BG_MAIN_EVENT_KEYS = (
    ('CHARGE', 'charge'), ('DRY', 'dryEnd'),
    ('FCs', 'fcStart'), ('FCe', 'fcEnd'),
    ('SCs', 'scStart'), ('SCe', 'scEnd'),
    ('DROP', 'drop'), ('COOL', 'cool'))


def _bg_main_sec(v):
    if isinstance(v, bool) \
            or isinstance(v, basestring) \
            or not _finite(v):
        return None
    f = float(v)
    return f if 0.0 <= f <= 7200.0 else None


def stage_bg_main_events(events_doc):
    """Stage the ghost main event seconds from a
    batch document events dict. Only strictly
    readable stamps stage; anything else is no
    such event and its b variable reads -1. A
    fault costs the staging, never the ghost."""
    out = {}
    if isinstance(events_doc, dict):
        for name, key in BG_MAIN_EVENT_KEYS:
            ev = events_doc.get(key)
            sec = _bg_main_sec(
                ev.get('t')
                if isinstance(ev, dict) else None)
            if sec is not None:
                out[name] = sec
    try:
        system.tag.writeBlocking(
            [BACKGROUND_MAIN_EVENTS_TAG],
            [system.util.jsonEncode(out)])
    except:
        pass
    return out


def background_main_events():
    """The staged ghost main events as
    {CHARGE..COOL: sec}, strict door, {} when no
    ghost is staged or the staging is junk. A
    ghost staged before round 112 carries no
    main event tag; its BgPhase seconds and
    BackgroundDropSec still stage DRY, FCs and
    DROP honestly, and the rest read -1 until
    the ghost restages."""
    try:
        raw = system.tag.readBlocking(
            [BACKGROUND_MAIN_EVENTS_TAG])[0].value
    except:
        raw = None
    data = None
    if isinstance(raw, basestring) and raw.strip():
        try:
            data = system.util.jsonDecode(raw)
        except:
            data = None
    if isinstance(data, dict):
        out = {}
        for name, _key in BG_MAIN_EVENT_KEYS:
            sec = _bg_main_sec(data.get(name))
            if sec is not None:
                out[name] = sec
        if out:
            return out
        # HUNT-1000: a decoded dict with no
        # readable stamp ({}, a string or bool
        # FCs) suppressed the BgPhase fallback
        # below, so bDRY, bFCs and bDROP read
        # -1 beside phase seconds that stage
        # them honestly. No readable stamp
        # falls back like no tag at all; one
        # readable stamp keeps the dict whole.
    out = {}
    try:
        vals = read_members(['BgPhaseDrySec',
                             'BgPhaseFcSec',
                             'BgPhaseDropSec'])
        for name, member in (
                ('DRY', 'BgPhaseDrySec'),
                ('FCs', 'BgPhaseFcSec'),
                ('DROP', 'BgPhaseDropSec')):
            sec = _bg_main_sec(vals.get(member))
            if sec is not None and sec > 0:
                out[name] = sec
    except:
        pass
    return out


def interp_at(pairs, t):
    """Piecewise linear interpolation over sorted (t, v) pairs;
    None outside the covered range. HUNT-616 (round
    83): binary search instead of the linear scan.
    Every caller hands sorted pairs (curve_points,
    background_points, the detail and compare series
    readers all sort; RoR lists align with their
    points), and the segment, closest and compare
    RMSE readers call this per sample, where the
    scan made each read quadratic in curve length.
    Duplicate seconds keep the old answer: the last
    sample at the second wins."""
    if not pairs or t < pairs[0][0] or t > pairs[-1][0]:
        return None
    lo = 0
    hi = len(pairs) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if pairs[mid][0] <= t:
            lo = mid
        else:
            hi = mid - 1
    if lo >= len(pairs) - 1:
        return pairs[-1][1]
    t0, v0 = pairs[lo]
    t1, v1 = pairs[lo + 1]
    if t1 <= t0:
        return v1
    return v0 + (v1 - v0) * (t - t0) / (t1 - t0)


def interp_covered(pairs, t, max_gap=120.0):
    """interp_at with the bracket honesty rule
    (HUNT-658, round 87): a value reads only when
    real samples bracket it within max_gap
    seconds, the compare RMSE (HUNT-629), analyzer
    mark (HUNT-627) and ghost delta (HUNT-641)
    rule. An exact recorded sample always reads.
    Segment ghost mode and closest prior paired
    through plain interp_at, so a curve missing
    its middle scored over the full interval on
    fabricated samples."""
    if not pairs or t < pairs[0][0] or t > pairs[-1][0]:
        return None
    lo = 0
    hi = len(pairs) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if pairs[mid][0] <= t:
            lo = mid
        else:
            hi = mid - 1
    if pairs[lo][0] == t:
        return pairs[lo][1]
    if lo >= len(pairs) - 1:
        return None
    if pairs[lo + 1][0] - pairs[lo][0] > max_gap:
        return None
    return interp_at(pairs, t)


_BG_ROR_CACHE = {'key': None, 'pairs': []}


def _bg_ror_pairs(points):
    """Ghost RoR series for the deviation readout
    (HUNT-723), cached on the exact point tuple so
    the per-tick deviation update does not recompute
    the whole ghost derivative every second. Same
    compute_ror_series and ror_params as the drawn
    ghost RoR, so readout and chart agree. None
    RoR samples drop out, leaving covered-read gaps
    where the ghost RoR does not read."""
    # HUNT-740 (round 94): the cache key carries
    # the RoR params too. Points-only keying left
    # the readout on the old derivation after a
    # settings change while the drawn ghost RoR
    # recomputed fresh, so the two disagreed.
    # Dropped (clipped) samples stay in the list
    # as None holes: interp_covered over readable
    # pairs bridged a clipped stretch under 120 s
    # with an invented value where the chart gaps.
    params = ror_params()
    key = (tuple(points),
           tuple(sorted(params.items())))
    if _BG_ROR_CACHE['key'] != key:
        _BG_ROR_CACHE['key'] = key
        _BG_ROR_CACHE['pairs'] = [
            (t, r if r is not None and _finite(r)
             else None)
            for t, r in compute_ror_series(
                points, params, offline=True)]
    return _BG_ROR_CACHE['pairs']


def dash_bg_deviation():
    """Both deviation texts dash (HUNT-743, round
    94): ghost staging routes call this beside the
    overlay rebuild, so swapping the ghost at Idle
    or Complete never leaves the previous ghost's
    deviation on screen. Clear and reset already
    dashed; staging did not."""
    write_members([('BgDeviationText', '--')])
    _write_bg_ror_deviation('--')
    # HUNT-893 (round 106): the AUC delta is a
    # ghost readout too; restaging at Idle or
    # Complete left the previous ghost delta
    # standing beside the dashed deviations.
    _write_auc_delta('--')


def _write_bg_ror_deviation(text):
    try:
        system.tag.writeBlocking(
            [BG_ROR_DEVIATION_TAG], [text])
    except:
        pass


def _bg_ror_at(points, elapsed):
    """Ghost RoR at elapsed under the covered rule
    with hole honesty (HUNT-740): an exact readable
    sample reads, a bracket of adjacent readable
    samples within 120 s interpolates, and a
    bracket spanning a dropped (clipped) sample
    dashes, the chart's own gap."""
    pairs = _bg_ror_pairs(points)
    readable = [(t, r) for t, r in pairs
                if r is not None]
    value = interp_covered(readable, elapsed)
    if value is None:
        return None
    for t, r in pairs:
        if r is None and _bg_ror_bracket_spans(
                readable, elapsed, t):
            return None
    return value


def _bg_ror_bracket_spans(readable, elapsed, hole_t):
    lo = None
    hi = None
    for t, r in readable:
        if t <= elapsed:
            lo = t
        if t >= elapsed and hi is None:
            hi = t
    if lo is None or hi is None or lo == hi:
        return False
    return lo < hole_t < hi


def _dash_post_drop_readouts(dash_delta=False):
    """Deviation texts and AUC guide dashed
    (HUNT-752), writing only when a stale value
    stands, the update_projection_line rule, so
    the per-tick callers at Idle and Complete do
    not churn tags. HUNT-961: the AUC delta
    dashes only when dash_delta (Idle and
    Complete); through Dropped and Cooling it
    stands Drop-clipped, the integral
    update_live_auc keeps publishing."""
    vals = read_members(['BgDeviationText',
                         'AucGuideElapsedSec'])
    pairs = []
    if vals['BgDeviationText'] != '--':
        pairs.append(('BgDeviationText', '--'))
    if vals['AucGuideElapsedSec'] != -1:
        pairs.append(('AucGuideElapsedSec', -1))
    if pairs:
        write_members(pairs)
    try:
        cur = system.tag.readBlocking(
            [BG_ROR_DEVIATION_TAG])[0].value
    except:
        cur = '--'
    if cur != '--':
        _write_bg_ror_deviation('--')
    # HUNT-893/961: the delta dashes at
    # Complete and Idle only, writing only
    # when a stale value stands.
    if dash_delta:
        try:
            _delta = system.tag.readBlocking(
                [AUC_DELTA_TEXT_TAG])[0].value
        except:
            _delta = '--'
        if _delta != '--':
            _write_auc_delta('--')


def update_bg_deviation(temp, elapsed, ror=None):
    """Live deviation from the background (Tier 2 item 10a):
    live BT minus the ghost BT at the same elapsed time,
    published as text on the BgDeviationText tag for the Roast
    page tile and summary. '--' when no ghost is staged or the
    elapsed time is outside the ghost's range. HUNT-723
    (round 93) also publishes live RoR minus ghost RoR
    on the BgRorDeviationText root tag for the summary
    line, '--' under the same covered-read rule or
    when the live RoR does not read."""
    # HUNT-675 (round 88): covered read, the
    # HUNT-658 bracket rule. The tile interpolated
    # across a ghost hole over 120 s while the
    # delta strip beside it read null at the same
    # second.
    # HUNT-752 (round 95): deviation is a live
    # roast readout. Past Drop the cooling bean
    # against the ghost roast curve is not a
    # deviation anyone can act on, and the value
    # froze at Finish; dash both texts at Drop,
    # the HUNT-620 projection rule. Undo Drop
    # returns to Roasting and the next tick
    # recomputes.
    _state = read_members(['State'])['State']
    if _state != 'Roasting':
        # HUNT-961: deviation texts only here.
        # dash_bg_deviation also dashes the AUC
        # delta (the ghost restage rule), and
        # this per-tick caller ran after
        # update_live_auc, erasing the
        # Drop-clipped delta through Dropped
        # and Cooling. Idle and Complete dash
        # the delta too.
        write_members([('BgDeviationText', '--')])
        _write_bg_ror_deviation('--')
        if _state in ('Idle', 'Complete'):
            _write_auc_delta('--')
        return
    points = background_points()
    bg = interp_covered(points, float(elapsed))
    # HUNT-836: an out of band live temp is no
    # reading; the tile dashes instead of printing
    # a spike deviation.
    live = _live_bt(temp)
    text = '--' if bg is None or live is None \
        else '%+.1f F' % nz(live - bg, 1)
    write_members([('BgDeviationText', text)])
    bg_ror = _bg_ror_at(points, float(elapsed)) \
        if points else None
    if bg_ror is None or not _finite(ror):
        _write_bg_ror_deviation('--')
    else:
        _write_bg_ror_deviation(
            '%+.1f F/min' % nz(float(ror) - bg_ror, 1))


# ------------------------------------------------------- Tier 2 items 11 to 14
# Background playback prompts (11), display smoothing for the
# BT line (12), the analyzer crosshair readout (13) and auto
# event suggestions for Dry End and FC Start (14). All four are
# advisory or display only: nothing in this section ever writes
# FanLevel, HeatLevel or an event tag. Control stays manual.


# HUNT-763 (round 96): the playback event list
# cap, the alarm cap shape (HUNT-746/747). A
# ghost toggling a level every second staged
# 3599 events and a 201 KB tag write nobody
# could ever follow prompt by prompt; the
# builder refuses past this count and the
# staging doors name the refusal instead of
# storing the flood. A real roast changes
# levels a few dozen times at most.
PLAYBACK_EVENTS_MAX = 200
# HUNT-756 (round 96): a ghost BT sample this
# far from the curve its neighbors draw is a
# probe spike, not a roast temp. The allowance
# grows a little with the neighbor span, since
# sparse samples legitimately bend further
# from the chord (the turning point dip).
PLAYBACK_BT_SPIKE_F = 30.0


def _bt_spike_flags(pairs):
    """Which readable ghost BT samples are spikes
    (HUNT-756), as a bool list aligned with the
    sorted (t_sec, bt_f) pairs. Each sample is
    judged against the interpolation between its
    nearest neighbors (the trend extrapolation
    at the ends); a deviation past
    PLAYBACK_BT_SPIKE_F plus a span allowance
    flags it. A second pass rescues a flagged
    sample that agrees with its nearest
    UNFLAGGED neighbors, so the genuine samples
    beside one spike are not condemned by the
    chord drawn through the spike itself. Fewer
    than three samples cannot be judged and
    pass whole. Pure."""
    n = len(pairs)
    flags = [False] * n
    if n < 3:
        return flags

    def _expected(i, skip):
        lo = i - 1
        while lo >= 0 and skip[lo]:
            lo -= 1
        hi = i + 1
        while hi < n and skip[hi]:
            hi += 1
        if lo >= 0 and hi < n:
            t0, v0 = pairs[lo]
            t1, v1 = pairs[hi]
            if t1 <= t0:
                return None, 0.0
            return (v0 + (v1 - v0)
                    * (pairs[i][0] - t0) / (t1 - t0),
                    t1 - t0)
        side = []
        j = lo if lo >= 0 else hi
        step = -1 if lo >= 0 else 1
        while 0 <= j < n and len(side) < 2:
            if not skip[j]:
                side.append(j)
            j += step
        if not side:
            return None, 0.0
        ta, va = pairs[side[0]]
        if len(side) == 1 or pairs[side[1]][0] == ta:
            return va, abs(pairs[i][0] - ta)
        tb, vb = pairs[side[1]]
        return (va + (va - vb) * (pairs[i][0] - ta)
                / (ta - tb),
                abs(ta - tb) + abs(pairs[i][0] - ta))

    def _is_spike(i, skip):
        expected, span = _expected(i, skip)
        if expected is None:
            return False
        return abs(pairs[i][1] - expected) > \
            PLAYBACK_BT_SPIKE_F + 0.1 * span

    none_skip = [False] * n
    for i in range(n):
        flags[i] = _is_spike(i, none_skip)
    for i in range(n):
        if flags[i] and not _is_spike(i, flags):
            flags[i] = False
    return flags


def build_background_events(rows, drop_sec,
                            drop_temp_f=None):
    """Derive the playback event list for a staged ghost from
    its per sample levels. rows: [(t_sec, fan, heat)] or
    [(t_sec, fan, heat, bt_f)] oldest first (batch_series
    rows for a saved batch, imported samples for an .alog).
    The first known level inside the 60 s charge
    window sets the starting level (no prompt: the
    roaster sets those before charge, and Roast
    Again stages that window as the start); every
    later change of Fan or Heat becomes one event.
    HUNT-933: a first known level past the charge
    window prompts at its own second, flagged
    firstKnown with no from level, because nothing
    staged it as a start and the level before it
    is unknown. HUNT-951: a first known level at
    the Drop second itself stages no prompt ahead
    of Drop; an ordinary change at Drop stands.
    The ghost DROP
    time becomes a Drop event when known. HUNT-745: each
    event also carries 'bt', the ghost bean temp at its
    second (the sample temp for a level change, the
    covered interpolation at the drop second), when that
    temp reads strictly; an event with no readable ghost
    BT simply has no 'bt' key, the legacy shape, and BT
    playback falls back to time for it. HUNT-756: a
    spiked sample stages no bt and never brackets the
    Drop interpolation. HUNT-757: level changes after
    the drop stage no event. HUNT-759: drop_temp_f, the
    document drop temp, is the Drop bt when the series
    does not bracket the drop second. HUNT-762:
    same second same kind changes collapse to the
    last level. HUNT-763: past PLAYBACK_EVENTS_MAX
    events this raises ValueError naming the count,
    and the staging doors refuse the ghost whole.
    Returns [{'t': sec, 'kind': 'Fan'|'Heat'|'Drop',
    'level': int or None, 'bt': float (optional)}] sorted
    by time. Both ghost staging routes
    (roastery.batches.set_background and
    roastery.artisan.stage_background_upload) store the
    result as JSON on the BackgroundEventsJson tag."""
    # HUNT-680 (round 88): strict row reads, the
    # HUNT-660 and 662 rule. A bool, string,
    # fractional or out of band level used to stage
    # an event (fan True read Fan 1, fan 99 staged
    # and poisoned the previous level so the next
    # real change fired), and an infinite or bool
    # drop staged a Drop jsonEncode then mangled.
    # Junk is inert here and never moves the
    # previous level; real callers feed DB ints and
    # sanitized import levels.
    def _lvl(v):
        if v is None or isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not _finite(v) \
                or float(v) != int(float(v)):
            return None
        v = int(float(v))
        return v if 1 <= v <= 9 else None

    def _sec(v):
        if v is None or isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not _finite(v):
            return None
        v = float(v)
        return v if 0.0 <= v <= 7200.0 else None

    events = []
    prev_fan = prev_heat = None
    clean = []
    for row in rows or []:
        # HUNT-745: rows may carry the ghost BT as a
        # fourth member; a three member row is the
        # legacy shape and stages no bt.
        try:
            if len(row) >= 4:
                t, fan, heat, bt = row[:4]
            else:
                t, fan, heat = row
                bt = None
        except Exception:
            continue
        t = _sec(t)
        if t is not None:
            clean.append((t, fan, heat,
                          _playback_bt_read(bt)))
    clean.sort(key=lambda r: r[0])
    drop_t = _sec(drop_sec)
    if drop_t is not None and drop_t <= 0:
        drop_t = None
    # HUNT-756 (round 96): a spiked ghost sample
    # staged its spike as the event bt, and in BT
    # mode that one bad temp blocked every later
    # prompt behind a crossing that never comes
    # (a Fan bt of 450 ahead of Drop bt 410). A
    # sample the neighbors call a spike stages
    # no bt, the time fallback, and never
    # brackets the Drop interpolation either: a
    # spiked bracket endpoint read Drop bt 495.
    _bt_pairs = [(t, bt) for t, _f, _h, bt in clean
                 if bt is not None]
    _spikes = _bt_spike_flags(_bt_pairs)
    _sane_bt = {}
    _sane_pairs = []
    _j = 0
    for _i in range(len(clean)):
        if clean[_i][3] is not None:
            if not _spikes[_j]:
                _sane_bt[_i] = clean[_i][3]
                _sane_pairs.append(
                    (clean[_i][0], clean[_i][3]))
            _j += 1
    for _i in range(len(clean)):
        t, fan, heat, _raw_bt = clean[_i]
        bt = _sane_bt.get(_i)
        # HUNT-757 (round 96): cooling level
        # changes after the ghost drop staged
        # playback events that prompted after
        # Drop, when nothing is left to replay.
        # Post drop samples still feed the Drop
        # bt bracket below; they stage no event.
        _live = drop_t is None or t <= drop_t
        fan = _lvl(fan)
        if fan is not None:
            if _live and prev_fan is not None \
                    and fan != prev_fan:
                # HUNT-878: 'from' is the level the
                # ghost held before this change, the
                # ramp segment start for the first
                # event of a kind (later segments
                # anchor on the previous event).
                ev = {'t': float(t), 'kind': 'Fan',
                      'level': fan, 'from': prev_fan}
                if bt is not None:
                    ev['bt'] = bt
                events.append(ev)
            elif _live and prev_fan is None \
                    and t > 60.0 \
                    and (drop_t is None
                         or t < drop_t):
                # HUNT-933: first known Fan past
                # the charge window. No from
                # level: the earlier level is
                # unknown, and the prompt says so.
                ev = {'t': float(t), 'kind': 'Fan',
                      'level': fan,
                      'firstKnown': True}
                if bt is not None:
                    ev['bt'] = bt
                events.append(ev)
            prev_fan = fan
        heat = _lvl(heat)
        if heat is not None:
            if _live and prev_heat is not None \
                    and heat != prev_heat:
                ev = {'t': float(t), 'kind': 'Heat',
                      'level': heat, 'from': prev_heat}
                if bt is not None:
                    ev['bt'] = bt
                events.append(ev)
            elif _live and prev_heat is None \
                    and t > 60.0 \
                    and (drop_t is None
                         or t < drop_t):
                ev = {'t': float(t), 'kind': 'Heat',
                      'level': heat,
                      'firstKnown': True}
                if bt is not None:
                    ev['bt'] = bt
                events.append(ev)
            prev_heat = heat
    if drop_t is not None:
        ev = {'t': drop_t, 'kind': 'Drop', 'level': None}
        # The drop second rarely lands on a sample;
        # its ghost BT is the covered interpolation
        # over the sane BT samples (HUNT-756), the
        # HUNT-658 bracket rule, so a hole at the
        # drop stages no interpolated temp.
        drop_bt = interp_covered(_sane_pairs, drop_t)
        if drop_bt is None:
            # HUNT-759 (round 96): a series ending
            # before the drop second staged Drop
            # with no bt, so BT mode fell back to
            # time for the one event whose temp
            # the document records outright. The
            # recorded drop temp, read strictly,
            # is the bt when no bracket reads.
            drop_bt = _playback_bt_read(drop_temp_f)
        if drop_bt is not None:
            ev['bt'] = float(drop_bt)
        events.append(ev)
    # HUNT-762 (round 96): a same second toggle
    # (Fan 6, Fan 5, Fan 6 inside one second)
    # staged two events with one _playback_key
    # identity, so the third change shared the
    # first prompt's fired key and never
    # prompted. Same second same kind changes
    # collapse to the last level, the only one
    # still true when the prompt can show.
    _collapsed = []
    _seen = {}
    for ev in events:
        _key = (ev['t'], ev['kind'])
        if _key in _seen:
            _old = _collapsed[_seen[_key]]
            if 'bt' not in ev and 'bt' in _old:
                ev['bt'] = _old['bt']
            # HUNT-878: the collapsed event ramps
            # from the level before the whole same
            # second toggle, not the intermediate.
            if 'from' in _old:
                ev['from'] = _old['from']
            # HUNT-933: a toggle inside the first
            # known second keeps the first known
            # flag and no from level, so a collapse
            # back to the first level still prompts
            # instead of dropping as a no-change.
            if _old.get('firstKnown'):
                ev['firstKnown'] = True
                ev.pop('from', None)
            _collapsed[_seen[_key]] = ev
        else:
            _seen[_key] = len(_collapsed)
            _collapsed.append(ev)
    # HUNT-895 (round 106): a same second
    # collapse back to the original level
    # (Fan 4 to 6 to 4 in one second) staged
    # a no-change event, level equal to from,
    # which counted down and prompted for a
    # change that never lands. Drop it; the
    # previous level tracking already holds
    # the original level, so the next real
    # change anchors and froms correctly.
    events = [ev for ev in _collapsed
              if ev.get('level') is None
              or ev.get('from') is None
              or ev['level'] != ev['from']]
    events.sort(key=lambda e: e['t'])
    # HUNT-763: refuse the flood whole, the
    # alarm cap refusal shape; the staging
    # doors surface this message and stage
    # nothing, rather than storing a list no
    # roast could ever replay.
    if len(events) > PLAYBACK_EVENTS_MAX:
        raise ValueError(
            '%d playback events is over the %d '
            'limit; ghost not loaded'
            % (len(events), PLAYBACK_EVENTS_MAX))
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


# HUNT-666 (round 87): playback aid countdown.
# Artisan's playback aid warns before a background
# event lands; Roastery only prompted at the event
# second, when the level change was already due.
# Inside the aid lead of the next unfired
# event, the prompt strip counts down ('In 12s:
# Fan 6') in the same fixed height slot, then the
# due prompt replaces it at the event second.
# Dismissing the countdown silences the warning
# for that event only (an 'aid:' key in the fired
# set); the due prompt still fires unless its
# kind due toggle is off (HUNT-993). Nothing here
# writes FanLevel or HeatLevel, the item 11 rule.
# HUNT-993: the lead seconds are editable on
# PlaybackAidLeadSec (Artisan
# detectBackgroundEventTime, background.py
# etimeSpinBox range 1 to 60, canvas.py aid gate
# 0 < timed < detectBackgroundEventTime); this
# constant is the shipped default the tag starts
# at and junk reads back to. Artisan's own
# default is 20; preserving shipped behavior
# wins. The lead governs time triggered events;
# a BT triggered event counts degrees inside the
# fixed PLAYBACK_AID_LEAD_F below, the HUNT-745
# deviation from Artisan's seconds only window,
# stated in Settings.
PLAYBACK_AID_LEAD_SEC = 30
PLAYBACK_AID_LEAD_MIN = 1
PLAYBACK_AID_LEAD_MAX = 60
PLAYBACK_AID_PREFIX = 'In '
# HUNT-745 (round 95): playback by BT, Artisan
# replayType 1. In BT mode an event prompts when
# the live BT reaches the ghost BT recorded at
# that event, and the aid counts degrees to go
# inside this lead instead of seconds. Artisan
# falls back to time before the turning point
# (canvas.py playbackevent: by-temp only after
# TP, because BT falls from charge to TP and a
# falling crossing is not the event moment);
# Roastery keeps that rule, and an event with no
# readable ghost BT also falls back to time, so
# a legacy staged ghost still plays. Events keep
# ghost order: a later event never prompts ahead
# of an earlier unfired one, the Artisan
# next_byTemp_checked ordering across the whole
# queue. Drop is an event like the rest here
# (Artisan keeps a separate replayDropType;
# Roastery has one mode switch, stated in
# Settings).
PLAYBACK_AID_LEAD_F = 15.0


def _playback_bt_read(v):
    """One ghost BT read strictly, as a float or
    None: bool, string, non-finite, the dead probe
    zero and out of band temps are junk staging
    and stage no bt (HUNT-745, the HUNT-680 strict
    reader rule). The band is generous around a
    real roast curve, charge plateau to drop."""
    if v is None or isinstance(v, bool) \
            or isinstance(v, basestring) \
            or not _finite(v):
        return None
    v = float(v)
    # HUNT-858: the house 700 F band, not 600.
    # A ghost or live reading at 620 F staged
    # no BT and blocked the BT playback queue
    # while every other reader took it as real.
    return v if 0.0 < v <= 700.0 else None


def playback_trigger_mode():
    """The PlaybackTriggerMode root setting read
    strictly: 'BT' or 'Mixed' (HUNT-985) only
    when the tag says exactly that, 'Time' for
    the default, junk or a missing tag (a
    gateway that predates the tag keeps by-time
    playback)."""
    try:
        v = system.tag.readBlocking(
            [PLAYBACK_TRIGGER_TAG])[0].value
    except:
        return 'Time'
    return v if v in ('BT', 'Mixed') else 'Time'


def _playback_event_read(e):
    """One staged playback event read strictly, as
    (t_sec, kind, level, prompt_text, ghost_bt,
    from_level, first_known) or None for junk
    staging. first_known is the HUNT-933 flag: the
    prompt names it, because no earlier level is
    recorded to change from. ghost_bt
    is the HUNT-745 recorded BT read through
    _playback_bt_read, or None when absent or
    junk; a junk bt never kills the event, it only
    loses its BT trigger. from_level is the
    HUNT-878 staged level before the change, read
    with the same strictness as level, or None
    when absent or junk (a legacy staged ghost
    ramps only between its own events). The due
    prompt and the aid countdown share this one
    read, so a junk event neither prompts nor
    counts down (the HUNT-187, 407, 412 and 417
    guards, moved here whole)."""
    # HUNT-680: numeric strings and unbounded
    # times are junk here too, the HUNT-660 and
    # 662 strict reader rule; t 100000 staged an
    # event that simply never fired.
    _raw_t = e.get('t')
    if _raw_t is None or isinstance(_raw_t, bool) \
            or isinstance(_raw_t, basestring):
        return None
    try:
        et = float(_raw_t)
    except Exception:
        return None
    if et != et or et in (float('inf'), float('-inf')) \
            or et < 0 or et > 7200:
        return None
    kind = _text(e.get('kind'))
    bt = _playback_bt_read(e.get('bt'))
    if kind == 'Drop':
        return (et, kind, None, 'Ghost: Drop now',
                bt, None, False)
    if kind not in ('Fan', 'Heat'):
        return None
    raw_level = e.get('level')
    if isinstance(raw_level, bool) \
            or isinstance(raw_level, basestring):
        return None
    try:
        lf = float(raw_level)
    except Exception:
        return None
    if lf != lf or lf in (float('inf'),
                           float('-inf')) \
            or lf != int(lf):
        return None
    lvl = int(lf)
    if lvl < 1 or lvl > 9:
        return None
    from_lvl = None
    raw_from = e.get('from')
    if raw_from is not None \
            and not isinstance(raw_from, bool) \
            and not isinstance(raw_from, basestring) \
            and _finite(raw_from) \
            and float(raw_from) == int(float(raw_from)) \
            and 1 <= int(float(raw_from)) <= 9:
        from_lvl = int(float(raw_from))
    # HUNT-997: not `is True`; a staged event
    # decoded from JSON carries a Java Boolean,
    # a bool instance but not the Python True
    # singleton, so the first recorded name
    # never showed in the gateway (the
    # _alarm_guard_neg rule).
    _fk = e.get('firstKnown')
    first_known = isinstance(_fk, bool) \
        and bool(_fk)
    return (et, kind, lvl,
            'Ghost: %s %d%s' % (
                kind, lvl,
                ', first recorded' if first_known
                else ''),
            bt, from_lvl, first_known)


def playback_aid_text(kind, level, secs_left,
                      first_known=False):
    """The countdown line for one upcoming event.
    Pure. HUNT-933: a first known level counts
    down under its honest name."""
    what = 'Drop' if kind == 'Drop' else (
        '%s %d%s' % (kind, level,
                     ', first recorded'
                     if first_known else ''))
    return '%s%ds: %s' % (
        PLAYBACK_AID_PREFIX, int(secs_left), what)


def playback_aid_bt_text(kind, level, deg_left,
                         first_known=False):
    """The BT mode aid line (HUNT-745): degrees to
    go, rounded up so the line never claims the
    event is closer than it is, at least 1 while
    the crossing is still ahead. The shared 'In '
    prefix keeps the countdown detection and the
    dismiss parse identical across modes. Pure."""
    what = 'Drop' if kind == 'Drop' else (
        '%s %d%s' % (kind, level,
                     ', first recorded'
                     if first_known else ''))
    deg = int(deg_left)
    if deg < deg_left:
        deg += 1
    return '%s%dF: %s' % (
        PLAYBACK_AID_PREFIX, max(1, deg), what)


def _root_bool_on(tag_path):
    """A default-on root bool toggle; only an
    explicit False reads off, junk or a missing
    tag reads on (the shipped behavior)."""
    try:
        v = system.tag.readBlocking(
            [tag_path])[0].value
    except:
        return True
    return v is not False


def compare_kind_on(kind):
    """HUNT-1021: one comparator curve kind
    ('bt', 'ror' or 'events') shown or not.
    BT and RoR are default-on toggles (only an
    explicit False reads off); Events is
    default-off (only an explicit True reads
    on), the shipped marks behavior. An unknown
    kind reads on, so a junk call hides
    nothing."""
    tag = COMPARE_SHOW_TAGS.get(kind)
    if tag is None:
        return True
    if kind != 'events':
        return _root_bool_on(tag)
    try:
        v = system.tag.readBlocking([tag])[0].value
    except:
        return False
    return v is True


def ghost_display_on(kind):
    """One ghost display toggle ('show', 'bt',
    'events', 'annotations' or 'full') shown
    or not. Show, BT and Full are default-on
    toggles (only an explicit False reads
    off); Events and Annotations are
    default-off (only an explicit True reads
    on), the shipped drawing. An unknown kind
    reads on, so a junk call hides nothing,
    the compare_kind_on rule."""
    tag = GHOST_DISPLAY_TAGS.get(kind)
    if tag is None:
        return True
    if kind in GHOST_DISPLAY_DEFAULT_ON:
        return _root_bool_on(tag)
    try:
        v = system.tag.readBlocking([tag])[0].value
    except:
        return False
    return v is True


def ghost_window():
    """The ghost CHARGE to DROP window (lo, hi)
    the Show Full off clip reads. Lo is the
    staged ghost CHARGE second, 0 when none
    is staged (ghost seconds are charge
    relative). Hi is the staged ghost DROP
    second, else the BackgroundDropSec
    staging, else None for no top clip: a
    ghost with no readable Drop clips nothing
    at the top instead of hiding its tail on
    a guess. A Drop at or before Charge is
    junk staging and also reads no top clip."""
    main = background_main_events()
    lo = main.get('CHARGE')
    lo = float(lo) if lo is not None else 0.0
    hi = main.get('DROP')
    if hi is None:
        try:
            drop = system.tag.readBlocking(
                [BACKGROUND_DROP_TAG])[0].value
        except:
            drop = None
        hi = _bg_main_sec(drop)
        if hi is not None and hi <= 0:
            hi = None
    if hi is not None and float(hi) <= lo:
        hi = None
    return (lo, float(hi) if hi is not None else None)


def ghost_in_window(sec, window):
    """One ghost second inside the CHARGE to
    DROP window, bounds inclusive. Junk
    seconds read outside. Pure."""
    if isinstance(sec, bool) \
            or isinstance(sec, basestring) \
            or not _finite(sec):
        return False
    lo, hi = window
    return float(sec) >= lo \
        and (hi is None or float(sec) <= hi)


def ghost_ref_events():
    """Ghost reference line events for the
    roast chart as (sec, label, style)
    tuples, the _live_events annotate shape,
    so one _ref_items call shares the top
    band label clearance across live and
    ghost lines; a crowded label drops and
    its line stays. Annotations are the
    staged ghost main events, G CHARGE to
    G COOL. Events are the staged ghost Fan
    and Heat changes, G Fan 6 style; the
    ghost Drop is a main event, so it draws
    under Annotations, and ghost custom
    stamps are not staged, so none draw.
    Both default off, the shipped chart. The
    master Show off draws neither, and Show
    Full off clips both to the ghost CHARGE
    to DROP window. Gray dashed lines,
    thinner and fainter than the live amber,
    so a ghost line never reads as a live
    stamp. Strict doors: a junk second, kind
    or level stages no line."""
    if not ghost_display_on('show'):
        return []
    want_anno = ghost_display_on('annotations')
    want_events = ghost_display_on('events')
    if not want_anno and not want_events:
        return []
    window = None
    if not ghost_display_on('full'):
        window = ghost_window()
    out = []
    if want_anno:
        main = background_main_events()
        style = {'color': '#64748b', 'width': 1.5,
                 'opacity': 0.7}
        for name, _key in BG_MAIN_EVENT_KEYS:
            sec = main.get(name)
            if sec is None:
                continue
            if window is not None and not \
                    ghost_in_window(sec, window):
                continue
            out.append((float(sec), 'G ' + name,
                        dict(style)))
    if want_events:
        style = {'color': '#64748b', 'width': 1,
                 'opacity': 0.5}
        for ev in background_events():
            kind = ev.get('kind')
            if kind not in ('Fan', 'Heat'):
                continue
            sec = _bg_main_sec(ev.get('t'))
            level = ev.get('level')
            if sec is None or isinstance(level, bool) \
                    or isinstance(level, basestring) \
                    or not _finite(level) \
                    or float(level) != int(float(level)) \
                    or not 1 <= int(float(level)) <= 9:
                continue
            if window is not None and not \
                    ghost_in_window(sec, window):
                continue
            out.append((float(sec),
                        'G %s %d' % (kind,
                                     int(float(level))),
                        dict(style)))
    return out


def playback_aid_enabled(kind):
    tag = PLAYBACK_AID_TAGS.get(kind)
    return True if tag is None else _root_bool_on(tag)


def playback_due_enabled(kind):
    """HUNT-993: the due prompt toggle per kind
    (Artisan specialeventplayback gates the
    replay; Roastery's replay is the due prompt,
    Fan and Heat are never written). Only an
    explicit False reads off; junk or a missing
    tag reads on, the shipped behavior. The aid
    countdown is independent, the Artisan split:
    a kind can warn and never prompt due, or
    prompt due with no warning."""
    tag = PLAYBACK_DUE_TAGS.get(kind)
    return True if tag is None else _root_bool_on(tag)


def playback_aid_lead_sec():
    """HUNT-993: the editable aid lead seconds
    read strictly: junk, bool, string or
    non-finite reads the shipped 30, a finite
    value clamps to the Artisan spin range
    1..60 whole seconds (the ramp lookahead
    reader shape). HUNT-1015: Settings copy
    names the ramp exception beside this lead,
    a time triggered ramp warning starts at
    the lead plus the ramp lookahead."""
    try:
        v = system.tag.readBlocking(
            [PLAYBACK_AID_LEAD_TAG])[0].value
    except:
        return PLAYBACK_AID_LEAD_SEC
    if v is None or isinstance(v, bool) \
            or isinstance(v, basestring) \
            or not _finite(v):
        return PLAYBACK_AID_LEAD_SEC
    return int(min(PLAYBACK_AID_LEAD_MAX,
                   max(PLAYBACK_AID_LEAD_MIN,
                       float(v))))


def playback_aid_lead_label(value=None):
    """Settings lead value label, the clamped
    seconds the evaluator reads."""
    if value is None:
        secs = playback_aid_lead_sec()
    elif isinstance(value, bool) \
            or isinstance(value, basestring) \
            or not _finite(value):
        secs = PLAYBACK_AID_LEAD_SEC
    else:
        secs = int(min(PLAYBACK_AID_LEAD_MAX,
                       max(PLAYBACK_AID_LEAD_MIN,
                           float(value))))
    return '%d s' % secs


def playback_aid_lead_step(delta):
    """Settings Background Playback lead stepper:
    move the lead by delta seconds inside 1..60,
    write the root tag, and re-evaluate playback
    so a standing countdown follows at once (the
    ramp lookahead stepper shape). HUNT-1014:
    steps land on the 5 s grid (1, 5, 10, ...,
    60); the floor 1 used to break the grid, so
    5 down then up read 1, 6, 11, 16. Each 5 s
    of delta is one grid step, an off grid
    restored value lands on the next grid value
    in the step direction, and the 1 and 60
    clamps stay."""
    _steps = max(1, int(round(abs(int(delta)) / 5.0)))
    new = playback_aid_lead_sec()
    for _i in range(_steps):
        if int(delta) > 0:
            new = min(PLAYBACK_AID_LEAD_MAX,
                      (new // 5 + 1) * 5)
        elif int(delta) < 0:
            new = max(PLAYBACK_AID_LEAD_MIN,
                      ((new - 1) // 5) * 5
                      if new > 5 else
                      PLAYBACK_AID_LEAD_MIN)
    new = int(new)
    try:
        system.tag.writeBlocking(
            [PLAYBACK_AID_LEAD_TAG], [new])
    except:
        return
    try:
        vals = read_members(
            ['State', 'StartTime', 'BeanTempF'])
        if vals['State'] == 'Roasting' \
                and vals['StartTime'] is not None:
            elapsed = int((
                system.date.now().getTime()
                - vals['StartTime'].getTime()) / 1000)
            evaluate_playback(vals['BeanTempF'],
                              elapsed)
    except:
        pass
    return new


# HUNT-878 (round 105): playback ramp readers and
# the interpolated target. The ramp replaces only
# the aid countdown text for its kind; the due
# prompt, the ghost order, the aid toggles and
# the dismiss semantics are the shipped ones, and
# FanLevel / HeatLevel are never written. Time
# mode interpolates over ghost seconds taken at
# elapsed plus the lookahead (the Artisan offset:
# the target arrives at the next level lookahead
# seconds before the event second, then holds,
# and the aid window widens by the lookahead so
# the glide is visible instead of only the hold).
# BT mode interpolates over ghost BT between the
# segment anchors at the live BT; the lookahead
# is seconds and does not map to degrees, so it
# does not apply to a BT triggered event. An
# event falling back to time in BT mode (before
# the turning point, or no recorded ghost temp,
# the HUNT-745 rule) ramps by time with the
# lookahead like a By time event (HUNT-894);
# Settings states both halves.
PLAYBACK_RAMP_LOOKAHEAD_MAX = 60


def playback_ramp_enabled(kind):
    """A ramp toggle reads on only when the tag
    says exactly True; the default, junk or a
    missing tag keeps the shipped step warning.
    Drop has no ramp tag and never ramps."""
    tag = PLAYBACK_RAMP_TAGS.get(kind)
    if tag is None:
        return False
    try:
        v = system.tag.readBlocking([tag])[0].value
    except:
        return False
    return v is True


def playback_ramp_lookahead():
    """The lookahead seconds read strictly: junk,
    bool, string or non-finite reads 0 (no
    offset, the shipped timing), a finite value
    clamps to 0..60 whole seconds."""
    try:
        v = system.tag.readBlocking(
            [PLAYBACK_RAMP_LOOKAHEAD_TAG])[0].value
    except:
        return 0
    if v is None or isinstance(v, bool) \
            or isinstance(v, basestring) \
            or not _finite(v):
        return 0
    return int(min(PLAYBACK_RAMP_LOOKAHEAD_MAX,
                   max(0.0, float(v))))


def playback_ramp_lookahead_label(value=None):
    """Settings lookahead value label, the
    clamped seconds the evaluator reads."""
    if value is None:
        secs = playback_ramp_lookahead()
    elif isinstance(value, bool) \
            or isinstance(value, basestring) \
            or not _finite(value):
        secs = 0
    else:
        secs = int(min(PLAYBACK_RAMP_LOOKAHEAD_MAX,
                       max(0.0, float(value))))
    return '%d s' % secs


def playback_kind_submit(self, kind, value, origin):
    """Ghost tab switch for fan, heat or drop prompts. One
    switch covers the countdown and the prompt, and reads on
    when either is on, so a saved mix stands until someone
    moves the switch. The two tags update one after the
    other, so only a tap may write: the binding can echo the
    old value in between."""
    if kind not in PLAYBACK_AID_TAGS \
            or not isinstance(value, bool) \
            or str(origin) != 'Browser':
        return False
    paths = [PLAYBACK_AID_TAGS[kind],
             PLAYBACK_DUE_TAGS[kind]]
    system.tag.writeBlocking(paths, [value, value])
    return display_toggle_submit(
        self, paths[0], value, not value, 'aid')


def playback_ramp_lookahead_step(delta):
    """Settings Background Playback lookahead
    stepper: move the offset by delta seconds
    inside 0..60, write the root tag, and
    re-evaluate playback so a standing ramp line
    follows at once (the corridor_step shape)."""
    new = int(min(PLAYBACK_RAMP_LOOKAHEAD_MAX,
                  max(0, playback_ramp_lookahead()
                      + int(delta))))
    try:
        system.tag.writeBlocking(
            [PLAYBACK_RAMP_LOOKAHEAD_TAG], [new])
    except:
        return
    try:
        vals = read_members(
            ['State', 'StartTime', 'BeanTempF'])
        if vals['State'] == 'Roasting' \
                and vals['StartTime'] is not None:
            elapsed = int((
                system.date.now().getTime()
                - vals['StartTime'].getTime()) / 1000)
            evaluate_playback(vals['BeanTempF'],
                              elapsed)
    except:
        pass
    return new


def playback_ramp_target(anchor, et, lvl, bt, by_bt,
                         elapsed, live_bt, lookahead):
    """The interpolated ramp target for one
    upcoming Fan or Heat event, or None when no
    honest segment exists. anchor is the previous
    same kind event as (t_sec, level, ghost_bt)
    or the synthesized charge anchor (0, from
    level, None) for the first event of a kind.
    A segment whose ends hold one level, a Time
    segment with no span, and a BT segment whose
    ghost temps do not rise (a falling or flat
    ghost curve names no temp ramp) all read
    None and the step warning shows. The target
    clamps to the segment ends, so the lookahead
    hold reads exactly the next level. Pure."""
    if anchor is None or lvl is None:
        return None
    t0, lvl0, bt0 = anchor
    if lvl0 is None or lvl0 == lvl:
        return None
    if by_bt:
        if bt is None or bt0 is None or bt <= bt0 \
                or live_bt is None:
            return None
        frac = (live_bt - bt0) / (bt - bt0)
    else:
        if et <= t0:
            return None
        frac = (elapsed + lookahead - t0) / (et - t0)
    frac = min(1.0, max(0.0, frac))
    return lvl0 + (lvl - lvl0) * frac


def playback_ramp_text(kind, lvl, target, head):
    """The ramp countdown line: the shared 'In '
    head (seconds or degrees to go) plus the
    interpolated target at one decimal and the
    level it heads to. A target that rounds to
    the destination while still short of it shows
    one tenth short, so the line never claims
    arrival early. Pure."""
    shown = round(float(target) * 10.0) / 10.0
    if shown == lvl and target != lvl:
        shown = lvl - 0.1 if target < lvl else lvl + 0.1
    return '%s%s ramp %.1f to %d' % (
        head, kind, shown, lvl)


def evaluate_playback(temp, elapsed):
    """Background playback prompts (item 11) with
    the HUNT-666 aid countdown. Artisan
    background.py / canvas.py playbackevent()
    replays the background profile's slider events
    by time, by BT or by ET (replayType), each
    exactly once (its replayedBackgroundEvents
    set), with DROP behind its own flag
    (backgroundPlaybackDROP); the
    backgroundReproduceBeep option beeps. Roastery
    keeps the once each shape and the DROP event,
    by time, by BT or Mixed (HUNT-745 and
    HUNT-985, the PlaybackTriggerMode setting;
    no ET probe on
    the SR800), but the prompt is ALL that
    happens: the suggested level is shown on the
    PlaybackText tag for the Roast page prompt
    strip and FanLevel / HeatLevel are never
    written from here."""
    vals = read_members(['PlaybackEnabled', 'State',
                         '_PlaybackFiredJson',
                         'PlaybackActive',
                         'PlaybackText',
                         'FanLevel', 'HeatLevel',
                         'TurningPointElapsedSec'])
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
    showing = vals['PlaybackText'] or ''
    countdown = bool(vals['PlaybackActive']) and \
        showing.startswith(PLAYBACK_AID_PREFIX)
    _standing = None
    if vals['PlaybackActive'] and not countdown:
        for _kind in ('Fan', 'Heat', 'Drop'):
            if showing.startswith(
                    'Ghost: ' + _kind):
                _standing = _kind
                break
    if vals['State'] != 'Roasting':
        # HUNT-677 (round 88): a countdown is a
        # false statement once the roast leaves
        # Roasting; dropping inside the lead froze
        # 'In 12s: Drop' on the strip through
        # Dropped, Cooling and Complete. A due
        # prompt standing until dismissed is the
        # designed readable rule and stays.
        # HUNT-1013: unless its kind due toggle
        # is off. Turning Fan due prompt off at
        # Complete left a standing Fan prompt up
        # forever, because the toggle submit only
        # re-evaluated while Roasting and this
        # branch never read the toggle; the stated
        # rule (off takes its standing prompt
        # down) holds in every state. Another
        # kind off, aid off and an unreadable
        # prompt text leave it standing.
        if countdown or (_standing is not None
                         and not playback_due_enabled(
                             _standing)):
            write_members([('PlaybackText', ''),
                           ('PlaybackActive', False)])
        return
    if vals['PlaybackActive'] and not countdown:
        # A due prompt is already showing: later
        # events queue behind it instead of
        # overwriting it, so each prompt stays
        # readable until it is dismissed (the next
        # one fires on the first temp change after
        # the dismiss). A countdown is not a due
        # prompt: evaluation continues so the count
        # ticks and the due prompt replaces it.
        # HUNT-993: turning that kind due toggle
        # off takes its standing prompt down at
        # once, the HUNT-408 shape; the event is
        # already in the fired set, so evaluation
        # continues to the queue behind it and
        # turning the toggle back on does not
        # replay it. An unreadable prompt text
        # keeps the shipped readable rule.
        if _standing is None \
                or playback_due_enabled(_standing):
            return
        write_members([('PlaybackText', ''),
                       ('PlaybackActive', False)])
        showing = ''
    events = background_events()
    if not events:
        if countdown:
            write_members([('PlaybackText', ''),
                           ('PlaybackActive', False)])
        return
    # HUNT-255 (polish round 37): the fired set reads
    # as identity keys through _fired_keys (the
    # HUNT-187 non-list rule and the HUNT-188 bare
    # except decode live there now); a positional set
    # re-fired prompts after a mid-roast ghost restage
    # shifted the event list.
    fired = _fired_keys(vals['_PlaybackFiredJson'],
                        events, _playback_key)
    # HUNT-745: BT mode keys each event off the
    # live BT crossing its recorded ghost BT, but
    # only once the turning point exists (the
    # Artisan rule: before TP the BT is falling
    # from charge and a crossing means nothing, so
    # events play by time) and only for an event
    # whose ghost BT read strictly; anything else
    # plays by time, per event.
    # HUNT-760 (round 96): the live temp reads
    # through the same band as a staged bt. A
    # finite spike past the band fired and
    # consumed the prompt, and an infinite temp
    # fell back to time; both are no reading at
    # all for a BT triggered event below, while
    # pre TP and no bt events keep time.
    mode = playback_trigger_mode()
    tp = vals['TurningPointElapsedSec']
    live_bt = _playback_bt_read(temp)
    # An aid-dismissed event still ahead blocks a
    # later event that is already due by BT (ghost
    # BT is not strictly monotonic, so a later,
    # lower BT event can cross first): prompts
    # keep ghost order and the blocked event waits
    # behind the earlier due prompt. Its countdown
    # would be a false statement, so it shows
    # nothing until its turn.
    blocked = False
    # HUNT-1012 (round 114): the scan no longer
    # ends at a due blocked Fan or Heat or at a
    # showing countdown. In Mixed a Drop due by
    # time behind either still prompts (the
    # HUNT-998 exemption completed: a due Heat
    # blocked behind a beyond lead Fan returned
    # before the Drop scan, and a Fan countdown
    # inside its degree lead returned with the
    # Drop due behind it). The first countdown
    # is a candidate shown at the end of the
    # scan when nothing due fires; a due Fan or
    # Heat behind a blocker or a candidate waits
    # in ghost order, and no countdown shows
    # behind a due blocked event (HUNT-758). A
    # Drop countdown behind a beyond lead
    # blocker still waits: HUNT-891 governs
    # countdowns, only the due Drop jumps.
    due_blocked = False
    aid_candidate = None
    # HUNT-891 (round 106): an earlier event
    # beyond its own lead no longer ends the
    # scan. It blocks due prompts (ghost
    # order, HUNT-745) and ordinary countdowns,
    # but a later ramp inside its widened
    # lookahead window still shows its glide.
    beyond_block = False
    # HUNT-878: ramp segment anchors, the previous
    # readable event per kind (fired or not: the
    # segment runs from the last ghost change of
    # that kind to the next one, the Artisan last
    # replayed to succeeding shape). Junk staging
    # anchors nothing.
    anchors = {}
    lookahead = playback_ramp_lookahead()
    # HUNT-993: the editable aid lead, read once
    # per evaluation so one scan judges every
    # event against the same window.
    aid_lead = playback_aid_lead_sec()
    for e in events:
        read = _playback_event_read(e)
        if read is None:
            continue
        et, kind, lvl, text, bt, from_lvl, \
            first_known = read
        anchor = anchors.get(kind)
        if kind in ('Fan', 'Heat'):
            anchors[kind] = (et, lvl, bt)
        if _playback_key(e) in fired:
            continue
        # HUNT-761 deferred (round 96): a ghost
        # event from before the ghost turning
        # point, first reached after the live TP,
        # still switches to its falling curve bt
        # and can wait far past its ghost second.
        # The clean fixes both need a call this
        # round does not invent: staging would
        # need a ghost TP rule to strip such bt,
        # and judging by the live TP second here
        # would force genuine post ghost TP
        # events to time whenever the live TP ran
        # late. Left as the HUNT-745 rule stands.
        # HUNT-985: Mixed, Artisan replayType 3
        # (canvas.py playbackevent). It is not
        # time or BT whichever comes first: per
        # event, a value decreasing change
        # replays by BT, and an increasing or
        # equal change replays by time. Drop has
        # no level and replays by time in Mixed
        # (Artisan keeps Drop behind
        # replayDropType, which has no mixed
        # mode; Roastery has the one switch,
        # stated in Settings). The aid countdown
        # and the ramp follow the per event
        # trigger through by_bt below, so a
        # decreasing event counts degrees and
        # ramps over ghost temp, an increasing
        # one counts seconds and ramps over time
        # with the lookahead.
        # HUNT-996: decreasing reads off the
        # ghost change itself (its staged from
        # level above its level), never the
        # standing Fan or Heat. The standing
        # comparison flipped basis on the user's
        # own action: following a decreasing
        # prompt early turned it time due at
        # once, and overshooting an increasing
        # change turned it BT and silenced its
        # due prompt. HUNT-997: a firstKnown
        # event has no from level and its
        # direction is unknown, so it prompts
        # by time; the standing comparison sent
        # it by BT whenever the standing level
        # sat above the first recorded one. A
        # legacy event with no from level reads
        # the same unknown direction, by time.
        _mixed_bt = (
            mode == 'Mixed'
            and kind in ('Fan', 'Heat')
            and not first_known
            and from_lvl is not None
            and from_lvl > lvl)
        bt_event = (mode == 'BT' or _mixed_bt) \
            and bt is not None \
            and tp is not None and tp >= 0
        if bt_event and live_bt is None:
            # HUNT-760: no readable live BT is no
            # evaluation for this event, and the
            # queue behind it keeps ghost order.
            # A standing countdown is a claim the
            # junk temp cannot support; it comes
            # down until a real reading returns.
            # HUNT-998: in Mixed the scan goes on
            # past it, blocked, so a Drop due by
            # time behind it can still prompt
            # (the due exemption below); every
            # other due prompt and countdown
            # behind it keeps ghost order, and a
            # standing countdown comes down at
            # the end of the scan when nothing
            # shows.
            if mode != 'Mixed':
                if countdown:
                    write_members(
                        [('PlaybackText', ''),
                         ('PlaybackActive', False)])
                return
            blocked = True
            beyond_block = True
            continue
        by_bt = bt_event
        # HUNT-878: the ramp target for this event
        # when its kind ramps. The first event of a
        # kind anchors at the charge second with
        # its staged from level in Time mode; in BT
        # mode it has no ghost temp anchor and the
        # step warning shows. A legacy ghost with
        # no from level ramps only between its own
        # events. The aid window widens by the
        # lookahead only while a real segment
        # exists, so the glide shows and a kind
        # with no segment keeps the shipped lead.
        ramp_target = None
        if playback_ramp_enabled(kind):
            seg_anchor = anchor
            if seg_anchor is None \
                    and from_lvl is not None \
                    and not by_bt:
                seg_anchor = (0.0, from_lvl, None)
            ramp_target = playback_ramp_target(
                seg_anchor, et, lvl, bt, by_bt,
                elapsed, live_bt, lookahead)
        if by_bt:
            due = live_bt >= bt
            deg_left = bt - live_bt
            beyond = deg_left > PLAYBACK_AID_LEAD_F
        else:
            due = et <= elapsed
            left = int(et - elapsed + 0.5)
            lead = aid_lead
            if ramp_target is not None:
                lead += lookahead
            beyond = left > lead
        if due:
            # HUNT-998: a Drop due by time in
            # Mixed prompts past a blocker. A
            # decreasing BT event whose temp
            # never crosses (the roast ran
            # cooler than the ghost) blocked the
            # Drop prompt forever, past its own
            # second, with the aid dismissed or
            # not; Drop is the one prompt that
            # must not wait on a temp that may
            # never come. Fan and Heat due
            # prompts keep ghost order whole,
            # and BT mode is unchanged.
            # HUNT-1012: the exemption also runs
            # past a due blocked Fan or Heat and
            # past a showing countdown candidate,
            # so the scan continues to the Drop
            # instead of returning at either.
            _drop_jump = (mode == 'Mixed'
                          and kind == 'Drop'
                          and not by_bt)
            # HUNT-993: a kind with its due toggle
            # off is consumed silently at its due
            # moment, the Artisan shape (the event
            # is marked processed whether or not
            # its type replays, canvas.py
            # playbackevent). It does not block the
            # queue: the scan continues, so a later
            # due prompt fires in this same
            # evaluation and a later countdown can
            # show. A showing countdown comes down
            # with it; it can only be this event
            # warning, because an earlier warning
            # or beyond lead event would have set
            # blocked above. Behind a blocker the
            # event waits like every due event, so
            # ghost order holds whole, except in
            # Mixed (HUNT-1012): a due off Heat
            # behind a blocker and a due off Drop
            # behind a blocked Heat or a showing
            # countdown were never consumed, and a
            # silent consumption breaks no prompt
            # order. BT and Time modes keep the
            # waiting rule.
            if not playback_due_enabled(kind) and (
                    mode == 'Mixed'
                    or (not blocked
                        and aid_candidate is None)):
                fired.append(_playback_key(e))
                _writes = [('_PlaybackFiredJson',
                            system.util.jsonEncode(
                                fired))]
                if countdown \
                        and aid_candidate is None:
                    _writes += [('PlaybackText', ''),
                                ('PlaybackActive',
                                 False)]
                    countdown = False
                    showing = ''
                write_members(_writes)
                continue
            if (blocked or aid_candidate is not None) \
                    and not _drop_jump:
                # HUNT-758 (round 96): the aid scan
                # continued past a due but blocked
                # event and counted down a later
                # one, a warning for an event that
                # cannot prompt next while the due
                # prompt waits behind the dismissed
                # countdown ahead of it. No later
                # countdown shows (due_blocked
                # below) and a standing countdown
                # for a later event comes down at
                # the end of the scan; HUNT-1012
                # keeps scanning only so a Drop due
                # by time behind it can prompt.
                due_blocked = True
                blocked = True
                continue
            # Fire the earliest due event only; the
            # next temp change fires the next one, so
            # prompts never stack. A showing
            # countdown is replaced in place.
            fired.append(_playback_key(e))
            write_members([('PlaybackText', text),
                           ('PlaybackActive', True),
                           ('_PlaybackFiredJson',
                            system.util.jsonEncode(
                                fired))])
            return
        # The earliest unfired event is still ahead.
        if beyond:
            # HUNT-891: keep scanning for a later
            # ramp in its widened window. This
            # event still blocks every due prompt
            # and ordinary countdown behind it,
            # aid off and dismissed included,
            # because the beyond check runs
            # before the aid check. A stale
            # countdown comes down at the end of
            # the scan when nothing shows.
            blocked = True
            beyond_block = True
            continue
        aid_key = 'aid:' + _playback_key(e)
        # HUNT-780: a kind with its aid toggle off
        # reads exactly like an aid-dismissed
        # event: no countdown, later kinds still
        # count down, due prompt still fires in
        # ghost order unless its due toggle is
        # off too (HUNT-993).
        if aid_key in fired \
                or not playback_aid_enabled(kind):
            # HUNT-668 (round 88): this event's
            # countdown was dismissed; the NEXT
            # event inside the lead still counts
            # down. Returning at the first unfired
            # event suppressed the Heat warning
            # behind a dismissed Fan warning when
            # the windows overlapped, exactly the
            # close events case the lead exists
            # for. The dismissed event's due
            # prompt still fires first: due checks
            # run in ghost order above, and a later
            # already-due BT event blocks behind it
            # (HUNT-745).
            blocked = True
            continue
        if due_blocked or aid_candidate is not None:
            # HUNT-1012: the first countdown
            # candidate stands and no countdown
            # shows behind a due blocked event;
            # the scan goes on only for a Drop
            # due by time (and Mixed due off
            # consumption) behind them.
            blocked = True
            continue
        if beyond_block and not (
                ramp_target is not None
                and not by_bt
                and left > aid_lead):
            # HUNT-891: only the widened part of
            # a time ramp window shows past an
            # earlier beyond-lead event. A BT
            # countdown, a plain step warning or
            # a ramp already inside the normal
            # lead keeps ghost order and waits.
            # HUNT-999: that widened glide also
            # shows past an earlier BT triggered
            # event beyond its degree lead. The
            # strict beyond_bt_block silenced a
            # time ramp glide whose whole point
            # is arriving early, behind a temp
            # crossing that may be minutes off,
            # while the same glide showed past a
            # time beyond lead event; the glide
            # is guidance only and the due
            # prompts behind the BT event still
            # keep ghost order.
            blocked = True
            continue
        # HUNT-669 (round 88): the aid key is
        # written on dismiss only (dismiss_prompt),
        # never on display. Writing it here made
        # toggling playback off and on, or swapping
        # the ghost away and back, a dismiss the
        # user never pressed.
        if by_bt:
            aid_text = playback_aid_bt_text(
                kind, lvl, deg_left, first_known)
            head = aid_text.split(': ')[0] + ': '
        else:
            aid_text = playback_aid_text(
                kind, lvl, max(1, left),
                first_known)
            head = aid_text.split(': ')[0] + ': '
        # HUNT-878: inside the window a ramping
        # kind shows its interpolated target; once
        # the target reaches the next level (the
        # lookahead hold) the plain step warning
        # takes over, and the due prompt at the
        # event second is unchanged either way.
        if ramp_target is not None \
                and ramp_target != lvl:
            aid_text = playback_ramp_text(
                kind, lvl, ramp_target, head)
        # HUNT-1012: hold the countdown as a
        # candidate and keep scanning; a Drop
        # due by time behind it prompts instead
        # of waiting behind a warning.
        aid_candidate = aid_text
        blocked = True
        continue
    if aid_candidate is not None:
        if aid_candidate != showing or not countdown:
            write_members(
                [('PlaybackText', aid_candidate),
                 ('PlaybackActive', True)])
    elif countdown:
        # Every event fired or junk, or a due
        # prompt waits behind a blocker: no
        # countdown stands over nothing.
        write_members([('PlaybackText', ''),
                       ('PlaybackActive', False)])


def _suggestion_threshold(text):
    """The crossed temp a standing suggestion text
    names, or None when the text is not the
    crossing shape evaluate_suggestions writes."""
    if not isinstance(text, basestring):
        return None
    # 'BT crossed 295 F, stamp Dry End?', and
    # HUNT-926 the renamed label shape ('Bean
    # Temp crossed 295 F, ...'): the label may
    # carry spaces, so the threshold reads off
    # the crossed marker, not a fixed word slot.
    # HUNT-946: the label itself may carry the
    # word crossed ('A crossed B crossed 295
    # F, ...'), so scan every marker and take
    # the last one a number and the F unit
    # follow, the shape evaluate_suggestions
    # writes; a bare last number is the
    # fallback for a text without the unit.
    _found = None
    _bare = None
    _at = text.find(' crossed ')
    while _at > 0:
        _rest = text[_at + 9:].split(' ')
        if _rest:
            try:
                _val = float(_rest[0])
            except Exception:
                _val = None
            if _val is not None:
                _bare = _val
                if len(_rest) > 1 \
                        and _rest[1].startswith('F'):
                    _found = _val
        _at = text.find(' crossed ', _at + 1)
    if _found is not None:
        return _found
    return _bare


def _clear_stale_suggestion():
    """Take a standing suggestion down when the
    threshold it names is no longer the effective
    threshold for its kind (HUNT-692, round 89):
    PhaseFromBg turned off, the ghost cleared, or
    a ghost swap restaged a different phase temp
    left the strip urging a stamp against a
    threshold that no longer exists, because
    evaluate_suggestions returned early on
    SuggestionActive. The HUNT-408 shape: the
    latch keeps its state, so a presented
    suggestion stays consumed and an unpresented
    one can re-raise at the new threshold on the
    next evaluation. A suggestion naming the
    standing threshold is untouched. Returns True
    when it cleared."""
    try:
        vals = read_members(
            ['SuggestionActive', 'SuggestionKind',
             'SuggestionText', 'TargetDryEndTempF',
             'TargetFCTempF'])
        if not vals['SuggestionActive']:
            return False
        kind = vals['SuggestionKind']
        if kind == 'DryEnd':
            target = vals['TargetDryEndTempF']
            bg = bg_phase_temps()[0]
        elif kind == 'FCStart':
            target = vals['TargetFCTempF']
            bg = bg_phase_temps()[1]
        else:
            return False
        if bg is not None:
            target = bg
        named = _suggestion_threshold(
            vals['SuggestionText'])
        if named is None or not _finite(target):
            return False
        if abs(named - float(target)) < 0.001:
            return False
        write_members([('SuggestionText', ''),
                       ('SuggestionActive', False),
                       ('SuggestionKind', '')])
        return True
    except:
        # Bare except (HUNT-36): a fault costs the
        # clearing, never the caller.
        return False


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
        # HUNT-692: the phase source changed under
        # a standing suggestion (PhaseFromBg off,
        # ghost cleared or swapped); its threshold
        # no longer exists, so it comes down the
        # HUNT-408 way, latch state kept.
        if _clear_stale_suggestion():
            return
        # HUNT-670 (round 88): a suggestion raised
        # behind playback keeps its latch until it
        # is presented. Dismissing the playback now
        # leaves it standing on the strip, so the
        # first evaluation that sees it presented
        # consumes the latch, the HUNT-318 rule at
        # presentation time. Without this a
        # dismissed suggestion re-raised once more
        # before its latch ever landed.
        if not vals['PlaybackActive']:
            if kind == 'DryEnd' \
                    and not vals['_DrySuggested']:
                write_members([('_DrySuggested', True)])
            elif kind == 'FCStart' \
                    and not vals['_FcSuggested']:
                write_members([('_FcSuggested', True)])
        return
    if vals['State'] != 'Roasting':
        return
    # HUNT-836: a spike temp suggests nothing and
    # spends no latch; the crossing it fakes is
    # not a reading.
    if _live_bt(temp) is None:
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
    # HUNT-682: while phases from background is on
    # and the ghost staged phase temps, the
    # suggestion thresholds are the ghost's Dry End
    # and FC temps (Artisan phases[1] and phases[2]
    # from the background), not the saved scalars.
    _bg_dry, _bg_fc = bg_phase_temps()
    if _bg_dry is not None:
        dry_tgt = _bg_dry
    if _bg_fc is not None:
        fc_tgt = _bg_fc
    # HUNT-694: stamp 0 is stamped, the HUNT-621
    # read; the or -1 form suggested Dry End for a
    # phase stamped in the charge second and let
    # an FC stamp at 0 fail to block it.
    if (vals['SuggestDryEndEnabled']
            and not vals['_DrySuggested']
            and (vals['DryEndElapsedSec'] is None
                 or vals['DryEndElapsedSec'] < 0)
            and (vals['FirstCrackStartElapsedSec'] is None
                 or vals['FirstCrackStartElapsedSec'] < 0)
            and _finite(dry_tgt) and float(dry_tgt) > 0
            and temp >= float(dry_tgt)):
        pairs = [('SuggestionText',
                  '%s crossed %g F, stamp Dry End?'
                  % (bt_label(), float(dry_tgt))),
                 ('SuggestionActive', True),
                 ('SuggestionKind', 'DryEnd')]
        if not vals['PlaybackActive']:
            pairs.append(('_DrySuggested', True))
        write_members(pairs)
        return
    if (vals['SuggestFcEnabled']
            and not vals['_FcSuggested']
            and (vals['FirstCrackStartElapsedSec'] is None
                 or vals['FirstCrackStartElapsedSec'] < 0)
            # HUNT-409 (polish round 56): the Artisan
            # shape in this function's docstring checks
            # FCs and FCe both unstamped, but the code
            # only checked FC Start, so with FC End
            # already stamped (an out of order stamp is
            # a library path) the FC Start suggestion
            # still fired for a window that had already
            # closed.
            and (vals['FirstCrackEndElapsedSec'] is None
                 or vals['FirstCrackEndElapsedSec'] < 0)
            and _finite(fc_tgt) and float(fc_tgt) > 0
            and temp >= float(fc_tgt)):
        pairs = [('SuggestionText',
                  '%s crossed %g F, stamp FC Start?'
                  % (bt_label(), float(fc_tgt))),
                 ('SuggestionActive', True),
                 ('SuggestionKind', 'FCStart')]
        if not vals['PlaybackActive']:
            pairs.append(('_FcSuggested', True))
        write_members(pairs)


def dismiss_prompt():
    """Prompt strip Dismiss button (thin handler target):
    clear what the strip is showing. A dismissed playback
    event stays fired (it does not re-prompt) and a dismissed
    suggestion stays latched for this roast; stamping the
    event is the other way a suggestion clears."""
    # HUNT-491 (polish round 70): Dismiss is a deliberate
    # keep-roasting tap, so it disarms a pending Abort
    # like every other roast-continuing control; the arm
    # toast promises keeping roasting cancels.
    set_abort_armed(False)
    vals = read_members(['PlaybackText', 'PlaybackActive',
                         '_PlaybackFiredJson'])
    showing = vals['PlaybackText'] or ''
    if vals['PlaybackActive']:
        # HUNT-670 (round 88): dismiss clears only
        # what the strip shows. Playback takes the
        # strip over a suggestion, and clearing
        # both killed a presented suggestion whose
        # latch was already consumed: dismissing a
        # Fan countdown silently lost the Dry End
        # suggestion it covered. The suggestion
        # stands and reappears; a second tap
        # dismisses it on its own.
        pairs = [('PlaybackText', ''),
                 ('PlaybackActive', False)]
        if showing.startswith(PLAYBACK_AID_PREFIX):
            # HUNT-669: the aid key lands here, on
            # the explicit dismiss of the countdown
            # the strip is showing, identified by
            # its kind and level text: the earliest
            # unfired event of that kind and level
            # whose aid is not already dismissed is
            # the one counting down (an earlier
            # twin would be fired or dismissed).
            events = background_events()
            fired = _fired_keys(
                vals['_PlaybackFiredJson'], events,
                _playback_key)
            what = showing.split(': ', 1)[-1]
            # HUNT-896 (round 106): a ramp line
            # names its kind, moving target and
            # destination level ('Fan ramp 6.8
            # to 7'), so it identifies the
            # counting event by kind and level.
            # Kind alone silenced a never shown
            # event after a ghost restage swapped
            # the standing line's event for a
            # different level of the same kind.
            ramp_kind = None
            ramp_lvl = None
            for _k in ('Fan', 'Heat'):
                if what.startswith(_k + ' ramp '):
                    ramp_kind = _k
                    _tail = what.rsplit(' to ', 1)
                    if len(_tail) == 2:
                        try:
                            ramp_lvl = int(_tail[1])
                        except Exception:
                            ramp_lvl = None
            for e in events:
                if _playback_key(e) in fired:
                    continue
                read = _playback_event_read(e)
                if read is None:
                    continue
                _et, kind, lvl, _text, _bt, _from, \
                    _first = read
                name = 'Drop' if kind == 'Drop' else (
                    '%s %d%s' % (
                        kind, lvl,
                        ', first recorded'
                        if _first else ''))
                aid_key = 'aid:' + _playback_key(e)
                if (name == what or (
                        kind == ramp_kind
                        and lvl == ramp_lvl)) \
                        and aid_key not in fired:
                    fired.append(aid_key)
                    pairs.append(
                        ('_PlaybackFiredJson',
                         system.util.jsonEncode(fired)))
                    break
        write_members(pairs)
        return
    write_members([('SuggestionText', ''),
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


def analyzer_values(points, rors, t_sec, ghost_shown=True):
    """Analyzer readout values at one elapsed time (item 13):
    BT and RoR interpolated over the curve's own samples and
    its one RoR implementation output, ghost BT interpolated
    over the staged background, and the deviation between
    them. points: [(t, bt)], rors: [(t, ror_or_None)] aligned
    with points. Returns a dict with None where a value does
    not exist at that time. ghost_shown False dashes the
    ghost and deviation fields: the live readout follows the
    ghost display toggles, the same rule the delta strip
    follows, so hiding the ghost never leaves its numbers
    describing hidden ink. The detail readout keeps the
    default and always reads the staged ghost."""
    # HUNT-271 (polish round 41): the working pairs are
    # filtered to finite values before interpolation.
    # A NaN or Infinity sample (a probe glitch on the
    # live path, a stored series temp on the detail
    # path) interpolated to itself and _analyzer_write
    # published the literal text 'nan' / 'inf' as the
    # readout; a non-finite sample is a gap, and the
    # interpolation fills a gap honestly.
    # HUNT-675: covered reads for BT, RoR and
    # ghost alike; the analyzer printed values
    # across a 600 s hole while the mark delta on
    # the same curve said outside the curve.
    bt = interp_covered(
        [(float(t), float(v)) for t, v in points
         if _finite(v)], float(t_sec))
    ror_pairs = [(float(t), float(r)) for t, r in rors
                 if r is not None and _finite(r)]
    ror = interp_covered(ror_pairs, float(t_sec)) \
        if ror_pairs else None
    bg = interp_covered(background_points(),
                        float(t_sec)) \
        if ghost_shown else None
    return {'t': float(t_sec), 'bt': bt, 'ror': ror, 'bg': bg,
            'dev': (bt - bg) if (bt is not None and bg is not None)
            else None}


def _analyzer_write(prefix_paths, vals):
    """Publish one analyzer readout to a set of tags. Paths are
    full tag paths (the live readout lives on CurrentBatch
    members, the detail readout on the DetailAnalyzer folder),
    so this takes an explicit path map."""
    def fmt(v, suffix=''):
        return '--' if v is None else '%.1f%s' % (
            nz(v, 1), suffix)
    system.tag.writeBlocking(
        [prefix_paths['timeText'], prefix_paths['btText'],
         prefix_paths['rorText'], prefix_paths['bgText'],
         prefix_paths['devText'], prefix_paths['btF'],
         prefix_paths['rorF'], prefix_paths['bgF'],
         prefix_paths['devF'], prefix_paths['hasBg']],
        [_mmss(vals['t']), fmt(vals['bt']), fmt(vals['ror']),
         fmt(vals['bg']),
         '--' if vals['dev'] is None else '%+.1f'
         % nz(vals['dev'], 1),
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
    # The ghost fields follow Show and BT, and
    # Show Full off clips them to the ghost
    # CHARGE to DROP window, matching the ink
    # and the delta strip on the same chart.
    _ghost_shown = ghost_display_on('show') \
        and ghost_display_on('bt') \
        and (ghost_display_on('full')
             or ghost_in_window(t, ghost_window()))
    _analyzer_write(_live_analyzer_paths(),
                    analyzer_values(pts, rors, t,
                                    _ghost_shown))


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


# ------------------------------------------------------- analyzer A/B marks
# HUNT-611 (round 83): Artisan crosshair A/B marks on
# the analyzer strip, RoastPage and BatchDetail. The
# marks are session view props (analyzerMarkA/B in
# elapsed seconds, -1 unset; analyzerMarkText the
# frozen delta line; analyzerMarkBatch the batch the
# pair belongs to), strip only in v1: no chart lines,
# so nothing new can overlap chart text and nothing
# moves during a roast. The delta text freezes at
# capture; moving the cursor afterwards never
# rewrites a measurement already taken.

def _mark_mmss(sec):
    sec = int(round(abs(float(sec))))
    return '%d:%02d' % (sec // 60, sec % 60)


def _mark_num(v):
    # HUNT-624: -0.0 reads as 0.0 in every mark field.
    # HUNT-665: values that round to zero at the
    # printed one decimal read 0.0 too (nz).
    return nz(v, 1)


def analyzer_mark_delta(points, rors, a, b):
    """Pure A/B delta text (HUNT-611): signed B minus
    A delta time, delta BT, average RoR over the
    span (60 * dBT / dSec, the Artisan crosshair
    math) and delta RoR, dash when either RoR is
    missing. points [(t, bt)], rors [(t, ror_or_None)]
    aligned with points, a and b elapsed seconds.
    A equal B says so instead of dividing by zero."""
    if a is None or b is None:
        return ''
    a = float(a)
    b = float(b)
    if a == b:
        return 'A = B at %s, delta 0' % _mark_mmss(a)
    # HUNT-627: a mark inside a sample gap over 120
    # seconds is not a measurement (the HUNT-623 event
    # RoR rule); interpolation across the hole used to
    # present invented temps and RoR as read values.
    def _bracket_gap(pairs, t):
        prev = None
        for pt, _v in pairs:
            if pt >= t:
                if prev is None or pt == t:
                    return 0.0
                return pt - prev
            prev = pt
        return 0.0
    bt_pairs = [(float(t), float(v)) for t, v in points
                if _finite(v)]
    bt_a = interp_at(bt_pairs, a)
    bt_b = interp_at(bt_pairs, b)
    if bt_a is None or bt_b is None \
            or _bracket_gap(bt_pairs, a) > 120.0 \
            or _bracket_gap(bt_pairs, b) > 120.0:
        return 'Marks outside the curve.'
    d_sec = b - a
    d_bt = bt_b - bt_a
    avg_ror = 60.0 * d_bt / d_sec
    ror_pairs = [(float(t), float(r)) for t, r in rors
                 if r is not None and _finite(r)]
    ror_a = interp_at(ror_pairs, a) if ror_pairs \
        and _bracket_gap(ror_pairs, a) <= 120.0 else None
    ror_b = interp_at(ror_pairs, b) if ror_pairs \
        and _bracket_gap(ror_pairs, b) <= 120.0 else None
    d_ror = ('%+.1f' % _mark_num(ror_b - ror_a)) \
        if ror_a is not None and ror_b is not None \
        else '--'
    # HUNT-700 (round 89): RoRoR, the RoR slope
    # over the span in F/min per min (Artisan
    # deltadelta between the marks), from the same
    # two RoR reads dRoR uses. Reversed marks keep
    # the forward slope sign: both differences
    # flip. Dash when either RoR is missing, the
    # dRoR rule.
    roror = ('%+.1f/m' % _mark_num(
        60.0 * (ror_b - ror_a) / d_sec)) \
        if ror_a is not None and ror_b is not None \
        else '--'
    return ('%s%s  %+.1fF  avgRoR %.1f  dRoR %s  '
            'RoRoR %s' % (
                '-' if d_sec < 0 else '',
                _mark_mmss(d_sec), _mark_num(d_bt),
                _mark_num(avg_ror), d_ror, roror))


def analyzer_mark_batch_guard(self, batch_number,
                              epoch=None):
    """Clear a stale mark pair when the batch under
    the strip changes (HUNT-611), when a pair recorded
    with no batch meets a real batch, or when the
    curve epoch moved (HUNT-627: charge or reset
    discarded the curve the marks were taken on, even
    under a reused batch number). Returns True when
    it cleared. epoch None is the BatchDetail strip,
    whose pair is keyed by batch alone."""
    c = self.view.custom
    try:
        recorded = int(getattr(c, 'analyzerMarkBatch', 0)
                       or 0)
    except Exception:
        recorded = 0
    try:
        current = int(batch_number or 0)
    except Exception:
        current = 0
    stale = bool(current and recorded != current)
    if epoch is not None:
        try:
            recorded_epoch = int(getattr(
                c, 'analyzerMarkEpoch', -1))
        except Exception:
            recorded_epoch = -1
        has_marks = False
        for _prop in ('analyzerMarkA', 'analyzerMarkB'):
            try:
                if int(getattr(c, _prop, -1)) >= 0:
                    has_marks = True
            except Exception:
                pass
        if has_marks and recorded_epoch != int(epoch):
            stale = True
    if stale:
        c.analyzerMarkA = -1
        c.analyzerMarkB = -1
        c.analyzerMarkText = ''
        c.analyzerMarkBatch = current
        if epoch is not None:
            c.analyzerMarkEpoch = int(epoch)
        return True
    return False


def _analyzer_mark_guard_live(self):
    """HUNT-655 (round 87): run the mark batch and
    epoch guard against the live workspace. The
    guard only ran at page startup and capture, so
    an in-page Reset or Charge left a stale A/B
    pair and its frozen delta standing over the
    new roast. The RoastPage mark button and text
    bindings trigger on BatchNumber and CurveEpoch
    and transform through here, so the epoch bump
    charge and reset already make clears the marks
    on the open page."""
    try:
        vals = read_members(['BatchNumber'])
        analyzer_mark_batch_guard(
            self, vals['BatchNumber'], curve_epoch())
    except:
        # Bare except (HUNT-36): a guard fault costs
        # the clearing, never the binding.
        pass


def analyzer_mark_button_text(self, which):
    """Binding transform for the RoastPage mark
    buttons (HUNT-655): guard first, then the
    button text from the surviving mark."""
    _analyzer_mark_guard_live(self)
    try:
        mark = int(getattr(
            self.view.custom,
            'analyzerMark' + which, -1))
    except Exception:
        mark = -1
    if mark >= 0:
        return '%s %s' % (which, _mmss(mark))
    return 'Set ' + which


def analyzer_mark_line_text(self):
    """Binding transform for the RoastPage mark
    delta label (HUNT-655): guard first, then the
    frozen text of the surviving pair."""
    _analyzer_mark_guard_live(self)
    text = getattr(self.view.custom,
                   'analyzerMarkText', '')
    return text if isinstance(text, basestring) else ''


def analyzer_mark_capture(self, which, points, rors,
                          cursor_sec, batch_number,
                          epoch=None):
    """Shared mark capture for both strips
    (HUNT-611). which is 'A', 'B' or 'clear'. The
    cursor resolves the way the analyzer refresh
    resolves it: -1 or missing is the last sample,
    anything else clamps into the curve. No points
    is a truthful text, never a fabricated mark."""
    c = self.view.custom
    for prop, dflt in (('analyzerMarkA', -1),
                       ('analyzerMarkB', -1),
                       ('analyzerMarkText', ''),
                       ('analyzerMarkBatch', 0),
                       ('analyzerMarkEpoch', -1)):
        if not hasattr(c, prop):
            setattr(c, prop, dflt)
    analyzer_mark_batch_guard(self, batch_number, epoch)
    try:
        current = int(batch_number or 0)
    except Exception:
        current = 0
    if which == 'clear':
        c.analyzerMarkA = -1
        c.analyzerMarkB = -1
        c.analyzerMarkText = ''
        c.analyzerMarkBatch = current
        if epoch is not None:
            c.analyzerMarkEpoch = int(epoch)
        return
    if which not in ('A', 'B'):
        return
    if not points:
        # HUNT-627: no curve means no marks; the old
        # pair used to survive under this text and mix
        # into the next roast.
        c.analyzerMarkA = -1
        c.analyzerMarkB = -1
        c.analyzerMarkText = 'No curve samples to mark.'
        c.analyzerMarkBatch = current
        if epoch is not None:
            c.analyzerMarkEpoch = int(epoch)
        return
    if cursor_sec is None or not _finite(cursor_sec) \
            or float(cursor_sec) < 0:
        t = float(points[-1][0])
    else:
        t = float(cursor_sec)
    t = max(float(points[0][0]),
            min(float(points[-1][0]), t))
    t = int(round(t))
    if which == 'A':
        c.analyzerMarkA = t
    else:
        c.analyzerMarkB = t
    c.analyzerMarkBatch = current
    if epoch is not None:
        c.analyzerMarkEpoch = int(epoch)
    a = c.analyzerMarkA
    b = c.analyzerMarkB
    if a is not None and b is not None \
            and int(a) >= 0 and int(b) >= 0:
        c.analyzerMarkText = analyzer_mark_delta(
            points, rors, int(a), int(b))
    else:
        other = 'B' if which == 'A' else 'A'
        c.analyzerMarkText = (
            'Mark %s set at %s; set %s to compare.'
            % (which, _mark_mmss(t), other))


def analyzer_mark(self, which):
    """RoastPage analyzer mark buttons (HUNT-611):
    capture at the live AnalyzerSec cursor over
    curve_points with the live RoR series, the same
    source update_analyzer reads. Page startup and
    the capture both run the batch and epoch guard,
    so a pair from a discarded curve never stands
    over a new roast (HUNT-627)."""
    points = curve_points()
    pts = [(float(p['t']), float(p['bt']))
           for p in points]
    rors = compute_ror_series(pts, ror_params(),
                              offline=False) \
        if pts else []
    vals = read_members(['AnalyzerSec', 'BatchNumber'])
    analyzer_mark_capture(self, which, pts, rors,
                          vals['AnalyzerSec'],
                          vals['BatchNumber'],
                          epoch=curve_epoch())


# ------------------------------------------------------- Tier 3 items 15, 16
# Curve display options (item 15) and phases from background with
# phase band shading (item 16).
#
# Item 15 lives mostly in the chart prop bindings (the Settings
# Display tags bind straight onto the series lineWidth, lineStyle
# and RoR fillOpacity in the view; _sized_markers puts the marker
# size on each reference line), because series props are view data. The defaults on
# those tags (BT width 3 solid, RoR width 2 solid, ghost width 2
# solid, RoR fill off, marker size 4) reproduce the pre Tier 3
# look exactly. What the library owns for item 15 is the RoR fill
# and band AREA data below: the charts that shade are canvas area
# charts, whose series carry fillColor and fillOpacity (0 draws a
# plain line), and the band series are dataset columns, composed
# here like every other overlay.
#
# Item 16 phase bands: the canvas line chart exposes no markArea
# config in this build (its series schema has visible, value,
# label, dataLabels, referenceLines, line, smooth, points and
# advanced only), so bands use the closest honest mechanism the
# app already uses for overlays: extra LiveCurveDS columns built
# here. Each band column holds the bean axis top at every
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

# HUNT-925 (round 108): the band top is the
# validated axis max, read at build time in
# build_live_curve. The fixed 460 F top left an
# unshaded strip under the shipped 520 F axis
# and, past a lowered axis max, sat outside
# the axis where the canvas drops the segment,
# so the bands vanished with no note.
BAND_COLS = ('bandDry', 'bandMai', 'bandDev', 'bandCool')


def bg_phase_temps():
    """HUNT-682 (round 88): the staged ghost phase
    temp targets as (dry_temp, fc_temp), each a
    float or None. Read only while PhaseFromBg is
    on, the phase_band_ranges gate; a staged 0 or
    junk value is no target. Suggestion thresholds
    and projection milestones read these; the
    saved target scalars are never written.

    HUNT-690 (round 89): the temps also need the
    band rule ordered seconds (dry, FC, drop
    staged in roast order). A ghost with missing
    or out of order phase seconds gave bands from
    the saved targets and suggestion thresholds
    from the ghost, two phase sources at once; one
    gate now decides both.

    HUNT-691 (round 89): the pair must cohere.
    Each temp range checked alone let an inverted
    pair (Dry 400, FC 300) fire the FC suggestion
    before Dry End, and a floor Dry temp (50 F)
    fire right after the turning point. A temp
    under 150 F is no phase temp (below any
    turning point), and a Dry temp not below the
    FC temp refuses the pair as no target, so the
    saved scalars govern."""
    try:
        vals = read_members(
            ['PhaseFromBg', 'BgPhaseDrySec',
             'BgPhaseFcSec', 'BgPhaseDropSec'])
        if not vals['PhaseFromBg']:
            return (None, None)
        bg_dry = vals['BgPhaseDrySec'] or -1
        bg_fc = vals['BgPhaseFcSec'] or -1
        bg_drop = vals['BgPhaseDropSec'] or -1
        if not (bg_dry > 0 and bg_fc > bg_dry
                and bg_drop > bg_fc):
            return (None, None)
        staged = system.tag.readBlocking(
            [BG_PHASE_DRY_TEMP_TAG,
             BG_PHASE_FC_TEMP_TAG])
        out = []
        for qv in staged:
            v = qv.value
            if isinstance(v, bool) \
                    or isinstance(v, basestring) \
                    or not _finite(v) \
                    or not 150.0 <= float(v) <= 500.0:
                out.append(None)
            else:
                out.append(float(v))
        if out[0] is not None and out[1] is not None \
                and not out[0] < out[1]:
            return (None, None)
        return (out[0], out[1])
    except:
        return (None, None)

def apply_batch_size_from_bg(grams):
    """Set the current charge weight from a loaded
    ghost when the BatchSizeFromBg toggle is on
    (Artisan setBatchSizeFromBackground: the
    template profile weight lands on load, and
    only with no foreground roast in progress).
    Both ghost routes call this after successful
    staging with the ghost charge weight in grams.
    Toggle off, a roast in progress (any State but
    Idle, so a finished unsaved roast keeps its
    own weight too), or a junk, zero, missing or
    out of range weight leaves ChargeWeightG
    untouched. The 1..2000 g band is the
    ChargeWeightG form clamp. Returns True when
    the weight was written."""
    if isinstance(grams, bool) \
            or isinstance(grams, basestring) \
            or not _finite(grams):
        return False
    grams = float(grams)
    if not 1.0 <= grams <= 2000.0:
        return False
    try:
        on = system.tag.readBlocking(
            [BATCH_SIZE_FROM_BG_TAG])[0].value
    except:
        return False
    if not on:
        return False
    try:
        state = read_members(['State'])['State']
    except:
        return False
    if state != 'Idle':
        return False
    write_members([('ChargeWeightG', grams)])
    return True


def stage_bg_phases(dry_sec, fc_sec, drop_sec,
                    dry_temp=None, fc_temp=None):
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
        # HUNT-840: the house 7200 s cap and the
        # bool rule join the read, the
        # build_background_events _sec rule. A
        # phantom drop at 999999 staged here while
        # the playback builder capped it, so AUC
        # target, similarity and phase bands read a
        # drop the events never carried; True read
        # as 1 second.
        if isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not _finite(v):
            return -1
        f = float(v)
        return int(f) if 0 <= f <= 7200 else -1
    write_members([('BgPhaseDrySec', _i(dry_sec)),
                   ('BgPhaseFcSec', _i(fc_sec)),
                   ('BgPhaseDropSec', _i(drop_sec))])
    # HUNT-682: the ghost Dry End and FC event
    # temps stage beside their seconds (Artisan
    # phasesfromBackground). Strict read, the
    # plan band; anything else stages 0, no
    # target, so a restage without temps never
    # leaves the previous ghost's temps standing.
    def _temp(v):
        if isinstance(v, bool) \
                or isinstance(v, basestring) \
                or not _finite(v) \
                or not 50.0 <= float(v) <= 500.0:
            return 0.0
        return float(v)
    try:
        system.tag.writeBlocking(
            [BG_PHASE_DRY_TEMP_TAG,
             BG_PHASE_FC_TEMP_TAG],
            [_temp(dry_temp), _temp(fc_temp)])
    except:
        pass
    # HUNT-692: a ghost swap restaging different
    # phase temps takes a standing ghost threshold
    # suggestion down at once, not on the next
    # temp tick.
    _clear_stale_suggestion()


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
    # HUNT-952: symbolic channel functions shape
    # the drawn BT and RoR only. BTfunction
    # transforms the bean list first and RoR
    # derives from the transformed curve, the
    # Artisan order; DeltaBTfunction then
    # transforms that RoR before the display
    # gate below, so the clip reads the
    # transformed value. Empty functions leave
    # every list exactly as shipped. Stored
    # samples and every raw surface are
    # untouched (see the chanfn section note).
    _btfn, _dfn = chanfn_settings()
    _times = [float(p['t']) for p in points]
    draw_bt = [p['bt'] for p in points]
    draw_pts = pts
    if _btfn or _dfn:
        _ev_vals = read_members([
            'DryEndElapsedSec',
            'FirstCrackStartElapsedSec',
            'FirstCrackEndElapsedSec',
            'SecondCrackStartElapsedSec',
            'SecondCrackEndElapsedSec',
            'DropElapsedSec'])
        def _ev_sec(_m):
            _v = _ev_vals.get(_m)
            return float(_v) if _finite(_v) \
                and float(_v) >= 0 else None
        _chan_events = {
            'CHARGE': 0.0,
            'DRY': _ev_sec('DryEndElapsedSec'),
            'FCs': _ev_sec(
                'FirstCrackStartElapsedSec'),
            'FCe': _ev_sec(
                'FirstCrackEndElapsedSec'),
            'SCs': _ev_sec(
                'SecondCrackStartElapsedSec'),
            'SCe': _ev_sec(
                'SecondCrackEndElapsedSec'),
            'DROP': _ev_sec('DropElapsedSec'),
            'COOL': cool_elapsed_sec()}
        # HUNT-984: bCHARGE..bCOOL read the
        # staged ghost in channel functions too.
        _chan_ghost = background_points()
        _chan_gev = background_main_events()
        if _btfn:
            draw_bt = chanfn_bt(
                _btfn, _times, draw_bt,
                [r for _t, r in rors],
                events=_chan_events, chart='roast',
                ghost_bt=_chan_ghost,
                ghost_events=_chan_gev)
            draw_pts = list(zip(_times, draw_bt))
            # HUNT-972: a function-gapped sample
            # gaps its RoR too.
            rors = compute_ror_series(
                draw_pts, _params, offline=False,
                gap_none=True)
        if _dfn:
            rors = list(zip(_times, chanfn_ror(
                _dfn, _times, draw_bt,
                [r for _t, r in rors],
                events=_chan_events, chart='roast',
                ghost_bt=_chan_ghost,
                ghost_events=_chan_gev)))
    _ror_pre_gate = [r for _t, r in rors]
    # Artisan display convention:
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
    proj_pts = projection_points(draw_pts, rors)
    ror_proj_pts = ror_projection_points(draw_pts, rors)
    # HUNT-934: surviving values draw true; the
    # canvas chart drops segments past the set
    # RoR axis, so an out of range peak gaps
    # instead of plateauing at the axis edge,
    # and the auto fit reads the true max.
    rors = [(t, float(r)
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
    # HUNT-952: display smoothing shapes the
    # transformed bean list, the Artisan order
    # (transform, then smooth). A function that
    # gaps a sample leaves the list unsmoothed
    # rather than inventing the gapped values.
    display = display_smoothed(draw_bt) \
        if all(_finite(v) for v in draw_bt) \
        else list(draw_bt)
    # HUNT-663 (round 87): the raw bean map beside
    # the drawn one, for the ghost delta column
    # below. Display smoothing shapes the drawn
    # line only; the delta strip, the deviation
    # tile and the analyzer all read raw bean temp,
    # one bean definition on the screen.
    raw_bean = {}
    for p, (_t, r), disp, _drawn_bt in zip(
            points, rors, display, draw_bt):
        _s = grid_bucket(p['t'])
        # HUNT-952: the bgDelta column reads the
        # drawn bean list, so the strip describes
        # the curve on screen; the deviation tile
        # keeps the raw probe reading, named in
        # Settings.
        raw_bean[max(0, _s)] = _drawn_bt
        put(p['t'], 'bean', disp)
        put(p['t'], 'ror', r)
        put(p['t'], 'fan', float(p['fan']) if p['fan'] is not None
            else None)
        put(p['t'], 'heat', float(p['heat'])
            if p['heat'] is not None else None)
    for t, v in proj_pts:
        put(t, 'proj', v)
    for t, v in ror_proj_pts:
        # HUNT-712: a projected RoR at or below
        # zero is null, the HUNT-699 plan RoR
        # honesty rule. HUNT-934: above the set
        # axis it gaps like the measured line.
        if v is not None and float(v) > 0:
            put(t, 'rorProj', float(v))
    # HUNT-779: display toggles omit the ink,
    # never the math; columns stay in place
    # drawing nulls so the dataset shape holds.
    # The ghost display toggles gate the same
    # merge. Show off hides BT and RoR, BT off
    # hides the BT column alone, and Show Full
    # off clips both columns to the ghost
    # CHARGE to DROP window in the merge loop
    # below. Defaults draw the shipped columns
    # exactly.
    _show_ghost = ghost_display_on('show')
    _show_bg_bt = _show_ghost \
        and ghost_display_on('bt')
    _show_bg_ror = _show_ghost \
        and _root_bool_on(SHOW_GHOST_ROR_TAG)
    _ghost_window = None
    if _show_ghost and not ghost_display_on('full'):
        _ghost_window = ghost_window()
    for path, cols in ((BACKGROUND_DS, ('bg',)
                        if _show_bg_bt else ()),
                       (BGROR_DS, ('bgRor',)
                        if _show_bg_ror else ()),
                       (TARGET_DS, ('plan', 'planHi',
                                    'planLo', 'planRor'))):
        ds = system.tag.readBlocking([path])[0].value
        if ds is None:
            continue
        for i in range(ds.rowCount):
            t = ds.getValueAt(i, 't_stamp')
            if t is None:
                continue
            for col in cols:
                try:
                    v = ds.getValueAt(i, col)
                except:
                    # A TargetProfileDS written before
                    # HUNT-625 has no corridor or plan RoR
                    # columns; the next build_overlays
                    # rewrites the shape.
                    v = None
                if v is not None:
                    if col == 'planRor' and float(v) < 0:
                        # HUNT-699 (round 89): a falling
                        # plan segment reads null, not
                        # flat on the axis floor. A
                        # TargetProfileDS staged before
                        # the overlay builder nulled
                        # negative plan RoR still merges
                        # honestly here.
                        continue
                    # HUNT-934: ghost and plan RoR
                    # draw true and gap outside the
                    # set axis, like the live RoR.
                    _sec = (long(t.getTime())
                            - AXIS_BASE_MS) / 1000.0
                    # Show Full off clips the
                    # ghost columns to the ghost
                    # CHARGE to DROP window; plan
                    # columns never clip.
                    if col in ('bg', 'bgRor') \
                            and _ghost_window \
                            is not None and not \
                            ghost_in_window(
                                _sec, _ghost_window):
                        continue
                    put(_sec, col, float(v))
    # Phase bands (Tier 3 item 16, polish round 1 item 1):
    # each band contributes ONLY its two boundary seconds.
    # The band series run connectNulls, so the two points
    # draw the full strip and the chart fills under these
    # width 0 series, shading the strip behind the curves.
    # The band columns change only when a phase boundary
    # changes, never on an ordinary tick.
    if _root_bool_on(SHOW_PHASE_BANDS_TAG):
        _band_top = bt_axis_pair()[1]
        for col, s, e in phase_band_ranges():
            put(s, col, _band_top)
            put(e, col, _band_top)
    # HUNT-641: the ghost delta column, bean minus
    # ghost at each grid second the bean line
    # carries, null across ghost gaps over 120 s and
    # outside the ghost range (ghost_delta_points).
    # Placed directly, never through put(), so the
    # delta cannot extend the grid past the curve it
    # describes. HUNT-663: raw bean temp, the
    # deviation tile's math; under display
    # smoothing the drawn bean read a spike 50 F
    # lower and the strip and tile gave opposite
    # signs at the same second.
    # The delta strip follows Show and BT, and
    # Show Full off clips its ghost pairs to
    # the same window, so the strip never
    # describes ghost ink the chart hides.
    if _show_bg_bt:
        _delta_pairs = background_points()
        if _ghost_window is not None:
            _delta_pairs = [
                _p for _p in _delta_pairs
                if ghost_in_window(_p[0],
                                   _ghost_window)]
        placed['bgDelta'] = ghost_delta_points(
            raw_bean, _delta_pairs)
    else:
        placed['bgDelta'] = {}
    # HUNT-864: math plotter slots over the recorded
    # samples. Equations read the standing tag; an
    # empty slot places nothing and its series hides
    # through the visibility binding. Placed directly
    # like bgDelta, never through put(), so a slot
    # cannot extend the grid past the curve. Ghost
    # pairs and event stamps feed B2/RB2 and the
    # event variables; scalars feed WEIGHTin and
    # friends. Any fault costs the plotter columns,
    # never the curve (bare except, HUNT-36).
    for _slot in range(1, 10):
        placed['plot%d' % _slot] = {}
    try:
        _eqs = plotter_equations()
        if not (any(_e.strip() for _e in _eqs)
                and points):
            # HUNT-881: publish the empty state so a
            # cleared equation or curve cannot leave
            # a stale draws claim or legend behind.
            plotter_write_state('live', _eqs, None, [])
        if any(_e.strip() for _e in _eqs) and points:
            _vals = read_members([
                'ChargeWeightG', 'MoisturePct',
                'AmbientTempF', 'AmbientHumidityPct',
                'AmbientPressureHPa', 'AucBaseTempF',
                'AucTargetFMin', 'AucLiveFMin',
                'TargetDryEndTempF',
                'TargetFCTempF', 'DryEndElapsedSec',
                'FirstCrackStartElapsedSec',
                'FirstCrackEndElapsedSec',
                'SecondCrackStartElapsedSec',
                'SecondCrackEndElapsedSec',
                'DropElapsedSec',
                'TurningPointElapsedSec'])
            def _ev(_m):
                _v = _vals.get(_m)
                return float(_v) if _finite(_v) \
                    and float(_v) >= 0 else None
            _events = {
                'CHARGE': 0.0,
                'DRY': _ev('DryEndElapsedSec'),
                'FCs': _ev(
                    'FirstCrackStartElapsedSec'),
                'FCe': _ev('FirstCrackEndElapsedSec'),
                'SCs': _ev(
                    'SecondCrackStartElapsedSec'),
                'SCe': _ev('SecondCrackEndElapsedSec'),
                'DROP': _ev('DropElapsedSec'),
                'COOL': cool_elapsed_sec()}
            _ghost = background_points()
            _ghost_ror = []
            try:
                _bg_ds = system.tag.readBlocking(
                    [BGROR_DS])[0].value
                if _bg_ds is not None:
                    for _i in range(_bg_ds.rowCount):
                        _t = _bg_ds.getValueAt(
                            _i, 't_stamp')
                        _v = _bg_ds.getValueAt(
                            _i, 'bgRor')
                        if _t is not None \
                                and _v is not None:
                            _ghost_ror.append((
                                (long(_t.getTime())
                                 - AXIS_BASE_MS)
                                / 1000.0, float(_v)))
            except:
                _ghost_ror = []
            # HUNT-952: the plotter reads the
            # transformed channel as Y2 and R2,
            # the recorded channel Artisan's
            # plotter reads; with no functions
            # these are the raw lists exactly.
            _drawn, _notes = plotter_series(
                _eqs,
                [float(p['t']) for p in points],
                draw_bt,
                _ror_pre_gate,
                ghost_bt=_ghost,
                ghost_ror=_ghost_ror,
                fan=[p['fan'] for p in points],
                heat=[p['heat'] for p in points],
                events=_events,
                # HUNT-984: ghost event indexes.
                ghost_events=background_main_events(),
                scalars={
                    'WEIGHTin': _vals.get(
                        'ChargeWeightG'),
                    'MOISTUREin': _vals.get(
                        'MoisturePct'),
                    'aTMP': _vals.get('AmbientTempF'),
                    'aHUM': _vals.get(
                        'AmbientHumidityPct'),
                    'aPRE': _vals.get(
                        'AmbientPressureHPa'),
                    'AUCbase': _vals.get(
                        'AucBaseTempF'),
                    'AUCtarget': _vals.get(
                        'AucTargetFMin'),
                    # HUNT-882 (round 105): AUCvalue
                    # wires to the live AUC; neither
                    # producer supplied it before.
                    'AUCvalue': _vals.get(
                        'AucLiveFMin'),
                    'dryTempF': _vals.get(
                        'TargetDryEndTempF'),
                    'fcTempF': _vals.get(
                        'TargetFCTempF')},
                # HUNT-935: k/o map the effective
                # roast RoR axis onto the standing
                # BT axis, the axes this chart
                # draws.
                bt_axis=bt_axis_pair(),
                # HUNT-956: fitted from the rows
                # being staged (placed ror and
                # shown bgRor), not the dataset
                # being replaced.
                ror_axis=ror_axis_pair_for(
                    'roast',
                    [placed.get('ror', {}).items(),
                     placed.get('bgRor', {}).items()
                     if _show_bg_ror else []]))
            for _slot in range(9):
                _col = {}
                for _p, _v in zip(points,
                                  _drawn[_slot]):
                    if _v is not None:
                        _col[max(0, grid_bucket(
                            _p['t']))] = _v
                placed['plot%d' % (_slot + 1)] = _col
            # HUNT-881: notes and drawn flags reach
            # the editor note and series visibility.
            plotter_write_state(
                'live', _eqs, _drawn, _notes)
    except:
        for _slot in range(1, 10):
            placed['plot%d' % _slot] = {}
        try:
            plotter_write_state(
                'live', plotter_equations(), None,
                [])
        except:
            pass
    # HUNT-698: the phase average RoR step column.
    # Values come from phase_avg_ror_segments, the
    # gain line math; the in-progress phase measures
    # to the live bean temp, so its step value
    # updates each tick and nothing moves. Absent
    # phases stay null and the series runs
    # connectNulls off, so a step never bridges a
    # phase that does not exist. Placed directly,
    # never through put(), so the column cannot
    # extend the grid past the curve it describes,
    # the bgDelta rule. HUNT-958: true values
    # like every drawn RoR since HUNT-934 (the
    # old HUNT-160 clamp comment was stale); a
    # greens based Drying average past the
    # axis top gaps there, and phase RoR does
    # not count toward the auto fit.
    placed['phaseRor'] = {}
    try:
        _pv = read_members([
            'State', 'StartTime', 'BeanTempF',
            'GreensTempF', 'TurningPointElapsedSec',
            'TurningPointTempF', 'DryEndElapsedSec',
            'DryEndTempF', 'FirstCrackStartElapsedSec',
            'FirstCrackStartTempF', 'DropElapsedSec',
            'DropTempF'])
        _elapsed = None
        if _pv['StartTime'] is not None:
            _elapsed = elapsed_sec(_pv['StartTime'])
        for _label, _st, _et, _gain, _avg in \
                phase_avg_ror_segments(
                    _pv['State'], _elapsed,
                    _pv['BeanTempF'], _pv['GreensTempF'],
                    _pv['TurningPointElapsedSec'],
                    _pv['TurningPointTempF'],
                    _pv['DryEndElapsedSec'],
                    _pv['DryEndTempF'],
                    _pv['FirstCrackStartElapsedSec'],
                    _pv['FirstCrackStartTempF'],
                    _pv['DropElapsedSec'],
                    _pv['DropTempF']):
            if _avg is None or _st is None \
                    or _et is None:
                continue
            _b = grid_bucket(_st)
            _last_b = grid_bucket(_et)
            while _b <= _last_b:
                placed['phaseRor'][_b] = float(_avg)
                _b += AXIS_GRID_STEP_SEC
    except:
        # Bare except (HUNT-36): a phase read fault
        # costs the step column, never the curve.
        placed['phaseRor'] = {}
    # HUNT-1011: AUC Show Area stack columns. The
    # Artisan gate stands: drawAUC runs only when
    # not recording and DROP exists (canvas.py
    # flagon and timeindex[6]), so a roasting curve
    # shades nothing and the legend binding hides
    # the pair until Drop. The window is the
    # Roastery AUC integral window, begin event to
    # Drop above the resolved base. HUNT-1024
    # (round 115): the fill shades the RAW bean
    # list the AUC tile integrates, not the drawn
    # list: under a BtFunction or display
    # smoothing the drawn top implied double the
    # tile with no note (Artisan drawAUC shades
    # its smoothed stemp2, but its AUC reads that
    # same channel; Roastery's tile reads raw, so
    # the fill follows raw and Settings names the
    # drawn line sitting apart under a function).
    # Artisan drawAUC instead starts at the base
    # crossing after TP with a fixed base and
    # ignores the begin event, named in Settings.
    # Off, the columns place nothing and the
    # shipped chart is exact.
    placed['aucBase'] = {}
    placed['aucArea'] = {}
    try:
        if auc_show_area_on():
            _av = read_members([
                'State', 'AucBegin', 'AucBaseTempF',
                'AucBaseFromEvent', 'ChargeTempF',
                'DryEndElapsedSec', 'DryEndTempF',
                'FirstCrackStartElapsedSec',
                'FirstCrackStartTempF',
                'TurningPointElapsedSec',
                'TurningPointTempF',
                'DropElapsedSec'])
            _drop = _av['DropElapsedSec']
            # HUNT-1022: the Drop stamp reads
            # through the house 0 to 7200 door,
            # the detail _bg_main_sec rule; a junk
            # restored span shades nothing instead
            # of hanging the curve rebuild.
            if _av['State'] != 'Roasting' \
                    and _bg_main_sec(_drop) is not None:
                _begin, _base = _auc_begin(_av)
                if _begin is not None:
                    _bm, _am = auc_area_columns(
                        pts, _begin, _base,
                        float(_drop))
                    placed['aucBase'] = _bm
                    placed['aucArea'] = _am
    except:
        # Bare except (HUNT-36): a shading fault
        # costs the fill, never the curve.
        placed['aucBase'] = {}
        placed['aucArea'] = {}
    if max_sec[0] < 0:
        rows = []
    else:
        rows = second_grid(
            placed,
            ['bean', 'ror', 'fan', 'heat', 'bg', 'bgRor',
             'plan', 'proj', 'bandDry', 'bandMai', 'bandDev',
             'bandCool', 'planHi', 'planLo', 'planRor',
             'bgDelta', 'phaseRor', 'rorProj', 'plot1',
             'plot2', 'plot3', 'plot4', 'plot5', 'plot6',
             'plot7', 'plot8', 'plot9', 'aucBase',
             'aucArea'],
            max_sec[0], fill_cols=('fan', 'heat'),
            no_extend_cols=('aucBase', 'aucArea'))
    system.tag.writeBlocking(
        [LIVE_DS], [system.dataset.toDataSet(LIVE_COLS, rows)])


def clear_curve_samples():
    system.tag.writeBlocking([CURVE_SAMPLES], [empty_curve_dataset()])
    system.tag.writeBlocking([LIVE_DS], [empty_live_dataset()])
    # HUNT-627: a cleared curve is a new curve identity
    # for the analyzer marks (see CURVE_EPOCH_TAG).
    try:
        _epoch = system.tag.readBlocking(
            [CURVE_EPOCH_TAG])[0].value
        system.tag.writeBlocking(
            [CURVE_EPOCH_TAG],
            [int(_epoch or 0) + 1])
    except:
        pass


def curve_epoch():
    try:
        return int(system.tag.readBlocking(
            [CURVE_EPOCH_TAG])[0].value or 0)
    except:
        return 0


def curve_points():
    """Recorded curve samples as a list of dicts, oldest first."""
    ds = system.tag.readBlocking([CURVE_SAMPLES])[0].value
    points = []
    if ds is None:
        return points
    # Dataset cells can round trip through the tag as strings on
    # this beta, so every numeric read coerces through float().
    # HUNT-1003: through one finite non-bool door.
    # A junk t cell raised out of this shared read
    # (and a bool t read as second 1); a junk or
    # missing ror, fan or heat raised too, though
    # every consumer already reads those missing.
    # A junk t or bt costs its row, a junk ror or
    # level reads None, and a fractional t rounds
    # to the nearest second, the grid_bucket rule,
    # never truncates silently onto the second
    # below. A fractional or out of band level is
    # no level (whole 0 to 9 house-wide).
    def _cell(v):
        if isinstance(v, bool) or not _finite(v):
            return None
        return float(v)
    for r in range(ds.rowCount):
        _tf = _cell(ds.getValueAt(r, 't_offset_sec'))
        if _tf is None:
            continue
        t = int(round(_tf))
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
        # HUNT-1026 (round 115): a sample past
        # the house 7200 s span is no live
        # sample, the grid ceiling every staged
        # chart already reads; one junk tail
        # second stretched max_sec and the AUC
        # clip past the curve.
        if t > GRID_SPAN_MAX_SEC:
            continue
        # HUNT-853: a stored row outside the
        # house band (a spike recorded before
        # this gate, a hand edited dataset) is a
        # missing sample at this shared read, so
        # the live AUC and curve never integrate
        # it. A junk cell reads missing too,
        # instead of raising out of the read.
        _bt = _live_bt(ds.getValueAt(r, 'bean_temp_f'))
        if _bt is None:
            continue
        def _level(name):
            _lv = _cell(ds.getValueAt(r, name))
            if _lv is None or _lv != int(_lv) \
                    or not 0 <= _lv <= 9:
                return None
            return int(_lv)
        points.append({
            't': t,
            'ts': coerce_ts(ds.getValueAt(r, 't_stamp')),
            'bt': _bt,
            'ror': _cell(ds.getValueAt(
                r, 'rate_of_rise_f')),
            'fan': _level('fan_level'),
            'heat': _level('heat_level')})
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

def _event_temp(v):
    """An event stamp temp through the house band
    (HUNT-837): a finite reading inside 0 to
    700 F stands; NaN, infinity, a negative or a
    5000 F spike reads as the 0 F dead probe
    sentinel (HUNT-642) instead of riding verbatim
    into the stamp, the document and the exports."""
    live = _live_bt(v)
    return live if live is not None else 0.0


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
    temp = _event_temp(_seek_corrected_temp(
        vals['BeanTempF'],
        None if stem == 'Drop' else vals['DropTempF']))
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
    # HUNT-694: an FC stamp at second 0 is
    # stamped; the finalized turning point stands.
    if (vals['FirstCrackStartElapsedSec'] is None
            or vals['FirstCrackStartElapsedSec'] < 0):
        _rearm_turning_point()
    update_live_auc(cur['RateOfRiseF'])
    build_marks()
    build_overlays()
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    show_toast(self,
               'Drop taken back; the roast is running '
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
    _set_cool_elapsed(-1)
    append_log('state', 'Undo Cool', temp, elapsed, now)
    record_press('Undo Cool')
    update_phase_label()
    update_dock_actions()
    update_stats_line()
    show_toast(self,
               'Cool taken back; the roast is Dropped '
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
            'Finish taken back; the roast is Cooling '
            'again; press Finish when the beans are '
            'done, or Undo Stamp to take back the Cool.',
            'info')
    else:
        show_toast(
            self,
            'Finish taken back; the roast is Dropped '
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
               'Removed the %s stamp; stamp it again at '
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
    temp = _event_temp(_seek_corrected_temp(
        vals['BeanTempF'], vals['DropTempF']))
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


def custom_button_add(self):
    """Add button: open the first slot with no name."""
    vals = read_members(
        ['CustomEvent%dName' % i for i in range(1, 5)])
    for i in range(1, 5):
        if not _text(vals['CustomEvent%dName' % i]).strip():
            write_members([('CustomEvent%dEnabled' % i,
                            True)])
            self.view.custom.addSlot = i
            return


def custom_button_remove(self, slot):
    """Remove: an empty name frees the slot and takes the
    button off the Roast page. Saved batches keep theirs."""
    self.view.custom.addSlot = 0
    custom_name_submit(self, slot, '')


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
               'name; pick a different custom name; '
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
        # New Roast keeps an open between batch window, so the
        # next Charge still records the between batch metrics.
        return [act('New Roast', 'New Roast', 'primary', True)]
    if state == 'Dropped':
        return [act('Cool', 'Start cooling', 'primary', True),
                act('Finish', 'Skip cooling', 'secondary')]
    if state == 'Cooling':
        return [act('Finish', 'Done cooling', 'primary', True)]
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


def _dock_route_key(key, self=None):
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
    elif key == 'New Roast' and self is not None:
        # The one New Roast after Finish: the same action
        # the Log page button runs, fresh batch number
        # included, instead of a second Reset button
        # beside it on the desktop Controls card.
        if read_members(['State'])['State'] == 'Complete' \
                and not guard_unsaved_finished(
                    self, 'New Roast'):
            _transition_complete_to_next()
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
    'Start cooling': 'Cool',
    'Finish': 'Finish',
    'Skip cooling': 'Finish',
    'Done cooling': 'Finish',
    'Reset / New Roast': 'Reset',
    'New Roast': 'New Roast'}


def _dock_press_by_label(params, self=None):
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
        _dock_route_key(key, self)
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
    intended = key if key in ('Charge', 'Reset',
                              'New Roast') else \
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
                'progress; finish it, or save it, '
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
    # A roast charged without a reading records no curve, so
    # the first press only changes the button to Charge anyway.
    if intended == 'Charge':
        armed = self.view.custom.chargeArmed
        self.view.custom.chargeArmed = False
        if not armed and read_members(
                ['NoTempReading'])['NoTempReading']:
            self.view.custom.chargeArmed = True
            return
    # New Roast runs its own unsaved guard, with its
    # own wording, inside batches.new_roast.
    # HUNT-423 (polish round 59): a Charge routed here is
    # the one moment a low stock warning can still change
    # what Eric does (he is standing at the scale). Watch
    # for the state actually becoming Roasting, which only
    # charge() does, so the key route and the label
    # fallback are covered the same way, and a no-op press
    # never warns.
    was_state = read_members(['State'])['State']
    if not _dock_route_key(key, self):
        _dock_press_by_label(params, self)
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
# [default]Roastery/AppSettings.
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
    # HUNT-627: a mark pair from a discarded curve
    # clears on page load, not at the next mark press.
    try:
        if hasattr(self.view.custom, 'analyzerMarkBatch'):
            analyzer_mark_batch_guard(
                self,
                read_members(['BatchNumber'])['BatchNumber'],
                epoch=curve_epoch())
    except:
        pass
    apply_theme(self)
    report_brightness(self)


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
# modes still work and System draws chart text in a mid
# gray that reads on both panels.

CHART_TEXT_ON_DARK = '#e2e8f0'
CHART_TEXT_ON_LIGHT = '#475569'
CHART_TEXT_UNKNOWN = '#8492a3'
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
        return self.session.custom.chartDark is True
    except Exception:
        return False


def chart_dark_known(self):
    """False in System mode until the client has reported
    its color scheme."""
    try:
        if str(self.session.props.theme) in ('dark', 'light'):
            return True
        return self.session.custom.chartDark in (True, False)
    except Exception:
        return False


def chart_text_color(self, _value=None):
    """Binding transform: axis label and title color for
    the session's brightness (literal hex; chart props
    never take CSS var() strings)."""
    if not chart_dark_known(self):
        return CHART_TEXT_UNKNOWN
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


# ------------------------------------------------------- dev zoom
# HUNT-640 (polish round 86): development zoom. The
# Roast page charts run on a category axis whose names
# are elapsed labels (axis_label), so zooming is
# binding props.xAxis.min and props.xAxis.max to
# category names. The round 86 binding spike proved
# live on the Maker 2027 canvas chart that name and
# index bounds both crop the axis, and that a bound
# naming a category the dataset does not carry blanks
# the whole chart, so the window clamps to the staged
# grid extent and every failure path reads 'auto'
# (the full axis), never a guessed label. The toggle
# is session scoped (session.custom.devZoom, the
# chartDark pattern): one session zooming never moves
# another session's chart, and no tag is written.
# HUNT-645 (polish round 86): the axis expression
# also triggers on len(LiveCurveDS), the grid row
# count. The stamp and target tags alone left the
# clamped end stale when the grid itself grew or
# shrank under it (a longer ghost staged, the
# curve extending past the clamp): the axis kept
# the old max until a retoggle. A trigger on the
# ghost or plan JSON raced the overlay rebuild and
# read the old grid; the dataset write is the
# moment the new grid exists.
DEV_ZOOM_LEAD_SEC = 60
DEV_ZOOM_TAIL_SEC = 30
DEV_ZOOM_MIN_SPAN_SEC = 120


def dev_zoom_window(fc_sec, target_fc_sec, drop_sec,
                    target_drop_sec, grid_top_sec):
    """The development zoom window as (start_sec,
    end_sec) on the 30 second chart grid, or None for
    the full axis. The window opens DEV_ZOOM_LEAD_SEC
    before first crack (the stamped FC Start when it
    exists, else the target FC, so the zoom is useful
    before the stamp and re-anchors when it lands)
    and closes DEV_ZOOM_TAIL_SEC after Drop (stamped,
    else the target drop, else three minutes past
    the anchor). The end clamps to grid_top_sec, the
    last category the staged dataset actually
    carries, because a max naming a missing category
    blanks the canvas chart (spike proven). Pure:
    every input is a plain number or None."""
    def _n(v):
        # HUNT-644 (polish round 86): a bool stamp
        # (True) read as FC at 1 second and zoomed
        # the whole roast; bools are junk here too.
        if isinstance(v, bool):
            return None
        return float(v) if _finite(v) else None

    fc = _n(fc_sec)
    tfc = _n(target_fc_sec)
    drop = _n(drop_sec)
    tdrop = _n(target_drop_sec)
    top = _n(grid_top_sec)
    if top is None or top <= 0:
        return None
    # HUNT-644: the clamp is the last category the
    # grid carries, floored to the grid step. The
    # bucket rounded a 615 top up to a 630 max
    # naming a category the dataset does not carry,
    # the blank chart the clamp exists to prevent.
    top_grid = int(top // AXIS_GRID_STEP_SEC) \
        * AXIS_GRID_STEP_SEC
    if top_grid <= 0:
        return None
    # HUNT-644: an FC stamp at 0 is the junk shape,
    # not development at charge; it blocked the
    # target anchor and read no window at all.
    anchor = fc if (fc is not None and fc > 0) else tfc
    if anchor is None or anchor <= 0:
        return None
    # HUNT-644: an early Drop before the anchor
    # means development never happened; the window
    # anchored on the target FC and cropped to a
    # future plan segment with no bean in it. The
    # full axis tells that story honestly.
    if drop is not None and drop > 0 and drop < anchor:
        return None
    start = grid_bucket(anchor - DEV_ZOOM_LEAD_SEC)
    if start < 0:
        start = 0
    end_src = drop if (drop is not None and drop > 0) \
        else tdrop
    if end_src is None or end_src <= 0:
        end_src = anchor + 180
    end = grid_bucket(end_src + DEV_ZOOM_TAIL_SEC)
    end = max(end, start + DEV_ZOOM_MIN_SPAN_SEC,
              grid_bucket(anchor) + 60)
    end = min(end, top_grid, GRID_SPAN_MAX_SEC)
    # HUNT-644: when the grid shrinks under the
    # window (a shortened plan, a cleared ghost),
    # the clamped end could sit before the anchor
    # itself, cropping to a 30 second pre-FC sliver
    # labelled dev zoom. A window that cannot hold
    # the anchor and the minimum span reads as no
    # window, the full axis.
    if end < start + DEV_ZOOM_MIN_SPAN_SEC \
            or end < grid_bucket(anchor):
        return None
    return (start, end)


def _live_grid_top():
    """The last elapsed second the staged LiveCurveDS
    grid carries, or None when it is empty. Rows are
    staged in grid order, so the last row is the top."""
    ds = system.tag.readBlocking([LIVE_DS])[0].value
    if ds is None or ds.rowCount == 0:
        return None
    top = ds.getValueAt(ds.rowCount - 1, 't_sec')
    return float(top) if _finite(top) else None


def _live_grid_label(sec):
    """The staged LiveCurveDS t_label category name
    at one grid second, or None when the dataset
    carries no such row. HUNT-649 (round 87): the
    zoom bound must name a category the dataset
    actually carries. Formatting the bound from
    the current DispAxisFormat disagreed with the
    staged labels after a format change (07:30
    bound, 7:30 categories) and a bound naming a
    missing category blanks the canvas chart, the
    exact failure the HUNT-644 clamp exists to
    prevent. The dataset is the truth; a missing
    row reads no zoom."""
    ds = system.tag.readBlocking([LIVE_DS])[0].value
    if ds is None:
        return None
    for i in range(ds.rowCount):
        t = ds.getValueAt(i, 't_sec')
        if _finite(t) and float(t) == float(sec):
            label = ds.getValueAt(i, 't_label')
            return label if isinstance(
                label, basestring) and label else None
    return None


def dev_zoom_axis(self, which, _value=None):
    """Binding transform for props.xAxis.min and
    props.xAxis.max on the Roast page charts (main,
    ghost delta strip and Fan / Heat trace, both
    roots, so every strip reads the same window).
    'auto' unless this session has dev zoom on and a
    window honestly exists. Never raises: a zoom
    fault costs the zoom, never the chart."""
    try:
        if not bool(self.session.custom.devZoom):
            return 'auto'
        vals = read_members(['FirstCrackStartElapsedSec',
                             'TargetFCSec',
                             'DropElapsedSec',
                             'TargetDropSec',
                             'State', 'StartTime'])
        win = dev_zoom_window(
            vals['FirstCrackStartElapsedSec'],
            vals['TargetFCSec'],
            vals['DropElapsedSec'],
            vals['TargetDropSec'],
            _live_grid_top())
        if win is None:
            return 'auto'
        # HUNT-652 (round 87): dev zoom left on from
        # the last roast cropped the live bean out
        # of the chart for the first minutes of the
        # next one: the window sat in a future
        # segment and the roast in progress was
        # off-window with no indication. While
        # Roasting before the window opens, the
        # axis reads auto (the toggle keeps its
        # choice and the window takes over when
        # the roast reaches it; the axis expression
        # triggers on BeanTempF so the handoff
        # lands on a temp change). At Idle the
        # zoomed preview stands.
        if vals['State'] == 'Roasting' \
                and vals['StartTime'] is not None \
                and elapsed_sec(vals['StartTime']) \
                < win[0]:
            return 'auto'
        label = _live_grid_label(
            win[0] if which == 'min' else win[1])
        return label if label is not None else 'auto'
    except:
        # Bare except (HUNT-36): a Java throwable from
        # the tag read must not kill the binding.
        return 'auto'


def init_dev_zoom(self):
    """Default the session's devZoom prop to False at
    RoastPage startup (the chartDark pattern), so the
    axis expression bindings have a value from the
    first paint. A session that already toggled keeps
    its choice across page navigation. Never raises."""
    try:
        if self.session.custom.devZoom is None:
            self.session.custom.devZoom = False
    except Exception:
        pass


def toggle_dev_zoom(self):
    """The Dev zoom toggle button: flip this session's
    devZoom prop. Session scoped only; no tag write,
    so other sessions keep their own window."""
    try:
        cur = self.session.custom.devZoom
    except Exception:
        cur = False
    self.session.custom.devZoom = not bool(cur)


def dev_zoom_button_text(self, value=None):
    """Binding transform: the button says what a press
    does."""
    return 'Zoom out' if value else 'Zoom'


def dev_zoom_button_classes(self, value=None):
    """Binding transform: the toggle button's style
    classes, filled while the zoom is on so the state
    reads at a glance. Existing classes only."""
    if value:
        return 'roast-btn roast-btn-sm roast-btn-blue'
    return 'roast-btn roast-btn-sm roast-btn-ghost'


# ------------------------------------------------------- ghost delta
# HUNT-641 (polish round 86): the ghost delta strip.
# LiveCurveDS gains a bgDelta column (bean minus
# ghost at the same elapsed second, the deviation
# tile's math drawn as a curve) and the Roast page
# gains a fixed height strip chart under the
# analyzer, axis -20 to +20 F. The delta is null
# outside the ghost's range and across any ghost
# segment spanning more than GHOST_DELTA_MAX_GAP_SEC,
# so a hole in the ghost recording breaks the line
# (the strip series runs connectNulls False) instead
# of interpolating a deviation nobody measured.
GHOST_DELTA_MAX_GAP_SEC = 120
GHOST_DELTA_AXIS_F = 20.0


def ghost_delta_points(bean_map, pairs):
    """{grid_sec: delta_f} for the bean values in
    bean_map (grid second to raw bean temp,
    HUNT-663) against
    the sorted ghost pairs. A second reads only when
    it sits inside the ghost's covered range on a
    segment no wider than GHOST_DELTA_MAX_GAP_SEC;
    the value clamps into the strip axis so an
    out of band delta pins at the edge instead of
    dropping its segment (the HUNT-160 rule). Pure."""
    out = {}
    if not bean_map or not pairs:
        return out
    # HUNT-646 (polish round 86): the strip trusted
    # its inputs sorted and measured. A NaN ghost
    # temp wrote a NaN delta into the dataset, a
    # bool ghost or bean read as 1 F and pinned the
    # strip at the axis edge, and unsorted pairs
    # broke the binary search into silence. Junk
    # points drop here, at the strip's own door,
    # whatever route staged them; the survivors
    # sort, the background_points contract.
    clean = []
    for p in pairs:
        try:
            t, v = p[0], p[1]
        except Exception:
            continue
        if isinstance(t, bool) or isinstance(v, bool) \
                or not _finite(t) or not _finite(v):
            continue
        t, v = float(t), float(v)
        if t < 0.0 or t > GRID_SPAN_MAX_SEC \
                or v <= 0.0 or v > 700.0:
            continue
        clean.append((t, v))
    pairs = dedupe_pairs(clean)
    if len(pairs) < 2:
        return out
    for sec in bean_map:
        bean = bean_map[sec]
        if isinstance(bean, bool) or not _finite(bean) \
                or float(bean) <= 0.0 \
                or float(bean) > 700.0:
            continue
        t = float(sec)
        if t < pairs[0][0] or t > pairs[-1][0]:
            continue
        lo = 0
        hi = len(pairs) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if pairs[mid][0] <= t:
                lo = mid
            else:
                hi = mid - 1
        if pairs[lo][0] == t:
            # An exact ghost sample reads even at the
            # edge of a gap; the gap rule governs
            # interpolation, not recorded points.
            ghost = pairs[lo][1]
        else:
            t0, v0 = pairs[lo]
            t1, v1 = pairs[lo + 1]
            if t1 - t0 > GHOST_DELTA_MAX_GAP_SEC:
                continue
            if t1 <= t0:
                ghost = v1
            else:
                ghost = v0 + (v1 - v0) * (t - t0) \
                    / (t1 - t0)
        delta = float(bean) - ghost
        if delta > GHOST_DELTA_AXIS_F:
            delta = GHOST_DELTA_AXIS_F
        elif delta < -GHOST_DELTA_AXIS_F:
            delta = -GHOST_DELTA_AXIS_F
        out[sec] = delta
    return out



def _clear_events():
    """Clear every event stamp member (polish round 1 item 6
    audit): all six EVENT_STEMS events (DryEnd, FirstCrackStart,
    FirstCrackEnd, SecondCrackStart, SecondCrackEnd, Drop)
    times, temps and elapsed seconds, plus the four customs.
    Charge is deliberately NOT cleared here because charge()
    stamps ChargeTime and ChargeTempF immediately before
    calling this; reset_batch clears ChargeTime and
    ChargeTempF in its own write. HUNT-978: the live
    Cool stamp is a root tag, not a UDT member; it
    clears here with every other event stamp."""
    pairs = []
    for stem in EVENT_STEMS:
        pairs += [(stem + 'Time', None), (stem + 'TempF', 0.0),
                  (stem + 'ElapsedSec', -1)]
    for i in (1, 2, 3, 4):
        stem = 'CustomEvent%d' % i
        pairs += [(stem + 'Time', None), (stem + 'TempF', 0.0),
                  (stem + 'ElapsedSec', -1)]
    write_members(pairs)
    _set_cool_elapsed(-1)


def _clear_log():
    system.tag.writeBlocking([EVENTS_LOG], [empty_log_dataset()])


# ------------------------------------------------------- simulator sync
# RoasterSim is a stepped simulator program (one static BeanTemp
# row per program second; see instructions.csv on the device). The device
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
# 785, temps below from the RoasterSim program at 5 s
# steps) declines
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
    # HUNT-837: the charge temp takes the event
    # band; a spike at charge read verbatim into
    # ChargeTempF and the saved document.
    charge_temp = _event_temp(vals['BeanTempF'])
    write_members([('State', 'Roasting'), ('StartTime', now),
                   ('ChargeTime', now),
                   ('ChargeTempF', charge_temp),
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
    append_log('event', 'Charge', charge_temp, 0, now,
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
    # HUNT-838: Drop honors the stamp refusal. A
    # negative elapsed (StartTime in the future, a
    # clock skew) made _stamp refuse while drop()
    # advanced to Dropped anyway: no stamp, no
    # Undo Drop, trapped short of Reset, and Save
    # refused. State and stamp agree now: a
    # refused stamp leaves the roast Roasting.
    if _stamp('Drop', 'Drop') < 0:
        return
    _sug = read_members(['SuggestionActive',
                         'SuggestionKind'])
    _set_suggestion_at_drop(
        _sug['SuggestionKind']
        if _sug['SuggestionActive'] else '')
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
    # TP may only finalize here, so the AUC
    # integral recomputes now; otherwise the
    # live tile dashes and an immediate save
    # stores a zero beside the real headline.
    try:
        update_live_auc(None)
    except:
        pass
    write_members([('State', 'Dropped'), ('Mode', 'Cool')])
    # HUNT-620 (round 83): the projection line dies
    # at Drop. Nothing rewrote it after the state
    # left Roasting, so 'Proj: Drop 415F in 0:12'
    # stood through Cooling and Complete.
    system.tag.writeBlocking(
        [PROJECTION_LINE_TAG], ['Proj: --'])
    # HUNT-752: deviation and AUC guide die at
    # Drop with the projection.
    _dash_post_drop_readouts()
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
    # Cooling and Complete too. HUNT-670:
    # dismiss_prompt now clears only what the
    # strip shows, so Drop clears the covered
    # suggestion explicitly; both prompts die
    # here either way.
    dismiss_prompt()
    # The standing alarm banner clears at Drop, on the
    # press, not on the next temp tick.
    try:
        evaluate_alarms()
    except:
        pass
    write_members([('SuggestionText', ''),
                   ('SuggestionActive', False),
                   ('SuggestionKind', '')])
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
    # HUNT-1025 (round 115): rebuild the live
    # curve after the State write. _stamp
    # rebuilt it while State was still Roasting,
    # so the Show Area producer placed empty auc
    # columns and the fill waited for the next
    # temp tick or press, indefinitely on a
    # stalled probe, while the legend binding
    # already showed the pair. A fault costs the
    # rebuild, never the Drop that landed.
    try:
        build_live_curve()
    except:
        pass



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
    # HUNT-978: stamp the live Cool elapsed so
    # COOL and dCOOL read real values live, the
    # detail stored-event read.
    _cool_elapsed = elapsed_sec(vals['StartTime'])
    _set_cool_elapsed(
        _cool_elapsed if _cool_elapsed is not None
        and _cool_elapsed >= 0 else -1)
    # HUNT-620: same stale line guard as drop().
    system.tag.writeBlocking(
        [PROJECTION_LINE_TAG], ['Proj: --'])
    # HUNT-752: same post-Drop dash as drop().
    _dash_post_drop_readouts()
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
    # HUNT-620: same stale line guard as drop().
    system.tag.writeBlocking(
        [PROJECTION_LINE_TAG], ['Proj: --'])
    # HUNT-752/961: Complete dashes the AUC
    # delta with the deviation texts.
    _dash_post_drop_readouts(True)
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

# HUNT-625 (polish round 84): the target plan reads as a
# monotone cubic (PCHIP, Fritsch and Carlson) through its
# points instead of straight segments, and its derivative
# is the plan RoR. One implementation serves the drawn
# plan line, the corridor, the plan RoR series and the
# deviation tile, so they cannot disagree. Monotone means
# no overshoot past a point temp, which a plain spline
# would invent. The corridor half width is fixed: the
# band Eric roasts inside, plan plus or minus this many
# degrees F.
PLAN_CORRIDOR_F = 5.0


def plan_corridor_f():
    """HUNT-684 (round 88): the corridor half
    width the overlay builder draws, from the
    root tag clamped to 1..15 F. Absent or junk
    reads the old constant 5.0, so a gateway
    without the tag draws exactly the pre round
    88 corridor; a finite out of band value
    clamps to 1 or 15 (HUNT-693 docstring fix:
    the clamp was always the behavior, the words
    said otherwise)."""
    try:
        v = system.tag.readBlocking(
            [PLAN_CORRIDOR_TAG])[0].value
    except:
        return PLAN_CORRIDOR_F
    if isinstance(v, bool) or isinstance(v, basestring) \
            or not _finite(v):
        return PLAN_CORRIDOR_F
    return min(15.0, max(1.0, float(v)))


def corridor_label_text(value=None):
    """Settings Targets corridor value label
    (HUNT-693, round 89): the clamped half width
    the band actually draws, fractional widths
    shown honestly (5.5 F, not a rounded 6 F).
    The label bound the raw tag, so a junk 99
    read 99 F beside the 1 to 15 F note while
    the band drew 15 F, and one minus step jumped
    the display from 99 to 14. Junk reads the
    plan_corridor_f constant, the same fallback
    the band uses. Binding transform for the
    CorridorVal label; value is the raw tag."""
    if isinstance(value, bool) \
            or isinstance(value, basestring) \
            or not _finite(value):
        width = PLAN_CORRIDOR_F
    else:
        width = min(15.0, max(1.0, float(value)))
    return '%g F' % width


def corridor_step(delta):
    """Settings Targets corridor stepper
    (HUNT-684): move the half width by delta F
    inside 1..15, write the root tag and redraw
    the overlays so the band follows at once."""
    new = min(15.0, max(1.0, plan_corridor_f()
                        + float(delta)))
    try:
        system.tag.writeBlocking([PLAN_CORRIDOR_TAG],
                                 [new])
    except:
        return
    try:
        build_overlays()
    except:
        pass
    return new


def _plan_slopes(pts):
    """PCHIP node slopes (F per second) for plan points
    [(sec, tempF)] with strictly increasing times. A
    two point plan is its own secant. Degenerate spacing
    reads slope 0 rather than raising: the legacy scalar
    fallback can carry equal times the stored plan
    validator would refuse."""
    n = len(pts)
    if n < 2:
        return [0.0] * n
    h = []
    d = []
    for i in range(n - 1):
        step = float(pts[i + 1][0]) - float(pts[i][0])
        h.append(step)
        if step > 0:
            d.append((float(pts[i + 1][1])
                      - float(pts[i][1])) / step)
        else:
            d.append(0.0)
    if n == 2:
        return [d[0], d[0]]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1 = 2.0 * h[i] + h[i - 1]
            w2 = h[i] + 2.0 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1]
                                + w2 / d[i])

    def _end(h0, h1, d0, d1):
        if h0 + h1 <= 0:
            return d0
        mm = ((2.0 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if mm * d0 <= 0:
            return 0.0
        if d0 * d1 < 0 and abs(mm) > abs(3.0 * d0):
            return 3.0 * d0
        return mm

    m[0] = _end(h[0], h[1], d[0], d[1])
    m[n - 1] = _end(h[n - 2], h[n - 3], d[n - 2], d[n - 3])
    return m


def _plan_segment(pts, s):
    """(index, t0, v0, t1, v1) of the plan segment holding
    second s, or None outside the plan span."""
    if not pts or s < float(pts[0][0]) \
            or s > float(pts[-1][0]):
        return None
    for i in range(len(pts) - 1):
        t0, v0 = float(pts[i][0]), float(pts[i][1])
        t1, v1 = float(pts[i + 1][0]), float(pts[i + 1][1])
        if s <= t1:
            return (i, t0, v0, t1, v1)
    return None


def _plan_at(pts, s):
    """Plan temp at second s on the PCHIP curve. Before
    the first point and after the last the end temps
    hold, the shape the linear read always had."""
    if not pts:
        return 0.0
    if s <= float(pts[0][0]):
        return float(pts[0][1])
    seg = _plan_segment(pts, s)
    if seg is None:
        return float(pts[-1][1])
    i, t0, v0, t1, v1 = seg
    if t1 <= t0:
        return v1
    m = _plan_slopes(pts)
    h = t1 - t0
    u = (s - t0) / h
    u2 = u * u
    u3 = u2 * u
    return ((2.0 * u3 - 3.0 * u2 + 1.0) * v0
            + (u3 - 2.0 * u2 + u) * h * m[i]
            + (-2.0 * u3 + 3.0 * u2) * v1
            + (u3 - u2) * h * m[i + 1])


def _plan_ror_at(pts, s):
    """Plan RoR in F per minute at second s, the PCHIP
    derivative. Outside the plan span the plan is flat,
    so the rate is 0."""
    seg = _plan_segment(pts, s)
    if seg is None:
        return 0.0
    i, t0, v0, t1, v1 = seg
    if t1 <= t0:
        return 0.0
    m = _plan_slopes(pts)
    h = t1 - t0
    u = (s - t0) / h
    deriv = ((6.0 * u * u - 6.0 * u) * v0 / h
             + (3.0 * u * u - 4.0 * u + 1.0) * m[i]
             + (-6.0 * u * u + 6.0 * u) * v1 / h
             + (3.0 * u * u - 2.0 * u) * m[i + 1])
    return deriv * 60.0


def _plan_grid_last(end):
    """The last grid row the drawn plan carries for a
    plan ending at second end (HUNT-648, polish
    round 86): the end rounded UP to the grid step,
    so the end temp itself is drawn, held to that
    row. The bucket rounded an end in (600, 614]
    down to 600, truncating the overlay before the
    plan ended while _plan_drawn_at read the end
    temp at 600: the deviation tile sat 1.6 F from
    the line on screen at the last drawn row, the
    disagreement HUNT-633 exists to prevent."""
    step = float(AXIS_GRID_STEP_SEC)
    return int(math.ceil(float(end) / step) * step)


def _plan_drawn_at(pts, s):
    """Plan temp as DRAWN at second s (HUNT-633):
    the chart dataset is the 30 second grid, overlay
    samples land on grid rows, and the chart connects
    them linearly, so the drawn plan is the chord
    between exact PCHIP grid samples, not the exact
    curve. The deviation tile reads this, so tile
    and drawn corridor can never disagree: on a steep
    charge dip plan the exact read sat 7.6 F from the
    drawn line, outside the drawn corridor the bean
    temp visually sat inside. Past the plan end the
    end temp holds to the last grid row, the drawn
    flat extension."""
    if not pts:
        return 0.0
    end = float(pts[-1][0])
    last = float(_plan_grid_last(end))
    if s <= 0:
        return _plan_at(pts, 0.0)
    if s >= last:
        return float(pts[-1][1])
    step = float(AXIS_GRID_STEP_SEC)
    lo = int(s // step) * step
    hi = lo + step
    v_lo = _plan_at(pts, min(float(lo), end))
    v_hi = _plan_at(pts, min(float(hi), end)) \
        if hi <= last else float(pts[-1][1])
    if hi <= lo:
        return v_lo
    return v_lo + (v_hi - v_lo) * (s - lo) / (hi - lo)


def _plan_drawn_ror_at(pts, s):
    """Plan RoR as DRAWN at second s (HUNT-764,
    round 97): build_overlays samples the exact
    PCHIP derivative on the 30 second grid and
    the chart connects those samples linearly,
    so the drawn RoR line is the chord between
    derivative grid samples, the RoR analogue of
    _plan_drawn_at. Past the plan end the drawn
    row reads 0 (the flat extension), so the
    last chord falls to 0 at the grid row past
    the end. Signed throughout: a falling plan
    segment gaps on the chart at the axis floor
    (HUNT-699) but its rate is real, and fit-to-
    plan scores it as drawn, not as zero."""
    if not pts:
        return 0.0
    end = float(pts[-1][0])
    last = float(_plan_grid_last(end))
    if s <= 0:
        return _plan_ror_at(pts, 0.0)
    # HUNT-859: a grid aligned plan end draws
    # its derivative at the last row
    # (build_overlays samples s <= end), so
    # s == last == end reads that derivative,
    # not the flat extension 0. The chord
    # below already reads 0 at a last row past
    # the end; only past the last row is 0
    # outright. Fit-to-plan scored the end
    # sample against 0 and broke the drawn
    # agreement HUNT-764 exists for.
    if s > last:
        return 0.0
    step = float(AXIS_GRID_STEP_SEC)
    lo = int(s // step) * step
    hi = lo + step
    v_lo = _plan_ror_at(pts, float(lo)) \
        if lo <= end else 0.0
    v_hi = _plan_ror_at(pts, float(hi)) \
        if hi <= end else 0.0
    if hi <= lo:
        return v_lo
    return v_lo + (v_hi - v_lo) * (s - lo) / (hi - lo)


def build_overlays():
    """Rebuild the TargetProfileDS and BackgroundDS overlay datasets
    on the current roast's timeline. The background points come from
    the BackgroundCurveJson tag ([seconds, temp] pairs), which
    roastery.batches fills from the batch_series table."""
    # HUNT-637 (polish round 85): no StartTime gate.
    # The x values are axis base plus offset, so the
    # overlays describe the staged plan and ghost at
    # Idle exactly as during a roast; the old gate
    # left the previous roast's plan, corridor and
    # ghost in the datasets after a plan edit at Idle
    # or a Roast Again templating, and the next
    # stepper press merged the stale preview back in.
    # The plan is the variable length list from
    # target_plan_points (Tier 3 item 17): the JSON list when
    # one is stored, else the legacy four point tags.
    pts = target_plan_points()
    # X values are elapsed dates (axis base + offset seconds,
    # polish round 1 item 2), the v4.1 axis shared by every
    # chart dataset; StartTime only gates whether a roast
    # timeline exists at all.
    # HUNT-633: samples on the 30 second chart grid
    # exactly, so no sample is displaced by the grid
    # bucket merge (the 15 second samples bucketed
    # last writer wins, shifting steep segments).
    # The last row is the end temp held to the grid
    # row at or past the end (_plan_grid_last,
    # HUNT-648); plan RoR there is the flat
    # extension's 0 when that row passes the end.
    rows = []
    _corridor = plan_corridor_f()
    _end = float(pts[-1][0])
    _last = float(_plan_grid_last(_end))
    s = 0.0
    while s <= _last:
        _pv = _plan_at(pts, min(s, _end))
        _pr = _plan_ror_at(pts, s) if s <= _end else 0.0
        # HUNT-699 (round 89): plan RoR sign
        # visibility. A falling plan segment (the
        # charge dip) has a true negative rate; the
        # merge clamped it flat on the RoR axis
        # floor, reading as zero RoR. Negative
        # reads null now, an honest gap in the
        # Target RoR line where the plan falls. The
        # deviation tile and projection read plan
        # temps, never this column, so they agree
        # with the drawn plan exactly as before.
        if _pr < 0:
            _pr = None
        rows.append([elapsed_date(s), _pv,
                     _pv + _corridor,
                     _pv - _corridor,
                     _pr])
        s += float(AXIS_GRID_STEP_SEC)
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
        [system.dataset.toDataSet(
             ['t_stamp', 'plan', 'planHi', 'planLo',
              'planRor'], rows),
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
TARGET_PLAN_TEXT_MAX = 4096
TARGET_PLAN_COLS = ['idx', 'timeSec', 'timeText', 'tempF']


def display_toggle_submit(self, tag_path, value,
                          previous=None, rebuild='curve'):
    """Settings display and aid toggle edit
    (HUNT-796, round 99): the checkbox is a read
    only binding whose onChange lands here, the
    target_scalar_submit shape. The bidirectional
    binding wrote the root tag and nothing
    rebuilt, so at Idle unticking Ghost RoR line
    or Phase bands left both drawn until the next
    sample, press or overlay rebuild; mid-roast
    the next temp tick hid it. The write lands
    first, then the rebuild reads it: the live
    curve for display toggles, a playback
    re-evaluation for aid toggles (a standing
    countdown of a kind just switched off clears
    at once instead of at the next temp tick).
    A load echo carries no previous value and
    writes nothing (the component default must
    never stomp the tag); an echo of the stored
    value only rebuilds."""
    if not isinstance(value, bool) \
            or not isinstance(previous, bool):
        return False
    try:
        current = system.tag.readBlocking(
            [tag_path])[0].value
    except:
        current = None
    if current is not value:
        system.tag.writeBlocking([tag_path], [value])
    try:
        if rebuild == 'auc':
            # HUNT-1011: the Show Area ink is baked
            # into both datasets, so the toggle
            # rebuilds the live curve and restages
            # the selected detail, the restore
            # redraw shape. A standing playback
            # prompt or countdown is untouched:
            # neither producer evaluates playback.
            build_live_curve()
            try:
                import roastery.batches as _batches
                _batches.detail_refresh_broadcast()
            except:
                pass
        elif rebuild == 'lcd':
            # The BT tile and HUD ride expression
            # bindings on the toggle and reformat
            # on their own; the RoR reading is a
            # published text, so republish it now
            # instead of at the next temp tick,
            # which may never come at Complete
            # with a quiet source. No chart ink
            # moves, so no curve rebuild rides it.
            _ror = read_members(
                ['RateOfRiseF'])['RateOfRiseF']
            update_ror_display(
                float(_ror) if _finite(_ror)
                else None)
        elif rebuild == 'aid':
            vals = read_members(
                ['State', 'StartTime', 'BeanTempF'])
            # HUNT-1013: re-evaluate in every
            # state, not only Roasting, so a due
            # toggle switched off at Dropped,
            # Cooling, Complete or Idle takes its
            # standing prompt down at once. The
            # non Roasting branch never scans the
            # queue, so a dummy elapsed is safe
            # there; Roasting with no start stamp
            # still skips, as shipped.
            if vals['State'] != 'Roasting':
                evaluate_playback(
                    vals['BeanTempF'], 0)
            elif vals['StartTime'] is not None:
                elapsed = int((
                    system.date.now().getTime()
                    - vals['StartTime'].getTime())
                    / 1000)
                evaluate_playback(
                    vals['BeanTempF'], elapsed)
        else:
            build_live_curve()
            # A ghost display toggle also moves
            # the analyzer ghost fields; refresh
            # them now instead of at the next
            # temp tick, which may never come
            # at Idle with a quiet source.
            try:
                update_analyzer()
            except:
                pass
    except:
        pass
    return True


def auc_setting_submit(self, member, value,
                       previous=None):
    """HUNT-1011: a Settings AUC begin, base or
    base-from-event edit. The bidirectional
    bindings wrote the member and nothing redrew,
    so with Show Area on at Complete the shading
    (and the AUC tile, no tick runs) kept the old
    definition. The write lands first through a
    strict door (begin choice set, base 100 to
    500 F, bool flag; junk and out of range
    refuse whole and the tag keeps its value),
    then the live curve rebuilds and
    the AUC readouts recompute. A load echo
    carries no previous value and writes nothing,
    the display_toggle_submit rule. The detail
    chart is not restaged: it shades under the
    saved definition, not the standing one."""
    if previous is None:
        return False
    if member == 'AucBegin':
        if value not in ('Charge', 'TP', 'Dry End',
                         'FC Start'):
            return False
    elif member == 'AucBaseTempF':
        if isinstance(value, bool) \
                or isinstance(value, basestring) \
                or not _finite(value):
            return False
        # HUNT-1030 (round 115): the base range
        # refuses whole with a toast, the
        # ror_axis_submit rule. Finite-only
        # wrote 100000 verbatim while the math
        # clamped to 500, the field kept showing
        # the typed value, and a backup round
        # trip silently changed it to the clamp.
        if not 100.0 <= float(value) <= 500.0:
            show_toast(
                self,
                'AUC base refused: the base temp '
                'must be 100 to 500 F; nothing '
                'changed.', 'warning')
            return False
        value = float(value)
    elif member == 'AucBaseFromEvent':
        if not isinstance(value, bool):
            return False
    else:
        return False
    try:
        current = read_members([member])[member]
    except:
        current = None
    if current != value:
        write_members([(member, value)])
    try:
        build_live_curve()
    except:
        pass
    try:
        ror = read_members(
            ['RateOfRiseF'])['RateOfRiseF']
        update_live_auc(
            float(ror) if _finite(ror) else None)
    except:
        pass
    return True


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
            # HUNT-662: strict parse, no float()
            # coercion past the validator.
            pts = strict_plan_points(data) or []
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
    pts = [(0.0, vals['TargetChargeTempF']),
           (vals['TargetDryEndSec'],
            vals['TargetDryEndTempF']),
           (vals['TargetFCSec'], vals['TargetFCTempF']),
           (vals['TargetDropSec'],
            vals['TargetDropTempF'])]
    # HUNT-638 (polish round 85): the legacy fallback
    # validates jointly like every write path. Junk
    # scalars (a direct tag write of a huge drop
    # second, a NaN charge temp, out of order times)
    # reached build_overlays unbounded: a huge end
    # looped the overlay builder, NaN printed on the
    # deviation tile, and out of order points
    # teleported the corridor. An invalid legacy set
    # reads as the default plan, the junk tag reader
    # rule; app paths never write such a set.
    ok = True
    prev = -1.0
    clean = []
    for sec, temp in pts:
        if not _finite(sec) or not _finite(temp):
            ok = False
            break
        sec, temp = float(sec), float(temp)
        if sec <= prev or sec > 7200 \
                or temp < 50.0 or temp > 500.0:
            ok = False
            break
        prev = sec
        clean.append((sec, temp))
    if not ok or len(clean) != 4:
        return [(0.0, 200.0), (240.0, 300.0),
                (510.0, 385.0), (630.0, 415.0)]
    return clean


def strict_plan_points(raw):
    """HUNT-662 (round 87): the one strict target
    plan point parser. A list of exactly two
    element points, each a plain finite number:
    no bool (True read as a 1 second point), no
    numeric string, no extra element ignored. The
    stored plan reader, set_target_plan, Roast
    Again and the Artisan import each coerced with
    float() before validating, defeating the
    validator's own bool and string checks, while
    backup restore refused the same shapes. Every
    reader now parses here first; range and order
    stay validate_target_plan's job. Returns
    [(sec, tempF)] or None."""
    if not isinstance(raw, (list, tuple)):
        return None
    pts = []
    for p in raw:
        if not isinstance(p, (list, tuple)) \
                or len(p) != 2 \
                or isinstance(p[0], bool) \
                or isinstance(p[1], bool) \
                or isinstance(p[0], basestring) \
                or isinstance(p[1], basestring) \
                or not _finite(p[0]) \
                or not _finite(p[1]):
            return None
        pts.append((float(p[0]), float(p[1])))
    return pts


def validate_target_plan(points):
    """None when the plan is valid, else the rejection message
    (the caller shows it and saves nothing)."""
    if len(points) < 2:
        return ('The target plan needs at least 2 points; '
                'nothing was saved.')
    if len(points) > TARGET_PLAN_MAX:
        return ('The target plan holds at most %d points; '
                'nothing was saved.' % TARGET_PLAN_MAX)
    if float(points[0][0]) != 0.0:
        return ('The first target point must be at 0:00 '
                '(charge); nothing was saved.')
    for i in range(len(points)):
        # HUNT-600 (polish round 82): bool points and
        # fractional or over long times validate no
        # longer; scalar spec is integral, at most 7200.
        if isinstance(points[i][0], bool) \
                or isinstance(points[i][1], bool):
            return ('Target plan points must be numbers; '
                    'nothing was saved.')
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
            return ('Target plan points must be numbers; '
                    'nothing was saved.')
        if v < 50.0 or v > 500.0:
            return ('Target temps must be between 50 and 500 F; '
                    'nothing was saved.')
        if t != int(t) or t < 0 or t > 7200:
            return ('Target point times must be m:ss up '
                    'to 120:00; nothing was saved.')
        if i > 0 and t <= float(points[i - 1][0]):
            return ('Target point times must be strictly '
                    'increasing; nothing was saved.')
    return None


def set_target_plan(points):
    """Validate and store a plan; returns the rejection message
    or None. On success the JSON list is written, the charge
    and drop legacy tags are synced (see the section note), and
    the overlays rebuild so the plan line moves at once."""
    # HUNT-662: a bool or string point refuses
    # here instead of coercing into the plan.
    pts = strict_plan_points(points)
    if pts is None:
        return ('Target plan points must be numbers; '
                'nothing was saved.')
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
    'TargetDryEndSec': (0, 7200, 'Dry end time', 'm:ss'),
    'TargetDryEndTempF': (50.0, 500.0, 'Dry end temp', 'F'),
    'TargetFCSec': (0, 7200, 'First crack time', 'm:ss'),
    'TargetFCTempF': (50.0, 500.0, 'First crack temp', 'F'),
    'TargetDropSec': (0, 7200, 'Drop time', 'm:ss'),
    'TargetDropTempF': (50.0, 500.0, 'Drop temp', 'F')}


def _scalar_text(member, value):
    """A target scalar as typed text: m:ss for the
    time members, the plain number for temps."""
    if member.endswith('Sec'):
        return format_ms(value)
    return _value_text(float(value), 'BT') \
        if _finite(value) else ''


# The m:ss entry staging for the Targets tab: one
# text tag per time field on TargetEditor, synced
# from the stored seconds on startup and after
# every edit through this tab, parsed back to the
# same stored seconds on submit.
TARGET_TIME_TEXT_TAGS = {
    'TargetDryEndSec': 'DryEndText',
    'TargetFCSec': 'FcText',
    'TargetDropSec': 'DropText'}

def sync_target_time_texts():
    """Restage every Targets m:ss text from the
    stored seconds, so the fields always show the
    plan that stands."""
    vals = read_members(list(TARGET_TIME_TEXT_TAGS.keys()))
    system.tag.writeBlocking(
        [TARGET_EDITOR + '/' + TARGET_TIME_TEXT_TAGS[m]
         for m in TARGET_TIME_TEXT_TAGS],
        [format_ms(vals[m]) for m in TARGET_TIME_TEXT_TAGS])


def _restore_time_text(member):
    vals = read_members([member])
    system.tag.writeBlocking(
        [TARGET_EDITOR + '/' + TARGET_TIME_TEXT_TAGS[member]],
        [format_ms(vals[member])])


def target_time_submit(self, member, text, previous=None):
    """A Dry end, First crack or Drop time typed
    as m:ss: parse to the stored seconds and run
    the same scalar submit the numeric field ran,
    plan sync and refusals included. Garbage
    refuses by name and the field restages the
    standing time."""
    if member not in TARGET_SCALAR_RANGES:
        return False
    label = TARGET_SCALAR_RANGES[member][2]
    if not _text(previous).strip():
        # Binding load echo: the field starts blank
        # and the staging tag pushes its text in.
        # That is not an edit; restage the standing
        # time instead of submitting the default.
        _restore_time_text(member)
        return True
    sec = parse_ms(text)
    if sec is None or sec != int(sec):
        msg = ('%s must be m:ss, like 4:00; '
               'nothing changed.' % label)
        try:
            self.view.custom.targetPlanNote = msg
        except Exception:
            pass
        show_toast(self, msg, 'warning')
        _restore_time_text(member)
        return False
    prev = parse_ms(previous)
    ok = target_scalar_submit(
        self, member, int(sec),
        int(prev) if prev is not None else None)
    if not ok:
        _restore_time_text(member)
    return ok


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
            sync_target_time_texts()
        except Exception:
            pass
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
        # HUNT-962: the plan editor staging
        # follows a scalar edit that moved the
        # staged point, so a later Save cannot
        # revert the scalar move with stale
        # staging. An unsaved editor edit
        # survives only when the scalar moved a
        # different point.
        try:
            _pts_now = target_plan_points()
            _moved = {
                'TargetChargeTempF': 0,
                'TargetDropSec': len(_pts_now) - 1,
                'TargetDropTempF': len(_pts_now) - 1}
            if len(_pts_now) == 4:
                _moved.update({
                    'TargetDryEndSec': 1,
                    'TargetDryEndTempF': 1,
                    'TargetFCSec': 2,
                    'TargetFCTempF': 2})
            _staged_idx = _target_editor_values()[0]
            if _moved.get(member) is not None \
                    and _staged_idx == _moved[member]:
                target_editor_load(
                    self, _staged_idx)
        except:
            pass
        try:
            sync_target_time_texts()
        except Exception:
            pass
        try:
            self.view.custom.targetPlanDs = \
                target_plan_dataset()
            self.view.custom.targetPlanCount = len(
                target_plan_points())
            self.view.custom.targetPlanNote = (
                '%s set to %s%s.'
                % (label, _scalar_text(member, v),
                   '' if unit == 'm:ss' else ' ' + unit))
        except:
            pass
        return True

    _lo = _scalar_text(member, lo)
    _hi = _scalar_text(member, hi)
    _unit = '' if unit == 'm:ss' else ' ' + unit
    if isinstance(value, bool) \
            or isinstance(value, basestring) \
            or not _finite(value):
        return _refuse(
            '%s must be between %s and %s%s; '
            'nothing changed.' % (label, _lo, _hi, _unit))
    v = float(value)
    if v < lo or v > hi:
        return _refuse(
            '%s must be between %s and %s%s; '
            'nothing changed.' % (label, _lo, _hi, _unit))
    if member.endswith('Sec'):
        if v != int(v):
            return _refuse(
                '%s must be m:ss with whole seconds; '
                'nothing changed.' % label)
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
                '500 F); nothing changed.' % label)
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
                '500 F); nothing changed.' % label)
        return _refuse(
            '%s is outside the target plan range or '
            'order; fix %s first; nothing changed.'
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
        # The # column is 1-based, matching the
        # editor title (point 1 is row # 1); the
        # row pick subtracts it back.
        rows.append([i + 1, int(t), format_ms(t), v])
    return system.dataset.toDataSet(TARGET_PLAN_COLS, rows)


def _target_editor_paths():
    return [TARGET_EDITOR + '/' + f
            for f in ('Idx', 'TimeSec', 'TempF',
                      'TimeText')]


def target_editor_load(self, idx):
    pts = target_plan_points()
    idx = max(0, min(int(idx), len(pts) - 1))
    t, v = pts[idx]
    system.tag.writeBlocking(
        _target_editor_paths(),
        [idx, int(t), float(v), format_ms(t)])
    self.view.custom.targetPlanDs = target_plan_dataset()
    self.view.custom.targetPlanCount = len(pts)


def _target_editor_show(self, title):
    self.view.custom.targetEditorTitle = title
    self.view.custom.targetEditorOpen = True


def target_editor_load_idx(self):
    idx = system.tag.readBlocking(
        [TARGET_EDITOR + '/Idx'])[0].value
    idx = int(idx or 0)
    target_editor_load(self, idx)
    _target_editor_show(
        self, 'Edit point %d' % (idx + 1))


def target_row_pick(self, event):
    """Custom plan table row click: open the
    editor on that point. The table # column is
    1-based, the editor index 0-based."""
    row = getattr(event, 'value', None)
    raw = None
    try:
        if row is not None:
            raw = row.get('idx')
    except Exception:
        raw = None
    if isinstance(raw, bool) or not _finite(raw):
        return
    idx = int(float(raw)) - 1
    if 0 <= idx < len(target_plan_points()):
        target_editor_load(self, idx)
        _target_editor_show(
            self, 'Edit point %d' % (idx + 1))


def target_editor_new(self):
    """Add point: open the editor one minute past
    the last point at its temp. The staged index
    sits one past the end, so Save adds it."""
    pts = target_plan_points()
    t, v = pts[-1]
    system.tag.writeBlocking(
        _target_editor_paths(),
        [len(pts), int(t) + 60, float(v),
         format_ms(int(t) + 60)])
    self.view.custom.targetPlanDs = target_plan_dataset()
    self.view.custom.targetPlanCount = len(pts)
    self.view.custom.targetPlanNote = ''
    _target_editor_show(self, 'New point')


def target_editor_close(self):
    """Close the editor back to the list."""
    self.view.custom.targetEditorOpen = False


def _target_editor_values():
    """(idx, sec, temp): sec parses the typed
    m:ss text, None when it does not read, so
    Save and Add refuse by name instead of
    storing the stale numeric staging."""
    vals = system.tag.readBlocking(_target_editor_paths())
    sec = parse_ms(vals[3].value)
    if sec is not None and sec == int(sec):
        sec = int(sec)
    elif sec is not None:
        sec = None
    return (int(vals[0].value or 0), sec,
            float(vals[2].value or 0.0))


def _target_note(self, msg):
    try:
        sync_target_time_texts()
    except Exception:
        pass
    self.view.custom.targetPlanNote = msg
    self.view.custom.targetPlanDs = target_plan_dataset()
    self.view.custom.targetPlanCount = len(target_plan_points())


def target_editor_save(self):
    """Save the editor values over the selected plan point,
    or as a new last point after Add point."""
    if self.view.custom.targetEditorTitle == 'New point':
        target_editor_add(self)
        return
    idx, sec, temp = _target_editor_values()
    pts = target_plan_points()
    if idx < 0 or idx >= len(pts):
        _target_note(self, 'Pick a point to edit first.')
        return
    if sec is None:
        _target_note(self, 'Point time must be m:ss, '
                     'like 4:00; nothing was saved.')
        return
    pts[idx] = (float(sec), float(temp))
    err = set_target_plan(pts)
    if not err:
        target_editor_load(self, idx)
        self.view.custom.targetEditorOpen = False
    _target_note(self, err if err else
                 'Saved target point %d: %s, %.0f F.'
                 % (idx + 1, format_ms(sec), temp))


def target_editor_add(self):
    """Append the editor values as a new last plan point. The
    time must be after the current last point (validation in
    set_target_plan rejects it otherwise, with the note)."""
    _idx, sec, temp = _target_editor_values()
    if sec is None:
        _target_note(self, 'Point time must be m:ss, '
                     'like 4:00; nothing was saved.')
        return
    pts = target_plan_points()
    pts.append((float(sec), float(temp)))
    err = set_target_plan(pts)
    if err:
        _target_note(self, err)
    else:
        target_editor_load(self, len(pts) - 1)
        self.view.custom.targetEditorOpen = False
        _target_note(self, 'Added target point %d: %s, '
                     '%.0f F.'
                     % (len(pts), format_ms(sec), temp))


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
        self.view.custom.targetEditorOpen = False
        _target_note(self, 'Deleted target point %d (%s).'
                     % (idx + 1, format_ms(gone[0])))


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
    self.view.custom.targetEditorOpen = False
    _target_note(self, 'Plan reset to the four points from the '
                 'fields above.')


def targets_startup(self):
    # List first: the point editor opens only on
    # a row pick or Add point.
    self.view.custom.targetEditorOpen = False
    self.view.custom.targetEditorTitle = ''
    self.view.custom.targetPlanDs = target_plan_dataset()
    self.view.custom.targetPlanCount = len(target_plan_points())
    sync_target_time_texts()
    target_editor_load(self, 0)


def update_plan_deviation(temp):
    """Deviation tile text (Tier 3 item 17): live BT minus the
    target plan interpolated at the elapsed seconds, over the
    variable length plan. Published on PlanDeviationText; the
    tile binds that tag. Two dashes outside a roast, the same
    contract the old four point view expression had."""
    vals = read_members(['State', 'StartTime'])
    # HUNT-836: an out of band live temp is no
    # reading; the tile dashes instead of printing
    # a spike deviation.
    live = _live_bt(temp)
    if vals['State'] != 'Roasting' \
            or vals['StartTime'] is None \
            or live is None:
        text = '--'
    else:
        elapsed = elapsed_sec(vals['StartTime'])
        _pts = target_plan_points()
        # HUNT-966: past the last drawn grid
        # row the corridor is off the chart, so
        # the tile dashes instead of holding a
        # deviation against the end temp
        # forever. At the last row it still
        # reads, the drawn agreement rule.
        if _pts and float(elapsed) > float(
                _plan_grid_last(_pts[-1][0])):
            text = '--'
        else:
            # HUNT-633: deviation against the
            # drawn plan chord, the line and
            # corridor on screen.
            dev = live - _plan_drawn_at(
                _pts, float(elapsed))
            text = '%+.1f F' % nz(dev, 1)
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
        v = _live_bt(ds.getValueAt(r, 'bean_temp_f'))
        # HUNT-853: a staged row outside the
        # house band is a missing sample here
        # too, the curve_points rule.
        if t is not None and v is not None \
                and _finite(t) and float(t) >= 0:
            out.append((float(t), v))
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
    # HUNT-853: the seed sample takes the
    # house band; a spike or dead probe at
    # Drop seeds no sample, and the first real
    # reading starts the window's samples.
    _seed = _live_bt(temp)
    _bbp_write([('SampleCount', 1 if _seed else 0),
                ('DropMs', float(now.getTime())),
                ('WindowActive', True)])
    ds = empty_bbp_dataset()
    if _seed is not None:
        ds = system.dataset.addRow(
            ds, [0.0, now, _seed])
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
    # HUNT-853: the house band at the between
    # batch door; a spike sample fabricated a
    # BBP RoR in the thousands.
    if _live_bt(temp) is None:
        return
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


# ------------------------------------------------------- math plotter
# HUNT-864 (round 104): Artisan math plotter equations
# P1 to P9 (curves.py Plotter tab, canvas.py
# eval_math_expression). Artisan hands the equation to
# Python eval with a symbolic dictionary; Roastery
# parses and walks a whitelist grammar instead, so an
# equation can never run code. Supported: arithmetic
# (+ - * / // % **), comparisons, and/or/not, the
# conditional (a if cond else b), True/False/None, the
# Artisan math functions (min max sin cos tan pow exp
# abs acos asin atan log radians degrees sqrt round
# bit) and constants pi/e, variables t (elapsed sec),
# Y2 (BT), R2 (BT RoR), B2 (ghost BT), RB2 (ghost
# RoR), E1/E2 (Fan/Heat level, the Roastery event
# types), FAN/HEAT aliases, k/o (RoR to temp axis
# mapping for the standing BT axis and the
# effective RoR axis, HUNT-935: Artisan
# k=(ylimit-ylimit_min)/(zlimit-zlimit_min),
# o=ylimit_min-zlimit_min*k, so R2*k+o lands the
# RoR axis exactly on the BT axis), P1 to P9
# (earlier slot results at the same
# sample, cascading), F1 to F9 (feedback stack, F1 is
# the last result computed), event index variables
# CHARGE DRY FCs FCe SCs SCe DROP COOL and ghost
# bCHARGE..bCOOL (-1 when unstamped), seconds after
# event dCHARGE..dCOOL, aTMP/aHUM/aPRE, WEIGHTin,
# MOISTUREin, TEMPunit (1, Fahrenheit), AUCbase,
# AUCtarget, AUCvalue, pDRY/pFCs predictions, shifts
# Y2[-2] / Y2[+1] / R2[] / B2[] / RB2[] / t[] / P1[]
# (sample index offsets) and indexed access Y2{CHARGE}
# / Y2{12} / t{..} / b{..} / B2{..} / R2{..}. A
# leading $ evaluates but does not draw (intermediate
# results for later slots), a leading # comments the
# slot out, the Artisan rules. Deviations, named in
# the editor note: annotate(), beans and {program}
# blocks are refused by name (the program block is
# arbitrary code in Artisan); Y1/R1/B1/RB1 and extra
# devices read missing (single probe, no ET); t is
# charge-relative elapsed, not recording-relative; a
# missing variable gaps the point instead of drawing
# Artisan's -1, unless the whole equation is
# parenthesized, when missing reads -1 (the Artisan
# bracket rule); equations cap at 300 characters, the
# Artisan eval limit; slot colors are fixed and
# dark-readable instead of Artisan's black default
# with a color picker (queued). Equations are a
# standing setting (PlotterEquationsJson root tag,
# backup carried), not per batch: Artisan keeps them
# in application settings, never in the .alog.

PLOTTER_MAX_LEN = 300
PLOTTER_COLORS = ['#f472b6', '#a78bfa', '#34d399',
                  '#fbbf24', '#38bdf8', '#fb7185',
                  '#a3e635', '#e879f9', '#facc15']
_PLOTTER_FUNCS = ('min', 'max', 'sin', 'cos', 'tan',
                  'pow', 'exp', 'abs', 'acos', 'asin',
                  'atan', 'log', 'radians', 'degrees',
                  'sqrt', 'round', 'bit')
_PLOTTER_EVENTS = ('CHARGE', 'DRY', 'FCs', 'FCe',
                   'SCs', 'SCe', 'DROP', 'COOL')
_PLOTTER_VARS = (
    't', 'b', 'x', 'k', 'o', 'pi', 'e', 'Y1', 'Y2',
    'R1', 'R2', 'B1', 'B2', 'RB1', 'RB2', 'E1', 'E2',
    'E3', 'E4', 'FAN', 'HEAT', 'aTMP', 'aHUM',
    'aPRE', 'WEIGHTin', 'MOISTUREin', 'TEMPunit',
    'AUCbase', 'AUCtarget', 'AUCvalue', 'pDRY',
    'pFCs') + _PLOTTER_EVENTS + tuple(
        'b' + _e for _e in _PLOTTER_EVENTS) + tuple(
        'd' + _e for _e in _PLOTTER_EVENTS) + tuple(
        'P%d' % _i for _i in range(1, 10)) + tuple(
        'F%d' % _i for _i in range(1, 10)) + tuple(
        'Y%d' % _i for _i in range(3, 20)) + tuple(
        'B%d' % _i for _i in range(3, 10)) + tuple(
        'T%d' % _i for _i in range(1, 10))


class _PlotterMissing(Exception):
    pass


class _PlotterError(Exception):
    pass


def plotter_clean_equations(raw):
    """Nine equation strings from a stored value (JSON
    text, list, or junk): non-strings read empty, each
    caps at the 300 character Artisan eval limit,
    NULs drop. Always exactly nine."""
    data = raw
    if isinstance(raw, basestring):
        if not raw.strip():
            data = []
        else:
            try:
                data = system.util.jsonDecode(raw)
            except:
                data = []
    if not isinstance(data, (list, tuple)):
        data = []
    out = []
    for i in range(9):
        v = data[i] if i < len(data) else ''
        if not isinstance(v, basestring):
            v = ''
        out.append(v.replace(u'\x00', '')
                   [:PLOTTER_MAX_LEN])
    return out


def plotter_equations():
    """The standing P1 to P9 equations from the root
    tag; a missing tag (a lab built before round 104)
    reads as nine empty slots, never a fault."""
    try:
        raw = system.tag.readBlocking(
            [PLOTTER_TAG])[0].value
    except:
        raw = None
    return plotter_clean_equations(raw)


def _plotter_tokens(text):
    toks = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ' \t\r\n':
            i += 1
            continue
        if ch.isdigit() or (ch == '.' and i + 1 < n
                            and text[i + 1].isdigit()):
            j = i
            seen_dot = False
            while j < n and (text[j].isdigit()
                             or text[j] == '.'):
                if text[j] == '.':
                    if seen_dot:
                        break
                    seen_dot = True
                j += 1
            if j < n and text[j] in 'eE':
                k = j + 1
                if k < n and text[k] in '+-':
                    k += 1
                if k < n and text[k].isdigit():
                    while k < n and text[k].isdigit():
                        k += 1
                    j = k
            try:
                toks.append(('num', float(text[i:j])))
            except Exception:
                raise _PlotterError(
                    'bad number %s' % text[i:j])
            i = j
            continue
        if ch.isalpha() or ch == '_':
            j = i
            while j < n and (text[j].isalnum()
                             or text[j] == '_'):
                j += 1
            toks.append(('name', text[i:j]))
            i = j
            continue
        two = text[i:i + 2]
        if two in ('**', '//', '<=', '>=', '==',
                   '!='):
            toks.append(('op', two))
            i += 2
            continue
        if ch in '+-*/%<>()[]{},':
            toks.append(('op', ch))
            i += 1
            continue
        raise _PlotterError(
            'unexpected character %r' % ch)
    toks.append(('end', ''))
    return toks


class _PlotterParser(object):
    """Recursive descent over the whitelist grammar;
    builds a tuple tree the evaluator walks. No name
    outside the variable/function sets parses."""

    def __init__(self, text):
        self.toks = _plotter_tokens(text)
        self.pos = 0

    def _peek(self):
        return self.toks[self.pos]

    def _next(self):
        tok = self.toks[self.pos]
        self.pos += 1
        return tok

    def _expect_op(self, op):
        tok = self._next()
        if tok != ('op', op):
            raise _PlotterError(
                'expected %s, got %s' % (op, tok[1]))

    def parse(self):
        node = self._cond()
        if self._peek()[0] != 'end':
            raise _PlotterError(
                'trailing %s' % self._peek()[1])
        return node

    def _cond(self):
        node = self._or()
        if self._peek() == ('name', 'if'):
            self._next()
            cond = self._or()
            if self._next() != ('name', 'else'):
                raise _PlotterError(
                    'conditional needs else')
            return ('if', node, cond, self._cond())
        return node

    def _or(self):
        node = self._and()
        while self._peek() == ('name', 'or'):
            self._next()
            node = ('or', node, self._and())
        return node

    def _and(self):
        node = self._not()
        while self._peek() == ('name', 'and'):
            self._next()
            node = ('and', node, self._not())
        return node

    def _not(self):
        if self._peek() == ('name', 'not'):
            self._next()
            return ('not', self._not())
        return self._compare()

    def _compare(self):
        # HUNT-887 (round 105): chained comparisons
        # keep Python semantics, the Artisan eval
        # shape. Left folding read 300<Y2<400 as
        # (300<Y2)<400, always 1, and 3>2>1 as 0.
        # A chain node evaluates each operand once,
        # left to right, short-circuiting like
        # Python.
        node = self._add()
        ops = []
        nodes = [node]
        while self._peek()[0] == 'op' and \
                self._peek()[1] in ('<', '<=', '>',
                                    '>=', '==',
                                    '!='):
            ops.append(self._next()[1])
            nodes.append(self._add())
        if not ops:
            return node
        if len(ops) == 1:
            return ('cmp', ops[0], nodes[0], nodes[1])
        return ('chain', ops, nodes)

    def _add(self):
        node = self._mul()
        while self._peek() in (('op', '+'),
                               ('op', '-')):
            op = self._next()[1]
            node = ('bin', op, node, self._mul())
        return node

    def _mul(self):
        node = self._unary()
        while self._peek()[0] == 'op' and \
                self._peek()[1] in ('*', '/', '//',
                                    '%'):
            op = self._next()[1]
            node = ('bin', op, node, self._unary())
        return node

    def _unary(self):
        if self._peek() == ('op', '-'):
            self._next()
            return ('neg', self._unary())
        if self._peek() == ('op', '+'):
            self._next()
            return self._unary()
        return self._power()

    def _power(self):
        node = self._primary()
        if self._peek() == ('op', '**'):
            self._next()
            node = ('bin', '**', node, self._unary())
        return node

    def _primary(self):
        tok = self._next()
        if tok[0] == 'num':
            return ('num', tok[1])
        if tok == ('op', '('):
            node = self._cond()
            self._expect_op(')')
            return node
        if tok[0] == 'name':
            name = tok[1]
            if name in ('True', 'False'):
                return ('num', 1.0 if name == 'True'
                        else 0.0)
            if name == 'None':
                return ('none',)
            if name in _PLOTTER_FUNCS:
                self._expect_op('(')
                args = []
                if self._peek() != ('op', ')'):
                    args.append(self._cond())
                    while self._peek() == ('op', ','):
                        self._next()
                        args.append(self._cond())
                self._expect_op(')')
                # HUNT-887: arity refuses by name at
                # parse time. Extra arguments used to
                # be silently ignored (sin(1,2) read
                # sin(1)) and missing ones gapped
                # every sample behind a draws claim;
                # Artisan Python raises TypeError.
                _arity = {
                    'min': (1, None), 'max': (1, None),
                    'pow': (2, 2), 'bit': (2, 2),
                    'log': (1, 2), 'round': (1, 2)}
                _lo, _hi = _arity.get(name, (1, 1))
                if len(args) < _lo or (_hi is not None
                                       and len(args) > _hi):
                    raise _PlotterError(
                        '%s() takes %s argument%s, '
                        'got %d' % (
                            name,
                            _lo if _hi == _lo else
                            ('%d to %d' % (_lo, _hi)
                             if _hi else
                             'at least %d' % _lo),
                            '' if _hi == 1 else 's',
                            len(args)))
                return ('call', name, args)
            if name not in _PLOTTER_VARS:
                raise _PlotterError(
                    'unknown name %s' % name)
            if self._peek() == ('op', '['):
                self._next()
                sign = self._next()
                if sign not in (('op', '+'),
                                ('op', '-')):
                    raise _PlotterError(
                        'shift needs + or -')
                num = self._next()
                if num[0] != 'num' or \
                        num[1] != int(num[1]) or \
                        num[1] > 999:
                    raise _PlotterError(
                        'shift needs a whole number')
                self._expect_op(']')
                shift = int(num[1])
                if sign[1] == '-':
                    shift = -shift
                return ('shift', name, shift)
            if self._peek() == ('op', '{'):
                self._next()
                idx = self._cond()
                self._expect_op('}')
                return ('index', name, idx)
            return ('var', name)
        raise _PlotterError(
            'unexpected %s' % (tok[1] or 'end'))


_PLOTTER_PARSE_CACHE = {}


def _plotter_parse(text):
    # HUNT-975: cache the compiled tree per text.
    # A long legal function re-parsed on every
    # live rebuild (validation, then evaluation,
    # per chart); the tree is immutable tuples,
    # so sharing it is safe. Bounded: the cache
    # clears whole past 64 texts.
    tree = _PLOTTER_PARSE_CACHE.get(text)
    if tree is None:
        tree = _PlotterParser(text).parse()
        if len(_PLOTTER_PARSE_CACHE) >= 64:
            _PLOTTER_PARSE_CACHE.clear()
        _PLOTTER_PARSE_CACHE[text] = tree
    return tree


def _plotter_names(node, out=None):
    """(kind, name) for every variable use, kind
    var, shift or index (HUNT-881/889: b{0} draws
    ghost times while bare b is unavailable, so the
    note scan must tell the forms apart)."""
    if out is None:
        out = []
    if isinstance(node, tuple):
        if node and node[0] in ('var', 'shift',
                                'index'):
            out.append((node[0], node[1]))
        for part in node[1:]:
            _plotter_names(part, out)
    elif isinstance(node, list):
        for part in node:
            _plotter_names(part, out)
    return out


def plotter_equation_error(text):
    """Why one equation cannot run, or None. Empty,
    $ hidden and # commented slots are valid shapes;
    annotate/beans/program blocks refuse by name."""
    eq = (text or '').strip()
    if not eq or eq.startswith('#'):
        return None
    if eq.startswith('$'):
        eq = eq[1:].strip()
        if not eq:
            return 'nothing after $'
        # HUNT-889 (round 105): $# comments a hidden
        # slot out, the Artisan strip order ($ first,
        # then #). It used to refuse on the #.
        if eq.startswith('#'):
            return None
    if eq.startswith('annotate('):
        return 'annotate() is not supported'
    if eq.startswith('beans'):
        return 'beans is not supported'
    if eq.startswith('{'):
        return ('{program} blocks are not supported '
                '(no arbitrary code)')
    try:
        _plotter_parse(eq)
    except _PlotterError:
        import sys as _sys
        return str(_sys.exc_info()[1])
    except Exception:
        return 'does not parse'
    return None


def _plotter_interp(pairs, t):
    """Ghost value at t, bracketed: None outside the
    ghost span or across a hole over 120 s, the
    interp_covered rule."""
    return interp_covered(pairs, t)


def plotter_series(equations, times, bt, ror,
                   ghost_bt=None, ghost_ror=None,
                   fan=None, heat=None, events=None,
                   ghost_events=None, scalars=None,
                   bt_axis=None, ror_axis=None,
                   x_values=None):
    """Evaluate P1 to P9 over aligned sample lists.
    Returns (drawn, notes): drawn is nine lists of
    float-or-None aligned to times (hidden, commented
    and refused slots all None), notes names each
    slot that could not run or read a missing
    variable. Pure: no tag reads, so the live curve
    and the detail grid share one implementation."""
    import math
    eqs = plotter_clean_equations(equations)
    n = len(times)
    # HUNT-995: a non-dict events member is no
    # events, never an AttributeError out of
    # the shared evaluator.
    events = events if isinstance(events, dict) \
        else {}
    ghost_events = ghost_events \
        if isinstance(ghost_events, dict) else {}
    scalars = scalars or {}
    # HUNT-883: ghost pairs dedupe last-wins here
    # too, so B2/RB2 and b{...} read the same ghost
    # sample the decode and interp readers do, even
    # when a caller hands raw pairs.
    ghost_bt = dedupe_pairs(ghost_bt or [])
    ghost_ror = dedupe_pairs(ghost_ror or [])
    # HUNT-935: k/o read the axes the chart draws,
    # not the old fixed 150-460 F band. The
    # producers pass the validated BT pair and
    # the effective RoR pair (auto fitted where
    # auto stands); junk or a missing pair reads
    # the shipped defaults, the axis readers'
    # own fallback, so this stays pure.
    _bt_axis = None
    _ror_axis = None
    try:
        _bt_axis = _bt_axis_pair(bt_axis[0],
                                 bt_axis[1])
    except Exception:
        _bt_axis = None
    try:
        _ror_axis = _ror_axis_pair(ror_axis[0],
                                   ror_axis[1])
    except Exception:
        _ror_axis = None
    if _bt_axis is None:
        _bt_axis = (BT_AXIS_MIN_DEFAULT,
                    BT_AXIS_MAX_DEFAULT)
    if _ror_axis is None:
        _ror_axis = (ROR_AXIS_MIN_DEFAULT,
                     ROR_AXIS_MAX_DEFAULT)
    _plotter_k = ((_bt_axis[1] - _bt_axis[0])
                  / (_ror_axis[1] - _ror_axis[0]))
    _plotter_o = _bt_axis[0] - _ror_axis[0] * _plotter_k

    def _event_index(ev, base_times):
        # HUNT-975: bisect the sorted base times
        # instead of a min scan per event per
        # rebuild (8 events over 601 samples).
        # Nearest wins, ties keep the earlier
        # index, the min scan's answer.
        # HUNT-995: the stamp reads through the
        # strict _bg_main_sec door, the ghost
        # staging rule. _finite alone accepted
        # True as second 1, '480' as a stamp and
        # 99999 or -50 clamped onto an end
        # sample, fabricating an event index
        # (and its temp through Y2{FCs}) from
        # junk. Junk reads -1, absent.
        from bisect import bisect_left
        out = {}
        for name in _PLOTTER_EVENTS:
            tf = _bg_main_sec(ev.get(name))
            if tf is None or not base_times:
                out[name] = -1
                continue
            j = bisect_left(base_times, tf)
            if j <= 0:
                out[name] = 0
            elif j >= len(base_times):
                out[name] = len(base_times) - 1
            elif abs(base_times[j] - tf) \
                    < abs(base_times[j - 1] - tf):
                out[name] = j
            else:
                out[name] = j - 1
        return out

    ev_idx = _event_index(events, times)
    # HUNT-995: a foreground event far outside
    # the curve span reads -1 like its b twin
    # below, instead of clamping onto an end
    # sample and claiming its temp through
    # Y2{DROP}. HUNT-1033 (round 115): the
    # 120 s nearest sample tolerance applies
    # inside the span too, the HUNT-994 ghost
    # rule; an event in a curve hole indexed a
    # sample 300 s away and Y2{FCs} claimed its
    # temp while the ghost twin read -1. Within
    # 120 s of either end the end sample still
    # indexes, one tolerance everywhere.
    for _name in _PLOTTER_EVENTS:
        _t = _bg_main_sec(events.get(_name))
        _j = ev_idx[_name]
        if _t is None or _j < 0 or not times \
                or abs(float(times[_j]) - _t) > 120.0:
            ev_idx[_name] = -1
    ghost_times = [p[0] for p in ghost_bt]
    gev_idx = _event_index(ghost_events, ghost_times)
    # HUNT-984: a ghost event far outside the
    # staged ghost curve span (a COOL stamp past
    # a ghost series that ends at Drop) has no
    # sample to index; it reads -1, the absent
    # value, instead of clamping onto the last
    # sample and claiming its temp.
    # HUNT-994: the 120 s nearest sample
    # tolerance applies inside the span too.
    # A ghost event inside a curve hole indexed
    # a sample 270 s away and B2{bFCs} claimed
    # its temp, while 121 s past the last
    # sample read -1; one tolerance, the
    # interp hole rule, everywhere.
    for _name in _PLOTTER_EVENTS:
        _t = _bg_main_sec(ghost_events.get(_name))
        _j = gev_idx[_name]
        if _t is None or _j < 0 \
                or abs(ghost_times[_j] - _t) > 120.0:
            gev_idx[_name] = -1
    results = [[None] * n for _i in range(9)]
    drawn = [[None] * n for _i in range(9)]
    notes = []
    stack = [0.0] * 10

    def _missing(env):
        if env['paren']:
            return -1.0
        raise _PlotterMissing()

    def _var(name, i, env):
        t = times[i]
        if name == 't':
            return float(t)
        if name == 'Y2':
            v = bt[i] if i < len(bt) else None
            return float(v) if _finite(v) \
                else _missing(env)
        if name == 'R2':
            v = ror[i] if i < len(ror) else None
            return float(v) if _finite(v) \
                else _missing(env)
        if name == 'B2':
            v = _plotter_interp(ghost_bt, t)
            return float(v) if v is not None \
                else _missing(env)
        if name == 'RB2':
            v = _plotter_interp(ghost_ror, t)
            return float(v) if v is not None \
                else _missing(env)
        if name in ('E1', 'FAN'):
            v = fan[i] if fan and i < len(fan) \
                else None
            return float(v) if _finite(v) \
                else _missing(env)
        if name in ('E2', 'HEAT'):
            v = heat[i] if heat and i < len(heat) \
                else None
            return float(v) if _finite(v) \
                else _missing(env)
        if name in ('E3', 'E4'):
            return 0.0
        if name == 'k':
            return _plotter_k
        if name == 'o':
            return _plotter_o
        if name == 'pi':
            return math.pi
        if name == 'e':
            return math.e
        if name in _PLOTTER_EVENTS:
            return float(ev_idx[name])
        if name[1:] in _PLOTTER_EVENTS and \
                name[0] == 'b':
            # HUNT-984: wired. The index of the
            # nearest staged ghost sample, or -1
            # when no ghost or no such ghost event
            # is staged, Artisan's absent value
            # (canvas.py timeindexB). It never
            # gaps: B2{bFCs} with no FC start reads
            # the missing index and gaps there,
            # and a bare bFCs draws -1 flat, which
            # the editor note names below.
            return float(gev_idx[name[1:]])
        if name[1:] in _PLOTTER_EVENTS and \
                name[0] == 'd':
            # HUNT-995: the same strict stamp
            # door; a bool or string stamp
            # counted seconds after a fabricated
            # event.
            ev_t = _bg_main_sec(events.get(name[1:]))
            if ev_t is None:
                return 0.0
            return max(0.0, float(t) - ev_t)
        if name[0] == 'P' and len(name) == 2:
            slot = int(name[1]) - 1
            if slot >= env['slot']:
                return _missing(env)
            v = results[slot][i]
            return float(v) if v is not None \
                else _missing(env)
        if name[0] == 'F' and len(name) == 2:
            return float(stack[-int(name[1])])
        if name in ('aTMP', 'aHUM', 'aPRE',
                    'WEIGHTin', 'MOISTUREin'):
            v = scalars.get(name)
            return float(v) if _finite(v) else 0.0
        if name == 'TEMPunit':
            return 1.0
        if name in ('AUCbase', 'AUCtarget',
                    'AUCvalue'):
            v = scalars.get(name)
            return float(v) if _finite(v) \
                else _missing(env)
        if name in ('pDRY', 'pFCs'):
            ev_name = 'DRY' if name == 'pDRY' \
                else 'FCs'
            if ev_idx[ev_name] >= 0 and \
                    i >= ev_idx[ev_name]:
                return 0.0
            target = scalars.get(
                'dryTempF' if name == 'pDRY'
                else 'fcTempF')
            v = bt[i] if i < len(bt) else None
            r = ror[i] if i < len(ror) else None
            if not _finite(target) or not _finite(v) \
                    or not _finite(r) or float(r) <= 0:
                return -1.0
            if float(v) >= float(target):
                return 0.0
            return (float(target) - float(v)) / \
                (float(r) / 60.0)
        if name == 'x':
            # HUNT-952: x is the channel reading,
            # available only to the symbolic
            # channel functions, which pass their
            # aligned readings as x_values. The
            # plotter producers pass none, so x
            # keeps reading missing there, the
            # Artisan rule (not available in the
            # Plotter).
            v = x_values[i] \
                if x_values is not None \
                and i < len(x_values) else None
            return float(v) if _finite(v) \
                else _missing(env)
        # Y1/R1/B1/RB1, extra devices, tares, b:
        # no such channel on this roaster.
        return _missing(env)

    def _shifted(name, shift, i, env):
        j = i + shift
        if name[0] == 'P' and len(name) == 2:
            slot = int(name[1]) - 1
            if slot >= env['slot'] or j < 0 or j >= n:
                return _missing(env)
            v = results[slot][j]
            return float(v) if v is not None \
                else _missing(env)
        if j < 0 or j >= n:
            return _missing(env)
        return _var(name, j, env)

    def _indexed(name, idx, i, env):
        if idx is None or not _finite(idx):
            return _missing(env)
        # HUNT-1010: a fractional index refused,
        # never rounded onto a sample the
        # equation did not name (Y2{0.5} read
        # sample 0 or 1 by rounding mode). The
        # point gaps and the no-value note
        # names the slot.
        if float(idx) != int(float(idx)):
            return _missing(env)
        j = int(float(idx))
        if name == 't':
            return float(times[j]) \
                if 0 <= j < n else _missing(env)
        if name == 'b':
            return float(ghost_times[j]) \
                if 0 <= j < len(ghost_times) \
                else _missing(env)
        if name == 'Y2':
            v = bt[j] if 0 <= j < len(bt) else None
            return float(v) if _finite(v) \
                else _missing(env)
        if name == 'R2':
            v = ror[j] if 0 <= j < len(ror) else None
            return float(v) if _finite(v) \
                else _missing(env)
        if name == 'B2':
            return float(ghost_bt[j][1]) \
                if 0 <= j < len(ghost_bt) \
                else _missing(env)
        if name == 'RB2':
            return float(ghost_ror[j][1]) \
                if 0 <= j < len(ghost_ror) \
                else _missing(env)
        if name[0] == 'P' and len(name) == 2:
            slot = int(name[1]) - 1
            if slot >= env['slot'] or j < 0 or j >= n:
                return _missing(env)
            v = results[slot][j]
            return float(v) if v is not None \
                else _missing(env)
        return _missing(env)

    def _call(name, args):
        vals = [float(a) for a in args]
        # HUNT-880 (round 105): no call shape may
        # allocate a giant integer per sample. bit()
        # shifted 1 by the typed index, so
        # bit(999999999,1) built a roughly 125 MB
        # integer at every sample of every live
        # rebuild. The index caps at 30 (event bit
        # masks are small; past it the point gaps
        # and the no-value note names the slot), the
        # value masks to the bits the result can
        # test, and round() digits clamp so a huge
        # ndigits cannot stall the tick either.
        # pow/** operands are floats, so overflow
        # errors fast and gaps; no bigint door.
        if not all(_finite(v) for v in vals):
            raise _PlotterError('non-finite argument')
        if name == 'min':
            return min(vals)
        if name == 'max':
            return max(vals)
        if name == 'abs':
            return abs(vals[0])
        if name == 'round':
            # HUNT-1010: fractional digits refuse
            # instead of truncating (round(Y2,
            # 1.9) rounded to 1 digit silently).
            if len(vals) > 1 \
                    and vals[1] != int(vals[1]):
                raise _PlotterError(
                    'round digits must be a whole '
                    'number')
            digits = int(vals[1]) if len(vals) > 1 \
                else 0
            digits = max(-10, min(10, digits))
            # HUNT-968: gateway Jython round()
            # is half away from zero (probed
            # live: round(2.5) drew 3,
            # round(0.125, 2) drew 0.13);
            # Artisan Python 3 round() is
            # banker's (2 and 0.12). Decimal
            # over the exact binary value with
            # ROUND_HALF_EVEN matches CPython,
            # 2.675 to 2.67 included.
            import decimal as _dec
            _ctx = _dec.Context(prec=400)
            _q = _dec.Decimal(1).scaleb(-digits)
            return float(_dec.Decimal(
                vals[0]).quantize(
                    _q,
                    rounding=_dec.ROUND_HALF_EVEN,
                    context=_ctx))
        if name == 'bit':
            # HUNT-1010: fractional bit index or
            # value refuses instead of truncating
            # (bit(1.9, 2) tested bit 1).
            if vals[0] != int(vals[0]) \
                    or vals[1] != int(vals[1]):
                raise _PlotterError(
                    'bit arguments must be whole '
                    'numbers')
            idx = int(vals[0])
            if idx < 0 or idx > 30:
                raise _PlotterError(
                    'bit index %d out of range '
                    '0 to 30' % idx)
            value = int(vals[1]) \
                if abs(vals[1]) <= 2147483647 \
                else int(vals[1] % 2147483648.0)
            return float(min(
                1, value & (1 << idx)))
        if name == 'pow':
            return math.pow(vals[0], vals[1])
        if name == 'log':
            return math.log(vals[0], vals[1]) \
                if len(vals) > 1 else math.log(vals[0])
        fn = getattr(math, name)
        return float(fn(vals[0]))

    def _eval(node, i, env):
        kind = node[0]
        if kind == 'num':
            return node[1]
        if kind == 'none':
            return None
        if kind == 'var':
            return _var(node[1], i, env)
        if kind == 'shift':
            return _shifted(node[1], node[2], i, env)
        if kind == 'index':
            return _indexed(
                node[1], _eval(node[2], i, env),
                i, env)
        if kind == 'call':
            return _call(node[1], [
                _eval(a, i, env) for a in node[2]])
        if kind == 'neg':
            return -float(_eval(node[1], i, env))
        if kind == 'not':
            return 0.0 if _eval(node[1], i, env) \
                else 1.0
        if kind == 'and':
            left = _eval(node[1], i, env)
            return _eval(node[2], i, env) \
                if left else left
        if kind == 'or':
            left = _eval(node[1], i, env)
            return left if left else _eval(
                node[2], i, env)
        if kind == 'if':
            return _eval(node[1], i, env) \
                if _eval(node[2], i, env) \
                else _eval(node[3], i, env)
        if kind in ('cmp', 'chain'):
            # HUNT-887: one comparison or a Python
            # chain (300<Y2<400), operands evaluated
            # once left to right, short-circuiting.
            if kind == 'cmp':
                ops = [node[1]]
                nodes = [node[2], node[3]]
            else:
                ops, nodes = node[1], node[2]
            left = float(_eval(nodes[0], i, env))
            for op, sub in zip(ops, nodes[1:]):
                right = float(_eval(sub, i, env))
                ok = {'<': left < right,
                      '<=': left <= right,
                      '>': left > right,
                      '>=': left >= right,
                      '==': left == right,
                      '!=': left != right}[op]
                if not ok:
                    return 0.0
                left = right
            return 1.0
        if kind == 'bin':
            left = float(_eval(node[2], i, env))
            right = float(_eval(node[3], i, env))
            op = node[1]
            if op == '+':
                return left + right
            if op == '-':
                return left - right
            if op == '*':
                return left * right
            if op == '/':
                return left / right
            if op == '//':
                return left // right
            if op == '%':
                return left % right
            return left ** right
        raise _PlotterError('bad node %s' % kind)

    for slot in range(9):
        raw = eqs[slot].strip()
        if not raw or raw.startswith('#'):
            continue
        hidden = raw.startswith('$')
        eq = raw[1:].strip() if hidden else raw
        # HUNT-889: $# is a hidden comment, no
        # evaluation, the Artisan strip order.
        if eq.startswith('#'):
            continue
        err = plotter_equation_error(raw)
        if err:
            notes.append('P%d: %s' % (slot + 1, err))
            continue
        try:
            tree = _plotter_parse(eq)
        except Exception:
            notes.append('P%d: does not parse'
                         % (slot + 1))
            continue
        # HUNT-881 (round 105): every reason a slot
        # can draw nothing names itself in notes,
        # and the producers now carry notes to the
        # editor (plotter_write_state). Before, both
        # producers discarded notes and the editor
        # claimed draws over an empty curve for Y1,
        # AUCvalue, B2 with no ghost, self or later
        # P references, 1/0, cap refusals and more.
        slot_notes = []
        uses = _plotter_names(tree)
        names = set(nm for _kind, nm in uses)
        unavailable = sorted(set(
            nm for kind, nm in uses
            if (nm in ('Y1', 'R1', 'B1', 'RB1', 'x')
                or (nm == 'b' and kind != 'index')
                or (nm[0] in 'YBT' and len(nm) > 1
                    and nm[1:].isdigit()
                    and nm not in ('Y2', 'B2')))))
        if unavailable:
            slot_notes.append(
                '%s not available on this roaster '
                '(single probe)'
                % ', '.join(unavailable))
        # HUNT-889: indexed access covers t, b, Y2,
        # R2, B2, RB2 and P slots only. E1{0}, FAN{0}
        # and k{0} gapped silently; name the shape.
        # b{0} is supported and claims nothing false.
        bad_index = sorted(set(
            nm for kind, nm in uses
            if kind == 'index'
            and nm not in ('t', 'b', 'Y2', 'R2',
                           'B2', 'RB2')
            and not (nm[0] == 'P' and len(nm) == 2)))
        if bad_index:
            slot_notes.append(
                '%s indexed access is not supported '
                '(use t, b, Y2, R2, B2, RB2 or an '
                'earlier P slot)'
                % ', '.join(bad_index))
        # HUNT-919 (round 107): a negative literal
        # index (Y2{-1}) drew nothing under the
        # generic no-value note; name the shape.
        _neg_index = []
        _stack = [tree]
        while _stack:
            _node = _stack.pop()
            if isinstance(_node, tuple):
                if len(_node) == 3 \
                        and _node[0] == 'index':
                    _idx = _node[2]
                    if isinstance(_idx, tuple) \
                            and len(_idx) == 2 \
                            and _idx[0] == 'neg' \
                            and isinstance(
                                _idx[1], tuple) \
                            and _idx[1][0] == 'num':
                        _neg_index.append(
                            '%s{-%g}' % (
                                _node[1],
                                _idx[1][1]))
                    elif isinstance(_idx, tuple) \
                            and _idx[0] == 'num' \
                            and _idx[1] < 0:
                        _neg_index.append(
                            '%s{%g}' % (
                                _node[1], _idx[1]))
                for _part in _node:
                    if isinstance(_part, tuple):
                        _stack.append(_part)
                    elif isinstance(_part, list):
                        _stack.extend(_part)
        if _neg_index:
            slot_notes.append(
                '%s negative indexed access is not '
                'supported (indexes count from 0)'
                % ', '.join(sorted(set(_neg_index))))
        later = sorted(set(
            nm for nm in names
            if nm[0] == 'P' and len(nm) == 2
            and nm[1].isdigit()
            and int(nm[1]) - 1 >= slot))
        if later:
            slot_notes.append(
                '%s is not an earlier slot'
                % ', '.join(later))
        if 'B2' in names and not ghost_bt:
            slot_notes.append(
                'B2 needs a ghost loaded first')
        if 'RB2' in names and not ghost_ror:
            slot_notes.append(
                'RB2 needs a ghost loaded first')
        if names & set(('E1', 'FAN')) and \
                not (fan and any(
                    _finite(v) for v in fan)):
            slot_notes.append(
                'E1/FAN has no fan levels here')
        if names & set(('E2', 'HEAT')) and \
                not (heat and any(
                    _finite(v) for v in heat)):
            slot_notes.append(
                'E2/HEAT has no heat levels here')
        for nm in ('AUCvalue', 'AUCbase',
                   'AUCtarget'):
            if nm in names and \
                    not _finite(scalars.get(nm)):
                slot_notes.append(
                    '%s is not available here' % nm)
        # HUNT-984: an absent ghost event reads
        # -1 by design; name it so a flat -1 line
        # under the axis is never a silent claim.
        # Channel functions (x_values present)
        # carry no editor note surface, and the
        # Settings copy names the -1 rule there.
        ghost_ev = sorted(set(
            nm for nm in names
            if nm[0] == 'b'
            and nm[1:] in _PLOTTER_EVENTS
            and gev_idx.get(nm[1:], -1) < 0))
        if ghost_ev and x_values is None:
            # HUNT-994: a staged event with no
            # ghost sample within 120 s (outside
            # the span, in a hole, or no ghost
            # curve at all) is not 'no staged
            # ghost event'; name the real shape.
            _staged = [nm for nm in ghost_ev
                       if _bg_main_sec(
                           ghost_events.get(
                               nm[1:])) is not None]
            _absent = [nm for nm in ghost_ev
                       if nm not in _staged]
            if _absent:
                slot_notes.append(
                    '%s has no ghost event to read' % ', '.join(_absent))
            if _staged:
                slot_notes.append(
                    '%s has no ghost sample within 120 s'
                    % ', '.join(_staged))
        # HUNT-1033: a stamped foreground event
        # with no sample within 120 s reads -1;
        # name it like the ghost twin instead of
        # leaving a silent flat -1. An absent
        # event keeps the shipped unnamed -1.
        fg_ev = sorted(set(
            nm for nm in names
            if nm in _PLOTTER_EVENTS
            and ev_idx.get(nm, -1) < 0
            and _bg_main_sec(events.get(nm))
            is not None))
        if fg_ev and x_values is None:
            slot_notes.append(
                '%s has no sample within 120 s' % ', '.join(fg_ev))
        # HUNT-974: the parenthesized bracket
        # sentinel (missing reads -1) is a plotter
        # convention only. A channel function
        # (x_values present) gaps on missing inputs
        # regardless of parentheses: (x+R2) with no
        # R2 drew x-1, (Y2[-1]) drew -1 and delta
        # (x/2) with no x drew -0.5.
        env = {'slot': slot,
               'paren': x_values is None
               and eq.startswith('(')
               and eq.endswith(')')}
        # HUNT-936: the F feedback stack is this
        # slot's own, zero seeded. It used to
        # carry across slots, so P2=F1 read P1's
        # last results instead of its own.
        stack = [0.0] * 10
        bad = 0
        capped = 0
        nones = 0
        for i in range(n):
            try:
                v = _eval(tree, i, env)
                if v is None:
                    nones += 1
                    v = None
                elif isinstance(v, bool) \
                        or not _finite(v) \
                        or abs(float(v)) > 1000000.0:
                    capped += 1
                    v = None
                else:
                    v = float(v)
            except _PlotterMissing:
                v = None
            except Exception:
                v = None
                bad += 1
            results[slot][i] = v
            stack.append(v if v is not None else -1.0)
            stack.pop(0)
            if not hidden:
                drawn[slot][i] = v
        if capped:
            slot_notes.append(
                'values past the 1000000 cap or '
                'non-finite gap (%d of %d samples)'
                % (capped, n))
        any_value = any(v is not None
                        for v in results[slot])
        if n and not any_value and not slot_notes:
            if bad == n:
                slot_notes.append(
                    'no value at any sample '
                    '(check the equation)')
            elif nones == n:
                slot_notes.append(
                    'no value at any sample '
                    '(None reads missing)')
            else:
                slot_notes.append(
                    'no value at any sample')
        for note in slot_notes:
            notes.append('P%d: %s' % (slot + 1, note))
    return drawn, notes


_PLOTTER_STATE_CACHE = {}


def plotter_write_state(context, equations, drawn,
                        notes):
    """Publish one chart's plotter evaluation state
    (HUNT-881): the equations evaluated, the notes
    plotter_series named, and which slots drew at
    least one point. The editor note and the series
    visibility transforms read it, so a slot with no
    points neither claims draws nor shows a legend
    entry. Written only when it changes, so the
    live tick does not churn the tag. A missing
    state tag (a lab built before round 105) costs
    the note, never the curve."""
    try:
        state = {
            'eq': plotter_clean_equations(equations),
            'notes': list(notes or []),
            'drawn': [bool(drawn and slot < len(drawn)
                           and any(v is not None
                                   for v in drawn[slot]))
                      for slot in range(9)]}
        text = system.util.jsonEncode(state)
        if _PLOTTER_STATE_CACHE.get(context) == text:
            return
        _PLOTTER_STATE_CACHE[context] = text
        path = (PLOTTER_LIVE_STATE_TAG
                if context == 'live'
                else PLOTTER_DETAIL_STATE_TAG)
        system.tag.writeBlocking([path], [text])
    except:
        pass


def plotter_read_state(context):
    """The published evaluation state for one chart,
    {} when absent or unreadable."""
    try:
        path = (PLOTTER_LIVE_STATE_TAG
                if context == 'live'
                else PLOTTER_DETAIL_STATE_TAG)
        raw = system.tag.readBlocking([path])[0].value
        data = system.util.jsonDecode(raw) \
            if isinstance(raw, basestring) and raw \
            else None
        return data if isinstance(data, dict) else {}
    except:
        return {}


def plotter_status_text(equations=None, state=None):
    """One line for the editor card: which slots draw,
    which hide or comment, and every refusal by name.
    Reads the standing equations when none pass.
    HUNT-881: with the detail evaluation state, a
    slot that drew no points says no line and names
    its notes instead of claiming draws, and notes
    on a drawing slot (cap gaps) ride along."""
    eqs = plotter_equations() if equations is None \
        else plotter_clean_equations(equations)
    notes = []
    drawn = None
    if isinstance(state, dict) and \
            plotter_clean_equations(
                state.get('eq')) == eqs:
        notes = [n for n in (state.get('notes') or [])
                 if isinstance(n, basestring)]
        if isinstance(state.get('drawn'), list) \
                and len(state['drawn']) == 9:
            drawn = state['drawn']
    parts = []
    for i, raw in enumerate(eqs):
        eq = raw.strip()
        if not eq:
            continue
        err = plotter_equation_error(raw)
        slot_notes = [n[len('P%d: ' % (i + 1)):]
                      for n in notes
                      if n.startswith('P%d: ' % (i + 1))]
        if err:
            parts.append('P%d refused: %s'
                         % (i + 1, err))
        elif eq.startswith('#') or \
                eq.startswith('$#') or \
                eq.startswith('$ #'):
            parts.append(
                'P%d %scommented out' % (
                    i + 1,
                    'hidden, ' if eq.startswith('$')
                    else ''))
        elif eq.startswith('$'):
            part = 'P%d hidden' % (i + 1)
            if slot_notes:
                part += ' (' + '; '.join(
                    slot_notes) + ')'
            parts.append(part)
        elif drawn is not None and not drawn[i]:
            part = 'P%d no line' % (i + 1)
            if slot_notes:
                part += ': ' + '; '.join(slot_notes)
            parts.append(part)
        else:
            part = 'P%d draws' % (i + 1)
            if slot_notes:
                part += ' (' + '; '.join(
                    slot_notes) + ')'
            parts.append(part)
    if not parts:
        return ('No equations yet; type one, '
                'for example Y2 - B2 or R2 * k + o, '
                'and press Plot.')
    return '; '.join(parts) + '.'


def plotter_series_visible(raw, slot, context=None):
    """Chart series visibility transform: a slot with
    no equation, a comment or a refusal hides its
    series and legend entry; $ hidden slots evaluate
    for later slots but never draw. HUNT-881: the
    binding reads the chart's evaluation state tag,
    so a slot that drew no points hides like an
    empty slot. A plain equations value (the pre
    round 105 shape) keeps the parse-only answer."""
    if not 1 <= slot <= 9:
        return False
    data = raw
    if isinstance(raw, basestring) and raw.strip() \
            .startswith('{'):
        try:
            data = system.util.jsonDecode(raw)
        except:
            data = None
    if isinstance(data, dict):
        eqs = plotter_clean_equations(data.get('eq'))
        eq = eqs[slot - 1].strip()
        if not eq or eq.startswith('#') \
                or eq.startswith('$') \
                or plotter_equation_error(eq) \
                is not None:
            return False
        flags = data.get('drawn')
        if isinstance(flags, list) \
                and len(flags) == 9:
            return bool(flags[slot - 1])
        return True
    eqs = plotter_clean_equations(raw)
    eq = eqs[slot - 1].strip()
    return bool(eq) and not eq.startswith('#') \
        and not eq.startswith('$') \
        and plotter_equation_error(eq) is None


def _validate_plotter_text(raw):
    """The PlotterEquationsJson backup value checked
    strictly: JSON list of at most nine strings, each
    at most the 300 character cap, no NUL or unpaired
    surrogate. Equation syntax is not judged here; a
    refused equation restores and the editor names
    it, the alarm guard shape."""
    # HUNT-886 (round 105): the raw cap sizes for
    # worst-case JSON escaping (six chars per
    # character, the \uXXXX shape). At 9 x 308 the
    # validator refused nine accepted 300 character
    # quote or backslash equations and the backup
    # sanitizer silently omitted the whole member.
    # The decoded per-equation cap below is the
    # real bound.
    if not isinstance(raw, basestring) \
            or len(raw) > 9 * (6 * PLOTTER_MAX_LEN + 8):
        raise ValueError('the backup settings plotter '
                         'equations are malformed.')
    if not raw.strip():
        return
    try:
        data = system.util.jsonDecode(raw)
    except:
        raise ValueError('the backup settings plotter '
                         'equations are not readable '
                         'JSON.')
    if not isinstance(data, list) or len(data) > 9 \
            or _settings_has_nul(data) \
            or _has_unpaired_surrogate(data) \
            or any(not isinstance(v, basestring)
                   or len(v) > PLOTTER_MAX_LEN
                   for v in data):
        raise ValueError('the backup settings plotter '
                         'equations are malformed.')


# ---------------------------------------------------------------- forms

def coerce(member, value):
    """Form payloads carry numbers as strings; coerce per member.
    HUNT-542 (polish round 77): the text branch was
    str(value), which byte encodes a unicode name in
    Jython, so an accented bean name staged through
    Quick Stage, the config form, the editor or Roast
    Again stored as mojibake. Text stays unicode; a
    byte string decodes as UTF-8, the _toast_text rule."""
    # HUNT-903 (round 106): bool and container
    # junk refuses instead of fabricating, the
    # HUNT-799 read side rule at the write
    # door. True coerced to a 1.0 g weight and
    # a list bean name to its Python repr;
    # callers already skip or name a value
    # coerce cannot read. Numeric strings
    # still coerce, the form payload shape.
    if member in FORM_BOOLS:
        if isinstance(value, bool):
            return value
        if isinstance(value, (list, tuple, dict)):
            raise ValueError(
                'not a bool value: %r' % (value,))
        return unicode(value).strip().lower() in (
            'true', '1', 'yes', 'on')
    if member in FORM_INTS or member in FORM_FLOATS:
        if isinstance(value, bool) \
                or isinstance(value, (list, tuple, dict)):
            raise ValueError(
                'not a numeric value: %r' % (value,))
        if member in FORM_INTS:
            return int(float(value))
        return float(value)
    if isinstance(value, unicode):
        return value
    if isinstance(value, str):
        try:
            return value.decode('utf-8')
        except:
            return value.decode('latin-1')
    raise ValueError('not a text value: %r' % (value,))


PERCENT_FORM_FIELDS = ('MoisturePct', 'RoastedMoisturePct',
                       'AmbientHumidityPct')

# HUNT-873 (round 104): the metadata form's declared
# ranges, enforced at the library submit doors. The
# form widgets carry these min/max constraints, but a
# library level submit (config, Quick Stage, editor)
# wrote past them: ChargeWeightG 99999, DensityGL
# 1e308, AmbientTempF -9999, a harvest year of 3000
# and a color of 9999 all landed. clamp_form_value
# clamps into the range; the editor drops a changed
# out of range TargetDropTempF by name instead (its
# range is a refusal, the HUNT-601 shape), and an
# unchanged wider stored value (an imported 5000 g
# charge, under the 100000 g import cap) keeps
# standing through an unrelated edit. GreensTempF
# keeps the 700 F physical cap over the form's 140 F
# widget max (HUNT-772): greens at charge can read
# near charge temp. A stored 0 is the unset reading
# and survives a positive minimum.
FORM_CAPS = {
    'HarvestYear': (1900.0, 2100.0),
    'MoisturePct': (0.0, 100.0),
    'DensityGL': (0.0, 2000.0),
    'ChargeWeightG': (1.0, 2000.0),
    'WeightOutG': (0.0, 2000.0),
    'RoasterSizeKg': (0.0, 100.0),
    'RoasterHeating': (0.0, 99.0),
    'VolumeInMl': (0.0, 100000.0),
    'VolumeOutMl': (0.0, 100000.0),
    'DefectsWeightG': (0.0, 5000.0),
    'RoastedDensityGL': (0.0, 2000.0),
    'BeanSizeMinMm': (0.0, 30.0),
    'BeanSizeMaxMm': (0.0, 30.0),
    'WholeColor': (0.0, 150.0),
    'GroundColor': (0.0, 150.0),
    'AmbientTempF': (-50.0, 140.0),
    'AmbientHumidityPct': (0.0, 100.0),
    'AmbientPressureHPa': (0.0, 2000.0),
    'RoastedMoisturePct': (0.0, 100.0),
    'GreensTempF': (-50.0, 700.0),
}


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
    if member in FORM_CAPS:
        # HUNT-873: clamp into the form range, the
        # 0 unset reading preserved under a positive
        # minimum (HarvestYear, ChargeWeightG).
        _lo, _hi = FORM_CAPS[member]
        if v != 0.0 or _lo <= 0.0:
            v = max(_lo, min(_hi, v))
    elif member in PERCENT_FORM_FIELDS:
        v = max(0.0, min(100.0, v))
    elif member == 'GreensTempF':
        # HUNT-772 (round 97): greens keeps its
        # negative allowance (cold storage) but
        # caps at the 700 F physical band every
        # other temp read uses. A typo'd 5000
        # landed on the tag through this form and
        # poisoned the saved phase table while the
        # live line read the TP fallback.
        v = min(700.0, v)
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


TEMP_FORM_FIELDS = ('TargetDropTempF', 'AmbientTempF',
                    'GreensTempF')


def form_display_value(member, value):
    """A batch form number at reading precision. A
    computed temp can carry a long decimal tail, and
    the form shows the raw value, so temps read to
    one decimal and other numbers to two. The stored
    value is not rewritten until the form is saved,
    and then only by that rounding."""
    if member not in FORM_FLOATS or isinstance(value, bool):
        return value
    try:
        v = float(value)
    except Exception:
        return value
    if v != v or v in (float('inf'), float('-inf')):
        return value
    return round(v, 1 if member in TEMP_FORM_FIELDS else 2)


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
        data[m] = form_display_value(m, v)
    return data


def config_form_refresh(self):
    """Refill whichever batch form this view holds: the
    Settings Batch primary form, or one accordion group
    form in SettingsBatchGroup. Runs on startup and on
    the bean change refresh message config_submit sends,
    so a group form loaded before the bean changed does
    not keep showing the previous bean's details."""
    root = None
    for name in ('SettingsMetadataRoot',
                 'SettingsBatchGroupRoot'):
        root = self.getChild(name)
        if root is None:
            root = self.view.getChild(name)
        if root is not None:
            break
    if root is None:
        return
    data = config_form_data()
    for name in ('MetaForm', 'MetaFormOrigin',
                 'MetaFormGreen', 'MetaFormRoaster',
                 'MetaFormResults'):
        form = root.getChild(name)
        if form is not None:
            form.props.data = dict(data)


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
            clear_roast_again_outcome(reset_levels=True)
            # The batch form is split across the primary
            # form and the accordion groups, each saving
            # on its own. A group form loaded before this
            # bean change still shows the previous bean's
            # carried or cleared details, and saving it
            # would write them back over the carry. Refill
            # every section form in this session from the
            # tags as they now stand.
            try:
                system.perspective.sendMessage(
                    'roastery-batch-form-refresh', {},
                    scope='session')
            except:
                # Bare except: a session fault is a Java
                # throwable (the HUNT-36 rule), and the
                # save itself has already landed.
                pass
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
# button navigates to /settings/metadata). The per roast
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
            'A roast is in progress; finish or reset it '
            'before setting up the next one.', 'warning')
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
    # HUNT-647 (polish round 86): internal whitespace
    # folds too. A double space or a pasted
    # non-breaking space keyed a different bean from
    # the single spaced spelling, so charge
    # guidance and the carry forward missed the
    # prior roast of the bean on screen. Runs of
    # whitespace read as one space, the trim rule
    # carried inside the name; _stock_key and
    # _filter_fold mirror it.
    return u' '.join(key.split())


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
            'A roast is in progress; finish or reset it '
            'before setting up the next one.')
        return
    # HUNT-472 (polish round 67): Quick Stage stages the
    # NEXT roast, so at Complete with an unsaved finished
    # roast in the workspace a bean change rewrote that
    # roast's identity (and cleared its descriptive
    # members) before Save could record it. Refuse and
    # arm the Summary card's Discard Unsaved button; the
    # full metadata form stays the way to correct the
    # finished roast's own fields before saving.
    if guard_unsaved_finished(self, 'Set up next roast'):
        held = unsaved_finished_batch()
        if held and held.get('editorChanged'):
            # HUNT-537: name the editor side, not a
            # blanket not saved.
            self.view.custom.stageNote = (
                'Batch %s changed in the Log editor '
                'and on the Roast page; press Discard '
                'Unsaved on the Summary card before '
                'setting up the next roast.'
                % held['number'])
        elif held and held.get('dirty'):
            self.view.custom.stageNote = (
                'Batch %s has changes since it was '
                'saved; save it from the Summary card, '
                'or press Discard Unsaved there, '
                'before setting up the next roast.'
                % held['number'])
        else:
            self.view.custom.stageNote = (
                'Batch %s is finished but not saved; '
                'save it from the Summary card, or '
                'press Discard Unsaved there, before '
                'setting up the next roast.'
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
                'Type the bean name first.')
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
        # HUNT-873: the raw value rides beside the
        # clamped one so the HUNT-441 refusal below
        # still sees a 99999 g charge the clamp would
        # quietly turn into 2000 g.
        pairs.append((k, clamp_form_value(k, v), v))
    if dropped:
        names = [form_label(k) for k in dropped]
        self.view.custom.stageNote = (
            'Not saved: %s did not read as a valid '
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
    for k, _clamped, v in pairs:
        if not _finite(v):
            continue
        if k == 'ChargeWeightG' and float(v) > 2000:
            out_of_range.append(k)
        if k == 'TargetDropTempF' and not (
                200.0 <= float(v) <= 500.0):
            out_of_range.append(k)
    pairs = [(k, v) for k, v, _raw in pairs]
    if out_of_range:
        names = [form_label(k) for k in out_of_range]
        self.view.custom.stageNote = (
            'Not saved: %s is outside the range the '
            'form allows.' % ', '.join(names))
        return
    if not pairs:
        # An empty payload took the success path and
        # toasted a staging that never happened.
        self.view.custom.stageNote = (
            'Nothing to set up: fill in at least one '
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
            'Not saved: %s is outside the range the '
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
        clear_roast_again_outcome(reset_levels=True)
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
            'Saved %s, %s g. %s'
            % (now['BeanName'], grams,
               _carry_source_text(carry_source)),
            'success')
    elif bean_changed:
        show_toast(
            self,
            'Saved %s, %s g; other bean details '
            'cleared; use Edit for the full form.'
            % (now['BeanName'], grams), 'success')
    else:
        show_toast(
            self,
            'Saved %s, %s g.' % (now['BeanName'], grams),
            'success')


def main_startup(self):
    # Kept as the Roast page startup entry: theme from the
    # ThemeMode tag (polish phase 2 item 7). The old
    # theme_toggle is gone with the TabBar theme button.
    # HUNT-632 (polish round 85): the HUNT-627 mark
    # guard lived in page_startup, which RoastPage
    # never calls (its onStartup is this function), so
    # a stale analyzer pair stood over a new roast
    # until the next mark press. Run the same guard
    # here; theme stays apply_theme only, the HudBar
    # dock owns chart dark reporting on this page.
    try:
        if hasattr(self.view.custom, 'analyzerMarkBatch'):
            analyzer_mark_batch_guard(
                self,
                read_members(['BatchNumber'])['BatchNumber'],
                epoch=curve_epoch())
    except:
        pass
    # HUNT-640 (polish round 86): default the session
    # dev zoom prop so the axis bindings read a value
    # from the first paint.
    init_dev_zoom(self)
    # Analyzer ghost fields read the staged
    # ghost from first paint, not a stale pair
    # left by an earlier session.
    try:
        update_analyzer()
    except:
        pass
    apply_theme(self)
