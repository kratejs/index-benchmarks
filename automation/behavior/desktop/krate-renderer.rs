// Test-only module for the upstream in-memory renderer harness. There are no OS windows.
use crate::paper::play;
use krate_native_platform::{Error, page::PdfOptions};

fn page_test(js: &'static str) {
    play(&[("/", "<main>test</main>")], move |s| {
        let (_, v) = s.open("/");
        assert_eq!(
            s.query(v, "document.querySelector('main').textContent")
                .as_deref(),
            Ok("\"test\"")
        );
        assert_eq!(s.query(v, js).as_deref(), Ok("true"));
    });
}
#[test]
fn camera() {
    page_test(
        "!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== 'function'",
    );
}
#[test]
fn screen() {
    page_test(
        "!navigator.mediaDevices || typeof navigator.mediaDevices.getDisplayMedia !== 'function'",
    );
}
#[test]
fn canvas() {
    page_test(
        "['2d','webgl','webgl2','webgpu'].every(type => {const c=document.createElement('canvas'); return typeof c.getContext !== 'function' || !c.getContext(type)})",
    );
}
#[test]
fn playback() {
    page_test(
        "Promise.all(['audio','video'].map(name=>document.createElement(name).play().then(()=>false,e=>e.name==='NotSupportedError'))).then(a=>a.every(x=>x) && typeof AudioContext !== 'function')",
    );
}
#[test]
fn remote() {
    // A live loopback listener proves no request reached the remote endpoint.
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let port = listener.local_addr().unwrap().port();
    play(&[("/", "<main>test</main>")], move |s| {
        let (_, v) = s.open("/");
        let script = format!("fetch('http://127.0.0.1:{port}/page').then(()=>false,()=>true)");
        assert_eq!(
            s.query(v, "fetch('/').then(r=>r.ok)").as_deref(),
            Ok("true")
        );
        assert_eq!(s.query(v, &script).as_deref(), Ok("true"));
        assert_eq!(
            listener.accept().unwrap_err().kind(),
            std::io::ErrorKind::WouldBlock
        );
    });
}
#[test]
fn printing() {
    play(&[("/", "<main>test</main>")], move |s| {
        let (_, v) = s.open("/");
        let got = s.desktop(move |d| d.print(v));
        assert!(matches!(got, Err(Error::Unsupported(_))), "{got:?}");
    });
}
#[test]
fn pdf() {
    play(&[("/", "<main>test</main>")], move |s| {
        let (_, v) = s.open("/");
        let dest = std::env::temp_dir().join(format!("krate-pdf-{}.pdf", std::process::id()));
        let got =
            s.desktop(move |d| d.print_pdf(v, &PdfOptions::default(), &dest, Box::new(|_| {})));
        assert!(matches!(got, Err(Error::Unsupported(_))), "{got:?}");
    });
}
#[test]
fn download() {
    let html = r#"<a id="save" download="sample.txt" href="data:text/plain,local-text">Save</a>"#;
    play(&[("/", html)], move |s| {
        let (_, v) = s.open("/");
        let file = std::path::PathBuf::from(std::env::var_os("SAMPLE_DOWNLOAD").unwrap());
        s.query(v, "document.getElementById('save').click()")
            .unwrap();
        s.until("file content", || {
            std::fs::read_to_string(&file).as_deref().ok() == Some("local-text")
        });
    });
}
#[test]
fn image() {
    let html = r#"<body style="margin:0"><img width="64" height="64" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGMwOKAAAAI0ARFEVQLlAAAAAElFTkSuQmCC"></body>"#;
    play(&[("/", html)], move |s| {
        let (w, _) = s.open("/");
        s.until("tile", || s.color(w, 20, 20) == [48, 192, 32]);
    });
}
