export default function Overview() {
  return (
    <>
      <section class="intro">
        <div>
          <h1 id="heading">Web frameworks</h1>
          <p id="subtitle"></p>
        </div>
        <div class="chart-actions">
          <a id="requirements" class="control" href="#chart-project-requirements">
            Project requirements
          </a>
          <button id="open-group" class="control" hidden>
            Compare
          </button>
          <a class="control" id="browse-projects" href="?view=table#analysis"></a>
        </div>
      </section>
      <div id="scope-controls" hidden></div>
      <div id="study-controls" hidden>
        <div id="modes" role="group" aria-label="Chart selection">
          <button id="mode-leaders" aria-pressed="true">
            Category leaders
          </button>
          <button id="choose-products" aria-pressed="false" aria-haspopup="dialog">
            Custom comparison
          </button>
        </div>
        <button id="study-picker" aria-haspopup="dialog"></button>
      </div>
      <nav id="switcher" aria-label="Choose a chart" hidden></nav>
      <div id="charts" role="region" aria-label="Index charts" hidden></div>
      <div id="tooltip" role="tooltip" hidden></div>
      <nav id="project-links" aria-label="Project profiles"></nav>
      <div id="leaders" hidden></div>
    </>
  );
}
