import Nav from "./Nav";
import Footer from "./Footer";
import AIChat from "../AIChat";
import CompareBar from "../CompareBar";
import { Outlet } from "react-router-dom";
import { Helmet } from "react-helmet-async";
import { organizationSchema } from "../../lib/schema";

export default function PublicLayout() {
  return (
    <div className="min-h-screen bg-white text-[#101418]">
      <Helmet>
        <script type="application/ld+json">{JSON.stringify(organizationSchema())}</script>
      </Helmet>
      <Nav />
      <main className="pt-20">
        <Outlet />
      </main>
      <Footer />
      <CompareBar />
      <AIChat />
    </div>
  );
}
