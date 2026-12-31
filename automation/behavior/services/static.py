"""Build static sites in independent temporary roots and read their emitted artifacts."""

import http.client
import json
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path
from server import BIN, NODE, ROOT, record, write

ELE = [NODE, ROOT / "node_modules/@11ty/eleventy/cmd.cjs"]
HU = BIN / "hugo"
ZO = BIN / "zola"
VERSIONS = {"hugo": "0.173.2 · Dart Sass 2.3.0", "zola": "0.23.6", "eleventy": "3.2.0 · Node v24.24.0"}


def sample():
    def chunk(tag, b):
        return struct.pack(">I", len(b)) + tag + b + struct.pack(">I", zlib.crc32(tag + b))

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", 4, 4, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress((b"\0" + b"\0\x60\x80" * 4) * 4))
        + chunk(b"IEND", b"")
    )


def one_pixel(d):
    return any(f.read_bytes()[:24].endswith(struct.pack(">2I", 1, 1)) for f in d.rglob("*.png"))


def files(d, items):
    for p, val in items.items():
        f = d / p
        f.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(val, bytes):
            f.write_bytes(val)
        else:
            f.write_text(val, encoding="utf-8")


def read(d, p):
    f = d / p
    return f.read_text(encoding="utf-8") if f.is_file() else ""


def env(d):
    temp = d.parent / "tmp"
    temp.mkdir(exist_ok=True)
    return {
        "PATH": os.pathsep.join([str(BIN / "dart-sass"), str(Path(NODE).parent), os.defpath]),
        "HOME": str(d.parent),
        "TMPDIR": str(temp),
        "TZ": "UTC",
        "LANG": "C",
        "NO_COLOR": "1",
        "GOPROXY": "off",
        "GOTOOLCHAIN": "local",
        "HUGO_CACHEDIR": str(d.parent / "cache"),
        "HUGO_MODULE_PROXY": "off",
        "RAYON_NUM_THREADS": "2",
    }


def run(d, args, ok=True, **extra):
    p = subprocess.run(
        args,
        cwd=d,
        env={**env(d), **extra},
        capture_output=True,
        text=True,
        timeout=25,
        stdin=subprocess.DEVNULL,
    )
    if ok and p.returncode:
        print(p.stdout[-780:], p.stderr[-1100:], file=sys.stderr)
        raise RuntimeError(f"Build failed with exit {p.returncode}")
    return p


