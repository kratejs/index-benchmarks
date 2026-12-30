"""Generate real framework projects in new, disposable directories.

Only pure application transitions are shared. Framework components own state, event
dispatch, list reconciliation and hydration. Locked projects can be inspected before build.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from tools.protocol import digest, read, require, sha
from tools.study import file_hash

from .spec import PACKAGES, PINS, SSR, SUITE, WORKLOADS, configuration

APP = SUITE / "app"
STYLE = '<link rel="stylesheet" href="/work.css"/>'
META = '<meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>'
EDITOR = '<label>Note text<input id="editor" maxlength="80" autocomplete="off"/></label>'
LABELS = dict(
    filter="Filter",
    next="Next",
    previous="Previous",
    all="All",
    bookmark="Save guide",
    add="Add pack",
    increase="Increase",
    cart="Cart",
    checkout="Checkout",
    reset="Reset",
    tick="Update",
    alerts="Alerts",
    sort="Sort",
    update="Increment",
    reverse="Reverse",
    page="Next page",
    like="Like",
    more="Load more",
    new="New note",
    edit="Apply edit",
    save="Save",
    undo="Undo",
)


def text(name):
    return (APP / name).read_text(encoding="utf-8")


def put(files, name, content):
    files[name] = (content.strip() + "\n").encode("utf-8")


def controls(dialect, task):
    def button(name):
        call = f"act('{name}')"
        click = dict(
            react="onClick={()=>" + call + "}", svelte="onclick={()=>" + call + "}", vue=f'@click="{call}"'
        )[dialect]
        return f'<button id="{name}" {click}>{LABELS[name]}</button>'

    return "\n".join(button(name) for name in dict.fromkeys(WORKLOADS[task]["actions"]))


def listing(dialect, task, optimized):
    css = "className" if dialect == "react" else "class"
    outer, inner = "section", "article"
    fields = "<span>{r.title}</span><span>{r.value}</span>"
    if task in ("content", "commerce"):
        fields = "<a href={r.url}>{r.title}</a><span>{r.value}</span>"
    if task == "dashboard":
        fields += '<meter aria-label="Power" min="0" max="100" value={r.value}></meter>'
    if task == "data":
        outer, inner = "tbody", "tr"
        fields = "<td>{r.id}</td><td>{r.title}</td><td>{r.value}</td>"
    declaration = ""
    if dialect == "vue":
        fields = fields.replace("href={r.url}", ':href="r.url"').replace(
            "value={r.value}", ':value="r.value"'
        )
        fields = fields.replace("{r.", "{{r.").replace("}", "}}")
        memoize = ' v-memo="[r.id,r.title,r.value,r.url]"' if optimized else ""
        children = f'<{inner} v-for="r in state.rows" :key="r.id"{memoize}>{fields}</{inner}>'
    elif dialect == "svelte":
        children = "{#each state.rows as r (r.id)}" + f"<{inner}>{fields}</{inner}>" + "{/each}"
    elif optimized:
        declaration = (
            "\nimport {memo} from 'react'\nconst Row=memo(function Row(r){return "
            + f"<{inner}>{fields}</{inner}>"
            + "})"
        )
        link_prop = " url={r.url}" if task in ("commerce", "content") else ""
        children = (
            "{state.rows.map(r=><Row key={r.id} id={r.id} title={r.title} value={r.value}"
            + link_prop
            + "/>)}"
        )
    else:
        children = "{state.rows.map(r=><" + inner + " key={r.id}>" + fields + f"</{inner}>" + ")}"
    name = "widgets" if task == "dashboard" else "list"
    result = f'<{outer} id="rows" {css}="{name}">{children}</{outer}>'
    if task == "data":
        result = "<table><thead><tr><th>ID</th><th>Part</th><th>Units</th></tr></thead>" + result + "</table>"
    return declaration, result


def logic(config):
    """Optimizations pre-index input data only. Never cache a measured response or trace."""
    task = config["workload"]
    source = text(task + ".js")
    if config["track"] == "optimized":
        # Reuse immutable subsets, bounds and sorted indices instead of repeated scans.
        before, after, precompute = {
            "content": (
                "articles.filter(a=>(a.id-1)%4===0)",
                "topicArticles",
                "const topicArticles=articles.filter(a=>(a.id-1)%4===0)",
            ),
            "commerce": (
                "products.filter(p=>p.id%2===1)",
                "trailProducts",
                "const trailProducts=products.filter(p=>p.id%2===1)",
            ),
            "dashboard": (
                "Array.from({length:size},(_,i)=>({\n    id:i+1,title:'Station '+(i+1),value:(17*i",
                "stations.map(x=>({\n    id:x.id,title:x.title,value:(x.base",
                "const stations=Array.from({length:size},(_,i)=>({id:i+1,title:'Station '+(i+1),base:17*i}))",
            ),
            "data": (
                "if(s.sort)list.sort((a,b)=>a.value-b.value||a.id-b.id)",
                "if(s.sort)bucketSort(list)",
                text("buckets.js"),
            ),
            "dynamic": (
                "Array.from({length:s.count},(_,i)=>({\n    id:i+1,title:'Message '+(i+1),value:i===0?s.likes+' likes':'Channel '+(1+i%3)\n  }))",
                "messages(s.count,s.likes)",
                text("messages.js"),
            ),
            "workspace": (
                "s.notes.map((v,i)=>({id:i+1,title:'Note '+(i+1),value:v||'Untitled'}))",
                "noteList(s.notes)",
                text("notes.js"),
            ),
        }[task]
        require(source.count(before) == 1, "optimization target changed")
        source = source.replace(before, after) + "\n" + precompute
    return f"const task='{task}',size={config['size']}\n" + source + "\n" + text("shared.js")


def component(tool, config):
    task = config["workload"]
    dialect = {"sveltekit": "svelte", "nuxt": "vue"}.get(tool, "react")
    pre, template = {
        "svelte": ("<script>\nimport {onMount} from 'svelte'", "svelte.svelte"),
        "vue": ("<script setup>", "nuxt.vue"),
        "react": ("'use client';\nimport {useState,useEffect} from 'react'", "react.jsx"),
    }[dialect]
    user = ""
    if task == "dynamic":
        if dialect == "vue":
            pre += "\nconst user=Number(useRoute().query.user)||0"
            user = '<span id="user">{{user}}</span>'
        else:
            if dialect == "svelte":
                pre += "\nlet {data}=$props()\nconst user=$derived(data.user)"
            user = '<span id="user">{user}</span>'
    view = text(template).replace("__TITLE__", WORKLOADS[task]["title"]).replace("__USER__", user)
    if task == "commerce":
        view = view.replace(
            "__BUTTONS__</div>",
            '__BUTTONS__</div>\n    <label>Product number<input id="sku" inputmode="numeric" maxlength="6" autocomplete="off" placeholder="Product number"/></label>',
        )
        if dialect == "react":
            view = (
                view.replace("inputmode=", "inputMode=")
                .replace("maxlength=", "maxLength=")
                .replace("autocomplete=", "autoComplete=")
            )
    # Krate compiles keyed rows directly. Its React-compatible memo wrapper
    # can retain a stale price when a product becomes a cart line (0.6.0).
    # Keep the optimized data model and the compiler's native keyed update.
    declaration, rows = listing(dialect, task, config["track"] == "optimized" and tool != "krate")
    pre += declaration
    view = view.replace("__BUTTONS__", controls(dialect, task)).replace("__LIST__", rows)
    return (
        pre + "\n" + logic(config) + "\n" + view.replace("__EDITOR__", EDITOR if task == "workspace" else "")
    )


def articles(files, public, config):
    """Pinned static resource corpus. Charge all pages to deployment size on every stack."""
    task = config["workload"]
    if task not in ("content", "commerce"):
        return
    directory = "guide" if task == "content" else "product"
    for i in range(config["size"]):
        title = f"Guide {i + 1}" if task == "content" else f"Field pack {i + 1}"
        body = (
            f"Chapter {i + 1} covers installation, configuration and examples for topic {i % 4 + 1}."
            if task == "content"
            else f"Price £{21 + i % 97}. Delivery is included."
        )
        put(
            files,
            f"{public}/{directory}/{i + 1}/index.html",
            f'<!doctype html><html lang="en"><head>{META}{STYLE}<title>{title}</title></head>'
            f'<body><main><h1>{title}</h1><p>{body}</p><a href="/">Return home</a></main></body></html>',
        )


def sources(tool, config, pins=PINS):
    """Exact files shared by project generation and independent offline validation."""
    require(
        config == configuration(*(config[k] for k in ("workload", "scale", "track", "network"))),
        "invalid suite configuration",
    )
    dynamic = config["workload"] == "dynamic"
    require(tool in (SSR if dynamic else PACKAGES), "unsupported production adapter")
    files = {}
    for name in ("package.json", "package-lock.json"):
        files[name] = (pins / tool / name).read_bytes()
    public = "static" if tool == "sveltekit" else "public"
    put(files, public + "/work.css", text("style.css"))
    articles(files, public, config)
    app = component(tool, config)
    if tool == "krate":
        put(
            files,
            "krate.config.ts",
            'export default {outDir:"dist",spa:false,viewTransitions:false,compress:{gzip:false,brotli:false}}',
        )
        put(
            files,
            "src/pages/_layout.tsx",
            "export default function Layout({children}: {children:any}) {return <><Head>"
            + STYLE
            + "</Head>{children}</>}",
        )
        if dynamic:
            put(files, "src/App.tsx", app)
            put(
                files,
                "src/pages/index.tsx",
                """import App from '../App'
