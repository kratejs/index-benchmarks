import roster from "../../../../data/roster.json";

const categories = [
  { key: "web", label: "Web" },
  { key: "tooling", label: "Build tools" },
  { key: "server", label: "Servers" },
  { key: "engine", label: "JS engines" },
  { key: "runtime", label: "Runtimes" },
  { key: "native", label: "Desktop" },
  { key: "all", label: "All tools" },
];

export default function Sheets() {
  return (
    <nav class="sheets" aria-label="Benchmark sheets" id="sheets">
      {categories.map(({ key, label }) => (
        <button data-sheet={key} data-label={label}>
          {label}
          <span>
            {roster.tools.filter((tool) => key === "all" || tool.tabs.includes(key)).length}
          </span>
        </button>
      ))}
    </nav>
  );
}
