"""Untimed, independent browser oracle. Does not read application state or JS model."""

from __future__ import annotations

import hashlib
import random
import re
import sys
from functools import lru_cache
from urllib.parse import urlsplit

from tools.protocol import digest, require, sha

from . import visual
from .apps import LABELS
from .spec import SPEC, WORKLOADS, seed_for


def steps(task, seed, *, hidden=False, size=None):
    actions = list(WORKLOADS[task]["actions"])
    rng = random.Random(seed_for(task, seed, "challenge" if hidden else "timed"))
    if hidden:
        # Different length, order and inputs. Reveal only after the releases are frozen.
        n = rng.randint(2, 6)
        actions = {
            "content": ["next"] * n + ["bookmark", "previous", "filter", "all", "reset"],
            "commerce": ["checkout", "add", "add"] + ["increase"] * n + ["add", "cart", "checkout", "reset"],
            "dashboard": ["tick"] * n + ["alerts", "all", "tick", "reset"],
            "data": ["reverse", "sort"] + ["update"] * n + ["page", "filter", "reset"],
            "dynamic": ["more", "like"] + ["more"] * n + ["filter", "like", "reset"],
            "workspace": ["new", "edit", "save", "new", "edit", "edit", "undo", "save", "reset"],
        }[task]
        # Mix additional legal decisions into every challenge. Varying only
        # the repeat count would yield just five possible non-editor scripts.
        choices = {
            "content": ("filter", "previous", "next", "all", "bookmark"),
            "commerce": ("add", "increase", "cart", "checkout", "filter"),
            "dashboard": ("tick", "alerts", "tick", "all"),
            "data": ("sort", "update", "page", "reverse", "filter"),
            "dynamic": ("more", "like", "all", "filter"),
        }
        if task in choices:
            actions[-1:-1] = rng.choices(choices[task], k=rng.randint(3, 8))
    if task == "commerce":
        first = hidden

        def product(action):
            nonlocal first
            if action != "add":
                return ""
            if first:
                first = False
                return "0"
            return str(1 + 2 * rng.randrange((size or WORKLOADS[task]["sizes"][0]) // 2))

        return [(a, product(a)) for a in actions]
    return [
        (action, f"Note {rng.randrange(10**7)} & <field>" if action == "edit" else "") for action in actions
    ]


def challenge_hash(config, seed):
    # Tracks and network profiles must implement the same state transitions.
    # Their distinct builds and transport settings are bound in the plan.
    task = config["workload"]
    return digest(
        [task, config["scale"], config["size"], seed, steps(task, seed, hidden=True, size=config["size"])]
    )


@lru_cache(maxsize=512)
def oracle(task, size, history):
    """Recompute all visible cells from independent Python operations."""
    actions = [a for a, _ in history]
    if "reset" in actions:
        last = len(actions) - actions[::-1].index("reset")
        return oracle(task, size, history[last:])
    if task == "content":
        topic, page, saved = False, 0, 0
        for a in actions:
            if a in ("filter", "all"):
                topic, page = a == "filter", 0
            if a == "next":
                page = min(page + 1, (size - 1) // (4 if topic else 1))
            if a == "previous":
                page = max(page - 1, 0)
            if a == "bookmark":
                saved = page * (4 if topic else 1) + 1
        ids = range(1, size + 1, 4 if topic else 1)
        message = f"Guide {ids[page]} · Saved {saved} · {len(ids)} articles"
        current = ids[page]
        detail = f"Chapter {current} covers installation, configuration and examples for topic {(current - 1) % 4 + 1}."
        rows = [[f"Guide {i}", f"Topic {(i - 1) % 4 + 1}"] for i in ids[page : page + 100]]
    elif task == "commerce":
        mode = "Shop"
        basket = {}
        last = None
        for action, value in history:
            if action == "filter":
                mode = "Shop"
            if action == "add":
                if not value.isdecimal() or not 1 <= int(value) <= size:
                    mode = "Unknown product"
                    continue
                last = int(value)
            if action in ("add", "increase") and last:
                basket[last] = basket.get(last, 0) + 1
                mode = "Shop"
            if action == "cart":
                mode = "Cart"
            if action == "checkout":
                mode = "Receipt" if basket else "Empty cart"
        ids = range(1, size + 1, 2 if "filter" in actions else 1)
        prices = {i: 21 + (i - 1) % 97 for i in basket}
        amount = sum(prices[i] * n for i, n in basket.items())
        message = f"{mode} · {sum(basket.values())} items · £{amount} · {len(ids)} results"
        detail = "Delivery is included."
        if mode == "Receipt":
            detail = "Order confirmed for " + ", ".join(
                f"{basket[i]} × Field pack {i}" for i in sorted(basket)
            )
        if mode == "Unknown product":
            detail = f"Choose a number from 1 to {size}."
        if mode == "Shop":
            rows = [[f"Field pack {i}", f"£{21 + (i - 1) % 97}"] for i in ids[:100]]
        else:
            rows = [[f"Field pack {i}", f"{basket[i]} × £{prices[i]}"] for i in sorted(basket)]
    elif task == "dashboard":
        tick = actions.count("tick")
        alerts = next((a for a in reversed(actions) if a in {"alerts", "all"}), None) == "alerts"
        detail = "Monitoring stations at 70 kW and above" if alerts else "Live power across all stations"
        values = [(13 + 17 * i + 7 * tick) % 101 for i in range(size)]
        rows = [[f"Station {i + 1}", str(v)] for i, v in enumerate(values) if not alerts or v >= 70]
        message = f"Frame {tick} · {len(rows)} stations · {sum(int(r[1]) for r in rows)} kW"
    elif task == "data":
        updates = actions.count("update")
        values = [((i * 43 + 11) % 1009 + (updates if i % 10 == 0 else 0), i + 1) for i in range(size)]
        if "sort" in actions:
            values.sort()
        if actions.count("reverse") % 2:
            values.reverse()
        page = actions.count("page")
        if "filter" in actions:
            values = [r for r in values if r[1] % 2]
            page = actions[::-1][: actions[::-1].index("filter")].count("page")
        page %= len(values) // 100
        detail = "SKU · Stock on hand"
        current = values[page * 100 : (page + 1) * 100]
        rows = [[str(i), f"Part {i}", str(v)] for v, i in current]
        message = f"{len(values)} rows · Page {page + 1} · {sum(v for v, _ in current)} units"
    elif task == "dynamic":
        detail = "Latest announcements from the community"
        likes = actions.count("like")
        local = next((a for a in reversed(actions) if a in {"filter", "all"}), None) == "filter"
        rows = [
            [f"Message {i + 1}", f"{likes} likes" if not i else f"Channel {i % 3 + 1}"]
            for i in range(24 * (1 + actions.count("more")))
            if not local or i % 3 == 0
        ]
        message = f"Feed · {len(rows)} posts · {likes} likes"
    else:
        require(task == "workspace", "unknown task")
        notes, edits = [], [""]
        for a, value in history:
            if a == "new":
                notes.append("")
                edits = [""]
            if a == "edit":
                edits.append(value)
            if a == "undo":
                edits.pop()
            if a == "save":
                notes[-1] = edits[-1]
        rows = [[f"Note {i + 1}", v or "Untitled"] for i, v in enumerate(notes)]
        detail = edits[-1] or "Start writing a note"
        message = f"{len(notes)} notes · Draft {edits[-1]} · Saved {notes[-1] if notes else ''}"
    return dict(message=message, detail=detail, rows=rows)


READ_VIEW = """() => {
 const visible = node => !!node && node.getBoundingClientRect().height>0 &&
   getComputedStyle(node).visibility!=='hidden' && getComputedStyle(node).opacity!=='0';
 const result=document.querySelector('#result'),detail=document.querySelector('#detail');
 const rows=[...document.querySelectorAll('#rows > *')];
 return {message:visible(result)?result.textContent:null,detail:visible(detail)?detail.textContent:null,rows:rows.map(r=>visible(r)?
   [...r.children].filter(e=>e.tagName!=='METER').map(e=>visible(e)?e.textContent:null):null)}
}"""


def check_view(page, task, size, history):
    expected = oracle(task, size, tuple(history))
    actual = page.evaluate(READ_VIEW)
    if actual != expected:
        for field in expected:
            if actual[field] != expected[field]:
                label, left, right = field, expected[field], actual[field]
                if field == "rows":
                    from itertools import zip_longest

                    index, left, right = next(
                        (i, a, b) for i, (a, b) in enumerate(zip_longest(left, right), 1) if a != b
                    )
                    label = f"row {index}"
                raise ValueError(
                    f"{task} mismatch after {len(history)} actions in {label}: expected {left!r}, got {right!r}"
                )
    if task == "dashboard":
        require(
            page.locator("meter").evaluate_all("nodes=>nodes.map(n=>n.value)")
            == [int(r[1]) for r in expected["rows"]],
            "incorrect chart values",
        )
    if task == "commerce" and expected["message"].startswith("Receipt"):
        require("Order confirmed" in page.locator("#detail").inner_text(), "missing confirmation")
    return digest(actual)


def click(page, action, value, revision):
    if action in ("edit", "add"):
        page.locator("#editor" if action == "edit" else "#sku").fill(value)
    page.locator("#" + action).click()
    page.locator(f'#result[data-rev="{revision}"]').wait_for(state="visible")


def inspect(browser, url, config, seed, artifacts=None):
    task, size = config["workload"], config["size"]
    query = "?user=29" if task == "dynamic" else ""
    home = url + query
    requests, errors, images, proofs = [], [], {}, []
    fault_url = url + "work.css"
    controlled_failures, successful_loads = [], []
    testing_failure = False
    context = browser.new_context(
        viewport={"width": 1366, "height": 768},
        locale="en-US",
        timezone_id="UTC",
        service_workers="block",
        device_scale_factor=1,
    )
    context.set_default_timeout(8000)

    def restrict(route):
        target = route.request.url
        if target.startswith(url) or target.startswith(("data:", "blob:")):
            requests.append(urlsplit(target).path)
            if testing_failure and target == fault_url:
                route.fulfill(
                    status=503, content_type="text/css", body="", headers={"cache-control": "no-store"}
                )
            else:
                route.continue_()
        else:
            errors.append("external request")
            route.abort()

    context.route("**/*", restrict)

    def check_response(response):
        if testing_failure and response.url == fault_url and response.status == 503:
            controlled_failures.append(response.status)
        elif response.url == fault_url and response.status == 200:
            successful_loads.append(response.status)
        elif response.status >= 400:
            errors.append(response.status)

    def check_console(message):
        if message.type == "error":
            if testing_failure and ("503" in message.text or message.location.get("url") == fault_url):
                return
            errors.append(message.text[:120])

    context.on("response", check_response)
    page = context.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)[:120]))
    page.on("console", check_console)

    def load(target=home):
        # Avoid treating a fragment-only navigation as a new document.
        page.goto("about:blank")
        response = page.goto(target, wait_until="load")
        require(
            response and response.ok and re.search(r'<output [^>]*\bid=["\']?result\b', response.text()),
            "no prerendered result",
        )
        page.locator("#ready").wait_for()
        require(page.locator("h1").inner_text() == WORKLOADS[task]["title"], "page title")
        if task == "dynamic":
            require(page.locator("#user").inner_text() == "29", "hydration changed user")

    def snap(name):
        body = page.locator("main").screenshot(animations="disabled", caret="hide")
        images[name] = hashlib.sha256(body).hexdigest()
        if artifacts:
            with (artifacts / (name + ".png")).open("xb") as f:
                f.write(body)

    try:
        # An independent fixture withholds the stylesheet. The app must still
        # hydrate and perform an action, then recover its layout on a retry.
        testing_failure = True
        load()
        require(
            controlled_failures
            and not successful_loads
            and page.locator("main").evaluate("e=>getComputedStyle(e).maxWidth==='none'"),
            f"stylesheet failure did not take effect ({controlled_failures}, {successful_loads})",
        )
        journey = steps(task, seed, size=size)
        click(page, *journey[0], 1)
        check_view(page, task, size, journey[:1])
        testing_failure = False
        load()
        require(
            successful_loads and page.locator("main").evaluate("e=>getComputedStyle(e).maxWidth==='850px'"),
            "stylesheet retry failed",
        )
        proofs.append(check_view(page, task, size, []))
        snap("initial")
        for name in set(WORKLOADS[task]["actions"]):
            button = page.get_by_role("button", name=LABELS[name], exact=True)
            require(
                button.count() == 1 and button.is_enabled() and button.is_visible(),
                "missing accessible button",
            )
        if task == "commerce":
            require(page.get_by_role("textbox", name="Product number").count() == 1, "missing product label")
        if task == "workspace":
            require(page.get_by_role("textbox", name="Note text").count() == 1, "missing editor label")
        # Keyboard navigation in stock macOS WebKit uses Option-Tab to include controls.
        tab = "Alt+Tab" if sys.platform == "darwin" and browser.browser_type.name == "webkit" else "Tab"
        page.keyboard.press(tab)
        target = "#editor" if task == "workspace" else "#" + WORKLOADS[task]["actions"][0]
        require(
            page.locator(target).evaluate(
                "el=>el===document.activeElement&&getComputedStyle(el).outlineStyle!=='none'"
            ),
            "invisible keyboard focus",
        )
        if task == "workspace":
            page.keyboard.press(tab)
            require(page.locator("#new").evaluate("el=>el===document.activeElement"), "editor tab order")
        page.keyboard.press("Enter")
        page.locator('#result[data-rev="1"]').wait_for()
        check_view(page, task, size, steps(task, seed, size=size)[:1])
        page.keyboard.press("Space")
        page.locator('#result[data-rev="2"]').wait_for()
        load()
        for hidden in (False, True):
            journey = steps(task, seed, hidden=hidden, size=size)
            for n, (action, value) in enumerate(journey, 1):
                click(page, action, value, n)
                proofs.append(check_view(page, task, size, journey[:n]))
                if not hidden and n == len(journey) - 1:
                    snap("changed")
            page.go_back()
            page.locator(f'#result[data-rev="{len(journey) - 1}"]').wait_for()
            check_view(page, task, size, journey[:-1])
            page.reload()
            page.locator(f'#result[data-rev="{len(journey) - 1}"]').wait_for()
            check_view(page, task, size, journey[:-1])
            page.go_forward()
            page.locator(f'#result[data-rev="{len(journey)}"]').wait_for()
            check_view(page, task, size, journey)
            load()
        if task in ("content", "commerce"):
            kind = "guide" if task == "content" else "product"
            name = "Guide" if task == "content" else "Field pack"
            hrefs = page.locator("#rows a").evaluate_all("links=>links.map(a=>a.getAttribute('href'))")
            require(hrefs == [f"/{kind}/{i + 1}/" for i in range(min(100, size))], "invalid links")
            for i in (1, random.Random(seed).randint(1, size), size):
                response = page.goto(url + f"{kind}/{i}/")
                body = (
                    f"Chapter {i} covers installation, configuration and examples for topic {(i - 1) % 4 + 1}."
                    if task == "content"
                    else f"Price £{21 + (i - 1) % 97}. Delivery is included."
                )
                require(
                    response.ok
                    and page.locator("h1").inner_text() == f"{name} {i}"
                    and page.locator("main p").inner_text() == body
                    and page.get_by_role("link", name="Return home").get_attribute("href") == "/",
                    "invalid deep link",
                )
        load(home + "#step-invalid")
        check_view(page, task, size, [])
        for width in (683, 320):
            page.set_viewport_size(dict(width=width, height=740))
            load()
            journey = steps(task, seed, size=size)
            for n, (action, value) in enumerate(journey, 1):
                click(page, action, value, n)
                check_view(page, task, size, journey[:n])
                require(
                    page.evaluate("document.documentElement.scrollWidth<=innerWidth"), "horizontal overflow"
                )
            if width == 320:
                snap("narrow")
        require(requests and not errors, f"network or page errors: {errors[:2]}")
        return dict(
            verified=[c for c in SPEC["checks"] if c != "visual"],
            images=images,
            views=proofs,
            requests=sorted(requests),
            paths=digest(sorted(requests)),
            resource_retry=[controlled_failures[0], successful_loads[0]],
            challenge=challenge_hash(config, seed),
        )
    finally:
        context.close()


