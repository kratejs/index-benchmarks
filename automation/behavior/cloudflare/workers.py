"""Exercise Vite Workers builds and the Qwik Pages output with local requests."""

from pathlib import Path
import json
import sys
from local import environment, get, observation, preview, run, save, write

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web"))
from install import deps, install, pins

extra = {
    "react-router": " @react-router/dev@8.5.5 vite@8.4.6",
    "solidstart": "",
    "tanstack-start": "",
    "qwik-city": " wrangler@4.177.0",
}
plugin = "import {cloudflare} from '@cloudflare/vite-plugin';"
runtime = "cloudflare({viteEnvironment:{name:'ssr'}})"
reply = 'new Response("edge="+new URL(request.url).searchParams.get("q")+"-"+typeof WebSocketPair)'


def vite_tool(tool):
    files = {}
    if tool == "solidstart":
        entry = "./src/entry-server.jsx"
        files.update(
            {
                "vite.config.js": plugin
                + """import {solidStart} from '@solidjs/start/config';
export default ({isPreview})=>({plugins:[!isPreview&&solidStart(),"""
                + runtime
                + """]})""",
                "src/app.jsx": """import {Router} from '@solidjs/router';import {FileRoutes} from '@solidjs/start/router';
export default function App(){return <Router><FileRoutes/></Router>}""",
                "src/entry-client.jsx": """import {mount,StartClient} from '@solidjs/start/client';
mount(()=> <StartClient/>,document.getElementById('app'));""",
                "src/entry-server.jsx": """import {createHandler,StartServer} from '@solidjs/start/server';
export default createHandler(()=> <StartServer document={p=><html><head>{p.assets}</head><body><div id="app">{p.children}</div>{p.scripts}</body></html>}/>);""",
                "src/routes/index.jsx": "export default function Page(){return <main>Orchard</main>}",
                "src/routes/status.js": "export function GET({request}){return " + reply + "}",
            }
        )
    elif tool == "tanstack-start":
        entry = "@tanstack/react-start/server-entry"
        files.update(
            {
                "vite.config.js": plugin
                + """import {tanstackStart} from '@tanstack/react-start/plugin/vite';
import react from '@vitejs/plugin-react';export default {plugins:["""
                + runtime
                + """,tanstackStart(),react()]}""",
                "src/router.tsx": """import {createRouter} from '@tanstack/react-router';import {routeTree} from './routeTree.gen';
export const getRouter=()=>createRouter({routeTree});""",
                "src/routes/__root.tsx": """import {createRootRoute,Outlet,HeadContent,Scripts} from '@tanstack/react-router';
export const Route=createRootRoute({component:()=> <html><head><HeadContent/></head><body><Outlet/><Scripts/></body></html>});""",
                "src/routes/index.tsx": """import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/')({component:()=> <main>Orchard</main>});""",
                "src/routes/status.ts": """import {createFileRoute} from '@tanstack/react-router';
export const Route=createFileRoute('/status')({server:{handlers:{GET:({request})=>"""
                + reply
                + "}}});",
            }
        )
    elif tool == "react-router":
        entry = "./worker.ts"
        files.update(
            {
                "vite.config.ts": plugin
                + "import {reactRouter} from '@react-router/dev/vite';export default {plugins:["
                + runtime
                + ",reactRouter()]}",
                "react-router.config.ts": "export default {ssr:true}",
                "app/routes.ts": "import {index, route} from '@react-router/dev/routes';export default [index('home.jsx'),route('status','data.js')];",
                "app/root.jsx": """import {Outlet,Scripts} from 'react-router';
export default function App(){return <html><head/><body><Outlet/><Scripts/></body></html>}""",
                "app/home.jsx": "export default function Home(){return <main>Orchard</main>}",
                "app/data.js": "export function loader({request}){return " + reply + "}",
                "app/entry.server.jsx": """import {ServerRouter} from 'react-router';import {renderToReadableStream} from 'react-dom/server';
export default async function render(req,status,headers,context){
 const stream=await renderToReadableStream(<ServerRouter context={context} url={req.url}/>);
 headers.set('content-type','text/html');return new Response(stream,{status,headers});
}""",
                "worker.ts": """import {createRequestHandler} from 'react-router';
const handler=createRequestHandler(()=>import('virtual:react-router/server-build'), 'production');
export default {fetch(request){return handler(request)}};""",
            }
        )
    else:
        raise ValueError(tool)
    files["cloudflare.config.ts"] = "export default " + json.dumps(
        dict(
            worker=dict(
                name="sample-check",
                compatibilityDate="2026-11-01",
                compatibilityFlags=["nodejs_compat"],
                entrypoint=entry,
            )
        )
    )
    return files


