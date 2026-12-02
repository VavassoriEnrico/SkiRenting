export type SavedSale = {
  deleted_at?: string | null;
  id: string; sale_number: number; customer_id: string; location_id: string;
  customer_snapshot: { first_name: string; last_name: string; email: string | null; phone: string | null };
  total: string; payment_method: string; notes: string | null; created_at: string;
  items: { id: string; inventory_id: string; variant_id: string; quantity: number; unit_price: string; total: string;
    material_snapshot: { category_id: string; category: string; brand: string; model: string; year: number | null; category_label: string | null; details: Record<string, string | number | null> } }[];
};
export const saleMoney = (value: string | number) => new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' }).format(Number(value));
export const saleDate = (value: string) => new Intl.DateTimeFormat('it-IT', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Rome' }).format(new Date(value));
export function materialDetails(details: Record<string, string | number | null>) {
  const labels: Record<string, string> = { length_cm: 'Lunghezza', height_cm: 'Altezza', size_label: 'Taglia', lens: 'Lente' };
  return Object.entries(details).filter(([,v]) => v != null).map(([key,value]) => `${labels[key] || key}: ${value}`).join(' · ') || '—';
}
