import { describe, expect, it } from 'vitest';
import { createRentalDocument, rentalDocumentTotals } from './rental-document-pdf';
import { defaultRentalDocumentSettings, demoRentalDocument } from './rental-document-demo';

describe('Scheda noleggio dimostrativa',()=>{
  it('counts included pack items once and subtracts hotel discount and deposit',()=>{
    expect(rentalDocumentTotals(demoRentalDocument)).toEqual({subtotal:21000,discount:3150,total:17850,paid:5000,balance:12850});
  });
  it('creates a single A4 page for the agreed example',()=>{
    const pdf=createRentalDocument(demoRentalDocument,defaultRentalDocumentSettings);
    expect(pdf.getNumberOfPages()).toBe(1);
    expect(pdf.output().startsWith('%PDF-')).toBe(true);
    expect(pdf.internal.pageSize.getWidth()).toBeCloseTo(210,0);
  });
  it('continues long equipment lists and conditions on subsequent pages',()=>{
    const pdf=createRentalDocument({...demoRentalDocument,items:Array.from({length:40},(_,i)=>({...demoRentalDocument.items[0],code:`TEST-${i}`}))},{...defaultRentalDocumentSettings,conditions:'Condizioni da concordare. '.repeat(100)});
    expect(pdf.getNumberOfPages()).toBeGreaterThan(2);
    expect(pdf.output()).toContain('Firma cliente');
  });
});
