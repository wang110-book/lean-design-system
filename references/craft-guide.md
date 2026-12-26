# Craft Guide — commercial-grade feel for personal tools

Local synthesis for the craft layer (ACCEPTANCE.md section E). It does
not replace upstream data: query it first, use this file for the
workflow and the one token scale. Community pattern sources, named
for provenance only, no text copied: ui-ux-pro-max ux/motion data
(vendored, MIT), Material 3 motion and elevation, Apple HIG feedback
and loading, Radix/shadcn component state conventions, W3C DTCG
token types. Linear/Raycast are the feel class named in ACCEPTANCE,
not a source to imitate pixel-wise.

Upstream queries that actually return craft data (verified
2026-12-26; there is no `motion` domain, `gsap` reads motion.csv):

- `$DESIGN search "active states press feedback" --domain ux`
- `$DESIGN search "reduced motion animation" --domain ux`
- `$DESIGN search "empty states loading indicators" --domain ux`
- `$DESIGN search "content jumping layout shift" --domain ux`
- `$DESIGN search "hover micro-interaction subtle" --domain gsap`
- `$DESIGN search "shadow elevation layers" --domain style`

One search per task at most; the scale below is the default when no
expressive motion was asked for.

### Micro-interactions

Every clickable element (button, link styled as action, card action,
tab, menu item, switch) carries three states, designed together:

- Hover: a visible but quiet change (background, border or colour
  shift, at most 1-2px lift on cards). Hover is enhancement only;
  touch has no hover, so nothing essential may live behind it.
- Active/press: immediate feedback on pointer-down, not on release:
  darker background and/or `transform: scale(.98)` for buttons,
  `translateY(1px)` where scale would distort text. Press feedback
  must start within 100ms of the action; a state that waits for the
  network reads as a dead button.
- Focus-visible: a ring that survives every background it lands on,
  typically `outline: 2px solid var(--color-ring); outline-offset:
  2px`, shown for keyboard focus only (`:focus-visible`, not plain
  `:focus`, so mouse users do not get rings on click). Never remove
  the outline without an equal or stronger replacement.

Timing: transitions 100-300ms, ease-out for entrances and state
changes, never linear, nothing over 500ms. Animate transform and
opacity (colour/background shifts are fine); never animate width,
height, top, left, margin or padding, they force layout and read as
jank. `transition: all` is banned for the same reason; name the
properties. One duration/easing scale page-wide (tokens below), not
a fresh value per component. Rapid toggles must be interruptible:
set the final semantic state directly, never gate correctness on
transitionend.

Reduced motion: `@media (prefers-reduced-motion: reduce)` disables
non-essential motion (entrances, lifts, parallax, shimmer) and cuts
essential transitions to near-instant; final states still apply.
Write this block whenever the page has any animation, and keep it
next to the token definitions so it is not forgotten.

Disabled is a designed state, not just faded: lower contrast is
allowed for the control itself, but the label stays readable, the
cursor and `aria-disabled`/real `disabled` agree, and a disabled
primary action explains itself nearby when the reason is not
obvious.

### State completeness

Design five states to the same standard as the happy path, before
building the happy path:

- Loading: skeleton that matches the final layout (same boxes, same
  text-line heights), not a bare spinner for content. Spinner only
  for short indeterminate waits inside a control (button busy).
  Reserve the space so arriving content does not shift layout.
- Empty: say what is empty, why it might be, and the one action
  that fills it. Never a blank region or a lone "暂无数据" with no
  next step when an action exists.
- Error: what failed, in user words, plus retry or the fix; keep
  the user's input intact. Field errors sit next to the field,
  summary errors focus or announce (`role=alert`/`aria-live`).
- Success: confirm in place (inline check, toast, state change on
  the control itself) and let it fade; do not bounce the user to a
  new page for a reversible save.
- Disabled: see micro-interactions; distinguish "not yet available"
  from "broken".

