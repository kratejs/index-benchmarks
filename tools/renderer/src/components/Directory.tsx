import roster from "../../../../data/roster.json";

// Keep the project directory readable when the interactive charts cannot run.
export default function Directory() {
  return (
    <noscript>
      <section class="directory">
        <h2>All tools</h2>
        <p>Enable JavaScript for interactive charts, search and comparisons.</p>
        <ul>
          {roster.tools.map((tool) => (
            <li>
              <a href={"https://github.com/" + tool.repo}>{tool.name}</a>
            </li>
          ))}
        </ul>
      </section>
    </noscript>
  );
}
