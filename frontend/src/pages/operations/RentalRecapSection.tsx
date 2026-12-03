import { useEffect, useState } from 'react';

import { apiPost } from '../../lib/api';
import type { Customer } from '../customers/customer';
import type { RentalItem } from '../inventory/rental-inventory';
import type { RentalPeriod } from './RentalPeriodFields';
import { RentalSection } from './RentalSection';
import { RentalQuoteTable } from './RentalQuoteTable';

export type RentalQuote = {
  standalone_line_keys?: string[];
  starts_on: string; ends_on: string; days: number;
  items: { inventory_id: string; code: string; brand: string; model: string; group_name: string; daily_price: string | null; amount: string | null; line_key?:string|null; price_mode?:string; pack_main_id?:string|null }[];
  promotion?: { id: string; name: string } | null;
  hotel: { id: string; name: string } | null;
  discount_percent: string; subtotal: string | null; discount_amount: string | null; total: string | null;
  missing_rate_codes: string[];
};
const currency = new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' });
const money = (value: string | null) => value === null ? 'Da completare' : currency.format(Number(value));
const formatDate = (value: string) => value.split('-').reverse().join('/');

export function RentalRecapSection({ token, locationId, customer, period, equipment, onQuoteChange, bookingNotes = '', standaloneLineKeys = [], onPackChange, onRemove, disabled = false }: {
  token: string; locationId?: string; customer: Customer | null; period: RentalPeriod; equipment: RentalItem[];
  onQuoteChange?: (quote: RentalQuote | null) => void;
  bookingNotes?: string;
  standaloneLineKeys?: string[]; onPackChange?: (keys: string[]) => void; onRemove?: (id: string) => void; disabled?: boolean;
}) {
  const [response, setResponse] = useState<{ key: string; quote: RentalQuote } | null>(null);
  const [failure, setFailure] = useState<{ key: string; message: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const ready = !!(customer && locationId && period.starts_on && period.ends_on && period.ends_on >= period.starts_on && equipment.length);
  const requestKey = JSON.stringify({ locationId, starts_on: period.starts_on, ends_on: period.ends_on, hotel_id: period.hotel || null, inventory_ids: equipment.map((item) => item.id), pole_quantity: equipment.find(item=>item.is_generic)?.quantity||1, standalone_line_keys: standaloneLineKeys, attempt });
  const quote = ready && response?.key === requestKey ? response.quote : null;
  const error = ready && failure?.key === requestKey ? failure.message : '';
  useEffect(() => { onQuoteChange?.(quote); }, [quote, onQuoteChange]);

  useEffect(() => {
    if (!ready || !locationId) return;
    const controller = new AbortController();
    const input = JSON.parse(requestKey);
    // Una breve attesa raggruppa modifiche consecutive di date e materiale.
    const timer = window.setTimeout(() => {
      apiPost<RentalQuote>(`/locations/${locationId}/rental-quote`, token, {
        starts_on: input.starts_on, ends_on: input.ends_on,
        inventory_ids: input.inventory_ids, hotel_id: input.hotel_id, ...(input.pole_quantity>1?{pole_quantity:input.pole_quantity}:{}),
        ...(input.standalone_line_keys.length ? {standalone_line_keys: input.standalone_line_keys} : {}),
      }, controller.signal)
        .then((result) => { if (!controller.signal.aborted) { setFailure(null); setResponse({ key: requestKey, quote: result }); } })
        .catch((cause) => { if (!controller.signal.aborted) { setResponse(null); setFailure({ key: requestKey, message: cause instanceof Error ? cause.message : 'Impossibile calcolare i prezzi.' }); } });
    }, 250);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [ready, requestKey, locationId, token]);

  return <RentalSection id="rental-recap" title="Riepilogo" className="rental-recap-panel">
    <div className="rental-customer-body">
      <p className="rental-form-hint">Sci e scarponi da sci, oppure snowboard e scarponi da snowboard, formano automaticamente un pack con la tariffa al giorno della durata scelta. Un paio di bastoncini per ogni paio di sci è incluso gratuitamente. Usa «Sciogli pack» se gli articoli appartengono a persone diverse.</p>
      {!ready ? <p className="rental-form-hint">Seleziona un cliente, inserisci un periodo valido e aggiungi il materiale per vedere i prezzi.</p>
        : error ? <div className="auth-error" role="alert">{error}<div><button className="sales-button" type="button" onClick={() => setAttempt((current) => current + 1)}>Riprova prezzi</button></div></div>
          : !quote ? <p role="status">Calcolo dei prezzi…</p>
            : <>
              <dl className="sale-details-grid rental-recap-details"><div><dt>Cliente</dt><dd>{customer?.first_name} {customer?.last_name}</dd></div><div><dt>Periodo</dt><dd>{formatDate(quote.starts_on)} – {formatDate(quote.ends_on)}</dd></div><div><dt>Durata</dt><dd>{quote.days} {quote.days === 1 ? 'giorno' : 'giorni'} · inizio e rientro inclusi</dd></div><div><dt>Albergo</dt><dd>{quote.hotel?.name || 'Nessun albergo'}</dd></div></dl>
              {bookingNotes.trim() && <div className="rental-booking-notes"><h3>Note prenotazione</h3><p>{bookingNotes.trim()}</p></div>}
              {quote.missing_rate_codes.length > 0 && <p className="rental-inventory-notice" role="status">Tariffa da configurare per: {quote.missing_rate_codes.join(', ')}. Completa il listino in Gestione → Tariffe, poi aggiorna i prezzi.</p>}
              </>}
              {equipment.length > 0 && <RentalQuoteTable quote={quote} equipment={equipment} standaloneLineKeys={standaloneLineKeys} onPackChange={onPackChange} onRemove={onRemove} disabled={disabled} />}
              {quote && <>
              <dl className="rental-recap-totals"><div><dt>Subtotale</dt><dd>{money(quote.subtotal)}</dd></div><div><dt>{quote.promotion ? `Promozione ${quote.promotion.name}` : quote.hotel ? 'Sconto albergo' : 'Sconto'} ({Number(quote.discount_percent).toLocaleString('it-IT')}%)</dt><dd>{quote.discount_amount === null ? 'Da completare' : `− ${money(quote.discount_amount)}`}</dd></div><div className="rental-recap-total"><dt>Totale noleggio</dt><dd>{money(quote.total)}</dd></div></dl>
              <button className="sales-button" type="button" onClick={() => setAttempt((current) => current + 1)}>Aggiorna prezzi</button>
              <p className="rental-form-hint rental-equipment-availability">Questo riepilogo non conferma la prenotazione e non riserva gli articoli.</p>
            </>}
    </div>
  </RentalSection>;
}
