use std::{env, fs, path::PathBuf, thread, time::Duration};
use tauri::{
    AppHandle, PhysicalPosition, PhysicalSize, RunEvent, Url, WebviewBuilder, WebviewUrl,
    WindowBuilder, webview::DownloadEvent,
};
use tauri_plugin_autostart::ManagerExt;
use tauri_plugin_deep_link::DeepLinkExt;
use tauri_plugin_opener::OpenerExt;

fn wait_for(mut f: impl FnMut() -> bool) -> bool {
    for _ in 0..65 {
        if f() {
            return true;
        }
        thread::sleep(Duration::from_millis(100));
    }
    false
}
fn record(key: &str, val: impl ToString) {
    let value = val.to_string();
    eprintln!("{key} -> {value}");
    fs::write(key, value).unwrap();
}
#[tauri::command]
fn observed(value: String) {
    record("http", value)
}
fn run(app: AppHandle) -> tauri::Result<()> {
    let dir = env::current_dir()?;
    let home = dir.join("home");
    if env::var_os("HOME").map(PathBuf::from).as_ref() != Some(&home)
        || env::var_os("XDG_CONFIG_HOME").map(PathBuf::from) != Some(home.join(".config"))
    {
        panic!("Need temporary profile")
    }
    let launch = app.autolaunch();
    let enabled = launch.enable().is_ok() && launch.is_enabled().unwrap_or(false);
    let has_entry = fs::read_dir(home.join(".config/autostart")).is_ok_and(|mut entries| {
        entries.any(|p| {
            p.is_ok_and(|p| {
                fs::read_to_string(p.path())
                    .is_ok_and(|s| s.contains("index-tauri-network") && s.contains("--at-login"))
            })
        })
    });
    let disabled = launch.disable().is_ok() && !launch.is_enabled().unwrap_or(true);
    record("login", enabled && has_entry && disabled);
    let link = app.deep_link().get_current().ok().flatten();
    let accepted =
        link.is_some_and(|urls| urls.len() == 1 && urls[0].as_str() == "localprobe://item/42");
    let registered = app.deep_link().register("localprobe").is_ok()
        && fs::read_to_string(home.join("data/applications/index-tauri-network-handler.desktop"))
            .is_ok_and(|s| s.contains("x-scheme-handler/localprobe") && s.contains(" %u"));
    record("deeplink", accepted && registered);
    let url = "https://example.invalid/test";
    let launched = app
        .opener()
        .open_url(
            url,
            Some(dir.join("recorder").to_string_lossy().into_owned()),
        )
        .is_ok();
    record(
        "opener",
        launched && wait_for(|| fs::read_to_string("opened").is_ok_and(|s| s == url)),
    );
    let host = WindowBuilder::new(&app, "host")
        .title("Loopback")
        .inner_size(640., 300.)
        .build()?;
    let left_url: Url = "http://127.0.0.1:19741/left".parse().unwrap();
    let right_url: Url = "http://127.0.0.1:19741/right".parse().unwrap();
    let holder = dir.join("download.bin");
    // Wry attaches download handlers to the WebKit context. The first webview
    // on a shared context already has a default destination handler.
    let data_dir = home.join("downloads-view");
    fs::create_dir_all(&data_dir)?;
    let first = WebviewBuilder::new("left", WebviewUrl::External(left_url.clone()))
        .data_directory(data_dir)
        .on_download(move |_, event| match event {
            DownloadEvent::Requested { url, destination }
                if url.as_str() == "http://127.0.0.1:19741/file" =>
            {
                *destination = holder.clone();
                record("requested", true);
                true
            }
            DownloadEvent::Finished { url, path, success } => {
                eprintln!("Finished {url} at {path:?}");
                record(
                    "completed",
                    success && url.as_str() == "http://127.0.0.1:19741/file",
                );
                true
            }
            DownloadEvent::Requested { url, .. } => {
                eprintln!("Unexpected request for {url}");
                false
            }
            _ => false,
        });
    let left = host.add_child(
        first,
        PhysicalPosition::new(0, 0),
        PhysicalSize::new(260, 300),
    )?;
    let right = host.add_child(
        WebviewBuilder::new("right", WebviewUrl::External(right_url.clone())),
        PhysicalPosition::new(260, 0),
        PhysicalSize::new(380, 300),
    )?;
    let loaded = wait_for(|| dir.join("left.width").is_file() && dir.join("right.width").is_file());
    record(
        "remote",
        loaded && left.url()? == left_url && right.url()? == right_url,
    );
    record(
        "panes",
        host.webviews().len() == 2
            && fs::read_to_string("left.width").unwrap_or_default() == "260"
            && fs::read_to_string("right.width").unwrap_or_default() == "380",
    );
    let mut cookie = None;
    let found = wait_for(|| {
        cookie = left.cookies_for_url(left_url.clone()).ok().and_then(|c| {
            c.into_iter()
                .find(|s| s.name() == "local_cookie" && s.value() == "sample")
        });
        cookie.is_some()
    });
    let removed = found
        && left.delete_cookie(cookie.unwrap()).is_ok()
        && wait_for(|| {
            left.cookies_for_url(left_url.clone())
                .is_ok_and(|v| v.iter().all(|s| s.name() != "local_cookie"))
        });
    record("cookies", removed);
    left.eval("document.getElementById('download').click()")?;
    let done = wait_for(|| fs::read_to_string("completed").is_ok_and(|s| !s.is_empty()));
    let requested = dir.join("requested").is_file();
    let completed = done && fs::read_to_string("completed").unwrap_or_default() == "true";
    let saved = fs::read("download.bin").unwrap_or_default() == b"checked";
    record(
        "download",
        format!("requested={requested}, completed={completed}, bytes={saved}"),
    );
    wait_for(|| dir.join("http").is_file());
    Ok(())
}
fn main() {
    if !cfg!(target_os = "linux")
        || env::var("RUNNER_ENVIRONMENT").as_deref() != Ok("github-hosted")
        || env::var_os("DISPLAY").is_none()
    {
        panic!("Requires hosted Linux CI with Xvfb")
    }
    tauri::Builder::default()
        .plugin(
            tauri_plugin_autostart::Builder::new()
                .arg("--at-login")
                .build(),
        )
        .plugin(tauri_plugin_deep_link::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_http::init())
        .invoke_handler(tauri::generate_handler![observed])
        .build(tauri::generate_context!())
        .unwrap()
        .run(|app, event| match event {
            RunEvent::Ready => {
                record("ready", true);
                let app = app.clone();
                thread::spawn(move || {
                    if let Err(e) = run(app.clone()) {
                        eprintln!("fixture {e}")
                    }
                    app.exit(0);
                });
            }
            RunEvent::ExitRequested { .. } => record("exiting", true),
            RunEvent::Exit => record("exit", true),
            _ => {}
        });
}
