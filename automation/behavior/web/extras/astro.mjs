import { check, write, build, hosted, browser } from './support.mjs';
import { photo, variants } from './photo.mjs';
photo('src/photo.png');
write(
  'astro.config.mjs',
  `import {defineConfig} from 'astro/config';import icon from 'astro-icon';
export default defineConfig({site:'https://example.org',base:'/market',integrations:[icon()],
 i18n:{defaultLocale:'en',locales:['en','fr'],routing:{prefixDefaultLocale:false}}})`,
);
write(
  'src/icons/fruit.svg',
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><circle cx="10" cy="10" r="6"/></svg>',
);
write(
  'src/pages/index.astro',
  `---
import {Picture} from 'astro:assets';import image from '../photo.png';
import {getRelativeLocaleUrl} from 'astro:i18n';import {Icon} from 'astro-icon/components';
---
<html><body><h1>Orchard</h1><Icon name="fruit"/><a href={getRelativeLocaleUrl('fr','')}>Français</a>
<Picture src={image} alt="Orchard" widths={[320,640,960]} sizes="100vw" formats={['webp']}/></body></html>`,
);
write('src/pages/fr/index.astro', '<h1>Verger</h1>');
build('dist', 'astro', 'build');
import { cpSync, rmSync } from 'node:fs';
rmSync('site', { recursive: true, force: true });
cpSync('dist', 'site/market', { recursive: true });
await hosted({ dir: 'site' }, (origin) =>
  browser(origin, async (open, log) => {
    const page = await open('/market/');
    await variants(page, 'Astro Picture');
    check(
      'w',
      'Icon components',
      'Render a local SVG with the separate astro-icon integration.',
      '6',
      await page.locator('svg circle').first().getAttribute('r'),
    );
    check(
      't',
      'Public path configuration',
      'Serve the build under its base path and fetch a generated asset there.',
      true,
      log.some((x) => x.path.startsWith('/market/_astro/') && x.status === 200),
    );
    await page.locator('a').click();
    await page.getByText('Verger').waitFor();
    check(
      'w',
      'Locale-aware routing',
      'Generate a French URL with getRelativeLocaleUrl and open the localized page.',
      '/market/fr',
      new URL(page.url()).pathname.replace(/\/$/, ''),
    );
  }),
);
