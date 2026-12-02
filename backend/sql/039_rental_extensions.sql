-- Dopo 038: proroga dei noleggi giornalieri senza rientri, con anteprima e audit.
begin;
create table if not exists public.rental_extensions (
 id uuid primary key,
 booking_id uuid not null references public.rental_bookings(id) on delete restrict,
 location_id uuid not null references public.locations(id) on delete restrict,
 created_by uuid not null references public.operator_profiles(id) on delete restrict,
 created_at timestamptz not null default now(),
 previous_ends_on date not null,
 ends_on date not null check (ends_on>previous_ends_on and isfinite(ends_on)),
 request_data jsonb not null,
 quote_snapshot jsonb not null,
 previous_items jsonb not null
);
create index if not exists rental_extensions_booking_idx on public.rental_extensions(booking_id,created_at);
alter table public.rental_extensions enable row level security;
grant select on public.rental_extensions to authenticated;
drop policy if exists rental_extensions_location_read on public.rental_extensions;
create policy rental_extensions_location_read on public.rental_extensions for select to authenticated using (
 exists(select 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=(select auth.uid()) and ol.location_id=rental_extensions.location_id));

create or replace function public.skirenting_rental_extension_quote(p_location_id uuid,p_booking_id uuid,p_ends_on date)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
 booking public.rental_bookings%rowtype; entry record; days integer; old_days integer;
 price numeric; line_amount numeric; subtotal numeric:=0; old_subtotal numeric; old_total numeric;
 discount numeric; total numeric; paid numeric; price_column text; rate_column text;
 lines jsonb:='[]'::jsonb; result jsonb; item_version jsonb; discount_note text:=null;
