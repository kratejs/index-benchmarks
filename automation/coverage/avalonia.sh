#!/bin/bash
source display.sh
dotnet new console -o App -f net10.0
cd App
dotnet add package Avalonia.Desktop -v 12.2.2
cat > Program.cs <<'CS'
using Avalonia;
using Avalonia.Controls;
using Avalonia.Media;
using Avalonia.Controls.ApplicationLifetimes;
public class App:Application {
 [STAThread] public static void Main(string[] args)=>AppBuilder.Configure<App>().UsePlatformDetect().StartWithClassicDesktopLifetime(args);
 public override void OnFrameworkInitializationCompleted(){
 if(ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
 desktop.MainWindow=new Window{Width=600,Height=400,Background=new SolidColorBrush(Color.Parse("#20b070"))};
 base.OnFrameworkInitializationCompleted();
 }
}
CS
dotnet publish -c Release -o ../release
cd ..
probe avalonia 12.2.2 ./release/App
