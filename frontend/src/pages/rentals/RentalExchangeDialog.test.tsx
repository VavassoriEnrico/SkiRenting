import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { RentalExchangeDialog, canExchangeItem } from './RentalExchangeDialog';
import { RentalHistoryDialog } from './RentalHistoryDialog';
import type { HistoryDetails } from './rental-history';
import type { RentalItem } from '../inventory/rental-inventory';
const mocks=vi.hoisted(()=>({get:vi.fn(),post:vi.fn()}));
vi.mock('../../lib/api',()=>({apiGet:mocks.get,apiPost:mocks.post}));
vi.mock('../../auth/AuthProvider',()=>({useAuth:()=>({operator:null})}));
vi.mock('../documents/RentalDocumentButton',()=>({RentalDocumentButton:()=>null}));
const unit=(id:string,category='ski'):RentalItem=>({id,code:id.toUpperCase(),serial_number:null,status:'active',is_rentable:true,is_bookable:true,notes:null,
  group:{id:'group',name:'Easy'},variant:{id,brand:'Marca',model:`Modello ${id}`,year:null,category:{id:category,code:category,name:category},
    ski_details:{length_cm:160},snowboard_details:null,boot_details:null,helmet_details:null,pole_details:null,goggle_details:null,accessory_details:null}});
const booking:HistoryDetails={id:'booking',booking_number:1,location_id:'site',customer_id:'customer',customer:{id:'customer',first_name:'Mario',last_name:'Rossi',email:null,phone:'3331234',notes:null},hotel:null,
  starts_on:'2020-01-01',ends_on:'2090-01-03',status:'active',discount_percent:'0',notes:null,created_by:null,created_at:'2020-01-01T10:00:00Z',updated_at:'2020-01-01T10:00:00Z',
  item_count:1,returned_item_count:0,subtotal:'48',discount_amount:'0',total:'48',paid_amount:'20',balance:'28',
  items:[{id:'line',rental_inventory_id:'old',code_snapshot:'OLD',brand_snapshot:'Marca',model_snapshot:'Vecchio',size_snapshot:'164 cm',daily_price:'16',amount:'48',delivered_at:null,returned_at:null,created_at:'2020-01-01T10:00:00Z',updated_at:'2020-01-01T10:00:00Z'}],payments:[]};
