import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { OperationsPage } from '../operations/OperationsPage';
import { SalesPage } from './SalesPage';

const mocks=vi.hoisted(()=>({get:vi.fn(),post:vi.fn(),patch:vi.fn(),remove:vi.fn(),download:vi.fn(),auth:{session:{access_token:'token'},location:{id:'site-a',name:'Madesimo'}}}));
vi.mock('../documents/sale-receipt-pdf',()=>({downloadSaleReceipt:mocks.download}));
vi.mock('../../auth/AuthProvider',()=>({useAuth:()=>mocks.auth}));
vi.mock('../../lib/api',()=>({apiGet:mocks.get,apiPost:mocks.post,apiPatch:mocks.patch,apiDelete:mocks.remove}));
const customer={id:'customer',first_name:'Mario',last_name:'Rossi',email:'mario@example.test',phone:'+39 333 123',notes:null};
const category={id:'ski',name:'Sci',code:'ski'};
const stock={id:'stock',quantity:3,price:199.9,notes:null,location:mocks.auth.location,variant:{id:'variant',brand:'Atomic',model:'Redster',year:2026,category,ski_details:{length_cm:170},snowboard_details:null,boot_details:null,helmet_details:null,pole_details:null,goggle_details:null,accessory_details:null}};
const saved={id:'sale',sale_number:1,customer_id:customer.id,location_id:'site-a',customer_snapshot:customer,total:'399.80',payment_method:'Carta',notes:'Nota vendita',created_at:'2026-11-26T10:30:00Z',items:[{id:'line',inventory_id:'stock',variant_id:'variant',quantity:2,unit_price:'199.90',total:'399.80',material_snapshot:{category_id:'ski',category:'Sci',brand:'Atomic',model:'Redster',year:2026,details:{length_cm:170}}}]};
const change=(label:string,value:string)=>fireEvent.change(screen.getByLabelText(label),{target:{value}});
beforeEach(()=>{
 mocks.get.mockReset().mockImplementation((path:string)=>Promise.resolve(path==='/customers'?[customer]:path.endsWith('/sales')?[saved]:path.includes('/sales/')?saved:{categories:[category],items:[stock]}));
 mocks.download.mockReset();
 mocks.post.mockReset().mockResolvedValue(saved);mocks.patch.mockReset().mockResolvedValue({...customer,email:'nuova@example.test'});mocks.remove.mockReset().mockResolvedValue(undefined);
 HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.setAttribute('open','');});
});
afterEach(cleanup);
async function openSale(){render(<MemoryRouter><OperationsPage mode="sale"/></MemoryRouter>);await screen.findByText('Atomic');await waitFor(()=>expect(screen.queryByText('Caricamento clienti…')).toBeNull());}
async function prepare(){await openSale();change('Cognome *','ross');fireEvent.click(screen.getByRole('button',{name:/Rossi Mario/}));fireEvent.click(screen.getByRole('button',{name:'Aggiungi Atomic Redster'}));change('Metodo di pagamento','Carta');}
it('shows customer selection and a permanently visible searchable stock table without rental fields',async()=>{
 await openSale();expect(screen.getByRole('heading',{name:/Articoli in vendita/})).toBeTruthy();expect(screen.queryByLabelText('Data di inizio *')).toBeNull();
 change('Cerca articoli','altro');expect(screen.queryByRole('button',{name:'Aggiungi Atomic Redster'})).toBeNull();change('Cerca articoli','170 atomic');expect(screen.getByRole('button',{name:'Aggiungi Atomic Redster'})).toBeTruthy();
 expect(mocks.get).toHaveBeenCalledWith('/locations/site-a/sale-inventory','token',expect.any(AbortSignal));
});
it('saves quantities, current prices, total, payment and notes once',async()=>{
 await prepare();change('Quantità Redster','2');fireEvent.click(screen.getByText('Note vendita',{selector:'summary'}));change('Note vendita','Nota vendita');
 fireEvent.click(screen.getByRole('button',{name:'Conferma vendita'}));fireEvent.click(screen.getByRole('button',{name:/Conferma/}));
 await screen.findByRole('heading',{name:'Vendita n. 1 confermata'});
 expect(mocks.post).toHaveBeenCalledTimes(1);expect(mocks.post).toHaveBeenCalledWith('/locations/site-a/sales','token',expect.objectContaining({sale_id:expect.any(String),customer_id:'customer',items:[{inventory_id:'stock',quantity:2,expected_unit_price:'199.90'}],expected_total:'399.80',payment_method:'Carta',notes:'Nota vendita'}),expect.any(AbortSignal));
});
it('blocks invalid quantities and permits correcting zero without losing the row',async()=>{
 await prepare();change('Quantità Redster','0');expect((screen.getByRole('button',{name:'Conferma vendita'}) as HTMLButtonElement).disabled).toBe(true);expect(screen.getByLabelText('Quantità Redster')).toBeTruthy();change('Quantità Redster','4');expect((screen.getByRole('button',{name:'Conferma vendita'}) as HTMLButtonElement).disabled).toBe(true);change('Quantità Redster','2');expect((screen.getByRole('button',{name:'Conferma vendita'}) as HTMLButtonElement).disabled).toBe(false);
});
it('requires the old customer phone and updates contacts before confirming',async()=>{
 mocks.get.mockImplementation((path:string)=>Promise.resolve(path==='/customers'?[{...customer,phone:null}]:{categories:[category],items:[stock]}));
 await prepare();expect((screen.getByRole('button',{name:'Conferma vendita'}) as HTMLButtonElement).disabled).toBe(true);change('Cellulare','333444');change('Email','nuova@example.test');fireEvent.click(screen.getByRole('button',{name:'Conferma vendita'}));await screen.findByRole('heading',{name:'Vendita n. 1 confermata'});expect(mocks.patch).toHaveBeenCalledWith('/customers/customer','token',{phone:'333444',email:'nuova@example.test'},expect.any(AbortSignal));
});
it('retries the identical request after uncertain connection failure and locks the customer',async()=>{
 mocks.post.mockRejectedValueOnce(new Error('Connessione interrotta')).mockResolvedValueOnce(saved);
 await prepare();fireEvent.click(screen.getByRole('button',{name:'Conferma vendita'}));await screen.findByText(/Esito da verificare/);expect((screen.getByRole('button',{name:'Cambia cliente'}) as HTMLButtonElement).closest('fieldset')?.disabled).toBe(true);fireEvent.click(screen.getByRole('button',{name:'Riprova la stessa conferma'}));await screen.findByRole('heading',{name:'Vendita n. 1 confermata'});expect(mocks.post.mock.calls[0][2]).toEqual(mocks.post.mock.calls[1][2]);
});
it('allows refreshing and correcting the cart after an explicit availability conflict',async()=>{
 mocks.post.mockRejectedValueOnce(new Error('Disponibilità o prezzi modificati. Aggiorna gli articoli.'));
 await prepare();fireEvent.click(screen.getByRole('button',{name:'Conferma vendita'}));await screen.findByRole('alert');expect(screen.queryByText(/Esito da verificare/)).toBeNull();expect((screen.getByLabelText('Quantità Redster') as HTMLInputElement).disabled).toBe(false);
});
it('never invents a missing price and removes selected items',async()=>{
 mocks.get.mockImplementation((path:string)=>Promise.resolve(path==='/customers'?[customer]:{categories:[category],items:[{...stock,price:null}]}));await openSale();expect((screen.getByRole('button',{name:'Aggiungi Atomic Redster'}) as HTMLButtonElement).disabled).toBe(true);
});
it('loads real history, filters customer and type, and opens all purchased lines',async()=>{
 render(<SalesPage/>);await screen.findByText('N. 1');expect(mocks.get).toHaveBeenCalledWith('/locations/site-a/sales','token',expect.any(AbortSignal));change('Cerca vendite','bianchi');expect(screen.queryByText('N. 1')).toBeNull();change('Cerca vendite','333123');fireEvent.click(screen.getByRole('button',{name:'Apri vendita 1'}));const dialog=screen.getByRole('dialog');expect(await within(dialog).findByText('Atomic')).toBeTruthy();expect(within(dialog).getByText('Redster')).toBeTruthy();expect(within(dialog).getByText('Lunghezza: 170')).toBeTruthy();expect(within(dialog).getByText('Nota vendita',{exact:false})).toBeTruthy();
});
it('requires confirmation before deleting a sale and updates history after restoration',async()=>{
 render(<SalesPage/>);await screen.findByText('N. 1');fireEvent.click(screen.getByRole('button',{name:'Elimina vendita 1'}));expect(mocks.remove).not.toHaveBeenCalled();expect(screen.getByText(/le quantità saranno ripristinate/)).toBeTruthy();fireEvent.click(screen.getByRole('button',{name:'Elimina vendita e ripristina articoli'}));await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull());expect(mocks.remove).toHaveBeenCalledWith('/locations/site-a/sales/sale','token',expect.any(AbortSignal));expect(screen.queryByText('N. 1')).toBeNull();
});


