"""Validate physical device and external network evidence without executing an adapter."""

from tools.protocol import digest, label, read, require, sha

from .spec import SPEC

SYSTEMS = {
    "mac-arm64": ("Darwin", "arm64"),
    "linux-x64": ("Linux", "x86_64"),
    "linux-arm64": ("Linux", "aarch64"),
    "windows-intel": ("Windows", "amd64"),
    "windows-amd": ("Windows", "amd64"),
    "android-entry": ("Android", "arm64"),
    "android-flagship": ("Android", "arm64"),
    "ios-older": ("iOS", "arm64"),
    "ios-current": ("iOS", "arm64"),
}


def check_machine(machine, engine, external=False):
    device = machine["device"]
    require(
        machine["engine"] == engine
        and engine in SPEC["devices"][device]
        and all(label(machine[k]) for k in ("browser", "cpu", "os", "node", "python", "architecture"))
        and all(type(machine[k]) is int and machine[k] > 0 for k in ("cores", "ram_mib"))
        and machine["locale"] == "en-US"
        and machine["zone"] == "UTC",
        "device mismatch",
    )
    graphics = machine["graphics"]
    require(
        label(machine["npm"])
        and set(graphics) == {"api", "renderer", "compositing", "rasterization"}
        and all(label(graphics[k]) for k in ("api", "renderer"))
        and all(graphics[k] is None or label(graphics[k]) for k in ("compositing", "rasterization")),
        "invalid browser graphics or toolchain",
    )
    system, arch = SYSTEMS[device]
    mobile = system in ("Android", "iOS")
    require(machine["system"] == system and machine["architecture"].lower() == arch, "hardware mismatch")
    if system == "Windows":
        require(device.split("-")[-1] in machine["cpu"].lower(), "CPU family mismatch")
    if mobile or engine == "safari":
        require(external and machine["presentation"] == "native", "physical browser required")
    else:
        require(machine["presentation"] == "headless", "controlled desktop display required")
    if mobile:
        width, height, scale = machine["viewport"]
        require(
            all(type(n) is int and n > 0 for n in (width, height))
            and 320 <= width <= height
            and type(scale) in (int, float)
            and 1 <= scale <= 6,
            "unregistered mobile viewport",
        )
    else:
        require(machine["viewport"] == [1366, 768, 1], "unexpected desktop viewport")


def adapter(root, plan):
    """Require an attributable acquisition procedure and disclose its identity in reports."""
    external = plan["adapter"] != "local"
    machine = plan["machine"]
    check_machine(machine, plan["engine"], external)
    if not external:
        require(
            plan["instrument"] == "local"
            and not (root / "adapter.json").exists()
            and (plan["config"]["network"] == "local" or plan["engine"] in ("chromium", "edge")),
            "unsupported local network profile",
        )
        return
    record = read(root / "adapter.json")
    require(
        set(record)
        == {
            "operator",
            "runner_sha256",
            "procedure",
            "physical",
            "device_model",
            "network_method",
            "measurement_methods",
            "queue",
            "machine",
        }
        and digest(record) == plan["adapter"]
        and record["physical"] is True
        and record["machine"] == machine
        and record["queue"] == plan["queue"]
        and plan["queue"]
        and sha(record["runner_sha256"])
        and record["runner_sha256"] == plan["instrument"]
        and all(label(record[k]) for k in ("operator", "device_model", "procedure", "network_method")),
        "invalid external operator record",
    )
    methods = record["measurement_methods"]
    require(
        set(methods) == {"browser", "cpu", "rss", "thermal", "input", "frames", "display"}
        and all(label(x) for x in methods.values()),
        "missing physical instrument description",
    )


