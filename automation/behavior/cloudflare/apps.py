"""Build each platform adapter in production, then exercise Workers or Pages locally."""

import json
from pathlib import Path
import sys
from local import environment, get, observation, preview, run, save, write

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web"))
from install import install, pins, deps

plugins = {
    "krate": "",
    "astro": " @astrojs/cloudflare@15.0.1",
    "sveltekit": " @sveltejs/adapter-cloudflare@10.1.0",
    "nuxt": "",
}
date = ["--compatibility-date", "2026-12-01"]
response = 'new Response("ticket="+new URL(request.url).searchParams.get("ticket")+"-"+typeof WebSocketPair)'
settings = "export default {site:{url:'https://example.org'}}"


def fixture(tool):
    if tool == "krate":
        # Krate 0.6.0 uses this command to write local adapter files.
        return (
            {
                "krate.config.ts": settings,
                "src/pages/index.tsx": "export default function Home(){return <main>Catalogue</main>}",
                "src/api/status.ts": f"export function GET(request){{return {response}}}",
            },
            ["krate", "deploy", "--target", "cloudflare"],
            ["dev", "--local"],
        )
    if tool == "astro":
        return (
            {
                "astro.config.mjs": """import cloudflare from '@astrojs/cloudflare';
export default { output:'server', adapter:cloudflare() }""",
                "src/pages/index.astro": "<main>Catalogue</main>",
                "src/pages/api/status.ts": "export function GET({request}){return " + response + "}",
            },
            ["astro", "build"],
            ["preview"],
        )
    if tool == "sveltekit":
        return (
            {
                "vite.config.js": """import {sveltekit} from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-cloudflare';
export default {plugins:[sveltekit({adapter:adapter()})]}""",
                "src/app.html": "<!doctype html><html><head>%sveltekit.head%</head><body><div>%sveltekit.body%</div></body></html>",
                "src/routes/+page.svelte": "<main>Catalogue</main>",
                "src/routes/api/status/+server.js": "export function GET({request}){return " + response + "}",
            },
            ["vite", "build"],
            ["preview"],
        )
    if tool == "nuxt":
        return (
            {
                "nuxt.config.ts": """export default defineNuxtConfig({telemetry:false,devtools:{enabled:false},
    compatibilityDate:'2026-12-01',nitro:{preset:'cloudflare-pages'}})""",
                "app/app.vue": "<template><main>Catalogue</main></template>",
                "server/api/status.get.ts": """import {defineHandler,getQuery} from 'nuxt/server';
export default defineHandler(event=>'ticket='+getQuery(event).ticket+'-'+typeof WebSocketPair)""",
            },
            ["nuxt", "build"],
            ["pages", "dev", "dist", *date, "--compatibility-flags", "nodejs_compat"],
        )
    raise ValueError(tool)


def trial(tool, root, i):
    token = tool + str(i)
    asset = token + "-build"
    files, build, args = fixture(tool)
    files["static/proof.txt" if tool == "sveltekit" else "public/proof.txt"] = asset
    write(root, files)
    env = environment(root)
    cli = root / "node_modules/.bin"
    run([cli / build[0], *build[1:]], root, env)
    runner = "wrangler"
    if args == ["preview"]:
        runner = build[0]
        cfg = json.loads((root / ".cloudflare/output/v1/config.json").read_text())
        if cfg["buildContext"]["mode"] != "production" or "cloudflare" not in cfg["producer"]["name"]:
            raise ValueError("Missing production Cloudflare output")
    with preview(cli / runner, root, args, env) as port:
        responses = []
        for tag in ("a", "b"):
            value = token + tag
            code, _, data = get(port, "/api/status?ticket=" + value)
            responses.append(code == 200 and data == ("ticket=" + value + "-function").encode())
            if not responses[-1]:
                print("Route", tool, code, data[:70], flush=True)
        code, mime, content = get(port, "/proof.txt")
        ok = code == 200 and content == asset.encode()
        if not ok:
            print("Static", tool, code, mime, content[:70], flush=True)
        return f"route {sum(responses)}/2, asset {int(ok)}/1"


def main(tools):
    output = []
    for k in tools:
        root = Path.cwd() / k
        pins[k] += plugins[k] + " wrangler@4.177.0"
        if not (root / "node_modules").exists():
            install(root, k)
        versions = deps(k)
        for name, version in versions.items():
            if json.loads((root / "node_modules" / name / "package.json").read_text())["version"] != version:
                raise ValueError("Version mismatch " + name)
        scenario = (
            "Generate a Cloudflare "
            + ("Pages" if k == "nuxt" else "Worker")
            + " build. Verify two server responses with the requested value and Workers WebSocketPair constructor. Check the exact bytes of an edited asset."
        )
        output.append(
            observation(
                k,
                next(iter(versions.values()))
                + (" · " + plugins[k].strip() if k in ("sveltekit", "astro") else " · Wrangler 4.177.0"),
                scenario,
                "route 2/2, asset 1/1",
                [trial(k, root, i) for i in (1, 2)],
            )
        )
    save(output)


if __name__ == "__main__":
    main(sys.argv[1:] or plugins)
