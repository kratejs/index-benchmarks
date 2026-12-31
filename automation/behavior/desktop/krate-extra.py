"""Additional Krate SDK and in-memory renderer checks. A temporary extraction is used.
Only the renderer integration harness receives a test module and a file chooser.
Production code is untouched. No native Windows or GPUI launcher is started.
"""
from pathlib import Path
import json,os,re,subprocess,tempfile

SHA='63d9ea1117201055b5e7b4374b80e627dddd43f1'
cpu='krate-native-cpu'
gpu='krate-native-gpui'
web='krate-webview'
native=[cpu,gpu]
all_profiles=native+[web]
tests={}
rows=[]
def register(task,profiles,name,scope,negative=False):
    message=('Confirmed limitation. ' if negative else '')+scope
    for profile in profiles:
        row=dict(id=profile,track='native',name=name,version=SHA[:10],scenario=message,expected='assertions passed',actual=[])
        tests.setdefault(task,[]).append(row)
        rows.append(row)
def shared(task,profiles,name,scope,negative=False):
    register(task,profiles,name,'Shared Krate component without OS windows. '+scope,negative)
shared(('krate-native','it','check::native_plugins_belong_to_the_go_version'),all_profiles,'Plugin API','Use native.plugins on a sample project and check the Rust validator returns KR7256 and recommends host code.',True)
shared(('krate-shell','it','binary::workers_run_beside_the_app'),native,'Background tasks','Launch a Node host worker in loopback mode. Send two jobs and inspect the worker arguments, restricted permissions and exit status.')
shared(('krate-shell','lib','sdk::app::tests::files_are_told_from_flags_links_and_folders'),native,'File associations','Identify a local file passed as a launch argument, collapsing duplicate path representations. No OS installation tested.')
shared(('krate-shell','lib','sdk::app::tests::files_are_told_from_flags_links_and_folders'),native,'Deep link handling','Detect a custom scheme and separate URL arguments from ordinary files. No OS registration tested.')
shared(('krate-native-platform','lib','screen::tests::displays_as_pages_see_them'),all_profiles,'Display information','Serialize a simulated display and inspect its work-area coordinates and refresh rate. No physical monitor query.')
shared(('krate-native-platform','lib','login::tests::an_autostart_entry'),all_profiles,'Launch at login','Generate a Linux autostart entry with quoted arguments and check handling of disabled entries. No login settings changed.')
shared(('go','test','TestSecretNotForwardedAcrossHosts'),all_profiles,'HTTP client','Run the Go SDK HTTP client against two loopback servers. Check a synthetic API header survives same-host redirects only.')
register(('krate-soft','lib','apple::places::tests::pixels_and_points'),[cpu],'High DPI','Check coordinate conversion for a 2× macOS display in the CPU backend. No physical display or text quality tested.')
def renderer(test,name,scope,negative=False,profiles=native):
    register(('krate-native-renderer','it',test),profiles,name,'Shared native renderer in memory, no GPUI launch. '+scope,negative)
renderer('system::the_system_shows_the_menus','Native menus','Send app and popup menus to a simulated system menu handler. No OS menu displayed.',profiles=[cpu])
renderer('system::the_system_shows_the_messages','Native dialogs','Confirm system message, alert and confirmation handling with simulated user responses.')
renderer('pages::an_offscreen_window_is_only_for_pictures','Headless testing','Capture a 50×40 offscreen window and verify it was never shown. No CLI test driver launched.',profiles=[cpu])
renderer('desktop_fixture::image','Images','Display a 1×1 inline PNG scaled to 64×64 pixels. Inspect a pixel within the displayed image.')
renderer('desktop_fixture::download','Downloads','Activate a local data-URL download link and inspect the saved text in a temporary file chosen by the harness.')
for id,name,description in [
 ('camera','Camera and microphone','Check that page scripts lack a callable getUserMedia API.'),
 ('screen','Screen capture','Check that page scripts lack a callable getDisplayMedia API.'),
 ('canvas','Canvas rendering','Attempt to obtain 2D, WebGL, WebGL 2 and WebGPU contexts. Check none is available.'),
 ('playback','Media playback','Check that audio and video play calls reject with NotSupportedError and Web Audio has no AudioContext constructor.'),
 ('remote','Remote web content','Read an app route, then attempt a fetch from a different origin on loopback. Check the promise rejects before any connection is accepted.'),
 ('printing','Printing','Ask the desktop service to print a page. Expect an Unsupported result.'),
 ('pdf','PDF export','Ask the desktop service for a PDF. Expect an Unsupported result.')]:
    renderer('desktop_fixture::'+id,name,description,True)

def trials(source,root):
    harness=source/'crates/krate-native-renderer/tests/it'
    with (harness/'main.rs').open('a') as file:
        file.write('\nmod desktop_fixture;\n')
    (harness/'desktop_fixture.rs').write_text(Path(__file__).with_name('krate-renderer.rs').read_text())
    paper=harness/'paper.rs'
    original=paper.read_text()
    old='choose_download: Arc::new(|_| Box::pin(async { None })),'
    if original.count(old)!=1: raise ValueError('unexpected chooser')
    paper.write_text(original.replace(old,'choose_download: Arc::new(|_| Box::pin(async { std::env::var_os("SAMPLE_DOWNLOAD").map(Into::into) })),'))
    env=dict(os.environ,CARGO_TARGET_DIR=str(root/'target'),CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0',CARGO_TERM_COLOR='never',KRATE_NATIVE_GUI='0',GOTELEMETRY='off')
    for crate,suite,test in tests:
        is_go=crate=='go'
        args=(['go','test','-mod=readonly','-count=1','-v','-run','^'+test+'$','./sdk/net'] if is_go else
              ['cargo','test','--locked','-j3','-p',crate]+(['--lib'] if suite=='lib' else ['--test',suite])+['--','--exact',test])
        directory=source/'packages/native' if is_go else source
        for i in (1,2):
            print(test,i,flush=True)
            run=subprocess.run(args,cwd=directory,env=dict(env,SAMPLE_DOWNLOAD=str(root/f'file{i}.txt')),timeout=1200,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            ok=(re.search(r'^--- PASS: '+re.escape(test)+r' ',run.stdout,re.M) if is_go else re.search(r'^test result: ok\. 1 passed; 0 failed;',run.stdout,re.M))
            result='assertions passed' if ok and run.returncode==0 else 'failed' if run.returncode else 'did not execute'
            print(run.stdout[-140 if ok else -1200:],flush=True)
            for row in tests[(crate,suite,test)]:
                row['actual'].append(result)
    Path(os.environ['CHECKS_OUT']).write_text(json.dumps(rows,indent=2)+'\n')
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    source=root/'source'
    source.mkdir()
    if 'KRATE_SOURCE_ARCHIVE' in os.environ:
        archive=Path(os.environ['KRATE_SOURCE_ARCHIVE']).resolve()
        with archive.open('rb') as file:
            if subprocess.check_output(['git','get-tar-commit-id'],stdin=file,text=True).strip()!=SHA:
                raise ValueError('unexpected archive')
        subprocess.run(['tar','-xf',archive,'-C',source],check=True)
    else:
        for args in (['init','-q'],['fetch','--depth=1','https://github.com/kratejs/krate.git',SHA],['checkout','-q','--detach','FETCH_HEAD']):
            subprocess.run(['git',*args],cwd=source,check=True)
    trials(source,root)
