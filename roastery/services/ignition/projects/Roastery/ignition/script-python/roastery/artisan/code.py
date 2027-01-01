# Roastery Artisan interoperability: import and export of Artisan
# .alog roast profile files. Artisan is Eric's other roast tool
# (the SR800 Pico feed also talks to it), so the roast log speaks
# its format both ways.
#
# Format (from the Artisan 5.0.0 source study,
# knowledge/notes/artisan-file-format.md): an .alog file is ONE
# Python dict literal, parsed by Artisan with ast.literal_eval.
# `mode` ('C' or 'F') is the unit of every temperature in the file.
# The bean curve is temp2, the environment curve temp1, both over
# timex = seconds since RECORDING start. Main events exist only
# as sample indices in timeindex [CHARGE, DRY, FCs, FCe, SCs, SCe,
# DROP, COOL]. Custom slider events live in specialevents with
# values on Artisan's internal scale. Missing readings are -1.
# RoR is never stored; it is recomputed from the temps, which is
# why batch_series keeps temps as truth and this module runs the
# imported temps through roastery.core.compute_ror_series.
#
# Import maps the profile onto the standard batch document and
# series rows through the existing named queries, and keeps
# everything Roastery has no field for (the ET curve, extra
# devices, PID, energy, display colors, computed cache)
# verbatim in the document's `artisan` subdocument (schema grouped
# identity / curves / events / display / settings per the format
# note), so export is lossless. Export rebuilds the .alog dict
# from the stored batch, carrying the imported values when
# present, writes the Artisan 5.0.0 identity fields with the
# signature constant published in the Artisan source (that pair is
# what Artisan's official builds verify, so exported files open
# without a "not genuine" prompt), and finishes with the file
# hash: SHA-256 over the canonical JSON of the profile with every
# int converted to float, exactly as Artisan computes it.
#
# Quantization decisions (documented once, here): Artisan slider
# percents map to SR800 levels with level = 1 + round(pct * 8 /
# 100), clamped to 1..9, and back with pct = (level - 1) * 12.5.
# Series rows start at Charge (negative offsets are dropped; the
# full raw arrays stay in the artisan subdocument). The ET curve
# of a native Roastery batch exports as all -1 (no ET probe).

import ast
import java.lang
import java.security
import java.util

import roastery.batches as batches
import roastery.core as core

LOG = system.util.getLogger('roastery.artisan')

SIGNATURE = ('651a113abb93bbd95c324cc534f9cf0f32a9425dfe8bd3f55c788971'
             'd7979342bbed0e0669b62328842850efbb31a8adcad9f74738'
             'f7d8cc475e86bb3ffa5f00')
ARTISAN_VERSION = '5.0.0'

SLOT_DOC = ('charge', 'dryEnd', 'fcStart', 'fcEnd', 'scStart',
            'scEnd', 'drop')
DEFAULT_ETYPES = ['Air', 'Drum', 'Damper', 'Burner', '--']
ALT_ETYPES = ['Fan', 'Drum', 'Cooling', 'Heater', '--']

STRUCT_KEYS = frozenset([
    'mode', 'timex', 'temp1', 'temp2', 'timeindex',
    'specialevents', 'specialeventstype', 'specialeventsvalue',
    'specialeventsStrings', 'beans', 'weight', 'phases',
    'samplinginterval', 'title', 'hash', 'signature', 'version',
    'revision', 'build', 'recording_version', 'recording_revision',
    'recording_build', 'artisan_os', 'artisan_os_version',
    'artisan_os_arch', 'roastUUID', 'roastbatchnr',
    'roastbatchprefix', 'roastbatchpos', 'roastdate',
    'roastisodate', 'roasttime', 'roastepoch', 'roasttzoffset',
    'locale', 'viewerMode', 'computed'])
CURVE_KEYS = frozenset([
    'extradevices', 'extraname1', 'extraname2', 'extratimex',
    'extratemp1', 'extratemp2', 'extramathexpression1',
    'extramathexpression2'])
EVENT_KEYS = frozenset([
    'etypes', 'default_etypes', 'default_etypes_set',
    'eventsliderunits', 'load_etypes'])
DISPLAY_KEYS = frozenset([
    'extradevicecolor1', 'extradevicecolor2',
    'extraCurveVisibility1', 'extraCurveVisibility2',
    'extraDelta1', 'extraDelta2', 'extraFill1', 'extraFill2',
    'extraLCDvisibility1', 'extraLCDvisibility2',
    'extraNoneTempHint1', 'extraNoneTempHint2',
    'extradrawstyles1', 'extradrawstyles2', 'extralinestyles1',
    'extralinestyles2', 'extralinewidths1', 'extralinewidths2',
    'extramarkers1', 'extramarkers2', 'extramarkersizes1',
    'extramarkersizes2', 'whole_color', 'ground_color',
    'color_system', 'xmin', 'xmax', 'ymin', 'ymax', 'zmin', 'zmax',
    'anno_positions', 'flag_positions'])
IDENTITY_KEYS = (
    'title', 'version', 'revision', 'build', 'recording_version',
    'recording_revision', 'recording_build', 'artisan_os',
    'artisan_os_version', 'artisan_os_arch', 'roastUUID',
    'roastbatchnr', 'roastbatchprefix', 'roastbatchpos',
    'roastdate', 'roastisodate', 'roasttime', 'roastepoch',
    'roasttzoffset', 'locale', 'devices', 'sourcetypes')

GRAMS = {'g': 1.0, 'kg': 1000.0, 'lb': 453.59237,
         'lbs': 453.59237, 'oz': 28.349523125}
# HUNT-113 (polish round 16): Artisan's volume_units are
# ('l', 'gal', 'qt', 'pt', 'cup', 'ml') (artisanlib util.py);
# 'oz' is not an Artisan volume unit at all, and gal/qt/pt/cup
# used to fall through to a factor of 1.0, so a profile with
# volume [0.5, 0.65, 'gal'] imported as 0.5 ml instead of
# 1892.7 ml. US liquid measures, in millilitres.
VOLUMES = {'ml': 1.0, 'l': 1000.0, 'gal': 3785.411784,
           'qt': 946.352946, 'pt': 473.176473,
           'cup': 236.5882365, 'oz': 29.5735,
           'fl oz': 29.5735, 'floz': 29.5735}
DEFECT_FIELDS = (
    ('DefectHeavyFC', 'heavyFC'), ('DefectLowFC', 'lowFC'),
    ('DefectLightCut', 'lightCut'), ('DefectDarkCut', 'darkCut'),
    ('DefectDrops', 'drops'), ('DefectOily', 'oily'),
    ('DefectUneven', 'uneven'), ('DefectTipping', 'tipping'),
    ('DefectScorching', 'scorching'), ('DefectDivots', 'divots'))


# ---------------------------------------------------------------- parse

def _decode_u_escapes(text):
    """Rewrite backslash-u, backslash-U and backslash-x
    escapes in the
    raw .alog text before parsing (HUNT-169, polish round
    22; the backslash-U form added by HUNT-170, polish
    round 23: Jython leaves it raw too, and it is the
    form _literal_str writes for astral characters).
    Jython's ast.literal_eval interprets the standard
    escapes but leaves the unicode and hex escapes raw, so
    a profile whose text fields carry non-ASCII characters
    (every Roastery export escapes them that way, and
    Artisan files can too) imported with the literal
    escape text standing in for the characters. CPython,
    which Artisan runs on, interprets them. The scan runs
    inside string literals only and consumes escapes left
    to right, so an escaped backslash still shields what
    follows it: a note that literally reads backslash
    u0041 keeps its text, while an escape that means e
    acute becomes the character. A decoded char that
    cannot sit raw in the literal (newline, carriage
    return, tab, the string's own quote, backslash
    itself) is rewritten as the short escape form
    literal_eval does interpret. A surrogate pair
    written as two escapes is combined back into
    its one character (Jython unichr refuses a lone
    surrogate, and an emoji in a bean name is two
    escapes in the file); a lone surrogate escape is
    left as written rather than crashing the
    parse."""
    out = []
    i = 0
    n = len(text)
    quote = None
    while i < n:
        ch = text[i]
        if quote is None:
            if ch in ('"', "'"):
                if text[i:i + 3] == ch * 3:
                    quote = ch * 3
                    out.append(quote)
                    i += 3
                    continue
                quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == '\\' and i + 1 < n:
            nxt = text[i + 1]
            if nxt in ('u', 'x', 'U'):
                width = 4 if nxt == 'u' else (
                    8 if nxt == 'U' else 2)
                hexs = text[i + 2:i + 2 + width]
                if len(hexs) == width and all(
                        c in '0123456789abcdefABCDEF'
                        for c in hexs):
                    cp = int(hexs, 16)
                    consumed = 2 + width
                    if width == 4 and \
                            0xD800 <= cp <= 0xDBFF and \
                            text[i + 6:i + 8] == '\\u':
                        hex2 = text[i + 8:i + 12]
                        if len(hex2) == 4 and all(
                                c in '0123456789abcdefABCDEF'
                                for c in hex2):
                            lo = int(hex2, 16)
                            if 0xDC00 <= lo <= 0xDFFF:
                                cp = (0x10000 + ((cp - 0xD800)
                                      << 10) + (lo - 0xDC00))
                                consumed = 12
                    if 0xD800 <= cp <= 0xDFFF \
                            or cp > 0x10FFFF:
                        out.append(text[i:i + consumed])
                        i += consumed
                        continue
                    c = unichr(cp)
                    if c == '\n':
                        out.append('\\n')
                    elif c == '\r':
                        out.append('\\r')
                    elif c == '\t':
                        out.append('\\t')
                    elif c == '\\':
                        out.append('\\\\')
                    elif c == quote[0]:
                        out.append('\\' + c)
                    else:
                        out.append(c)
                    i += consumed
                    continue
            out.append(text[i:i + 2])
            i += 2
            continue
        if text[i:i + len(quote)] == quote:
            out.append(quote)
            i += len(quote)
            quote = None
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def _utf8_repair(data):
    """Decode byte string values in a parsed profile
    back to unicode (HUNT-170, polish round 23; see
    parse_alog). Recursive over dicts, lists,
    tuples and sets; dict keys are repaired
    too. A value that is not valid
    UTF-8 keeps its bytes."""
    if type(data) is str:
        try:
            return data.decode('utf-8')
        except Exception:
            return data
    if isinstance(data, dict):
        return dict((_utf8_repair(k), _utf8_repair(v))
                    for k, v in data.items())
    if isinstance(data, list):
        return [_utf8_repair(v) for v in data]
    if isinstance(data, tuple):
        return tuple(_utf8_repair(v) for v in data)
    if isinstance(data, set):
        # HUNT-950: a set member's mojibake
        # repairs like every other container's;
        # the set shape stands.
        return set(_utf8_repair(v) for v in data)
    return data


def _alog_literal(node, depth=0):
    """One AST node read as a literal value, or
    ValueError (HUNT-897, round 106). The
    whitelist is the shapes Artisan writes:
    dict, list, tuple, set, string, number,
    True, False, None, and the inf and nan
    names repr(float) writes, with a unary
    sign on a number. Attribute access, calls,
    arithmetic and every other expression
    refuse: the old eval fallback executed
    them, so a crafted .alog ran code in the
    gateway. Depth caps nesting."""
    if depth > 100:
        raise ValueError('nested too deep')
    if isinstance(node, ast.Dict):
        out = {}
        for _k, _v in zip(node.keys, node.values):
            if _k is None:
                raise ValueError('dict unpacking')
            out[_alog_literal(_k, depth + 1)] = \
                _alog_literal(_v, depth + 1)
        return out
    if isinstance(node, ast.List):
        return [_alog_literal(_e, depth + 1)
                for _e in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_alog_literal(_e, depth + 1)
                     for _e in node.elts)
    # Jython ast has no Set attribute; the node
    # type name is the check.
    if type(node).__name__ == 'Set':
        return set(_alog_literal(_e, depth + 1)
                   for _e in node.elts)
    if isinstance(node, ast.Str):
        return node.s
    if isinstance(node, ast.Num):
        return node.n
    if type(node).__name__ == 'NameConstant':
        if node.value in (True, False, None):
            return node.value
        raise ValueError('name constant')
    if isinstance(node, ast.Name):
        if node.id == 'True':
            return True
        if node.id == 'False':
            return False
        if node.id == 'None':
            return None
        if node.id == 'inf':
            return float('inf')
        if node.id == 'nan':
            return float('nan')
        raise ValueError('name %s' % node.id)
    if isinstance(node, ast.UnaryOp) \
            and isinstance(node.op,
                           (ast.USub, ast.UAdd)):
        _v = _alog_literal(node.operand, depth + 1)
        if isinstance(_v, bool) \
                or not isinstance(
                    _v, (int, long, float)):
            raise ValueError('signed non-number')
        return -_v if isinstance(
            node.op, ast.USub) else _v
    raise ValueError('non-literal expression')


def parse_alog(text):
    """Parse .alog text exactly as Artisan's loader does: the
    first character must be '{' and the body must evaluate as a
    Python literal dict. HUNT-897: literal_eval when it
    succeeds, the _alog_literal whitelist otherwise (it
    also reads the inf and nan names literal_eval
    refuses); never eval."""
    if text is None:
        raise ValueError('Empty file.')
    stripped = text.strip()
    if not stripped.startswith('{'):
        raise ValueError('Not an Artisan .alog file: the first '
                         'character must be an opening brace.')
    stripped = _decode_u_escapes(stripped)
    # HUNT-949: deep nesting refuses by name.
    # It used to surface as the false 'not a
    # literal profile dict' (the recursion
    # RuntimeError swallowed by the generic
    # handler), and a literal_eval success at
    # depth would recurse in _utf8_repair.
    _deep = ('Not an Artisan .alog file: the '
             'content is nested too deep to be a '
             'profile.')
    try:
        data = ast.literal_eval(stripped)
    except RuntimeError:
        raise ValueError(_deep)
    except Exception:
        try:
            _tree = ast.parse(stripped, mode='eval')
            data = _alog_literal(_tree.body)
        except RuntimeError:
            raise ValueError(_deep)
        except Exception as e:
            if str(e) == 'nested too deep':
                raise ValueError(_deep)
            raise ValueError(
                'Not an Artisan .alog file: the '
                'content is not a literal profile '
                'dict.')
    _stack = [(data, 0)]
    while _stack:
        _v, _depth = _stack.pop()
        if _depth > 100:
            raise ValueError(_deep)
        if isinstance(_v, dict):
            for _k in _v:
                _stack.append((_k, _depth + 1))
                _stack.append((_v[_k], _depth + 1))
        elif isinstance(_v, (list, tuple, set)):
            for _item in _v:
                _stack.append((_item, _depth + 1))
    # HUNT-170 (polish round 23): Jython's parser reads
    # every string literal in the file as a byte string,
    # encoding any non-ASCII character in it (the real
    # characters _decode_u_escapes just restored, or raw
    # UTF-8 from a foreign file) as UTF-8 bytes standing
    # in the value as separate characters, so an
    # imported 'Cafe' + e acute was stored as mojibake
    # and Roastery's own export did not survive its own
    # importer. Decode every byte string value in the
    # parsed profile back to the unicode text it
    # encodes; ASCII values decode to themselves and
    # text that is not valid UTF-8 is left as written.
    data = _utf8_repair(data)
    if not isinstance(data, dict):
        raise ValueError('Not an Artisan .alog file: the content '
                         'is not a profile dict.')
    if 'timex' not in data or 'temp2' not in data:
        raise ValueError('Not an Artisan roast profile: it has '
                         'no timex/temp2 curve arrays.')
    return data


def _proper(v):
    """Artisan is_proper_temp: -1, 0 and None are missing.
    HUNT-813 (round 100): a bool is not a temp; True
    read as a proper 1.0 F sample, so an all-True
    temp2 imported as a flat 1 F curve."""
    return not isinstance(v, bool) and v is not None \
        and v != -1 and v != 0


def _num(v, default=0.0):
    # HUNT-813: a bool is not a number at the
    # Artisan readers, the house rule everywhere
    # else; weight [True, True] stored 1.0 g
    # charge and out, and a bool ChargeWeightG
    # exported as 1.0.
    if isinstance(v, bool):
        return default
    try:
        f = float(v)
    except Exception:
        return default
    # HUNT-163 (polish round 22): float() accepts the
    # strings 'nan' and 'inf', and _to_f has rejected
    # non-finite temps since HUNT-125, but the metadata
    # fields fed through _num stored them verbatim: a
    # foreign .alog could plant a NaN moisture or an
    # Inf roaster size in the document, where the loss
    # math and the editor then fabricated values from
    # them. A non-finite number is not a measurement;
    # read it as the default, the way a missing one is.
    if f != f or f in (float('inf'), float('-inf')):
        return default
    return f


def _finite_float(v):
    """float(v) when v converts to a finite number, else
    None (HUNT-173, polish round 23). The import sample
    and index conversions use it so one junk entry is
    read as absent instead of raising out of the whole
    conversion, the _num/_to_f philosophy applied to the
    curve arrays and the event indices. HUNT-813: a
    bool reads absent; timeindex True shifted the
    charge index and every event 30 s early."""
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except Exception:
        return None
    if f != f or f in (float('inf'), float('-inf')):
        return None
    return f


def _text(v):
    """A profile text field: the string itself, else ''
    (HUNT-217, polish round 31). profile_to_batch read
    the text fields with p.get('beans') or '', so a
    foreign file whose beans was a list or a dict stored
    the container verbatim as the batch's bean name (the
    import success message and the bean_name column
    showed the Python repr). A junk text field costs
    the field, not the roast (the HUNT-192/209 rule):
    a non-string reads as empty."""
    return v if isinstance(v, basestring) else ''


def _dict_or(v):
    """A stored document member read as a dict: anything
    that is not a dict reads as empty, the batches rule
    for the same document (HUNT-197) applied to this
    module's reads (HUNT-206, polish round 29)."""
    return v if isinstance(v, dict) else {}


def _list_or(v):
    """A profile field read as a list: a scalar shape for
    a list field reads as an absent field, so a junk
    field costs the field, not the roast (HUNT-209,
    polish round 29)."""
    return v if isinstance(v, list) else []


def _clean_temp(v):
    """A curve temp for the stored document and the
    export: the finite float the value reads as, or -1.0
    (Artisan's missing marker, which _proper and _to_f
    both read as missing) when it cannot be read
    (HUNT-196, polish round 27)."""
    f = _finite_float(v)
    return f if f is not None else -1.0


def _carried_temp(v):
    """A temp in a carried curve array on export:
    _clean_temp plus the HUNT-182 physical band
    (HUNT-310, polish round 47). A finite but impossible
    reading (a -500 F glitch in a hand edited or
    pre-band document) rode the carried arrays verbatim
    into the computed turning point; in an index aligned
    array the sample cannot drop out, so it reads as
    the missing marker instead."""
    f = _clean_temp(v)
    if f != -1.0 and (f < 0.0 or f > 700.0):
        return -1.0
    return f


def _to_f(v, mode, band=True):
    if not _proper(v):
        return None
    # HUNT-173 (polish round 23): a non-numeric sample
    # (a junk string, an empty string where a recorder
    # writes a missing reading) raised ValueError out of
    # float() and rejected the whole import. An
    # unreadable reading is a missing sample, the same
    # rule the non-finite guard below already applies.
    try:
        v = float(v)
    except Exception:
        return None
    # HUNT-125 (polish round 18): NaN and Inf pass _proper
    # (they are not None, -1 or 0) and used to import as
    # real samples; the series insert then failed on the
    # NaN payload and the whole import rolled back. A
    # non-finite reading is a missing sample.
    if v != v or v in (float('inf'), float('-inf')):
        return None
    # HUNT-812 (round 100): convert only on an
    # exact C mode, the Artisan loader rule. An
    # unknown mode ('K', 'f', True) converted as
    # Celsius and fabricated the curve; it reads
    # as the missing-mode F default now.
    f = v * 9.0 / 5.0 + 32.0 if mode == 'C' else v
    # HUNT-182 (polish round 24): the editor has enforced a
    # 0 to 700 F physical band on event temps since
    # HUNT-129, but the import path never got it, so one
    # glitch sample in a foreign file (a 10000 F drop, a
    # -500 F curve point) was stored as truth and fed the
    # AUC, the RoR and every later export. A reading
    # outside the band is a missing sample, the same rule
    # the non-finite guard above already applies. The
    # band covers the bean and environment curves and the
    # event temps; the ambient and greens metadata fields
    # pass band=False, because HUNT-129 deliberately
    # allows both negative (cold room, cold storage) and
    # HUNT-157 round trips a stored -10 F ambient.
    if band and (f < 0.0 or f > 700.0):
        return None
    return f


def _from_f(v, mode):
    if v is None or isinstance(v, bool):
        return None
    v = float(v)
    # HUNT-812: exact C only, the _to_f rule.
    return (v - 32.0) * 5.0 / 9.0 if mode == 'C' else v


def _pct_from_internal(v):
    """Artisan event value scale (util.py
    events_internal_to_external_value): the whole closed
    band [-1, 1] maps to 0, above it (v - 1) * 10, below
    it (v + 1) * 10. Artisan also rounds its external
    value to an integer; the percent here stays a float
    for the level math and the trace label, and the two
    agree wherever Artisan's own one decimal internal
    values land.
    HUNT-277 (polish round 42): the band used to fall
    through to v * 10, so an imported internal 0.7 read
    as 7 percent and crossed the level rounding step
    (level 2 where Artisan shows 0 percent, level 1),
    and an internal -0.5 read as -5 percent."""
    v = _num(v)
    if -1.0 <= v <= 1.0:
        return 0.0
    if v > 1.0:
        return (v - 1.0) * 10.0
    return (v + 1.0) * 10.0


def _internal_from_pct(pct):
    # HUNT-841: the negative branch mirrors
    # _pct_from_internal (Artisan
    # events_external_to_internal_value): below
    # zero the internal value is pct / 10 - 1, so
    # -50 percent is -6.0, not -4.0, and a
    # negative percent round trips.
    pct = float(pct)
    if pct == 0:
        return 0.0
    if pct < 0:
        return pct / 10.0 - 1.0
    return pct / 10.0 + 1.0


def _level_from_pct(pct):
    lvl = 1 + int(round(float(pct) * 8.0 / 100.0))
    return max(1, min(9, lvl))


def _pct_from_level(level):
    return (float(level) - 1.0) * 12.5


def _iso(epoch_ms):
    if epoch_ms is None:
        return None
    return system.date.format(java.util.Date(long(epoch_ms)),
                              "yyyy-MM-dd'T'HH:mm:ss")


def _profile_epoch_ms(p):
    """Epoch ms of the charge moment: roastepoch (recording
    start) plus the charge offset, with an isodate fallback."""
    t0 = 0.0
    ti = _list_or(p.get('timeindex'))
    timex = _list_or(p.get('timex'))
    # HUNT-186 (polish round 25): the raw index and
    # sample were read uncoerced. A string timeindex
    # ('2') failed the isinstance check, the charge
    # offset was silently dropped, and every absolute
    # timestamp of the import (roastStart, the event
    # and series ts values, the roast_start column)
    # landed early by the charge offset while the
    # elapsed times stayed right; a float timeindex
    # (2.0, the JSON round trip shape) raised 'list
    # indices must be integers' and rejected the
    # import outright. HUNT-173 taught profile_to_batch
    # to coerce the same values through _finite_float;
    # do the same here. An unreadable index or sample
    # keeps the recording start, the previous fallback.
    if ti:
        _ci = _finite_float(ti[0])
        if _ci is not None:
            _i = int(_ci)
            if 0 <= _i < len(timex):
                _tv = _finite_float(timex[_i])
                # HUNT-979: a charge offset past a
                # day is not a recording offset.
                if _tv is not None \
                        and abs(_tv) <= 86400.0:
                    t0 = _tv
    epoch = p.get('roastepoch')
    if epoch:
        # HUNT-191 (polish round 26): the epoch was
        # converted unguarded, so a junk value ('abc',
        # 'nan', 'inf' in a foreign or hand edited file)
        # raised ValueError or OverflowError and rejected
        # the whole import even when the same file carried
        # a valid roastisodate that imports fine on its
        # own. Coerce through _finite_float (the HUNT-186
        # rule for this same function's index and sample);
        # an unreadable epoch falls through to the isodate
        # fallback below, the way a missing one does.
        _ef = _finite_float(epoch)
        # HUNT-979: sanity-bound the epoch and the
        # charge offset. A huge finite roastepoch
        # (1e306) overflowed long() and crashed the
        # import, ignoring a valid roastisodate;
        # 1e15 landed unbounded downstream. An
        # epoch outside 1970 to 2100, or a charge
        # offset past a day, falls through to the
        # isodate fallback, the HUNT-191 intent.
        if _ef is not None \
                and 0 < _ef < 4102444800.0 \
                and abs(t0) <= 86400.0:
            return long(_ef * 1000.0 + t0 * 1000.0), t0
    isodate = p.get('roastisodate')
    if isodate:
        try:
            dt = system.date.parse(
                '%s %s' % (isodate, p.get('roasttime') or '00:00:00'),
                'yyyy-MM-dd HH:mm:ss')
            return dt.getTime(), t0
        except:
            # HUNT-164 (polish round 22): bare except on
            # purpose, the HUNT-36 pattern. system.date
            # .parse throws a Java ParseException, which
            # except Exception does not catch in Jython,
            # so a malformed roastisodate in a hand edited
            # or foreign file crashed the whole import
            # instead of falling back to no roast date.
            pass
    return None, t0