Skeleton tiers by expected wait: under ~300ms show nothing new
(keep prior content, instant feedback on the control only); 300ms
to a few seconds skeleton matching layout; longer, skeleton plus a
progress or status line. A skeleton that flashes for 50ms is worse
than none; delay its appearance ~150-300ms or keep prior content.

### Perceived performance

- Feedback under 100ms: press state, toggle flip, tab switch and
  selection highlight are local and immediate, before any request
  resolves.
- Optimistic update for reversible actions (like, toggle, rename,
  reorder, mark done): apply locally, reconcile on response, roll
  back with an error note on failure. Never optimistic for
  destructive or payment actions; those confirm first, then show
  busy state on the control and block double-submit.
- No layout shift: reserve aspect-ratio/size for media, fixed slots
  for badges and counts, skeleton boxes equal to final boxes,
  scrollbars and save-bars must not cover or push content.
- Keep the main thread free during interaction: transform/opacity
  animation only, no layout reads in scroll/hover handlers, debounce
  search input (~200-300ms) and cancel stale requests.
- Perceived speed beats raw speed: show the shell and primary
  content first, defer secondary panels, and never blank the whole
  page for a partial refresh.

Verify cannot judge skeleton quality or optimistic behaviour; those
are interaction checks (see Craft verification limits).

### Motion elevation radius tokens

One scale for the whole page. Durations sit inside the upstream
ux/gsap ranges (hover 150-300ms, checklist 150-300ms); shadows are
the upstream MASTER elevation values; radius follows the upstream
component spec (controls 8px, cards 12px, overlays 16px). Token
exports (`system --tokens css|dtcg|designmd`, persisted tokens.css/
tokens.json, DESIGN.md) carry this scale; a style whose Key Effects
or Avoid contradicts it (flat no-shadow, hard-shadow) wins over the
default shadow values.

```css
:root{
  --duration-fast:120ms;   /* press, hover, toggle */
  --duration-base:180ms;   /* state change, tab, menu */
  --duration-slow:280ms;   /* overlay, page-level entrance */
  --ease-out:cubic-bezier(0,0,.2,1);
  --ease-in-out:cubic-bezier(.4,0,.2,1);
  --shadow-sm:0 1px 2px rgba(0,0,0,.05);   /* subtle lift */
  --shadow-md:0 4px 6px rgba(0,0,0,.1);    /* cards, buttons */
  --shadow-lg:0 10px 15px rgba(0,0,0,.1);  /* dropdown, popover */
  --shadow-xl:0 20px 25px rgba(0,0,0,.15); /* modal, hero */
  --radius-sm:8px; --radius-md:12px; --radius-lg:16px;
  --radius-full:999px;
}
@media (prefers-reduced-motion: reduce){
  *,*::before,*::after{animation-duration:.01ms!important;
    animation-iteration-count:1!important;
    transition-duration:.01ms!important;scroll-behavior:auto!important}
}
```

Elevation discipline: hairline borders separate things in the same
plane; shadows are reserved for things that float above it (menu,
popover, modal, dragged card). One radius language: controls sm,
cards md, overlays lg, pills full; do not mix 4px and 24px corners
on siblings. Expressive or scroll-driven motion is not in this
scale: query `$DESIGN search "<trigger> <effect>" --domain gsap`
and keep its reduced-motion note.

### Keyboard reachability

- The full task completes by keyboard: every action reachable by
  Tab in logical (visual) order, Enter/Space activates, arrow keys
  move inside composite widgets (tabs, menus, radio groups).
- Visible focus at all times (micro-interactions ring); focus is
  never lost to body after a dialog closes, it returns to the
  opener. Opening an overlay moves focus into it; Escape closes
  overlays, menus and inline editors, in that nesting order.
- No keyboard traps outside a modal; skip link when navigation
  repeats on every page. Shortcuts, where they exist, are shown in
  the UI (menu item, tooltip or kbd hint), never hidden knowledge,
  and never override browser/IME keys.
- Hover-only actions get a focus-visible equivalent: if a row
  reveals actions on hover, focusing the row reveals them too.

### Header, disabled, decorative previews

Lessons from the 2026-12-26 landing rerun (both judges flagged all
three):

