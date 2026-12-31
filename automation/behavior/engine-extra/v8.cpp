#include <node.h>
#include <uv.h>
#include <v8-profiler.h>
#include <cstdio>
#include <memory>

namespace {
using namespace v8;
void observed(Isolate*,GCType,GCCallbackFlags,void* data){
    *static_cast<bool*>(data)=true;
}
void triple(const FunctionCallbackInfo<Value>& args){
    args.GetReturnValue().Set(args[0].As<Number>()->Value()*3);
}
void run(Local<Object> exports, Local<Value>, Local<Context> parent) {
    auto platform=node::GetMultiIsolatePlatform(node::GetCurrentEnvironment(parent));
    uv_loop_t loop;
    if(uv_loop_init(&loop)!=0)return;
    auto allocator=std::unique_ptr<ArrayBuffer::Allocator>(ArrayBuffer::Allocator::NewDefaultAllocator());
    Isolate::CreateParams params;
    params.array_buffer_allocator=allocator.get();
    params.constraints.ConfigureDefaultsFromHeapSize(8<<20,128<<20);
    Isolate* isolate=Isolate::Allocate();
    platform->RegisterIsolate(isolate,&loop);
    Isolate::Initialize(isolate,params);
    {
        Locker locker(isolate);
        Isolate::Scope enter(isolate);
        HandleScope scope(isolate);
        auto object=ObjectTemplate::New(isolate);
        object->Set(isolate,"triple",FunctionTemplate::New(isolate,triple));
        auto global=ObjectTemplate::New(isolate);
        global->Set(isolate,"item",object);
        auto context=Context::New(isolate,nullptr,global);
        Context::Scope use(context);
        auto evaluate=[&](const char *text){
            auto source=String::NewFromUtf8(isolate,text).ToLocalChecked();
            auto script=Script::Compile(context,source).ToLocalChecked();
            return script->Run(context).ToLocalChecked()->Int32Value(context).FromJust();
        };
        printf("context=%d:%d\n",parent->GetIsolate()!=isolate,evaluate("6*7"));
        printf("object=%d\n",evaluate("item.triple(14)"));
        HeapStatistics usage;
        isolate->GetHeapStatistics(&usage);
        printf("memory=%d\n",usage.heap_size_limit()>=(64<<20)&&usage.heap_size_limit()<=(160<<20));
        // Set a conventional boundary well inside the available main-thread stack.
        uintptr_t marker=0;
        isolate->SetStackLimit(reinterpret_cast<uintptr_t>(&marker)-(512<<10));
        printf("stack=%d\n",evaluate("function sum(n){return n?n+sum(n-1):0}sum(6)"));
        auto profiler=CpuProfiler::New(isolate);
        auto label=String::NewFromUtf8Literal(isolate,"sample");
        profiler->StartProfiling(label,true);
        int value=evaluate("item.triple(14)");
        CpuProfile* sample=profiler->StopProfiling(label);
        if(sample){
            printf("cpu=%d:%d\n",sample->GetTopDownRoot()!=nullptr,value);
            sample->Delete();
        }
        profiler->Dispose();
        auto heap=isolate->GetHeapProfiler();
        printf("profiler=%d\n",heap!=nullptr);
        bool collected=false;
        isolate->AddGCPrologueCallback(observed,&collected);
        const HeapSnapshot* snap=heap->TakeHeapSnapshot();
        if(snap){
            printf("snapshot=%d:%d\n",snap->GetRoot()!=nullptr,snap->GetNodesCount()>0);
            heap->DeleteAllHeapSnapshots();
        }
        isolate->RemoveGCPrologueCallback(observed,&collected);
        printf("gc=%d\n",collected);
    }
    platform->DisposeIsolate(isolate);
    uv_run(&loop,UV_RUN_DEFAULT);
    uv_loop_close(&loop);
}
}
NODE_MODULE_CONTEXT_AWARE(NODE_GYP_MODULE_NAME,run)
