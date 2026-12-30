// Real historical observations only. No performance experiment is launched here.
const { chromium, firefox, webkit } = require('playwright');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const fs = require('node:fs');
const path = require('node:path');
(async () => {
  const engine = process.env.WA_BROWSER || 'chromium';
  const options = {};
  let home;
  if (engine === 'firefox' && process.platform === 'darwin') {
    home = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'index-lab-'));
    for (const dir of [
      'Library/Application Support/Firefox/Profiles',
      'Library/Caches/Firefox',
      'Downloads',
      'Desktop',
      'Documents',
    ])
      fs.mkdirSync(path.join(home, dir), { recursive: true });
    options.env = { ...process.env, HOME: home, CFFIXED_USER_HOME: home };
  }
  const b = await { chromium, firefox, webkit }[engine].launch(options);
  try {
    const p = await b.newPage({ viewport: { width: 1440, height: 965 }, colorScheme: 'light' });
    p.setDefaultTimeout(5000);
    const errors = [];
    p.on('pageerror', (e) => errors.push(e.message));
    const report = process.env.INDEX_REPORT;
    if (report) await p.goto(pathToFileURL(path.resolve(report)).href);
    else {
      await p.goto(pathToFileURL(path.resolve('docs/index.html')).href);
      await p.click('#guide-menu summary');
      await p.click('#framework-lab');
    }
    if (process.env.INDEX_ZIP) {
      const [download] = await Promise.all([p.waitForEvent('download'), p.click('#bundle')]);
      const expected = fs.readFileSync(process.env.INDEX_ZIP);
      assert.deepEqual(fs.readFileSync(await download.path()), expected);
      const hash = require('node:crypto').createHash('sha256').update(expected).digest('hex');
      assert.ok((await p.innerText('#package-pin')).includes(hash));
    }
    if (process.env.INDEX_SMOKE) {
      assert.ok(report);
      await p.waitForSelector('#unranked table');
      assert.ok(await p.isHidden('#measured'));
      assert.ok(await p.isHidden('#csv'));
      assert.equal(await p.locator('#ranked tbody tr').count(), 0);
      assert.match(await p.innerText('#unranked'), /Unranked/);
      const count = await p.locator('#unranked tbody tr').count();
      assert.ok(count > 0);
      await p.click('#instrument summary');
      assert.equal(await p.locator('#readings tbody tr').count(), count);
      assert.match(await p.innerText('#readings'), /Presentation proxy ms/);
      const [file] = await Promise.all([p.waitForEvent('download'), p.click('#json')]);
      const download = JSON.parse(fs.readFileSync(await file.path(), 'utf8'));
      assert.equal(download.analysis, null);
      assert.equal(download.rows.length, 0);
      assert.ok(download.diagnostic_rows.every((item) => !('index' in item) && !('axes' in item)));
      for (const width of [1024, 390, 320]) {
        await p.setViewportSize({ width, height: 820 });
        assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        assert.doesNotMatch(await p.innerText('main'), /\b(undefined|NaN|Infinity)\b/);
      }
      assert.deepEqual(errors, []);
      console.log(engine, 'verified unranked diagnostics and exports');
      return;
    }
    await p.waitForSelector('#ranked tbody');
    assert.equal(await p.locator('#ranked tbody tr').count(), 7);
    assert.match(await p.innerText('#summary'), /\+7\.02/);
    assert.match(await p.innerText('#summary'), /2\.22 to 11\.82/);
    assert.match(await p.textContent('#methods'), /Student t/);
    assert.match(await p.innerText('#contributions'), /\+4\.97/);
    assert.match(await p.textContent('#interpretation'), /speed unresolved/);
    assert.equal(await p.locator('#category-evidence tbody tr').count(), 7);
    assert.match(await p.textContent('#category-evidence'), /-6\.61 to 2\.07/);
    assert.match(await p.textContent('#effect-size'), /\+2\.78/);
    assert.ok((await p.locator('#alternatives tbody tr').count()) >= 12);
    const screenshot = async (name) => {
      if (process.env.LAB_SHOTS)
        await p.screenshot({ path: path.join(process.env.LAB_SHOTS, name + '.png') });
    };
    assert.match(await p.textContent('#preview-gap'), /\+7\.02.*2\.22 to 11\.82/);
    await screenshot('lab');
    await p.click('#swap');
    assert.match(await p.innerText('#summary'), /−7\.02|-7\.02/);
    assert.match(await p.textContent('#category-evidence'), /-2\.07 to 6\.61/);
    await p.click('#swap');
    const before = await p.innerText('#ranked');
    await p.click('#presets [data-key=responsive]');
    assert.notEqual(await p.innerText('#preview'), '');
    assert.match(await p.textContent('#preview-gap'), /\+0\.65.*-7\.02 to 8\.32.*unresolved/);
    assert.equal(await p.innerText('#ranked'), before);
    await p.click('#presets [data-key=study]');
    assert.match(await p.innerText('#preview'), /141\.70/);
    await p.evaluate(() =>
      document.querySelectorAll('#sliders input').forEach((node) => {
        node.value = '0';
        node.dispatchEvent(new Event('input'));
      }),
    );
    assert.match(await p.innerText('#preview'), /positive weight/);
    assert.equal(await p.isDisabled('#weights'), true);
    await p.click('#reset');
    assert.equal(await p.isDisabled('#weights'), false);
    await p.click('#presets [data-key=delivery]');
    await p.click('#workloads [data-key=workspace]');
    await p.selectOption('#track', 'optimized');
    await p.selectOption('#scale', 'large');
    await p.selectOption('#network', 'mobile');
    assert.match(await p.innerText('#task'), /120 minutes/);
    assert.match(await p.innerText('#journey'), /20 Mbps down.*60 ms.*two short rounds/);
    assert.equal(await p.locator('#rules table').first().locator('tbody tr').count(), 15);
    assert.match(await p.innerText('#command'), /--track optimized/);
    await p.selectOption('#engine', 'webkit');
    assert.equal(await p.isDisabled('#copy'), true);
    await p.selectOption('#network', 'local');
    assert.equal(await p.isDisabled('#copy'), false);
    await p.selectOption('#run-mode', 'full');
    assert.match(
      await p.innerText('#command'),
      /\.\/index check-apps .*--workloads workspace --scales large --tracks optimized --engines webkit --network local --full/,
    );
    assert.match(await p.innerText('#journey'), /at least 240 minutes/);
    await p.uncheck('#frameworks input[value=krate]');
    assert.match(await p.innerText('#description'), /Visual comparison requires a peer/);
    await p.uncheck('#frameworks input[value=astro]');
    assert.ok(await p.isDisabled('#copy'));
    await p.check('#frameworks input[value=astro]');
    assert.equal(await p.isDisabled('#copy'), false);
    await p.evaluate(() => document.querySelectorAll('details').forEach((n) => (n.open = true)));
    await p.click('#theme');
    assert.equal(await p.getAttribute('html', 'data-theme'), 'dark');
    for (const width of [1440, 1024, 950, 768, 480, 390, 350, 320]) {
      await p.setViewportSize({ width, height: 860 });
      assert.ok(
        await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        'overflow ' + width,
      );
      assert.doesNotMatch(await p.innerText('main'), /\b(undefined|NaN|Infinity)\b/);
      if (width === 390) {
        await p.evaluate(() => scrollTo(0, 0));
        await screenshot('lab-mobile');
      }
    }
    for (const id of ['json', 'csv', 'weights']) {
      const [download] = await Promise.all([p.waitForEvent('download'), p.click('#' + id)]);
      const data = fs.readFileSync(await download.path(), 'utf8');
      if (id === 'csv') assert.equal(data.trim().split('\n').length, 50);
      else if (id === 'weights')
        assert.ok(Math.abs(Object.values(JSON.parse(data)).reduce((a, b) => a + b) - 100) < 1e-8);
      else assert.equal(JSON.parse(data).rows.length, 49);
    }
    assert.deepEqual(errors, []);
    console.log(
      engine,
      'verified study, interactive weights, uncertainty, suite configuration, downloads and mobile widths',
    );
  } finally {
    await b.close();
    if (home) fs.rmSync(home, { recursive: true, force: true });
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
