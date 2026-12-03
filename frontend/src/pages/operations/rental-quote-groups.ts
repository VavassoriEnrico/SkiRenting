import type { RentalItem } from '../inventory/rental-inventory';
import type { RentalQuote } from './RentalRecapSection';

type QuoteItem = RentalQuote['items'][number];
export const quoteLineKey = (item: QuoteItem) => item.line_key || item.inventory_id;
export type QuoteGroup = { title: string; packKeys: string[]; rows: { item: QuoteItem; formula: string }[] };

export function rentalQuoteGroups(items: QuoteItem[], equipment: RentalItem[]): QuoteGroup[] {
  const isPole = (item: QuoteItem) => item.code === '1' || equipment.some(unit => unit.id === item.inventory_id && unit.variant.category.code === 'poles');
  const freePoles = items.filter(item => isPole(item) && item.price_mode === 'included').sort((a, b) => {
    const position = equipment.findIndex(unit => unit.id === a.inventory_id) - equipment.findIndex(unit => unit.id === b.inventory_id);
    return position || quoteLineKey(a).localeCompare(quoteLineKey(b), 'it', { numeric: true });
  });
  // Un paio gratuito per ogni sci, nell'ordine usato dal riconoscimento automatico.
  const polesBySki = new Map(equipment.filter(unit => unit.variant.category.code === 'ski').map((unit, index) => [unit.id, freePoles[index]]));
  const used = new Set<string>();
  const groups: QuoteGroup[] = [];
  function append(group: QuoteGroup, item: QuoteItem, formula: string) {
    used.add(quoteLineKey(item));
    group.rows.push({ item, formula });
    const poles = polesBySki.get(item.inventory_id);
    if (poles && !used.has(quoteLineKey(poles))) {
      used.add(quoteLineKey(poles));
      group.rows.push({ item: poles, formula: 'Gratuiti con gli sci' });
    }
  }
  items.filter(item => item.price_mode === 'pack').forEach((main, index) => {
    const members = items.filter(item => !isPole(item) && item.price_mode === 'included' && item.pack_main_id === main.inventory_id);
    const group: QuoteGroup = { title: `Pack ${index + 1}`, packKeys: [main, ...members].map(quoteLineKey), rows: [] };
    append(group, main, 'Tariffa pack');
    members.forEach(item => append(group, item, 'Incluso nel pack'));
    groups.push(group);
  });
  const singles: QuoteGroup = { title: 'Articoli singoli', packKeys: [], rows: [] };
  items.filter(item => !used.has(quoteLineKey(item)) && !freePoles.includes(item)).forEach(item => append(singles, item, 'Singolo'));
  // Mantiene visibile ogni riga anche se la risposta non contiene uno sci associabile.
  freePoles.filter(item => !used.has(quoteLineKey(item))).forEach(item => append(singles, item, 'Gratuiti con gli sci'));
  if (singles.rows.length) groups.push(singles);
  return groups;
}
