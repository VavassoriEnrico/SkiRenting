import type { jsPDF } from 'jspdf';
import type { RentalDocumentSettings } from './rental-document-demo';
import { rentalDocumentLogo, rentalDocumentLogoRatio } from './rental-document-logo';

export const documentColors = { violet: [112,65,182] as [number,number,number], ink: [35,42,58] as [number,number,number], muted: [100,109,128] as [number,number,number] };
type Heading = { title:string; number:string; subtitle:string; demo:boolean; location:string };
function text(doc:jsPDF,value:string,x:number,y:number,size:number,bold=false,color=documentColors.ink,align:'left'|'right'='left'){
  doc.setFont('helvetica',bold?'bold':'normal');doc.setFontSize(size);doc.setTextColor(...color);doc.text(value,x,y,{align});
}
export function drawDocumentHeader(doc:jsPDF,settings:RentalDocumentSettings,heading:Heading){
  const {violet}=documentColors;
  doc.setFillColor(...violet);doc.rect(0,0,210,4,'F');
  doc.addImage(rentalDocumentLogo,'WEBP',16,10,30*rentalDocumentLogoRatio,30,'powder-logo');
  let y=17;
  doc.setFont('helvetica','bold');doc.setFontSize(18);
  for(const line of doc.splitTextToSize(settings.businessName||'Powder Ski Rent',150) as string[]){text(doc,line,44,y,18,true,violet);y+=8;}
  for(const value of [settings.businessAddress,settings.businessContacts]){
    doc.setFont('helvetica','normal');doc.setFontSize(8);
    for(const line of doc.splitTextToSize(value,150) as string[]){text(doc,line,44,y,8);y+=4.5;}
  }
  y=Math.max(y+5,48);
  text(doc,heading.title,16,y,20,true);doc.setFontSize(12);
  if(doc.getTextWidth(heading.number)>60){
    y+=8;doc.setFontSize(10);
    for(const line of doc.splitTextToSize(`N. ${heading.number}`,178) as string[]){text(doc,line,16,y,10);y+=4.5;}
  }else{text(doc,heading.number,194,y,12,true,violet,'right');y+=8;}
  text(doc,heading.demo?'FACSIMILE · DATI DI PROVA':heading.subtitle,16,y,8,true,violet);
  return y+6;
}
export function drawDocumentFooter(doc:jsPDF,heading:Heading){
  const pages=doc.getNumberOfPages(),{violet,muted}=documentColors;
  for(let page=1;page<=pages;page++){
    doc.setPage(page);
    if(page>1){
      text(doc,heading.number?`${heading.title} · ${heading.number}`:heading.title,16,17,9,true,violet);
      text(doc,heading.demo?'FACSIMILE · DATI DI PROVA':heading.subtitle,16,22,7,false,muted);
    }
    doc.setDrawColor(222,212,237);doc.line(16,282,194,282);
    text(doc,heading.demo?'Bozza da concordare con il proprietario · Dati dimostrativi':`${heading.title} · ${heading.location}`,16,288,7,false,muted);
    text(doc,`${page} / ${pages}`,183,288,8,false,muted);
  }
}
