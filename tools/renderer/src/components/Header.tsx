export default function Header() {
  return (
    <header class="site-header">
      <div class="wrap head">
        <a class="brand" href="?" aria-label="Web Analysis home">
          Web Analysis
        </a>
        <nav aria-label="Resources">
          <a id="news-link" href="?page=news">
            News
          </a>
          <details id="guide-menu">
            <summary>
              Methodology<i data-icon="down"></i>
            </summary>
            <div class="guide-links">
              <a
                id="method"
                href="?page=methodology"
                aria-labelledby="method-name"
                aria-describedby="method-note"
              >
                <i data-icon="book"></i>
                <span id="method-name">Methodology</span>
                <small id="method-note">How we test and score tools</small>
              </a>
              <a
                id="dictionary"
                href="?page=metrics"
                aria-labelledby="metrics-name"
                aria-describedby="metrics-note"
              >
                <i data-icon="bars"></i>
                <span id="metrics-name">Metrics</span>
                <small id="metrics-note">Definitions and units</small>
              </a>
              <a id="framework-lab" href="lab.html" aria-labelledby="lab-name" aria-describedby="lab-note">
                <i data-icon="bars"></i>
                <span id="lab-name">Framework benchmarks</span>
                <small id="lab-note">Compare evidence and test weights</small>
              </a>
            </div>
          </details>
          <a
            class="tools"
            aria-label="Benchmark tools on GitHub"
            href="https://github.com/kratejs/index-benchmarks/tree/main/benchmarks"
          >
            <i data-icon="github"></i>
            <span>Benchmark tools</span>
          </a>
          <button id="theme" aria-label="Change theme"></button>
        </nav>
      </div>
    </header>
  );
}