def expected_views(config, challenge):
    task, size = config["workload"], config["size"]
    observations = [digest(oracle(task, size, ()))]
    for hidden in (False, True):
        script = steps(task, challenge, hidden=hidden, size=size)
        observations.extend(digest(oracle(task, size, tuple(script[:n]))) for n in range(1, len(script) + 1))
    return observations


def check_proof(proof):
    """Check one implementation independently. Equivalence still requires a peer."""
    require(
        proof["verified"] == [c for c in SPEC["checks"] if c != "visual"]
        and proof["paths"] == digest(proof["requests"])
        and proof["resource_retry"] == [503, 200]
        and {"/", "/work.css"} <= set(proof["requests"])
        and all(
            isinstance(path, str)
            and path.startswith("/")
            and not path.startswith("//")
            and "?" not in path
            and "#" not in path
            for path in proof["requests"]
        )
        and sha(proof["challenge"]),
        "missing conformance gate",
    )
    require(
        set(proof["images"]) == {"initial", "changed", "narrow"}
        and len(set(proof["images"].values())) > 1
        and all(map(sha, proof["images"].values())),
        "screenshots differ, inspect both implementations before timing",
    )


def acceptance(proofs, folders=None, *, visual_results=None):
    """Visual equivalence is cross-entrant and only valid within a single platform."""
    require(len(proofs) >= 2, "missing conformance peer")
    ref = next(iter(proofs.values()))
    for proof in proofs.values():
        check_proof(proof)
        require(
            proof["views"] and proof["views"] == ref["views"] and proof["challenge"] == ref["challenge"],
            "non-equivalent app states",
        )
    comparison = visual.compare(proofs, folders)
    if visual_results is not None:
        visual_results.update(comparison)
    return list(SPEC["checks"])
