import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function MaterialsPage() {
  return (
    <EditorialCmsPage
      slug="materials"
      fallbackTitle="Our Materials"
      fallbackHeading="Breathable double-gauze cotton muslin"
      heroImage="/images/story-weave.jpg"
      fallbackSections={[
        {
          title: "Open-Weave Breathability",
          text: "Muslin is a lightweight, loosely woven cotton fabric. Our double-gauze construction pairs two delicate layers to encourage gentle airflow for everyday baby comfort.",
        },
        {
          title: "Naturally Soft Over Time",
          text: "Cotton muslin softens with repeated gentle washing without relying on heavy synthetic coatings or optical brighteners.",
        },
        {
          title: "Verification Policy",
          text: "Detailed fabric specs (such as final GSM weight, dye certifications, and supplier licences) are published on product pages strictly after verification. Unverified or pending claims remain hidden.",
        },
      ]}
    />
  );
}
