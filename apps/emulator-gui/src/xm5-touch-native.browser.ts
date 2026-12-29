import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from 'playwright';
import type { DesktopBridge } from './launch';
const output = process.env.FUJIMOD_XM5_TEST_OUTPUT;
if (!output) throw Error('Missing native test directory');
async function waitFile(name: string, timeout = 300000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    try { const value = await readFile(join(output!, name), 'utf8'); if (value) return value; } catch { }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw Error('Native evidence missing: ' + name);
}
const endpoint = await waitFile('endpoint', 600000);
const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({ viewport: { width: 1800, height: 1100 } });
  await context.addInitScript((endpoint) => {
    const camera = { id: 'xm5', configuration: 'xm5-130', body: 'xm5', model: 'X-M5', firmware: 'xm5-130', endpoint };
    const bridge = {
      chooseUpdate: async () => undefined, launch: async () => camera,
      launcherCameras: async () => [], chooseSdCard: async () => undefined,
      openCamera: async () => camera, launcherSetups: async () => [],
      chooseSetup: async () => undefined, openSetup: async () => camera,
      connect: async () => camera, launchConnection: async () => undefined,
      connection: async () => endpoint, sessionTools: async () => ({ restartable: false }),
      restart: async () => {}, revealLog: async () => {}, log: async () => {},
      pointsPerInch: async () => null, screenChanges: () => () => {}, close: async () => {},
    } satisfies DesktopBridge;
    (window as Window & { fujimodDesktop?: DesktopBridge }).fujimodDesktop = bridge;
  }, endpoint);
  const page = await context.newPage();
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('http://localhost:1420', { waitUntil: 'domcontentloaded' });
  const lcd = page.locator('#lcd-source');
  await page.waitForFunction(() => {
    const canvas = document.querySelector<HTMLCanvasElement>('#lcd-source');
    return !!canvas && canvas.style.touchAction === 'none' &&
      Number(document.querySelector('#viewer')?.getAttribute('data-frames')) > 0;
  }, { }, { timeout: 300000 });
  async function point(x: number, y: number) {
    return lcd.evaluate((el, target) => {
      const canvas = el as HTMLCanvasElement;
      const r = canvas.getBoundingClientRect();
      const scale = Math.min(r.width / canvas.width, r.height / canvas.height);
      const w = canvas.width * scale, h = canvas.height * scale;
      return { x: r.left + (r.width - w) / 2 + (target.x + .5) * w / 720,
        y: r.top + (r.height - h) / 2 + (target.y + .5) * h / 480 };
    }, { x, y });
  }
  const a = await point(125, 350);
  assert.equal(await page.evaluate(({x,y}) => document.elementFromPoint(x,y)?.id, a), 'lcd-source');
  await page.mouse.move(a.x, a.y);
  await page.mouse.down();
  await waitFile('verified-1');
  const b = await point(240, 200);
  await page.mouse.move(b.x, b.y);
  await waitFile('verified-2');
  await page.mouse.up();
  await waitFile('verified-3');
  assert.match(await waitFile('complete'), /3 reports, zero errors, release stable/);
  assert.deepEqual(errors, []);
  console.log('Actual desktop App, LCD pointer, WebRTC RPC, native stock guest: press, drag, release verified.');
} finally { await browser.close(); }
