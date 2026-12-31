#!/bin/bash
set -euo pipefail
here="$GITHUB_WORKSPACE/automation/behavior"
mkdir -p "$OUT"
export CHECKS_OUT="$PWD/checks.json"
if [[ "$RUNNER_OS" == macOS ]]; then
  export GOTOOLCHAIN=go1.27.5
  if [[ "$SUITE" == krate-extra || "$SUITE" == tauri-macos || "$SUITE" == tauri-file-types ]]; then
    command -v cargo >/dev/null || HOMEBREW_NO_AUTO_UPDATE=1 brew install rust
    cargo --version
  fi
fi
case "$SUITE" in
  windows-react-extra)
    export CHECKS_OUT="$(cygpath -w "$CHECKS_OUT")"
    python -m pip install Pillow==12.2.0
    PYTHONUTF8=1 python -B "$here/desktop/windows-react-extra/run.py"
    ;;
  windows-gpui)
    export CHECKS_OUT="$(cygpath -w "$CHECKS_OUT")"
    PYTHONUTF8=1 python -B "$here/desktop/krate-window.py"
    ;;
  krate-speech|krate-driver)
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh" libwebkit2gtk-4.1-dev libxdo-dev libasound2-dev openbox libxi6 libx11-xcb1 libxcursor1 at-spi2-core locales fonts-dejavu-core fonts-liberation fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji
    sudo locale-gen en_US.UTF-8
    if [[ "$SUITE" == krate-driver ]]; then
      python3 -B "$here/desktop/krate-driver.py"
    else
      python3 -B "$here/desktop/krate-window.py"
    fi
    ;;
  services-adapters) bash "$here/services/adapters/run.sh" ;;
  zola-legacy)
    export TOOLS="$PWD/bin"
    python3 -B "$here/services/install.py" "$TOOLS" static
    python3 -B "$here/services/legacy.py"
    ;;
  services-js|services-compiled|services-static) bash "$here/services/run.sh" "$SUITE" ;;
  routes) python3 -B "$here/web/run.py" remix react-router fresh ;;
  frameworks) python3 -B "$here/web/run.py" krate next-js astro nuxt sveltekit ;;
  clients) python3 -B "$here/web/run.py" angular gatsby solidstart tanstack-start qwik-city ;;
  pages-static|pages-fresh)
    export TOOLS="$PWD/tools"
    cp "$here/cloudflare"/{package.json,package-lock.json} .
    npm ci --prefix "$PWD" --ignore-scripts --no-audit --no-fund
    if [[ "$SUITE" == pages-fresh ]]; then
      python3 -B "$here/cloudflare/fresh.py"
    else
      python3 -B "$here/services/install.py" "$TOOLS" static
      python3 -B "$here/cloudflare/static.py"
    fi
    ;;
  pages-workers)
    python3 -B "$here/cloudflare/workers.py"
    ;;
  pages-apps)
    python3 -B "$here/cloudflare/apps.py"
    ;;
  web-targets) python3 -B "$here/web/targets.py" ;;
  web-development)
    python3 -m pip install --only-binary=:all: playwright==1.66.1
    python3 -m playwright install --with-deps chromium --only-shell
    python3 -B "$here/web/development.py"
    ;;
  web-extras)
    npx --yes playwright@1.66.1 install --with-deps chromium --only-shell
    python3 -B "$here/web/extras.py"
    ;;
  web-routing|web-rendering|web-modules)
    npx --yes playwright@1.66.1 install --with-deps chromium --only-shell
    python3 -B "$here/web/depth.py" "$SUITE"
    ;;
  journeys)
    npx --yes playwright@1.66.1 install --with-deps chromium --only-shell
    python3 -B "$here/web/journeys.py"
    ;;
  storefronts)
    npx --yes playwright@1.66.1 install --with-deps chromium --only-shell
    python3 -B "$here/web/store.py"
    ;;
  vite)
    npx --yes playwright@1.66.1 install --with-deps chromium --only-shell
    python3 -B "$here/web/run.py" vite-react
    ;;
  avalonia|avalonia-extra)
    curl -fsSL --retry 3 https://dot.net/v1/dotnet-install.sh -o install-sdk.sh
    bash install-sdk.sh --version 10.0.405 --install-dir "$PWD/sdk"
    export PATH="$PWD/sdk:$PATH" DOTNET_ROOT="$PWD/sdk"
    if [[ "$SUITE" == avalonia ]]; then
      bash "$here/desktop/avalonia.sh"
    else
      python3 -B "$here/desktop/avalonia-extra.py"
    fi
    ;;
  krate-desktop)
    sudo apt-get update -qq
    sudo apt-get install -y libwebkit2gtk-4.1-dev libgtk-3-dev libxdo-dev libasound2-dev
    python3 -B "$here/desktop/krate.py"
    ;;
  tauri-file-types) python3 -B "$here/desktop/tauri-network.py" ;;
  tauri-network)
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh" libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev openbox xdg-utils desktop-file-utils
    python3 -B "$here/desktop/tauri-network.py"
    ;;
  tauri-macos) python3 -B "$here/desktop/tauri-gtk.py" ;;
  tauri-gtk|tauri-rust)
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh" libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev openbox
    python3 -B "$here/desktop/$SUITE.py"
    ;;
  krate-services)
    sudo apt-get update -qq
    sudo apt-get install -y libwebkit2gtk-4.1-dev libgtk-3-dev libxdo-dev libasound2-dev dbus-x11 gnome-keyring
    python3 -B "$here/desktop/krate-services.py"
    ;;
  krate-extra) python3 -B "$here/desktop/krate-extra.py" ;;
  wails-build)
    HOMEBREW_NO_AUTO_UPDATE=1 brew install nsis
    python3 -B "$here/desktop/wails-build.py"
    ;;
  tauri) bash "$here/desktop/tauri.sh" ;;
  engines-emhermes) bash "$here/engine-extra/emhermes/run.sh" ;;
  engines-wasi) bash "$here/engine-extra/wasi/run.sh" ;;
  engines-portable) bash "$here/engine-extra/webassembly/run.sh" ;;
  engines-cancel) bash "$here/engine-extra/cancellation/run.sh" ;;
  engines-shells|engines-shermes)
    bash "$here/engine-extra/supplement/run.sh" "$SUITE"
    ;;
  engines-extra|engines-hermes|engines-jsc|runtimes-extra)
    bash "$here/engine-extra/run.sh" "$SUITE"
    ;;
  engines) bash "$here/engines.sh" ;;
  rnw) bash "$here/desktop/rnw.sh" ;;
  slint|slint-extra)
    sudo apt-get update -qq
    sudo apt-get install -y libfontconfig1-dev libfreetype-dev
    bash "$here/desktop/$SUITE.sh"
    ;;
  krate-webview)
    sudo apt-get update -qq
    sudo apt-get install -y libwebkit2gtk-4.1-dev xvfb openbox xdotool xauth dbus-x11 libxdo-dev libasound2-dev
    python3 -B "$here/desktop/krate-webview.py"
    ;;
  wails-associations) python3 -B "$here/desktop/wails-associations.py" ;;
  qt-web)
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh" libxcb-xinerama0 libxcb-keysyms1 libxcb-icccm4 libxcb-image0 libxcb-render-util0 libgl1 libx11-xcb1 libxcb-randr0 libxcb-shape0 libxcb-sync1 libxcb-xfixes0 libxcb-xkb1 libxcb-shm0 libxcb-cursor0 libxcb-util1 libopengl0
    bash "$here/desktop/qt-web.sh"
    ;;
  qt|qt-controls)
    sudo apt-get update -qq
    sudo apt-get install -y libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1
    bash "$here/desktop/$SUITE.sh"
    ;;
  wails-extra)
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh" libwebkit2gtk-4.1-dev openbox
    bash "$here/desktop/wails-extra.sh"
    ;;
  wails)
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh" libwebkit2gtk-4.1-dev
    bash "$here/desktop/wails.sh"
    ;;
  flutter|flutter-extra)
    git clone -q --depth 1 -b 3.50.4 https://github.com/flutter/flutter.git sdk
    export PATH="$PWD/sdk/bin:$PATH"
    flutter config --no-analytics
    bash "$here/desktop/$SUITE.sh"
    ;;
  electron|electron-extra)
    set --
    source "$GITHUB_WORKSPACE/automation/coverage/display.sh"
    bash "$here/desktop/$SUITE.sh"
    ;;
  *) echo "Unknown suite" >&2; exit 2;;
esac
python -B "$here/receipt.py"