export const dynamic='force-dynamic'
export default async function Page({searchParams}){
  return <App user={Number((await searchParams).user)||0}/>
}""",
            )
        else:
            put(files, "src/pages/index.tsx", app)
    elif tool == "next-js":
        output = 'output:"standalone"' if dynamic else 'output:"export"'
        put(
            files, "next.config.mjs", "export default {" + output + ",trailingSlash:true,devIndicators:false}"
        )
        put(
            files,
            "app/layout.jsx",
            'export default function Layout({children}){return <html lang="en"><head>'
            + STYLE
            + "</head><body>{children}</body></html>}",
        )
        if dynamic:
            put(files, "app/App.jsx", app)
            put(
                files,
                "app/page.jsx",
                """import App from './App'
export const dynamic='force-dynamic'
export default async function Page({searchParams}){
  return <App user={Number((await searchParams).user)||0}/>
}""",
            )
        else:
            put(files, "app/page.jsx", app)
    elif tool == "astro":
        put(
            files,
            "astro.config.mjs",
            """import {defineConfig} from 'astro/config'
import react from '@astrojs/react'
export default defineConfig({output:'static',integrations:[react()]})""",
        )
        if dynamic:
            put(
                files,
                "astro.config.mjs",
                """import {defineConfig} from 'astro/config'