begin
 perform 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=auth.uid() and ol.location_id=p_location_id for key share of p,ol;
 if not found then raise exception 'Sede non autorizzata.' using errcode='42501'; end if;
 -- Stesso ordine di lock di conferme, rientri e cancellazioni.
 perform i.id from public.rental_inventory i where i.id in (
  select bi.rental_inventory_id from public.rental_booking_items bi join public.rental_bookings b on b.id=bi.booking_id
  where b.id=p_booking_id and b.location_id=p_location_id) order by i.id for update;
 select * into booking from public.rental_bookings where id=p_booking_id and location_id=p_location_id for update;
 if not found then raise exception 'Noleggio non trovato in questa sede.' using errcode='P0002'; end if;
 if booking.deleted_at is not null or booking.is_legacy or booking.rental_kind<>'daily'
   or booking.status not in ('confirmed','preparing','active') then
  raise exception 'La proroga è disponibile solo per i noleggi giornalieri ancora aperti.'; end if;
 if p_ends_on is null or not isfinite(p_ends_on) or p_ends_on<=booking.ends_on then
  raise exception 'Scegli una data di riconsegna successiva a quella attuale.' using errcode='22023'; end if;
 perform 1 from public.rental_booking_items where booking_id=p_booking_id order by id for update;
 if not found or exists(select 1 from public.rental_booking_items where booking_id=p_booking_id and returned_at is not null) then
  raise exception 'La proroga dell’intero noleggio richiede che nessun articolo sia già rientrato.'; end if;
 perform 1 from public.rental_inventory i join public.material_groups g on g.id=i.group_id
   join public.material_variants v on v.id=i.variant_id where i.id in (
   select rental_inventory_id from public.rental_booking_items where booking_id=p_booking_id) order by i.id for share of g,v;
 if exists(select 1 from public.rental_booking_items bi left join public.rental_inventory i on i.id=bi.rental_inventory_id
   left join public.material_groups g on g.id=i.group_id left join public.material_variants v on v.id=i.variant_id
   where bi.booking_id=p_booking_id and (i.id is null or i.deleted_at is not null or i.status<>'active'
     or not i.is_rentable or not i.is_bookable or not g.is_active or not v.is_active
     or (not i.is_generic and i.location_id<>p_location_id))) then
  raise exception 'Uno o più articoli non sono più abilitati al noleggio nella sede.'; end if;
 if exists(select 1 from public.rental_booking_items other_line
   join public.rental_bookings other_booking on other_booking.id=other_line.booking_id
   join public.rental_inventory physical on physical.id=other_line.rental_inventory_id
   where other_line.booking_id<>p_booking_id and other_line.returned_at is null and not physical.is_generic
     and other_line.rental_inventory_id in (select rental_inventory_id from public.rental_booking_items where booking_id=p_booking_id)
     and other_booking.deleted_at is null and not other_booking.is_legacy
     and other_booking.status in ('confirmed','preparing','active')
     and (other_line.delivered_at is not null or other_booking.status='active'
       or (other_booking.starts_on<=p_ends_on and other_booking.ends_on>=booking.starts_on))) then
  raise exception 'Uno o più articoli sono già assegnati o non disponibili nei giorni della proroga.'; end if;
 days:=p_ends_on-booking.starts_on+1;old_days:=booking.ends_on-booking.starts_on+1;
 -- Il pack già assegnato rimane invariato. Si applica la fascia della nuova durata.
 price_column:=case when days<7 then days::text||'_days' else '7_plus_days' end;
 perform g.id from public.material_groups g where g.id in (
  select i.group_id from public.rental_inventory i join public.rental_booking_items bi on bi.rental_inventory_id=i.id where bi.booking_id=p_booking_id)
  order by g.id for share;
 perform r.id from public.rental_rates r where r.group_id in (
  select i.group_id from public.rental_inventory i join public.rental_booking_items bi on bi.rental_inventory_id=i.id where bi.booking_id=p_booking_id)
  order by r.group_id for share;
 for entry in select bi.*,i.group_id from public.rental_booking_items bi
   join public.rental_inventory i on i.id=bi.rental_inventory_id where bi.booking_id=p_booking_id order by bi.id loop
  if entry.seasonal_pricing='included' then price:=0;
  else
   rate_column:=(case when entry.seasonal_pricing='pack' then 'pack_price_' else 'daily_price_' end)||price_column;
   select (to_jsonb(r)->>rate_column)::numeric into price from public.rental_rates r where r.group_id=entry.group_id;
   if price is null then raise exception 'Tariffa della nuova durata non impostata per il codice %.',entry.code_snapshot; end if;
  end if;
  line_amount:=price*days;
  if price<0 or price>9999999999.99 or line_amount<0 or line_amount>9999999999.99 then
   raise exception 'Importo della proroga fuori limite.' using errcode='22003'; end if;
  subtotal:=subtotal+line_amount;
  lines:=lines||jsonb_build_array(jsonb_build_object('id',entry.id,'code',entry.code_snapshot,
    'brand',entry.brand_snapshot,'model',entry.model_snapshot,'price_mode',coalesce(entry.seasonal_pricing,'single'),
    'pack_main_id',entry.seasonal_pack_main_id,'old_daily_price',entry.daily_price,'daily_price',price,'old_amount',entry.amount,'amount',line_amount));
 end loop;
 discount:=booking.discount_percent;
 -- La promozione di una giornata non può passare a un noleggio di più giorni.
 -- In quel caso torna applicabile soltanto l'eventuale sconto albergo.
 if booking.promotion_id is not null then
  select h.discount into discount from public.hotels h where h.id=booking.hotel_id and h.is_active for share;
  discount:=coalesce(discount,0);
  discount_note:='La promozione di una giornata non si applica alla nuova durata.';
 end if;
 select sum(amount) into old_subtotal from public.rental_booking_items where booking_id=p_booking_id;
 select coalesce(sum(amount),0) into paid from public.rental_payments where booking_id=p_booking_id;
 old_total:=round(old_subtotal*(100-booking.discount_percent)/100,2);
 total:=round(subtotal*(100-discount)/100,2);
 if total>9999999999.99 then raise exception 'Importo complessivo fuori limite.' using errcode='22003'; end if;
 if total<paid then raise exception 'Il nuovo totale è inferiore a quanto già pagato. Occorre gestire il credito prima della proroga.'; end if;
 select jsonb_agg(jsonb_build_object('id',id,'updated_at',updated_at) order by id) into item_version from public.rental_booking_items where booking_id=p_booking_id;
 result:=jsonb_build_object('booking_id',p_booking_id,'starts_on',booking.starts_on,'previous_ends_on',booking.ends_on,
   'ends_on',p_ends_on,'previous_days',old_days,'days',days,'previous_total',old_total,'subtotal',subtotal,
   'discount_percent',discount,'discount_note',discount_note,'total',total,'difference',total-old_total,
   'paid_amount',paid,'balance',total-paid,'items',lines,'booking_updated_at',booking.updated_at,'item_versions',item_version);
 return (result-'booking_updated_at'-'item_versions')||jsonb_build_object('quote_hash',pg_catalog.md5(result::text));
