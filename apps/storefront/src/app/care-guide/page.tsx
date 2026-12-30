import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function CareGuidePage() {
  return (
    <EditorialCmsPage
      slug="care-guide"
      fallbackTitle="Care Guide"
      fallbackHeading="Caring for your organic muslin essentials"
      fallbackSections={[
        {
          title: "Gentle Washing",
          text: "Wash cold on a gentle cycle with a mild, baby-safe detergent. Wash similar shades together before first use.",
        },
        {
          title: "Drying",
          text: "Air dry in shade whenever possible to preserve softness and colour, or tumble dry on low heat.",
        },
        {
          title: "What to Avoid",
          text: "Avoid chlorine bleach, harsh stain removers, and heavy fabric softeners that can coat natural cotton fibres.",
        },
      ]}
    />
  );
}
