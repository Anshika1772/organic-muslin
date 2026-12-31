import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function ReturnsPolicyPage() {
  return (
    <EditorialCmsPage
      slug="returns-policy"
      fallbackTitle="Return & Refund Policy"
      fallbackHeading="Cancellation & Refund Policy"
      fallbackSections={[
        {
          title: "1. Order Cancellations",
          text: "Orders that have not yet been dispatched may be eligible for cancellation from your Account Dashboard (or by contacting support). Once an order is packed and handed to a carrier, cancellation may no longer be possible and the return process would apply instead.",
        },
        {
          title: "2. Return Eligibility",
          text: "Return eligibility, applicable return windows (configured per active market), and product conditions (such as unused, unwashed items with original tags) are displayed in your Account Dashboard for delivered orders. Items marked final sale are excluded from returns.",
        },
        {
          title: "3. Damaged, Defective, or Incorrect Products",
          text: "If you receive a damaged, defective, or incorrect item, please submit a return request from your Account Dashboard and attach clear photographs (1–3 photos) showing the issue, or reach out via our Contact Us page with your order number.",
        },
        {
          title: "4. Inspection & Refund Method",
          text: "All return requests are reviewed and inspected before a refund or exchange is approved. Approved refunds are processed strictly back to the original payment method used for the order, capped at the captured refundable balance.",
        },
        {
          title: "5. Refund Processing Timeline",
          text: "Once a refund is initiated by our team, you will receive an update with its reference status. Final bank or card settlement time depends on your payment provider and issuing bank. Exact business-day commitments will be confirmed here by the store owner prior to live commercial orders.",
        },
        {
          title: "6. Customer Support",
          text: "For help with a cancellation, return request, or refund status, please use our Contact Us page and include your order number.",
        },
      ]}
    />
  );
}
