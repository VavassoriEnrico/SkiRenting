export type ReportPeriod={mode:'all'}|{mode:'period';startsOn:string;endsOn:string};
function validDate(value:string){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(value)||Number(value.slice(0,4))<1)return false;
  const date=new Date(`${value}T00:00:00Z`);
  return Number.isFinite(date.getTime())&&date.toISOString().slice(0,10)===value;
}
export function validateReportPeriod(period:ReportPeriod){
  if(period.mode==='all')return;
  if(!validDate(period.startsOn)||!validDate(period.endsOn))throw new Error('Indica una data iniziale e una data finale valide.');
  if(period.endsOn<period.startsOn)throw new Error('La data finale deve essere uguale o successiva alla data iniziale.');
}
export const reportDate=(value:string)=>value.split('-').reverse().join('/');
export function reportPeriodLabel(period:ReportPeriod,allLabel='Tutto l’elenco'){return period.mode==='all'?allLabel:`Dal ${reportDate(period.startsOn)} al ${reportDate(period.endsOn)}`;}
