set -eu
sudo apt-get update -qq
sudo apt-get install -y xvfb xauth xdotool dbus-x11 python3-pil libgtk-3-dev libnss3 libasound2t64 libxkbcommon-x11-0 libxcb-cursor0 mesa-vulkan-drivers "$@"
probe() {
  LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a -s '-screen 0 1280x900x24' dbus-run-session -- /usr/bin/python3 display.py "$@"
}
