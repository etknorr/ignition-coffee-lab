#!/usr/bin/env python3
"""Round 90 verification: Eric's spacing sweep.
HUNT-704 gap restoration and spacing tokens (the style
class compiler drops gap, so designed 8/10/12px gaps
rendered 0px; advanced stylesheet restores them keyed
to existing class names), HUNT-705 button label
vertical centering, HUNT-706 form editor spacing,
HUNT-707 stepper internal gap funded by narrower
buttons, HUNT-708 fixed basis refits, HUNT-709 section
dividers on bare sub-section heads. Static guards plus
live measured gaps and button centering on roast,
settings, log and detail at 360 dark and 320 light."""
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

BUILDER = R81.BUILDER
BASE = R81.BASE
SHOTS = LAB + '/r90-shots'
os.makedirs(SHOTS, exist_ok=True)
check = R81.check
src = R81.src

GEO_JS = """() => {
  const vis = e => { const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0
      && getComputedStyle(e).display !== 'none'
      && getComputedStyle(e).visibility !== 'hidden'; };
  const gapOf = sel => [...document.querySelectorAll(sel)]
    .filter(vis).map(e => getComputedStyle(e).gap);
  const btnOffs = [];
  for (const b of document.querySelectorAll('button')) {
    if (!vis(b)) continue;
    const r = b.getBoundingClientRect();
    const t = b.querySelector('.text');
    if (!t || !(b.innerText || '').trim()
        || r.height < 28) continue;
    const tr = t.getBoundingClientRect();
    btnOffs.push({label: (b.innerText || '').trim()
                    .slice(0, 24),
                  path: b.getAttribute(
                    'data-component-path'),
                  off: Math.abs((tr.y + tr.height / 2)
                                - (r.y + r.height / 2))});
  }
  const content = document.querySelector(
    '.psc-roast-content');
  let contentGap = null, sectionGap = null;
  if (content) {
    contentGap = getComputedStyle(content).gap;
    const kids = [...content.children].filter(vis);
    if (kids.length >= 2) {
      const a = kids[0].getBoundingClientRect();
      const c = kids[1].getBoundingClientRect();
      sectionGap = Math.round((c.y - (a.y + a.height))
                              * 10) / 10;
    }
  }
  const dock = document.querySelector(
    '.psc-roast-controldock');
  let dockGap = null, undoGap = null;
  if (dock) {
    dockGap = getComputedStyle(dock).gap;
    const btns = [...dock.querySelectorAll('button')]
      .filter(vis);
    const undo = btns.find(b => (b.innerText || '')
      .includes('Undo'));
    const abort = btns.find(b => (b.innerText || '')
      .includes('Abort'));
    if (undo) {
      // Abort is hidden at Idle (slot reserved); the
      // UndoRow container gap is the measured contract.
      undoGap = getComputedStyle(
        undo.parentElement).gap;
    }
  }
  const steppers = [...document.querySelectorAll(
    '.psc-roast-gap-4')].filter(vis).map(e => {
      const kids = [...e.children].filter(vis).map(k => {
        const r = k.getBoundingClientRect();
        return {x: r.x, w: r.width}; });
      const gaps = [];
      for (let i = 1; i < kids.length; i++)
        gaps.push(Math.round((kids[i].x
          - (kids[i-1].x + kids[i-1].w)) * 10) / 10);
      return {gap: getComputedStyle(e).gap,
              kids: kids.map(k => k.w), gaps}; });
  const actions = document.querySelector(
    '.psc-roast-detail-actions');
  let actionGap = null;
  if (actions) {
    const kids = [...actions.children].filter(vis);
    if (kids.length >= 2) {
      const a = kids[0].getBoundingClientRect();
      const c = kids[1].getBoundingClientRect();
      actionGap = Math.round((c.x - (a.x + a.width))
                             * 10) / 10;
    }
  }
  const formRow = document.querySelector('.ia_form__row');
  return {
    sw: document.documentElement.scrollWidth,
    gap8: gapOf('.psc-roast-gap-8'),
    gap10: gapOf('.psc-roast-gap-10'),
    gap12: gapOf('.psc-roast-gap-12:not(.psc-roast-content)'),
    gap16: gapOf('.psc-roast-gap-16'),
    banner: gapOf('.psc-roast-banner'),
    sectionDiv: [...document.querySelectorAll(
      '.psc-roast-section-div')].filter(vis).length,
    contentGap, sectionGap, dockGap, undoGap,
    steppers, actionGap, btnOffs,
    formRowGap: formRow
      ? getComputedStyle(formRow).gap : null,
    formRowMargin: formRow
      ? getComputedStyle(formRow).marginBottom : null,
  };
}"""


