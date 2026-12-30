"""Isolate a browser process per visit. No browser substitution or implicit emulation."""

from __future__ import annotations

import sys
from contextlib import contextmanager
from urllib.parse import urlsplit

from tools.protocol import require

from .platforms import BrowserProcess, WebKitServices, launch_options
from .spec import LAB, SPEC

PROBE = (LAB / "probe.js").read_text(encoding="utf-8")
ENGINES = ("chromium", "firefox", "webkit", "edge")


@contextmanager
def launch(pw, engine):
    import psutil

    require(engine in ENGINES, "native mobile, Safari and remote devices require external measurement")

    def descendants():
        return {p.pid: p for p in psutil.Process().children(recursive=True)}

    before = descendants()
    services = (
        WebKitServices(pw.webkit.executable_path) if engine == "webkit" and sys.platform == "darwin" else None
    )
    with launch_options(engine) as options:
        browser = getattr(pw, "chromium" if engine == "edge" else engine).launch(**options)
        with _managed(browser, before, descendants, engine, services) as state:
            yield state


@contextmanager
def _managed(browser, before, descendants, engine, services):
    try:
        if engine in ("chromium", "edge"):
            client = browser.new_browser_cdp_session()
            processes = client.send("SystemInfo.getProcessInfo")["processInfo"]
            pid = next(p["id"] for p in processes if p["type"] == "browser")
            client.detach()
        else:
            after = descendants()
            new = set(after) - set(before)
            candidates = [p for i, p in after.items() if i in new and p.ppid() not in new]
            require(len(candidates) == 1, "ambiguous browser process boundary")
            pid = candidates[0].pid
        require(pid not in before, "browser isolation failed")
        yield browser, BrowserProcess(pid, services)
    finally:
        browser.close()


@contextmanager
def page_for(browser, network, *, instrument=True):
    preset = SPEC["network"][network]
    context = browser.new_context(
        viewport={"width": 1366, "height": 768},
        device_scale_factor=1,
        locale="en-US",
        timezone_id="UTC",
        service_workers="block",
    )
    try:
        page = context.new_page()
        page.set_default_timeout(15000)
        if network != "local":
            require(browser.browser_type.name == "chromium", "network shaping requires a supported adapter")
            cdp = context.new_cdp_session(page)
            cdp.send("Network.enable")
            cdp.send(
                "Network.emulateNetworkConditions",
                dict(
                    offline=False,
                    latency=preset["rtt_ms"],
                    downloadThroughput=preset["down_mbps"] * 125000,
                    uploadThroughput=preset["up_mbps"] * 125000,
                ),
            )
        if instrument:
            page.add_init_script(PROBE)
        yield page
    finally:
        context.close()


def navigate(page, url, *, repeat=False):
    if repeat:
        page.evaluate("history.replaceState(history.state,'',location.pathname+location.search)")
    response = page.reload(wait_until="load") if repeat else page.goto(url, wait_until="load")
    # Gecko reports a successful HTTP revalidation as 304. Only a reload
    # with an actual new navigation and visible hydration can use the cache.
    require(
        response
        and (response.ok or (repeat and response.status == 304))
        and urlsplit(page.url)[:4] == urlsplit(url)[:4],
        "navigation failure",
    )
    page.wait_for_function("window.__indexLab?.ready > 0")
    return page.evaluate("""() => {
       const nav=performance.getEntriesByType('navigation')[0], resources=__indexLab.delivery();
       return {ready_ms:__indexLab.ready, lcp_ms:__indexLab.lcp, navigation:nav.type,
               resources,requests:resources.length, transfer_bytes:resources.reduce((t,x)=>t+x.bytes,0),
               body_bytes:resources.reduce((t,x)=>t+x.body,0),
               document_ms:nav.responseEnd,dom_loaded_ms:nav.domContentLoadedEventEnd,
               fcp_ms:performance.getEntriesByName('first-contentful-paint')[0]?.startTime??null,
               ttfb_ms:nav.responseStart};
    }""")


def trace_action(page, index, action, value):
    if action in ("edit", "add"):
        page.locator("#editor" if action == "edit" else "#sku").fill(value)
    page.locator("#" + action).click()
    return page.evaluate("i=>window.__indexLab.read(i)", index)


def frames(page, count, *, move=False, pause=0):
    return page.evaluate(
        """({count,move,pause})=>new Promise((resolve,reject)=>{
      const el=document.scrollingElement || document.documentElement;
      const span=Math.max(0,el.scrollHeight-el.clientHeight);
      let prev,values=[],paused=false,handle;
      const timer=setTimeout(()=>{
        cancelAnimationFrame(handle);
        reject(Error('display control timed out'));
      },Math.max(15000,count*500));
      function tick(t) {
        if (prev!==undefined && t!==prev) values.push(t-prev);
        if (values.length===count) {
          clearTimeout(timer);
          return resolve(values);
        }
        if (move&&span) el.scrollTop=span*(values.length+1)/count;
        if (pause&&!paused&&values.length===3) {
          paused=true;
          const end=performance.now()+pause;
          while(performance.now()<end) {}
        }
        prev=t;
        handle=requestAnimationFrame(tick);
      }
      handle=requestAnimationFrame(tick);
    })""",
        dict(count=count, move=move, pause=pause),
    )


def local_only(page, url, errors):
    origin = urlsplit(url).netloc

    def observe(request):
        target = urlsplit(request.url)
        if target.netloc != origin and target.scheme not in ("data", "blob"):
            errors.append("unexpected request")

    page.on("request", observe)
    page.on("response", lambda r: errors.append("HTTP " + str(r.status)) if r.status >= 400 else None)
    page.on("pageerror", lambda exc: errors.append("page error"))
