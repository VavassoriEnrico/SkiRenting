-- Dopo 039. Sostituzioni atomiche, senza modificare prezzi, pagamenti o scadenza.
begin;
create table if not exists public.rental_item_exchanges (
 id uuid primary key,
 booking_id uuid not null references public.rental_bookings(id) on delete restrict,
 booking_item_id uuid not null references public.rental_booking_items(id) on delete restrict,
 location_id uuid not null references public.locations(id) on delete restrict,
 old_inventory_id uuid not null references public.rental_inventory(id) on delete restrict,
 new_inventory_id uuid not null references public.rental_inventory(id) on delete restrict,
 created_by uuid not null references public.operator_profiles(id) on delete restrict,
 created_at timestamptz not null,
 previous_item jsonb not null,
 replacement_item jsonb not null,
 check (old_inventory_id<>new_inventory_id)
);
create index if not exists rental_item_exchanges_booking_idx on public.rental_item_exchanges(booking_id,created_at);
create index if not exists rental_item_exchanges_old_inventory_idx on public.rental_item_exchanges(old_inventory_id);
alter table public.rental_item_exchanges enable row level security;
revoke all on public.rental_item_exchanges from public,anon,authenticated;
grant select on public.rental_item_exchanges to authenticated;
drop policy if exists rental_item_exchanges_read on public.rental_item_exchanges;
create policy rental_item_exchanges_read on public.rental_item_exchanges for select to authenticated using (
 exists(select 1 from public.rental_bookings b join public.operator_locations ol on ol.location_id=b.location_id
 join public.operator_profiles p on p.id=ol.operator_id
 where b.id=rental_item_exchanges.booking_id and b.deleted_at is null and p.id=(select auth.uid())));

create or replace function public.skirenting_exchange_rental_item(
 p_location_id uuid,p_booking_id uuid,p_item_id uuid,p_old_inventory_id uuid,p_new_inventory_id uuid,p_request_id uuid
) returns jsonb language plpgsql security definer set search_path='' as $$
declare
 booking public.rental_bookings%rowtype; line public.rental_booking_items%rowtype;
 replacement public.rental_inventory%rowtype; previous public.rental_item_exchanges%rowtype;
 old_category uuid; new_category uuid; new_brand text; new_model text; new_size text;
 previous_data jsonb; replacement_data jsonb; changed_at timestamptz;
 today date:=(statement_timestamp() at time zone 'Europe/Rome')::date;
