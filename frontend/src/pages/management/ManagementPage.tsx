import { ArrowUpRight, Archive, BadgePercent, Coins, Snowflake, Hotel, Settings2, FileText, ReceiptText } from 'lucide-react';
import { Link } from 'react-router-dom';

const sections=[
  {title:'Listini e convenzioni',cards:[
    {title:'Tariffe',description:'Prezzi giornalieri singoli e pack, per categoria e durata.',action:'Gestisci tariffe',href:'/management/tariffe',icon:Coins},
    {title:'Tariffe stagionali',description:'Prezzi dello stagionale e data comune di riconsegna.',action:'Gestisci stagionali',href:'/management/tariffe-stagionali',icon:Snowflake},
    {title:'Alberghi',description:'Alberghi convenzionati e percentuali di sconto.',action:'Gestisci alberghi',href:'/management/hotels',icon:Hotel},
    {title:'Promozioni',description:'Sconti per date singole, periodi e giorni della settimana.',action:'Gestisci promozioni',href:'/management/promozioni',icon:BadgePercent},
  ]},
  {title:'Documenti e archivio',cards:[
    {title:'Modello scheda noleggio',description:'Anteprima della scheda PDF con dati di prova.',action:'Vedi modello',href:'/management/modello-noleggio',icon:FileText},
    {title:'Modello ricevuta vendita',description:'Anteprima della ricevuta PDF con dati di prova.',action:'Vedi modello',href:'/management/modello-vendita',icon:ReceiptText},
    {title:'Articoli dismessi',description:'Consulta o riattiva il materiale di noleggio e vendita.',action:'Vedi articoli dismessi',href:'/management/articoli-dismessi',icon:Archive},
  ]},
];
export function ManagementPage(){
  return <div className="dashboard-page management-page management-home">
    <div className="dashboard-heading"><div><div className="page-heading"><span className="heading-icon"><Settings2 size={21} aria-hidden="true"/></span><h1>Gestione</h1></div><p className="page-description">Impostazioni condivise tra le sedi.</p></div></div>
    {sections.map(section=><section className="management-section" key={section.title} aria-label={section.title}><h2>{section.title}</h2><div className="management-grid">
      {section.cards.map(card=><Link className="management-card" to={card.href} key={card.href}><span className="management-card-icon"><card.icon size={23} aria-hidden="true"/></span><div className="management-card-copy"><h3>{card.title}</h3><p>{card.description}</p><span className="management-card-action">{card.action}<ArrowUpRight size={16} aria-hidden="true"/></span></div></Link>)}
    </div></section>)}
  </div>;
}
