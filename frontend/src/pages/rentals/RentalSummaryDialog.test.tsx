import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { RentalSummaryDialog } from './RentalSummaryDialog';
import { RentalsPage } from './RentalsPage';
const mocks=vi.hoisted(()=>({get:vi.fn(),download:vi.fn(),auth:{session:{access_token:'token'},location:{id:'site',name:'Madesimo'}}}));
vi.mock('../../lib/api',()=>({apiGet:mocks.get}));
vi.mock('../../auth/AuthProvider',()=>({useAuth:()=>mocks.auth}));
vi.mock('../documents/rental-summary-pdf',()=>({downloadRentalSummary:mocks.download}));
const props={token:'token',locationId:'site',locationName:'Madesimo',scope:{view:'history' as const,kind:'all' as const},onClose:()=>{}};
beforeEach(()=>{mocks.get.mockReset().mockResolvedValue([]);mocks.download.mockReset();HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.setAttribute('open','');});});
afterEach(cleanup);
it('uses a single bulk request for the selected rental scope',async()=>{
  render(<RentalSummaryDialog {...props}/>);expect(mocks.get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith([],expect.objectContaining({scope:props.scope,period:{mode:'all'}})));
  expect(mocks.get).toHaveBeenCalledWith('/locations/site/rental-report?view=history&rental_kind=all','token',expect.any(AbortSignal));
});
it('validates the period before reading data and sends the selected season and dates',async()=>{
  render(<RentalSummaryDialog {...props} scope={{view:'current',kind:'seasonal',seasonId:'season',seasonName:'2026/27'}}/>);
  fireEvent.click(screen.getByRole('radio',{name:'Periodo dal–al'}));fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));
  expect(await screen.findByRole('alert')).toBeTruthy();expect(mocks.get).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Dal'),{target:{value:'2026-12-01'}});fireEvent.change(screen.getByLabelText('Al'),{target:{value:'2026-12-02'}});
  fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalled());
  expect(mocks.get).toHaveBeenCalledWith('/locations/site/rental-report?view=current&rental_kind=seasonal&season_id=season&from_date=2026-12-01&to_date=2026-12-02','token',expect.any(AbortSignal));
});
it('shows errors, prevents duplicate requests and aborts on unmount',async()=>{
  mocks.get.mockRejectedValueOnce(new Error('Sede non autorizzata.'));
  const view=render(<RentalSummaryDialog {...props}/>);fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));
  expect((await screen.findByRole('alert')).textContent).toBe('Sede non autorizzata.');expect(mocks.download).not.toHaveBeenCalled();
  let finish!:(value:[])=>void;mocks.get.mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const button=screen.getByRole('button',{name:'Scarica riepilogo PDF'});fireEvent.click(button);fireEvent.click(button);expect(mocks.get).toHaveBeenCalledTimes(2);
  const signal=mocks.get.mock.calls[1][2] as AbortSignal;view.unmount();expect(signal.aborted).toBe(true);finish([]);await Promise.resolve();expect(mocks.download).not.toHaveBeenCalled();
});
it('opens from current rentals and preserves the page scope',async()=>{
  render(<RentalsPage view="current" rentalKind="all"/>);await screen.findByText('0 noleggi');
  fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));expect(screen.getByRole('dialog')).toBeTruthy();
  fireEvent.click(screen.getAllByRole('button',{name:'Scarica riepilogo PDF'})[1]);
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith([],expect.objectContaining({scope:expect.objectContaining({view:'current',kind:'all'})})));
});
