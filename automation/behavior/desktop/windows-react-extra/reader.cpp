// Read only the fixture window's UIA subtree. Send two digits on hosted CI only.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <ole2.h>
#include <UIAutomation.h>
#include <wrl.h>
#include <atomic>
#include <iostream>
#include <string>

using namespace Microsoft::WRL;

struct Notifications final : RuntimeClass<RuntimeClassFlags<ClassicCom>, IUIAutomationNotificationEventHandler> {
  std::wstring token;
  std::atomic_bool matched{false};
  HRESULT STDMETHODCALLTYPE HandleNotificationEvent(IUIAutomationElement *, NotificationKind,
      NotificationProcessing, BSTR value, BSTR) override {
    if (value && token == value) matched.store(true);
    return S_OK;
  }
};

using Element = ComPtr<IUIAutomationElement>;

Element find(IUIAutomation *client, IUIAutomationElement *root, const wchar_t *id) {
  Element target;
  ComPtr<IUIAutomationCondition> condition;
  VARIANT v{};
  v.vt = VT_BSTR;
  v.bstrVal = SysAllocString(id);
  if (SUCCEEDED(client->CreatePropertyCondition(UIA_AutomationIdPropertyId, v, &condition)))
    root->FindFirst(TreeScope_Descendants, condition.Get(), &target);
  VariantClear(&v);
  return target;
}

bool named(Element target, const wchar_t *expected, CONTROLTYPEID type) {
  BSTR text = nullptr;
  CONTROLTYPEID actual = 0;
  bool ok = target && SUCCEEDED(target->get_CurrentControlType(&actual)) && actual == type &&
            SUCCEEDED(target->get_CurrentName(&text)) && text && wcscmp(text, expected) == 0;
  SysFreeString(text);
  return ok;
}

bool focus(Element target) {
  if (!target || FAILED(target->SetFocus())) return false;
  Sleep(180);
  BOOL focused = FALSE;
  return SUCCEEDED(target->get_CurrentHasKeyboardFocus(&focused)) && focused;
}

bool digit(HWND window, DWORD process, WORD key) {
  DWORD owner = 0;
  GetWindowThreadProcessId(window, &owner);
  if (GetForegroundWindow() != window || owner != process) return false;
  for (int vk : {VK_CONTROL, VK_MENU, VK_SHIFT, VK_LWIN, VK_RWIN})
    if (GetAsyncKeyState(vk) < 0) return false;
  INPUT strokes[2]{};
  for (auto &input : strokes) {
    input.type = INPUT_KEYBOARD;
    input.ki.wVk = key;
    input.ki.wScan = static_cast<WORD>(MapVirtualKeyW(key, MAPVK_VK_TO_VSC));
  }
  strokes[1].ki.dwFlags = KEYEVENTF_KEYUP;
  return SendInput(2, strokes, sizeof(INPUT)) == 2;
}

bool switchOn(Element target) {
  ComPtr<IUIAutomationTogglePattern> toggle;
  if (!target || FAILED(target->GetCurrentPatternAs(UIA_TogglePatternId,
      IID_PPV_ARGS(toggle.GetAddressOf()))) || !toggle) return false;
  ToggleState state = ToggleState_Indeterminate;
  if (FAILED(toggle->get_CurrentToggleState(&state)) || state != ToggleState_Off ||
      FAILED(toggle->Toggle())) return false;
  for (int i = 0; i < 20; ++i) {
    Sleep(65);
    if (SUCCEEDED(toggle->get_CurrentToggleState(&state)) && state == ToggleState_On) return true;
  }
  return false;
}

bool envMatches(const wchar_t *name, const wchar_t *expected) {
  wchar_t buf[48]{};
  auto length = GetEnvironmentVariableW(name, buf, 48);
  return length > 0 && length < 48 && wcscmp(buf, expected) == 0;
}

int wmain(int argc, wchar_t **argv) {
  if (argc != 4 || !envMatches(L"RUNNER_ENVIRONMENT", L"github-hosted") ||
      !envMatches(L"GITHUB_ACTIONS", L"true") || !envMatches(L"SUITE", L"windows-react-extra")) return 1;
  HWND window = reinterpret_cast<HWND>(_wcstoui64(argv[1], nullptr, 10));
  DWORD pid = wcstoul(argv[2], nullptr, 10), owner = 0;
  GetWindowThreadProcessId(window, &owner);
  if (!pid || owner != pid || FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) return 2;
  ComPtr<IUIAutomation5> client;
  Element root;
  if (FAILED(CoCreateInstance(__uuidof(CUIAutomation8), nullptr, CLSCTX_INPROC_SERVER,
                              IID_PPV_ARGS(client.GetAddressOf()))) ||
      FAILED(client->ElementFromHandle(window, &root)) || !root) return 3;
  auto notices = Make<Notifications>();
  notices->token = argv[3];
  bool listening = SUCCEEDED(client->AddNotificationEventHandler(root.Get(), TreeScope_Subtree, nullptr, notices.Get()));
  if (listening) std::cout << "listener" << std::endl;
  auto key = find(client.Get(), root.Get(), L"key");
  auto link = find(client.Get(), root.Get(), L"ref");
  if (named(key, L"Action", UIA_ButtonControlTypeId) && named(link, L"Reference", UIA_HyperlinkControlTypeId))
    std::cout << "roles" << std::endl;
  auto first = find(client.Get(), root.Get(), L"first");
  auto second = find(client.Get(), root.Get(), L"second");
  bool started = focus(first);
  if (started && digit(window, pid, L'7')) std::cout << "edit" << std::endl;
  Sleep(360);
  if (focus(second) && started) std::cout << "focus" << std::endl;
  if (focus(key) && digit(window, pid, L'8')) std::cout << "keys" << std::endl;
  Sleep(360);
  if (switchOn(find(client.Get(), root.Get(), L"flag"))) std::cout << "toggle" << std::endl;
  if (listening) {
    for (int i = 0; i < 30 && !notices->matched.load(); ++i) Sleep(100);
    client->RemoveNotificationEventHandler(root.Get(), notices.Get());
    if (notices->matched.load()) std::cout << "notice" << std::endl;
  }
  return 0;
}
