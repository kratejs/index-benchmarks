'use strict';
(() => {
  const { report: r, protocol: p, names } = window.indexLab;
  const d = r.analysis,
    scope = r.scope,
    historic = !!r.id;
  const $ = (id) => document.getElementById(id);
  const fmt = (v, n = 2) =>
    v == null ? '—' : Number(v).toLocaleString('en', { maximumFractionDigits: n, minimumFractionDigits: n });
  const signed = (v) => (v > 0.005 ? '+' : '') + fmt(Math.abs(v) < 0.005 ? 0 : v);
  const title = (s) => s.replace(/[-_]/g, ' ').replace(/^./, (a) => a.toUpperCase());
  const metricTitle = (k) =>
    title(k)
      .replace(/\bmib\b/i, 'MiB')
      .replace(/\bkib\b/i, 'KiB')
      .replace(/\bcpu\b/i, 'CPU')
      .replace(/\brss\b/i, 'RSS')
      .replace(/\bpct\b/i, '%');
  const range = (a, b) => fmt(a) + ' to ' + fmt(b);
  const noDiff = (v) => Math.abs(v) < 0.005;
  const axes = {
    speed: 'Speed',
    memory: 'Memory',
    output: 'Output size',
    cpu: 'CPU',
    graphics: 'Rendering',
    io: 'Transfer',
    stability: 'Sustained',
    responsiveness: 'Response',
    loading: 'Loading',
    rendering: 'Rendering',
    delivery: 'Transfer',
    sustained: 'Sustained',
    deployment: 'Deployment',
  };
  const el = (tag, text, style) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (style) node.className = style;
    return node;
  };
  function option(id, key, label) {
    $(id).append(new Option(label || title(key), key));
  }
  function tab(parent, key, label, callback) {
    const button = el('button', label);
    button.dataset.key = key;
    button.onclick = () => callback(key);
    $(parent).append(button);
  }
  function active(parent, key) {
    for (const b of $(parent).children) b.setAttribute('aria-pressed', String(b.dataset.key === key));
  }
  function table(id, head, rows) {
    const t = typeof id === 'string' ? $(id) : id;
    t.replaceChildren();
    const tr = t.createTHead().insertRow();
    head.forEach((x) => {
      const h = el('th', x);
      h.scope = 'col';
      tr.append(h);
    });
    const body = t.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      row.forEach((x) => tr.insertCell().append(x instanceof Node ? x : document.createTextNode(x)));
    }
  }
  function detailsTable(head, rows) {
    const wrap = el('div', undefined, 'table-wrap'),
      t = el('table');
    table(t, head, rows);
    wrap.append(t);
    return wrap;
  }
  $('status').textContent = title(r.status) + ' · ' + (historic ? 'Historical study' : title(r.mode));
  $('date').textContent = scope.date;
  $('title').textContent = historic
    ? 'Static catalogue comparison'
    : p.workloads[scope.workload].title + ' · ' + title(scope.track);
  $('environment').textContent = [
    scope.hardware,
    scope.os,
    scope.browser,
    scope.network,
    ...(historic
      ? []
      : [title(scope.scale), scope.adapter === 'local' ? 'Local collector' : 'External instrument']),
  ].join(' · ');
  $('disclosure').textContent =
    (historic ? 'One machine, one static catalogue. ' : '') + scope.review + '. ' + scope.sponsor;
  $('version').textContent = p.version.replace(/^web-/, '');
  $('provenance').textContent =
    (historic ? 'The seven builds use identical content and a cart transaction. ' : '') +
    'Scoring protocol ' +
    r.scoring_version +
    ' · Seed ' +
    scope.seed +
    '. ' +
    (historic
      ? 'The expanded suite below the results has separate measurements and scoring rules.'
      : 'Only studies that meet every qualification gate enter the review process.');
  $('pin').textContent = 'Plan SHA-256  ' + r.plan;
  if (historic) {
    $('checks').append(
      el(
        'p',
        'Required checks passed for every build. Supporting checks left unverified include selection restoration, cache refresh and 200% zoom.',
      ),
    );
  } else {
    for (const c of r.calibrations)
      $('checks').append(
        el(
          'p',
          'Controlled delay ' +
            fmt(c.delay_ms) +
            ' ms · Visible delay ' +
            fmt(c.visible_delay_ms) +
            ' ms · Allocation ' +
            fmt(c.memory_mib) +
            ' MiB · Frame interval ' +
            fmt(c.frame_ms) +
            ' ms · Observer overhead ' +
            fmt(c.observer_ms) +
            ' ms',
        ),
      );
  }
  if (!historic) {
    const turns = r.diagnostic_rows.length ? r.diagnostic_rows : r.rows;
    if (turns.length) {
      $('instrument').hidden = false;
      const diag = [
        'delay_ms',
        'dispatch_to_click_ms',
        'handler_ms',
        'update_ms',
        'presentation_proxy_ms',
        'post_presentation_ms',
        'settle_proxy_ms',
        'event_timing_count',
        'sample_p95_ms',
        'idle_sample_p95_ms',
        'sample_work_median_ms',
        'control_frame_min_ms',
        'control_frame_max_ms',
        'retained_delta_mib',
        'soak_duration_s',
      ];
      for (const key of ['peak_processes', 'peak_threads', 'storage_bytes', 'system_package_joules'])
        if (turns.some((t) => key in t.diagnostics)) diag.push(key);
      if (scope.workload === 'dynamic')
        diag.push(
          'server_dispatch_ms',
          'server_responses_per_s',
          'server_first_ms',
          'server_first_p95_ms',
          'server_tail_ms',
          'server_response_kib',
          'server_multichunk_pct',
        );
      table(
        'readings',
        ['Session', 'Block', 'Framework', ...diag.map(metricTitle)],
        turns.map((row) => [
          row.session,
          row.block,
          names[row.tool],
          ...diag.map((k) => fmt(row.diagnostics[k])),
        ]),
      );
    }
    $('checks').append(el('p', 'The recorded checks cover ' + p.checks.join(', ') + '.'));
    const deviations = Math.max(...Object.values(r.visual).map((x) => x.max_changed_pixels));
    $('checks').append(
      el(
        'p',
        'Largest pairwise image difference ' +
          fmt(deviations, 0) +
          ' pixels. The limit is one RGB level in up to ' +
          p.visual.pixels_per_million +
          ' pixels per million, capped at ' +
          p.visual.max_pixels +
          ' per image. Dimensions and transparency must match.',
      ),
    );
    $('checks').append(
      el(
        'p',
        'Browser renderer · ' +
          scope.graphics.renderer +
          (scope.graphics.compositing ? ' · Compositing ' + scope.graphics.compositing : '') +
          ' · Node ' +
          scope.runtime +
          ' · npm ' +
          scope.npm,
      ),
    );
  }
  if (r.ledger) {
    const a = el('a', 'Review package ↗');
    a.href = r.ledger.package_url;
    $('checks').append(
      a,
      el('p', 'Reviewer identities and package hosting require independent confirmation.'),
    );
    function proofLink(url, text) {
      const line = el('p'),
        link = el('a', text + ' ↗');
      link.href = url;
      line.append(link);
      $('checks').append(line);
    }
    if (r.ledger.decisions.length) {
      proofLink(
        r.ledger.registration.url,
        'Registered ' + r.ledger.registration.at + ' · ' + r.ledger.operator,
      );
      for (const [key, item] of Object.entries(r.ledger.implementations))
        proofLink(item.url, names[key] + ' · ' + item.minutes + ' minutes of tuning · ' + item.changes);
      for (const attempt of r.ledger.attempts)
        proofLink(attempt.url, 'Earlier attempt ' + attempt.plan.slice(0, 12) + ' · ' + attempt.reason);
    }
    if (r.ledger.replication)
      proofLink(r.ledger.replication.url, 'Replication · ' + r.ledger.replication.operator);
    for (const entry of r.ledger.decisions) {
      const link = el('a', entry.author + ' · ' + entry.date + ' · ' + title(entry.decision) + ' ↗');
      link.href = entry.evidence;
      const line = el('p');
      line.append(link);
      $('checks').append(line);
    }
    for (const item of r.ledger.corrections) {
      const link = el('a', 'Correction · ' + item.reason + ' ↗');
      link.href = item.url;
      const line = el('p');
      line.append(link);
      $('checks').append(line);
    }
  }
  if (!d) {
    $('unranked').hidden = false;
    $('unranked').textContent =
      'Unranked · ' +
      r.slots +
      ' completed turns. ' +
      [
        r.mode === 'smoke'
          ? 'Short instrument check.'
          : r.mode === 'pilot'
            ? 'Pilot for planning a separate study.'
            : 'This run did not qualify.',
        ...r.issues.map(title),
      ].join(' ');
    $('csv').hidden = true;
    if (r.diagnostic_rows.length) {
      $('unranked').append(
        detailsTable(
          ['Session', 'Block', 'Position', 'Framework', 'Ready (ms)', 'Interaction p95 (ms)', 'Peak (MiB)'],
          r.diagnostic_rows.map((row) => [
            row.session,
            row.block,
            row.position,
            names[row.tool],
            fmt(row.metrics.cold_ready_ms),
            fmt(row.metrics.interaction_p95_ms),
            fmt(row.metrics.peak_rss_mib),
          ]),
        ),
      );
    }
  } else {
    $('measured').hidden = false;
    const entries = d.entries,
      ids = Object.keys(entries).sort((a, b) => entries[b].index - entries[a].index);
    const keys = Object.keys(d.weights);
    const units = Object.fromEntries(keys.map((k) => [k, d.weights[k]]));
    const axisLabel = (k) => axes[k] || title(k);
    $('sample').textContent =
      d.blocks + ' blocks · ' + d.sessions + ' ' + (d.sessions === 1 ? 'session' : 'sessions');
    $('rank-note').textContent =
      'Select two frameworks to compare them. Rank ranges include positions the evidence cannot rule out.';
    const ends = ids.flatMap((i) => entries[i].interval);
    ends.push(...ids.map((i) => entries[i].index));
    const lo = Math.min(...ends) - 1,
      hi = Math.max(...ends) + 1,
      pc = (x) => (100 * (x - lo)) / (hi - lo);
    const decision = (l, h, a, b) =>
      l > p.runs.margin
        ? names[a] + ' leads'
        : h < -p.runs.margin
          ? names[b] + ' leads'
          : l >= -p.runs.margin && h <= p.runs.margin
            ? 'A practical tie'
            : 'The result remains unresolved';
    table(
      'ranked',
      ['Framework', '95% interval', 'Index', 'Rank range'],
      ids.map((i) => {
        const info = entries[i],
          [a, b] = info.interval;
        const button = el('button', names[i]);
        button.title = 'Compare ' + names[i];
        button.onclick = () => {
          choose('left', i);
          if (innerWidth < 951) $('left').scrollIntoView({ block: 'center' });
        };
        const cell = el('div');
        cell.append(button, el('small', scope.versions[i]));
        const zone = el('span', undefined, 'zone');
        zone.title = range(a, b);
        zone.setAttribute('aria-label', zone.title);
        zone.setAttribute('role', 'img');
        const line = el('i'),
          point = el('b');
        line.style.left = pc(a) + '%';
        line.style.width = pc(b) - pc(a) + '%';
        point.style.left = pc(info.index) + '%';
        zone.append(line, point);
        return [
          cell,
          zone,
          el('b', fmt(info.index)),
          info.rank.best === info.rank.worst ? info.rank.best : info.rank.best + '–' + info.rank.worst,
        ];
      }),
    );
    for (const id of ['left', 'right']) for (const tool of ids) option(id, tool, names[tool]);
    $('right').value = ids[1];
    const params = new URLSearchParams(location.search);
    if (ids.includes(params.get('a'))) $('left').value = params.get('a');
    if (ids.includes(params.get('b'))) $('right').value = params.get('b');
    function choose(side, value) {
      $(side).value = value;
      if ($('left').value === $('right').value)
        $(side === 'left' ? 'right' : 'left').value = ids.find((i) => i !== value);
      compare();
    }
    function compare() {
      const a = $('left').value,
        b = $('right').value;
      const pair = d.pairs.find((q) => [q.a, q.b].includes(a) && [q.a, q.b].includes(b));
      const sign = pair.a === a ? 1 : -1,
        delta = sign * pair.delta;
      const [l, h] = sign > 0 ? [pair.low, pair.high] : [-pair.high, -pair.low];
      const diff = keys
        .map((k) => [k, sign * pair.contributions[k]])
        .sort((x, y) => Math.abs(y[1]) - Math.abs(x[1]));
      const high = Math.max(0.01, ...diff.map((z) => Math.abs(z[1])));
      for (const [index, tr] of [...$('ranked').tBodies[0].rows].entries()) {
        const active = ids[index] === a || ids[index] === b;
        tr.classList.toggle('focus', active);
        tr.querySelector('button').className = active ? (ids[index] === a ? 'positive' : 'negative') : '';
      }
      $('summary').replaceChildren(
        el('b', signed(delta) + ' points'),
        el('span', 'Simultaneous 95% band · ' + range(l, h)),
      );
      $('contributions').replaceChildren(
        ...diff.map(([k, x]) => {
          const row = el('div', undefined, 'effect'),
            track = el('span', undefined, 'track');
          const bar = el('i', undefined, x < 0 ? 'minus' : '');
          bar.style.width = (49 * Math.abs(x)) / high + '%';
          bar.style.left = 50 + Math.min(0, (49 * x) / high) + '%';
          track.append(bar);
          row.append(
            el('span', axisLabel(k)),
            track,
            el('strong', signed(x), Math.abs(x) < 0.005 ? '' : x > 0 ? 'positive' : 'negative'),
          );
          return row;
        }),
      );
      const verdict = decision(l, h, a, b);
      const oriented = (band) => (sign > 0 ? band : [-band[1], -band[0]]);
      const bands = [
        ['Pair bootstrap', range(...oriented(pair.paired_interval))],
        ['All pairs', range(l, h)],
      ];
      if (pair.original_intervals)
        bands.push(['Original publication', range(...oriented(pair.original_intervals.index))]);
      table('pairwise', ['Estimate', 'Interval in points'], bands);
      $('effect-size').textContent =
        'Paired standard deviation ' +
        fmt(pair.paired_sd) +
        ' points. ' +
        (pair.standard_effect == null
          ? 'A constant difference has no standardized effect.'
          : 'The difference is ' + signed(sign * pair.standard_effect) + ' paired standard deviations.');
      table(
        'category-evidence',
        [
          'Category',
          'Weight',
          'Difference',
          'Contribution',
          'Pair bootstrap',
          'Simultaneous 95%',
          'Conclusion',
        ],
        diff.map(([k, x]) => {
          const cell = pair.categories[k],
            adj = oriented([cell.low, cell.high]);
          return [
            axisLabel(k),
            fmt(d.weights[k], 1) + '%',
            signed(sign * cell.delta),
            signed(x),
            range(...oriented(cell.paired_interval)),
            range(...adj),
            decision(...adj, a, b),
          ];
        }),
      );
      const driver = diff[0];
      const response = pair.categories.responsiveness || pair.categories.speed;
      const uncertain = response?.verdict === 'unresolved';
      const lead = noDiff(driver[1])
        ? 'The category contributions round to zero.'
        : axisLabel(driver[0]) +
          ' contributes the largest difference (' +
          signed(driver[1]) +
          ' points for ' +
          names[a] +
          ').';
      $('interpretation').textContent =
        verdict +
        ' at the two-point margin. ' +
        lead +
        (uncertain ? ' The evidence leaves ' + (historic ? 'speed' : 'responsiveness') + ' unresolved.' : '');
      const measures = Object.keys(entries[a].metrics);
      table(
        'metrics',
        ['Measurement', names[a] + ' median', names[b] + ' median', names[a] + ' SD', names[b] + ' SD'],
        measures.map((k) => [
          metricTitle(k),
          ...['median', 'sd'].flatMap((s) => [a, b].map((i) => fmt(entries[i].metrics[k][s]))),
        ]),
      );
      preview();
      const cases = Object.entries(d.sensitivity).map(([key, v]) => [title(key), v[a] - v[b]]);
      const low = Math.min(...cases.map((x) => x[1])),
        highCase = Math.max(...cases.map((x) => x[1]));
      const flipped = cases.filter(([, v]) => delta * v < 0 && !noDiff(v) && !noDiff(delta));
      const signal = flipped.length
        ? ' The order reverses under ' + flipped.map(([k]) => k.toLowerCase()).join(', ') + '.'
        : '';
      $('sensitivity').replaceChildren(
        el(
          'p',
          names[a] +
            ' minus ' +
            names[b] +
            ' ranges from ' +
            fmt(low) +
            ' to ' +
            fmt(highCase) +
            ' points across ' +
            cases.length +
            ' weighting checks.' +
            signal,
        ),
      );
      table(
        'alternatives',
        ['Weights', names[a], names[b], 'Difference'],
        Object.entries(d.sensitivity)
          .sort(([, x], [, y]) => y[a] - y[b] - (x[a] - x[b]))
          .map(([key, v]) => [title(key), fmt(v[a]), fmt(v[b]), signed(v[a] - v[b])]),
      );
    }
    $('left').onchange = () => choose('left', $('left').value);
    $('right').onchange = () => choose('right', $('right').value);
    $('swap').onclick = () => {
      const a = $('left').value;
      $('left').value = $('right').value;
      $('right').value = a;
      compare();
    };
    const presets = window.indexLab.models;
    const sliders = {};
    const groups = Array.from({ length: d[d.resampling] }, () => Object.fromEntries(ids.map((i) => [i, []])));
    for (const row of r.rows)
      groups[(d.sessions > 1 ? row.session : row.block) - 1][row.tool]?.push(row.axes);
    // Recalculate the maximum centered error over all pairs in each of the
    // exact resamples used offline. The official table always stays unchanged.
    function previewGap(weights, scores) {
      const a = $('left').value,
        b = $('right').value;
      const deviations = ids.map((i) =>
        groups.map(
          (group) =>
            group[i].reduce((s, v) => s + keys.reduce((t, k) => t + (v[k] * weights[k]) / 100, 0), 0) /
              group[i].length -
            scores[i],
        ),
      );
      const errors = window.indexLab.indices
        .map((draw) => {
          let max = -Infinity,
            min = Infinity;
          for (const series of deviations) {
            let sum = 0;
            for (const index of draw) sum += series[index];
            max = Math.max(max, sum);
            min = Math.min(min, sum);
          }
          return (max - min) / draw.length;
        })
        .sort((x, y) => x - y);
      // Apply the same family correction as the offline analysis. The
      // deviations are already centered at each entrant's weighted mean.
      const left = deviations[ids.indexOf(a)],
        right = deviations[ids.indexOf(b)],
        n = left.length,
        variance = left.reduce((sum, v, j) => sum + (v - right[j]) ** 2, 0) / (n * (n - 1)),
        band = Math.max(
          errors[Math.ceil(0.95 * errors.length) - 1],
          d.pairs[0].critical_t * Math.sqrt(variance),
        ),
        delta = scores[a] - scores[b];
      $('preview-gap').textContent =
        names[a] +
        ' minus ' +
        names[b] +
        ' · ' +
        signed(delta) +
        ' points · Simultaneous 95% band ' +
        range(delta - band, delta + band) +
        '. ' +
        decision(delta - band, delta + band, a, b) +
        '.';
    }
    function preview() {
      const sum = keys.reduce((s, k) => s + units[k], 0);
      for (const k of keys) sliders[k].value = sum ? fmt((100 * units[k]) / sum, 1) + '%' : '—';
      $('weights').disabled = !sum;
      if (!sum) {
        $('preview').textContent = 'Set at least one positive weight.';
        $('preview-gap').textContent = 'No active weights';
        return;
      }
      const weights = Object.fromEntries(keys.map((k) => [k, (100 * units[k]) / sum]));
      $('weights').onclick = () => save('weights.json', JSON.stringify(weights, null, 2), 'application/json');
      const custom = ids
        .map((i) => [i, keys.reduce((s, k) => s + (entries[i].axes[k] * units[k]) / sum, 0)])
        .sort((a, b) => b[1] - a[1]);
      previewGap(weights, Object.fromEntries(custom));
      $('preview').replaceChildren(
        ...custom.map(([i, v]) => {
          const row = el('div', undefined, 'preview-row'),
            change = v - entries[i].index;
          row.append(
            el('span', names[i]),
            el('b', fmt(v)),
            el(
              'strong',
              signed(change),
              Math.abs(change) < 0.005 ? '' : change > 0 ? 'positive' : 'negative',
            ),
          );
          return row;
        }),
      );
    }
    for (const k of keys) {
      const label = el('label'),
        slider = el('input'),
        out = el('output');
      slider.id = 'weight-' + k;
      slider.type = 'range';
      slider.min = 0;
      slider.max = 100;
      slider.step = 'any';
      slider.value = units[k];
      slider.setAttribute('aria-label', axisLabel(k) + ' weight');
      slider.oninput = () => {
        units[k] = Number(slider.value);
        active('presets', '');
        preview();
      };
      out.htmlFor = slider.id;
      sliders[k] = out;
      label.append(el('span', axisLabel(k)), slider, out);
      $('sliders').append(label);
    }
    for (const [name, weights] of Object.entries(presets))
      tab('presets', name, title(name), (key) => {
        active('presets', key);
        for (const k of keys) {
          units[k] = weights[k];
          $('weight-' + k).value = weights[k];
        }
        preview();
      });
    active('presets', historic ? 'study' : 'balanced');
    $('reset').onclick = () =>
      $('presets')
        .querySelector('[data-key=' + (historic ? 'study' : 'balanced') + ']')
        .click();
    choose('left', $('left').value);
    $('methods').textContent =
      'The intervals resample matched ' +
      d.resampling +
      ' together ' +
      d.draws.toLocaleString('en') +
      ' times. Bands include both the resampled maximum error and a paired Student t interval adjusted for the number of comparisons. This assumes independent, approximately normal differences. Rank ranges reflect unresolved comparisons. Ranking SD uses ' +
      d.resampling +
      '. Measurement SD uses block observations. These intervals are conditional on the tested hardware. Small samples give imprecise estimates.';
    table(
      'stability',
      ['Framework', 'Mean', 'Median', 'SD', 'CV', 'First in draws', '95% rank range'],
      ids.map((i) => {
        const e = entries[i],
          t = e.distribution;
        return [
          names[i],
          fmt(t.mean),
          fmt(t.median),
          fmt(t.sd),
          t.cv_pct == null ? '—' : fmt(t.cv_pct) + '%',
          fmt(e.rank.first_pct, 1) + '%',
          e.rank.rank_interval.join('–'),
        ];
      }),
    );
    $('correlation').append(
      d.correlations.length
        ? detailsTable(
            ['First metric', 'Second metric', 'Spearman ρ', 'Entrants'],
            d.correlations.slice(0, 10).map((x) => [title(x.a), title(x.b), fmt(x.rho), x.n]),
          )
        : el('p', 'No comparable non-constant metric pairs with at least three frameworks.'),
    );
  }
  let current = historic ? 'commerce' : scope.workload;
  for (const k of Object.keys(p.workloads))
    tab('workloads', k, title(k), (key) => {
      current = key;
      configure();
    });
  for (const k of Object.keys(p.tracks)) option('track', k);
  for (const k of p.scales) option('scale', k);
  for (const k of Object.keys(p.network)) option('network', k);
  for (const k of ['chromium', 'firefox', 'webkit', 'edge'])
    option('engine', k, k === 'webkit' ? 'WebKit' : title(k));
  for (const [k, name] of Object.entries(names)) {
    const label = el('label'),
      box = el('input');
    box.type = 'checkbox';
    box.value = k;
    box.checked = ['astro', 'krate'].includes(k);
    box.onchange = configure;
    label.append(box, el('span', name));
    $('frameworks').append(label);
  }
  function configure() {
    active('workloads', current);
    const group = [...$('frameworks').querySelectorAll(':checked')].map((n) => n.value);
    const w = p.workloads[current],
      scale = $('scale').value,
      track = $('track').value;
    const n = $('network').value,
      engine = $('engine').value;
    const size = w.sizes[p.scales.indexOf(scale)];
    const full = $('run-mode').value === 'full';
    $('task').textContent =
      w.title +
      ' · ' +
      size.toLocaleString('en') +
      ' ' +
      w.unit +
      ' · ' +
      w.weight +
      '% of the full suite. ' +
      p.tracks[track].policy;
    const traffic = p.network[n];
    $('journey').textContent =
      w.actions.map(title).join(' → ') +
      '. ' +
      (n === 'local'
        ? 'Unrestricted loopback.'
        : traffic.down_mbps +
          ' Mbps down, ' +
          traffic.up_mbps +
          ' Mbps up, ' +
          traffic.rtt_ms +
          ' ms round trip.') +
      (current === 'workspace'
        ? full
          ? ' The notebook runs for ' +
            fmt(size, 0) +
            ' minutes per framework. Allow at least ' +
            fmt(size * group.length, 0) +
            ' minutes for this selection.'
          : ' A smoke check uses two short rounds. The listed duration applies to full measurements.'
        : '');
    const issue =
      group.length === 0
        ? 'Select at least one framework.'
        : n !== 'local' && !['chromium', 'edge'].includes(engine)
          ? 'Select a local network or a Chromium-based browser for this adapter.'
          : '';
    $('command').textContent =
      issue ||
      (full ? './index check-apps private-runs/full-' : './index benchmark private-runs/') +
        current +
        '-' +
        track +
        '-' +
        scale +
        ' --framework ' +
        group.join(' ') +
        (full ? ' --workloads ' : ' --workload ') +
        current +
        (full ? ' --scales ' : ' --scale ') +
        scale +
        (full ? ' --tracks ' : ' --track ') +
        track +
        (full ? ' --engines ' : ' --engine ') +
        engine +
        ' --network ' +
        n +
        (full ? ' --full' : ' --mode smoke') +
        ' --install --execute';
    $('copy').disabled = !!issue;
    $('copy').textContent = 'Copy';
    $('description').textContent = issue
      ? 'Change this selection to generate a command.'
      : (group.length === 1
          ? 'One framework can be checked independently. Visual comparison requires a peer. '
          : '') +
        (full ? 'Each app gets one complete turn with five fresh visits and a sustained test. ' : '') +
        'The command installs locked dependencies, builds the apps and runs an unranked check. Use a fresh directory. ' +
        (full || group.length === 1
          ? 'Recheck the results with ./index verify-apps --run DIRECTORY SHA256.'
          : 'Save the plan and receipt for replay.');
  }
  for (const id of ['scale', 'track', 'network', 'engine', 'run-mode']) $(id).onchange = configure;
  $('copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText($('command').textContent);
      $('copy').textContent = 'Copied';
    } catch {
      const sel = getSelection();
      sel.selectAllChildren($('command'));
      $('copy').textContent = 'Selected';
    }
  };
  configure();
  $('rules').append(
    el(
      'p',
      'Every reference earns 100 points. Each favorable doubling adds 25 points, without a cap or floor. Weights remain provisional.',
    ),
    el(
      'p',
      'Score = 100 + 25 × log₂((reference + offset) / (reading + offset)). The offset keeps zero readings finite. Inputs within a category have equal weight. Only Dynamic uses the extra server inputs.',
    ),
    detailsTable(
      ['Category', 'Weight', 'Input', 'Reference', 'Offset'],
      Object.entries(p.weights).flatMap(([key, val]) =>
        Object.entries({ ...p.metrics[key], ...p.ssr_metrics[key] }).map(([id, [ref, s]], i) => [
          i ? '' : axes[key],
          i ? '' : val + '%',
          metricTitle(id),
          fmt(ref),
          s,
        ]),
      ),
    ),
    el(
      'p',
      'Each workload splits its share equally among the selected operating systems, then among their machines, browsers, scales and network profiles. Every selected test is required.',
    ),
    detailsTable(
      ['Device class', 'Scheduled browsers'],
      Object.entries(p.devices).map(([device, v]) => [title(device), v.map(title).join(', ')]),
    ),
    el(
      'p',
      'These are test targets. Physical mobile devices and Safari require separate collection. Desktop emulation cannot certify them.',
    ),
  );
  function save(kind, text, mime) {
    const link = el('a');
    link.href = URL.createObjectURL(new Blob([text], { type: mime }));
    link.download = 'index-' + scope.date + '-' + r.plan.slice(0, 8) + '.' + kind;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 3000);
  }
  const zip = window.indexLab.download;
  if (zip) {
    const button = $('bundle');
    button.hidden = false;
    button.textContent = 'Download reproduction ZIP · ' + fmt(zip.bytes / 1048576, 2) + ' MiB';
    $('package-pin').hidden = false;
    $('package-pin').textContent = 'Package SHA-256  ' + zip.sha256;
    button.onclick = async () => {
      const link = el('a');
      link.download = zip.name;
      if (zip.content) {
        const bytes = Uint8Array.from(atob(zip.content), (s) => s.charCodeAt(0));
        if (window.crypto?.subtle) {
          const seen = await crypto.subtle.digest('SHA-256', bytes);
          if (
            Array.from(new Uint8Array(seen), (x) => x.toString(16).padStart(2, '0')).join('') !== zip.sha256
          ) {
            button.textContent = 'Package integrity check failed';
            button.disabled = true;
            return;
          }
        }
        link.href = URL.createObjectURL(new Blob([bytes], { type: 'application/zip' }));
        setTimeout(() => URL.revokeObjectURL(link.href), 3000);
      } else link.href = zip.name;
      link.click();
    };
  }
  $('json').onclick = () => save('json', JSON.stringify(r, null, 2), 'application/json');
  $('csv').onclick = () => {
    const metrics = Object.keys(r.rows[0].metrics),
      keys = Object.keys(d.weights);
    const lines = [
      ['protocol', 'status', 'plan', 'session', 'block', 'position', 'tool', 'index', ...keys, ...metrics],
    ];
    for (const x of r.rows)
      lines.push([
        r.scoring_version,
        r.status,
        r.plan,
        x.session,
        x.block,
        x.position,
        x.tool,
        x.index,
        ...keys.map((k) => x.axes[k]),
        ...metrics.map((k) => x.metrics[k]),
      ]);
    save('csv', lines.map((row) => row.join(',')).join('\r\n') + '\r\n', 'text/csv;charset=utf-8');
  };
})();
