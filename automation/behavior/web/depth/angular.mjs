import {check,write,read,build,files,hosted,browser} from './support.mjs';
const options={browser:'src/main.ts',server:'src/main.server.ts',ssr:{entry:'src/server.ts'},outputMode:'server',
 serviceWorker:'ngsw-config.json',security:{allowedHosts:['127.0.0.1']},index:'src/index.html',tsConfig:'tsconfig.json',outputPath:'store',
 outputHashing:'all',optimization:{scripts:true,styles:true,fonts:false},inlineStyleLanguage:'scss'};
const configurations={production:{fileReplacements:[{replace:'src/store.ts',with:'src/prod.ts'}]}};
write('angular.json',JSON.stringify({version:1,cli:{analytics:false},projects:{market:{
 projectType:'application',root:'',sourceRoot:'src',architect:{build:{builder:'@angular/build:application',options,configurations}}
}}}));
write('ngsw-config.json',JSON.stringify({index:'/index.html',assetGroups:[{name:'market',installMode:'prefetch',resources:{files:['/index.html','/index.csr.html','/*.js','/fruit/pear/index.html']}}]}));
write('src/index.html','<!doctype html><html><head><base href="/"></head><body><market-app></market-app><script>window.initial=document.querySelector("h1")</script></body></html>');
write('tsconfig.json',JSON.stringify({compilerOptions:{target:'es2022',module:'preserve',moduleResolution:'bundler',
 experimentalDecorators:true,skipLibCheck:true,lib:['es2022','dom']},files:['src/main.ts','src/main.server.ts','src/server.ts']}));
write('src/store.ts',"export const label='Test shelf';");
write('src/prod.ts',"export const label='Production shelf'; export const unused='Do not display unpublished offers';");
write('src/app.ts',`import {Component,inject,signal} from '@angular/core';
import {provideClientHydration} from '@angular/platform-browser';
import {provideServiceWorker} from '@angular/service-worker';
import {Offer} from './offer';
import {RouterOutlet,provideRouter,ActivatedRoute,Routes} from '@angular/router';
import {label} from './store';
@Component({selector:'market-app',imports:[RouterOutlet],template:'<router-outlet/>'})
export class Market {}
@Component({imports:[Offer],styles:['$fruit: rgb(26,40,86); h1 { color: $fruit; }'],
template:'<h1>{{label}} {{sku}}</h1><button (click)="add()">{{qty()}}</button>@defer (hydrate on interaction) {<market-offer/>}'})
class Shelf {
 label=label;sku=inject(ActivatedRoute).snapshot.paramMap.get('sku');
 qty=signal(1);add(){this.qty.update(n=>n+1)}
}
const routes:Routes=[{path:'',component:Shelf},{path:'fruit/:sku',component:Shelf},
 {path:'live/:sku',component:Shelf},{path:'browser/:sku',component:Shelf},
 {path:'old',redirectTo:'live/pear',pathMatch:'full'}];
export const providers=[provideRouter(routes),provideClientHydration(),provideServiceWorker('ngsw-worker.js',{registrationStrategy:'registerImmediately'})];`);
write('src/offer.ts',`import {Component,signal} from '@angular/core';
@Component({selector:'market-offer',template:'<button (click)="claim()">{{offer()}}</button>'})
export class Offer {ngOnInit(){if(typeof window!=='undefined')document.body.dataset.offer='active'}offer=signal('Claim discount');claim(){this.offer.set('Discount applied')}}`);
write('src/main.ts',`import {bootstrapApplication} from '@angular/platform-browser';
import {Market,providers} from './app';bootstrapApplication(Market,{providers});`);
write('src/main.server.ts',`import {bootstrapApplication,BootstrapContext} from '@angular/platform-browser';
import {provideServerRendering,withRoutes,RenderMode} from '@angular/ssr';
import {Market,providers} from './app';
const ssr=provideServerRendering(withRoutes([
 {path:'fruit/:sku',renderMode:RenderMode.Prerender,getPrerenderParams:async()=>[{sku:'pear'},{sku:'plum'}]},
 {path:'browser/:sku',renderMode:RenderMode.Client},
 {path:'',renderMode:RenderMode.Prerender},
 {path:'**',renderMode:RenderMode.Server}
]));
export default (context:BootstrapContext)=>bootstrapApplication(Market,{providers:[...providers,ssr]},context);`);
write('src/server.ts',`import {AngularAppEngine,createRequestHandler} from '@angular/ssr';
const engine=new AngularAppEngine();
export const reqHandler=createRequestHandler(async (request:Request)=>await engine.handle(request)??new Response('missing',{status:404}));`);
build('store','ng','build','market','--configuration','production');
const dir='store/browser',all=files(dir);
const pear=read(dir+'/fruit/pear/index.html'),plum=read(dir+'/fruit/plum/index.html');
const scripts=all.filter(x=>x.endsWith('.js')).map(x=>read(dir+'/'+x)).join('');
check('t','Page generation','Enumerate two products with getPrerenderParams and compare their generated pages.',true,
 pear.includes('Production shelf pear')&&plum.includes('Production shelf plum'));
