import type { HistoryBooking } from './rental-history';
export function canExtendRental(booking:HistoryBooking){return !booking.is_legacy&&booking.rental_kind!=='seasonal'&&['confirmed','preparing','active'].includes(booking.status)&&booking.item_count>0&&booking.returned_item_count===0;}
export type RentalExtensionQuote={
 booking_id:string;starts_on:string;previous_ends_on:string;ends_on:string;previous_days:number;days:number;
 previous_total:string;subtotal:string;discount_percent:string;discount_note:string|null;total:string;difference:string;paid_amount:string;balance:string;quote_hash:string;
 items:{id:string;code:string;brand:string;model:string;price_mode:'single'|'pack'|'included';pack_main_id:string|null;old_daily_price:string|null;daily_price:string;old_amount:string;amount:string}[];
};
export function nextRentalEnd(value:string){return new Date(Date.parse(`${value}T00:00:00Z`)+86400000).toISOString().slice(0,10);}
