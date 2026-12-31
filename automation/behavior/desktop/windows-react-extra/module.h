// Compiled into the template's existing CompReactPackageProvider translation unit.
REACT_TURBO_MODULE(IndexProbe)
struct IndexProbe {
  REACT_SYNC_METHOD(product)
  double product(double x, double y) noexcept { return x * y; }

  REACT_SYNC_METHOD(clipboardAllowed)
  bool clipboardAllowed() noexcept {
    wchar_t text[32]{};
    return GetEnvironmentVariableW(L"RUNNER_ENVIRONMENT", text, 32) == 13 &&
           wcscmp(text, L"github-hosted") == 0 &&
           GetEnvironmentVariableW(L"INDEX_CI_CLIPBOARD", text, 32) == 3 &&
           wcscmp(text, L"yes") == 0;
  }
};
