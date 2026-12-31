import { check, write, build, hosted, browser } from './support.mjs';
import { photo, variants } from './photo.mjs';
import { rmSync, cpSync } from 'node:fs';
photo('src/images/pear.png');
write(
  'gatsby-config.js',
  `module.exports={pathPrefix:'/fruit',plugins:[
 {resolve:'gatsby-source-filesystem',options:{name:'images',path:__dirname+'/src/images'}},
 'gatsby-plugin-sharp','gatsby-transformer-sharp','gatsby-plugin-image'
]};`,
);
write(
  'src/pages/index.jsx',
  `import React from 'react';import {StaticImage} from 'gatsby-plugin-image';
export default function Index(){return <main><h1>Fruit guide</h1>
 <StaticImage src="../images/pear.png" layout="fullWidth" breakpoints={[300,600,900]} formats={['auto','webp']} alt="Orchard"/>
</main>}`,
);
rmSync('.cache', { recursive: true, force: true });
rmSync('site', { recursive: true, force: true });
build('public', 'gatsby', 'build', '--prefix-paths');
cpSync('public', 'site/fruit', { recursive: true });
await hosted({ dir: 'site' }, (origin) =>
  browser(origin, async (open, log) => {
    const page = await open('/fruit/');
    await page.locator('img[alt=Orchard]').waitFor();
    await variants(page, 'gatsby-plugin-image with Sharp', { processed: true });
    check(
      't',
      'Public path configuration',
      'Generate an application at /fruit using --prefix-paths and inspect its module requests.',
      true,
      log.some((x) => x.path.startsWith('/fruit/') && x.path.endsWith('.js') && x.status === 200) &&
        (await page.locator('h1').innerText()) === 'Fruit guide',
    );
  }),
);