begin
 perform 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=auth.uid() and ol.location_id=p_location_id for key share of p,ol;
 if not found then raise exception 'Sede non autorizzata.' using errcode='42501'; end if;
 if p_request_id is null or p_item_id is null or p_old_inventory_id is null or p_new_inventory_id is null
   or p_old_inventory_id=p_new_inventory_id then
  raise exception 'Seleziona un articolo diverso.' using errcode='22023'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('rental-exchange:'||p_request_id::text,0));
 select * into previous from public.rental_item_exchanges where id=p_request_id;
 if found then
  if previous.booking_id<>p_booking_id or previous.location_id<>p_location_id or previous.booking_item_id<>p_item_id
    or previous.old_inventory_id<>p_old_inventory_id or previous.new_inventory_id<>p_new_inventory_id or previous.created_by<>auth.uid() then
   raise exception 'Richiesta di sostituzione già utilizzata con dati diversi.'; end if;
  return jsonb_build_object('booking_id',p_booking_id);
 end if;
 -- Come conferme, rientri e proroghe: inventario prima della prenotazione.
 perform i.id from public.rental_inventory i where i.id in (p_old_inventory_id,p_new_inventory_id)
  or i.id in (select bi.rental_inventory_id from public.rental_booking_items bi join public.rental_bookings b on b.id=bi.booking_id
    where b.id=p_booking_id and b.location_id=p_location_id) order by i.id for update;
 select * into booking from public.rental_bookings where id=p_booking_id and location_id=p_location_id for update;
 if not found then raise exception 'Noleggio non trovato nella sede.' using errcode='P0002'; end if;
 if booking.deleted_at is not null or booking.is_legacy or booking.status not in ('confirmed','preparing','active')
   or booking.starts_on>today then raise exception 'La sostituzione richiede un noleggio iniziato e ancora aperto.'; end if;
 perform id from public.rental_booking_items where booking_id=p_booking_id order by id for update;
 select * into line from public.rental_booking_items where id=p_item_id and booking_id=p_booking_id;
 if not found or line.returned_at is not null or line.rental_inventory_id is distinct from p_old_inventory_id then
  raise exception 'Articolo già rientrato o sostituito. Riapri la scheda del noleggio.'; end if;
 if line.delivered_at>clock_timestamp() then raise exception 'La data di consegna dell’articolo è futura.'; end if;
 select * into replacement from public.rental_inventory where id=p_new_inventory_id and location_id=p_location_id;
 if not found then raise exception 'Nuovo articolo non trovato nella sede.' using errcode='P0002'; end if;
 if replacement.deleted_at is not null or replacement.is_generic or replacement.status<>'active'
   or not replacement.is_rentable or not replacement.is_bookable
   or exists(select 1 from public.material_repairs where rental_inventory_id=replacement.id and status='in_progress') then
  raise exception 'Il nuovo articolo non è disponibile: controlla stato e riparazioni.'; end if;
 if exists(select 1 from public.rental_inventory where id=p_old_inventory_id and is_generic) then
  raise exception 'I bastoncini generici non richiedono una sostituzione per codice.' using errcode='22023'; end if;
 perform v.id from public.material_variants v join public.material_groups g on g.id=replacement.group_id
  where v.id=replacement.variant_id and v.is_active and g.is_active for share of v,g;
 if not found then raise exception 'Modello o gruppo del nuovo articolo non attivi.'; end if;
 select v.category_id into old_category from public.rental_inventory i join public.material_variants v on v.id=i.variant_id where i.id=p_old_inventory_id;
 select v.category_id,v.brand,v.model,
  coalesce(sd.length_cm::text||' cm',nd.length_cm::text||' cm',bd.size_label,hd.size_label,pd.height_cm::text||' cm',ad.size_label)
  into new_category,new_brand,new_model,new_size from public.material_variants v
  left join public.ski_details sd on sd.variant_id=v.id left join public.snowboard_details nd on nd.variant_id=v.id
  left join public.boot_details bd on bd.variant_id=v.id left join public.helmet_details hd on hd.variant_id=v.id
  left join public.pole_details pd on pd.variant_id=v.id left join public.accessory_details ad on ad.variant_id=v.id
  where v.id=replacement.variant_id;
 if old_category is distinct from new_category then raise exception 'Scegli un articolo della stessa categoria.' using errcode='22023'; end if;
 if exists(select 1 from public.rental_booking_items bi join public.rental_bookings b on b.id=bi.booking_id
   where bi.rental_inventory_id=p_new_inventory_id and bi.returned_at is null and b.deleted_at is null and not b.is_legacy
   and b.status in ('confirmed','preparing','active') and (b.id=p_booking_id or bi.delivered_at is not null or b.status='active'
     or (b.starts_on<=greatest(today,booking.ends_on) and b.ends_on>=today))) then
  raise exception 'Il nuovo articolo è già noleggiato o prenotato nel periodo residuo.'; end if;
 changed_at:=clock_timestamp();
 previous_data:=to_jsonb(line)||jsonb_build_object('returned_at',changed_at);
 -- La riga economica mantiene identità, importo e formula. Il registro conserva
 -- tutti gli esemplari precedenti e le loro effettive date di uscita/rientro.
 update public.rental_booking_items set rental_inventory_id=replacement.id,code_snapshot=replacement.code,
  brand_snapshot=new_brand,model_snapshot=new_model,size_snapshot=new_size,delivered_at=changed_at
  where id=line.id;
 update public.rental_booking_items set seasonal_pack_main_id=replacement.id
  where booking_id=p_booking_id and seasonal_pack_main_id=p_old_inventory_id;
 select to_jsonb(bi) into replacement_data from public.rental_booking_items bi where bi.id=line.id;
 update public.rental_bookings set status='active' where id=p_booking_id;
 insert into public.rental_item_exchanges(id,booking_id,booking_item_id,location_id,old_inventory_id,new_inventory_id,created_by,created_at,previous_item,replacement_item)
  values(p_request_id,p_booking_id,p_item_id,p_location_id,p_old_inventory_id,p_new_inventory_id,auth.uid(),changed_at,previous_data,replacement_data);
 return jsonb_build_object('booking_id',p_booking_id);
end $$;
revoke all on function public.skirenting_exchange_rental_item(uuid,uuid,uuid,uuid,uuid,uuid) from public,anon;
grant execute on function public.skirenting_exchange_rental_item(uuid,uuid,uuid,uuid,uuid,uuid) to authenticated;
notify pgrst,'reload schema';
commit;