def walk(node):
    if isinstance(node, dict):
        yield node
        for ch in node.get('children', []) or []:
            for n in walk(ch):
                yield n


def static_checks():
    builder = src(BUILDER)
    css = src(PROJ + '/com.inductiveautomation.perspective'
              '/stylesheet/stylesheet.css')
    tokens = ('--roast-space-1: 4px', '--roast-space-2: 8px',
              '--roast-space-2b: 10px',
              '--roast-space-3: 12px',
              '--roast-space-4: 16px',
              '--roast-space-5: 20px')
    check('HUNT-704 static: spacing tokens defined in '
          'stylesheet :root',
          all(t in css for t in tokens),
          [t for t in tokens if t not in css])
    rules = ('.psc-roast-gap-4 { gap: var(--roast-space-1); }',
             '.psc-roast-gap-8 { gap: var(--roast-space-2); }',
             '.psc-roast-gap-10 { gap: var(--roast-space-2b); }',
             '.psc-roast-gap-12 { gap: var(--roast-space-3); }',
             '.psc-roast-gap-16 { gap: var(--roast-space-4); }',
             '.psc-roast-content { gap: var(--roast-space-4); }',
             '.psc-roast-controldock { gap: var(--roast-space-2); }',
             '.psc-roast-dock-editor { gap: var(--roast-space-3); }',
             '.psc-roast-header { gap: var(--roast-space-2b); }',
             '.psc-roast-cell { gap: 2px; }',
             '.psc-roast-section-div { gap: var(--roast-space-2); }',
             '.psc-roast-scroll { gap: var(--roast-space-4); }',
             '.psc-roast-tabbar { gap: var(--roast-space-2); }',
             '.psc-roast-banner { gap: var(--roast-space-3); }')
    check('HUNT-704 static: restore rule present for '
          'every gap class',
          all(r in css for r in rules),
          [r for r in rules if r not in css])
    check('HUNT-705 static: shared button centering rule',
          '.psc-roast-btn, .psc-roast-btn-compact {\n'
          '  align-items: center; justify-content: center; }'
          in css)
    check('HUNT-706 static: form editor spacing rules',
          '.ia_form .ia_form__row { gap: var(--roast-space-3);' in css
          and '.ia_form__actions { gap: var(--roast-space-2); }'
          in css)
    check('HUNT-704 static: builder carries HUNT-704..709',
          all(('HUNT-%d' % n) in builder
              for n in range(704, 710)))
    # Zero inline spacing and native buttons in deployed
    # views: style dicts may carry classes and data-driven
    # values, never padding, margin or gap keys; labels
    # never carry a dom onClick faking a button.
    bad_style = []
    bad_label = []
    n_buttons = 0
    for name in sorted(os.listdir(VIEWS)):
        path = VIEWS + '/' + name + '/view.json'
        if not os.path.isfile(path):
            continue
        view = json.load(open(path))
        for node in walk(view['root']):
            style = node.get('props', {}).get('style', {})
            if isinstance(style, dict):
                for k in style:
                    if k.startswith(('padding', 'margin')) \
                            or k == 'gap':
                        bad_style.append((name, k))
            if node.get('type') == 'ia.input.button':
                n_buttons += 1
            if node.get('type') == 'ia.display.label':
                dom = node.get('events', {}).get('dom', {})
                if 'onClick' in dom:
                    bad_label.append(
                        (name, node.get('meta', {})
                         .get('name')))
    check('HUNT-704 static: zero inline spacing keys in '
          'deployed views', not bad_style, bad_style[:5])
    check('HUNT-704 static: native buttons only, no '
          'label onClick', n_buttons > 100 and not bad_label,
          (n_buttons, bad_label[:5]))
    # Basis refits.
    def bases(view_name, comp):
        view = json.load(open(VIEWS + '/' + view_name
                              + '/view.json'))
        return [n['position']['basis'] for n in walk(view['root'])
                if n.get('meta', {}).get('name') == comp]
    check('HUNT-708 static: chart card bases refit',
          bases('RoastPage', 'ChartCard')
          == ['1258px', '1012px']
          and bases('BatchDetail', 'ChartCard') == ['630px']
          and bases('BatchDetail', 'MidRow') == ['auto']
          and bases('BatchDetail', 'SegmentCard') == ['auto']
          and bases('BatchDetail', 'MetaCard') == ['314px'],
          (bases('RoastPage', 'ChartCard'),
           bases('BatchDetail', 'ChartCard'),
           bases('BatchDetail', 'MidRow'),
           bases('BatchDetail', 'SegmentCard'),
           bases('BatchDetail', 'MetaCard')))
    check('HUNT-707 static: stepper rows gap-4, buttons 54',
          builder.count('"classes": "roast-gap-4"') == 4
          and builder.count('"basis": "54px"') == 8
          and 'flex-basis: 46px !important' in css)
    check('HUNT-709 static: section dividers on bare heads',
          builder.count('roast-section-title roast-section-div')
          == 4)


