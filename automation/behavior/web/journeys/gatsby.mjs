import {check,write,read,files,build} from './fixture.mjs';
import {rmSync} from 'node:fs';
import {hosted} from './host.mjs';
import {client} from './client.mjs';
process.env.GATSBY_CPU_COUNT='2';
process.env.GATSBY_DISABLE_CACHE_PERSISTENCE='1';
write('gatsby-config.js',`module.exports={
 siteMetadata:{title:'Orchard Weekly',siteUrl:'https://example.org'},
 trailingSlash:'always',plugins:[
  {resolve:'gatsby-source-filesystem',options:{name:'articles',path:__dirname+'/articles'}},
  'gatsby-transformer-remark','gatsby-plugin-sitemap'
 ]
};`);
write('articles/pear.md','---\nslug: pear\ntitle: Pear season\n---\nHarvest **before** ripening.');
write('articles/plum.md','---\nslug: plum\ntitle: Plum season\n---\nLeave on the tree.');
const layout=`import React from 'react';
export const wrapPageElement=({element})=><section><header>Orchard desk</header>{element}</section>;`;
write('gatsby-browser.js',layout);write('gatsby-ssr.js',layout);
write('src/pages/index.jsx',`import React from 'react';
import {Link,useStaticQuery,graphql} from 'gatsby';
export default function Index(){
 const data=useStaticQuery(graphql\`query Notes {allMarkdownRemark(sort:{frontmatter:{slug:ASC}}) {nodes {frontmatter {slug title}}}}\`);
 return <main><h1>Articles</h1>{data.allMarkdownRemark.nodes.map(({frontmatter:n})=>
  <Link key={n.slug} to={'/notes/'+n.slug+'/'}>{n.title}</Link>)}</main>;
}`);
write('src/pages/notes/{MarkdownRemark.frontmatter__slug}.jsx',`import React from 'react';import {graphql} from 'gatsby';
export const query=graphql\`query Note($id:String!){markdownRemark(id:{eq:$id}){html frontmatter{title}}}\`;
export default function Note({data:{markdownRemark:n}}){return <article><h1>{n.frontmatter.title}</h1><section dangerouslySetInnerHTML={{__html:n.html}}/></article>}`);
rmSync('.cache',{force:true,recursive:true});
build('public','gatsby','build');
const pear=read('public/notes/pear/index.html');
const plum=read('public/notes/plum/index.html');
const index=read('public/index.html');
const sitemap=files('public').filter(s=>/^sitemap.*\.xml$/.test(s)).map(s=>read('public/'+s)).join('');
check('t','Local content sourcing','Read links from two local Markdown files sourced through gatsby-source-filesystem.',
  true,index.includes('Pear season')&&index.includes('Plum season'));
check('w','Component data queries','Read both Markdown titles with a useStaticQuery in the index component.',
  true,index.includes('Pear season')&&index.includes('Plum season'));
check('wt','Markdown pages','Build two Markdown files and inspect the formatted article bodies.',true,
  pear.includes('<strong>before</strong>')&&plum.includes('Leave on the tree.'));
check('wt','Route generation','Generate two URLs through a filename referencing Markdown slug fields.',
  true,pear.includes('Pear season')&&plum.includes('Plum season'));
check('wt','Sitemap generation','Verify both article URLs in plugin-generated XML.',
  true,sitemap.includes('https://example.org/notes/pear/')&&sitemap.includes('https://example.org/notes/plum/'));
check('t','Permalinks','Inspect a generated link under trailingSlash always.',true,index.includes('href="/notes/pear/"'));
await hosted({dir:'public'},async origin=>client(origin,async (open,log)=>{
  const page=await open();
  await page.evaluate(()=>window.marketToken=33);
  const link=page.getByRole('link',{name:'Pear season'});
  await link.hover();
  await page.waitForFunction(()=>performance.getEntriesByType('resource').some(r=>r.name.includes('/notes/pear/page-data.json')));
  check('w','Link prefetch','Verify article data arrived before clicking an internal Gatsby Link.',
    true,log.some(r=>r.status===200&&r.path.endsWith('/notes/pear/page-data.json')));
  await link.click();
  await page.getByRole('heading',{name:'Pear season'}).waitFor();
  check('w','Client routing','Follow the article link and retain the same browser document.',33,await page.evaluate(()=>window.marketToken));
  check('wt','Static hosting','Read article markup on a static host without a Gatsby server.', 'before',await page.locator('article strong').innerText());
  check('wt','Layouts','Read a shared wrapPageElement header in generated HTML and after client navigation.',
    true,index.includes('Orchard desk')&&pear.includes('Orchard desk')&&await page.locator('header').innerText()==='Orchard desk');
  check('wt','Code splitting','Inspect distinct page template JavaScript resources for the list and the note.',true,
    log.some(r=>r.path.includes('component---src-pages-index')&&r.status===200)&&log.some(r=>r.path.includes('component---src-pages-notes')&&r.status===200));
}));
