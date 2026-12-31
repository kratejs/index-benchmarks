import {check,write,build,read,port} from './fixture.mjs';
import {hosted} from './host.mjs';
import {client} from './client.mjs';
import {createServer} from 'vite';
import {spawnSync} from 'node:child_process';
write('vite.config.ts',`import react from '@vitejs/plugin-react';export default {plugins:[react()]}`);
write('index.html','<html><body><div id="root"></div><script type="module" src="/src/main.tsx"></script></body></html>');
write('tsconfig.json',JSON.stringify({compilerOptions:{target:'ES2022',module:'ESNext',moduleResolution:'bundler',
 jsx:'react-jsx',noEmit:true,strict:true,skipLibCheck:true},include:['src']}));
write('src/main.tsx',`import {createRoot} from 'react-dom/client';
import {BrowserRouter} from 'react-router';
import App from './App';
createRoot(document.querySelector('#root')!).render(<BrowserRouter><App/></BrowserRouter>);`);
write('src/Recipe.tsx',"export default function Recipe(){return <p>Pear crumble</p>}");
const source=label=>`import {Component,lazy,Suspense,useState,type ReactNode} from 'react';
import {Link,Route,Routes} from 'react-router';
const Recipe=lazy(()=>import('./Recipe'));
function Unavailable():never{throw new Error('Unavailable fruit')}
class Boundary extends Component<{children:ReactNode}>{
 state={failed:false};
 static getDerivedStateFromError(){return {failed:true}}
 render(){return this.state.failed?<p>No stock</p>:this.props.children}
}
function Cart({unit}:{unit:string}){const [qty,setQty]=useState(1);
 return <button onClick={()=>setQty(qty+1)}>{qty} {unit}</button>}
export default function App(){
 return <><Link to="/recipe">Recipe</Link><Link to="/missing">Missing</Link>
 <Routes><Route path="/" element={<Cart unit="${label}"/>}/>
 <Route path="/recipe" element={<Suspense fallback={<p>Loading recipe</p>}><Recipe/></Suspense>}/>
 <Route path="/missing" element={<Boundary><Unavailable/></Boundary>}/></Routes></>
}`;
write('src/App.tsx',source('pears'));
function types() {return spawnSync('node_modules/.bin/tsc',['--noEmit'],{encoding:'utf8',timeout:30000});}
const valid=types();
if(valid.status!==0)throw Error(valid.stdout+valid.stderr);
write('src/App.tsx',source('pears').replace('unit="pears"','unit={4}'));
const invalid=types();
write('src/App.tsx',source('pears'));
check('w','Typed components','Use tsc with @types/react to accept a string prop and diagnose a number for that prop.',
  true,invalid.status!==0&&invalid.stdout.includes('TS2322'));
const server=await createServer({server:{host:'127.0.0.1',port:await port(),strictPort:true}});
await server.listen();
try {
  await client(new URL(server.resolvedUrls.local[0]).origin,async open=>{
    const page=await open();
    const button=page.getByRole('button');
    check('t','Development server','Serve and execute a TSX module on the local Vite development server.', '1 pears',await button.innerText());
    await page.evaluate(()=>window.marketToken=22);
    await button.click();
    await page.getByText('2 pears').waitFor();
    write('src/App.tsx',source('peaches'));
    await page.getByText('2 peaches').waitFor();
    check('w','Hot update protocol','Edit the cart unit and confirm the browser received it without navigation.',22,
      await page.evaluate(()=>window.marketToken));
    check('t','Hot module updates','Replace a running TSX component and observe the new label.', '2 peaches',await button.innerText());
    check('wt','React transform','Observe the official React plugin retaining component state through Fast Refresh.',
      '2 peaches',await button.innerText());
  });
} finally {await server.close();}
build('dist','vite','build');
await hosted({dir:'dist',fallback:'index.html'},async origin=>client(origin,async open=>{
  const page=await open();
  check('wt','Static hosting','Serve the built dist directory without a Vite process.', '1 peaches',await page.locator('button').innerText());
  await page.evaluate(()=>window.marketToken=8);
  let release;
  const held=new Promise(resolve=>release=resolve);
  await page.route('**/Recipe-*.js',async route=>{await held;await route.continue()});
  try {
    await page.getByRole('link',{name:'Recipe'}).click();
    await page.getByText('Loading recipe').waitFor();
  } finally {release();}
  await page.getByText('Pear crumble').waitFor();
  check('w','Suspense','Hold the lazy recipe module, observe the fallback, then release the module.', 'Pear crumble',
    await page.locator('p').innerText());
  check('w','Client routing','Navigate via the separately installed React Router without replacing the document.', '8:/recipe',
    await page.evaluate(()=>window.marketToken+':'+location.pathname));
  await page.getByRole('link',{name:'Missing'}).click();
  await page.getByText('No stock').waitFor();
  check('w','Error boundaries','Render an unavailable item that throws and verify the boundary fallback.', 'No stock',
    await page.locator('p').innerText());
}));
