import { check, write, read, build, browser, hosted } from './support.mjs';
import { photo } from './photo.mjs';
photo('public/pear.png');
const options = {
  browser: 'src/main.ts',
  index: 'src/index.html',
  outputPath: 'store',
  tsConfig: 'tsconfig.json',
  polyfills: ['@angular/localize/init'],
  optimization: { scripts: true, styles: true, fonts: false },
  localize: ['en', 'fr'],
  assets: [{ glob: '*.png', input: 'public', output: '/' }],
  webWorkerTsConfig: 'tsconfig.worker.json',
};
write(
  'angular.json',
  JSON.stringify({
    version: 1,
    cli: { analytics: false },
    projects: {
      market: {
        projectType: 'application',
        root: '',
        sourceRoot: 'src',
        i18n: { sourceLocale: 'en', locales: { fr: 'src/fr.json' } },
        architect: { build: { builder: '@angular/build:application', options } },
      },
    },
  }),
);
const compilerOptions = {
  target: 'es2022',
  module: 'preserve',
  moduleResolution: 'bundler',
  experimentalDecorators: true,
  skipLibCheck: true,
};
write(
  'tsconfig.json',
  JSON.stringify({ compilerOptions: { ...compilerOptions, lib: ['es2022', 'dom'] }, files: ['src/main.ts'] }),
);
write(
  'tsconfig.worker.json',
  JSON.stringify({
    compilerOptions: { ...compilerOptions, lib: ['es2022', 'webworker'] },
    files: ['src/basket.worker.ts'],
  }),
);
write(
  'src/index.html',
  '<!doctype html><html><head><base href="/"></head><body><market-app></market-app></body></html>',
);
write('src/fr.json', JSON.stringify({ locale: 'fr', translations: { fruit: 'Panier de poires' } }));
write('src/basket.worker.ts', 'addEventListener("message",({data})=>postMessage(data.items*data.price));');
write(
  'src/main.ts',
  `import {Component,signal} from '@angular/core';import {bootstrapApplication} from '@angular/platform-browser';
import {NgOptimizedImage} from '@angular/common';
@Component({selector:'market-app',imports:[NgOptimizedImage],template:'<h1 i18n="@@fruit">Pear basket</h1><img ngSrc="pear.png" width="600" height="300" priority alt="Orchard"/><button (click)="order()">Total</button><output>{{total()}}</output>'})
class Market {
 total=signal(0);order(){const worker=new Worker(new URL('./basket.worker',import.meta.url));
 worker.onmessage=e=>{this.total.set(e.data);worker.terminate()};worker.postMessage({items:4,price:7})}
}
bootstrapApplication(Market);`,
);
build('store', 'ng', 'build', 'market');
const dir = 'store/browser';
await hosted({ dir }, (origin) =>
  browser(origin, async (open) => {
    const english = await open('/en/'),
      french = await open('/fr/');
    check(
      't',
      'Locale builds',
      'Compile a product page twice with English and French locales using @angular/localize.',
      true,
      read(dir + '/en/index.html').includes('lang="en"') &&
        read(dir + '/fr/index.html').includes('lang="fr"'),
    );
    check(
      'w',
      'Internationalization',
      'Read the source and translated template strings in two browser builds.',
      'Pear basket/Panier de poires',
      (await english.locator('h1').innerText()) + '/' + (await french.locator('h1').innerText()),
    );
    check(
      'w',
      'Image component',
      'Check the loading and fetch priority applied by NgOptimizedImage to a priority image.',
      'eager/high',
      await english.locator('img').evaluate(async (img) => {
        await img.decode();
        return img.loading + '/' + img.fetchPriority;
      }),
    );
    await french.locator('button').click();
    await french.getByText('28', { exact: true }).waitFor();
    check(
      't',
      'Web worker bundling',
      'Send a basket to a production worker module in the translated build.',
      '28',
      await french.locator('output').innerText(),
    );
  }),
);
