#!/bin/bash
source display.sh libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev
mkdir -p src web icons
echo '<body style="background:#20b070">Index</body>' > web/index.html
/usr/bin/python3 -c 'from PIL import Image; Image.new("RGBA",(32,32),"green").save("icons/icon.png")'
cat > Cargo.toml <<'TOML'
[package]
name="indexprobe"
version="0.1.0"
edition="2021"
[build-dependencies]
tauri-build="2"
[dependencies]
tauri="2"
TOML
echo 'fn main(){tauri_build::build()}' > build.rs
echo 'fn main(){tauri::Builder::default().run(tauri::generate_context!()).unwrap();}' > src/main.rs
echo '{"productName":"IndexProbe","version":"0.1.0","identifier":"org.example.indexprobe","build":{"frontendDist":"web"},"app":{"windows":[{"width":600,"height":400}]}}' > tauri.conf.json
sed -i '/^\[package\]/i [features]\ndefault=["custom-protocol"]\ncustom-protocol=["tauri/custom-protocol"]' Cargo.toml
CARGO_PROFILE_RELEASE_DEBUG=0 cargo build --release -j3
probe tauri "$(cargo tree -p tauri --depth 0 | awk '{print $2}')" target/release/indexprobe
