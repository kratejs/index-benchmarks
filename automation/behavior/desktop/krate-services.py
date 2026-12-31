"""Run selected Krate Linux desktop service tests on private, simulated D-Bus services.
Run only on a clean GitHub-hosted Ubuntu runner with dbus-run-session and gnome-keyring.
The SDK credential test creates its own ephemeral login keyring with synthetic data.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if sys.platform!='linux' or os.environ.get('GITHUB_ACTIONS')!='true':
    raise RuntimeError('Requires isolated Linux CI')
SHA='63d9ea1117201055b5e7b4374b80e627dddd43f1'
CPU='krate-native-cpu'
WEB='krate-webview'
both=(CPU,WEB)
cases=[
 ('linux::notify::tests::services_show_notifications_and_tell_of_clicks',both,'Notifications','Verify requests and click callbacks with simulated notification services. No user alerts displayed.'),
 ('linux::power::tests::services_of_the_system_and_the_session',both,'Power management','Inspect simulated idle and lock state, acquire and release a sleep inhibitor and listen for service events. No system sleep requested.'),
 ('linux::theme::tests::the_portal_tells_of_the_theme',(WEB,),'Dark theme','Read a simulated dark preference through the desktop portal and process a preference change.'),
 ('linux::tray::tests::a_desktop_shows_the_icon',(CPU,),'System tray','Use a simulated StatusNotifierWatcher to check tray registration, icon data, tooltip and activation.'),
 ('linux::shortcut::tests::the_portal_takes_shortcuts',(CPU,),'Global shortcuts','Request a shortcut from a simulated desktop portal and check its activation.'),
 ('sdk::secrets_are_kept_by_the_system',both,'Credential storage','Use an isolated Linux Secret Service and temporary keyring to set, retrieve and delete synthetic SDK entries.'),
]
output=Path(os.environ['CHECKS_OUT']).resolve()
rows=[]
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    source=root/'source'
    source.mkdir()
    for args in (['init','-q'],['fetch','--depth=1','https://github.com/kratejs/krate.git',SHA],['checkout','-q','--detach','FETCH_HEAD']):
        subprocess.run(['git',*args],cwd=source,check=True)
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()!=SHA: raise ValueError('wrong git revision')
    binaries={}
    for crate,params in [('krate-native-platform',['--lib']),('krate-shell',['--test','it'])]:
        out=subprocess.check_output(['cargo','test','--locked','--no-run','--message-format=json','-j3','-p',crate,*params],
            cwd=source,env=dict(os.environ,CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0'),text=True)
        binary,=[f['executable'] for f in map(json.loads,out.splitlines()) if f.get('executable') and f['target']['name'] in ('krate_native_platform','it')]
        binaries[crate]=binary
    for test,profiles,name,detail in cases:
        actual=[]
        for trial in (1,2):
            home=root/(test.split('::')[-1]+str(trial))
            home.mkdir(mode=0o700)
            env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'config'),XDG_DATA_HOME=str(home/'data'),
                     XDG_RUNTIME_DIR=str(home),XDG_CACHE_HOME=str(home/'cache'),KRATE_NATIVE_GUI='0')
            for key in ('DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS','GNOME_KEYRING_CONTROL','GNOME_KEYRING_PID'):
                env.pop(key,None)
            args=['timeout','60s','dbus-run-session']
            if name=='Credential storage':
                env['KRATE_TEST_SECRETS']='1'
                args+=['--','bash','-ec','echo test | gnome-keyring-daemon --unlock --components=secrets >/dev/null; exec "$@"','run-test',binaries['krate-shell']]
            else:
                env['KRATE_TEST_BUS']='1'
                args+=['--config-file=crates/krate-native-platform/tests/session-bus.conf','--',binaries['krate-native-platform']]
            p=subprocess.run([*args,'--exact','--nocapture',test],cwd=source,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            print(name,trial,p.stdout[-800:],flush=True)
            observed='assertions passed' if p.returncode==0 and 'skipped:' not in p.stdout and re.search(r'^test result: ok\. 1 passed; 0 failed;',p.stdout,re.M) else 'failed' if p.returncode else 'skipped'
            actual.append(observed)
        for profile in profiles:
            rows.append(dict(id=profile,track='native',name=name,version=SHA[:10],
                scenario='Shared Krate Linux component on a private session bus. '+detail,expected='assertions passed',actual=actual))
        output.write_text(json.dumps(rows,indent=2)+'\n')
