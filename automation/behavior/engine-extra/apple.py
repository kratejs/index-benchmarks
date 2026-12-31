import plistlib
from pathlib import Path

from checks import TOOLS, batch, finish, pairs

info = Path("/System/Library/Frameworks/JavaScriptCore.framework/Resources/Info.plist")
version = (
    plistlib.loads(info.read_bytes())["CFBundleVersion"] + " macOS Objective-C API"
)
batch(
    "javascriptcore",
    version,
    {
        "vms": (
            "Worker isolation",
            "Create two distinct JSVirtualMachine instances with separate contexts and store independent values under the same global name. This checks isolation only.",
            "1:6:7",
        ),
        "host": (
            "Host object bridge",
            "Export an Objective-C method with JSExport and call it on a native object from JavaScript.",
            "42",
        ),
        "managed": (
            "Native object lifetime",
            "Report a managed value and its reachable Objective-C owner, request a collection, read the value and remove the relationship.",
            "42",
        ),
        "inspect": (
            "Debugger interface",
            "Enable inspection on a temporary context, read its flag through the C API and disable it. No external debugger session is opened.",
            "1:0",
        ),
    },
    lambda t: pairs(t.run(TOOLS / "apple")),
)
finish()