def recipes(k):
    if k == "hugo":
        return {
            "hugo.toml": """baseURL = "https://example.org/"
title = "Forest"
defaultContentLanguage = "en"
[languages.en]
weight = 1
[languages.fr]
weight = 2
[pagination]
pagerSize = 1
[outputs]
home = ["HTML", "RSS", "JSON"]
[[segments.data.includes]]
output = "json"
[[module.imports]]
path = "local-garden"
""",
            "themes/local-garden/layouts/_partials/garden.html": "<p>Local module</p>",
            "content/plant.md": """+++
title = "Cedar"
date = 2024-02-20
tags = ["Trees"]
+++
## Canopy

**Pine**

{{< banner "Oak" >}}

~~~js
const value = 42;
~~~
""",
            "content/plant.fr.md": '+++\ntitle="Cèdre"\n+++\nBois',
            "content/two.md": '+++\ntitle="Poplar"\ndate=2024-01-10\n+++\nTall tree',
            "content/draft.md": '+++\ntitle="Later"\ndraft=true\n+++\nDraft-test',
            "content/extra/_content.gotmpl": '{{ range hugo.Data.woods }}{{ $.AddPage (dict "kind" "page" "title" .name "path" .slug) }}{{ end }}',
            "data/woods.json": '[{"name":"Added birch","slug":"birch"}]',
            "layouts/_partials/item.html": "{{ . }}",
            "layouts/_shortcodes/banner.html": "<strong>Tree-{{ .Get 0 }}</strong>",
            "layouts/page.html": """<!DOCTYPE html><html><body>
       <h1>{{ .Title }}</h1>
       <nav>{{ .TableOfContents }}</nav>
       <article>{{ .Content }}</article>
       {{ partial "garden.html" . }}
       <p>cached-{{ partialCached "item.html" "first" .RelPermalink }}-{{ partialCached "item.html" "second" .RelPermalink }}</p>
       </body></html>""",
            "layouts/home.html": """<!DOCTYPE html><html><body>
{{ $pg := .Paginate .Site.RegularPages }}
{{ range $pg.Pages }}<h2>{{ .Title }}</h2>{{ end }}
{{ $small := (resources.Get "tree.png").Resize "1x1" }}<img src="{{ $small.RelPermalink }}">
{{ $js := resources.Get "tree.ts" | js.Build (dict "sourceMap" "linked") }}<script src="{{ $js.RelPermalink }}"></script>
{{ $css := resources.Get "forest.scss" | css.Sass }}<link rel="stylesheet" href="{{ $css.RelPermalink }}">
</body></html>""",
            "layouts/home.json": '{{ dict "garden" .Site.Title | jsonify }}',
            "layouts/term.html": "<h1>{{ .Title }}</h1>{{ range .Pages }}<p>{{ .Title }}</p>{{ end }}",
            "assets/tree.png": sample(),
            "assets/tree.ts": 'import {name} from "./part"; const msg:string=name;console.log(msg);',
            "assets/part.ts": 'export const name="LiveCedar";export const unused="DeadBirch";',
            "assets/forest.scss": "$size: 6px; .tree { width: $size * 2; }",
        }
    if k == "zola":
        return {
            "zola.toml": """base_url="https://example.org"
title="Forest"
compile_sass=true
generate_feeds=true
feed_filenames=["rss.xml"]
build_search_index=true
theme="garden"
taxonomies=[{name="tags"}]
[markdown.highlighting]
style="inline"
theme="github-dark"
[languages.fr]
title="Forêt"
""",
            "content/_index.md": '+++\nsort_by="date"\npaginate_by=1\n+++\nPlants',
            "content/plant/index.md": """+++
title="Cedar"
date=2024-02-20
aliases=["old-plant"]
[taxonomies]
tags=["Trees"]
+++
## Canopy

**Pine**

~~~js
const value = 42;
~~~
""",
            "content/plant/sample.txt": "beside the page",
            "content/_index.fr.md": '+++\ntitle="Bois"\n+++',
            "content/french.fr.md": '+++\ntitle="Cèdre"\n+++\nBois',
            "content/two.md": '+++\ntitle="Poplar"\ndate=2024-01-10\n+++\nTall tree',
            "content/draft.md": '+++\ntitle="Later"\ndate=2024-01-01\ndraft=true\n+++\nDraft-test',
            "content/data.json": '{"tree":"Elm"}',
            "themes/garden/theme.toml": 'name="Garden"\n',
            "themes/garden/templates/section.html": "<h1>Theme page</h1>",
            "themes/garden/static/theme.txt": "Garden theme asset",
            "templates/components.html": "{% component label(tree) %}<aside>Tree-{{ tree }}</aside>{% endcomponent label %}",
            "templates/index.html": """<html><body>{% if paginator %}{% for item in paginator.pages %}<h2>{{item.title}}</h2>{% endfor %}{% endif %}</body></html>""",
            "templates/page.html": """<!DOCTYPE html><html><body>
      <h1>{{ page.title }}</h1>
      <nav>{% for item in page.toc %}<a href="#{{ item.id }}">{{ item.title }}</a>{% endfor %}</nav>
      <article>{{ page.content | safe }}</article>
      {% set info = load_data(path="content/data.json") %}<p>{{ info.tree }}</p>
      {{ <label tree="Oak" /> }}
      {% set pic = resize_image(path="static/tree.png",width=1,height=1,op="fill") %}<img src="{{ pic.url }}">
      </body></html>""",
            "templates/tags/list.html": "<b>Tags</b>",
            "templates/tags/single.html": "{% for item in term.pages %}<p>{{ item.title }}</p>{% endfor %}",
            "static/tree.png": sample(),
            "sass/forest.scss": "$size: 6px; .tree { width: $size * 2; }",
        }
    raise ValueError(k)