def qwik():
    return {
        "vite.config.ts": """import {qwikVite} from '@builder.io/qwik/optimizer';
import {qwikCity} from '@builder.io/qwik-city/vite';
import {cloudflarePagesAdapter} from '@builder.io/qwik-city/adapters/cloudflare-pages/vite';
export default ({isSsrBuild})=>({
 plugins:[qwikCity(),qwikVite(),isSsrBuild&&cloudflarePagesAdapter({ssg:{include:[]}})],
 build:isSsrBuild?{ssr:true,rollupOptions:{input:['src/entry.cloudflare-pages.ts','src/entry.ssr.tsx','@qwik-city-plan']}}:{}
});""",
        "tsconfig.json": '{"compilerOptions":{"jsx":"react-jsx","jsxImportSource":"@builder.io/qwik","module":"ESNext","target":"ES2022"}}',
        "src/root.tsx": """import {component$} from '@builder.io/qwik'; import {QwikCityProvider,RouterOutlet} from '@builder.io/qwik-city';
export default component$(()=><QwikCityProvider><head/><body><RouterOutlet/></body></QwikCityProvider>);""",
        "src/routes/index.tsx": "import {component$} from '@builder.io/qwik';export default component$(()=><main>Orchard</main>);",
        "src/routes/status/index.ts": "export function onGet({request,send}){send(" + reply + ")}",
        "src/entry.ssr.tsx": """import {renderToStream} from '@builder.io/qwik/server';
import Root from './root';export default opts=>renderToStream(<Root/>,opts);""",
        "src/entry.cloudflare-pages.ts": """import {createQwikCity} from '@builder.io/qwik-city/middleware/cloudflare-pages';
import qwikCityPlan from '@qwik-city-plan';import render from './entry.ssr';export const fetch=createQwikCity({render,qwikCityPlan});""",
    }


def trial(tool, root, i):
    asset = f"static-{tool}-{i}"
    pages = tool == "qwik-city"
    files = qwik() if pages else vite_tool(tool)
    files["public/sample.txt"] = asset
    write(root, files)
    env = environment(root)
    bins = root / "node_modules/.bin"
    run([bins / ("react-router" if tool == "react-router" else "vite"), "build"], root, env)
    if pages:
        run([bins / "vite", "build", "--ssr"], root, env)
        cli, args = (
            bins / "wrangler",
            [
                "pages",
                "dev",
                "dist",
                "--compatibility-date",
                "2026-11-01",
                "--compatibility-flags",
                "nodejs_compat",
            ],
        )
    else:
        cli, args = bins / "vite", ["preview"]
        config = json.loads((root / ".cloudflare/output/v1/config.json").read_text())
        if config["buildContext"]["mode"] != "production":
            raise ValueError("Missing Cloudflare production output")
    with preview(cli, root, args, env) as port:
        total = 0
        for value in (str(i) + "a", str(i) + "b"):
            code, _, data = get(port, "/status?q=" + value)
            if code == 200 and data == ("edge=" + value + "-function").encode():
                total += 1
            else:
                print("unexpected route", code, data[:150])
        code, _, data = get(port, "/sample.txt")
        if data != asset.encode():
            print("unexpected page", code, data[:100])
        return f"responses {total}/2, asset {int(code == 200 and data == asset.encode())}/1"


def main(tools):
    rows = []
    for tool in tools:
        root = Path.cwd() / tool
        pins[tool] += extra[tool] + (" @cloudflare/vite-plugin@2.2.3" if tool != "qwik-city" else "")
        if not (root / "node_modules").exists():
            install(root, tool)
        versions = deps(tool)
        for name, version in versions.items():
            if json.loads((root / "node_modules" / name / "package.json").read_text())["version"] != version:
                raise ValueError("Version mismatch " + name)
        version = next(iter(versions.values()))
        adapter = (
            "Qwik Pages adapter with Wrangler 4.177.0"
            if tool == "qwik-city"
            else "Cloudflare Vite plugin 2.2.3"
        )
        rows.append(
            observation(
                tool,
                version,
                "Build with the "
                + adapter
                + ". Verify request-dependent route responses with the WebSocketPair constructor available. Compare a changed static asset byte for byte.",
                "responses 2/2, asset 1/1",
                [trial(tool, root, i) for i in (1, 2)],
            )
        )
    save(rows)


if __name__ == "__main__":
    main(sys.argv[1:] or extra)
