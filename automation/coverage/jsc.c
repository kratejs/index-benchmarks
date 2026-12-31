#include <jsc/jsc.h>
#include <stdio.h>

int main(int argc, char **argv) {
    gchar *data = NULL;
    gsize len;
    if (argc != 2 || !g_file_get_contents(argv[1], &data, &len, NULL)) return 2;
    JSCContext *ctx = jsc_context_new();
    JSCValue *result = jsc_context_evaluate(ctx, "function print(x){return x}", -1);
    g_object_unref(result);
    result = jsc_context_evaluate(ctx, data, len);
    if (jsc_context_get_exception(ctx)) return 1;
    gchar *text = jsc_value_to_string(result);
    puts(text);
    g_free(text);
    g_free(data);
    g_object_unref(result);
    g_object_unref(ctx);
    return 0;
}
