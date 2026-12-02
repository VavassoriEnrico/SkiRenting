import { describe, expect, it } from 'vitest';
import { demoSaleReceipt } from './sale-receipt-demo';
import { createSalesSummary } from './sales-summary-pdf';
import { prepareSalesSummary, saleLocalDate, validateSummaryPeriod } from './sales-summary';
const sale={...demoSaleReceipt,id:'one',location_id:'site',total:'0.10',created_at:'2026-12-01T23:00:00Z'};
const second={...sale,id:'two',sale_number:2,total:'0.20',payment_method:' carta ',created_at:'2026-12-02T22:59:59Z'};
const period={mode:'period' as const,startsOn:'2026-12-02',endsOn:'2026-12-02'};

describe('Ambito e totali del riepilogo vendite',()=>{
  it('includes only the selected site and active sales, once each and in chronological order',()=>{
    const data=prepareSalesSummary([second,sale,sale,{...sale,id:'cancelled',deleted_at:'2026-12-02T10:00:00Z'},{...sale,id:'other',location_id:'other-site'}],'site',{mode:'all'});
    expect(data.sales.map(row=>row.id)).toEqual(['one','two']);expect(data.count).toBe(2);expect(data.pieces).toBe(8);
    expect(data.totalCents).toBe(30);expect(data.methods).toEqual([{name:'Carta',count:2,totalCents:30}]);
  });
  it('uses inclusive Italian calendar days rather than UTC dates at either end of a period',()=>{
    const data=prepareSalesSummary([{...sale,id:'before',created_at:'2026-12-01T22:59:59Z'},sale,second,{...sale,id:'after',created_at:'2026-12-02T23:00:00Z'}],'site',period);
    expect(data.sales.map(row=>row.id)).toEqual(['one','two']);expect(data.firstDay).toBe('2026-12-02');expect(data.lastDay).toBe('2026-12-02');
    expect(saleLocalDate('2026-06-30T22:00:00Z')).toBe('2026-07-01');
  });
  it('retains recorded sale totals and creates separate method totals',()=>{
    const data=prepareSalesSummary([sale,{...second,payment_method:'Contanti',total:'12.34'}],'site',{mode:'all'});
    expect(data.totalCents).toBe(1244);expect(data.methods).toEqual([{name:'Carta',count:1,totalCents:10},{name:'Contanti',count:1,totalCents:1234}]);
  });
  it('handles no sales without invented dates or payment methods',()=>{
    expect(prepareSalesSummary([],'site',period)).toMatchObject({sales:[],count:0,pieces:0,totalCents:0,methods:[],firstDay:null,lastDay:null});
  });
  it.each([{mode:'period' as const,startsOn:'',endsOn:''},{mode:'period' as const,startsOn:'2026-02-30',endsOn:'2026-03-01'},{mode:'period' as const,startsOn:'2026-12-03',endsOn:'2026-12-02'}])('rejects missing, invalid or inverted dates: %j',value=>{
    expect(()=>validateSummaryPeriod(value)).toThrow();
  });
  it('rejects invalid data instead of printing inaccurate totals',()=>{
    expect(()=>prepareSalesSummary([{...sale,total:'NaN'}],'site',{mode:'all'})).toThrow(/importo/);
    expect(()=>prepareSalesSummary([{...sale,created_at:'data errata'}],'site',{mode:'all'})).toThrow(/data/);
  });
});

describe('PDF riepilogo vendite',()=>{
  it('prints the explicit scope, generation time, grouped articles and method totals',()=>{
    const pdf=createSalesSummary([demoSaleReceipt],{locationId:demoSaleReceipt.location_id,locationName:'Madesimo',period:{mode:'all'},generatedAt:new Date('2026-12-02T09:00:00Z')});
    const text=pdf.output();expect(text.startsWith('%PDF-')).toBe(true);
    for(const value of ['Powder Ski Rent','Madesimo','Tutte le vendite','Atomic Redster','Oakley Target','Head Radar','529,60','Carta','Totale complessivo'])expect(text).toContain(value);
    expect(text).not.toContain('FACSIMILE');
  });
  it('generates a valid zero report for an empty period',()=>{
    const pdf=createSalesSummary([],{locationId:'site',locationName:'Boscone',period,generatedAt:new Date('2026-12-02T09:00:00Z')});
    expect(pdf.output()).toContain('Nessuna vendita');expect(pdf.output()).toContain('Dal 02/12/2026 al 02/12/2026');expect(pdf.output()).toContain('0,00');
  });
  it('continues a long sales list on subsequent pages without dropping articles',()=>{
    const sales=Array.from({length:55},(_,i)=>({...demoSaleReceipt,id:String(i),sale_number:i+1}));
    const pdf=createSalesSummary(sales,{locationId:demoSaleReceipt.location_id,locationName:'Madesimo',period:{mode:'all'},demo:true});
    expect(pdf.getNumberOfPages()).toBeGreaterThan(2);expect(pdf.output()).toContain('N. 55');expect(pdf.output()).toContain('FACSIMILE');
  });
});
