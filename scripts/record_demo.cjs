// Records the dashboard walkthrough for the submission video.
//
//   docker run --rm --network host -v "$PWD":/w -w /w \
//     --entrypoint node ghcr.io/puppeteer/puppeteer:latest scripts/record_demo.cjs
//
// Writes JPEG frames plus a timings.json to OUT_DIR; the host muxes them with
// ffmpeg. Frames carry their real capture timestamps rather than an assumed
// frame rate, so the encoded clip matches what actually happened on screen.
//
// Why script this instead of screen-recording by hand: the narration block this
// accompanies is 46.8 seconds, measured. A human take lands somewhere near that
// and has to be redone whenever the script or the UI moves. This lands on it
// exactly, every time.
//
// Puppeteer does not draw a cursor, so one is injected. Movement is eased —
// teleporting coordinates read as fake immediately.

const puppeteer = require('puppeteer');
const fs = require('fs');
const path = require('path');

const APP = process.env.APP_URL || 'http://127.0.0.1:8899';
const DL = process.env.DL_URL || 'http://127.0.0.1:8898';
const OUT = process.env.OUT_DIR || '/w/frames';
const W = 1920, H = 1080;

const sleep = ms => new Promise(r => setTimeout(r, ms));

// ── injected into the page ──────────────────────────────────────────────────
const CURSOR_KIT = () => {
  const c = document.createElement('div');
  c.id = '__cur';
  c.innerHTML = `<svg width="28" height="28" viewBox="0 0 28 28">
    <path d="M5 3 L5 21 L10 16.5 L13.5 24 L17 22.5 L13.5 15.5 L20 15 Z"
      fill="#0b1220" stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
  Object.assign(c.style, {
    position: 'fixed', left: '0', top: '0', zIndex: '2147483647',
    pointerEvents: 'none', transform: 'translate(960px,540px)',
    filter: 'drop-shadow(0 2px 6px rgba(0,0,0,.45))',
  });
  document.body.appendChild(c);

  let cx = 960, cy = 540;
  window.__pos = () => ({ x: cx, y: cy });

  const ease = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

  window.__move = (x, y, ms) => new Promise(res => {
    const sx = cx, sy = cy, t0 = performance.now();
    (function step(now) {
      const p = Math.min(1, (now - t0) / ms), e = ease(p);
      cx = sx + (x - sx) * e; cy = sy + (y - sy) * e;
      c.style.transform = `translate(${cx}px,${cy}px)`;
      p < 1 ? requestAnimationFrame(step) : res();
    })(t0);
  });

  // A click the viewer can see: the cursor dips, and a ring expands from it.
  window.__ripple = () => {
    const r = document.createElement('div');
    Object.assign(r.style, {
      position: 'fixed', left: (cx - 14) + 'px', top: (cy - 14) + 'px',
      width: '28px', height: '28px', borderRadius: '50%',
      border: '2px solid rgba(8,145,178,.95)', zIndex: '2147483646',
      pointerEvents: 'none', transition: 'all .45s ease-out',
    });
    document.body.appendChild(r);
    requestAnimationFrame(() => {
      r.style.transform = 'scale(2.6)'; r.style.opacity = '0';
    });
    setTimeout(() => r.remove(), 500);
  };
};

async function moveTo(page, sel, ms = 700, dx = 0, dy = 0) {
  const box = await page.evaluate((s, ddx, ddy) => {
    const el = typeof s === 'string' ? document.querySelector(s) : null;
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.left + r.width / 2 + ddx, y: r.top + r.height / 2 + ddy };
  }, sel, dx, dy);
  if (!box) throw new Error(`selector not found: ${sel}`);
  await page.evaluate((x, y, m) => window.__move(x, y, m), box.x, box.y, ms);
  await sleep(ms + 40);
  return box;
}

async function clickHere(page) {
  const { x, y } = await page.evaluate(() => window.__pos());
  await page.evaluate(() => window.__ripple());
  await page.mouse.click(x, y);
  await sleep(120);
}

(async () => {
  // Clear contents rather than the directory itself — OUT is usually a bind
  // mount, and removing a mount point fails with EBUSY.
  fs.mkdirSync(OUT, { recursive: true });
  for (const f of fs.readdirSync(OUT)) fs.rmSync(path.join(OUT, f), { force: true });
  for (const f of fs.readdirSync('/w/dl')) fs.rmSync(path.join('/w/dl', f), { force: true });

  const browser = await puppeteer.launch({
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--force-color-profile=srgb',
           `--window-size=${W},${H}`, '--hide-scrollbars'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });

  const client = await page.target().createCDPSession();
  await client.send('Page.setDownloadBehavior', {
    behavior: 'allow', downloadPath: '/w/dl',
  });

  // Record in the light theme. The dark one looks good on a monitor at night
  // and washes out entirely on a projector, which is where this gets watched.
  await page.goto(APP, { waitUntil: 'domcontentloaded' });
  await page.evaluate(() => localStorage.setItem('sharkfin-theme', 'light'));
  await page.goto(`${APP}/dashboard`, { waitUntil: 'networkidle0' });
  await page.waitForFunction(() => document.querySelectorAll('ul li').length > 5,
    { timeout: 20000 });
  await page.waitForFunction(
    () => document.documentElement.getAttribute('data-theme') === 'light',
    { timeout: 8000 });
  // Feed rows carry a "3 jam lalu" style relative time; let it settle so the
  // first frames are not mid-render.
  await sleep(1200);
  await page.evaluate(CURSOR_KIT);

  // ── capture ───────────────────────────────────────────────────────────────
  const frames = [];
  client.on('Page.screencastFrame', async ({ data, sessionId, metadata }) => {
    frames.push({ t: metadata.timestamp, n: frames.length });
    fs.writeFileSync(path.join(OUT, `f${String(frames.length - 1).padStart(5, '0')}.jpg`),
      Buffer.from(data, 'base64'));
    try { await client.send('Page.screencastFrameAck', { sessionId }); } catch {}
  });
  await client.send('Page.startScreencast', {
    format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H, everyNthFrame: 1,
  });
  const T0 = Date.now();
  const mark = label => console.log(`  ${((Date.now() - T0) / 1000).toFixed(1)}s  ${label}`);

  // 1. Stat cards — what the analyst sees on opening (0–4s)
  mark('stat cards');
  await page.evaluate(() => window.__move(420, 300, 900));
  await sleep(3400);

  // 2. The feed, and the score on every row (4–9s)
  mark('feed + scores');
  await moveTo(page, 'ul li:nth-child(2)', 800, 420, 0);
  await sleep(700);
  await moveTo(page, 'ul li:nth-child(4)', 700, 420, 0);
  await sleep(600);
  await moveTo(page, 'ul li:nth-child(6)', 700, 420, 0);
  await sleep(900);

  // 3. Filter to CRITICAL (9–14s)
  mark('filter kritis');
  await moveTo(page, 'select', 850);
  await clickHere(page);
  await page.select('select', 'CRITICAL');
  await sleep(1700);

  // 4. Open the worst finding (14–18s)
  mark('open finding');
  await moveTo(page, 'ul li:nth-child(1)', 800, 300, 0);
  await clickHere(page);
  await page.waitForSelector('aside', { timeout: 8000 });
  await sleep(1800);

  // 5. Redacted preview and the detected entities (18–26s)
  mark('preview + entities');
  await page.evaluate(() => {
    const a = document.querySelector('aside');
    a && a.scrollTo({ top: 220, behavior: 'smooth' });
  });
  await sleep(2200);
  await page.evaluate(() => window.__move(1560, 430, 700));
  await sleep(3400);

  // 6. Risk factors — the transparency claim, do not rush this (26–33s)
  mark('risk factors');
  await page.evaluate(() => {
    const h = [...document.querySelectorAll('aside h3')]
      .find(e => e.textContent.includes('Faktor'));
    h && h.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });
  await sleep(2300);
  await page.evaluate(() => window.__move(1560, 560, 800));
  await sleep(4000);

  // 7. Mark it verified (33–38s)
  mark('status verified');
  const sel = await page.evaluate(() => {
    const s = [...document.querySelectorAll('aside select')][0];
    if (!s) return null;
    s.scrollIntoView({ behavior: 'smooth', block: 'center' });
    return true;
  });
  await sleep(1100);
  if (sel) {
    await moveTo(page, 'aside select', 800);
    await clickHere(page);
    await page.evaluate(() => {
      const s = document.querySelector('aside select');
      s.value = 'VERIFIED';
      s.dispatchEvent(new Event('change', { bubbles: true }));
    });
  }
  await sleep(2600);

  // 8. Generate the OJK draft (38–44s)
  mark('ojk draft');
  const btn = await page.evaluateHandle(() =>
    [...document.querySelectorAll('aside button')]
      .find(b => b.textContent.includes('Draft Notifikasi OJK')));
  await page.evaluate(b => b.scrollIntoView({ behavior: 'smooth', block: 'center' }), btn);
  await sleep(900);
  const bb = await btn.boundingBox();
  await page.evaluate((x, y) => window.__move(x, y, 850),
    bb.x + bb.width / 2, bb.y + bb.height / 2);
  await sleep(1000);          // tooltip appears on hover — let it be read
  await page.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2);
  await sleep(2000);
  await page.evaluate(() => window.__ripple());
  await page.evaluate(b => b.click(), btn);
  await sleep(2000);

  // 9. The real downloaded file, opened (44–48s)
  mark('open draft file');
  const files = fs.existsSync('/w/dl') ? fs.readdirSync('/w/dl').filter(f => f.endsWith('.txt')) : [];
  if (files.length) {
    await page.goto(`${DL}/${encodeURIComponent(files[0])}`, { waitUntil: 'domcontentloaded' });
    // Screencast stops at a document swap. Without restarting it the recording
    // ends on the dashboard and the draft — the payoff of the whole sequence —
    // never appears.
    await client.send('Page.startScreencast', {
      format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H, everyNthFrame: 1,
    });
    // Browsers render text/plain in a small default face; scale it up so the
    // [BELUM RESMI] marker and the [ISI ...] placeholders are legible on video.
    await page.addStyleTag({ content: `
      body{background:#ffffff;color:#0b1220;font-family:ui-monospace,monospace;
           font-size:18px;line-height:1.8;padding:48px 72px;white-space:pre-wrap}` });
    await sleep(1500);
    await page.evaluate(() => window.scrollTo({ top: 420, behavior: 'smooth' }));
    await sleep(4000);
  } else {
    console.log('  !! no download captured');
    await sleep(3500);
  }

  mark('done');
  await client.send('Page.stopScreencast');
  await sleep(300);

  const t0 = frames.length ? frames[0].t : 0;
  fs.writeFileSync(path.join(OUT, 'timings.json'),
    JSON.stringify(frames.map(f => ({ n: f.n, t: +(f.t - t0).toFixed(4) })), null, 0));
  console.log(`frames: ${frames.length}  span: ${(frames.at(-1).t - t0).toFixed(2)}s`);

  await browser.close();
})();
