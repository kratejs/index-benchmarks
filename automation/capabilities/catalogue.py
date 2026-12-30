"""Versioned category checklists with separate provenance, observation and platform dimensions."""
import json
import re
from pathlib import Path
from collections import defaultdict
from automation.breadth import build, bounds
from automation.capabilities.probe import TESTS, HOST_ONLY, environment
from automation.capabilities.sources import claims
from automation.quality.extended import COMPONENTS

ROOT=Path('results/capabilities')
EXTRA={
'web':"""Client routing|File-based pages|Nested routes|Route guards|Route preloading|Typed links|Client-side validation|Progressive enhancement|Server rendering|Streaming HTML|Partial hydration|Islands|Static HTML export|Incremental regeneration|Server components|Server functions|Server-side redirects|Per-route caching|Error boundaries|Loading states|Optimistic updates|Metadata generation|Image component|Font loading|Internationalization|Form handling|Hot update protocol|CSS modules|Scoped styles|Accessibility diagnostics|View transitions|Scroll restoration|Service workers|React rendering|Vue rendering|Svelte rendering|Cookie management|File uploads|Session management|API routes|Markdown pages|MDX pages|Search indexing|Content collections|Content Security Policy|Edge deployment|Node deployment adapter|Static hosting|Layout persistence|Link prefetch|Navigation cancellation|Custom error pages""",
'tooling':"""Asset pipeline|Watch mode|Source maps|CSS compilation|CSS modules|Sass compilation|Tree shaking|Code splitting|Lazy chunks|Dynamic imports|Development proxy|TypeScript compilation|JSX transforms|Production bundling|Static HTML export|Incremental builds|Build cache|Remote caching|Dependency prebundling|Library mode|Web worker bundling|WebAssembly imports|Minification|Asset fingerprints|Plugin API|Virtual modules|Environment variables|Path aliases|Monorepo workspaces|Vite integration|Webpack integration|Template inheritance|Markdown rendering|Syntax highlighting|Image processing|Pagination|Redirect generation|RSS feeds|Sitemap generation|Content collections|Locale builds|Draft content|Broken link diagnostics|Build profiling|Public path configuration|Custom output directory|Server-side build|ES modules|CommonJS output|Offline builds""",
'server':"""Route parameters|Query decoding|JSON response helper|JSON request binding|Custom status codes|Unmatched route returns 404|Cross-origin requests|CORS preflight|MIME sniffing protection|Lifecycle hooks|Router middleware|Route groups|Route constraints|Request middleware|Request cookies|Signed cookies|Cookie sessions|Authentication hooks|Static file serving|Request timeouts|Graceful shutdown|Streaming uploads|Server-sent events|Multipart form parsing|URL-encoded forms|HTTP request testing|Compression negotiation|Response compression|Proxy headers|Structured logs|Schema validation|OpenAPI generation|Content negotiation|HEAD requests|Conditional GET|Range requests|Rate limiting|Body size limits|Backpressure|HTTP/2|HTTP/3|Request tracing|Custom error handler|Content Security Policy|Dependency injection|Route versioning|File downloads|Cache validators|Per-route hooks|Database integration|Cloud function adapter""",
'engine':"""Regular expressions|JSON parsing|Promise objects|Module namespaces|Dynamic imports|Top-level await|Async iteration|Async generators|Atomics|Shared memory|Tail calls|Debug protocol|Bytecode serialization|Embedding API|GC instrumentation|Memory limits|Exception stacks|Source maps|WebAssembly API|Weak references|Finalizers|Internationalization|Temporal API|Array transfer|Error stacks|Module cycles|Class decorators|Binary snapshots|Execution interruption|Worker isolation""",
'runtime':"""HTTP server API|WebSocket API|Worker threads|File system API|Subprocesses|SQLite client|Script execution|Import maps|CommonJS loading|ES module loading|Dynamic imports|TypeScript loading|JSX execution|Package installation|Package workspaces|Permission model|Standard input|Environment access|Timers|File watching|File streaming|HTTP client|HTTP/2|DNS resolution|TCP sockets|UDP sockets|Test runner|Coverage reports|Debugger interface|CPU profiler|Heap snapshots|Native extensions|Standalone binary|Bundling|REPL|Source maps|Watch mode|Task runner|Web workers|Web storage|Blob API|FormData|Abortable fetch""",
'native':"""Clipboard access|File dialogs|System tray|Native menus|Native dialogs|Window management|Multiple windows|Window state restore|Keyboard events|Global shortcuts|Deep link handling|File associations|Drag and drop|Touch input|IME composition|Screen reader support|Accessible roles|Text scaling|High DPI|Dark theme|Locale changes|Notifications|Printing|PDF export|File system API|SQLite client|UI timers|Background tasks|Process isolation|Application updater|Code signing workflow|Windows installer|macOS application bundle|Linux packaging|GPU rendering|Software blitting|Windows GPUI backend|macOS WebView integration|Windows WebView integration|Linux WebView integration|Transparent windows|System fonts|Font fallback|Virtualized lists|Native text input|Headless testing|Screenshot automation|Frame timing|Animation|Plugin API|Custom protocol handler|Host process messaging"""
}

