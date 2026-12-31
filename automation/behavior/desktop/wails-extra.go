package main

/*
#cgo pkg-config: gtk+-3.0
#include <gtk/gtk.h>

// Act on the native widgets installed by Wails, always on the GTK main thread.
static gboolean activate_item(GtkWidget *widget) {
 if (GTK_IS_MENU_ITEM(widget)) {
  GtkMenuItem *item=GTK_MENU_ITEM(widget);
  if (g_strcmp0(gtk_menu_item_get_label(item), "Run example")==0 &&
      gtk_widget_get_visible(widget) && gtk_widget_is_sensitive(widget)) {
   g_print("Activating GTK submenu item\n");
   gtk_menu_item_activate(item);
   return TRUE;
  }
  GtkWidget *sub=gtk_menu_item_get_submenu(item);
  if (sub && activate_item(sub)) return TRUE;
 }
 if (!GTK_IS_CONTAINER(widget)) return FALSE;
 GList *children=gtk_container_get_children(GTK_CONTAINER(widget));
 gboolean done=FALSE;
 for (GList *child=children; child && !done; child=child->next)
  done=activate_item(GTK_WIDGET(child->data));
 g_list_free(children);
 return done;
}

static gboolean exercise_widget(gpointer operation) {
 const int op=GPOINTER_TO_INT(operation);
 GList *windows=gtk_window_list_toplevels();
 gboolean done=FALSE;
 for (GList *n=windows; n && !done; n=n->next) {
  GtkWidget *w=GTK_WIDGET(n->data);
  if (!gtk_widget_get_mapped(w)) continue;
  if (op==1) {
   done=activate_item(w);
   continue;
  }
  if (op==2 && !GTK_IS_MESSAGE_DIALOG(w)) continue;
  if (op==3 && !GTK_IS_FILE_CHOOSER_DIALOG(w)) continue;
  const char *title=gtk_window_get_title(GTK_WINDOW(w));
  if (g_strcmp0(title, op==2 ? "Local confirmation" : "Local destination")) continue;
  GtkWidget *button=gtk_dialog_get_widget_for_response(GTK_DIALOG(w),
    op==2 ? GTK_RESPONSE_OK : GTK_RESPONSE_ACCEPT);
  if (!button || !GTK_IS_BUTTON(button) || !gtk_widget_is_sensitive(button)) continue;
  if (op==3) {
   char *filename=gtk_file_chooser_get_filename(GTK_FILE_CHOOSER(w));
   if (!filename) continue;
   g_print("Proposed file %s\n",filename);
   g_free(filename);
  }
  g_print("Clicking GTK dialog button for %s\n",title);
  gtk_button_clicked(GTK_BUTTON(button));
  done=TRUE;
 }
 g_list_free(windows);
 return done || op==1 ? G_SOURCE_REMOVE : G_SOURCE_CONTINUE;
}

static void schedule_widget(int op) {
 g_timeout_add(op==3 ? 800 : 250,exercise_widget,GINT_TO_POINTER(op));
}
*/
import "C"

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"time"

	"github.com/godbus/dbus/v5"
	"github.com/wailsapp/wails/v2"
	"github.com/wailsapp/wails/v2/pkg/menu"
	"github.com/wailsapp/wails/v2/pkg/menu/keys"
	"github.com/wailsapp/wails/v2/pkg/options"
	"github.com/wailsapp/wails/v2/pkg/options/assetserver"
	rt "github.com/wailsapp/wails/v2/pkg/runtime"
)

//go:embed all:web
var assets embed.FS

type inbox struct{ received chan string }

func (i *inbox) Notify(_ string, _ uint32, _ string, title string, body string, _ []string, _ map[string]dbus.Variant, _ int32) (uint32, *dbus.Error) {
	i.received <- title + " " + body
	return 314, nil
}

func hear(c <-chan string) string {
	select {
	case msg := <-c:
		return msg
	case <-time.After(3 * time.Second):
		return "timeout"
	}
}

