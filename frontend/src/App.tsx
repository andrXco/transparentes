// Router shell only: each screen lives in src/screens/ so workers edit independent files.
import { useEffect, useState, type ReactNode } from "react";
import { type Page, pageFromHash } from "./navigation";
import Home from "./screens/Home";
import Request from "./screens/Request";
import Received from "./screens/Received";
import Passport from "./screens/Passport";
import Observatory from "./screens/Observatory";
import Report from "./screens/Report";
import Login from "./screens/Login";
import Registry from "./screens/Registry";
import Review from "./screens/Review";
import Delivery from "./screens/Delivery";

export default function App() {
  const [page, setPage] = useState<Page>(pageFromHash);

  useEffect(() => {
    const updatePage = () => setPage(pageFromHash());
    window.addEventListener("hashchange", updatePage);
    return () => window.removeEventListener("hashchange", updatePage);
  }, []);

  const go = (nextPage: Page) => {
    if (nextPage === page) {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    window.location.hash = `/${nextPage}`;
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const pages: Record<Page, ReactNode> = {
    home: <Home go={go} />,
    request: <Request go={go} />,
    received: <Received go={go} />,
    passport: <Passport go={go} />,
    observatory: <Observatory go={go} />,
    report: <Report go={go} />,
    login: <Login go={go} />,
    registry: <Registry go={go} />,
    review: <Review go={go} />,
    delivery: <Delivery go={go} />,
  };

  return (
    <div className="app-root">
      {pages[page]}
      <footer className="site-footer">
        <img src="/assets/traza/logo-dark.svg" alt="traza." />
        <p>Prototipo navegable · Datos de demostración · Manizales, Pereira y Cali</p>
      </footer>
    </div>
  );
}
