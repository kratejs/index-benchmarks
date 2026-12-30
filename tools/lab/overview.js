'use strict';
(() => {
  const { kind, report: data, names, protocol: p } = window.indexOverview;
  const $ = (id) => document.getElementById(id);
  const label = (key) =>
    key
      .split(/[_.-]/)
      .map(
        (w) =>
          ({
            ios: 'iOS',
            android: 'Android',
            arm64: 'ARM64',
            x64: 'x64',
            chromium: 'Chromium',
            cpu: 'CPU',
            webkit: 'WebKit',
            rss: 'RSS',
            mib: 'MiB',
            kib: 'KiB',
            ms: 'ms',
            pct: '%',
            mac: 'Mac',
          })[w] || w.charAt(0).toUpperCase() + w.slice(1),
      )
      .join(' ');
  const fmt = (x, n = 0) =>
    x == null ? '—' : x.toLocaleString('en', { minimumFractionDigits: n, maximumFractionDigits: n });
  const points = (x) => (x >= 0.005 ? '+' : '') + fmt(Math.abs(x) < 0.005 ? 0 : x, 2);
  const band = ([lo, hi]) => fmt(lo, 2) + ' to ' + fmt(hi, 2);
  const distinct = (items) => [...new Set(items)];
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function stats(items) {
    $('totals').replaceChildren(
      ...items.map(([heading, value]) => {
        const node = el('article');
        node.append(el('b', value), el('small', heading));
        return node;
      }),
    );
  }
  function table(head, rows) {
    const wrap = el('div', undefined, 'table-wrap');
    wrap.tabIndex = 0;
    const t = el('table'),
      tr = t.createTHead().insertRow();
    for (const key of head) {
      const h = el('th', key);
      h.scope = 'col';
      tr.append(h);
    }
    const body = t.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      for (const value of row)
        tr.insertCell().append(value instanceof Node ? value : document.createTextNode(value ?? '—'));
    }
    wrap.append(t);
    return wrap;
  }
  function select(parent, id, caption, values, render, first = '') {
    const text = el('label', caption),
      s = el('select');
    s.id = id;
    if (first) s.append(new Option(first, ''));
    for (const [key, name] of Object.entries(values)) s.append(new Option(name, key));
    s.onchange = render;
    text.append(s);
    parent.append(text);
    return s;
  }
  function choices(rows, key) {
    return Object.fromEntries(
      distinct(rows.map((row) => row[key])).map((value) => [value, names[value] || label(value)]),
    );
  }
  function addNotes(...lines) {
    $('notes').append(...lines.map((line) => el('p', line, 'muted')));
  }
  function source(line) {
    $('sources').append(el('p', line));
  }
  function meter(percent) {
    const bar = el('span', undefined, 'meter');
    const fill = el('i');
    fill.style.width = Math.max(0, Math.min(percent, 100)) + '%';
    bar.append(fill);
    bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', fmt(percent, 1) + ' percent');
    return bar;
  }
  function checks() {
    const rows = data.rows;
    $('status').textContent = 'Unranked · Production builds';
    $('scope').textContent =
      'Each row represents a production application checked in one browser. The tests compare visible content and behaviour. These instrument checks do not qualify for the Framework Index.';
    stats([
      ['Production builds', fmt(data.releases)],
      ['Browser checks', fmt(rows.length)],
      ['Timed actions', fmt(data.timed_actions)],
      ['Personalized SSR responses', fmt(data.verified_users)],
    ]);
    $('view-title').textContent = 'Checked implementations';
    const panel = $('panel'),
      box = el('div', undefined, 'controls');
    $('facets').append(box);
    const columns = ['workload', 'scale', 'track', 'device', 'engine', 'tool', 'network'];
    const filters = columns.map((key, i) =>
      select(
        box,
        key,
        ['Workload', 'Scale', 'Implementation', 'Device', 'Browser', 'Framework', 'Network'][i],
        choices(rows, key),
        render,
        'All',
      ),
    );
    const gallery = Object.keys(data.examples).length;
    const description = (row) =>
      [
        names[row.tool],
        label(row.track),
        label(row.workload),
        label(row.scale),
        label(row.device),
        label(row.engine),
        label(row.network),
      ].join(' · ');
    function screenshot() {
      const row = rows[Number($('example').value)],
        state = $('state').value;
      const proof = row.visual[state];
      const d = row.diagnostics;
      const details = $('diagnostic');
      details.replaceChildren();
      if (d) {
        const full = row.trace === 'full';
        const title =
          (full ? 'Full-length' : 'Short') +
          ' trace · ' +
          fmt(row.visits) +
          (row.visits === 1 ? ' visit' : ' visits') +
          ' · ' +
          fmt(row.rounds) +
          ' sustained rounds · ' +
          fmt(d.soak_duration_s, 2) +
          ' s';
        details.append(
          el('p', title, 'note'),
          el(
            'p',
            row.warnings.length
              ? 'Timing warnings include ' + row.warnings.map(label).join(', ') + '.'
              : 'No timing warnings in this trace. This check has no independent calibration session.',
            'muted',
          ),
          table(
            [
              'Control frames (ms)',
              '95th percentile sample gap (ms)',
              'Peak sustained RSS (MiB)',
              'RSS change (MiB)',
              'Deployment (KiB)',
            ],
            [
              [
                fmt(d.control_frame_min_ms, 2) + ' to ' + fmt(d.control_frame_max_ms, 2),
                fmt(d.sample_p95_ms, 2),
                fmt(d.soak_peak_mib, 1),
                fmt(d.retained_delta_mib, 1),
                fmt(row.release.bytes / 1024, 1),
              ],
            ],
          ),
        );
      }
      $('caption').textContent =
        description(row) +
        ' · ' +
        proof.width +
        ' × ' +
        proof.height +
        ' px · ' +
        (row.visual_peers
          ? 'Largest pairwise difference ' +
            fmt(proof.max_changed_pixels) +
            ' px · Maximum colour level change ' +
            proof.max_rgb_delta
          : 'No visual comparison peer') +
        ' · SHA-256 ' +
        row.images[state];
      $('sample-image').alt = description(row) + ' · ' + label(state);
      $('sample-image').src = data.examples[row.images[state]];
      $('scroll').classList.toggle('narrow', state === 'narrow');
      $('scroll').scrollTop = 0;
    }
    if (gallery) {
      $('gallery').hidden = false;
      select($('screens'), 'example', 'Filtered implementation', {}, screenshot);
      select(
        $('screens'),
        'state',
        'Captured state',
        { changed: 'After the fifth action', initial: 'First screen', narrow: 'Layout at 320 px' },
        screenshot,
      );
    }
    function render() {
      const matches = rows.filter((row) =>
        columns.every((key, i) => !filters[i].value || row[key] === filters[i].value),
      );
      $('counter').textContent = fmt(matches.length) + ' of ' + fmt(rows.length) + ' checks';
      panel.replaceChildren();
      if (!matches.length) {
        panel.append(el('p', 'No matching check was collected.'));
        $('gallery').hidden = true;
        return;
      }
      const groups = distinct(matches.map((row) => row.workload));
      const byTask = groups.map((task) => {
        const block = matches.filter((row) => row.workload === task);
        const sizes = distinct(block.map((x) => x.scale));
        const scale = p.scales
          .filter((s) => sizes.includes(s))
          .map((s) => fmt(p.workloads[task].sizes[p.scales.indexOf(s)]))
          .join(' / ');
        return [
          label(task),
          scale + ' ' + p.workloads[task].unit,
          fmt(block.length),
          fmt(block.filter((r) => r.trace === 'short').length),
          fmt(block.filter((r) => r.trace === 'full').length),
          fmt(block.reduce((s, r) => s + r.states, 0)),
          fmt(block.length * 3),
        ];
      });
      panel.append(
        table(
          [
            'Workload',
            'Target sizes',
            'Checks',
            'Short traces',
            'Full traces',
            'Checked states',
            'Screenshots',
          ],
          byTask,
        ),
        el(
          'p',
          'A short trace includes one visit and two sustained rounds. A full trace includes ' +
            p.runs.visits +
            ' visits and the complete workload, including the selected duration for a notebook.',
          'muted',
        ),
        el('h3', 'Evidence by build'),
      );
      const detail = matches.map((row) => [
        names[row.tool],
        row.version,
        label(row.workload),
        label(row.scale),
        label(row.track),
        label(row.engine),
        label(row.device),
        label(row.network),
        el('span', row.visual_peers ? 'Passed' : 'No visual peer', row.visual_peers ? 'good' : 'flag'),
        row.trace ? label(row.trace) : '—',
        row.diagnostics ? fmt(row.diagnostics.soak_duration_s, 2) : '—',
        fmt(row.states),
        row.actions == null ? '—' : fmt(row.actions),
        row.warnings?.length
          ? el('span', row.warnings.map(label).join(', '), 'flag')
          : row.diagnostics
            ? 'Clear'
            : 'Not run',
        row.evidence.slice(0, 12),
      ]);
      panel.append(
        table(
          [
            'Framework',
            'Version',
            'Workload',
            'Scale',
            'Track',
            'Browser',
            'Device',
            'Network',
            'Checks',
            'Trace',
            'Sustained (s)',
            'States',
            'Timed actions',
            'Instrument warnings',
            'Evidence hash',
          ],
          detail,
        ),
      );
      const warnings = matches.filter((r) => r.warnings?.length);
      if (warnings.length) {
        const reasons = distinct(warnings.flatMap((r) => r.warnings));
        panel.prepend(
          el(
            'p',
            fmt(warnings.length) +
              (warnings.length === 1 ? ' trace had' : ' traces had') +
              ' instrument warnings. Coverage reflects functional checks only.',
            'note',
          ),
          table(
            ['Warning', 'Traces affected'],
            reasons.map((key) => [label(key), warnings.filter((row) => row.warnings.includes(key)).length]),
          ),
        );
      }
      $('gallery').hidden = !gallery;
      if (gallery) {
        $('example').replaceChildren(
          ...matches.map((row) => new Option(description(row), rows.indexOf(row))),
        );
        screenshot();
      }
    }
    render();
    const changed = Math.max(
      ...rows.flatMap((row) => Object.values(row.visual).map((r) => r.max_changed_pixels)),
    );
    addNotes(
      'Every result passed the independent state checks, keyboard and navigation cases and recovery from a failed stylesheet. Each includes three screenshots. Visual comparison with another implementation was available for ' +
        fmt(data.visual_comparisons) +
        ' of ' +
        fmt(rows.length) +
        ' checks.',
      data.visual_comparisons
        ? 'Image dimensions and transparency must match. At most ' +
            p.visual.max_pixels +
            ' pixels or ' +
            p.visual.pixels_per_million +
            ' per million, whichever is smaller, can differ by one level in an RGB channel. The largest observed difference was ' +
            fmt(changed) +
            ' pixels.'
        : 'One isolated build cannot establish visual equivalence.',
      'These are local headless browsers. The narrow layout tests a viewport. These checks cannot establish comparative performance on a physical phone or under production traffic. No application was ranked by these checks.',
    );
    $('notes').append(
      table(
        ['Device', 'Browser', 'Version', 'Renderer'],
        Object.values(data.machines).map((m) => [m.cpu, label(m.engine), m.browser, m.graphics.renderer]),
      ),
    );
    source('Method and release digest · ' + data.contract);
    for (const run of data.pins) source(run.start + ' to ' + run.stop + ' · ' + run.pin);
  }

  function explain(panel, view) {
    const controls = el('div', undefined, 'controls');
    const content = el('div');
    panel.append(el('h3', 'What changes the comparison?'), controls, content);
    const pair = select(
      controls,
      'pair',
      'First relative to second',
      Object.fromEntries(view.pairs.map((p, i) => [i, names[p.a] + ' vs ' + names[p.b]])),
      render,
    );
    function render() {
      const current = view.pairs[Number(pair.value)],
        { a, b, delta } = current;
      const reversals = [];
      const change = (scores, name) => {
        const gap = scores[a] - scores[b];
        if (gap * delta < 0 && Math.abs(gap) > 0.005 && Math.abs(delta) > 0.005) {
          reversals.push(name);
          return el('span', points(gap) + ' · reverses', 'flag');
        }
        return points(gap);
      };
      const left = el('div'),
        right = el('div'),
        layout = el('div', undefined, 'explanation');
      const rows = Object.entries(current.contributions).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
      const maximum = Math.max(1, ...rows.map(([, x]) => Math.abs(x)));
      left.append(el('h3', 'Contributions to ' + points(delta) + ' points'));
      for (const [name, x] of rows) {
        const row = el('div', undefined, 'effect');
        const track = el('span', undefined, 'track'),
          fill = el('i', undefined, x < 0 ? 'minus' : '');
        const width = (Math.abs(x) / maximum) * 50;
        fill.style.width = width + '%';
        fill.style.left = (x < 0 ? 50 - width : 50) + '%';
        track.append(fill);
        row.append(el('span', label(name)), track, el('strong', points(x)));
        left.append(row);
      }
      left.append(
        el('p', 'Positive values favour ' + names[a] + '. Negative values favour ' + names[b] + '.', 'muted'),
      );
      if (view.components.length) {
        left.append(
          el('h3', 'By test condition'),
          table(
            ['Dimension', 'Level', 'Cells', 'Gap'],
            view.components.map((r) => [
              label(r.dimension),
              label(r.level),
              r.cells,
              change(r.scores, label(r.level)),
            ]),
          ),
        );
      }
      right.append(
        el('h3', 'By weighting scheme'),
        table(
          ['Weights', names[a], names[b], 'Gap'],
          Object.entries(view.sensitivity).map(([key, scores]) => [
            label(key),
            fmt(scores[a], 2),
            fmt(scores[b], 2),
            change(scores, label(key)),
          ]),
        ),
      );
      layout.append(left, right);
      const note = reversals.length
        ? 'The point estimate reverses under ' + reversals.join(', ') + '.'
        : 'No displayed condition or weighting reverses the point estimate at the shown precision.';
      content.replaceChildren(
        el('p', note, 'note'),
        layout,
        el(
          'p',
          'These are exploratory differences. Each condition keeps its relative weights within the selected set. The simultaneous interval above applies to the registered comparison.',
          'muted',
        ),
      );
    }
    render();
  }

  function campaign() {
    const { queue, views } = data;
    $('status').textContent = 'Experimental · Campaign';
    $('scope').textContent =
      'Results use only the registered workloads, machines, browsers, scales and network conditions. Each implementation track has a separate comparison.';
    $('view-title').textContent = 'Coverage and comparisons';
    const controls = el('div', undefined, 'controls');
    $('facets').append(controls);
    const tracks = distinct(views.map((v) => v.track)),
      tasks = distinct(views.map((v) => v.workload));
    const options = (vs) => Object.fromEntries(vs.map((v) => [v, label(v)]));
    const track = select(controls, 'track', 'Implementation', options(tracks), render);
    const task = select(controls, 'workload', 'Workload', options(tasks), render);
    function render() {
      const view = views.find((v) => v.track === track.value && v.workload === task.value);
      const panel = $('panel');
      panel.replaceChildren();
      if (!view) {
        panel.append(el('p', 'This combination was outside the registered scope.'));
        stats([]);
        $('counter').textContent = '';
        return;
      }
      const roster = Object.keys(view.entries).sort((a, b) => view.entries[b].index - view.entries[a].index);
      const missing = new Set(view.missing);
      $('counter').textContent = roster.length ? roster.length + ' eligible frameworks' : 'No combined score';
      stats([
        ['Validated cells', fmt(view.valid_cells) + ' / ' + fmt(view.required_cells)],
        ['Selected weight covered', fmt(view.coverage_pct, 1) + '%'],
        ['Missing workloads', view.missing_tasks.length],
        ['Eligible frameworks', roster.length],
      ]);
      if (!roster.length) {
        panel.append(
          el(
            'p',
            'Comparison withheld. Every planned cell and required workload must be complete, with at least two common frameworks.',
            'flag',
          ),
        );
        if (view.missing_tasks.length)
          panel.append(el('p', 'Missing workloads · ' + view.missing_tasks.map(label).join(', '), 'muted'));
      } else {
        panel.append(
          table(
            ['Framework', 'Version', 'Index', '95% interval', 'Rank range', 'First in draws'],
            roster.map((id) => {
              const e = view.entries[id];
              return [
                names[id],
                queue.releases[id].version,
                fmt(e.index, 2),
                band(e.interval),
                e.rank.best + '–' + e.rank.worst,
                fmt(e.rank.first_pct, 1) + '%',
              ];
            }),
          ),
        );
        panel.append(
          el('h3', 'Pairwise comparisons'),
          table(
            ['First', 'Second', 'Difference', 'Simultaneous 95%', 'First relative to second'],
            view.pairs.map((x) => [
              names[x.a],
              names[x.b],
              points(x.delta),
              band([x.low, x.high]),
              label(x.verdict),
            ]),
          ),
        );
        explain(panel, view);
        const axes = Object.keys(p.weights);
        panel.append(
          el('h3', 'Category scores'),
          table(
            ['Framework', ...axes.map(label)],
            roster.map((id) => [names[id], ...axes.map((k) => fmt(view.entries[id].axes[k], 2))]),
          ),
        );
      }
      const cells = Object.keys(view.weights);
      const groups = distinct(cells.map((k) => queue.jobs[k].device));
      panel.append(
        el('h3', 'State by device'),
        table(
          ['Device', 'Valid', 'Required', 'Fraction complete'],
          groups.map((g) => {
            const subset = cells.filter((k) => queue.jobs[k].device === g);
            const complete = subset.filter((k) => !missing.has(k)).length;
            return [label(g), complete, subset.length, meter((100 * complete) / subset.length)];
          }),
        ),
      );
      const detail = el('details');
      detail.append(
        el('summary', 'Inspect the scheduled cells'),
        table(
          ['Cell', 'Weight', 'State', 'Study digest'],
          cells.map((k) => [
            k,
            fmt(100 * view.weights[k], 4) + '%',
            missing.has(k) ? 'Missing' : 'Validated',
            view.evidence[k]?.plan.slice(0, 12),
          ]),
        ),
      );
      panel.append(detail);
      for (const [tool, excluded] of Object.entries(view.excluded))
        panel.append(el('p', names[tool] + ' excluded from ' + excluded.length + ' required cells.', 'flag'));
    }
    render();
    addNotes(
      'Intervals resample whole machine days. Each comparison also includes a Student t interval adjusted for the number of pairs, using the fewest sessions in a cell.',
      'Coverage refers to the registered selection. A narrower queue can cover a workload without establishing support on other hardware.',
      'The overall Framework Index requires all six workloads. Weights are fixed before measurement. Incomplete coverage cannot increase the share of another cell. No external review is implied.',
    );
    source('Queue digest · ' + views[0].queue);
    source('Collector and release digest · ' + queue.contract);
    source('Aggregation code digest · ' + queue.aggregation);
  }

  function pilots() {
    const studies = data.studies,
      panel = $('panel');
    $('status').textContent = 'Exploratory · Unranked';
    $('scope').textContent =
      'Check which inputs tend to move together across independently collected pilots. Strong associations can reveal repeated weight on a single advantage.';
    $('view-title').textContent = 'Correlation matrix';
    stats([
      ['Qualified pilots', studies.length],
      [
        'Workloads covered',
        Object.keys(p.workloads).length -
          data.missing_workloads.length +
          ' of ' +
          Object.keys(p.workloads).length,
      ],
      ['Metric pairs to inspect', data.pairs.filter((x) => x.inspect).length],
      ['Category pairs to inspect', data.category_pairs.filter((x) => x.inspect).length],
    ]);
    const box = el('div', undefined, 'controls');
    $('facets').append(box);
    const mode = select(
      box,
      'dimension',
      'Compare',
      { correlations: 'Measurement inputs', categories: 'Scored categories' },
      render,
    );
    function render() {
      panel.replaceChildren();
      const field = mode.value,
        pairs = field === 'categories' ? data.category_pairs : data.pairs;
      const keys = distinct(pairs.flatMap((r) => [r.a, r.b])).sort();
      $('counter').textContent = pairs.filter((r) => r.inspect).length + ' pairs to inspect';
      if (!keys.length) {
        panel.append(el('p', 'All inputs were constant or missing.'));
        return;
      }
      const matrix = el('div', undefined, 'matrix'),
        detail = el('div');
      const buttons = [];
      function view(r) {
        for (const [pair, button] of buttons) button.setAttribute('aria-pressed', String(pair === r));
        const matches = studies.flatMap((study, i) => {
          const entry = study[field].find((x) => x.a === r.a && x.b === r.b);
          if (!entry) return [];
          return [
            [
              i + 1,
              label(study.config.workload),
              label(study.config.scale),
              label(study.config.track),
              label(study.device),
              label(study.engine),
              entry.n,
              fmt(entry.rho, 2),
            ],
          ];
        });
        detail.replaceChildren(
          el('h3', label(r.a) + ' and ' + label(r.b)),
          el(
            'p',
            'Median Spearman ρ ' +
              fmt(r.rho.median, 2) +
              ' · ' +
              fmt(100 * r.direction_agreement, 1) +
              '% sign agreement · ' +
              r.pilots +
              ' pilots' +
              (r.inspect ? ' · Inspect overlap' : ''),
            r.inspect ? 'note' : 'muted',
          ),
          table(['Pilot', 'Workload', 'Scale', 'Track', 'Device', 'Browser', 'Frameworks', 'ρ'], matches),
        );
      }
      const body = keys.map((key, i) => [
        label(key),
        ...keys.map((other, j) => {
          if (i === j) return '1';
          const r = pairs.find((x) => (x.a === key && x.b === other) || (x.b === key && x.a === other));
          if (!r) return '—';
          const rho = r.rho.median;
          const b = el('button', fmt(rho, 2), 'rho');
          b.style.background =
            'color-mix(in srgb,var(' +
            (rho < 0 ? '--other' : '--accent') +
            ') ' +
            Math.round(25 * Math.abs(rho)) +
            '%,var(--paper))';
          b.style.color = 'var(--ink)';
          b.setAttribute('aria-label', label(key) + ' and ' + label(other) + ' · ' + fmt(rho, 2));
          b.onclick = () => view(r);
          buttons.push([r, b]);
          return b;
        }),
      ]);
      matrix.append(table(['Median ρ', ...keys.map(label)], body));
      panel.append(
        el(
          'p',
          'Choose a pair to inspect its values in each pilot. Orange shows positive and blue shows negative associations. A dash means there was no usable variation.',
          'muted',
        ),
        matrix,
        detail,
      );
      view(pairs[0]);
    }
    render();
    if (data.missing_workloads.length)
      addNotes('Missing workloads · ' + data.missing_workloads.map(label).join(', '));
    addNotes(
      data.interpretation,
      'Each pilot contributes one coefficient per usable pair. Ranks across only a few entrants are coarse. A high correlation alone does not show that two measurements are interchangeable.',
    );
    $('notes').append(
      el('h3', 'How often does a weighting change reverse a pair?'),
      table(
        ['Weighting', 'Mean share of pairs reversed'],
        Object.entries(data.reversed_pair_pct)
          .sort((a, b) => b[1] - a[1])
          .map(([k, v]) => [label(k), fmt(v, 2) + '%']),
      ),
    );
    source('Collection method · ' + data.method);
    studies.forEach((s, i) =>
      source('Pilot ' + (i + 1) + ' · ' + s.window.start + ' · ' + s.pin + ' · ' + s.receipt),
    );
  }

  function trend(panel, group) {
    const rows = group.releases,
      keys = Object.keys(rows[0].metrics);
    const controls = el('div', undefined, 'controls'),
      chart = el('div', undefined, 'trend');
    chart.tabIndex = 0;
    const options = {
      index: 'Index with 95% intervals',
      ...Object.fromEntries(keys.map((k) => [k, label(k)])),
    };
    const selectMetric = select(controls, 'trend-' + group.series, 'Trend by study', options, render);
    panel.append(controls, chart);
    function node(tag, attributes, text) {
      const item = document.createElementNS('http://www.w3.org/2000/svg', tag);
      for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
      if (text != null) item.textContent = text;
      return item;
    }
    function render() {
      const measure = selectMetric.value,
        showIndex = measure === 'index';
      const values = rows.map((r) => (showIndex ? r.index : r.metrics[measure]));
      const extremes = showIndex ? [...values, ...rows.flatMap((r) => r.interval)] : values;
      const min = Math.min(...extremes),
        max = Math.max(...extremes);
      const span = max - min || Math.max(1, Math.abs(max) * 0.05);
      const center = (min + max) / 2,
        low = center - 0.65 * span,
        high = center + 0.65 * span;
      const width = Math.max(640, rows.length * 132 + 135);
      const x = (i) => 145 + (i * (width - 230)) / (rows.length - 1),
        y = (value) => 20 + (148 * (high - value)) / (high - low);
      const svg = node('svg', {
        viewBox: '0 0 ' + width + ' 214',
        role: 'img',
        'aria-label':
          options[measure] + ' · ' + rows.map((r, i) => r.version + ' ' + fmt(values[i], 2)).join(', '),
      });
      svg.style.minWidth = width + 'px';
      for (const value of [low, center, high]) {
        svg.append(
          node('line', { x1: 95, x2: width - 14, y1: y(value), y2: y(value), stroke: 'var(--line)' }),
          node('text', { x: 83, y: y(value) + 5, 'text-anchor': 'end' }, fmt(value, 2)),
        );
      }
      svg.append(
        node('polyline', {
          points: values.map((v, i) => x(i) + ',' + y(v)).join(' '),
          fill: 'none',
          stroke: 'var(--other)',
          'stroke-width': 2,
        }),
      );
      rows.forEach((r, i) => {
        if (showIndex)
          svg.append(
            node('line', {
              x1: x(i),
              x2: x(i),
              y1: y(r.interval[0]),
              y2: y(r.interval[1]),
              stroke: 'var(--accent)',
              'stroke-width': 3,
            }),
          );
        const dot = node('circle', {
          cx: x(i),
          cy: y(values[i]),
          r: 5,
          fill: 'var(--other)',
          stroke: 'var(--paper)',
          'stroke-width': 2,
        });
        dot.append(node('title', {}, r.version + ' · ' + fmt(values[i], 2)));
        svg.append(
          dot,
          node('text', { x: x(i), y: 187, 'text-anchor': 'middle' }, r.version),
          node('text', { x: x(i), y: 206, 'text-anchor': 'middle' }, r.date.slice(0, 10)),
        );
      });
      chart.replaceChildren(svg);
    }
    render();
  }

  function history() {
    $('status').textContent = 'Experimental · Matched conditions';
    $('scope').textContent =
      'Each series keeps the same workload, machine, browser, implementation track and collection method. A change in conditions starts a new series.';
    $('view-title').textContent = 'Release comparisons';
    const groups = data.series;
    const controls = el('div', undefined, 'controls');
    $('facets').append(controls);
    const framework = select(controls, 'tool', 'Framework', choices(groups, 'tool'), render, 'All');
    const changes = groups.flatMap((s) => s.releases).filter((x) => x.change);
    stats([
      ['Series', groups.length],
      ['Changes to versions or sources', changes.filter((x) => x.change.kind !== 'repeat').length],
      ['Regression alerts', changes.filter((x) => x.change.alert).length],
      ['Unresolved', changes.filter((x) => x.change.interpretation === 'unresolved').length],
    ]);
    function render() {
      const visible = groups.filter((s) => !framework.value || s.tool === framework.value);
      $('counter').textContent = visible.length + ' series';
      const panel = $('panel');
      panel.replaceChildren();
      for (const g of visible) {
        const m = g.context;
        panel.append(
          el('h3', names[g.tool] + ' · ' + label(m.workload) + ' · ' + label(m.track)),
          el(
            'p',
            [label(m.scale), label(m.network), label(m.device), label(m.engine), m.browser].join(' · '),
            'muted',
          ),
        );
        const rows = g.releases.map((row) => {
          const c = row.change;
          return [
            row.version,
            row.date.slice(0, 10),
            c ? label(c.kind) : '—',
            fmt(row.index, 2),
            band(row.interval),
            c ? points(c.points) : '—',
            c ? band([c.lower, c.upper]) : '—',
            c ? el('span', label(c.interpretation), c.alert ? 'flag' : '') : 'Baseline',
          ];
        });
        panel.append(
          table(
            [
              'Release',
              'Date',
              'Change type',
              'Index',
              '95% interval',
              'Change',
              'Simultaneous 95%',
              'Interpretation',
            ],
            rows,
          ),
        );
        const adjusted = g.releases.filter((row) => row.change?.adjusted);
        if (adjusted.length) {
          panel.append(
            el('h3', 'Relative to unchanged frameworks'),
            table(
              [
                'Release',
                'Controls',
                'Mean control change',
                'Adjusted gap',
                'Simultaneous 95%',
                'Interpretation',
              ],
              adjusted.map((row) => {
                const c = row.change.adjusted;
                return [
                  row.version,
                  c.controls.map((key) => names[key]).join(', '),
                  points(c.shift),
                  points(c.points),
                  band([c.lower, c.upper]),
                  label(c.interpretation),
                ];
              }),
            ),
          );
        }
        if (g.releases.length > 1) trend(panel, g);
        const metrics = Object.keys(g.releases[0].metrics);
        const detail = el('details');
        detail.append(
          el('summary', 'Metric trends and category changes'),
          table(
            ['Median', ...g.releases.map((r) => r.version)],
            metrics.map((k) => [label(k), ...g.releases.map((r) => fmt(r.metrics[k], 2))]),
          ),
          table(
            ['Category', ...g.releases.map((r) => r.version)],
            Object.keys(p.weights).map((k) => [label(k), ...g.releases.map((r) => fmt(r.axes[k], 2))]),
          ),
          el('p', 'Series digest · ' + g.series, 'stamp'),
        );
        panel.append(detail);
      }
    }
    render();
    addNotes(
      'An alert requires the upper endpoint of the change band to fall below −2 points for a new version or changed source or dependency pin. Repeating an identical build can expose drift.',
      'Changes share machine-day draws. Each simultaneous band includes a Student t interval adjusted for all changes, using the smaller session count. Where unchanged frameworks exist, their mean change is subtracted to show the relative trend. A change in measurements cannot by itself prove what caused it.',
    );
    for (const pin of distinct(groups.flatMap((g) => g.releases.map((r) => r.plan))))
      source('Study digest · ' + pin);
  }
  ({ checks, campaign, history, pilots })[kind]();
  $('export').onclick = () => {
    const { examples, ...portable } = data;
    const link = el('a');
    link.download = 'index-' + kind + '.json';
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(portable, null, 2)], { type: 'application/json' }),
    );
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 3000);
  };
})();
