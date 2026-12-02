import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { RentalDocumentTemplatePage } from './RentalDocumentTemplatePage';
import { ManagementPage } from '../management/ManagementPage';
const mocks=vi.hoisted(()=>({build:vi.fn(),saleBuild:vi.fn(),createUrl:vi.fn(),revokeUrl:vi.fn()}));
vi.mock('./rental-document-pdf',()=>({createRentalDocument:mocks.build}));
vi.mock('./sale-receipt-pdf',()=>({createSaleReceipt:mocks.saleBuild}));
const NativeURL=URL;
beforeEach(()=>{
  mocks.saleBuild.mockReset().mockReturnValue({output:()=>new Blob(['PDF'],{type:'application/pdf'})});
  mocks.build.mockReset().mockReturnValue({output:()=>new Blob(['PDF'],{type:'application/pdf'})});
  mocks.createUrl.mockReset().mockReturnValue('blob:demo-pdf');mocks.revokeUrl.mockReset();
  vi.stubGlobal('URL',class extends NativeURL {static createObjectURL=mocks.createUrl;static revokeObjectURL=mocks.revokeUrl;});
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('exposes the draft in Gestione',()=>{
  render(<MemoryRouter><ManagementPage/></MemoryRouter>);
  expect(screen.getByRole('link',{name:/Modello scheda noleggio/}).getAttribute('href')).toBe('/management/modello-noleggio');
});
it('previews and downloads the same PDF, updates local texts and releases temporary files',async()=>{
  const view=render(<RentalDocumentTemplatePage/>);
  const frame=await screen.findByTitle('Anteprima scheda noleggio con dati di prova');
  expect(frame.getAttribute('src')).toBe('blob:demo-pdf');
  expect(screen.getByRole('link',{name:'Scarica PDF di prova'}).getAttribute('href')).toBe('blob:demo-pdf');
  fireEvent.change(screen.getByLabelText('Nome del noleggio'),{target:{value:'Negozio di prova'}});
  await waitFor(()=>expect(mocks.build).toHaveBeenLastCalledWith(expect.objectContaining({number:'DEMO-001'}),expect.objectContaining({businessName:'Negozio di prova'})));
  expect(mocks.revokeUrl).toHaveBeenCalledWith('blob:demo-pdf');
  fireEvent.click(screen.getByRole('button',{name:'Ripristina bozza'}));
  expect((screen.getByLabelText('Nome del noleggio') as HTMLInputElement).value).toBe('Powder Ski Rent');
  view.unmount();expect(mocks.revokeUrl).toHaveBeenCalled();
});


it('previews the sale receipt with the same header and no rental terms',async()=>{
  render(<RentalDocumentTemplatePage mode="sale"/>);
  expect(await screen.findByTitle('Anteprima ricevuta vendita con dati di prova')).toBeTruthy();
  expect(screen.queryByLabelText('Condizioni del noleggio')).toBeNull();
  expect(screen.getByRole('link',{name:'Scarica PDF di prova'}).getAttribute('download')).toBe('ricevuta-vendita-demo.pdf');
  expect(mocks.saleBuild).toHaveBeenCalledWith(expect.objectContaining({sale_number:1,total:'529.60'}),'Madesimo',expect.objectContaining({businessName:'Powder Ski Rent'}),true);
  expect(mocks.build).not.toHaveBeenCalled();
});
