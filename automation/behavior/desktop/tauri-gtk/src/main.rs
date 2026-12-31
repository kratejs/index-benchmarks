use serde_json::json;
use std::{
    fs,
    process::Command,
    sync::atomic::{AtomicBool, Ordering},
    thread,
    time::Duration,
};
use tauri::{
    Manager, PhysicalSize, Theme,
    menu::{Menu, MenuItem, Submenu},
};
use tauri_plugin_clipboard_manager::ClipboardExt;
use tauri_plugin_global_shortcut::GlobalShortcutExt;
use tauri_plugin_window_state::{AppHandleExt, StateFlags};

static FIRST: AtomicBool = AtomicBool::new(false);
static SECOND: AtomicBool = AtomicBool::new(false);
static KEY: AtomicBool = AtomicBool::new(false);
static ZOOM: AtomicBool = AtomicBool::new(false);
static SEEN: AtomicBool = AtomicBool::new(false);
fn pause(ms: u64) {
    thread::sleep(Duration::from_millis(ms));
}

#[tauri::command]
fn zoomed(before: f64, after: f64) {
    eprintln!("viewport width {before} to {after}");
    ZOOM.store(
        before > 100. && (before - 2. * after).abs() < 5.,
        Ordering::SeqCst,
    );
    SEEN.store(true, Ordering::SeqCst);
}
#[tauri::command]
fn start(window: tauri::WebviewWindow, value: i32) {
    if FIRST.swap(true, Ordering::SeqCst) {
        return;
    }
    let app = window.app_handle().clone();
    thread::spawn(move || {
        pause(450);
        if std::env::args().any(|s| s == "--restore") {
            let size = window.inner_size().unwrap_or_default();
            fs::write("restored.txt", size.width.to_string()).unwrap();
            app.exit(0);
            return;
        }
        if std::env::args().any(|s| s == "--second") {
            app.exit(2);
            return;
        }
        let monitors = window.available_monitors().unwrap_or_default();
        let display = monitors
            .iter()
            .any(|m| m.size().width == 1280 && m.size().height == 900);
        let theme = matches!(window.theme(), Ok(Theme::Light) | Ok(Theme::Dark));
        let clipboard = app.clipboard().write_text("local café").is_ok()
            && app.clipboard().read_text().as_deref().ok() == Some("local café");
        let shortcut = "Ctrl+Shift+K";
        let mut key = false;
        if app
            .global_shortcut()
            .on_shortcut(shortcut, |_, _, _| KEY.store(true, Ordering::SeqCst))
            .is_ok()
        {
            pause(180);
            let sent = Command::new("xdotool")
                .args(["key", "ctrl+shift+k"])
                .status()
                .is_ok_and(|v| v.success());
            pause(350);
            key = sent
                && KEY.load(Ordering::SeqCst)
                && app.global_shortcut().unregister(shortcut).is_ok()
                && !app.global_shortcut().is_registered(shortcut);
        }
        let single = Command::new(std::env::current_exe().unwrap())
            .arg("--second")
            .status()
            .is_ok_and(|v| v.success())
            && SECOND.load(Ordering::SeqCst);
        window.eval("window.beforeWidth=window.innerWidth").unwrap();
        pause(180);
        if window.set_zoom(2.).is_ok() {
            pause(350);
            window.eval("window.__TAURI__.core.invoke('zoomed',{before:window.beforeWidth,after:window.innerWidth})").unwrap();
            for _ in 0..30 {
                if SEEN.load(Ordering::SeqCst) {
                    break;
                }
                pause(100);
            }
            let _ = window.set_zoom(1.);
        }
        let menu_result = (|| -> tauri::Result<bool> {
            let item = MenuItem::new(&app, "Open", true, None::<&str>)?;
            let sub = Submenu::with_items(&app, "File", true, &[&item])?;
            let menu = Menu::with_items(&app, &[&sub])?;
            window.set_menu(menu)?;
            item.set_text("Read")?;
            Ok(window.is_menu_visible()? && item.text()? == "Read" && sub.items()?.len() == 1)
        })();
        let menu = menu_result.unwrap_or(false);
        let _ = window.remove_menu();
        pause(150);
        let changed = window.set_size(PhysicalSize::new(594, 380)).is_ok();
        pause(500);
        let width = window.inner_size().map(|s| s.width).unwrap_or_default();
        let stored = app.save_window_state(StateFlags::SIZE).is_ok();
        let results = json!({
          "Linux WebView integration":value==42,"Display information":display,
          "Dark theme":theme,"Clipboard access":clipboard,"Global shortcuts":key,
          "Single instance":single,"Page zoom":ZOOM.load(Ordering::SeqCst),
          "Native menus":menu,"Window management":changed&&width==594,
          "Window state restore":stored&&width==594
        });
        fs::write("out.json", results.to_string()).unwrap();
        app.exit(0);
    });
}
fn main() {
    if !cfg!(target_os = "linux")
        || std::env::var("GITHUB_ACTIONS").as_deref() != Ok("true")
        || std::env::var("DISPLAY").is_err()
    {
        panic!("This GUI fixture is only for Linux CI under Xvfb.");
    }
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|_, argv, _| {
            if argv.iter().any(|a| a == "--second") {
                SECOND.store(true, Ordering::SeqCst);
            }
        }))
        .plugin(tauri_plugin_clipboard_manager::init())
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .plugin(
            tauri_plugin_window_state::Builder::new()
                .with_state_flags(StateFlags::SIZE)
                .build(),
        )
        .invoke_handler(tauri::generate_handler![start, zoomed])
        .run(tauri::generate_context!())
        .expect("Tauri app");
}
