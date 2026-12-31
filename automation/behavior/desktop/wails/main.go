package main

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"github.com/wailsapp/wails/v2"
	"github.com/wailsapp/wails/v2/pkg/logger"
	"github.com/wailsapp/wails/v2/pkg/options"
	"github.com/wailsapp/wails/v2/pkg/options/assetserver"
	rt "github.com/wailsapp/wails/v2/pkg/runtime"
	"os"
	"runtime"
	"sync/atomic"
	"time"
)

//go:embed all:web
var assets embed.FS

type capture struct {
	logger.Logger
	seen atomic.Bool
}

func (l *capture) Info(msg string) {
	if msg == "index-log" {
		l.seen.Store(true)
	}
}
func main() {
	if runtime.GOOS != "linux" || os.Getenv("CI") != "true" || os.Getenv("DISPLAY") == "" {
		panic("run in the Linux CI launcher only")
	}
	log := &capture{Logger: logger.NewDefaultLogger()}
	var started, ready, shutdown atomic.Bool
	values := map[string]string{}
	err := wails.Run(&options.App{
		Width: 400, Height: 320, Title: "Local test", AssetServer: &assetserver.Options{Assets: assets}, Logger: log, LogLevelProduction: logger.INFO,
		OnStartup:  func(ctx context.Context) { started.Store(true) },
		OnShutdown: func(ctx context.Context) { shutdown.Store(true) },
		OnDomReady: func(ctx context.Context) {
			ready.Store(true)
			go func() {
				defer rt.Quit(ctx)
				time.Sleep(300 * time.Millisecond)
				result := make(chan string, 1)
				rt.EventsOnce(ctx, "probe-result", func(fields ...interface{}) { result <- fmt.Sprint(fields[0]) })
				rt.WindowExecJS(ctx, "window.runtime.EventsEmit('probe-result', String(Number(document.getElementById('value').textContent)*2))")
				select {
				case value := <-result:
					values["Host process messaging"] = value
				case <-time.After(5 * time.Second):
					values["Host process messaging"] = "timeout"
				}
				values["Linux WebView integration"] = fmt.Sprint(values["Host process messaging"] == "42")
				rt.WindowSetSize(ctx, 540, 340)
				time.Sleep(450 * time.Millisecond)
				width, height := rt.WindowGetSize(ctx)
				values["Window management"] = fmt.Sprintf("%dx%d", width, height)
				ss, e := rt.ScreenGetAll(ctx)
				values["Display information"] = fmt.Sprint(e == nil && len(ss) > 0 && ss[0].Size.Width > 0)
				if err := rt.ClipboardSetText(ctx, "café"); err == nil {
					values["Clipboard access"], _ = rt.ClipboardGetText(ctx)
				}
				rt.LogInfo(ctx, "index-log")
				values["Logging"] = fmt.Sprint(log.seen.Load())
			}()
		},
	})
	if err != nil {
		panic(err)
	}
	values["Application lifecycle"] = fmt.Sprint(started.Load() && ready.Load() && shutdown.Load())
	data, e := json.Marshal(values)
	if e != nil {
		panic(e)
	}
	if err := os.WriteFile(os.Args[1], data, 0600); err != nil {
		panic(err)
	}
}
