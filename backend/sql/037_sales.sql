-- Dopo 036: vendite per quantità, storico immutabile e conferma atomica.
begin;
create table if not exists public.sales (
  id uuid primary key,
  sale_number bigint generated always as identity unique not null,
  customer_id uuid not null references public.customers(id) on delete restrict,
  location_id uuid not null references public.locations(id) on delete restrict,
  customer_snapshot jsonb not null,
  total numeric(18,2) not null check (total>=0),
  payment_method text not null check (length(btrim(payment_method)) between 1 and 100),
  notes text check (length(notes)<=5000),
  created_by uuid not null references public.operator_profiles(id) on delete restrict,
  created_at timestamptz not null default now(),
  request_data jsonb not null,
  deleted_at timestamptz,
  deleted_by uuid references public.operator_profiles(id) on delete restrict
);
alter table public.sales
  add column if not exists deleted_at timestamptz,
  add column if not exists deleted_by uuid references public.operator_profiles(id) on delete restrict;
create table if not exists public.sale_items (
  id uuid primary key default gen_random_uuid(),
  sale_id uuid not null references public.sales(id) on delete restrict,
  inventory_id uuid not null references public.sale_inventory(id) on delete restrict,
  variant_id uuid not null references public.material_variants(id) on delete restrict,
  quantity integer not null check (quantity between 1 and 1000000),
  unit_price numeric(12,2) not null check (unit_price>=0),
  total numeric(18,2) not null check (total=quantity*unit_price),
  material_snapshot jsonb not null,
  unique(sale_id,inventory_id)
);
create index if not exists sales_location_date_idx on public.sales(location_id,created_at desc,id);
create index if not exists sales_customer_idx on public.sales(customer_id);
alter table public.sales enable row level security;
alter table public.sale_items enable row level security;
grant select on public.sales, public.sale_items to authenticated;
drop policy if exists sales_location_read on public.sales;
create policy sales_location_read on public.sales for select to authenticated using (
 exists(select 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=(select auth.uid()) and ol.location_id=sales.location_id));
drop policy if exists sale_items_location_read on public.sale_items;
create policy sale_items_location_read on public.sale_items for select to authenticated using (
 exists(select 1 from public.sales s where s.id=sale_items.sale_id));

