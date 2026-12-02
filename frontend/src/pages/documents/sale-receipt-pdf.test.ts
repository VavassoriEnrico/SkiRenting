import { describe, expect, it } from 'vitest';
import { createSaleReceipt } from './sale-receipt-pdf';
import { demoSaleReceipt } from './sale-receipt-demo';
import { defaultRentalDocumentSettings } from './rental-document-demo';

describe('Ricevuta vendita con lo stile del noleggio',()=>{
  it('creates an A4 PDF with all sale lines, quantities, original prices and the recorded total',()=>{
    const pdf=createSaleReceipt(demoSaleReceipt,'Madesimo');const content=pdf.output();
    expect(pdf.getNumberOfPages()).toBe(1);expect(content.startsWith('%PDF-')).toBe(true);
    expect(pdf.internal.pageSize.getWidth()).toBeCloseTo(210,0);
    for(const text of ['Ricevuta vendita','Powder Ski Rent','Atomic Redster','Oakley Target','Head Radar','199,90','399,80','529,60','Carta','Luca Bianchi'])expect(content).toContain(text);
    expect(content).not.toContain('FACSIMILE');expect(content).not.toContain('Al giorno');
  });
  it('shares company settings but does not insert rental-specific terms or invented discounts',()=>{
    const pdf=createSaleReceipt(demoSaleReceipt,'Boscone',{...defaultRentalDocumentSettings,businessName:'Nome azienda prova',conditions:'CONDIZIONI SOLO NOLEGGIO'}).output();
    expect(pdf).toContain('Nome azienda prova');expect(pdf).toContain('Boscone');expect(pdf).not.toContain('CONDIZIONI SOLO NOLEGGIO');expect(pdf).not.toContain('Sconto');
  });
  it('clearly marks cancelled sales and keeps the original amounts',()=>{
    const pdf=createSaleReceipt({...demoSaleReceipt,deleted_at:'2026-12-02T10:00:00Z'},'Madesimo').output();
    expect(pdf).toContain('Annullata');expect(pdf).toContain('529,60');expect(pdf).not.toContain('Rimborso');
  });
  it('marks demo documents and continues long material lists and notes on subsequent pages',()=>{
    const pdf=createSaleReceipt({...demoSaleReceipt,items:Array.from({length:50},(_,i)=>({...demoSaleReceipt.items[i%3],id:String(i)})),notes:'Nota completa. '.repeat(350)},'Madesimo',defaultRentalDocumentSettings,true);
    expect(pdf.getNumberOfPages()).toBeGreaterThan(2);expect(pdf.output()).toContain('FACSIMILE');expect(pdf.output()).toContain('Operatore / negozio');
  });
  it('rejects invalid monetary values rather than creating a receipt with guessed amounts',()=>{
    expect(()=>createSaleReceipt({...demoSaleReceipt,total:'non valido'},'Madesimo')).toThrow(/importo/);
    expect(()=>createSaleReceipt({...demoSaleReceipt,items:[{...demoSaleReceipt.items[0],unit_price:'NaN'}]},'Madesimo')).toThrow(/importo/);
  });
});
