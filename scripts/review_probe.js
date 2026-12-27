({components, tokens}) => {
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
  const modalOpen = document.querySelector('dialog:modal');
  const byParent = new Map();
  for (const el of items) {
    if (!byParent.has(el.parentElement)) byParent.set(el.parentElement, []);
    byParent.get(el.parentElement).push(el);
    const r = el.getBoundingClientRect(), x = r.x + r.width/2, y = r.y + r.height/2;
    if (x<0 || y<0 || x>=innerWidth || y>=innerHeight || el.matches(':disabled,[aria-disabled=true]') ||
        el.closest('[inert]') || (modalOpen && !el.closest('dialog:modal'))) continue;
    const hit = document.elementFromPoint(x,y);
    if (hit && !el.contains(hit) && hit.closest('label')?.control !== el)
      add('covered-control', el, selector(hit), 'unobstructed center', 'Move the covering layer or reserve space for the fixed bar.');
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
    textCount++;
    if (textSamples.length >= 250) continue;
    textSamples.push({target:selector(el), color:c.slice(1).map(Number),
      box:[r.x+scrollX,r.y+scrollY,r.width,r.height].map(Math.round),
      required:parseFloat(s.fontSize)>=24 || (parseFloat(s.fontSize)>=18.66 && Number(s.fontWeight)>=700)?3:4.5});
  }
  const props = ['fontFamily','fontSize','fontWeight','lineHeight','color','backgroundColor',
                 'borderTopLeftRadius','borderTopRightRadius','borderBottomLeftRadius','borderBottomRightRadius',
                 'paddingTop','paddingRight','paddingBottom','paddingLeft','borderTopColor','boxShadow'];
  function record(key, el, fields) {
    const s = getComputedStyle(el);
    const values = Object.fromEntries(fields.map(p => [p, s[p]]));
    const current = {target:selector(el), box:box(el), values};
    if (!styles[key]) styles[key] = current;
    else if (JSON.stringify(styles[key].values) !== JSON.stringify(values))
      add('local-style', el, values, styles[key].values, 'Share the same component class, or mark intentional variants with distinct keys.');
  }
  record('body:font', document.body, ['fontFamily']);
  for (const el of nodes.filter(e=>e.hasAttribute('data-design-key')))
    record('key:'+el.dataset.designKey, el, props);
  for (const [key, css] of Object.entries(components)) {
    const matches = Array.from(document.querySelectorAll(css)).filter(visible);
    if (!matches.length) add('missing-component', document.body, css, key,
      'Restore the shared component or correct the declared selector.');
    for (const el of matches) record('component:'+key, el, props);
  }
  if (!Object.keys(components).length) {
    const primary = nodes.find(e=>e.matches('.btn-primary,button.primary,[data-variant=primary]') && !e.hasAttribute('data-design-key'));
    if (primary) record('auto:primary', primary, props);
  }
  const root = getComputedStyle(doc);
  const variables = {};
  for (const key of new Set([...tokens, ...Array.from(root).filter(k=>/^--(color-|font-|radius-|space-|shadow-|primary$|accent$)/.test(k))])) {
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
  return {width:innerWidth, height:doc.scrollHeight, issues, styles, variables,
          textSamples, textCount,
          controls:items.length, text:!!document.body.innerText.trim()};
}