# HUNT-800 (round 100): Artisan profile alarms.
# Artisan stores the alarm table in every profile as
# parallel arrays (alarmflag, alarmguard,
# alarmnegguard, alarmtime, alarmoffset, alarmcond,
# alarmsource, alarmtemperature, alarmaction,
# alarmbeep, alarmstrings, alarmsetlabel) and can
# load it back from a profile or a background.
# profile_alarms converts the representable rows to
# Roastery definitions for doc['alarms'], the same
# per-batch store a native save snapshots;
# alarms_to_profile converts back for export.
# Rows Roastery cannot represent (an ET or extra
# device source, a program, button, slider or
# event action, a COOL guard, both an If Alarm
# and an If Not Alarm guard on one row (Roastery
# carries one guard polarity per alarm,
# HUNT-816), unreadable fields) are
# skipped by count and reason in the returned note,
# never silently: the note lands in
# doc['alarmStoreNote'] and every load door repeats
# it. The raw arrays still ride verbatim in the
# artisan settings carry, and export keeps that
# carry while the stored table still equals its
# conversion, so an untouched import re-exports
# losslessly, skipped rows included.
# HUNT-827: Artisan alarmtime 10 (If Alarm)
# converts whole as a relative dependent
# (guardAlarmRel): the value is a delta from the
# guard trigger reading and a positive offset
# triggers that many seconds after the guard,
# whichever comes first, closing the round 100
# deviation that imported it absolute. Export
# writes alarmtime 10 back for a resolved
# positive relative guard; a negative relative
# guard has no Artisan shape (alarmtime 10
# requires a positive guard), so it exports its
# If Not guard with an absolute value and the
# relative mode is lost on that trip, documented
# here. HUNT-849: a relative Time source is
# offset only in Artisan (source -3 ignores
# cond and temperature there); import encodes
# the offset as the delta threshold so it
# fires at guard plus offset, not at the guard
# tick, export folds the native first fire
# delay into the offset, and the lossy shapes
# (a cond or temperature Artisan ignores, a
# relative Time cond only Roastery reads) are
# named in the import note and the export
# toast instead of passing silently. HUNT-828: equal and not equal conditions
# convert (alarmcond 2 and 3); equal reads within
# half a unit in Roastery. alarmbeep has no
# Roastery equivalent
# and does not convert. A Time source alarm exports
# as Artisan source None: a >= threshold behind a
# None or Charge guard folds into the offset
# (HUNT-819, the later of offset and threshold, so
# the fire time survives), behind an event guard
# the absolute threshold has no Artisan shape and
# the offset alone exports, and a <= threshold
# exports alarmcond 0 with the threshold in
# alarmtemperature, which import honors as written
# (Artisan itself ignores cond and temperature for
# a None source and reads a plain timer, so the
# <= shape is a Roastery round-trip encoding, not
# Artisan semantics). An unresolved guard exports
# as a positive self guard (HUNT-821): Artisan
# names guards by row index and the target row is
# gone, and exporting no guard would turn a
# never-arming alarm into a firing one, while a
# self guard never fires in either app and
# reimports as the sentinel (a negative sentinel
# loses its polarity on that trip, never-arming
# either way). Name and message share the one
# Artisan alarm string (HUNT-823): export writes
# the message, or the name when the message is
# empty, so a distinct name does not survive a
# round trip, an empty message reimports with the
# name as both, padding strips, and a # in the
# message truncates on reimport because Artisan
# reads text after # as a comment (canvas.py
# alarmstrings), so there is no safe encoding.

_ALARM_TIME_GUARDS = {-1: 'None', 9: 'None', 0: 'Charge',
                      1: 'Dry End', 2: 'FC Start',
                      3: 'FC End', 4: 'SC Start',
                      5: 'SC End', 6: 'Drop', 8: 'TP',
                      10: 'None'}
_ALARM_GUARD_TIMES = {'None': 9, 'Charge': 0, 'TP': 8,
                      'Dry End': 1, 'FC Start': 2,
                      'FC End': 3, 'SC Start': 4,
                      'SC End': 5, 'Drop': 6}


def _alarm_int(v):
    f = _finite_float(v)
    if f is None or isinstance(v, bool):
        return None
    return int(f)


def _alarm_guard_index(a, i):
    """One guard array entry as (kind, index)
    (HUNT-820): kind 'none' for a missing entry or
    the -1 no-guard mark, 'valid' for an integral
    row index, 'junk' for anything else written in
    the slot (a bool, a fraction, a string, a
    negative other than -1, a container). A junk
    guard index must never silently wire to a row
    or read as no guard; the row loads with the
    never-arming sentinel instead. Other alarm
    fields keep the documented tolerant coercion
    (numeric strings and fractions truncate, the
    _alarm_int read); the guard index is the one
    field where a coercion invents wiring."""
    if i >= len(a):
        return 'none', -1
    v = a[i]
    if isinstance(v, bool):
        return 'junk', -1
    if type(v).__name__ in ('int', 'long'):
        idx = int(v)
    elif isinstance(v, float) and v == v \
            and v not in (float('inf'),
                          float('-inf')) \
            and v == int(v):
        idx = int(v)
    else:
        return 'junk', -1
    if idx == -1:
        return 'none', -1
    if idx < 0:
        return 'junk', -1
    return 'valid', idx


def profile_alarms(p, stats=None):
    """Artisan profile alarm arrays as Roastery
    definitions (HUNT-800): (defs_or_None, note,
    set_label). No alarmflag array reads as no
    stored alarms; an empty one is a stored empty
    table. Over the 100 row cap, or a converted
    table over the aggregate caps, stores nothing
    and the note names it, never a truncation.
    HUNT-987: stats, when given, collects the loaded
    row indexes, so a file door's loss notes count
    only rows that loaded, never a skipped row's
    beep, comment or long string."""
    flags = p.get('alarmflag')
    label = _text(p.get('alarmsetlabel')).strip()[:200]
    if stats is not None:
        stats['loaded'] = []
    if not isinstance(flags, list):
        return None, '', label
    if len(flags) > core.ALARM_MAX:
        return None, ('The profile carries %d alarms, '
                      'over the %d limit; none were '
                      'stored with this batch.'
                      % (len(flags), core.ALARM_MAX)), label
    # HUNT-812: an unknown mode reads as F.
    mode = p.get('mode') if p.get('mode') in ('C', 'F') \
        else 'F'
    def arr(key):
        v = p.get(key)
        return v if isinstance(v, list) else []
    guards = arr('alarmguard')
    negguards = arr('alarmnegguard')
    times = arr('alarmtime')
    offsets = arr('alarmoffset')
    conds = arr('alarmcond')
    sources = arr('alarmsource')
    temps = arr('alarmtemperature')
    actions = arr('alarmaction')
    strings = arr('alarmstrings')
    def at(a, i, dflt):
        return a[i] if i < len(a) else dflt
    rows = []
    skipped = {}
    rel_time_lossy = []
    def skip(reason):
        skipped[reason] = skipped.get(reason, 0) + 1
    for i in range(len(flags)):
        flag = _alarm_int(flags[i])
        when = _alarm_int(at(times, i, -1))
        offset = _alarm_int(at(offsets, i, 0))
        cond = _alarm_int(at(conds, i, 1))
        source = _alarm_int(at(sources, i, 1))
        action = _alarm_int(at(actions, i, 0))
        temp = _finite_float(at(temps, i, 500.0)) \
            if i < len(temps) else None
        pos_kind, pos_idx = _alarm_guard_index(guards, i)
        neg_kind, neg_idx = _alarm_guard_index(
            negguards, i)
        # HUNT-820: a row whose source, time, cond
        # or action entry is missing (a truncated
        # parallel array) skips by name. The old
        # defaults invented a condition: a bare
        # alarmflag list converted to enabled
        # BT >= 500 Message alarms nobody wrote.
        # Guard, negguard, offset and string
        # entries keep their defaults (no guard,
        # no offset, no text), which invent no
        # firing condition. A Time row needs no
        # temperature entry (HUNT-819): Artisan
        # ignores alarmtemperature for a None
        # source, so a missing or junk temperature
        # there is ignored, not a skip.
        if i >= len(times) or i >= len(conds) \
                or i >= len(sources) \
                or i >= len(actions) \
                or (source != -3 and i >= len(temps)):
            skip('missing alarm fields')
            rows.append(None)
            continue
        if flag is None or when is None \
                or offset is None or cond is None \
                or source is None or action is None \
                or (source != -3 and temp is None) \
                or abs(offset) > 86400:
            skip('unreadable fields')
            rows.append(None)
            continue
        # HUNT-816: a negative guard converts to
        # the guard pair plus guardAlarmNeg. A row
        # carrying both guards has no Roastery
        # shape (one polarity per alarm) and skips
        # by name. HUNT-820: a junk guard entry
        # counts as carried for this rule; one
        # readable guard plus one junk guard is
        # still two guards as written.
        if pos_kind != 'none' and neg_kind != 'none':
            skip('both an If Alarm and an If Not '
                 'Alarm guard')
            rows.append(None)
            continue
        if when == 7:
            skip('a COOL guard')
            rows.append(None)
            continue
        if when not in _ALARM_TIME_GUARDS:
            skip('an unknown guard event')
            rows.append(None)
            continue
        # HUNT-818: alarmtime 10 (If Alarm) fires
        # in Artisan only with an If Alarm guard
        # (canvas.py requires alarmguard != -1
        # beside alarmtime == 10); with no positive
        # guard, or only a negative one, the row
        # never fires there. It must not import as
        # an ordinary unguarded or negative-only
        # firing alarm, so it skips by name. A junk
        # positive guard keeps the row as the
        # never-arming sentinel below.
        if when == 10 and pos_kind == 'none':
            skip('an If Alarm time with no If '
                 'Alarm guard')
            rows.append(None)
            continue
        # HUNT-828: alarmcond 2 and 3 are equal
        # and not equal; anything past 3 is an
        # unknown condition and skips by name.
        if cond not in (0, 1, 2, 3):
            skip('an unknown condition')
            rows.append(None)
            continue
        _conds = {0: '<=', 1: '>=', 2: '==', 3: '!='}
        if source == -3:
            # Cond 0, 2 and 3 honor with the
            # threshold in alarmtemperature (the
            # export shape above); a missing or
            # junk temperature there reads as the
            # plain timer, value at the offset.
            src = 'Time'
            if when == 10:
                # HUNT-849: alarmtime 10 with a
                # Time source is offset only in
                # Artisan; cond and temperature
                # are ignored there. The old
                # import made a relative Time
                # value 0, whose delta >= 0 fired
                # at the guard tick instead of
                # guard plus offset. Encode the
                # offset as the delta threshold:
                # both triggers land at guard
                # plus offset. A cond or a
                # temperature Artisan ignores is
                # named in the note.
                cnd = '>='
                value = float(offset) \
                    if offset > 0 else 0.0
                if cond != 1 or (temp is not None
                                 and float(temp) != 0.0
                                 and float(temp)
                                 != value):
                    rel_time_lossy.append(i)
            elif cond == 1:
                cnd, value = '>=', 0.0
            else:
                cnd = _conds[cond]
                if temp is None:
                    value = float(offset)
                    offset = 0
                else:
                    value = float(temp)
        elif source in (-1, 1):
            src = 'RoR' if source == -1 else 'BT'
            cnd = _conds[cond]
            if mode == 'C':
                # HUNT-827: a relative BT value is
                # a temperature difference, so it
                # scales without the 32 degree
                # offset an absolute temp carries.
                value = temp * 9.0 / 5.0 + (
                    32.0 if src == 'BT'
                    and when != 10 else 0.0)
            else:
                value = temp
        else:
            skip('an ET or extra device source')
            rows.append(None)
            continue
        if action == 0:
            act = 'Message'
        elif action == -1:
            act = 'Banner'
        else:
            skip('a program, button, slider or event '
                 'action')
            rows.append(None)
            continue
        # HUNT-823: name and message both read the
        # one Artisan string, cut at the # comment
        # mark Artisan itself applies; the round
        # trip loss is documented at the head.
        text = _text(at(strings, i, '')).split('#')[0].strip()
        guard_kind = pos_kind if pos_kind != 'none' \
            else neg_kind
        guard_idx = pos_idx if pos_kind != 'none' \
            else neg_idx
        rows.append({
            'name': text[:200] or 'Alarm %d' % (i + 1),
            'enabled': flag != 0,
            'guard': _ALARM_TIME_GUARDS[when],
            'offsetSec': offset, 'source': src,
            'cond': cnd, 'value': float(value),
            'message': text[:500], 'action': act,
            '_guardIdx': guard_idx
            if guard_kind == 'valid' else None,
            '_guardJunk': guard_kind == 'junk',
            '_guardNeg': neg_kind != 'none',
            # HUNT-827: alarmtime 10 is the
            # relative mode; the HUNT-818 skip
            # above already refused it without a
            # positive guard.
            '_guardRel': when == 10})
    # HUNT-821: guard cycles among the converted
    # rows, self guards included (HUNT-817). Every
    # cycle member loads with the never-arming
    # sentinel and the note names the cycle; the
    # old resolve wired one member to the next and
    # sentinel-ed the last, so status claimed a
    # present guard was missing, the cycle reason
    # never appeared, and export plus reimport
    # made both members armable. A dependent of a
    # cycle member still keys to that member,
    # which never triggers, so it never arms.
    def _edge(i, positive_only=False):
        row = rows[i]
        if row is None:
            return None
        if positive_only and row['_guardNeg']:
            return None
        gi = row['_guardIdx']
        if gi is None or gi >= len(rows) \
                or rows[gi] is None:
            return None
        return gi
    # HUNT-830: only a ring of positive edges is a
    # deadlock. A negative edge breaks the ring
    # (the If Not dependent can go first), so a
    # ring through one loads working instead of
    # sentinel-ing every member; resolve below
    # keys the positive side of such a ring back
    # to the negative alarm's base identity, the
    # one finite spelling of the circular pair,
    # and the note names the ring.
    cycle_members = set()
    neg_ring_members = set()
    self_guards = set()
    for i in range(len(rows)):
        if _edge(i) == i:
            self_guards.add(i)
        for positive_only, members in (
                (True, cycle_members),
                (False, neg_ring_members)):
            path = []
            seen_at = {}
            j = i
            while j is not None and j not in seen_at:
                seen_at[j] = len(path)
                path.append(j)
                j = _edge(j, positive_only)
            if j is not None:
                for k in path[seen_at[j]:]:
                    members.add(k)
    neg_ring_members -= cycle_members
    neg_ring_members -= self_guards
    # If Alarm pairs resolve against the converted
    # target row's identity key, recursively so a
    # guarded target keys with its own guard aboard.
    # A guard naming a skipped, missing, junk,
    # self or cyclic row keeps the dependent with
    # the junk sentinel: it loads as never-arming
    # and named, the HUNT-787 unresolved rule,
    # instead of dropping the row or firing
    # unguarded. HUNT-817: the seen set seeds with
    # the row itself, so a self guard can never
    # recurse into its own half-popped row (the
    # KeyError that crashed the whole import).
    done = {}
    junk_guard_names = []
    def resolve(i, seen):
        if i in done:
            return done[i]
        row = rows[i]
        if row is None:
            done[i] = None
            return None
        gi = row.pop('_guardIdx')
        junk = row.pop('_guardJunk')
        neg = row.pop('_guardNeg')
        rel = row.pop('_guardRel')
        if junk or gi is not None:
            target = None
            if not junk and i not in cycle_members \
                    and gi < len(rows):
                if gi not in seen:
                    target = resolve(gi, seen + [i])
                elif gi != i:
                    # HUNT-830: closing a ring
                    # through a negative edge keys
                    # to the seen row's base
                    # identity (no guard pair),
                    # which the evaluator matches
                    # for an If Not target.
                    target = dict(
                        (k, v) for k, v
                        in rows[gi].items()
                        if not k.startswith('_guard')
                        and k not in (
                            'guardAlarmKey',
                            'guardAlarmName',
                            'guardAlarmNeg',
                            'guardAlarmRel'))
            if target is not None:
                # HUNT-802: the digest reference, so
                # a converted chain stays bounded.
                row['guardAlarmKey'] = \
                    core._alarm_guard_ref(target)
                row['guardAlarmName'] = target['name'][:200]
            else:
                row['guardAlarmKey'] = \
                    core.ALARM_GUARD_JUNK_KEY
                if junk:
                    junk_guard_names.append(row['name'])
                    row['guardAlarmName'] = \
                        'unreadable guard'
                else:
                    ttext = _text(at(strings, gi, '')) \
                        .split('#')[0].strip() \
                        if 0 <= gi < len(strings) else ''
                    row['guardAlarmName'] = (
                        ttext[:200]
                        or 'Alarm %d' % (gi + 1))
            # HUNT-816: polarity rides beside the
            # pair, sentinel included, so an
            # unresolved negative guard loads as
            # never-arming and named, never as a
            # positive guard or unguarded.
            if neg:
                row['guardAlarmNeg'] = True
            # HUNT-827: relative rides the same
            # way, sentinel included.
            if rel:
                row['guardAlarmRel'] = True
        done[i] = row
        return row
    defs = []
    loaded = []
    for i in range(len(rows)):
        row = resolve(i, [i])
        if row is not None:
            defs.append(row)
            loaded.append(i)
    if stats is not None:
        stats['loaded'] = loaded
    notes = []
    if skipped:
        parts = ['%d with %s' % (n, reason)
                 for reason, n in sorted(skipped.items())]
        notes.append(
            '%d profile alarm%s not stored: %s.'
            % (sum(skipped.values()),
               '' if sum(skipped.values()) == 1
               else 's', ', '.join(parts)))
    ring = sorted(cycle_members - self_guards)
    if ring:
        notes.append(
            '%d profile alarms guard each other in '
            'a cycle and load never-arming: %s.'
            % (len(ring), ', '.join(
                rows[k]['name'] for k in ring)))
    neg_ring = sorted(neg_ring_members)
    if neg_ring:
        notes.append(
            '%d profile alarms guard each other in '
            'a ring through an If Not Alarm guard '
            'and load with that guard breaking the '
            'cycle: %s.'
            % (len(neg_ring), ', '.join(
                rows[k]['name'] for k in neg_ring)))
    if self_guards:
        notes.append(
            '%d profile alarm%s %s and load%s '
            'never-arming: %s.'
            % (len(self_guards),
               '' if len(self_guards) == 1 else 's',
               'guards itself'
               if len(self_guards) == 1
               else 'guard themselves',
               's' if len(self_guards) == 1 else '',
               ', '.join(rows[k]['name']
                         for k in sorted(self_guards))))
    if junk_guard_names:
        notes.append(
            '%d profile alarm%s ha%s an unreadable '
            'guard index and load%s never-arming: %s.'
            % (len(junk_guard_names),
               '' if len(junk_guard_names) == 1
               else 's',
               's' if len(junk_guard_names) == 1
               else 've',
               's' if len(junk_guard_names) == 1
               else '',
               ', '.join(junk_guard_names)))
    if rel_time_lossy:
        notes.append(
            '%d relative Time profile alarm%s '
            'carried a condition or temperature '
            'Artisan ignores; imported as offset '
            'only: %s.'
            % (len(rel_time_lossy),
               '' if len(rel_time_lossy) == 1
               else 's',
               ', '.join(
                   _text(at(strings, k, ''))
                   .split('#')[0].strip()
                   or 'Alarm %d' % (k + 1)
                   for k in rel_time_lossy)))
    note = ' '.join(notes)
    refusal = core._alarm_table_backup_refusal(defs)
    if refusal:
        # HUNT-822: a whole-table refusal keeps
        # the skipped-row and cycle reasons beside
        # it; the refusal alone dropped why the
        # other rows never converted.
        whole = ('Profile alarms were not stored '
                 'with this batch: %s.' % refusal)
        if note:
            whole += ' ' + note
        return None, whole, label
    return defs, note, label


def alarms_to_profile(defs, mode):
    """Roastery definitions as Artisan alarm arrays
    (HUNT-800), the profile_alarms inverse for the
    representable shapes. An If Alarm guard names
    its target row index; an unresolved guard
    exports as a positive self guard (HUNT-821),
    never as no guard, so a never-arming alarm
    cannot become a firing one on the trip."""
    import math
    keys = [core._alarm_key(d) for d in defs]
    # HUNT-802: a guard names its row in digest or
    # legacy full form. HUNT-847/850: exact full
    # identity wins, through one match index.
    refs = [core._alarm_key_ref(k) for k in keys]
    _index = core._alarm_match_index(defs, keys, refs)
    out = {'alarmflag': [], 'alarmguard': [],
           'alarmnegguard': [], 'alarmtime': [],
           'alarmoffset': [], 'alarmcond': [],
           'alarmsource': [], 'alarmtemperature': [],
           'alarmaction': [], 'alarmbeep': [],
           'alarmstrings': []}
    for idx, d in enumerate(defs):
        out['alarmflag'].append(
            1 if core._alarm_enabled(d) else 0)
        guard_key = core._alarm_guard_alarm(d)[0]
        # HUNT-830: the base form an imported
        # negative ring carries names its row too.
        _match = core._alarm_guard_match_indices(
            guard_key, defs, keys, refs, _index)
        guard_idx = _match[0] if _match else -1
        # HUNT-816: a negative guard exports in
        # alarmnegguard, a positive in alarmguard.
        # HUNT-821: an unresolved guard of either
        # polarity exports as a positive self
        # guard; a negative self guard would not
        # block in Artisan, and no guard would
        # fire, so self is the only never-arming
        # shape both apps read.
        if guard_key and guard_idx < 0:
            out['alarmguard'].append(idx)
            out['alarmnegguard'].append(-1)
        elif guard_key and core._alarm_guard_rel(d) \
                and core._alarm_guard_neg(d):
            # HUNT-871 (round 104): Artisan has no
            # negative relative shape. The row used
            # to export its negative guard with the
            # relative delta as an absolute threshold
            # (a Celsius delta even converted as an
            # absolute temp), a different firing
            # alarm in Artisan, and the note said
            # nothing. It exports never-arming, the
            # HUNT-821 unresolved shape, and
            # alarms_to_profile_note names it.
            out['alarmguard'].append(idx)
            out['alarmnegguard'].append(-1)
        elif core._alarm_guard_neg(d):
            out['alarmguard'].append(-1)
            out['alarmnegguard'].append(guard_idx)
        else:
            out['alarmguard'].append(guard_idx)
            out['alarmnegguard'].append(-1)
        guard = core._text(d.get('guard')) or 'None'
        # HUNT-827: a resolved positive relative
        # guard exports alarmtime 10, the Artisan
        # relative shape. A negative relative or
        # unresolved guard keeps the event guard
        # time; the deviation is documented at
        # the head.
        _rel_export = bool(
            guard_key and guard_idx >= 0
            and core._alarm_guard_rel(d)
            and not core._alarm_guard_neg(d))
        out['alarmtime'].append(
            10 if _rel_export else
            _ALARM_GUARD_TIMES.get(guard, 9))
        offset = core._alarm_offset(d) or 0
        source = core._text(d.get('source')) or 'BT'
        value = float(d.get('value') or 0.0)
        _cond_out = {'<=': 0, '>=': 1,
                     '==': 2, '!=': 3}.get(
                         d.get('cond'), 1)
        if source == 'Time':
            out['alarmsource'].append(-3)
            if _rel_export:
                # HUNT-849: Artisan reads a
                # relative Time row as offset
                # only, so the offset carries the
                # native first fire delay: the
                # earlier of a positive offset and
                # the delta condition's first hit
                # (delta starts at 0 and grows).
                # A native Time >= 120 at offset
                # 0 exported offset 0 and fired
                # at the guard in Artisan and on
                # reimport; a <=, == or != delta
                # was ignored there outright. The
                # cond and value still ride the
                # arrays for the Roastery
                # reimport read, and
                # alarms_to_profile_note names
                # the lossy cond shapes.
                _cnd = d.get('cond')
                if _cnd == '<=':
                    _delay = 0.0 if value >= 0 \
                        else None
                elif _cnd == '==':
                    _delay = max(0.0, value - 0.5) \
                        if value >= -0.5 else None
                elif _cnd == '!=':
                    _delay = 0.0 if abs(value) > 0.5 \
                        else value + 0.5
                else:
                    _delay = max(0.0, value)
                _cands = []
                if offset > 0:
                    _cands.append(float(offset))
                if _delay is not None:
                    _cands.append(_delay)
                offset = int(math.ceil(min(_cands))) \
                    if _cands else 0
                out['alarmcond'].append(_cond_out)
                out['alarmtemperature'].append(value)
            elif d.get('cond') in ('<=', '==', '!='):
                # HUNT-819: the <= threshold rides
                # alarmcond 0 plus alarmtemperature,
                # the shape import honors; a plain
                # timer export flipped the meaning.
                # HUNT-828: == and != ride the same
                # shape as alarmcond 2 and 3.
                out['alarmcond'].append(_cond_out)
                out['alarmtemperature'].append(value)
            else:
                out['alarmcond'].append(1)
                out['alarmtemperature'].append(0.0)
                if guard in ('None', 'Charge') \
                        and not _rel_export:
                    # HUNT-819: the fire time is the
                    # later of the offset gate and
                    # the threshold; folding only a
                    # zero offset exported a 60 s
                    # gate with a 420 s threshold as
                    # a 60 s timer.
                    offset = max(
                        offset,
                        int(math.ceil(value)))
        elif source == 'RoR':
            out['alarmsource'].append(-1)
            out['alarmcond'].append(_cond_out)
            out['alarmtemperature'].append(
                value * 5.0 / 9.0 if mode == 'C'
                else value)
        else:
            out['alarmsource'].append(1)
            out['alarmcond'].append(_cond_out)
            # HUNT-827: a relative BT value is a
            # difference; it scales to C without
            # the 32 degree offset. HUNT-871: every
            # relative row scales as a delta, not
            # only the exported relative shape; a
            # negative or unresolved relative delta
            # converted as an absolute temp.
            out['alarmtemperature'].append(
                (value if core._alarm_guard_rel(d)
                 else value - 32.0) * 5.0 / 9.0
                if mode == 'C' else value)
        out['alarmoffset'].append(int(offset))
        out['alarmaction'].append(
            0 if d.get('action') == 'Message' else -1)
        out['alarmbeep'].append(0)
        # HUNT-823: the one Artisan string carries
        # the message, or the name when empty; a
        # distinct name is lost on the trip,
        # documented at the head.
        out['alarmstrings'].append(
            core._text(d.get('message'))
            or core._text(d.get('name')))
    return out


