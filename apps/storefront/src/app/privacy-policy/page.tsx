import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function PrivacyPolicyPage() {
  return (
    <EditorialCmsPage
      slug="privacy-policy"
      fallbackTitle="Privacy Policy"
      fallbackHeading="Privacy Policy"
      fallbackSections={[
        {
          title: "1. Personal Data We Collect",
          text: "When you browse, create an account, place an order, or contact Mridu Sut, we may collect your name, email address, phone number, shipping and billing addresses, order history, optional gift messages, and optional marketing or WhatsApp consent preferences.",
        },
        {
          title: "2. Purpose of Collection",
          text: "We use your information to process and fulfil orders, manage customer accounts and returns, send transactional updates (order confirmations, shipping notices, password resets), answer support inquiries, prevent fraud, and improve our products and website.",
        },
        {
          title: "3. Order & Payment Information",
          text: "All payment transactions are handled through hosted or tokenised payment providers. Mridu Sut never collects, processes, or stores raw credit/debit card numbers, CVVs, or UPI PINs on its servers.",
        },
        {
          title: "4. Cookies & Local Storage",
          text: "We use essential cookies and browser storage to maintain secure login sessions, protect forms, retain your shopping bag across visits, and remember your selected country/currency. Optional marketing messages require your explicit opt-in consent.",
        },
        {
          title: "5. Service Providers & Data Sharing",
          text: "We share only the minimum data necessary with trusted service providers that help us operate the store (hosting infrastructure, payment gateways, shipping carriers, and transactional notification providers). We do not sell customer personal information.",
        },
        {
          title: "6. Data Retention & Your Rights",
          text: "Account and order records are retained as needed for fulfilment, support, auditing, and legal obligations. Signed-in customers can view their profile, addresses, and orders, and submit a data export or account deletion request directly from their Account Dashboard or via our Contact Us page.",
        },
        {
          title: "7. Privacy Requests & Contact",
          text: "For privacy inquiries, corrections, or deletion requests, please reach out through our Contact Us page (select topic 'Privacy & Data Request'). Formal grievance officer and registered contact details will be published here upon owner confirmation.",
        },
      ]}
    />
  );
}
