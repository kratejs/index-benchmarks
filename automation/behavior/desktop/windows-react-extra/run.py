"""Two independent launches on disposable, hosted x64 Windows runners only."""
import base64
import ctypes as c
from ctypes import wintypes as w
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess as sp
import sys
import threading
import time

from PIL import Image, ImageGrab

HERE = Path(__file__).resolve().parent
BASE = Path.cwd()
VERSION = '0.85.4'
SUITE = 'windows-react-extra'
# The JS indicators are separate from image and scroll content. UI Automation
# confirmations come from a different process. Neither stores screen images.
SIGNALS = ('ready plugin noSwap focus blur second typed caret down up switched '
           'loaded offset copied http httpError clipError imageError').split()
EXTRA = 'top bottom ltrA ltrB rtlA rtlB imageA imageB'.split()
PALETTE = ['#%02x%02x%02x' % (r, g, b)
           for b in (54, 146, 224) for g in (46, 129, 221) for r in (45, 117, 213)]
COLORS = dict(zip(SIGNALS + EXTRA, PALETTE))
# feature, observed boundary, expected text, required observations
CASES = [
    ('Native text input', 'Focus a Fabric TextInput and type 7 through Win32. Check the changed string and collapsed selection in JavaScript.',
     'text 7, caret 1', 'edit typed caret'),
    ('Focus management', 'Use Windows UI Automation to move focus between two text inputs. Verify native focus and the corresponding JavaScript focus and blur events.',
     'first focus and blur, second focus', 'focusUIA focus blur second'),
    ('Keyboard events', 'Focus a separate Fabric button and send the Windows 8 key. Read both key and code on keydown and keyup.',
     '8 and Digit8 on down and up', 'keys down up'),
    ('Accessible roles', 'Read the native UI Automation names and control types for a button and a link with distinct labels.',
     'Action button, Reference hyperlink', 'roles'),
    ('Screen reader support', 'Use AccessibilityInfo to announce a fresh token. Match it in a separate Windows UI Automation notification listener. Speech output was outside this check.',
     'matching UIA notification', 'notice'),
    ('Switch controls', 'Toggle a Fabric Switch via UI Automation. Observe the native state change and the JavaScript value callback.',
     'off to on, callback true', 'toggle switched'),
    ('Images', 'Decode an inline PNG in a Fabric Image. Check the load event and the two colored halves in the visible window.',
     'loaded, left and right pixels match', 'loaded image'),
    ('Scroll views', 'Scroll a 52-unit viewport to y=156. Check the native scroll event and that the bottom panel replaces the original top panel.',
     'top then bottom, offset at least 150', 'moved offset'),
    ('Right-to-left layout', 'Compare marked children in rows with explicit LTR and RTL directions. Read the automatic style swapping flag. No language preference was changed.',
     'reversed positions, automatic swapping off', 'reversed noSwap'),
    ('HTTP client', 'POST a unique body using fetch to a temporary loopback endpoint. Check the received bytes, response status and response body.',
     'request matched, 201 and reply matched', 'received http'),
    ('Clipboard access', 'Set a fresh Unicode string on the disposable runner using the RNW Clipboard module, then read and compare it.',
     'Unicode text round trip', 'copied'),
    ('Plugin API', 'Register an app-local C++ TurboModule and call a synchronous multiplication method from JavaScript with two pairs of arguments.',
     '42 and -5', 'plugin'),
]


def prepare():
    source = Path(os.environ['GITHUB_WORKSPACE']) / 'automation/comparisons/windows/react.ps1'
    script = source.read_text(encoding='utf-8')
    hook = '$vs = & '
    if script.count(hook) != 1 or 'react-native-windows@' + VERSION not in script:
        raise ValueError('Check the release host template and version')
    # Use the existing release build and the existing package provider. Only add
    # this app's module to its generated source in the empty fixture directory.
    shutil.copyfile(HERE / 'module.h', BASE / 'module.h')
    shutil.copyfile(HERE / 'reader.cpp', BASE / 'reader.cpp')
    script = script.replace(hook, 'Get-Content -Raw ..\\module.h | Add-Content $entry\n' + hook)
    script += r"""
Set-Location ..
$tools = Join-Path $vs 'Common7\Tools\VsDevCmd.bat'
@"
@echo off
call "$tools" -arch=x64 -host_arch=x64 || exit /b 1
cl /nologo /EHsc /std:c++17 /O2 reader.cpp /Fe:reader.exe user32.lib ole32.lib oleaut32.lib
"@ | Set-Content -Encoding ascii build-reader.cmd
& .\build-reader.cmd
if ($LASTEXITCODE -ne 0) { throw 'UI Automation reader build failed' }
"""
    (BASE / 'host.ps1').write_text(script, encoding='utf-8')
    sp.run(['pwsh', '-NoProfile', '-File', 'host.ps1'], check=True, timeout=2100)
    exe = Path((BASE / 'react-path.txt').read_text(encoding='utf-8').strip()).resolve()
    root = BASE / 'ReactWindow'
    if not exe.is_relative_to(root) or exe.name.lower() != 'indexwindow.exe':
        raise ValueError('Unexpected release executable')
    package = root / 'node_modules/react-native-windows/package.json'
    if json.loads(package.read_text(encoding='utf-8'))['version'] != VERSION:
        raise ValueError('RNW pin mismatch')
    shutil.copyfile(HERE / 'app.js', root / 'index.js')
    return root, exe


