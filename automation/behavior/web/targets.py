"""Build provider output without an account. Never publish an application."""

import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

# Reuse the same minimal sites and credential-free environment as the
# Cloudflare checks. The emitted handlers and runtimes differ by provider.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cloudflare"))
from local import write, run, environment, save, free_port, get
import apps
import workers
from install import install, pins, deps

PLUGINS = {
    "krate": "",
    "astro": "@astrojs/vercel@12.0.3 @astrojs/netlify@8.3.1",
    "sveltekit": "@sveltejs/adapter-vercel@7.0.6 @sveltejs/adapter-netlify@7.1.2 @sveltejs/adapter-bun@1.1.0 bun@1.5.0",
    "nuxt": "",
    "solidstart": "@netlify/vite-plugin@3.2.0",
    "react-router": "@react-router/dev@8.5.5 @react-router/node@8.5.5 vite@8.4.6 @netlify/vite-plugin-react-router@4.0.2",
    "qwik-city": "bun@1.5.0 @netlify/edge-functions@5.1.1 deno@2.9.10",
}


def prepare(tool):
    root = Path.cwd() / tool
    pins[tool] += " " + PLUGINS[tool]
    if not (root / "node_modules").is_dir():
        install(root, tool)
    for name, version in deps(tool).items():
        if json.loads((root / "node_modules" / name / "package.json").read_text())["version"] != version:
            raise RuntimeError("Wrong version for " + name)
    return root


def project(tool, platform, tag):
    api = "/api/status"
    response = 'new Response("order-"+new URL(request.url).searchParams.get("id")+"-' + tag + '")'
    if tool in ("krate", "sveltekit", "nuxt", "astro"):
        files, build, _ = apps.fixture(tool)
        for key, src in files.items():
            files[key] = src.replace(apps.response, response)
        if tool == "krate":
            # Krate's deploy subcommand generates local build artifacts.
            build = ["krate", "deploy", "--target", platform]
        if tool == "sveltekit":
            files["vite.config.js"] = files["vite.config.js"].replace(
                "adapter-cloudflare", "adapter-" + platform
            )
            if platform == "vercel":
                files["vite.config.js"] = files["vite.config.js"].replace(
                    "adapter()", "adapter({regions:['iad1']})"
                )
        if tool == "astro":
            files["astro.config.mjs"] = (
                "import adapter from '@astrojs/"
                + platform
                + "';export default {output:'server',adapter:adapter()}"
            )
        if tool == "nuxt":
            files["nuxt.config.ts"] = files["nuxt.config.ts"].replace("cloudflare-pages", platform)
            files["server/api/status.get.ts"] = (
                "import {defineHandler,getQuery} from 'nuxt/server';export default defineHandler(event=>'order-'+getQuery(event).id+'-"
                + tag
                + "')"
            )
    elif tool in ("solidstart", "react-router"):
        files = workers.vite_tool(tool)
        files.pop("cloudflare.config.ts")
        files = {k: v.replace(workers.reply, response) for k, v in files.items()}
        api = "/status"
        if tool == "solidstart":
            build = ["vite", "build"]
            files["vite.config.js"] = """import {solidStart} from '@solidjs/start/config';
import netlify from '@netlify/vite-plugin';export default {plugins:[solidStart(),netlify({build:{enabled:true}})]}"""
        else:
            build = ["react-router", "build"]
            files.pop("worker.ts")
            files.pop("app/entry.server.jsx")
            files["vite.config.ts"] = """import {reactRouter} from '@react-router/dev/vite';
import netlifyReactRouter from '@netlify/vite-plugin-react-router';
export default {plugins:[reactRouter(),netlifyReactRouter()]}"""
    elif tool == "qwik-city":
        api = "/status"
        files = workers.qwik()
        files.pop("src/entry.cloudflare-pages.ts")
        adapter, func = {
            "netlify": ("netlify-edge", "netlifyEdgeAdapter"),
            "vercel": ("vercel-edge", "vercelEdgeAdapter"),
            "bun": ("bun-server", "bunServerAdapter"),
        }[platform]
        files["vite.config.ts"] = (
            files["vite.config.ts"]
            .replace("cloudflare-pages", adapter)
            .replace("cloudflarePagesAdapter", func)
        )
        if platform != "bun":
            dest = (
                ".vercel/output/functions/_qwik-city.func"
                if platform == "vercel"
                else ".netlify/edge-functions/entry.netlify-edge"
            )
            files["vite.config.ts"] = files["vite.config.ts"].replace(
                "ssr:true,rollupOptions:", "ssr:true,outDir:'" + dest + "',rollupOptions:"
            )
        files["src/routes/status/index.ts"] = files["src/routes/status/index.ts"].replace(
            workers.reply, response
        )
        files["src/entry." + adapter + ".ts"] = (
            """import {createQwikCity} from '@builder.io/qwik-city/middleware/"""
            + ("bun" if platform == "bun" else adapter)
            + """';
import qwikCityPlan from '@qwik-city-plan';import render from './entry.ssr';
const handler=createQwikCity({render,qwikCityPlan});"""
            + (
                """
Bun.serve({hostname:'127.0.0.1',port:Number(process.env.PORT),async fetch(request){
return await handler.router(request)??await handler.staticFile(request)??handler.notFound(request);
}});"""
                if platform == "bun"
                else "export default handler;"
            )
        )
        build = ["vite", "build"]
    else:
        raise ValueError(tool)
    files[("static" if tool == "sveltekit" else "public") + "/fruit.txt"] = "pear-" + tag
    return files, build, api


