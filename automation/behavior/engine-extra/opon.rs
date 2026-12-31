use opon::{Class, Context, Function, JsLifetime, Runtime, class::Trace};
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};

#[derive(Trace, JsLifetime)]
#[opon::class]
pub struct BoxedNumber {
    value: u32,
}

#[opon::methods]
impl BoxedNumber {
    #[qjs(constructor)]
    pub fn new(value: u32) -> Self {
        Self { value }
    }
    #[qjs(get, rename = "number")]
    pub fn read(&self) -> u32 {
        self.value
    }
    pub fn times(&self, scale: u32) -> u32 {
        self.value * scale
    }
}

fn main() -> opon::Result<()> {
    let rt = Runtime::new()?;
    rt.set_memory_limit(64 << 20);
    rt.set_max_stack_size(1 << 20);
    let called = Arc::new(AtomicBool::new(false));
    let flag = called.clone();
    rt.set_interrupt_handler(Some(Box::new(move || {
        flag.store(true, Ordering::Relaxed);
        false
    })));
    let context = Context::full(&rt)?;
    context.with(|cx| {
        cx.globals()
            .set("triple", Function::new(cx.clone(), |n: i32| n * 3)?)?;
        let n: i32 = cx.eval("triple(14)")?;
        println!("closure={n}");
        Class::<BoxedNumber>::define(&cx.globals())?;
        let pair: Vec<i32> =
            cx.eval("const item = new BoxedNumber(7); [item.number,item.times(6)]")?;
        println!("class={pair:?}");
        let n: i32 = cx.eval("function sum(n){return n ? n+sum(n-1) : 0} sum(6)")?;
        println!("stack={n}");
        let n: i32 = cx.eval("let s=0; for(let i=1;i<=12000;i++) s+=i; s")?;
        println!("callback={}:{}", called.load(Ordering::Relaxed), n);
        opon::Result::Ok(())
    })?;
    let mem = rt.memory_usage();
    println!(
        "memory={}:{}",
        mem.limit,
        mem.used > 0 && mem.used < mem.limit
    );
    rt.run_gc();
    let n: i32 = context.with(|cx| cx.eval("item.times(4)"))?;
    println!(
        "gc={}:{}",
        rt.memory_usage().collections > mem.collections,
        n
    );
    Ok(())
}
