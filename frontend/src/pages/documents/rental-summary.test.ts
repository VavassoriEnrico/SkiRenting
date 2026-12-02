import { describe, expect, it } from 'vitest';
import type { HistoryDetails } from '../rentals/rental-history';
import { prepareRentalSummary } from './rental-summary';
import type { RentalSummaryRequest } from './rental-summary';
import { createRentalSummary } from './rental-summary-pdf';
const stamp='2026-12-02T09:00:00Z';
const line={id:'line',rental_inventory_id:'unit',code_snapshot:'SCI001',brand_snapshot:'Marca',model_snapshot:'Modello',size_snapshot:'170 cm',daily_price:'20',amount:'60',delivered_at:null,returned_at:null,created_at:stamp,updated_at:stamp};
const row:HistoryDetails={id:'booking',booking_number:1,customer_id:'customer',location_id:'site',customer:{id:'customer',first_name:'Mario',last_name:'Rossi',email:null,phone:'333',notes:null},hotel:null,starts_on:'2026-12-12',ends_on:'2026-12-14',status:'active',discount_percent:'15',notes:null,created_by:'operator',created_at:stamp,updated_at:stamp,item_count:1,returned_item_count:0,subtotal:'60',discount_amount:'9',total:'51',paid_amount:'20',balance:'31',items:[line],payments:[{id:'payment',amount:'20',payment_method:'Carta',paid_at:stamp,created_by:'operator',created_at:stamp,notes:null}]};
const request:RentalSummaryRequest={locationId:'site',locationName:'Madesimo',period:{mode:'all'},scope:{view:'all',kind:'all'},generatedAt:new Date(stamp)};

describe('Riepilogo noleggi',()=>{
  it('keeps full booking amounts for overlapping dates, excludes cancellations and counts each booking once',()=>{
    const summary=prepareRentalSummary([row,row,{...row,id:'cancelled',status:'cancelled'},{...row,id:'other',location_id:'other'}],{...request,period:{mode:'period',startsOn:'2026-12-13',endsOn:'2026-12-13'}});
    expect(summary).toMatchObject({count:1,items:1,total:5100,paid:2000,balance:3100});expect(summary.methods).toEqual([{name:'Carta',count:1,cents:2000}]);
  });
  it('respects current/history and seasonal filters',()=>{
    const closed={...row,id:'closed',status:'completed' as const};
    const seasonal={...row,id:'seasonal',rental_kind:'seasonal' as const,season_id:'season'};
    expect(prepareRentalSummary([row,closed,seasonal],{...request,scope:{view:'current',kind:'daily'}}).rows.map(r=>r.id)).toEqual(['booking']);
    expect(prepareRentalSummary([row,closed,seasonal],{...request,scope:{view:'history',kind:'all'}}).rows.map(r=>r.id)).toEqual(['closed']);
    expect(prepareRentalSummary([row,closed,seasonal],{...request,scope:{view:'all',kind:'seasonal',seasonId:'season'}}).rows.map(r=>r.id)).toEqual(['seasonal']);
  });
  it('aggregates partial payments by method, not by booking count',()=>{
    const summary=prepareRentalSummary([{...row,paid_amount:'35',balance:'16',payments:[row.payments[0],{...row.payments[0],id:'second',payment_method:'Contanti',amount:'15'}]}],request);
    expect(summary.recordedPayments).toBe(2);expect(summary.count).toBe(1);expect(summary.unattributed).toBe(0);expect(summary.methods).toEqual([{name:'Carta',count:1,cents:2000},{name:'Contanti',count:1,cents:1500}]);
  });
  it('does not invent missing legacy totals or payment methods',()=>{
    const legacy={...row,id:'old',is_legacy:true,legacy_code:'OLD',rental_kind:'legacy' as const,total:null,balance:null,subtotal:null,discount_amount:null,paid_amount:'75',items:[{...line,amount:null,legacy_reported_paid_amount:'75'}],payments:[]};
    const summary=prepareRentalSummary([row,legacy],request);
    expect(summary).toMatchObject({count:2,total:5100,paid:9500,balance:3100,unknownTotal:1,unknownBalance:1,legacy:1,unattributed:7500});
    const pdf=createRentalSummary([row,legacy],request).output();expect(pdf).toContain('Metodo non disponibile');expect(pdf).toContain('Non indicato');expect(pdf).toContain('Totale noto');
  });
  it('prints the scope, updated amounts, material and payment methods',()=>{
    const pdf=createRentalSummary([row],request);expect(pdf.output().startsWith('%PDF-')).toBe(true);
    for(const value of ['Riepilogo noleggi','Powder Ski Rent','Mario Rossi','SCI001','51,00','20,00','31,00','Carta'])expect(pdf.output()).toContain(value);
    expect(pdf.output()).not.toContain('FACSIMILE');
  });
  it('handles empty reports, long lists and invalid dates',()=>{
    expect(createRentalSummary([],request).output()).toContain('Nessun noleggio');
    expect(createRentalSummary(Array.from({length:45},(_,i)=>({...row,id:String(i),booking_number:i+1})),{...request,demo:true}).getNumberOfPages()).toBeGreaterThan(2);
    expect(()=>prepareRentalSummary([row],{...request,period:{mode:'period',startsOn:'2026-12-15',endsOn:'2026-12-01'}})).toThrow();
  });
});
