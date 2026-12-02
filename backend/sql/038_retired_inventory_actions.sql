-- Dopo 037. Cestino dei dismessi senza cancellare lo storico; riattivazione vendita.
begin;
alter table public.rental_inventory
 add column if not exists dismissed_hidden_at timestamptz,
 add column if not exists dismissed_hidden_by uuid references public.operator_profiles(id) on delete restrict;
alter table public.sale_inventory
 add column if not exists dismissed_hidden_at timestamptz,
 add column if not exists dismissed_hidden_by uuid references public.operator_profiles(id) on delete restrict;
create or replace function public.skirenting_retired_inventory_action(p_location_id uuid,p_item_id uuid,p_kind text,p_action text)
returns void language plpgsql security definer set search_path='' as $$
declare rental public.rental_inventory%rowtype; stock public.sale_inventory%rowtype;
begin
 perform 1 from public.operator_profiles p join public.operator_locations ol on ol.operator_id=p.id
 where p.id=auth.uid() and ol.location_id=p_location_id for key share of p,ol;
 if not found then raise exception 'Sede non autorizzata.' using errcode='42501'; end if;
 if p_kind not in ('rental','sale') or p_action not in ('hide','reactivate')
    or p_kind is null or p_action is null then
  raise exception 'Operazione non valida.' using errcode='22023'; end if;
 if p_kind='rental' then
  if p_action<>'hide' then raise exception 'Usare la riattivazione noleggio.' using errcode='22023'; end if;
  select * into rental from public.rental_inventory where id=p_item_id and location_id=p_location_id for update;
  if not found then raise exception 'Articolo non trovato.' using errcode='P0002'; end if;
  if rental.is_generic or (rental.deleted_at is null and rental.status<>'retired') then
   raise exception 'Sono ammessi solo articoli dismessi.' using errcode='22023'; end if;
  update public.rental_inventory set dismissed_hidden_at=coalesce(dismissed_hidden_at,now()),
    dismissed_hidden_by=coalesce(dismissed_hidden_by,auth.uid()) where id=p_item_id;
 else
  select * into stock from public.sale_inventory where id=p_item_id and location_id=p_location_id for update;
  if not found then raise exception 'Articolo non trovato.' using errcode='P0002'; end if;
  if p_action='reactivate' then
   if stock.deleted_at is null then return; end if;
   if not exists(select 1 from public.material_variants where id=stock.variant_id and is_active) then
    raise exception 'Modello disabilitato.' using errcode='55000'; end if;
   update public.sale_inventory set deleted_at=null,deleted_by=null,
     dismissed_hidden_at=null,dismissed_hidden_by=null where id=p_item_id;
  else
   if stock.deleted_at is null then raise exception 'Sono ammessi solo articoli dismessi.' using errcode='22023'; end if;
   update public.sale_inventory set dismissed_hidden_at=coalesce(dismissed_hidden_at,now()),
     dismissed_hidden_by=coalesce(dismissed_hidden_by,auth.uid()) where id=p_item_id;
  end if;
 end if;
end $$;
revoke all on function public.skirenting_retired_inventory_action(uuid,uuid,text,text) from public,anon;
grant execute on function public.skirenting_retired_inventory_action(uuid,uuid,text,text) to authenticated;
-- Una nuova dismissione deve ricomparire anche se in passato la riga era stata nascosta.
create or replace function public.skirenting_reset_dismissed_visibility()
returns trigger language plpgsql set search_path='' as $$
begin
 if new.deleted_at is distinct from old.deleted_at then
  new.dismissed_hidden_at:=null;new.dismissed_hidden_by:=null;
 end if;
 return new;
end $$;
drop trigger if exists rental_dismissed_visibility on public.rental_inventory;
create trigger rental_dismissed_visibility before update of deleted_at on public.rental_inventory
 for each row execute function public.skirenting_reset_dismissed_visibility();
drop trigger if exists sale_dismissed_visibility on public.sale_inventory;
create trigger sale_dismissed_visibility before update of deleted_at on public.sale_inventory
 for each row execute function public.skirenting_reset_dismissed_visibility();
notify pgrst,'reload schema';
commit;