it('shows a complete sale confirmation with receipt and history actions and can start again',async()=>{
 await prepare();fireEvent.click(screen.getByRole('button',{name:'Conferma vendita'}));
 const confirmation=await screen.findByRole('region',{name:'Vendita n. 1 confermata'});
 expect(within(confirmation).getByText('Metodo di pagamento')).toBeTruthy();
 expect(within(confirmation).getByText('Totale vendita')).toBeTruthy();
 expect(within(confirmation).getByRole('button',{name:'Scarica ricevuta vendita'})).toBeTruthy();
 expect(within(confirmation).getByRole('link',{name:'Apri storico vendite'}).getAttribute('href')).toBe('/vendite');
 fireEvent.click(within(confirmation).getByRole('button',{name:'Nuova vendita'}));
 await screen.findByRole('heading',{name:'Nuova vendita'});
 expect((screen.getByLabelText('Cognome *') as HTMLInputElement).value).toBe('');
});

it('opens a structured popup from a history row and loads fresh detail just like rentals',async()=>{
 render(<SalesPage/>);await screen.findByText('N. 1');
 fireEvent.click(screen.getByText('Mario Rossi').closest('tr')!);
 const dialog=await screen.findByRole('dialog');await within(dialog).findByRole('heading',{name:'Vendita n. 1'});
 for(const name of ['Cliente','Note vendita','Articoli venduti (2)','Pagamento registrato'])expect(within(dialog).getByRole('region',{name})).toBeTruthy();
 expect(mocks.get).toHaveBeenCalledWith('/locations/site-a/sales/sale','token',expect.any(AbortSignal));
 fireEvent.click(within(dialog).getByRole('button',{name:'Scarica ricevuta vendita'}));
 await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith(saved,'Madesimo'));
 fireEvent.click(within(dialog).getByRole('button',{name:'Chiudi'}));
 expect(screen.queryByRole('dialog')).toBeNull();
});

