from uuid import UUID
import httpx
from fastapi import HTTPException
from app.services.operator_service import get_authorized_location
from app.services.rental_history_service import read_history


def error_response(error):
    if isinstance(error,httpx.HTTPStatusError):
        try:
            body=error.response.json()
        except ValueError:
            body={}
        code=body.get('code') if isinstance(body,dict) else None
        if code in ('PGRST202','PGRST204','PGRST205','42P01','42703'):
            return HTTPException(503,'Eseguire 039_rental_extensions.sql in Supabase.')
        if code=='42501' or error.response.status_code in (401,403):
            return HTTPException(403,'Non sei autorizzato a prorogare i noleggi di questa sede.')
        if code=='P0002':
            return HTTPException(404,'Noleggio non trovato in questa sede.')
        if code=='P0001':
            return HTTPException(409,body.get('message','Disponibilità o prezzi cambiati. Ricalcola la proroga.'))
        if code in ('22023','22003','22007','22008','23514','23503','22P02'):
            return HTTPException(422,'Controlla la nuova data e i dati della proroga.')
        if code in ('40P01','40001'):
            return HTTPException(409,'Un’altra operazione ha modificato il materiale. Ricalcola la proroga.')
    return HTTPException(503,'Operazione non riuscita. Puoi riprovare la stessa conferma senza duplicare la proroga.')


def quote(client,user_id,location_id,booking_id,data):
    get_authorized_location(client,user_id,location_id)
    try:
        response=client.post('/rest/v1/rpc/skirenting_rental_extension_quote',json={
            'p_location_id':str(location_id),'p_booking_id':str(booking_id),'p_ends_on':data.ends_on.isoformat(),
        })
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as error:
        raise error_response(error) from error


def confirm(client,user_id,location_id,booking_id,data):
    get_authorized_location(client,user_id,location_id)
    payload=data.model_dump(mode='json',exclude={'request_id'})
    try:
        response=client.post('/rest/v1/rpc/skirenting_confirm_rental_extension',json={
            'p_location_id':str(location_id),'p_booking_id':str(booking_id),'p_request_id':str(data.request_id),'p_data':payload,
        })
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise error_response(error) from error
    return read_history(client,user_id,location_id,history_only=False,booking_id=UUID(str(booking_id)))
