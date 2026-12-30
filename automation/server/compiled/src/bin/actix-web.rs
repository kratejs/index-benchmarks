use actix_web::{web, App, HttpResponse, HttpServer};

async fn record(key: web::Path<String>) -> HttpResponse {
    match records::lookup(&key) {
        Ok(data) => HttpResponse::Ok().json(data),
        Err(error) => HttpResponse::BadRequest().json(error),
    }
}

#[actix_web::main]
async fn main() -> std::io::Result<()> {
    let listener = std::net::TcpListener::bind("127.0.0.1:0")?;
    let port = listener.local_addr()?.port();
    let app = HttpServer::new(|| App::new().route("/records/{key}", web::get().to(record)))
        .workers(1)
        .listen(listener)?;
    println!("{port}");
    app.run().await
}
