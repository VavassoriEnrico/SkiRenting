import { cleanup,fireEvent,render,screen,waitFor,within } from '@testing-library/react';
import { afterEach,beforeEach,describe,expect,it,vi } from 'vitest';
import { RepairsPage } from './RepairsPage';

const mocks=vi.hoisted(()=>({get:vi.fn(),post:vi.fn(),auth:{session:{access_token:'token'},location:{id:'site-a',name:'Madesimo'}}}));
vi.mock('../../auth/AuthProvider',()=>({useAuth:()=>mocks.auth}));
vi.mock('../../lib/api',()=>({apiGet:mocks.get,apiPost:mocks.post}));
const repair={id:'repair',rental_inventory_id:'item',repair_type:'wax',sent_at:'2026-11-22T10:00:00Z',notes:'Lavoro',item:{id:'item',code:'+001',status:'maintenance',is_rentable:true,is_bookable:true,serial_number:null,notes:null,group:{id:'group',name:'Easy'},variant:{id:'variant',brand:'Marca',model:'Modello',year:null,category:{id:'ski',code:'ski',name:'Sci'},ski_details:{length_cm:164},snowboard_details:null,boot_details:null,helmet_details:null,pole_details:null,goggle_details:null,accessory_details:null}}};
beforeEach(()=>{HTMLDialogElement.prototype.showModal=vi.fn(function(this:HTMLDialogElement){this.setAttribute('open','');});mocks.get.mockReset().mockResolvedValue([repair]);mocks.post.mockReset().mockResolvedValue({id:'new'});mocks.auth.location={id:'site-a',name:'Madesimo'};});
afterEach(cleanup);
describe('Riparazioni operative',()=>{
  it('shows current-site jobs and searches by code or brand',async()=>{
    render(<RepairsPage/>);await screen.findByText('+001');
    expect(mocks.get).toHaveBeenCalledWith('/locations/site-a/repairs','token',expect.any(AbortSignal));
    fireEvent.change(screen.getByRole('searchbox'),{target:{value:'NONPRESENTE'}});
    expect(screen.queryByText('+001')).toBeNull();
    expect(screen.getByText('Nessuna riparazione corrisponde alla ricerca.')).toBeTruthy();
  });
  it('registers a repair by code and refreshes the list',async()=>{
    render(<RepairsPage/>);await screen.findByText('+001');
    fireEvent.click(screen.getByRole('button',{name:'Nuova riparazione'}));
    fireEvent.change(screen.getByLabelText('Codice materiale'),{target:{value:' +002 '}});
    fireEvent.change(screen.getByLabelText('Intervento'),{target:{value:'edges'}});
    fireEvent.click(screen.getByRole('button',{name:'Segna in riparazione'}));
    await screen.findByText('Articolo +002 segnato in riparazione.');
    expect(mocks.post).toHaveBeenCalledWith('/locations/site-a/repairs','token',{repair_id:expect.any(String),code:'+002',repair_type:'edges',notes:null},expect.any(AbortSignal));
    expect(screen.queryByLabelText('Codice materiale')).toBeNull();
    fireEvent.click(screen.getByRole('button',{name:'Nuova riparazione'}));
    expect((screen.getByLabelText('Codice materiale') as HTMLInputElement).value).toBe('');
  });
  it('keeps the request ID for retry and does not replace load errors with an empty list',async()=>{
    mocks.get.mockRejectedValueOnce(new Error('Errore elenco'));
    mocks.post.mockRejectedValueOnce(new Error('Errore salvataggio')).mockResolvedValueOnce({id:'new'});
    render(<RepairsPage/>);await screen.findByText('Errore elenco');
    expect(screen.queryByText('Nessuna riparazione da effettuare.')).toBeNull();
    fireEvent.click(screen.getByRole('button',{name:'Riprova riparazioni'}));await screen.findByText('+001');
    fireEvent.click(screen.getByRole('button',{name:'Nuova riparazione'}));
    fireEvent.change(screen.getByLabelText('Codice materiale'),{target:{value:'+002'}});
    fireEvent.click(screen.getByRole('button',{name:'Segna in riparazione'}));await screen.findByText('Errore salvataggio');
    fireEvent.click(screen.getByRole('button',{name:'Segna in riparazione'}));await screen.findByText('Articolo +002 segnato in riparazione.');
    expect(mocks.post.mock.calls[0][2].repair_id).toBe(mocks.post.mock.calls[1][2].repair_id);
  });
});


it('filters interventions with visible buttons and keeps the new repair form closed initially',async()=>{
  const other={...repair,id:'edges',rental_inventory_id:'second',repair_type:'edges',item:{...repair.item,id:'second',code:'S002'}};
  mocks.get.mockResolvedValue([repair,other]);
  render(<RepairsPage/>);await screen.findByText('+001');
  expect(screen.queryByLabelText('Codice materiale')).toBeNull();
  const filters=screen.getByRole('group',{name:'Tipo di intervento'});
  fireEvent.click(within(filters).getByRole('button',{name:'Lamine'}));
  expect(screen.queryByText('+001')).toBeNull();expect(screen.getByText('S002')).toBeTruthy();
  fireEvent.click(within(filters).getByRole('button',{name:'Tutti'}));expect(screen.getByText('+001')).toBeTruthy();
});