def alarms_to_profile_note(defs):
    """The lossy relative export shapes by name,
    or ''. HUNT-849: Artisan ignores the cond and
    temperature of a Time source row, so a
    relative Time <=, == or != delta exports as
    its first fire delay in the offset and the
    cond itself does not survive in Artisan.
    HUNT-871: a negative relative row has no
    Artisan shape at all and exports never-arming
    (a positive self guard), and an unresolved
    relative row the same; the export toast names
    every one instead of letting the trip pass
    silently."""
    names = []
    dead = []
    # HUNT-884 (round 105): a native Time >= alarm
    # behind an event guard exports offset only;
    # the elapsed threshold past the offset gate
    # does not survive in Artisan or on reimport
    # (it fires at guard plus offset instead of
    # the later of that and the threshold). The
    # export toast names it, the HUNT-849/871
    # shape, instead of dropping it silently.
    timed = []
    keys = [core._alarm_key(d) for d in defs]
    refs = [core._alarm_key_ref(k) for k in keys]
    _index = core._alarm_match_index(defs, keys, refs)
    for d in defs:
        if not core._alarm_guard_rel(d):
            if core._text(d.get('source')) == 'Time' \
                    and d.get('cond') in (None, '>=') \
                    and (core._text(d.get('guard'))
                         or 'None') not in (
                             'None', 'Charge') \
                    and core._finite(d.get('value')) \
                    and float(d.get('value')) > max(
                        core._alarm_offset(d) or 0, 0):
                timed.append(
                    core._text(d.get('name'))
                    or 'Alarm')
            continue
        guard_key = core._alarm_guard_alarm(d)[0]
        resolved = bool(guard_key) and bool(
            core._alarm_guard_match_indices(
                guard_key, defs, keys, refs, _index))
        if core._alarm_guard_neg(d) or not resolved:
            dead.append(core._text(d.get('name'))
                        or 'Alarm')
        elif core._text(d.get('source')) == 'Time' \
                and d.get('cond') in ('<=', '==', '!='):
            names.append(core._text(d.get('name'))
                         or 'Alarm')
        # HUNT-918 (round 107): a relative Time
        # >= alarm is NOT a loss. Relative mode
        # fires at whichever comes first, offset
        # trigger or delta threshold (the Artisan
        # disjunction), and the export offset
        # carries exactly that earlier delay, so
        # naming it timed claimed a loss that does
        # not happen. The non-relative event guard
        # case above stays: that threshold really
        # drops.
    parts = []
    if names:
        parts.append(
            'Relative Time alarm%s %s exported '
            'as offset only; Artisan ignores '
            'their condition.'
            % ('s' if len(names) > 1 else '',
               ', '.join(names)))
    if dead:
        parts.append(
            'Relative alarm%s %s exported '
            'never-arming; Artisan has no shape '
            'for them.'
            % ('s' if len(dead) > 1 else '',
               ', '.join(dead)))
    if timed:
        parts.append(
            'Time alarm%s %s exported at guard '
            'plus offset only; the elapsed '
            'threshold does not survive in '
            'Artisan.'
            % ('s' if len(timed) > 1 else '',
               ', '.join(timed)))
    return ' '.join(parts)


# HUNT-969 (round 111): Artisan alarm file
# import and export. Artisan saves the alarm
# table as a .alrm file (artisanlib alarms.py
# exportalarmsJSON): one JSON object of
# parallel arrays with plural keys
# (alarmflags, alarmguards, alarmnegguards,
# alarmtimes, alarmoffsets, alarmconds,
# alarmsources, alarmtemperatures,
# alarmactions, alarmbeep, alarmstrings),
# and loads alarms back from a .alrm or from
# an .alog profile (importalarmsJSON). The
# arrays are the profile arrays profile_alarms
# and alarms_to_profile already convert
# (HUNT-800), so this door is the file shape
# around that one conversion: plural keys and
# JSON out, strict validation in, and the
# load replaces the live table through
# core.apply_stored_alarms, the ghost and
# batch load door. Deviations, named in the
# Settings copy and the notes below: a .alrm
# carries no unit, so values export and
# import as degrees F, the unit Roastery
# stores; Artisan reads the file in its
# current unit, so it must be in F to read
# the export as written, and a .alrm written
# by Artisan in C imports its numbers as F
# (an .alog load converts from the profile
# mode instead). alarmbeep has no Roastery
# equivalent: export writes 0, import names
# any beep it drops. Name and message share
# the one alarm string (HUNT-823), so a
# distinct name does not survive export and
# the export note names it. Rows Roastery
# cannot represent (ET or extra source,
# program, button, slider or event action,
# COOL guard, both guard polarities, an If
# Alarm time with no If Alarm guard) skip by
# count and reason in the import note, the
# profile_alarms rule; guards, negative
# guards and relative If Alarm convert
# whole, never silently dropped. Junk in
# the file shape itself (not JSON, not an
# object, an unknown or missing array,
# unequal array lengths, a non-integer in an
# integer array, a non-finite temperature,
# a non-string alarm string) refuses the
# whole file by name and writes nothing:
# Artisan tolerates some of that, but a file
# door that guesses at wiring is how a guard
# silently re-points.
_ALRM_KEYS = (('alarmflags', 'alarmflag'),
              ('alarmguards', 'alarmguard'),
              ('alarmnegguards', 'alarmnegguard'),
              ('alarmtimes', 'alarmtime'),
              ('alarmoffsets', 'alarmoffset'),
              ('alarmconds', 'alarmcond'),
              ('alarmsources', 'alarmsource'),
              ('alarmtemperatures',
               'alarmtemperature'),
              ('alarmactions', 'alarmaction'),
              ('alarmbeep', 'alarmbeep'),
              ('alarmstrings', 'alarmstrings'))
# Artisan importalarmsJSON defaults only
# these two when absent (older files); every
# other array is required.
_ALRM_OPTIONAL = ('alarmnegguards', 'alarmbeep')
_ALRM_INT_KEYS = ('alarmflags', 'alarmguards',
                  'alarmnegguards', 'alarmtimes',
                  'alarmoffsets', 'alarmconds',
                  'alarmsources', 'alarmactions',
                  'alarmbeep')
ALRM_TEXT_MAX = 1048576
ALOG_ALARM_TEXT_MAX = 5242880


def _alrm_depth_refusal(text):
    """The bracket depth of raw JSON text
    outside strings, or None past the cap
    (HUNT-969): a real .alrm nests 2 deep, so
    anything past 20 refuses by name before
    the JSON decoder recurses on it, the
    parse_alog depth rule."""
    depth = 0
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in ('{', '['):
            depth += 1
            if depth > 20:
                return True
        elif ch in ('}', ']'):
            depth -= 1
    return False


def _alrm_trailing_garbage(text):
    """True when non-whitespace follows the
    closing brace of the top-level JSON object
    (HUNT-988): the decoder read the object and
    ignored a tail, so a file with a second
    object or plain garbage after the first
    loaded as if whole. A text whose first
    non-space is not a brace, or that never
    closes, reads False here; the decoder
    refusal names those."""
    depth = 0
    in_str = False
    esc = False
    started = False
    for i in range(len(text)):
        ch = text[i]
        if not started:
            if ch in ' \t\r\n':
                continue
            if ch != '{':
                return False
            started = True
            depth = 1
            continue
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in ('{', '['):
            depth += 1
        elif ch in ('}', ']'):
            depth -= 1
            if depth == 0:
                return bool(text[i + 1:].strip())
    return False


def _alrm_surrogate_escape(text):
    """True when the raw JSON text carries an
    unpaired surrogate escape or character
    (HUNT-990): the decoder refused it as
    not JSON, which named neither the
    character nor the string holding it."""
    if core._has_unpaired_surrogate(text):
        return True
    i = 0
    while True:
        i = text.find('\\u', i)
        if i < 0 or i + 6 > len(text):
            return False
        try:
            code = int(text[i + 2:i + 6], 16)
        except Exception:
            i += 2
            continue
        if 0xD800 <= code <= 0xDBFF:
            nxt = text[i + 6:i + 12]
            if len(nxt) == 6 \
                    and nxt[:2] == '\\u':
                try:
                    low = int(nxt[2:], 16)
                except Exception:
                    low = 0
                if 0xDC00 <= low <= 0xDFFF:
                    i += 12
                    continue
            return True
        if 0xDC00 <= code <= 0xDFFF:
            return True
        i += 6


def _alrm_duplicate_keys(text):
    """Top level JSON object keys that repeat
    in the raw .alrm text (HUNT-1009), or [].
    The decoder keeps the last value silently,
    so a file carrying alarmflags twice
    loaded the second array with no word
    about the first. The scan reads raw
    strings with their escapes (a key spelled
    with a unicode escape still counts as
    itself) and only depth one keys followed
    by a colon, so alarm strings holding
    braces or quotes name nothing."""
    seen = []
    dups = []
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            j = i + 1
            buf = []
            while j < n:
                c = text[j]
                if c == '\\' and j + 1 < n:
                    esc = text[j + 1]
                    if esc == 'u' and j + 5 < n:
                        try:
                            buf.append(unichr(int(
                                text[j + 2:j + 6],
                                16)))
                        except Exception:
                            buf.append('u')
                        j += 6
                        continue
                    buf.append(esc)
                    j += 2
                    continue
                if c == '"':
                    break
                buf.append(c)
                j += 1
            if depth == 1:
                k = j + 1
                while k < n and text[k] in ' \t\r\n':
                    k += 1
                if k < n and text[k] == ':':
                    key = ''.join(buf)
                    if key in seen \
                            and key not in dups:
                        dups.append(key)
                    seen.append(key)
            i = j + 1
            continue
        if ch in ('{', '['):
            depth += 1
        elif ch in ('}', ']'):
            depth -= 1
        i += 1
    return dups


def parse_alrm(text):
    """An Artisan .alrm file as a profile
    shaped dict (singular alarm keys, mode
    F), or ValueError naming the refusal
    (HUNT-969). Strict whole: see the head
    comment. The returned dict feeds
    profile_alarms unchanged."""
    if text is not None and \
            len(text) > ALRM_TEXT_MAX:
        raise ValueError(
            'Not loaded: the .alrm file is %d '
            'chars, over the %d char limit. '
            'Nothing changed.'
            % (len(text), ALRM_TEXT_MAX))
    # HUNT-990: a UTF-8 byte order mark strips
    # before the parse and the load note names
    # it (alarms_from_alrm_text); the decoder
    # refused the whole file as not JSON.
    if text is not None and _text(text).startswith(
            u'\ufeff'):
        text = text[1:]
    if text is None or not _text(text).strip():
        raise ValueError(
            'Not an Artisan .alrm file: the file '
            'is empty. Nothing changed.')
    if _alrm_surrogate_escape(text):
        raise ValueError(
            'Not an Artisan .alrm file: an '
            'alarm string contains an unpaired '
            'surrogate character, which cannot '
            'be stored. Nothing changed.')
    if _alrm_trailing_garbage(text):
        raise ValueError(
            'Not an Artisan .alrm file: content '
            'follows the closing brace of the '
            'JSON object. Nothing changed.')
    if _alrm_depth_refusal(text):
        raise ValueError(
            'Not an Artisan .alrm file: the '
            'content is nested too deep to be '
            'an alarm file. Nothing changed.')
    # HUNT-1009: duplicate keys refuse by
    # name; the decoder would keep the last
    # array and drop the first silently.
    _dups = _alrm_duplicate_keys(text)
    if _dups:
        raise ValueError(
            'Not an Artisan .alrm file: '
            'duplicate key%s %s. Nothing '
            'changed.'
            % ('s' if len(_dups) > 1 else '',
               ', '.join(_dups[:5])))
    try:
        data = system.util.jsonDecode(text)
    except:
        # Bare except: a Java JSONException
        # escapes except Exception in Jython,
        # the HUNT-188 rule.
        raise ValueError(
            'Not an Artisan .alrm file: the '
            'content is not JSON. Nothing '
            'changed.')
    if not isinstance(data, dict):
        raise ValueError(
            'Not an Artisan .alrm file: the '
            'content is not a JSON object of '
            'alarm arrays. Nothing changed.')
    known = [k for k, _s in _ALRM_KEYS]
    unknown = sorted(k for k in data
                     if k not in known)
    if unknown:
        raise ValueError(
            'Not an Artisan .alrm file: unknown '
            'key%s %s. Nothing changed.'
            % ('s' if len(unknown) > 1 else '',
               ', '.join(unknown[:5])))
    missing = [k for k in known
               if k not in data
               and k not in _ALRM_OPTIONAL]
    if missing:
        raise ValueError(
            'Not an Artisan .alrm file: missing '
            'alarm array%s %s. Nothing changed.'
            % ('s' if len(missing) > 1 else '',
               ', '.join(missing)))
    for key in known:
        if key in data and not isinstance(
                data[key], list):
            raise ValueError(
                'Not an Artisan .alrm file: %s '
                'is not an array. Nothing '
                'changed.' % key)
    count = len(data['alarmflags'])
    for key in known:
        if key in data and len(data[key]) != count:
            raise ValueError(
                'Not an Artisan .alrm file: %s '
                'holds %d entr%s for %d alarm%s; '
                'the arrays must line up. '
                'Nothing changed.'
                % (key, len(data[key]),
                   'y' if len(data[key]) == 1
                   else 'ies', count,
                   '' if count == 1 else 's'))
    for key in _ALRM_INT_KEYS:
        for i, v in enumerate(data.get(key)
                               or []):
            if isinstance(v, bool) or not \
                    type(v).__name__ in ('int', 'long'):
                raise ValueError(
                    'Not an Artisan .alrm file: '
                    '%s entry %d is not a whole '
                    'number. Nothing changed.'
                    % (key, i + 1))
    for i, v in enumerate(
            data['alarmtemperatures']):
        if isinstance(v, bool) or not \
                type(v).__name__ in ('int', 'long', 'float') \
                or _finite_float(v) is None:
            raise ValueError(
                'Not an Artisan .alrm file: '
                'alarmtemperatures entry %d is '
                'not a finite number. Nothing '
                'changed.' % (i + 1))
    for i, v in enumerate(data['alarmstrings']):
        if type(v).__name__ not in ('str', 'unicode'):
            raise ValueError(
                'Not an Artisan .alrm file: '
                'alarmstrings entry %d is not '
                'text. Nothing changed.'
                % (i + 1))
    out = {'mode': 'F'}
    for plural, singular in _ALRM_KEYS:
        if plural in data:
            out[singular] = data[plural]
    return out


def _alarm_file_note(note):
    """A profile_alarms note reworded for the
    alarm file load door (HUNT-969): the
    conversion notes say profile and stored,
    this door loads a file into the live
    table, and the note must say so."""
    if not note:
        return ''
    return note.replace(
        'Profile alarms were not stored with '
        'this batch',
        'Alarms were not loaded').replace(
        'none were stored with this batch',
        'none were loaded').replace(
        'The profile carries',
        'The file carries').replace(
        'profile alarm', 'alarm').replace(
        'not stored', 'not loaded')


def _alarm_beep_note(beeps, loaded=None):
    """The dropped alarmbeep count by name, or
    '' (HUNT-969): beep has no Roastery
    equivalent, so a file that carries it
    loads with the loss named, never silent.
    HUNT-987: loaded, when given, limits the
    count to rows that loaded; a skipped
    row's beep was never dropped from a
    loaded alarm."""
    n = 0
    for i, v in enumerate(beeps or []):
        if loaded is not None and i not in loaded:
            continue
        iv = _alarm_int(v)
        if iv:
            n += 1
    if not n:
        return ''
    return ('%d alarm%s carried an Artisan '
            'beep, which Roastery has no '
            'equivalent for; the beep was '
            'dropped.' % (n, 's' if n > 1
                          else ''))


def _alarm_file_extra_notes(profile, loaded):
    """The loss notes both alarm file doors
    share (HUNT-987): dropped beeps, alarm
    strings shortened past 500 chars, and #
    comments dropped, counted over the loaded
    rows only. The .alog door used to name
    none of the string losses, so a comment
    or a long message vanished silent there
    while the .alrm door named both."""
    extra = []
    beep = _alarm_beep_note(
        profile.get('alarmbeep'), loaded)
    if beep:
        extra.append(beep)
    strings = profile.get('alarmstrings')
    if not isinstance(strings, list):
        strings = []
    picked = [_text(strings[i])
              for i in (loaded or [])
              if i < len(strings)]
    long_strings = [s for s in picked
                    if len(s.split('#')[0]
                           .strip()) > 500]
    if long_strings:
        extra.append(
            '%d alarm string%s longer than 500 '
            'chars shortened to fit the '
            'message limit.'
            % (len(long_strings),
               's' if len(long_strings) > 1
               else ''))
    # HUNT-1008: the name truncation and the
    # empty string name themselves too. A
    # 300 char string loaded with its name
    # cut to 200 unnamed, and an empty string
    # loaded as a fabricated 'Alarm N' name
    # with an empty message, unnamed.
    _texts = [s.split('#')[0].strip()
              for s in picked]
    _name_cut = [s for s in _texts if len(s) > 200]
    if _name_cut:
        extra.append(
            '%d alarm string%s longer than 200 '
            'chars; the alarm name was '
            'shortened to 200 chars.'
            % (len(_name_cut),
               's' if len(_name_cut) > 1
               else ''))
    _empty = [s for s in _texts if not s]
    if _empty:
        extra.append(
            '%d alarm%s carried an empty alarm '
            'string; loaded with a generated '
            'name and an empty message.'
            % (len(_empty),
               's' if len(_empty) > 1 else ''))
    hashed = [s for s in picked if '#' in s]
    if hashed:
        extra.append(
            '%d alarm string%s carried a # '
            'comment; text after the # was '
            'dropped, the Artisan read.'
            % (len(hashed),
               's' if len(hashed) > 1 else ''))
    return extra


def _alarm_invalid_char_refusal(profile, loaded):
    """A named refusal when a loaded row's
    alarm string carries a character no
    backup can hold (HUNT-990), or None: an
    unpaired surrogate used to refuse as the
    generic backup wording, which named
    neither the character nor the file. A
    skipped row's string refuses nothing;
    that row never loaded."""
    strings = profile.get('alarmstrings')
    if not isinstance(strings, list):
        return None
    picked = [strings[i] for i in (loaded or [])
              if i < len(strings)]
    if core._has_unpaired_surrogate(picked):
        return ('Not loaded: an alarm string '
                'contains an unpaired surrogate '
                'character, which cannot be '
                'stored. Nothing changed.')
    if core._settings_has_nul(picked):
        return ('Not loaded: an alarm string '
                'contains a NUL character, '
                'which cannot be stored. '
                'Nothing changed.')
    return None


def alarms_from_alrm_text(text):
    """(defs, note) for a .alrm file
    (HUNT-969), or ValueError naming the
    whole refusal. Skipped rows and dropped
    beeps ride the note; a table over the
    caps refuses whole through
    profile_alarms."""
    bom = _text(text).startswith(u'\ufeff')
    profile = parse_alrm(text)
    stats = {}
    defs, note, _label = profile_alarms(
        profile, stats)
    note = _alarm_file_note(note)
    if defs is None:
        refusal = _alarm_invalid_char_refusal(
            profile, stats.get('loaded'))
        raise ValueError(
            refusal or note
            or 'The .alrm file alarms '
               'were not loaded. Nothing '
               'changed.')
    extra = _alarm_file_extra_notes(
        profile, stats.get('loaded'))
    if bom:
        # HUNT-990: the stripped byte order
        # mark is named, never silent.
        extra.append(
            'A UTF-8 byte order mark at the '
            'start of the file was stripped.')
    if extra:
        note = (note + ' ' if note else '') \
            + ' '.join(extra)
    return defs, note


def alarms_from_alog_text(text):
    """(defs, note) for the alarm table an
    .alog profile carries (HUNT-969, Artisan
    load alarms from a profile), or
    ValueError naming the refusal. The
    profile mode converts the values, unlike
    a .alrm. No alarm table in the profile
    refuses; an empty one loads empty, the
    Artisan read, and the load note names
    the count."""
    if text is not None and \
            len(text) > ALOG_ALARM_TEXT_MAX:
        raise ValueError(
            'Not loaded: the .alog file is %d '
            'chars, over the %d char limit. '
            'Nothing changed.'
            % (len(text), ALOG_ALARM_TEXT_MAX))
    profile = parse_alog(text)
    if not isinstance(profile.get('alarmflag'),
                      list):
        raise ValueError(
            'The .alog file carries no alarm '
            'table. Nothing changed.')
    stats = {}
    defs, note, _label = profile_alarms(
        profile, stats)
    note = _alarm_file_note(note)
    if defs is None:
        refusal = _alarm_invalid_char_refusal(
            profile, stats.get('loaded'))
        raise ValueError(
            refusal or note
            or 'The .alog file alarms '
               'were not loaded. Nothing '
               'changed.')
    # HUNT-987: the .alog door shares the
    # .alrm door's loss notes, loaded rows
    # only, instead of naming beeps alone.
    extra = _alarm_file_extra_notes(
        profile, stats.get('loaded'))
    if extra:
        note = (note + ' ' if note else '') \
            + ' '.join(extra)
    return defs, note


