import { Trash2 } from 'lucide-react';
import { sizeLabel } from '../inventory/rental-inventory';
import type { RentalItem } from '../inventory/rental-inventory';
import type { RentalQuote } from './RentalRecapSection';
import { quoteLineKey, rentalQuoteGroups } from './rental-quote-groups';

const euros = new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' });
const money = (value: string | null) => value === null ? 'Da configurare' : euros.format(Number(value));

export function RentalQuoteTable({ quote, equipment, seasonal = false, standaloneLineKeys, onPackChange, onRemove, disabled = false }: {
  quote: RentalQuote | null; equipment: RentalItem[]; seasonal?: boolean; standaloneLineKeys: string[];
  onPackChange?: (keys: string[]) => void; onRemove?: (id: string) => void; disabled?: boolean;
}) {
  const draftItems: RentalQuote['items'] = equipment.flatMap(unit => Array.from({length: unit.quantity || 1}, (_,index) => ({
    inventory_id:unit.id,line_key:unit.is_generic?`${unit.id}:${index+1}`:unit.id,code:unit.code,
    brand:unit.variant.brand,model:unit.variant.model,group_name:unit.group.name,daily_price:null,amount:null,
  })));
  const groups = rentalQuoteGroups(quote?.items || draftItems, equipment);
  return <>
    {onPackChange && standaloneLineKeys.length > 0 && <div className="rental-pack-toolbar">
      <button className="sales-button" type="button" title="Ripristina tutti gli abbinamenti automatici degli articoli separati" disabled={disabled} onClick={() => onPackChange([])}>Riunisci in pack</button>
    </div>}
    <div className="rentals-table-scroll" role="region" aria-label={seasonal ? 'Prezzi dello stagionale' : 'Prezzi del noleggio'} tabIndex={0}>
      <table className={`rentals-table rental-recap-table rental-grouped-quote${seasonal ? ' rental-seasonal-quote' : ''}`}>
        <caption className="sr-only">Prezzi del materiale, divisi per pack e articoli singoli</caption>
        <thead><tr><th scope="col">Codice</th><th scope="col">Materiale</th>{!seasonal && <><th scope="col">Gruppo</th><th scope="col">Misura</th></>}<th scope="col">Formula</th>{!seasonal && <><th scope="col">€/giorno</th><th scope="col">Giorni</th></>}<th scope="col">{seasonal ? 'Prezzo stagionale' : 'Totale articolo'}</th>{onRemove && <th scope="col">Rimuovi</th>}</tr></thead>
        {groups.map(group => <tbody key={group.title} aria-label={quote ? group.title : 'Articoli selezionati'}>
          <tr className="rental-pack-heading"><th scope="rowgroup" colSpan={(seasonal ? 4 : 8) + (onRemove ? 1 : 0)}><div>
            <span>{quote ? group.title : 'Articoli selezionati'}</span>
            {group.packKeys.length > 0 && onPackChange && <button className="rental-pack-toggle" type="button" disabled={disabled}
              aria-label={`Sciogli ${group.title.toLowerCase()}`}
              onClick={() => onPackChange([...new Set([...standaloneLineKeys, ...group.packKeys])])}>Sciogli pack</button>}
          </div></th></tr>
          {group.rows.map(({ item, formula }) => {
            const unit = equipment.find(entry => entry.id === item.inventory_id);
            return <tr key={quoteLineKey(item)} className={formula === 'Gratuiti con gli sci' ? 'rental-free-poles' : undefined}>
              <th scope="row" className="unit-code">{item.code}</th><td>{item.brand} {item.model}</td>
              {!seasonal && <><td>{item.group_name}</td><td>{unit ? sizeLabel(unit.variant) : '—'}</td></>}
              <td>{quote ? formula : 'Da calcolare'}</td>
              {!seasonal && <><td>{!quote ? '—' : item.daily_price === null ? 'Tariffa mancante' : money(item.daily_price)}</td><td>{quote?.days ?? '—'}</td></>}
              <td>{quote ? money(item.amount) : '—'}</td>
              {onRemove && <td><button className="icon-button" type="button" title="Rimuovi articolo" aria-label={`Rimuovi ${item.code}`} disabled={disabled} onClick={() => onRemove(item.inventory_id)}><Trash2 size={17} aria-hidden="true"/></button></td>}
            </tr>;
          })}
        </tbody>)}
      </table>
    </div>
  </>;
}
