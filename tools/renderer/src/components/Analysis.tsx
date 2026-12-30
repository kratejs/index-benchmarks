import ResultsTable from "./ResultsTable";
export default function Analysis() {
  return (
    <section id="analysis" aria-labelledby="detail-heading">
      <div id="context">
        <h2 id="detail-heading">Detailed analysis</h2>
        <span id="legend"></span>
        <a id="workload">
          View protocol <i data-icon="arrow"></i>
        </a>
      </div>
      <div id="views" role="tablist" aria-label="Analysis view">
        <button
          type="button"
          id="view-charts"
          role="tab"
          aria-controls="details-panel"
          aria-selected="true"
        >
          <i data-icon="bars"></i>Charts
        </button>
        <button
          type="button"
          id="view-history"
          role="tab"
          aria-controls="history-panel"
          aria-selected="false"
          hidden
        >
          <i data-icon="history"></i>History
        </button>
        <button
          type="button"
          id="view-table"
          role="tab"
          aria-controls="table-panel"
          aria-selected="false"
        >
          <i data-icon="table"></i>Table
        </button>
      </div>
      <div id="details-panel" role="tabpanel" aria-labelledby="view-charts">
        <div class="chart-grid"></div>
      </div>
      <div id="history-panel" role="tabpanel" aria-labelledby="view-history" hidden></div>
      <ResultsTable />
    </section>
  );
}
