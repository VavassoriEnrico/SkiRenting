import { RatePriceInput } from './RatePriceInput';
import { ArrowLeft, Coins, Save } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';

import { useAuth } from '../../auth/AuthProvider';
import { apiGet, apiPatch } from '../../lib/api';
import { draftFromRate, pricesFromDraft, rateColumns, packRateColumns, hasPackRates } from './rental-rates';
import type { RateDraft, RateKey, RentalRate, RentalRateList } from './rental-rates';

export function RentalRatesPage() {
  const { session } = useAuth();
  return session ? <RentalRatesList key={session.access_token} token={session.access_token} /> : <p role="status">Accedi per gestire le tariffe.</p>;
}

function RentalRatesList({ token }: { token: string }) {
  const [data, setData] = useState<RentalRateList | null>(null);
  const [drafts, setDrafts] = useState<Record<string, RateDraft>>({});
  const [category, setCategory] = useState('');
  const [loadError, setLoadError] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [savingId, setSavingId] = useState<string | null>(null);
  const saving = useRef(false);
  const saveRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(''); setData(null);
    apiGet<RentalRateList>('/rental-rates', token, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setData(result);
          setDrafts(Object.fromEntries(result.rates.map((rate) => [rate.id, draftFromRate(rate)])));
        }
      })
      .catch((cause) => { if (!controller.signal.aborted) setLoadError(cause instanceof Error ? cause.message : 'Impossibile caricare le tariffe.'); });
    return () => controller.abort();
  }, [token, attempt]);
  useEffect(() => () => saveRequest.current?.abort(), []);

  const order = ['ski', 'snowboard', 'ski_boots', 'snowboard_boots', 'poles', 'helmet', 'goggles', 'avalanche', 'snowshoes', 'sled'];
  const categories = [...(data?.categories || [])].sort((a, b) => (
    (order.includes(a.code) ? order.indexOf(a.code) : order.length) - (order.includes(b.code) ? order.indexOf(b.code) : order.length)
    || a.name.localeCompare(b.name, 'it')
  ));
  const currentCategory = categories.find((entry) => entry.id === category) || categories[0];
  const showPack = hasPackRates(currentCategory?.code || '');
  const rows = (data?.rates || []).filter((rate) => rate.group.category.id === currentCategory?.id).sort((a, b) => a.group.name.localeCompare(b.group.name, 'it'));

  function changePrice(id: string, key: RateKey, value: string) {
    setDrafts((current) => ({ ...current, [id]: { ...current[id], [key]: value } }));
    setError(''); setSuccess('');
  }

  async function save(rate: RentalRate) {
    if (saving.current) return;
    const prices = pricesFromDraft(drafts[rate.id],hasPackRates(rate.group.category.code));
    if (Object.values(prices).some((value) => value !== null && (!Number.isFinite(value) || value < 0 || value > 9999999999.99))) {
      setError('Inserisci prezzi validi, maggiori o uguali a zero.'); return;
    }
    saving.current = true; setSavingId(rate.id); setError(''); setSuccess('');
    const controller = new AbortController(); saveRequest.current = controller;
    try {
      const updated = await apiPatch<RentalRate>(`/rental-rates/${rate.id}`, token, prices, controller.signal);
      if (!controller.signal.aborted) {
        setData((current) => current && { ...current, rates: current.rates.map((entry) => entry.id === updated.id ? updated : entry) });
        setDrafts((current) => ({ ...current, [updated.id]: draftFromRate(updated) }));
        setSuccess(`Tariffe di ${updated.group.name} salvate.`);
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Impossibile salvare le tariffe.');
    } finally {
      if (!controller.signal.aborted) { saving.current = false; setSavingId(null); }
    }
  }

  return <div className="dashboard-page management-page daily-rates-page">
    <div className="dashboard-heading"><div><div className="page-heading"><span className="heading-icon"><Coins size={21} aria-hidden="true" /></span><h1>Tariffe</h1></div><p className="page-description">Listino noleggio condiviso tra le sedi, diviso per tipo di materiale.</p></div><Link className="sales-button" to="/management"><ArrowLeft size={16} aria-hidden="true" />Gestione</Link></div>
    <p className="rental-inventory-notice">Tutti gli importi sono in €/giorno per la durata indicata. La tariffa 7+ si applica a ogni giorno dei noleggi di almeno sette giorni. Un campo vuoto indica una tariffa da configurare.</p>
    {success && <p className="rental-equipment-message" role="status">{success}</p>}
    {error && <p className="auth-error" role="alert">{error}</p>}
    {loadError ? <div className="auth-error" role="alert">{loadError}<div><button className="sales-button" type="button" onClick={() => setAttempt((value) => value + 1)}>Riprova</button></div></div> : !data ? <p role="status">Caricamento listino…</p> : <>
      <section className="inventory-categories" aria-labelledby="rates-categories-title"><h2 id="rates-categories-title">Tipo di materiale</h2><div className="category-filters" role="group" aria-label="Tipo di materiale">
        {categories.map((entry) => <button className={`category-filter${entry.id === currentCategory?.id ? ' is-selected' : ''}`} type="button" key={entry.id} disabled={!!savingId} aria-pressed={entry.id === currentCategory?.id} onClick={() => { setCategory(entry.id); setSuccess(''); }}>{entry.name}<span>{data.rates.filter((rate) => rate.group.category.id === entry.id).length}</span></button>)}
      </div></section>
      <section className="rates-category-list" aria-labelledby="rates-list-title"><div className="rentals-panel-heading"><h2 id="rates-list-title">{currentCategory?.name||'Tariffe'}</h2><span className="rentals-count">{rows.length} gruppi</span></div>
        <div className="rate-groups-grid">
          {rows.map(rate=>{
            const draft=drafts[rate.id];
            const prices=pricesFromDraft(draft,showPack);
            const columns=showPack?[...rateColumns,...packRateColumns]:rateColumns;
            const dirty=columns.some(({key})=>prices[key] !== (rate[key]??null));
            const configured=columns.filter(({key})=>rate[key]!=null).length;
            return <form key={rate.id} id={`rate-form-${rate.id}`} className="rate-group-card" aria-label={`Tariffe ${rate.group.name}`} onSubmit={event=>{event.preventDefault();void save(rate);}}>
              <div className="rate-group-heading"><div><h3>{rate.group.name}</h3><p>{configured}/{columns.length} tariffe configurate{dirty&&<span className="rate-unsaved"> · Modifiche da salvare</span>}</p></div><button className="sales-button sales-button-primary" type="submit" disabled={!!savingId||!dirty} aria-label={`Salva tariffe ${rate.group.name}`}><Save size={15} aria-hidden="true"/>{savingId===rate.id?'Salvataggio…':'Salva'}</button></div>
              <table className="rentals-table rate-group-table"><caption className="sr-only">Prezzi al giorno di {rate.group.name}, per durata e formula</caption><thead><tr><th scope="col">Durata</th><th scope="col">Singolo<span className="rental-secondary">€/giorno</span></th>{showPack&&<th scope="col">Pack<span className="rental-secondary">€/giorno</span></th>}</tr></thead><tbody>
                {rateColumns.map((column,index)=>{
                  const packColumn=packRateColumns[index];
                  return <tr key={column.key}><th scope="row">{column.label}</th><td><RatePriceInput id={`${rate.id}-${column.key}`} label={`${rate.group.name} · ${column.label} (€/giorno)`} value={draft[column.key]} disabled={!!savingId} onChange={value=>changePrice(rate.id,column.key,value)}/></td>
                  {showPack&&packColumn&&<td><RatePriceInput id={`${rate.id}-${packColumn.key}`} label={`${rate.group.name} · Pack · ${packColumn.label} (€/giorno)`} value={draft[packColumn.key]} disabled={!!savingId} onChange={value=>changePrice(rate.id,packColumn.key,value)}/></td>}</tr>;
                })}
              </tbody></table>
            </form>;
          })}
        </div>
        {rows.length===0&&<p className="rentals-empty">Nessun gruppo tariffario per questo tipo di materiale.</p>}
        <p className="rental-form-hint management-help">Per sci e snowboard il pack comprende gli scarponi compatibili. I bastoncini con gli sci sono gratuiti; da soli seguono la tariffa del gruppo Bastoncini generici. Salva ogni gruppo dopo le modifiche.</p>
      </section>
    </>}
  </div>;
}