it('completes a repair directly, removes only that job and leaves the other repairs visible',async()=>{
  const other={...repair,id:'second-repair',rental_inventory_id:'second',item:{...repair.item,id:'second',code:'S002'}};
  mocks.get.mockResolvedValue([repair,other]);
  mocks.post.mockResolvedValue({...repair.item,status:'active',open_repair:null});
  render(<RepairsPage/>);await screen.findByText('+001');
  fireEvent.click(screen.getByRole('button',{name:'Segna riparato +001'}));
  const dialog=screen.getByRole('dialog',{name:'Segna articolo riparato'});
  expect(within(dialog).queryByText(/aggiunto al noleggio/)).toBeNull();
  fireEvent.click(within(dialog).getByRole('button',{name:'Conferma riparazione'}));
  await screen.findByText('Articolo +001 riparato e nuovamente disponibile.');
  expect(screen.queryByRole('button',{name:'Segna riparato +001'})).toBeNull();
  expect(screen.getByRole('button',{name:'Segna riparato S002'})).toBeTruthy();
  expect(mocks.post).toHaveBeenCalledWith('/locations/site-a/repairs/repair/complete','token',{rental_inventory_id:'item'},expect.any(AbortSignal));
});

it('keeps the repair visible after an uncertain completion and retries the same repair',async()=>{
  mocks.post.mockRejectedValueOnce(new Error('Connessione interrotta')).mockResolvedValueOnce({...repair.item,status:'active'});
  render(<RepairsPage/>);await screen.findByText('+001');
  fireEvent.click(screen.getByRole('button',{name:'Segna riparato +001'}));
  fireEvent.click(screen.getByRole('button',{name:'Conferma riparazione'}));
  await screen.findByRole('alert');
  expect(screen.getByRole('button',{name:'Segna riparato +001'})).toBeTruthy();
  fireEvent.click(screen.getByRole('button',{name:'Conferma riparazione'}));
  await screen.findByText('Articolo +001 riparato e nuovamente disponibile.');
  expect(mocks.post.mock.calls[1][0]).toBe(mocks.post.mock.calls[0][0]);
  expect(mocks.post.mock.calls[1][2]).toEqual(mocks.post.mock.calls[0][2]);
});

it('opens the material usage and repairs counters from the repair list',async()=>{
  mocks.get.mockImplementation((path:string)=>Promise.resolve(path.endsWith('/repairs')?[repair]:{item:repair.item,statistics:{rental_count:12,repair_count:2,rentals_since_last_repair:3,last_repair_at:'2026-11-01T10:00:00Z'}}));
  render(<RepairsPage/>);await screen.findByText('+001');
  fireEvent.click(screen.getByRole('button',{name:'Vedi articolo +001'}));
  const dialog=screen.getByRole('dialog',{name:'Scheda esemplare +001'});
  await waitFor(()=>expect(within(dialog).getByText('12')).toBeTruthy());
  expect(within(dialog).getByText('Riparazioni concluse')).toBeTruthy();
  expect(within(dialog).getByText('Noleggi dall’ultima riparazione')).toBeTruthy();
});

const returnRequired=()=>Object.assign(new Error('Conferma rientro'),{status:409,details:{code:'repair_return_required',booking_id:'booking-current'}});
async function requestRepairWhileRented(){
  render(<RepairsPage/>);await screen.findByText('+001');
  fireEvent.click(screen.getByRole('button',{name:'Nuova riparazione'}));
  fireEvent.change(screen.getByLabelText('Codice materiale'),{target:{value:'S002'}});
  fireEvent.click(screen.getByRole('button',{name:'Segna in riparazione'}));
  return screen.findByRole('dialog',{name:'Articolo attualmente noleggiato'});
}
it('asks before returning a rented article and makes no second request when cancelled',async()=>{
  mocks.post.mockRejectedValueOnce(returnRequired());
  const dialog=await requestRepairWhileRented();
  expect(within(dialog).getByText("L'articolo è attualmente noleggiato, vuoi farlo rientrare per mandarlo in riparazione?")).toBeTruthy();
  expect(screen.getByLabelText('Codice materiale').matches(':disabled')).toBe(true);
  fireEvent.click(within(dialog).getByRole('button',{name:'Annulla'}));
  expect(mocks.post).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole('dialog')).toBeNull();
  expect((screen.getByLabelText('Codice materiale') as HTMLInputElement).value).toBe('S002');
});
it('confirms return and repair using the same request and the exact booking from the warning',async()=>{
  mocks.post.mockRejectedValueOnce(returnRequired()).mockResolvedValueOnce({id:'created'});
  const dialog=await requestRepairWhileRented();
  const draft=mocks.post.mock.calls[0][2];
  fireEvent.click(within(dialog).getByRole('button',{name:'Fai rientrare e manda in riparazione'}));
  await screen.findByText('Articolo S002 rientrato e segnato in riparazione.');
  expect(mocks.post.mock.calls[1][2]).toEqual({...draft,return_booking_id:'booking-current'});
  expect(screen.queryByRole('dialog')).toBeNull();
});
it('retries an uncertain combined operation without changing the request or booking',async()=>{
  mocks.post.mockRejectedValueOnce(returnRequired()).mockRejectedValueOnce(new Error('Connessione interrotta')).mockResolvedValueOnce({id:'created'});
  const dialog=await requestRepairWhileRented();
  fireEvent.click(within(dialog).getByRole('button',{name:'Fai rientrare e manda in riparazione'}));
  await within(dialog).findByRole('alert');
  fireEvent.click(within(dialog).getByRole('button',{name:'Fai rientrare e manda in riparazione'}));
  await screen.findByText('Articolo S002 rientrato e segnato in riparazione.');
  expect(mocks.post.mock.calls[2][2]).toEqual(mocks.post.mock.calls[1][2]);
});
