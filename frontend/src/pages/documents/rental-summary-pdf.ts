import { jsPDF } from 'jspdf';
import { autoTable } from 'jspdf-autotable';
import type { HistoryDetails } from '../rentals/rental-history';
import { historyStatuses, historyStatus, historyTime } from '../rentals/rental-history';
import { defaultRentalDocumentSettings } from './rental-document-demo';
import type { RentalDocumentSettings } from './rental-document-demo';
import { rentalDocumentFromBooking } from './rental-document-data';
import { documentColors, drawDocumentHeader, drawDocumentFooter } from './document-pdf-layout';
import { prepareRentalSummary, rentalScopeLabel, rentalSummaryCents } from './rental-summary';
import type { RentalSummaryRequest } from './rental-summary';
import { reportDate, reportPeriodLabel } from './report-period';

const euro=(cents:number)=>new Intl.NumberFormat('it-IT',{style:'currency',currency:'EUR'}).format(cents/100);
const amount=(value:string|null)=>value===null?'Non indicato':euro(rentalSummaryCents(value)!);
export function createRentalSummary(bookings:HistoryDetails[],request:RentalSummaryRequest,settings:RentalDocumentSettings=defaultRentalDocumentSettings){
  const summary=prepareRentalSummary(bookings,request),{violet,ink,muted}=documentColors;
  const doc=new jsPDF({unit:'mm',format:'a4'});
  const heading={title:'Riepilogo noleggi',number:'',subtitle:reportPeriodLabel(request.period),demo:!!request.demo,location:request.locationName};
  let y=drawDocumentHeader(doc,settings,heading);
  autoTable(doc,{startY:y,theme:'plain',body:[
    ['SEDE',request.locationName,'GENERATO IL',historyTime((request.generatedAt||new Date()).toISOString())],
    ['AMBITO',rentalScopeLabel(request.scope),'PERIODO',reportPeriodLabel(request.period)],
  ],margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:8.5,cellPadding:1.5,textColor:ink},columnStyles:{0:{cellWidth:22,textColor:muted,fontSize:7.5},1:{cellWidth:67},2:{cellWidth:24,textColor:muted,fontSize:7.5},3:{cellWidth:65}}});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+6;
  autoTable(doc,{startY:y,theme:'plain',head:[['Noleggi','Articoli','Totale'+(summary.unknownTotal?' noto':''),'Pagato','Saldo'+(summary.unknownBalance?' noto':'')]],
    body:[[String(summary.count),String(summary.items),euro(summary.total)+(summary.unknownTotal?`\n${summary.unknownTotal} non indicati`:''),euro(summary.paid),euro(summary.balance)+(summary.unknownBalance?`\n${summary.unknownBalance} non indicati`:'')]],
    margin:{left:16,right:16,top:28,bottom:23},styles:{cellPadding:3,fontSize:10,fontStyle:'bold',textColor:violet,fillColor:[246,242,252]},headStyles:{fontSize:8,fontStyle:'normal'},columnStyles:{0:{cellWidth:22},1:{cellWidth:22},2:{cellWidth:45,halign:'right'},3:{cellWidth:44,halign:'right'},4:{cellWidth:45,halign:'right'}}});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  function space(height:number){if(y+height>274){doc.addPage();y=28;}}
  function section(title:string){space(20);doc.setDrawColor(206,187,235);doc.setLineWidth(.25);doc.line(16,y,194,y);y+=7;doc.setFont('helvetica','bold');doc.setFontSize(9);doc.setTextColor(...violet);doc.text(title,16,y);y+=6;}
  section('NOLEGGI IN ORDINE CRONOLOGICO');
  if(summary.count){
    autoTable(doc,{startY:y,head:[['N. / periodo','Cliente / tipo','Materiale / formula','Totale','Pagato','Saldo']],body:summary.rows.map(row=>{
      const data=rentalDocumentFromBooking(row,request.locationName);
      return [
        `${row.is_legacy?'Cod. '+row.legacy_code:'N. '+row.booking_number}\n${reportDate(row.starts_on)}\nal ${reportDate(row.ends_on)}\n${historyStatuses[historyStatus(row)]}`,
        `${data.customer.name}\n${data.kind}${row.promotion_name?'\nPromozione: '+row.promotion_name:''}`,
        data.items.map(item=>`${item.code} · ${item.material}\n${item.size} · ${item.pack}`).join('\n')||'Nessun articolo registrato',
        amount(row.total),amount(row.paid_amount),amount(row.balance),
      ];
    }),theme:'grid',margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:7.5,cellPadding:2,textColor:ink,lineColor:[223,214,238],lineWidth:.15},headStyles:{fillColor:violet,textColor:[255,255,255],fontSize:7.5},columnStyles:{0:{cellWidth:28},1:{cellWidth:28},2:{cellWidth:54},3:{cellWidth:23,halign:'right'},4:{cellWidth:23,halign:'right'},5:{cellWidth:22,halign:'right'}},rowPageBreak:'avoid'});
    y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  }else{doc.setFont('helvetica','normal');doc.setFontSize(9);doc.setTextColor(...ink);doc.text('Nessun noleggio compreso nell’ambito selezionato.',16,y);y+=12;}
  section('PAGATO PER METODO DI PAGAMENTO');
  const paymentRows=summary.methods.map(method=>[method.name,String(method.count),euro(method.cents)]);
  if(summary.unattributed!==0)paymentRows.push(['Metodo non disponibile','Non indicato',euro(summary.unattributed)]);
  autoTable(doc,{startY:y,head:[['Metodo','Registrazioni','Importo']],body:paymentRows,foot:[['Pagato complessivo',`${summary.recordedPayments} registrate`,euro(summary.paid)]],showFoot:'lastPage',theme:'grid',margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:8.5,cellPadding:2.5,textColor:ink,lineColor:[223,214,238],lineWidth:.15},headStyles:{fillColor:violet,textColor:[255,255,255]},footStyles:{fillColor:[246,242,252],textColor:violet,fontStyle:'bold'},columnStyles:{0:{cellWidth:95},1:{cellWidth:35},2:{cellWidth:48,halign:'right'}},rowPageBreak:'avoid'});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  const notes=[
    'Annullati esclusi. Ricerca e filtro per stato della pagina non limitano il riepilogo.',
    'Il periodo comprende i noleggi sovrapposti alle date scelte. Importi e pagamenti si riferiscono all’intero noleggio, non agli incassi del solo periodo.',
    ...(summary.legacy?[`${summary.legacy} noleggi importati: saldo e importi mantengono i dati dello storico; data e metodo mancanti non vengono ricostruiti.`]:[]),
    ...(summary.unknownTotal||summary.unknownBalance?['Importi non disponibili esclusi dai rispettivi totali: sono mostrati soltanto gli importi noti.']:[]),
  ];
  doc.setFont('helvetica','normal');doc.setFontSize(8);
  for(const note of notes){for(const line of doc.splitTextToSize(note,178) as string[]){space(5);doc.setFont('helvetica','normal');doc.setFontSize(8);doc.setTextColor(...muted);doc.text(line,16,y);y+=4.5;}y+=2;}
  drawDocumentFooter(doc,heading);return doc;
}
export function downloadRentalSummary(bookings:HistoryDetails[],request:RentalSummaryRequest){
  const view=request.scope.view==='current'?'attuali':request.scope.view==='history'?'storico':'tutti';
  const kind=request.scope.kind==='daily'?'giornalieri':request.scope.kind==='seasonal'?'stagionali':'tutti-i-tipi';
  const suffix=request.period.mode==='all'?'completo':`${request.period.startsOn}_${request.period.endsOn}`;
  createRentalSummary(bookings,request).save(`riepilogo-noleggi-${view}-${kind}-${suffix}.pdf`);
}
