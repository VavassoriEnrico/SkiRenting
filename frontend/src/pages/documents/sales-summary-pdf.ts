import { jsPDF } from 'jspdf';
import { autoTable } from 'jspdf-autotable';
import type { SavedSale } from '../sales/sale';
import { materialDetails, saleDate } from '../sales/sale';
import { defaultRentalDocumentSettings } from './rental-document-demo';
import type { RentalDocumentSettings } from './rental-document-demo';
import { documentColors, drawDocumentHeader, drawDocumentFooter } from './document-pdf-layout';
import { prepareSalesSummary, salesSummaryMoney, summaryDate, summaryEuros, summaryPeriodLabel } from './sales-summary';
import type { SalesSummaryRequest } from './sales-summary';

export function createSalesSummary(sales:SavedSale[],request:SalesSummaryRequest,settings:RentalDocumentSettings=defaultRentalDocumentSettings){
  const summary=prepareSalesSummary(sales,request.locationId,request.period);
  const doc=new jsPDF({unit:'mm',format:'a4'}),{violet,ink,muted}=documentColors;
  const heading={title:'Riepilogo vendite',number:'',subtitle:summaryPeriodLabel(request.period),demo:!!request.demo,location:request.locationName};
  let y=drawDocumentHeader(doc,settings,heading);
  const generated=saleDate((request.generatedAt||new Date()).toISOString());
  const actualDates=summary.firstDay&&summary.lastDay?`${summaryDate(summary.firstDay)} – ${summaryDate(summary.lastDay)}`:'Nessuna vendita';
  autoTable(doc,{startY:y,theme:'plain',body:[['SEDE',request.locationName,'GENERATO IL',generated],['AMBITO',summaryPeriodLabel(request.period),'DATE VENDITE',actualDates]],
    margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:8.5,cellPadding:1.5,textColor:ink},columnStyles:{0:{cellWidth:22,textColor:muted,fontSize:7.5},1:{cellWidth:67},2:{cellWidth:24,textColor:muted,fontSize:7.5},3:{cellWidth:65}}});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+6;
  autoTable(doc,{startY:y,head:[['Vendite','Pezzi venduti','Totale complessivo']],body:[[String(summary.count),String(summary.pieces),summaryEuros(summary.totalCents)]],theme:'plain',
    margin:{left:16,right:16,top:28,bottom:23},styles:{cellPadding:3,textColor:violet,fontSize:12,fontStyle:'bold',fillColor:[246,242,252]},headStyles:{fontSize:8,fontStyle:'normal'},columnStyles:{0:{cellWidth:50},1:{cellWidth:50},2:{cellWidth:78,halign:'right'}}});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  function space(height:number){if(y+height>274){doc.addPage();y=28;}}
  function section(title:string){space(20);doc.setDrawColor(206,187,235);doc.setLineWidth(.25);doc.line(16,y,194,y);y+=7;doc.setFont('helvetica','bold');doc.setFontSize(9);doc.setTextColor(...violet);doc.text(title,16,y);y+=6;}
  section('VENDITE IN ORDINE CRONOLOGICO');
  if(summary.count){
    autoTable(doc,{startY:y,head:[['Vendita / data','Cliente','Articoli / quantità','Pagamento','Totale vendita']],body:summary.sales.map(sale=>[
      `N. ${sale.sale_number}\n${saleDate(sale.created_at)}`,
      [sale.customer_snapshot.first_name,sale.customer_snapshot.last_name].filter(Boolean).join(' ')||'Non indicato',
      sale.items.map(item=>{
        const material=item.material_snapshot;
        const description=[material.category,material.category_label,material.year].filter(Boolean).join(' · ');
        const characteristics=materialDetails(material.details);
        return `${item.quantity} × ${material.brand} ${material.model}\n${[description,characteristics==='—'?'':characteristics].filter(Boolean).join(' · ')}`;
      }).join('\n\n'),sale.payment_method,summaryEuros(salesSummaryMoney(sale.total)),
    ]),theme:'grid',margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:7.5,cellPadding:2,textColor:ink,lineColor:[223,214,238],lineWidth:.15},headStyles:{fillColor:violet,textColor:[255,255,255],fontSize:7.5},columnStyles:{0:{cellWidth:30},1:{cellWidth:35},2:{cellWidth:65},3:{cellWidth:24},4:{cellWidth:24,halign:'right'}},rowPageBreak:'avoid'});
    y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  }else{doc.setFont('helvetica','normal');doc.setFontSize(9);doc.setTextColor(...ink);doc.text('Nessuna vendita compresa nell’ambito selezionato.',16,y);y+=12;}
  section('TOTALI PER METODO DI PAGAMENTO');
  autoTable(doc,{startY:y,head:[['Metodo','Numero vendite','Importo']],body:summary.methods.map(method=>[method.name,String(method.count),summaryEuros(method.totalCents)]),
    foot:[['Totale complessivo',String(summary.count),summaryEuros(summary.totalCents)]],showFoot:'lastPage',theme:'grid',margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:8.5,cellPadding:2.5,textColor:ink,lineColor:[223,214,238],lineWidth:.15},headStyles:{fillColor:violet,textColor:[255,255,255]},footStyles:{fillColor:[246,242,252],textColor:violet,fontStyle:'bold'},columnStyles:{0:{cellWidth:95},1:{cellWidth:35,halign:'right'},2:{cellWidth:48,halign:'right'}},rowPageBreak:'avoid'});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  space(4);doc.setFont('helvetica','normal');doc.setFontSize(8);doc.setTextColor(...muted);doc.text('Vendite annullate escluse. La ricerca e i filtri dello storico non limitano questo riepilogo.',16,y);
  drawDocumentFooter(doc,heading);
  return doc;
}
export function downloadSalesSummary(sales:SavedSale[],request:SalesSummaryRequest){
  const suffix=request.period.mode==='all'?'completo':`${request.period.startsOn}_${request.period.endsOn}`;
  createSalesSummary(sales,request).save(`riepilogo-vendite-${suffix}.pdf`);
}
