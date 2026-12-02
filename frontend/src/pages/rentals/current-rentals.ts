import type { HistoryBooking } from './rental-history';

export const currentRentalFilters = [
  ['all', 'Tutti'],
  ['started', 'Effettuati oggi'],
  ['due', 'Da riconsegnare oggi'],
  ['out', 'Attualmente fuori'],
  ['returned', 'Rientrati oggi'],
] as const;
export type CurrentRentalFilter = typeof currentRentalFilters[number][0];

const returnDay = (value: string) => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Rome' }).format(new Date(value));
export function matchesCurrentRental(booking: HistoryBooking, today: string, filter: CurrentRentalFilter = 'all'): boolean {
  if (booking.is_legacy || booking.status === 'cancelled' || booking.status === 'imported') return false;
  const allReturned = booking.item_count > 0 && booking.returned_item_count === booking.item_count;
  const out = ['confirmed','preparing','active'].includes(booking.status) && !allReturned
    && booking.item_count > 0 && booking.starts_on <= today;
  const started = booking.starts_on === today;
  const due = out && booking.ends_on === today;
  const returned = allReturned && !!booking.last_returned_at && returnDay(booking.last_returned_at) === today;
  if (filter === 'started') return started;
  if (filter === 'due') return due;
  if (filter === 'out') return out;
  if (filter === 'returned') return returned;
  return started || due || out || returned;
}
