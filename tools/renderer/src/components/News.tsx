const releases = [
  {
    name: "Astro 7.5",
    icon: "astro",
    date: "2026-12-10",
    label: "10 Dec 2026",
    url: "https://astro.build/blog/astro-750/",
    note: "Custom routes for server islands",
  },
  {
    name: "Next.js 16.5",
    icon: "nextdotjs",
    date: "2026-12-02",
    label: "2 Dec 2026",
    url: "https://nextjs.org/blog/next-16-5",
    note: "Remote cache reuse across deployments",
  },
  {
    name: "Nuxt 4.7",
    icon: "nuxt",
    date: "2026-11-23",
    label: "23 Nov 2026",
    url: "https://github.com/nuxt/nuxt/releases/tag/v4.7.0",
    note: "New diagnostics for template errors",
  },
];

export default function News() {
  return (
    <section class="news" aria-labelledby="news-heading">
      <div class="news-heading">
        <h2 id="news-heading">
          <a href="?page=news">Framework news</a>
        </h2>
        <a class="text" href="?page=news">
          All news <i data-icon="arrow"></i>
        </a>
      </div>
      <div class="news-grid">
        <section class="updates" aria-labelledby="changelog">
          <h3 id="changelog">
            <i data-icon="history"></i>Framework changelog
          </h3>
          {releases.map((release) => (
            <a href={release.url}>
              <img src={"assets/" + release.icon + ".svg"} alt="" />
              <span>
                <b>{release.name}</b>
                <time datetime={release.date}>{release.label}</time>
                <small>{release.note}</small>
              </span>
              <i data-icon="external"></i>
            </a>
          ))}
        </section>
      </div>
    </section>
  );
}