def generated(k, d, c):
    files(d, recipes(k))
    out = d / "dist"
    cmd = [HU, "--destination", "dist"] if k == "hugo" else [ZO, "build", "--output-dir", "dist"]
    first = run(d, cmd)
    text = read(out, "plant/index.html")
    c(
        "Build CLI",
        "Run the generator from a temporary site root and check the process status.",
        0,
        first.returncode,
    )
    c(
        "Custom output directory",
        "Build into dist and check that the article is written there only.",
        True,
        bool(text) and not (d / "public/plant/index.html").exists(),
    )
    c(
        "Markdown rendering",
        "Render a strong-emphasis phrase in a Markdown article.",
        True,
        "<strong>Pine</strong>" in text,
    )
    c("Templates", "Read the front matter title from a page template.", True, "<h1>Cedar</h1>" in text)
    c(
        "Static HTML export",
        "Read the article from disk after the generator process exits.",
        True,
        "<article>" in text and "</article>" in text and "Canopy" in text,
    )
    c(
        "Taxonomies",
        "Find the tagged article on the generated Trees term page.",
        True,
        "Cedar" in read(out, "tags/trees/index.html"),
    )
    c(
        "Multilingual sites",
        "Publish a distinct French article under the language prefix.",
        True,
        "Cèdre" in read(out, "fr/plant/index.html" if k == "hugo" else "fr/french/index.html"),
    )
    c(
        "Sitemap generation",
        "Find the published article in the XML sitemap.",
        True,
        any("/plant/" in f.read_text() for f in out.rglob("sitemap.xml")),
    )
    c(
        "RSS feeds",
        "Find the article title inside a generated RSS feed.",
        True,
        any("<rss" in f.read_text() and "Cedar" in f.read_text() for f in out.rglob("*.xml")),
    )
    c(
        "Image processing",
        "Resize a local 4 × 4 PNG and inspect the generated file’s dimensions.",
        True,
        one_pixel(out),
    )
    css = read(out, "forest.css")
    c(
        "Sass compilation",
        "Use a Sass variable to double a CSS length from 6 to 12 pixels.",
        True,
        "12px" in css and "$size" not in css,
    )
    c(
        "Table of contents",
        "Generate a link to a level-two heading inside a navigation element.",
        True,
        bool(re.search("<nav>.*?#canopy.*?Canopy.*?</nav>", text, re.S)),
    )
    c(
        "Syntax highlighting",
        "Render a JavaScript code fence and inspect its highlighted tokens.",
        True,
        bool(re.search("<pre.*?<span[^>]*>.*?42.*?</pre>", text, re.S)),
    )
    c(
        "Pagination",
        "Limit the listing to one article per page and read page two.",
        True,
        (out / "page/2/index.html").exists()
        and read(out, "index.html") != read(out, "page/2/index.html"),
    )
    if k == "hugo":
        c(
            "Page generation",
            "Publish two Markdown files at independent article URLs.",
            True,
            all((out / n / "index.html").exists() for n in ("plant", "two")),
        )
        c(
            "Modules",
            "Import a local theme module and call its partial from the article template.",
            True,
            "Local module" in text,
        )
        c(
            "Shortcodes",
            "Expand a custom shortcode in Markdown with the argument Oak.",
            True,
            "Tree-Oak" in text,
        )
        c(
            "Template caching",
            "Render the same keyed partial twice with different contexts and check the first value is reused.",
            True,
            "cached-first-first" in text,
        )
        c(
            "Content adapters",
            "Generate a new page from a JSON data record through AddPage.",
            True,
            "Added birch" in read(out, "extra/birch/index.html"),
        )
        c(
            "JSON output",
            "Parse a custom home-page output format and read its title.",
            "Forest",
            lambda: json.loads(read(out, "index.json"))["garden"],
        )
        js = read(out, "tree.js")
        c(
            "JavaScript bundling",
            "Resolve a TypeScript import and inspect the emitted JavaScript bundle.",
            True,
            "LiveCedar" in js and 'from "./part"' not in js,
        )
        c(
            "Tree shaking",
            "Check that the bundle retains a used export and drops an unused string.",
            True,
            "LiveCedar" in js and "DeadBirch" not in js,
        )
        c(
            "Source maps",
            "Open the linked source map and check for a TypeScript source and mappings.",
            True,
            lambda: any("part.ts" in v for v in json.loads(read(out, "tree.js.map"))["sources"])
            and bool(json.loads(read(out, "tree.js.map"))["mappings"]),
        )
        run(d, [HU, "--destination", "segment", "--renderSegments", "data"])
        c(
            "Build segmentation",
            "Render a JSON-only segment and compare the home outputs.",
            True,
            (d / "segment/index.json").exists() and not (d / "segment/index.html").exists(),
        )
        run(d, [HU, "--destination", "preview", "--minify", "--buildDrafts"])
    else:
        c(
            "Asset colocation",
            "Publish a local text file beside its article.",
            "beside the page",
            read(out, "plant/sample.txt"),
        )
        c(
            "Content sorting",
            "Put the newer article on page one and the older article on page two.",
            True,
            "Cedar" in read(out, "index.html") and "Poplar" in read(out, "page/2/index.html"),
        )
        c(
            "Data files",
            "Load a local JSON record in a Tera template and render its value.",
            True,
            "<p>Elm</p>" in text,
        )
        c(
            "Template components",
            "Invoke a Tera component with a named argument.",
            True,
            "<aside>Tree-Oak</aside>" in text,
        )
        c(
            "Themes",
            "Activate a local theme and read its static asset.",
            "Garden theme asset",
            read(out, "theme.txt"),
        )
        c(
            "Robots.txt generation",
            "Inspect the generated crawler file for a sitemap entry.",
            True,
            "sitemap.xml" in read(out, "robots.txt"),
        )
        c(
            "Redirect generation",
            "Check the redirect page generated for an old article alias.",
            True,
            "/plant/" in read(out, "old-plant/index.html"),
        )
        c(
            "Search index",
            "Find the article title in the generated search index.",
            True,
            any("Cedar" in f.read_text() for f in out.glob("search_index*")),
        )
        cfg = read(d, "zola.toml")
        files(d, {"zola.toml": "minify_html=true\n" + cfg})
        run(d, [ZO, "build", "--drafts", "--output-dir", "preview"])
        files(d, {"zola.toml": cfg})
        ok = run(d, [ZO, "check", "--skip-external-links"], ok=False)
        files(d, {"content/two.md": read(d, "content/two.md") + "\n\n[Missing](@/missing.md)\n"})
        bad = run(d, [ZO, "check", "--skip-external-links"], ok=False)
        c(
            "Link checking",
            "Check a clean site and repeat with a missing internal page while skipping external links.",
            True,
            ok.returncode == 0 and bad.returncode != 0 and "missing.md" in bad.stdout + bad.stderr,
        )
    c(
        "Draft preview",
        "Exclude a draft by default and include it in an explicit preview build.",
        True,
        not (out / "draft/index.html").exists() and "Draft-test" in read(d, "preview/draft/index.html"),
    )
    before = text
    after = read(d, "preview/plant/index.html")
    c(
        "Minification",
        "Compare the same article before and after HTML minification.",
        True,
        len(after) < len(before) and "Cedar" in after and "Canopy" in after,
    )


