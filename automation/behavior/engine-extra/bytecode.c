#include <stdio.h>
#include "quickjs.h"
int main(void){
    unsigned char bytes[8192];
    FILE *file=fopen("answer.qbc","rb");
    if(!file)return 1;
    size_t size=fread(bytes,1,sizeof(bytes),file);
    fclose(file);
    JSRuntime *rt=JS_NewRuntime();
    JSContext *ctx=JS_NewContext(rt);
    JSValue fn=JS_ReadObject(ctx,bytes,size,JS_READ_OBJ_BYTECODE);
    if(JS_IsException(fn))return 2;
    JSValue result=JS_EvalFunction(ctx,fn);
    if(JS_IsNumber(result)){
        int32_t value;
        JS_ToInt32(ctx,&value,result);
        printf("%d\n",value);
    }
    JS_FreeValue(ctx,result);
    JS_FreeContext(ctx);
    JS_FreeRuntime(rt);
}
