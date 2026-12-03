import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { RentalQuoteTable } from './RentalQuoteTable';
import type { RentalQuote } from './RentalRecapSection';
import type { RentalItem } from '../inventory/rental-inventory';

const equipment: RentalItem[] = ['ski-a','ski-b','boots-a','boots-b','poles'].map((id,index) => ({
  id, code:id==='poles'?'1':id, serial_number:null, status:'active', is_rentable:true, is_bookable:true, notes:null,
  group:{id:'group',name:'Gruppo'},
  variant:{id:`v-${id}`,brand:'Marca',model:id,year:null,
    category:{id:`category-${index}`,code:id.startsWith('ski')?'ski':id.startsWith('boots')?'ski_boots':'poles',name:id},
    ski_details:null,snowboard_details:null,boot_details:null,helmet_details:null,pole_details:null,goggle_details:null,accessory_details:null},
}));
function line(id:string,pricing:string,main:string|null=null,key=id): RentalQuote['items'][number] {
  return {inventory_id:id,line_key:key,code:id==='poles'?'1':id,brand:'Marca',model:id,group_name:'Gruppo',
    price_mode:pricing,pack_main_id:main,daily_price:pricing==='included'?'0':'25',amount:pricing==='included'?'0':'25'};
}
const quote: RentalQuote = {starts_on:'2026-12-03',ends_on:'2026-12-03',days:1,hotel:null,discount_percent:'0',
  subtotal:'50',discount_amount:'0',total:'50',missing_rate_codes:[],items:[
    line('ski-a','pack','ski-a'),line('boots-a','included','ski-a'),line('ski-b','pack','ski-b'),
    line('boots-b','included','ski-b'),line('poles','included',null,'poles:1'),line('poles','included',null,'poles:2'),
  ]};
afterEach(cleanup);

it('allows removal from the only material table before prices or customer details are ready', () => {
  const remove=vi.fn();
  render(<RentalQuoteTable quote={null} equipment={[equipment[0],{...equipment[4],is_generic:true,quantity:2}]} standaloneLineKeys={[]} onRemove={remove}/>);
  expect(screen.getAllByRole('table')).toHaveLength(1);
  expect(screen.getByRole('rowgroup',{name:'Articoli selezionati'})).toBeTruthy();
  expect(screen.getAllByText('Da calcolare')).toHaveLength(3);
  expect(screen.getAllByRole('button',{name:'Rimuovi 1'})).toHaveLength(2);
  fireEvent.click(screen.getAllByRole('button',{name:'Rimuovi 1'})[0]);
  expect(remove).toHaveBeenLastCalledWith('poles');
  fireEvent.click(screen.getByRole('button',{name:'Rimuovi ski-a'}));
  expect(remove).toHaveBeenLastCalledWith('ski-a');
});

it('keeps prices and packs beside removal actions and locks them during confirmation', () => {
  const remove=vi.fn();
  const view=render(<RentalQuoteTable quote={quote} equipment={equipment} standaloneLineKeys={[]} onRemove={remove}/>);
  const pack=within(screen.getByRole('rowgroup',{name:'Pack 1'}));
  fireEvent.click(pack.getByRole('button',{name:'Rimuovi boots-a'}));
  expect(remove).toHaveBeenLastCalledWith('boots-a');
  view.rerender(<RentalQuoteTable quote={quote} equipment={equipment} standaloneLineKeys={[]} onRemove={remove} disabled/>);
  expect((screen.getByRole('button',{name:'Rimuovi ski-a'}) as HTMLButtonElement).disabled).toBe(true);
});

it('keeps the two packs separate and their free poles beside the correct skis', () => {
  render(<RentalQuoteTable quote={quote} equipment={equipment} standaloneLineKeys={[]} onPackChange={vi.fn()}/>);
  const first=within(screen.getByRole('rowgroup',{name:'Pack 1'}));
  const second=within(screen.getByRole('rowgroup',{name:'Pack 2'}));
  expect(first.getByRole('button',{name:'Sciogli pack 1'})).toBeTruthy();
  expect(first.getByText('boots-a',{selector:'th'})).toBeTruthy();
  expect(first.queryByText('boots-b',{selector:'th'})).toBeNull();
  expect(first.getByText('Gratuiti con gli sci')).toBeTruthy();
  expect(second.getByText('Gratuiti con gli sci')).toBeTruthy();
  expect(screen.queryByRole('rowgroup',{name:'Articoli singoli'})).toBeNull();
  const rows=screen.getAllByRole('row').filter(row=>row.querySelector('th[scope="row"]'));
  expect(rows.map(row=>row.querySelector('th')!.textContent)).toEqual(['ski-a','1','boots-a','ski-b','1','boots-b']);
});

it('dissolves both members of one pack without changing other exclusions or the free poles', () => {
  const changed=vi.fn();
  render(<RentalQuoteTable quote={quote} equipment={equipment} standaloneLineKeys={['another-unit']} onPackChange={changed}/>);
  fireEvent.click(screen.getByRole('button',{name:'Sciogli pack 1'}));
  expect(changed).toHaveBeenLastCalledWith(['another-unit','ski-a','boots-a']);
  fireEvent.click(screen.getByRole('button',{name:'Riunisci in pack'}));
  expect(changed).toHaveBeenLastCalledWith([]);
});

it('shows skis and free poles as singles, keeps duplicate pole rows, and disables actions during confirmation', () => {
  const singles={...quote,items:[line('ski-a','single'),line('poles','included',null,'poles:1'),line('poles','single',null,'poles:2')]};
  render(<RentalQuoteTable quote={singles} equipment={equipment.slice(0,1).concat(equipment.slice(-1))} seasonal standaloneLineKeys={['ski-a']} onPackChange={vi.fn()} disabled/>);
  expect(screen.queryByText('Pack 1')).toBeNull();
  expect(screen.getByRole('rowgroup',{name:'Articoli singoli'})).toBeTruthy();
  expect(screen.getByText('Gratuiti con gli sci')).toBeTruthy();
  expect(screen.getAllByRole('rowheader',{name:'1'})).toHaveLength(2);
  expect((screen.getByRole('button',{name:'Riunisci in pack'}) as HTMLButtonElement).disabled).toBe(true);
});
