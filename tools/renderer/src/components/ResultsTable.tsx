export default function ResultsTable() {
  return (
    <div id="table-panel" role="tabpanel" aria-labelledby="view-table" hidden>
      <section class="bar" aria-label="Table controls">
        <label class="search">
          <i data-icon="search"></i>
          <input
            id="q"
            type="search"
            autocomplete="off"
            placeholder="Search"
            aria-label="Search tools or repositories"
          />
          <kbd>/</kbd>
        </label>
        <div class="table-selects">
          <div class="field">
            <i data-icon="code"></i>
            <select id="filter" aria-label="Filter by repository language"></select>
            <i data-icon="down"></i>
          </div>
          <div class="field">
            <i data-icon="order"></i>
            <select id="order" aria-label="Order tools"></select>
            <i data-icon="down"></i>
          </div>
        </div>
        <button class="control" id="advanced" aria-expanded="false" aria-controls="facets">
          <i data-icon="filter"></i>Filters
        </button>
        <button
          class="control"
          id="columns"
          aria-controls="mobile-sheet"
          aria-haspopup="dialog"
          aria-expanded="false"
        >
          <i data-icon="cols"></i>Columns
        </button>
        <button
          class="control"
          id="csv"
          aria-label="Download visible columns as CSV"
          title="Download CSV"
        >
          <i data-icon="download"></i>
        </button>
      </section>
      <div id="facets" hidden></div>
      <div id="uncertainty"></div>
      <div class="tablebox" role="region" tabindex="0" aria-label="Tool comparison table">
        <table>
          <thead id="heads"></thead>
          <tbody id="rows"></tbody>
        </table>
        <div id="empty" hidden>
          <strong>No matching tools</strong>
          <p>Try a different search or clear your filters.</p>
          <button class="control" id="reset">
            Clear filters
          </button>
        </div>
      </div>
      <div class="bottom">
        <span id="counter" role="status"></span>
        <span id="foot"></span>
      </div>
    </div>
  );
}
