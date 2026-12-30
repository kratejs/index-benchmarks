use axum::{extract::Path, http::StatusCode, response::IntoResponse, routing::get, Json, Router};

async fn record(Path(key): Path<String>) -> impl IntoResponse {
    match records::lookup(&key) {
        Ok(data) => Json(data).into_response(),
        Err(error) => (StatusCode::BAD_REQUEST, Json(error)).into_response(),
    }
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> std::io::Result<()> {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await?;
    let app = Router::new().route("/records/{key}", get(record));
    println!("{}", listener.local_addr()?.port());
    axum::serve(listener, app).await
}
