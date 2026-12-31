use serde_json::{Value, json};
use slint::platform::software_renderer::{MinimalSoftwareWindow, RepaintBufferType};
use slint::platform::{
    self, EventLoopProxy, Platform, PointerEventButton, WindowAdapter, WindowEvent,
};
use slint::{ComponentHandle, Image, LogicalPosition, PhysicalSize, Rgb8Pixel, SharedPixelBuffer};
use std::{cell::Cell, collections::BTreeMap, rc::Rc, sync::mpsc, time::Duration};
slint::slint! {
 #[edition = "1.19"]
 import { Switch, ScrollView, ListView } from "std-widgets.slint";
 export component Demo inherits Window {
    width: 320px;
    height: 240px;
    background: #20b070;
    in property <image> tile;
    in property <bool> done;
    in property <bool> slide;
    out property <bool> changed;
    out property <bool> checked: slider.checked;
    out property <string> key;
    out property <bool> focused: scope.has-focus;
    out property <bool> editing: field.has-focus;
    out property <string> entered: field.text;
    out property <float> offset: box.x / 1px;
    out property <float> scroll: scroller.content-y / 1px;
    public function choose-field() {field.focus();}
    public function choose-scope() {scope.focus();}
    public function move-down() {scroller.content-y=-90px;}
    Image {x: 12px;y: 12px;width: 24px;height: 24px; source:root.tile; }
    box:=Rectangle {x: root.slide?100px:0px; y: 65px;width: 20px;height: 20px;background: #ffffff;
       animate x {duration:100ms;easing:linear;} }
    slider:=Switch { x: 64px; y: 12px; width: 90px;height: 32px; toggled=>{root.changed=true;} }
    scope:=FocusScope { x: 5px; y: 90px; width: 20px;height: 20px;
        key-pressed(e)=>{root.key=e.text;accept} }
    field:=TextInput {x: 10px;y: 130px; width: 150px; height: 40px;}
    out property <int> instances;
    out property <int> largest;
    public function jump() { rows.content-y=-8000px; }
    rows:=ListView {x:180px;y:126px;width:120px;height:74px;
       for i in 1000: Rectangle { width:80px;height:20px;background:#505050;
          init => {root.instances += 1;root.largest=max(root.largest,i);}
       }
    }
    scroller:=ScrollView {x: 180px; y: 10px; width: 120px; height: 100px;content-height: 500px;
      Rectangle {width:50px;height:20px;y: 100px;x: 5px;background:#ffffff;}
    }
 }
}
type Callback = Box<dyn FnOnce() + Send>;
struct Proxy(mpsc::Sender<Callback>);
impl EventLoopProxy for Proxy {
    fn quit_event_loop(&self) -> Result<(), slint::EventLoopError> {
        Ok(())
    }
    fn invoke_from_event_loop(&self, event: Callback) -> Result<(), slint::EventLoopError> {
        self.0
            .send(event)
            .map_err(|_| slint::EventLoopError::EventLoopTerminated)
    }
}
struct Memory {
    window: Rc<MinimalSoftwareWindow>,
    time: Rc<Cell<u64>>,
    tx: mpsc::Sender<Callback>,
}
impl Platform for Memory {
    fn create_window_adapter(&self) -> Result<Rc<dyn WindowAdapter>, slint::PlatformError> {
        Ok(self.window.clone())
    }
    fn duration_since_start(&self) -> Duration {
        Duration::from_millis(self.time.get())
    }
    fn new_event_loop_proxy(&self) -> Option<Box<dyn EventLoopProxy>> {
        Some(Box::new(Proxy(self.tx.clone())))
    }
}
fn main() {
    let window = MinimalSoftwareWindow::new(RepaintBufferType::NewBuffer);
    let time = Rc::new(Cell::new(1u64));
    let advance = |ms| {
        time.set(time.get() + ms);
        platform::update_timers_and_animations();
    };
    let (tx, rx) = mpsc::channel();
    platform::set_platform(Box::new(Memory {
        window: window.clone(),
        time: time.clone(),
        tx,
    }))
    .unwrap();
    let mut rows = BTreeMap::<String, Value>::new();
    for _ in 0..2 {
        let mut test = |name: &str, scenario: &str, ok: bool| {
            let row=rows.entry(name.to_string()).or_insert_with(||json!({
     "id":"slint","track":"native","name":name,"version":"1.19.1","scenario":format!("Slint in-memory software window. {scenario}"),"expected":"true","actual":[]
   }));
            row["actual"]
                .as_array_mut()
                .unwrap()
                .push(Value::String(ok.to_string()));
        };
        let demo = Demo::new().unwrap();
        let mut tile = SharedPixelBuffer::<Rgb8Pixel>::new(3, 3);
        tile.make_mut_slice().fill(Rgb8Pixel::new(244, 30, 82));
        demo.set_tile(Image::from_rgb8(tile));
        demo.show().unwrap();
        window.dispatch_event(WindowEvent::ScaleFactorChanged { scale_factor: 1. });
        window.set_size(PhysicalSize::new(320, 240));
        window.dispatch_event(WindowEvent::WindowActiveChanged(true));
        advance(5);
        let mut pixels = vec![Rgb8Pixel::default(); 320 * 240];
        window.request_redraw();
        window.draw_if_needed(|r| {
            r.render(&mut pixels, 320);
        });
        test(
            "Software rendering",
            "Render the window to a CPU buffer and compare a background pixel against the declared color.",
            pixels[222 * 320 + 100] == Rgb8Pixel::new(32, 176, 112),
        );
        test(
            "Images",
            "Load a 3×3 RGB resource into an Image, scale it to 24×24 and verify the center pixel.",
            pixels[24 * 320 + 24] == Rgb8Pixel::new(244, 30, 82),
        );
        let frame = window.take_snapshot().unwrap();
        test(
            "Screenshot automation",
            "Capture a 320×240 snapshot and verify the RGB values at the center of the image tile.",
            frame.width() == 320
                && frame.height() == 240
                && &frame.as_bytes()[(24 * 320 + 24) * 4..][..3] == [244, 30, 82],
        );
        demo.invoke_choose_scope();
        let before = demo.get_focused();
        let tap = |s: &str| {
            window.dispatch_event(WindowEvent::KeyPressed { text: s.into() });
            window.dispatch_event(WindowEvent::KeyReleased { text: s.into() });
        };
        tap("z");
        test(
            "Keyboard events",
            "Send a Z key press and inspect the text delivered to the focused FocusScope.",
            demo.get_key() == "z",
        );
        demo.invoke_choose_field();
        test(
            "Focus management",
            "Move focus from a key handler into a TextInput and inspect both focus states.",
            before && !demo.get_focused() && demo.get_editing(),
        );
        tap("h");
        tap("i");
        test(
            "Text input",
            "Send two keys to a focused TextInput and inspect the resulting value.",
            demo.get_entered() == "hi",
        );
        let position = LogicalPosition::new(80., 26.);
        let button = PointerEventButton::Left;
        window.dispatch_event(WindowEvent::PointerMoved { position });
        window.dispatch_event(WindowEvent::PointerPressed { position, button });
        window.dispatch_event(WindowEvent::PointerReleased { position, button });
        test(
            "Switch controls",
            "Press and release the switch and check its toggled callback and checked state.",
            demo.get_changed() && demo.get_checked(),
        );
        demo.invoke_move_down();
        let view = window.take_snapshot().unwrap();
        test(
            "Scroll views",
            "Move a ScrollView down by 90 pixels and verify the previously hidden white rectangle is visible.",
            &frame.as_bytes()[(32 * 320 + 198) * 4..][..3] != [255, 255, 255]
                && demo.get_scroll() == -90.
                && &view.as_bytes()[(32 * 320 + 198) * 4..][..3] == [255, 255, 255],
        );
        let visible = demo.get_instances();
        demo.invoke_jump();
        let _ = window.take_snapshot().unwrap();
        test(
            "Virtualized lists",
            "Count created delegates in a 1,000-row ListView before and after scrolling past 300 rows.",
            visible > 0 && visible < 50 && demo.get_largest() > 300 && demo.get_instances() < 100,
        );
        let fired = Rc::new(Cell::new(0));
        let count = fired.clone();
        slint::Timer::single_shot(Duration::from_millis(20), move || {
            count.set(count.get() + 1)
        });
        let initial = demo.get_offset();
        demo.set_slide(true);
        demo.get_offset();
        advance(10);
        let early = fired.get() == 0;
        advance(40);
        let mid = demo.get_offset();
        advance(100);
        test(
            "Animation",
            "Advance a simulated clock through a linear transition and check start, midpoint and final positions.",
            initial == 0. && (mid - 50.).abs() < 2. && demo.get_offset() == 100.,
        );
        test(
            "UI timers",
            "Use the platform clock to check that a 20 ms one-shot timer waits for its deadline and fires once.",
            early && fired.get() == 1,
        );
        let weak = demo.as_weak();
        std::thread::spawn(move || {
            slint::invoke_from_event_loop(move || weak.unwrap().set_done(true)).unwrap()
        })
        .join()
        .unwrap();
        rx.recv_timeout(Duration::from_secs(1)).unwrap()();
        test(
            "Background tasks",
            "Send a worker result through invoke_from_event_loop and a queue-based platform proxy to change a UI property.",
            demo.get_done(),
        );
        window.set_size(PhysicalSize::new(400, 300));
        test(
            "Window management",
            "Resize the software window and read the changed physical width and height.",
            window.size() == PhysicalSize::new(400, 300),
        );
        window.dispatch_event(WindowEvent::ScaleFactorChanged { scale_factor: 2. });
        window.set_size(slint::LogicalSize::new(200., 120.));
        test(
            "High DPI",
            "Apply a 2× scale event and resize to 200×120 logical units. Inspect the resulting physical window size.",
            window.scale_factor() == 2. && window.size() == PhysicalSize::new(400, 240),
        );
        window.dispatch_event(WindowEvent::ScaleFactorChanged { scale_factor: 1. });
        demo.hide().unwrap();
    }
    std::fs::write(
        std::env::var("CHECKS_OUT").unwrap(),
        serde_json::to_string_pretty(&rows.into_values().collect::<Vec<_>>()).unwrap() + "\n",
    )
    .unwrap();
}
