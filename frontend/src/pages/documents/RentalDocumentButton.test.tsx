import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { RentalDocumentButton } from './RentalDocumentButton';
import { RentalBookingSuccess } from '../operations/RentalBookingSuccess';
import { RentalHistoryDialog } from '../rentals/RentalHistoryDialog';
const mocks=vi.hoisted(()=>({get:vi.fn(),download:vi.fn(),auth:{session:{access_token:'token'},location:{id:'site',name:'Madesimo'},operator:{profile:{id:'operator',name:'Banco'}}}}));
vi.mock('../../lib/api',()=>({apiGet:mocks.get}));
vi.mock('../../auth/AuthProvider',()=>({useAuth:()=>mocks.auth}));
vi.mock('./rental-document-download',()=>({downloadRentalDocument:mocks.download}));
const details={id:'booking',booking_number:45,customer:{id:'customer',first_name:'Mario',last_name:'Rossi',email:null,phone:null,notes:null},items:[],payments:[],
  customer_id:'customer',created_by:'operator',created_at:'2026-12-02T09:00:00Z',updated_at:'2026-12-02T09:00:00Z',subtotal:'60',discount_amount:'0',item_count:0,returned_item_count:0,
  starts_on:'2026-12-12',ends_on:'2026-12-14',discount_percent:'0',status:'confirmed',total:'60.00',paid_amount:'20.00',balance:'40.00'};
const props={bookingId:'booking',locationId:'site',locationName:'Madesimo',token:'token'};
beforeEach(()=>{
  mocks.get.mockReset().mockResolvedValue(details);mocks.download.mockReset();
  HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.setAttribute('open','');});
});
afterEach(cleanup);
it('reads the selected booking only on click and downloads current payments again on every request',async()=>{
  render(<RentalDocumentButton {...props}/>);expect(mocks.get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Scarica scheda noleggio'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith(details,'Madesimo'));
  expect(mocks.get).toHaveBeenCalledWith('/locations/site/rental-bookings/booking','token',expect.any(AbortSignal));
  const paid={...details,paid_amount:'60.00',balance:'0.00'};mocks.get.mockResolvedValue(paid);
  fireEvent.click(screen.getByRole('button',{name:'Scarica scheda noleggio'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenLastCalledWith(paid,'Madesimo'));
});
it('shows a permission error without producing a PDF and supports retry',async()=>{
  mocks.get.mockRejectedValueOnce(new Error('Noleggio non trovato in questa sede.'));
  render(<RentalDocumentButton {...props}/>);
  fireEvent.click(screen.getByRole('button',{name:'Scarica scheda noleggio'}));
  expect(await screen.findByRole('alert')).toHaveProperty('textContent','Noleggio non trovato in questa sede.');
  expect(mocks.download).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Scarica scheda noleggio'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledTimes(1));
});
it('ignores double clicks and aborts without downloading after unmount',async()=>{
  let resolve!:(data:typeof details)=>void;
  mocks.get.mockReturnValue(new Promise(r=>{resolve=r;}));
  const view=render(<RentalDocumentButton {...props}/>);const button=screen.getByRole('button');
  fireEvent.click(button);fireEvent.click(button);expect(mocks.get).toHaveBeenCalledTimes(1);
  const signal=mocks.get.mock.calls[0][2] as AbortSignal;
  view.unmount();expect(signal.aborted).toBe(true);resolve(details);
  await Promise.resolve();expect(mocks.download).not.toHaveBeenCalled();
});
it.each(['daily','seasonal'] as const)('is available immediately after confirming a %s rental',async(rental_kind)=>{
  render(<RentalBookingSuccess booking={{...details,rental_kind}} customer={{id:'customer',first_name:'Mario',last_name:'Rossi',phone:'333',email:null,notes:null}} onNew={()=>{}}/>);
  fireEvent.click(screen.getByRole('button',{name:'Scarica scheda noleggio'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith(details,'Madesimo'));
});
it('is available in the shared dialog used by current rentals and history',async()=>{
  render(<RentalHistoryDialog id="booking" locationId="site" locationName="Madesimo" token="token" onClose={()=>{}}/>);
  const button=await screen.findByRole('button',{name:'Scarica scheda noleggio'});
  fireEvent.click(button);await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith(details,'Madesimo'));
  expect(mocks.get.mock.calls.filter(([path])=>!String(path).endsWith('/exchanges'))).toHaveLength(2);
});