class Loopback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.connection.settimeout(5)
        if (self.path != '/echo' or self.headers.get('Content-Length') != str(len(self.server.token))
                or self.rfile.read(len(self.server.token)) != self.server.token):
            self.send_error(400)
            return
        self.server.received = True
        self.send_response(201)
        self.send_header('Content-Type', 'text/plain')
        self.send_header('Content-Length', str(len(self.server.reply)))
        self.end_headers()
        self.wfile.write(self.server.reply)


def bundle(root, exe, server):
    image = Image.new('RGB', (76, 54), COLORS['imageA'])
    image.paste(COLORS['imageB'], (38, 0, 76, 54))
    data = io.BytesIO()
    image.save(data, 'PNG')
    config = dict(colors=COLORS, indicators=SIGNALS, token=server.token.decode(),
                  reply=server.reply.decode(), url='http://127.0.0.1:%s/echo' % server.server_port,
                  image='data:image/png;base64,' + base64.b64encode(data.getvalue()).decode())
    (root / 'fixture.json').write_text(json.dumps(config), encoding='utf-8')
    output = exe.parent / 'Bundle/index.windows.bundle'
    sp.run([root / 'node_modules/.bin/react-native.cmd', 'bundle', '--platform', 'windows',
            '--entry-file', 'index.js', '--dev', 'false', '--bundle-output', output], cwd=root,
           check=True, timeout=180, env=dict(os.environ, REACT_NATIVE_WINDOWS_CLI_TELEMETRY='off'))
    if server.token not in output.read_bytes():
        raise RuntimeError('Stale release bundle')


def windows():
    global user, callback
    user = c.WinDLL('user32', use_last_error=True)
    callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = [callback, w.LPARAM]
    user.IsWindowVisible.argtypes = [w.HWND]
    user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
    user.GetClientRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
    user.ClientToScreen.argtypes = [w.HWND, c.POINTER(w.POINT)]
    user.SetWindowPos.argtypes = [w.HWND, w.HWND, c.c_int, c.c_int, c.c_int, c.c_int, w.UINT]
    user.SetForegroundWindow.argtypes = [w.HWND]
    user.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    user.SetProcessDPIAware()


def owner(hwnd):
    pid = w.DWORD()
    user.GetWindowThreadProcessId(hwnd, c.byref(pid))
    return pid.value


def find_window(pid):
    found = []

    @callback
    def inspect(hwnd, _):
        rect = w.RECT()
        if (owner(hwnd) == pid and user.IsWindowVisible(hwnd) and
                user.GetClientRect(hwnd, c.byref(rect)) and rect.right >= 300 and rect.bottom >= 180):
            found.append(hwnd)
        return True

    user.EnumWindows(inspect, 0)
    return found[0] if found else None


def read_pixels(hwnd, pid):
    # Capture only the fixture client area. Do not retain or write the image.
    rect, point = w.RECT(), w.POINT()
    if (owner(hwnd) != pid or not user.GetClientRect(hwnd, c.byref(rect)) or
            not user.ClientToScreen(hwnd, c.byref(point))):
        raise RuntimeError('Fixture unavailable')
    bitmap = ImageGrab.grab(bbox=(point.x, point.y, point.x + rect.right, point.y + rect.bottom))
    return positions(bitmap.convert('RGB'))


