import type { HistoryDetails } from '../rentals/rental-history';
import { defaultRentalDocumentSettings } from './rental-document-demo';
import { rentalDocumentFromBooking } from './rental-document-data';
import { createRentalDocument } from './rental-document-pdf';

export function downloadRentalDocument(booking:HistoryDetails,locationName:string){
  const data=rentalDocumentFromBooking(booking,locationName);
  const filename=data.number.replace(/[^a-zA-Z0-9_-]/g,'-').slice(0,80);
  createRentalDocument(data,defaultRentalDocumentSettings).save(`scheda-noleggio-${filename}.pdf`);
}
