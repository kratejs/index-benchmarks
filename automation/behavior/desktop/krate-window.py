"""Run the upstream GPUI or AT-SPI integration harness twice on disposable CI runners.

The Windows suite drives the runner's pointer, keyboard and clipboard.
The Linux suite uses its own X display, D-Bus and AT-SPI registry.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REV = '63d9ea1117201055b5e7b4374b80e627dddd43f1'
GPUI = {
    'Windows GPUI backend': 'Present a page through GPUI, check red and green pixels on the screen, then close and destroy the window.',
    'Clipboard access': 'Round-trip UTF-8 text, HTML and PNG on the Windows clipboard and check a delayed bitmap. The test uses the toolkit directly.',
    'IME composition': 'Send Windows IME reconversion requests with mixed Unicode text and check the selected range. This covers reconversion only.',
    'Drag and drop': 'Send and accept a file offer with Windows OLE. The fixture controls both the source and destination.',
    'Window management': 'Check title-bar and resize hit tests, resize to 420×260, verify pixels, maximize, restore and toggle fullscreen.',
}
AT_SPI = {
    'Screen reader support': 'On Linux Xvfb use the upstream AT-SPI reader to inspect a page, menu and dialog through a private registry. No end-user screen reader was tested.',
}
WINDOWS = sys.platform == 'win32'
if (sys.platform not in ('linux', 'win32') or
        os.environ.get('GITHUB_ACTIONS') != 'true' or
        os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
        os.environ.get('RUNNER_ARCH') != 'X64'):
    raise RuntimeError('Use a disposable x64 GitHub-hosted Windows or Linux runner')
dest = Path(os.environ['CHECKS_OUT']).resolve()
env = dict(os.environ, CARGO_INCREMENTAL='0', CARGO_PROFILE_DEV_DEBUG='0', CARGO_NET_RETRY='10')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
    source = Path(root) / 'krate'
    source.mkdir()
    for args in (['init','-q'], ['fetch','--depth=1','https://github.com/kratejs/krate.git',REV],
                 ['-c','core.longpaths=true','checkout','--quiet','--detach','FETCH_HEAD']):
        subprocess.run(['git',*args],cwd=source,check=True)
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip() != REV:
        raise RuntimeError('Unexpected Krate source revision')
    features = ['--features','gpui'] if WINDOWS else []
    build = subprocess.check_output(['cargo','test','--locked','-j3','-p','krate-soft',*features,
                                     '--test','it','--no-run','--message-format=json'],
                                    cwd=source,env=env,encoding='utf-8')
    binary, = [entry['executable'] for entry in map(json.loads,build.splitlines())
               if entry.get('executable') and entry['target']['name']=='it']
    env['KRATE_NATIVE_GUI'] = '1'
    if WINDOWS:
        env.update(KRATE_PRESENT_TRACE='1',KRATE_RENDERER_TRACE='1')
        command = [binary, 'gpui']
        markers = ['presented window=gpui','--- shares the clipboard','--- drops files',
                   '--- draws its own title bar','--- controls the window',
                   'ok: IME reconversion, close request and GPUI window destruction',
                   'ok: windows, input, surfaces, clipboard and drops on Windows']
    else:
        for key in ('KRATE_ON_DISPLAY','DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS',
                    'AT_SPI_BUS_ADDRESS','KRATE_SPEECH_PAGE'):
            env.pop(key,None)
        paths = subprocess.check_output(['dpkg-query','-L','at-spi2-core'],text=True).splitlines()
        env['KRATE_ATSPI_REGISTRYD'] = next(p for p in paths if p.endswith('/at-spi2-registryd'))
        command = ['timeout','270s',str(source/'crates/krate-native-platform/tests/on-display.sh'),binary,'speech']
        markers = ['ok: a page, a menu and a dialog on the bus of AT-SPI']
    actual = []
    for trial in (1,2):
        print('trial',trial,flush=True)
        try:
            result = subprocess.run(command,cwd=source,env=env,timeout=310,stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
        except subprocess.TimeoutExpired:
            actual.append('integration suite timeout')
            continue
        print(result.stdout[-3000:],flush=True)
        missing = [s for s in markers if s not in result.stdout]
        if result.returncode:
            actual.append('integration suite failed, exit '+str(result.returncode))
        elif missing or 'skipped:' in result.stdout:
            print('Missing markers',missing)
            actual.append('missing or skipped scenario')
        else:
            actual.append('integration assertions passed')
    suite = GPUI if WINDOWS else AT_SPI
    prefix = 'Shared upstream Windows GPUI integration test. ' if WINDOWS else ''
    rows = [dict(id='krate-native-gpui' if WINDOWS else 'krate-native-cpu',track='native',name=name,
                 scenario=prefix+detail,version=REV[:10],expected='integration assertions passed',actual=actual)
            for name,detail in suite.items()]
    dest.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')
