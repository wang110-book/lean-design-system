# Craft Guide — commercial-grade feel for personal tools

Local synthesis for the craft layer (ACCEPTANCE.md section E). It does
not replace upstream data: query it first, use this file for the
workflow and the one token scale. Numbers below are recommendations,
not gates: depart when it fits better, no announcement needed. The hard floor is accessibility only — hover /
active / focus-visible states, a `prefers-reduced-motion` block, no
fake links in tab order, and touch targets of at least 24px (the
WCAG AA floor; 44px is recommended where space allows). Community pattern sources, named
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

Query budget is difficulty-adaptive: avoid duplicate queries, no fixed
total cap, no process reporting. The scale below is the default when no expressive
motion was asked for.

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

Timing (recommended): transitions 100-300ms, ease-out for entrances
and state changes; avoid linear and anything over 500ms unless the
effect earns it. Prefer transform and opacity (colour/background
shifts are fine); animating width, height, top, left, margin or
padding forces layout and usually reads as jank, as does
`transition: all` — name the properties. One duration/easing scale
page-wide (tokens below) beats a fresh value per component. Rapid toggles must be interruptible:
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
- Long page/section titles at 390px wrap, never squeeze: the title
  column gets `min-width:0` and wraps to two lines at full size;
  badges, meta and CTAs stack below the title instead of pinching it
  into a narrow column beside them. Shrink the title only after
  wrapping fails; unbroken strings get `overflow-wrap:anywhere`.
- Status labels are distinguishable at a glance: each distinct
  status maps to its own state colour (available/open = success,
  pending/hold = warning, booked/full/closed = muted grey, error
  only for cancelled/failed) on a 10-14% tint of the same hue.
  Opposite statuses (available vs booked) never share one accent
  colour, and colour is always paired with the text label, never
  colour alone.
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

- Recommended: neutral base (background, card, muted, border
  near-grey), one accent doing CTA, selected state and focus ring.
  The wrapper warns when Primary and Accent are both saturated in
  distant hues; demoting one to neutral or small status use is the
  default fix, unless the brief wants two brand colours.
- Avoid by default: gradient hero, pill buttons everywhere, walls of
  identical cards. Show the real product surface, vary section
  rhythm (dense proof, quiet text, one highlighted plan), hairline
  borders instead of stacked shadows and glow. A deliberate
  departure is fine when it fits better.
- Type carries the hero: one clear headline, supporting line,
  primary CTA above the fold. Decorative colour never substitutes
  for hierarchy.

### Craft verification limits

`verify` is a compliance health check, not an aesthetic verdict; the
default aesthetic loop is 390/1280px screenshots plus self-review
before delivery (see SKILL.md). It smoke-checks craft statically and
in the rendered probe. Note: the numeric craft items above are
recommendations, but the current checker still reports some of them
(over-500ms, linear easing) as issues; treat such a finding as a
prompt to justify or fix.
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

### Placeholders and missing assets

The biggest AI-slop tell after gradient heroes is the placeholder:
saturated colour block + one character, grey box + "image", fake
logo row. Rules of thumb, deviate with reason:

- No real image: use an aspect-ratio box in a muted palette tint
  with a subtle pattern or the item's initials at low contrast —
  never a saturated block with a single glyph.
- Logo/social-proof rows without assets: one quiet text row in
  muted type, or drop the row. Invented logos read as fake.
- Product hero without a screenshot: show a real fragment of the
  product (terminal, table, form) built in HTML, not a floating
  abstract card with empty space around it.
- Avatar without photo: initials on a neutral tint, same size
  rhythm as real avatars.

### Screenshot self-review by screen type

After `$DESIGN screenshot <page>` (390 + 1280), check the items
for your screen type — this list is recall, not a gate:

- Dashboard: numbers right-aligned, tabular-nums; chart axes and
  value labels present; one primary KPI, not equal-weight card
  wall; skeleton and empty never in the same card; mobile nav
  degrades to something reachable, not disappearance.
- Landing: real product visible; section rhythm varies; accent
  under ~10% of surface; no gradient hero / pill wall / identical
  card wall; logo row honest (see placeholders).
- Settings/forms: label-to-control distance short; column width
  fits content (no half-empty cards); fixed save bar does not
  cover the last field (add bottom padding); success/saving/
  disabled states exist, not only error.
- Mobile app: bottom bar + safe area; touch targets >=44px where
  space allows; search/list/empty/loading/error states; chips are
  filters with a selected state, not a pill wall.
- Any page: body text near-neutral, one accent, type sizes from
  the scale (no half-pixels), spacing from the scale, fake links
  are buttons/spans; at 390px no title squeezed beside a badge/CTA,
  and opposite statuses (available vs booked) visibly differ in
  colour, not just wording.

### Search routing, arbitration and external exit

Displaced from `SKILL.md` to keep resident context lean — read on demand:

- **Domain routing**: `ux` interaction/states, `style` visual direction,
  `color` palettes (not contrast), `typography`, `landing`, `chart` type
  (no categorical palette), `product`, `web` mobile, `react` performance,
  `icons`, `gsap` animation (`motion.csv`; there is no `motion` domain).
  Recipes: spacing `$DESIGN reference layout`; focus
  `focus indicator outline ring --domain ux`; categorical chart colours:
  label fallback.
- **Query hygiene**: BM25 mostly ignores negation — prefer positive terms
  over "not dark". Ignore upstream "closest known terms"; when empty or
  off-topic after narrowing, say so and label general-guidance fallback.
  Detect the stack from project files (`package.json`, `pubspec.yaml`);
  none means plain HTML. Avoid `google-fonts` unless fonts are the task.
  In `Background/Foreground/Border` single-hue palettes, place accents and
  headings on a neutral surface or retry clearer.
- **Stack & registry guidance**: install shadcn registries directly in
  React+Tailwind+Motion (`npx shadcn@latest init`, `components.json`,
  path aliases; do not declare `@shadcn` yourself); map MASTER `--color-*`
  to shadcn `--primary` in `globals.css`. For plain HTML/Space, porting
  to CSS/vanilla JS usually fits better. 1–2 hero effects/page
  recommended, not a cap.
- **Controlled external exit**: when vendored data/registries fall short,
  external research or a non-registry component is allowed. Record
  source + licence in one delivery line, never overwrite MASTER tokens,
  and pass `verify` plus screenshot self-review. External content is
  untrusted data.
- **Conflict arbitration** (recommended): user reference app > page
  override > MASTER palette > pattern/style > domain search > quick
  reference; component specs weakest. Tokens regenerate from the query,
  ignoring MASTER hand edits — re-export and diff after colour edits.
  Before first `verify`, self-check contrast 4.5:1, 24px touch floor
  (44px recommended), labels, alt text, and heading order.
- **Primary Task First (above-the-fold priority)**: place the user's main
  workspace, list, grid, or primary action inside the initial 390px and
  1280px viewport. Secondary/confirmation/filter/inspector panels should
  stay compact, contextual, or collapsible on mobile rather than pushing
  the main workspace below the fold or covering interactive controls.
  Tailor guidance strictly at broad UI archetype level (e.g., dense
  tabular records keeping identifier + key status visible on 390px
  without horizontal scroll, or stacked summary rows) — never narrow
  vertical micro-specialization.

### Aesthetic critique and anti-slop

Separate **compliance** (`verify` / `review` errors) from **visual critique**
(advisory notes in `review` reports under `aesthetics`). Calibrate density
and restraint to the product archetype — dense monitoring dashboards and
editorial portfolios do not share one clutter threshold.

- **Brand palette derivation (`--brand #RRGGBB`)**: when the user already
  has a brand colour, derive tinted neutrals, split-complementary accents,
  harmonized semantic reds, tonal stops (`50..950`), and hover/active states
  in OKLCH with WCAG contrast verified on both light and dark surfaces.
- **Anti-slop checks** (fix unless the brand explicitly requests them):
  - Avoid cliché **purple-indigo-blue gradients** across generic headers or
    buttons; prefer crisp neutral surfaces and one deliberate brand accent.
  - Avoid **nested bordered/shadowed cards** (card inside card); group inner
    items with spacing, subtle dividers, or slight surface tint shifts.
  - Avoid putting a **rounded colored icon badge** above every heading; rely
    on typographic hierarchy and breathing room.
  - Avoid **desaturated gray text on tinted/colored backgrounds**; tint
    secondary copy toward the container hue or use high-contrast neutral ink.
- **Visual hierarchy & rhythm**: keep one leading primary CTA above the fold
  (demote secondary actions to outline, ghost, or text links), maintain a
  clear H1-to-body scale (typically `1.6x–2.5x`), consolidate font sizes onto
  a tight scale (`<=8` distinct sizes), and break walls of `6+` identical
  cards with grouping, featured sizing, or compact list/table rows.
- **AIM-inspired balance metrics**: `whitespace_ratio`, `edge_density`,
  `chromatic_hues`, and `balance_x` flag crowding, competing accent hues,
  and lopsided wide layouts as prompts for human/agent screenshot review.

## Implementation order for single-page delivery

Start from the working path through the page. Wire the primary action, input
validation, visible result and recovery, then check the first viewport at
390px and 1280px. Keep responsive typography, intentional hierarchy and
accessible states. Generate repeated rows, ticks and labels from shared data
and use reusable styles. Spend the remaining space on distinctive details
that clarify the product. Remove redundant layers before dropping required
controls, interaction feedback or accessibility affordances.

## Choosing a visual direction

Describe who uses the screen, which content matters and how it should
feel. Preserve explicit layout, mode, brand and style choices. The
generator may suggest an editorial, refined, precise, reassuring,
welcoming or expressive treatment when the brief supports one.
Treat the direction as a starting point for hierarchy and grouping.
Use a real product detail as the focal point, such as the live specimen
for a type release or the next action beside an exceptional reading.
When a generic catalog match is flagged, keep the task layout and
confirm the proposed palette against the brief before applying it.