import react from '@astrojs/react'
import node from '@astrojs/node'
export default defineConfig({output:'server',adapter:node({mode:'standalone'}),integrations:[react()]})
""",
            )
        put(files, "src/App.jsx", app)
        prop = " user={Number(Astro.url.searchParams.get('user'))||0}" if dynamic else ""
        put(
            files,
            "src/pages/index.astro",
            "---\nimport App from '../App.jsx'\n---\n"
            f'<!doctype html><html lang="en"><head>{META}{STYLE}</head><body><App client:load{prop}/></body></html>',
        )
    elif tool == "react-router":
        put(
            files,
            "react-router.config.ts",
            "export default {ssr:true}" if dynamic else "export default {ssr:false,prerender:['/']}",
        )
        put(
            files,
            "vite.config.js",
            "import {reactRouter} from '@react-router/dev/vite'; export default {plugins:[reactRouter()]}",
        )
        put(
            files,
            "app/routes.ts",
            "import {index} from '@react-router/dev/routes'; export default [index('App.jsx')]",
        )
        put(
            files,
            "app/root.jsx",
            "import {Outlet,Scripts} from 'react-router'\n"
            'export default function Root(){return <html lang="en"><head>'
            + META
            + STYLE
            + "</head><body><Outlet/><Scripts/></body></html>}",
        )
        if dynamic:
            put(files, "app/Feed.jsx", app)
            app = """import Feed from './Feed'
