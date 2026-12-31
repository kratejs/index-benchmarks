import {check,write,read,build,files,browser,hosted} from './support.mjs';
import {rmSync} from 'node:fs';
process.env.GATSBY_CPU_COUNT='2';
process.env.GATSBY_DISABLE_CACHE_PERSISTENCE='1';
write('gatsby-config.js',`module.exports={
 siteMetadata:{title:'Orchard market',siteUrl:'https://example.org',description:'Pear season'},
 graphqlTypegen:{generateOnBuild:true},trailingSlash:'always',
 plugins:[{resolve:'gatsby-source-filesystem',options:{name:'pages',path:__dirname+'/src/pages'}},'gatsby-plugin-mdx','gatsby-plugin-sass',
  {resolve:'gatsby-plugin-feed',options:{feeds:[{output:'/fruit.xml',title:'Fruit news',
   query:'{site{siteMetadata{title siteUrl}}}',
   serialize:({query:{site}})=>[{title:site.siteMetadata.title,url:site.siteMetadata.siteUrl+'/guide/',date:new Date('2026-06-01')}]}]}},
  {resolve:'gatsby-plugin-manifest',options:{name:'Orchard market',short_name:'Orchard',start_url:'/',display:'standalone',icons:[]}},
  {resolve:'gatsby-plugin-offline',options:{precachePages:['/']}}
 ]};`);
write('gatsby-node.js',`const path=require('node:path');
exports.createSchemaCustomization=({actions})=>actions.createTypes('type Query { shelf: String! }');
exports.createResolvers=({createResolvers})=>createResolvers({Query:{shelf:{type:'String!',resolve:()=> 'Fruit shelf'}}});
exports.onCreateWebpackConfig=({actions,plugins})=>actions.setWebpackConfig({plugins:[plugins.define({__SHOP__:JSON.stringify('Valley orchard')})]});
exports.createPages=({actions})=>{for(const sku of ['pear','plum'])actions.createPage({path:'/item/'+sku+'/',
 component:path.resolve('./src/product.jsx'),context:{sku}})};`);
write('src/product.jsx',`import React from 'react';export default function Product({pageContext}){return <h1>{pageContext.sku}</h1>}`);
write('src/pages/index.jsx',`import React from 'react';import {graphql, Script} from 'gatsby';import '../style.scss';
export const query=graphql\`query StockLabel {shelf}\`;
export default function Index({data}){return <main><h1>{data.shelf}</h1><p>{__SHOP__}</p>
 <Script src="/price.js" strategy="post-hydrate"/></main>}`);
write('src/style.scss','$space:19px; h1{padding-left:$space}');
write('static/price.js',"document.body.dataset.price='7'");
write('src/pages/guide.mdx',`# Pear season

<strong>Harvest carefully</strong>`);
write('src/pages/catalogue/[sku].jsx',`import React from 'react';export default function Product({params}){return <h1>{params.sku}</h1>}`);
rmSync('.cache',{force:true,recursive:true});
build('public','gatsby','build');
const all=files('public'),index=read('public/index.html'),guide=read('public/guide/index.html');
check('t','File-based pages','Resolve the generated page path from src/pages/guide.mdx.',true,guide.includes('Pear season'));
check('wt','MDX pages','Render Markdown and JSX from a page built by gatsby-plugin-mdx.',true,
 guide.includes('Pear season')&&guide.includes('<strong>Harvest carefully</strong>'));
check('t','Programmatic pages','Use createPage and two page contexts to generate product HTML.',true,
 ['pear','plum'].every(key=>read('public/item/'+key+'/index.html').includes('<h1>'+key+'</h1>')));
check('t','GraphQL schema customization','Define and resolve a custom Query field in the rendered home page.',true,index.includes('Fruit shelf'));
check('t','Webpack integration','Read the value injected by onCreateWebpackConfig into the page component.',true,index.includes('Valley orchard'));
check('t','GraphQL type generation','Enable generateOnBuild and find the custom field in generated query declarations.',true,
 files('src').some(f=>f.endsWith('.d.ts')&&read('src/'+f).includes('StockLabelQuery')&&read('src/'+f).includes('shelf')));
check('t','RSS feeds','Check the article URL and publication title in plugin-generated XML.',true,
 read('public/fruit.xml').includes('https://example.org/guide/')&&read('public/fruit.xml').includes('Orchard market'));
check('t','Web app manifest','Generate a linked web manifest using gatsby-plugin-manifest.',true,
 all.some(f=>f.endsWith('.webmanifest')&&JSON.parse(read('public/'+f)).short_name==='Orchard'&&index.includes(f)));
// Gatsby registers its worker only on HTTPS or the literal localhost hostname.
await hosted({dir:'public',fallback:'catalogue/[sku]/index.html'},origin=>browser(origin.replace('127.0.0.1','localhost'),async open=>{
 const page=await open('/',{serviceWorkers:'allow'});
 await page.waitForFunction(()=>document.body.dataset.price==='7');
 check('w','Script loading','Run the local Script component using the post-hydrate strategy.', '7',await page.evaluate(()=>document.body.dataset.price));
 check('t','Sass compilation','Inspect a Sass variable compiled with gatsby-plugin-sass.', '19px',await page.locator('h1').evaluate(h=>getComputedStyle(h).paddingLeft));
 const item=await open('/catalogue/pear/');
 check('w','Route parameters','Read a path parameter from a client-only bracket route.', 'pear',await item.locator('h1').innerText());
 check('w','Client-only routes','Use a shared client route fallback without a generated file for that product.',true,
 !all.includes('catalogue/pear/index.html')&&await item.locator('h1').innerText()==='pear');
 await page.waitForFunction(()=>!!navigator.serviceWorker.controller);
 await page.reload({waitUntil:'networkidle'});await page.locator('h1').waitFor();
 await page.context().setOffline(true);await page.reload({waitUntil:'networkidle'});
 check('wt','Service workers','Precache the home page with gatsby-plugin-offline, visit it under worker control and reload offline.', 'Fruit shelf',await page.locator('h1').innerText());
}));
