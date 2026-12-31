// Compiled twice with a distinct in-memory image, loopback port and trial token.
import React, {useEffect, useRef, useState} from 'react';
import {AccessibilityInfo, AppRegistry, Clipboard, I18nManager, Image, ScrollView,
        Switch, TextInput, TurboModuleRegistry, View} from 'react-native';
import config from './fixture.json';

const box = {width: 34, height: 27, marginRight: 5};
const row = {flexDirection: 'row', marginBottom: 12};
const edit = {width: 115, height: 38, backgroundColor: '#ececef', marginRight: 6};
const square = backgroundColor => ({width: 32, height: 34, backgroundColor});

function App() {
  const [observed, setObserved] = useState({});
  const [enabled, setEnabled] = useState(false);
  const scroller = useRef(null);
  const mark = key => setObserved(old => old[key] ? old : {...old, [key]: true});

  useEffect(() => {
    const probe = TurboModuleRegistry.get('IndexProbe');
    if (probe && probe.product(6, 7) === 42 && probe.product(2.5, -2) === -5) mark('plugin');
    if (I18nManager.doLeftAndRightSwapInRTL === false) mark('noSwap');
    const scroll = setTimeout(() => {
      scroller.current?.scrollTo({x: 0, y: 156, animated: false});
    }, 1600);
    // The observer subscribes only to this window and waits for the matching text.
    let count = 0;
    const notify = setInterval(() => {
      AccessibilityInfo.announceForAccessibility(config.token);
      if (++count === 20) clearInterval(notify);
    }, 550);

    fetch(config.url, {
      method: 'POST', headers: {'Content-Type': 'text/plain'}, body: config.token,
    }).then(async res => {
      if (res.status === 201 && await res.text() === config.reply) mark('http');
    }).catch(() => mark('httpError'));

    // Writes only to the disposable runner, after the native host confirms opt-in.
    const copy = setTimeout(async () => {
      if (!probe?.clipboardAllowed()) return;
      try {
        const text = 'Grüße ☃ ' + config.token;
        Clipboard.setString(text);
        if (await Clipboard.getString() === text) mark('copied');
      } catch { mark('clipError'); }
    }, 750);
    return () => {clearTimeout(scroll); clearTimeout(copy); clearInterval(notify);};
  }, []);

  return <View style={{flex: 1, padding: 12, backgroundColor: '#fafafa'}}>
    <View style={row}>
      <TextInput accessible testID="first" accessibilityLabel="First field" style={edit}
        onFocus={() => mark('focus')} onBlur={() => mark('blur')}
        onChangeText={text => {if (text === '7') mark('typed');}}
        onSelectionChange={e => {
          const {start, end} = e.nativeEvent.selection;
          if (start === 1 && end === 1) mark('caret');
        }}/>
      <TextInput accessible testID="second" accessibilityLabel="Second field" style={edit}
        onFocus={() => mark('second')}/>
      <Switch testID="flag" accessibilityLabel="Allow" value={enabled}
        onValueChange={value => {setEnabled(value); if (value) mark('switched');}}/>
    </View>
    <View style={row}>
      <View accessible focusable testID="key" accessibilityLabel="Action" accessibilityRole="button"
        onKeyDown={e => {
          if (e.nativeEvent.key === '8' && e.nativeEvent.code === 'Digit8') mark('down');
        }}
        onKeyUp={e => {
          if (e.nativeEvent.key === '8' && e.nativeEvent.code === 'Digit8') mark('up');
        }} style={{...box, backgroundColor: '#646464'}}/>
      <View accessible focusable testID="ref" accessibilityLabel="Reference" accessibilityRole="link"
        style={{...box, backgroundColor: '#9d9d9d'}}/>
      <Image source={{uri: config.image}} onLoad={() => mark('loaded')}
        onError={() => mark('imageError')} style={{width: 76, height: 54, marginRight: 10}}/>
      <View style={{width: 92, height: 52, marginRight: 10}}>
        <ScrollView ref={scroller} scrollEventThrottle={16}
          onScroll={e => {if (e.nativeEvent.contentOffset.y >= 150) mark('offset');}}>
          <View style={{height: 52, backgroundColor: config.colors.top}}/>
          <View style={{height: 104, backgroundColor: '#808080'}}/>
          <View style={{height: 52, backgroundColor: config.colors.bottom}}/>
        </ScrollView>
      </View>
      <View>
        <View style={{flexDirection: 'row', direction: 'ltr', width: 64}}>
          <View style={square(config.colors.ltrA)}/><View style={square(config.colors.ltrB)}/>
        </View>
        <View style={{flexDirection: 'row', direction: 'rtl', width: 64}}>
          <View style={square(config.colors.rtlA)}/><View style={square(config.colors.rtlB)}/>
        </View>
      </View>
    </View>
    <View style={{flexDirection: 'row', flexWrap: 'wrap', width: 356}}>
      {config.indicators.map(key => (
        <View key={key} style={{...box, marginBottom: 3,
          backgroundColor: key === 'ready' || observed[key] ? config.colors[key] : '#dddddd'}}/>
      ))}
    </View>
  </View>;
}
AppRegistry.registerComponent('IndexWindow', () => App);
