import { describe, expect, it } from 'vitest';
import type { HistoryDetails } from '../rentals/rental-history';
import { rentalDocumentFromBooking } from './rental-document-data';
import { createRentalDocument, rentalDocumentTotals } from './rental-document-pdf';
import { defaultRentalDocumentSettings } from './rental-document-demo';

const created='2026-12-02T09:00:00Z';
const line={id:'line',rental_inventory_id:'unit',code_snapshot:'SCI001',brand_snapshot:'Marca salvata',model_snapshot:'Modello salvato',size_snapshot:'170 cm',daily_price:'20.00',amount:'60.00',seasonal_pricing:'single' as const,seasonal_pack_main_id:null,delivered_at:null,returned_at:null,created_at:created,updated_at:created};
export const documentBooking:HistoryDetails={id:'booking',booking_number:45,location_id:'site',customer_id:'customer',
  customer:{id:'customer',first_name:'Mario',last_name:'Rossi',email:'mario@example.test',phone:'+39 0000000000',notes:null},
  hotel:{id:'hotel',name:'Albergo Test'},starts_on:'2026-12-12',ends_on:'2026-12-14',status:'confirmed',discount_percent:'15.00',promotion_name:null,
  subtotal:'60.00',discount_amount:'9.00',total:'51.00',paid_amount:'20.00',balance:'31.00',
  item_count:1,returned_item_count:0,created_at:created,updated_at:created,created_by:'operator',notes:'Note salvate',
  items:[line],payments:[{id:'payment',amount:'20.00',payment_method:'Carta',paid_at:created,created_at:created,created_by:'operator',notes:null}]};

describe('Dati reali della scheda noleggio',()=>{
  it('uses saved snapshots, hotel, dates and payments without reading any current tariff',()=>{
    const data=rentalDocumentFromBooking(documentBooking,'Madesimo');
    expect(data.demo).toBe(false);expect(data.number).toBe('45');expect(data.location).toBe('Madesimo');expect(data.days).toBe(3);
    expect(data.customer.name).toBe('Mario Rossi');expect(data.customer.hotel).toBe('Albergo Test');
    expect(data.items[0]).toMatchObject({code:'SCI001',material:'Marca salvata Modello salvato',size:'170 cm',dailyCents:2000,totalCents:6000});
    expect(rentalDocumentTotals(data)).toEqual({subtotal:6000,discount:900,total:5100,paid:2000,balance:3100});
    expect(data.payments[0]).toMatchObject({method:'Carta',amountCents:2000});
    expect(data.notes).toBe('Note salvate');
  });
  it('uses server totals when discount rounding differs from rounding the discount itself',()=>{
    const data=rentalDocumentFromBooking({...documentBooking,subtotal:'0.05',discount_percent:'10',discount_amount:'0',total:'0.05',paid_amount:'0',balance:'0.05'},'Madesimo');
    expect(rentalDocumentTotals(data)).toEqual({subtotal:5,discount:0,total:5,paid:0,balance:5});
  });
  it('groups seasonal packs and repeated pole rows, preserving total prices rather than daily prices',()=>{
    const data=rentalDocumentFromBooking({...documentBooking,rental_kind:'seasonal',
      items:[{...line,seasonal_pricing:'pack',seasonal_pack_main_id:'unit',amount:'180'},
        {...line,id:'boot',rental_inventory_id:'boot-unit',code_snapshot:'SCA001',seasonal_pricing:'included',seasonal_pack_main_id:'unit',amount:'0'},
        ...['pole-one','pole-two'].map(id=>({...line,id,rental_inventory_id:'generic-pole',code_snapshot:'1',seasonal_pricing:'included' as const,seasonal_pack_main_id:'unit',amount:'0'}))]},'Boscone');
    expect(data.kind).toBe('Stagionale');expect(data.items.map(item=>item.code)).toEqual(['SCI001','SCA001','1','1']);
    expect(data.items[0]).toMatchObject({pack:'Pack 1',totalCents:18000,dailyCents:null});
    expect(data.items[1]).toMatchObject({included:true,pack:'Incluso nel pack 1'});
    expect(data.items.slice(2).every(item=>item.included&&item.pack==='Incluso con gli sci')).toBe(true);
    const pdf=createRentalDocument(data,defaultRentalDocumentSettings).output();
    expect(pdf).not.toContain('Al giorno');expect(pdf).not.toContain('FACSIMILE');expect(pdf).not.toContain('DATI DI PROVA');
  });
  it('preserves imported amounts and missing fields without inventing payment movements',()=>{
    const data=rentalDocumentFromBooking({...documentBooking,is_legacy:true,legacy_code:'OLD-123',legacy_paid_in_full:true,legacy_hotel_name:'Albergo storico',
      subtotal:null,discount_amount:null,discount_percent:null,total:'75',paid_amount:'75',balance:'0',payments:[],
      items:[{...line,amount:null,daily_price:null,legacy_reported_paid_amount:'75'}]},'Madesimo');
    expect(data.number).toBe('Storico OLD-123');expect(data.notice).toContain('interamente saldato');
    expect(data.customer.hotel).toBe('Albergo storico');expect(data.payments).toEqual([]);
    expect(data.items[0]).toMatchObject({dailyCents:null,totalCents:7500,pack:'Non indicata'});
    expect(rentalDocumentTotals(data)).toEqual({subtotal:null,discount:null,total:7500,paid:7500,balance:0});
  });
  it('does not replace unknown legacy amounts with zero and labels a cancelled booking',()=>{
    const data=rentalDocumentFromBooking({...documentBooking,is_legacy:true,total:null,balance:null,subtotal:null,discount_amount:null,
      items:[{...line,amount:null,legacy_reported_paid_amount:null}]},'Madesimo');
    expect(data.items[0].totalCents).toBeNull();expect(rentalDocumentTotals(data).total).toBeNull();
    expect(rentalDocumentFromBooking({...documentBooking,status:'cancelled'},'Madesimo').statusLabel).toBe('Annullato');
  });
  it('rejects malformed amounts and retains long notes and many payments on additional pages',()=>{
    expect(()=>rentalDocumentFromBooking({...documentBooking,total:'importo errato'},'Madesimo')).toThrow(/importo/);
    const data=rentalDocumentFromBooking({...documentBooking,notes:'Nota completa. '.repeat(350),payments:Array.from({length:35},(_,i)=>({...documentBooking.payments[0],id:String(i)}))},'Madesimo');
    const pdf=createRentalDocument(data,defaultRentalDocumentSettings);
    expect(pdf.getNumberOfPages()).toBeGreaterThan(2);expect(pdf.output()).toContain('Firma cliente');
  });
});