def ui_surface(pw, width, theme, name, route):
    tag = '%s %d %s' % (name, width, theme.lower())
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', theme)])
    time.sleep(0.5)
    browser = pw.chromium.launch(args=['--no-sandbox'])
    try:
        ctx = browser.new_context(
            viewport={'width': width, 'height': 900})
        pg = ctx.new_page()
        pg.goto(BASE + route,
                wait_until='domcontentloaded',
                timeout=60000)
        pg.wait_for_timeout(6000)
        R81._dismiss(pg)
        pg.wait_for_timeout(2000)
        g = pg.evaluate(GEO_JS)
        pg.screenshot(path=SHOTS + '/r90-%s-%d-%s.png'
                      % (name, width, theme.lower()))
    finally:
        browser.close()
    check('HUNT-704 UI %s: no horizontal overflow' % tag,
          g['sw'] <= width + 1, g['sw'])
    for cls, want in (('gap8', '8px'), ('gap10', '10px'),
                      ('gap12', '12px'), ('gap16', '16px')):
        vals = g[cls]
        if vals:
            check('HUNT-704 UI %s: %s computes %s (%d '
                  'containers)' % (tag, cls, want, len(vals)),
                  all(v == want for v in vals),
                  sorted(set(vals)))
    if g['contentGap'] is not None:
        check('HUNT-704 UI %s: section content gap 16px'
              % tag, g['contentGap'] == '16px',
              g['contentGap'])
    offs = g['btnOffs']
    check('HUNT-705 UI %s: button labels centered '
          'top to bottom within 1px (%d buttons)'
          % (tag, len(offs)),
          len(offs) >= 3
          and all(o['off'] <= 1 for o in offs),
          sorted(offs, key=lambda o: -o['off'])[:3])
    if name == 'roast':
        check('HUNT-704 UI %s: dock gap 8, Undo to Abort '
              '8px' % tag,
              g['dockGap'] == '8px' and g['undoGap'] == '8px',
              (g['dockGap'], g['undoGap']))
        want_w = 54 if width >= 360 else 46
        st = [s for s in g['steppers']
              if len(s['kids']) == 3]
        check('HUNT-707 UI %s: stepper rows %d/44/%d '
              'with 4px gaps' % (tag, want_w, want_w),
              len(st) >= 2 and all(
                  s['kids'] == [want_w, 44, want_w]
                  and s['gaps'] == [4, 4] for s in st),
              st[:2])
    if name == 'detail':
        check('HUNT-704 UI %s: action button row gap '
              '12px' % tag, g['actionGap'] == 12,
              g['actionGap'])
    if name == 'settings':
        check('HUNT-706 UI %s: form row gap and margin '
              '12px' % tag,
              g['formRowGap'] == '12px'
              and g['formRowMargin'] == '12px',
              (g['formRowGap'], g['formRowMargin']))
    if name == 'log':
        check('HUNT-709 UI %s: Stock and Schedule '
              'section dividers present' % tag,
              g['sectionDiv'] >= 2, g['sectionDiv'])
    return g


def main():
    static_checks()
    from playwright.sync_api import sync_playwright
    surfaces = (('roast', '/'), ('settings', '/settings'),
                ('log', '/log'), ('detail', '/log/detail'))
    with sync_playwright() as pw:
        for name, route in surfaces:
            ui_surface(pw, 360, 'Dark', name, route)
        for name, route in surfaces:
            ui_surface(pw, 320, 'Light', name, route)
    P.write_tags([('[default]Roastery/AppSettings/'
                   'ThemeMode', 'System')])
    print('R90 FRESHHUNT: %d passed, %d failed'
          % (R81.PASSES[0], len(R81.FAILS)))
    if R81.FAILS:
        print('FAILURES:', R81.FAILS)
    return 1 if R81.FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
