import {check,build,write,read} from './fixture.mjs';
import {shop} from './browser.mjs';
write('vite.config.ts',`import {qwikVite} from '@builder.io/qwik/optimizer';
import {qwikCity} from '@builder.io/qwik-city/vite';
import {staticAdapter} from '@builder.io/qwik-city/adapters/static/vite';
export default ({isSsrBuild})=>({
  plugins:[qwikCity(),qwikVite(),isSsrBuild&&staticAdapter({origin:'https://example.org',maxWorkers:1})],
  build:isSsrBuild?{ssr:true,rollupOptions:{input:['src/entry.ssr.tsx','@qwik-city-plan']}}:{}
})`);
write('tsconfig.json','{"compilerOptions":{"jsx":"react-jsx","jsxImportSource":"@builder.io/qwik","module":"ESNext","target":"ES2022"}}');
const render=`import {renderToStream} from '@builder.io/qwik/server';
import Root from './root';export default opts=>renderToStream(<Root/>,opts);`;
write('src/root.tsx',`import {component$} from '@builder.io/qwik';import {QwikCityProvider,RouterOutlet} from '@builder.io/qwik-city';
export default component$(()=><QwikCityProvider><head><title>Market</title></head><body><p>Market</p><RouterOutlet/></body></QwikCityProvider>);`);
write('src/routes/index.tsx',`import {component$} from '@builder.io/qwik';export default component$(()=><article><h1>Pear season</h1>Pick pears before they soften.</article>);`);
write('src/routes/[sku]/index.tsx',`import {component$,useSignal,useStylesScoped$} from '@builder.io/qwik';
import {routeLoader$} from '@builder.io/qwik-city';
export const onStaticGenerate=()=>({params:[{sku:'pear'},{sku:'plum'}]});
export const useProduct=routeLoader$(({params})=>({title:params.sku==='pear'?'Pear box':'Plum box',minimum:1}));
export default component$(()=>{
 const item=useProduct();
 const n=useSignal(item.value.minimum);
 useStylesScoped$('h1, p {color:rgb(30,40,50)}');
 return <main><p>Product</p><h1>{item.value.title}</h1><span id="qty">{n.value}</span>
 <button onClick$={()=>n.value++}>Add pear</button></main>
});`);
write('src/entry.ssr.tsx',render);
build('dist','vite','build');
build('server','vite','build','--ssr');
await shop('dist',async ({initial,counts,same})=>{
  check('w','State management','Update a useSignal twice in Chromium with default preloading.', '1,2,3:true',
    [initial,...counts].join(',')+':'+same);
},{variant:'default-preload'});
write('src/entry.ssr.tsx',render.replace('<Root/>,opts','<Root/>,{...opts,preloader:false}'));
build('dist','vite','build');
build('server','vite','build','--ssr');
await shop('dist',async ({page,initial,heading,counts,same,text,report})=>{
  const html=read('dist/pear/index.html');
  check('w','File-based pages','Request /pear/ from routes/[sku]/index.tsx with scripts disabled.','Pear box',heading);
  check('wt','Static HTML export','Generate HTML for the article and product with the static adapter.',true,
    text.includes('Pick pears before they soften.')&&html.includes('Pear box'));
  check('w','Static hosting','Serve a generated product page and use its cart on a file-only host.', '1,2,3',[initial,...counts].join(','));
  check('w','Page data loading','Read routeLoader$ product data before any browser scripts run.','Pear box:1',heading+':'+initial);
  check('w','Resumability','Resume the serialized minimum quantity on the first click without replacing the heading.',true,
    html.includes('qwik/json')&&initial==='1'&&counts[0]==='2'&&same);
  check('wt','Route generation','Build both sets of parameters supplied by onStaticGenerate.',true,
    heading==='Pear box'&&read('dist/plum/index.html').includes('Plum box'));
  check('t','Vite integration','Build both client and static generation entries with the Qwik Vite plugins.',true,
    read('dist/q-manifest.json').includes('symbols')&&html.includes('q:render="static-ssr"'));
  check('w','Scoped styles','Compare a paragraph in the scoped component to an unscoped paragraph in its parent.',
    true,await page.evaluate(()=>getComputedStyle(document.querySelector('main p')).color==='rgb(30, 40, 50)'&&getComputedStyle(document.querySelector('body > p')).color!=='rgb(30, 40, 50)'));
  const handler=(await page.locator('button').getAttribute('on:click')).split('#')[0];
  const phases=report.scriptResponses.filter(r=>r.phase!=='article'&&r.path.endsWith('/'+handler)).map(r=>r.phase);
  check('wt','Lazy chunks','With the preloader disabled, correlate the button’s handler URL with script requests at load and on each click.',
    'click-1',phases.join(','));
  check('t','Sitemap generation','Read the static adapter’s sitemap for the product.',true,read('dist/sitemap.xml').includes('https://example.org/pear'));
},{variant:'no-preload'});
