import httpx
from fastapi import HTTPException
from app.repositories.rental_inventory_repository import read_all
from app.services.operator_service import get_authorized_location
from app.services.rental_history_service import read_history


def exchange_error(error):
    if isinstance(error,httpx.HTTPStatusError):
        try:
            body=error.response.json()
        except ValueError:
            body={}
        code=body.get('code') if isinstance(body,dict) else None
        if code in ('PGRST202','PGRST204','PGRST205','42P01','42703'):
            return HTTPException(503,'Eseguire 040_rental_item_exchanges.sql in Supabase.')
        if code=='42501' or error.response.status_code in (401,403):
            return HTTPException(403,'Sede non autorizzata.')
        if code=='P0002':
            return HTTPException(404,body.get('message','Articolo o noleggio non trovato.'))
        if code=='P0001':
            return HTTPException(409,body.get('message','Articolo non più disponibile. Aggiorna la scheda.'))
        if code in ('22023','23514','23503','22P02'):
            return HTTPException(422,body.get('message','Controlla gli articoli da sostituire.'))
        if code in ('40P01','40001'):
            return HTTPException(409,'Un’altra operazione ha modificato il materiale. Aggiorna la scheda.')
    return HTTPException(503,'Sostituzione non verificata. Riprova la stessa conferma senza cambiare gli articoli.')


def list_exchanges(client,user_id,location_id,booking_id):
    get_authorized_location(client,user_id,location_id)
    try:
        return read_all(client,'rental_item_exchanges',{
            'select':'id,booking_item_id,old_inventory_id,new_inventory_id,created_at,previous_item,replacement_item',
            'booking_id':f'eq.{booking_id}','location_id':f'eq.{location_id}','order':'created_at,id',
        })
    except httpx.HTTPError as error:
        raise exchange_error(error) from error


def exchange(client,user_id,location_id,booking_id,item_id,data):
    get_authorized_location(client,user_id,location_id)
    try:
        response=client.post('/rest/v1/rpc/skirenting_exchange_rental_item',json={
            'p_location_id':str(location_id),'p_booking_id':str(booking_id),'p_item_id':str(item_id),
            'p_old_inventory_id':str(data.old_inventory_id),'p_new_inventory_id':str(data.new_inventory_id),
            'p_request_id':str(data.request_id),
        })
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise exchange_error(error) from error
    return read_history(client,user_id,location_id,history_only=False,booking_id=booking_id)
