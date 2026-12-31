import {check,write,build,files,read} from './fixture.mjs';
import {hosted} from './host.mjs';
import {client} from './client.mjs';
write('angular.json',JSON.stringify({version:1,cli:{analytics:false},projects:{market:{
  projectType:'application',root:'',sourceRoot:'src',architect:{build:{builder:'@angular/build:application',
    options:{browser:'src/main.ts',index:'src/index.html',tsConfig:'tsconfig.json',outputPath:'store',
      outputHashing:'all',optimization:{scripts:true,styles:true,fonts:false},
      assets:[{glob:'*.json',input:'public',output:'assets'}]}
  }}
}}}));
write('src/index.html','<!doctype html><html><head><base href="/"></head><body><market-app></market-app></body></html>');
write('public/stock.json','{"count":4}');
write('tsconfig.json',JSON.stringify({compilerOptions:{target:'es2022',module:'preserve',moduleResolution:'bundler',
  experimentalDecorators:true,skipLibCheck:true,lib:['es2022','dom']},files:['src/main.ts']}));
write('src/main.ts',`import {Component,inject} from '@angular/core';
import {bootstrapApplication} from '@angular/platform-browser';
import {provideRouter,RouterOutlet,RouterLink,Routes} from '@angular/router';
import {HttpClient,provideHttpClient,withInterceptors} from '@angular/common/http';
@Component({selector:'market-app',imports:[RouterOutlet,RouterLink],
template:'<a routerLink="/shop/pear">View pear</a><a routerLink="/closed">Closed shop</a><p>Market</p><router-outlet/>'})
class Market {}
@Component({template:'<h1>Store home</h1>'}) class Home {}
@Component({imports:[RouterOutlet],template:'<section>Products<router-outlet/></section>'}) class Shelf {}
@Component({template:'<h1>Missing product</h1>'}) class Missing {}
const routes:Routes=[
 {path:'',component:Home},
 {path:'closed',component:Home,canActivate:[()=>{document.body.dataset.blocked='true';return false}]},
 {path:'shop',component:Shelf,children:[
 {path:':id',title:'Product stock',loadComponent:()=>import('./item').then(m=>m.Item),
 resolve:{stock:()=>inject(HttpClient).get('/assets/stock.json')}}]},
 {path:'**',component:Missing}];
bootstrapApplication(Market,{providers:[provideRouter(routes),
 provideHttpClient(withInterceptors([(req,next)=>next(req.clone({setHeaders:{'X-Store':'orchard'}}))]))]});`);
write('src/item.ts',`import {Component,inject} from '@angular/core';import {ActivatedRoute} from '@angular/router';
import {Offer} from './offer';
@Component({imports:[Offer],styles:['p {color:rgb(10,30,50)}'],
template:'<h1>{{sku}}</h1><p>In stock {{stock}}</p>@defer (on interaction) { <market-offer/> } @placeholder { <button>Show offer</button> }'})
export class Item {
 route=inject(ActivatedRoute).snapshot;
 sku=this.route.paramMap.get('id');
 stock=this.route.data['stock'].count;
}`);
write('src/offer.ts',`import {Component} from '@angular/core';
@Component({selector:'market-offer',template:'<b>Buy two pears</b>'}) export class Offer {}`);
build('store','ng','build','market');
const dir='store/browser';
const fileWith=text=>files(dir).find(f=>f.endsWith('.js')&&read(dir+'/'+f).includes(text));
await hosted({dir,fallback:'index.html'},async origin=>client(origin,async (open,log)=>{
  const page=await open();
  await page.evaluate(()=>window.marketToken=42);
  const item=fileWith('In stock'), offer=fileWith('Buy two pears');
  const loaded=f=>log.some(r=>r.path==='/'+f&&r.status===200);
  const early=loaded(item);
  await page.getByRole('link',{name:'View pear'}).click();
  await page.getByRole('heading',{name:'pear',exact:true}).waitFor();
  check('w','Client routing','Navigate via RouterLink and preserve the current JavaScript document.',
    '42:/shop/pear',await page.evaluate(()=>window.marketToken+':'+location.pathname));
  check('w','Route parameters','Read the product ID via ActivatedRoute.', 'pear',await page.locator('h1').innerText());
  check('w','Nested routes','Render a product inside its parent outlet.', 'pear',await page.locator('section h1').innerText());
  check('w','Metadata generation','Check the product route title.', 'Product stock',await page.title());
  check('w','Page data loading','Read stock supplied by an Angular route resolver.', 'In stock 4',await page.locator('section p').innerText());
  check('w','HTTP client','Fetch the stock file with HttpClient and render its value.',true,
    loaded('assets/stock.json')&&await page.locator('section p').innerText()==='In stock 4');
  check('w','HTTP interceptors','Add a store header in an Angular HTTP interceptor.',
    'orchard',log.find(r=>r.path==='/assets/stock.json')?.headers['x-store']);
  check('w','Scoped styles','Compare the item paragraph with an outer paragraph.',true,await page.evaluate(()=>{
    const scoped=getComputedStyle(document.querySelector('section p')).color;
    return scoped==='rgb(10, 30, 50)'&&getComputedStyle(document.querySelector('p')).color!==scoped;
  }));
  check('wt','Lazy chunks','Match the product chunk to a request made only after visiting its route.',
    true,!early&&loaded(item));
  const before=loaded(offer);
  const label=await page.locator('button').innerText();
  await page.locator('button').click();
  await page.getByText('Buy two pears').waitFor();
  check('w','Loading states','Expose a placeholder before activating a deferred template block.',
    'Show offer/Buy two pears',label+'/'+await page.locator('b').innerText());
  check('wt','Code splitting','Request the deferred offer component only after its placeholder is clicked.',true,
    !before&&loaded(offer)&&offer!==item);
  await page.getByRole('link',{name:'Closed shop'}).click();
  await page.waitForFunction(()=>document.body.dataset.blocked==='true');
  check('w','Route guards','Attempt to enter a route blocked by canActivate.', '/shop/pear',new URL(page.url()).pathname);
  const direct=await open('/shop/pear');
  check('w','Static hosting','Open a nested client route from a static host configured with an index fallback.',
    'In stock 4',await direct.locator('section p').innerText());
  const missing=await open('/unknown');
  check('w','Custom error pages','Open an unknown URL and render the wildcard route.', 'Missing product',await missing.locator('h1').innerText());
}));
