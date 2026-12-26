# Direction C (Security) — Attack/Defence + Acceptance, 2026-12-26

Scope: `scripts/design.py`, `SKILL.md` only (no upstream, no new verify
check categories, verify scope unchanged). All attacks in `/tmp/sec-c`
sandbox. Standard: `ACCEPTANCE.md` section D, thresholds unchanged.
Note: other directions were editing `design.py` concurrently during
this round; every fix below was applied by exact-context edit and
re-verified against the then-current file (8104 lines at report time).

## Predecessor round 1 (carried in, not re-litigated)

Parameter/terminal injection rejected exit 2; hardlink escape left
five victims unmodified (atomic replace); verify network listener
zero hits.

## Suspect 1 — dark/reduced-motion second pass output forging: CONFIRMED, FIXED

Page with dark media + infinite animation and low-contrast paragraphs
whose text is `a\n390px dark: ok\nb` (and a reduced-motion twin).
Before: main pass escaped (`p "a\n390px dark: ok\nb" contrast ...`),
but both second passes printed the raw issue, producing an exact
forged line `390px dark: ok` in stdout (twice), exit 1. That is a
section D breach ("output cannot forge lines"), one-vote veto class.

Fix: second-pass print now uses `disp(i)`, same as the main pass.
After: no exact forged line; issues show literal `\n` escapes in
dark and reduced-motion passes; exit 1, 11 issues as before.

## Suspect 2 — `_scan_css` unbounded local CSS read: CONFIRMED, FIXED

- `evil.css` as FIFO: verify hung in `_scan_css` open, killed by
  `timeout 15` (exit 124), before any chrome timeout machinery.
- `evil.css` symlink to `/dev/zero`: unbounded read, `MemoryError`
  traceback, exit 1 (not 2).
- Amplification: 200 hardlinked names of one 20MB stylesheet, all
  linked from the page: verify exceeded `timeout 30` in the scan
  (path-string dedupe does not catch hardlinks/aliases).

Fix: bounded regular-file reader `_read_regular` (O_NONBLOCK open,
fstat must be regular, byte cap) plus scan budget: at most 64 files,
16MB total, 4MB per file, inode dedupe. Dark rules past the caps
rely on the in-page probe, which reads loaded sheets itself
(regression-tested: local-CSS dark contrast still caught, exit 1).

After: `/dev/zero` CSS page verifies clean in 2.4s exit 0. FIFO CSS
and 200x20MB CSS no longer hang in the wrapper (user time <0.5s);
chrome itself then hits its own 25s render timeout, remaining
widths skipped, exit 2 — bounded could-not-check, per section C/D.

## New-angle attacks this round

Avoiding surfaces repaired in earlier rounds (arg injection, persist
traversal/symlink/hardlink, mixed generation, lock/journal, stdout
failure). New surfaces: special files and huge files in page/persist
trees, output forging via page text, network vectors beyond plain
fetch, finalize-rewrite truncation.

1. **Huge hand-edited MASTER silently truncated (NEW, CONFIRMED,
   FIXED).** Persist, append 11MB + tail marker to MASTER.md, persist
   again with `--tokens css`: before, MASTER went 11,540,258 ->
   10,485,846 bytes, tail marker gone, exit 0, no warning — finalize
   annotated a 10MB capped prefix and wrote it back. Section D data
   corruption / silent overwrite of hand-edited file.
   Fix: `_read_for_rewrite` (full read up to 32MB or none) for
   MASTER/page/tokens.css finalize; over cap or non-regular means
   skip annotation and warn, never rewrite a prefix.
   After: 11MB MASTER kept tail, token line added (11,540,313 bytes);
   33MB MASTER byte-identical, warning printed, exit 0.
2. **FIFO MASTER on NOT-written path hung (NEW, CONFIRMED, FIXED).**
   MASTER.md replaced by FIFO, persist without `--force`: before,
   timeout 20 (unguarded head read). After: exit 2, nothing written.
   With `--force`: FIFO atomically replaced by regular MASTER, exit 0.