def build_alrm_text(defs=None):
    """(filename, text, note) for the live
    alarm table as an Artisan .alrm file
    (HUNT-969). A table a backup would
    refuse exports nothing and raises
    ValueError naming why, instead of
    coercing junk rows into a file. The note
    names every lossy shape: the relative
    and Time losses alarms_to_profile_note
    already names, plus the distinct name
    the one alarm string cannot carry and a
    # that truncates on reimport."""
    if defs is None:
        defs = core.alarm_definitions()
    refusal = core._alarm_table_backup_refusal(
        defs)
    if refusal:
        raise ValueError(
            'Alarms not exported: %s. Fix the '
            'alarm table first.' % refusal)
    arrays = alarms_to_profile(defs, 'F')
    parts = []
    for plural, singular in _ALRM_KEYS:
        parts.append(
            '%s:%s' % (
                system.util.jsonEncode(plural),
                system.util.jsonEncode(
                    arrays[singular])))
    text = '{' + ','.join(parts) + '}\n'
    notes = []
    lossy = alarms_to_profile_note(defs)
    if lossy:
        notes.append(lossy)
    named = []
    hashed = []
    for d in defs:
        name = core._text(d.get('name'))
        message = core._text(d.get('message'))
        carried = message or name
        # HUNT-1008: no distinct-name loss when
        # the name is exactly the message cut
        # to the 200 char name limit (the long
        # string load shape): reimport rebuilds
        # that same name from the carried
        # message, so the old note claimed a
        # loss that does not happen.
        if name and message and \
                name.strip() != message.strip() \
                and name.strip() \
                != message.strip()[:200]:
            named.append(name)
        if '#' in carried:
            hashed.append(name or 'Alarm')
    if named:
        notes.append(
            'Alarm%s %s exported with the '
            'message as the one Artisan alarm '
            'string; the distinct name does '
            'not survive in Artisan.'
            % ('s' if len(named) > 1 else '',
               ', '.join(named)))
    if hashed:
        notes.append(
            'Alarm%s %s carried a # in the '
            'alarm string; Artisan reads text '
            'after it as a comment.'
            % ('s' if len(hashed) > 1 else '',
               ', '.join(hashed)))
    return 'roastery-alarms.alrm', text, \
        ' '.join(notes)


def alarm_file_download(self):
    """Settings Alarms Export .alrm button
    (thin, HUNT-969): download the live
    table as an Artisan .alrm file, values
    in degrees F, losses named in the note
    and toast."""
    try:
        filename, text, note = build_alrm_text()
    except:
        import sys as _sys
        msg = str(_sys.exc_info()[1])
        try:
            self.view.custom.alarmFileNote = msg
        except Exception:
            pass
        core.show_toast(self, msg, 'error')
        return
    system.perspective.download(filename, text)
    count = len(core.alarm_definitions())
    msg = ('Exported %s to %s, values in '
           'degrees F.%s'
           % (core._alarm_count_text(count),
              filename,
              (' ' + note) if note else ''))
    try:
        self.view.custom.alarmFileNote = msg
    except Exception:
        pass
    core.show_toast(
        self, msg,
        'warning' if note else 'success')


def alarm_file_upload(self, event):
    """Settings Alarms FileUpload
    onFileReceived handler (thin, HUNT-969):
    load alarms from an Artisan .alrm or
    .alog file, replacing the live table
    through core.apply_stored_alarms. A
    refusal writes nothing and names the
    cause in the note and toast."""
    note = ''
    toast = None
    try:
        f = event.file
        if f is None:
            raise ValueError(
                'No file arrived with the event.')
        name = f.name or ''
        lower = name.lower()
        if lower.endswith('.alrm'):
            kind = 'alrm'
        elif lower.endswith('.alog'):
            kind = 'alog'
        else:
            raise ValueError(
                'Not loaded: %s is not an '
                'Artisan .alrm or .alog file. '
                'Nothing changed.'
                % (name or 'the file'))
        raw = f.getBytes()
        cap = ALRM_TEXT_MAX if kind == 'alrm' \
            else ALOG_ALARM_TEXT_MAX
        if raw is not None and len(raw) > cap:
            raise ValueError(
                'Not loaded: %s is %d bytes, '
                'over the %d byte limit. '
                'Nothing changed.'
                % (name, len(raw), cap))
        # Strict UTF-8: malformed bytes refuse
        # by name instead of decoding to
        # replacement characters inside alarm
        # strings.
        import java.nio
        decoder = java.nio.charset.Charset \
            .forName('UTF-8').newDecoder()
        decoder.onMalformedInput(
            java.nio.charset.CodingErrorAction
            .REPORT)
        decoder.onUnmappableCharacter(
            java.nio.charset.CodingErrorAction
            .REPORT)
        try:
            decoder.decode(
                java.nio.ByteBuffer.wrap(raw))
            # HUNT-986: unicode end to end, the
            # HUNT-165 restore rule. str() of
            # the decoded buffer re-encoded
            # non-ASCII alarm strings as
            # mojibake through the real upload;
            # the strict decoder above still
            # refuses malformed bytes by name
            # before this decode runs.
            text = unicode(
                java.lang.String(raw, 'UTF-8'))
        except:
            raise ValueError(
                'Not loaded: %s is not valid '
                'UTF-8 text. Nothing changed.'
                % name)
        if kind == 'alrm':
            defs, file_note = \
                alarms_from_alrm_text(text)
        else:
            defs, file_note = \
                alarms_from_alog_text(text)
        ok, msg = core.apply_stored_alarms(
            defs, file_note,
            'the alarm file %s' % name)
        if ok:
            loaded = core.alarm_definitions()
            self.view.custom.alarmsDs = \
                core.alarms_table_dataset()
            self.view.custom.alarmCount = \
                len(loaded)
            try:
                self.view.custom.alarmGuardLabel \
                    = core.alarm_guard_status_text(
                        loaded)
            except Exception:
                pass
            if loaded:
                core.alarm_editor_load(self, 0)
            else:
                core._alarm_editor_clear(self)
        note = msg
        toast = (msg, 'success' if ok
                 else 'warning')
    except:
        # Bare except containment, the
        # import_upload rule (HUNT-431): the
        # load writes tags, whose faults are
        # Java throwables except Exception
        # does not catch.
        import sys as _sys
        e = _sys.exc_info()[1]
        LOG.error('Alarm file load failed: %s' % e)
        note = str(e)
        if 'Nothing changed' not in note and \
                'not loaded' not in note.lower():
            # HUNT-990: a refusal that already
            # ends in a period (the no-curve
            # .alog message) took a second
            # one from this wrap.
            _msg = str(e).rstrip()
            note = ('Alarm file load failed: '
                    '%s%s Nothing changed.'
                    % (_msg,
                       '' if _msg.endswith('.')
                       else '.'))
        toast = (note, 'error')
    try:
        self.view.custom.alarmFileNote = note
    except Exception:
        pass
    if toast is not None:
        core.show_toast(self, toast[0], toast[1])
    return note


# ---------------------------------------------------------------- import

def _sanitize_profile(p):
    """A parsed profile made safe to store
    (HUNT-929, round 108), as (clean, note).
    parse_alog accepts the inf and nan names
    repr(float) writes and tuple and set
    literals, because real Artisan files can
    carry them; carried verbatim they broke
    strict JSON in the document, exported as
    the unparseable inf.0 and nan.0, and a set
    exported as its Python repr string. Here
    tuple and set become lists recursively
    (a set in repr order, so the stored shape
    is deterministic), a non-finite float reads
    as missing (None, the junk field rule), and
    a value or key with no JSON shape drops.
    Finite Artisan shapes pass through
    unchanged and lossless; anything cleaned
    is named in the note, never silent."""
    counts = {'nonfinite': 0, 'container': 0,
              'dropped': 0}

    def clean(v):
        if isinstance(v, dict):
            out = {}
            for k in v:
                if isinstance(k, basestring):
                    out[k] = clean(v[k])
                else:
                    counts['dropped'] += 1
            return out
        if isinstance(v, (list, tuple, set)):
            if not isinstance(v, list):
                counts['container'] += 1
            items = sorted(v, key=repr) \
                if isinstance(v, set) else v
            return [clean(item) for item in items]
        if isinstance(v, float):
            if v != v or v in (float('inf'),
                               float('-inf')):
                counts['nonfinite'] += 1
                return None
            return v
        if v is None or isinstance(
                v, (bool, int, long, basestring)):
            return v
        counts['dropped'] += 1
        return None

    cleaned = clean(p)
    parts = []
    if counts['nonfinite']:
        parts.append(
            '%d non-finite value%s read as missing'
            % (counts['nonfinite'],
               's' if counts['nonfinite'] > 1
               else ''))
    if counts['container']:
        parts.append(
            '%d tuple or set value%s stored as a '
            'list' % (counts['container'],
                      's' if counts['container'] > 1
                      else ''))
    if counts['dropped']:
        parts.append(
            '%d unreadable value%s or key%s dropped'
            % (counts['dropped'],
               's' if counts['dropped'] > 1 else '',
               's' if counts['dropped'] > 1 else ''))
    note = ('Import carry cleaned: '
            + '; '.join(parts) + '.') if parts else ''
    return cleaned, note


def _classify(p):
    """Split a parsed profile into the artisan subdocument:
    identity / curves / events / display carried in named groups,
    and every other key verbatim under settings (lossless)."""
    identity = {}
    for k in IDENTITY_KEYS:
        if k in p:
            identity[k] = p[k]
    curves = {'mode': p.get('mode')
              if p.get('mode') in ('C', 'F') else 'F',
              'timex': _list_or(p.get('timex')),
              'temp1': _list_or(p.get('temp1')),
              'temp2': _list_or(p.get('temp2')),
              'samplinginterval': p.get('samplinginterval')}
    ti = list(_list_or(p.get('timeindex')))
    while len(ti) < 8:
        ti.append(0)
    curves['chargeIndex'] = ti[0]
    curves['timeindexRaw'] = ti
    for k in CURVE_KEYS:
        if k in p:
            curves[k] = p[k]
    events = {'specialevents': _list_or(p.get('specialevents')),
              'specialeventstype':
                  _list_or(p.get('specialeventstype')),
              'specialeventsvalue':
                  _list_or(p.get('specialeventsvalue')),
              'specialeventsStrings':
                  _list_or(p.get('specialeventsStrings'))}
    for k in EVENT_KEYS:
        if k in p:
            events[k] = p[k]
    display = {}
    for k in DISPLAY_KEYS:
        if k in p:
            display[k] = p[k]
    if 'phases' in p:
        display['phasesRaw'] = p['phases']
    settings = {}
    known = STRUCT_KEYS | CURVE_KEYS | EVENT_KEYS | DISPLAY_KEYS
    for k in p:
        if k not in known:
            settings[k] = p[k]
    if 'weight' in p:
        settings['weightRaw'] = p['weight']
    if 'computed' in p:
        settings['computedImported'] = p['computed']
    return {'formatVersion': 1, 'identity': identity,
            'curves': curves, 'events': events,
            'display': display, 'settings': settings}


def _etypes_of(p):
    for key in ('etypes', 'load_etypes', 'default_etypes'):
        v = _list_or(p.get(key))
        if v:
            return [str(x) for x in v]
    return list(DEFAULT_ETYPES)


def _weight_g(p, idx):
    w = _list_or(p.get('weight'))
    if len(w) <= idx:
        return 0.0
    unit = str(w[2]).lower() if len(w) > 2 else 'g'
    grams = _num(w[idx]) * GRAMS.get(unit, 1.0)
    # HUNT-854: a conversion that overflows
    # (1e308 kg) or lands past the house amount
    # cap is no weight, not inf stored as the
    # charge weight. The editor and stock caps
    # are the bound; over it reads unset.
    if grams != grams or grams in (
            float('inf'), float('-inf')) \
            or grams < 0 or grams > 100000.0:
        return 0.0
    return grams


def _density_from_list(d):
    """Grams per litre from an Artisan density list of the
    shape [amount, amountUnit, volume, volumeUnit]."""
    d = _list_or(d)
    if not d or len(d) < 4:
        return 0.0
    amount = _num(d[0]) * GRAMS.get(str(d[1]).lower(), 1.0)
    vol = _num(d[2])
    vunit = str(d[3]).lower()
    # HUNT-113: convert through VOLUMES like the volume fields
    # do; every non 'l' unit used to be treated as
    # millilitres, so [200, 'g', 1, 'cup'] read as
    # 200000 g/L instead of about 845 g/L.
    liters = vol * VOLUMES.get(vunit, 1.0) / 1000.0
    if amount > 0 and liters > 0:
        density = amount / liters
        # HUNT-854: an overflowing or absurd
        # density is unset, the carry range
        # bound (0 to 2000 g/L).
        if density != density or density in (
                float('inf'), float('-inf')) \
                or density > 2000.0:
            return 0.0
        return density
    return 0.0


def _density_gl(p):
    return _density_from_list(p.get('density') or [])


def _fan_heat_series(p, timex, t0, mode):
    """Fan and Heater slider events become per sample step
    levels and the fanHeatTrace entries (SR800 1..9 levels)."""
    etypes = _etypes_of(p)
    fan_t = heat_t = None
    for i, name in enumerate(etypes):
        if name in ('Fan', 'Air') and fan_t is None:
            fan_t = i
        if name in ('Heater', 'Burner') and heat_t is None:
            heat_t = i
    # HUNT-242 (polish round 35): the three slider
    # arrays read through _list_or where they are
    # picked up; the type side sat inside the
    # HUNT-167 try below and the index side was
    # remapped through _list_or in profile_to_batch
    # (HUNT-173), but the value side did neither, so
    # a scalar specialeventsvalue raised on len()
    # and a dict raised KeyError, rejecting the
    # whole import for one junk field. A non-list
    # reads as no slider events.
    idxs = _list_or(p.get('specialevents'))
    tys = _list_or(p.get('specialeventstype'))
    vals = _list_or(p.get('specialeventsvalue'))
    fan_events = []
    heat_events = []
    for j in range(len(idxs)):
        idx = idxs[j]
        # HUNT-173 (polish round 23): a NaN index passed
        # the isinstance and range checks (every NaN
        # comparison is False) and then raised in int()
        # below, rejecting the whole import for one bad
        # slider event. Non-finite indices name no sample;
        # skip the event, like an out of range one.
        if not isinstance(idx, (int, float)) \
                or idx != idx \
                or idx in (float('inf'), float('-inf')) \
                or idx < 0 or idx >= len(timex):
            continue
        t = int(round(float(timex[int(idx)]) - t0))
        # HUNT-144 (polish round 20): a pre-charge slider
        # event (t < 0) used to be skipped entirely, but a
        # slider event is state, not a curve row: a fan
        # setting made after recording start and before
        # Charge is the level the roast actually ran at
        # until the next change. The event stays in the
        # lists so level_at seeds from it; the trace below
        # still starts at Charge, so no pre-charge row or
        # trace entry is created.
        # HUNT-167 (polish round 22): the type side was
        # converted unguarded, so one slider event whose
        # type is a name string ('Fan') instead of an
        # index raised ValueError and rejected an
        # otherwise valid import, while junk values and
        # numeric string types were already tolerated.
        # An unconvertible type names no slider this app
        # knows; skip the event.
        try:
            typ = int(tys[j]) if j < len(tys) else -1
        except Exception:
            continue
        pct = _pct_from_internal(vals[j] if j < len(vals) else 0)
        if typ == fan_t:
            fan_events.append((t, pct))
        elif typ == heat_t:
            heat_events.append((t, pct))
    # HUNT-185 (polish round 25): sorting the (t, pct)
    # tuples reordered same-time events by percent, so
    # two slider presses inside one sample imported
    # with the highest percent as the running level
    # regardless of press order, while the trace label
    # below took the lowest. Artisan orders its events
    # by (index, original position) (main.py), keeping
    # file order inside a tie; a key sort on t alone is
    # stable and does the same, so the last press at a
    # sample is the level the roast ran at.
    fan_events.sort(key=lambda e: e[0])
    heat_events.sort(key=lambda e: e[0])
    # HUNT-1004: event times precomputed for
    # bisect. level_at scanned every event per
    # sample and the trace rescanned both lists
    # per merged second, quadratic on a long
    # slider history (4000 events took about
    # 10 s in the hunt probe).
    _fan_times = [e[0] for e in fan_events]
    _heat_times = [e[0] for e in heat_events]

    def level_at(events, t, default=5):
        # HUNT-100: samples before the first slider event used
        # to read the FIRST event's level, backfilling a
        # future setting into the past (a file whose fan only
        # moves at 60 s read that level from charge on). The
        # level before the first recorded change is unknown:
        # Artisan records changes only, and the slider holds
        # whatever it held before the first change, so the
        # honest value is the SR800 mid default, not the
        # future level. Events at or before t still win.
        # HUNT-1004: bisect the sorted event
        # times; the last event at or before t
        # wins, the scan's answer. A foreign
        # events list (not this function's own
        # pair) bisects its own times.
        from bisect import bisect_right
        if events is fan_events:
            _times = _fan_times
        elif events is heat_events:
            _times = _heat_times
        else:
            _times = [e[0] for e in events]
        _j = bisect_right(_times, t) - 1
        if _j < 0:
            return default
        return _level_from_pct(events[_j][1])

    merged = sorted(set([t for t, _ in fan_events if t >= 0] +
                        [t for t, _ in heat_events if t >= 0]))
    # HUNT-1004: last percent per second in one
    # pass each, not a rescan per merged second.
    _fan_last = {}
    for _et, _pct in fan_events:
        _fan_last[_et] = _pct
    _heat_last = {}
    for _et, _pct in heat_events:
        _heat_last[_et] = _pct
    trace = []
    for t in merged:
        if t in _fan_last:
            # HUNT-185: the label names the level in
            # effect at t, which is the LAST press at
            # that time in file order, not the first.
            label = 'Fan %g%%' % _fan_last[t]
        else:
            label = 'Heat %g%%' % _heat_last[t]
        trace.append({'t': float(t), 'label': label,
                      'fan': float(level_at(fan_events, t)),
                      'heat': float(level_at(heat_events, t))})
    return fan_events, heat_events, level_at, trace