it('downloads a receipt directly from a history row without also opening the detail dialog',async()=>{
 render(<SalesPage/>);await screen.findByText('N. 1');
 fireEvent.click(screen.getByRole('button',{name:'Scarica ricevuta vendita sale'}));
 await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith(saved,'Madesimo'));
 expect(screen.queryByRole('dialog')).toBeNull();
});

it('paginates history in groups of ten and searches across all pages',async()=>{
 const sales=Array.from({length:21},(_,index)=>({...saved,id:`sale-${index+1}`,sale_number:index+1,customer_snapshot:{...customer,first_name:`Cliente${index+1}`}}));
 mocks.get.mockResolvedValue(sales);
 render(<SalesPage/>);await screen.findByText('N. 1');
 expect(screen.getAllByRole('rowheader')).toHaveLength(10);
 expect(screen.queryByText('N. 11')).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:'Successivi'}));
 expect(screen.getByText('N. 11')).toBeTruthy();expect(screen.queryByText('N. 1')).toBeNull();
 change('Cerca vendite','Cliente21');
 expect(screen.getByText('N. 21')).toBeTruthy();expect(screen.getAllByRole('rowheader')).toHaveLength(1);
});

it('filters the complete history using the material category buttons',async()=>{
 const snow={...saved,id:'snow-sale',sale_number:2,items:saved.items.map(item=>({...item,material_snapshot:{...item.material_snapshot,category_id:'snowboard',category:'Snowboard'}}))};
 mocks.get.mockResolvedValue([saved,snow]);
 render(<SalesPage/>);await screen.findByText('N. 1');
 const filters=screen.getByRole('group',{name:'Tipo di materiale venduto'});
 fireEvent.click(within(filters).getByRole('button',{name:'Snowboard'}));
 expect(screen.getByText('N. 2')).toBeTruthy();expect(screen.queryByText('N. 1')).toBeNull();
 fireEvent.click(within(filters).getByRole('button',{name:'Tutti'}));expect(screen.getByText('N. 1')).toBeTruthy();
});

