import json
import re
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app

USER_ID = "10000000-0000-0000-0000-000000000001"
LOCATION_A = "20000000-0000-0000-0000-000000000001"
LOCATION_B = "20000000-0000-0000-0000-000000000002"
UNASSIGNED_LOCATION = "20000000-0000-0000-0000-000000000003"
PROFILE = {"id": USER_ID, "created_at": "2026-11-10T10:00:00Z", "name": "Banco"}
HEADERS = {"Authorization": "Bearer valid-token"}


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://supabase.example.test")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "test-publishable-key")
    get_settings.cache_clear()
    state = {"profile": PROFILE, "locations": [LOCATION_A, LOCATION_B], "requests": []}

    def respond(request: httpx.Request):
        state["requests"].append(request)
        assert 'year,notes,category' not in request.url.params.get('select', '')
        assert 'radius_m' not in request.url.params.get('select', '')
        assert 'style' not in request.url.params.get('select', '')
        assert not any(field in request.url.params.get('select', '') for field in ('shoe_size_eu','foot_length_cm','sole_length_mm','size_system','color'))
        if state.get("unavailable"):
            raise httpx.ConnectError("Test connection failure", request=request)
        assert request.headers["apikey"] == "test-publishable-key"
        if request.headers["Authorization"] != "Bearer valid-token":
            return httpx.Response(401, json={"message": "Invalid token"})
        if request.url.path.startswith('/storage/v1/'):
            if state.get('storage_error'):
                return httpx.Response(400, json={'message': 'Storage unavailable'})
            objects = state.setdefault('document_objects', {})
            if request.url.path.startswith('/storage/v1/object/sign/customer-documents/'):
                path = request.url.path.split('/customer-documents/', 1)[1]
                assert json.loads(request.content) == {'expiresIn': 120}
                return httpx.Response(200, json={'signedURL': f'/object/sign/customer-documents/{path}?token=private-test-token'})
            if request.method == 'DELETE':
                for path in json.loads(request.content)['prefixes']:
                    objects.pop(path, None)
                return httpx.Response(200, json=[])
            path = request.url.path.split('/customer-documents/', 1)[1]
            assert request.headers['x-upsert'] == 'false'
            objects[path] = bytes(request.content)
            return httpx.Response(200, json={'Key': path})
        if request.url.path == "/auth/v1/user":
            return httpx.Response(200, json={"id": USER_ID})
        if request.url.path == "/rest/v1/operator_profiles":
            assert request.url.params["id"] == f"eq.{USER_ID}"
            return httpx.Response(200, json=[state["profile"]] if state["profile"] else [])
        if request.url.path == "/rest/v1/operator_locations":
            assert request.url.params["operator_id"] == f"eq.{USER_ID}"
            requested_id = request.url.params.get("location_id")
            return httpx.Response(
                200,
                json=[
                    {"location": {"id": identifier, "name": f"Sede {identifier[-1]}"}}
                    for identifier in state["locations"]
                    if requested_id is None or requested_id == f"eq.{identifier}"
                ],
            )
        if request.url.path in ('/rest/v1/rental_seasons','/rest/v1/seasonal_rates'):
            if state.get('seasonal_error'):
                return httpx.Response(400,json={'code':state['seasonal_error'],'message':'Stagionali non disponibili'})
            key='seasons' if request.url.path.endswith('/rental_seasons') else 'seasonal_rates'
            rows=state.setdefault(key,[])
            if request.method=='PATCH':
                assert key=='seasonal_rates'
                data=json.loads(request.content)
                assert set(data)=={'single_price','pack_price'}
                selected=[row for row in rows if request.url.params['id']==f"eq.{row['id']}"]
                for row in selected: row.update(data)
                return httpx.Response(200,json=selected)
            assert request.method=='GET'
            offset=int(request.url.params['offset'])
            return httpx.Response(200,json=rows[offset:offset+300])
        if request.url.path=='/rest/v1/rpc/skirenting_save_rental_season':
            data=json.loads(request.content)
            state['season_payload']=data
            if state.get('seasonal_error'):
                return httpx.Response(400,json={'code':state['seasonal_error'],'message':'Stagione non valida'})
            seasons=state.setdefault('seasons',[])
            row={'id':data['p_id'] or USER_ID,'name':data['p_name'],'return_date':data['p_return_date'],'is_current':True,'created_at':'2026-11-23T10:00:00Z'}
            for existing in seasons: existing['is_current']=False
            seasons[:]=[entry for entry in seasons if entry['id']!=row['id']]+[row]
            return httpx.Response(200,json=row)
        if request.url.path in ('/rest/v1/rpc/skirenting_seasonal_quote','/rest/v1/rpc/skirenting_confirm_seasonal_rental','/rest/v1/rpc/skirenting_seasonal_quote_with_pack_choices','/rest/v1/rpc/skirenting_confirm_seasonal_rental_with_pack_choices'):
            data=json.loads(request.content)
            assert data['p_location_id']==LOCATION_A
            state['seasonal_payload']=data
            if state.get('seasonal_error'):
                return httpx.Response(400,json={'code':state['seasonal_error'],'message':'Prezzi stagionali cambiati'})
            if '/skirenting_seasonal_quote' in request.url.path:
                return httpx.Response(200,json=state['seasonal_quote'])
            payload=data['p_data']
            return httpx.Response(200,json={'id':data['p_booking_id'],'booking_number':130,'starts_on':payload['starts_on'],
                'ends_on':payload['expected_return_date'],'status':'confirmed','total':'150','paid_amount':'0','balance':'150','rental_kind':'seasonal'})
        if request.url.path == '/rest/v1/rpc/skirenting_delete_rental_booking':
            data=json.loads(request.content)
            state['delete_booking_payload']=data
            if state.get('delete_booking_error'):
                return httpx.Response(400,json={'code':state['delete_booking_error'],'message':'Eliminazione non disponibile'})
            for row in state.get('bookings',[]):
                if row['id']==data['p_booking_id'] and row['location_id']==data['p_location_id']:
                    row['deleted_at']='2026-11-23T12:00:00Z'
            return httpx.Response(200,json=None)
        if request.url.path == "/rest/v1/rental_bookings":
            assert request.method == "GET"
            if request.url.params.get('select') == 'id,customer_id':
                locations = request.url.params['location_id']
                allowed_ids = locations[4:-1].split(',')
                assert locations.startswith('in.(') and set(allowed_ids) <= set(state['locations'])
                assert request.url.params['deleted_at'] == 'is.null'
                assert request.url.params['order'] == 'id'
                rows = [row for row in state.get('bookings', [])
                        if row['location_id'] in allowed_ids and not row.get('deleted_at')
                        and (not row.get('is_legacy') or row.get('legacy_ready', True))]
                offset = int(request.url.params['offset'])
                return httpx.Response(200, json=rows[offset:offset + 300])
            if 'customer_id' in request.url.params:
                locations = request.url.params['location_id']
                assert locations.startswith('in.(')
                allowed_ids = locations[4:-1].split(',')
                assert set(allowed_ids) <= set(state['locations'])
                assert request.url.params['order'] == 'starts_on.desc,ends_on.desc,booking_number.desc,id'
            else:
                assert request.url.params["location_id"] == f"eq.{LOCATION_A}"
            if state.get("history_error"):
                return httpx.Response(400, json={"code": state["history_error"]})
            rows = state.get("bookings", [])
            if request.url.params.get("deleted_at") == "is.null":
                rows = [row for row in rows if not row.get("deleted_at")]
            if request.url.params.get('is_legacy')=='eq.false':
                rows=[row for row in rows if not row.get('is_legacy')]
            if 'rental_kind' in request.url.params:
                assert request.url.params['rental_kind']=='eq.seasonal'
                rows=[row for row in rows if row.get('rental_kind')=='seasonal' and request.url.params['season_id']==f"eq.{row.get('season_id')}"]
            if 'customer_id' in request.url.params:
                rows = [r for r in rows if r['location_id'] in allowed_ids and request.url.params['customer_id'] == f"eq.{r['customer_id']}"]
                rows = sorted(rows,key=lambda r:(r['starts_on'],r['ends_on'],r['booking_number'],r['id']),reverse=True)
            if "id" in request.url.params:
                rows = [r for r in rows if request.url.params["id"] == f"eq.{r['id']}"]
            if "status" in request.url.params:
                statuses = request.url.params['status']
                assert statuses in ('in.(completed,cancelled)', 'in.(confirmed,preparing,active,completed)', 'in.(completed,cancelled,imported)')
                rows = [r for r in rows if r['status'] in statuses[4:-1].split(',')]
            if 'starts_on' in request.url.params:
                assert request.url.params['starts_on'].startswith('lte.')
                today=request.url.params['starts_on'][4:]
                assert request.url.params['or']==f'(ends_on.lte.{today},status.in.(active,completed))'
                rows=[row for row in rows if row['starts_on']<=today and (row['ends_on']<=today or row['status'] in ('active','completed'))]
                rows=sorted(rows,key=lambda row:(row['ends_on'],row['booking_number'],row['id']))
            if 'ends_on' in request.url.params:
                rows = [r for r in rows if request.url.params['ends_on'] == f"eq.{r['ends_on']}"]
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=rows[offset:offset + 300])
        if request.url.path == '/rest/v1/rental_booking_items' and request.url.params.get('is_legacy') == 'eq.true':
            assert request.url.params['rental_inventory_id'] == 'is.null'
            assert request.url.params['booking.legacy_ready'] == 'eq.true'
            assert request.url.params['booking.deleted_at'] == 'is.null'
            rows = [row for row in state.get('legacy_unit_rentals', [])
                    if re.search(request.url.params['code_snapshot'][7:], row['code_snapshot'], re.IGNORECASE)
                    and row['booking']['starts_on'] <= request.url.params['booking.starts_on'][4:]
                    and not row['booking'].get('deleted_at') and row['booking'].get('legacy_ready', True)]
            offset = int(request.url.params['offset'])
            return httpx.Response(200, json=rows[offset:offset + 300])
        if request.url.path == '/rest/v1/rental_booking_items' and request.url.params.get('rental_inventory_id','').startswith('eq.'):
            assert request.method == 'GET'
            assert request.url.params['booking.status'] == 'in.(confirmed,preparing,active,completed,imported)'
            assert 'returned_at' not in request.url.params
            assert 'location_id' not in request.url.params
            if state.get('item_statistics_error'):
                return httpx.Response(503,json={'message':'Unavailable'})
            rows = [row for row in state.get('unit_rentals',[]) if request.url.params['rental_inventory_id'] == f"eq.{row['rental_inventory_id']}"
                    and row['booking']['status'] != 'cancelled' and row['booking']['starts_on'] <= request.url.params['booking.starts_on'][4:]]
            offset=int(request.url.params['offset'])
            return httpx.Response(200,json=rows[offset:offset+300])
        if request.url.path == '/rest/v1/rental_booking_items' and 'rental_inventory_id' in request.url.params:
            assert request.method == 'GET'
            assert request.url.params['returned_at'] == 'is.null'
            assert 'booking:rental_bookings!inner' in request.url.params['select']
            if state.get('availability_error'):
                return httpx.Response(503, json={'message': 'Availability unavailable'})
            identifiers = request.url.params['rental_inventory_id'][4:-1].split(',')
            rows = [r for r in state.get('availability_items', [])
                    if r['rental_inventory_id'] in identifiers and r.get('returned_at') is None]
            offset = int(request.url.params['offset'])
            return httpx.Response(200, json=rows[offset:offset + 300])
        if request.url.path in ("/rest/v1/rental_booking_items", "/rest/v1/rental_payments"):
            assert request.method == "GET"
            requested = request.url.params["booking_id"][4:-1].split(',')
            key = "history_items" if request.url.path.endswith("rental_booking_items") else "history_payments"
            rows = [r for r in state.get(key, []) if r["booking_id"] in requested]
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=rows[offset:offset + 300])
        if request.url.path == '/rest/v1/rpc/skirenting_register_rental_payment':
            data = json.loads(request.content)
            assert data['p_location_id'] == LOCATION_A
            state['payment_payload'] = data
            if state.get('payment_error'):
                return httpx.Response(400, json={'code': state['payment_error'], 'message': 'Saldo già registrato'})
            return httpx.Response(200, json={'booking_id': data['p_booking_id']})
        if request.url.path in ('/rest/v1/rpc/skirenting_register_rental_return','/rest/v1/rpc/skirenting_register_generic_return'):
            data = json.loads(request.content)
            assert data['p_location_id'] == LOCATION_A
            state['return_payload'] = data
            if state.get('return_error'):
                return httpx.Response(400, json={'code': state['return_error'], 'message': 'Codice non disponibile'})
            return httpx.Response(200, json={'booking_id': state['bookings'][0]['id']})
        if request.url.path in ("/rest/v1/rpc/skirenting_confirm_rental_booking", "/rest/v1/rpc/skirenting_confirm_rental_booking_with_pack_choices"):
            data = json.loads(request.content)
            assert data["p_location_id"] == LOCATION_A
            state["confirmation_payload"] = data
            if state.get("confirmation_error"):
                return httpx.Response(400, json={"code": state["confirmation_error"], "message": "Articolo già assegnato"})
            payment = data["p_data"]["payment"]
            paid = payment["amount"] if payment else "0"
            return httpx.Response(200, json={
                "id": data["p_booking_id"], "booking_number": 125,
                "starts_on": data["p_data"]["starts_on"], "ends_on": data["p_data"]["ends_on"],
                "status": "confirmed", "total": "100.00", "paid_amount": paid, "balance": str(100-float(paid)),
                "notes": data["p_data"].get("notes"),
            })
        if request.url.path == "/rest/v1/rpc/skirenting_transfer_rental_item":
            assert request.method == "POST"
            body = json.loads(request.content)
            assert body["p_source_location_id"] == LOCATION_A
            assert body["p_target_location_id"] == LOCATION_B
            if state.get("transfer_error"):
                return httpx.Response(400, json={"code": state["transfer_error"]})
            return httpx.Response(200, json={
                "id": body["p_item_id"], "code": "+001", "from_location_id": LOCATION_A,
                "to_location_id": LOCATION_B,
            })
        if request.url.path == "/rest/v1/rental_rates":
            if state.get("rate_error"):
                return httpx.Response(400, json={"code": state["rate_error"]})
            rates = state.setdefault("rates", [])
            if request.method == "PATCH":
                assert request.headers["prefer"] == "return=representation"
                matches = [r for r in rates if request.url.params["id"] == f"eq.{r['id']}"]
                for rate in matches:
                    rate.update(json.loads(request.content))
                return httpx.Response(200, json=matches)
            if "group_id" in request.url.params:
                requested = request.url.params["group_id"][4:-1].split(',')
                rates = [rate for rate in rates if rate["group_id"] in requested]
            else:
                assert request.url.params["group.is_active"] == "eq.true"
                assert "!inner" in request.url.params["select"]
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=rates[offset:offset + 300])
        if request.url.path == '/rest/v1/promotions':
            assert request.url.params['select'] == 'id,name,created_at,promotion_date,starts_on,ends_on,weekdays,discount_percent,is_active'
            if state.get('promotions_error'):
                return httpx.Response(400,json={'code':state['promotions_error']})
            rows=state.setdefault('promotions',[])
            if request.method == 'POST':
                assert request.headers['prefer'] == 'return=representation'
                data=json.loads(request.content)
                assert set(data) == {'name','promotion_date','starts_on','ends_on','weekdays','discount_percent'}
                row={'id':str(UUID(int=20000+len(rows))),'created_at':'2026-11-23T10:00:00Z','is_active':True,**data}
                rows.append(row)
                return httpx.Response(201,json=[row])
            assert request.url.params['is_active'] == 'eq.true'
            matches=[row for row in rows if row['is_active']]
            if request.method == 'PATCH':
                assert json.loads(request.content) == {'is_active':False}
                matches=[row for row in matches if request.url.params['id']==f"eq.{row['id']}"]
                for row in matches: row['is_active']=False
                return httpx.Response(200,json=matches)
            assert request.method == 'GET'
            offset=int(request.url.params['offset'])
            return httpx.Response(200,json=matches[offset:offset+300])
        if request.url.path == "/rest/v1/hotels":
            assert request.url.params["select"] in ("id,name,is_active,discount", "id,name,discount")
            if state.get("hotel_error"):
                return httpx.Response(400, json={"code": state["hotel_error"]})
            rows = state.setdefault("hotels", [])
            if request.method == "GET" and "id" in request.url.params:
                return httpx.Response(200, json=[h for h in rows
                    if request.url.params["id"] == f"eq.{h['id']}" and h["is_active"]])
            if request.method == "POST":
                assert request.headers["prefer"] == "return=representation"
                body = json.loads(request.content)
                assert set(body) == {"name", "discount"}
                if any(h["name"].casefold() == body["name"].casefold() for h in rows):
                    return httpx.Response(409, json={"code": "23505"})
                hotel = {"id": str(UUID(int=9000 + len(rows))), "name": body["name"], "is_active": True, "discount": body["discount"]}
                rows.append(hotel)
                return httpx.Response(201, json=[hotel])
            if request.method == "PATCH":
                body = json.loads(request.content)
                assert set(body) in ({"is_active"}, {"discount"}, {"is_active", "discount"})
                found = [h for h in rows if request.url.params["id"] == f"eq.{h['id']}"
                         and (request.url.params.get("is_active") != "eq.true" or h["is_active"])]
                for hotel in found:
                    hotel.update(body)
                return httpx.Response(200, json=found)
            assert request.method == "GET"
            if "is_active" in request.url.params:
                assert request.url.params["is_active"] == "eq.true"
                rows = [h for h in rows if h["is_active"]]
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=rows[offset:offset + 300])
        if request.url.path == '/rest/v1/rpc/skirenting_delete_customer':
            state['delete_customer_payload'] = json.loads(request.content)
            if state.get('customer_error'):
                return httpx.Response(400, json={'code':state['customer_error']})
            matches = [c for c in state.get('customers',[]) if c['id'] == state['delete_customer_payload']['p_customer_id']]
            if not matches:
                return httpx.Response(400, json={'code':'P0002'})
            matches[0].setdefault('deleted_at','2026-11-21T12:00:00Z')
            return httpx.Response(200, json=None)
        if request.url.path == "/rest/v1/customers":
            if request.url.params.get('select') == 'id,document_path':
                rows = [row for row in state.get('customers', []) if not row.get('deleted_at') and request.url.params['id'] == f"eq.{row['id']}"]
                if request.method == 'PATCH':
                    if state.get('document_update_error'):
                        return httpx.Response(400, json={'code': '42501'})
                    for row in rows:
                        row.update(json.loads(request.content))
                return httpx.Response(200, json=[{'id': row['id'], 'document_path': row.get('document_path')} for row in rows])
            assert request.url.params["select"] == "id,first_name,last_name,email,phone,notes,birth_date,skill_level,language,country_code,is_legacy"
            assert "location_id" not in request.url.params
            if state.get("customer_error"):
                return httpx.Response(400, json={"code": state["customer_error"]})
            if request.method == "POST":
                assert request.headers["prefer"] == "return=representation"
                data = json.loads(request.content)
                customer = {"id": USER_ID, **data}
                state.setdefault("customers", []).append(customer)
                return httpx.Response(201, json=[customer])
            assert request.url.params['deleted_at'] == 'is.null'
            if request.method == 'PATCH':
                matches = [c for c in state.get('customers',[]) if request.url.params['id'] == f"eq.{c['id']}" and not c.get('deleted_at')]
                data = json.loads(request.content)
                if matches and not matches[0].get('is_legacy') and any(key in data and not data[key] for key in ['first_name','last_name']):
                    return httpx.Response(400, json={'code':'23514'})
                if matches:
                    matches[0].update(data)
                return httpx.Response(200, json=matches)
            if request.method == 'GET' and 'id' in request.url.params:
                return httpx.Response(200, json=[c for c in state.get('customers',[]) if not c.get('deleted_at') and request.url.params['id'] == f"eq.{c['id']}"])
            assert request.url.params["order"] == "last_name,first_name,id"
            offset = int(request.url.params["offset"])
            size = min(int(request.url.params["limit"]), 300)
            rows = [c for c in state.get('customers',[]) if not c.get('deleted_at')]
            return httpx.Response(200, json=rows[offset:offset + size])
        if request.url.path == "/rest/v1/material_categories":
            if state.get("migration_missing"):
                return httpx.Response(400, json={"code": "42703"})
            rows = state.get("categories", [])
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=rows[offset:offset + 500])
        if request.url.path in ("/rest/v1/material_groups", "/rest/v1/material_variants"):
            assert request.url.params["is_active"] == "eq.true"
            key = "groups" if request.url.path.endswith("material_groups") else "variants"
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json=state.get(key, [])[offset:offset + 500])
        if request.url.path == '/rest/v1/rpc/skirenting_reactivate_rental_item':
            body = json.loads(request.content)
            state['reactivate_body'] = body
            if state.get('reactivate_error'):
                return httpx.Response(400, json={'code': state['reactivate_error']})
            item = next(row for row in state['items'] if row['id'] == body['p_item_id'])
            item.update(status='active', deleted_at=None, deleted_by=None, is_rentable=True, is_bookable=True)
            return httpx.Response(200, json={'id': item['id'], 'code': item['code'], 'location_id': body['p_location_id']})
        if request.url.path == '/rest/v1/rpc/skirenting_register_rental_arrival':
            body = json.loads(request.content)
            state['rental_arrival_body'] = body
            if state.get('rental_arrival_error'):
                return httpx.Response(400, json={'code': state['rental_arrival_error']})
            items = [{'id': str(UUID(int=index+2000)), 'category_id': LOCATION_A, 'group_id': LOCATION_A,
                      'variant_id': LOCATION_A, 'code': unit['code']} for index, unit in enumerate(body['p_units'])]
            return httpx.Response(200, json={'id': body['p_request_id'], 'quantity': len(items), 'items': items})
        if request.url.path == '/rest/v1/rpc/skirenting_archive_rental_items':
            body = json.loads(request.content)
            state['rental_archive_body'] = body
            if state.get('rental_archive_error'):
                return httpx.Response(400, json={'code': state['rental_archive_error']})
            for item in state.get('items', []):
                if item['id'] in body['p_item_ids']:
                    item['deleted_at'] = '2026-11-24T14:00:00Z'
            return httpx.Response(200, json={'item_ids': body['p_item_ids']})
        if request.url.path == '/rest/v1/rpc/skirenting_archive_sale_stock':
            body = json.loads(request.content)
            state['sale_delete_body'] = body
            if state.get('sale_delete_error'):
                return httpx.Response(400, json={'code': state['sale_delete_error']})
            for row in state.get('sale_items', []):
                if row['id'] == body['p_inventory_id'] and row['location']['id'] == body['p_location_id']:
                    row['deleted_at'] = '2026-11-24T10:00:00Z'
            return httpx.Response(200, json=body['p_inventory_id'])
        if request.url.path == '/rest/v1/rpc/skirenting_register_sale_arrival':
            assert request.method == 'POST'
            body = json.loads(request.content)
            state['sale_arrival_body'] = body
            if state.get('sale_arrival_error'):
                return httpx.Response(400, json={'code': state['sale_arrival_error']})
            return httpx.Response(200, json={
                'id': body['p_request_id'], 'inventory_id': USER_ID, 'variant_id': USER_ID,
                'category_id': body['p_data']['category_id'], 'quantity_added': body['p_data']['quantity'],
                'quantity': body['p_data']['quantity'], 'price': body['p_data'].get('price'),
            })
        if request.url.path == "/rest/v1/rpc/skirenting_create_rental_item":
            assert request.method == "POST"
            body = json.loads(request.content)
            assert body["p_location_id"] == LOCATION_A
            if state.get("rpc_error"):
                return httpx.Response(400, json={"code": state["rpc_error"]})
            return httpx.Response(200, json={
                "id": USER_ID, "category_id": LOCATION_A, "group_id": LOCATION_A,
                "variant_id": LOCATION_A, "code": body["p_data"]["code"],
            })
        if request.url.path == '/rest/v1/rpc/skirenting_exchange_rental_item':
            body=json.loads(request.content)
            state['exchange_payload']=body
            if state.get('exchange_error'):
                return httpx.Response(400,json={'code':state['exchange_error'],'message':'Cambio non consentito'})
            return httpx.Response(200,json={'booking_id':body['p_booking_id']})
        if request.url.path == '/rest/v1/rental_item_exchanges':
            if state.get('exchange_history_error'):
                return httpx.Response(404,json={'code':state['exchange_history_error']})
            rows=state.get('exchanges',[])
            if 'old_inventory_id' in request.url.params:
                rows=[row for row in rows if request.url.params['old_inventory_id']==f"eq.{row['old_inventory_id']}"
                      and not row['booking'].get('deleted_at') and row['booking']['status']!='cancelled']
            else:
                rows=[row for row in rows if request.url.params['booking_id']==f"eq.{row['booking_id']}"
                      and request.url.params['location_id']==f"eq.{row['location_id']}"]
            offset=int(request.url.params['offset'])
            return httpx.Response(200,json=rows[offset:offset+300])
        if request.url.path == '/rest/v1/material_repairs':
            if request.url.params.get('status') == 'eq.completed':
                assert request.method == 'GET'
                rows=[r for r in state.get('repairs',[]) if r.get('status')=='completed'
                      and request.url.params['rental_inventory_id']==f"eq.{r['rental_inventory_id']}"
                      and r['completed_at'] <= request.url.params['completed_at'][4:]]
                offset=int(request.url.params['offset'])
                return httpx.Response(200,json=rows[offset:offset+300])
            if state.get('repair_error'):
                return httpx.Response(400,json={'code':state['repair_error'],'message':'Riparazione non disponibile','details':state.get('repair_error_details')})
            assert request.url.params['status'] == 'eq.in_progress'
            rows = [r.copy() for r in state.get('repairs',[]) if r.get('status','in_progress')=='in_progress']
            if 'rental_inventory_id' in request.url.params:
                ids = request.url.params['rental_inventory_id'][4:-1].split(',')
                rows = [r for r in rows if r['rental_inventory_id'] in ids]
            else:
                assert request.url.params['item.location_id'] == f'eq.{LOCATION_A}'
                rows = [r for r in rows if r.get('location_id',LOCATION_A)==LOCATION_A]
                items = {i['id']:i for i in state.get('items',[])}
                for row in rows: row['item'] = items[row['rental_inventory_id']]
            offset = int(request.url.params['offset'])
            return httpx.Response(200,json=rows[offset:offset+300])
        if request.url.path in ('/rest/v1/rpc/skirenting_create_material_repair','/rest/v1/rpc/skirenting_create_repair_with_return','/rest/v1/rpc/skirenting_complete_material_repair'):
            data = json.loads(request.content)
            state['repair_payload'] = data
            if state.get('repair_error'):
                return httpx.Response(400,json={'code':state['repair_error'],'message':'Riparazione non disponibile','details':state.get('repair_error_details')})
            if request.url.path.endswith(('create_material_repair','create_repair_with_return')):
                item = next(i for i in state['items'] if i['code']==data['p_code'])
                item['status'] = 'maintenance'
                state.setdefault('repairs',[]).append({'id':data['p_repair_id'],'rental_inventory_id':item['id'],
                    'repair_type':data['p_repair_type'],'sent_at':'2026-11-22T10:00:00Z','notes':data['p_notes'],'status':'in_progress'})
            else:
                item = next(i for i in state['items'] if i['id']==data['p_item_id'])
                item['status'] = 'active'
                next(r for r in state['repairs'] if r['id']==data['p_repair_id'])['status'] = 'completed'
            return httpx.Response(200,json={'id':data['p_repair_id'],'rental_inventory_id':item['id']})
        if request.url.path in ('/rest/v1/sales', '/rest/v1/rpc/skirenting_confirm_sale', '/rest/v1/rpc/skirenting_delete_sale'):
            if state.get('sales_error'):
                return httpx.Response(400, json={'code': state['sales_error'], 'message': 'Schema o vendita non disponibile'})
            if request.method == 'GET':
                if 'id' not in request.url.params:
                    assert request.url.params['deleted_at'] == 'is.null'
                else:
                    assert 'deleted_at' not in request.url.params
                assert 'items:sale_items(' in request.url.params['select']
                assert 'request_data' not in request.url.params['select']
                site = request.url.params['location_id'][3:]
                rows = [row for row in state.get('real_sales', []) if row['location_id'] == site]
                if 'id' in request.url.params:
                    rows=[row for row in rows if request.url.params['id']==f"eq.{row['id']}"]
                else:
                    rows=[row for row in rows if not row.get('deleted_at')]
                offset = int(request.url.params.get('offset',0))
                return httpx.Response(200, json=rows[offset:offset+300])
            state['sales_payload'] = json.loads(request.content)
            if request.url.path.endswith('delete_sale'):
                return httpx.Response(204)
            return httpx.Response(200, json=state['saved_sale'])
        if request.url.path == '/rest/v1/rpc/skirenting_retired_inventory_action':
            state['retired_action_payload'] = json.loads(request.content)
            if state.get('retired_action_error'):
                return httpx.Response(400,json={'code':state['retired_action_error']})
            return httpx.Response(204)
        if request.url.path == '/rest/v1/sale_inventory':
            assert request.method == 'GET'
            allowed = request.url.params['location_id'][4:-1].split(',')
            assert set(allowed) <= set(state['locations'])
            retired=request.url.params['deleted_at']=='not.is.null'
            if retired:
                assert request.url.params['dismissed_hidden_at']=='is.null'
            else:
                assert request.url.params['quantity']=='gt.0'
                assert request.url.params['deleted_at']=='is.null'
            assert request.url.params['order'] == 'id'
            assert 'location:locations(id,name)' in request.url.params['select']
            if state.get('sale_inventory_unavailable'):
                return httpx.Response(503, json={'message': 'Unavailable'})
            rows = [row for row in state.get('sale_items', [])
                    if row['location']['id'] in allowed and (bool(row.get('deleted_at')) and not row.get('dismissed_hidden_at') if retired else row['quantity']>0 and not row.get('deleted_at'))]
            offset = int(request.url.params['offset'])
            return httpx.Response(200, json=rows[offset:offset + 300])
        if request.url.path == "/rest/v1/rental_inventory":
            generic = request.url.params.get("is_generic") == "eq.true"
            location_filter = request.url.params.get("location_id", "")
            general = location_filter.startswith('in.(')
            if general:
                allowed = location_filter[4:-1].split(',')
                assert set(allowed) <= set(state['locations'])
                assert 'location:locations(id,name)' in request.url.params['select']
                assert request.method == 'GET'
            elif not generic:
                assert location_filter.startswith('eq.') and location_filter[3:] in state['locations']
            assert request.url.params["order"] == "id"
            if state.get("inventory_unavailable"):
                return httpx.Response(503, json={"message": "Database unavailable"})
            offset = int(request.url.params["offset"])
            # Simulate a configured Supabase cap smaller than the requested page.
            page_size = min(int(request.url.params["limit"]), 300)
            rows = [row for row in state.get("items", []) if bool(row.get("is_generic")) == generic]
            if request.url.params.get('deleted_at') == 'is.null':
                rows = [row for row in rows if not row.get('deleted_at')]
            if request.url.params.get('status') == 'neq.retired':
                rows = [row for row in rows if row['status'] != 'retired']
            if 'or' in request.url.params:
                assert request.url.params['or'] == '(deleted_at.not.is.null,status.eq.retired)'
                rows = [row for row in rows if row.get('deleted_at') or row['status'] == 'retired']
            if request.url.params.get('dismissed_hidden_at')=='is.null':
                rows=[row for row in rows if not row.get('dismissed_hidden_at')]
            if general:
                rows = [row for row in rows if row['location']['id'] in allowed]
            elif not generic:
                rows = [row for row in rows if row.get('location', {'id': LOCATION_A})['id'] == location_filter[3:]]
            if "id" in request.url.params:
                identifier = request.url.params['id']
                requested = [identifier[3:]] if identifier.startswith('eq.') else identifier[4:-1].split(',')
                rows = [row for row in rows if row['id'] in requested]
            return httpx.Response(200, json=rows[offset:offset + page_size])
        raise AssertionError(f"Unexpected request: {request.url}")

    original_client = httpx.Client

    def client_with_transport(*args, **kwargs):
        return original_client(*args, **kwargs, transport=httpx.MockTransport(respond))

    monkeypatch.setattr("app.dependencies.auth.httpx.Client", client_with_transport)
    with TestClient(create_app()) as client:
        yield client, state
    get_settings.cache_clear()