import {useLoaderData} from 'react-router'
export function loader({request}){return Number(new URL(request.url).searchParams.get("user"))||0}
export default function Page(){return <Feed user={useLoaderData()}/>}"""
        put(files, "app/App.jsx", app)
    elif tool == "nuxt":
        put(
            files,
            "nuxt.config.ts",
            """export default defineNuxtConfig({
  compatibilityDate:'2026-12-01',telemetry:false,devtools:{enabled:false},
  app:{head:{link:[{rel:'stylesheet',href:'/work.css'}]}},
  nitro:{prerender:{crawlLinks:false,routes:ROUTES}}
})""".replace("ROUTES", "[]" if dynamic else "['/']"),
        )
        put(files, "app/app.vue", "<template><NuxtPage/></template>")
        put(files, "app/pages/index.vue", app)
    elif tool == "sveltekit":
        put(
            files,
            "vite.config.js",
            """import {sveltekit} from '@sveltejs/kit/vite'
import adapter from '@sveltejs/adapter-static'
export default {plugins:[sveltekit({adapter:adapter(),prerender:{crawl:false,entries:['/']}})]}""",
        )
        if dynamic:
            put(
                files,
                "vite.config.js",
                """import {sveltekit} from '@sveltejs/kit/vite'
import adapter from '@sveltejs/adapter-node'
export default {plugins:[sveltekit({adapter:adapter({precompress:false})})]}
""",
            )
            put(
                files,
                "src/routes/+page.server.js",
                "export function load({url}){return {user:Number(url.searchParams.get('user'))||0}}",
            )
        else:
            put(
                files,
                "src/routes/+layout.js",
                "export const prerender=true;export const trailingSlash='always'",
            )
        put(
            files,
            "src/app.html",
            '<!doctype html><html lang="en"><head>'
            + META
            + STYLE
            + '%sveltekit.head%</head><body><div style="display:contents">%sveltekit.body%</div></body></html>',
        )
        put(files, "src/routes/+page.svelte", app)
    else:
        put(
            files,
            "index.html",
            '<!doctype html><html lang="en"><head>' + META + STYLE + "</head>"
            '<body><div id="root" data-user="0"><!--app--></div><script type="module" src="/src/client.jsx"></script></body></html>',
        )
        put(files, "src/App.jsx", app)
        put(
            files,
            "src/client.jsx",
            """import {hydrateRoot} from 'react-dom/client'
import App from './App.jsx'
const root=document.getElementById('root')
hydrateRoot(root,<App user={Number(root.dataset.user)}/>)""",
        )
        put(
            files,
            "vite.config.js",
            "export default {esbuild:{jsx:'automatic'},oxc:{jsx:{runtime:'automatic'}}}",
        )
        if dynamic:
            put(files, "src/server.jsx", text("stream.jsx"))
            put(files, "serve.mjs", text("serve.mjs"))
        else:
            put(
                files,
                "src/server.jsx",
                """import {renderToString} from 'react-dom/server'
