import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function AboutPage() {
  return (
    <EditorialCmsPage
      slug="about"
      fallbackTitle="About Us"
      fallbackHeading="Mridu Sut — Little Moments, Wrapped in Love."
      heroImage="/images/story-nursery.jpg"
      fallbackSections={[
        {
          title: "Who We Are",
          text: "Mridu Sut is a direct-to-consumer baby essentials brand focused on calm, thoughtfully designed organic muslin swaddles, gentle newborn apparel, everyday accessories, and keepsake gift sets.",
        },
        {
          title: "Our Material Philosophy",
          text: "We centre our collection around breathable, open-weave double-gauze cotton muslin chosen for softness, airflow, and gentle comfort during a baby's earliest days. Detailed material specifications are published only after verification.",
        },
        {
          title: "Honest Claims & Transparency",
          text: "We enforce an automated verification gate on our storefront: certification records appear on product pages only when they are verified and unexpired. We never publish fabricated testimonials or unverified certification claims.",
        },
        {
          title: "Thoughtful Gifting",
          text: "Gift orders include optional wrapping, a personal plain-text note (up to 250 characters), and packing slips that automatically omit prices.",
        },
      ]}
    />
  );
}
