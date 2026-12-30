import Sheets from "../components/Sheets";
import Overview from "../components/Overview";
import News from "../components/News";
import Analysis from "../components/Analysis";
import Directory from "../components/Directory";

export default function Home() {
  return (
    <>
      <Sheets />
      <Overview />
      <News />
      <Analysis />
      <aside id="compare" hidden>
        <span id="selected"></span>
        <button id="clear">Clear</button>
        <button id="show">Compare</button>
      </aside>
      <Directory />
    </>
  );
}
