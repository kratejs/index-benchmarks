use serde::Serialize;

#[derive(Serialize)]
pub struct Record {
    id: usize,
    label: String,
    group: usize,
}

#[derive(Serialize)]
pub struct Invalid {
    error: &'static str,
}

pub fn lookup(key: &str) -> Result<Record, Invalid> {
    match key.parse::<usize>() {
        Ok(id) if id < 1000 => Ok(Record {
            id,
            label: format!("Record {id}"),
            group: id % 7,
        }),
        _ => Err(Invalid { error: "Invalid record" }),
    }
}