# Manual readings of upstream documentation. Kept separate from pinned source receipts.
DOCS=[]
def documented(tool,category,provider,url,features):
    for feature,scope in features.items():
        DOCS.append(dict(product=tool,category=category,provider=provider,url=url,feature=feature,scope=scope,
                         reviewed="2026-12-30"))

express='https://expressjs.com/en/resources/middleware.html'
documented('express','server','official extension',express,{
    'Cross-origin requests':'cors','CORS preflight':'cors','Response compression':'compression',
    'Request cookies':'cookie-parser','Cookie sessions':'cookie-session'})
documented('express','server','third party',express,{'MIME sniffing protection':'helmet'})
fastify='https://fastify.dev/ecosystem/'
documented('fastify','server','official extension',fastify,{
    'Cross-origin requests':'@fastify/cors','CORS preflight':'@fastify/cors','MIME sniffing protection':'@fastify/helmet',
    'Static file serving':'@fastify/static','OpenAPI generation':'@fastify/swagger','WebSocket upgrade':'@fastify/websocket',
    'Response compression':'@fastify/compress','Request cookies':'@fastify/cookie','Multipart form parsing':'@fastify/multipart'})
documented('fastify','server','third party',fastify,{'Next.js integration':'@applicazza/fastify-nextjs','DynamoDB caching':'@blastorg/fastify-aws-dynamodb-cache'})
documented('tauri','native','official extension','https://v2.tauri.app/plugin/',{
    'Clipboard access':'Clipboard','File dialogs':'Dialog','SQLite client':'SQL','File system API':'File System','Global shortcuts':'Global Shortcut',
    'Notifications':'Notifications','Application updater':'Updater','Deep link handling':'Deep Linking'})
documented('flutter','native','unsupported','https://docs.flutter.dev/platform-integration/web/faq',{
    'Dart isolates in a web build':'Flutter web only','Direct dart:io file access in a web build':'Flutter web only'})
documented('astro','web','official extension','https://docs.astro.build/en/guides/integrations-guide/',{
    'MDX pages':'@astrojs/mdx','Svelte rendering':'@astrojs/svelte','Vue rendering':'@astrojs/vue'})

DOCS.extend(json.loads(Path(__file__).with_name("packages.json").read_text()))
documented('hono','server','built-in','https://hono.dev/docs/middleware/builtin/secure-headers',
           {'MIME sniffing protection':'hono/secure-headers'})
documented('hono','server','built-in','https://hono.dev/docs/middleware/builtin/cors',
           {'CORS preflight':'hono/cors'})


def fixture_url(revision, http):
    """Keep original collector revisions traceable after moving the public results."""
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Invalid probe revision')
    name = 'http.mjs' if http else 'probe.py'
    archive = Path('results/fixtures') / revision / name
    base = 'https://github.com/kratejs/index-benchmarks/blob/'
    if archive.is_file():
        return base + 'main/' + archive.as_posix()
    return base + revision + '/automation/capabilities/' + name


