#include <stdio.h>
#include <string.h>
#include "quickjs.h"

static JSValue eval(JSContext *cx,const char *source){
    return JS_Eval(cx,source,strlen(source),"check.js",JS_EVAL_TYPE_GLOBAL);
}
static int evaluate(JSContext *cx,const char *source){
    JSValue value=eval(cx,source);
    int32_t n=-1;
    if(JS_IsNumber(value))JS_ToInt32(cx,&n,value);
    JS_FreeValue(cx,value);
    return n;
}
#ifdef NG
static int interrupt(JSContext *cx,void *data){
    *(bool *)data=true;
    return 0;
}
static void rejection(JSContext *cx,JSValueConst promise,JSValueConst reason,
                      bool handled,void *data){
    int32_t n=0;
    JS_ToInt32(cx,&n,reason);
    if(n==17)*(int*)data|=handled?2:1;
}
#endif
int main(void){
    JSRuntime *rt=JS_NewRuntime();
    JS_SetMaxStackSize(rt,1024*1024);
#ifdef NG
    JS_SetMemoryLimit(rt,64<<20);
    JSContext *raw=JS_NewContextRaw(rt);
    JS_AddIntrinsicBaseObjects(raw);
    JS_AddIntrinsicEval(raw);
    printf("raw=%d\n",evaluate(raw,"6*7"));
    JS_FreeContext(raw);
#endif
    JSContext *cx=JS_NewContext(rt);
    printf("stack=%d\n",evaluate(cx,"function sum(n){return n ? n+sum(n-1):0} sum(6)"));
#ifdef NG
    int seen=0;
    bool called=false;
    JS_SetInterruptHandler(rt,interrupt,&called);
    int total=evaluate(cx,"let s=0; for(let i=1;i<=12000;i++)s+=i; s");
    printf("callback=%d:%d\n",called,total);
    JS_SetHostPromiseRejectionTracker(rt,rejection,&seen);
    JS_FreeValue(cx,eval(cx,"Promise.reject(17).catch(()=>{})"));
    JSContext *job;
    while(JS_ExecutePendingJob(rt,&job)>0){}
    printf("rejection=%d\n",seen);
    JSValue array=eval(cx,"new Uint8Array([1,6,7]).subarray(1)");
    size_t offset,len,width,size;
    JSValue buffer=JS_GetTypedArrayBuffer(cx,array,&offset,&len,&width);
    JS_RunGC(rt);
    uint8_t *bytes=JS_GetArrayBuffer(cx,&size,buffer);
    if(!bytes || offset+1>=size)return 5;
    printf("buffer=%zu:%zu:%zu:%u:%u\n",offset,len,width,bytes[offset],bytes[offset+1]);
    JS_FreeValue(cx,buffer);
    JS_FreeValue(cx,array);
    JSMemoryUsage usage;
    JS_ComputeMemoryUsage(rt,&usage);
    printf("memory=%lld:%d\n",(long long)usage.malloc_limit,
           usage.malloc_size>0 && usage.malloc_size<usage.malloc_limit);
#endif
    JS_FreeContext(cx);
    JS_FreeRuntime(rt);
}
