import { Link } from "react-router-dom";
import { InstagramLogo, LinkedinLogo, WhatsappLogo } from "@phosphor-icons/react";

// Ink footer to anchor the white body — like haus & haus / White & Co
export default function Footer() {
  return (
    <footer className="bg-[#101418] text-neutral-300" data-testid="site-footer">
      <div className="max-w-[1440px] mx-auto px-6 lg:px-12 py-16 grid grid-cols-2 md:grid-cols-4 gap-10">
        <div className="col-span-2 md:col-span-1">
          <div className="flex items-center gap-3 mb-6">
            <img
              src="https://customer-assets.emergentagent.com/job_penta-realty-uae/artifacts/lk46xfkn_Point%20Penta%20Logo%20png.png"
              alt="Point Penta"
              className="h-11 w-auto invert brightness-0 opacity-90"
            />
          </div>
          <p className="text-sm leading-relaxed max-w-xs text-neutral-400">
            Boutique Dubai brokerage. Curated residential, off-plan and commercial mandates across the emirate.
          </p>
          <div className="flex items-center gap-4 mt-6">
            <a href="#" aria-label="Instagram" className="hover:text-[#0F3D2E]"><InstagramLogo size={20} /></a>
            <a href="#" aria-label="LinkedIn" className="hover:text-[#0F3D2E]"><LinkedinLogo size={20} /></a>
            <a href="#" aria-label="WhatsApp" className="hover:text-[#0F3D2E]"><WhatsappLogo size={20} /></a>
          </div>
        </div>

        <div>
          <div className="overline text-neutral-500 mb-5">Discover</div>
          <ul className="space-y-3 text-sm">
            <li><Link to="/properties" className="hover:text-[#0F3D2E]">Buy</Link></li>
            <li><Link to="/rent" className="hover:text-[#0F3D2E]">Rent</Link></li>
            <li><Link to="/projects" className="hover:text-[#0F3D2E]">Projects</Link></li>
            <li><Link to="/commercial" className="hover:text-[#0F3D2E]">Commercial</Link></li>
            <li><Link to="/areas" className="hover:text-[#0F3D2E]">Communities</Link></li>
            <li><Link to="/developers" className="hover:text-[#0F3D2E]">Developers</Link></li>
            <li><Link to="/faq" className="hover:text-[#0F3D2E]">FAQ</Link></li>
          </ul>
        </div>

        <div>
          <div className="overline text-neutral-500 mb-5">Services</div>
          <ul className="space-y-3 text-sm">
            <li><Link to="/services" className="hover:text-[#0F3D2E]">Sales & Advisory</Link></li>
            <li><Link to="/valuation" className="hover:text-[#0F3D2E]">Free Valuation</Link></li>
            <li><Link to="/list-with-us" className="hover:text-[#0F3D2E]">List with us</Link></li>
            <li><Link to="/calculators" className="hover:text-[#0F3D2E]">Calculators</Link></li>
            <li><Link to="/journal" className="hover:text-[#0F3D2E]">Journal</Link></li>
          </ul>
        </div>

        <div>
          <div className="overline text-neutral-500 mb-5">Point Penta</div>
          <ul className="space-y-3 text-sm">
            <li><Link to="/about" className="hover:text-[#0F3D2E]">About</Link></li>
            <li><Link to="/agents" className="hover:text-[#0F3D2E]">Team</Link></li>
            <li><Link to="/contact" className="hover:text-[#0F3D2E]">Contact</Link></li>
            <li><Link to="/login" className="hover:text-[#0F3D2E]">Agent portal</Link></li>
          </ul>
          <div className="mt-6 text-xs leading-relaxed text-neutral-500">
            902, Ithra Tower<br />
            Al Garhoud, Dubai, UAE<br />
            +971 55 739 6664<br />
            info@pointpenta.com<br />
            <span className="text-neutral-500 text-xs mt-2 inline-block">Mon–Sat · 9:00 a.m. – 7:00 p.m. GST</span>
          </div>
        </div>
      </div>

      <div className="border-t border-neutral-800">
        <div className="max-w-[1440px] mx-auto px-6 lg:px-12 py-5 flex flex-col md:flex-row items-center justify-between text-xs text-neutral-500">
          <span>© {new Date().getFullYear()} Point Penta Real Estate LLC. RERA ORN 12345.</span>
          <span>Regulated by the Dubai Land Department & RERA.</span>
        </div>
      </div>
    </footer>
  );
}
