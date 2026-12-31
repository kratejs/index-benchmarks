#!/bin/bash
source display.sh qt6-base-dev
cat > main.cpp <<'CPP'
#include <QApplication>
#include <QWidget>
int main(int argc,char** argv){QApplication a(argc,argv); QWidget w;w.resize(600,400);w.setStyleSheet("background:#20b070;");w.show();return a.exec();}
CPP
g++ -O2 main.cpp $(pkg-config --cflags --libs Qt6Widgets) -o app
probe qt "$(pkg-config --modversion Qt6Widgets)" ./app
