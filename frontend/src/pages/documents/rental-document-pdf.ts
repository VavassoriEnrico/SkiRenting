import { documentColors, drawDocumentHeader, drawDocumentFooter } from './document-pdf-layout';
import { jsPDF } from 'jspdf';
import { autoTable, type Styles } from 'jspdf-autotable';
import type { RentalDocumentData, RentalDocumentSettings } from './rental-document-demo';

const {violet,ink,muted}=documentColors;
const euros = (cents:number|null) => cents===null?'Non indicato':new Intl.NumberFormat('it-IT',{style:'currency',currency:'EUR'}).format(cents/100);
const date = (value:string) => value.split('-').reverse().join('/');

export function rentalDocumentTotals(data:RentalDocumentData){
  if(data.totals)return data.totals;
  const subtotal=data.items.reduce((sum,item)=>sum+(item.totalCents??0),0);
  const discount=Math.round(subtotal*data.discountPercent/100);
  const total=subtotal-discount;
  const paid=data.payments.reduce((sum,payment)=>sum+payment.amountCents,0);
  return {subtotal,discount,total,paid,balance:total-paid};
}

// Generatore condiviso da anteprima e download: producono lo stesso documento.
export function createRentalDocument(data:RentalDocumentData,settings:RentalDocumentSettings){
  const doc=new jsPDF({unit:'mm',format:'a4'});
  const isDemo=data.demo!==false;
  const daily=data.rentalKind!=='seasonal'&&data.rentalKind!=='legacy';
  const width=178, left=16, bottom=274;
  let y=17;
  function text(value:string,x:number,top:number,size=9,bold=false,color=ink,align:'left'|'right'='left'){
    doc.setFont('helvetica',bold?'bold':'normal');doc.setFontSize(size);doc.setTextColor(...color);doc.text(value,x,top,{align});
  }
  function space(height:number){if(y+height>bottom){doc.addPage();y=27;}}
  function section(title:string){space(13);doc.setDrawColor(206,187,235);doc.setLineWidth(.25);doc.line(left,y,194,y);y+=7;text(title.toUpperCase(),left,y,9,true,violet);y+=6;}
  function paragraph(value:string,size=9,x=left,maxWidth=width){
    doc.setFont('helvetica','normal');doc.setFontSize(size);
    const lines=doc.splitTextToSize(value,maxWidth) as string[];
    for(const line of lines){space(5);text(line,x,y,size);y+=4.5;}
  }
  const heading={title:'Scheda noleggio',number:data.number,subtitle:`Stato: ${data.statusLabel||'Registrato'}`,demo:isDemo,location:data.location};
  y=drawDocumentHeader(doc,settings,heading);
  autoTable(doc,{startY:y,theme:'plain',body:[
    ['SEDE',data.location,'TIPO',data.kind],['INIZIO',date(data.startsOn),'RICONSEGNA',date(data.endsOn)],
    ['CLIENTE',data.customer.name,'DURATA',`${data.days} ${data.days===1?'giorno':'giorni'}`],
    ['CELLULARE',data.customer.phone,'EMAIL',data.customer.email||'—'],['ALBERGO',data.customer.hotel||'—','',''],
  ],margin:{left,right:left,top:28,bottom:23},styles:{fontSize:8.5,cellPadding:1,textColor:ink},columnStyles:{0:{cellWidth:22,textColor:muted,fontSize:7.5},1:{cellWidth:67},2:{cellWidth:24,textColor:muted,fontSize:7.5},3:{cellWidth:65}}});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+7;
  if(data.notice){paragraph(data.notice,8);y+=5;}
  section('Materiale e prezzi');
  const head=['Codice','Materiale / misura','Formula',...(daily?['Al giorno']:[]),data.rentalKind==='legacy'?'Importo storico':'Importo'];
  const columns:Record<string,Partial<Styles>>=daily?{0:{cellWidth:29},1:{cellWidth:65},2:{cellWidth:39},3:{cellWidth:22,halign:'right' as const},4:{cellWidth:23,halign:'right' as const}}
    :{0:{cellWidth:29},1:{cellWidth:65},2:{cellWidth:51},3:{cellWidth:33,halign:'right' as const}};
  autoTable(doc,{startY:y,head:[head],body:data.items.map(item=>[
    item.code,`${item.material}\n${item.size}`,item.pack,...(daily?[item.included?'Incluso':euros(item.dailyCents)]:[]),item.included?'Incluso':euros(item.totalCents),
  ]),theme:'grid',margin:{left,right:left,top:28,bottom:23},styles:{fontSize:8,cellPadding:2,textColor:ink,lineColor:[223,214,238],lineWidth:.15},headStyles:{fillColor:violet,textColor:[255,255,255],fontSize:8},columnStyles:columns,rowPageBreak:'avoid'});
  y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
  const totals=rentalDocumentTotals(data);
  doc.setFont('helvetica','normal');doc.setFontSize(8);
  const paymentLines=data.payments.flatMap(payment=>doc.splitTextToSize(`${payment.date} · ${payment.method} · ${euros(payment.amountCents)}`,83) as string[]);
  const discountLines=!isDemo&&data.discountPercent>0?doc.splitTextToSize(data.discountName,83) as string[]:[];
  const noteLines=data.notes?['',...doc.splitTextToSize(`Note: ${data.notes}`,83) as string[]]:[];
  const allLines=[...paymentLines,...discountLines,...noteLines];
  const extended=allLines.length>12;
  const leftLines=extended?[`${data.payments.length} pagamenti registrati.`, 'Dettagli e note nelle sezioni seguenti.']:allLines;
  const panelHeight=Math.max(36,leftLines.length*4.5+10);
  space(panelHeight+6);
  const panelY=y;
  text('PAGAMENTI E NOTE',left,y,8,true,violet);
  leftLines.forEach((line,index)=>text(line,left,panelY+6+index*4.5,8));
  text('Subtotale',116,y,9);text(euros(totals.subtotal),194,y,9,false,ink,'right');y+=6;
  text(isDemo?`${data.discountName} (${data.discountPercent}%)`:`Sconto (${data.discountPercent}%)`,116,y,8);
  text(totals.discount===null?'Non indicato':`- ${euros(totals.discount)}`,194,y,9,false,ink,'right');y+=7;
  doc.setFillColor(246,242,252);doc.roundedRect(112,y-4,82,10,2,2,'F');text('TOTALE',116,y+2,9,true,violet);text(euros(totals.total),190,y+2,11,true,violet,'right');y+=13;
  text('Già pagato',116,y,9);text(euros(totals.paid),194,y,9,false,ink,'right');y+=6;
  text('Da saldare',116,y,9,true);text(euros(totals.balance),194,y,10,true,violet,'right');
  y=panelY+panelHeight+6;
  if(extended){
    if(data.payments.length){
      section('Pagamenti registrati');
      autoTable(doc,{startY:y,head:[['Data e ora','Metodo','Importo']],body:data.payments.map(payment=>[payment.date,payment.method,euros(payment.amountCents)]),
        margin:{left,right:left,top:28,bottom:23},theme:'grid',styles:{fontSize:8,cellPadding:2},headStyles:{fillColor:violet},rowPageBreak:'avoid'});
      y=(doc as jsPDF&{lastAutoTable:{finalY:number}}).lastAutoTable.finalY+8;
    }
    if(discountLines.length){section('Sconto applicato');paragraph(data.discountName,8);y+=4;}
    if(data.notes){section('Note');paragraph(data.notes,8);y+=4;}
  }
  section(isDemo?'Condizioni da definire':'Condizioni');paragraph((isDemo?settings.conditions:settings.conditions.replace(/^Testo dimostrativo:\s*/i,''))||'Condizioni da concordare con il proprietario.',8);y+=6;
  space(16);text('Firma cliente',left,y,8,false,muted);text('Operatore / negozio',120,y,8,false,muted);y+=15;doc.setDrawColor(172,158,196);doc.line(left,y,95,y);doc.line(120,y,194,y);
  drawDocumentFooter(doc,heading);
  return doc;
}
