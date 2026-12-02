import { jsPDF } from 'jspdf';
import { autoTable } from 'jspdf-autotable';
import { documentColors, drawDocumentHeader, drawDocumentFooter } from './document-pdf-layout';
import { defaultRentalDocumentSettings } from './rental-document-demo';
import type { RentalDocumentSettings } from './rental-document-demo';
import { materialDetails, saleDate } from '../sales/sale';
import type { SavedSale } from '../sales/sale';
import { moneyToCents } from '../operations/rental-payment';

export function createSaleReceipt(sale:SavedSale,locationName:string,settings:RentalDocumentSettings=defaultRentalDocumentSettings,demo=false){
  const money=(value:string)=>{
    const cents=moneyToCents(String(value));
    if(cents===null)throw new Error('Un importo della vendita non è valido. Verifica il dettaglio.');
    return new Intl.NumberFormat('it-IT',{style:'currency',currency:'EUR'}).format(cents/100);
  };
  const total=money(sale.total),date=saleDate(sale.created_at);
  const rows=sale.items.map(line=>{
    if(!Number.isInteger(line.quantity)||line.quantity<1)throw new Error('Quantità non valida nella vendita.');
    const item=line.material_snapshot;
    return [[item.brand,item.model].filter(Boolean).join(' ')+'\n'+[item.category,item.category_label,item.year].filter(Boolean).join(' · '),
      materialDetails(item.details),String(line.quantity),money(line.unit_price),money(line.total)];
  });
  const doc=new jsPDF({unit:'mm',format:'a4'}),{violet,ink,muted}=documentColors;
  const heading={title:'Ricevuta vendita',number:String(sale.sale_number),subtitle:sale.deleted_at?'Stato: Annullata':'Stato: Registrata',demo,location:locationName};
  let y=drawDocumentHeader(doc,settings,heading);
  autoTable(doc,{startY:y,theme:'plain',body:[
    ['SEDE',locationName,'DATA E ORA',date],
    ['CLIENTE',[sale.customer_snapshot.first_name,sale.customer_snapshot.last_name].filter(Boolean).join(' ')||'Non indicato','PAGAMENTO',sale.payment_method],
    ['CELLULARE',sale.customer_snapshot.phone||'Non indicato','EMAIL',sale.customer_snapshot.email||'Non indicata'],
  ],margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:8.5,cellPadding:1,textColor:ink},columnStyles:{0:{cellWidth:22,textColor:muted,fontSize:7.5},1:{cellWidth:67},2:{cellWidth:24,textColor:muted,fontSize:7.5},3:{cellWidth:65}}});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+7;
  function space(height:number){if(y+height>274){doc.addPage();y=27;}}
  function section(title:string){space(13);doc.setDrawColor(206,187,235);doc.setLineWidth(.25);doc.line(16,y,194,y);y+=7;doc.setFont('helvetica','bold');doc.setFontSize(9);doc.setTextColor(...violet);doc.text(title,16,y);y+=6;}
  section('ARTICOLI VENDUTI');
  autoTable(doc,{startY:y,head:[['Articolo','Caratteristiche','Qtà','Prezzo unitario','Importo']],body:rows,
    theme:'grid',margin:{left:16,right:16,top:28,bottom:23},styles:{fontSize:8,cellPadding:2,textColor:ink,lineColor:[223,214,238],lineWidth:.15},headStyles:{fillColor:violet,textColor:[255,255,255],fontSize:8},columnStyles:{0:{cellWidth:68},1:{cellWidth:48},2:{cellWidth:12,halign:'center'},3:{cellWidth:25,halign:'right'},4:{cellWidth:25,halign:'right'}},rowPageBreak:'avoid'});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  space(22);doc.setFillColor(246,242,252);doc.roundedRect(112,y,82,12,2,2,'F');doc.setTextColor(...violet);doc.setFont('helvetica','bold');doc.setFontSize(10);doc.text('TOTALE VENDITA',116,y+8);doc.setFontSize(12);doc.text(total,190,y+8,{align:'right'});y+=22;
  if(sale.notes){
    section('NOTE');doc.setFont('helvetica','normal');doc.setFontSize(8.5);doc.setTextColor(...ink);
    for(const line of doc.splitTextToSize(sale.notes,178) as string[]){space(5);doc.text(line,16,y);y+=4.5;}
    y+=6;
  }
  space(18);doc.setTextColor(...muted);doc.setFont('helvetica','normal');doc.setFontSize(8);doc.text('Operatore / negozio',120,y);y+=15;doc.setDrawColor(172,158,196);doc.line(120,y,194,y);
  drawDocumentFooter(doc,heading);
  return doc;
}

export function downloadSaleReceipt(sale:SavedSale,locationName:string){
  createSaleReceipt(sale,locationName).save(`ricevuta-vendita-${sale.sale_number}.pdf`);
}
