import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { SalesSummaryDialog } from './SalesSummaryDialog';
import { SalesPage } from './SalesPage';
import { demoSaleReceipt } from '../documents/sale-receipt-demo';
const mocks=vi.hoisted(()=>({get:vi.fn(),download:vi.fn(),auth:{session:{access_token:'token'},location:{id:'site',name:'Madesimo'}}}));
vi.mock('../../lib/api',()=>({apiGet:mocks.get}));
vi.mock('../../auth/AuthProvider',()=>({useAuth:()=>mocks.auth}));
vi.mock('../documents/sales-summary-pdf',()=>({downloadSalesSummary:mocks.download}));
const props={token:'token',locationId:'site',locationName:'Madesimo',onClose:()=>{}};
beforeEach(()=>{
  mocks.get.mockReset().mockResolvedValue([demoSaleReceipt]);mocks.download.mockReset();
  HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.setAttribute('open','');});
});
afterEach(cleanup);
const change=(label:string,value:string)=>fireEvent.change(screen.getByLabelText(label),{target:{value}});
it('downloads all fresh sales for the selected site only after confirmation',async()=>{
  render(<SalesSummaryDialog {...props}/>);expect(mocks.get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith([demoSaleReceipt],{locationId:'site',locationName:'Madesimo',period:{mode:'all'},generatedAt:expect.any(Date)}));
  expect(mocks.get).toHaveBeenCalledWith('/locations/site/sales','token',expect.any(AbortSignal));
});
it('validates both dates, then exports an inclusive period',async()=>{
  render(<SalesSummaryDialog {...props}/>);fireEvent.click(screen.getByRole('radio',{name:'Periodo dal–al'}));
  fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));expect(await screen.findByRole('alert')).toBeTruthy();expect(mocks.get).not.toHaveBeenCalled();
  change('Dal','2026-12-05');change('Al','2026-12-02');fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));expect(screen.getByRole('alert').textContent).toContain('successiva');
  change('Al','2026-12-06');fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith([demoSaleReceipt],expect.objectContaining({period:{mode:'period',startsOn:'2026-12-05',endsOn:'2026-12-06'}})));
});
it('reports a connection error, allows retry and stops downloading after close',async()=>{
  mocks.get.mockRejectedValueOnce(new Error('Backend non raggiungibile.'));
  const view=render(<SalesSummaryDialog {...props}/>);fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));
  expect((await screen.findByRole('alert')).textContent).toBe('Backend non raggiungibile.');expect(mocks.download).not.toHaveBeenCalled();
  let finish!:(sales:typeof demoSaleReceipt[])=>void;mocks.get.mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const button=screen.getByRole('button',{name:'Scarica riepilogo PDF'});fireEvent.click(button);fireEvent.click(button);expect(mocks.get).toHaveBeenCalledTimes(2);
  const signal=mocks.get.mock.calls[1][2] as AbortSignal;view.unmount();expect(signal.aborted).toBe(true);finish([demoSaleReceipt]);await Promise.resolve();expect(mocks.download).not.toHaveBeenCalled();
});
it('opens from history and exports all sales even when search hides every row',async()=>{
  render(<SalesPage/>);await screen.findByText('N. 1');
  change('Cerca vendite','cliente inesistente');expect(screen.queryByText('N. 1')).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Scarica riepilogo PDF'}));expect(screen.getByRole('dialog')).toBeTruthy();
  fireEvent.click(screen.getAllByRole('button',{name:'Scarica riepilogo PDF'})[1]);
  await waitFor(()=>expect(mocks.download).toHaveBeenCalledWith([demoSaleReceipt],expect.objectContaining({period:{mode:'all'}})));
  expect(mocks.get).toHaveBeenCalledTimes(2);
});
