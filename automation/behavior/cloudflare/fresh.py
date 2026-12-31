"""Test a production Fresh bundle on a local Workers host."""

from local import environment, get, observation, preview, run, save, write
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "comparisons" / "web"))
import adapter


def trial(app, wrangler, i):
    root = app.root
    asset = "fresh-produce-" + str(i)
    write(
        root,
        {
            "static/sample.txt": asset,
            "main.ts": """import {App,staticFiles} from 'fresh';
export const app=new App(); app.use(staticFiles());
app.get('/api/quote',ctx=>new Response('apples='+ctx.url.searchParams.get('amount')+'-'+typeof WebSocketPair));
app.fsRoutes();""",
            "server.js": """import server from './_fresh/server.js';
export default {fetch:server.fetch};""",
        },
    )
    if (root / "_fresh").exists():
        shutil.rmtree(root / "_fresh")
    run(app.build, root, app.env)
    args = [
        "dev",
        "server.js",
        "--local",
        "--assets",
        "_fresh/client",
        "--compatibility-date",
        "2026-11-01",
        "--compatibility-flags",
        "nodejs_compat",
    ]
    with preview(wrangler, root, args, environment(root)) as port:
        total = 0
        for amount in [str(i * 2), str(i * 3)]:
            code, _, data = get(port, "/api/quote?amount=" + amount)
            if code == 200 and data == ("apples=" + amount + "-function").encode():
                total += 1
            else:
                print(code, data[:130])
        code, _, data = get(port, "/sample.txt")
        ok = code == 200 and data == asset.encode()
        return f"responses {total}/2, asset {int(ok)}/1"


def main():
    base = Path.cwd()
    app = adapter.prepare("fresh", base)
    app.env.pop("LD_LIBRARY_PATH", None)
    wrangler = base / "node_modules/.bin/wrangler"
    readings = [trial(app, wrangler, i) for i in [1, 2]]
    save(
        [
            observation(
                "fresh",
                app.version,
                "Build with Vite, export the production server fetch handler in a Worker and use Wrangler 4.177.0. Check two request-dependent responses, WebSocketPair and the bytes of a changed asset.",
                "responses 2/2, asset 1/1",
                readings,
            )
        ]
    )


if __name__ == "__main__":
    main()
