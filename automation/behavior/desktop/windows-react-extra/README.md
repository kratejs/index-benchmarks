# React Native Windows functional checks

Run `windows-react-extra` with the product behavior workflow. It requires a disposable GitHub-hosted Windows x64 desktop and uses the runner’s temporary clipboard for a round trip.

The script starts from the existing `automation/comparisons/windows/react.ps1` template, which pins React Native Windows 0.85.4, React Native 0.85.3 and React 19.2.4. It appends a C++ TurboModule to the generated fixture and builds a standalone x64 Release host. The Visual Studio toolset and Windows SDK follow the same selection as the comparison job. A small separate Windows SDK program observes the app through UI Automation.

Each trial bundles the app afresh in production mode, starts a new process, and observes the client area without saving screenshots. A new 127.0.0.1 endpoint accepts the POST body for that trial and replies with its own random text. The test writes and reads a generated Unicode clipboard string on the disposable VM. The observer only sends digits to the foreground fixture after confirming ownership and native focus. No external URLs are launched and no language, theme or system settings are changed.

The role check reads two accessible names and control types. The switch check uses the UI Automation toggle pattern. The announcement check listens for a matching UI Automation notification. It does not assess spoken output. The direction check compares explicitly laid-out LTR and RTL rows and reads the automatic swapping flag. It does not exercise a language override. A failed observer, missing pixels or a timeout is incomplete evidence and must not be counted as proof of missing product support. External URL launches, native message dialogs and the former Paper renderer remain outside the fixture.
