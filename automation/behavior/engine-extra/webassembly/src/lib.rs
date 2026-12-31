use boa_engine::{Context, Source};
use wasm_bindgen::prelude::*;

#[wasm_bindgen]
pub fn evaluate(source: &str) -> String {
    let mut context = Context::default();
    match context.eval(Source::from_bytes(source)) {
        Ok(value) => value.display().to_string(),
        Err(_) => "evaluation failed".to_owned(),
    }
}
