import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function TermsPage() {
  return (
    <EditorialCmsPage
      slug="terms"
      fallbackTitle="Terms & Conditions"
      fallbackHeading="Terms & Conditions"
      fallbackSections={[
        {
          title: "1. Products & Ordering",
          text: "All products listed by Mridu Sut are subject to availability. Selecting a variant updates price, stock availability, and SKU dynamically. Product descriptions, colours, and photographs are presented as accurately as possible.",
        },
        {
          title: "2. Pricing & Payment",
          text: "Prices are displayed in Indian Rupees (INR / ₹) for India orders and in the applicable currency for other enabled markets. Final totals — including applicable discounts, shipping charges, optional gift wrap, and taxes — are calculated server-side and displayed clearly before payment. Payments are processed securely through hosted payment gateways; Mridu Sut never stores raw card numbers on its servers.",
        },
        {
          title: "3. Order Acceptance & Cancellation",
          text: "An order is confirmed only after payment is successfully verified by the backend. During checkout, inventory is temporarily reserved to prevent overselling. Orders may be cancelled according to the current fulfilment stage and Cancellation & Refund Policy; once dispatched, cancellations may no longer be possible.",
        },
        {
          title: "4. Customer Responsibilities",
          text: "You agree to provide accurate contact, delivery address, and recipient details when placing an order and to maintain the confidentiality of your account credentials. Misuse of the platform, promotional codes, or automated scraping is prohibited.",
        },
        {
          title: "5. Intellectual Property",
          text: "All brand elements, photography, copy, design assets, and software associated with Mridu Sut belong to Mridu Sut or its licensors and may not be copied or reused without prior written permission.",
        },
        {
          title: "6. Limitation of Liability & Disputes",
          text: "To the fullest extent permitted by applicable law, Mridu Sut is not liable for indirect or consequential damages arising from use of this website. Any questions or disputes may first be submitted through our Contact Us page. Legal entity name, governing jurisdiction, and formal escalation details will be updated here upon owner confirmation.",
        },
      ]}
    />
  );
}