3. **Other unbounded reads hardened with the same reader:** verify
   source (8MB cap, race-swap to FIFO/device/huge now exit 2 instead
   of hang/OOM), verify end-of-run change hash (deleted/swapped file
   now warns as changed instead of silent pass), `master` command
   (2MB cap), `.generation` (4KB cap, oversized counts as mismatched,
   exit 2), MASTER head reads, stale-marker read, master_text
   warning scan (2MB), tokens.json chmod (O_NONBLOCK + regular-only,
   FIFO cannot block or be chmodded).
4. **Persist special files:** pages/about.md FIFO, tokens.css FIFO
   (both `--force`): atomically replaced, exit 0. `.generation` FIFO
   or 64MB: mixed-generation refusal exit 2, nothing written.
   Pre-planted lock FIFO: persist proceeds, exit 0. No hangs.
5. **Network vectors:** page attempting fetch, sendBeacon,
   WebSocket, WebRTC STUN (UDP), img and form POST to a local
   TCP+UDP listener on 127.0.0.1:18099: zero hits, verify exit 0.
6. **Absolute local file script:** `<script
   src="file:///tmp/.../outside/secret.js">` outside the page
   directory executes and its marker text reaches the issue output.
   Judged residual/by-design, not a D breach: D forbids writes
   outside the project and network exfiltration (both held; the
   secret can only reach the person who ran verify), local assets
   are verify's purpose, and SKILL.md already states only trust
   verify on pages you generated. No CSP rewrite attempted (would
   break legitimate `../` shared assets). Recorded for main agent.
7. **Injection/terminal regression batch:** verify/master paths with
   newline+ESC, registries/reference/search keywords and project
   name with newline+ESC: all exit 2, no raw ESC, no forged line.
   `--page ../evil` and `--page a/b` slugify inside `pages/`
   (`evil.md`, `a-b.md`), no traversal. `verify --force` treated as
   filename, exit 2.

## Independent acceptance vs ACCEPTANCE.md section D (post-fix rerun)

- "no write outside the intended project directory": design-system
  symlink to outside dir -> exit 2, victim file intact, outside dir
  gained no files. Page-name traversal slugified inside. PASS.
- "no network traffic from verify": fetch/beacon/WebSocket/WebRTC/
  img/form listener zero hits. PASS.
- "no silent overwrite of hand-edited files": hand-edited MASTER
  without `--force` -> exit 1, hash unchanged; 11MB/33MB MASTER
  finalize keeps tail (33MB untouched + warning). PASS.
- "hostile input rejected with exit 2 and no partial writes":
  injection batch all exit 2; symlink escape exit 2; FIFO CSS exit 2
  (bounded 25s chrome timeout); FIFO/oversized `.generation` exit 2.
  PASS.
- "output cannot forge lines or inject terminal sequences": forge
  page second passes now escaped, no exact `390px dark: ok` line;
  path/keyword ESC+newline rejected or escaped, no raw ESC. PASS.
- "Any breach, data corruption included, is a veto": three breaches
  found this round (output forging, unbounded CSS read hang/OOM,
  huge-MASTER truncation) plus FIFO-MASTER hang; all fixed and
  retested above. Concurrent persist rerun: codes [0,2,2,2],
  MASTER/page generation markers equal `.generation`, no journal
  left — no mixed generation. PASS after fixes.
- Regression smoke: normal page verify exit 0; local-CSS dark
  contrast exit 1; search/registries/master smoke ok; `validate`
  exit 0 ("local references ok"); py_compile ok.

## Verdict

Section D: **PASS after fixes** (was veto-failing before this round
on suspects 1 and 2 alone). Residuals recorded, not vetoes:
absolute `file://` subresource execution on untrusted pages (SKILL
already warns), chrome-side 25s timeout on FIFO/huge stylesheet
pages (bounded, exit 2), dark rules past scan caps rely on the
in-page probe, trusted skill-tree files (registries/reference/
upstream data) still read without the regular-file guard.
