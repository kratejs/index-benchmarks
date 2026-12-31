$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$env:npm_config_legacy_peer_deps = 'true'
$env:npm_config_fund = 'false'
$env:npm_config_audit = 'false'
$env:REACT_NATIVE_WINDOWS_CLI_TELEMETRY = 'off'
$env:MSBUILDDISABLENODEREUSE = '1'
New-Item -ItemType Directory -Path ReactWindow | Out-Null
Set-Location ReactWindow
'{"name":"IndexWindow","private":true,"version":"1.0.0"}' | Set-Content package.json
'{"name":"IndexWindow","displayName":"IndexWindow"}' | Set-Content app.json
'module.exports={presets:["module:@react-native/babel-preset"]}' | Set-Content babel.config.js
@'
import React from "react";
import { AppRegistry, View, Text } from "react-native";
function Window() {
  return <View style={{flex:1,backgroundColor:"#20b070"}}><Text>Index window</Text></View>;
}
AppRegistry.registerComponent('IndexWindow', () => Window);
'@ | Set-Content index.js
npm install --prefix "$PWD" --save-exact react-native-windows@0.85.4 react-native@0.85.3 react@19.2.4 @react-native/metro-config@0.85.3 @react-native/babel-preset@0.85.3 metro@0.84.3 @react-native-community/cli@20.0.0
if ($LASTEXITCODE -ne 0) { throw 'Package installation failed' }
& .\node_modules\.bin\react-native.cmd init-windows --template cpp-app --name IndexWindow --overwrite --no-telemetry
if ($LASTEXITCODE -ne 0) { throw 'Windows initialization failed' }
$entry = 'windows\IndexWindow\IndexWindow.cpp'
(Get-Content -Raw $entry).Replace('{1000, 1000}','{600, 400}') | Set-Content $entry
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw 'Missing Visual C++ toolchain' }
$builder = Join-Path $vs 'MSBuild\Current\Bin\amd64\MSBuild.exe'
$toolset = if (Test-Path "$vs\MSBuild\Microsoft\VC\v180\Platforms\x64\PlatformToolsets\v145") { 'v145' } else { 'v143' }
$sdk = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\Include" -Directory |
  Where-Object { $_.Name -match '^10\.0\.\d+\.0$' -and (Test-Path "$($_.FullName)\um\Windows.h") } |
  Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1 -ExpandProperty Name
if (!$sdk) { throw 'No compatible Windows SDK' }
Write-Host "Using $vs $toolset Windows SDK $sdk"
$solution = (Resolve-Path windows).Path+'\'
& $builder windows\IndexWindow\IndexWindow.vcxproj -restore -m:3 -v:minimal -p:Configuration=Release -p:Platform=x64 "-p:PlatformToolset=$toolset" "-p:WindowsTargetPlatformVersion=$sdk" "-p:SolutionDir=$solution" -p:WindowsAppSDKSelfContained=true -p:AppxPackage=false -p:UseExperimentalNuget=true -p:Bundle=true
if ($LASTEXITCODE -ne 0) { throw 'Windows release build failed' }
$binary = Get-ChildItem windows -Recurse -File -Filter IndexWindow.exe | Sort-Object Length -Descending | Select-Object -First 1
if (!$binary) { throw 'No Win32 app' }
$js = Join-Path $binary.DirectoryName 'Bundle\index.windows.bundle'
if (!(Test-Path $js)) {
  New-Item -Force -ItemType Directory -Path (Split-Path $js) | Out-Null
  & .\node_modules\.bin\react-native.cmd bundle --platform windows --entry-file index.js --dev false --bundle-output $js
  if ($LASTEXITCODE -ne 0) { throw 'Bundle failed' }
}
Write-Host "Standalone application $binary bundle size" (Get-Item $js).Length
$binary.FullName | Set-Content -Encoding utf8NoBOM ..\react-path.txt
