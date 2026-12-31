#import <Foundation/Foundation.h>
#import <JavaScriptCore/JavaScriptCore.h>
#include <stdio.h>

@protocol DemoExports <JSExport>
- (NSInteger)triple:(NSInteger)n;
@end

@interface Demo : NSObject<DemoExports>
@end

@implementation Demo
- (NSInteger)triple:(NSInteger)n { return n*3; }
@end

int main(void) {
    @autoreleasepool {
        JSVirtualMachine *first = [JSVirtualMachine new];
        JSVirtualMachine *second = [JSVirtualMachine new];
        JSContext *one = [[JSContext alloc] initWithVirtualMachine:first];
        JSContext *two = [[JSContext alloc] initWithVirtualMachine:second];
        one[@"tag"] = @6;
        two[@"tag"] = @7;
        printf("vms=%d:%d:%d\n",one.virtualMachine!=two.virtualMachine,
               [[one evaluateScript:@"tag"] toInt32],[[two evaluateScript:@"tag"] toInt32]);
        Demo *owner = [Demo new];
        one[@"host"] = owner;
        printf("host=%d\n",[[one evaluateScript:@"host.triple(14)"] toInt32]);
        JSManagedValue *managed;
        @autoreleasepool {
            managed=[JSManagedValue managedValueWithValue:[one evaluateScript:@"({answer:42})"]];
            [first addManagedReference:managed withOwner:owner];
        }
        JSGarbageCollect(one.JSGlobalContextRef);
        printf("managed=%d\n",[managed.value[@"answer"] toInt32]);
        [first removeManagedReference:managed withOwner:owner];
        if (@available(macOS 13.3,*)) {
            one.inspectable=YES;
            BOOL flag=JSGlobalContextIsInspectable(one.JSGlobalContextRef);
            one.inspectable=NO;
            printf("inspect=%d:%d\n",flag,one.isInspectable);
        }
    }
    return 0;
}