def profile_to_batch(p, batch_number):
    """Map a parsed Artisan profile to (document, series points,
    insert params) in the standard Roastery batch shapes."""
    # HUNT-930 (round 108): the carry bounds at
    # the one door both upload routes share
    # (import and background staging). Inside
    # the 5 MB upload limit a 200000 sample
    # timex or a million character beans field
    # stored and staged a flood; past the shared
    # bounds (core.carry_refusal) the profile
    # refuses by name before any conversion.
    _carry = core.carry_refusal(p)
    if _carry is not None:
        raise ValueError(
            'The Artisan profile has %s; '
            'nothing was imported or staged.'
            % _carry)
    # HUNT-929: sanitize before any reader, so
    # the curve, metadata, alarms and the
    # classified carry all see stored shapes.
    p, _carry_note = _sanitize_profile(p)
    if not isinstance(p, dict):
        raise ValueError(
            'Not an Artisan roast profile: it is '
            'not a profile dict.')
    # HUNT-812: an unknown mode reads as F, never
    # as Celsius.
    mode = p.get('mode') if p.get('mode') in ('C', 'F') \
        else 'F'
    # HUNT-209 (polish round 29): the raw curve arrays
    # read through _list_or; a scalar timex raised in
    # the conversion comprehension below and rejected
    # the whole import.
    raw_timex = _list_or(p.get('timex'))
    raw_temp2 = _list_or(p.get('temp2'))
    raw_temp1 = _list_or(p.get('temp1'))
    # HUNT-173 (polish round 23): the timex conversion
    # was an unguarded float() comprehension, so one
    # junk time sample ('abc', '', None) raised and
    # rejected an otherwise valid import outright. A
    # sample whose time cannot be read is dropped, and
    # every event index (timeindex, specialevents) is
    # remapped through the drop so the surviving samples
    # keep their own stamps. With no junk (the normal
    # file) the arrays pass through untouched and the
    # remap is the identity. In the dropped case a
    # truncated temp2 is padded with None past its end;
    # _to_f reads those as missing, the honest shape
    # for a doubly corrupt file.
    _conv = [_finite_float(v) for v in raw_timex]
    if None not in _conv:
        timex = [float(v) for v in raw_timex]
        temp2 = raw_temp2
        temp1 = raw_temp1
        remap = list(range(len(raw_timex)))
    else:
        timex = []
        temp2 = []
        temp1 = []
        remap = []
        for _i in range(len(raw_timex)):
            if _conv[_i] is None:
                remap.append(None)
                continue
            remap.append(len(timex))
            timex.append(_conv[_i])
            temp2.append(raw_temp2[_i]
                         if _i < len(raw_temp2) else None)
            temp1.append(raw_temp1[_i]
                         if _i < len(raw_temp1) else None)

    def _remap_index(v):
        # HUNT-173: the indices are coerced, not just
        # remapped. A string timeindex ('0', '8', ...)
        # from a hand edited or JSON round tripped file
        # compared greater than every number in
        # event_at, so every stamped event silently
        # read as unstamped and the import reported
        # success with no events at all. An index that
        # cannot be read, or names a dropped sample, is
        # unstamped (None); a readable one lands on its
        # own sample.
        _f = _finite_float(v)
        if _f is None:
            return None
        _i = int(_f)
        if _i < 0 or _i >= len(remap):
            return None
        return remap[_i]

    ti = [_remap_index(v) for v in _list_or(p.get('timeindex'))]
    while len(ti) < 8:
        ti.append(-1 if len(ti) == 0 else 0)
    ci = ti[0]
    if ci is None or ci < 0 or ci >= len(timex):
        ci = 0
    t0 = float(timex[ci]) if timex else 0.0
    # _profile_epoch_ms returns the charge moment: roastepoch
    # (recording start) plus the charge offset. The isodate
    # fallback names the roast's own start time and is used as
    # the charge moment directly.
    charge_ms, _ = _profile_epoch_ms(p)

    def event_at(slot):
        idx = ti[slot]
        if idx is None:
            return None, None
        if slot == 0:
            if idx < 0:
                return None, None
        elif idx <= 0:
            return None, None
        if idx >= len(timex):
            return None, None
        # HUNT-128 (polish round 18): an event index inside
        # timex but past the end of a truncated temp2 kept
        # its time with no temp, and a Drop stamped that way
        # set the batch total from the timex tail (600 s)
        # while the imported curve ended at the last real
        # sample (190 s). An event with no BT sample is not
        # stamped; the total then falls back to the curve,
        # the same shape as a short timex.
        if int(idx) >= len(temp2):
            return None, None
        # HUNT-126 (polish round 18): an event indexed
        # before the charge index (a hand edited or foreign
        # recorder file) produced a negative elapsed time,
        # and the splits built on it stored negative phase
        # times even after the HUNT-121 ordering clamps,
        # which compare phases to each other, not to the
        # charge. An event cannot precede the charge; clamp
        # its elapsed time at 0.
        _elapsed = float(timex[int(idx)]) - t0
        # HUNT-854: an event past the house
        # 7200 s cap reads unstamped, the
        # HUNT-839 rule. A 309 digit cool end
        # stored verbatim and flooded every
        # mm:ss print of it.
        if _elapsed > 7200.0:
            return None, None
        t = max(0, int(round(_elapsed)))
        bt = _to_f(temp2[int(idx)] if int(idx) < len(temp2)
                   else None, mode)
        et = _to_f(temp1[int(idx)] if int(idx) < len(temp1)
                   else None, mode)
        ev = {'t': t,
              'ts': _iso(charge_ms + t * 1000)
              if charge_ms is not None else None,
              'tempF': bt}
        return ev, et

    events = {}
    et_temps = {}
    for slot in range(7):
        ev, et = event_at(slot)
        events[SLOT_DOC[slot]] = ev
        if et is not None:
            et_temps[SLOT_DOC[slot]] = et
    if events['charge'] is None:
        bt = _to_f(temp2[ci] if ci < len(temp2) else None, mode)
        events['charge'] = {
            't': 0,
            'ts': _iso(charge_ms) if charge_ms is not None
            else None,
            'tempF': bt}
    cool_ev, _et = event_at(7)
    cool_sec = cool_ev['t'] if cool_ev else None

    # HUNT-173 (polish round 23): the slider event
    # indices get the same coercion and remap as the
    # timeindex above; an unreadable or dropped index
    # reads as None here and _fan_heat_series skips it.
    if p.get('specialevents'):
        p = dict(p)
        p['specialevents'] = [_remap_index(v)
                              for v in _list_or(
                                  p['specialevents'])]
    fan_events, heat_events, level_at, trace = _fan_heat_series(
        p, timex, t0, mode)
    # HUNT-854: trace stamps take the house cap
    # too; a slider event at a 309 digit second
    # stored verbatim.
    trace = [e for e in trace
             if 0 <= e['t'] <= 7200]

    by_t = {}
    for i in range(len(timex)):
        raw = temp2[i] if i < len(temp2) else None
        bt = _to_f(raw, mode)
        if bt is None:
            continue
        _elapsed = float(timex[i]) - t0
        # HUNT-854: samples past the house cap
        # are not roast samples.
        if _elapsed < -0.5 or _elapsed > 7200.0:
            continue
        t = int(round(_elapsed))
        if t < 0:
            continue
        by_t[t] = {'t': t, 'bt': bt, 'ror': None,
                   'ts': java.util.Date(long(charge_ms + t * 1000))
                   if charge_ms is not None else None,
                   'fan': level_at(fan_events, t),
                   'heat': level_at(heat_events, t)}
    points = [by_t[k] for k in sorted(by_t.keys())]
    # HUNT-127 (polish round 18): parse_alog checks only
    # that timex and temp2 exist, so an empty or gutted
    # file ({'timex': [], 'temp2': []}, or every temp
    # missing) mapped to a zero batch here and imported as
    # a phantom row: total 0, no points, all zero phases.
    # A profile with no temperature samples is not a
    # roast; reject it before anything is inserted.
    # HUNT-211 (polish round 30): the check stopped at
    # zero, so a profile collapsing to ONE point (a
    # truncated recording, or a descending timex whose
    # samples all land before the charge offset and are
    # dropped by the t < 0 rule) imported as a phantom
    # zero length batch: totalSec 0, all zero phases,
    # one series row, a 00:00 roast on BatchDetail. One
    # point derives nothing (no duration, no RoR, no
    # phases); it is no more a roast than zero points.
    if len(points) < 2:
        raise ValueError('Not an Artisan roast profile: '
                         'it has no temperature samples.')

    charge_ev = events['charge']
    dry_ev = events['dryEnd']
    fc_ev = events['fcStart']
    drop_ev = events['drop']
    total = drop_ev['t'] if drop_ev else (
        points[-1]['t'] if points else 0)
    dry = dry_ev['t'] if dry_ev else 0
    fc = fc_ev['t'] if fc_ev else total
    # HUNT-121 (polish round 17): an .alog records events
    # by button press, and a press can land out of order
    # (Dry End hit late, after FC Start; FC Start during
    # cooling, after Drop). The raw splits then stored a
    # negative Maillard or Development time and a negative
    # DTR. Same rule as the live save (build_document): a
    # phase ends when the next phase starts, so FC clamps
    # to the total and Dry End clamps to FC; the imported
    # events themselves stay as recorded.
    fc = min(fc, total)
    dry = min(dry, fc)
    drop_temp = drop_ev['tempF'] if drop_ev else None
    charge_temp = charge_ev['tempF'] if charge_ev else None
    charge_w = _weight_g(p, 0)
    out_w = _weight_g(p, 1)
    # HUNT-78: the raw arithmetic ((green - roasted) / green)
    # went negative when the roasted weight exceeded the green
    # weight (a bad scale entry: 250 g out on a 200 g charge
    # read -25%). Artisan weight_loss returns 0 in exactly
    # that case, and batches._weight_loss is that function
    # (the HUNT-74 fix in build_document); the import path
    # used the raw form, so an imported batch showed a
    # negative Weight Loss tile while its Loss section
    # (loss_yield_density, guarded) showed none. The out_w
    # guard stays: with no roasted weight recorded the loss
    # is 0, not 100%.
    loss = (batches._weight_loss(charge_w, out_w)
            if out_w > 0 and charge_w > 0 else 0.0)

    meta = dict((m, '' if m not in core.FORM_INTS
                 and m not in core.FORM_FLOATS else 0)
                for m in core.FORM_MEMBERS)
    for m in core.FORM_FLOATS:
        meta[m] = 0.0
    # HUNT-217: the text fields read through _text; a
    # non-string (a list beans, a dict title) used to be
    # stored verbatim as the batch's bean name.
    beans = _text(p.get('beans'))
    meta['BeanName'] = beans
    meta['ChargeWeightG'] = charge_w
    meta['WeightOutG'] = out_w
    meta['MoisturePct'] = _num(p.get('moisture_greens'))
    meta['DensityGL'] = _density_gl(p)
    meta['OperatorName'] = _text(p.get('operator'))
    meta['Notes'] = _text(p.get('roastingnotes'))
    meta['CuppingNotes'] = _text(p.get('cuppingnotes'))
    meta['TargetDropTempF'] = drop_temp or 0.0
    meta['RoastTitle'] = _text(p.get('title'))
    meta['RoasterType'] = _text(p.get('roastertype'))
    meta['RoasterSizeKg'] = _num(p.get('roastersize'))
    _heating = _num(p.get('roasterheating'))
    meta['RoasterHeating'] = int(_heating) \
        if abs(_heating) <= 2147483647 else 0
    meta['Organization'] = _text(p.get('organization'))
    vol = _list_or(p.get('volume'))
    vol_unit = str(vol[2]).lower() if len(vol) > 2 else 'ml'
    vol_factor = VOLUMES.get(vol_unit, 1.0)
    meta['VolumeInMl'] = _num(vol[0]) * vol_factor \
        if len(vol) > 0 else 0.0
    meta['VolumeOutMl'] = _num(vol[1]) * vol_factor \
        if len(vol) > 1 else 0.0
    weight = _list_or(p.get('weight'))
    weight_unit = str(weight[2]).lower() \
        if len(weight) > 2 else 'g'
    meta['DefectsWeightG'] = _num(p.get('defects_weight')) * \
        GRAMS.get(weight_unit, 1.0)
    meta['RoastedDensityGL'] = _density_from_list(
        p.get('density_roasted') or [])
    meta['BeanSizeMinMm'] = _num(p.get('beansize_min'))
    if p.get('beansize_max') not in (None, ''):
        meta['BeanSizeMaxMm'] = _num(p.get('beansize_max'))
    else:
        meta['BeanSizeMaxMm'] = _num(p.get('beansize'))
    for member, key in DEFECT_FIELDS:
        meta[member] = bool(p.get(key))
    meta['WholeColor'] = _num(p.get('whole_color'))
    meta['GroundColor'] = _num(p.get('ground_color'))
    meta['ColorSystem'] = _text(p.get('color_system'))
    meta['AmbientTempF'] = _to_f(p.get('ambientTemp'), mode,
                                 band=False) \
        or 0.0
    meta['AmbientHumidityPct'] = _num(p.get('ambient_humidity'))
    meta['AmbientPressureHPa'] = _num(p.get('ambient_pressure'))
    meta['RoastedMoisturePct'] = _num(p.get('moisture_roasted'))
    # HUNT-772 (round 97): greens keeps the
    # negative allowance (band=False, cold
    # storage) but a reading over the 700 F
    # physical band is junk, not a greens temp;
    # it imported verbatim and poisoned the
    # saved phase table. Over band reads absent.
    _greens_f = _to_f(p.get('greens_temp'), mode,
                      band=False)
    if _greens_f is not None and _greens_f > 700.0:
        _greens_f = None
    meta['GreensTempF'] = _greens_f or 0.0
    # HUNT-138 (polish round 19): the provenance fields
    # have no slot in Artisan's profile format; the export
    # carries them in one Roastery key (batch_to_profile)
    # and they restore here, so a Roastery to .alog to
    # Roastery round trip keeps them instead of silently
    # blanking them.
    _rm = p.get('roastery_meta') or {}
    # HUNT-192 (polish round 26): a non-dict roastery_meta
    # (a string or list in a foreign or hand edited file)
    # raised AttributeError on the first _rm.get and
    # rejected the whole import. The block is Roastery's
    # own optional provenance; a malformed one costs the
    # provenance, not the roast.
    if not isinstance(_rm, dict):
        _rm = {}
    for _m in ('Origin', 'Region', 'Farm', 'Altitude',
               'Variety', 'Process', 'RoastLevel'):
        # HUNT-217: a provenance string reads through
        # _text too; a container restores as absent.
        _mv = _text(_rm.get(_m))
        if _mv:
            meta[_m] = _mv
    if _rm.get('HarvestYear'):
        _year = _num(_rm['HarvestYear'])
        # HUNT-854: a year outside the carry
        # range is unset, not a 309 digit int.
        meta['HarvestYear'] = int(_year) \
            if 1900 <= _year <= 2100 else 0
    # HUNT-176 (polish round 23): custom event stamps
    # ride in roastery_meta too (batch_to_profile writes
    # them); Artisan has no custom event concept, so a
    # plain Artisan file simply has none here. Before
    # this, the round trip silently dropped every custom
    # stamp (1 stored stamp reimported as 0).
    _custom_events = []
    _seen_slots = set()
    _cel = _rm.get('customEvents')
    for _c in (_cel if isinstance(_cel, list) else []):
        if not isinstance(_c, dict):
            continue
        # HUNT-566 (polish round 78): a reserved or
        # blank custom name stored verbatim, and Roast
        # Again templated it onto a slot, feeding the
        # press impersonation HUNT-546 namespaced. The
        # import gates match the backup settings rule:
        # reserved and blank names skip the entry.
        _cname = _text(_c.get('name'))
        if not _cname.strip() \
                or core.reserved_custom_name(_cname):
            continue
        # HUNT-192: the values were coerced with _num,
        # whose junk default is 0.0, so a custom event
        # with an unreadable time or temp imported as a
        # real looking stamp at charge with a 0 F temp.
        # Read both through _finite_float (the HUNT-173
        # rule): an unreadable time skips the entry, an
        # unreadable temp reads None, the way _to_f
        # treats an unreadable curve sample.
        _tt = _finite_float(_c.get('t'))
        if _tt is None:
            continue
        # HUNT-547 (polish round 77): custom events
        # bypassed every band the standard events and
        # the editor enforce: t=-50, t=999999 and
        # tempF=9999 stored verbatim from a hand edited
        # roastery_meta. A custom stamp is a roast
        # event: its time lives inside the two hour
        # roast (the editor cap) or the entry skips,
        # and its temp reads through the 0 to 700 F
        # bean band, outside which it reads as no temp,
        # the carried event rule.
        if _tt < 0 or _tt > 7200:
            continue
        _ctemp = _finite_float(_c.get('tempF'))
        if _ctemp is not None \
                and not (0 <= _ctemp <= 700):
            _ctemp = None
        _ce = {'name': _cname,
               't': int(round(_tt)),
               'tempF': _ctemp}
        # HUNT-309 (polish round 47): the slot and kind
        # the export carries restore with the stamp, so
        # Roast Again templates it onto its own button
        # with its fan/heat kind instead of renumbering
        # the customs in list order. Same gates as the
        # export: an integer slot 1 to 4, a text kind.
        # HUNT-566: the slot read truncated without an
        # integral check, so 1.9 and True both stored
        # as slot 1, and two entries could carry one
        # slot. A bool or fractional slot carries no
        # slot; a duplicate slot skips the later entry.
        _slot_raw = _c.get('slot')
        _slot = None
        if not isinstance(_slot_raw, bool):
            _slot = _finite_float(_slot_raw)
        if _slot is not None and _slot == int(_slot) \
                and 1 <= int(_slot) <= 4:
            if int(_slot) in _seen_slots:
                continue
            _seen_slots.add(int(_slot))
            _ce['slot'] = int(_slot)
        _kind = _text(_c.get('kind'))
        if _kind:
            _ce['kind'] = _kind
        _custom_events.append(_ce)
    # HUNT-166 (polish round 22): the form paths clamp
    # every nonneg field at 0 (HUNT-129, the
    # NONNEG_FORM_FIELDS set), but the import path
    # stored a negative weight or volume verbatim
    # (weight [-200, -170, 'g'] imported a -200 g charge
    # weight that displayed on BatchDetail and exported
    # back out). Apply the same clamp set here: a field
    # that can never be negative in the editor cannot
    # be negative from a file either. AmbientTempF and
    # GreensTempF are excluded from the set on purpose
    # (HUNT-129 and HUNT-157): both can honestly read
    # below 0 F.
    for _nf in batches.NONNEG_FORM_FIELDS:
        _nv = meta.get(_nf)
        if isinstance(_nv, (int, float)) \
                and not isinstance(_nv, bool) and _nv < 0:
            meta[_nf] = 0 if _nf in core.FORM_INTS else 0.0
    # HUNT-854: the editor clamps join the import
    # whole. Percent members cap at 100 (a 250
    # or 1e308 moisture stored verbatim and the
    # loss math fabricated from it), a non-finite
    # conversion reads unset, and a finite value
    # past its physical cap reads unset instead
    # of inf or a 309 digit print: weights and
    # volumes at the house amount cap, density
    # at the carry bound, bean size at the carry
    # bound, color and pressure at generous
    # physical bounds, ambient and greens inside
    # their temperature bands.
    # HUNT-898 (round 106): import caps govern
    # import, editor caps govern the editor.
    # The editor clamp ran first here, so a
    # 5000 g charge under the 100000 g import
    # cap clamped to the 2000 g form cap and
    # the loss fabricated to zero. Import
    # sanitation keeps the non-finite, percent
    # and int rules and leaves magnitudes to
    # the import cap table below.
    for _mf in core.FORM_FLOATS + core.FORM_INTS:
        _mv = meta.get(_mf)
        if isinstance(_mv, bool) \
                or not core._finite(_mv):
            meta[_mf] = 0 if _mf in core.FORM_INTS \
                else 0.0
            continue
        _mv = float(_mv)
        if _mf in core.PERCENT_FORM_FIELDS:
            _mv = max(0.0, min(100.0, _mv))
        elif _mf == 'HarvestYear':
            _mv = _mv if 1900 <= _mv <= 2100 else 0.0
        elif _mf == 'GreensTempF':
            _mv = min(700.0, _mv)
        elif _mf != 'AmbientTempF' and _mv < 0.0:
            _mv = 0.0
        if _mf in core.FORM_INTS:
            _mv = int(max(-2147483648.0,
                          min(2147483647.0, _mv)))
        meta[_mf] = _mv
    for _mf, _cap in (
            ('ChargeWeightG', 100000.0),
            ('WeightOutG', 100000.0),
            ('DefectsWeightG', 100000.0),
            ('VolumeInMl', 1000000.0),
            ('VolumeOutMl', 1000000.0),
            ('DensityGL', 2000.0),
            ('RoastedDensityGL', 2000.0),
            ('BeanSizeMinMm', 30.0),
            ('BeanSizeMaxMm', 30.0),
            ('WholeColor', 1000.0),
            ('GroundColor', 1000.0),
            ('AmbientPressureHPa', 2000.0),
            ('RoasterSizeKg', 1000.0)):
        if _num(meta.get(_mf)) > _cap:
            meta[_mf] = 0.0
    if not -100.0 <= _num(meta.get('AmbientTempF')) \
            <= 200.0:
        meta['AmbientTempF'] = 0.0
    if _num(meta.get('GreensTempF')) < -100.0:
        meta['GreensTempF'] = 0.0
    charge_w = meta['ChargeWeightG']
    out_w = meta['WeightOutG']
    loss = (batches._weight_loss(charge_w, out_w)
            if out_w > 0 and charge_w > 0 else 0.0)

    end_ms = None
    if charge_ms is not None:
        end_ms = charge_ms + long(total * 1000)
    doc = {
        'batchNumber': int(batch_number),
        'beanName': beans or (_text(p.get('title'))
                              or 'Artisan import'),
        'roastStart': _iso(charge_ms),
        'roastEnd': _iso(end_ms),
        'dropTempF': drop_temp,
        'roastDegree': batches.roast_degree(drop_temp),
        'totalSec': total,
        'phases': {'dryingSec': dry, 'maillardSec': fc - dry,
                   'developmentSec': total - fc,
                   'dtrPct': ((total - fc) * 100.0 / total)
                   if total > 0 else 0.0},
        # (no 'auc' key here: HUNT-361 assigns it below,
        # from the assembled document)
        'weightLossPct': loss,
        'source': 'Artisan import',
        'metadata': meta,
        'events': {'charge': charge_ev, 'dryEnd': dry_ev,
                   'fcStart': fc_ev, 'fcEnd': events['fcEnd'],
                   'scStart': events['scStart'],
                   'scEnd': events['scEnd'], 'drop': drop_ev,
                   'custom': _custom_events},
        'target': {
            'chargeTempF': charge_temp or 0.0,
            'dryEndSec': dry_ev['t'] if dry_ev else 0,
            'dryEndTempF': dry_ev['tempF'] if dry_ev else 0.0,
            'fcSec': fc_ev['t'] if fc_ev else 0,
            'fcTempF': fc_ev['tempF'] if fc_ev else 0.0,
            'dropSec': total,
            'dropTempF': drop_temp or 0.0},
        'fanHeatTrace': trace}
    # HUNT-309 (polish round 47): the plan points the
    # export carried in roastery_meta restore onto the
    # document target, the shape build_document writes
    # and Roast Again reads (target.points). Finite
    # pairs only, the HUNT-218 rule.
    _tpl = _rm.get('targetPoints')
    # HUNT-581 (polish round 81): any finite pair
    # used to restore, and the HUNT-571 sync then
    # amplified junk into the scalars (a 9999 F
    # drop, a -300 drop sec, a bool temp stored as
    # 1.0). A point must be two plain numbers;
    # one junk point costs the whole plan.
    # HUNT-662 (round 87): the shared strict
    # parser; an extra element point restores no
    # longer, matching backup restore.
    _strict = core.strict_plan_points(_tpl)
    _pl = [[t, v] for t, v in _strict] \
        if _strict else []
    _pl_ok = bool(_pl)
    if _pl_ok and core.validate_target_plan(
            [(q[0], q[1]) for q in _pl]) is not None:
        _pl_ok = False
    if _pl_ok and _pl:
        doc['target']['points'] = _pl
        # HUNT-571 (polish round 80): the target scalars
        # above carry the ACTUAL drop, so a restored
        # plan ending at its target temp left
        # target.dropTempF, metadata TargetDropTempF
        # and target.points disagreeing in the imported
        # document. The plan is the target record: its
        # last point syncs the drop scalars, the
        # set_target_plan rule. HUNT-581: the charge
        # scalar syncs from the first point the same
        # way; it used to keep the actual charge temp.
        # An invalid plan drops entirely and the
        # actual drop scalars above stand.
        doc['target']['chargeTempF'] = _pl[0][1]
        doc['target']['dropTempF'] = _pl[-1][1]
        doc['target']['dropSec'] = int(_pl[-1][0])
        meta['TargetDropTempF'] = _pl[-1][1]
        # HUNT-602 (polish round 82): a four point
        # plan syncs its Dry End and FC middles too.
        if len(_pl) == 4:
            doc['target']['dryEndSec'] = int(_pl[1][0])
            doc['target']['dryEndTempF'] = _pl[1][1]
            doc['target']['fcSec'] = int(_pl[2][0])
            doc['target']['fcTempF'] = _pl[2][1]
    doc['loss'] = batches.loss_yield_density(meta)
    sub = _classify(p)
    # HUNT-196 (polish round 27): _classify carries the
    # file's curve arrays verbatim, so a sample the
    # HUNT-173 tolerance dropped for the imported curve
    # (a junk timex entry) or read as missing (a junk
    # temp) stayed in the stored document, and the export
    # (batch_to_profile) raised on its float()
    # conversions: the batch imported fine and could
    # never be exported back to .alog. The stored curves
    # are the cleaned arrays this import computed: the
    # surviving sample times, temps coerced through
    # _clean_temp, and the charge index remapped onto the
    # cleaned timex.
    sub['curves']['timex'] = list(timex)
    sub['curves']['temp2'] = [_clean_temp(v) for v in temp2]
    sub['curves']['temp1'] = [_clean_temp(v) for v in temp1]
    sub['curves']['chargeIndex'] = ci
    sub['events']['coolEndSec'] = cool_sec
    sub['events']['etTempsF'] = et_temps
    doc['artisan'] = sub
    if _carry_note:
        # HUNT-929: the cleaning names itself on
        # the document and in the import and
        # staging notes, never silent.
        doc['importCarryNote'] = _carry_note
    # Phase analysis runs after the artisan subdocument is
    # attached: its cool phase reads the imported COOL time
    # from sub['events']['coolEndSec'].
    doc['phaseAnalysis'] = batches.phase_analysis(
        doc, [(pt['t'], pt['bt']) for pt in points])
    # HUNT-361 (polish round 52): an imported batch now
    # carries the AUC settings it was roasted under, so
    # its saved headline AUC is the live definition
    # (batches._doc_auc) instead of the charge base
    # curve_auc the import used to store while the
    # file's own computed block said the Artisan number.
    # The settings come from the file: the computed
    # block first (Artisan writes AUCbegin as a string
    # there), else the top level keys (AUCbegin as an
    # int enum, main.py 16808-16826: 0 CHARGE, 1 TP,
    # 2 DE, 3 FCs). The turning point is read off the
    # imported curve the Artisan way (findTPint: the
    # minimum up to FC Start capped at Drop, the
    # latest tied sample), the read HUNT-366 makes
    # the live save store too.
    # Placement is deliberate: AFTER the phaseAnalysis
    # call above, so the analysis stored at import
    # keeps the bases it has always used (the HUNT-99
    # aucDetail base rule engages on the first editor
    # recompute, which reads the stored document).
    _comp = p.get('computed')
    _comp = _comp if isinstance(_comp, dict) else {}
    _begin_map = {'CHARGE': 'Charge', 'TP': 'TP',
                  'DE': 'Dry End', 'FCs': 'FC Start'}
    # HUNT-1018: a container AUCbegin (list or
    # dict in a hand edited computed block)
    # raised a raw TypeError unhashable at the
    # map lookup and rejected the import. Junk
    # reads the fallback begin, the mode rule
    # above.
    _begin_raw = _comp.get('AUCbegin')
    _begin = _begin_map.get(_begin_raw) \
        if isinstance(_begin_raw, basestring) \
        else None
    _base_raw = _comp.get('AUCbase')
    _from_ev = bool(_comp.get('AUCfromeventflag'))
    if _begin is None:
        _enum = _num(p.get('AUCbegin'), None)
        _begin = {0: 'Charge', 1: 'TP', 2: 'Dry End',
                  3: 'FC Start'}.get(
                      int(_enum) if _enum is not None
                      else 1, 'TP')
        if _base_raw is None:
            _base_raw = p.get('AUCbase')
        if not _comp:
            _from_ev = bool(p.get('AUCbaseFlag'))
    _target_c = _num(_comp.get('AUCtarget'), None)
    if _target_c is None:
        _target_c = _num(p.get('AUCtarget'), None)
    # HUNT-788 (round 99): the import scan capped
    # only at FC Start, so an .alog with no FC
    # Start (or FC stamped after Drop) and
    # recording through cooling stored the last
    # cooling sample as the turning point, which
    # then zeroed the stored AUC and poisoned
    # every TP reader. findTPint caps at both FC
    # Start and Drop; the shared scan
    # (batches._scan_tp, the HUNT-789 helper)
    # takes the earlier cap, like the other
    # three Roastery TP scans.
    _tp_caps = [ev['t'] for ev in (fc_ev, drop_ev)
                if ev]
    _tp = batches._scan_tp(
        [(pt['t'], pt['bt']) for pt in points],
        cap=min(_tp_caps) if _tp_caps else None)
    doc['turningPoint'] = (
        {'t': _tp[0], 'tempF': _tp[1]}
        if _tp is not None else None)
    _target_f = (_target_c * 9.0 / 5.0
                 if _target_c is not None else 1152.0)
    # HUNT-854: an overflowing AUC target or a
    # base past the bean band stores no inf or
    # absurd base; the target falls back to the
    # app default and the base reads absent,
    # the shared base resolution then applies.
    if _target_f != _target_f or _target_f in (
            float('inf'), float('-inf')) \
            or not 0 <= _target_f <= 100000.0:
        _target_f = 1152.0
    _base_f = _to_f(_base_raw, mode, band=False)
    if _base_f is not None and not (
            0.0 < _base_f <= 700.0):
        _base_f = None
    doc['aucDetail'] = {
        'valueFMin': None, 'sinceFcFMin': None,
        'baseF': _base_f,
        'begin': _begin, 'fromEvent': _from_ev,
        # Artisan's AUCtarget is in C-min; the document
        # stores F-min (1152.0 = 640 C-min, the app
        # default), the conversion build_document's tag
        # value already carries.
        'targetFMin': _target_f}
    doc['auc'] = batches._doc_auc(
        [(pt['t'], pt['bt']) for pt in points], doc, total)
    # HUNT-800: the profile alarm table converts
    # into the per-batch store, skipped rows named
    # in the note. Importing never loads alarms into
    # the standing table; BatchDetail Load Alarms
    # and the ghost door are the explicit loads.
    _defs, _note, _label = profile_alarms(p)
    if _defs is not None:
        doc['alarms'] = _defs
    if _note:
        doc['alarmStoreNote'] = _note
    if _label:
        doc['alarmSetLabel'] = _label
    params = {
        'batch_number': int(batch_number),
        'roast_start': java.util.Date(long(charge_ms))
        if charge_ms is not None else None,
        'roast_end': java.util.Date(long(end_ms))
        if end_ms is not None else None,
        'bean_name': doc['beanName'],
        'drop_temp_f': drop_temp,
        'data': system.util.jsonEncode(doc)}
    return doc, points, params


