#include <node.h>
#include <uv.h>
#include <cstdio>
#include <memory>

namespace {
using namespace v8;
void cancel(const FunctionCallbackInfo<Value>& info) {
    info.GetIsolate()->TerminateExecution();
}
void run(Local<Object>,Local<Value>,Local<Context> parent) {
    auto platform=node::GetMultiIsolatePlatform(node::GetCurrentEnvironment(parent));
    uv_loop_t loop;
    if(uv_loop_init(&loop)!=0)return;
    auto allocator=std::unique_ptr<ArrayBuffer::Allocator>(ArrayBuffer::Allocator::NewDefaultAllocator());
    Isolate::CreateParams params;
    params.array_buffer_allocator=allocator.get();
    Isolate* isolate=Isolate::Allocate();
    platform->RegisterIsolate(isolate,&loop);
    Isolate::Initialize(isolate,params);
    {
        Locker locker(isolate);
        Isolate::Scope enter(isolate);
        HandleScope scope(isolate);
        auto global=ObjectTemplate::New(isolate);
        global->Set(isolate,"cancelCurrentTask",FunctionTemplate::New(isolate,cancel));
        auto context=Context::New(isolate,nullptr,global);
        Context::Scope use(context);
        bool stopped=false;
        {
            TryCatch caught(isolate);
            auto source=String::NewFromUtf8Literal(isolate,
                "function nextStep(){return 1} cancelCurrentTask();nextStep()");
            Local<Script> task;
            if(Script::Compile(context,source).ToLocal(&task)){
                stopped=task->Run(context).IsEmpty() && caught.HasTerminated();
                if(caught.HasTerminated())isolate->CancelTerminateExecution();
            }
        }
        Local<Script> next;
        Local<Value> value;
        auto expression=String::NewFromUtf8Literal(isolate,"6*7");
        if(Script::Compile(context,expression).ToLocal(&next) &&
           next->Run(context).ToLocal(&value) && value->IsNumber())
            printf("%d:%d:%d\n",stopped,!isolate->IsExecutionTerminating(),
                   value->Int32Value(context).FromMaybe(0));
    }
    platform->DisposeIsolate(isolate);
    uv_run(&loop,UV_RUN_DEFAULT);
    uv_loop_close(&loop);
}
}
NODE_MODULE_CONTEXT_AWARE(NODE_GYP_MODULE_NAME,run)
