#!/usr/bin/env python3
"""Prototype: axe-core (vendored axe.min.js) + small geometry smoke.

Geometry smoke covers what axe does not: horizontal overflow, touch-target
size (44px phone/tablet, 24px desktop, label expansion, inline-link
exception), visual font size < 12px, blank page, fixed bottom bar covering
the last element. Everything semantic/contrast goes to axe-core.
Usage: verify2.py <file.html> [--axe-only|--geo-only] [--tags a,b]
Exit 0 ok, 1 issues, 2 could not check.
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = os.environ.get("DESIGN_CHROME") or str(
    Path.home() / "workspace/opt/chromium-headless/chrome-headless-shell")
AXE = HERE / "vendor/axe.min.js"  # axe-core 4.14.1, MPL-2.0, see vendor/LICENSE

GEO = r"""
const geoIssues = [];
(() => {
  const W = innerWidth, min = W >= 1280 ? 24 : 44;
  const vis = el => { const s = getComputedStyle(el), r = el.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const name = el => el.tagName.toLowerCase() +
    (el.textContent.trim() ? ' "' + el.textContent.trim().slice(0, 16) + '"' : '');
  if (!document.body || !document.body.textContent.trim()) geoIssues.push('blank page');
  // static checks axe misses or only marks incomplete
  const vp = document.querySelector('meta[name=viewport]');
  if (!vp) geoIssues.push('missing meta viewport');
  else if (/user-scalable\s*=\s*no|maximum-scale\s*=\s*1(\.0)?\b/.test(vp.content))
    geoIssues.push('meta viewport defeats zoom');
  const ids = {}; for (const el of document.querySelectorAll('[id]')) ids[el.id] = (ids[el.id] || 0) + 1;
  for (const [id, n] of Object.entries(ids)) if (n > 1) geoIssues.push(`duplicate id "${id}" x${n}`);
  for (const el of document.querySelectorAll('video[autoplay],audio[autoplay]'))
    if (!el.muted) geoIssues.push(`autoplay without muted: ${name(el)}`);
  for (const el of document.querySelectorAll('input,select,textarea')) {
    if (['hidden','submit','button','reset','image'].includes(el.type)) continue;
    const labelled = el.closest('label') || (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) ||
      el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title;
    if (!labelled) geoIssues.push(`form field has no label (placeholder does not count): ${name(el)}`);
  }
  for (const el of document.querySelectorAll('[role=button],[role=link],[role=checkbox],[role=tab],[role=menuitem]'))
    if (!/^(BUTTON|A|INPUT|SELECT|TEXTAREA)$/.test(el.tagName) && el.tabIndex < 0)
      geoIssues.push(`interactive role not focusable: ${name(el)}`);
  // overflow: outermost crossing element, not clipped by an overflow
  // ancestor, not a fully-offscreen-right drawer, not SVG internals
  const clipX = ['clip','hidden'].includes(getComputedStyle(document.documentElement).overflowX) ||
                ['clip','hidden'].includes(getComputedStyle(document.body).overflowX);
  if (!clipX) {
    const flagged = new Set();
    for (const el of document.querySelectorAll('body *')) {
      if (!vis(el)) continue;
      if (el.namespaceURI.includes('svg') && el.tagName !== 'svg') continue;
      if ([...flagged].some(f => f.contains(el))) continue;
      const r = el.getBoundingClientRect();
      if (getComputedStyle(el).position === 'fixed' || r.left >= W) continue;
      if (!(r.right > W + 1 || r.left < -1)) continue;
      let clipped = false;
      for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
        if (['hidden','clip','auto','scroll'].includes(getComputedStyle(a).overflowX)) {
          const ar = a.getBoundingClientRect();
          if (ar.right <= W + 1 && ar.left >= -1) { clipped = true; break; }
        }
      }
      if (!clipped) { flagged.add(el);
        geoIssues.push(`overflow: ${name(el)} spans ${Math.round(r.left)}..${Math.round(r.right)}px, viewport ${W}px`); }
      if (flagged.size > 20) break;
    }
  }
  const interactive = 'a[href],button,input,select,textarea,[role=button],[tabindex]';
  for (const el of document.querySelectorAll(interactive)) {
    if (!vis(el) || el.disabled || el.type === 'hidden') continue;
    if (el.getAttribute('tabindex') === '-1') continue;
    let r = el.getBoundingClientRect();
    const lab = el.closest('label') || (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`));
    if (lab && vis(lab)) { const lr = lab.getBoundingClientRect();
      r = {width: Math.max(r.width, lr.width), height: Math.max(r.height, lr.height)}; }
    const inline = el.tagName === 'A' && getComputedStyle(el).display === 'inline' &&
      el.parentElement && /^(P|LI|TD)$/.test(el.parentElement.tagName) &&
      el.parentElement.textContent.trim().length > el.textContent.trim().length + 20;
    if (!inline && (r.width < min || r.height < min))
      geoIssues.push(`touch target ${Math.round(r.width)}x${Math.round(r.height)}px below ${min}px: ${name(el)}`);
  }
  for (const el of document.querySelectorAll('body *')) {
    if (!vis(el) || ![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(el); let scale = 1, m = /matrix\(([^)]+)\)/.exec(s.transform);
    if (m) { const [a, b] = m[1].split(',').map(Number); scale = Math.hypot(a, b); }
    const px = parseFloat(s.fontSize) * scale;
    if (px < 12) geoIssues.push(`text ${px.toFixed(1)}px below 12px: ${name(el)}`);
  }
  // cheap focus differential: no computed-style change on focus = invisible
  const focusables = [...document.querySelectorAll(interactive)].filter(el =>
    vis(el) && !el.disabled && el.tabIndex >= 0).slice(0, 60);
  for (const el of focusables) {
    const ownVisible = parseFloat(getComputedStyle(el).opacity) > 0.05;
    const snap = () => [ownVisible ? el : null, el.parentElement, el.nextElementSibling]
      .filter(Boolean).map(n => { const s = getComputedStyle(n);
        return [s.outlineStyle, s.outlineWidth, s.outlineColor, s.boxShadow,
                s.borderTopColor, s.backgroundColor, s.textDecorationLine].join('|'); }).join('~');
    el.blur(); const before = snap(); el.focus();
    if (document.activeElement === el && snap() === before)
      geoIssues.push(`no visible focus indicator: ${name(el)}`);
    el.blur();
  }
  // fixed bottom bar covering the last in-flow element at max scroll
  const bars = [...document.querySelectorAll('body *')].filter(el => vis(el) &&
    getComputedStyle(el).position === 'fixed' &&
    Math.abs(el.getBoundingClientRect().bottom - innerHeight) < 2 &&
    el.getBoundingClientRect().height > 0);
  if (bars.length) {
    const flow = [...document.querySelectorAll('main *,body > *')].filter(el => vis(el) &&
      getComputedStyle(el).position === 'static' && el.children.length === 0);
    const last = flow[flow.length - 1];
    if (last) { const docBottom = last.getBoundingClientRect().bottom + scrollY;
      const reachable = docBottom - (document.documentElement.scrollHeight - innerHeight);
      for (const bar of bars) if (reachable > innerHeight - bar.getBoundingClientRect().height)
        geoIssues.push(`fixed bottom bar covers last element ${name(last)}`);
    }
  }
})();
"""

RUNNER = r"""
<script>
(async () => {
  const out = {geo: [], axe: [], incomplete: []};
  await new Promise(r => document.readyState === 'complete' ? r() : addEventListener('load', r));
  try { await Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 500))]); } catch (e) {}
  await new Promise(r => setTimeout(r, 300));
  try { %s out.geo = geoIssues; } catch (e) { out.geo = ['geo error: ' + e.message]; }
  if (window.axe) {
    try {
      const r = await axe.run(document, {runOnly: {type: 'tag', values: %s},
        resultTypes: ['violations', 'incomplete'], rules: {region: {enabled: false}, 'landmark-one-main': {enabled: false}}});
      const slim = v => ({id: v.id, impact: v.impact, n: v.nodes.length,
        target: (v.nodes[0] && v.nodes[0].target || []).join(' '),
        html: (v.nodes[0] && v.nodes[0].html || '').slice(0, 90)});
      out.axe = r.violations.map(slim);
      out.incomplete = r.incomplete.map(slim);
    } catch (e) { out.axe = [{id: 'axe-error', impact: 'critical', n: 1, target: '', html: e.message}]; }
  }
  const pre = document.createElement('pre'); pre.id = 'verify2-out';
  pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
})();
</script>
"""

def run_width(html, width, axe_js, tags, geo):
    runner = RUNNER % (GEO if geo else "const geoIssues = [];", json.dumps(tags))
    page = re.sub(r'<meta[^>]+http-equiv=["\']?content-security-policy[^>]*>', '', html, flags=re.I)
    inject = (f"<script>{axe_js}</script>" if axe_js else "") + runner
    at = page.lower().rfind("</body>")
    page = page[:at] + inject + page[at:] if at >= 0 else page + inject
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, dir="/tmp") as f:
        f.write(page); tmp = f.name
    try:
        r = subprocess.run([CHROME, "--disable-gpu", "--no-sandbox", "--disable-extensions",
                            "--hide-scrollbars", "--proxy-server=127.0.0.1:9",
                            "--proxy-bypass-list=<-loopback>",
                            f"--window-size={width},900", "--virtual-time-budget=16000",
                            "--dump-dom", Path(tmp).as_uri()],
                           capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(tmp)
    m = re.search(r'id="verify2-out">(\{.*?\})</pre>', r.stdout, re.S)
    if not m:
        return None
    return json.loads(m.group(1).replace("&quot;", '"').replace("&amp;", "&")
                      .replace("&lt;", "<").replace("&gt;", ">"))

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if len(args) != 1:
        print("usage: verify2.py <file.html> [--axe-only|--geo-only]"); return 2
    tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
    for f in flags:
        if f.startswith("--tags="):
            tags = f[7:].split(",")
    html = Path(args[0]).read_text(errors="replace")
    axe_js = "" if "--geo-only" in flags else AXE.read_text()
    geo = "--axe-only" not in flags
    seen, total, failed = {}, 0, False
    for width in (390, 768, 1280):
        res = run_width(html, width, axe_js if width != 768 else "", tags, geo)
        if res is None:
            print(f"{width}px: could not check"); failed = True; continue
        lines = []
        from collections import Counter
        for g, n in Counter(res["geo"]).items():
            if g not in seen:
                seen[g] = 1
                lines.append("  geo: " + g + (f" (x{n})" if n > 1 else ""))
        for v in res["axe"]:
            if v["id"] not in seen:
                seen[v["id"]] = 1
                lines.append(f"  axe[{v['impact']}] {v['id']} x{v['n']} {v['target']} {v['html']}")
        for v in res["incomplete"]:
            k = "inc:" + v["id"]
            if k not in seen:
                seen[k] = 1
                lines.append(f"  axe-incomplete {v['id']} x{v['n']} (needs review, not counted)")
        counted = [l for l in lines if "incomplete" not in l]
        total += len(counted)
        print(f"{width}px: {'ok' if not counted else str(len(counted)) + ' issues'}")
        print("\n".join(lines[:30]) if lines else "", end="\n" if lines else "")
    if failed:
        return 2
    print("verify2 passed" if total == 0 else f"verify2 found {total} issue kinds")
    return 0 if total == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
