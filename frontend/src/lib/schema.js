// JSON-LD schema.org builders — used by <SEO> component.
const SITE = process.env.REACT_APP_BACKEND_URL || "";

export function organizationSchema() {
  return {
    "@context": "https://schema.org",
    "@type": "RealEstateAgent",
    name: "Point Penta Real Estate LLC",
    url: SITE,
    logo: `${SITE}/logo.png`,
    address: {
      "@type": "PostalAddress",
      streetAddress: "902, Ithra Tower, Al Garhoud",
      addressLocality: "Dubai",
      addressCountry: "AE",
    },
    telephone: "+971-55-739-6664",
    email: "info@pointpenta.com",
    openingHours: "Mo,Tu,We,Th,Fr,Sa 09:00-19:00",
    areaServed: { "@type": "City", name: "Dubai" },
    sameAs: [],
  };
}

export function breadcrumbSchema(items) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((it, i) => ({
      "@type": "ListItem",
      position: i + 1,
      name: it.name,
      item: `${SITE}${it.path}`,
    })),
  };
}

export function faqSchema(faqs) {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: faqs.map((f) => ({
      "@type": "Question",
      name: f.q,
      acceptedAnswer: { "@type": "Answer", text: f.a },
    })),
  };
}

export function listingSchema(p) {
  return {
    "@context": "https://schema.org",
    "@type": "RealEstateListing",
    name: p.title,
    description: p.description?.slice(0, 500),
    url: `${SITE}/properties/${p.id}`,
    datePosted: p.created_at,
    image: (p.images || []).slice(0, 4).map((im) => im?.startsWith?.("http") ? im : `${SITE}/api/files/${im}`),
    address: {
      "@type": "PostalAddress",
      addressLocality: p.community,
      addressRegion: p.city || "Dubai",
      addressCountry: "AE",
      streetAddress: p.address || "",
    },
    geo: p.latitude && p.longitude ? {
      "@type": "GeoCoordinates",
      latitude: p.latitude, longitude: p.longitude,
    } : undefined,
    numberOfBedrooms: p.bedrooms || undefined,
    numberOfBathroomsTotal: p.bathrooms || undefined,
    floorSize: p.area_sqft ? { "@type": "QuantitativeValue", value: p.area_sqft, unitCode: "FTK" } : undefined,
    offers: {
      "@type": "Offer",
      price: p.price,
      priceCurrency: p.currency || "AED",
      availability: p.status === "published" ? "https://schema.org/InStock" : "https://schema.org/SoldOut",
    },
  };
}
