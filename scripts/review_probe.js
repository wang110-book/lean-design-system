({components, tokens, primary}) => {
  const issues = [], styles = {}, seen = new Set();
  const box = el => {
    const r = el.getBoundingClientRect();
    return [r.x + scrollX, r.y + scrollY, r.width, r.height].map(Math.round);
  };
  const visible = el => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 1 && r.height > 1 && s.visibility === 'visible' &&
      el.checkVisibility({opacityProperty: true, visibilityProperty: true});
  };
  // All reads here precede the temporary color probes. Index siblings
  // once per parent instead of rescanning from the first child per path.
  const position = new WeakMap();
  const selector = el => {
    const parts = [];
    while (el && el !== document.body && parts.length < 6) {
      if (el.id) {parts.unshift('#' + CSS.escape(el.id)); break;}
      if (!position.has(el)) {
        let index = 1;
        for (const child of el.parentElement.children) position.set(child, index++);
      }
      const n = position.get(el);
      parts.unshift(el.localName + ':nth-child(' + n + ')');
      el = el.parentElement;
    }
    return parts.join(' > ') || 'body';
  };
  function add(rule, el, actual, expected, fix, level = 'error') {
    const target = selector(el);
    if (seen.has(rule + target)) return;
    seen.add(rule + target);
    issues.push({rule, target, actual, expected, fix, level, box: box(el)});
  }
  const doc = document.documentElement;
  const all = Array.from(document.body.querySelectorAll('*'));
  if (all.length > 10000) throw Error('Page exceeds 10000 elements');
  const nodes = all.filter(visible);
  const clickable = 'button,a[href],input:not([type=hidden]),select,textarea,[role=button]';
  const items = nodes.filter(e => e.matches(clickable));
  if (doc.scrollWidth > innerWidth + 2) {
    const culprit = nodes.find(e => e.getBoundingClientRect().right > innerWidth + 2 &&
      !e.closest('[data-review-scroll]')) || document.body;
    add('overflow', culprit, doc.scrollWidth, innerWidth, 'Constrain the wide element or scroll its content locally.');
  }
  for (const el of nodes) {
    const s = getComputedStyle(el);
    if (el.matches('img') && el.complete && !el.naturalWidth)
      add('broken-image', el, 'unavailable', 'loaded image', 'Check the local image path and format.');
    if (!el.matches('input,textarea,select,svg *') && el.childElementCount === 0 &&
        el.textContent.trim() && el.clientWidth && s.textOverflow !== 'ellipsis' &&
        (['hidden','clip'].includes(s.overflowX) && el.scrollWidth > el.clientWidth + 2 ||
         ['hidden','clip'].includes(s.overflowY) && el.scrollHeight > el.clientHeight + 2 &&
          s.webkitLineClamp === 'none')) {
      add('text-clipped', el, [el.scrollWidth,el.scrollHeight], [el.clientWidth,el.clientHeight],
          'Allow wrapping or remove the fixed text dimensions. Reserve ellipsis for intentional truncation.');
    }
  }
  // Center hit testing catches a visually covered or pointer-inert control.
  // Clip to overflow ancestors so items scrolled out of an internal scroll box
  // are not falsely reported as covered.
  const clipRect = (el, viewport = true) => {
    let left = viewport ? 0 : -Infinity, top = viewport ? 0 : -Infinity;
    let right = viewport ? innerWidth : Infinity, bottom = viewport ? innerHeight : Infinity;
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (['hidden','clip','auto','scroll'].includes(s.overflowX) ||
          ['hidden','clip','auto','scroll'].includes(s.overflowY)) {
        const ar = a.getBoundingClientRect();
        left = Math.max(left, ar.left);
        top = Math.max(top, ar.top);
        right = Math.min(right, ar.right);
        bottom = Math.min(bottom, ar.bottom);
      }
    }
    return {left, top, right, bottom};
  };
  const modalOpen = document.querySelector('dialog:modal');
  const byParent = new Map();
  for (const el of items) {
    if (!byParent.has(el.parentElement)) byParent.set(el.parentElement, []);
    byParent.get(el.parentElement).push(el);
    const r = el.getBoundingClientRect(), x = r.x + r.width/2, y = r.y + r.height/2;
    const c = clipRect(el, true);
    if (x<c.left || y<c.top || x>=c.right || y>=c.bottom || el.matches(':disabled,[aria-disabled=true]') ||
        el.closest('[inert]') || (modalOpen && !el.closest('dialog:modal'))) continue;
    const hit = document.elementFromPoint(x,y);
    if (hit && !el.contains(hit) && hit.closest('label')?.control !== el)
      add('covered-control', el, selector(hit), 'unobstructed center', 'Move the covering layer or reserve space for the fixed bar.');
  }
  if (innerWidth <= 480) {
    for (const el of nodes) {
      if (getComputedStyle(el).position !== 'fixed') continue;
      if (el.matches('dialog,[role=dialog],[aria-modal=true]') || el.closest('dialog,[role=dialog],[aria-modal=true]')) continue;
      const r = el.getBoundingClientRect();
      const vh = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
      const vw = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0));
      if (vw >= innerWidth * 0.5 && vh > innerHeight * 0.35) {
        add('mobile-overlay-height', el, Math.round((vh / innerHeight) * 100) + '%',
            '<=35% viewport height', 'Make the fixed mobile overlay compact or collapsible so primary content stays visible.', 'review');
      }
    }
  }
  // Compare adjacent siblings only. Never compare an element with its own descendants.
  for (const [group, kids] of byParent) {
    if (kids.length < 2) continue;
    const segmented = group.matches('[role=group],[role=tablist],[role=radiogroup]') &&
      kids.every(k=>k.hasAttribute('aria-pressed') || k.hasAttribute('data-state') ||
                    k.matches('[role=tab],[role=radio]'));
    for (let i=1; i<kids.length; i++) {
      const a=kids[i-1], b=kids[i], ra=a.getBoundingClientRect(), rb=b.getBoundingClientRect();
      const dx=Math.min(ra.right,rb.right)-Math.max(ra.left,rb.left);
      const dy=Math.min(ra.bottom,rb.bottom)-Math.max(ra.top,rb.top);
      if (dx>2 && dy>2)
        add('overlap', b, {sibling:selector(a), pixels:[Math.round(dx),Math.round(dy)]},
            'separate hit areas', 'Remove negative margins or allow the row to wrap.');
      if (!segmented && dy>0.8*Math.min(ra.height,rb.height) && dx<0 && -dx<4)
        add('tight-gap', b, Math.round(-dx), 'review spacing', 'Check whether these controls should form a segmented group.', 'review');
    }
  }
  // A declared grid has a strict tolerance. For ordinary forms only flag
  // a lone near-miss among at least three otherwise aligned edges.
  const groups = new Map();
  for (const el of nodes) {
    const declared = el.dataset.align;
    if (declared || el.matches('input:not([type=radio],[type=checkbox]),select,textarea')) {
      const key = declared || el.closest('form');
      if (!key) continue;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(el);
    }
  }
  for (const [key, elements] of groups) {
    const xs = elements.map(el=>box(el)[0]).sort((a,b)=>a-b);
    const mid = xs[Math.floor(xs.length/2)], declared = typeof key === 'string';
    if (!declared && (xs.length < 3 || xs.filter(x=>Math.abs(x-mid)<=1).length < xs.length-1)) continue;
    for (const el of elements) {
      const x = box(el)[0], gap = Math.abs(x-mid);
      if (gap>2 && (declared || gap<=16)) add('alignment',el,x,mid,
        'Align the left edge to the shared form grid.',declared?'error':'review');
    }
  }
  const headings = nodes.filter(e=>e.matches('h1'));
  if (headings.length === 1) {
    const title = getComputedStyle(headings[0]), body = getComputedStyle(document.body);
    if (parseFloat(title.fontSize)<=parseFloat(body.fontSize) && Number(title.fontWeight)<=Number(body.fontWeight))
      add('hierarchy',headings[0],title.fontSize+' / '+title.fontWeight,'distinguishable primary heading',
          'Review heading size, weight and emphasis relative to body copy.', 'review');
  }
  const textSamples = [];
  let textCount = 0;
  for (const el of nodes) {
    if (!el.matches('h1,h2,h3,p,label,button,a,span,small,li,td,th') || el.childElementCount ||
        !el.textContent.trim() || el.matches(':disabled')) continue;
    const s=getComputedStyle(el), c=s.color.match(/^rgb\((\d+), (\d+), (\d+)\)$/);
    if (!c || s.textShadow !== 'none' || el.closest('[aria-hidden=true]')) continue;
    const range = document.createRange(); range.selectNodeContents(el);
    const r = range.getClientRects()[0];
    if (!r || r.width < 10 || r.height < 8) continue;
    const clip = clipRect(el, false);
    const rx = r.x + r.width / 2, ry = r.y + r.height / 2;
    if (rx < clip.left || ry < clip.top || rx >= clip.right || ry >= clip.bottom) continue;
    textCount++;
    if (textSamples.length >= 250) continue;
    textSamples.push({target:selector(el), color:c.slice(1).map(Number),
      box:[r.x+scrollX,r.y+scrollY,r.width,r.height].map(Math.round),
      required:parseFloat(s.fontSize)>=24 || (parseFloat(s.fontSize)>=18.66 && Number(s.fontWeight)>=700)?3:4.5});
  }
  const props = ['fontFamily','fontSize','fontWeight','lineHeight','color','backgroundColor',
                 'borderTopLeftRadius','borderTopRightRadius','borderBottomLeftRadius','borderBottomRightRadius',
                 'paddingTop','paddingRight','paddingBottom','paddingLeft','borderTopColor','boxShadow'];
  function record(key, el, fields, level = 'error') {
    const s = getComputedStyle(el);
    const values = Object.fromEntries(fields.map(p => [p, s[p]]));
    const current = {target:selector(el), box:box(el), values};
    if (!styles[key]) styles[key] = current;
    else if (JSON.stringify(styles[key].values) !== JSON.stringify(values))
      add('local-style', el, values, styles[key].values, 'Share the same component class, or mark intentional variants with distinct keys.', level);
  }
  record('body:font', document.body, ['fontFamily']);
  const claimed = new Set();
  for (const el of nodes.filter(e=>e.hasAttribute('data-design-key'))) {
    claimed.add(el); record('key:'+el.dataset.designKey, el, props);
  }
  for (const [key, css] of Object.entries(components)) {
    const matches = Array.from(document.querySelectorAll(css)).filter(visible);
    if (!matches.length) add('missing-component', document.body, css, key,
      'Restore the shared component or correct the declared selector.');
    for (const el of matches) { claimed.add(el); record('component:'+key, el, props); }
  }
  // Advisory auto roles: shared-looking components, declared or not.
  // Recorded on every page (a dropped data-design-key must not hide a
  // forked card); review.py dedupes against declared/key findings on
  // the same element+property so coverage never double-reports.
  const autoRoles = [
    ['auto:primary', '.btn-primary,button.primary,[data-variant=primary]'],
    ['auto:secondary', '.btn-secondary,button.secondary,[data-variant=secondary]'],
    ['auto:card', '.card,[data-slot=card]'],
  ];
  for (const [key, css] of autoRoles) {
    const el = nodes.find(e=>e.matches(css));
    if (el) record(key, el, props, 'review');
  }
  for (const el of nodes.filter(e=>e.matches(
      'input[type=text],input[type=search],input[type=email],input[type=password],input[type=url],input[type=tel],input[type=number]'))) {
    const label = (el.getAttribute('aria-label') || el.placeholder || el.type)
      .toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 40);
    record('auto:input:'+label, el, props, 'review');
  }
  // Primary navigation: items and active marker, compared across pages.
  const navCandidates = Array.from(document.querySelectorAll('nav,[role=navigation]'))
    .map(nav => ({nav, links: Array.from(nav.querySelectorAll('a[href]')).filter(visible)}))
    .filter(x => x.links.length >= 2)
    .sort((a,b) => {
      const rank = x => /primary|main|sidebar|site/i.test(x.nav.getAttribute('aria-label')||'') ? 0 : 1;
      return rank(a)-rank(b) || b.links.length-a.links.length;
    });
  let nav = null;
  if (navCandidates.length) {
    const {nav: navEl, links} = navCandidates[0];
    nav = {target: selector(navEl), box: box(navEl),
      items: links.map(a => [a.textContent.trim().replace(/\s+/g,' ').slice(0,80),
                             a.getAttribute('href') || '']),
      active: links.flatMap((a,i) => (
        (a.hasAttribute('aria-current') && a.getAttribute('aria-current') !== 'false') ||
        a.getAttribute('aria-selected') === 'true' ||
        a.classList.contains('active') || a.classList.contains('current') ||
        a.dataset.active === 'true') ? [i] : [])};
  }
  const root = getComputedStyle(doc);
  const variables = {};
  for (const key of new Set([...tokens, ...Array.from(root).filter(k=>/^--(color-|font-|radius-|space-|spacing-|shadow-|text-|line-height|letter-spacing|brand|surface|background|foreground|card|popover|primary|secondary|muted|accent|destructive|border|input|ring|sidebar|chart-|on-)/.test(k) || k==='--radius')])) {
    let value = root.getPropertyValue(key).trim();
    if (value && CSS.supports('color', value)) {
      const probe = document.createElement('span');
      probe.style.cssText='display:none!important;color:'+value+'!important';
      document.body.append(probe); value = getComputedStyle(probe).color; probe.remove();
    }
    if (value) variables[key] = value;
  }
  if (Object.keys(variables).length > 300 || Object.keys(styles).length > 200)
    throw Error('Too many component or token keys');
  // Non-blocking aesthetic & anti-slop telemetry (piggybacks on existing nodes).
  const parseRgba = val => {
    const m = String(val || '').match(/^rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([0-9.]+))?\)$/);
    return m ? [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])] : null;
  };
  const rgbSat = ([r, g, b]) => {
    const mx = Math.max(r, g, b) / 255, mn = Math.min(r, g, b) / 255;
    return mx === 0 ? 0 : (mx - mn) / mx;
  };
  const rgbLum = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  const isCardLike = el => {
    if (el.matches('body,main,section,article,header,footer,nav,dialog')) return el.matches('.card,[data-slot=card]');
    if (el.matches('.card,[data-slot=card]')) return true;
    const s = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    const radius = parseFloat(s.borderTopLeftRadius) || 0;
    const hasBorder = (parseFloat(s.borderTopWidth) >= 1 && (parseRgba(s.borderTopColor)?.[3] || 0) > 0.05) ||
      (s.boxShadow && s.boxShadow !== 'none');
    return radius >= 6 && hasBorder && (r.width * r.height) >= 8000;
  };
  const cardSet = new Set(nodes.filter(isCardLike));
  const nestedCards = [];
  for (const el of cardSet) {
    let anc = el.parentElement;
    while (anc && anc !== document.body) {
      if (cardSet.has(anc)) {
        if (nestedCards.length < 5) nestedCards.push(selector(el));
        break;
      }
      anc = anc.parentElement;
    }
  }
  const purpleBlueGradient = [];
  const fontSizeSet = new Set();
  const fontFamilySet = new Set();
  let elementCount = 0;
  for (const el of nodes) {
    const r = el.getBoundingClientRect();
    const aboveFold = r.top < innerHeight && r.bottom > 0;
    const s = getComputedStyle(el);
    if (aboveFold && (el.matches(clickable) || (el.childElementCount === 0 && el.textContent.trim()))) {
      elementCount++;
    }
    if (el.childElementCount === 0 && el.textContent.trim()) {
      fontSizeSet.add(Math.round(parseFloat(s.fontSize) || 0));
      const fam = (s.fontFamily || '').split(',')[0].replace(/["']/g, '').trim().toLowerCase();
      if (fam && fontFamilySet.size < 10) fontFamilySet.add(fam);
    }
    if (purpleBlueGradient.length < 5 && s.backgroundImage && s.backgroundImage.includes('gradient(')) {
      const bgImg = s.backgroundImage.toLowerCase();
      const stops = Array.from(bgImg.matchAll(/rgba?\((\d+),\s*(\d+),\s*(\d+)/g)).map(m => [Number(m[1]), Number(m[2]), Number(m[3])]);
      const hasPurple = stops.some(([rr, gg, bb]) => bb > gg + 25 && rr >= 85 && bb >= 150) ||
        /#(?:6366f1|7c3aed|8b5cf6|a855f7|9333ea)\b/.test(bgImg);
      const hasBlueOrPink = stops.some(([rr, gg, bb]) => bb >= 160 && (bb > rr + 20 || rr >= 170)) ||
        /#(?:3b82f6|2563eb|4f46e5|60a5fa|0ea5e9|ec4899)\b/.test(bgImg);
      if (hasPurple && hasBlueOrPink && stops.length >= 2) {
        purpleBlueGradient.push(selector(el));
      } else if (/#(?:6366f1|7c3aed|8b5cf6|a855f7|9333ea)\b/.test(bgImg) && /#(?:3b82f6|2563eb|4f46e5|60a5fa|ec4899)\b/.test(bgImg)) {
        purpleBlueGradient.push(selector(el));
      }
    }
  }
  const bodyStyle = getComputedStyle(document.body);
  const h1El = headings[0];
  const h1Style = h1El ? getComputedStyle(h1El) : null;
  const primaryCtas = [];
  for (const el of items) {
    const r = el.getBoundingClientRect();
    if (r.top >= innerHeight || r.bottom <= 0 || r.width < 64 || r.height < 32) continue;
    const s = getComputedStyle(el);
    const bg = parseRgba(s.backgroundColor);
    const isMarked = el.matches('.btn-primary,button.primary,[data-variant=primary]');
    const isChromaticFill = bg && bg[3] > 0.7 && rgbSat(bg) > 0.25;
    if ((isMarked || isChromaticFill) && primaryCtas.length < 10) {
      primaryCtas.push({target: selector(el), text: (el.textContent || '').trim().slice(0, 40), box: box(el)});
    }
  }
  let repeatedCards = 0;
  const blockParents = new Set(nodes.map(e => e.parentElement).filter(Boolean));
  for (const parent of blockParents) {
    const kids = Array.from(parent.children).filter(k => visible(k) && !k.matches('script,style'));
    if (kids.length < 6) continue;
    const groupsMap = new Map();
    for (const k of kids) {
      const r = k.getBoundingClientRect();
      if (r.width < 120 || r.height < 60 || r.width * r.height < 10000) continue;
      const s = getComputedStyle(k);
      const border = (parseFloat(s.borderTopWidth) >= 1 && (parseRgba(s.borderTopColor)?.[3] || 0) > 0.05) ||
        (s.boxShadow && s.boxShadow !== 'none');
      const sig = `${k.localName}:${Math.round(r.width / 20)}:${Math.round(parseFloat(s.borderTopLeftRadius) || 0)}:${border}`;
      groupsMap.set(sig, (groupsMap.get(sig) || 0) + 1);
    }
    for (const cnt of groupsMap.values()) {
      if (cnt > repeatedCards) repeatedCards = cnt;
    }
  }
  const isBadgeBox = el => {
    if (!el || !visible(el)) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 20 || r.width > 64 || r.height < 20 || r.height > 64) return false;
    const s = getComputedStyle(el);
    if ((parseFloat(s.borderTopLeftRadius) || 0) < 6) return false;
    const bg = parseRgba(s.backgroundColor);
    if (!bg || bg[3] < 0.2 || rgbSat(bg) < 0.20) return false;
    return Boolean(el.querySelector('svg,img')) || (el.textContent || '').trim().length <= 2;
  };
  let iconBadgeHeadings = 0;
  for (const h of nodes.filter(e => e.matches('h1,h2,h3,h4'))) {
    if (isBadgeBox(h.previousElementSibling) || isBadgeBox(h.firstElementChild)) {
      iconBadgeHeadings++;
    }
  }
  const grayOnTinted = [];
  for (const el of nodes) {
    if (grayOnTinted.length >= 5) break;
    if (!el.matches('p,span,small,li,div,a,label,h2,h3') || el.childElementCount || !el.textContent.trim()) continue;
    const fg = parseRgba(getComputedStyle(el).color);
    if (!fg || fg[3] < 0.5) continue;
    const fgSat = rgbSat(fg), fgLum = rgbLum(fg);
    if (!(fgSat < 0.14 && fgLum > 0.25 && fgLum < 0.72)) continue;
    let anc = el;
    while (anc && anc !== document.documentElement) {
      const bg = parseRgba(getComputedStyle(anc).backgroundColor);
      if (bg && bg[3] >= 0.65) {
        if (rgbSat(bg) > 0.12) grayOnTinted.push(selector(el));
        break;
      }
      anc = anc.parentElement;
    }
  }
  // Only judge a specific task when the plan names its target. A bright
  // header button may be unrelated to the intended action.
  let task = null;
  if (primary) {
    const targets = Array.from(document.querySelectorAll(primary)).filter(visible);
    task = {count: targets.length, state: targets.length ? 'ambiguous' : 'missing'};
    if (targets.length === 1) {
      const el = targets[0], r = el.getBoundingClientRect();
      const x = (Math.max(r.left, 0) + Math.min(r.right, innerWidth)) / 2;
      const y = (Math.max(r.top, 0) + Math.min(r.bottom, innerHeight)) / 2;
      const hit = document.elementFromPoint(x, y);
      const state = r.top >= innerHeight || r.bottom <= 0 || r.left >= innerWidth || r.right <= 0
        ? 'outside' : !hit || !el.contains(hit) ? 'covered'
        : r.bottom > innerHeight || r.right > innerWidth || r.left < 0 || r.top < 0 ? 'partial' : 'visible';
      task = {count: 1, state, box: box(el), fill: getComputedStyle(el).backgroundColor};
    }
  }
  const aesthetic = {
    task,
    elementCount,
    bodySize: parseFloat(bodyStyle.fontSize) || 16,
    bodyWeight: Number(bodyStyle.fontWeight) || 400,
    h1Size: h1Style ? (parseFloat(h1Style.fontSize) || 0) : null,
    h1Weight: h1Style ? (Number(h1Style.fontWeight) || 400) : null,
    distinctFontSizes: fontSizeSet.size,
    fontFamilies: Array.from(fontFamilySet),
    primaryCtas,
    nestedCards,
    repeatedCards,
    iconBadgeHeadings,
    purpleBlueGradient,
    grayOnTinted,
  };
  return {width:innerWidth, height:doc.scrollHeight, issues, styles, variables, nav,
          textSamples, textCount, aesthetic,
          controls:items.length, text:!!document.body.innerText.trim()};
}