it('annuls a sale from its detail after confirmation and keeps the detail open if cancelled',async()=>{
 render(<SalesPage/>);await screen.findByText('N. 1');
 fireEvent.click(screen.getByRole('button',{name:'Apri vendita 1'}));
 const detail=screen.getByRole('dialog',{name:'Dettaglio vendita'});
 await within(detail).findByRole('heading',{name:'Vendita n. 1'});
 fireEvent.click(within(detail).getByRole('button',{name:'Annulla vendita'}));
 const confirmation=screen.getByRole('dialog',{name:'Elimina vendita n. 1'});
 expect(mocks.remove).not.toHaveBeenCalled();
 fireEvent.click(within(confirmation).getByRole('button',{name:'Annulla'}));
 expect(screen.getByRole('dialog',{name:'Vendita n. 1'})).toBe(detail);
 fireEvent.click(within(detail).getByRole('button',{name:'Annulla vendita'}));
 fireEvent.click(within(screen.getByRole('dialog',{name:'Elimina vendita n. 1'})).getByRole('button',{name:'Elimina vendita e ripristina articoli'}));
 await screen.findByText('Vendita annullata. Quantità ripristinate in magazzino.');
 expect(mocks.remove).toHaveBeenCalledWith('/locations/site-a/sales/sale','token',expect.any(AbortSignal));
 expect(screen.queryByRole('dialog')).toBeNull();expect(screen.queryByText('N. 1')).toBeNull();
});

it('shows ten stock rows per page, searches all stock and preserves the cart across filters and pages',async()=>{
 const snowboard={id:'snowboard',name:'Snowboard',code:'snowboard'};
 const items=Array.from({length:21},(_,index)=>({...stock,id:`stock-${index+1}`,variant:{...stock.variant,id:`variant-${index+1}`,model:`Modello${index+1}`,category:index===20?snowboard:category}}));
 mocks.get.mockImplementation((path:string)=>Promise.resolve(path==='/customers'?[customer]:{categories:[category,snowboard],items}));
 render(<MemoryRouter><OperationsPage mode="sale"/></MemoryRouter>);
 await screen.findByRole('button',{name:'Aggiungi Atomic Modello1'});
 const material=screen.getByRole('region',{name:'Articoli in vendita · Madesimo'});
 expect(within(material).getAllByRole('row')).toHaveLength(11);
 fireEvent.click(screen.getByRole('button',{name:'Aggiungi Atomic Modello1'}));
 fireEvent.click(within(material).getByRole('button',{name:'Successivi'}));
 expect(screen.queryByRole('button',{name:'Aggiungi Atomic Modello1'})).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:'Aggiungi Atomic Modello11'}));
 expect(screen.getByLabelText('Quantità Modello1')).toBeTruthy();
 expect(screen.getByLabelText('Quantità Modello11')).toBeTruthy();
 change('Cerca articoli','Modello21');
 expect(within(material).getAllByRole('row')).toHaveLength(2);
 expect(screen.getByRole('button',{name:'Aggiungi Atomic Modello21'})).toBeTruthy();
 change('Cerca articoli','');
 fireEvent.click(within(material).getByRole('button',{name:'Snowboard'}));
 expect(within(material).getAllByRole('row')).toHaveLength(2);
 expect(screen.getByLabelText('Quantità Modello1')).toBeTruthy();
 expect(screen.getByLabelText('Quantità Modello11')).toBeTruthy();
 const closing=screen.getByRole('region',{name:'Pagamento e conferma'});
 expect(within(closing).getByText('Totale vendita')).toBeTruthy();
 expect(within(closing).getByLabelText('Metodo di pagamento')).toBeTruthy();
 expect(within(closing).getByRole('button',{name:'Conferma vendita'})).toBeTruthy();
});