- Mobile header must not wrap or squeeze: at 390px the logo, login
  and primary CTA fit one row. Drop secondary nav first, shrink
  gaps/padding, keep the CTA label on one line (`white-space:nowrap`),
  never let header items wrap to a second cramped row.
- Disabled must look disabled: every control the page disables
  (markup or script) gets a `:disabled` style visibly distinct from
  enabled (background/colour/opacity/cursor), label still readable.
  A busy submit button that looks identical is a defect. Verify
  smoke-checks this by computed-style differential on controls the
  page actually disables.
- Decorative product previews are not navigation: fake links
  (`href="#"`) inside a preview mock pollute tab order and lie to
  keyboard and screen-reader users. Use non-link elements (span/div
  styled the same), or `aria-hidden="true"` with `tabindex="-1"` on
  every focusable inside. Verify flags clusters of fake links in
  tab order; a lone one only warns.

### Landing colour discipline

Lesson from the 2026-12-26 acceptance rerun: the landing page lost
to a hand-made baseline on dual saturated brand colours (indigo
primary plus green accent) and SaaS-template feel, while dashboard
and settings won. Upstream palettes that read premium keep one
accent on a neutral base (near-black primary plus gold accent, grey
plus blue); upstream landing patterns reserve colour for the CTA
and the highlighted plan, not every section.

- Neutral base (background, card, muted, border near-grey), one
  accent doing CTA, selected state and focus ring, nowhere else.
  The wrapper warns when Primary and Accent are both saturated in
  distant hues; demote one to neutral or small status use.
- No gradient hero, no pill buttons everywhere, no wall of
  identical cards. Show the real product surface, vary section
  rhythm (dense proof, quiet text, one highlighted plan), hairline
  borders instead of stacked shadows and glow.
- Type carries the hero: one clear headline, supporting line,
  primary CTA above the fold. Decorative colour never substitutes
  for hierarchy.

### Craft verification limits

`verify` smoke-checks craft statically and in the rendered probe.
Issues (exit 1): a button/role=button with neither hover nor active
style, a clickable layer with no hover/active styling at all,
transition/animation over 500ms, linear easing, animating layout
properties (width, height, top, left, margin, padding and kin),
keyframe animation with no reduced-motion block disabling or
shortening it, and no visible focus indicator (computed-style
differential), a control the page disables with no visual disabled
style (computed-style differential; script-disabled controls are
found via id assignment, currentTarget/delegated ones are not
checked), and clusters of fake links (`href="#"`, 3+ in one
container) in tab order, lone fake links warn. State rules must be real: empty, print-only or
same-colour hover/active rules, Tailwind classes on a page with no
Tailwind evidence, and noop inline handlers do not count; real JS
hover/press handlers in inline scripts count for selector-matched
elements, delegated handlers downgrade silent findings to warnings.
var()/calc() durations and easings resolve against computed custom
properties; unresolvable ones warn as unchecked. Transition delay
over 300ms and `transition: all` combined with a layout change on
hover/active are issues. Spinner exemption needs name plus form
(small, role=status/progressbar, loading label, empty
skeleton/shimmer); infinite animation over 500ms in any other form
is an issue. Reduced-motion credit needs a disabling/shortening
declaration (none, or duration cut to 100ms or less, or iteration
count 1) inside a reduce block covering an animated element;
script strings and empty reduce blocks do not count, and finite
animations are checked too. Local relative CSS (link and @import
chains) inlines into the probe copy and is checked; remote CSS is
not. Warnings (exit unchanged): some clickables missing hover or
active coverage, `transition: all` with no layout hover change,
short transitions with no reduced-motion rule, stylesheets the
probe could not read (an unreadable stylesheet may hold the state
rules, so silent-button findings downgrade to warnings then).

Not checked, judge by interacting: skeleton quality and timing,
empty/error/success completeness, optimistic update and rollback,
press-feedback latency, tab order logic, Escape handling, whether
hover states look good. A green verify never proves craft; it only
proves the silent-button and bad-motion classes are absent.
