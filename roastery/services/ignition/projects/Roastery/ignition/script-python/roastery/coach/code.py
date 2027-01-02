# What the roast coach is told with each message. Nothing here writes a tag, a batch or a control.
# The agent's prompt is in config/resources/prod.

import roastery.batches as batches
import roastery.core as core

AGENT = 'roast-coach'
CURVE_STEP_SEC = 15
MAX_BATCHES = 30
FULL_REPORTS = 4
LEVELS = ('Cinnamon', 'New England', 'American', 'City', 'City+',
          'Full City', 'Full City+', 'Vienna', 'French', 'Italian')
LIVE_MEMBERS = (
    'State', 'PhaseLabel', 'BatchNumber', 'BeanName', 'RoastLevel', 'Process',
    'ChargeWeightG', 'BeanTempF', 'RateOfRiseF', 'FanLevel', 'HeatLevel',
    'ActiveSource', 'NoTempReading', 'ChargeTempF',
    'TurningPointElapsedSec', 'TurningPointTempF',
    'DryEndElapsedSec', 'DryEndTempF',
    'FirstCrackStartElapsedSec', 'FirstCrackStartTempF',
    'FirstCrackEndElapsedSec', 'FirstCrackEndTempF',
    'DropElapsedSec', 'DropTempF',
    'TargetDryEndSec', 'TargetDryEndTempF', 'TargetFCSec', 'TargetFCTempF',
    'TargetDropSec', 'TargetDropTempF', 'DTRTargetPct')


def available():
    """True when this gateway has the agent. Local development has no model provider."""
    try:
        return AGENT in [a['name'] for a in system.ai.listAgents()]
    except:
        return False


def _num(v, digits=1):
    if v is None or isinstance(v, bool) or not core._finite(v):
        return None
    return round(float(v), digits)


def _dict(v):
    return v if isinstance(v, dict) else {}


def _filled(d):
    """Without blank, zero and False members, which mean not recorded in this app."""
    return dict((k, v) for k, v in d.items() if v not in (None, '', 0, False, {}, []))


def level_bands():
    """The drop temperatures the app gives each roast level, as [from, to] in F."""
    bands = {}
    for t in range(380, 461):
        name = batches.roast_degree(t)
        bands.setdefault(name, [t, t])[1] = t
    bands['Cinnamon'][0] = None
    bands['Italian'][1] = None
    return bands


def goal_check(goal, drop_temp_f):
    """Compares the measured level with the goal by drop temperature alone."""
    measured = batches.roast_degree(drop_temp_f) if core._finite(drop_temp_f) else ''
    names = dict((n.lower(), i) for i, n in enumerate(LEVELS))
    g = names.get(str(goal or '').strip().lower())
    m = names.get(measured.lower())
    if g is None or m is None:
        verdict = 'unknown'
    elif m < g:
        verdict = 'under'
    elif m > g:
        verdict = 'over'
    else:
        verdict = 'on goal'
    return {'goal': goal or None, 'measuredLevel': measured or None,
            'levelsFromGoal': None if verdict == 'unknown' else m - g,
            'verdictByDropTemp': verdict}


def _curve(rows):
    """One row per CURVE_STEP_SEC, plus every row where the fan or heat changed."""
    out = []
    next_t = None
    last = None
    for r in rows:
        t = _num(r.get('t'), 0)
        if t is None:
            continue
        levels = (_num(r.get('fan'), 0), _num(r.get('heat'), 0))
        if next_t is None or t >= next_t or levels != last:
            out.append([int(t), _num(r.get('bt')), _num(r.get('ror')), levels[0], levels[1]])
            next_t = t + CURVE_STEP_SEC
        last = levels
    return out


