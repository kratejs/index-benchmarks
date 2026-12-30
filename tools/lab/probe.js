// Installed at document start, before any application script. No automation IPC
// occurs between input and the presentation proxy. Event Timing is diagnostic
// because browsers can censor, coarsen or omit short events.
(() => {
  performance.setResourceTimingBufferSize(30000);
  const trace = { ready: null, lcp: null, events: [], actions: [], longFrames: [], tasks: [] };
  window.__indexLab = trace;
  function watch(type, accept, options = {}) {
    if (!PerformanceObserver.supportedEntryTypes.includes(type)) return;
    new PerformanceObserver((batch) => {
      for (const entry of batch.getEntries()) accept(entry);
    }).observe({ type, buffered: true, ...options });
  }
  watch('largest-contentful-paint', (e) => {
    trace.lcp = e.startTime;
  });
  watch('long-animation-frame', (e) => trace.longFrames.push([e.startTime, e.duration]));
  watch('longtask', (e) => trace.tasks.push([e.startTime, e.duration]));
  watch(
    'event',
    (e) => {
      if (!['pointerdown', 'click', 'keydown'].includes(e.name)) return;
      trace.events.push({
        kind: e.name,
        start: e.startTime,
        queue: e.processingStart - e.startTime,
        processing: e.processingEnd - e.processingStart,
        presentation: Math.max(0, e.startTime + e.duration - e.processingEnd),
        duration: e.duration,
      });
    },
    { durationThreshold: 16 },
  );

  function presented(done) {
    const previous = trace.lastFrame;
    requestAnimationFrame(function afterFrame(t) {
      // Firefox can call more than one rAF batch with the same timestamp.
      // A second notification for an old frame cannot show this update.
      if (t === previous) return requestAnimationFrame(afterFrame);
      // Schedule one task after the rendering opportunity. This is not an optical measurement.
      const channel = new MessageChannel();
      channel.port1.onmessage = () => {
        channel.port1.close();
        channel.port2.close();
        done(performance.now(), t);
      };
      channel.port2.postMessage(null);
    });
  }
  trace.delivery = () => {
    const entries = [
      ...performance.getEntriesByType('navigation'),
      ...performance.getEntriesByType('resource'),
    ];
    return entries.map((r, i) => ({
      path: r.name.startsWith(location.origin + '/') ? new URL(r.name).pathname : '(inline)',
      kind: i === 0 ? 'document' : r.initiatorType || 'resource',
      bytes: r.transferSize,
      body: r.encodedBodySize,
      decoded: r.decodedBodySize,
    }));
  };
  let pending = null,
    readySeen = false;
  addEventListener(
    'pointerdown',
    (e) => {
      const button = e.target.closest('button');
      if (!button || !e.isTrusted) return;
      pending = {
        action: button.id,
        start: e.timeStamp,
        dispatch: performance.now(),
        before: document.getElementById('result').dataset.rev,
      };
    },
    true,
  );
  addEventListener(
    'click',
    (e) => {
      if (pending && e.isTrusted) pending.click = performance.now();
    },
    true,
  );
  addEventListener('click', () => {
    if (pending) pending.handlerEnd = performance.now();
  });
  new MutationObserver(() => {
    if (!readySeen && document.getElementById('ready')) {
      readySeen = true;
      presented((t) => {
        trace.ready = t;
      });
    }
    if (!pending || !pending.click || pending.commit) return;
    const result = document.getElementById('result');
    if (!result || result.dataset.rev === pending.before) return;
    const action = pending;
    action.commit = performance.now();
    action.revision = Number(result.dataset.rev);
    action.output = result.textContent;
    presented((t, frame) => {
      action.present = t;
      requestAnimationFrame(function nextFrame(time) {
        if (time === frame) return requestAnimationFrame(nextFrame);
        action.settled = performance.now();
        const final = document.getElementById('result');
        action.confirmed =
          Number(final.dataset.rev) === action.revision && final.textContent === action.output;
        const rows = document.getElementById('rows');
        action.rowCount = rows?.childElementCount ?? 0;
        // Inspect the boundaries after measuring. The separate untimed
        // conformance run verifies every visible cell and chart value.
        action.edges = action.rowCount
          ? [rows.firstElementChild, rows.lastElementChild].map((row) =>
              [...row.children].filter((node) => node.tagName !== 'METER').map((node) => node.textContent),
            )
          : [];
        action.detail = document.getElementById('detail')?.textContent ?? '';
        trace.actions.push(action);
        if (pending === action) pending = null;
        if (trace.resolve) {
          trace.resolve(action);
          trace.resolve = null;
        }
      });
    });
  }).observe(document, { attributes: true, attributeFilter: ['data-rev'], subtree: true, childList: true });
  trace.read = (index) =>
    trace.actions[index] ||
    new Promise((resolve, reject) => {
      const timeout = setTimeout(() => reject(Error('no completed presentation')), 8000);
      trace.resolve = (action) => {
        clearTimeout(timeout);
        resolve(action);
      };
    });
})();
