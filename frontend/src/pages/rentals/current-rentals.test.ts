import { expect, it } from 'vitest';
import { matchesCurrentRental } from './current-rentals';
import type { HistoryBooking } from './rental-history';
const booking={status:'confirmed',starts_on:'2026-12-01',ends_on:'2026-12-03',item_count:2,returned_item_count:0} as HistoryBooking;
it('includes overdue and started rentals without requiring the stored active status',()=>{
  expect(matchesCurrentRental(booking,'2026-12-02','out')).toBe(true);
  expect(matchesCurrentRental({...booking,ends_on:'2026-12-01'},'2026-12-02','out')).toBe(true);
  expect(matchesCurrentRental({...booking,starts_on:'2026-12-03'},'2026-12-02')).toBe(false);
});
it('requires all items back and uses the actual return timestamp in the local timezone',()=>{
  const returned={...booking,returned_item_count:2,last_returned_at:'2026-12-01T23:30:00Z'};
  expect(matchesCurrentRental(returned,'2026-12-02','returned')).toBe(true);
  expect(matchesCurrentRental(returned,'2026-12-02','out')).toBe(false);
  expect(matchesCurrentRental(returned,'2026-12-03')).toBe(false);
  expect(matchesCurrentRental({...returned,returned_item_count:1},'2026-12-02','returned')).toBe(false);
  expect(matchesCurrentRental({...returned,last_returned_at:'2026-12-02T23:30:00Z'},'2026-12-02','returned')).toBe(false);
});
it('uses the last physical return for completed rentals and excludes legacy or cancelled bookings',()=>{
  const returned={...booking,status:'completed' as const,returned_item_count:2,last_returned_at:'2026-12-02T10:00:00Z'};
  expect(matchesCurrentRental(returned,'2026-12-02')).toBe(true);
  expect(matchesCurrentRental({...returned,is_legacy:true},'2026-12-02')).toBe(false);
  expect(matchesCurrentRental({...returned,status:'cancelled'},'2026-12-02')).toBe(false);
});
