"""A catalogue template and a small browser filter for the three plain site generators."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

from .adapter import environment, Catalogue
from .catalogue_apps import CSS, HEAD, INPUT, ITEMS

GENERATORS = {
    'hugo': ('0.173.2', 'https://github.com/gohugoio/hugo/releases/download/v0.173.2/hugo_0.173.2_linux-amd64.tar.gz',
             '39c0e752107a8c38249cc44d5202c702b449a691619f977c4d011bec052c8d02'),
    'zola': ('0.23.6','https://github.com/getzola/zola/releases/download/v0.23.6/zola-v0.23.6-x86_64-unknown-linux-gnu.tar.gz',
             '8f5132b3522412d04e395e0b25f6d68613ad272a873e54a2b3ebf664873024a4'),
    'eleventy': ('3.2.0',None,None),
}
DOC='''<!doctype html><html lang="en"><head>'''+HEAD+'''<style>'''+CSS+'''</style></head>
<body><main><h1>Web catalogue</h1><input '''+INPUT+'''/>
<ul id="results" data-round="__ROUND__">__LIST__</ul></main>
<script>
const products=Array.from(document.querySelectorAll('#results li'));
document.querySelector('#query').addEventListener('input',e=>{
 const q=e.target.value.toLowerCase();
 document.querySelector('#results').replaceChildren(...products.filter(p=>p.textContent.toLowerCase().includes(q)));
});
</script></body></html>'''


def prepare(tool,base):
    root=Path(base).resolve()/tool
    root.mkdir(exist_ok=True,parents=True)
    env=environment(root.parent,tool)
    version,url,sha=GENERATORS[tool]
    if url:
        archive=root/'generator.tgz'
        subprocess.run(['curl','-fsSL','--retry','3',url,'-o',archive],env=env,check=True)
        if hashlib.sha256(archive.read_bytes()).hexdigest()!=sha:
            raise ValueError('Unexpected archive for '+tool)
        subprocess.run(['tar','xzf',archive,tool],cwd=root,check=True)
        build=[str(root/tool)]+(['build'] if tool=='zola' else [])
        dest='public'
        (root/'content').mkdir(exist_ok=True)
    else:
        (root/'package.json').write_text('{"name":"catalogue-eleventy","private":true}')
        subprocess.run(['npm','install','--prefix',root,'--no-audit','--no-fund','--ignore-scripts',
                        '--save-exact','@11ty/eleventy@'+version],cwd=root,check=True,env=env)
        build=['node_modules/.bin/eleventy','--input=src']
        dest='_site'
    reported=subprocess.check_output([build[0],'version' if tool=='hugo' else '--version'],cwd=root,env=env,text=True)
    if version not in reported: raise ValueError(reported)
    if tool=='hugo':
        (root/'hugo.toml').write_text('baseURL = "https://example.org"\ndisableKinds = ["RSS","sitemap","taxonomy","term","404"]\n')
        data=root/'data/products.json'
        entry=root/'layouts/home.html'
        loop='{{ range site.Data.products }}<li>{{ . }}</li>{{ end }}'
    elif tool=='zola':
        (root/'config.toml').write_text('base_url = "https://example.org"\ngenerate_sitemap = false\n')
        data=root/'data/products.json'
        entry=root/'templates/index.html'
        loop='{% set products=load_data(path="data/products.json") %}{% for item in products %}<li>{{ item }}</li>{% endfor %}'
    else:
        data=root/'src/_data/products.json'
        entry=root/'src/index.njk'
        loop='{% for item in products %}<li>{{ item }}</li>{% endfor %}'
    data.parent.mkdir(exist_ok=True,parents=True)
    data.write_text(ITEMS)
    entry.parent.mkdir(exist_ok=True,parents=True)
    app=Catalogue(root,build,env,version,entry,DOC.replace('__LIST__',loop),dest,[])
    app.edit(0)
    return app
