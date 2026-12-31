"""Only run on disposable CI Windows desktops. No screenshots are stored or uploaded."""
from pathlib import Path
import json
import os
import shutil
import subprocess as sp
import sys
import time
import ctypes
import psutil
from PIL import ImageGrab

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from common import collect, checksum
BASE=Path.cwd()
VERSION='63d9ea1117201055b5e7b4374b80e627dddd43f1'
COLORS=['20b070','c46235','406fcd','7b42c2','d63470','427382','cb2d43','3979ba','53682d','9d8561','685194','bf408c']


def run(*cmd,cwd=None,limit=1800,env=None):
    print('>', ' '.join(map(str,cmd))[:110],flush=True)
    sp.run(list(cmd),cwd=cwd,env=env,check=True,timeout=limit)


def write(path,text):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(text,encoding='utf-8')


def visible(color, hwnd=None):
    screen=ImageGrab.grab(window=hwnd).convert('RGB')
    red,green,blue=bytes.fromhex(color)
    # Sample one in sixteen pixels away from window chrome.
    image=screen.resize((screen.width//4,screen.height//4),0)
    return sum(n for n,(r,g,b) in image.getcolors(image.width*image.height)
               if abs(r-red)<7 and abs(g-green)<7 and abs(b-blue)<7)>1875


def arrange(pid,close=False):
    """Keep only our fixture in front of the CI console while measuring."""
    from ctypes import wintypes as win
    user=ctypes.windll.user32
    handles=[]
    user.SetWindowPos.argtypes=[win.HWND,win.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,win.UINT]
    user.GetWindowThreadProcessId.argtypes=[win.HWND,ctypes.POINTER(win.DWORD)]
    @ctypes.WINFUNCTYPE(win.BOOL,win.HWND,win.LPARAM)
    def visit(hwnd,_):
        owner=win.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        if pid==owner.value and user.IsWindowVisible(hwnd):
            area=win.RECT()
            user.GetWindowRect(hwnd,ctypes.byref(area))
            width=area.right-area.left
            height=area.bottom-area.top
            if width>=300 and height>=200:
                handles.append((hwnd,area.left,area.top,width,height))
                if close:
                    user.PostMessageW(hwnd,0x10,0,0)
                else:
                    # HWND_TOPMOST, SWP_NOSIZE | SWP_NOACTIVATE
                    if not user.SetWindowPos(hwnd,win.HWND(-1),50,50,0,0,0x11):
                        print('SetWindowPos failed',ctypes.windll.kernel32.GetLastError(),flush=True)
        return True
    user.EnumWindows(visit,0)
    return handles


def diagnostics():
    # Record process classes and window bounds only, never titles, text, or pixels.
    from ctypes import wintypes as win
    user=ctypes.windll.user32
    names=[]
    @ctypes.WINFUNCTYPE(win.BOOL,win.HWND,win.LPARAM)
    def inspect(hwnd,_):
        pid=win.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if user.IsWindowVisible(hwnd):
            area=win.RECT()
            user.GetWindowRect(hwnd,ctypes.byref(area))
            if area.right-area.left>=280 and area.bottom-area.top>=120:
                cls=ctypes.create_unicode_buffer(128)
                user.GetClassNameW(hwnd,cls,len(cls))
                try:
                    names.append((psutil.Process(pid.value).name(),cls.value,area.left,area.top,area.right,area.bottom))
                except psutil.Error:
                    pass
        return True
    user.EnumWindows(inspect,0)
    print('Visible classes',names[:8],flush=True)


def launch(tool,cmd,color,trace=None):
    if visible(color):
        raise ValueError('Unexpected existing marker')
    env=dict(os.environ)
    env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']='--disable-background-networking --no-first-run'
    if trace:
        env['KRATE_RENDERER_TRACE']='1'
    err=BASE/(tool+'.stderr')
    with err.open('wb') as stream:
        start=time.monotonic()
        proc=sp.Popen(cmd,cwd=Path(cmd[0]).parent,env=env,stderr=stream,stdin=sp.PIPE)
        try:
            while True:
                windows=arrange(proc.pid)
                if windows and visible(color):
                    break
                if proc.poll() is not None or time.monotonic()-start>65:
                    diagnostics()
                    image=ImageGrab.grab(window=windows[0][0] if windows else None).convert('RGB')
                    print('Window sizes',windows,'Largest solid areas',sorted(image.getcolors(image.width*image.height),reverse=True)[:8],flush=True)
                    print(err.read_text(encoding='utf-8',errors='replace')[-1200:],flush=True)
                    raise RuntimeError((tool,'no marker',proc.poll()))
                time.sleep(.01)
            duration=(time.monotonic()-start)*1000
            time.sleep(2)
            on_screen=visible(color)
            if proc.poll() is not None or not on_screen:
                raise RuntimeError((tool,'unstable window'))
            log=err.read_text(encoding='utf-8',errors='replace')
            if trace and trace not in log:
                raise RuntimeError((tool,'wrong renderer',trace,log[-520:]))
            adapter=None
            if tool=='krate-native-gpui':
                adapter=next((line for line in log.splitlines() if 'gpui d3d11 adapter=' in line),None)
                if not adapter:
                    raise ValueError('Missing Direct3D adapter trace')
            parent=psutil.Process(proc.pid)
            members=[parent]+parent.children(recursive=True)
            size=sum(x.memory_info().rss for x in members if x.is_running())
            print(tool,color,round(duration,1),round(size/1048576,1),flush=True)
            return dict(marker_ms=duration,working_set_mib=size/1048576),dict(
                stable=True,color=color,processes=len(members),renderer=trace,adapter=adapter,rss_bytes=size)
        finally:
            if proc.poll() is None and arrange(proc.pid,True):
                try:
                    proc.wait(timeout=3)
                except sp.TimeoutExpired:
                    pass
            if proc.poll() is None:
                sp.run(['taskkill','/pid',str(proc.pid),'/T','/F'],stdout=sp.DEVNULL,check=True)
                proc.wait(timeout=10)
            time.sleep(.6)
            if visible(color):
                raise ValueError('window still visible')


class App:
    def __init__(self,tool,version,source,template,root,command,launch_args,action,trace=None):
        self.tool=tool
        self.version=version
        self.source=source
        self.template=template
        self.root=root
        self.command=command
        self.launch_args=launch_args
        self.trace=trace
        self.action=action

    def sample(self,n):
        color=COLORS[n]
        write(self.source,self.template.replace('COLOR',color))
        start=time.monotonic()
        run(*self.command,cwd=self.root)
        elapsed=(time.monotonic()-start)*1000
        values,checks=launch(self.tool,self.launch_args,color,self.trace)
        return dict(rebuild_ms=elapsed,**values),checks


def check_palette():
    # Slint's inline macro passes through the Rust tokenizer before Slint
    # reads the colour. An e after decimal digits can start an exponent.
    src=BASE/'check_colors.rs'
    write(src,'macro_rules! mark {($($t:tt)*) => {}}\nfn main(){\n'
          +'\n'.join(f'mark!{{background: #{v};}}' for v in COLORS)+'\n}\n')
    run('rustc','--edition','2024','--emit','metadata',src,cwd=BASE)


def krate():
    root=BASE/'krate'
    run('git','init','-q',root)
    run('git','fetch','--depth=1','https://github.com/kratejs/krate.git',VERSION,cwd=root)
    run('git','checkout','--detach','FETCH_HEAD',cwd=root)
    if sp.check_output(['git','rev-parse','HEAD'],text=True,cwd=root).strip()!=VERSION:
        raise ValueError('Krate pin mismatch')
    run('npm.cmd','install','--prefix',BASE/'tools','--ignore-scripts','--no-audit','--no-fund','pnpm@11.9.0')
    pnpm=BASE/'tools/node_modules/.bin/pnpm.cmd'
    run(pnpm,'install','--frozen-lockfile','--ignore-scripts',cwd=root)
    run(pnpm,'-r','--filter','@krate/core...','--filter','@krate/runtime...','--filter','@krate/app...','build',cwd=root)
    run('cargo','build','--locked','--release','-p','krate-cli','-p','krate-native-shell',cwd=root,limit=3600)
    dist=root/'target/release'
    shell=dist/'krate-shell-native.exe'
    cli=dist/'krate-rs.exe'
    # Only these two executables are used for the fixture builds.
    for folder in ('deps','incremental','build'):
        if (dist/folder).is_dir():
            shutil.rmtree(dist/folder)
    template=root/'crates/krate-native-shell/tools/bench/app'
    apps=[]
    for name,renderer,backend in [('krate-native-cpu','native','cpu'),('krate-native-gpui','native','gpui'),('krate-webview','webview','system')]:
        app=BASE/name
        app.mkdir()
        shutil.copyfile(template/'package.json',app/'package.json')
        for pkg in ('app','core','runtime'):
            src=root/'packages'/pkg
            target=app/'node_modules/@krate'/pkg
            shutil.copytree(src/'dist',target/'dist')
            shutil.copyfile(src/'package.json',target/'package.json')
        config=(template/'krate.config.ts').read_text()
        write(app/'krate.config.ts',config.replace('1280','600').replace('800','400').replace('example.bench','example.'+backend))
        write(app/'src/pages/index.tsx',"""import './index.css';
export default function App(){return <main>Index window</main>}""")
        cmd=[cli,'native','build','.','--renderer',renderer]
        if renderer=='native':
            cmd+=['--window',backend]
        cmd+=['--shell',shell]
        apps.append(App(name,VERSION[:10],app/'src/pages/index.css',
                        'body { margin: 0; } main { width: 540px; height: 320px; background: #COLOR; }',
                        app,cmd,[shell,app/'dist-native/app'],'Krate native build with prebuilt release shell',
                        'renderer='+renderer+' window='+backend))
    return apps


def npm(directory,*packages):
    write(directory/'package.json','{"name":"indexwindow","version":"1.0.0","private":true}')
    run('npm.cmd','install','--prefix',directory,'--no-audit','--no-fund','--save-exact',*packages,cwd=directory)


def electron():
    root=BASE/'electron'
    npm(root,'electron@45.8.3','esbuild@0.27.4')
    binary=root/'node_modules/electron/dist/electron.exe'
    if not binary.exists():
        run('node','node_modules/electron/install.js',cwd=root)
    return [App('electron','45.8.3',root/'app.cjs',(HERE/'electron.cjs').read_text().replace('20b070','COLOR'),
                root,[root/'node_modules/.bin/esbuild.cmd','app.cjs','--platform=node','--bundle','--minify',
                      '--external:electron','--outfile=bundle.cjs'],[binary,root/'bundle.cjs'],
                'Production JavaScript bundle for the installed Electron runtime')]


def avalonia():
    root=BASE/'avalonia'
    write(root/'App.csproj','''<Project Sdk="Microsoft.NET.Sdk">
<PropertyGroup><TargetFramework>net10.0</TargetFramework><OutputType>WinExe</OutputType><NuGetAudit>false</NuGetAudit></PropertyGroup>
<ItemGroup><PackageReference Include="Avalonia.Desktop" Version="[12.2.2]"/>
<PackageReference Include="Avalonia.Themes.Fluent" Version="[12.2.2]"/></ItemGroup></Project>''')
    run('dotnet','restore',cwd=root)
    template="""using Avalonia;
using Avalonia.Controls;
using Avalonia.Media;
using Avalonia.Controls.ApplicationLifetimes;
public class App:Application {
 [System.STAThread] public static void Main(string[] args)=>AppBuilder.Configure<App>().UsePlatformDetect().StartWithClassicDesktopLifetime(args);
 public override void Initialize(){Styles.Add(new Avalonia.Themes.Fluent.FluentTheme());}
 public override void OnFrameworkInitializationCompleted(){
 if(ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
 desktop.MainWindow=new Window{Width=600,Height=400,Content=new TextBlock{Text="Index window"},Background=new SolidColorBrush(Color.Parse("#COLOR"))};
 base.OnFrameworkInitializationCompleted();
 }
}"""
    return [App('avalonia','12.2.2',root/'Program.cs',template,root,
                ['dotnet','build','-c','Release','--no-restore','-o',BASE/'avalonia-release'],
                [BASE/'avalonia-release/App.exe'],'.NET Release build with restored dependencies')]


def wails():
    root=BASE/'wails'
    root.mkdir()
    for name in ('go.mod','go.sum'):
        shutil.copyfile(HERE.parents[1]/'behavior/desktop/wails'/name,root/name)
    write(root/'main.go','''package main
import ("embed";"net/http";"github.com/wailsapp/wails/v2";"github.com/wailsapp/wails/v2/pkg/options";"github.com/wailsapp/wails/v2/pkg/options/assetserver")
//go:embed all:web
var assets embed.FS
func main(){err:=wails.Run(&options.App{Title:"Index",Width:600,Height:400,AssetServer:&assetserver.Options{Assets:assets,
Middleware:func(next http.Handler)http.Handler{return http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
w.Header().Set("Cache-Control","no-store");next.ServeHTTP(w,r)})}}}); if err!=nil{panic(err)}}''')
    write(root/'web/index.html','Index window')
    run('go','mod','tidy',cwd=root)
    return [App('wails','2.17.8',root/'web/index.html','<body style="margin:0;background:#COLOR">Index window</body>',
                root,['go','build','-tags','desktop,production','-ldflags=-H=windowsgui','-o','app.exe','.'],
                [root/'app.exe'],'Go production build with embedded HTML')]


def qt():
    root=BASE/'qt'
    root.mkdir()
    url=('https://download.qt.io/online/qtsdkrepository/windows_x86/desktop/qt6_6121/'
         'qt6_6121_msvc2022_64/qt.qt6.6121.win64_msvc2022_64/'
         '6.12.1-0-202611180427qtbase-Windows-Windows_11_24H2-MSVC2022-Windows-Windows_11_24H2-X86_64.7z')
    run('curl.exe','-fsSL','--retry','3',url,'-o','qt.7z',cwd=root)
    if checksum(root/'qt.7z')!='7e96dac9569f350c4e328be9f4a53ed18175ebfeec3e997cdd16832582ceb71e':
        raise ValueError('Qt archive mismatch')
    run('7z','x','-bso0','-o'+str(BASE/'sdk-qt'),'qt.7z',cwd=root)
    sdk=next((BASE/'sdk-qt').rglob('Qt6Widgets.dll')).parent.parent
    write(root/'CMakeLists.txt',"""cmake_minimum_required(VERSION 3.21)
project(IndexWindow LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
find_package(Qt6 REQUIRED COMPONENTS Widgets)
qt_add_executable(IndexWindow main.cpp)
set_target_properties(IndexWindow PROPERTIES WIN32_EXECUTABLE TRUE)
target_link_libraries(IndexWindow PRIVATE Qt6::Widgets)
""")
    write(root/'main.cpp','')
    run('cmake','-S','.','-B','build','-A','x64','-DCMAKE_PREFIX_PATH='+str(sdk),cwd=root)
    release=root/'build/Release'
    release.mkdir(exist_ok=True)
    for lib in ('Qt6Widgets','Qt6Core','Qt6Gui'):
        shutil.copyfile(sdk/('bin/'+lib+'.dll'),release/(lib+'.dll'))
    shutil.copytree(sdk/'plugins/platforms',release/'platforms')
    template="""#include <QApplication>
#include <QLabel>
int main(int argc,char** argv){QApplication app(argc,argv); QLabel w("Index window"); w.resize(600,400);
w.setStyleSheet("background:#COLOR;");w.show();return app.exec();}"""
    return [App('qt','6.12.1',root/'main.cpp',template,root,
                ['cmake','--build','build','--config','Release','--parallel','3'],
                [release/'IndexWindow.exe'],'Qt Widgets and the CMake Release target')]


def flutter():
    sdk=BASE/'flutter-sdk'
    run('git','clone','-q','--depth','1','-b','3.50.4','https://github.com/flutter/flutter.git',sdk)
    cli=sdk/'bin/flutter.bat'
    run(cli,'config','--no-analytics')
    run(cli,'create','--platforms','windows','indexwindow')
    root=BASE/'indexwindow'
    runner=root/'windows/runner/main.cpp'
    text=runner.read_text()
    import re
    text,n=re.subn(r'Win32Window::Size size\(\d+,\s*\d+\);','Win32Window::Size size(600, 400);',text)
    if n!=1:
        raise RuntimeError('Flutter window sizing changed')
    write(runner,text)
    template="""import 'package:flutter/widgets.dart';
void main()=>runApp(const ColoredBox(color:Color(0xffCOLOR),child:SizedBox.expand(
  child:Text('Index window',textDirection:TextDirection.ltr))));"""
    return [App('flutter','3.50.4',root/'lib/main.dart',template,root,
                [cli,'build','windows','--release','--no-pub'],
                [root/'build/windows/x64/runner/Release/indexwindow.exe'],'Flutter Windows release build')]


def rust_apps():
    tauri=BASE/'tauri'
    slint=BASE/'slint'
    write(tauri/'src/main.rs','''#![windows_subsystem = "windows"]
fn main(){tauri::Builder::default().run(tauri::generate_context!()).unwrap();}''')
    write(tauri/'Cargo.toml','''[package]
name="indexwindow"
version="0.1.0"
edition="2021"
[features]
default=["custom-protocol"]
custom-protocol=["tauri/custom-protocol"]
[build-dependencies]
tauri-build="2"
[dependencies]
tauri="=2.13.1"''')
    write(tauri/'build.rs','fn main(){tauri_build::build()}')
    write(tauri/'tauri.conf.json',json.dumps(dict(productName='IndexWindow',version='0.1.0',
          identifier='org.example.indexwindow',build=dict(frontendDist='web'),
          app=dict(windows=[dict(width=600,height=400)]))))
    from PIL import Image
    (tauri/'icons').mkdir()
    Image.new('RGBA',(32,32),'white').save(tauri/'icons/icon.ico')
    write(slint/'Cargo.toml','''[package]
name="indexslint"
version="0.1.0"
edition="2024"
[dependencies]
slint={version="=1.19.1",default-features=false,features=["std","backend-winit","renderer-software","compat-1-2"]}''')
    template='''#![windows_subsystem = "windows"]
slint::slint! { export component App inherits Window {
 width: 600px; height: 400px; background: #COLOR;
 Text { text: "Index window"; }
}}
fn main(){App::new().unwrap().run().unwrap()}'''
    write(slint/'src/main.rs',template.replace('COLOR','20b070'))
    for path in (tauri,slint):
        run('cargo','generate-lockfile',cwd=path)
    cmd=['cargo','build','--locked','--release','-j3']
    return [App('tauri','2.13.1',tauri/'web/index.html','<body style="margin:0;background:#COLOR">Index window</body>',
                tauri,cmd,[tauri/'target/release/indexwindow.exe'],'Cargo release build with embedded HTML'),
            App('slint','1.19.1',slint/'src/main.rs',template,slint,cmd,[slint/'target/release/indexslint.exe'],
                'Slint Rust and software renderer in a Cargo release build')]


def react():
    run('pwsh','-NoProfile','-File',HERE/'react.ps1')
    exe=Path((BASE/'react-path.txt').read_text().strip())
    root=BASE/'ReactWindow'
    bundle=exe.parent/'Bundle/index.windows.bundle'
    template=(root/'index.js').read_text().replace('20b070','COLOR')
    if 'COLOR' not in template or not bundle.exists():
        raise ValueError('RNW template changed')
    return [App('react-native-windows','0.85.4',root/'index.js',template,root,
                [root/'node_modules/.bin/react-native.cmd','bundle','--platform','windows',
                 '--entry-file','index.js','--dev','false','--bundle-output',bundle],[exe],
                'Production Metro bundle in a prebuilt x64 release host')]


def validate_applications(apps):
    rows=[]
    failed=[]
    for app in apps:
        try:
            for i in (0,1):
                values,checks=app.sample(i)
                rows.append(dict(tool=app.tool,color=checks['color'],stable=checks['stable']))
        except Exception as e:
            print('Error during',app.tool,repr(e),flush=True)
            failed.append(app.tool)
    path=Path(os.environ['OUT'])
    path.mkdir(exist_ok=True,parents=True)
    (path/'smoke.json').write_text(json.dumps(dict(checked=rows,failed=failed)))
    if failed:
        raise SystemExit('Missing visible windows '+repr(failed))


def main(key):
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')!='true':
        raise RuntimeError('Requires dedicated hosted Windows CI')
    os.environ.update(CARGO_INCREMENTAL='0',CARGO_PROFILE_RELEASE_DEBUG='0',CARGO_PROFILE_RELEASE_LTO='false',
                      CARGO_PROFILE_RELEASE_CODEGEN_UNITS='16',DOTNET_CLI_TELEMETRY_OPTOUT='1')
    ctypes.windll.user32.SetProcessDPIAware()
    groups={'react':react,'krate':krate,'rust':rust_apps,'flutter':flutter,'qt':qt,'electron':electron,'wails':wails,'avalonia':avalonia}
    if key=='light':
        validate_applications(electron()+wails()+avalonia())
        return
    if key!='all':
        validate_applications(groups[key]())
        return
    check_palette()
    apps={}
    for prepare in groups.values():
        print('Preparing',prepare.__name__,'free GiB',round(shutil.disk_usage(BASE).free/2**30,1),flush=True)
        for app in prepare():
            apps[app.tool]=app
    if len(apps)!=11:
        raise ValueError('Require the complete desktop roster')
    collect('desktop',{k:a.version for k,a in apps.items()},lambda k,n:apps[k].sample(n),
            dict(actions={k:a.action for k,a in apps.items()},colors=COLORS,settle=2,minimumPixels=30000))


if __name__=='__main__':
    main(sys.argv[1])
