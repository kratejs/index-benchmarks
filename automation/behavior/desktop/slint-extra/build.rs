fn main() {
    println!("cargo:rerun-if-changed=lang");
    println!(
        "cargo:rustc-env=SLINT_BUNDLE_TRANSLATIONS={}/lang",
        env!("CARGO_MANIFEST_DIR")
    );
}
