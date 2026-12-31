use boa_engine::{
    Context, JsResult, JsValue, NativeFunction, Source, builtins::promise::PromiseState, js_string,
    object::builtins::JsPromise,
};
fn main() -> JsResult<()> {
    let cx = &mut Context::default();
    println!("eval={}", cx.eval(Source::from_bytes("6 * 7"))?.display());
    cx.register_global_builtin_callable(
        js_string!("triple"),
        1,
        NativeFunction::from_fn_ptr(|_, args, ctx| Ok((args[0].to_number(ctx)? * 3.0).into())),
    )?;
    println!(
        "call={}",
        cx.eval(Source::from_bytes("triple(14)"))?.display()
    );
    cx.eval(Source::from_bytes("globalThis.tag='first'"))?;
    let other = cx.create_realm()?;
    let prev = cx.enter_realm(other);
    let second = cx.eval(Source::from_bytes("globalThis.tag='second'; tag"))?;
    cx.enter_realm(prev);
    let first = cx.eval(Source::from_bytes("tag"))?;
    println!("realms={}:{}", second.display(), first.display());
    let limits = cx.runtime_limits_mut();
    limits.set_loop_iteration_limit(1000);
    limits.set_stack_size_limit(65536);
    limits.set_recursion_limit(512);
    let n = cx.eval(Source::from_bytes(
        "let acc=0; for(let j=1;j<=6;j++) acc+=j; acc",
    ))?;
    println!(
        "loop={}:{}",
        cx.runtime_limits().loop_iteration_limit(),
        n.display()
    );
    let v = cx.eval(Source::from_bytes(
        "function sum(n){return n ? n+sum(n-1) : 0} sum(6)",
    ))?;
    println!(
        "stack={}:{}:{}",
        cx.runtime_limits().stack_size_limit(),
        cx.runtime_limits().recursion_limit(),
        v.display()
    );
    let (promise, resolvers) = JsPromise::new_pending(cx);
    let pending = promise.state() == PromiseState::Pending;
    resolvers
        .resolve
        .call(&JsValue::undefined(), &[42.into()], cx)?;
    println!(
        "promise={}:{}",
        pending,
        promise.state() == PromiseState::Fulfilled(42.into())
    );
    Ok(())
}