def _insert_points(batch_number, points):
    """Series insert for imported batches: temps are truth, the
    stored RoR is recomputed by the one library implementation
    (offline path), through Series/InsertBatch only. Imports do
    not use the live capture mode switch; that switch governs
    roasts recorded on the gateway itself."""
    if not points:
        return 0
    # HUNT-235 (polish round 34): the Series/InsertBatch
    # payload contract, enforced here and in
    # batches._insert_series, its only two callers: a point
    # whose t or bt does not read as a finite number is
    # dropped (a junk point costs the point, never the
    # batch's whole curve), and a fractional or junk
    # fan/heat is coerced through int(float(...)) or
    # dropped, the shape the library reads those values
    # back in. The query's casts carry the same guards for
    # any future caller.
    clean = []
    for pt in points:
        if not isinstance(pt, dict):
            continue
        t = _finite_float(pt.get('t'))
        bt = _finite_float(pt.get('bt'))
        if t is None or bt is None:
            continue
        q = dict(pt)
        q['t'] = int(t)
        q['bt'] = bt
        for k in ('fan', 'heat'):
            if q.get(k) is not None:
                lv = _finite_float(q.get(k))
                if lv is not None:
                    q[k] = int(lv)
                else:
                    q.pop(k)
        clean.append(q)
    points = clean
    if not points:
        return 0
    temps = [(pt['t'], pt['bt']) for pt in points]
    rors = core.compute_ror_series(temps, core.ror_params(),
                                   offline=True)
    ror_by_t = dict((t, r) for t, r in rors)
    payload = []
    for pt in points:
        item = {'t': pt['t'], 'bt': pt['bt'],
                'ror': ror_by_t.get(pt['t'])}
        if pt.get('ts') is not None:
            item['ts'] = system.date.format(
                pt['ts'], "yyyy-MM-dd'T'HH:mm:ss.SSSZ")
        if pt.get('fan') is not None:
            item['fan'] = pt['fan']
        if pt.get('heat') is not None:
            item['heat'] = pt['heat']
        payload.append(item)
    return batches._run(batches.NQ_SERIES_INSERT, {
        'batch_number': int(batch_number),
        'points': system.util.jsonEncode(payload)})


def _next_free_number():
    ds = batches._run(batches.NQ_MAX_NUMBER)
    n = 0
    if ds.rowCount > 0:
        v = ds.getValueAt(0, 'max_number')
        n = int(v) if v is not None else 0
    # HUNT-474 (polish round 68): the workspace roast's
    # claimed number is taken, the HUNT-453 rule backup
    # restore already applies. The workspace number is
    # normally max plus one, so an import during a
    # roast, or after Finish before Save, landed on
    # the workspace roast's own number: the HUNT-472
    # guard then read the workspace as saved, Save
    # refused as a duplicate, and the next starter
    # wiped the unsaved roast with no word. An Idle
    # workspace claims nothing; the next Charge
    # advances past a taken number (HUNT-420).
    claimed = None
    ws = core.read_members(['State', 'BatchNumber'])
    if ws['State'] != 'Idle':
        try:
            claimed = int(ws['BatchNumber'])
        except:
            claimed = None
    n += 1
    while n == claimed or batches.get_batch(n) is not None:
        n += 1
    return n


def _already_imported(uuid):
    if not uuid:
        return None
    ds = batches._run(batches.NQ_SELECT_ALL)
    for r in range(ds.rowCount):
        number = ds.getValueAt(r, 'batch_number')
        b = batches.get_batch(number)
        if b is None:
            continue
        # HUNT-198 (polish round 27): the artisan member
        # itself can be a non-dict in a malformed stored
        # document; read both levels through _dict_or, so
        # this scan (which runs before every import) cannot
        # raise on one corrupt row.
        sub = batches._dict_or(
            batches._dict_or(
                b['document'].get('artisan')).get('identity'))
        if sub.get('roastUUID') == uuid:
            return number
    return None


def import_profile(p, filename):
    """Insert a parsed profile as a new batch. Returns
    (batch_number, message)."""
    uuid = p.get('roastUUID')
    dupe = _already_imported(uuid)
    if dupe is not None:
        # HUNT-381 (polish round 53): 'roastUUID' is an
        # Artisan file field name; the note says the
        # same thing in the app's words.
        return None, ('This Artisan roast is already in the log '
                      'as batch %d (same roast ID).' % dupe)
    number = _next_free_number()
    doc, points, params = profile_to_batch(p, number)
    batches._run(batches.NQ_INSERT, params)
    # HUNT-111 (polish round 16): a fault during the points
    # write used to leave the batch row in the log with no
    # curve while the caller reported a plain import failure,
    # and the roastUUID dupe check then refused every retry.
    # Delete the just inserted row (best effort) and re raise,
    # so a retry imports cleanly.
    try:
        _insert_points(number, points)
    except:
        try:
            # HUNT-324 (polish round 49): this batch was
            # inserted by this import and never stock
            # deducted (imports do not deduct), so the
            # compensation delete must not settle stock;
            # a refund here would fabricate grams.
            batches.delete_batch(number, settle_stock=False)
        except:
            pass
        raise
    # HUNT-259 (polish round 38): the source batch number
    # is foreign file data and rode into the confirmation
    # message verbatim, so a container value printed its
    # Python repr ("(Artisan batch ['x'])") in the note
    # and toast the user reads. It now formats only when
    # it reads as a number (as an int) or as text; a
    # container omits the parenthetical, the way a
    # missing roastbatchnr already does.
    src_nr = p.get('roastbatchnr')
    msg = 'Imported %s as batch %d' % (filename or 'file', number)
    _nr = _finite_float(src_nr)
    if _nr is not None:
        msg += ' (Artisan batch %d)' % int(_nr)
    elif _text(src_nr):
        msg += ' (Artisan batch %s)' % _text(src_nr)
    msg += ': %d samples, %s.' % (
        len(points), doc['beanName'] or 'unnamed bean')
    # HUNT-800: the import note names the stored
    # alarm table and any skipped profile rows.
    if isinstance(doc.get('alarms'), list):
        msg += ' Stored %s with the batch.' % \
            core._alarm_count_text(len(doc['alarms']))
    if doc.get('alarmStoreNote'):
        msg += ' ' + doc['alarmStoreNote']
    if doc.get('importCarryNote'):
        msg += ' ' + doc['importCarryNote']
    return number, msg


def import_upload(self, event):
    """Log page FileUpload onFileReceived handler (thin)."""
    note = ''
    toast = None
    try:
        f = event.file
        if f is None:
            raise ValueError('No file arrived with the event.')
        raw = f.getBytes()
        text = str(java.lang.String(raw, 'UTF-8'))
        profile = parse_alog(text)
        number, msg = import_profile(profile, f.name)
        note = msg
        if number is not None:
            # HUNT-387 (polish round 54): an import is a
            # create for every session's Log; the refresh
            # was page scoped, so not even another page of
            # this session, let alone another session, saw
            # the imported batch without navigating.
            # HUNT-676 (round 88): through the
            # broadcast helper, so HistoryEpoch
            # bumps like every other batch write;
            # the raw send left open MetaCard
            # guidance and stock stale.
            batches._broadcast_refresh()
            toast = ('Imported %s as batch %d'
                     % (f.name or 'file', number), 'success')
        else:
            toast = (note, 'warning')
    except:
        # HUNT-431 (polish round 61): bare except, and
        # the message rides sys.exc_info (the core
        # record_press pattern). import_profile's first
        # database touch (_already_imported) is
        # unguarded by design, and a faulted named query
        # throws a Java throwable (HUNT-36) that the old
        # except Exception handler did not catch: the
        # upload died with no importNote, no toast and
        # not even this log line. The handler is the
        # containment for the whole import path.
        import sys as _sys
        e = _sys.exc_info()[1]
        LOG.error('Artisan import failed: %s' % e)
        note = 'Import failed: %s' % e
        toast = (note, 'error')
    try:
        self.view.custom.importNote = note
    except Exception:
        pass
    if toast is not None:
        core.show_toast(self, toast[0], toast[1])
    return note


def stage_background_upload(self, event):
    """Settings Background Profile FileUpload onFileReceived
    handler (thin): stage the uploaded profile's bean curve
    as the background overlay. Nothing is saved to the log."""
    note = ''
    try:
        f = event.file
        if f is None:
            raise ValueError('No file arrived with the event.')
        raw = f.getBytes()
        text = str(java.lang.String(raw, 'UTF-8'))
        profile = parse_alog(text)
        doc, points, params = profile_to_batch(profile, 0)
        pairs = [[pt['t'], pt['bt']] for pt in points]
        if not pairs:
            raise ValueError('The file has no bean curve '
                             'samples at or after charge.')
        # Playback events (Tier 2 item 11) stage with the
        # ghost, derived from the imported per sample levels
        # by the same roastery.core builder the saved batch
        # route uses.
        # HUNT-745: ghost BT per sample, so the
        # playback events stage their bt.
        levels = [(pt['t'], pt.get('fan'), pt.get('heat'),
                   pt.get('bt')) for pt in points]
        # Phase boundaries for Tier 3 item 16 stage with the
        # ghost, from the imported document events.
        _ev = _dict_or(doc.get('events'))
        # HUNT-252 (polish round 37): the ghost drop time
        # came from the document totalSec, but for a
        # profile with no DROP stamp totalSec is the LAST
        # SAMPLE time (profile_to_batch), so a drop-less
        # recording staged a fabricated 'Background: Drop
        # now' playback event at its final sample and
        # wrote the phantom drop to BackgroundDropSec,
        # which detail_startup then trusted for the
        # drop-aligned similarity score, while the phase
        # staging below read the same document's events
        # and staged no drop. The ghost drop is the
        # stamped drop event or nothing (-1, the
        # set_background no-drop value).
        _drop_t = _finite_float(
            _dict_or(_ev.get('drop')).get('t'))
        # HUNT-840: the house 7200 s cap at the
        # staging door, the build_background_events
        # rule; a phantom drop past it staged into
        # BackgroundDropSec while the events capped.
        drop_sec = _drop_t if _drop_t is not None \
            and 0 <= _drop_t <= 7200 else -1.0
        # HUNT-759 (round 96): the document drop
        # temp is the Drop bt when the imported
        # series ends before the drop second.
        # HUNT-763: a playback cap refusal raises
        # here and the handler below names it in
        # the note and toast, staging nothing.
        events = core.build_background_events(
            levels, drop_sec,
            _dict_or(_ev.get('drop')).get('tempF'))
        # HUNT-682: event temps beside the seconds.
        core.stage_bg_phases(_dict_or(_ev.get('dryEnd')).get('t'),
                             _dict_or(_ev.get('fcStart')).get('t'),
                             _dict_or(_ev.get('drop')).get('t'),
                             _dict_or(_ev.get('dryEnd')).get('tempF'),
                             _dict_or(_ev.get('fcStart')).get('tempF'))
        system.tag.writeBlocking(
            [core.BACKGROUND_JSON, batches.BACKGROUND_LABEL,
             core.BACKGROUND_DROP_TAG, core.BACKGROUND_EVENTS_TAG],
            [system.util.jsonEncode(pairs),
             'File: ' + (f.name or 'profile.alog'),
             drop_sec,
             system.util.jsonEncode(events)])
        # HUNT-984: ghost main events stage too.
        core.stage_bg_main_events(_ev)
        # HUNT-800: the file's stored alarms stage
        # with its ghost, the batch route rule.
        core.stage_bg_alarms(doc, 'the background file')
        core.dash_bg_deviation()
        # Batch size from ghost: the profile charge
        # weight profile_to_batch put in the
        # document metadata, when the toggle is on
        # and no roast is in progress.
        core.apply_batch_size_from_bg(
            _dict_or(doc.get('metadata'))
            .get('ChargeWeightG'))
        core.build_overlays()
        core.update_analyzer()
        # HUNT-1001: staged detail redraws
        # against the new ghost.
        core._restage_selected_detail()
        note = 'Background staged from %s: %d samples. ' \
            'Nothing was saved to the log.' % (
                f.name or 'file', len(pairs))
        if doc.get('importCarryNote'):
            note += ' ' + doc['importCarryNote']
        core.show_toast(self, 'Background staged from %s'
                        % (f.name or 'file'), 'success')
    except:
        # HUNT-431 (polish round 61): bare except, the
        # import_upload rule; the staging writes tags,
        # whose faults surface as Java throwables
        # (HUNT-36) the old handler did not catch.
        import sys as _sys
        e = _sys.exc_info()[1]
        LOG.error('Artisan background staging failed: %s' % e)
        note = 'Background failed: %s' % e
        # Polish round 3 (HUNT-29): the failure path only wrote
        # the note line while the batch import handler toasts
        # its failures; toast here too, through the choke
        # point, so a bad file is equally visible either way.
        core.show_toast(self, note, 'error')
    try:
        self.view.custom.bgNote = note
    except Exception:
        pass
    return note


# ---------------------------------------------------------------- export

_ALOG_DEPTH_MAX = 100


def _alog_depth_guard(depth):
    # HUNT-959: a legacy document nested past
    # any real profile shape recursed the
    # export writers into a RecursionError
    # with no name and no toast. Every
    # recursive writer carries its depth and
    # refuses by name past the cap, a
    # ValueError the export door can show.
    if depth > _ALOG_DEPTH_MAX:
        raise ValueError(
            'This batch document is nested '
            'deeper than %d levels and cannot '
            'export as .alog. Nothing was '
            'written.' % _ALOG_DEPTH_MAX)


def _native(v, _depth=0):
    """Normalize Java values that can ride along in a decoded
    batch document (Double, Integer, Boolean, ArrayList) to the
    Python natives the encoders below branch on."""
    _alog_depth_guard(_depth)
    if isinstance(v, (java.lang.Double, java.lang.Float)):
        return float(v)
    if isinstance(v, java.lang.Number):
        return int(v)
    if isinstance(v, java.lang.Boolean):
        return bool(v)
    if isinstance(v, dict):
        return dict((k, _native(x, _depth + 1))
                    for k, x in v.items())
    if isinstance(v, (list, tuple, set)):
        # HUNT-929: a set in a legacy carried
        # value exports as a list in repr order,
        # never as its repr string.
        items = sorted(v, key=repr) \
            if isinstance(v, set) else v
        return [_native(x, _depth + 1)
                for x in items]
    if isinstance(v, basestring):
        return unicode(v)
    return v


def _py_float(x):
    """Format a float the way CPython repr does (shortest round
    trip digits, fixed notation for decimal exponents in
    (-4, 16], scientific outside). Java Double.toString supplies
    the shortest digits; only the notation differs."""
    # HUNT-929: a non-finite float never formats
    # as inf.0 or nan.0 (the literal and hash
    # writers null it before here; this guard is
    # the last resort, not a measurement).
    if x != x or x in (float('inf'), float('-inf')):
        return '0.0'
    if x == 0.0:
        return '-0.0' if str(x).startswith('-') else '0.0'
    s = java.lang.Double.toString(float(x))
    sign = ''
    if s.startswith('-'):
        sign, s = '-', s[1:]
    if 'E' in s:
        mant, exp = s.split('E')
        exp = int(exp)
    else:
        mant, exp = s, 0
    if '.' in mant:
        ip, fp = mant.split('.')
    else:
        ip, fp = mant, ''
    digits = (ip + fp).lstrip('0')
    k = exp - len(fp)
    while len(digits) > 1 and digits.endswith('0'):
        digits = digits[:-1]
        k += 1
    point = k + len(digits)
    if -4 < point <= 16:
        if point >= len(digits):
            out = digits + '0' * (point - len(digits)) + '.0'
        elif point > 0:
            out = digits[:point] + '.' + digits[point:]
        else:
            out = '0.' + '0' * (-point) + digits
    else:
        e = point - 1
        out = digits[0]
        if len(digits) > 1:
            out += '.' + digits[1:]
        out += 'e' + ('+' if e >= 0 else '-') + '%02d' % abs(e)
    return sign + out


def _u_escape(o):
    # HUNT-171 (polish round 23): the JSON canon form
    # (this feeds _json_escape, whose output Artisan
    # hashes after recomputing with CPython json.dumps).
    # A character above U+FFFF formatted with '\\u%04x'
    # produced FIVE hex digits (\u1f600 for U+1F600),
    # which is not a valid escape: readers take exactly
    # four digits, so the canon silently carried a
    # different BMP character plus a literal '0' and the
    # stored hash failed Artisan's recomputation.
    # json.dumps writes the UTF-16 surrogate pair; emit
    # the same. (_literal_str writes the file body and
    # uses the eight digit form instead.)
    if o > 0xFFFF:
        v = o - 0x10000
        return '\\u%04x\\u%04x' % (0xD800 + (v >> 10),
                                   0xDC00 + (v & 0x3FF))
    return '\\u%04x' % o


def _json_escape(s):
    # HUNT-162 (polish round 22): a backslash in the
    # source string must escape to two backslashes in
    # the JSON text; the backslash branch below
    # appended one, so any backslash in a text field
    # broke the export hash (Artisan recomputes over
    # CPython json.dumps, which emits two), made the
    # canonical string invalid JSON, and let sequences
    # like \t and \uXXXX in a note silently rewrite
    # themselves on reimport. _literal_str had the
    # same one backslash bug; there a trailing
    # backslash escaped the closing quote and made
    # the whole .alog file unparseable.
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == '\\':
            out.append('\\\\')
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        # HUNT-147 (polish round 20): CPython json.dumps,
        # which produces the string Artisan hashes, uses
        # the short escapes for backspace and form feed;
        # the \u0008 and \u000c forms hashed differently
        # and Artisan rejected the exported file.
        elif ch == '\b':
            out.append('\\b')
        elif ch == '\f':
            out.append('\\f')
        elif o < 0x20 or o > 0x7E:
            out.append(_u_escape(o))
        else:
            out.append(ch)
    return '"' + ''.join(out) + '"'


def _json_for_hash(data, _depth=0):
    """json.dumps with sort_keys, separators (',', ':') and
    ensure_ascii, over the int to float converted structure."""
    _alog_depth_guard(_depth)
    if data is None:
        return 'null'
    if isinstance(data, bool):
        return 'true' if data else 'false'
    if isinstance(data, float):
        # HUNT-929: the hash canon nulls a
        # non-finite float, matching the None
        # the literal writer puts in the file.
        if data != data or data in (
                float('inf'), float('-inf')):
            return 'null'
        return _py_float(data)
    if isinstance(data, (int, long)):
        return str(data)
    if isinstance(data, basestring):
        return _json_escape(data)
    if isinstance(data, (list, tuple, set)):
        return '[' + ','.join(
            _json_for_hash(v, _depth + 1)
            for v in data) + ']'
    if isinstance(data, dict):
        parts = []
        for k in sorted(data.keys()):
            parts.append(_json_escape(str(k)) + ':' +
                         _json_for_hash(
                             data[k], _depth + 1))
        return '{' + ','.join(parts) + '}'
    return _json_escape(str(data))


def _rec_int_to_float(data, _depth=0):
    """Artisan util.rec_int_to_float: every int (bools included,
    as in CPython) becomes a float, recursively."""
    _alog_depth_guard(_depth)
    if isinstance(data, bool):
        return 1.0 if data else 0.0
    if isinstance(data, (int, long)):
        # HUNT-941: belt and braces behind the
        # carry bound. A legacy huge long that
        # reached a stored document leaves as
        # itself instead of raising OverflowError
        # out of the export hash; normal ints
        # convert exactly as before, so the hash
        # canon is unchanged.
        try:
            return float(data)
        except OverflowError:
            return data
    if isinstance(data, dict):
        return dict((k, _rec_int_to_float(
            v, _depth + 1))
            for k, v in data.items())
    if isinstance(data, (list, tuple, set)):
        items = sorted(data, key=repr) \
            if isinstance(data, set) else data
        return [_rec_int_to_float(v, _depth + 1)
                for v in items]
    return data


def _profile_hash(profile):
    canon = _json_for_hash(_rec_int_to_float(_native(profile)))
    md = java.security.MessageDigest.getInstance('SHA-256')
    md.update(java.lang.String(canon).getBytes('UTF-8'))
    return ''.join('%02x' % (b & 0xff) for b in md.digest())


def _literal(data, _depth=0):
    """A Python literal for the .alog file: pure ASCII, single
    quoted strings, the exact structure ast.literal_eval reads
    back on the Artisan side."""
    _alog_depth_guard(_depth)
    if data is None:
        return 'None'
    if isinstance(data, bool):
        return 'True' if data else 'False'
    if isinstance(data, float):
        # HUNT-929: a non-finite float in a
        # legacy carry writes None, a literal
        # Artisan reads back, never inf.0.
        if data != data or data in (
                float('inf'), float('-inf')):
            return 'None'
        return _py_float(data)
    if isinstance(data, (int, long)):
        return str(data)
    if isinstance(data, basestring):
        return _literal_str(data)
    if isinstance(data, (list, tuple, set)):
        items = sorted(data, key=repr) \
            if isinstance(data, set) else data
        return '[' + ', '.join(
            _literal(v, _depth + 1)
            for v in items) + ']'
    if isinstance(data, dict):
        parts = []
        for k in sorted(data.keys(), key=lambda x: str(x)):
            parts.append(_literal_str(str(k)) + ': ' +
                         _literal(data[k],
                                  _depth + 1))
        return '{' + ', '.join(parts) + '}'
    return _literal_str(str(data))


def _literal_str(s):
    quote = "'"
    if "'" in s and '"' not in s:
        quote = '"'
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '\\':
            out.append('\\\\')
        elif ch == quote:
            out.append('\\' + quote)
        elif ch == '\n':
            out.append('\\n')
        elif ch == '\r':
            out.append('\\r')
        elif ch == '\t':
            out.append('\\t')
        elif o < 0x20 or o > 0x7E:
            # HUNT-171 (polish round 23): the file body
            # is a Python literal, where the astral form
            # is the eight digit escape; the surrogate
            # pair _u_escape writes for the JSON canon
            # would read back in CPython as two lone
            # surrogates, not the character.
            if o > 0xFFFF:
                out.append('\\U%08x' % o)
            else:
                out.append('\\u%04x' % o)
        else:
            out.append(ch)
    return quote + ''.join(out) + quote


def _nearest_index(timex, target):
    best, best_d = 0, None
    for i, v in enumerate(timex):
        d = abs(float(v) - target)
        if best_d is None or d < best_d:
            best, best_d = i, d
    return best


