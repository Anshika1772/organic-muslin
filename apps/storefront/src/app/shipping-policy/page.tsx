import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function ShippingPolicyPage() {
  return (
    <EditorialCmsPage
      slug="shipping-policy"
      fallbackTitle="Shipping Policy"
      fallbackHeading="Shipping & Delivery Policy"
      fallbackSections={[
        {
          title: "1. Dispatch Process",
          text: "Once your payment is confirmed, orders move into processing and packing. Exact handling and dispatch timelines are confirmed by our operations team prior to launch and displayed on your order status and tracking page.",
        },
        {
          title: "2. Shipping Coverage",
          text: "Mridu Sut enables shipping markets country-by-country. Active shipping countries and currencies can be selected in the header and at checkout. If your country is not yet active, you may join the launch waitlist at checkout.",
        },
        {
          title: "3. Delivery Estimates",
          text: "Estimated delivery ranges for each available shipping method are calculated server-side and shown transparently at checkout before you place your order. Actual transit times may vary due to carrier capacity, weather, public holidays, or remote delivery locations.",
        },
        {
          title: "4. Shipping Charges, Taxes & Duties",
          text: "Shipping charges (including any applicable free-shipping thresholds) are calculated automatically based on your destination and order details and displayed in the checkout summary before payment. For international orders, checkout discloses whether duties are prepaid (DDP) or payable on delivery (DAP).",
        },
        {
          title: "5. Tracking & Delayed Deliveries",
          text: "Once your order ships, you can follow status updates on our Track Order page using your order number and email address. If your delivery appears delayed or encounters an issue, please contact our support team through the Contact Us page with your order number.",
        },
      ]}
    />
  );
}
