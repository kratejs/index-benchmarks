use futures_util::{stream, StreamExt};
use serde::Deserialize;
use serde_json::json;
use std::{convert::Infallible, time::Duration};
#[derive(Deserialize)]
struct Item {
    name: String,
}
fn info(port: u16, extra: Vec<Vec<String>>) {
    println!("{}", json!({"port":port,"extras":extra}))
}
async fn axum_app() {
    use axum::{
        body::{Body, Bytes},
        extract::{
            ws::{Message, WebSocketUpgrade},
            DefaultBodyLimit, Multipart, Path, Query, Request, State,
        },
        http::{HeaderMap, Method, StatusCode},
        middleware::{self, Next},
        response::{sse::Event, Html, Redirect, Sse},
        routing::{get, post},
        Extension, Form, Json, Router,
    };
    use axum_extra::extract::cookie::{Cookie, CookieJar, Key, SignedCookieJar};
    use tower::service_fn;
    use tower_http::{
        compression::CompressionLayer, cors::CorsLayer, services::ServeDir, timeout::TimeoutLayer,
    };
    let key = Key::generate();
    let group = Router::new().route("/leaf", get(|| async { "green" }));
    let app = Router::new()
        .nest("/group", group)
        .route(
            "/param/{name}",
            get(|Path(name): Path<String>| async move { name }),
        )
        .route("/query", get(|Query(i): Query<Item>| async move { i.name }))
        .route("/method", post(|| async { "posted" }))
        .route("/form", post(|Form(i): Form<Item>| async move { i.name }))
        .route("/json", post(|Json(i): Json<Item>| async move { i.name }))
        .route("/raw", post(|bytes: Bytes| async move { bytes }))
        .route(
            "/multi",
            post(|mut m: Multipart| async move {
                m.next_field().await.unwrap().unwrap().text().await.unwrap()
            }),
        )
        .route("/object", get(|| async { Json(json!({"name":"Cedar"})) }))
        .route("/html", get(|| async { Html("<b>Cedar</b>") }))
        .route(
            "/status",
            get(|| async { (StatusCode::ACCEPTED, "queued") }),
        )
        .route("/redirect", get(|| async { Redirect::temporary("/dest") }))
        .route(
            "/state",
            get(|State(value): State<String>| async move { value }),
        )
        .route(
            "/state2",
            get(|State(value): State<String>| async move { value }),
        )
        .route(
            "/middleware",
            get(|Extension(v): Extension<String>| async move { v }).layer(middleware::from_fn(
                |mut req: Request, next: Next| async move {
                    req.extensions_mut().insert("Cedar".to_string());
                    next.run(req).await
                },
            )),
        )
        .route("/wild/{*path}", get(|| async { "matched" }))
        .route("/head", get(|| async { ([("x-head", "yes")], "body") }))
        .route(
            "/input",
            get(|h: HeaderMap| async move { h["x-plant"].to_str().unwrap().to_owned() }),
        )
        .route("/output", get(|| async { [("x-tree", "Cedar")] }))
        .route(
            "/cookie",
            get(|c: CookieJar| async move { c.get("plant").unwrap().value().to_owned() }),
        )
        .route(
            "/set",
            get(|c: CookieJar| async move { c.add(Cookie::new("plant", "Cedar")) }),
        )
        .route(
            "/limit",
            post(|v: Bytes| async move { v }).layer(DefaultBodyLimit::max(4)),
        )
        .route(
            "/stream",
            get(|| async {
                Body::from_stream(stream::iter([Ok::<_, Infallible>("pine"), Ok("tree")]))
            }),
        )
        .route(
            "/events",
            get(|| async {
                Sse::new(stream::iter([Ok::<_, Infallible>(
                    Event::default().data("Cedar"),
                )]))
            }),
        )
        .route(
            "/compress",
            get(|| async { "tree".repeat(512) }).layer(CompressionLayer::new()),
        )
        .route(
            "/timeout",
            get(|| async { std::future::pending::<()>().await }).layer(
                TimeoutLayer::with_status_code(
                    StatusCode::REQUEST_TIMEOUT,
                    Duration::from_millis(20),
                ),
            ),
        )
        .route(
            "/ws",
            get(|ws: WebSocketUpgrade| async move {
                ws.on_upgrade(|mut socket| async move {
                    if let Some(Ok(Message::Text(text))) = socket.recv().await {
                        socket
                            .send(Message::Text(text.to_uppercase().into()))
                            .await
                            .unwrap();
                        socket.send(Message::Close(None)).await.unwrap();
                        let _ = socket.recv().await;
                    }
                })
            }),
        )
        .route_service(
            "/failure",
            axum::error_handling::HandleError::new(
                service_fn(|_: Request| async { Err::<axum::response::Response, _>("failure") }),
                |_: &str| async { (StatusCode::BAD_GATEWAY, "mapped") },
            ),
        )
        .nest_service("/files", ServeDir::new("files"))
        .fallback(|| async { (StatusCode::NOT_FOUND, "lost") })
        .method_not_allowed_fallback(|| async { (StatusCode::METHOD_NOT_ALLOWED, "method") })
        .with_state("Cedar".to_string())
        .merge(
            Router::new()
                .route(
                    "/signed",
                    get(|c: SignedCookieJar| async move {
                        if let Some(v) = c.get("plant") {
                            (c, v.value().to_owned())
                        } else {
                            (c.add(Cookie::new("plant", "Cedar")), String::new())
                        }
                    }),
                )
                .with_state(key),
        )
        .layer(
            CorsLayer::new()
                .allow_origin(
                    "https://site.example"
                        .parse::<axum::http::HeaderValue>()
                        .unwrap(),
                )
                .allow_methods([Method::GET]),
        );
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let port = listener.local_addr().unwrap().port();
    let probe = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = probe.local_addr().unwrap();
    let local = Router::new().route("/", get(|| async { "ok" }));
    let stop = axum::serve(probe, local).with_graceful_shutdown(async {
        tokio::time::sleep(Duration::from_millis(25)).await;
    });
    stop.await.unwrap();
    let closed = tokio::net::TcpStream::connect(addr).await.is_err();
    info(
        port,
        vec![vec![
            "Graceful shutdown".into(),
            "Complete the shutdown future on an idle test listener and check it closes.".into(),
            "true".into(),
            closed.to_string(),
        ]],
    );
    axum::serve(listener, app).await.unwrap();
}
async fn actix_app() {
    use actix_cors::Cors;
    use actix_multipart::Multipart;
    use actix_session::{storage::CookieSessionStore, Session, SessionMiddleware};
    use actix_web::{
        cookie::{Cookie, Key},
        http::StatusCode,
        middleware::{Compress, ErrorHandlerResponse, ErrorHandlers, Logger, NormalizePath},
        test, web, App, HttpRequest, HttpResponse as R, HttpServer,
    };
    use actix_web_httpauth::extractors::{basic::BasicAuth, bearer::BearerAuth};
    use std::sync::atomic::{AtomicBool, Ordering};
    struct LocalLog;
    static RECEIVED: AtomicBool = AtomicBool::new(false);
    impl log::Log for LocalLog {
        fn enabled(&self, _: &log::Metadata) -> bool {
            true
        }
        fn log(&self, m: &log::Record) {
            if m.args().to_string().contains("/example") {
                RECEIVED.store(true, Ordering::SeqCst)
            }
        }
        fn flush(&self) {}
    }
    log::set_logger(&LocalLog).unwrap();
    log::set_max_level(log::LevelFilter::Info);
    let sample = test::init_service(
        App::new()
            .wrap(Logger::default())
            .route("/example", web::get().to(|| async { "Cedar" })),
    )
    .await;
    let example = test::call_and_read_body(
        &sample,
        test::TestRequest::get().uri("/example").to_request(),
    )
    .await;
    let probe = HttpServer::new(|| App::new())
        .workers(1)
        .shutdown_timeout(1)
        .bind("127.0.0.1:0")
        .unwrap();
    let addr = probe.addrs()[0];
    let server = probe.run();
    let handle = server.handle();
    let task = actix_web::rt::spawn(server);
    tokio::time::sleep(Duration::from_millis(25)).await;
    handle.stop(true).await;
    task.await.unwrap().unwrap();
    let closed = tokio::net::TcpStream::connect(addr).await.is_err();
    let extras = vec![
        vec![
            "Graceful shutdown".into(),
            "Stop an idle server with a one-second grace period and confirm its listener closes."
                .into(),
            "true".into(),
            closed.to_string(),
        ],
        vec![
            "HTTP request testing".into(),
            "Dispatch a synthetic GET through an initialized Actix application.".into(),
            "Cedar".into(),
            String::from_utf8(example.to_vec()).unwrap(),
        ],
        vec![
            "Logging".into(),
            "Capture the path emitted by Actix request logging middleware.".into(),
            "true".into(),
            RECEIVED.load(Ordering::SeqCst).to_string(),
        ],
    ];
    async fn session(s: Session) -> R {
        if let Some(v) = s.get::<String>("plant").unwrap() {
            R::Ok().body(v)
        } else {
            s.insert("plant", "Cedar").unwrap();
            R::Ok().body("saved")
        }
    }
    async fn ws(req: HttpRequest, body: web::Payload) -> actix_web::Result<R> {
        let (r, mut session, mut messages) = actix_ws::handle(&req, body)?;
        actix_web::rt::spawn(async move {
            if let Some(Ok(actix_ws::Message::Text(s))) = messages.next().await {
                session.text(s.to_uppercase()).await.unwrap();
            }
            let _ = session.close(None).await;
        });
        Ok(r)
    }
    let key = Key::generate();
    let app = HttpServer::new(move || {
        App::new()
            .app_data(web::Data::new("Cedar".to_string()))
            .wrap(
                SessionMiddleware::builder(CookieSessionStore::default(), key.clone())
                    .cookie_secure(false)
                    .build(),
            )
            .wrap(Compress::default())
            .wrap(NormalizePath::trim())
            .wrap(
                Cors::default()
                    .allowed_origin("https://site.example")
                    .allowed_methods(vec!["GET", "POST"]),
            )
            .service(web::scope("/group").route("/leaf", web::get().to(|| async { "green" })))
            .route(
                "/param/{name}",
                web::get().to(|v: web::Path<String>| async move { v.into_inner() }),
            )
            .route(
                "/query",
                web::get().to(|i: web::Query<Item>| async move { i.into_inner().name }),
            )
            .route(
                "/json",
                web::post().to(|i: web::Json<Item>| async move { i.into_inner().name }),
            )
            .route(
                "/form",
                web::post().to(|i: web::Form<Item>| async move { i.into_inner().name }),
            )
            .route("/raw", web::post().to(|b: web::Bytes| async move { b }))
            .route(
                "/multi",
                web::post().to(|mut m: Multipart| async move {
                    let mut f = m.next().await.unwrap().unwrap();
                    let mut b = Vec::new();
                    while let Some(v) = f.next().await {
                        b.extend(v.unwrap())
                    }
                    b
                }),
            )
            .route("/method", web::post().to(|| async { "posted" }))
            .route(
                "/object",
                web::get().to(|| async { R::Ok().json(json!({"name":"Cedar"})) }),
            )
            .route(
                "/state",
                web::get().to(|v: web::Data<String>| async move { v.get_ref().clone() }),
            )
            .route(
                "/state2",
                web::get().to(|v: web::Data<String>| async move { v.get_ref().clone() }),
            )
            .service(
                web::resource("/middleware")
                    .wrap_fn(|req, srv| {
                        use actix_web::{dev::Service, HttpMessage};
                        req.extensions_mut().insert("Cedar".to_string());
                        srv.call(req)
                    })
                    .route(web::get().to(|req: HttpRequest| async move {
                        use actix_web::HttpMessage;
                        req.extensions().get::<String>().unwrap().clone()
                    })),
            )
            .route("/compress", web::get().to(|| async { "tree".repeat(512) }))
            .route(
                "/set",
                web::get().to(|| async { R::Ok().cookie(Cookie::new("plant", "Cedar")).finish() }),
            )
            .route(
                "/cookie",
                web::get().to(|r: HttpRequest| async move {
                    r.cookie("plant").unwrap().value().to_string()
                }),
            )
            .route(
                "/input",
                web::get().to(|r: HttpRequest| async move {
                    r.headers()
                        .get("x-plant")
                        .unwrap()
                        .to_str()
                        .unwrap()
                        .to_string()
                }),
            )
            .route(
                "/output",
                web::get().to(|| async { R::Ok().insert_header(("X-Tree", "Cedar")).finish() }),
            )
            .route(
                "/head",
                web::head().to(|| async { R::Ok().insert_header(("X-Head", "yes")).finish() }),
            )
            .route(
                "/status",
                web::get().to(|| async { R::build(StatusCode::ACCEPTED).finish() }),
            )
            .route(
                "/stream",
                web::get().to(|| async {
                    R::Ok().streaming(stream::iter([
                        Ok::<_, std::io::Error>(web::Bytes::from_static(b"pine")),
                        Ok(web::Bytes::from_static(b"tree")),
                    ]))
                }),
            )
            .service(web::Redirect::new("/redirect", "/dest").temporary())
            .service(
                web::resource("/limit")
                    .app_data(web::JsonConfig::default().limit(4))
                    .route(web::post().to(|v: web::Json<String>| async move { v.into_inner() })),
            )
            .route("/session", web::get().to(session))
            .route("/cookiesession", web::get().to(session))
            .route(
                "/auth",
                web::get().to(|v: BasicAuth| async move {
                    if v.password() == Some("demo") {
                        R::Ok().body(v.user_id().to_owned())
                    } else {
                        R::Unauthorized().finish()
                    }
                }),
            )
            .route(
                "/bearer",
                web::get().to(|v: BearerAuth| async move { v.token().to_owned() }),
            )
            .route("/ws", web::get().to(ws))
            .service(
                web::resource("/error")
                    .wrap(ErrorHandlers::new().handler(StatusCode::IM_A_TEAPOT, |r| {
                        let r = r.map_body(|_, _| actix_web::body::BoxBody::new("handled"));
                        Ok(ErrorHandlerResponse::Response(r.map_into_right_body()))
                    }))
                    .route(web::get().to(|| async { R::build(StatusCode::IM_A_TEAPOT).finish() })),
            )
            .service(actix_files::Files::new("/files", "files"))
            .default_service(web::to(|| async { R::NotFound().body("lost") }))
    })
    .workers(1)
    .bind("127.0.0.1:0")
    .unwrap();
    info(app.addrs()[0].port(), extras);
    app.run().await.unwrap()
}
#[actix_web::main]
async fn main() {
    if std::env::args().nth(2).as_deref() == Some("--tls") {
        use actix_web::{web, App, HttpServer};
        use rustls::pki_types::{pem::PemObject, CertificateDer, PrivateKeyDer};
        let cert = CertificateDer::from_pem_file("cert.pem").unwrap();
        let key = PrivateKeyDer::from_pem_file("key.pem").unwrap();
        let config = rustls::ServerConfig::builder_with_provider(
            rustls::crypto::ring::default_provider().into(),
        )
        .with_safe_default_protocol_versions()
        .unwrap()
        .with_no_client_auth()
        .with_single_cert(vec![cert], key)
        .unwrap();
        let port = std::env::args().nth(3).unwrap().parse::<u16>().unwrap();
        HttpServer::new(|| App::new().route("/tls", web::get().to(|| async { "Cedar" })))
            .workers(1)
            .bind_rustls_0_23(("127.0.0.1", port), config)
            .unwrap()
            .run()
            .await
            .unwrap();
    } else if std::env::args().nth(1).unwrap() == "axum" {
        axum_app().await
    } else {
        actix_app().await
    }
}
