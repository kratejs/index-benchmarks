package main

import (
	"embed"
	"github.com/wailsapp/wails/v2"
	"github.com/wailsapp/wails/v2/pkg/options"
	"github.com/wailsapp/wails/v2/pkg/options/assetserver"
	"os"
)

type Item struct {
	Label string `json:"label"`
}
type Inventory struct{}

func (*Inventory) Read(id int) Item { return Item{"value"} }

//go:embed all:frontend/dist
var files embed.FS

func main() {
	if forBindings || os.Getenv("START_SAMPLE_WINDOW") == "1" {
		if err := wails.Run(&options.App{Bind: []interface{}{&Inventory{}}, AssetServer: &assetserver.Options{Assets: files}}); err != nil {
			panic(err)
		}
	}
}
