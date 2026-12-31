// The machine runs the JS portion of RNW with simulated native inputs and a virtual clock.
// The actual C++/WinRT providers, Windows UI, window creation and rendering are out of scope.
const fs=require('node:fs'),path=require('node:path'),babel=require('@babel/core')
const root=path.join(__dirname,'node_modules/react-native-windows')
const rows=new Map()
function probe(name,scenario,expected,actual){
 if(!rows.has(name)) rows.set(name,{id:'react-native-windows',track:'native',name,version:'0.85.4',scenario:'RNW JavaScript only, simulated host inputs. '+scenario,expected,actual:[]})
 rows.get(name).actual.push(String(actual))
}
async function trial(){
 let clock=0, frame=null
 const requests=[],cancelled=[]
 const mocks={
  'Libraries/Utilities/Platform':{OS:'windows'},
  'Libraries/Utilities/NativeDeviceInfo':{getConstants(){return {Dimensions:{window:{width:320,height:240,scale:1,fontScale:1}}}}},
  'Libraries/Utilities/NativeAppearance':{getColorScheme(){return 'light'},addListener(){},removeListeners(){}},
  'Libraries/Performance/Systrace':{beginEvent(){},endEvent(){}},
  'Libraries/Core/Timers/NativeTiming':{createTimer(id,delay,now,repeating){requests.push([delay,repeating])},deleteTimer(id){cancelled.push(id)}},
  'Libraries/BatchedBridge/BatchedBridge':{setReactNativeMicrotasksCallback(){}},
  'Libraries/Linking/NativeIntentAndroid':{},
  'Libraries/Linking/NativeLinkingManager':{getInitialURL:async()=>'demo://first'},
  'Libraries/Animated/nodes/AnimatedProps':class {},
  'Libraries/Animated/nodes/AnimatedColor':class {},
  'src/private/featureflags/ReactNativeFeatureFlags':{},
  'src/private/animated/NativeAnimatedHelper':{shouldUseNativeDriver:cfg=>cfg.useNativeDriver},
 }
 // Transform only the selected RNW modules. Babel removes Flow annotations.
 const cache=new Map()
 function load(key){
  if(key in mocks)return Object.assign({__esModule:true,default:mocks[key]},mocks[key])
  if(cache.has(key))return cache.get(key)
  const filename=path.join(root,key+'.js')
  const code=babel.transformFileSync(filename,{presets:[require.resolve('@react-native/babel-preset')],babelrc:false,configFile:false}).code
  const mod={exports:{}}
  cache.set(key,mod.exports)
  const resolve=x=>x.startsWith('.')?load(path.posix.normalize(path.posix.join(path.posix.dirname(key),x))):require(x)
  const evaluate=new Function('require','module','exports','__DEV__','Date','requestAnimationFrame','cancelAnimationFrame',code)
  evaluate(resolve,mod,mod.exports,false,{now:()=>clock},f=>{frame=f;return 1},()=>{frame=null})
  cache.set(key,mod.exports)
  return mod.exports
 }
 const emitter=load('Libraries/EventEmitter/RCTDeviceEventEmitter').default
 const appearance=load('Libraries/Utilities/Appearance')
 const changes=[appearance.getColorScheme()]
 const listener=appearance.addChangeListener(x=>changes.push(x.colorScheme))
 emitter.emit('appearanceChanged',{colorScheme:'dark'})
 changes.push(appearance.getColorScheme())
 listener.remove()
 emitter.emit('appearanceChanged',{colorScheme:'light'})
 probe('Dark theme','Send simulated appearance events and check listener delivery, cached preference and unsubscription.','light,dark,dark',changes.join(','))
 const dimensions=load('Libraries/Utilities/Dimensions').default
 const ratio=load('Libraries/Utilities/PixelRatio').default
 const width=[]
 const sub=dimensions.addEventListener('change',x=>width.push(x.window.width))
 emitter.emit('didUpdateDimensions',{windowPhysicalPixels:{width:960,height:720,scale:1.5,fontScale:1.25}})
 sub.remove()
 probe('High DPI','Convert supplied physical-pixel metrics into a logical width, font scale and pixel count for a 32-unit item. No Windows display query.','640,1.25,48',[...width,ratio.getFontScale(),ratio.getPixelSizeForLayoutSize(32)].join(','))
 const linking=load('Libraries/Linking/Linking').default
 const urls=[await linking.getInitialURL()]
 const handle=linking.addEventListener('url',e=>urls.push(e.url))
 emitter.emit('url',{url:'demo://second'})
 handle.remove()
 emitter.emit('url',{url:'demo://third'})
 probe('Deep link handling','Read a supplied initial URI, then send two URI events around a listener removal. No OS registration or activation.','demo://first,demo://second',urls.join(','))
 const timers=load('Libraries/Core/Timers/JSTimers').default
 let once=0,repeated=0
 const a=timers.setTimeout(()=>once++,30)
 const b=timers.setInterval(()=>repeated++,20)
 timers.callTimers([b])
 timers.callTimers([a,b])
 timers.clearInterval(b)
 probe('UI timers','Check the JavaScript one-shot and interval scheduling requests, callbacks on supplied ticks and interval cancellation. No OS time measured.','true',JSON.stringify(requests)==='[[30,false],[20,true]]' && once===1 && repeated===2 && cancelled.includes(b))
 const Spring=load('Libraries/Animated/animations/SpringAnimation').default
 const spring=new Spring({toValue:1,stiffness:100,damping:10,mass:1,useNativeDriver:false})
 let finished=false,values=[]
 spring.start(0,v=>values.push(v),x=>{finished=x.finished},null,{__isNative:false})
 for(let t=0;t<250 && frame;t++){clock+=16;const cb=frame;frame=null;cb(clock)}
 probe('Animation','Drive the JavaScript spring with virtual frames and verify overshoot, completion and settlement. No Windows native animation driver.','true',finished && values[0]===0 && Math.max(...values)>1 && values.at(-1)===1)
}
;(async()=>{await trial();await trial();fs.writeFileSync(process.env.CHECKS_OUT,JSON.stringify([...rows.values()],null,2)+'\n')})()
