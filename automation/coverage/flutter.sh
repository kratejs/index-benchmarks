#!/bin/bash
source display.sh clang ninja-build cmake liblzma-dev
git clone -q --depth 1 -b 3.50.4 https://github.com/flutter/flutter.git sdk
export PATH="$PWD/sdk/bin:$PATH"
flutter config --no-analytics
flutter create --platforms linux indexprobe
cd indexprobe
echo "import 'package:flutter/widgets.dart'; void main()=>runApp(const ColoredBox(color:Color(0xff20b070),child:SizedBox.expand()));" > lib/main.dart
flutter build linux --release
cd ..
probe flutter 3.50.4 indexprobe/build/linux/x64/release/bundle/indexprobe
