#include <stdio.h>
#include <string.h>
#include <jerryscript.h>
#include <jerryscript-snapshot.h>

static jerry_value_t poll(void *value){
    *(bool *)value = true;
    return jerry_undefined();
}
static void promise(jerry_promise_event_type_t event, jerry_value_t obj,
                    jerry_value_t value, void *data){
    if(event == JERRY_PROMISE_EVENT_REJECT && jerry_value_is_number(value))
        *(int *)data = (int)jerry_value_as_number(value);
}
int main(void){
    bool called=false;
    int reason=0;
    jerry_init(JERRY_INIT_EMPTY);
    jerry_halt_handler(2,poll,&called);
    jerry_promise_on_event(JERRY_PROMISE_EVENT_FILTER_REJECT,promise,&reason);
    const char *src="function sum(n){return n?n+sum(n-1):0};"
                    "Promise.reject(17).catch(function(){});"
                    "let a=0; for(let i=0;i<6;i++)a+=i; sum(6)+a";
    jerry_value_t parsed=jerry_parse((const jerry_char_t*)src,strlen(src),NULL);
    if(jerry_value_is_exception(parsed))return 1;
    uint32_t words[4096];
    jerry_value_t bytes=jerry_generate_snapshot(parsed,0,words,sizeof(words));
    if(!jerry_value_is_number(bytes))return 2;
    size_t n=(size_t)jerry_value_as_number(bytes);
    jerry_value_free(bytes);
    jerry_value_free(parsed);
    jerry_value_t value=jerry_exec_snapshot(words,n,0,0,NULL);
    if(!jerry_value_is_number(value))return 3;
    printf("snapshot=%d\n",(int)jerry_value_as_number(value));
    jerry_value_free(value);
    jerry_value_free(jerry_run_jobs());
    printf("callback=%d\nreason=%d\n",called,reason);
    jerry_heap_stats_t stats;
    if(!jerry_heap_stats(&stats))return 4;
    printf("heap=%d\nallocated=%d\n",stats.size>767*1024 && stats.size<=768*1024,
           stats.allocated_bytes>0 && stats.peak_allocated_bytes>=stats.allocated_bytes);
    jerry_cleanup();
}
