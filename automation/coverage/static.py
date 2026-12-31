"""Build and check the same 100 Markdown articles with three static site generators."""
import hashlib
import shutil
import subprocess
import time
from pathlib import Path
from record import save

base = Path.cwd()
tools = {
    'hugo': ('0.173.2', [base/'hugo'], 'content', 'public'),
    'eleventy': ('3.2.0', [base/'node_modules/.bin/eleventy', '--input=content'], 'content', '_site'),
    'zola': ('0.23.6', [base/'zola', 'build'], 'content', 'public'),
}
records = {k: [] for k in tools}
for name, (_, _, src, _) in tools.items():
    root = base / ('fixture-'+name)
    (root/src).mkdir(exist_ok=True, parents=True)
    if name == 'zola':
        (root/'config.toml').write_text('base_url = "https://example.org"\n')
        (root/'templates').mkdir(exist_ok=True)
        (root/'templates/page.html').write_text('<article>{{ page.content | safe }}</article>')
    if name == 'hugo':
        (root/'hugo.toml').write_text('baseURL = "https://example.org"\n')
        (root/'layouts').mkdir(exist_ok=True)
        (root/'layouts/page.html').write_text('<article>{{ .Content }}</article>')
    for i in range(100):
        front = f'+++\ntitle = "Article {i}"\n+++\n' if name != 'eleventy' else ''
        (root/src/f'item-{i}.md').write_text(front+f'# Article {i}\n\nProof-{i}-end\n\n'+'One **two** three. '*40)
for n in range(6):
    names = list(tools)
    for name in names[n%3:]+names[:n%3]:
        version, cmd, _, dest = tools[name]
        root = base / ('fixture-'+name)
        if (root/dest).exists():
            shutil.rmtree(root/dest)
        start = time.perf_counter()
        subprocess.run(cmd, cwd=root, check=True, stdout=subprocess.DEVNULL, timeout=90)
        elapsed = (time.perf_counter()-start)*1000
        pages = [(root/dest/f'item-{i}/index.html').read_bytes() for i in range(100)]
        for i, page in enumerate(pages):
            if f'Proof-{i}-end'.encode() not in page or b'<strong>two</strong>' not in page:
                raise ValueError(name)
        if n:
            records[name].append(dict(build_ms=elapsed, pages_per_second=100000/elapsed,
                                      html_kib=sum(map(len, pages))/1024))
        if n == 5:
            save('tooling','articles',name,version,
                '100 Markdown pages on Intel iMac. Output cleared between builds, caches retained. One warmup, five measured builds in rotating order. HTML size covers the 100 verified articles.',
                records[name], sha256=hashlib.sha256(b''.join(pages)).hexdigest(),
                node=subprocess.check_output(['node','-v'],text=True).strip())
