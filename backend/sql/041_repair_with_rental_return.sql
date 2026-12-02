-- Dopo 040. Consenso esplicito al rientro prima dell'invio in riparazione.
-- Rientro e apertura intervento fanno parte della stessa transazione.
begin;
create or replace function public.skirenting_create_repair_with_return(
 p_location_id uuid,p_repair_id uuid,p_code text,p_repair_type text,p_notes text,p_return_booking_id uuid
) returns jsonb language plpgsql security definer set search_path='' as $$
declare
 item public.rental_inventory%rowtype; booking_id uuid; matches integer; kind text;
 today date:=(statement_timestamp() at time zone 'Europe/Rome')::date;
 return_result jsonb;
begin
 perform 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=auth.uid() and ol.location_id=p_location_id for key share of p,ol;
 if not found then raise exception 'Sede non autorizzata.' using errcode='42501'; end if;
 p_code:=btrim(p_code); p_notes:=nullif(btrim(p_notes),'');
 if p_repair_id is null or p_code is null or p_code='' or length(p_code)>200 or p_repair_type is null
   or p_repair_type not in ('edges','wax','edges_and_wax','other') or length(p_notes)>5000 then
  raise exception 'Dati riparazione non validi.' using errcode='22023'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_repair_id::text,0));
 -- Una ripetizione della stessa richiesta non deve restituire un nuovo noleggio.
 if exists(select 1 from public.material_repairs where id=p_repair_id) then
  if p_return_booking_id is not null and not exists(select 1 from public.rental_return_requests
    where id=p_repair_id and rental_return_requests.booking_id=p_return_booking_id and operator_id=auth.uid() and location_id=p_location_id) then
   raise exception 'Richiesta già utilizzata con un noleggio diverso.'; end if;
  return public.skirenting_create_material_repair(p_location_id,p_repair_id,p_code,p_repair_type,p_notes);
 end if;
 select * into item from public.rental_inventory where code=p_code and location_id=p_location_id for update;
 if not found then raise exception 'Codice non trovato in questa sede.' using errcode='P0002'; end if;
 if item.deleted_at is not null or item.status<>'active' or not item.is_rentable or not item.is_bookable
   or exists(select 1 from public.material_repairs where rental_inventory_id=item.id and status='in_progress') then
  raise exception 'Articolo già in manutenzione o non abilitato al noleggio.'; end if;
 select c.detail_type into kind from public.material_variants v join public.material_categories c on c.id=v.category_id where v.id=item.variant_id;
 if kind is null or kind not in ('ski','snowboard') then
  raise exception 'La riparazione è prevista per sci e snowboard.' using errcode='22023'; end if;
 select count(*),(array_agg(b.id))[1] into matches,booking_id
 from public.rental_booking_items bi join public.rental_bookings b on b.id=bi.booking_id
 where bi.rental_inventory_id=item.id and bi.returned_at is null and b.deleted_at is null and not b.is_legacy
  and b.location_id=p_location_id and b.status in ('confirmed','preparing','active') and b.starts_on<=today;
 if matches>1 then raise exception 'Codice assegnato a più noleggi aperti: verificare le prenotazioni.'; end if;
 if p_return_booking_id is null and matches=1 then
  raise exception 'L''articolo è attualmente noleggiato, vuoi farlo rientrare per mandarlo in riparazione?'
   using detail=jsonb_build_object('code','repair_return_required','booking_id',booking_id)::text;
 end if;
 if p_return_booking_id is not null then
  if matches<>1 or booking_id is distinct from p_return_booking_id then
   raise exception 'Il noleggio è cambiato o l’articolo è già rientrato. Ripeti la richiesta.'; end if;
  return_result:=public.skirenting_register_rental_return(p_location_id,p_repair_id,item.code);
  if (return_result->>'booking_id')::uuid is distinct from p_return_booking_id then
   raise exception 'Il noleggio è cambiato. Ripeti la richiesta.'; end if;
 end if;
 return public.skirenting_create_material_repair(p_location_id,p_repair_id,p_code,p_repair_type,p_notes);
end $$;
revoke all on function public.skirenting_create_repair_with_return(uuid,uuid,text,text,text,uuid) from public,anon;
grant execute on function public.skirenting_create_repair_with_return(uuid,uuid,text,text,text,uuid) to authenticated;
notify pgrst,'reload schema';
commit;
