import Header from "../components/Header";
import Footer from "../components/Footer";

export default function Layout({ children }: { children: any }) {
  return (
    <>
      <Head>
        <meta
          name="description"
          content="Explore frameworks, build tools, servers, JavaScript engines, runtimes and desktop toolkits. See how Web Analysis measures speed, memory, CPU time and output size."
        />
        <title>Web Analysis — Frameworks and developer tools</title>
        <script src="theme.js?v=25"></script>
        <link rel="stylesheet" href="style.css?v=25" />
        <script defer src="snapshot.js?v=25"></script>
        <script defer src="app.js?v=25"></script>
        <script defer src="mobile.js?v=25"></script>
        <script defer src="guide.js?v=25"></script>
        <script defer src="news.js?v=25"></script>
        <script defer src="datasets.js?v=25"></script>
        <script defer src="studies.js?v=25"></script>
        <script defer src="platforms.js?v=25"></script>
        <script defer src="insights.js?v=25"></script>
        <script defer src="profiles.js?v=25"></script>
      </Head>
      <Header />
      <main class="wrap">
        {children}
        <Footer />
      </main>
      <dialog aria-labelledby="title">
        <header>
          <h2 id="title"></h2>
          <button id="close" aria-label="Close">
            <i data-icon="close"></i>
          </button>
        </header>
        <div id="body"></div>
      </dialog>
    </>
  );
}