import App from './App.jsx'
export const home=()=>renderToString(<App/>)""",
            )
            put(files, "generate.mjs", text("generate.mjs"))
    put(files, "configuration.json", json.dumps(dict(tool=tool, **config), indent=2))
    return files


def source_digest(tool, config, pins=PINS):
    return digest(
        {name: hashlib.sha256(raw).hexdigest() for name, raw in sources(tool, config, pins).items()}
    )


def project(root, tool, config, pins=PINS):
    files = sources(tool, config, pins)
    root.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as file:
            file.write(data)
    return root


def environment(root):
    # Exclude credentials, custom npm hooks and ambient compiler flags.
    env = {
        k: os.environ[k]
        for k in (
            "HOME",
            "PATH",
            "TMPDIR",
            "TEMP",
            "TMP",
            "SYSTEMROOT",
            "USERPROFILE",
            "COMSPEC",
            "PATHEXT",
            "LOCALAPPDATA",
            "LANG",
            "npm_config_cache",
        )
        if k in os.environ
    }
    env.update(
        PATH=str(root.resolve() / "node_modules/.bin") + os.pathsep + env["PATH"],
        CI="1",
        ASTRO_TELEMETRY_DISABLED="1",
        NUXT_TELEMETRY_DISABLED="1",
        NEXT_TELEMETRY_DISABLED="1",
        TZ="UTC",
        DO_NOT_TRACK="1",
        npm_config_ignore_scripts="true",
        npm_config_audit="false",
        npm_config_fund="false",
    )
    return env


def check_dependencies(root):
    """Reject stale or substituted installs, including optional platform packages."""
    packages = read(root / "package-lock.json")["packages"]
    direct = read(root / "package.json")["dependencies"]
    require(packages[""]["dependencies"] == direct, "lockfile and manifest disagree")
    actual = read(root / "node_modules/.package-lock.json")["packages"]
    require(set(actual) <= set(packages), "unlocked dependency")
    for path, entry in packages.items():
        if not path:
            continue
        require(
            path.startswith("node_modules/")
            and ".." not in Path(path).parts
            and (
                entry.get("inBundle") is True
                or (
                    entry.get("resolved", "").startswith("https://registry.npmjs.org/")
                    and entry.get("integrity", "").startswith("sha512-")
                )
            ),
            "missing registry pin",
        )
        if path not in actual:
            require(entry.get("optional") is True, "missing installed package " + path)
            continue
        require(
            all(actual[path].get(k) == entry.get(k) for k in ("version", "integrity", "resolved"))
            and read(root / path / "package.json")["version"] == entry["version"],
            "dependency drift at " + path,
        )
    for name, version in direct.items():
        require(actual["node_modules/" + name]["version"] == version, f"{name} must be pinned exactly")
    return digest(
        {
            k: {field: v.get(field) for field in ("version", "integrity", "resolved")}
            for k, v in actual.items()
        }
    )


def compile_project(root, *, install=False, dependencies=None):
    """Only execute built-in commands on a freshly generated, user-authorized project."""
    root = root.resolve()
    config = read(root / "configuration.json")
    tool = config["tool"]
    dynamic = config["workload"] == "dynamic"
    require(tool in PACKAGES and not (install and dependencies), "invalid build options")
    env = environment(root)
    require(bool(install) != bool(dependencies), "choose one dependency source")
    for name in ("package.json", "package-lock.json"):
        require(file_hash(root / name) == file_hash(PINS / tool / name), "unrecognized dependency input")
    with (root / "build.log").open("xb") as log:

        def run(command):
            args = command.split()
            if args[0] not in {"node", "npm"}:
                binary = root / "node_modules/.bin" / (args[0] + (".cmd" if os.name == "nt" else ""))
                require(binary.is_file(), f"missing pinned program {args[0]}")
                args[0] = str(binary)
            elif os.name == "nt":
                args[0] = shutil.which(args[0])
            rc = subprocess.run(
                args,
                check=False,
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=1200,
            ).returncode
            require(rc == 0, f"{tool} build failed, see {log.name}")

        if install:
            run("npm ci --ignore-scripts --no-audit --no-fund")
        elif dependencies:
            # Isolate compiler caches and generated type files between builds.
            shutil.copytree(
                dependencies.resolve() / tool / "node_modules", root / "node_modules", symlinks=True
            )
        installed = check_dependencies(root)
        commands = {
            "krate": ["krate deploy --target node" if dynamic else "krate build"],
            "next-js": ["next build"],
            "astro": ["astro build"],
            "react-router": ["react-router build"],
            "sveltekit": ["vite build"],
            "nuxt": ["nuxt build" if dynamic else "nuxt generate"],
            "vite-react": ["vite build", "vite build --ssr src/server.jsx --outDir server"],
        }
        for command in commands[tool]:
            run(command)
        if tool == "vite-react" and not dynamic:
            run("node generate.mjs")
    require(
        installed == check_dependencies(root)
        and all(
            file_hash(root / name) == file_hash(PINS / tool / name)
            for name in ("package.json", "package-lock.json")
        ),
        "compiler changed the dependency set",
    )
    if dynamic and tool == "next-js":
        standalone = root / ".next/standalone"
        shutil.copytree(root / ".next/static", standalone / ".next/static")
        shutil.copytree(root / "public", standalone / "public")
    if dynamic and tool in TRACED:
        build_trace(root, tool, dependencies=dependencies, install=install)
    elif dynamic:
        # Never let a server fall back to the compiler's node_modules.
        original = {"krate": "dist", "next-js": ".next/standalone", "nuxt": ".output"}[tool]
        (root / original).rename(release(root, tool, True))
    return release(root, tool, dynamic)


TRACED = {"react-router", "astro", "sveltekit", "vite-react"}


def build_trace(root, tool, *, dependencies=None, install=False):
    trace = root.parent / "tracer"
    if not trace.exists():
        shutil.copytree(SUITE / "trace", trace)
        if install:
            subprocess.run(
                [
                    "npm.cmd" if os.name == "nt" else "npm",
                    "ci",
                    "--ignore-scripts",
                    "--no-audit",
                    "--no-fund",
                ],
                cwd=trace,
                env=environment(trace),
                timeout=300,
                check=True,
            )
        elif dependencies:
            shutil.copytree(
                dependencies.resolve() / "tracer/node_modules", trace / "node_modules", symlinks=True
            )
    require(
        all(
            file_hash(trace / name) == file_hash(SUITE / "trace" / name)
            for name in ("package.json", "package-lock.json", "trace.mjs")
        ),
        "tracer drift",
    )
    check_dependencies(trace)
    dest = release(root, tool, True)
    dest.mkdir(exist_ok=False)
    with (root / "trace.log").open("xb") as log:
        subprocess.run(
            ["node", str(trace / "trace.mjs"), str(root.resolve()), str(dest.resolve()), tool],
            cwd=root,
            env=environment(root),
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=240,
            check=True,
        )


def check_provenance(info, tool, dynamic):
    require(
        set(info) == {"dependencies", "trace"} and sha(info["dependencies"]), "missing dependency identity"
    )
    trace = info["trace"]
    if not dynamic or tool not in TRACED:
        require(trace is None, "unexpected dependency trace")
        return
    require(
        isinstance(trace, dict)
        and set(trace) == {"entries", "files", "warnings"}
        and type(trace["entries"]) is int
        and type(trace["files"]) is int
        and 0 < trace["entries"] <= trace["files"]
        and type(trace["warnings"]) is dict
        and set(trace["warnings"])
        <= {"debug-optional-colors", "sharp-optional-variants", "native-binary", "router-es-module"}
        and all(type(n) is int and n > 0 for n in trace["warnings"].values()),
        "invalid production dependency trace",
    )


def provenance(root, tool, dynamic):
    info = dict(dependencies=check_dependencies(root), trace=None)
    if dynamic and tool in TRACED:
        with (root / "trace.log").open(encoding="utf-8") as log:
            info["trace"] = json.loads(log.readline())
    check_provenance(info, tool, dynamic)
    return info


def release(root, tool, dynamic):
    paths = {
        "krate": "dist",
        "next-js": "out",
        "nuxt": ".output/public",
        "astro": "dist",
        "sveltekit": "build",
        "react-router": "build/client",
        "vite-react": "dist",
    }
    if dynamic:
        return root.parent / ("standalone-" + root.name)
    return root / paths[tool]