def _median_delta(timex):
    ds = [float(timex[i + 1]) - float(timex[i])
          for i in range(len(timex) - 1)
          if float(timex[i + 1]) > float(timex[i])]
    if not ds:
        return 3.0
    ds.sort()
    return ds[len(ds) // 2]


def _series_for(batch):
    ds = batches._run(batches.NQ_SERIES_SELECT,
                      {'batch_number': int(batch['batchNumber'])})
    rows = []
    for r in range(ds.rowCount):
        rows.append({'t': ds.getValueAt(r, 't_offset_sec'),
                     'bt': ds.getValueAt(r, 'bean_temp_f'),
                     'fan': ds.getValueAt(r, 'fan_level'),
                     'heat': ds.getValueAt(r, 'heat_level')})
    rows.sort(key=lambda row: row['t'])
    return rows


def _computed_for(profile, timex, temp1, temp2, ti, mode, doc):
    """Rebuild the derived cache in Artisan's own key shape:
    event times (elapsed since charge, except CHARGE_time which
    is the absolute timex), event BT/ET read from the exported
    arrays, phase times, turning point as the curve minimum
    between charge and dry end, and AUC as the trapezoid area
    above AUCbase from the turning point to drop."""
    c = {}
    # HUNT-139 (polish round 19): a batch with no curve
    # samples (every editor created batch, which has events
    # and phases but zero series rows) crashed here with
    # 'index out of range: 0', so its Export button simply
    # failed. With no samples every curve derived block
    # below no-ops on its own guards; only the weight and
    # volume block at the end has anything to write.
    t0 = float(timex[ti[0]]) if ti[0] is not None \
        and 0 <= ti[0] < len(timex) else 0.0
    names = ('CHARGE', 'DRY', 'FCs', 'FCe', 'SCs', 'SCe', 'DROP',
             'COOL')
    times = {}
    for slot in range(8):
        idx = ti[slot]
        if idx is None or idx < 0 or idx >= len(timex):
            continue
        if slot > 0 and idx == 0:
            continue
        elapsed = float(timex[idx]) - t0
        times[names[slot]] = elapsed
        c[names[slot] + '_time'] = elapsed if slot > 0 \
            else float(timex[idx])
        if idx < len(temp2) and _proper(temp2[idx]):
            c[names[slot] + '_BT'] = float(temp2[idx])
        if idx < len(temp1) and _proper(temp1[idx]):
            c[names[slot] + '_ET'] = float(temp1[idx])
    if 'DRY' in times and 'CHARGE' in times:
        c['dryphasetime'] = times['DRY']
    if 'FCs' in times and 'DRY' in times:
        c['midphasetime'] = times['FCs'] - times['DRY']
    if 'DROP' in times and 'FCs' in times:
        c['finishphasetime'] = times['DROP'] - times['FCs']
    if 'COOL' in times and 'DROP' in times:
        c['coolphasetime'] = times['COOL'] - times['DROP']
    if 'DROP' in times:
        c['totaltime'] = times['DROP']
    # HUNT-612 (round 83): the export keeps
    # rescanning the curve for the turning point and
    # ignores a BatchEdit TP correction stored on
    # the document. Artisan parity: Artisan computes
    # TP from the curve on load, so the .alog
    # computed block must describe the curve Artisan
    # will read, not the correction.
    # HUNT-81: the turning point scan used to need a Dry End
    # stamp (it scanned charge to the dry index), so a batch
    # with a real dip but no Dry End event exported no TP at
    # all and its AUC started at charge. Artisan findTPint
    # needs no Dry End: it scans charge to DROP, capped at FC
    # Start when one is stamped. Mirror that here: the cap is
    # the FC Start index when set, else the drop index, else
    # the end of the curve. HUNT-89: the scan used a strict
    # less-than, keeping the EARLIEST sample holding the
    # minimum, but Artisan findTPint scans backward with a
    # strict less-than, so the LATEST tied sample wins there.
    # The forward scan now uses less-than-or-equal, which
    # keeps the latest tied sample, matching findTPint; on a
    # flat-bottomed curve (common in imported .alog files,
    # whose temps are often 0.1 F quantized) the old form
    # exported a TP_time a few seconds early and started the
    # AUC at the wrong sample.
    tp_idx = None
    if ti[0] is not None and ti[0] >= 0 and len(temp2) > 0:
        lo = int(ti[0])
        hi = len(temp2)
        if len(ti) > 6 and ti[6]:
            hi = min(hi, int(ti[6]))
        if len(ti) > 2 and ti[2]:
            hi = min(hi, int(ti[2]))
        best = None
        for i in range(lo, hi):
            if _proper(temp2[i]) and (best is None
                                      or temp2[i] <= temp2[best]):
                best = i
        tp_idx = best
    if tp_idx is not None:
        c['TP_idx'] = tp_idx
        c['TP_time'] = float(timex[tp_idx]) - t0
        c['TP_BT'] = float(temp2[tp_idx])
        if tp_idx < len(temp1) and _proper(temp1[tp_idx]):
            c['TP_ET'] = float(temp1[tp_idx])
    # HUNT-88: the AUC settings come from the saved batch's
    # aucDetail (begin, fixed base, from-event flag), falling
    # back to the old TP / 212 F defaults when the document
    # has none (seeded batches carry no aucDetail, so their
    # exports keep the same AUC and base and only the flag
    # changes, from the wrong 1 to 0). Artisan
    # computedProfileInformation writes AUCbegin in its own
    # spelling ('CHARGE', 'TP', 'DE', 'FCs'), AUCbase in mode
    # units (the BT at the begin event when the flag is set,
    # else the fixed base), and AUCfromeventflag as the flag
    # itself. The integral starts at the begin index, not
    # always at the turning point.
    detail = _dict_or(doc.get('aucDetail'))
    begin_name = detail.get('begin') or 'TP'
    from_event = bool(detail.get('fromEvent'))
    if begin_name == 'Charge':
        begin_idx = int(ti[0]) if ti[0] is not None \
            and ti[0] >= 0 else 0
        begin_key = 'CHARGE'
    elif begin_name == 'Dry End':
        begin_idx = int(ti[1]) if len(ti) > 1 and ti[1] else None
        begin_key = 'DE'
    elif begin_name == 'FC Start':
        begin_idx = int(ti[2]) if len(ti) > 2 and ti[2] else None
        begin_key = 'FCs'
    else:
        begin_idx = tp_idx
        begin_key = 'TP'
    if begin_idx is None:
        # Artisan profileAUC falls back to index 0 when the
        # begin event has not happened; the first sample is
        # the charge sample on a Roastery curve.
        begin_idx = int(ti[0]) if ti[0] is not None \
            and ti[0] >= 0 else 0
    if (from_event and begin_idx < len(temp2)
            and _proper(temp2[begin_idx])):
        base = float(temp2[begin_idx])
    elif _finite_float(detail.get('baseF')) is not None:
        # HUNT-219 (polish round 32): the stored baseF
        # reads through _finite_float; a junk string or
        # list raised out of the bare float() and killed
        # the whole .alog export, while _phase_analysis
        # reads the same value through its finite coercion
        # and the CSV and HTML exports rendered the batch
        # fine. An unreadable base reads as absent and
        # the fixed default below applies.
        base = _from_f(_finite_float(detail['baseF']), mode)
    else:
        base = 212.0 if mode == 'F' else 100.0
    c['AUCbase'] = base
    c['AUCbegin'] = begin_key
    c['AUCfromeventflag'] = 1 if from_event else 0
    start = begin_idx
    end = int(ti[6]) if len(ti) > 6 and ti[6] else len(temp2) - 1
    # HUNT-79: the loop below integrates in the profile mode
    # units (F when mode is F), but Artisan's AUC is always
    # in C-min: calcAUC converts the temps to C first and ts()
    # is documented "always in C", and the comparator reads
    # this cached value and labels it C*min. A Fahrenheit
    # integral overstates it by 9/5, so convert on export
    # when the mode is F. The base stays in mode units, as
    # Artisan writes it.
    def _auc_int(a, b):
        """Trapezoid area above base in C-min (the main
        AUC shape, reused for the per-phase AUCs and
        total_ts_BT below).
        HUNT-253 (polish round 37): the segments are
        Artisan's. ts(start, end) sums calcAUC(i) for i
        in range(start, end), and calcAUC(i) integrates
        the segment ENDING at i, (i-1, i), so the window
        is [timex[a-1], timex[b-1]]: it includes the
        segment ending at the begin sample and excludes
        the one ending at the end sample. This helper
        integrated [timex[a], timex[b]] instead, running
        every exported AUC high by the end segment minus
        the begin segment (506 against Artisan's 501 on
        the probe curve). The HUNT-62 exact integral
        settlement covers the LIVE and DOCUMENT AUCs
        (core.auc_between, batches.curve_auc); this
        computed block is the Artisan facing cache its
        HUNT-91 note promises follows Artisan exactly,
        and Artisan's comparator and HTML report read
        these cached values as-is."""
        tot = 0.0
        for i in range(a, min(b, len(temp2))):
            j = i - 1
            if j < 0:
                continue
            if not (_proper(temp2[j]) and _proper(temp2[j + 1])):
                continue
            dt_min = (float(timex[j + 1])
                      - float(timex[j])) / 60.0
            if dt_min <= 0:
                continue
            # HUNT-916: exact clipped segment in
            # mode units, the core.auc_segment math
            # copied local because suites extract
            # _computed_for alone.
            _a = float(temp2[j]) - base
            _b = float(temp2[j + 1]) - base
            if _a > 0 and _b > 0:
                tot += (_a + _b) / 2.0 * dt_min
            elif _a > 0:
                tot += _a * _a / (2.0 * (_a - _b)) \
                    * dt_min
            elif _b > 0:
                tot += _b * _b / (2.0 * (_b - _a)) \
                    * dt_min
        if mode == 'F':
            tot = tot * 5.0 / 9.0
        return int(round(tot))

    c['AUC'] = _auc_int(start, end)
    # HUNT-91: the phase RoRs, delta temps, total RoR, FCs
    # RoR, per-phase AUCs and total_ts_BT that
    # computedProfileInformation writes and the export
    # omitted. All follow Artisan exactly: the phase RoRs are
    # Artisan RoR() (the DRY phase measured from the greens
    # temp when one is recorded, else from the turning
    # point), the block is written only when the TP and Dry
    # End indices are both past the first sample (Artisan
    # gates on TP_time_idx and DRY_time_idx being truthy),
    # total_ror is the TP to DROP slope, fcs_ror is the RoR
    # series value at the FC Start sample (the stored
    # phaseAnalysis value, converted to mode units for C
    # mode), and the phase AUCs are ts() ranges above the
    # same base as the main AUC. A phase AUC is written only
    # when both of its bounding events are stamped; Artisan
    # falls back to the DROP end when one is missing, which
    # would mislabel a charge to drop area as a phase area.
    dry_idx = int(ti[1]) if len(ti) > 1 and ti[1] else None
    fc_idx = int(ti[2]) if len(ti) > 2 and ti[2] else None
    drop_idx = int(ti[6]) if len(ti) > 6 and ti[6] else None
    charge_idx = int(ti[0]) if ti[0] is not None \
        and ti[0] >= 0 else 0
    if tp_idx and dry_idx:
        dry_temp = float(temp2[dry_idx]) \
            if _proper(temp2[dry_idx]) else None
        greens = 0.0
        # HUNT-772: the computed block takes the
        # live temp gate (bool absent, 0 to 700 F)
        # like the saved phase table; a stored
        # 5000 greens exported an absurd dry RoR
        # while every other surface read the TP
        # fallback.
        _gf_raw = _dict_or(doc.get('metadata')).get(
            'GreensTempF')
        _gf = _num(_gf_raw)
        if _gf and not isinstance(_gf_raw, bool) \
                and 0 < _gf <= 700.0:
            greens = _from_f(_gf, mode)
        rc1 = rc2 = rc3 = 0.0
        dt1 = dt2 = dt3 = -1.0
        if dry_temp is not None and greens > 0:
            lp = greens
            div = float(timex[dry_idx]) - float(timex[charge_idx])
        elif (dry_temp is not None and dry_idx
              and tp_idx is not None
              and -1 < tp_idx < dry_idx < len(temp2)):
            lp = float(temp2[tp_idx])
            div = float(timex[dry_idx]) - float(timex[tp_idx])
        else:
            lp = None
            div = 0.0
        if (dry_temp is not None and lp is not None and div != 0
                and _proper(dry_temp)):
            rc1 = (dry_temp - lp) / div * 60.0
            dt1 = dry_temp - lp
        if fc_idx:
            fc_temp = float(temp2[fc_idx]) \
                if _proper(temp2[fc_idx]) else None
            mid_time = float(timex[fc_idx]) - float(timex[dry_idx])
            if (dry_temp is not None and fc_temp is not None
                    and mid_time):
                rc2 = (fc_temp - dry_temp) / mid_time * 60.0
                dt2 = fc_temp - dry_temp
            if drop_idx:
                drop_temp = float(temp2[drop_idx]) \
                    if _proper(temp2[drop_idx]) else None
                fin_time = float(timex[drop_idx]) \
                    - float(timex[fc_idx])
                if (drop_temp is not None and fc_temp is not None
                        and fin_time):
                    rc3 = (drop_temp - fc_temp) / fin_time * 60.0
                    dt3 = drop_temp - fc_temp
        c['dry_phase_ror'] = round(rc1, 1)
        c['mid_phase_ror'] = round(rc2, 1)
        c['finish_phase_ror'] = round(rc3, 1)
        if dt1 != -1:
            c['dry_phase_delta_temp'] = round(dt1, 1)
        if dt2 != -1:
            c['mid_phase_delta_temp'] = round(dt2, 1)
        if dt3 != -1:
            c['finish_phase_delta_temp'] = round(dt3, 1)
        if (drop_idx is not None and tp_idx is not None
                and _proper(temp2[drop_idx])
                and _proper(temp2[tp_idx])
                and float(timex[drop_idx]) != float(timex[tp_idx])):
            c['total_ror'] = round(
                (float(temp2[drop_idx]) - float(temp2[tp_idx]))
                / (float(timex[drop_idx]) - float(timex[tp_idx]))
                * 60.0, 1)
        if fc_idx:
            _pa = _dict_or(doc.get('phaseAnalysis'))
            # HUNT-233 (polish round 34): the fcsRorFMin read
            # converts through _finite_float like the
            # aucDetail base (HUNT-219) one member over; the
            # bare float() raised on a junk stored value
            # ('abc', a list) and killed the batch's .alog
            # export. An unreadable value omits fcs_ror, the
            # way an absent one already does.
            _fcs = _finite_float(_pa.get('fcsRorFMin'))
            if _fcs is not None:
                if mode == 'C':
                    _fcs = _fcs * 5.0 / 9.0
                c['fcs_ror'] = round(_fcs, 1)
    # HUNT-256 (polish round 38): the dry phase AUC's own
    # bounding events are Charge and Dry End. Artisan's
    # computedProfileInformation computes it as
    # ts(timeindex[0], DRY_time_idx) in its own try block,
    # independent of FC Start, but the shared gate also
    # required fc_idx, so a roast that stamped Dry End
    # and Drop but missed FC Start exported no dry AUC
    # at all. The dry write now gates on dry_idx alone;
    # the mid write keeps both bounds (the HUNT-91 rule:
    # a phase whose own bounding event is missing is
    # omitted, since Artisan's ts() would fall back to
    # the DROP end and mislabel the area).
    if dry_idx:
        c['dry_phase_AUC'] = _auc_int(charge_idx, dry_idx)
    if dry_idx and fc_idx:
        c['mid_phase_AUC'] = _auc_int(dry_idx, fc_idx)
    if fc_idx and drop_idx:
        c['finish_phase_AUC'] = _auc_int(fc_idx, drop_idx)
    if drop_idx:
        c['total_ts_BT'] = _auc_int(charge_idx, drop_idx)
    meta = _dict_or(doc.get('metadata'))
    # HUNT-980: the computed cache takes the
    # loss_yield_density guards. Junk stored
    # metadata (ChargeWeightG 1e308, reachable
    # through backup restore) fabricated inf and
    # absurd loss, yield and density figures
    # Artisan then reads as-is. Amounts cap at
    # the house caps; an over-cap amount reads
    # absent, so its figures omit instead.
    def _amt(key, hi):
        v = meta.get(key)
        if isinstance(v, bool) \
                or type(v).__name__ in ('str', 'unicode'):
            return 0.0
        f = _num(v)
        return f if 0 <= f <= hi else 0.0
    win = _amt('ChargeWeightG', 100000.0)
    wout = _amt('WeightOutG', 100000.0)
    defects = _amt('DefectsWeightG', 100000.0)
    wl = batches._weight_loss(win, wout) \
        if win > 0 and wout > 0 else 0.0
    if win > 0 and wout > 0:
        c['weightin'] = win
        c['weightout'] = wout
        # HUNT-79: the weight block wrote Artisan's keys with
        # the wrong math. weight_loss did the raw arithmetic,
        # so a roasted weight over the green weight read
        # negative (Artisan weight_loss returns 0 there, and
        # the comparator shows this cached value as-is).
        # total_yield was a percent (wout * 100 / win) where
        # Artisan writes grams (weight out minus defects:
        # computedProfileInformation, main.py:16889). And
        # total_loss just copied weight_loss, ignoring the
        # defects loss Artisan adds in (main.py:13317 and
        # 16890: total_loss is weight_loss over the yield
        # weight, res = wout - defects). All three now use
        # batches._weight_loss, the guarded Artisan shape,
        # and roast_defects_loss is written with them.
        if wl:
            c['weight_loss'] = round(wl, 1)
        res = wout - defects
        dl = batches._weight_loss(wout, res) \
            if 0 < defects < wout else 0.0
        if dl:
            c['roast_defects_loss'] = round(dl, 1)
        # HUNT-980: yield and total loss only on
        # the loss_yield_density shape (out no
        # larger than charge, positive yield).
        if wout <= win and res > 0:
            c['total_yield'] = round(res, 1)
            tl = batches._weight_loss(win, res)
            if tl:
                c['total_loss'] = round(tl, 1)
    # HUNT-91: the remaining computedProfileInformation keys
    # the export omitted (round 11 noted the gap). Volume in
    # liters and defects weight in grams are written always,
    # as Artisan writes them (0.0 when absent); densities in
    # g/L at 1 decimal when their inputs exist; volume_gain
    # from the guarded volume increase; moisture_loss as
    # Artisan's raw greens minus roasted subtraction when
    # both are recorded (the computed-block side keeps the raw
    # value; the HUNT-73 clamping is the dialog side, on
    # BatchDetail); organic_loss as weight_loss minus
    # moisture_loss when weight_loss is nonzero; set_density
    # from the stored DensityGL (the profile 'density' list
    # ratio in g/L).
    vin = _amt('VolumeInMl', 1000000.0)
    vout = _amt('VolumeOutMl', 1000000.0)
    c['volumein'] = round(vin / 1000.0, 4)
    c['volumeout'] = round(vout / 1000.0, 4)
    c['roast_defects_weight'] = round(defects, 1)
    # HUNT-980: density only inside the form
    # band; a near-zero volume stored inf.
    if vin > 0 and win > 0:
        _gd = win / (vin / 1000.0)
        if _gd == _gd and _gd not in (
                float('inf'), float('-inf')) \
                and _gd <= 2000.0:
            c['green_density'] = round(_gd, 1)
    if vout > 0 and wout > 0:
        _rd = wout / (vout / 1000.0)
        if _rd == _rd and _rd not in (
                float('inf'), float('-inf')) \
                and _rd <= 2000.0:
            c['roasted_density'] = round(_rd, 1)
    vg = batches._volume_increase(vin, vout)
    if 0 < vg <= 1000.0:
        c['volume_gain'] = round(vg, 1)
    gmoist = _amt('MoisturePct', 100.0)
    rmoist = _amt('RoastedMoisturePct', 100.0)
    if gmoist and rmoist:
        ml = gmoist - rmoist
        c['moisture_loss'] = round(ml, 1)
        if wl:
            c['organic_loss'] = round(wl - ml, 1)
    dens = _amt('DensityGL', 2000.0)
    if dens > 0:
        c['set_density'] = round(dens, 1)
    return c


def batch_to_profile(batch):
    """Rebuild the Artisan profile dict for a stored batch. The
    imported artisan subdocument is carried verbatim wherever the
    batch still matches it; structural keys always come from the
    current document, so editor changes are honored."""
    doc = batch['document']
    # HUNT-206 (polish round 29): every stored member
    # reads through _dict_or, the pass the batches
    # consumers of the same document got in HUNT-197
    # and HUNT-198; a string or list member used to
    # raise AttributeError on the .get reads below and
    # kill the .alog export for the whole batch.
    sub = _dict_or(doc.get('artisan'))
    curves = _dict_or(sub.get('curves'))
    sevents = _dict_or(sub.get('events'))
    display = _dict_or(sub.get('display'))
    settings = _dict_or(sub.get('settings'))
    events = _dict_or(doc.get('events'))
    meta = _dict_or(doc.get('metadata'))
    # HUNT-1005: top level amounts take the
    # computed block's _amt caps (HUNT-980).
    # The computed figures capped a 1e308
    # charge weight while profile weight,
    # density, volume, moisture, ambient,
    # roaster size, color and bean size wrote
    # it verbatim for Artisan to read as-is.
    # An over-cap, negative, bool or string
    # amount reads absent (0), the computed
    # rule; ambient and greens temps keep
    # their signed form ranges.
    def _amt(key, hi):
        v = meta.get(key)
        if isinstance(v, bool) \
                or type(v).__name__ in ('str',
                                        'unicode'):
            return 0.0
        f = _num(v)
        return f if 0 <= f <= hi else 0.0
    def _amt_range(key, lo, hi):
        v = meta.get(key)
        if isinstance(v, bool) \
                or type(v).__name__ in ('str',
                                        'unicode'):
            return None
        f = _finite_float(v)
        if f is None or not lo <= f <= hi:
            return None
        return f

    profile = {}
    for k, v in settings.items():
        if k in ('weightRaw', 'computedImported'):
            continue
        profile[k] = v
    for k, v in display.items():
        if k != 'phasesRaw':
            profile[k] = v
    for k in CURVE_KEYS:
        if k in curves:
            profile[k] = curves[k]
    for k in EVENT_KEYS:
        if k in sevents:
            profile[k] = sevents[k]

    # HUNT-1005: mode gates C or F, else F,
    # the import rule (HUNT-812); a junk
    # stored mode exported verbatim and
    # Artisan read the temps in a unit
    # nobody wrote.
    mode = curves.get('mode') \
        if curves.get('mode') in ('C', 'F') \
        else 'F'
    # HUNT-240 (polish round 35): the carried arrays
    # read through _list_or; HUNT-196 cleaned the
    # values inside them, but a scalar timex or temp2
    # (5, not [5]) still raised in the comprehension
    # below and in the len() reads, killing the
    # export. A non-list reads as no carried curve,
    # and the series rows below become the curve, the
    # function's existing fallback.
    raw_timex = _list_or(curves.get('timex'))
    _raw2 = _list_or(curves.get('temp2'))
    _raw1 = _list_or(curves.get('temp1'))
    # HUNT-196 (polish round 27): the carried arrays are
    # cleaned on read, the way the import cleans them, so
    # a document stored before the import side fix (or
    # written by a foreign tool) cannot crash the export:
    # an unreadable time sample drops out with its temps,
    # an unreadable temp reads as -1.0 (Artisan's missing
    # marker), and the charge index remaps onto the
    # surviving samples. When nothing survives, the
    # series rows below are the curve, as for a batch
    # that never carried one.
    _ct = [_finite_float(v) for v in raw_timex] \
        if raw_timex and _raw2 else []
    _keep = [i for i in range(len(_ct))
             if _ct[i] is not None]
    if _keep:
        timex = [_ct[i] for i in _keep]
        temp2 = [_carried_temp(_raw2[i]) if i < len(_raw2)
                 else -1.0 for i in _keep]
        temp1 = [_carried_temp(_raw1[i]) if i < len(_raw1)
                 else -1.0 for i in _keep]
        _cif = _finite_float(curves.get('chargeIndex'))
        if _cif is None or int(_cif) < 0 \
                or int(_cif) >= len(raw_timex) \
                or _ct[int(_cif)] is None:
            ci = 0
        else:
            ci = _keep.index(int(_cif))
        t0 = float(timex[ci])
    else:
        rows = _series_for(batch)
        # HUNT-270/271/272 (polish round 41): the
        # fallback converted the stored rows bare, so
        # one NULL temp raised TypeError out of the
        # export, a NaN temp exported as the invalid
        # token 'NaN.0' (a file nothing can parse,
        # Roastery's own reader included, with the
        # stored hash computed over the same invalid
        # canon), and an Infinity temp raised
        # OverflowError in the computed path. A row
        # whose time or temp does not read as a finite
        # number costs its sample, the HUNT-235
        # insert-side rule applied on read; the
        # surviving rows are the curve, the way every
        # sibling consumer (_detail_points,
        # _compare_points) already reads them.
        _pts = [(_finite_float(r['t']),
                 _finite_float(r['bt'])) for r in rows]
        # HUNT-310 (polish round 47): the band half of
        # the rule joins the finite half here: a finite
        # but impossible temp (a -500 F glitch sample)
        # exported verbatim and the computed block took
        # it as the turning point, poisoning the AUC
        # base with it. Out of band costs its sample,
        # the way the import band (HUNT-182) treats it.
        _pts = [p for p in _pts
                if p[0] is not None and p[1] is not None
                and 0.0 <= p[1] <= 700.0]
        timex = [p[0] for p in _pts]
        temp2 = [p[1] for p in _pts]
        temp1 = [-1.0] * len(_pts)
        # HUNT-364 (polish round 52): the stored series
        # starts at the first captured bean temp change,
        # which can be after Charge, and can end before
        # the Drop sample. Exporting those rows bare made
        # Artisan's computed block rebase every event to
        # the first and last samples (a 23 s roast whose
        # samples ran 2 to 22 exported CHARGE at 2.0,
        # DROP at 20.0 and the charge temp as the first
        # sample's 391.1 instead of the stamped 392.0).
        # The document's stamped Charge and Drop are
        # samples of the curve by definition, so the
        # fallback curve carries them as its endpoints
        # whenever the rows do not already reach them.
        if timex:
            _cev = _dict_or(events.get('charge'))
            _ctemp = _finite_float(_cev.get('tempF'))
            if timex[0] > 0.0 and _ctemp is not None:
                timex.insert(0, 0.0)
                temp2.insert(0, _ctemp)
                temp1.insert(0, -1.0)
            _dev = _dict_or(events.get('drop'))
            _dt = _finite_float(_dev.get('t'))
            _dtemp = _finite_float(_dev.get('tempF'))
            if _dt is not None and _dtemp is not None \
                    and timex[-1] < _dt:
                timex.append(_dt)
                temp2.append(_dtemp)
                temp1.append(-1.0)
        ci = 0
        t0 = 0.0
    profile['mode'] = mode
    profile['timex'] = timex
    profile['temp1'] = temp1
    profile['temp2'] = temp2
    # HUNT-1005: samplinginterval gates
    # finite positive, else the median delta;
    # 'junk' and -5 exported verbatim.
    _si = _finite_float(
        curves.get('samplinginterval'))
    profile['samplinginterval'] = _si \
        if _si is not None and _si > 0 \
        else _median_delta(timex)

    # HUNT-148 (polish round 20): with no curve there is
    # no sample for any event to index, but _nearest_index
    # on an empty timex returns 0 for every slot, so the
    # export asserted all eight events at sample 0 of a
    # curve that does not exist. The index writes run only
    # when a curve exists; without one the timeindex keeps
    # the unstamped convention above.
    ti = [-1, 0, 0, 0, 0, 0, 0, 0]
    if timex:
        ti[0] = int(ci)
        for slot in range(1, 7):
            ev = _dict_or(events.get(SLOT_DOC[slot]))
            # HUNT-215 (polish round 31): the event time
            # reads through _finite_float; a junk string
            # time raised ValueError out of float() and
            # killed the whole .alog export. An unreadable
            # time is an unstamped event (the HUNT-193
            # rule), the way every sibling consumer reads
            # it since rounds 27 to 30.
            _et = _finite_float(ev.get('t')) if ev else None
            if _et is not None:
                ti[slot] = _nearest_index(timex, t0 + _et)
        cool_sec = _finite_float(sevents.get('coolEndSec'))
        if cool_sec is not None:
            ti[7] = _nearest_index(timex, t0 + cool_sec)
    profile['timeindex'] = ti

    # HUNT-241 (polish round 35): the four carried
    # special event arrays read through _list_or
    # before the list() copies; a scalar raised
    # 'int' object is not iterable, and a string
    # ('abc') silently exported as ['a', 'b', 'c']
    # beside type and value arrays of a different
    # length. A non-list reads as absent, and the
    # fanHeatTrace rebuild below runs instead.
    raw_spec = _list_or(sevents.get('specialevents'))
    if raw_spec and raw_timex:
        profile['specialevents'] = list(raw_spec)
        profile['specialeventstype'] = list(
            _list_or(sevents.get('specialeventstype')))
        profile['specialeventsvalue'] = list(
            _list_or(sevents.get('specialeventsvalue')))
        profile['specialeventsStrings'] = list(
            _list_or(sevents.get('specialeventsStrings')))
        if 'etypes' not in profile:
            profile['etypes'] = list(ALT_ETYPES)
    else:
        etypes = list(ALT_ETYPES)
        profile['etypes'] = etypes
        if 'default_etypes' not in profile:
            profile['default_etypes'] = list(DEFAULT_ETYPES)
            profile['default_etypes_set'] = 0
        if 'eventsliderunits' not in profile:
            profile['eventsliderunits'] = ['%', '%', '%', '%']
        spec, stys, svals, sstrs = [], [], [], []
        prev = None
        for entry in _list_or(doc.get('fanHeatTrace')):
            if not isinstance(entry, dict):
                continue
            # HUNT-215: the trace time reads through
            # _finite_float too; an unreadable one skips
            # the entry instead of raising out of the
            # export.
            t = _finite_float(entry.get('t'))
            if t is None:
                continue
            idx = _nearest_index(timex, t0 + t)
            for name, typ in (('fan', 0), ('heat', 3)):
                # HUNT-225 (polish round 33): the level
                # reads through _finite_float like the
                # entry time above; _pct_from_level
                # converted it with a bare float(), so a
                # junk level ('abc', a list) raised and
                # killed the whole export. An unreadable
                # level skips that entry's fan or heat
                # event, the HUNT-215 rule for times.
                lvl = _finite_float(entry.get(name))
                # HUNT-841: levels are 1 to 9
                # house-wide; an out of band stored
                # level exported -12.5 percent or
                # 1237.5 percent strings. It skips
                # like an unreadable level instead
                # of inventing a percent.
                if lvl is None or not 1 <= lvl <= 9:
                    continue
                if prev is not None and prev is not entry \
                        and _finite_float(prev.get(name)) == lvl:
                    continue
                pct = _pct_from_level(lvl)
                spec.append(idx)
                stys.append(typ)
                svals.append(_internal_from_pct(pct))
                sstrs.append('%g%%' % pct)
            prev = entry
        order = sorted(range(len(spec)), key=lambda j: spec[j])
        profile['specialevents'] = [spec[j] for j in order]
        profile['specialeventstype'] = [stys[j] for j in order]
        profile['specialeventsvalue'] = [svals[j] for j in order]
        profile['specialeventsStrings'] = [sstrs[j] for j in order]

    # HUNT-220 (polish round 32): the dry end and FC
    # temps read through _finite_float before they are
    # rounded into the phases array; a junk string or
    # list temp was truthy, so round() raised TypeError
    # and killed the whole .alog export, the temp
    # sibling of the HUNT-215 time fix on this same
    # export. An unreadable temp reads as unstamped (a
    # stored 0 is a missing temp, the _proper rule) and
    # the branch defaults below apply, the way
    # _phase_analysis and detail_startup read them.
    dry_t = _finite_float(
        _dict_or(events.get('dryEnd')).get('tempF'))
    fc_t = _finite_float(
        _dict_or(events.get('fcStart')).get('tempF'))
    if mode == 'F':
        dry_p = int(round(dry_t)) if dry_t else None
        fc_p = int(round(fc_t)) if fc_t else None
    else:
        dry_p = int(round(_from_f(dry_t, 'C'))) if dry_t \
            else None
        fc_p = int(round(_from_f(fc_t, 'C'))) if fc_t \
            else None
    raw_phases = _list_or(display.get('phasesRaw'))
    if raw_phases:
        profile['phases'] = list(raw_phases)
        # HUNT-221 (polish round 32): the imported phases
        # were carried back verbatim, so an editor change
        # to the dry end or FC temp exported the imported
        # file's stale phase temps while the document and
        # the computed block in the same file carried the
        # edit (the HUNT-114/142 staleness class, one
        # member later). Artisan derives phases[1] and
        # phases[2] from the BT at the DRY and FCs indices
        # whenever an event is restamped or moved; rebuild
        # those two entries from the current document
        # temps. Indices 0 and 3 are not editor changeable
        # and stay as imported, and an untouched import
        # rebuilds to the values it carried in.
        if dry_p is not None and len(profile['phases']) > 1:
            profile['phases'][1] = dry_p
        if fc_p is not None and len(profile['phases']) > 2:
            profile['phases'][2] = fc_p
    else:
        # HUNT-101: the C mode branch used to write the dry
        # and FC temps in F (the document stores every temp
        # in F) into a profile whose mode is C, so an imported
        # C mode batch without phasesRaw exported phases of
        # [100, 300, 390, 230] where Artisan expects about
        # [100, 150, 200, 230]. The event temps convert to
        # mode units here, like every other temp this
        # function writes; the F branch is unchanged.
        if mode == 'F':
            profile['phases'] = [212, dry_p if dry_p is not None
                                 else 300,
                                 fc_p if fc_p is not None
                                 else 390, 450]
        else:
            profile['phases'] = [100, dry_p if dry_p is not None
                                 else 150,
                                 fc_p if fc_p is not None
                                 else 200, 230]

    # HUNT-142 (polish round 20): the HUNT-138 pop first
    # fix covered moisture_greens, operator and
    # roastery_meta, but every other metadata owned key
    # the _classify copy above carries verbatim had the
    # same trap: the writes below are conditional (only
    # when the edited value is positive or non-empty), so
    # clearing one of these fields in the editor left the
    # imported value sitting in the profile and the
    # export resurrected it (a cleared defects weight of
    # 0 exported as the old 12.0 while the computed block
    # in the same file wrote 0.0). Pop them all first;
    # the conditional writes re-add exactly what the
    # current metadata carries.
    for _k in ('volume', 'defects_weight', 'density',
               'density_roasted', 'beansize_min',
               'beansize_max', 'whole_color', 'ground_color',
               'color_system', 'ambientTemp',
               'ambient_humidity', 'ambient_pressure',
               'moisture_roasted', 'greens_temp',
               'roastingnotes', 'cuppingnotes'):
        profile.pop(_k, None)
    # HUNT-114 (polish round 16): the imported weight list
    # (settings weightRaw) used to be written back verbatim,
    # silently discarding editor changes to ChargeWeightG and
    # WeightOutG, while the computed block in the same file
    # used the edited values. The metadata is the current
    # truth, as it already was for batches never imported.
    profile['weight'] = [_amt('ChargeWeightG', 100000.0),
                         _amt('WeightOutG', 100000.0),
                         'g']
    # Same staleness for the imported density list, which the
    # settings copy above carries verbatim: rebuild it from
    # the stored DensityGL (a 1 litre list at that many grams
    # is exactly that density in g/L) when one is recorded.
    if _amt('DensityGL', 2000.0) > 0:
        profile['density'] = [
            _amt('DensityGL', 2000.0), 'g',
            1000.0, 'ml']
    # HUNT-227 (polish round 33): the metadata text
    # members on this export read through _text, the
    # rule HUNT-217 gave the import side; str() and the
    # verbatim carries below wrote a stored container
    # into the file as its Python repr (roastertype
    # "['French Press']", operator "{u'name': 'Op'}"),
    # which a reimport then read back as literal junk
    # text. A non-string member exports as absent.
    if 'RoasterType' in meta:
        profile['roastertype'] = _text(meta.get('RoasterType'))
    if 'RoasterSizeKg' in meta:
        profile['roastersize'] = _amt(
            'RoasterSizeKg', 100.0)
    if 'RoasterHeating' in meta:
        profile['roasterheating'] = int(_num(
            meta.get('RoasterHeating')))
    if 'Organization' in meta:
        profile['organization'] = _text(
            meta.get('Organization'))
    for member, key in DEFECT_FIELDS:
        if member in meta:
            profile[key] = bool(meta.get(member))
    volume_in = _amt('VolumeInMl', 1000000.0)
    volume_out = _amt('VolumeOutMl', 1000000.0)
    if volume_in > 0 or volume_out > 0:
        profile['volume'] = [volume_in, volume_out, 'ml']
    if _amt('DefectsWeightG', 100000.0) > 0:
        profile['defects_weight'] = _amt(
            'DefectsWeightG', 100000.0)
    # HUNT-156 (polish round 21): density_roasted used to
    # be rebuilt from the batch volume fields and written
    # only when a volume out was recorded, so the roasted
    # density Artisan stores as its own list was silently
    # replaced by the volume out (680 g/L round tripped as
    # 283.33) or dropped entirely when no volume was
    # recorded. Rebuild it from the stored density itself,
    # the same 1 litre list the green density export above
    # uses, gated only on the density being recorded.
    if _amt('RoastedDensityGL', 2000.0) > 0:
        profile['density_roasted'] = [
            _amt('RoastedDensityGL', 2000.0),
            'g', 1000.0, 'ml']
    if _amt('BeanSizeMinMm', 30.0) > 0:
        profile['beansize_min'] = str(int(round(
            _amt('BeanSizeMinMm', 30.0))))
    if _amt('BeanSizeMaxMm', 30.0) > 0:
        profile['beansize_max'] = str(int(round(
            _amt('BeanSizeMaxMm', 30.0))))
    if _amt('WholeColor', 150.0) > 0:
        profile['whole_color'] = _amt(
            'WholeColor', 150.0)
    if _amt('GroundColor', 150.0) > 0:
        profile['ground_color'] = _amt(
            'GroundColor', 150.0)
    _cs = _text(meta.get('ColorSystem'))
    if _cs:
        profile['color_system'] = _cs
    # HUNT-157 (polish round 21): the positive gate dropped
    # a sub-zero ambient temp on export, though HUNT-129
    # deliberately lets AmbientTempF and GreensTempF go
    # negative (a cold roastery can honestly read below
    # 0 F). Gate on recorded (non-zero) instead, here and
    # for greens_temp below.
    _amb = _amt_range('AmbientTempF', -50.0, 140.0)
    if _amb:
        profile['ambientTemp'] = _from_f(_amb, mode)
    if _amt('AmbientHumidityPct', 100.0) > 0:
        profile['ambient_humidity'] = _amt(
            'AmbientHumidityPct', 100.0)
    if _amt('AmbientPressureHPa', 2000.0) > 0:
        profile['ambient_pressure'] = _amt(
            'AmbientPressureHPa', 2000.0)
    if _amt('RoastedMoisturePct', 100.0) > 0:
        profile['moisture_roasted'] = _amt(
            'RoastedMoisturePct', 100.0)
    # HUNT-772: an over-band stored greens temp
    # does not export either; it would re-import
    # as the same poison. Negative still round
    # trips (HUNT-157).
    _greens = _amt_range('GreensTempF', -50.0, 700.0)
    if _greens:
        profile['greens_temp'] = _from_f(
            _greens, mode)
    _notes = _text(meta.get('Notes'))
    if _notes:
        profile['roastingnotes'] = _notes
    _cnotes = _text(meta.get('CuppingNotes'))
    if _cnotes:
        profile['cuppingnotes'] = _cnotes
    # HUNT-138 (polish round 19): the import side has
    # always read Artisan's moisture_greens and operator
    # keys, but the export never wrote them, so a round
    # trip silently zeroed the greens moisture and blanked
    # the operator. Write both from the current metadata.
    # The pops come first: _classify carries unknown keys
    # verbatim under settings and the copy above would
    # resurrect a value the editor cleared (the HUNT-114
    # trap).
    profile.pop('moisture_greens', None)
    if _amt('MoisturePct', 100.0) > 0:
        profile['moisture_greens'] = _amt(
            'MoisturePct', 100.0)
    profile.pop('operator', None)
    _op = _text(meta.get('OperatorName'))
    if _op:
        profile['operator'] = _op
    # HUNT-138: the provenance fields (origin, region,
    # farm, altitude, variety, process, roast level,
    # harvest year) have no slot in Artisan's format at
    # all. They ride in one Roastery key that Artisan
    # ignores (it reads the keys it knows) and
    # profile_to_batch restores, so the round trip keeps
    # them. Same pop first, for the same reason.
    profile.pop('roastery_meta', None)
    _prov = {}
    # HUNT-248 (polish round 36): the provenance values
    # were carried verbatim, so a container in one rode
    # into the .alog as its Python literal and then read
    # back through the import side's gates as absent,
    # silently lost. The text members read through
    # _text and HarvestYear through _num, the exact
    # gates profile_to_batch applies on the way in, so
    # what exports is what reimports.
    for _m in ('Origin', 'Region', 'Farm', 'Altitude',
               'Variety', 'Process', 'RoastLevel'):
        _v = _text(meta.get(_m))
        if _v:
            _prov[_m] = _v
    _hy = _num(meta.get('HarvestYear'))
    if _hy:
        _prov['HarvestYear'] = int(_hy)
    # HUNT-176 (polish round 23): the custom event
    # stamps (the four user named buttons on the roast
    # console) have no Artisan concept either, and the
    # round trip silently dropped them. They ride in
    # roastery_meta alongside the provenance, in the
    # document's own shape, and profile_to_batch
    # restores them.
    _customs = _list_or(events.get('custom'))
    _cl = []
    for _c in _customs:
        if not isinstance(_c, dict):
            continue
        # HUNT-218 (polish round 31): the time reads
        # through _finite_float, mirroring the HUNT-192
        # import side; _num's 0.0 junk default fabricated
        # a charge time stamp for an event whose stored
        # time was unreadable, and a reimport then
        # stamped it at charge for real. An unreadable
        # time skips the entry; an unreadable temp reads
        # None.
        _cet = _finite_float(_c.get('t'))
        if _cet is None:
            continue
        _ce = {'name': _text(_c.get('name')),
               't': _cet,
               'tempF': _finite_float(_c.get('tempF'))}
        # HUNT-309 (polish round 47): the stamp's slot
        # and kind ride too. Without them the round trip
        # kept name, time and temp but Roast Again on the
        # reimported batch restamped the customs in list
        # order (a slot 3 stamp landed on button 1) with
        # no fan/heat kind. The gates are the document's
        # own shape: a slot reads as an integer 1 to 4, a
        # kind as text.
        # HUNT-566: integral, non-bool slot only, the
        # import gate.
        _slot_raw = _c.get('slot')
        _slot = None
        if not isinstance(_slot_raw, bool):
            _slot = _finite_float(_slot_raw)
        if _slot is not None and _slot == int(_slot) \
                and 1 <= int(_slot) <= 4:
            _ce['slot'] = int(_slot)
        _kind = _text(_c.get('kind'))
        if _kind:
            _ce['kind'] = _kind
        _cl.append(_ce)
    if _cl:
        _prov['customEvents'] = _cl
    # HUNT-309: the variable length target plan points
    # (Tier 3 item 17) ride too. The four event targets
    # have Artisan expression (the timeindex and the
    # event temps), but a plan point between events had
    # nowhere to go, so the round trip rebuilt the plan
    # from the events alone and silently dropped the
    # extra points. Finite pairs only, the HUNT-218
    # rule for carried arrays.
    _tgt = _dict_or(doc.get('target'))
    _raw_pts = _tgt.get('points')
    _pl = []
    for _p in (_raw_pts if isinstance(_raw_pts, list)
               else []):
        if not isinstance(_p, (list, tuple)) or len(_p) < 2:
            continue
        _pt = _finite_float(_p[0])
        _pv = _finite_float(_p[1])
        if _pt is None or _pv is None:
            continue
        _pl.append([_pt, _pv])
    if _pl:
        _prov['targetPoints'] = _pl
    if _prov:
        profile['roastery_meta'] = _prov
    # HUNT-248 (polish round 36): beans, title, prefix,
    # position and UUID still carried verbatim, the
    # members HUNT-227 missed in this same function, so
    # a container in any of them was written into the
    # .alog as a Python literal of the wrong type and a
    # string roastbatchpos ('two') exported as a string.
    # The text members read through _text, the position
    # through _finite_float (an unreadable one exports
    # the default 1), and a UUID that does not read as
    # text falls back to the random UUID below.
    profile['beans'] = _text(meta.get('BeanName')) or _text(
        doc.get('beanName'))
    identity = _dict_or(sub.get('identity'))
    profile['title'] = _text(identity.get('title')) or (
        _text(doc.get('beanName')) or 'Roastery batch %d'
        % batch['batchNumber'])
    _rt = _text(meta.get('RoastTitle'))
    if _rt:
        profile['title'] = _rt
    profile['roastbatchnr'] = int(batch['batchNumber'])
    profile['roastbatchprefix'] = _text(
        identity.get('roastbatchprefix'))
    _pos_raw = identity.get('roastbatchpos')
    _pos = None if isinstance(_pos_raw, bool) \
        else _finite_float(_pos_raw)
    # HUNT-798 (round 99): only a sane stored
    # position wins over the derivation. True
    # exported 1, 0 exported 0, -3 exported -3
    # and 2.9 exported 2, while the detail
    # subtitle showed the derived session
    # position; junk stored values derive like
    # an absent one. A whole position of at
    # least 1 still round-trips as stored.
    if _pos is not None and not (
            1 <= _pos <= 10000
            and _pos == int(_pos)):
        _pos = None
    # HUNT-778: a native batch has no stored
    # position and exported as 1st of the day
    # always; derive the session position from
    # the log (guarded SelectAll scan), falling
    # back to the stored identity, then 1.
    _derived = None
    if _pos is None:
        try:
            _ds = system.db.runNamedQuery(
                batches.NQ_SELECT_ALL, {})
            _derived = batches.roast_of_day_pos(
                batch['batchNumber'],
                [(_ds.getValueAt(r, 'batch_number'),
                  _ds.getValueAt(r, 'roast_start'))
                 for r in range(_ds.rowCount)])
        except:
            _derived = None
    profile['roastbatchpos'] = int(_pos) \
        if _pos is not None else (
            _derived if _derived else 1)
    uuid = _text(identity.get('roastUUID'))
    if not uuid:
        uuid = str(java.util.UUID.randomUUID()).replace('-', '')
    profile['roastUUID'] = uuid

    start = batch.get('roastStart')
    if start is not None:
        start_ms = start.getTime()
        rec_ms = start_ms - long(t0 * 1000.0)
        profile['roastepoch'] = int(rec_ms // 1000)
        d = java.util.Date(long(start_ms))
        profile['roastisodate'] = system.date.format(
            d, 'yyyy-MM-dd')
        profile['roasttime'] = system.date.format(d, 'HH:mm:ss')
        profile['roastdate'] = system.date.format(
            d, 'EEE MMM d yyyy')
        tz = java.util.TimeZone.getDefault()
        profile['roasttzoffset'] = int(tz.getOffset(long(start_ms))
                                       // 1000)
    # HUNT-800: the batch's stored alarm table
    # exports as the Artisan alarm arrays. An
    # imported batch whose stored table still equals
    # the conversion of its carried raw arrays keeps
    # the carry verbatim, skipped rows included, so
    # the round trip stays lossless; a native batch
    # or a changed table writes the converted
    # arrays. No stored table leaves any carried
    # arrays standing, the legacy import shape.
    _defs = doc.get('alarms')
    if isinstance(_defs, list) and not \
            core._alarm_table_backup_refusal(_defs):
        _carried = dict((k, settings.get(k)) for k in (
            'alarmflag', 'alarmguard', 'alarmnegguard',
            'alarmtime', 'alarmoffset', 'alarmcond',
            'alarmsource', 'alarmtemperature',
            'alarmaction', 'alarmbeep', 'alarmstrings',
            'alarmsetlabel'))
        _conv, _cnote, _clabel = profile_alarms(
            dict(_carried, mode=mode))
        if _conv is None or system.util.jsonEncode(
                _conv) != system.util.jsonEncode(_defs):
            for _k, _v in alarms_to_profile(
                    _defs, mode).items():
                profile[_k] = _v
            profile['alarmsetlabel'] = _text(
                doc.get('alarmSetLabel'))[:200]
    profile['computed'] = _computed_for(profile, timex, temp1,
                                        temp2, ti, mode, doc)

    profile['version'] = ARTISAN_VERSION
    profile['revision'] = ''
    profile['build'] = '0'
    profile['recording_version'] = ARTISAN_VERSION
    profile['recording_revision'] = ''
    profile['recording_build'] = '0'
    profile['artisan_os'] = 'Linux'
    profile['artisan_os_version'] = ''
    profile['artisan_os_arch'] = 'x86_64'
    profile['locale'] = 'en_US'
    profile['viewerMode'] = False
    profile['signature'] = SIGNATURE
    profile['hash'] = _profile_hash(profile)
    return profile


def build_alog_text(batch_number):
    # HUNT-413 (polish round 58): get_batch applies the
    # strict number read itself (HUNT-328); the bare
    # int() here truncated a fractional number onto the
    # batch below before get_batch ever saw it, and the
    # filename formats the batch row's own number (the
    # HUNT-244 rule the summary export already follows).
    batch = batches.get_batch(batch_number)
    if batch is None:
        raise ValueError('Batch %s is not in the log.'
                         % batch_number)
    profile = batch_to_profile(batch)
    return 'roastery-batch-%d.alog' % batch['batchNumber'], \
        _literal(_native(profile))


def export_download(self):
    """BatchDetail Export button (thin): download the stored
    batch as an Artisan .alog file."""
    number = system.tag.readBlocking([batches.SELECTED_TAG])[0].value
    if not number:
        return
    # HUNT-959: a named refusal (deep legacy
    # document, missing batch) toasts instead
    # of escaping the handler unnamed.
    try:
        filename, text = build_alog_text(int(number))
    except ValueError:
        import sys as _sys
        core.show_toast(
            self, str(_sys.exc_info()[1]), 'error')
        return
    system.perspective.download(filename, text)
    # HUNT-849: the lossy relative Time shapes
    # name themselves on the export toast.
    _note = ''
    try:
        _batch = batches.get_batch(int(number))
        _defs = (_batch or {}).get('document', {}) \
            .get('alarms')
        if isinstance(_defs, list):
            _note = alarms_to_profile_note(_defs)
    except:
        _note = ''
    core.show_toast(
        self,
        'Batch %d .alog downloaded%s'
        % (int(number),
           ('. ' + _note) if _note else ''),
        'success')
