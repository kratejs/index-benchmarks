#include <cstdio>
#include <jsapi.h>
#include <js/Initialization.h>
#include <js/SourceText.h>
#include <js/CompilationAndEvaluation.h>
#include <js/GCAPI.h>
#include <js/Stack.h>
#include <js/GlobalObject.h>

static const JSClass demo = {"Example", JSCLASS_GLOBAL_FLAGS,
                             &JS::DefaultGlobalClassOps};
struct Observation { bool began=false, ended=false; };
static void note(JSContext*,JSGCStatus status,JS::GCReason,void* data) {
    auto& event=*static_cast<Observation*>(data);
    if(status==JSGC_BEGIN)event.began=true;
    if(status==JSGC_END)event.ended=true;
}
static bool run(JSContext* cx){
    JS::RealmOptions options;
    JS::RootedObject global(cx, JS_NewGlobalObject(cx,&demo,nullptr,
                             JS::FireOnNewGlobalHook,options));
    if(!global)return false;
    JSAutoRealm ar(cx,global);
    if(!JS::InitRealmStandardClasses(cx))return false;
    JS::CompileOptions config(cx);
    config.setFileAndLine("example.js",1);
    constexpr char16_t source[]=u"function sum(n){return n?n+sum(n-1):0};sum(6)*2";
    JS::SourceText<char16_t> text;
    if(!text.init(cx,source,sizeof(source)/sizeof(*source)-1,JS::SourceOwnership::Borrowed))return false;
    JS::RootedValue value(cx);
    if(!JS::Evaluate(cx,config,text,&value)||!value.isNumber())return false;
    printf("eval=%.0f\n",value.toNumber());
    Observation observation;
    JS_SetGCCallback(cx,note,&observation);
    JS_GC(cx);
    JS_SetGCCallback(cx,nullptr,nullptr);
    printf("events=%d:%d\n",observation.began,observation.ended);
    return true;
}
int main(){
    if(!JS_Init())return 1;
    JSContext* cx=JS_NewContext(64<<20);
    if(!cx)return 2;
    JS_SetNativeStackQuota(cx,1024*1024);
    bool ok=JS::InitSelfHostedCode(cx) && run(cx);
    JS_DestroyContext(cx);
    JS_ShutDown();
    return ok?0:3;
}