def test_missing_token_is_rejected_before_supabase(api):
    client, state = api
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert not state["requests"]


def test_invalid_token_cannot_read_profile(api):
    client, state = api
    response = client.get("/api/v1/me", headers={"Authorization": "Bearer invalid"})
    assert response.status_code == 401
    assert [request.url.path for request in state["requests"]] == ["/auth/v1/user"]


def test_profile_and_assigned_locations(api):
    client, _ = api
    response = client.get("/api/v1/me", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["profile"]["id"] == USER_ID
    assert {location["id"] for location in response.json()["locations"]} == {LOCATION_A, LOCATION_B}


@pytest.mark.parametrize("location_id", [LOCATION_A, LOCATION_B])
def test_both_assigned_locations_are_accessible(api, location_id):
    client, _ = api
    response = client.get(f"/api/v1/me/locations/{location_id}", headers=HEADERS)
    assert response.status_code == 200
    assert UUID(response.json()["id"]) == UUID(location_id)


def test_modified_location_id_is_rejected(api):
    client, _ = api
    response = client.get(f"/api/v1/me/locations/{UNASSIGNED_LOCATION}", headers=HEADERS)
    assert response.status_code == 403


def test_membership_is_checked_again_when_switching(api):
    client, state = api
    assert client.get("/api/v1/me", headers=HEADERS).status_code == 200
    state["locations"] = [LOCATION_A]
    response = client.get(f"/api/v1/me/locations/{LOCATION_B}", headers=HEADERS)
    assert response.status_code == 403


@pytest.mark.parametrize("missing", ["profile", "locations"])
def test_unconfigured_operator_is_rejected(api, missing):
    client, state = api
    state[missing] = None if missing == "profile" else []
    assert client.get("/api/v1/me", headers=HEADERS).status_code == 403


def test_missing_configuration_is_reported(api, monkeypatch):
    client, state = api
    monkeypatch.setenv("SUPABASE_URL", "")
    get_settings.cache_clear()
    assert client.get("/api/v1/me", headers=HEADERS).status_code == 503
    assert not state["requests"]


def test_health_remains_public(api):
    client, _ = api
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_supabase_unavailable_does_not_open_access(api):
    client, state = api
    state["unavailable"] = True
    response = client.get("/api/v1/me", headers=HEADERS)
    assert response.status_code == 503


def rental_item(index):
    return {
        "id": str(UUID(int=index + 1)), "code": f"+0{index}", "status": "active",
        "is_rentable": True, "is_bookable": True,
        "group": {"id": LOCATION_A, "name": "RACE"},
        "variant": {
            "id": LOCATION_A, "brand": "Brand", "model": "Model", "year": 2025,
            "category": {"id": LOCATION_A, "code": "ski", "name": "Sci"},
            "ski_details": {"length_cm": 164},
        },
    }


def test_rental_inventory_reads_all_1305_items_despite_supabase_row_cap(api):
    client, state = api
    state["items"] = [rental_item(index) for index in range(1305)]
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory", headers=HEADERS)
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1305
    assert len({item["id"] for item in items}) == 1305
    assert items[0]["code"] == "+00"
    assert items[-1]["variant"]["ski_details"]["length_cm"] == 164
    requests = [r for r in state["requests"] if r.url.path.endswith("rental_inventory")]
    assert [r.url.params["offset"] for r in requests] == ["0", "300", "600", "900", "1200", "1305"]


def test_rental_inventory_rejects_unassigned_site_before_reading_materials(api):
    client, state = api
    response = client.get(
        f"/api/v1/locations/{UNASSIGNED_LOCATION}/rental-inventory", headers=HEADERS,
    )
    assert response.status_code == 403
    assert not any("material" in r.url.path or "inventory" in r.url.path for r in state["requests"])


def test_rental_inventory_rechecks_revoked_access(api):
    client, state = api
    state["locations"] = [LOCATION_B]
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory", headers=HEADERS)
    assert response.status_code == 403


def test_rental_inventory_requires_login(api):
    client, state = api
    assert client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory").status_code == 401
    assert not state["requests"]


def test_rental_inventory_empty_does_not_return_demo_items(api):
    client, _ = api
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory", headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == {"categories": [], "items": [], "summary": {"currently_rented": 0, "currently_in_repair": 0}}


def test_rental_inventory_database_error(api):
    client, state = api
    state["inventory_unavailable"] = True
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory", headers=HEADERS)
    assert response.status_code == 503


CREATE_DATA = {
    "category_id": LOCATION_A, "group_id": LOCATION_A, "variant_id": LOCATION_A,
    "code": "+0001", "purchase_price": 120.5,
}


def test_catalog_contains_existing_groups_and_variants(api):
    client, state = api
    state["categories"] = [{"id": LOCATION_A, "code": "ski", "name": "Sci", "detail_type": "ski"}]
    state["groups"] = [{"id": LOCATION_A, "category_id": LOCATION_A, "name": "RACE"}]
    state["variants"] = [rental_item(0)["variant"]]
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-catalog", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["groups"][0]["name"] == "RACE"
    assert response.json()["variants"][0]["brand"] == "Brand"


def test_create_rental_item_uses_authenticated_atomic_rpc(api):
    client, state = api
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-inventory",
                           headers=HEADERS, json=CREATE_DATA)
    assert response.status_code == 201
    assert response.json()["code"] == "+0001"
    requests = [r for r in state["requests"] if r.method == "POST"]
    assert len(requests) == 1
    assert requests[0].url.path == "/rest/v1/rpc/skirenting_create_rental_item"


@pytest.mark.parametrize("field,value", [
    ("code", "  "), ("purchase_price", -1), ("variant_id", None),
    ("new_group", "Conflicting new group"), ("source_file", "forbidden.pdf"),
])
def test_create_rental_item_rejects_invalid_payload(api, field, value):
    client, state = api
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-inventory",
                           headers=HEADERS, json={**CREATE_DATA, field: value})
    assert response.status_code == 422
    assert not any(r.method == "POST" for r in state["requests"])


@pytest.mark.parametrize("code,status", [("23505", 409), ("42501", 403),
                                        ("22023", 422), ("PGRST202", 503)])
def test_create_rental_item_translates_database_errors(api, code, status):
    client, state = api
    state["rpc_error"] = code
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-inventory",
                           headers=HEADERS, json=CREATE_DATA)
    assert response.status_code == status
    if code == "PGRST202":
        assert "005_create_rental_item.sql" in response.json()["detail"]


def test_create_cannot_write_to_unassigned_site(api):
    client, state = api
    response = client.post(f"/api/v1/locations/{UNASSIGNED_LOCATION}/rental-inventory",
                           headers=HEADERS, json=CREATE_DATA)
    assert response.status_code == 403
    assert not any(r.method == "POST" for r in state["requests"])


def test_catalog_reports_missing_migration(api):
    client, state = api
    state["migration_missing"] = True
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-catalog", headers=HEADERS)
    assert response.status_code == 503
    assert "005_create_rental_item.sql" in response.json()["detail"]