def eleventy(d, c):
    (d / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)
    files(
        d,
        {
            "package.json": '{"type":"module"}',
            "eleventy.config.js": """import {I18nPlugin,HtmlBasePlugin} from '@11ty/eleventy'
import {feedPlugin} from '@11ty/eleventy-plugin-rss'
import syntax from '@11ty/eleventy-plugin-syntaxhighlight'
import Image from '@11ty/eleventy-img'
export default cfg=>{
 cfg.addPlugin(syntax)
 cfg.addPlugin(HtmlBasePlugin)
 cfg.addPlugin(I18nPlugin,{defaultLanguage:'en',errorMode:'allow-fallback'})
 cfg.addPlugin(feedPlugin,{type:'rss',collection:{name:'trees'},outputPath:'/feed.xml',metadata:{title:'Forest',base:'https://example.org/',language:'en',author:{name:'Sample'}}})
 cfg.addPlugin(c=>c.addGlobalData('pluginValue','installed'))
 cfg.addFilter('up',v=>v.toUpperCase())
 cfg.addShortcode('banner',v=>'<b>'+v+'</b>')
 cfg.addPreprocessor('unpublished','md',(data)=>{if(data.draft && !process.env.PREVIEW)return false})
 cfg.addPassthroughCopy({'pages/files':'files'})
 cfg.addBundle('css')
 cfg.addAsyncShortcode('thumbnail',async ()=>{
   const files=await Image('./tree.png',{widths:[1],formats:['png'],outputDir:'./dist/img/'})
   return files.png[0].width+'px'
 })
 return {pathPrefix:'/garden/'}
}
""",
            "tree.png": sample(),
            "pages/post.md": """---
title: Cedar
tags: trees
layout: shell.njk
permalink: /article/index.html
date: 2024-02-20
---
## Canopy

**Pine**

~~~js
const value = 42;
~~~
""",
            "pages/_data/forest.json": '{"tree":"Elm"}',
            "pages/_includes/shell.njk": "<main>{{ title }}{{ content | safe }}</main>",
            "pages/list.njk": """<p>Tag-{% for item in collections.trees %}{{ item.data.title }}{% endfor %}</p>
<p>Data-{{ forest.tree }}</p>
<p>Upper-{{ forest.tree | up }}</p>
<p>Plugin-{{ pluginValue }}</p>
{% banner "Oak" %}
<a href="/article/">Read</a>
{% css %}b{color:green}{% endcss %}
{% css %}i{color:red}{% endcss %}
<style>{% getBundle "css" %}</style>
{% thumbnail %}""",
            "pages/en/plant.njk": '{{ "/plant/" | locale_url }}',
            "pages/fr/plant.njk": '{{ "/plant/" | locale_url }}',
            "pages/more.njk": """---
pagination:
  data: names
  size: 1
  alias: current
names: [Cedar, Birch]
permalink: "/page-{{ pagination.pageNumber }}/index.html"
---
Tree-{{ current }}""",
            "pages/private.md": "---\ndraft: true\n---\nDraft-test",
            "pages/sample.11ty.js": 'export default function(data){ return "JS-"+data.forest.tree }',
            "pages/files/tree.txt": "{{ forest.tree }}",
            "outside.md": "Excluded",
            "pages/liquid.liquid": "Liquid-{{ forest.tree }}",
        },
    )
    cmd = [*ELE, "--input=pages", "--output=dist"]
    p = run(d, cmd)
    out = d / "dist"
    article = read(out, "article/index.html")
    listing = read(out, "list/index.html")
    c("Build CLI", "Run the Eleventy CLI from a fresh project directory.", 0, p.returncode)
    c(
        "Custom input directory",
        "Compile pages under the selected directory and ignore an adjacent Markdown file.",
        True,
        bool(article) and not (out / "outside/index.html").exists(),
    )
    c(
        "Custom output directory",
        "Publish the site in dist and check the default output path stays empty.",
        True,
        bool(article) and not (d / "_site").exists(),
    )
    c(
        "Permalinks",
        "Map post.md to a custom article directory instead of the input stem.",
        True,
        bool(article) and not (out / "post/index.html").exists(),
    )
    c(
        "Static HTML export",
        "Read a rendered article from disk after the CLI exits.",
        True,
        "Canopy" in article and "<h2" in article,
    )
    c(
        "Layouts",
        "Wrap Markdown content in a Nunjucks template with a front matter title.",
        True,
        "<main>Cedar" in article and "</main>" in article,
    )
    c(
        "Markdown rendering",
        "Convert a strong-emphasis phrase inside Markdown.",
        True,
        "<strong>Pine</strong>" in article,
    )
    c(
        "Syntax highlighting",
        "Inspect the highlighted keyword in a JavaScript fence.",
        True,
        "token keyword" in article,
    )
    c("Data files", "Render a property from a global JSON file.", True, "Data-Elm" in listing)
    c(
        "Plugins",
        "Register a plugin that injects a global value into the templates.",
        True,
        "Plugin-installed" in listing,
    )
    c("Template filters", "Apply a registered uppercase filter.", True, "Upper-ELM" in listing)
    c("Shortcodes", "Pass the argument Oak into a custom shortcode.", True, "<b>Oak</b>" in listing)
    c(
        "Content collections",
        "Enumerate the titles of pages assigned the trees tag.",
        True,
        "Tag-Cedar" in listing,
    )
    c(
        "Public path configuration",
        "Use pathPrefix with the HTML base plugin to rewrite a root-relative link.",
        True,
        'href="/garden/article/"' in listing,
    )
    c(
        "RSS feeds",
        "Render a tagged item into the RSS plugin’s XML feed.",
        True,
        "<rss" in read(out, "feed.xml") and "Cedar" in read(out, "feed.xml"),
    )
    c(
        "Image processing",
        "Generate a 1 × 1 thumbnail from a 4 × 4 PNG using Eleventy Image.",
        True,
        "1px" in listing and one_pixel(out),
    )
    c(
        "Multilingual sites",
        "Resolve language-specific links from matching English and French pages.",
        True,
        all("/" + lang + "/plant/" in read(out, f"{lang}/plant/index.html") for lang in ["en", "fr"]),
    )
    c(
        "Pagination",
        "Split two values into separate numbered pages.",
        True,
        "Tree-Cedar" in read(out, "page-0/index.html")
        and "Tree-Birch" in read(out, "page-1/index.html"),
    )
    c(
        "Passthrough file copy",
        "Copy a text file containing template syntax without evaluating it.",
        "{{ forest.tree }}",
        read(out, "files/tree.txt"),
    )
    c(
        "JavaScript templates",
        "Render global data in an exported JavaScript template function.",
        "JS-Elm",
        read(out, "sample/index.html").strip(),
    )
    c(
        "Templates",
        "Render the same data through both Liquid and Nunjucks templates.",
        True,
        "Liquid-Elm" in read(out, "liquid/index.html") and "Data-Elm" in listing,
    )
    c(
        "Asset pipeline",
        "Collect two CSS fragments and emit them together in one style element.",
        True,
        bool(re.search("<style>[^<]*color:green[^<]*color:red[^<]*</style>", listing)),
    )

    def asjson(mode):
        # Compare the same input before and after introducing a JavaScript template.
        with tempfile.TemporaryDirectory(dir=d.parent) as base:
            folder = Path(base) / "project"
            files(
                folder,
                {
                    "package.json": '{"type":"module"}',
                    "pages/plant.md": "# Canopy",
                    "pages/_data/forest.json": '{"tree":"Elm"}',
                },
            )

            def result(extra):
                p = run(folder, [*ELE, "--input=pages", "--to=" + mode], ok=False)
                if p.returncode:
                    return (
                        "circular rawInput"
                        if "circular" in p.stderr and "rawInput" in p.stderr
                        else f"exit {p.returncode}"
                    )
                arr = (
                    json.loads(p.stdout)
                    if mode == "json"
                    else [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
                )
                if not any("Canopy" in page.get("content", "") for page in arr):
                    return "missing article"
                if extra and not any("JS-Elm" in page.get("content", "") for page in arr):
                    return "missing JS output"
                return "ok"

            first = result(False)
            files(folder, {"pages/sample.11ty.js": read(d, "pages/sample.11ty.js")})
            return "Markdown " + first + ", with JS " + result(True)

    c(
        "JSON output",
        "Parse --to=json for a Markdown page, then add a .11ty.js function that renders global data.",
        "Markdown ok, with JS ok",
        lambda: asjson("json"),
    )
    c(
        "Streaming JSON output",
        "Parse each --to=ndjson line, then add a .11ty.js function that renders global data.",
        "Markdown ok, with JS ok",
        lambda: asjson("ndjson"),
    )
    run(d, [*ELE, "--input=pages", "--output=preview"], PREVIEW="1")
    c(
        "Draft preview",
        "Use a preprocessor to omit a draft by default and include it with a preview flag.",
        True,
        not (out / "private/index.html").exists()
        and "Draft-test" in read(d, "preview/private/index.html"),
    )


def watch(k, d, c):
    # Short-lived preview servers are bound only to numeric loopback addresses.
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
    src = "pages/plant.md" if k == "eleventy" else "content/plant.md"
    text = ("" if k == "eleventy" else '+++\ntitle="Tree"\n+++\n') + "WatchSeed"
    files(d, {src: text})
    if k == "hugo":
        files(
            d,
            {
                "hugo.toml": 'baseURL="http://127.0.0.1/"\n',
                "layouts/page.html": "<html><body>{{ .Content }}</body></html>",
            },
        )
        cmd = [HU, "server", "--bind", "127.0.0.1", "--port", str(port), "--disableFastRender"]
    if k == "zola":
        files(
            d,
            {
                "zola.toml": 'base_url="http://127.0.0.1/"\n',
                "templates/page.html": "<html><body>{{ page.content | safe }}</body></html>",
            },
        )
        cmd = [ZO, "serve", "--interface", "127.0.0.1", "--port", str(port), "--debounce", "100"]
    if k == "eleventy":
        # The 3.2.0 preview CLI omits the listen host. Restrict this process to loopback.
        files(
            d,
            {
                "pages/still.md": "Steady",
                "loopback.cjs": """
const net=require('node:net');
const listen=net.Server.prototype.listen;
net.Server.prototype.listen=function(...args) {
 if(!args[0] || typeof args[0]!=='object' || !args[0].port)throw Error('unexpected listener');
 args[0]={...args[0],host:'127.0.0.1'};
 return listen.apply(this,args)
}
""",
                "monitor.mjs": """
import {writeFileSync} from 'node:fs';
const socket=new WebSocket('ws://127.0.0.1:'+Number(process.argv[2])+'/');
socket.onmessage=e=>{
 const message=JSON.parse(e.data);
 if(message.type==='eleventy.status')writeFileSync('connected','yes');
 if(message.type==='eleventy.reload'){
   writeFileSync('notified','yes');socket.close()
 }
};
setTimeout(()=>process.exit(2),12000).unref();
""",
            },
        )
        cmd = [
            NODE,
            "--require",
            str(d / "loopback.cjs"),
            *ELE[1:],
            "--input=pages",
            "--output=dist",
            "--serve",
            "--incremental",
            "--port=" + str(port),
        ]

    def readlocal():
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.8)
        try:
            conn.request("GET", "/plant/")
            r = conn.getresponse()
            text = r.read(65536).decode(errors="replace")
            return text if r.status == 200 else ""
        except (OSError, http.client.HTTPException):
            return ""
        finally:
            conn.close()

    def waitfor(fn, limit=9):
        until = time.monotonic() + limit
        while time.monotonic() < until and p.poll() is None:
            if fn():
                return True
            time.sleep(0.1)
        return False

    def stop(child):
        if not child:
            return
        if child.poll() is None:
            child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()

    monitor = None
    with (d.parent / "watch.log").open("wb") as log:
        p = subprocess.Popen(cmd, cwd=d, env=env(d), stdout=log, stderr=log, stdin=subprocess.DEVNULL)
        try:
            served = waitfor(lambda: "WatchSeed" in readlocal())
            c(
                "Development server",
                "Request a rendered Markdown article from the local preview server.",
                True,
                served,
            )
            if k == "eleventy":
                monitor = subprocess.Popen(
                    [NODE, d / "monitor.mjs", str(port)],
                    cwd=d,
                    env=env(d),
                    stdout=log,
                    stderr=log,
                    stdin=subprocess.DEVNULL,
                )
                ready = waitfor(lambda: (d / "connected").exists(), 3)
                steady = d / "dist/still/index.html"
                stamp = steady.stat().st_mtime_ns if steady.exists() else None
            time.sleep(0.35)
            (d / src).write_text(text.replace("WatchSeed", "WatchSprout"))
            changed = waitfor(lambda: "WatchSprout" in readlocal())
            c(
                "Watch mode",
                "Edit Markdown while the server runs and wait for updated content at the same URL.",
                True,
                served and changed,
            )
            if k == "eleventy":
                c(
                    "Incremental builds",
                    "Use --incremental, edit one page and compare the untouched page’s modification time.",
                    True,
                    changed and stamp is not None and steady.stat().st_mtime_ns == stamp,
                )
                c(
                    "Browser reload",
                    "Connect to the development WebSocket and receive an eleventy.reload notification after editing a page.",
                    True,
                    ready and waitfor(lambda: (d / "notified").exists(), 3),
                )
            if not (served and changed):
                print((d.parent / "watch.log").read_text(errors="replace")[-750:])
        finally:
            stop(monitor)
            stop(p)


def main():
    trials = []
    for _ in range(2):
        t = {}
        for k in ("hugo", "zola", "eleventy"):
            with tempfile.TemporaryDirectory(prefix="static-") as base:
                root = Path(base)
                c = record(t, k, VERSIONS[k], "tooling")
                if k == "eleventy":
                    (root / "site").mkdir()
                    eleventy(root / "site", c)
                else:
                    generated(k, root / "site", c)
                watch(k, root / "watch", c)
                print(k, sum(row[0] == k for row in t), "checks", flush=True)
        trials.append(t)
    write(trials)


if __name__ == "__main__":
    main()
