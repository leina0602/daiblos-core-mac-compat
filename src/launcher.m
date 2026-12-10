#import <Foundation/Foundation.h>
#import <mach-o/ldsyms.h>
#import <os/log.h>

@interface UnityFramework : NSObject
+ (UnityFramework *)getInstance;
- (id)appController;
- (void)setExecuteHeader:(const struct mach_header *)header;
- (void)runUIApplicationMainWithArgc:(int)argc argv:(char **)argv;
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        NSString *frameworkPath = [[[NSBundle mainBundle] bundlePath]
            stringByAppendingPathComponent:@"Frameworks/UnityFramework.framework"];
        NSBundle *bundle = [NSBundle bundleWithPath:frameworkPath];
        NSError *error = nil;

        if (!bundle || (![bundle isLoaded] && ![bundle loadAndReturnError:&error])) {
            os_log_error(OS_LOG_DEFAULT,
                "DAIBLOS CORE compatibility launcher: %{public}s",
                error.localizedDescription.UTF8String ?: "UnityFramework bundle not found");
            return 1;
        }

        Class frameworkClass = bundle.principalClass;
        if (!frameworkClass || ![frameworkClass respondsToSelector:@selector(getInstance)]) {
            os_log_error(OS_LOG_DEFAULT,
                "DAIBLOS CORE compatibility launcher: missing UnityFramework entry point");
            return 2;
        }

        UnityFramework *framework = [frameworkClass getInstance];
        if (![framework appController]) {
            [framework setExecuteHeader:(const struct mach_header *)&_mh_execute_header];
        }

        os_log(OS_LOG_DEFAULT, "DAIBLOS CORE compatibility launcher: starting UnityFramework");
        [framework runUIApplicationMainWithArgc:argc argv:argv];
    }
    return 0;
}