def test_customer_list_loads_every_page_and_excludes_document_data(api):
    client, state = api
    state["customers"] = [
        {"id": str(UUID(int=index + 1)), "first_name": "Mario", "last_name": "Rossi",
         "email": None, "phone": "+39 00123", "notes": "Nota", "document_path": "private.jpg"}
        for index in range(1005)
    ]
    response = client.get("/api/v1/customers", headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()) == 1005
    assert response.json()[0]["phone"] == "+39 00123"
    assert "document_path" not in response.json()[0]
    requests = [r for r in state["requests"] if r.url.path == "/rest/v1/customers"]
    assert [r.url.params["offset"] for r in requests] == ["0", "300", "600", "900", "1005"]


def test_customer_list_empty_returns_no_samples(api):
    client, _ = api
    assert client.get("/api/v1/customers", headers=HEADERS).json() == []


def test_customer_list_requires_login(api):
    client, state = api
    assert client.get("/api/v1/customers").status_code == 401
    assert not state["requests"]


@pytest.mark.parametrize("missing", ["profile", "locations"])
def test_customer_list_requires_configured_operator(api, missing):
    client, state = api
    state[missing] = None if missing == "profile" else []
    assert client.get("/api/v1/customers", headers=HEADERS).status_code == 403
    assert not any(r.url.path == "/rest/v1/customers" for r in state["requests"])


@pytest.mark.parametrize("code", ["PGRST205", "42P01", "XX000"])
def test_customer_list_database_failure_is_not_an_empty_list(api, code):
    client, state = api
    state["customer_error"] = code
    response = client.get("/api/v1/customers", headers=HEADERS)
    assert response.status_code == 503
    if code != "XX000":
        assert "006_customers.sql" in response.json()["detail"]


NEW_CUSTOMER = {"first_name": " Mario ", "last_name": " Rossi ",
                "email": " mario@example.test ", "phone": "+39 001234", "notes": " Nota "}


def test_customer_create_and_directory_read(api):
    client, _ = api
    response = client.post("/api/v1/customers", headers=HEADERS, json=NEW_CUSTOMER)
    assert response.status_code == 201
    assert response.json() == {
        "id": USER_ID, "first_name": "Mario", "last_name": "Rossi",
        "email": "mario@example.test", "phone": "+39 001234", "notes": "Nota",
        "birth_date": None, "skill_level": None, "language": None, "country_code": None, "is_legacy": False,
    }
    assert client.get("/api/v1/customers", headers=HEADERS).json() == [{**response.json(), "booking_count": 0}]


def test_customer_create_optional_values_and_homonyms(api):
    client, _ = api
    for _ in range(2):
        response = client.post("/api/v1/customers", headers=HEADERS, json={
            "first_name": "Mario", "last_name": "Rossi", "email": " ", "phone": "", "notes": "",
        })
        assert response.status_code == 201
        assert response.json()["email"] is None
        assert response.json()["phone"] is None
        assert response.json()["notes"] is None


@pytest.mark.parametrize("field,value", [
    ("first_name", " "), ("last_name", ""), ("email", "invalid-email"),
    ("hotel", "Albergo"), ("id", USER_ID), ("document_path", "unverified.jpg"),
])
def test_customer_create_validates_fields(api, field, value):
    client, state = api
    response = client.post("/api/v1/customers", headers=HEADERS,
                           json={**NEW_CUSTOMER, field: value})
    assert response.status_code == 422
    assert not any(r.method == "POST" for r in state["requests"])


def test_customer_create_requires_login(api):
    client, state = api
    assert client.post("/api/v1/customers", json=NEW_CUSTOMER).status_code == 401
    assert not state["requests"]


@pytest.mark.parametrize("missing", ["profile", "locations"])
def test_customer_create_requires_configured_operator(api, missing):
    client, state = api
    state[missing] = None if missing == "profile" else []
    response = client.post("/api/v1/customers", headers=HEADERS, json=NEW_CUSTOMER)
    assert response.status_code == 403
    assert not any(r.method == "POST" for r in state["requests"])


@pytest.mark.parametrize("code,status", [("PGRST205", 503), ("42501", 403),
                                        ("23514", 422), ("XX000", 503)])
def test_customer_create_database_errors(api, code, status):
    client, state = api
    state["customer_error"] = code
    response = client.post("/api/v1/customers", headers=HEADERS, json=NEW_CUSTOMER)
    assert response.status_code == status
    assert "id" not in response.json()



def test_hotel_create_remove_and_restore_preserves_id(api):
    client, state = api
    response = client.post("/api/v1/hotels", headers=HEADERS, json={"name": " Hotel Test "})
    assert response.status_code == 201
    hotel = response.json()
    assert hotel["name"] == "Hotel Test"
    assert client.get("/api/v1/hotels", headers=HEADERS).json() == [hotel]
    assert client.delete(f"/api/v1/hotels/{hotel['id']}", headers=HEADERS).status_code == 204
    assert client.get("/api/v1/hotels", headers=HEADERS).json() == []
    assert state["hotels"][0]["is_active"] is False
    restored = client.post("/api/v1/hotels", headers=HEADERS, json={"name": "HOTEL TEST"})
    assert restored.status_code == 201
    assert restored.json()["id"] == hotel["id"]
    assert restored.json()["is_active"] is True
    assert len(state["hotels"]) == 1
    assert not any(r.method == "DELETE" for r in state["requests"])


def test_hotel_duplicate_name_is_rejected(api):
    client, _ = api
    assert client.post("/api/v1/hotels", headers=HEADERS, json={"name": "Albergo"}).status_code == 201
    assert client.post("/api/v1/hotels", headers=HEADERS, json={"name": "albergo"}).status_code == 409


@pytest.mark.parametrize("name", [" ", "X" * 201])
def test_hotel_name_validation(api, name):
    client, _ = api
    assert client.post("/api/v1/hotels", headers=HEADERS, json={"name": name}).status_code == 422


def test_hotel_list_includes_all_pages(api):
    client, state = api
    state["hotels"] = [{"id": str(UUID(int=index + 1)), "name": str(index), "is_active": True}
                       for index in range(605)]
    assert len(client.get("/api/v1/hotels", headers=HEADERS).json()) == 605


def test_hotel_removal_missing_id(api):
    client, _ = api
    assert client.delete(f"/api/v1/hotels/{LOCATION_A}", headers=HEADERS).status_code == 404


def test_hotel_routes_require_login(api):
    client, state = api
    assert client.get("/api/v1/hotels").status_code == 401
    assert client.post("/api/v1/hotels", json={"name": "Test"}).status_code == 401
    assert client.delete(f"/api/v1/hotels/{LOCATION_A}").status_code == 401
    assert not state["requests"]


@pytest.mark.parametrize("missing", ["profile", "locations"])
def test_hotel_writes_require_configured_operator(api, missing):
    client, state = api
    state[missing] = None if missing == "profile" else []
    assert client.post("/api/v1/hotels", headers=HEADERS, json={"name": "Test"}).status_code == 403
    assert client.delete(f"/api/v1/hotels/{LOCATION_A}", headers=HEADERS).status_code == 403
    assert not any(r.url.path == "/rest/v1/hotels" for r in state["requests"])


@pytest.mark.parametrize("code,status", [("42501", 403), ("PGRST205", 503), ("23505", 409)])
def test_hotel_database_errors(api, code, status):
    client, state = api
    state["hotel_error"] = code
    assert client.post("/api/v1/hotels", headers=HEADERS, json={"name": "Test"}).status_code == status



def test_hotel_create_and_edit_discount(api):
    client, _ = api
    created = client.post("/api/v1/hotels", headers=HEADERS,
                          json={"name": "Convenzionato", "discount": 15}).json()
    assert created["discount"] == 15
    response = client.patch(f"/api/v1/hotels/{created['id']}", headers=HEADERS,
                            json={"discount": 12.5})
    assert response.status_code == 200
    assert response.json()["discount"] == 12.5
    assert client.get("/api/v1/hotels", headers=HEADERS).json()[0]["discount"] == 12.5
    assert client.delete(f"/api/v1/hotels/{created['id']}", headers=HEADERS).status_code == 204
    response = client.patch(f"/api/v1/hotels/{created['id']}", headers=HEADERS,
                            json={"discount": 10})
    assert response.status_code == 404
    restored = client.post("/api/v1/hotels", headers=HEADERS,
                           json={"name": "Convenzionato", "discount": 20})
    assert restored.json()["id"] == created["id"]
    assert restored.json()["discount"] == 20


@pytest.mark.parametrize("discount", [-1, 100.01, 12.345, None, "invalid"])
def test_hotel_discount_validation(api, discount):
    client, state = api
    assert client.post("/api/v1/hotels", headers=HEADERS,
                       json={"name": "Test", "discount": discount}).status_code == 422
    assert client.patch(f"/api/v1/hotels/{LOCATION_A}", headers=HEADERS,
                        json={"discount": discount}).status_code == 422
    assert not any(r.method in ("POST", "PATCH") for r in state["requests"])


@pytest.mark.parametrize("discount", [0, 100])
def test_hotel_discount_boundaries(api, discount):
    client, _ = api
    response = client.post("/api/v1/hotels", headers=HEADERS,
                           json={"name": "Test", "discount": discount})
    assert response.status_code == 201
    assert response.json()["discount"] == discount


def test_hotel_discount_update_auth_and_scope(api):
    client, state = api
    path = f"/api/v1/hotels/{LOCATION_A}"
    assert client.patch(path, json={"discount": 15}).status_code == 401
    state["locations"] = []
    assert client.patch(path, headers=HEADERS, json={"discount": 15}).status_code == 403
    assert not any(r.method == "PATCH" for r in state["requests"])


def test_hotel_discount_missing_migration(api):
    client, state = api
    state["hotel_error"] = "42703"
    response = client.get("/api/v1/hotels", headers=HEADERS)
    assert response.status_code == 503
    assert "009" in response.json()["detail"]


RATE_PRICES = {
    "daily_price_1_day": 20, "daily_price_2_days": 18, "daily_price_3_days": 16,
    "daily_price_4_days": None, "daily_price_5_days": 0, "daily_price_6_days": 12.5,
    "daily_price_7_plus_days": 10,
}


def rate_row(index=1):
    return {
        "id": str(UUID(int=index)), "group_id": LOCATION_A, **RATE_PRICES,
        "group": {"id": LOCATION_A, "name": "RACE",
                  "category": {"id": LOCATION_A, "code": "ski", "name": "Sci"}},
    }


def test_rental_rates_list_all_pages_and_prices(api):
    client, state = api
    state["rates"] = [rate_row(index + 1) for index in range(1005)]
    response = client.get("/api/v1/rental-rates", headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()["rates"]) == 1005
    assert response.json()["rates"][0]["daily_price_5_days"] == 0
    assert response.json()["rates"][0]["daily_price_4_days"] is None


def test_rental_rate_update_preserves_daily_prices_and_can_clear_a_price(api):
    client, state = api
    state["rates"] = [rate_row()]
    payload = {**RATE_PRICES, "daily_price_2_days": 17.5, "daily_price_7_plus_days": None}
    response = client.patch(f"/api/v1/rental-rates/{rate_row()['id']}", headers=HEADERS, json=payload)
    assert response.status_code == 200
    assert response.json()["daily_price_2_days"] == 17.5
    assert response.json()["daily_price_7_plus_days"] is None
    assert response.json()["daily_price_5_days"] == 0
    assert len(state["rates"]) == 1


@pytest.mark.parametrize("price", [-1, 12.345, 10000000000, "invalid"])
def test_rental_rate_rejects_invalid_prices(api, price):
    client, state = api
    response = client.patch(f"/api/v1/rental-rates/{LOCATION_A}", headers=HEADERS,
                            json={**RATE_PRICES, "daily_price_1_day": price})
    assert response.status_code == 422
    assert not any(r.method == "PATCH" for r in state["requests"])


def test_rental_rate_cannot_change_group_or_omit_columns(api):
    client, _ = api
    path = f"/api/v1/rental-rates/{LOCATION_A}"
    assert client.patch(path, headers=HEADERS, json={**RATE_PRICES, "group_id": LOCATION_B}).status_code == 422
    assert client.patch(path, headers=HEADERS, json={"daily_price_1_day": 10}).status_code == 422


def test_rental_rates_require_login_and_configured_operator(api):
    client, state = api
    assert client.get("/api/v1/rental-rates").status_code == 401
    assert client.patch(f"/api/v1/rental-rates/{LOCATION_A}", json=RATE_PRICES).status_code == 401
    state["locations"] = []
    assert client.get("/api/v1/rental-rates", headers=HEADERS).status_code == 403
    assert client.patch(f"/api/v1/rental-rates/{LOCATION_A}", headers=HEADERS, json=RATE_PRICES).status_code == 403


def test_rental_rates_report_missing_migration_and_missing_row(api):
    client, state = api
    state["rate_error"] = "PGRST205"
    response = client.get("/api/v1/rental-rates", headers=HEADERS)
    assert response.status_code == 503
    assert "010" in response.json()["detail"]
    del state["rate_error"]
    assert client.patch(f"/api/v1/rental-rates/{LOCATION_A}", headers=HEADERS, json=RATE_PRICES).status_code == 404



def test_rental_item_transfer_checks_both_locations_and_uses_atomic_rpc(api):
    client, state = api
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{USER_ID}/transfer",
                           headers=HEADERS, json={"destination_location_id": LOCATION_B})
    assert response.status_code == 200
    assert response.json() == {"id": USER_ID, "code": "+001",
                               "from_location_id": LOCATION_A, "to_location_id": LOCATION_B}
    checks = [r.url.params.get("location_id") for r in state["requests"]
              if r.url.path == "/rest/v1/operator_locations"]
    assert checks == [f"eq.{LOCATION_A}", f"eq.{LOCATION_B}"]
    assert len([r for r in state["requests"] if r.method == "POST"]) == 1


@pytest.mark.parametrize("source,target,status", [
    (LOCATION_A, UNASSIGNED_LOCATION, 403),
    (UNASSIGNED_LOCATION, LOCATION_B, 403),
    (LOCATION_A, LOCATION_A, 422),
])
def test_rental_item_transfer_rejects_unauthorized_or_same_site(api, source, target, status):
    client, state = api
    response = client.post(f"/api/v1/locations/{source}/rental-inventory/{USER_ID}/transfer",
                           headers=HEADERS, json={"destination_location_id": target})
    assert response.status_code == status
    assert not any(r.method == "POST" for r in state["requests"])


@pytest.mark.parametrize("code,status", [("PGRST202", 503), ("42501", 403), ("P0002", 404),
                                        ("23514", 409), ("55000", 409)])
def test_rental_item_transfer_database_guards(api, code, status):
    client, state = api
    state["transfer_error"] = code
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{USER_ID}/transfer",
                           headers=HEADERS, json={"destination_location_id": LOCATION_B})
    assert response.status_code == status
    if code == "PGRST202":
        assert "011" in response.json()["detail"]


def test_rental_item_transfer_requires_login_and_valid_payload(api):
    client, state = api
    path = f"/api/v1/locations/{LOCATION_A}/rental-inventory/{USER_ID}/transfer"
    assert client.post(path, json={"destination_location_id": LOCATION_B}).status_code == 401
    assert client.post(path, headers=HEADERS, json={"destination_location_id": "invalid"}).status_code == 422
    assert client.post(path, headers=HEADERS, json={"destination_location_id": LOCATION_B,
                       "code": "overwrite"}).status_code == 422
    assert not any(r.method == "POST" for r in state["requests"])



def test_rental_quote_uses_actual_stock_group_prices_and_hotel_discount(api):
    client, state = api
    state["items"] = [rental_item(0), rental_item(1)]
    state["rates"] = [rate_row()]
    state["hotels"] = [{"id": LOCATION_B, "name": "Albergo", "is_active": True, "discount": 15}]
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-quote", headers=HEADERS, json={
        "starts_on": "2026-12-01", "ends_on": "2026-12-03", "hotel_id": LOCATION_B,
        "inventory_ids": [row["id"] for row in state["items"]],
    })
    assert response.status_code == 200
    body = response.json()
    assert body["days"] == 3
    assert body["subtotal"] == "96"
    assert body["total"] == "81.60"
    assert body["discount_amount"] == "14.40"
    assert body["items"][0]["daily_price"] == "16"
    assert not any(r.method != "GET" for r in state["requests"])


@pytest.mark.parametrize("issue", ["moved", "disabled", "removed_hotel"])
def test_rental_quote_rejects_stale_selection(api, issue):
    client, state = api
    state["items"] = [rental_item(0)]
    data = {"starts_on": "2026-12-01", "ends_on": "2026-12-03",
            "inventory_ids": [state["items"][0]["id"]]}
    if issue == "moved":
        state["items"] = []
    if issue == "disabled":
        state["items"][0]["is_bookable"] = False
    if issue == "removed_hotel":
        data["hotel_id"] = LOCATION_B
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-quote", headers=HEADERS, json=data)
    assert response.status_code == 409


def test_rental_quote_preserves_missing_prices_and_access_controls(api):
    client, state = api
    state["items"] = [rental_item(0)]
    data = {"starts_on": "2026-12-01", "ends_on": "2026-12-03",
            "inventory_ids": [state["items"][0]["id"]]}
    path = f"/api/v1/locations/{LOCATION_A}/rental-quote"
    assert client.post(path, json=data).status_code == 401
    assert client.post(f"/api/v1/locations/{UNASSIGNED_LOCATION}/rental-quote",
                       headers=HEADERS, json=data).status_code == 403
    body = client.post(path, headers=HEADERS, json=data).json()
    assert body["total"] is None
    assert body["missing_rate_codes"] == ["+00"]
    assert client.post(path, headers=HEADERS, json={**data, "total": 1}).status_code == 422


BOOKING_DATA = {
    "booking_id": USER_ID, "customer_id": USER_ID, "starts_on": "2026-12-01", "ends_on": "2026-12-03",
    "inventory_ids": [LOCATION_A], "hotel_id": None, "expected_total": "100.00", "payment": None,
}


def test_daily_pack_exclusions_use_versioned_rpc_and_require_migration(api):
    client, state = api
    body = {**BOOKING_DATA, 'standalone_line_keys': [LOCATION_A]}
    path = f'/api/v1/locations/{LOCATION_A}/rental-bookings'
    assert client.post(path, headers=HEADERS, json=body).status_code == 201
    assert state['confirmation_payload']['p_data']['standalone_line_keys'] == [LOCATION_A]
    assert any(request.url.path.endswith('skirenting_confirm_rental_booking_with_pack_choices') for request in state['requests'])
    state['confirmation_error'] = 'PGRST202'
    response = client.post(path, headers=HEADERS, json=body)
    assert response.status_code == 503 and '042_manual_pack_exclusions.sql' in response.json()['detail']


@pytest.mark.parametrize('choices', [[USER_ID], [LOCATION_A, LOCATION_A], [f'{LOCATION_A}:0']])
def test_pack_exclusions_must_identify_distinct_selected_rows(api, choices):
    client, state = api
    response = client.post(f'/api/v1/locations/{LOCATION_A}/rental-bookings', headers=HEADERS,
                           json={**BOOKING_DATA, 'standalone_line_keys': choices})
    assert response.status_code == 422
    assert 'confirmation_payload' not in state


def test_confirm_booking_converts_italian_payment_time_and_calls_one_rpc(api):
    client, state = api
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-bookings", headers=HEADERS,
        json={**BOOKING_DATA, "payment": {"amount": "30.00", "payment_method": "Carta",
                                        "paid_at_local": "2026-11-21T14:30", "notes": None}})
    assert response.status_code == 201
    assert response.json()["booking_number"] == 125
    assert state["confirmation_payload"]["p_data"]["payment"]["paid_at"] == "2026-11-21T13:30:00+00:00"
    assert len([r for r in state["requests"] if r.method == "POST"]) == 1