def catalogue():
    base=build()['groups']
    roster=json.loads(Path('data/roster.json').read_text())['tools']
    for key,group in base.items():
        group['features']+=EXTRA[key].split('|')
        if key in ('engine','runtime'):
            group['features'] += [t for t in TESTS if key=='runtime' or t not in HOST_ONLY]
        group['platforms']=list(group['platforms'])
        if key!='web':
            group['platforms']+=['windows-arm64','linux-x64-musl','linux-arm64-musl','freebsd-x64']
        if key in ('engine','native'):
            group['platforms']+=['android-arm64','ios-arm64']
    for product in roster:
        for key in product['tabs']:
            records=base[key]['records']
            r=records.setdefault(product['id'],dict(verified=[],platforms=[],partial={},evidence=[]))
            r.update(providers={},observations={},baseline=list(r['verified']),baselinePlatforms=list(r['platforms']))
    receipt=json.loads((ROOT/'source-receipts.json').read_text())
    for item in DOCS+receipt['records']:
        key,tool,feature=item['category'],item['product'],item['feature']
        group=base[key]
        if feature not in group['features']:
            group['features'].append(feature)
        target=group['records'][tool]['providers']
        if feature in target:
            raise ValueError('Ambiguous provider')
        target[feature]=dict(kind=item['provider'],url=item['url'],scope=item.get('scope',item.get('file')),
                             evidence='pinned source' if 'file' in item else ('npm package' if 'npmjs.com' in item['url'] else 'project documentation'))
    for path in sorted(ROOT.glob('*.json')):
        if path.name=='source-receipts.json':
            continue
        row=json.loads(path.read_text())
        http=path.stem=='http-probes'
        source=fixture_url(row['revision'], http)
        env='linux-x64' if http else environment(row)
        for tool,value in row['reports'].items():
            keys=['server'] if http else (['runtime','engine'] if tool=='opon' else ['runtime'] if tool in ('bun','node-js','deno') else ['engine'])
            for key in keys:
                group=base[key]
                rec=group['records'][tool]
                if env not in group['platforms']:
                    raise ValueError('New platform requires review')
                trials={t:v for t,v in value['tests'].items() if key!='engine' or t not in HOST_ONLY}
                if not set(trials)<=set(group['features']):
                    raise ValueError('Unexpected probe')
                good=[t for t,v in trials.items() if v==['pass','pass']]
                # A platform point requires the whole applicable suite to pass twice.
                if len(good)==len(trials):
                    if env not in rec['platforms']:
                        rec['platforms'].append(env)
                else:
                    if env in rec['platforms']:
                        rec['platforms'].remove(env)
                    rec['partial'][env]=len(good)
                rec['observations'][env]=dict(version=value['version'],evidence=str(path),passed=good,
                    failures={t:v for t,v in trials.items() if t not in good})
                for t in good:
                    # No imports, polyfills or libraries for the JS probes. HTTP adapters are explicit.
                    if t not in rec['providers']:
                        if http and t in ('CORS preflight','Cross-origin requests','MIME sniffing protection'):
                            raise ValueError("Missing middleware attribution")
                        if t!='Unmatched route returns 404' or tool!='hono':
                            rec['providers'][t]=dict(kind='built-in',scope='Framework API in HTTP fixture' if http else
                                'Included by the tested host without extra packages',
                                url=source,evidence='executed fixture')
                    if t not in rec['verified']:
                        rec['verified'].append(t)
    for group in base.values():
        group['features']=list(dict.fromkeys(group['features']))
        for r in group['records'].values():
            r['verifiedPoints']=bounds(len(r['verified']),len(r['platforms']),len(group['features']),len(group['platforms']))
    return dict(version='breadth-0.2',groups=base)


if __name__=='__main__':
    Path('results/checklist.json').write_text(json.dumps(catalogue(),sort_keys=True,indent=2)+'\n')
