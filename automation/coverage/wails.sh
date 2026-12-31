#!/bin/bash
source display.sh libwebkit2gtk-4.1-dev
go mod init example.org/indexprobe
go get github.com/wailsapp/wails/v2@v2.17.8
mkdir web
echo '<html><body style="background:#20b070">Index</body></html>' > web/index.html
cat > main.go <<'GO'
package main
import ("embed";"github.com/wailsapp/wails/v2";"github.com/wailsapp/wails/v2/pkg/options";"github.com/wailsapp/wails/v2/pkg/options/assetserver")
//go:embed all:web
var assets embed.FS
func main(){err:=wails.Run(&options.App{Title:"Index",Width:600,Height:400,AssetServer:&assetserver.Options{Assets:assets}}); if err!=nil{panic(err)}}
GO
go mod tidy
go build -tags "desktop production webkit2_41" -o app main.go
probe wails 2.17.8 ./app