def recent_batches(bean=None, limit=10):
    limit = max(1, min(MAX_BATCHES, int(limit or 10)))
    want = str(bean or '').strip().lower()
    ds = batches._run(batches.NQ_SELECT_ALL)
    out = []
    for r in range(ds.rowCount):
        name = ds.getValueAt(r, 'bean_name') or ''
        if want and want not in name.lower():
            continue
        out.append({
            'batch': ds.getValueAt(r, 'batch_number'),
            'bean': name,
            'roasted': str(ds.getValueAt(r, 'roast_start') or ''),
            'dropTempF': _num(ds.getValueAt(r, 'drop_temp_f')),
            'measuredLevel': ds.getValueAt(r, 'roast_degree') or None,
            'developmentPct': _num(ds.getValueAt(r, 'dtr_pct')),
            'totalSec': _num(ds.getValueAt(r, 'total_sec'), 0),
            'chargeG': _num(ds.getValueAt(r, 'charge_g')),
            'weightOutG': _num(ds.getValueAt(r, 'weight_out_g'))})
        if len(out) >= limit:
            break
    return {'batches': out, 'newestFirst': True}


def batch_report(batch_number=None):
    """Everything recorded for one batch. A missing or 0 number means the newest batch."""
    if not batch_number:
        newest = recent_batches(limit=1)['batches']
        if not newest:
            return {'error': 'No batches are saved yet.'}
        batch_number = newest[0]['batch']
    b = batches.get_batch(batch_number)
    if b is None:
        return {'error': 'There is no batch %s.' % batch_number}
    doc = _dict(b['document'])
    meta = _dict(doc.get('metadata'))
    target = _dict(doc.get('target'))
    rows = batches._series_rows(batch_number)
    charge, out_g = _num(meta.get('ChargeWeightG')), _num(meta.get('WeightOutG'))
    loss = _num(100.0 * (charge - out_g) / charge) if charge and out_g else None
    return {
        'batch': b['batchNumber'],
        'bean': b['beanName'],
        'roasted': str(b['roastStart'] or ''),
        'temperatureSource': doc.get('source'),
        'goalCheck': goal_check(meta.get('RoastLevel'), b['dropTempF']),
        'targetDropLevel': batches.roast_degree(_num(target.get('dropTempF'))) or None,
        'levelBandsF': level_bands(),
        'dropTempF': _num(b['dropTempF']),
        'totalSec': _num(doc.get('totalSec'), 0),
        'phases': doc.get('phases'),
        'phaseAnalysis': doc.get('phaseAnalysis'),
        'turningPoint': doc.get('turningPoint'),
        'events': _filled(_dict(doc.get('events'))),
        'target': target,
        'weightLossPct': loss,
        'beanAndNotes': _filled(meta),
        'curveColumns': ['sec', 'beanTempF', 'rateOfRiseFPerMin', 'fan', 'heat'],
        'curve': _curve(rows)}


def live_report():
    """The roast on the machine now, or the last one until the next begins."""
    vals = core.read_members(LIVE_MEMBERS)
    out = {}
    for k, v in vals.items():
        if v is None or v == '':
            continue
        out[k] = v if isinstance(v, (bool, basestring)) else _num(v)
    return {'now': out,
            'levelBandsF': level_bands(),
            'curveColumns': ['sec', 'beanTempF', 'rateOfRiseFPerMin', 'fan', 'heat'],
            'curve': _curve(core.curve_points())}


def page_context(open_batch=0):
    """The open batch or else the newest, in full, with earlier roasts of its bean and the live roast."""
    try:
        recent = recent_batches(limit=MAX_BATCHES)['batches']
        reports = []
        if open_batch or recent:
            first = batch_report(open_batch)
            reports.append(first)
            for r in recent_batches(first.get('bean'), FULL_REPORTS)['batches']:
                if r['batch'] != first.get('batch') and len(reports) < FULL_REPORTS:
                    reports.append(batch_report(r['batch']))
        return {'recentBatches': recent, 'fullReports': reports, 'liveRoast': live_report()}
    except Exception as e:
        system.util.getLogger('roastery.coach').warn('The coach has no batch data: %s' % e)
        return {'error': 'The batch data could not be read.'}
