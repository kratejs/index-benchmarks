// Extra test-only source for packages/native/sdk/window in a temporary tree.
package window

import (
	"github.com/kratejs/krate/packages/native/krate"
	"github.com/kratejs/krate/packages/native/sdk/internal/bridge"
	"github.com/kratejs/krate/packages/native/sdk/internal/codec"
	"github.com/kratejs/krate/packages/native/wire"
	"os"
	"path/filepath"
	"testing"
)

func TestLocalWindowState(t *testing.T) {
	expectedRoot := os.Getenv("ISOLATED_PROFILE")
	if expectedRoot == "" {
		t.Fatal("missing profile")
	}
	if local, err := filepath.Rel(expectedRoot, StateDir()); err != nil || !filepath.IsLocal(local) {
		t.Fatalf("expected temporary profile, got %q", StateDir())
	}
	table := bridge.NewTable()
	bridge.SetLocal(table)
	defer bridge.SetLocal(nil)
	var state State
	for _, id := range []string{IDState, IDSetSize, IDSetPosition, IDMaximize, IDSetFullscreen} {
		table.Func(id, Permission, true, func(_ krate.Ctx, d *wire.Decoder, e *wire.Encoder) error {
			args := codec.Args(d, id)
			if args.String() != "main" {
				t.Fatal("wrong target")
			}
			switch id {
			case IDState:
				encodeState(e, state)
			case IDSetSize:
				state.Width = int(args.Int())
				state.Height = int(args.Int())
			case IDSetPosition:
				state.X = int(args.Int())
				state.Y = int(args.Int())
			case IDMaximize:
				state.Maximized = true
			case IDSetFullscreen:
				state.Fullscreen = args.Bool()
			}
			if id != IDState {
				e.Null()
			}
			return args.Done()
		})
	}
	cases := map[string]State{
		"normal":    {Width: 562, Height: 418, X: 41, Y: 58},
		"maximized": {Maximized: true},
		"full":      {Fullscreen: true},
	}
	for key, want := range cases {
		if os.Getenv("STATE_PHASE") == "save" {
			state = want
			if err := SaveState(Main(), key); err != nil {
				t.Fatal(err)
			}
		} else {
			state = State{}
			ok, err := RestoreState(Main(), key)
			if !ok || err != nil || state != want {
				t.Fatalf("restore %s got %#v, err %v", key, state, err)
			}
		}
	}
}
