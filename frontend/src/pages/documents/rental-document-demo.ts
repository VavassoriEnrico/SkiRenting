export type RentalDocumentSettings = {
  businessName: string; businessAddress: string; businessContacts: string; conditions: string;
};
export type RentalDocumentData = {
  demo?: boolean; rentalKind?: 'daily' | 'seasonal' | 'legacy'; statusLabel?: string; notice?: string;
  totals?: { subtotal: number | null; discount: number | null; total: number | null; paid: number; balance: number | null };
  number: string; location: string; kind: string; startsOn: string; endsOn: string; days: number;
  customer: { name: string; phone: string; email: string; hotel: string };
  items: { code: string; material: string; size: string; pack: string; dailyCents: number | null; totalCents: number | null; included?: boolean }[];
  discountPercent: number; discountName: string;
  payments: { date: string; method: string; amountCents: number }[];
  notes: string;
};

// Intestazione e testi da definire con il proprietario. Nessun dato reale.
export const defaultRentalDocumentSettings: RentalDocumentSettings = {
  businessName: 'Powder Ski Rent',
  businessAddress: 'Via Innocenti De Giacomi, 8 · 23024 · Madesimo, SO',
  businessContacts: '+39 334 717 5725 · powder.madesimo@gmail.com · P.Iva 10668640963',
  conditions: '',
};

export const demoRentalDocument: RentalDocumentData = {
  number: 'DEMO-001', location: 'Madesimo', kind: 'Giornaliero',
  startsOn: '2026-12-12', endsOn: '2026-12-14', days: 3,
  customer: { name: 'Luca Bianchi', phone: '+39 000 0000000', email: 'cliente@example.com', hotel: 'Albergo dimostrativo' },
  items: [
    { code: 'DEMO-SCI01', material: 'Sci · Atomic Redster', size: '170 cm', pack: 'Pack 1', dailyCents: 3000, totalCents: 9000 },
    { code: 'DEMO-SCA01', material: 'Scarponi sci · Dalbello DS', size: '27.5', pack: 'Incluso nel pack 1', dailyCents: 0, totalCents: 0, included: true },
    { code: '1', material: 'Bastoncini', size: '—', pack: 'Inclusi con gli sci', dailyCents: 0, totalCents: 0, included: true },
    { code: 'DEMO-SNO01', material: 'Snowboard · Burton Custom', size: '156 cm', pack: 'Pack 2', dailyCents: 3500, totalCents: 10500 },
    { code: 'DEMO-SCA02', material: 'Scarponi snowboard · Burton Moto', size: '42', pack: 'Incluso nel pack 2', dailyCents: 0, totalCents: 0, included: true },
    { code: 'DEMO-CAS01', material: 'Casco · Head Radar', size: 'M', pack: 'Singolo', dailyCents: 500, totalCents: 1500 },
  ],
  discountPercent: 15, discountName: 'Sconto albergo',
  payments: [{ date: '12/12/2026 09:15', method: 'Carta', amountCents: 5000 }],
  notes: 'Esempio: riconsegna del materiale entro la chiusura del negozio.',
};