def positions(bitmap):
    # Collect only large solid swatches, ignoring isolated antialiased pixels.
    small = bitmap.resize((bitmap.width // 3, bitmap.height // 3), Image.Resampling.NEAREST)
    expected = {tuple(bytes.fromhex(value[1:])): name for name, value in COLORS.items()}
    samples = {name: [] for name in COLORS}
    for index, pixel in enumerate(small.get_flattened_data()):
        name = expected.get(pixel)
        if name:
            samples[name].append(index % small.width)
    return {name: sum(xs) / len(xs) for name, xs in samples.items() if len(xs) >= 34}


def record_positions(before, after):
    seen = set(after) & set(SIGNALS)
    if 'top' in before and 'bottom' not in before and 'top' not in after and 'bottom' in after:
        seen.add('moved')
    if {'imageA', 'imageB'} <= after.keys() and after['imageA'] < after['imageB']:
        seen.add('image')
    if {'ltrA', 'ltrB', 'rtlA', 'rtlB'} <= after.keys() and (
            after['ltrA'] < after['ltrB'] and after['rtlA'] > after['rtlB']):
        seen.add('reversed')
    return seen


def inspect_app(exe, server):
    env = dict(os.environ, INDEX_CI_CLIPBOARD='yes')
    proc = sp.Popen([exe], cwd=exe.parent, env=env)
    hwnd = None
    observations = set()
    try:
        start = time.monotonic()
        while proc.poll() is None and time.monotonic() - start < 45:
            if not hwnd:
                hwnd = find_window(proc.pid)
                if hwnd:
                    user.SetWindowPos(hwnd, w.HWND(-1), 40, 40, 600, 400, 0x40)
                    user.SetForegroundWindow(hwnd)
            if hwnd:
                before = read_pixels(hwnd, proc.pid)
                if 'ready' in before and 'top' in before:
                    break
            time.sleep(.06)
        else:
            if proc.poll() is not None:
                raise RuntimeError('exit ' + str(proc.returncode))
            if not hwnd or 'ready' not in before:
                raise RuntimeError('window marker missing')
        print('initial', sorted(before), flush=True)
        try:
            result = sp.run([BASE / 'reader.exe', str(hwnd), str(proc.pid), server.token.decode()],
                            timeout=16, stdout=sp.PIPE, text=True)
            print('UIA reader exit', result.returncode, flush=True)
            if result.returncode == 0:
                observations.update('focusUIA' if s == 'focus' else s for s in result.stdout.splitlines())
        except sp.TimeoutExpired:
            print('UIA reader timed out', flush=True)
        # Allow layout and callbacks to settle even if the UIA reader failed.
        time.sleep(2.4)
        if proc.poll() is not None:
            raise RuntimeError('exit ' + str(proc.returncode))
        after = read_pixels(hwnd, proc.pid)
        print('final', sorted(after), flush=True)
        observations.update(record_positions(before, after))
        if server.received:
            observations.add('received')
        print('observations', sorted(observations), flush=True)
        return observations
    finally:
        if proc.poll() is None:
            if hwnd and owner(hwnd) == proc.pid:
                user.PostMessageW(hwnd, 0x10, 0, 0)
            try:
                proc.wait(timeout=4)
            except sp.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=8)


def launch(root, exe):
    with ThreadingHTTPServer(('127.0.0.1', 0), Loopback) as server:
        server.token = ('RNW-' + secrets.token_hex(8)).encode()
        server.reply = secrets.token_hex(12).encode()
        server.received = False
        bundle(root, exe, server)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            return inspect_app(exe, server)
        finally:
            server.shutdown()
            thread.join()


def main():
    if (sys.platform != 'win32' or os.environ.get('GITHUB_ACTIONS') != 'true' or
            os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            os.environ.get('RUNNER_ARCH') != 'X64' or os.environ.get('SUITE') != SUITE):
        raise RuntimeError('Requires a disposable hosted x64 Windows job')
    windows()
    root, exe = prepare()
    rows = [dict(id='react-native-windows', track='native', version=VERSION, name=name,
                 scenario='Windows x64 release host. ' + scenario, expected=expected, actual=[])
            for name, scenario, expected, _ in CASES]
    for trial in (1, 2):
        print('trial', trial, flush=True)
        failure = ''
        try:
            observed = launch(root, exe)
        except (RuntimeError, sp.SubprocessError, OSError) as error:
            print(type(error).__name__, error, flush=True)
            failure = str(error) if isinstance(error, RuntimeError) else type(error).__name__
            observed = set()
        for row, (_, _, expected, required) in zip(rows, CASES):
            missing = [item for item in required.split() if item not in observed]
            row['actual'].append(failure or ('missing ' + ', '.join(missing) if missing else expected))
    Path(os.environ['CHECKS_OUT']).write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