const updated={...booking,updated_at:'2026-12-02T12:00:00Z',items:[{...booking.items[0],rental_inventory_id:'new1',code_snapshot:'NEW1'}]};
const candidates=Array.from({length:7},(_,i)=>unit(`new${i+1}`));
beforeEach(()=>{
  HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.setAttribute('open','');});
  mocks.get.mockReset().mockImplementation((path:string)=>Promise.resolve(path.endsWith('/exchanges')?[]:path.includes('available_only')?{categories:[],items:[...candidates,unit('snow','snowboard'),{...unit('repair'),open_repair:{id:'r',repair_type:'wax',sent_at:'2026-12-01T10:00:00Z'}},unit('old')]}:path.endsWith('/rental-inventory')?{categories:[],items:[unit('old')]}:booking));
  mocks.post.mockReset().mockResolvedValue(updated);
});
afterEach(cleanup);
const open=()=>{const onSaved=vi.fn();render(<RentalExchangeDialog booking={booking} item={booking.items[0]} token="token" locationId="site" onClose={vi.fn()} onSaved={onSaved}/>);return onSaved;};
it('shows three candidates per page, filters category and repairs, searches all pages and uppercases codes',async()=>{
  open();await screen.findByRole('button',{name:'Seleziona NEW1'});
  expect(screen.getAllByRole('button',{name:/Seleziona NEW/})).toHaveLength(3);
  expect(screen.queryByText('SNOW')).toBeNull();expect(screen.queryByText('REPAIR')).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Successivi'}));expect(screen.queryByText('NEW1')).toBeNull();expect(screen.getByText('NEW4')).toBeTruthy();
  fireEvent.click(screen.getByRole('button',{name:'Successivi'}));expect(screen.getByText('NEW7')).toBeTruthy();
  expect((screen.getByRole('button',{name:'Successivi'}) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(screen.getByRole('searchbox'),{target:{value:'new2'}});
  expect((screen.getByRole('searchbox') as HTMLInputElement).value).toBe('NEW2');
  expect(screen.getByRole('button',{name:'Seleziona NEW2'})).toBeTruthy();expect(screen.queryByText('NEW7')).toBeNull();
});
it('requires selection and confirms the original and replacement in the same booking',async()=>{
  const onSaved=open();expect((screen.getByRole('button',{name:'Conferma sostituzione'}) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(await screen.findByRole('button',{name:'Seleziona NEW1'}));
  fireEvent.click(screen.getByRole('button',{name:'Conferma sostituzione'}));
  await waitFor(()=>expect(onSaved).toHaveBeenCalledWith(updated));
  expect(mocks.post).toHaveBeenCalledWith('/locations/site/rental-bookings/booking/items/line/exchange','token',{
    request_id:expect.any(String),old_inventory_id:'old',new_inventory_id:'new1'},expect.any(AbortSignal));
  expect(mocks.post).toHaveBeenCalledTimes(1);
});
it('reuses the exact request after an uncertain outcome and freezes selection',async()=>{
  mocks.post.mockRejectedValueOnce(new Error('Connessione interrotta'));
  open();fireEvent.click(await screen.findByRole('button',{name:'Seleziona NEW1'}));fireEvent.click(screen.getByRole('button',{name:'Conferma sostituzione'}));
  await screen.findByRole('button',{name:'Riprova la stessa conferma'});
  expect((screen.getByRole('searchbox') as HTMLInputElement).disabled).toBe(true);
  expect((screen.getByRole('button',{name:'Seleziona NEW2'}) as HTMLButtonElement).disabled).toBe(true);
  const first=mocks.post.mock.calls[0][2];
  fireEvent.click(screen.getByRole('button',{name:'Riprova la stessa conferma'}));await waitFor(()=>expect(mocks.post).toHaveBeenCalledTimes(2));
  expect(mocks.post.mock.calls[1][2]).toEqual(first);
});
it('refreshes candidates and clears selection on a definitive availability conflict',async()=>{
  mocks.post.mockRejectedValueOnce(Object.assign(new Error('Articolo occupato'),{status:409}));
  open();fireEvent.click(await screen.findByRole('button',{name:'Seleziona NEW1'}));fireEvent.click(screen.getByRole('button',{name:'Conferma sostituzione'}));
  await screen.findByText('Articolo occupato');await screen.findByRole('button',{name:'Seleziona NEW1'});
  expect((screen.getByRole('button',{name:'Conferma sostituzione'}) as HTMLButtonElement).disabled).toBe(true);
  expect((screen.getByRole('searchbox') as HTMLInputElement).disabled).toBe(false);
});
it('opens from the rental sheet, updates it in place and shows the exchange history',async()=>{
  const onUpdated=vi.fn();
  render(<RentalHistoryDialog id="booking" token="token" locationId="site" locationName="Madesimo" onClose={vi.fn()} onUpdated={onUpdated}/>);
  fireEvent.click(await screen.findByRole('button',{name:'Sostituisci OLD'}));
  const dialog=screen.getByRole('dialog',{name:'Sostituisci articolo'});
  fireEvent.click(await within(dialog).findByRole('button',{name:'Seleziona NEW1'}));
  mocks.get.mockImplementation((path:string)=>Promise.resolve(path.endsWith('/exchanges')?[{id:'audit',created_at:'2026-12-02T12:00:00Z',previous_item:booking.items[0],replacement_item:updated.items[0]}]:updated));
  fireEvent.click(within(dialog).getByRole('button',{name:'Conferma sostituzione'}));
  await waitFor(()=>expect(onUpdated).toHaveBeenCalledWith(updated));
  expect(screen.queryByRole('dialog',{name:'Sostituisci articolo'})).toBeNull();
  await screen.findByRole('heading',{name:'Sostituzioni materiale'});
  expect(screen.getByRole('button',{name:'Sostituisci NEW1'})).toBeTruthy();
});
it('allows current daily and seasonal rentals, excludes returned, future, legacy and generic lines',()=>{
  expect(canExchangeItem(booking,booking.items[0])).toBe(true);
  expect(canExchangeItem({...booking,rental_kind:'seasonal'},booking.items[0])).toBe(true);
  expect(canExchangeItem({...booking,is_legacy:true},booking.items[0])).toBe(false);
  expect(canExchangeItem({...booking,starts_on:'2099-01-01'},booking.items[0])).toBe(false);
  expect(canExchangeItem({...booking,status:'completed'},booking.items[0])).toBe(false);
  expect(canExchangeItem(booking,{...booking.items[0],returned_at:'2026-12-02T12:00:00Z'})).toBe(false);
  expect(canExchangeItem(booking,{...booking.items[0],code_snapshot:'1'})).toBe(false);
});