@pytest.mark.parametrize("code,status", [("P0001", 409), ("PGRST202", 503), ("42501", 403), ("23514", 422)])
def test_confirm_booking_errors(api, code, status):
    client, state = api
    state["confirmation_error"] = code
    response = client.post(f"/api/v1/locations/{LOCATION_A}/rental-bookings", headers=HEADERS, json=BOOKING_DATA)
    assert response.status_code == status


def test_confirm_booking_access_and_nonexistent_local_time(api):
    client, state = api
    path = f"/api/v1/locations/{LOCATION_A}/rental-bookings"
    assert client.post(path, json=BOOKING_DATA).status_code == 401
    assert client.post(f"/api/v1/locations/{UNASSIGNED_LOCATION}/rental-bookings", headers=HEADERS,
                       json=BOOKING_DATA).status_code == 403
    response = client.post(path, headers=HEADERS, json={**BOOKING_DATA, "payment": {
        "amount": "30", "payment_method": "Carta", "paid_at_local": "2026-03-29T02:30"}})
    assert response.status_code == 422
    assert not any(r.method == "POST" for r in state["requests"])



def test_booking_notes_are_optional_normalized_and_returned(api):
    client, state = api
    path = f"/api/v1/locations/{LOCATION_A}/rental-bookings"
    response = client.post(path, headers=HEADERS, json={**BOOKING_DATA, "notes": " Ritiro ore 9\nDue persone "})
    assert response.status_code == 201
    assert response.json()["notes"] == "Ritiro ore 9\nDue persone"
    assert state["confirmation_payload"]["p_data"]["notes"] == "Ritiro ore 9\nDue persone"
    response = client.post(path, headers=HEADERS, json={**BOOKING_DATA, "notes": " "})
    assert response.json()["notes"] is None
    assert "notes" not in state["confirmation_payload"]["p_data"]
    assert client.post(path, headers=HEADERS, json={**BOOKING_DATA, "notes": "X" * 5001}).status_code == 422



def history_header(index=1, status="confirmed"):
    return {
        "id": str(UUID(int=index)), "booking_number": index, "customer_id": USER_ID,
        "location_id": LOCATION_A, "customer": {"id": USER_ID, "first_name": "Mario", "last_name": "Rossi",
            "email": "mario@example.test", "phone": "+39 00123", "notes": "Nota cliente"},
        "hotel": {"id": LOCATION_B, "name": "Albergo"},
        "starts_on": "2026-12-01", "ends_on": "2026-12-03", "status": status,
        "discount_percent": 15, "notes": "Nota prenotazione", "created_by": USER_ID,
        "created_at": "2026-11-21T10:00:00Z", "updated_at": "2026-11-21T10:00:00Z",
    }


def history_children(booking_id):
    items = [{"id": str(UUID(int=100 + i)), "booking_id": booking_id, "rental_inventory_id": USER_ID,
              "code_snapshot": f"CODE{i}", "brand_snapshot": "Marca storica", "model_snapshot": "Modello",
              "size_snapshot": "164 cm", "daily_price": None, "amount": amount,
              "delivered_at": None, "returned_at": None,
              "created_at": "2026-11-21T10:00:00Z", "updated_at": "2026-11-21T10:00:00Z"}
             for i, amount in enumerate([40, 60])]
    payments = [{"id": str(UUID(int=200 + i)), "booking_id": booking_id, "payment_method": "Carta",
                 "amount": amount, "paid_at": "2026-11-21T11:30:00Z", "created_by": USER_ID,
                 "notes": "Nota pagamento", "created_at": "2026-11-21T12:00:00Z"}
                for i, amount in enumerate([20, 30])]
    return items, payments


def test_history_lists_all_statuses_and_keeps_independent_money_totals(api):
    client, state = api
    state["bookings"] = [history_header(), history_header(2, "completed")]
    state["history_items"], state["history_payments"] = history_children(state["bookings"][0]["id"])
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings?scope=all", headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    assert body[0]["subtotal"] == "100"
    assert body[0]["total"] == "85.00"
    assert body[0]["paid_amount"] == "50"
    assert body[0]["balance"] == "35.00"
    assert body[0]["item_count"] == 2
    assert body[0]["returned_item_count"] == 0
    history = client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings?scope=history", headers=HEADERS)
    assert [r["status"] for r in history.json()] == ["completed"]


def test_history_details_include_snapshots_notes_and_payment_times(api):
    client, state = api
    header = history_header()
    state["bookings"] = [header]
    state["history_items"], state["history_payments"] = history_children(header["id"])
    state["history_items"][0]['returned_at'] = '2026-12-03T10:00:00Z'
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings/{header['id']}", headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["returned_item_count"] == 1
    assert body["notes"] == "Nota prenotazione"
    assert body["customer"]["notes"] == "Nota cliente"
    assert body["items"][0]["brand_snapshot"] == "Marca storica"
    assert body["payments"][0]["notes"] == "Nota pagamento"
    assert body["payments"][0]["paid_at"] == "2026-11-21T11:30:00Z"
    assert all(r.method == "GET" for r in state["requests"])


def test_history_reads_all_header_and_child_pages(api):
    client, state = api
    state["bookings"] = [history_header(i + 1) for i in range(1005)]
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings", headers=HEADERS)
    assert response.status_code == 200 and len(response.json()) == 1005
    first = state["bookings"][0]
    row = history_children(first["id"])[1][0]
    state["history_payments"] = [{**row, "id": str(UUID(int=3000 + i)), "amount": 1} for i in range(1005)]
    detail = client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings/{first['id']}", headers=HEADERS)
    assert detail.status_code == 200
    assert len(detail.json()["payments"]) == 1005
    assert detail.json()["paid_amount"] == "1005"


def test_history_access_empty_and_missing_booking(api):
    client, state = api
    path = f"/api/v1/locations/{LOCATION_A}/rental-bookings"
    assert client.get(path).status_code == 401
    assert client.get(f"/api/v1/locations/{UNASSIGNED_LOCATION}/rental-bookings", headers=HEADERS).status_code == 403
    assert client.get(path, headers=HEADERS).json() == []
    assert client.get(f"{path}/{USER_ID}", headers=HEADERS).status_code == 404
    assert not any(r.url.path.endswith("rental_booking_items") for r in state["requests"])
    state["history_error"] = "PGRST205"
    assert client.get(path, headers=HEADERS).status_code == 503


def test_selection_hides_outstanding_and_overlapping_items_without_hiding_stock(api):
    client, state = api
    state['items'] = [rental_item(i) for i in range(9)]
    rows = []
    # Same availability rule as atomic confirmation, including inclusive boundaries.
    for i, (status, start, end, delivered, returned) in enumerate([
        ('confirmed', '2026-12-01', '2026-12-03', None, None),
        ('preparing', '2026-12-03', '2026-12-05', None, None),
        ('active', '2026-10-01', '2026-10-02', None, None),
        ('completed', '2026-10-01', '2026-10-02', '2026-10-01T08:00:00Z', None),
        ('confirmed', '2026-12-06', '2026-12-07', None, None),
        ('cancelled', '2026-12-01', '2026-12-03', None, None),
        ('completed', '2026-12-01', '2026-12-03', None, None),
        ('active', '2026-12-01', '2026-12-03', '2026-12-01T08:00:00Z', '2026-12-02T08:00:00Z'),
    ]):
        rows.append({'id': str(i), 'rental_inventory_id': state['items'][i]['id'],
                     'delivered_at': delivered, 'returned_at': returned,
                     'booking': {'status': status, 'starts_on': start, 'ends_on': end}})
    state['availability_items'] = rows
    path = f'/api/v1/locations/{LOCATION_A}/rental-inventory'
    response = client.get(path + '?available_only=true&starts_on=2026-12-03&ends_on=2026-12-04', headers=HEADERS)
    assert response.status_code == 200
    assert [i['id'] for i in response.json()['items']] == [i['id'] for i in state['items'][4:]]
    assert len(client.get(path, headers=HEADERS).json()['items']) == 9


def test_selection_defaults_to_today_and_does_not_ignore_availability_errors(api):
    client, state = api
    state['items'] = [rental_item(0)]
    state['availability_items'] = [{'id': 'line', 'rental_inventory_id': rental_item(0)['id'],
        'delivered_at': None, 'booking': {'status': 'active', 'starts_on': '2020-01-01', 'ends_on': '2020-01-02'}}]
    path = f'/api/v1/locations/{LOCATION_A}/rental-inventory?available_only=true'
    assert client.get(path, headers=HEADERS).json()['items'] == []
    state['availability_error'] = True
    assert client.get(path, headers=HEADERS).status_code == 503
    for query in ('&starts_on=2026-12-01', '&starts_on=2026-12-03&ends_on=2026-12-01'):
        assert client.get(path + query, headers=HEADERS).status_code == 422
    state['requests'].clear()
    assert client.get(path.replace(LOCATION_A, UNASSIGNED_LOCATION), headers=HEADERS).status_code == 403
    assert not any('rental_booking_items' in r.url.path for r in state['requests'])


def test_selection_reads_every_assignment_and_inventory_chunk(api):
    client, state = api
    state['items'] = [rental_item(i) for i in range(101)]
    state['availability_items'] = [{'id': str(i), 'rental_inventory_id': rental_item(0 if i < 1004 else 100)['id'],
        'delivered_at': None, 'booking': {'status': 'active', 'starts_on': '2020-01-01', 'ends_on': '2020-01-02'}}
        for i in range(1005)]
    response = client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory?available_only=true', headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()['items']) == 99
    assert {rental_item(0)['id'], rental_item(100)['id']}.isdisjoint({i['id'] for i in response.json()['items']})
    requests = [r for r in state['requests'] if r.url.path.endswith('rental_booking_items')]
    assert any(r.url.params['offset'] == '900' for r in requests)


