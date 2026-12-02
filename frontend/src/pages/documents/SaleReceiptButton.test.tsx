import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { SaleReceiptButton } from './SaleReceiptButton';
import { demoSaleReceipt } from './sale-receipt-demo';
const mocks=vi.hoisted(()=>({get:vi.fn(),download:vi.fn()}));
vi.mock('../../lib/api',()=>({apiGet:mocks.get}));
vi.mock('./sale-receipt-pdf',()=>({downloadSaleReceipt:mocks.download}));
const props={saleId:'sale',locationId:'site',locationName:'Madesimo',token:'token'};
beforeEach(()=>{mocks.get.mockReset().mockResolvedValue(demoSaleReceipt);mocks.download.mockReset();});
afterEach(cleanup);
it('reads the selected sale on click using its site, and rechecks cancellation on every download',async()=>{
  render(<SaleReceiptButton {...props}/>);expect(mocks.get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Scarica ricevuta vendita'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith(demoSaleReceipt,'Madesimo'));
  expect(mocks.get).toHaveBeenCalledWith('/locations/site/sales/sale','token',expect.any(AbortSignal));
  const cancelled={...demoSaleReceipt,deleted_at:'2026-12-02T10:00:00Z'};mocks.get.mockResolvedValue(cancelled);
  fireEvent.click(screen.getByRole('button',{name:'Scarica ricevuta vendita'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenLastCalledWith(cancelled,'Madesimo'));
});
it('shows a permission error without generating a PDF and allows retry',async()=>{
  mocks.get.mockRejectedValueOnce(new Error('Vendita non trovata in questa sede.'));
  render(<SaleReceiptButton {...props}/>);fireEvent.click(screen.getByRole('button',{name:'Scarica ricevuta vendita'}));
  expect(await screen.findByRole('alert')).toHaveProperty('textContent','Vendita non trovata in questa sede.');
  expect(mocks.download).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Scarica ricevuta vendita'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledTimes(1));
});
it('prevents duplicate clicks and stops downloading when the component unmounts',async()=>{
  let finish!:(value:typeof demoSaleReceipt)=>void;
  mocks.get.mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const view=render(<SaleReceiptButton {...props} compact/>);const button=screen.getByRole('button',{name:'Scarica ricevuta vendita sale'});
  fireEvent.click(button);fireEvent.click(button);expect(mocks.get).toHaveBeenCalledTimes(1);
  const signal=mocks.get.mock.calls[0][2] as AbortSignal;view.unmount();expect(signal.aborted).toBe(true);
  finish(demoSaleReceipt);await Promise.resolve();expect(mocks.download).not.toHaveBeenCalled();
});
