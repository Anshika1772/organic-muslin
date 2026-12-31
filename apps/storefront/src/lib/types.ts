export interface Category {
  id: string;
  name: string;
  slug: string;
  description: string;
  image_url: string;
  sort_order: number;
  product_count: number;
}

export interface ProductCardData {
  id: string;
  slug: string;
  name: string;
  short_description: string;
  category: { id: string; name: string; slug: string };
  image: string;
  image_alt: string;
  price_from_minor: number;
  price_varies: boolean;
  compare_at_minor: number | null;
  currency: string;
  badges: string[];
  is_bundle: boolean;
  available: boolean;
  has_verified_cert: boolean;
}

export interface ProductVariant {
  id: string;
  sku: string;
  size: string;
  colour: string;
  colour_hex: string;
  price_minor: number;
  compare_at_minor: number | null;
  currency: string;
  tax_inclusive: boolean;
  weight_g: number;
  available_qty: number;
  available_qty_display: string;
  in_stock: boolean;
  low_stock: boolean;
}

export interface CertificationInfo {
  id: string;
  type: string;
  number: string;
  scope: string;
  issued_at: string;
  valid_until: string;
  supplier_name: string;
  check_url: string;
  is_demo: boolean;
}

export interface ProductDetailData {
  id: string;
  slug: string;
  name: string;
  short_description: string;
  description: string;
  category: { name: string; slug: string };
  material: string;
  material_verified: boolean;
  specs: { label: string; value: string; verified: boolean }[];
  care_text: string;
  size_guide: { size: string; age: string; weight: string; length: string; fit_note: string }[];
  faqs: { question: string; answer: string }[];
  badges: string[];
  packaging_notes: string;
  is_bundle: boolean;
  bundle_components: { sku: string; name: string; size: string; colour: string; quantity: number }[];
  is_final_sale: boolean;
  return_window_days: number;
  images: { id: string; url: string; alt: string; variant_id: string | null }[];
  variants: ProductVariant[];
  certification: CertificationInfo | null;
  rating: { average: number; count: number; show_summary: boolean };
  reviews: {
    id: string;
    author: string;
    rating: number;
    title: string;
    body: string;
    brand_reply: string;
    verified_purchase: boolean;
    created_at: string;
  }[];
  related: ProductCardData[];
}

export interface CartItemData {
  id: string;
  variant_id: string;
  product_id: string;
  slug: string;
  name: string;
  sku: string;
  size: string;
  colour: string;
  image: string;
  image_alt: string;
  unit_price_minor: number;
  compare_at_minor: number | null;
  quantity: number;
  line_total_minor: number;
  available_qty: number;
  available: boolean;
}

export interface CartState {
  id: string;
  country: string;
  currency: string;
  items: CartItemData[];
  item_count: number;
  total_weight_g: number;
  subtotal_minor: number;
  discount_minor: number;
  free_shipping_by_coupon: boolean;
  coupon: {
    code: string;
    type: string;
    value: number;
    discount_minor: number;
    free_shipping: boolean;
  } | null;
  estimated_total_minor: number;
  free_shipping_threshold_minor: number;
  warnings: string[];
  cart_key?: string;
}

export interface CountryConfig {
  code: string;
  name: string;
  currency: string;
  active: boolean;
  tax_mode: "inclusive" | "exclusive";
  duty_mode: "ddp" | "dap";
  duty_note: string;
  free_shipping_threshold_minor: number;
  return_window_days: number;
}

export interface CustomerProfile {
  id: string;
  full_name: string;
  email: string;
  phone: string;
  verified: boolean;
  marketing_consent: boolean;
  whatsapp_consent: boolean;
}

export interface StoreConfig {
  brand_name: string;
  tagline: string;
  base_currency: string;
  payment_mode: string;
  store_mode?: string;
  gift_wrap_price_minor: number;
  countries: CountryConfig[];
  announcement: { text: string; link: string; active: boolean } | null;
  hero: {
    eyebrow: string;
    headline: string;
    subheadline: string;
    cta_label: string;
    cta_link: string;
    secondary_cta_label: string;
    secondary_cta_link: string;
    image_url: string;
  } | null;
}

export interface OrderDetail {
  id: string;
  number: string;
  email: string;
  phone: string;
  status: string;
  currency: string;
  subtotal_minor: number;
  discount_minor: number;
  shipping_minor: number;
  gift_wrap_minor: number;
  tax_minor: number;
  total_minor: number;
  shipping_address: Record<string, string>;
  shipping_method_label: string;
  is_gift: boolean;
  gift_wrap: boolean;
  gift_message: string;
  can_cancel: boolean;
  can_return: boolean;
  return_window_days: number;
  placed_at: string;
  delivered_at: string | null;
  payment: { provider: string; provider_ref: string; status: string; method: string } | null;
  items: {
    id: string;
    variant_id: string;
    name: string;
    sku: string;
    size: string;
    colour: string;
    image: string;
    unit_price_minor: number;
    discount_alloc_minor: number;
    tax_minor: number;
    quantity: number;
    line_total_minor: number;
    has_review: boolean;
  }[];
  shipments: {
    id: string;
    carrier: string;
    service: string;
    tracking_no: string;
    tracking_url: string;
    status: string;
    shipped_at: string | null;
    delivered_at: string | null;
    events: { time: string; status: string; location: string }[];
  }[];
  events: { from_status: string | null; to_status: string; note: string; time: string }[];
  returns: { id: string; number: string; status: string; reason: string; decision_note: string; created_at: string }[];
}
