use serde_json::json;
use std::collections::BTreeMap;
use std::fs;
use tauri::test::{INVOKE_KEY, get_ipc_response, mock_builder, mock_context, noop_assets};
use tauri::{Emitter, Listener, Manager, WebviewWindowBuilder};
use tauri_plugin_fs::FsExt;
use tauri_plugin_log::{Target, TargetKind};
use tauri_plugin_shell::ShellExt;
use tauri_plugin_store::StoreExt;

#[tauri::command]
fn times_two(n: i32) -> i32 {
    n * 2
}

fn main() {
    let home = std::env::current_dir().unwrap();
    let mut rows = BTreeMap::new();
    let mut check = |name: &str, scope: &str, ok: bool| {
        rows.insert(name.to_string(), (scope.to_string(), ok));
    };
    let probe = tauri::plugin::Builder::<tauri::test::MockRuntime>::new("sample")
        .setup(|app, _| {
            assert!(
                app.path()
                    .app_config_dir()
                    .unwrap()
                    .starts_with(std::env::current_dir().unwrap()),
                "expected isolated configuration directory"
            );
            app.manage(37_i32);
            Ok(())
        })
        .build();
    let mut context = mock_context(noop_assets());
    context.config_mut().identifier = "org.example.index-tauri-fixture".into();
    context
        .config_mut()
        .plugins
        .0
        .insert("sql".into(), json!({"preload":["sqlite:sample.db"]}));
    let permission=serde_json::from_value(json!({"permission":[{"identifier":"allow-double","description":"Double a value","commands":{"allow":["times_two"]}}]})).unwrap();
    let manifest = tauri_utils::acl::manifest::Manifest::new(vec![permission], None);
    let acl = BTreeMap::from([(tauri_utils::acl::APP_ACL_KEY.to_string(), manifest)]);
    let capability=serde_json::from_value(json!({"identifier":"main-only","description":"Main window may double a number","windows":["main"],"permissions":["allow-double"]})).unwrap();
    let caps = BTreeMap::from([("main-only".to_string(), capability)]);
    let resolved = tauri_utils::acl::resolved::Resolved::resolve(
        &acl,
        caps,
        tauri_utils::platform::Target::current(),
    )
    .unwrap();
    *context.runtime_authority_mut() = tauri::runtime_authority!(acl, resolved);
    let migration = tauri_plugin_sql::Migration {
        version: 1,
        description: "set up sample data",
        sql: "CREATE TABLE sample (name TEXT); INSERT INTO sample(name) VALUES ('receipt');",
        kind: tauri_plugin_sql::MigrationKind::Up,
    };
    let app = mock_builder()
        .plugin(probe)
        .plugin(
            tauri_plugin_sql::Builder::new()
                .add_migrations("sqlite:sample.db", vec![migration])
                .build(),
        )
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(
            tauri_plugin_log::Builder::new()
                .targets([Target::new(TargetKind::Folder {
                    path: home.join("logs"),
                    file_name: Some("record".into()),
                })])
                .level(log::LevelFilter::Info)
                .build(),
        )
        .invoke_handler(tauri::generate_handler![times_two])
        .build(context)
        .unwrap();
    check(
        "Plugin API",
        "Register a custom plugin and check the state it added during application setup.",
        *app.state::<i32>() == 37,
    );
    let main = WebviewWindowBuilder::new(&app, "main", Default::default())
        .build()
        .unwrap();
    let secondary = WebviewWindowBuilder::new(&app, "second", Default::default())
        .build()
        .unwrap();
    check(
        "Multiple windows",
        "Create two simulated windows and verify both labels in the app’s window registry. No OS window lifecycle tested.",
        app.webview_windows().len() == 2 && main.label() == "main" && secondary.label() == "second",
    );
    let request = || tauri::webview::InvokeRequest {
        cmd: "times_two".into(),
        callback: tauri::ipc::CallbackFn(1),
        error: tauri::ipc::CallbackFn(2),
        url: "tauri://localhost".parse().unwrap(),
        body: tauri::ipc::InvokeBody::Json(json!({"n":21})),
        headers: Default::default(),
        invoke_key: INVOKE_KEY.into(),
    };
    let response = get_ipc_response(&main, request()).map(|x| x.deserialize::<i32>().unwrap());
    let denied = get_ipc_response(&secondary, request())
        .err()
        .map(|e| e.to_string())
        .unwrap_or_default();
    eprintln!("Second window response: {denied}");
    check(
        "Window permissions",
        "Resolve a capability for the main window only. Send identical Rust command invocations from two simulated windows and verify one succeeds and one is denied.",
        response == Ok(42) && denied.contains("not allowed"),
    );
    let (tx, rx) = std::sync::mpsc::channel();
    app.listen("answer", move |e| tx.send(e.payload().to_string()).unwrap());
    app.emit("answer", 42).unwrap();
    check(
        "Host process messaging",
        "Invoke a registered Rust command through the Tauri IPC test harness, deserialize its result and observe an emitted event.",
        response == Ok(42) && rx.try_recv().as_deref() == Ok("42"),
    );
    let file = home.join("input.txt");
    fs::write(&file, "sample").unwrap();
    let scope = app.fs_scope();
    scope.allow_file(&file).unwrap();
    let content = app.fs().read_to_string(file.clone()).unwrap();
    check(
        "File system API",
        "Use the filesystem plugin’s Rust API to grant scope to a temporary file, check a sibling is outside scope and read the contents. No frontend ACL tested.",
        scope.is_allowed(&file) && !scope.is_allowed(home.join("other.txt")) && content == "sample",
    );
    let store = app
        .store_builder(home.join("prefs.json"))
        .disable_auto_save()
        .build()
        .unwrap();
    store.set("appearance", json!("dark"));
    store.save().unwrap();
    store.set("appearance", json!("light"));
    store.reload().unwrap();
    check(
        "Persistent settings",
        "Write a setting through the Store plugin, save to disk, overwrite memory and reload the saved value.",
        store.get("appearance") == Some(json!("dark")),
    );
    let child = tauri::async_runtime::block_on(app.shell().command("/bin/echo").arg("ok").output())
        .unwrap();

    fs::write(
        "child.json",
        json!({"code":child.status.code(),"stdout":String::from_utf8_lossy(&child.stdout)})
            .to_string(),
    )
    .unwrap();
    check(
        "Child processes",
        "Run /bin/echo ok via Shell plugin 2.6.0 and compare the exit code and exact stdout. No JS permissions tested.",
        child.status.success() && child.stdout == b"ok\n",
    );
    log::info!("record-7");
    log::logger().flush();
    check(
        "Logging",
        "Configure the Log plugin with a temporary folder and read back an info message.",
        fs::read_to_string(home.join("logs/record.log"))
            .unwrap_or_default()
            .contains("record-7"),
    );
    fs::write("out.json", serde_json::to_string_pretty(&rows).unwrap()).unwrap();
}