def bundle(root, tool, platform, i):
    env = environment(root)
    env.update(NETLIFY_TELEMETRY_DISABLED="1", BUN_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1")
    tag = tool + "-" + platform + "-" + str(i)
    files, cmd, route = project(tool, platform, tag)
    write(root, files)
    cli = root / "node_modules/.bin" / cmd[0]
    if tool == "sveltekit" and platform == "bun":
        run([root / "node_modules/.bin/bun", "run", "--bun", "vite", "build"], root, env)
    else:
        run([cli, *cmd[1:]], root, env)
    if tool == "qwik-city":
        run([cli, "build", "--ssr"], root, env)
    return tag, route


NETLIFY = {
    "krate": "netlify/functions/krate.mjs",
    "astro": ".netlify/v1/functions/ssr/ssr.mjs",
    "sveltekit": ".netlify/v1/functions/sveltekit-render.mjs",
    "solidstart": ".netlify/v1/functions/netlify-vite-plugin.mjs",
    "react-router": ".netlify/v1/functions/react-router-server.mjs",
    "nuxt": ".netlify/functions-internal/server/server.mjs",
    "qwik-city": ".netlify/edge-functions/entry.netlify-edge/entry.netlify-edge.js",
}


def locate(root, key, target):
    protocol = "fetch"
    if target == "vercel":
        bundle = root / ".vercel/output"
        config = json.loads((bundle / "config.json").read_text())
        if config["version"] != 3:
            raise ValueError("Wrong Vercel output version")
        (vc,) = (bundle / "functions").rglob(".vc-config.json")
        info = json.loads(vc.read_text())
        if key == "sveltekit" and info.get("regions") != ["iad1"]:
            raise ValueError("Missing region")
        entry = vc.parent / info.get("handler", info.get("entrypoint"))
        if key in ("krate", "nuxt"):
            protocol = "node"
        folder = ".vercel/output/static"
    elif target == "netlify":
        entry = root / NETLIFY[key]
        folder = {"solidstart": "dist/client", "react-router": "build/client", "sveltekit": "build"}.get(
            key, "dist"
        )
    elif target == "bun":
        protocol = "bun"
        entry = root / ("build/index.js" if key == "sveltekit" else "server/entry.bun-server.js")
        folder = "build/client" if key == "sveltekit" else "dist"
    else:
        raise ValueError(target)
    asset = root / folder / "fruit.txt"
    if not entry.is_file() or not entry.resolve().is_relative_to(root):
        raise ValueError("No generated entry " + str(entry))
    return entry, protocol, asset


def bun_trial(root, entry, path, tag, env):
    port = free_port()
    env.update(HOST="127.0.0.1", PORT=str(port), ORIGIN=f"http://127.0.0.1:{port}", BUN_DISABLE_TELEMETRY="1")
    with (root / "bun.log").open("wb") as log:
        proc = subprocess.Popen(
            [root / "node_modules/.bin/bun", entry],
            env=env,
            cwd=root,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        try:
            stop = time.monotonic() + 30
            while proc.poll() is None and time.monotonic() < stop:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError((root / "bun.log").read_text(errors="replace")[-1200:])
            total = 0
            for i in ("6", "19"):
                status, mime, body = get(port, path + "?id=" + i)
                if status == 200 and body == ("order-" + i + "-" + tag).encode():
                    total += 1
                else:
                    print("unexpected answer", status, body[:140])
            return total
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(4)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(5)


def invoke(root, key, target, tag, path):
    entry, protocol, asset = locate(root, key, target)
    env = environment(root)
    static = asset.is_file() and asset.read_text() == "pear-" + tag
    if not static:
        print("Unexpected asset", asset)
    if protocol == "bun":
        total = bun_trial(root, entry, path, tag, env)
    else:
        runner = ["node"]
        script = Path(__file__).with_name("function.mjs")
        if key == "qwik-city" and target == "netlify":
            runner = [
                root / "node_modules/.bin/deno",
                "run",
                "--cached-only",
                "--allow-env",
                "--allow-read=.",
                "--node-modules-dir=manual",
            ]
            (root / "invoke.mjs").write_bytes(script.read_bytes())
            script = root / "invoke.mjs"
        out = run([*runner, script, entry, protocol, path, tag], root, env, 30)
        scores = [line for line in out.splitlines() if line.startswith("HANDLER ")]
        if len(scores) != 1:
            raise ValueError("Missing handler result")
        total = int(scores[0].split()[1].split("/")[0])
        if total != 2:
            print(out[-350:])
    return ["entry and asset" if static else "entry only", f"{total}/2 responses"]


PAIRS = {
    "krate": ["vercel", "netlify"],
    "astro": ["vercel", "netlify"],
    "nuxt": ["vercel", "netlify"],
    "sveltekit": ["vercel", "netlify", "bun"],
    "solidstart": ["netlify"],
    "react-router": ["netlify"],
    "qwik-city": ["vercel", "netlify", "bun"],
}
NAMES = {"netlify": "Netlify deployment", "vercel": "Vercel deployment", "bun": "Bun request adapter"}


def main(tools):
    rows = []
    for key in tools:
        root = prepare(key)
        versions = deps(key)
        version = next(iter(versions.values()))
        for target in PAIRS[key]:
            title = NAMES[target]
            qualifier = "Bun 1.5.0" if target == "bun" else "Node 24.24.0"
            if key == "qwik-city" and target == "netlify":
                qualifier = "Deno 2.9.10"
            scope = " Local execution only. Provisioning, provider bindings, regions in production and public hosting are outside the test."
            output = []
            for i in (1, 2):
                tag, url = bundle(root, key, target, i)
                output.append(invoke(root, key, target, tag, url))
            for index, (track, scenario, expected) in enumerate(
                [
                    (
                        "tooling",
                        "Build the "
                        + target.title()
                        + " target from source twice. Find the generated function or server entry and compare the exact bytes of an edited asset."
                        + (
                            " Also verify the requested iad1 value in the function metadata."
                            if key == "sveltekit" and target == "vercel"
                            else ""
                        ),
                        "entry and asset",
                    ),
                    (
                        "server",
                        "Run the "
                        + target.title()
                        + " handler or server with "
                        + qualifier
                        + ". Check two responses that include the request parameter and a value changed between builds.",
                        "2/2 responses",
                    ),
                ]
            ):
                values = [test[index] for test in output]
                print(key, target, track, values, flush=True)
                rows.append(
                    dict(
                        id=key,
                        version=version,
                        track=track,
                        name=title,
                        scenario=scenario + scope,
                        expected=expected,
                        actual=values,
                    )
                )
    if len(sys.argv) == 1 and len(rows) != 28:
        raise ValueError("Incomplete target list")
    save(rows)


if __name__ == "__main__":
    main(sys.argv[1:] or list(PAIRS))