end $$;
revoke all on function public.skirenting_rental_extension_quote(uuid,uuid,date) from public,anon;
grant execute on function public.skirenting_rental_extension_quote(uuid,uuid,date) to authenticated;

create or replace function public.skirenting_confirm_rental_extension(p_location_id uuid,p_booking_id uuid,p_request_id uuid,p_data jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare previous public.rental_extensions%rowtype; quote jsonb; line jsonb; old_items jsonb;
begin
 perform 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=auth.uid() and ol.location_id=p_location_id for key share of p,ol;
 if not found then raise exception 'Sede non autorizzata.' using errcode='42501'; end if;
 if p_request_id is null or jsonb_typeof(p_data) is distinct from 'object' then
  raise exception 'Richiesta incompleta.' using errcode='22023'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('rental-extension:'||p_request_id::text,0));
 select * into previous from public.rental_extensions where id=p_request_id;
 if found then
  if previous.booking_id<>p_booking_id or previous.location_id<>p_location_id or previous.created_by<>auth.uid()
    or previous.request_data<>p_data then raise exception 'Identificativo proroga già usato con dati diversi.'; end if;
  return jsonb_build_object('booking_id',p_booking_id);
 end if;
 quote:=public.skirenting_rental_extension_quote(p_location_id,p_booking_id,(p_data->>'ends_on')::date);
 if p_data->>'quote_hash' is distinct from quote->>'quote_hash'
   or (p_data->>'previous_ends_on')::date is distinct from (quote->>'previous_ends_on')::date then
  raise exception 'Il noleggio, il pagamento o il listino sono cambiati. Ricalcola la proroga prima di confermare.'; end if;
 select jsonb_agg(to_jsonb(bi) order by bi.id) into old_items from public.rental_booking_items bi where bi.booking_id=p_booking_id;
 for line in select value from jsonb_array_elements(quote->'items') loop
  update public.rental_booking_items set daily_price=(line->>'daily_price')::numeric,amount=(line->>'amount')::numeric
   where id=(line->>'id')::uuid and booking_id=p_booking_id;
 end loop;
 update public.rental_bookings set ends_on=(quote->>'ends_on')::date,discount_percent=(quote->>'discount_percent')::numeric,
   promotion_id=null,promotion_name=null where id=p_booking_id;
 insert into public.rental_extensions(id,booking_id,location_id,created_by,previous_ends_on,ends_on,request_data,quote_snapshot,previous_items)
  values(p_request_id,p_booking_id,p_location_id,auth.uid(),(quote->>'previous_ends_on')::date,(quote->>'ends_on')::date,p_data,quote,old_items);
 return jsonb_build_object('booking_id',p_booking_id);
end $$;
revoke all on function public.skirenting_confirm_rental_extension(uuid,uuid,uuid,jsonb) from public,anon;
grant execute on function public.skirenting_confirm_rental_extension(uuid,uuid,uuid,jsonb) to authenticated;
notify pgrst,'reload schema';
commit;
