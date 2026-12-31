"""Rebuild the same 100 Markdown documents and check every output on Intel macOS."""
import hashlib
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path
from common import collect, recorded_process

base=Path.cwd()
tools={
    'hugo': ('0.173.2', [base/'hugo'], 'public'),
    'eleventy': ('3.2.0', [base/'node_modules/.bin/eleventy','--input=content'], '_site'),
    'zola': ('0.23.6', [base/'zola','build'], 'public')
}


def prepare():
    if platform.machine()!='x86_64' or platform.system()!='Darwin':
        raise RuntimeError('Use the matched Intel macOS host')
    for name,(version,cmd,_) in tools.items():
        reported = subprocess.check_output([cmd[0],'version' if name=='hugo' else '--version'],text=True)
        if version not in reported:
            raise ValueError((name,reported))
        root = base / ('fixture-'+name)
        (root/'content').mkdir(parents=True)
        if name=='zola':
            (root/'config.toml').write_text('base_url = "https://example.org"\n')
            (root/'templates').mkdir()
            (root/'templates/page.html').write_text('<article>{{ page.content | safe }}</article>')
        if name=='hugo':
            (root/'hugo.toml').write_text('baseURL = "https://example.org"\n')
            (root/'layouts').mkdir()
            (root/'layouts/page.html').write_text('<article>{{ .Content }}</article>')
        for i in range(100):
            front = f'+++\ntitle = "Article {i}"\n+++\n' if name!='eleventy' else ''
            (root/'content'/f'item-{i}.md').write_text(
                front+f'# Article {i}\n\nProof-{i}-end\n\n'+'One **two** three. '*40)


def measure(name,n):
    _,cmd,dest=tools[name]
    root=base/('fixture-'+name)
    if (root/dest).exists():
        shutil.rmtree(root/dest)
    elapsed,peak,_=recorded_process(cmd,cwd=root,quiet=True)
    pages=[(root/dest/f'item-{i}/index.html').read_bytes() for i in range(100)]
    for i,page in enumerate(pages):
        if f'Proof-{i}-end'.encode() not in page or page.count(b'<strong>two</strong>')!=40:
            raise ValueError((name,i))
    return (dict(build_ms=elapsed,peak_rss_mib=peak,html_kib=sum(map(len,pages))/1024),
            dict(pages=len(pages),sha256=hashlib.sha256(b''.join(pages)).hexdigest()))


if __name__=='__main__':
    prepare()
    collect('articles',{t:v for t,(v,_,_) in tools.items()},measure,
            dict(node=subprocess.check_output(['node','-v'],text=True).strip(), documents=100))