def test_today_returns_filters_date_status_and_outstanding_items(api, monkeypatch):
    from datetime import date
    monkeypatch.setattr('app.services.rental_history_service.current_return_date', lambda: date(2026, 11, 21))
    client, state = api
    bookings, items = [], []
    cases = [
        ('confirmed', '2026-11-21', [False]),
        ('preparing', '2026-11-21', [False]),
        ('active', '2026-11-21', [True, False]),
        ('active', '2026-11-20', [False]),
        ('active', '2026-11-22', [False]),
        ('cancelled', '2026-11-21', [False]),
        ('completed', '2026-11-21', [True]),
        ('active', '2026-11-21', [True]),
        ('confirmed', '2026-11-21', []),
    ]
    for index, (status, ends_on, returned) in enumerate(cases):
        header = {**history_header(index + 1, status), 'starts_on': '2026-11-01', 'ends_on': ends_on}
        bookings.append(header)
        for line_index, is_returned in enumerate(returned):
            line = history_children(header['id'])[0][line_index]
            items.append({**line, 'returned_at': '2026-11-21T08:00:00Z' if is_returned else None})
    state.update(bookings=bookings, history_items=items)
    response = client.get(f'/api/v1/locations/{LOCATION_A}/rental-returns', headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body['due_on'] == '2026-11-21'
    assert [row['id'] for row in body['bookings']] == [header['id'] for header in [bookings[3],*bookings[:3], *bookings[6:8]]]
    partial=next(row for row in body['bookings'] if row['id']==bookings[2]['id'])
    assert len(partial['items']) == 2
    assert partial['items'][0]['returned_at'] is not None
    assert partial['items'][1]['returned_at'] is None
    assert all(r.method == 'GET' for r in state['requests'])


def test_today_returns_security_empty_errors_and_pagination(api, monkeypatch):
    from datetime import date
    monkeypatch.setattr('app.services.rental_history_service.current_return_date', lambda: date(2026, 11, 21))
    client, state = api
    path = f'/api/v1/locations/{LOCATION_A}/rental-returns'
    assert client.get(path).status_code == 401
    assert client.get(path.replace(LOCATION_A, UNASSIGNED_LOCATION), headers=HEADERS).status_code == 403
    assert not any(r.url.path.endswith('rental_bookings') for r in state['requests'])
    assert client.get(path, headers=HEADERS).json() == {'due_on': '2026-11-21', 'bookings': []}
    state['history_error'] = 'PGRST205'
    assert client.get(path, headers=HEADERS).status_code == 503
    state.pop('history_error')
    state['bookings'] = [{**history_header(i + 1), 'starts_on':'2026-11-01', 'ends_on': '2026-11-21'} for i in range(305)]
    state['history_items'] = [history_children(h['id'])[0][0] for h in state['bookings']]
    state['history_items'] += [{**state['history_items'][0], 'id': str(UUID(int=10000 + i))} for i in range(1005)]
    response = client.get(path, headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()['bookings']) == 305
    assert len(response.json()['bookings'][0]['items']) == 1006


def test_return_day_uses_italian_timezone(monkeypatch):
    from datetime import datetime, date, timezone
    from app.services import rental_history_service
    class FixedTime:
        @staticmethod
        def now(tz):
            return datetime(2026, 11, 20, 23, 30, tzinfo=timezone.utc).astimezone(tz)
    monkeypatch.setattr(rental_history_service, 'datetime', FixedTime)
    assert rental_history_service.current_return_date() == date(2026, 11, 21)


def test_register_return_calls_atomic_rpc_and_returns_updated_booking(api):
    client, state = api
    header = history_header()
    state['bookings'] = [header]
    state['history_items'], state['history_payments'] = history_children(header['id'])
    request_id = USER_ID
    response = client.post(f'/api/v1/locations/{LOCATION_A}/rental-returns', headers=HEADERS,
                           json={'request_id': request_id, 'code': ' +001 '})
    assert response.status_code == 200
    assert state['return_payload'] == {'p_request_id': request_id, 'p_location_id': LOCATION_A, 'p_code': '+001'}
    assert response.json()['id'] == header['id']
    assert response.json()['balance'] == '35.00'


@pytest.mark.parametrize('error,status', [('PGRST202',503),('42501',403),('P0001',409),('P0002',409),('22023',422)])
def test_register_return_maps_errors_and_authorizes_before_writing(api, error, status):
    client, state = api
    path = f'/api/v1/locations/{LOCATION_A}/rental-returns'
    data = {'request_id': USER_ID, 'code': '+001'}
    assert client.post(path, json=data).status_code == 401
    assert client.post(path.replace(LOCATION_A, UNASSIGNED_LOCATION), headers=HEADERS, json=data).status_code == 403
    assert 'return_payload' not in state
    assert client.post(path, headers=HEADERS, json={**data, 'code': '  '}).status_code == 422
    state['return_error'] = error
    assert client.post(path, headers=HEADERS, json=data).status_code == status


def test_return_payment_records_italian_timestamp_and_returns_updated_balance(api):
    client, state = api
    header = history_header()
    state['bookings'] = [header]
    state['history_items'], state['history_payments'] = history_children(header['id'])
    data = {'payment_id': USER_ID, 'amount': '35.00', 'payment_method': ' Carta ', 'paid_at_local': '2026-11-21T14:30', 'notes': 'Saldo'}
    response = client.post(f'/api/v1/locations/{LOCATION_A}/rental-bookings/{header["id"]}/payments', headers=HEADERS, json=data)
    assert response.status_code == 200
    assert state['payment_payload']['p_data'] == {'amount': '35.00', 'payment_method': 'Carta', 'notes': 'Saldo', 'paid_at': '2026-11-21T13:30:00+00:00'}
    assert state['payment_payload']['p_payment_id'] == USER_ID


@pytest.mark.parametrize('code,status', [('PGRST202',503),('42501',403),('P0001',409),('P0002',409),('22023',422)])
def test_return_payment_security_validation_and_errors(api, code, status):
    client, state = api
    path = f'/api/v1/locations/{LOCATION_A}/rental-bookings/{USER_ID}/payments'
    data = {'payment_id': USER_ID, 'amount': '10', 'payment_method': 'Carta', 'paid_at_local': '2026-11-21T14:30'}
    assert client.post(path, json=data).status_code == 401
    assert client.post(path.replace(LOCATION_A, UNASSIGNED_LOCATION), headers=HEADERS, json=data).status_code == 403
    for changes in [{'amount':'0'}, {'amount':'NaN'}, {'amount':'1.001'}, {'payment_method':' '}, {'paid_at_local':'2026-03-29T02:30'}]:
        assert client.post(path, headers=HEADERS, json={**data, **changes}).status_code == 422
    assert 'payment_payload' not in state
    state['payment_error'] = code
    assert client.post(path, headers=HEADERS, json=data).status_code == status


def test_customer_profile_fields_are_normalized_and_returned(api):
    client, state = api
    data = {**NEW_CUSTOMER, 'birth_date': '1990-04-15', 'skill_level': ' INTERMEDIATE ', 'language': ' it ', 'country_code': ' ch '}
    response = client.post('/api/v1/customers', headers=HEADERS, json=data)
    assert response.status_code == 201
    body = response.json()
    assert {key: body[key] for key in ['birth_date','skill_level','language','country_code']} == {
        'birth_date':'1990-04-15', 'skill_level':'intermediate', 'language':'IT', 'country_code':'CH'}
    assert client.get('/api/v1/customers', headers=HEADERS).json() == [{**body, 'booking_count': 0}]
    payload = json.loads(next(r.content for r in state['requests'] if r.method == 'POST'))
    assert payload['birth_date'] == '1990-04-15'


@pytest.mark.parametrize('field,value', [
    ('birth_date','9999-01-01'), ('birth_date','2001-02-29'), ('skill_level','advanced'),
    ('language','italiano'), ('country_code','I1'), ('eta',30), ('pagato','100'), ('stagionale',True),
])
def test_customer_profile_rejects_invalid_and_unapproved_import_fields(api, field, value):
    client, state = api
    response = client.post('/api/v1/customers', headers=HEADERS, json={**NEW_CUSTOMER, field:value})
    assert response.status_code == 422
    assert not any(r.method == 'POST' for r in state['requests'])


def test_customer_profile_empty_values_and_missing_migration(api):
    client, state = api
    response = client.post('/api/v1/customers', headers=HEADERS, json={**NEW_CUSTOMER,
        'birth_date':'', 'skill_level':' ', 'language':' ', 'country_code':''})
    assert response.status_code == 201
    assert all(response.json()[field] is None for field in ['birth_date','skill_level','language','country_code'])
    state['customer_error'] = '42703'
    assert '015_customer_profile_fields.sql' in client.get('/api/v1/customers', headers=HEADERS).json()['detail']
    assert '015_customer_profile_fields.sql' in client.post('/api/v1/customers', headers=HEADERS, json=NEW_CUSTOMER).json()['detail']


def test_edit_customer_changes_only_provided_fields_and_preserves_legacy_empty_names(api):
    client, state = api
    state['customers'] = [{'id':USER_ID, 'first_name':'', 'last_name':'', 'is_legacy':True,
                           'email':'legacy email', 'phone':'000123', 'notes':None}]
    path = f'/api/v1/customers/{USER_ID}'
    response = client.patch(path, headers=HEADERS, json={'notes':'Corretta', 'birth_date':'1990-04-15'})
    assert response.status_code == 200
    assert response.json()['first_name'] == '' and response.json()['is_legacy'] is True
    assert response.json()['email'] == 'legacy email'
    assert response.json()['phone'] == '000123'
    assert state['customers'][0]['birth_date'] == '1990-04-15'
    assert client.patch(path, headers=HEADERS, json={'first_name':'Mario','last_name':'Rossi'}).status_code == 200
    assert client.patch(path, headers=HEADERS, json={'email':None}).json()['email'] is None
    state['customers'][0]['is_legacy'] = False
    assert client.patch(path, headers=HEADERS, json={'first_name':''}).status_code == 422


def test_deleted_customer_is_hidden_and_no_longer_editable(api):
    client, state = api
    state['customers'] = [{'id':USER_ID, 'first_name':'Mario', 'last_name':'Rossi'}]
    path = f'/api/v1/customers/{USER_ID}'
    assert client.delete(path, headers=HEADERS).status_code == 204
    assert client.delete(path, headers=HEADERS).status_code == 204
    assert client.get('/api/v1/customers', headers=HEADERS).json() == []
    assert client.patch(path, headers=HEADERS, json={'notes':'Modifica tardiva'}).status_code == 404
    assert client.delete(f'/api/v1/customers/{LOCATION_A}', headers=HEADERS).status_code == 404
    assert len(state['customers']) == 1  # Rimane disponibile per lo storico.


@pytest.mark.parametrize('payload', [{}, {'first_name':None}, {'email':'invalid'}, {'is_legacy':True}, {'deleted_at':'2026-11-21'}, {'birth_date':'9999-01-01'}])
def test_edit_customer_validates_fields_and_authorization(api, payload):
    client, state = api
    path = f'/api/v1/customers/{USER_ID}'
    assert client.patch(path, json={'notes':'Nota'}).status_code == 401
    assert client.delete(path).status_code == 401
    assert client.patch(path, headers=HEADERS, json=payload).status_code == 422
    assert not any(r.method == 'PATCH' for r in state['requests'])
    state['profile'] = None
    assert client.patch(path, headers=HEADERS, json={'notes':'Nota'}).status_code == 403
    assert client.delete(path, headers=HEADERS).status_code == 403
    assert 'delete_customer_payload' not in state


@pytest.mark.parametrize('code,status', [('PGRST202',503), ('42501',403), ('P0002',404), ('23514',422)])
def test_customer_management_errors(api, code, status):
    client, state = api
    state['customer_error'] = code
    path = f'/api/v1/customers/{USER_ID}'
    response = client.delete(path, headers=HEADERS)
    assert response.status_code == status
    if code == 'PGRST202':
        assert '017_customer_management.sql' in response.json()['detail']
    assert client.patch(path, headers=HEADERS, json={'notes':'Nota'}).status_code == status


def test_customer_bookings_are_scoped_ordered_and_use_saved_prices(api):
    client, state = api
    customer = {'id':USER_ID,'first_name':'Mario','last_name':'Rossi'}
    state['customers'] = [customer]
    older = {**history_header(1), 'starts_on':'2026-10-01','ends_on':'2026-10-02'}
    newer = {**history_header(2), 'location_id':LOCATION_B,'starts_on':'2026-11-20','ends_on':'2026-11-22'}
    other_customer = {**history_header(3), 'customer_id':LOCATION_B}
    other_site = {**history_header(4), 'location_id':UNASSIGNED_LOCATION}
    state['bookings'] = [older,other_site,newer,other_customer]
    state['history_items'],state['history_payments'] = history_children(newer['id'])
    response = client.get(f'/api/v1/customers/{USER_ID}/bookings',headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body['booking_count'] == 2
    assert [row['id'] for row in body['bookings']] == [newer['id'],older['id']]
    assert body['bookings'][0]['total'] == '85.00'
    assert body['bookings'][0]['paid_amount'] == '50'
    assert body['bookings'][0]['balance'] == '35.00'
    assert body['bookings'][0]['location_name'] == 'Sede 2'
    assert body['customer']['first_name'] == 'Mario'
    assert all(r.method=='GET' for r in state['requests'])
    assert not any('import' in r.url.path for r in state['requests'])


def test_customer_bookings_handles_empty_missing_deleted_and_errors(api):
    client,state = api
    path = f'/api/v1/customers/{USER_ID}/bookings'
    assert client.get(path).status_code == 401
    assert client.get(path,headers=HEADERS).status_code == 404
    assert not any(r.url.path.endswith('rental_bookings') for r in state['requests'])
    state['customers'] = [{'id':USER_ID,'first_name':'Mario','last_name':'Rossi','deleted_at':'2026-11-22T08:00:00Z'}]
    assert client.get(path,headers=HEADERS).status_code == 404
    state['customers'][0].pop('deleted_at')
    assert client.get(path,headers=HEADERS).json()['booking_count'] == 0
    assert client.get(path,headers=HEADERS).json()['bookings'] == []
    state['history_error'] = 'PGRST205'
    assert client.get(path,headers=HEADERS).status_code == 503
    state['profile'] = None
    state['requests'].clear()
    assert client.get(path,headers=HEADERS).status_code == 403
    assert not any(r.url.path.endswith('customers') for r in state['requests'])


def test_customer_bookings_does_not_truncate_at_supabase_row_limits(api):
    client,state = api
    state['customers'] = [{'id':USER_ID,'first_name':'Mario','last_name':'Rossi'}]
    state['bookings'] = [history_header(i+1) for i in range(1005)]
    newest = state['bookings'][-1]
    line,payment = history_children(newest['id'])
    state['history_items'] = [{**line[0],'id':str(UUID(int=20000+i)),'amount':'1'} for i in range(1005)]
    state['history_payments'] = [{**payment[0],'id':str(UUID(int=30000+i)),'amount':'1'} for i in range(1005)]
    response = client.get(f'/api/v1/customers/{USER_ID}/bookings',headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['booking_count'] == 1005
    first = response.json()['bookings'][0]
    assert first['id'] == newest['id']
    assert first['total'] == '854.25'  # Sconto storico 15% di 1005.
    assert first['paid_amount'] == '1005'


def test_repairs_flow_annotates_inventory_and_finishes_only_on_explicit_post(api):
    client,state = api
    item = rental_item(0)
    state['items'] = [item]
    path = f'/api/v1/locations/{LOCATION_A}/repairs'
    data = {'repair_id':USER_ID,'code':item['code'],'repair_type':'edges_and_wax','notes':'Lamine rovinate'}
    response = client.post(path,headers=HEADERS,json=data)
    assert response.status_code == 201
    assert client.get(path,headers=HEADERS).json()[0]['item']['code'] == item['code']
    inventory = client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory?available_only=true',headers=HEADERS).json()
    assert inventory['items'][0]['status'] == 'maintenance'
    assert inventory['items'][0]['open_repair']['id'] == USER_ID
    assert state['repairs'][0]['status'] == 'in_progress'
    completed = client.post(f'{path}/{USER_ID}/complete',headers=HEADERS,json={'rental_inventory_id':item['id']})
    assert completed.status_code == 200
    assert completed.json()['status'] == 'active' and completed.json()['open_repair'] is None
    assert client.get(path,headers=HEADERS).json() == []


@pytest.mark.parametrize('code,status',[('PGRST202',503),('42501',403),('P0002',404),('P0001',409),('23505',409),('22023',422)])
def test_repairs_authorization_validation_and_errors(api,code,status):
    client,state = api
    path = f'/api/v1/locations/{LOCATION_A}/repairs'
    data = {'repair_id':USER_ID,'code':'+001','repair_type':'wax'}
    assert client.get(path).status_code == 401
    assert client.post(path,json=data).status_code == 401
    assert client.get(path.replace(LOCATION_A,UNASSIGNED_LOCATION),headers=HEADERS).status_code == 403
    assert client.post(path.replace(LOCATION_A,UNASSIGNED_LOCATION),headers=HEADERS,json=data).status_code == 403
    assert client.post(path,headers=HEADERS,json={**data,'code':''}).status_code == 422
    assert 'repair_payload' not in state
    state['repair_error'] = code
    response = client.post(path,headers=HEADERS,json=data)
    assert response.status_code == status
    if code=='PGRST202': assert '041_repair_with_rental_return.sql' in response.json()['detail']


def test_general_inventory_reads_every_authorized_site_and_unit_with_repairs(api):
    client, state = api
    state['items'] = [
        {**rental_item(index), 'location': {'id': site, 'name': name}}
        for index, (site, name) in enumerate(
            [(LOCATION_A, 'Madesimo')] * 700 + [(LOCATION_B, 'Boscone')] * 605
            + [(UNASSIGNED_LOCATION, 'Sede esclusa')]
        )
    ]
    state['items'][0]['status'] = 'maintenance'
    state['repairs'] = [{
        'id': USER_ID, 'rental_inventory_id': state['items'][0]['id'],
        'repair_type': 'wax', 'sent_at': '2026-11-22T10:00:00Z',
    }]
    response = client.get('/api/v1/rental-inventory', headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert len(body['items']) == 1305
    assert body['summary'] == {'currently_rented':0,'currently_in_repair':1}
    assert len({item['id'] for item in body['items']}) == 1305
    assert {item['location']['name'] for item in body['items']} == {'Madesimo', 'Boscone'}
    assert {location['id'] for location in body['locations']} == {LOCATION_A, LOCATION_B}
    assert body['items'][0]['open_repair']['repair_type'] == 'wax'
    assert body['items'][1]['open_repair'] is None
    assert all(not item['is_currently_rented'] for item in body['items'])
    requests = [r for r in state['requests'] if r.url.path.endswith('/rental_inventory')]
    assert [r.url.params['offset'] for r in requests] == ['0','300','600','900','1200','1305']
    assert all(r.method == 'GET' for r in state['requests'])


def test_general_inventory_rechecks_authorized_locations(api):
    client, state = api
    state['locations'] = [LOCATION_B]
    state['items'] = [
        {**rental_item(0), 'location': {'id': LOCATION_A, 'name': 'Madesimo'}},
        {**rental_item(1), 'location': {'id': LOCATION_B, 'name': 'Boscone'}},
    ]
    response = client.get('/api/v1/rental-inventory', headers=HEADERS)
    assert response.status_code == 200
    assert [item['code'] for item in response.json()['items']] == ['+01']


@pytest.mark.parametrize('profile,locations', [(None,[LOCATION_A]), (PROFILE,[])])
def test_general_inventory_checks_profile_and_locations_before_reading(api,profile,locations):
    client,state=api
    state['profile'],state['locations']=profile,locations
    assert client.get('/api/v1/rental-inventory',headers=HEADERS).status_code == 403
    assert not any('inventory' in r.url.path or 'material' in r.url.path for r in state['requests'])


def test_general_inventory_requires_login_and_reports_database_failure(api):
    client,state=api
    assert client.get('/api/v1/rental-inventory').status_code == 401
    assert not state['requests']
    state['inventory_unavailable']=True
    assert client.get('/api/v1/rental-inventory',headers=HEADERS).status_code == 503


def test_general_sale_inventory_reads_authorized_stock_prices_and_all_pages(api):
    client, state = api
    state['sale_items'] = [
        {'id': str(UUID(int=index+1)), 'quantity': 3, 'price': '199.90', 'notes': None,
         'variant': rental_item(0)['variant'], 'location': {'id': site, 'name': name}}
        for index, (site,name) in enumerate(
            [(LOCATION_A,'Madesimo')]*700+[(LOCATION_B,'Boscone')]*605
            +[(UNASSIGNED_LOCATION,'Esclusa')]
        )
    ]
    state['sale_items'][0]['price'] = None
    state['sale_items'][1]['price'] = '0.00'
    state['sale_items'].append({**state['sale_items'][0], 'id': USER_ID, 'quantity': 0})
    response = client.get('/api/v1/sale-inventory',headers=HEADERS)
    assert response.status_code == 200
    items = response.json()['items']
    assert len(items) == 1305
    assert sum(item['quantity'] for item in items) == 3915
    assert items[0]['price'] is None
    assert items[1]['price'] == 0
    assert items[2]['price'] == 199.90
    assert {item['location']['name'] for item in items} == {'Madesimo','Boscone'}
    requests = [r for r in state['requests'] if r.url.path.endswith('/sale_inventory')]
    assert [r.url.params['offset'] for r in requests] == ['0','300','600','900','1200','1305']
    assert all(r.method == 'GET' for r in state['requests'])
    state['locations'] = [LOCATION_B]
    response = client.get('/api/v1/sale-inventory',headers=HEADERS)
    assert len(response.json()['items']) == 605


def test_general_sale_inventory_empty_and_failure(api):
    client,state=api
    response=client.get('/api/v1/sale-inventory',headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['items'] == []
    state['sale_inventory_unavailable']=True
    assert client.get('/api/v1/sale-inventory',headers=HEADERS).status_code == 503


@pytest.mark.parametrize('profile,locations',[(None,[LOCATION_A]),(PROFILE,[])])
def test_general_sale_inventory_requires_operator_and_locations(api,profile,locations):
    client,state=api
    assert client.get('/api/v1/sale-inventory').status_code == 401
    assert not state['requests']
    state['profile'],state['locations']=profile,locations
    assert client.get('/api/v1/sale-inventory',headers=HEADERS).status_code == 403
    assert not any('inventory' in r.url.path or 'material' in r.url.path for r in state['requests'])


def test_local_inventory_summary_counts_distinct_current_rentals_and_repairs(api):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    client,state=api
    today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    state['items']=[rental_item(i) for i in range(8)]
    state['items'][6]['status']='maintenance'
    state['repairs']=[{'id': USER_ID, 'rental_inventory_id': state['items'][7]['id'],
                      'repair_type':'wax','sent_at':'2026-11-22T10:00:00Z'}]
    state['availability_items']=[
        {'id':str(i),'rental_inventory_id':state['items'][index]['id'],
         'returned_at':returned,'delivered_at':delivered,
         'booking':{'status':status,'starts_on':start,'ends_on':end}}
        for i,(index,status,start,end,delivered,returned) in enumerate([
            (0,'confirmed',today,today,None,None),
            (0,'confirmed',today,today,None,None),
            (1,'active','2000-01-01','2000-01-02',None,None),
            (2,'confirmed','2000-01-01','2000-01-02','2000-01-01T10:00:00Z',None),
            (3,'confirmed','2099-01-01','2099-01-02',None,None),
            (4,'cancelled',today,today,None,None),
            (5,'active',today,today,None,'2026-11-22T10:00:00Z'),
        ])
    ]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory',headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()['items']) == 8
    assert response.json()['summary'] == {'currently_rented':3,'currently_in_repair':2}


@pytest.mark.parametrize('field,value',[('radius_m',12.5),('style','Pista'),('shoe_size_eu','38'),('foot_length_cm',24.5),('sole_length_mm',285),('size_system','unknown'),('color','Blu')])
def test_new_rental_material_rejects_removed_detail_fields(api,field,value):
    client,state=api
    data={**CREATE_DATA}
    del data['variant_id']
    data['new_variant']={'brand':'Test','model':'Test','details':{'length_cm':164,field:value}}
    response=client.post(f'/api/v1/locations/{LOCATION_A}/rental-inventory',headers=HEADERS,json=data)
    assert response.status_code == 422
    assert not any(r.method == 'POST' for r in state['requests'])


def test_new_variant_rejects_removed_notes_but_preserves_unit_notes(api):
    client,state=api
    data={**CREATE_DATA, 'notes':'Nota esemplare'}
    del data['variant_id']
    data['new_variant']={'brand':'Test','model':'Test','details':{'length_cm':164},'notes':'Nota modello'}
    path=f'/api/v1/locations/{LOCATION_A}/rental-inventory'
    assert client.post(path,headers=HEADERS,json=data).status_code == 422
    del data['new_variant']['notes']
    assert client.post(path,headers=HEADERS,json=data).status_code == 201


def test_unit_details_counts_rentals_and_completed_repairs_for_one_code(api):
    client,state=api
    item=rental_item(0)
    state['items']=[item,rental_item(1)]
    state['unit_rentals']=[
        {'id':str(i),'booking_id':str(i),'rental_inventory_id':item['id'],
         'delivered_at':delivered,
         'booking':{'status':status,'starts_on':start,'created_at':created}}
        for i,(status,start,created,delivered) in enumerate([
            ('completed','2000-01-01','2000-01-01T09:00:00Z',None),
            ('completed','2000-02-01','2000-02-01T09:00:00Z','2000-02-02T10:00:00Z'),
            ('confirmed','2000-02-02','2000-02-02T13:00:00Z',None),
            ('cancelled','2000-02-02','2000-02-02T14:00:00Z',None),
            ('confirmed','2099-01-01','2000-01-01T09:00:00Z',None),
        ])
    ]
    state['unit_rentals'].append({**state['unit_rentals'][0],'id':'duplicate'})
    state['unit_rentals'].append({**state['unit_rentals'][0],'id':'other','rental_inventory_id':state['items'][1]['id']})
    state['repairs']=[{'id':str(i),'rental_inventory_id':item['id'],'status':status,'completed_at':timestamp}
                      for i,(status,timestamp) in enumerate([
                          ('completed','2000-01-10T10:00:00Z'),('completed','2000-02-02T12:00:00Z'),
                          ('in_progress',None),('cancelled',None)])]
    response=client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}",headers=HEADERS)
    assert response.status_code == 200
    body=response.json()
    assert body['item']['code'] == item['code']
    assert body['statistics'] == {'rental_count':3,'repair_count':2,'rentals_since_last_repair':1,'last_repair_at':'2000-02-02T12:00:00Z'}
    assert all(r.method == 'GET' for r in state['requests'])


def test_unit_details_reads_all_pages_and_uses_total_without_previous_repairs(api):
    client,state=api
    item=rental_item(0)
    state['items']=[item]
    state['unit_rentals']=[{'id':str(i),'booking_id':str(i),'rental_inventory_id':item['id'],
        'delivered_at':None,'booking':{'status':'completed','starts_on':'2000-01-01','created_at':'2000-01-01T10:00:00Z'}} for i in range(1305)]
    response=client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}",headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['statistics'] == {'rental_count':1305,'repair_count':0,'rentals_since_last_repair':1305,'last_repair_at':None}
    requests=[r for r in state['requests'] if r.url.path.endswith('/rental_booking_items') and r.url.params.get('rental_inventory_id','').startswith('eq.')]
    assert [r.url.params['offset'] for r in requests] == ['0','300','600','900','1200','1305']


def test_unit_details_authorization_missing_item_and_errors(api):
    client,state=api
    item=rental_item(0)
    path=f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}"
    assert client.get(path).status_code == 401
    assert not state['requests']
    assert client.get(f"/api/v1/locations/{UNASSIGNED_LOCATION}/rental-inventory/{item['id']}",headers=HEADERS).status_code == 403
    assert not any('inventory' in r.url.path for r in state['requests'])
    assert client.get(path,headers=HEADERS).status_code == 404
    assert not any('rental_booking_items' in r.url.path for r in state['requests'])
    state['items']=[item]
    state['item_statistics_error']=True
    assert client.get(path,headers=HEADERS).status_code == 503


def test_general_inventory_cards_aggregate_only_authorized_sites(api):
    client,state=api
    state['items']=[{**rental_item(i),'location':{'id':site,'name':name}} for i,(site,name) in enumerate([
        (LOCATION_A,'Madesimo'),(LOCATION_B,'Boscone'),(UNASSIGNED_LOCATION,'Esclusa')])]
    state['items'][1]['status']='maintenance'
    state['repairs']=[{'id':USER_ID,'rental_inventory_id':state['items'][1]['id'],
                      'repair_type':'wax','sent_at':'2026-11-22T10:00:00Z'}]
    state['availability_items']=[{'id':str(i),'rental_inventory_id':item['id'],
        'returned_at':None,'delivered_at':None,'booking':{'status':'active','starts_on':'2000-01-01','ends_on':'2000-01-02'}}
        for i,item in enumerate(state['items'])]
    state['availability_items'].append({**state['availability_items'][0],'id':'duplicate'})
    response=client.get('/api/v1/rental-inventory',headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['summary'] == {'currently_rented':2,'currently_in_repair':1}
    assert [item['is_currently_rented'] for item in response.json()['items']] == [True,True]
    state['locations']=[LOCATION_A]
    response=client.get('/api/v1/rental-inventory',headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()['items']) == 1
    assert response.json()['summary'] == {'currently_rented':1,'currently_in_repair':0}


@pytest.mark.parametrize('schedule',[
    {'promotion_date':'2026-12-25','weekdays':[]},
    {'promotion_date':None,'weekdays':[4,2]},
    {'promotion_date':None,'weekdays':[],'starts_on':'2026-12-01','ends_on':'2026-12-31'},
])
def test_promotions_create_list_and_soft_remove(api,schedule):
    client,state=api
    assert client.get('/api/v1/promotions',headers=HEADERS).json() == []
    response=client.post('/api/v1/promotions',headers=HEADERS,json={**schedule,'name':'Promo test','discount_percent':15.5})
    assert response.status_code == 201
    row=response.json()
    assert row['discount_percent'] == 15.5
    assert row['weekdays'] == sorted(schedule['weekdays'])
    assert row['promotion_date'] == schedule['promotion_date']
    assert client.get('/api/v1/promotions',headers=HEADERS).json() == [row]
    assert client.delete(f"/api/v1/promotions/{row['id']}",headers=HEADERS).status_code == 204
    assert client.get('/api/v1/promotions',headers=HEADERS).json() == []
    assert state['promotions'][0]['is_active'] is False
    assert not any(r.method=='DELETE' for r in state['requests'])


@pytest.mark.parametrize('data',[
    {'promotion_date':None,'weekdays':[]},
    {'promotion_date':'2026-12-25','weekdays':[2]},
    {'weekdays':[0]}, {'weekdays':[8]}, {'weekdays':[2,2]}, {'weekdays':[None]}, {'weekdays':[True]},
    {'promotion_date':'invalid'}, {'weekdays':[2],'discount_percent':101},
    {'weekdays':[2],'discount_percent':-1}, {'weekdays':[2],'discount_percent':1.234},
    {'weekdays':[2],'is_active':False},
    {'starts_on':'2026-12-02'}, {'ends_on':'2026-12-02'},
    {'starts_on':'2026-12-02','ends_on':'2026-12-01'},
    {'starts_on':'2026-12-01','ends_on':'2026-12-02','weekdays':[2]},
    {'starts_on':'2026-12-01','ends_on':'2026-12-02','promotion_date':'2026-12-01'},
    {'weekdays':[2],'name':''}, {'weekdays':[2],'name':'   '}, {'weekdays':[2],'name':'a'*201},
])
def test_promotions_reject_invalid_schedule_or_percentage(api,data):
    client,state=api
    response=client.post('/api/v1/promotions',headers=HEADERS,json={'name':'Promo test','discount_percent':10,**data})
    assert response.status_code == 422
    assert not any(r.method=='POST' for r in state['requests'])


def test_promotions_permissions_and_missing_migration(api):
    client,state=api
    assert client.get('/api/v1/promotions').status_code == 401
    assert not state['requests']
    state['profile']=None
    assert client.get('/api/v1/promotions',headers=HEADERS).status_code == 403
    assert not any(r.url.path.endswith('/promotions') for r in state['requests'])
    state['profile']=PROFILE
    state['promotions_error']='PGRST205'
    response=client.get('/api/v1/promotions',headers=HEADERS)
    assert response.status_code == 503
    assert '020_promotions.sql' in response.json()['detail']


def test_promotions_reads_all_pages_and_handles_missing_record(api):
    client,state=api
    state['promotions']=[{'id':str(UUID(int=20000+i)),'created_at':'2026-11-23T10:00:00Z',
        'name':'Promo test','promotion_date':None,'weekdays':[2,4],'discount_percent':10,'is_active':True} for i in range(1305)]
    response=client.get('/api/v1/promotions',headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()) == 1305
    requests=[r for r in state['requests'] if r.url.path.endswith('/promotions')]
    assert [r.url.params['offset'] for r in requests] == ['0','300','600','900','1200','1305']
    assert client.delete(f'/api/v1/promotions/{USER_ID}',headers=HEADERS).status_code == 404


def test_quote_loads_all_promotions_and_selects_the_best_without_cumulating_hotel(api):
    client,state=api
    state['items']=[rental_item(0)]
    state['rates']=[rate_row()]
    state['hotels']=[{'id':LOCATION_B,'name':'Albergo','is_active':True,'discount':15}]
    state['promotions']=[{'id':str(UUID(int=20000+i)),'name':f'Promo {i}','created_at':'2026-11-23T10:00:00Z',
        'promotion_date':None,'weekdays':[2],'discount_percent':20,'is_active':True} for i in range(1005)]
    state['promotions'][-1]['discount_percent']=30
    request={'starts_on':'2026-12-01','ends_on':'2026-12-01','hotel_id':LOCATION_B,'inventory_ids':[state['items'][0]['id']]}
    response=client.post(f'/api/v1/locations/{LOCATION_A}/rental-quote',headers=HEADERS,json=request)
    assert response.status_code == 200
    body=response.json()
    assert body['total']=='14.00'
    assert body['discount_percent']=='30'
    assert body['promotion']['name']=='Promo 1004'
    assert body['hotel']['name']=='Albergo'
    state['requests'].clear()
    response=client.post(f'/api/v1/locations/{LOCATION_A}/rental-quote',headers=HEADERS,json={**request,'ends_on':'2026-12-03'})
    assert response.status_code == 200
    assert response.json()['total']=='40.80'
    assert response.json()['promotion'] is None
    assert not any(r.url.path.endswith('/promotions') for r in state['requests'])


def test_single_day_quote_does_not_ignore_missing_promotion_configuration(api):
    client,state=api
    state['items']=[rental_item(0)]
    state['rates']=[rate_row()]
    state['promotions_error']='PGRST205'
    response=client.post(f'/api/v1/locations/{LOCATION_A}/rental-quote',headers=HEADERS,
        json={'starts_on':'2026-12-01','ends_on':'2026-12-01','inventory_ids':[state['items'][0]['id']]})
    assert response.status_code==503
    assert '020' in response.json()['detail']



def test_rental_history_preserves_the_applied_promotion_snapshot(api):
    client,state=api
    header={**history_header(),'promotion_id':LOCATION_A,'promotion_name':'Promozione salvata'}
    state['bookings']=[header]
    state['history_items'],state['history_payments']=history_children(header['id'])
    response=client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings/{header['id']}",headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['promotion_name']=='Promozione salvata'
    assert response.json()['promotion_id']==LOCATION_A
    assert not any(r.url.path.endswith('/promotions') for r in state['requests'])


def test_quote_accepts_period_promotion_and_compares_it_with_date_weekly_and_hotel(api):
    client,state=api
    state['items']=[rental_item(0)]
    state['rates']=[rate_row()]
    state['promotions']=[{'id':USER_ID,'name':'Dicembre','created_at':'2026-11-23T10:00:00Z','promotion_date':None,
                         'starts_on':'2026-12-01','ends_on':'2026-12-31','weekdays':[],'discount_percent':25,'is_active':True}]
    request={'starts_on':'2026-12-01','ends_on':'2026-12-01','inventory_ids':[state['items'][0]['id']]}
    response=client.post(f'/api/v1/locations/{LOCATION_A}/rental-quote',headers=HEADERS,json=request)
    assert response.status_code==200
    assert response.json()['total']=='15.00'
    assert response.json()['promotion']['name']=='Dicembre'



def test_seasonal_settings_rates_and_quote_api(api):
    client,state=api
    assert client.get('/api/v1/seasonal-rentals/settings',headers=HEADERS).json()=={'seasons':[],'current_season':None}
    response=client.post('/api/v1/seasonal-rentals/settings',headers=HEADERS,json={'name':'2026/2027','return_date':'2027-04-30'})
    assert response.status_code==200
    season=response.json()
    assert client.get('/api/v1/seasonal-rentals/settings',headers=HEADERS).json()['current_season']==season
    state['seasonal_rates']=[{'id':LOCATION_A,'group_id':LOCATION_A,'single_price':None,'pack_price':None,'group':rate_row()['group']}]
    assert client.get('/api/v1/seasonal-rates',headers=HEADERS).json()['rates'][0]['single_price'] is None
    response=client.patch(f'/api/v1/seasonal-rates/{LOCATION_A}',headers=HEADERS,json={'single_price':100,'pack_price':150})
    assert response.status_code==200 and response.json()['pack_price']==150
    item=rental_item(0)
    state['seasonal_quote']={'season':season,'bundles':[],'starts_on':'2026-12-01','ends_on':'2027-04-30','days':151,
        'items':[{'inventory_id':item['id'],'code':item['code'],'brand':'Marca','model':'Modello','group_name':'RACE','daily_price':None,'amount':100,'price_mode':'single','pack_main_id':None}],
        'hotel':None,'discount_percent':0,'subtotal':100,'discount_amount':0,'total':100,'missing_rate_codes':[]}
    request={'season_id':season['id'],'starts_on':'2026-12-01','inventory_ids':[item['id']]}
    response=client.post(f'/api/v1/locations/{LOCATION_A}/seasonal-quote',headers=HEADERS,json=request)
    assert response.status_code==200
    assert response.json()['total']=='100' and response.json()['items'][0]['daily_price'] is None
    response=client.post(f'/api/v1/locations/{LOCATION_A}/seasonal-bookings',headers=HEADERS,json={**request,'booking_id':USER_ID,'customer_id':USER_ID,'expected_return_date':'2027-04-30','expected_total':'150','payment':None})
    assert response.status_code==201 and response.json()['rental_kind']=='seasonal'
    assert 'ends_on' not in state['seasonal_payload']['p_data']
    assert 'bundles' not in state['seasonal_payload']['p_data']


def test_seasonal_api_authorization_automatic_pack_and_missing_migration(api):
    client,state=api
    path=f'/api/v1/locations/{LOCATION_A}/seasonal-quote'
    request={'season_id':USER_ID,'starts_on':'2026-12-01','inventory_ids':[USER_ID,LOCATION_A,LOCATION_B]}
    assert client.get('/api/v1/seasonal-rates').status_code==401
    assert client.post(path,json=request).status_code==401
    assert not state['requests']
    bundle={'main_id':USER_ID,'boot_id':LOCATION_A,'pole_id':LOCATION_B}
    assert client.post(path,headers=HEADERS,json={**request,'bundles':[bundle,bundle]}).status_code==422
    assert client.post(path,headers=HEADERS,json={**request,'ends_on':'2027-04-30'}).status_code==422
    assert client.post(f'/api/v1/locations/{UNASSIGNED_LOCATION}/seasonal-quote',headers=HEADERS,json=request).status_code==403
    state['seasonal_error']='PGRST202'
    response=client.post(path,headers=HEADERS,json=request)
    assert response.status_code==503 and '023_seasonal_rentals.sql' in response.json()['detail']


def test_seasonal_list_is_scoped_to_site_and_season(api):
    client,state=api
    state['bookings']=[{**history_header(),'rental_kind':'seasonal','season_id':USER_ID},
                       {**history_header(2),'rental_kind':'seasonal','season_id':LOCATION_B},history_header(3)]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/seasonal-bookings?season_id={USER_ID}',headers=HEADERS)
    assert response.status_code==200
    assert len(response.json())==1
    assert response.json()[0]['rental_kind']=='seasonal'
    assert client.get(f'/api/v1/locations/{UNASSIGNED_LOCATION}/seasonal-bookings?season_id={USER_ID}',headers=HEADERS).status_code==403


def test_generic_poles_are_selectable_and_not_blocked_by_existing_rentals(api):
    client,state=api
    physical=rental_item(0)
    generic={**rental_item(1),'code':'1','is_generic':True,
             'variant':{**physical['variant'],'category':{'id':LOCATION_B,'code':'poles','name':'Bastoncini'}}}
    state['items']=[physical,generic]
    state['availability_items']=[{'id':USER_ID,'rental_inventory_id':generic['id'],'delivered_at':None,'returned_at':None,
        'booking':{'status':'active','starts_on':'2026-01-01','ends_on':'2028-01-01'}}]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory?available_only=true',headers=HEADERS)
    assert response.status_code==200
    assert next(item for item in response.json()['items'] if item['code']=='1')['is_generic'] is True


def test_generic_poles_return_passes_explicit_booking_context(api):
    client,state=api
    header=history_header()
    state['bookings']=[header]
    state['history_items'],state['history_payments']=history_children(header['id'])
    response=client.post(f'/api/v1/locations/{LOCATION_A}/rental-returns',headers=HEADERS,
                        json={'request_id':USER_ID,'code':'1','booking_id':header['id']})
    assert response.status_code==200
    assert state['return_payload']['p_booking_id']==header['id']
    assert any(request.url.path.endswith('/skirenting_register_generic_return') for request in state['requests'])


def test_daily_pack_rate_api_reads_saves_and_preserves_omitted_pack_prices(api):
    client,state=api
    row={**rate_row(),'pack_price_1_day':30,'pack_price_7_plus_days':20}
    state['rates']=[row]
    response=client.get('/api/v1/rental-rates',headers=HEADERS)
    assert response.status_code==200
    assert response.json()['rates'][0]['pack_price_1_day']==30
    path=f"/api/v1/rental-rates/{row['id']}"
    response=client.patch(path,headers=HEADERS,json={**RATE_PRICES,'daily_price_1_day':21})
    assert response.status_code==200 and response.json()['pack_price_1_day']==30
    response=client.patch(path,headers=HEADERS,json={**RATE_PRICES,'pack_price_1_day':0,'pack_price_7_plus_days':None})
    assert response.status_code==200 and response.json()['pack_price_1_day']==0
    assert response.json()['pack_price_7_plus_days'] is None
    assert response.json()['daily_price_1_day']==20
    assert client.patch(path,headers=HEADERS,json={**RATE_PRICES,'pack_price_1_day':-1}).status_code==422



def test_daily_quote_api_returns_automatic_pack_from_main_group_tariff(api):
    client,state=api
    main=rental_item(0)
    boot={**rental_item(1),'code':'BOOT','variant':{**main['variant'],'category':{'id':LOCATION_B,'code':'ski_boots','name':'Scarponi sci'}}}
    state['items']=[main,boot]
    state['rates']=[{**rate_row(),'pack_price_3_days':25}]
    response=client.post(f'/api/v1/locations/{LOCATION_A}/rental-quote',headers=HEADERS,
        json={'starts_on':'2026-12-01','ends_on':'2026-12-03','inventory_ids':[main['id'],boot['id']]})
    assert response.status_code==200
    quote=response.json()
    assert quote['total']=='75.00'
    assert quote['items'][0]['price_mode']=='pack' and quote['items'][0]['daily_price']=='25'
    assert quote['items'][1]['price_mode']=='included' and quote['items'][1]['amount']=='0'
    assert quote['items'][1]['pack_main_id']==main['id']


@pytest.mark.parametrize('kind',['daily','seasonal'])
@pytest.mark.parametrize('formula',['single','pack','mixed','poles_pack'])
def test_booking_lists_expose_formula_from_saved_pack_rows(api,kind,formula):
    client,state=api
    header={**history_header(),'rental_kind':kind,'season_id':USER_ID if kind=='seasonal' else None}
    state['bookings']=[header]
    items,payments=history_children(header['id'])
    if formula!='single':
        items[0].update(seasonal_pricing='single' if formula=='poles_pack' else 'pack',seasonal_pack_main_id=USER_ID)
        items[1].update(seasonal_pricing='included',seasonal_pack_main_id=USER_ID,amount=0)
        if formula=='mixed':
            items.append({**items[1],'id':LOCATION_B,'seasonal_pricing':'single','seasonal_pack_main_id':None,'amount':10})
    state['history_items']=items
    state['history_payments']=payments
    path=f'/api/v1/locations/{LOCATION_A}/'+(f'seasonal-bookings?season_id={USER_ID}' if kind=='seasonal' else 'rental-bookings?scope=all')
    response=client.get(path,headers=HEADERS)
    assert response.status_code==200
    assert response.json()[0]['rental_formula']==('single' if formula=='poles_pack' else formula)


@pytest.mark.parametrize('kind',['daily','seasonal'])
def test_delete_booking_hides_it_from_lists_details_and_customer_bookings(api,kind):
    client,state=api
    header={**history_header(),'rental_kind':kind,'season_id':USER_ID if kind=='seasonal' else None}
    state['bookings']=[header]
    state['history_items'],state['history_payments']=history_children(header['id'])
    path=f"/api/v1/locations/{LOCATION_A}/rental-bookings/{header['id']}"
    assert client.delete(path,headers=HEADERS).status_code==204
    assert client.delete(path,headers=HEADERS).status_code==204
    assert state['delete_booking_payload']=={'p_location_id':LOCATION_A,'p_booking_id':header['id']}
    assert client.get(path,headers=HEADERS).status_code==404
    assert client.get(f'/api/v1/locations/{LOCATION_A}/rental-bookings?scope=all',headers=HEADERS).json()==[]
    assert client.get(f'/api/v1/locations/{LOCATION_A}/seasonal-bookings?season_id={USER_ID}',headers=HEADERS).json()==[]
    assert len(state['history_items'])==2 and len(state['history_payments'])==2


@pytest.mark.parametrize('code,status',[('42501',403),('P0002',404),('PGRST202',503),('P0001',409)])
def test_delete_booking_errors_and_authorization(api,code,status):
    client,state=api
    path=f'/api/v1/locations/{LOCATION_A}/rental-bookings/{USER_ID}'
    assert client.delete(path).status_code==401
    assert client.delete(f'/api/v1/locations/{UNASSIGNED_LOCATION}/rental-bookings/{USER_ID}',headers=HEADERS).status_code==403
    assert 'delete_booking_payload' not in state
    state['delete_booking_error']=code
    assert client.delete(path,headers=HEADERS).status_code==status



def test_imported_bookings_are_paid_in_full_and_keep_the_original_amounts(api):
    client,state=api
    header={**history_header(),'customer':None,'customer_id':None,'created_by':None,'status':'imported',
            'rental_kind':'legacy','is_legacy':True,'legacy_paid_in_full':True,'legacy_code':'OLD-100',
            'legacy_customer_id':'old-person','legacy_customer_snapshot':{'nome':'Mario','cognome':'Rossi','telefono':'12345'},
            'legacy_reported_paid_amount':'8.00'}
    state['bookings']=[header]
    items,_=history_children(header['id'])
    for item,amount in zip(items,['10.00','-2.00']):
        item.update(rental_inventory_id=None,amount=None,is_legacy=True,legacy_reported_paid_amount=amount,legacy_returned_on=None)
    state['history_items']=items
    assert client.get(f'/api/v1/locations/{LOCATION_A}/rental-bookings?scope=all',headers=HEADERS).json()==[]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-bookings?scope=all&include_legacy=true',headers=HEADERS)
    assert response.status_code==200
    booking=response.json()[0]
    assert booking['total']==booking['paid_amount']=='8.00' and booking['balance']=='0'
    assert booking['status']=='completed' and booking['legacy_code']=='OLD-100'
    assert booking['customer']['first_name']=='Mario' and booking['customer_id'] is None
    detail=client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings/{header['id']}",headers=HEADERS)
    assert detail.status_code==200 and detail.json()['payments']==[]
    assert detail.json()['items'][1]['legacy_reported_paid_amount']=='-2.00'


def test_customer_directory_counts_all_visible_bookings_across_pages(api):
    client, state = api
    state['customers'] = [{'id': USER_ID, 'first_name': 'Mario', 'last_name': 'Rossi'}]
    state['locations'] = [LOCATION_A]
    state['bookings'] = [
        {'id': str(UUID(int=index + 1)), 'customer_id': USER_ID, 'location_id': LOCATION_A,
         'is_legacy': index % 2 == 0, 'status': 'imported' if index % 2 == 0 else 'completed'}
        for index in range(602)
    ] + [
        {'id': 'removed', 'customer_id': USER_ID, 'location_id': LOCATION_A, 'deleted_at': '2026-11-24'},
        {'id': 'other-site', 'customer_id': USER_ID, 'location_id': LOCATION_B},
        {'id': 'partial', 'customer_id': USER_ID, 'location_id': LOCATION_A, 'is_legacy': True, 'legacy_ready': False},
        {'id': 'unlinked', 'customer_id': None, 'location_id': LOCATION_A},
    ]
    response = client.get('/api/v1/customers', headers=HEADERS)
    assert response.status_code == 200
    assert response.json()[0]['booking_count'] == 602


def new_sale_arrival(**changes):
    return {'request_id': USER_ID, 'category_id': LOCATION_A, 'quantity': 4, 'received_on': '2026-11-24',
            'price': '199.90', 'new_variant': {'brand': 'Atomic', 'model': 'Redster',
            'category_label': 'Base', 'details': {'length_cm': 170}}, **changes}


def test_sale_arrival_api_sends_only_stock_data_and_checks_location(api):
    client, state = api
    response = client.post(f'/api/v1/locations/{LOCATION_A}/sale-arrivals', headers=HEADERS, json=new_sale_arrival())
    assert response.status_code == 201
    assert response.json()['quantity'] == 4 and response.json()['price'] == 199.9
    body = state['sale_arrival_body']
    assert body['p_request_id'] == USER_ID and body['p_location_id'] == LOCATION_A
    assert 'request_id' not in body['p_data'] and 'code' not in body['p_data']
    assert body['p_data']['new_variant']['category_label'] == 'Base'
    assert client.post(f'/api/v1/locations/{UNASSIGNED_LOCATION}/sale-arrivals', headers=HEADERS, json=new_sale_arrival()).status_code == 403
    assert client.post(f'/api/v1/locations/{LOCATION_A}/sale-arrivals', json=new_sale_arrival()).status_code == 401


@pytest.mark.parametrize('changes', [
    {'quantity': 0}, {'quantity': 1.5}, {'quantity': True}, {'price': '-1'}, {'price': '1.001'},
    {'received_on': 'wrong'}, {'variant_id': USER_ID}, {'new_variant': None}, {'code': 'UNWANTED'},
])
def test_sale_arrival_api_rejects_invalid_input_before_saving(api, changes):
    client, state = api
    response = client.post(f'/api/v1/locations/{LOCATION_A}/sale-arrivals', headers=HEADERS, json=new_sale_arrival(**changes))
    assert response.status_code == 422 and 'sale_arrival_body' not in state


@pytest.mark.parametrize('code,status', [('PGRST202',503), ('23505',409), ('42501',403), ('22023',422)])
def test_sale_arrival_api_reports_database_errors(api,code,status):
    client, state = api
    state['sale_arrival_error'] = code
    response = client.post(f'/api/v1/locations/{LOCATION_A}/sale-arrivals', headers=HEADERS, json=new_sale_arrival())
    assert response.status_code == status
    if code == 'PGRST202':
        assert '031_sale_stock_arrivals.sql' in response.json()['detail']


def test_local_sale_inventory_is_limited_to_selected_authorized_site(api):
    client, state = api
    state['sale_items'] = [
        {'id': str(UUID(int=index+1)), 'quantity': 3, 'price': None, 'notes': None,
         'variant': {**rental_item(0)['variant'], 'sale_details': {'category_label': 'Base'}},
         'location': {'id': site, 'name': 'Sede'}} for index, site in enumerate([LOCATION_A, LOCATION_B])
    ]
    response = client.get(f'/api/v1/locations/{LOCATION_B}/sale-inventory', headers=HEADERS)
    assert response.status_code == 200
    assert len(response.json()['items']) == 1
    assert response.json()['items'][0]['location']['id'] == LOCATION_B
    assert response.json()['items'][0]['variant']['sale_details']['category_label'] == 'Base'
    assert client.get(f'/api/v1/locations/{UNASSIGNED_LOCATION}/sale-inventory', headers=HEADERS).status_code == 403


def test_sale_catalog_returns_category_fields_and_sale_classification(api):
    client, state = api
    state['categories'] = [{'id': LOCATION_A, 'name': 'Sci', 'code': 'ski', 'detail_type': 'ski'}]
    state['variants'] = [{**rental_item(0)['variant'], 'sale_details': {'category_label': 'Base'}}]
    response = client.get(f'/api/v1/locations/{LOCATION_A}/sale-catalog', headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['categories'][0]['detail_type'] == 'ski'
    assert response.json()['variants'][0]['sale_details']['category_label'] == 'Base'


def test_delete_sale_stock_requires_auth_and_uses_site_scoped_rpc(api):
    client, state = api
    path = f'/api/v1/locations/{LOCATION_A}/sale-inventory/{USER_ID}'
    state['sale_items'] = [{'id': USER_ID, 'quantity': 5, 'price': None, 'notes': None,
                           'variant': rental_item(0)['variant'], 'location': {'id': LOCATION_A, 'name': 'Madesimo'}}]
    assert client.delete(path).status_code == 401
    assert 'sale_delete_body' not in state
    assert client.delete(f'/api/v1/locations/{UNASSIGNED_LOCATION}/sale-inventory/{USER_ID}', headers=HEADERS).status_code == 403
    assert 'sale_delete_body' not in state
    assert client.delete(path, headers=HEADERS).status_code == 204
    assert state['sale_delete_body'] == {'p_location_id': LOCATION_A, 'p_inventory_id': USER_ID}
    assert client.get(f'/api/v1/locations/{LOCATION_A}/sale-inventory', headers=HEADERS).json()['items'] == []


@pytest.mark.parametrize('code,status', [('P0002',404), ('PGRST202',503), ('42501',403)])
def test_delete_sale_stock_reports_database_errors(api,code,status):
    client, state = api
    state['sale_delete_error'] = code
    assert client.delete(f'/api/v1/locations/{LOCATION_A}/sale-inventory/{USER_ID}', headers=HEADERS).status_code == status


def test_rental_inventory_archive_checks_site_and_hides_from_all_inventory_reads(api):
    client, state = api
    state['items'] = [{**rental_item(0), 'location': {'id': LOCATION_A, 'name': 'Madesimo'}}]
    path = f'/api/v1/locations/{LOCATION_A}/rental-inventory/archive'
    body = {'item_ids': [state['items'][0]['id']]}
    assert client.post(path, json=body).status_code == 401
    assert client.post(f'/api/v1/locations/{UNASSIGNED_LOCATION}/rental-inventory/archive', headers=HEADERS, json=body).status_code == 403
    assert 'rental_archive_body' not in state
    response = client.post(path, headers=HEADERS, json=body)
    assert response.status_code == 200 and response.json() == body
    assert state['rental_archive_body']['p_location_id'] == LOCATION_A
    assert client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory', headers=HEADERS).json()['items'] == []
    assert client.get('/api/v1/rental-inventory', headers=HEADERS).json()['items'] == []
    assert client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory?available_only=true', headers=HEADERS).json()['items'] == []


@pytest.mark.parametrize('code,status', [('55000',409), ('P0002',404), ('42501',403), ('PGRST202',503), ('22023',422)])
def test_rental_inventory_archive_reports_error_without_success(api,code,status):
    client, state = api
    state['rental_archive_error'] = code
    response = client.post(f'/api/v1/locations/{LOCATION_A}/rental-inventory/archive', headers=HEADERS, json={'item_ids': [USER_ID]})
    assert response.status_code == status


def test_rental_inventory_archive_rejects_empty_selection(api):
    client, state = api
    assert client.post(f'/api/v1/locations/{LOCATION_A}/rental-inventory/archive', headers=HEADERS, json={'item_ids': []}).status_code == 422
    assert 'rental_archive_body' not in state


def rental_arrival_request(**changes):
    return {'request_id': USER_ID, 'category_id': LOCATION_A, 'group_id': LOCATION_A, 'variant_id': LOCATION_A,
            'units': [{'code': 'UNIT-1'}, {'code': 'UNIT-2', 'serial_number': 'SN2'}], **changes}


def test_rental_arrival_api_passes_one_model_and_many_codes_with_site_authorization(api):
    client, state = api
    path = f'/api/v1/locations/{LOCATION_A}/rental-arrivals'
    response = client.post(path, headers=HEADERS, json=rental_arrival_request())
    assert response.status_code == 201 and response.json()['quantity'] == 2
    assert [row['code'] for row in response.json()['items']] == ['UNIT-1', 'UNIT-2']
    body = state['rental_arrival_body']
    assert body['p_request_id'] == USER_ID and body['p_location_id'] == LOCATION_A
    assert 'units' not in body['p_data'] and 'request_id' not in body['p_data'] and 'code' not in body['p_data']
    assert body['p_units'][1]['serial_number'] == 'SN2'
    assert client.post(path, json=rental_arrival_request()).status_code == 401
    assert client.post(f'/api/v1/locations/{UNASSIGNED_LOCATION}/rental-arrivals', headers=HEADERS, json=rental_arrival_request()).status_code == 403


@pytest.mark.parametrize('units', [[], [{'code': ''}], [{'code': 'CODE'}, {'code': 'code'}], [{'code': str(index)} for index in range(501)]])
def test_rental_arrival_api_rejects_invalid_code_lists(api,units):
    client, state = api
    response = client.post(f'/api/v1/locations/{LOCATION_A}/rental-arrivals', headers=HEADERS, json=rental_arrival_request(units=units))
    assert response.status_code == 422 and 'rental_arrival_body' not in state


@pytest.mark.parametrize('code,status', [('23505',409), ('PGRST202',503), ('22023',422), ('42501',403)])
def test_rental_arrival_api_reports_failed_batch(api,code,status):
    client, state = api
    state['rental_arrival_error'] = code
    response = client.post(f'/api/v1/locations/{LOCATION_A}/rental-arrivals', headers=HEADERS, json=rental_arrival_request())
    assert response.status_code == status


def test_retired_inventory_includes_previous_retirements_and_respects_locations_and_pagination(api):
    client, state = api
    state['items'] = [
        {**rental_item(index), 'status': 'retired', 'deleted_at': '2026-11-24T10:00:00Z' if index % 2 else None,
         'location': {'id': LOCATION_A, 'name': 'Madesimo'}} for index in range(1005)
    ] + [{**rental_item(2000), 'location': {'id': LOCATION_A, 'name': 'Madesimo'}},
         {**rental_item(2001), 'status': 'retired', 'location': {'id': UNASSIGNED_LOCATION, 'name': 'Esclusa'}}]
    response = client.get('/api/v1/retired-rental-inventory', headers=HEADERS)
    assert response.status_code == 200 and len(response.json()['items']) == 1005
    assert all(row['status'] == 'retired' for row in response.json()['items'])
    requests = [r for r in state['requests'] if r.url.path.endswith('/rental_inventory')]
    assert [r.url.params['offset'] for r in requests] == ['0', '300', '600', '900', '1005']
    assert all('deleted_at' in r.url.params['select'] for r in requests)
    normal = client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory', headers=HEADERS)
    assert [row['id'] for row in normal.json()['items']] == [state['items'][-2]['id']]
    assert client.get('/api/v1/retired-rental-inventory').status_code == 401


def test_retired_item_details_keeps_usage_and_repairs_accessible_without_exposing_active_items(api):
    client, state = api
    retired = {**rental_item(0), 'status': 'retired', 'deleted_at': '2026-11-24T10:00:00Z'}
    state['items'] = [retired, rental_item(1)]
    state['unit_rentals'] = [
        {'id': f'line-{index}', 'booking_id': f'booking-{index}', 'rental_inventory_id': retired['id'], 'delivered_at': None,
         'booking': {'status': 'completed', 'starts_on': day, 'created_at': f'{day}T10:00:00Z'}}
        for index, day in enumerate(['2000-01-01', '2000-03-01'])
    ]
    state['repairs'] = [{'id': 'old-repair', 'rental_inventory_id': retired['id'], 'status': 'completed', 'completed_at': '2000-02-01T10:00:00Z'}]
    response = client.get(f"/api/v1/locations/{LOCATION_A}/retired-rental-inventory/{retired['id']}", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['statistics']['rental_count'] == 2
    assert response.json()['statistics']['repair_count'] == 1
    assert response.json()['statistics']['rentals_since_last_repair'] == 1
    assert client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{retired['id']}", headers=HEADERS).status_code == 404
    assert client.get(f"/api/v1/locations/{LOCATION_A}/retired-rental-inventory/{state['items'][1]['id']}", headers=HEADERS).status_code == 404
    assert client.get(f"/api/v1/locations/{UNASSIGNED_LOCATION}/retired-rental-inventory/{retired['id']}", headers=HEADERS).status_code == 403


@pytest.mark.parametrize('profile,locations', [(None, [LOCATION_A]), (PROFILE, [])])
def test_retired_inventory_requires_configured_operator(api,profile,locations):
    client, state = api
    state['profile'], state['locations'] = profile, locations
    assert client.get('/api/v1/retired-rental-inventory', headers=HEADERS).status_code == 403
    assert not any(request.url.path.endswith('rental_inventory') for request in state['requests'])


def test_reactivate_api_returns_item_to_inventory_and_checks_site(api):
    client, state = api
    item = {**rental_item(0), 'status': 'retired', 'deleted_at': '2026-11-24T10:00:00Z', 'location': {'id': LOCATION_A, 'name': 'Madesimo'}}
    state['items'] = [item]
    path = f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}/reactivate"
    assert client.post(path).status_code == 401
    assert client.post(f"/api/v1/locations/{UNASSIGNED_LOCATION}/rental-inventory/{item['id']}/reactivate", headers=HEADERS).status_code == 403
    assert 'reactivate_body' not in state
    response = client.post(path, headers=HEADERS)
    assert response.status_code == 200 and response.json()['code'] == item['code']
    assert client.get('/api/v1/retired-rental-inventory', headers=HEADERS).json()['items'] == []
    assert client.get(f'/api/v1/locations/{LOCATION_A}/rental-inventory', headers=HEADERS).json()['items'][0]['id'] == item['id']


@pytest.mark.parametrize('code,status', [('P0002',404), ('42501',403), ('55000',409), ('PGRST202',503)])
def test_reactivate_api_reports_failures_without_restoring_row(api,code,status):
    client, state = api
    state['reactivate_error'] = code
    response = client.post(f'/api/v1/locations/{LOCATION_A}/rental-inventory/{USER_ID}/reactivate', headers=HEADERS)
    assert response.status_code == status


def test_customer_document_upload_private_link_replace_and_remove(api):
    client, state = api
    state['customers'] = [{'id': USER_ID, 'first_name': 'Mario', 'last_name': 'Rossi'}]
    path = f'/api/v1/customers/{USER_ID}/document'
    assert client.get(path, headers=HEADERS).json() == {'url': None}
    response = client.put(path, headers={**HEADERS, 'Content-Type': 'image/png'}, content=b'\x89PNG\r\n\x1a\nphoto')
    assert response.status_code == 200 and 'token=' in response.json()['url']
    assert response.headers['cache-control'] == 'no-store'
    original = state['customers'][0]['document_path']
    assert original.startswith(USER_ID + '/') and original.endswith('.png')
    assert original in state['document_objects']
    response = client.put(path, headers={**HEADERS, 'Content-Type': 'image/jpeg'}, content=b'\xff\xd8\xffphoto2')
    assert response.status_code == 200
    assert original not in state['document_objects'] and len(state['document_objects']) == 1
    assert client.get(path, headers=HEADERS).json()['url']
    assert client.delete(path, headers=HEADERS).json() == {'url': None}
    assert state['customers'][0]['document_path'] is None and not state['document_objects']


@pytest.mark.parametrize('mime,content,status', [
    ('text/html', b'<script>', 422), ('image/png', b'not a photo', 422),
    ('image/png', b'x' * (5 * 1024 * 1024 + 1), 413),
])
def test_customer_document_rejects_invalid_file_before_storage(api,mime,content,status):
    client, state = api
    state['customers'] = [{'id': USER_ID}]
    response = client.put(f'/api/v1/customers/{USER_ID}/document', headers={**HEADERS, 'Content-Type': mime}, content=content)
    assert response.status_code == status and not state.get('document_objects')


def test_customer_document_requires_auth_customer_and_configured_operator(api):
    client, state = api
    path = f'/api/v1/customers/{USER_ID}/document'
    assert client.get(path).status_code == 401
    assert client.get(path, headers=HEADERS).status_code == 404
    state['profile'] = None
    assert client.get(path, headers=HEADERS).status_code == 403
    assert not state.get('document_objects')


def test_customer_document_keeps_previous_photo_when_pointer_update_fails(api):
    client, state = api
    previous = f'{USER_ID}/00000000-0000-0000-0000-000000000001.jpg'
    state['customers'] = [{'id': USER_ID, 'document_path': previous}]
    state['document_objects'] = {previous: b'old'}
    state['document_update_error'] = True
    response = client.put(f'/api/v1/customers/{USER_ID}/document', headers={**HEADERS, 'Content-Type': 'image/jpeg'}, content=b'\xff\xd8\xffnew')
    assert response.status_code == 503
    assert state['customers'][0]['document_path'] == previous
    assert state['document_objects'] == {previous: b'old'}


def test_unit_usage_counts_imported_bookings_by_code_without_import_creation_date(api):
    client, state = api
    item = rental_item(0)
    state['items'] = [item]
    state['legacy_unit_rentals'] = [
        {'id': f'old-line-{index}', 'booking_id': f'old-booking-{index}', 'code_snapshot': item['code'],
         'is_legacy': True, 'delivered_at': None,
         'booking': {'status': 'imported', 'is_legacy': True, 'starts_on': day, 'created_at': '2099-01-01T10:00:00Z'}}
        for index, day in enumerate(['2000-01-01', '2000-03-01'])
    ]
    state['legacy_unit_rentals'].append({**state['legacy_unit_rentals'][0], 'id': 'duplicate-original-row'})
    state['legacy_unit_rentals'].append({**state['legacy_unit_rentals'][0], 'id': 'wrong-code', 'code_snapshot': 'OTHER'})
    state['repairs'] = [{'id': 'repair', 'rental_inventory_id': item['id'], 'status': 'completed', 'completed_at': '2000-02-01T10:00:00Z'}]
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()['statistics']['rental_count'] == 2
    assert response.json()['statistics']['rentals_since_last_repair'] == 1


@pytest.mark.parametrize('code', ['ScI001', '+00A.*%_', 'A,B(02)'])
def test_imported_usage_joins_codes_case_insensitively_with_literal_symbols(api,code):
    client, state = api
    item = {**rental_item(0), 'code': code}
    state['items'] = [item]
    state['legacy_unit_rentals'] = [
        {'id': f'line-{index}', 'booking_id': f'booking-{index}', 'code_snapshot': historical,
         'is_legacy': True, 'delivered_at': None,
         'booking': {'status': 'imported', 'is_legacy': True, 'starts_on': '2000-01-01', 'created_at': '2099-01-01T00:00:00Z'}}
        for index, historical in enumerate([code.lower(), code.upper(), 'prefix' + code, code + 'suffix', code + '0'])
    ]
    response = client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}", headers=HEADERS)
    assert response.status_code == 200 and response.json()['statistics']['rental_count'] == 2



def real_sale():
    return {'id': USER_ID, 'sale_number': 1, 'customer_id': USER_ID, 'location_id': LOCATION_A,
            'customer_snapshot': {'first_name':'Mario','last_name':'Rossi','email':None,'phone':'333'},
            'total':'399.80','payment_method':'Carta','notes':None,'created_by':USER_ID,
            'created_at':'2026-11-26T12:00:00Z','items':[]}


def real_sale_payload():
    return {'sale_id':USER_ID,'customer_id':USER_ID,'items':[{'inventory_id':LOCATION_B,'quantity':2,
            'expected_unit_price':'199.90'}],'expected_total':'399.80','payment_method':'Carta','notes':None}


def test_real_sales_api_confirm_list_and_delete(api):
    client,state=api
    state['saved_sale']=real_sale()
    response=client.post(f'/api/v1/locations/{LOCATION_A}/sales',headers=HEADERS,json=real_sale_payload())
    assert response.status_code==201 and response.json()['total']=='399.80'
    assert state['sales_payload']=={'p_location_id':LOCATION_A,'p_sale_id':USER_ID,
                                   'p_data':{k:v for k,v in real_sale_payload().items() if k!='sale_id'}}
    state['real_sales']=[real_sale()]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/sales',headers=HEADERS)
    assert response.status_code==200 and len(response.json())==1
    response=client.delete(f'/api/v1/locations/{LOCATION_A}/sales/{USER_ID}',headers=HEADERS)
    assert response.status_code==204
    assert state['sales_payload']=={'p_location_id':LOCATION_A,'p_sale_id':USER_ID}


@pytest.mark.parametrize('changes', [
    {'items':[]}, {'payment_method':' '}, {'expected_total':'NaN'},
    {'items':[{'inventory_id':LOCATION_B,'quantity':True,'expected_unit_price':'1'}]},
    {'items':[{'inventory_id':LOCATION_B,'quantity':1.5,'expected_unit_price':'1'}]},
    {'items':[{'inventory_id':LOCATION_B,'quantity':1,'expected_unit_price':'1.001'}]},
])
def test_real_sales_validate_before_writing(api,changes):
    client,state=api
    response=client.post(f'/api/v1/locations/{LOCATION_A}/sales',headers=HEADERS,json={**real_sale_payload(),**changes})
    assert response.status_code==422
    assert 'sales_payload' not in state


@pytest.mark.parametrize('method', ['get','post','delete'])
def test_real_sales_require_assigned_site_and_login(api,method):
    client,state=api
    path=f'/api/v1/locations/{UNASSIGNED_LOCATION}/sales'+(f'/{USER_ID}' if method=='delete' else '')
    kwargs={'json':real_sale_payload()} if method=='post' else {}
    assert getattr(client,method)(path,**kwargs).status_code==401
    assert getattr(client,method)(path,headers=HEADERS,**kwargs).status_code==403
    assert not any('skirenting_confirm_sale' in str(r.url) or r.url.path=='/rest/v1/sales' for r in state['requests'])


@pytest.mark.parametrize('code,status', [('PGRST205',503),('PGRST200',503),('42703',503),('P0001',409),('P0002',404),('23505',409),('42501',403),('22023',422)])
def test_real_sales_report_database_errors(api,code,status):
    client,state=api
    state['sales_error']=code
    response=client.post(f'/api/v1/locations/{LOCATION_A}/sales',headers=HEADERS,json=real_sale_payload())
    assert response.status_code==status
    if status==503:
        assert '037_sales.sql' in response.json()['detail']



def test_retired_sale_inventory_excludes_active_hidden_and_unassigned_rows(api):
    client,state=api
    stock={'id':USER_ID,'quantity':3,'price':199.9,'notes':None,'location':{'id':LOCATION_A,'name':'Madesimo'},
           'variant':rental_item(0)['variant'],'deleted_at':'2026-12-01T10:00:00Z'}
    state['sale_items']=[stock,{**stock,'id':LOCATION_B,'deleted_at':None},
                         {**stock,'id':UNASSIGNED_LOCATION,'dismissed_hidden_at':'2026-12-02T10:00:00Z'},
                         {**stock,'id':LOCATION_A,'location':{'id':UNASSIGNED_LOCATION,'name':'Esclusa'}}]
    response=client.get('/api/v1/retired-sale-inventory',headers=HEADERS)
    assert response.status_code==200
    assert [row['id'] for row in response.json()['items']]==[USER_ID]
    assert response.json()['items'][0]['deleted_at'] is not None
    assert client.get('/api/v1/retired-sale-inventory').status_code==401


@pytest.mark.parametrize('kind,action',[('rental','hide'),('sale','hide'),('sale','reactivate')])
def test_retired_action_api_checks_site_and_forwards_kind_and_action(api,kind,action):
    client,state=api
    suffix=f'/retired-inventory/{kind}/{USER_ID}'+('/reactivate' if action=='reactivate' else '')
    method=client.post if action=='reactivate' else client.delete
    response=method(f'/api/v1/locations/{LOCATION_A}'+suffix,headers=HEADERS)
    assert response.status_code==204
    assert state['retired_action_payload']=={'p_location_id':LOCATION_A,'p_item_id':USER_ID,'p_kind':kind,'p_action':action}
    state.pop('retired_action_payload')
    assert method(f'/api/v1/locations/{UNASSIGNED_LOCATION}'+suffix,headers=HEADERS).status_code==403
    assert 'retired_action_payload' not in state


@pytest.mark.parametrize('code,status',[('PGRST202',503),('42501',403),('P0002',404),('22023',409)])
def test_retired_action_errors_explain_required_migration(api,code,status):
    client,state=api
    state['retired_action_error']=code
    response=client.delete(f'/api/v1/locations/{LOCATION_A}/retired-inventory/sale/{USER_ID}',headers=HEADERS)
    assert response.status_code==status
    if status==503:assert '038_retired_inventory_actions.sql' in response.json()['detail']



def test_real_sale_detail_uses_location_and_saved_data_including_cancellation(api):
    client,state=api
    state['real_sales']=[{**real_sale(),'deleted_at':'2026-12-02T10:00:00Z'}]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/sales/{USER_ID}',headers=HEADERS)
    assert response.status_code==200
    assert response.json()['customer_snapshot']['last_name']=='Rossi'
    assert response.json()['deleted_at'] is not None
    assert response.json()['total']=='399.80'
    assert client.get(f'/api/v1/locations/{LOCATION_B}/sales/{USER_ID}',headers=HEADERS).status_code==404


def test_real_sale_detail_requires_authorized_location_and_returns_404_for_missing_sale(api):
    client,state=api
    assert client.get(f'/api/v1/locations/{LOCATION_A}/sales/{USER_ID}').status_code==401
    assert not state['requests']
    assert client.get(f'/api/v1/locations/{UNASSIGNED_LOCATION}/sales/{USER_ID}',headers=HEADERS).status_code==403
    assert not any(r.url.path=='/rest/v1/sales' for r in state['requests'])
    assert client.get(f'/api/v1/locations/{LOCATION_A}/sales/{USER_ID}',headers=HEADERS).status_code==404


def test_rental_report_returns_bulk_details_and_filters_cancelled_period_and_kind(api):
    client,state=api
    active=history_header(1)
    closed=history_header(2,'completed')
    cancelled=history_header(3,'cancelled')
    distant={**history_header(4),'starts_on':'2027-01-01','ends_on':'2027-01-02'}
    seasonal={**history_header(5),'rental_kind':'seasonal','season_id':USER_ID}
    state['bookings']=[active,closed,cancelled,distant,seasonal]
    children=[history_children(row['id']) for row in state['bookings']]
    state['history_items']=[item for items,_ in children for item in items]
    state['history_payments']=[payment for _,payments in children for payment in payments]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-report?view=all&rental_kind=daily&from_date=2026-12-02&to_date=2026-12-02',headers=HEADERS)
    assert response.status_code==200
    assert {row['booking_number'] for row in response.json()}=={1,2}
    assert all(len(row['items'])==2 and len(row['payments'])==2 for row in response.json())
    assert all(row['total']=='85.00' and row['paid_amount']=='50' for row in response.json())
    seasonal_response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-report?view=current&rental_kind=seasonal&season_id={USER_ID}',headers=HEADERS)
    assert seasonal_response.status_code==200
    assert [row['booking_number'] for row in seasonal_response.json()]==[5]


def test_rental_report_separates_current_and_history(api,monkeypatch):
    from datetime import date
    monkeypatch.setattr('app.services.rental_history_service.current_return_date',lambda:date(2026,12,2))
    client,state=api
    state['bookings']=[history_header(1),history_header(2,'completed')]
    state['history_items'],state['history_payments']=history_children(state['bookings'][0]['id'])
    for view,expected in [('current',[1]),('history',[2])]:
        response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-report?view={view}',headers=HEADERS)
        assert response.status_code==200
        assert [row['booking_number'] for row in response.json()]==expected


def test_rental_report_validates_period_and_requires_authorized_site(api):
    client,state=api
    path=f'/api/v1/locations/{LOCATION_A}/rental-report'
    assert client.get(path).status_code==401
    assert client.get(f'/api/v1/locations/{UNASSIGNED_LOCATION}/rental-report',headers=HEADERS).status_code==403
    assert not any(r.url.path=='/rest/v1/rental_bookings' for r in state['requests'])
    for query in ['from_date=2026-12-01','from_date=2026-12-03&to_date=2026-12-01',f'rental_kind=daily&season_id={USER_ID}']:
        assert client.get(path+'?'+query,headers=HEADERS).status_code==422


def test_rental_report_preserves_legacy_paid_policy_and_missing_payment_detail(api):
    client,state=api
    header={**history_header(),'customer':None,'customer_id':None,'created_by':None,'status':'imported',
            'rental_kind':'legacy','is_legacy':True,'legacy_paid_in_full':True,'legacy_code':'OLD-100',
            'legacy_customer_id':'old-person','legacy_customer_snapshot':{'nome':'Mario','cognome':'Rossi'},
            'legacy_reported_paid_amount':'8.00'}
    state['bookings']=[header]
    items,_=history_children(header['id'])
    for item,amount in zip(items,['10.00','-2.00']):
        item.update(rental_inventory_id=None,amount=None,is_legacy=True,legacy_reported_paid_amount=amount)
    state['history_items']=items
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-report?view=history&rental_kind=all',headers=HEADERS)
    assert response.status_code==200 and len(response.json())==1
    booking=response.json()[0]
    assert booking['total']==booking['paid_amount']=='8.00' and booking['balance']=='0'
    assert booking['payments']==[] and booking['subtotal'] is None
    assert booking['items'][1]['legacy_reported_paid_amount']=='-2.00'
    assert 'legacy_customer_snapshot' not in booking


def test_rental_report_reads_all_pages_and_batches_children_instead_of_one_request_per_booking(api):
    client,state=api
    state['bookings']=[history_header(index,'completed') for index in range(1,306)]
    children=[history_children(row['id']) for row in state['bookings']]
    state['history_items']=[item for items,_ in children for item in items]
    state['history_payments']=[payment for _,payments in children for payment in payments]
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-report?view=history',headers=HEADERS)
    assert response.status_code==200 and len(response.json())==305
    assert all(len(row['items'])==2 and len(row['payments'])==2 for row in response.json())
    requests=[r for r in state['requests'] if r.url.path in ('/rest/v1/rental_booking_items','/rest/v1/rental_payments')]
    assert len(requests)<30


def test_exchange_api_preserves_booking_and_passes_expected_inventory_ids(api):
    client,state=api
    header=history_header()
    state['bookings']=[header]
    state['history_items'],state['history_payments']=history_children(header['id'])
    item=state['history_items'][0]
    body={'request_id':str(UUID(int=80001)),'old_inventory_id':USER_ID,'new_inventory_id':str(UUID(int=80002))}
    path=f"/api/v1/locations/{LOCATION_A}/rental-bookings/{header['id']}/items/{item['id']}/exchange"
    response=client.post(path,headers=HEADERS,json=body)
    assert response.status_code==200
    assert response.json()['total']=='85.00' and response.json()['paid_amount']=='50'
    assert state['exchange_payload']=={'p_location_id':LOCATION_A,'p_booking_id':header['id'],'p_item_id':item['id'],
        'p_old_inventory_id':USER_ID,'p_new_inventory_id':body['new_inventory_id'],'p_request_id':body['request_id']}
    assert len([r for r in state['requests'] if r.method=='POST'])==1


@pytest.mark.parametrize('code,status',[('PGRST202',503),('P0001',409),('42501',403),('P0002',404),('22023',422),('40P01',409)])
def test_exchange_api_maps_conflicts_and_missing_migration(api,code,status):
    client,state=api
    state['exchange_error']=code
    path=f'/api/v1/locations/{LOCATION_A}/rental-bookings/{USER_ID}/items/{USER_ID}/exchange'
    body={'request_id':USER_ID,'old_inventory_id':USER_ID,'new_inventory_id':LOCATION_A}
    response=client.post(path,headers=HEADERS,json=body)
    assert response.status_code==status
    if code=='PGRST202':assert '040_rental_item_exchanges.sql' in response.json()['detail']


def test_exchange_api_checks_auth_and_shape_before_rpc(api):
    client,state=api
    path=f'/api/v1/locations/{LOCATION_A}/rental-bookings/{USER_ID}/items/{USER_ID}/exchange'
    body={'request_id':USER_ID,'old_inventory_id':USER_ID,'new_inventory_id':LOCATION_A}
    assert client.post(path,json=body).status_code==401
    assert client.post(path.replace(LOCATION_A,UNASSIGNED_LOCATION,1),headers=HEADERS,json=body).status_code==403
    assert client.post(path,headers=HEADERS,json={**body,'amount':0}).status_code==422
    assert client.post(path,headers=HEADERS,json={**body,'request_id':'invalid'}).status_code==422
    assert not any(r.method=='POST' for r in state['requests'])


def test_exchange_history_and_usage_include_original_units_without_double_counting(api):
    client,state=api
    header=history_header()
    header.update(starts_on='2000-01-01',created_at='2000-01-01T10:00:00Z')
    item=rental_item(0)
    state['items']=[item]
    line=history_children(header['id'])[0][0]
    previous={**line,'rental_inventory_id':item['id'],'delivered_at':'2000-01-01T11:00:00Z','returned_at':'2000-01-02T11:00:00Z'}
    event={'id':str(UUID(int=80003)),'booking_id':header['id'],'booking_item_id':line['id'],'location_id':LOCATION_A,
           'old_inventory_id':item['id'],'new_inventory_id':LOCATION_B,'created_at':'2000-01-02T11:00:00Z',
           'previous_item':previous,'replacement_item':{**line,'rental_inventory_id':LOCATION_B},'booking':header}
    state['exchanges']=[event,{**event,'id':str(UUID(int=80004))}]
    response=client.get(f"/api/v1/locations/{LOCATION_A}/rental-bookings/{header['id']}/exchanges",headers=HEADERS)
    assert response.status_code==200 and len(response.json())==2
    response=client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}",headers=HEADERS)
    assert response.status_code==200
    assert response.json()['statistics']['rental_count']==1
    assert response.json()['statistics']['rentals_since_last_repair']==1
    state['exchange_history_error']='PGRST205'
    assert client.get(f"/api/v1/locations/{LOCATION_A}/rental-inventory/{item['id']}",headers=HEADERS).status_code==200


def test_current_rental_report_includes_actual_today_returns_and_excludes_future_bookings(api,monkeypatch):
    from datetime import date
    monkeypatch.setattr('app.services.rental_history_service.current_return_date',lambda:date(2026,12,2))
    client,state=api
    state['bookings']=[
        {**history_header(1),'starts_on':'2026-12-02'},
        {**history_header(2),'ends_on':'2026-12-02'},
        {**history_header(3),'starts_on':'2026-11-01','ends_on':'2026-11-03'},
        history_header(4,'completed'),
        history_header(5,'active'),
        history_header(6,'completed'),
        {**history_header(7),'starts_on':'2026-12-03'},
        {**history_header(8,'cancelled'),'starts_on':'2026-12-02'},
    ]
    items=[]
    for header in state['bookings']:
        children,_=history_children(header['id'])
        for child in children:
            child['id']=str(UUID(int=10000+len(items)))
            if header['booking_number'] in (4,5):
                child['returned_at']='2026-12-01T23:30:00Z'
            if header['booking_number']==6:
                child['returned_at']='2026-12-01T12:00:00Z'
            items.append(child)
    state['history_items']=items
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-report?view=current',headers=HEADERS)
    assert response.status_code==200
    assert [row['booking_number'] for row in response.json()]==[1,2,3,4,5]
    returned=[row for row in response.json() if row['booking_number']==4][0]
    assert returned['last_returned_at']=='2026-12-01T23:30:00Z'
    history=client.get(f'/api/v1/locations/{LOCATION_A}/rental-report?view=history',headers=HEADERS)
    assert [row['booking_number'] for row in history.json()]==[4,5,6]
    ordinary=client.get(f'/api/v1/locations/{LOCATION_A}/rental-bookings?scope=all',headers=HEADERS)
    assert ordinary.status_code==200
    assert next(row for row in ordinary.json() if row['booking_number']==4)['last_returned_at']=='2026-12-01T23:30:00Z'


def test_returns_keeps_overdue_and_old_balances_and_completed_today_but_excludes_old_settled_and_future(api,monkeypatch):
    from datetime import date
    monkeypatch.setattr('app.services.rental_history_service.current_return_date',lambda:date(2026,11,21))
    client,state=api
    bookings=[];items=[];payments=[]
    # id, scadenza, rientro effettivo, saldato, registrazione del saldo
    cases=[
        (1,'2026-11-20',None,False,None),
        (2,'2026-11-10','2026-11-10T10:00:00Z',False,None),
        (3,'2026-11-25','2026-11-20T23:30:00Z',True,'2026-11-20T12:00:00Z'),
        (4,'2026-11-10','2026-11-10T10:00:00Z',True,'2026-11-10T12:00:00Z'),
        (5,'2026-11-25',None,False,None),
        (6,'2026-11-10','2026-11-10T10:00:00Z',True,'2026-11-21T12:00:00Z'),
    ]
    for number,end,returned,settled,paid_at in cases:
        header={**history_header(number,'completed' if settled else 'active'),'starts_on':'2026-11-01','ends_on':end}
        bookings.append(header)
        line=history_children(header['id'])[0][0]
        items.append({**line,'id':str(UUID(int=20000+number)),'returned_at':returned})
        if settled:
            payment=history_children(header['id'])[1][0]
            payments.append({**payment,'id':str(UUID(int=21000+number)),'amount':'34','paid_at':paid_at,'created_at':paid_at})
    state.update(bookings=bookings,history_items=items,history_payments=payments)
    response=client.get(f'/api/v1/locations/{LOCATION_A}/rental-returns',headers=HEADERS)
    assert response.status_code==200
    rows=response.json()['bookings']
    assert {row['booking_number'] for row in rows}=={1,2,3,6}
    assert next(row for row in rows if row['booking_number']==2)['balance']=='34.00'
    assert next(row for row in rows if row['booking_number']==6)['balance']=='0.00'
    # I noleggi importati e quelli eliminati non tornano nelle attività quotidiane.
    bookings[0]['deleted_at']='2026-11-21T11:00:00Z'
    bookings[1]['is_legacy']=True
    state['bookings']=bookings
    rows=client.get(f'/api/v1/locations/{LOCATION_A}/rental-returns',headers=HEADERS).json()['bookings']
    assert {row['booking_number'] for row in rows}=={3,6}


def test_repair_creation_exposes_required_return_confirmation_and_forwards_the_exact_booking(api):
    client,state=api
    item=rental_item(0)
    state['items']=[item]
    path=f'/api/v1/locations/{LOCATION_A}/repairs'
    data={'repair_id':USER_ID,'code':item['code'],'repair_type':'wax'}
    state['repair_error']='P0001'
    state['repair_error_details']=json.dumps({'code':'repair_return_required','booking_id':LOCATION_B})
    response=client.post(path,headers=HEADERS,json=data)
    assert response.status_code==409
    assert response.json()['detail']=={'code':'repair_return_required','booking_id':LOCATION_B,
        'message':"L'articolo è attualmente noleggiato, vuoi farlo rientrare per mandarlo in riparazione?"}
    assert not state.get('repairs')
    assert state['repair_payload']['p_return_booking_id'] is None
    del state['repair_error']
    response=client.post(path,headers=HEADERS,json={**data,'return_booking_id':LOCATION_B})
    assert response.status_code==201
    assert state['repair_payload']['p_return_booking_id']==LOCATION_B
    assert state['repair_payload']['p_repair_id']==USER_ID
    assert len(state['repairs'])==1
