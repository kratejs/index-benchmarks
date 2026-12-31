"""Run three documented static generators against a local Cloudflare Pages preview."""

from pathlib import Path
import json
import os
import tempfile
from local import environment, get, observation, preview, run, save, write

root = Path.cwd()
bin_dir = root / "node_modules/.bin"
tools = Path(os.environ["TOOLS"]).resolve()
versions = {"hugo": "0.173.2", "eleventy": "3.2.0", "zola": "0.23.6"}
wrangler = bin_dir / "wrangler"
env = environment(root)
assert run([wrangler, "--version"], root, env).strip() == "4.177.0"
assert (
    json.loads((root / "node_modules/@11ty/eleventy/package.json").read_text())["version"]
    == versions["eleventy"]
)


def trial(k, i):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        base = Path(tmp)
        label = f"Page {k} {i}"
        asset = f"{k}-{i}-sample"
        markdown = '+++\ntitle="Article"\n+++\n' + label
        files = {"content/note.md": markdown, "static/proof.txt": asset}
        if k == "hugo":
            files.update(
                {
                    "hugo.toml": 'baseURL="https://example.org/"\n',
                    "layouts/page.html": "<html><body>{{ .Content }}</body></html>",
                }
            )
            command = [tools / "hugo"]
        elif k == "zola":
            files.update(
                {
                    "zola.toml": 'base_url="https://example.org"\n',
                    "templates/page.html": "<html><body>{{ page.content | safe }}</body></html>",
                }
            )
            command = [tools / "zola", "build"]
        else:
            files = {
                "note.md": label,
                "proof.txt": asset,
                "eleventy.config.cjs": "module.exports=cfg=>{cfg.addPassthroughCopy('proof.txt')}",
            }
            command = [bin_dir / "eleventy"]
        if k != "eleventy" and versions[k] not in run(
            [command[0], "version" if k == "hugo" else "--version"], base, env
        ):
            raise RuntimeError("Generator version mismatch")
        write(base, files)
        run(command, base, env)
        directory = "_site" if k == "eleventy" else "public"
        reference = (base / directory / "note/index.html").read_bytes()
        if label.encode() not in reference:
            raise ValueError("Missing generated text")
        with preview(
            wrangler, base, ["pages", "dev", directory, "--compatibility-date", "2026-01-01"], env
        ) as port:
            code, mime, content = get(port, "/note/")
            code2, mime2, text = get(port, "/proof.txt")
            return (
                f"page {code} {mime} {content == reference}, asset {code2} {mime2} {text == asset.encode()}"
            )


rows = []
for tool, version in versions.items():
    directory = "_site" if tool == "eleventy" else "public"
    rows.append(
        observation(
            tool,
            version + " · Wrangler 4.177.0",
            f"Build a Markdown page and a plain text asset. Serve the generated {directory} directory with wrangler pages dev. Check the page and asset paths, media types and exact response bytes.",
            "page 200 text/html True, asset 200 text/plain True",
            [trial(tool, i) for i in (1, 2)],
        )
    )
save(rows)
