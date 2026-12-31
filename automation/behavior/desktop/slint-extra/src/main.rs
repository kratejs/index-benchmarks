use i_slint_backend_testing::{self as testing, AccessibleRole, ElementHandle, MotionPreference};
use serde_json::{Value, json};
use slint::{
    ComponentHandle, DataTransfer, LogicalPosition, PhysicalSize,
    platform::{PointerEventButton, WindowEvent},
};
use std::{collections::BTreeMap, time::Duration};
slint::slint! {
 #[edition = "1.19"]
 import {Button, LineEdit} from "std-widgets.slint";
 export component Demo inherits Window {
  width:320px;height:240px;
  out property <int> activations;
  out property <string> translated: @tr("Save");
  click:=Button {x:2px;y:4px;width:122px;height:42px;text:"Commit";clicked=>{root.activations+=1;}}
  src:=LineEdit{x:4px;y:55px;width:142px;height:40px;text:"café";}
  dst:=LineEdit{x:160px;y:55px;width:142px;height:40px;}
  out property<string> pasted:dst.text;
  public function transfer(){src.select-all(); src.copy();dst.paste();}
  in property <bool> move;
  out property <float> offset:box.x / 1px;
  box:=Rectangle {x:root.move ? 120px : 0px;y:100px;height:8px;width:4px;background:red;animate x{duration:200ms;easing:linear;}}
  in property <data-transfer> payload;
  out property <bool> finished;
  out property <data-transfer> delivered;
  DragArea {x:5px;y:135px;width:100px;height:80px;allow-copy:true;data:root.payload;
    drag-finished(action)=>{root.finished=action==DragAction.copy;}
  }
  DropArea {x:165px;y:135px;width:100px;height:80px;
    can-drop(event)=>{ return DragAction.copy; }
    dropped(event)=>{root.delivered=event.data;return DragAction.copy;}
  }
 }
}
fn main() {
    testing::init_no_event_loop();
    let mut rows = BTreeMap::<String, Value>::new();
    for _ in 0..2 {
        let mut record = |name: &str, scope: &str, ok: bool| {
            let row=rows.entry(name.into()).or_insert_with(||json!({
    "id":"slint","track":"native","name":name,"version":"1.19.1",
    "scenario":format!("Slint with the internal Rust test backend. {scope}"),"actual":[],"expected":"true"}));
            row["actual"]
                .as_array_mut()
                .unwrap()
                .push(Value::String(ok.to_string()));
        };
        testing::set_motion_preference(MotionPreference::NoPreference);
        let app = Demo::new().unwrap();
        app.show().unwrap();
        app.window().set_size(PhysicalSize::new(320, 240));
        let items = ElementHandle::find_by_accessible_label(&app, "Commit").collect::<Vec<_>>();
        record(
            "Accessible roles",
            "Query a button by accessible name and check its role. No screen reader launched.",
            items.len() == 1 && items[0].accessible_role() == Some(AccessibleRole::Button),
        );
        if items.len() == 1 {
            items[0].invoke_accessible_default_action();
        }
        record(
            "UI testing",
            "Use the preliminary ElementHandle API to find a button, invoke its accessible action and verify the callback. No Python add-on tested.",
            app.get_activations() == 1,
        );
        app.invoke_transfer();
        record(
            "Clipboard access",
            "Copy selected Unicode text between two LineEdit controls using the in-memory test clipboard.",
            app.get_pasted() == "café",
        );
        let _ = slint::select_bundled_translation("en");
        let en = app.get_translated();
        let ok = slint::select_bundled_translation("de").is_ok();
        let de = app.get_translated();
        eprintln!("Translations {en} {de} {ok}");
        record(
            "Internationalization",
            "Compile a German PO file and switch a translated property from English to German at runtime.",
            ok && en == "Save" && de == "Speichern",
        );
        let start = app.get_offset();
        app.set_move(true);
        let _ = app.get_offset();
        testing::mock_elapsed_time(Duration::from_millis(100));
        let mid = app.get_offset();
        testing::mock_elapsed_time(Duration::from_millis(150));
        let end = app.get_offset();
        testing::set_motion_preference(MotionPreference::Reduced);
        app.set_move(false);
        let reduced = app.get_offset();
        eprintln!("Moving {start} {mid} {end} {reduced}");
        record(
            "Reduced motion",
            "Compare a half-complete animation with the immediate transition under a simulated reduced-motion preference.",
            start == 0. && mid > 0. && mid < 120. && end == 120. && reduced == 0.,
        );
        let mut transfer = DataTransfer::default();
        transfer.set_plain_text("delivery".into());
        app.set_payload(transfer);
        let button = PointerEventButton::Left;
        let pos = |x: f32| LogicalPosition::new(x, 170.);
        let send = |event| app.window().dispatch_event(event);
        send(WindowEvent::PointerMoved { position: pos(15.) });
        send(WindowEvent::PointerPressed {
            position: pos(15.),
            button,
        });
        for x in (20..=220).step_by(5) {
            send(WindowEvent::PointerMoved {
                position: pos(x as f32),
            });
        }
        send(WindowEvent::PointerReleased {
            position: pos(220.),
            button,
        });
        record(
            "Drag and drop",
            "Move synthetic pointer input from DragArea to DropArea. Check the copied text and the completion action within this application.",
            app.get_finished()
                && app
                    .get_delivered()
                    .plain_text()
                    .is_ok_and(|s| s == "delivery"),
        );
        app.hide().unwrap();
    }
    std::fs::write(
        std::env::var("CHECKS_OUT").unwrap(),
        serde_json::to_vec_pretty(&rows.into_values().collect::<Vec<_>>()).unwrap(),
    )
    .unwrap();
}
