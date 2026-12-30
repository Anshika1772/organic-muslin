import { EditorialCmsPage } from "@/components/EditorialCmsPage";

export default function CookiesPage() {
  return (
    <EditorialCmsPage
      slug="cookies"
      fallbackTitle="Cookie Notice"
      fallbackHeading="Cookie Notice"
      fallbackSections={[
        {
          title: "1. Essential Cookies & Storage",
          text: "Mridu Sut uses essential HttpOnly cookies and browser storage strictly to keep your shopping bag intact, maintain separate secure login sessions for customers and administrators, protect forms, and remember your selected country and currency.",
        },
        {
          title: "2. Optional Analytics & Marketing",
          text: "Optional analytics or marketing technologies are never enabled without explicit consent. You can manage communication preferences from your Account Dashboard or footer subscription form.",
        },
        {
          title: "3. Managing Cookies",
          text: "You can control or delete cookies in your browser settings. Disabling essential cookies may prevent login sessions, shopping bags, or checkout from functioning properly.",
        },
      ]}
    />
  );
}