check('t','Build environments','Replace the shop label in a named production configuration.',true,
 scripts.includes('Production shelf')&&!scripts.includes('Test shelf')&&pear.includes('Production shelf'));
check('t','Tree shaking','Read the imported export and verify the unused string is absent from the browser bundle.',true,
 scripts.includes('Production shelf')&&!scripts.includes('Do not display unpublished offers'));
const {reqHandler}=await import('./store/server/server.mjs');
await hosted({dir,handler:reqHandler},async origin=>{
 const get=path=>fetch(origin+path,{redirect:'manual'});
 const pages=await Promise.all(['/live/pear','/live/fig','/browser/fig'].map(async path=>(await get(path)).text()));

 check('w','Server rendering','Render two product paths through the production Angular server.',true,
 pages[0].includes('Production shelf pear')&&pages[1].includes('Production shelf fig'));
 check('t','Server-side build','Run the generated server entry with a non-prerendered URL.',true,!all.includes('live/fig/index.html')&&pages[1].includes('Production shelf fig'));
 const old=await get('/old');
 check('w','Server-side redirects','Inspect the HTTP redirect from an old product route.',true,
 old.status>=300&&old.status<400&&new URL(old.headers.get('location'),origin).pathname==='/live/pear');
 await browser(origin,async(open,log)=>{
  const staticPage=await open('/fruit/pear/',{javaScriptEnabled:false});
  check('wt','Static HTML export','Read generated product HTML directly from the browser output with scripts disabled.', 'Production shelf pear',await staticPage.locator('h1').innerText());
  const spa=await open('/browser/fig');
  check('w','Hybrid rendering','Contrast prerendered, request-rendered and browser-rendered routes from one build.',true,
   pear.includes('Production shelf pear')&&pages[1].includes('Production shelf fig')&&!pages[2].includes('Production shelf fig')&&await spa.locator('h1').innerText()==='Production shelf fig');
  const page=await open('/live/pear');
  check('t','Sass compilation','Compute the heading color supplied by a component SCSS variable.', 'rgb(26, 40, 86)',await page.locator('h1').evaluate(h=>getComputedStyle(h).color));
  await page.locator('button').first().click();await page.getByText('2',{exact:true}).waitFor();
  check('w','Hydration','Click a server-rendered button and compare the heading node captured before application startup.',true,
   await page.evaluate(()=>window.initial===document.querySelector('h1')));
  const active=()=>page.evaluate(()=>document.body.dataset.offer==='active');
  const delayed=pages[0].includes('Claim discount')&&!await active();
  await page.getByText('Claim discount').click();await page.getByText('Discount applied').waitFor();
  check('w','Partial hydration','Observe the deferred component initialization hook only after interacting with the server-rendered offer.',true,delayed&&await active());
  const sw=JSON.parse(read(dir+'/ngsw.json'));
  check('t','Service worker builds','Look up the app entry script in the service worker file manifest.',true,
    all.includes('ngsw-worker.js')&&Object.keys(sw.hashTable).some(x=>x.startsWith('/main-')));
  const local=await open('/',{serviceWorkers:'allow'});
  await local.waitForFunction(async()=>!!navigator.serviceWorker.controller);
  await local.context().setOffline(true);
  await local.reload({waitUntil:'networkidle'});
  check('w','Service workers','Reload the cached store with the browser offline.', 'Production shelf',await local.locator('h1').innerText());
 });
});
