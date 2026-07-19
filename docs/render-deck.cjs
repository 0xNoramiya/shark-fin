// Renders docs/pitch-deck.html to a PDF + per-slide PNGs for visual QA.
//
//   docker run --rm -v "$PWD":/work -w /work --entrypoint node \
//     ghcr.io/puppeteer/puppeteer:latest docs/render-deck.cjs
//
// Fonts are embedded in the HTML as base64, so rendering needs no network and
// the output is byte-stable across machines.
const puppeteer = require('puppeteer');
const fs = require('fs');

const W = 1280, H = 720;

(async () => {
  const outDir = '/work/.deckshots';
  fs.rmSync(outDir, { recursive: true, force: true });
  fs.mkdirSync(outDir, { recursive: true });

  const browser = await puppeteer.launch({
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--force-color-profile=srgb'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 2 });
  await page.goto('file:///work/docs/pitch-deck.html', { waitUntil: 'networkidle0' });
  await page.evaluate(() => document.fonts.ready);

  const slides = await page.$$('.slide');
  console.log('slides:', slides.length);

  // A slide taller than the page silently crops in the PDF, so check before rendering.
  const overflow = await page.$$eval('.slide', (els, h) => els
    .map((e, i) => ({ n: i + 1, h: e.scrollHeight }))
    .filter(s => s.h > h), H);
  if (overflow.length) {
    overflow.forEach(s => console.log(`  OVERFLOW slide ${s.n}: ${s.h}px > ${H}px`));
  } else {
    console.log('  no overflow — every slide fits 1280x720');
  }

  for (let i = 0; i < slides.length; i++) {
    await slides[i].screenshot({ path: `${outDir}/slide-${String(i + 1).padStart(2, '0')}.png` });
  }

  await page.pdf({
    path: '/work/docs/pitch-deck.pdf',
    width: `${W}px`, height: `${H}px`,
    printBackground: true,
    pageRanges: `1-${slides.length}`,
  });

  const kb = fs.statSync('/work/docs/pitch-deck.pdf').size / 1024;
  console.log(`PDF: ${kb.toFixed(0)} KB (limit 5120 KB)`);
  await browser.close();
})();
