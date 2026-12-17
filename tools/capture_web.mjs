// Screenshots of the web view, for the documentation (run with Node + Playwright):
//   node tools/capture_web.mjs http://localhost:8765 out/web 1 0     one screenshot -> out/web.png
//   node tools/capture_web.mjs http://localhost:8765 out/web 60 100  60 frames, 100 ms apart -> out/web-000.png ...
// tools/frames_to_gif.py turns a frame sequence into a GIF.
import { chromium } from 'playwright';

const [url = 'http://localhost:8765', out = 'web', frames = '1', interval = '0', width = '1100', height = '700'] =
  process.argv.slice(2);
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: +width, height: +height }, deviceScaleFactor: 1 });
await page.goto(url);
for (let i = 0; i < 120; i++) {  // wait until the simulator answers and robots are drawn
  if (await page.evaluate(() => document.getElementById('conn').style.display === 'none')) break;
  await page.waitForTimeout(500);
}
await page.waitForTimeout(1500);
const n = +frames;
for (let i = 0; i < n; i++) {
  const path = n === 1 ? `${out}.png` : `${out}-${String(i).padStart(3, '0')}.png`;
  await page.screenshot({ path });
  if (+interval) await page.waitForTimeout(+interval);
}
await browser.close();