create or replace function public.skirenting_confirm_sale(p_location_id uuid,p_sale_id uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
#variable_conflict use_variable
declare
 stored public.sales%rowtype; customer public.customers%rowtype;
 stock public.sale_inventory%rowtype; line jsonb; snapshot jsonb;
 quantity integer; unit_price numeric; total numeric:=0; expected numeric;
 method text; result jsonb;
begin
 if auth.uid() is null then raise exception 'Accesso richiesto.' using errcode='42501'; end if;
 perform 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=auth.uid() and ol.location_id=p_location_id for key share of p,ol;
 if not found then raise exception 'Sede non autorizzata.' using errcode='42501'; end if;
 if p_sale_id is null or jsonb_typeof(p_data) is distinct from 'object' then
  raise exception 'Dati vendita mancanti.' using errcode='22023'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_sale_id::text,0));
 select * into stored from public.sales where id=p_sale_id;
 if found then
  if stored.location_id<>p_location_id or stored.created_by<>auth.uid() then
   raise exception 'Vendita non accessibile.' using errcode='42501'; end if;
  if stored.request_data<>p_data then raise exception 'Identificativo già usato con altri dati.' using errcode='23505'; end if;
 else
  if jsonb_typeof(p_data->'items') is distinct from 'array'
     or jsonb_array_length(p_data->'items') not between 1 and 100 then
   raise exception 'Inserire da 1 a 100 articoli.' using errcode='22023'; end if;
  if (select count(distinct x->>'inventory_id') from jsonb_array_elements(p_data->'items') x)
      <>jsonb_array_length(p_data->'items') then
   raise exception 'Articoli duplicati: modificare la quantità.' using errcode='22023'; end if;
  select * into customer from public.customers c where c.id=(p_data->>'customer_id')::uuid and c.deleted_at is null for share;
  if not found then raise exception 'Cliente non disponibile.' using errcode='P0002'; end if;
  if nullif(btrim(customer.phone),'') is null then raise exception 'Inserisci il cellulare del cliente.' using errcode='22023'; end if;
  method:=btrim(p_data->>'payment_method'); expected:=(p_data->>'expected_total')::numeric;
  if coalesce(length(method),0) not between 1 and 100 or expected is null or expected<0 or expected>9999999999999999.99
     or expected<>round(expected,2) or length(coalesce(p_data->>'notes',''))>5000 then
   raise exception 'Controllare pagamento e totale.' using errcode='22023'; end if;
  -- Ordine stabile dei lock: due casse non possono vendere la stessa disponibilità.
  for line in select x from jsonb_array_elements(p_data->'items') x order by (x->>'inventory_id')::uuid loop
   select * into stock from public.sale_inventory s where s.id=(line->>'inventory_id')::uuid
      and s.location_id=p_location_id and s.deleted_at is null for update;
   if not found then raise exception 'Articolo non disponibile nella sede.' using errcode='P0002'; end if;
   if coalesce(line->>'quantity','') !~ '^[0-9]+$' then raise exception 'Quantità intera richiesta.' using errcode='22023'; end if;
   quantity:=(line->>'quantity')::integer;
   if quantity not between 1 and 1000000 then raise exception 'Quantità non valida.' using errcode='22023'; end if;
   if stock.quantity<quantity then raise exception 'Quantità disponibile insufficiente. Aggiorna gli articoli.' using errcode='P0001'; end if;
   unit_price:=(line->>'expected_unit_price')::numeric;
   if stock.price is null or unit_price is null or stock.price<>unit_price then
    raise exception 'Prezzo modificato o mancante. Aggiorna gli articoli.' using errcode='P0001'; end if;
   total:=total+quantity*stock.price;
  end loop;
  if total<>expected then raise exception 'Totale modificato. Controlla il riepilogo.' using errcode='P0001'; end if;
  insert into public.sales(id,customer_id,location_id,customer_snapshot,total,payment_method,notes,created_by,request_data)
   values(p_sale_id,customer.id,p_location_id,jsonb_build_object('first_name',customer.first_name,'last_name',customer.last_name,
   'email',customer.email,'phone',customer.phone),total,method,nullif(btrim(p_data->>'notes'),''),auth.uid(),p_data);
  for line in select x from jsonb_array_elements(p_data->'items') x loop
   select * into stock from public.sale_inventory s where s.id=(line->>'inventory_id')::uuid;
   quantity:=(line->>'quantity')::integer;
   select jsonb_build_object('category_id',c.id,'category',c.name,'brand',v.brand,'model',v.model,'year',v.year,
     'details',coalesce((select to_jsonb(d)-'variant_id' from public.ski_details d where d.variant_id=v.id),
       (select to_jsonb(d)-'variant_id' from public.snowboard_details d where d.variant_id=v.id),
       (select to_jsonb(d)-'variant_id' from public.boot_details d where d.variant_id=v.id),
       (select to_jsonb(d)-'variant_id' from public.helmet_details d where d.variant_id=v.id),
       (select to_jsonb(d)-'variant_id' from public.pole_details d where d.variant_id=v.id),
       (select to_jsonb(d)-'variant_id' from public.goggle_details d where d.variant_id=v.id),
       (select to_jsonb(d)-'variant_id' from public.accessory_details d where d.variant_id=v.id),'{}'::jsonb),
     'category_label',(select d.category_label from public.sale_variant_details d where d.variant_id=v.id))
     into snapshot from public.material_variants v join public.material_categories c on c.id=v.category_id where v.id=stock.variant_id;
   insert into public.sale_items(sale_id,inventory_id,variant_id,quantity,unit_price,total,material_snapshot)
     values(p_sale_id,stock.id,stock.variant_id,quantity,stock.price,quantity*stock.price,snapshot);
   update public.sale_inventory set quantity=sale_inventory.quantity-quantity where id=stock.id;
  end loop;
 end if;
 select (to_jsonb(s)-'request_data') || jsonb_build_object('items',
  (select jsonb_agg(to_jsonb(i) order by i.id) from public.sale_items i where i.sale_id=s.id))
  into result from public.sales s where s.id=p_sale_id;
 return result;
end $$;
revoke all on function public.skirenting_confirm_sale(uuid,uuid,jsonb) from public,anon;
grant execute on function public.skirenting_confirm_sale(uuid,uuid,jsonb) to authenticated;
-- Eliminare annulla la vendita e ripristina le quantità una sola volta.
create or replace function public.skirenting_delete_sale(p_location_id uuid,p_sale_id uuid)
returns void language plpgsql security definer set search_path='' as $$
declare stored public.sales%rowtype; line record;
begin
 if auth.uid() is null then raise exception 'Accesso richiesto.' using errcode='42501'; end if;
 perform 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=auth.uid() and ol.location_id=p_location_id for key share of p,ol;
 if not found then raise exception 'Sede non autorizzata.' using errcode='42501'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_sale_id::text,0));
 select * into stored from public.sales where id=p_sale_id and location_id=p_location_id for update;
 if not found then raise exception 'Vendita non trovata.' using errcode='P0002'; end if;
 if stored.deleted_at is not null then return; end if;
 for line in select * from public.sale_items where sale_id=p_sale_id order by inventory_id loop
  perform 1 from public.sale_inventory where id=line.inventory_id and location_id=p_location_id for update;
  if not found then raise exception 'Magazzino della vendita non disponibile.' using errcode='P0002'; end if;
  -- Una giacenza archiviata riparte dai soli pezzi restituiti dalla vendita annullata.
  update public.sale_inventory set quantity=(case when deleted_at is null then quantity else 0 end)+line.quantity,
   deleted_at=null,deleted_by=null where id=line.inventory_id;
 end loop;
 update public.sales set deleted_at=now(),deleted_by=auth.uid() where id=p_sale_id;
end $$;
revoke all on function public.skirenting_delete_sale(uuid,uuid) from public,anon;
grant execute on function public.skirenting_delete_sale(uuid,uuid) to authenticated;
notify pgrst,'reload schema';
commit;
