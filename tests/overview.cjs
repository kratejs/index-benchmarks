// Synthetic campaign and review cases stay in a disposable directory.
// Set INDEX_REPORT to additionally exercise a verified check-apps report.
const { chromium, firefox, webkit } = require('playwright');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const { pathToFileURL } = require('node:url');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');

(async () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'index-views-'));
  let browser;
  try {
    const engine = process.env.WA_BROWSER || 'chromium';
    const settings = {};
    if (engine === 'firefox' && process.platform === 'darwin') {
      for (const dir of [
        'Library/Application Support/Firefox/Profiles',
        'Library/Caches/Firefox',
        'Downloads',
        'Desktop',
        'Documents',
      ])
        fs.mkdirSync(path.join(temp, dir), { recursive: true });
      settings.env = { ...process.env, HOME: temp, CFFIXED_USER_HOME: temp };
    }
    execFileSync(process.env.PYTHON || 'python3', ['-B', 'tests/overview_fixture.py', temp], {
      env: { ...process.env, PYTHONPATH: process.cwd() },
    });
    browser = await { chromium, firefox, webkit }[engine].launch(settings);
    const errors = [];
    async function open(name, target) {
      const p = await browser.newPage({ viewport: { width: 1366, height: 920 }, colorScheme: 'light' });
      p.on('pageerror', (e) => errors.push(e.message));
      p.on('request', (r) => {
        if (/^https?:/.test(r.url())) errors.push('external asset ' + r.url());
      });
      p.setDefaultTimeout(7500);
      await p.goto(pathToFileURL(path.resolve(target || path.join(temp, name, 'index.html'))).href);
      assert.deepEqual(errors, []);
      return p;
    }
    async function widths(p, name) {
      await p.evaluate(() => document.querySelectorAll('details').forEach((n) => (n.open = true)));
      if (process.env.LAB_SHOTS)
        await p.screenshot({ path: path.join(process.env.LAB_SHOTS, name + '.png') });
      const theme = await p.getAttribute('html', 'data-theme');
      await p.click('#theme');
      assert.notEqual(await p.getAttribute('html', 'data-theme'), theme);
      for (const width of [1024, 768, 480, 390, 320]) {
        await p.setViewportSize({ width, height: 820 });
        assert.ok(
          await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
          name + ' overflow ' + width,
        );
        assert.doesNotMatch(await p.innerText('main'), /\b(undefined|NaN|Infinity)\b/);
        if (width === 390 && process.env.LAB_SHOTS)
          await p.screenshot({ path: path.join(process.env.LAB_SHOTS, name + '-mobile.png') });
      }
      await p.setViewportSize({ width: 1366, height: 920 });
      assert.deepEqual(errors, []);
    }
    async function download(p, selector = '#export') {
      const [file] = await Promise.all([p.waitForEvent('download'), p.click(selector)]);
      return JSON.parse(fs.readFileSync(await file.path(), 'utf8'));
    }
    const campaign = await open('campaign');
    assert.match(await campaign.innerText('#panel'), /reverses under Large/i);
    assert.equal(await campaign.locator('.effect').count(), 8);
    await widths(campaign, 'campaign');
    await campaign.selectOption('#track', 'optimized');
    assert.match(await campaign.innerText('#panel'), /Comparison withheld/);
    assert.equal(await campaign.locator('.effect').count(), 0);
    assert.match(await campaign.innerText('#totals'), /0 \/ 12/);
    await campaign.selectOption('#workload', 'commerce');
    assert.match(await campaign.innerText('#totals'), /0 \/ 2/);
    await campaign.selectOption('#track', 'standard');
    assert.match(await campaign.innerText('#totals'), /2 \/ 2/);
    assert.equal((await download(campaign)).views.length, 14);
    const history = await open('history');
    assert.match(await history.innerText('#panel'), /Regression/);
    await history.selectOption('#tool', 'krate');
    assert.equal(await history.locator('.trend svg').count(), 1);
    assert.match(await history.innerText('#panel'), /Relative to unchanged frameworks/);
    await history.selectOption('#panel select', 'test_cost');
    assert.match(await history.getAttribute('.trend svg', 'aria-label'), /Test Cost/);
    assert.equal((await download(history)).series.length, 2);
    await history.evaluate(() => scrollTo(0, 0));
    await widths(history, 'history');
    const validation = await open('pilots');
    assert.equal(await validation.locator('.rho').count(), 6);
    await validation.locator('.rho').last().click();
    assert.equal(await validation.locator('.rho[aria-pressed=true]').count(), 2);
    await validation.selectOption('#dimension', 'categories');
    assert.equal(await validation.locator('.rho').count(), 56);
    assert.equal((await download(validation)).ranked, false);
    await validation.evaluate(() => scrollTo(0, 0));
    await widths(validation, 'pilots');
    const study = await open('study-report');
    assert.equal(await study.locator('#ranked tbody tr').count(), 2);
    assert.match(await study.innerText('#interpretation'), /practical tie/i);
    assert.match(await study.textContent('#methods'), /sessions/);
    await study.click('#presets [data-key=server]');
    assert.match(await study.textContent('#preview-gap'), /practical tie/i);
    await widths(study, 'study');
    const pilot = await open('pilot-report');
    assert.match(await pilot.innerText('#unranked'), /Pilot/);
    assert.ok(await pilot.isHidden('#measured'));
    assert.equal((await download(pilot, '#json')).rows.length, 0);
    if (process.env.INDEX_REPORT) {
      const checks = await open('checks', process.env.INDEX_REPORT);
      const data = await download(checks);
      assert.equal(data.ranked, false);
      assert.equal(data.examples, undefined);
      assert.equal(data.rows.length, data.conformance);
      await checks.evaluate(() => scrollTo(0, 0));
      await widths(checks, 'checks');
      const chosen = data.rows.at(-1);
      for (const id of ['workload', 'engine', 'scale', 'track', 'tool', 'device', 'network'])
        await checks.selectOption('#' + id, chosen[id]);
      assert.equal(await checks.locator('#example option').count(), 1);
      assert.match(await checks.innerText('#counter'), /^1 of /);
      if (chosen.diagnostics) {
        assert.match(
          await checks.innerText('#diagnostic'),
          chosen.trace === 'full' ? /Full-length/ : /Short trace/,
        );
        assert.equal(data.full_traces, data.rows.filter((r) => r.trace === 'full').length);
      }
      if (!chosen.visual_peers) assert.match(await checks.innerText('#caption'), /No visual comparison peer/);
      for (const [state, sha] of Object.entries(chosen.images)) {
        await checks.selectOption('#state', state);
        await checks.locator('#sample-image').evaluate((img) => img.decode());
        const bytes = Buffer.from(
          (await checks.getAttribute('#sample-image', 'src')).split(',')[1],
          'base64',
        );
        assert.equal(createHash('sha256').update(bytes).digest('hex'), sha);
        assert.ok((await checks.innerText('#caption')).includes(sha));
      }
    }
    assert.deepEqual(errors, []);
    console.log(
      engine,
      'verified coverage, reversal, release alert, study and pilot reports' +
        (process.env.INDEX_REPORT ? ', filtered implementation screenshots' : ''),
    );
  } finally {
    if (browser) await browser.close();
    fs.rmSync(temp, { recursive: true, force: true });
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