func notify(ctx context.Context) string {
	const name = "org.freedesktop.Notifications"
	const path = dbus.ObjectPath("/org/freedesktop/Notifications")
	bus, err := dbus.ConnectSessionBus()
	if err != nil {
		return err.Error()
	}
	defer bus.Close()
	i := &inbox{make(chan string, 1)}
	err = bus.Export(i, path, name)
	if err != nil {
		return err.Error()
	}
	reply, err := bus.RequestName(name, dbus.NameFlagDoNotQueue)
	if err != nil || reply != dbus.RequestNameReplyPrimaryOwner {
		return "test service unavailable"
	}
	if err = rt.InitializeNotifications(ctx); err != nil {
		return err.Error()
	}
	defer rt.CleanupNotifications(ctx)
	callback := make(chan string, 1)
	rt.OnNotificationResponse(ctx, func(result rt.NotificationResult) { callback <- result.Response.ID })
	if err = rt.SendNotification(ctx, rt.NotificationOptions{ID: "note-1", Title: "Local", Body: "message"}); err != nil {
		return err.Error()
	}
	if err = bus.Emit(path, name+".ActionInvoked", uint32(314), "default"); err != nil {
		return err.Error()
	}
	return hear(i.received) + " " + hear(callback)
}

func main() {
	if runtime.GOOS != "linux" || os.Getenv("RUNNER_ENVIRONMENT") != "github-hosted" || os.Getenv("DISPLAY") == "" || os.Getenv("DBUS_SESSION_BUS_ADDRESS") == "" {
		panic("Requires isolated CI")
	}
	items := menu.NewMenu()
	seen := make(chan string, 1)
	items.AddSubmenu("Tests").AddText("Run example", keys.CmdOrCtrl("j"), func(*menu.CallbackData) { seen <- "activated" })
	second := make(chan string, 1)
	single := &options.SingleInstanceLock{UniqueId: "indexprobe", OnSecondInstanceLaunch: func(data options.SecondInstanceData) {
		if len(data.Args) == 1 {
			second <- data.Args[0]
		}
	}}
	values := map[string]string{}
	record := func(k, v string) {
		values[k] = v
		b, err := json.Marshal(values)
		if err != nil {
			panic(err)
		}
		if err = os.WriteFile(os.Args[1], b, 0600); err != nil {
			panic(err)
		}
		fmt.Println(k, v)
	}
	err := wails.Run(&options.App{
		Width: 480, Height: 340, Title: "Local probe", Menu: items, SingleInstanceLock: single,
		AssetServer: &assetserver.Options{Assets: assets},
		OnDomReady: func(ctx context.Context) {
			go func() {
				defer rt.Quit(ctx)
				if os.Args[1] == "--relay" {
					return
				}
				time.Sleep(600 * time.Millisecond)
				p, _ := os.Executable()
				// The Linux launcher exits 1 after successful forwarding, so check the callback too.
				limit, cancel := context.WithTimeout(context.Background(), 7*time.Second)
				defer cancel()
				cmd := exec.CommandContext(limit, p, "--relay")
				_ = cmd.Run()
				if cmd.ProcessState != nil {
					record("Single instance", fmt.Sprintf("%d %s", cmd.ProcessState.ExitCode(), hear(second)))
				} else {
					record("Single instance", "no process")
				}
				record("Notifications", notify(ctx))
				home := os.Getenv("HOME")
				if exe, err := exec.LookPath("xdg-open"); err == nil && exe == filepath.Join(home, "bin", "xdg-open") {
					rt.BrowserOpenURL(ctx, "https://example.invalid/local")
					args, _ := os.ReadFile(filepath.Join(home, "url"))
					record("Open external URLs", string(args))
				}
				ready := make(chan string, 1)
				print := make(chan string, 1)
				rt.EventsOnce(ctx, "print-armed", func(...interface{}) { ready <- "ready" })
				rt.EventsOnce(ctx, "print-called", func(...interface{}) { print <- "requested" })
				rt.WindowExecJS(ctx, "window.print=()=>window.runtime.EventsEmit('print-called',1);window.runtime.EventsEmit('print-armed',1)")
				if hear(ready) == "ready" {
					rt.WindowPrint(ctx)
				}
				record("Printing", hear(print))
				C.schedule_widget(1)
				record("Native menus", hear(seen))
				C.schedule_widget(2)
				val, err := rt.MessageDialog(ctx, rt.MessageDialogOptions{Type: rt.InfoDialog, Title: "Local confirmation", Message: "Continue?"})
				if err != nil {
					val = err.Error()
				}
				record("Native dialogs", val)
				C.schedule_widget(3)
				file, err := rt.SaveFileDialog(ctx, rt.SaveDialogOptions{Title: "Local destination", DefaultFilename: "result.txt", DefaultDirectory: home})
				record("File dialogs", fmt.Sprint(err == nil && file == filepath.Join(home, "result.txt")))
			}()
		},
	})
	if err != nil {
		panic(err)
	}
}