def stage(root, queue, pin, key, *, mode, seed, dependencies, install, pilot, precision, sessions=None):
    """Prepare releases for an operator without linking a phone or serving a public port."""
    import secrets

    from tools.study import write

    from .conformance import steps
    from .evidence import contract
    from .study import build_projects

    require(digest(queue) == pin and queue["contract"] == contract(), "queue mismatch")
    job = queue["jobs"][key]
    require(job["runnable"] and job["adapter"] == "external", "choose an external cell")
    config = job["config"]
    tools = job["ids"]
    builds, prior, schedule = build_projects(
        root,
        tools,
        config,
        mode=mode,
        engine=job["engine"],
        seed=seed,
        install=install,
        dependencies=dependencies,
        pilot=pilot,
        precision=precision,
        sessions=sessions,
    )
    challenge = secrets.randbits(52)
    ticket = dict(
        queue=[pin, key],
        mode=mode,
        seed=seed,
        challenge=challenge,
        builds=builds,
        pilot=prior,
        schedule=schedule,
        ids=tools,
        engine=job["engine"],
        device=job["device"],
        config=config,
        contract=contract(),
    )
    write(root / "ticket.json", ticket)
    device = job["device"]
    system, architecture = SYSTEMS[device]
    mobile = system in ("Android", "iOS")
    template = dict(
        operator="",
        runner_sha256="",
        procedure="",
        physical=None,
        device_model="",
        network_method="",
        queue=[pin, key],
        measurement_methods=dict.fromkeys(
            ("browser", "cpu", "rss", "thermal", "input", "frames", "display"), ""
        ),
        machine=dict(
            device=device,
            system=system,
            os="",
            architecture=architecture,
            cpu="",
            cores=None,
            ram_mib=None,
            engine=job["engine"],
            browser="",
            python="",
            node="",
            npm="",
            graphics=dict(api="", renderer="", compositing=None, rasterization=None),
            playwright="",
            psutil="",
            presentation="native" if mobile or job["engine"] == "safari" else "headless",
            viewport=[] if mobile else [1366, 768, 1],
            locale="en-US",
            zone="UTC",
        ),
    )
    write(root / "adapter-template.json", template)
    task = config["workload"]
    return dict(
        ticket=digest(ticket),
        queue=ticket["queue"],
        actions=steps(task, seed, size=config["size"]),
        conformance=steps(task, challenge, size=config["size"]),
        challenge=steps(task, challenge, hidden=True, size=config["size"]),
    )


def freeze(root, pin):
    """Bind the external instrument, unmodified releases and actual oracle evidence."""
    from tools.study import private_target

    from .evidence import contract
    from .study import check_release, register

    private_target(root)
    ticket = read(root / "ticket.json")
    require(sha(pin) and pin == digest(ticket) and ticket["contract"] == contract(), "ticket mismatch")
    record = read(root / "adapter.json")
    machine = record["machine"]
    require(machine["device"] == ticket["device"], "device differs from ticket")
    mode = ticket["mode"]
    if ticket["pilot"]:
        require(ticket["pilot"]["machine"] == machine, "pilot machine differs")
    candidate = dict(ticket, machine=machine, adapter=digest(record), instrument=record["runner_sha256"])
    adapter(root, candidate)
    for tool in ticket["ids"]:
        check_release(root, ticket, tool)
    return register(
        root,
        ticket["ids"],
        ticket["config"],
        mode=mode,
        seed=ticket["seed"],
        engine=ticket["engine"],
        queue=ticket["queue"],
        challenge=ticket["challenge"],
        builds=ticket["builds"],
        machine=machine,
        pilot=ticket["pilot"],
        schedule=ticket["schedule"],
        acquisition=digest(record),
    )


def seal(root, pin, session, start, stop):
    """Seal a complete external session. Full replay still requires all receipt pins."""
    from tools.study import private_target, write

    from .study import clock, digest_tree, slot_order, validate_plan

    private_target(root)
    plan = validate_plan(root, pin)
    require(
        plan["adapter"] != "local" and 1 <= session <= len(plan["schedule"]["orders"]),
        "invalid external session",
    )
    previous = clock(plan["created"])
    for i in range(1, session):
        earlier = root / f"session-{i}"
        receipt = read(earlier / "receipt.json")
        require(
            receipt["plan"] == pin and digest_tree(earlier / "evidence") == receipt["evidence"],
            "prior session drift",
        )
        previous = clock(receipt["stop"])
    require(
        previous <= clock(start) < clock(stop) and (session == 1 or previous.date() < clock(start).date()),
        "invalid session times",
    )
    base = root / f"session-{session}"
    folder = base / "evidence"
    expected = {"calibration.json", "warmup.json"} | {name for name, _ in slot_order(plan, session - 1)}
    require({p.name for p in folder.iterdir()} == expected, "missing or extra external evidence")
    receipt = dict(start=start, stop=stop, plan=pin, evidence=digest_tree(folder))
    write(base / "receipt.json", receipt)
    return digest(receipt)
