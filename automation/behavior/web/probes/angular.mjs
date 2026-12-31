import {check,write,read,build,files} from './fixture.mjs';
import '@angular/compiler';
import {signal,computed,Injector,InjectionToken,inject,runInInjectionContext} from '@angular/core';
import {FormGroup,FormControl,Validators} from '@angular/forms';
const qty=signal(3),total=computed(()=>qty()*7);
const before=total();qty.set(5);
check('w','State management','Change a signal and read a dependent computed value.', '21/35',before+'/'+total());
const key=new InjectionToken('market');
const injector=Injector.create({providers:[{provide:key,useValue:'west'}]});
check('w','Dependency injection','Resolve a custom token from an Angular injection context.', 'west',runInInjectionContext(injector,()=>inject(key)));
const form=new FormGroup({name:new FormControl('',Validators.required),qty:new FormControl(0,Validators.min(1))});
const invalid=form.invalid;
form.patchValue({name:'pear',qty:3});
check('w','Form handling','Patch two controls and inspect the grouped values.', 'pear:3',form.value.name+':'+form.value.qty);
check('w','Client-side validation','Compare invalid blank form with valid completed form.', 'true/true',invalid+'/'+form.valid);
write('angular.json', JSON.stringify({version:1,cli:{analytics:false},projects:{market:{
  projectType:'application',root:'',sourceRoot:'src',architect:{build:{builder:'@angular/build:application',
    options:{browser:'src/main.ts',index:'src/index.html',tsConfig:'tsconfig.json',outputPath:'store',
      sourceMap:true,outputHashing:'all',subresourceIntegrity:true,optimization:{scripts:true,styles:true,fonts:false},
      assets:[{glob:'*.txt',input:'public',output:'assets'}]}
  }}
}}}));
write('src/index.html','<!doctype html><html><head><base href="/"></head><body><market-app></market-app></body></html>');
write('public/order.txt','order-22');
write('tsconfig.json',JSON.stringify({compilerOptions:{target:'es2022',module:'preserve',moduleResolution:'bundler',
  experimentalDecorators:true,skipLibCheck:true,lib:['es2022','dom']},files:['src/main.ts']}));
write('src/main.ts',`import {Component} from '@angular/core';
import {bootstrapApplication} from '@angular/platform-browser';
@Component({selector:'market-app',template:'<h1>{{name}}</h1>',styles:['h1 {color: navy;}']})
class Market {name:string='Orchard stock'}
bootstrapApplication(Market);`);
build('store','ng','build','market');
const all=files('store/browser');
const main=all.find(x=>/^main.*\.js$/.test(x));
const js=read('store/browser/'+main);
const index=read('store/browser/index.html');
check('t','Build CLI','Build an application through ng build and read its browser entry.',true,index.includes(main));
check('t','Production bundling','Inspect an optimised application bundle for the compiled component.',true,js.includes('Orchard stock')&&js.includes('market-app'));
check('t','Custom output directory','Check the configured store/browser folder for the generated index.',true,all.includes('index.html'));
check('t','TypeScript compilation','Read the compiled class field in the bundle without its type annotation.',true,js.includes('Orchard stock')&&!js.includes('name:string'));
check('t','Asset fingerprints','Verify a hashed JavaScript filename in the entry HTML.',true,/^main-[\w-]+\.js$/.test(main)&&index.includes(main));
check('t','Source maps','Inspect the source map for the original TypeScript entry.',true,JSON.parse(read('store/browser/'+main+'.map')).sources.some(x=>x.endsWith('src/main.ts')));
check('t','Subresource integrity','Verify the generated script carries a SHA integrity attribute.',true,/<script[^>]*integrity="sha(?:256|384|512)-/.test(index));
check('t','Asset pipeline','Read the public text asset from its configured output path.', 'order-22',read('store/browser/assets/order.txt'));
