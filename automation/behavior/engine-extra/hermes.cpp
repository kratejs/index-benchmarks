#include <hermes/hermes.h>
#include <jsi/instrumentation.h>
#include <cstdio>
#include <atomic>
using namespace facebook::jsi;
class Answer : public HostObject {
    Value get(Runtime& rt,const PropNameID& key) override {
        return key.utf8(rt)=="value" ? Value(7):Value::undefined();
    }
};
int main(){
    std::atomic<bool> start{false}, finish{false};
    auto gc=hermes::vm::GCConfig::Builder().withInitHeapSize(8<<20).withMaxHeapSize(64<<20)
        .withCallback([&](hermes::vm::GCEventKind kind,const char*){
            if(kind==hermes::vm::GCEventKind::CollectionStart)start=true;
            if(kind==hermes::vm::GCEventKind::CollectionEnd)finish=true;
        }).build();
    auto config=hermes::vm::RuntimeConfig::Builder().withGCConfig(gc)
        .withMaxNumRegisters(65536).build();
    auto runtime=facebook::hermes::makeHermesRuntime(config);
    auto& rt=*runtime;
    auto eval=[&](const char *code){
        return rt.evaluateJavaScript(std::make_shared<StringBuffer>(code),"demo.js").getNumber();
    };
    printf("eval=%.0f\n",eval("6*7"));
    printf("memory=%u:%u\n",config.getGCConfig().getInitHeapSize(),config.getGCConfig().getMaxHeapSize());
    printf("stack=%u:%.0f\n",config.getMaxNumRegisters(),eval("function sum(n){return n?n+sum(n-1):0} sum(6)"));
    printf("global=%.0f\n",eval("Number(typeof HermesInternal==='object')"));
    auto obj=Object::createFromHostObject(rt,std::make_shared<Answer>());
    rt.global().setProperty(rt,"item",obj);
    printf("host=%.0f\n",eval("item.value*6"));
    auto triple=Function::createFromHostFunction(rt,PropNameID::forAscii(rt,"triple"),1,
        [](Runtime&,const Value&,const Value* argv,size_t){return Value(argv[0].getNumber()*3);});
    rt.global().setProperty(rt,"triple",std::move(triple));
    printf("native=%.0f\n",eval("triple(14)"));
    WeakObject weak(rt,obj);
    rt.instrumentation().collectGarbage("example");
    auto copy=weak.lock(rt).asObject(rt);
    printf("gc=%d:%d\n",start.load(),finish.load());
    printf("weak=%d:%.0f\n",Object::strictEquals(rt,obj,copy),copy.getProperty(rt,"value").getNumber());
}
