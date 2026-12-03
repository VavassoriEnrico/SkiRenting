"""Conferma atomica su PostgreSQL temporaneo: il progetto Supabase non viene usato."""
import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg import sql
from psycopg.types.json import Jsonb

pytestmark = pytest.mark.skipif(not os.environ.get('SKIRENTING_TEST_PG_HOST'), reason='PostgreSQL temporaneo non configurato')
USER_A = '10000000-0000-0000-0000-000000000001'
USER_B = '10000000-0000-0000-0000-000000000002'
SITE_A = '20000000-0000-0000-0000-000000000001'
SITE_B = '20000000-0000-0000-0000-000000000002'


@pytest.fixture(scope='module')
def confirmation_database():
    host = os.environ['SKIRENTING_TEST_PG_HOST']
    assert host.startswith('/private/tmp/')
    kwargs = {'host': host, 'port': os.environ.get('SKIRENTING_TEST_PG_PORT', '55439')}
    name = f'skirenting_confirmation_{uuid4().hex}'
    with psycopg.connect(dbname='postgres', autocommit=True, **kwargs) as admin:
        admin.execute(sql.SQL('create database {}').format(sql.Identifier(name)))
        try:
            with psycopg.connect(dbname=name, autocommit=True, **kwargs) as conn:
                conn.execute('''
                  create schema auth; create table auth.users(id uuid primary key);
                  create function auth.uid() returns uuid language sql stable as $$
                    select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid
                  $$;
                  grant usage on schema auth to authenticated, anon;
                  create schema storage;
                  create table storage.buckets(id text primary key,name text,public boolean default false,file_size_limit bigint,allowed_mime_types text[]);
                  create table storage.objects(id uuid primary key default gen_random_uuid(),bucket_id text references storage.buckets(id),name text);
                  alter table storage.objects enable row level security;
                  grant usage on schema storage to authenticated,anon;
                  grant select,insert,update,delete on storage.objects to authenticated;
                  grant select on storage.buckets to authenticated;

                  create table operator_profiles(id uuid primary key references auth.users(id),
                    created_at timestamptz default now(),name text);
                  create table locations(id uuid primary key,name text);
                  create table operator_locations(operator_id uuid references operator_profiles(id),
                    location_id uuid references locations(id),primary key(operator_id,location_id));
                ''')
                for user in [USER_A, USER_B]:
                    conn.execute('insert into auth.users values(%s)', (user,))
                    conn.execute("insert into operator_profiles(id,name) values(%s,'Banco')", (user,))
                conn.execute("insert into locations values(%s,'Madesimo'),(%s,'Sede 2')", (SITE_A, SITE_B))
                conn.execute('insert into operator_locations values(%s,%s),(%s,%s),(%s,%s)',
                             (USER_A, SITE_A, USER_A, SITE_B, USER_B, SITE_A))
                folder = Path(__file__).resolve().parents[2] / 'sql'
                for file in ['001_operator_read_policies.sql', '002_material_catalog_and_inventory.sql',
                             '005_create_rental_item.sql', '006_customers.sql',
                             '007_rental_bookings_and_payments.sql', '008_hotels_management.sql',
                             '009_hotels_discount.sql', '010_rental_rates.sql',
                             '011_rental_inventory_transfers.sql', '012_confirm_rental_booking.sql',
                             '013_register_rental_return.sql', '014_register_rental_payment.sql', '015_customer_profile_fields.sql', '016_legacy_customer_import.sql',
                             '017_customer_management.sql', '017_customer_management.sql',
                             '018_material_repairs.sql', '018_material_repairs.sql',
                             '019_material_repairs_workflow.sql', '019_material_repairs_workflow.sql',
                             '020_promotions.sql', '020_promotions.sql',
                             '021_apply_rental_promotions.sql', '021_apply_rental_promotions.sql',
                             '022_promotions_period.sql', '022_promotions_period.sql',
                             '023_seasonal_rentals.sql', '023_seasonal_rentals.sql',
                             '024_seasonal_automatic_packs.sql', '024_seasonal_automatic_packs.sql',
                             '025_generic_poles.sql', '025_generic_poles.sql',
                             '026_generic_pole_quantities.sql', '026_generic_pole_quantities.sql',
                             '027_daily_pack_rates.sql', '027_daily_pack_rates.sql',
                             '028_apply_daily_packs.sql', '028_apply_daily_packs.sql',
                             '029_delete_rental_bookings.sql', '029_delete_rental_bookings.sql',
                             '030_import_legacy_rentals.sql', '030_import_legacy_rentals.sql',
                             '031_sale_stock_arrivals.sql', '031_sale_stock_arrivals.sql',
                             '032_archive_rental_inventory.sql', '032_archive_rental_inventory.sql',
                             '033_rental_stock_arrivals.sql', '033_rental_stock_arrivals.sql',
                             '034_reactivate_rental_inventory.sql', '034_reactivate_rental_inventory.sql',
                             '035_rental_customer_phone.sql', '035_rental_customer_phone.sql',
                             '036_customer_documents.sql', '036_customer_documents.sql',
                             '037_sales.sql', '037_sales.sql',
                             '038_retired_inventory_actions.sql', '038_retired_inventory_actions.sql',
                             '039_rental_extensions.sql', '039_rental_extensions.sql',
                             '040_rental_item_exchanges.sql', '040_rental_item_exchanges.sql',
                             '041_repair_with_rental_return.sql', '041_repair_with_rental_return.sql',
                             '042_manual_pack_exclusions.sql', '042_manual_pack_exclusions.sql',
                             '043_poles_included_with_skis.sql', '043_poles_included_with_skis.sql']:
                    conn.execute((folder / file).read_text(), prepare=False)
                conn.execute("insert into customers(id,first_name,last_name,phone) values(%s,'Mario','Rossi','+39 333001234')", (USER_A,))
                group = str(conn.execute("select id from material_groups where name='ALLMOUNTAIN'").fetchone()[0])
                category = str(conn.execute("select id from material_categories where code='ski'").fetchone()[0])
                conn.execute('''update rental_rates set daily_price_1_day=20,daily_price_2_days=18,
                    daily_price_3_days=16,daily_price_4_days=15,daily_price_5_days=14,
                    daily_price_6_days=12,daily_price_7_plus_days=10 where group_id=%s''', (group,))
                conn.execute("update hotels set discount=15 where name='Albergo 1'")
                hotel = str(conn.execute("select id from hotels where name='Albergo 1'").fetchone()[0])
                conn.execute("select set_config('request.jwt.claim.sub',%s,false)", (USER_A,))
                conn.execute('set role authenticated')
                ids = []
                for code in ['+001', '0002']:
                    body = {'category_id': category, 'group_id': group, 'code': code,
                            'new_variant': {'brand': 'Marca', 'model': 'Modello', 'details': {'length_cm': 164}}}
                    ids.append(conn.execute('select skirenting_create_rental_item(%s,%s)',
                               (SITE_A, Jsonb(body))).fetchone()[0]['id'])
                conn.execute('reset role')
                yield conn, {'dbname': name, **kwargs}, ids, hotel, group
        finally:
            admin.execute(sql.SQL('drop database {}').format(sql.Identifier(name)))


@pytest.fixture
def setup(confirmation_database):
    conn, kwargs, ids, hotel, group = confirmation_database
    with conn.transaction(force_rollback=True):
        conn.execute('set local role authenticated')
        conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_A,))
        yield conn, ids, hotel, group


def payload(ids, **changes):
    return {'customer_id': USER_A, 'starts_on': '2026-12-01', 'ends_on': '2026-12-03',
            'inventory_ids': [ids[0]], 'hotel_id': None, 'expected_total': '48.00', 'payment': None, **changes}


def confirm(conn, data, booking_id=None, site=SITE_A):
    function = 'skirenting_confirm_rental_booking_with_pack_choices' if data.get('standalone_line_keys') else 'skirenting_confirm_rental_booking'
    return conn.execute(f'select {function}(%s,%s,%s)',
                        (site, booking_id or str(uuid4()), Jsonb(data))).fetchone()[0]


@pytest.mark.parametrize('excluded_main', [False, True])
def test_daily_manual_pack_exclusion_is_priced_and_saved_atomically(setup, excluded_main):
    conn, ids, _, group = setup
    _, selection = seasonal_setup(conn, ids)
    boot = selection['inventory_ids'][1]
    conn.execute('update rental_rates set pack_price_1_day=25 where group_id=%s', (group,))
    conn.execute('update rental_rates set daily_price_1_day=10 where group_id=(select group_id from rental_inventory where id=%s)', (boot,))
    excluded = [ids[0] if excluded_main else boot]
    data = payload(ids, ends_on='2026-12-01', inventory_ids=[ids[0], boot], standalone_line_keys=excluded, expected_total='30')
    with pytest.raises(psycopg.errors.RaiseException, match='Aggiorna i prezzi'), conn.transaction():
        confirm(conn, {**data, 'expected_total': '25'})
    booking_id = str(uuid4())
    result = confirm(conn, data, booking_id)
    assert result['total'] == 30
    assert conn.execute('select seasonal_pricing,seasonal_pack_main_id from rental_booking_items where booking_id=%s', (booking_id,)).fetchall() == [('single', None), ('single', None)]
    assert confirm(conn, data, booking_id) == result
    with pytest.raises(psycopg.errors.RaiseException, match='dati diversi'), conn.transaction():
        confirm(conn, {**data, 'standalone_line_keys': []}, booking_id)


def test_daily_poles_stay_free_regardless_of_pack_exclusions_without_forming_pack(setup):
    conn, ids, _, _ = setup
    generic, group = conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set daily_price_1_day=5 where group_id=%s', (group,))
    result = confirm(conn, payload(ids, ends_on='2026-12-01', inventory_ids=[ids[0], generic], pole_quantity=2,
                                   standalone_line_keys=[f'{generic}:1'], expected_total='25'))
    assert result['total'] == 25
    rows = conn.execute('select amount,seasonal_pricing,seasonal_pack_main_id::text from rental_booking_items where booking_id=%s and rental_inventory_id=%s order by amount', (result['id'], generic)).fetchall()
    assert rows == [(0, 'included', None), (5, 'single', None)]
    assert conn.execute('select seasonal_pack_main_id::text from rental_booking_items where booking_id=%s and rental_inventory_id=%s', (result['id'], ids[0])).fetchone()[0] is None


@pytest.mark.parametrize('kind', ['daily', 'seasonal'])
@pytest.mark.parametrize('exclude', ['main', 'boot'])
def test_excluding_ski_or_boot_does_not_remove_free_poles(setup, kind, exclude):
    conn, ids, _, group = setup
    season, selection = seasonal_setup(conn, ids)
    boot = selection['inventory_ids'][1]
    generic = conn.execute("select id::text from rental_inventory where code='1' and is_generic").fetchone()[0]
    conn.execute('update rental_rates set pack_price_1_day=25 where group_id=%s', (group,))
    conn.execute('update rental_rates set daily_price_1_day=10 where group_id=(select group_id from rental_inventory where id=%s)', (boot,))
    conn.execute('update seasonal_rates set single_price=40 where group_id=(select group_id from rental_inventory where id=%s)', (boot,))
    choices = [ids[0] if exclude == 'main' else boot]
    if kind == 'daily':
        result = confirm(conn, payload(ids, ends_on='2026-12-01', inventory_ids=[ids[0], boot, generic],
                                       standalone_line_keys=choices, expected_total='30'))
    else:
        data = {**selection, 'inventory_ids': [ids[0], boot, generic], 'standalone_line_keys': choices,
                'customer_id': USER_A, 'expected_return_date': season['return_date'], 'expected_total': '140', 'payment': None}
        quote = conn.execute('select skirenting_seasonal_quote(%s,%s)', (SITE_A, Jsonb(data))).fetchone()[0]
        assert quote['total'] == 140 and quote['bundles'] == []
        result = conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)', (SITE_A, str(uuid4()), Jsonb(data))).fetchone()[0]
    rows = conn.execute('select rental_inventory_id::text,amount,seasonal_pricing,seasonal_pack_main_id from rental_booking_items where booking_id=%s', (result['id'],)).fetchall()
    assert all(row[3] is None for row in rows)
    assert next(row for row in rows if row[0] == generic)[1:] == (0, 'included', None)
    assert sum(row[1] for row in rows) == (30 if kind == 'daily' else 140)
    assert all(row[2] == 'single' for row in rows if row[0] != generic)


@pytest.mark.parametrize('excluded_main', [False, True])
def test_seasonal_manual_pack_exclusion_matches_saved_booking(setup, excluded_main):
    conn, ids, *_ = setup
    season, data = seasonal_setup(conn, ids)
    boot = data['inventory_ids'][1]
    conn.execute('update seasonal_rates set single_price=40 where group_id=(select group_id from rental_inventory where id=%s)', (boot,))
    data.update(inventory_ids=[ids[0], boot], standalone_line_keys=[ids[0] if excluded_main else boot])
    quote = conn.execute('select skirenting_seasonal_quote_with_pack_choices(%s,%s)', (SITE_A, Jsonb(data))).fetchone()[0]
    assert quote['total'] == 140 and quote['bundles'] == []
    assert all(line['price_mode'] == 'single' and line['pack_main_id'] is None for line in quote['items'])
    assert quote['standalone_line_keys'] == data['standalone_line_keys']
    request = {**data, 'customer_id': USER_A, 'expected_return_date': season['return_date'], 'expected_total': '140', 'payment': None}
    booking_id = str(uuid4())
    result = conn.execute('select skirenting_confirm_seasonal_rental_with_pack_choices(%s,%s,%s)', (SITE_A, booking_id, Jsonb(request))).fetchone()[0]
    assert result['total'] == 140
    assert conn.execute('select count(*) from rental_booking_items where booking_id=%s and seasonal_pricing=\'single\' and seasonal_pack_main_id is null', (booking_id,)).fetchone()[0] == 2
    assert conn.execute('select skirenting_confirm_seasonal_rental_with_pack_choices(%s,%s,%s)', (SITE_A, booking_id, Jsonb(request))).fetchone()[0] == result


def test_seasonal_poles_stay_free_regardless_of_pack_exclusions_without_forming_pack(setup):
    conn, ids, *_ = setup
    _, data = seasonal_setup(conn, ids)
    generic, group = conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update seasonal_rates set single_price=5 where group_id=%s', (group,))
    data.update(inventory_ids=[ids[0], generic], pole_quantity=2, standalone_line_keys=[f'{generic}:1'])
    quote = conn.execute('select skirenting_seasonal_quote_with_pack_choices(%s,%s)', (SITE_A, Jsonb(data))).fetchone()[0]
    assert quote['total'] == 105
    lines = {line['line_key']: line for line in quote['items']}
    assert lines[f'{generic}:1']['price_mode'] == 'included' and lines[f'{generic}:1']['amount'] == 0
    assert lines[f'{generic}:2']['price_mode'] == 'single' and lines[f'{generic}:2']['amount'] == 5
    assert lines[f'{generic}:1']['pack_main_id'] is None
    assert lines[ids[0]]['pack_main_id'] is None


@pytest.mark.parametrize('choices', [None, 'wrong', ['wrong'], [str(uuid4())]])
def test_invalid_manual_pack_exclusions_are_rejected_without_writing(setup, choices):
    conn, ids, *_ = setup
    with pytest.raises(psycopg.errors.InvalidParameterValue), conn.transaction():
        confirm(conn, payload(ids, standalone_line_keys=choices))
    assert conn.execute('select count(*) from rental_bookings').fetchone()[0] == 0


def test_deposit_snapshots_and_idempotent_retry(setup):
    conn, ids, hotel, _ = setup
    data = payload(ids, hotel_id=hotel, expected_total='40.80', notes='Ritiro alle 9', payment={
        'amount': '20', 'payment_method': 'Carta', 'paid_at': '2026-11-21T13:30:00+00:00', 'notes': 'Acconto'})
    booking_id = str(uuid4())
    first = confirm(conn, data, booking_id)
    second = confirm(conn, data, booking_id)
    assert first == second
    assert Decimal(str(first['total'])) == Decimal('40.80')
    assert Decimal(str(first['balance'])) == Decimal('20.80')
    assert conn.execute('select count(*) from rental_payments where booking_id=%s', (booking_id,)).fetchone()[0] == 1
    assert conn.execute('select code_snapshot from rental_booking_items where booking_id=%s', (booking_id,)).fetchone()[0] == '+001'
    assert conn.execute('select notes from rental_bookings where id=%s', (booking_id,)).fetchone()[0] == 'Ritiro alle 9'
    assert first['notes'] == 'Ritiro alle 9'
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        confirm(conn, {**data, 'expected_total': '39'}, booking_id)


def test_pay_later_and_full_payment(setup):
    conn, ids, _, _ = setup
    later = confirm(conn, payload(ids))
    assert later['paid_amount'] == 0 and later['balance'] == 48
    full = confirm(conn, payload(ids, inventory_ids=[ids[1]], payment={
        'amount': '48', 'payment_method': 'Contanti', 'paid_at': '2026-11-21T14:00:00+01:00'}))
    assert full['balance'] == 0


@pytest.mark.parametrize('problem', ['price', 'payment', 'duplicate', 'customer'])
def test_failures_leave_no_partial_records(setup, problem):
    conn, ids, _, _ = setup
    data = payload(ids)
    if problem == 'price': data['expected_total'] = '1'
    if problem == 'payment': data['payment'] = {'amount': '99', 'payment_method': 'Carta', 'paid_at': '2026-11-21T10:00:00Z'}
    if problem == 'duplicate': data['inventory_ids'] = [ids[0], ids[0]]
    if problem == 'customer': data['customer_id'] = str(uuid4())
    with pytest.raises(psycopg.Error), conn.transaction(): confirm(conn, data)
    assert conn.execute('select count(*) from rental_bookings').fetchone()[0] == 0
    assert conn.execute('select count(*) from rental_booking_items').fetchone()[0] == 0
    assert conn.execute('select count(*) from rental_payments').fetchone()[0] == 0


def test_overlaps_block_but_non_overlapping_dates_are_allowed(setup):
    conn, ids, _, _ = setup
    confirm(conn, payload(ids))
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        confirm(conn, payload(ids, starts_on='2026-12-03', ends_on='2026-12-05'))
    assert confirm(conn, payload(ids, starts_on='2026-12-04', ends_on='2026-12-06'))['total'] == 48


def test_transfer_and_booking_cannot_ignore_each_other(setup):
    conn, ids, _, _ = setup
    confirm(conn, payload(ids))
    with pytest.raises(psycopg.Error), conn.transaction():
        conn.execute('select skirenting_transfer_rental_item(%s,%s,%s)', (ids[0], SITE_A, SITE_B))
    conn.execute('select skirenting_transfer_rental_item(%s,%s,%s)', (ids[1], SITE_A, SITE_B))
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        confirm(conn, payload(ids, inventory_ids=[ids[1]]))


def test_missing_rate_and_unauthorized_site_are_rejected(setup):
    conn, ids, _, group = setup
    conn.execute('update rental_rates set daily_price_3_days=null where group_id=%s', (group,))
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction(): confirm(conn, payload(ids))
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        confirm(conn, payload(ids), site=SITE_B)


def test_new_groups_get_rate_rows_automatically(setup):
    conn, _, _, _ = setup
    conn.execute('reset role')
    category = conn.execute("select id from material_categories where code='ski'").fetchone()[0]
    group = conn.execute("insert into material_groups(category_id,name) values(%s,'TEST NEW') returning id", (category,)).fetchone()[0]
    assert conn.execute('select daily_price_1_day from rental_rates where group_id=%s', (group,)).fetchone() == (None,)


def test_two_concurrent_confirmations_cannot_book_the_same_item(confirmation_database):
    owner, kwargs, ids, _, _ = confirmation_database
    barrier = Barrier(2)
    booking_ids = [str(uuid4()), str(uuid4())]

    def run(index):
        try:
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set local role authenticated')
                conn.execute("select set_config('request.jwt.claim.sub',%s,true)", ([USER_A, USER_B][index],))
                barrier.wait(timeout=10)
                return confirm(conn, payload(ids, starts_on='2028-01-01', ends_on='2028-01-03'), booking_ids[index])
        except psycopg.errors.RaiseException:
            return None
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, [0, 1]))
        assert sum(result is not None for result in results) == 1
    finally:
        owner.execute('delete from rental_booking_items where booking_id=any(%s::uuid[])', (booking_ids,))
        owner.execute('delete from rental_bookings where id=any(%s::uuid[])', (booking_ids,))


def register_return(conn, code='+001', request_id=None, site=SITE_A):
    return conn.execute('select skirenting_register_rental_return(%s,%s,%s)',
                        (site, request_id or str(uuid4()), code)).fetchone()[0]


@pytest.mark.parametrize('paid', [False, True])
def test_return_partial_complete_and_idempotence(setup, paid):
    conn, ids, _, _ = setup
    today = str(conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    payment = {'amount': '40', 'payment_method': 'Carta', 'paid_at': '2026-11-21T10:00:00Z'} if paid else None
    booking = confirm(conn, payload(ids, inventory_ids=ids, starts_on=today, ends_on=today,
                                   expected_total='40', payment=payment))
    request_id = str(uuid4())
    first = register_return(conn, request_id=request_id)
    assert str(first['booking_id']) == booking['id']
    timestamp = conn.execute('select returned_at,delivered_at,returned_by from rental_booking_items where rental_inventory_id=%s', (ids[0],)).fetchone()
    assert timestamp[0] is not None and timestamp[1] is None and str(timestamp[2]) == USER_A
    assert conn.execute('select status from rental_bookings where id=%s', (booking['id'],)).fetchone()[0] == 'active'
    assert register_return(conn, request_id=request_id) == first
    assert conn.execute('select returned_at from rental_booking_items where rental_inventory_id=%s', (ids[0],)).fetchone()[0] == timestamp[0]
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        register_return(conn, code='0002', request_id=request_id)
    register_return(conn, code='0002')
    assert conn.execute('select status from rental_bookings where id=%s', (booking['id'],)).fetchone()[0] == ('completed' if paid else 'active')
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        register_return(conn)
    # Il rientro fisico libera l'esemplare anche con saldo pendente.
    confirm(conn, payload(ids, starts_on=today, ends_on=today, expected_total='20'))


def test_return_future_wrong_site_and_no_direct_writes(setup):
    conn, ids, _, _ = setup
    future = str(conn.execute("select (now() at time zone 'Europe/Rome')::date + 20").fetchone()[0])
    confirm(conn, payload(ids, starts_on=future, ends_on=future, expected_total='20'))
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        register_return(conn)
    with pytest.raises(psycopg.errors.NoDataFound), conn.transaction():
        register_return(conn, site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('update rental_booking_items set returned_at=now()')
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('select * from rental_return_requests')
    assert conn.execute('select returned_at from rental_booking_items').fetchone()[0] is None


@pytest.mark.parametrize('same_code', [True, False])
def test_concurrent_returns_are_serialized(confirmation_database, same_code):
    owner, kwargs, ids, _, _ = confirmation_database
    booking_id = str(uuid4())
    today = str(owner.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    with owner.transaction():
        owner.execute('set local role authenticated')
        owner.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_A,))
        confirm(owner, payload(ids, starts_on=today, ends_on=today, inventory_ids=ids, expected_total='40',
            payment={'amount': '40', 'payment_method': 'Carta', 'paid_at': '2026-11-21T10:00:00Z'}), booking_id)
    barrier = Barrier(2)
    def run(index):
        try:
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set local role authenticated')
                conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_A,))
                conn.execute("set local lock_timeout='5s'")
                barrier.wait(timeout=5)
                register_return(conn, code='+001' if same_code or index == 0 else '0002')
            return 'ok'
        except psycopg.errors.RaiseException:
            return 'already returned'
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, [0, 1]))
        assert results.count('ok') == (1 if same_code else 2)
        status = owner.execute('select status from rental_bookings where id=%s', (booking_id,)).fetchone()[0]
        assert status == ('active' if same_code else 'completed')
    finally:
        owner.execute('delete from rental_return_requests where booking_id=%s', (booking_id,))
        owner.execute('delete from rental_payments where booking_id=%s', (booking_id,))
        owner.execute('delete from rental_booking_items where booking_id=%s', (booking_id,))
        owner.execute('delete from rental_bookings where id=%s', (booking_id,))


def record_payment(conn, booking_id, amount='20', payment_id=None, site=SITE_A):
    return conn.execute('select skirenting_register_rental_payment(%s,%s,%s,%s)',
        (site, booking_id, payment_id or str(uuid4()), Jsonb({'amount': amount, 'payment_method': 'Contanti',
         'paid_at': '2026-11-21T12:30:00Z', 'notes': 'Saldo'}))).fetchone()[0]


@pytest.mark.parametrize('already_completed', [False, True])
def test_return_payments_partial_full_and_idempotent(setup, already_completed):
    conn, ids, _, _ = setup
    today = str(conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    booking = confirm(conn, payload(ids, starts_on=today, ends_on=today, inventory_ids=ids, expected_total='40'))
    register_return(conn)
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        record_payment(conn, booking['id'])
    register_return(conn, code='0002')
    if already_completed:
        # Simula prenotazioni già concluse con un residuo, come nello storico.
        conn.execute('reset role')
        conn.execute("update rental_bookings set status='completed' where id=%s", (booking['id'],))
        conn.execute('set local role authenticated')
    payment_id = str(uuid4())
    first = record_payment(conn, booking['id'], payment_id=payment_id)
    assert record_payment(conn, booking['id'], payment_id=payment_id) == first
    assert conn.execute('select count(*) from rental_payments where booking_id=%s', (booking['id'],)).fetchone()[0] == 1
    assert conn.execute('select status from rental_bookings where id=%s', (booking['id'],)).fetchone()[0] == ('completed' if already_completed else 'active')
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        record_payment(conn, booking['id'], amount='10', payment_id=payment_id)
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        record_payment(conn, booking['id'], amount='21')
    final_id = str(uuid4())
    record_payment(conn, booking['id'], payment_id=final_id)
    record_payment(conn, booking['id'], payment_id=final_id)
    assert conn.execute('select sum(amount),count(*) from rental_payments where booking_id=%s', (booking['id'],)).fetchone() == (Decimal('40'), 2)
    assert conn.execute('select status from rental_bookings where id=%s', (booking['id'],)).fetchone()[0] == 'completed'


@pytest.mark.parametrize('amount', ['0', '-1', '1.001', 'NaN', 'Infinity'])
def test_return_payments_reject_invalid_amounts(setup, amount):
    conn, ids, _, _ = setup
    booking = confirm(conn, payload(ids))
    with pytest.raises(psycopg.errors.InvalidParameterValue), conn.transaction():
        record_payment(conn, booking['id'], amount=amount)
    assert conn.execute('select count(*) from rental_payments').fetchone()[0] == 0


def test_return_payment_site_and_direct_write_security(setup):
    conn, ids, _, _ = setup
    booking = confirm(conn, payload(ids))
    with pytest.raises(psycopg.errors.NoDataFound), conn.transaction():
        record_payment(conn, booking['id'], site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
        record_payment(conn, booking['id'], site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute("insert into rental_payments(booking_id,amount,payment_method,created_by) values(%s,20,'Carta',%s)", (booking['id'], USER_A))


def test_concurrent_balance_payments_do_not_overpay(confirmation_database):
    owner, kwargs, ids, _, _ = confirmation_database
    booking_id = str(uuid4())
    today = str(owner.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    with owner.transaction():
        owner.execute('set local role authenticated')
        owner.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_A,))
        confirm(owner, payload(ids, starts_on=today, ends_on=today, expected_total='20'), booking_id)
        register_return(owner)
    barrier = Barrier(2)
    def run(_):
        try:
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set local role authenticated')
                conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_A,))
                conn.execute("set local lock_timeout='5s'")
                barrier.wait(timeout=5)
                record_payment(conn, booking_id)
            return 'ok'
        except psycopg.errors.RaiseException:
            return 'already paid'
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, [0, 1]))
        assert results.count('ok') == 1
        assert owner.execute('select sum(amount),count(*) from rental_payments where booking_id=%s', (booking_id,)).fetchone() == (Decimal('20'), 1)
        assert owner.execute('select status from rental_bookings where id=%s', (booking_id,)).fetchone()[0] == 'completed'
    finally:
        owner.execute('delete from rental_return_requests where booking_id=%s', (booking_id,))
        owner.execute('delete from rental_payments where booking_id=%s', (booking_id,))
        owner.execute('delete from rental_booking_items where booking_id=%s', (booking_id,))
        owner.execute('delete from rental_bookings where id=%s', (booking_id,))


@pytest.mark.parametrize('status,return_material,message', [
    ('cancelled', True, 'annullato'),
    ('completed', False, 'Completa il rientro'),
])
def test_closed_payment_still_requires_valid_booking_and_returned_material(setup, status, return_material, message):
    conn, ids, _, _ = setup
    today = str(conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    booking = confirm(conn, payload(ids, starts_on=today, ends_on=today, expected_total='20'))
    if return_material:
        register_return(conn)
    conn.execute('reset role')
    conn.execute('update rental_bookings set status=%s where id=%s', (status, booking['id']))
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.errors.RaiseException, match=message), conn.transaction():
        record_payment(conn, booking['id'])
    assert conn.execute('select count(*) from rental_payments where booking_id=%s', (booking['id'],)).fetchone()[0] == 0


def test_customer_delete_preserves_rentals_payments_and_import_archive(setup):
    conn, ids, _, _ = setup
    today = str(conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    booking = confirm(conn, payload(ids, starts_on=today, ends_on=today, expected_total='20',
        payment={'amount':'20','payment_method':'Carta','paid_at':'2026-11-21T10:00:00Z'}))
    batch_id = str(uuid4())
    conn.execute('reset role')
    conn.execute("insert into customer_import_batches(id,source_filename,source_sha256,source_headers,row_count) values(%s,'sample.csv',%s,'[]',1)", (batch_id,'a'*64))
    conn.execute("insert into customer_import_rows(batch_id,source_row,customer_id,raw_data) values(%s,1,%s,'{}')", (batch_id,USER_A))
    conn.execute('set local role authenticated')
    conn.execute('select skirenting_delete_customer(%s)', (USER_A,))
    first_deleted_at = conn.execute('select deleted_at from customers where id=%s', (USER_A,)).fetchone()[0]
    assert first_deleted_at is not None
    conn.execute('select skirenting_delete_customer(%s)', (USER_A,))
    assert conn.execute('select deleted_at from customers where id=%s', (USER_A,)).fetchone()[0] == first_deleted_at
    assert conn.execute('select count(*) from customers where deleted_at is null and id=%s', (USER_A,)).fetchone()[0] == 0
    row = conn.execute('select c.first_name,b.customer_id from rental_bookings b join customers c on c.id=b.customer_id where b.id=%s', (booking['id'],)).fetchone()
    assert row[0] == 'Mario' and str(row[1]) == USER_A
    assert conn.execute('select sum(amount) from rental_payments where booking_id=%s', (booking['id'],)).fetchone()[0] == Decimal('20')
    register_return(conn)  # I rientri dei vecchi noleggi continuano a funzionare.
    with pytest.raises(psycopg.errors.RaiseException, match='Cliente non più disponibile'), conn.transaction():
        confirm(conn, payload(ids, inventory_ids=[ids[1]], starts_on=today, ends_on=today, expected_total='20'))
    conn.execute('reset role')
    assert conn.execute('select count(*) from customer_import_rows where batch_id=%s', (batch_id,)).fetchone()[0] == 1
    conn.execute('set local role authenticated')


def test_customer_delete_requires_operator_access_and_flags_are_protected(setup):
    conn, _, _, _ = setup
    for role in ['anon', 'authenticated']:
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            conn.execute(f'set local role {role}')
            conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(uuid4()),))
            conn.execute('select skirenting_delete_customer(%s)', (USER_A,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('update customers set deleted_at=now() where id=%s', (USER_A,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('delete from customers where id=%s', (USER_A,))
    with pytest.raises(psycopg.errors.NoDataFound), conn.transaction():
        conn.execute('select skirenting_delete_customer(%s)', (str(uuid4()),))
    assert conn.execute('select deleted_at from customers where id=%s', (USER_A,)).fetchone()[0] is None


def test_material_repairs_constraints_and_completed_history(setup):
    conn, ids, _, _ = setup
    conn.execute('reset role')
    repair = conn.execute("insert into material_repairs(rental_inventory_id,repair_type,created_by) values(%s,'edges_and_wax',%s) returning id", (ids[0],USER_A)).fetchone()[0]
    with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
        conn.execute("insert into material_repairs(rental_inventory_id,repair_type,created_by) values(%s,'wax',%s)", (ids[0],USER_A))
    with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
        conn.execute("update material_repairs set status='completed' where id=%s", (repair,))
    with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
        conn.execute("update material_repairs set status='completed',completed_at=sent_at-interval '1 minute' where id=%s", (repair,))
    conn.execute("update material_repairs set status='completed',completed_at=sent_at where id=%s", (repair,))
    second = conn.execute("insert into material_repairs(rental_inventory_id,repair_type,created_by) values(%s,'wax',%s) returning id", (ids[0],USER_A)).fetchone()[0]
    conn.execute("update material_repairs set status='cancelled' where id=%s", (second,))
    conn.execute("insert into material_repairs(rental_inventory_id,repair_type,created_by) values(%s,'edges',%s)", (ids[0],USER_A))
    assert conn.execute('select count(*) from material_repairs where rental_inventory_id=%s', (ids[0],)).fetchone()[0] == 3
    conn.execute('set local role authenticated')


def test_material_repairs_visibility_and_operator_writes(setup):
    conn, ids, _, _ = setup
    conn.execute('reset role')
    conn.execute('update rental_inventory set location_id=%s where id=%s', (SITE_B,ids[1]))
    for inventory_id in ids:
        conn.execute("insert into material_repairs(rental_inventory_id,repair_type,created_by) values(%s,'wax',%s)", (inventory_id,USER_A))
    conn.execute('set local role authenticated')
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
    assert [str(row[0]) for row in conn.execute('select rental_inventory_id from material_repairs').fetchall()] == [ids[0]]
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute("insert into material_repairs(rental_inventory_id,repair_type) values(%s,'edges')", (ids[0],))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute("update material_repairs set status='cancelled'")
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('set local role anon')
        conn.execute('select * from material_repairs')


def send_for_repair(conn, code='+001', repair_id=None, site=SITE_A):
    return conn.execute('select skirenting_create_material_repair(%s,%s,%s,%s,%s)',
        (site,repair_id or str(uuid4()),code,'edges_and_wax','Lavoro')).fetchone()[0]


def finish_repair(conn, repair_id, item_id, site=SITE_A):
    return conn.execute('select skirenting_complete_material_repair(%s,%s,%s)',(site,repair_id,item_id)).fetchone()[0]


def test_repair_closes_on_acknowledgement_and_allows_new_rental(setup):
    conn,ids,_,_=setup
    request_id=str(uuid4())
    first=send_for_repair(conn,repair_id=request_id)
    assert send_for_repair(conn,repair_id=request_id)==first
    assert conn.execute('select status from rental_inventory where id=%s',(ids[0],)).fetchone()[0]=='maintenance'
    assert conn.execute('select count(*) from material_repairs').fetchone()[0]==1
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        confirm(conn,payload(ids))
    finish_repair(conn,request_id,ids[0])
    completed=conn.execute('select status,completed_at,completed_by from material_repairs where id=%s',(request_id,)).fetchone()
    assert completed[0]=='completed' and completed[1] is not None and str(completed[2])==USER_A
    assert conn.execute('select count(*) from rental_bookings').fetchone()[0]==0
    finish_repair(conn,request_id,ids[0])
    assert conn.execute('select completed_at from material_repairs where id=%s',(request_id,)).fetchone()[0]==completed[1]
    assert conn.execute('select status from rental_inventory where id=%s',(ids[0],)).fetchone()[0]=='active'
    confirm(conn,payload(ids))
    # Un vecchio consenso non deve chiudere un nuovo intervento sullo stesso codice.
    conn.execute('reset role')
    conn.execute("update rental_booking_items set returned_at=now() where rental_inventory_id=%s",(ids[0],))
    conn.execute('set local role authenticated')
    new_repair=send_for_repair(conn)
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        finish_repair(conn,request_id,ids[0])
    assert conn.execute('select status from material_repairs where id=%s',(new_repair['id'],)).fetchone()[0]=='in_progress'


def test_open_repair_cannot_be_bypassed_by_direct_booking_confirmation(setup):
    conn,ids,_,_=setup
    conn.execute('reset role')
    repair_id=conn.execute("insert into material_repairs(rental_inventory_id,repair_type,created_by) values(%s,'wax',%s) returning id",(ids[0],USER_A)).fetchone()[0]
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.errors.RaiseException,match='Articolo in riparazione'),conn.transaction():
        confirm(conn,payload(ids))
    assert conn.execute('select status from material_repairs where id=%s',(repair_id,)).fetchone()[0]=='in_progress'


def test_repair_permissions_and_no_repair_for_a_rented_item(setup):
    conn,ids,_,_=setup
    today=str(conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    confirm(conn,payload(ids,starts_on=today,ends_on=today,expected_total='20'))
    with pytest.raises(psycopg.errors.RaiseException,match='noleggio in corso'),conn.transaction():
        send_for_repair(conn)
    register_return(conn)
    repair=send_for_repair(conn)
    with pytest.raises(psycopg.errors.NoDataFound),conn.transaction():
        finish_repair(conn,repair['id'],ids[0],site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
        send_for_repair(conn,site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('set local role anon')
        finish_repair(conn,repair['id'],ids[0])
    conn.execute('reset role')
    conn.execute("update rental_inventory set status='lost' where id=%s",(ids[0],))
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        finish_repair(conn,repair['id'],ids[0])
    assert conn.execute('select status from material_repairs where id=%s',(repair['id'],)).fetchone()[0]=='in_progress'


def test_repairs_only_accept_skis_and_snowboards(setup):
    conn,_,_,_=setup
    category_id,group_id=conn.execute("select c.id,g.id from material_categories c join material_groups g on g.category_id=c.id where c.detail_type='helmet' limit 1").fetchone()
    data={'category_id':str(category_id),'group_id':str(group_id),'code':'H001',
          'new_variant':{'brand':'Marca','model':'Casco','details':{'size_label':'M'}}}
    conn.execute('select skirenting_create_rental_item(%s,%s)',(SITE_A,Jsonb(data)))
    with pytest.raises(psycopg.errors.InvalidParameterValue),conn.transaction():
        send_for_repair(conn,code='H001')


def test_repair_and_current_rental_cannot_both_claim_an_item(confirmation_database):
    owner,kwargs,ids,_,_=confirmation_database
    booking_id=str(uuid4());repair_id=str(uuid4())
    today=str(owner.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0])
    barrier=Barrier(2)
    def run(action):
        try:
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set local role authenticated')
                conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_A,))
                conn.execute("set local lock_timeout='5s'")
                barrier.wait(timeout=5)
                if action=='repair': send_for_repair(conn,repair_id=repair_id)
                else: confirm(conn,payload(ids,starts_on=today,ends_on=today,expected_total='20'),booking_id)
            return 'ok'
        except psycopg.errors.RaiseException:
            return 'conflict'
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(run,['repair','rental']))
        assert results.count('ok')==1 and results.count('conflict')==1
    finally:
        owner.execute('delete from material_repairs where id=%s',(repair_id,))
        owner.execute('delete from rental_booking_items where booking_id=%s',(booking_id,))
        owner.execute('delete from rental_bookings where id=%s',(booking_id,))
        owner.execute("update rental_inventory set status='active' where id=%s",(ids[0],))


@pytest.mark.parametrize('promotion_date,weekdays,discount',[
    (None,[],10), ('2026-12-25',[2],10), (None,[0],10), (None,[8],10),
    (None,[2,2],10), (None,[None],10), ('2026-12-25',[],101), ('2026-12-25',[],-1),
])
def test_promotions_sql_rejects_invalid_schedule_and_discount(setup,promotion_date,weekdays,discount):
    conn,*_=setup
    with pytest.raises(psycopg.errors.CheckViolation),conn.transaction():
        conn.execute("insert into promotions(name,promotion_date,weekdays,discount_percent) values('Promo test',%s,%s,%s)",(promotion_date,weekdays,discount))


def test_promotions_sql_shared_access_and_soft_remove(setup):
    conn,*_=setup
    row=conn.execute("insert into promotions(name,promotion_date,discount_percent) values('Natale','2026-12-25',15.5) returning id,created_at,weekdays,is_active").fetchone()
    assert row[1] is not None and row[2] == [] and row[3]
    weekly=conn.execute("insert into promotions(name,weekdays,discount_percent) values('Settimanale',array[2,4]::smallint[],10) returning id").fetchone()[0]
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
    assert conn.execute('select discount_percent from promotions where id=%s',(weekly,)).fetchone()[0] == 10
    conn.execute('update promotions set is_active=false where id=%s',(weekly,))
    assert conn.execute('select is_active from promotions where id=%s',(weekly,)).fetchone() == (False,)
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('delete from promotions where id=%s',(weekly,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('update promotions set created_at=now() where id=%s',(weekly,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('set local role anon')
        conn.execute('select * from promotions')
    # Profilo esistente ma nessuna sede assegnata: lettura vuota e inserimento negato.
    conn.execute('reset role')
    conn.execute('delete from operator_locations where operator_id=%s',(USER_B,))
    conn.execute('set local role authenticated')
    assert conn.execute('select count(*) from promotions').fetchone()[0] == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute("insert into promotions(name,weekdays,discount_percent) values('Settimanale',array[2]::smallint[],10)")


@pytest.mark.parametrize('days,hotel_discount,promotions,expected,winning_name',[
    (1,0,[(None,[2],10,'Martedì'),('2026-12-01',[],25,'Giornata')],'15.00','Giornata'),
    (1,30,[('2026-12-01',[],25,'Giornata')],'14.00',None),
    (1,15,[('2026-12-01',[],15,'Pari')],'17.00',None),
    (1,0,[('2026-12-02',[],90,'Domani'),(None,[4],80,'Giovedì')],'20.00',None),
    (3,15,[('2026-12-01',[],90,'Solo un giorno'),(None,[2],80,'Martedì')],'40.80',None),
    (1,0,[('2026-12-01',[],100,'Gratis')],'0.00','Gratis'),
])
def test_confirm_uses_only_highest_discount_for_single_day(setup,days,hotel_discount,promotions,expected,winning_name):
    conn,ids,hotel,_=setup
    # Test owner configures the hotel, then the operator creates promotions.
    conn.execute('reset role')
    conn.execute('update hotels set discount=%s where id=%s',(hotel_discount,hotel))
    conn.execute('set local role authenticated')
    for day,weekdays,percent,name in promotions:
        conn.execute('insert into promotions(name,promotion_date,weekdays,discount_percent) values(%s,%s,%s,%s)',(name,day,weekdays,percent))
    data=payload(ids,starts_on='2026-12-01',ends_on=f'2026-12-0{days}',hotel_id=hotel,expected_total=expected)
    booking_id=str(uuid4())
    result=confirm(conn,data,booking_id)
    assert Decimal(str(result['total'])) == Decimal(expected)
    row=conn.execute('select promotion_name,discount_percent from rental_bookings where id=%s',(booking_id,)).fetchone()
    assert row[0] == winning_name
    assert row[1] == (100-Decimal(expected)/(20 if days==1 else 48)*100)
    # Idempotent retry does not recalculate after changing the promotion configuration.
    conn.execute('update promotions set is_active=false')
    assert Decimal(str(confirm(conn,data,booking_id)['total'])) == Decimal(expected)
    assert conn.execute('select promotion_name from rental_bookings where id=%s',(booking_id,)).fetchone()[0] == winning_name


def test_confirmation_rejects_stale_promotion_total_without_saving(setup):
    conn,ids,*_=setup
    conn.execute("insert into promotions(name,promotion_date,discount_percent) values('Giornata','2026-12-01',25)")
    booking_id=str(uuid4())
    with pytest.raises(psycopg.errors.RaiseException,match='Listino o sconto cambiati'),conn.transaction():
        confirm(conn,payload(ids,starts_on='2026-12-01',ends_on='2026-12-01',expected_total='20'),booking_id)
    assert conn.execute('select count(*) from rental_bookings where id=%s',(booking_id,)).fetchone()[0] == 0


@pytest.mark.parametrize('day,expected',[
    ('2026-11-30','20.00'),('2026-12-01','15.00'),('2026-12-15','15.00'),('2026-12-31','15.00'),('2027-01-01','20.00'),
])
def test_confirmation_period_promotion_includes_first_and_last_day(setup,day,expected):
    conn,ids,*_=setup
    conn.execute("insert into promotions(name,starts_on,ends_on,discount_percent) values('Dicembre','2026-12-01','2026-12-31',25)")
    result=confirm(conn,payload(ids,starts_on=day,ends_on=day,expected_total=expected))
    assert Decimal(str(result['total']))==Decimal(expected)
    if expected=='15.00':
        assert conn.execute('select promotion_name from rental_bookings where id=%s',(result['id'],)).fetchone()[0]=='Dicembre'


@pytest.mark.parametrize('start,end,promotion_date,weekdays',[
    ('2026-12-01',None,None,[]),(None,'2026-12-31',None,[]),
    ('2026-12-31','2026-12-01',None,[]),
    ('2026-12-01','2026-12-31','2026-12-01',[]),
    ('2026-12-01','2026-12-31',None,[2]),
])
def test_promotions_sql_rejects_incomplete_or_mixed_periods(setup,start,end,promotion_date,weekdays):
    conn,*_=setup
    with pytest.raises(psycopg.errors.CheckViolation),conn.transaction():
        conn.execute('insert into promotions(name,starts_on,ends_on,promotion_date,weekdays,discount_percent) values(%s,%s,%s,%s,%s,25)',
                     ('Periodo',start,end,promotion_date,weekdays))


def test_confirmation_periods_compete_with_weekly_hotel_and_ignore_multi_day(setup):
    conn,ids,hotel,*_=setup
    conn.execute("insert into promotions(name,starts_on,ends_on,discount_percent) values('Periodo','2026-12-01','2026-12-31',25)")
    conn.execute("insert into promotions(name,weekdays,discount_percent) values('Martedì',array[2]::smallint[],30)")
    result=confirm(conn,payload(ids,starts_on='2026-12-01',ends_on='2026-12-01',hotel_id=hotel,expected_total='14'))
    assert Decimal(str(result['total']))==14
    # A second specimen avoids overlapping inventory; hotel discount only for several days.
    result=confirm(conn,payload([ids[1]],starts_on='2026-12-01',ends_on='2026-12-03',hotel_id=hotel,expected_total='40.80'))
    assert Decimal(str(result['total']))==Decimal('40.80')



def seasonal_setup(conn,ids):
    season=conn.execute("select skirenting_save_rental_season(null,'2026/2027','2027-04-30')").fetchone()[0]
    conn.execute('update seasonal_rates set single_price=100,pack_price=150 where group_id=(select group_id from rental_inventory where id=%s)',(ids[0],))
    members=[]
    for code,category,details in [('BOOT-ST','ski_boots',{'size_label':'26'}),('POLE-ST','poles',{'height_cm':120})]:
        category_id=str(conn.execute('select id from material_categories where code=%s',(category,)).fetchone()[0])
        body={'category_id':category_id,'new_group':f'Gruppo {code}','code':code,
              'new_variant':{'brand':'Stagione','model':code,'details':details}}
        members.append(conn.execute('select skirenting_create_rental_item(%s,%s)',(SITE_A,Jsonb(body))).fetchone()[0]['id'])
    data={'season_id':season['id'],'starts_on':'2026-12-01','inventory_ids':[ids[0],*members]}
    return season,data


def test_seasonal_pack_has_one_total_and_occupies_all_codes_idempotently(setup):
    conn,ids,*_=setup
    season,data=seasonal_setup(conn,ids)
    quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(data))).fetchone()[0]
    assert quote['total']==150 and quote['ends_on']=='2027-04-30'
    assert sorted(line['amount'] for line in quote['items'])==[0,0,150]
    assert sorted(line['price_mode'] for line in quote['items'])==['included','included','pack']
    assert quote['bundles']==[{'main_id':ids[0],'boot_id':data['inventory_ids'][1],'pole_id':None}]
    booking_id=str(uuid4())
    request={**data,'customer_id':USER_A,'expected_return_date':season['return_date'],'expected_total':'150','payment':None}
    result=conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,booking_id,Jsonb(request))).fetchone()[0]
    assert result['total']==150 and result['rental_kind']=='seasonal'
    assert conn.execute('select count(*) from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()[0]==3
    assert conn.execute('select season_id::text from rental_bookings where id=%s',(booking_id,)).fetchone()[0]==season['id']
    conn.execute('update seasonal_rates set pack_price=200 where group_id=(select group_id from rental_inventory where id=%s)',(ids[0],))
    again=conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,booking_id,Jsonb(request))).fetchone()[0]
    assert again['total']==150
    with pytest.raises(psycopg.errors.RaiseException,match='già assegnati'),conn.transaction():
        confirm(conn,payload([ids[0]],starts_on='2027-01-01',ends_on='2027-01-01',expected_total='20'))


def test_seasonal_quote_missing_price_and_duplicate_codes_are_not_free_rentals(setup):
    conn,ids,*_=setup
    season,data=seasonal_setup(conn,ids)
    conn.execute('update seasonal_rates set pack_price=null where group_id=(select group_id from rental_inventory where id=%s)',(ids[0],))
    quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(data))).fetchone()[0]
    assert quote['total'] is None and quote['missing_rate_codes']==['+001']
    request={**data,'customer_id':USER_A,'expected_return_date':season['return_date'],'expected_total':'0','payment':None}
    booking_id=str(uuid4())
    with pytest.raises(psycopg.errors.RaiseException,match='Completa le tariffe'),conn.transaction():
        conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,booking_id,Jsonb(request)))
    assert conn.execute('select count(*) from rental_bookings where id=%s',(booking_id,)).fetchone()[0]==0
    with pytest.raises(psycopg.errors.InvalidParameterValue),conn.transaction():
        conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb({**data,'inventory_ids':data['inventory_ids']*2})))


def test_seasonal_global_date_and_prices_cannot_change_silently_at_confirmation(setup):
    conn,ids,*_=setup
    season,data=seasonal_setup(conn,ids)
    request={**data,'customer_id':USER_A,'expected_return_date':'2027-04-30','expected_total':'150','payment':None}
    conn.execute("select skirenting_save_rental_season(%s,'2026/2027','2027-05-01')",(season['id'],))
    with pytest.raises(psycopg.errors.RaiseException,match='data globale'),conn.transaction():
        conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,str(uuid4()),Jsonb(request)))
    new=conn.execute("select skirenting_save_rental_season(null,'2027/2028','2028-04-30')").fetchone()[0]
    assert new['id']!=season['id']
    assert conn.execute('select count(*) from rental_seasons where is_current').fetchone()[0]==1


def test_seasonal_automatic_pack_never_reuses_boots_or_poles(setup):
    conn,ids,*_=setup
    _,data=seasonal_setup(conn,ids)
    for mains in ([ids[0],ids[1]],[ids[1],ids[0]]):
        request={**data,'inventory_ids':[*mains,*data['inventory_ids'][1:]]}
        quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(request))).fetchone()[0]
        assert quote['total']==250
        assert quote['bundles']==[{'main_id':mains[0],'boot_id':data['inventory_ids'][1],'pole_id':None}]
        assert sorted(line['price_mode'] for line in quote['items'])==['included','included','pack','single']


def test_seasonal_pack_does_not_require_poles_but_requires_boots(setup):
    conn,ids,*_=setup
    _,data=seasonal_setup(conn,ids)
    conn.execute("update seasonal_rates set single_price=40 where group_id=(select group_id from rental_inventory where code='BOOT-ST')")
    request={**data,'inventory_ids':data['inventory_ids'][:2]}
    quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(request))).fetchone()[0]
    assert quote['total']==150
    assert quote['bundles']==[{'main_id':ids[0],'boot_id':data['inventory_ids'][1],'pole_id':None}]
    request={**data,'inventory_ids':[ids[0]]}
    quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(request))).fetchone()[0]
    assert quote['total']==100 and quote['bundles']==[]
    assert all(line['price_mode']=='single' for line in quote['items'])
    request={**data,'inventory_ids':data['inventory_ids'][:2],'customer_id':USER_A,
             'expected_return_date':'2027-04-30','expected_total':'150','payment':None}
    result=conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,str(uuid4()),Jsonb(request))).fetchone()[0]
    assert result['total']==150
    assert conn.execute('select count(*) from rental_booking_items where booking_id=%s',(result['id'],)).fetchone()[0]==2


def test_seasonal_snowboard_pack_uses_snowboard_boots_and_leaves_poles_separate(setup):
    conn,ids,*_=setup
    _,data=seasonal_setup(conn,ids)
    members=[]
    for code,category,details in [('SNOW-ST','snowboard',{'length_cm':155}),('BOOT-SNOW','snowboard_boots',{'size_label':'26'})]:
        category_id=str(conn.execute('select id from material_categories where code=%s',(category,)).fetchone()[0])
        body={'category_id':category_id,'new_group':f'Gruppo {code}','code':code,
              'new_variant':{'brand':'Stagione','model':code,'details':details}}
        members.append(conn.execute('select skirenting_create_rental_item(%s,%s)',(SITE_A,Jsonb(body))).fetchone()[0]['id'])
    conn.execute('update seasonal_rates set single_price=120,pack_price=180 where group_id=(select group_id from rental_inventory where id=%s)',(members[0],))
    conn.execute('update seasonal_rates set single_price=30 where group_id=(select group_id from rental_inventory where id=%s)',(data['inventory_ids'][2],))
    request={**data,'inventory_ids':[*members,data['inventory_ids'][2]]}
    quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(request))).fetchone()[0]
    assert quote['total']==210
    assert quote['bundles']==[{'main_id':members[0],'boot_id':members[1],'pole_id':None}]
    assert next(line for line in quote['items'] if line['inventory_id']==data['inventory_ids'][2])['price_mode']=='single'


def test_seasonal_pack_requires_compatible_boots(setup):
    conn,ids,*_=setup
    _,data=seasonal_setup(conn,ids)
    category=str(conn.execute("select id from material_categories where code='snowboard_boots'").fetchone()[0])
    body={'category_id':category,'new_group':'Scarponi snow stagionali','code':'BOOT-SNOW',
          'new_variant':{'brand':'Stagione','model':'Snow','details':{'size_label':'26'}}}
    snow_boot=conn.execute('select skirenting_create_rental_item(%s,%s)',(SITE_A,Jsonb(body))).fetchone()[0]['id']
    request={**data,'inventory_ids':[ids[0],snow_boot,data['inventory_ids'][2]]}
    quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(request))).fetchone()[0]
    assert quote['bundles']==[]
    assert next(line for line in quote['items'] if line['inventory_id']==snow_boot)['price_mode']=='single'


def test_seasonal_authorization_and_pack_rates_only_for_ski_or_snowboard(setup):
    conn,ids,*_=setup
    season,data=seasonal_setup(conn,ids)
    with pytest.raises(psycopg.errors.CheckViolation),conn.transaction():
        conn.execute("update seasonal_rates set pack_price=100 where group_id=(select group_id from rental_inventory where code='BOOT-ST')")
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('select skirenting_seasonal_quote(%s,%s)',(str(uuid4()),Jsonb(data)))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute("update rental_seasons set return_date='2028-01-01'")
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('set local role anon')
        conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(data)))



def test_seasonal_pack_uses_existing_returns_and_payment_balance(setup):
    conn,ids,*_=setup
    season,data=seasonal_setup(conn,ids)
    today=conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0]
    return_date=conn.execute('select %s::date+180',(today,)).fetchone()[0]
    conn.execute('select skirenting_save_rental_season(%s,%s,%s)',(season['id'],season['name'],return_date))
    request={**data,'starts_on':today.isoformat(),'customer_id':USER_A,'expected_return_date':return_date.isoformat(),'expected_total':'150',
             'payment':{'amount':'30','payment_method':'Contanti','paid_at':'2026-11-23T10:00:00Z'}}
    result=conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,str(uuid4()),Jsonb(request))).fetchone()[0]
    assert result['paid_amount']==30 and result['balance']==120
    register_return(conn,'+001');register_return(conn,'BOOT-ST');register_return(conn,'POLE-ST')
    record_payment(conn,result['id'],amount='120')
    assert conn.execute('select status from rental_bookings where id=%s',(result['id'],)).fetchone()[0]=='completed'
    assert conn.execute('select sum(amount) from rental_payments where booking_id=%s',(result['id'],)).fetchone()[0]==150



def test_seasonal_expected_total_cannot_override_the_pack_price(setup):
    conn,ids,*_=setup
    season,data=seasonal_setup(conn,ids)
    booking_id=str(uuid4())
    request={**data,'customer_id':USER_A,'expected_return_date':season['return_date'],'expected_total':'149','payment':None}
    with pytest.raises(psycopg.errors.RaiseException,match='Listino stagionale cambiato'),conn.transaction():
        conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,booking_id,Jsonb(request)))
    assert conn.execute('select count(*) from rental_bookings where id=%s',(booking_id,)).fetchone()[0]==0


@pytest.mark.parametrize('kind', ['daily','seasonal'])
@pytest.mark.parametrize('with_skis', [False,True])
def test_generic_poles_reuse_across_bookings_and_sites_with_correct_price(setup,kind,with_skis):
    conn,ids,*_=setup
    season,_=seasonal_setup(conn,ids)
    generic,group=conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set daily_price_1_day=5 where group_id=%s',(group,))
    conn.execute('update seasonal_rates set single_price=5 where group_id=%s',(group,))
    for index,site in enumerate([SITE_A,SITE_A,SITE_B]):
        selected=[ids[index],generic] if with_skis and index<2 else [generic]
        expected=('100' if kind=='seasonal' else '20') if len(selected)==2 else '5'
        if kind=='daily':
            result=confirm(conn,payload(ids,starts_on='2026-12-01',ends_on='2026-12-01',inventory_ids=selected,expected_total=expected),site=site)
        else:
            request={'season_id':season['id'],'starts_on':'2026-12-01','inventory_ids':selected,'customer_id':USER_A,
                     'expected_return_date':season['return_date'],'expected_total':expected,'payment':None}
            quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(site,Jsonb(request))).fetchone()[0]
            assert quote['total']==int(expected)
            result=conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(site,str(uuid4()),Jsonb(request))).fetchone()[0]
        assert result['total']==int(expected)
        pole_line=conn.execute('select amount,seasonal_pack_main_id from rental_booking_items where booking_id=%s and rental_inventory_id=%s',(result['id'],generic)).fetchone()
        assert pole_line[0]==(0 if len(selected)==2 else 5)
        assert pole_line[1] is None
    assert conn.execute('select count(*) from rental_booking_items where rental_inventory_id=%s and returned_at is null',(generic,)).fetchone()[0]==3


def test_generic_poles_return_requires_booking_and_does_not_return_other_bookings(setup):
    conn,ids,*_=setup
    generic,group=conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set daily_price_1_day=5 where group_id=%s',(group,))
    today=conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0].isoformat()
    data=payload(ids,starts_on=today,ends_on=today,inventory_ids=[generic],expected_total='5')
    first=confirm(conn,data)
    second=confirm(conn,data)
    request_id=str(uuid4())
    with pytest.raises(psycopg.errors.RaiseException,match='scheda del noleggio'),conn.transaction():
        conn.execute('select skirenting_register_generic_return(%s,%s,%s,%s)',(SITE_A,request_id,'1',None))
    for _ in range(2):
        result=conn.execute('select skirenting_register_generic_return(%s,%s,%s,%s)',(SITE_A,request_id,'1',first['id'])).fetchone()[0]
        assert result['booking_id']==first['id']
    assert conn.execute('select returned_at is not null from rental_booking_items where booking_id=%s',(first['id'],)).fetchone()[0]
    assert conn.execute('select returned_at is null from rental_booking_items where booking_id=%s',(second['id'],)).fetchone()[0]
    with pytest.raises(psycopg.errors.RaiseException,match='dati diversi'),conn.transaction():
        conn.execute('select skirenting_register_generic_return(%s,%s,%s,%s)',(SITE_A,request_id,'1',second['id']))
    with pytest.raises(psycopg.errors.NoDataFound),conn.transaction():
        conn.execute('select skirenting_register_generic_return(%s,%s,%s,%s)',(SITE_B,str(uuid4()),'1',second['id']))


def test_generic_poles_missing_rate_is_not_free_and_code_is_reserved(setup):
    conn,ids,*_=setup
    generic=conn.execute("select id::text from rental_inventory where code='1' and is_generic").fetchone()[0]
    with pytest.raises(psycopg.errors.RaiseException,match='Tariffa non configurata'),conn.transaction():
        confirm(conn,payload(ids,starts_on='2026-12-01',ends_on='2026-12-01',inventory_ids=[generic],expected_total='0'))
    with pytest.raises(psycopg.errors.CheckViolation),conn.transaction():
        conn.execute('reset role')
        conn.execute("update rental_inventory set is_generic=true,location_id=null where id=%s",(ids[0],))


@pytest.mark.parametrize('kind', ['daily','seasonal'])
@pytest.mark.parametrize('with_skis', [False,True])
def test_multiple_generic_poles_have_distinct_lines_and_one_free_pair_per_ski(setup,kind,with_skis):
    conn,ids,*_=setup
    season,_=seasonal_setup(conn,ids)
    generic,group=conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set daily_price_1_day=5 where group_id=%s',(group,))
    conn.execute('update seasonal_rates set single_price=5 where group_id=%s',(group,))
    selected=[*ids,generic] if with_skis else [generic]
    expected=205 if kind=='seasonal' and with_skis else 45 if with_skis else 15
    if kind=='daily':
        data=payload(ids,starts_on='2026-12-01',ends_on='2026-12-01',inventory_ids=selected,pole_quantity=3,expected_total=str(expected))
        result=confirm(conn,data)
    else:
        data={'season_id':season['id'],'starts_on':'2026-12-01','inventory_ids':selected,'pole_quantity':3,
              'customer_id':USER_A,'expected_return_date':season['return_date'],'expected_total':str(expected),'payment':None}
        quote=conn.execute('select skirenting_seasonal_quote(%s,%s)',(SITE_A,Jsonb(data))).fetchone()[0]
        assert quote['total']==expected
        assert len({line['line_key'] for line in quote['items']})==len(selected)+2
        result=conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,str(uuid4()),Jsonb(data))).fetchone()[0]
    assert result['total']==expected
    lines=conn.execute('select amount,seasonal_pack_main_id::text from rental_booking_items where booking_id=%s and rental_inventory_id=%s order by amount',(result['id'],generic)).fetchall()
    assert [line[0] for line in lines]==([0,0,5] if with_skis else [5,5,5])
    assert all(line[1] is None for line in lines)
    assert conn.execute('select count(*) from rental_booking_items where booking_id=%s and is_generic',(result['id'],)).fetchone()[0]==3


def test_multiple_generic_poles_return_one_pair_at_a_time_and_retry_is_idempotent(setup):
    conn,ids,*_=setup
    generic,group=conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set daily_price_1_day=5 where group_id=%s',(group,))
    today=conn.execute("select (now() at time zone 'Europe/Rome')::date").fetchone()[0].isoformat()
    data=payload(ids,starts_on=today,ends_on=today,inventory_ids=[generic],pole_quantity=3,expected_total='15')
    first=confirm(conn,data); other=confirm(conn,data)
    for count in range(1,4):
        request=str(uuid4())
        for _ in range(2):
            conn.execute('select skirenting_register_generic_return(%s,%s,%s,%s)',(SITE_A,request,'1',first['id']))
        assert conn.execute('select count(*) from rental_booking_items where booking_id=%s and returned_at is not null',(first['id'],)).fetchone()[0]==count
    assert conn.execute('select count(*) from rental_booking_items where booking_id=%s and returned_at is null',(other['id'],)).fetchone()[0]==3
    with pytest.raises(psycopg.errors.RaiseException,match='già rientrati'),conn.transaction():
        conn.execute('select skirenting_register_generic_return(%s,%s,%s,%s)',(SITE_A,str(uuid4()),'1',first['id']))


def test_extra_poles_without_a_tariff_cannot_be_confirmed_as_free(setup):
    conn,ids,*_=setup
    generic=conn.execute("select id::text from rental_inventory where code='1' and is_generic").fetchone()[0]
    with pytest.raises(psycopg.errors.RaiseException,match='Tariffa non configurata'),conn.transaction():
        confirm(conn,payload(ids,starts_on='2026-12-01',ends_on='2026-12-01',inventory_ids=[ids[0],generic],pole_quantity=2,expected_total='20'))


def test_daily_pack_rate_tiers_preserve_single_prices_and_restrict_categories(setup):
    conn,ids,_,group=setup
    single=conn.execute('select daily_price_1_day,daily_price_7_plus_days from rental_rates where group_id=%s',(group,)).fetchone()
    assert conn.execute('select pack_price_1_day,pack_price_7_plus_days from rental_rates where group_id=%s',(group,)).fetchone()==(None,None)
    conn.execute('update rental_rates set pack_price_1_day=30,pack_price_2_days=28,pack_price_3_days=25,pack_price_4_days=24,pack_price_5_days=23,pack_price_6_days=22,pack_price_7_plus_days=0 where group_id=%s',(group,))
    assert conn.execute('select daily_price_1_day,daily_price_7_plus_days from rental_rates where group_id=%s',(group,)).fetchone()==single
    assert conn.execute('select pack_price_1_day,pack_price_7_plus_days from rental_rates where group_id=%s',(group,)).fetchone()==(30,0)
    conn.execute('update rental_rates set pack_price_2_days=null where group_id=%s',(group,))
    assert conn.execute('select pack_price_2_days from rental_rates where group_id=%s',(group,)).fetchone()[0] is None
    poles=conn.execute("select group_id from rental_inventory where code='1'").fetchone()[0]
    with pytest.raises(psycopg.errors.CheckViolation),conn.transaction():
        conn.execute('update rental_rates set pack_price_1_day=5 where group_id=%s',(poles,))
    with pytest.raises(psycopg.errors.CheckViolation),conn.transaction():
        conn.execute('update rental_rates set pack_price_1_day=-1 where group_id=%s',(group,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('set local role anon')
        conn.execute('select pack_price_1_day from rental_rates')


@pytest.mark.parametrize('end,column,price,days',[
    ('2026-12-01','pack_price_1_day',30,1),('2026-12-02','pack_price_2_days',28,2),
    ('2026-12-03','pack_price_3_days',25,3),('2026-12-08','pack_price_7_plus_days',15,8),
])
def test_daily_pack_confirmation_saves_single_pack_price_and_included_boots(setup,end,column,price,days):
    conn,ids,*_=setup
    _,selection=seasonal_setup(conn,ids)
    boot=selection['inventory_ids'][1]
    group=conn.execute('select group_id from rental_inventory where id=%s',(ids[0],)).fetchone()[0]
    conn.execute(sql.SQL('update rental_rates set {}=%s where group_id=%s').format(sql.Identifier(column)),(price,group))
    data=payload(ids,inventory_ids=[ids[0],boot],ends_on=end,expected_total=str(price*days))
    booking_id=str(uuid4())
    result=confirm(conn,data,booking_id)
    assert result['total']==price*days
    lines=conn.execute('select rental_inventory_id::text,daily_price,amount,seasonal_pricing,seasonal_pack_main_id::text from rental_booking_items where booking_id=%s',(booking_id,)).fetchall()
    main=next(line for line in lines if line[0]==ids[0]);included=next(line for line in lines if line[0]==boot)
    assert main[1:]==(price,price*days,'pack',ids[0])
    assert included[1:]==(0,0,'included',ids[0])
    conn.execute(sql.SQL('update rental_rates set {}=999 where group_id=%s').format(sql.Identifier(column)),(group,))
    assert confirm(conn,data,booking_id)['total']==price*days


def test_daily_pack_saves_multiple_pole_lines_and_uses_only_best_discount(setup):
    conn,ids,hotel,group=setup
    _,selection=seasonal_setup(conn,ids)
    generic,pole_group=conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set pack_price_1_day=30 where group_id=%s',(group,))
    conn.execute('update rental_rates set daily_price_1_day=5 where group_id=%s',(pole_group,))
    conn.execute("insert into promotions(name,promotion_date,discount_percent) values('Pack speciale','2026-12-01',25)")
    data=payload(ids,ends_on='2026-12-01',inventory_ids=[ids[0],selection['inventory_ids'][1],generic],
                 pole_quantity=3,hotel_id=hotel,expected_total='30',
                 payment={'amount':'10','payment_method':'Contanti','paid_at':'2026-11-23T10:00:00Z'})
    result=confirm(conn,data)
    assert result['total']==30 and result['paid_amount']==10 and result['balance']==20
    assert conn.execute('select promotion_name,discount_percent from rental_bookings where id=%s',(result['id'],)).fetchone()==('Pack speciale',25)
    lines=conn.execute('select amount,seasonal_pricing from rental_booking_items where booking_id=%s and rental_inventory_id=%s order by amount',(result['id'],generic)).fetchall()
    assert lines==[(0,'included'),(5,'single'),(5,'single')]


def test_daily_pack_missing_or_stale_price_does_not_write_booking(setup):
    conn,ids,_,group=setup
    _,selection=seasonal_setup(conn,ids)
    booking_id=str(uuid4())
    data=payload(ids,ends_on='2026-12-01',inventory_ids=selection['inventory_ids'][:2],expected_total='30')
    with pytest.raises(psycopg.errors.RaiseException,match='Tariffa non configurata'),conn.transaction():
        confirm(conn,data,booking_id)
    conn.execute('update rental_rates set pack_price_1_day=40 where group_id=%s',(group,))
    with pytest.raises(psycopg.errors.RaiseException,match='Listino o sconto cambiati'),conn.transaction():
        confirm(conn,data,booking_id)
    assert conn.execute('select count(*) from rental_bookings where id=%s',(booking_id,)).fetchone()[0]==0


def test_daily_pack_does_not_use_wrong_boots_or_share_a_boot_between_skis(setup):
    conn,ids,_,group=setup
    _,selection=seasonal_setup(conn,ids)
    boot=selection['inventory_ids'][1]
    conn.execute('update rental_rates set pack_price_1_day=30 where group_id=%s',(group,))
    data=payload(ids,ends_on='2026-12-01',inventory_ids=[*ids,boot],expected_total='50')
    result=confirm(conn,data)
    assert result['total']==50
    assert conn.execute("select count(*) from rental_booking_items where booking_id=%s and seasonal_pricing='pack'",(result['id'],)).fetchone()[0]==1



def test_daily_mixed_ski_and_snowboard_packs_keep_boots_compatible_and_poles_with_skis(setup):
    conn,ids,_,group=setup
    _,selection=seasonal_setup(conn,ids)
    snow_members=[]
    for code,category,details in [('SNOW-DAILY','snowboard',{'length_cm':155}),('BOOT-SNOW-DAILY','snowboard_boots',{'size_label':'26'})]:
        category_id=str(conn.execute('select id from material_categories where code=%s',(category,)).fetchone()[0])
        body={'category_id':category_id,'new_group':f'Gruppo {code}','code':code,
              'new_variant':{'brand':'Marca','model':code,'details':details}}
        snow_members.append(conn.execute('select skirenting_create_rental_item(%s,%s)',(SITE_A,Jsonb(body))).fetchone()[0]['id'])
    conn.execute('update rental_rates set pack_price_1_day=30 where group_id=%s',(group,))
    conn.execute('update rental_rates set pack_price_1_day=40 where group_id=(select group_id from rental_inventory where id=%s)',(snow_members[0],))
    generic,pole_group=conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set daily_price_1_day=5 where group_id=%s',(pole_group,))
    data=payload(ids,ends_on='2026-12-01',inventory_ids=[ids[0],*snow_members,selection['inventory_ids'][1],generic],pole_quantity=3,expected_total='80')
    result=confirm(conn,data)
    assert result['total']==80
    rows=conn.execute('select rental_inventory_id::text,seasonal_pack_main_id::text,amount from rental_booking_items where booking_id=%s',(result['id'],)).fetchall()
    assert next(row for row in rows if row[0]==selection['inventory_ids'][1])[1:]==(ids[0],0)
    assert next(row for row in rows if row[0]==snow_members[1])[1:]==(snow_members[0],0)
    assert sorted(row[2] for row in rows if row[0]==generic)==[0,5,5]


@pytest.mark.parametrize('kind',['daily','seasonal'])
@pytest.mark.parametrize('state',['confirmed','active','completed','cancelled'])
def test_deleting_bookings_preserves_ledger_and_releases_assignments(setup,kind,state):
    conn,ids,*_=setup
    if kind=='daily':
        data=payload(ids,payment={'amount':'10','payment_method':'Contanti','paid_at':'2026-11-23T10:00:00Z'})
        first=confirm(conn,data)
    else:
        season,selection=seasonal_setup(conn,ids)
        data={**selection,'customer_id':USER_A,'expected_return_date':season['return_date'],'expected_total':'150',
              'payment':{'amount':'10','payment_method':'Contanti','paid_at':'2026-11-23T10:00:00Z'}}
        first=conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,str(uuid4()),Jsonb(data))).fetchone()[0]
    conn.execute('reset role')
    conn.execute('update rental_bookings set status=%s where id=%s',(state,first['id']))
    conn.execute('set local role authenticated')
    before=conn.execute('select count(*) from rental_booking_items where booking_id=%s',(first['id'],)).fetchone()[0]
    for _ in range(2):
        conn.execute('select skirenting_delete_rental_booking(%s,%s)',(SITE_A,first['id']))
    assert conn.execute('select deleted_at is not null,deleted_by::text from rental_bookings where id=%s',(first['id'],)).fetchone()==(True,USER_A)
    assert conn.execute('select count(*) from rental_booking_items where booking_id=%s and returned_at is null',(first['id'],)).fetchone()[0]==before
    assert conn.execute('select sum(amount) from rental_payments where booking_id=%s',(first['id'],)).fetchone()[0]==10
    assert confirm(conn,payload(ids))['total']==48
    with pytest.raises(psycopg.errors.RaiseException,match='eliminata'),conn.transaction():
        if kind=='daily': confirm(conn,data,first['id'])
        else: conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,first['id'],Jsonb(data)))


def test_delete_booking_rejects_foreign_site_and_protects_preserved_payments(setup):
    conn,ids,*_=setup
    booking=confirm(conn,payload(ids))
    with pytest.raises(psycopg.errors.NoDataFound),conn.transaction():
        conn.execute('select skirenting_delete_rental_booking(%s,%s)',(SITE_B,booking['id']))
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('select skirenting_delete_rental_booking(%s,%s)',(SITE_B,booking['id']))
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_A,))
    conn.execute('select skirenting_delete_rental_booking(%s,%s)',(SITE_A,booking['id']))
    with pytest.raises(psycopg.errors.RaiseException,match='eliminata'),conn.transaction():
        conn.execute('reset role')
        conn.execute("insert into rental_payments(booking_id,payment_method,amount,created_by) values(%s,'Contanti',1,%s)",(booking['id'],USER_A))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('set local role anon')
        conn.execute('select skirenting_delete_rental_booking(%s,%s)',(SITE_A,booking['id']))



def test_legacy_import_uses_existing_tables_and_preserves_new_booking_requirements(setup):
    conn,ids,*_=setup
    batch=str(uuid4()); booking_id=str(uuid4()); item_id=str(uuid4())
    conn.execute('reset role')
    conn.execute("insert into rental_import_batches(id,source_filename,source_sha256,source_headers,expected_rows,expected_bookings,location_id) values(%s,'fixture.csv',%s,'[]',1,1,%s)",(batch,'a'*64,SITE_A))
    conn.execute("insert into rental_bookings(id,is_legacy,legacy_paid_in_full,legacy_batch_id,legacy_code,legacy_customer_id,legacy_customer_snapshot,legacy_reported_paid_amount,starts_on,ends_on,status,rental_kind) values(%s,true,true,%s,'OLD1','person','{\"nome\":\"Mario\",\"cognome\":\"Rossi\"}',-2,'2025-12-01','2025-12-03','imported','legacy')",(booking_id,batch))
    conn.execute("insert into rental_booking_items(id,booking_id,code_snapshot,brand_snapshot,model_snapshot,legacy_reported_paid_amount) values(%s,%s,'OLD-UNIT','','',-2)",(item_id,booking_id))
    conn.execute('insert into rental_import_rows(batch_id,source_row,booking_id,item_id,raw_data) values(%s,1,%s,%s,%s)',(batch,booking_id,item_id,Jsonb({'barcode':'OLD-UNIT','totale_pagato':'-2,00'})))
    conn.execute('set local role authenticated')
    assert conn.execute('select count(*) from rental_bookings where id=%s',(booking_id,)).fetchone()[0]==0
    conn.execute('reset role')
    result=conn.execute('select skirenting_finalize_rental_import(%s)',(batch,)).fetchone()[0]
    assert result['bookings']==result['items']==result['original_rows']==1
    assert conn.execute('select count(*) from rental_payments where booking_id=%s',(booking_id,)).fetchone()[0]==0
    conn.execute('set local role authenticated')
    assert conn.execute('select legacy_paid_in_full from rental_bookings where id=%s',(booking_id,)).fetchone()[0] is True
    assert conn.execute('select rental_inventory_id,amount,legacy_reported_paid_amount from rental_booking_items where id=%s',(item_id,)).fetchone()==(None,None,-2)
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        conn.execute('select * from rental_import_rows')
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        record_payment(conn,booking_id,amount='1')
    conn.execute('reset role')
    with pytest.raises(psycopg.errors.RaiseException,match='Cliente non più disponibile'),conn.transaction():
        conn.execute("insert into rental_bookings(customer_id,location_id,starts_on,ends_on,created_by) values(null,%s,'2026-12-01','2026-12-03',%s)",(SITE_A,USER_A))
    conn.execute('set local role authenticated')
    normal=confirm(conn,payload(ids))
    conn.execute('reset role')
    with pytest.raises(psycopg.errors.CheckViolation),conn.transaction():
        conn.execute("insert into rental_booking_items(booking_id,rental_inventory_id,code_snapshot,brand_snapshot,model_snapshot,amount) values(%s,%s,'SECOND','Marca','Modello',null)",(normal['id'],ids[1]))


def sale_arrival(conn, body, request_id=None, site=SITE_A):
    return conn.execute('select skirenting_register_sale_arrival(%s,%s,%s)',
                        (site, request_id or str(uuid4()), Jsonb(body))).fetchone()[0]


def sale_payload(conn, code='ski', details=None, **changes):
    category = str(conn.execute('select id from material_categories where code=%s', (code,)).fetchone()[0])
    return {'category_id': category, 'quantity': 4, 'price': '199.90', 'purchase_price': '100.00',
            'received_on': '2026-11-24', 'notes': 'Ordine di prova',
            'new_variant': {'brand': 'Marca vendita', 'model': 'Modello vendita', 'year': 2026,
                            'category_label': 'Base', 'details': {'length_cm': 170} if details is None else details}, **changes}


def test_sale_arrival_adds_stock_once_and_preserves_rental_inventory(setup):
    conn, *_ = setup
    rental_count = conn.execute('select count(*) from rental_inventory').fetchone()[0]
    body = sale_payload(conn)
    request_id = str(uuid4())
    first = sale_arrival(conn, body, request_id)
    assert first['quantity'] == 4 and first['quantity_added'] == 4
    assert sale_arrival(conn, body, request_id) == first
    assert conn.execute('select count(*) from sale_stock_arrivals where id=%s', (request_id,)).fetchone()[0] == 1
    assert conn.execute('select quantity,price from sale_inventory where id=%s', (first['inventory_id'],)).fetchone() == (4, Decimal('199.90'))
    second = sale_arrival(conn, {**body, 'quantity': 2, 'price': None})
    assert second['inventory_id'] == first['inventory_id'] and second['quantity'] == 6
    assert second['price'] == 199.90
    existing = {key: value for key, value in body.items() if key != 'new_variant'}
    third = sale_arrival(conn, {**existing, 'variant_id': first['variant_id'], 'quantity': 1, 'price': '0.00'})
    assert third['quantity'] == 7 and third['price'] == 0
    assert conn.execute('select count(*) from rental_inventory').fetchone()[0] == rental_count
    assert conn.execute('select category_label from sale_variant_details where variant_id=%s', (first['variant_id'],)).fetchone()[0] == 'Base'


def test_sale_arrival_separates_measure_category_and_site(setup):
    conn, *_ = setup
    body = sale_payload(conn)
    first = sale_arrival(conn, body)
    longer = sale_arrival(conn, {**body, 'new_variant': {**body['new_variant'], 'details': {'length_cm': 180}}})
    premium = sale_arrival(conn, {**body, 'new_variant': {**body['new_variant'], 'category_label': 'Avanzato'}})
    other_site = sale_arrival(conn, body, site=SITE_B)
    assert len({first['variant_id'], longer['variant_id'], premium['variant_id']}) == 3
    assert other_site['variant_id'] == first['variant_id'] and other_site['inventory_id'] != first['inventory_id']
    assert other_site['quantity'] == first['quantity'] == 4


@pytest.mark.parametrize('code,details', [
    ('ski', {'length_cm': 170}), ('snowboard', {'length_cm': 155}),
    ('ski_boots', {'size_label': '26.5'}), ('helmet', {'size_label': 'M'}),
    ('poles', {'height_cm': 120}), ('goggles', {'lens': 'S2'}), ('snowshoes', {'size_label': 'M/L'}),
])
def test_sale_arrival_saves_type_specific_details(setup, code, details):
    conn, *_ = setup
    result = sale_arrival(conn, sale_payload(conn, code=code, details=details))
    assert result['quantity'] == 4


@pytest.mark.parametrize('changes', [
    {'quantity': 0}, {'quantity': -1}, {'quantity': '1.5'}, {'quantity': 1000001},
    {'price': '-0.01'}, {'price': '1.001'}, {'received_on': None},
    {'new_variant': {'brand': 'Invalid', 'model': 'Wrong details', 'details': {'lens': 'S2'}}},
])
def test_sale_arrival_invalid_data_rolls_back_catalog_and_stock(setup, changes):
    conn, *_ = setup
    body = sale_payload(conn, **changes)
    before = [conn.execute(f'select count(*) from {table}').fetchone()[0]
              for table in ['material_variants', 'sale_inventory', 'sale_stock_arrivals']]
    with pytest.raises(psycopg.Error):
        with conn.transaction():
            sale_arrival(conn, body)
    after = [conn.execute(f'select count(*) from {table}').fetchone()[0]
             for table in ['material_variants', 'sale_inventory', 'sale_stock_arrivals']]
    assert before == after


def test_sale_arrival_rejects_changed_retry_and_unauthorized_site(setup):
    conn, *_ = setup
    body = sale_payload(conn)
    request_id = str(uuid4())
    sale_arrival(conn, body, request_id)
    with pytest.raises(psycopg.errors.UniqueViolation):
        with conn.transaction():
            sale_arrival(conn, {**body, 'quantity': 10}, request_id)
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with conn.transaction():
            sale_arrival(conn, body, site=SITE_B)
    assert conn.execute('select count(*) from sale_stock_arrivals where location_id=%s', (SITE_B,)).fetchone()[0] == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with conn.transaction():
            conn.execute('update sale_inventory set quantity=100')


def test_sale_stock_archive_preserves_arrivals_and_next_arrival_starts_fresh(setup):
    conn, *_ = setup
    body = sale_payload(conn)
    first = sale_arrival(conn, body)
    archive = 'select skirenting_archive_sale_stock(%s,%s)'
    assert str(conn.execute(archive, (SITE_A, first['inventory_id'])).fetchone()[0]) == first['inventory_id']
    assert str(conn.execute(archive, (SITE_A, first['inventory_id'])).fetchone()[0]) == first['inventory_id']
    assert conn.execute('select quantity,deleted_at is not null from sale_inventory where id=%s', (first['inventory_id'],)).fetchone() == (4, True)
    assert conn.execute('select count(*) from sale_stock_arrivals where inventory_id=%s', (first['inventory_id'],)).fetchone()[0] == 1
    restored = sale_arrival(conn, {**body, 'quantity': 2})
    assert restored['quantity'] == 2 and restored['inventory_id'] == first['inventory_id']
    assert conn.execute('select deleted_at,deleted_by from sale_inventory where id=%s', (first['inventory_id'],)).fetchone() == (None, None)
    assert conn.execute('select count(*) from sale_stock_arrivals where inventory_id=%s', (first['inventory_id'],)).fetchone()[0] == 2


def test_sale_stock_archive_cannot_touch_another_location(setup):
    conn, *_ = setup
    first = sale_arrival(conn, sale_payload(conn))
    with pytest.raises(psycopg.errors.NoDataFound):
        with conn.transaction():
            conn.execute('select skirenting_archive_sale_stock(%s,%s)', (SITE_B, first['inventory_id']))
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with conn.transaction():
            conn.execute('select skirenting_archive_sale_stock(%s,%s)', (SITE_B, first['inventory_id']))
    assert conn.execute('select deleted_at from sale_inventory where id=%s', (first['inventory_id'],)).fetchone()[0] is None


def archive_rental_items(conn, ids, site=SITE_A):
    return conn.execute('select skirenting_archive_rental_items(%s,%s)', (site, ids)).fetchone()[0]


def test_archive_rental_item_is_idempotent_and_keeps_its_code(setup):
    conn, ids, *_ = setup
    result = archive_rental_items(conn, [ids[0]])
    assert result == {'item_ids': [ids[0]]}
    assert archive_rental_items(conn, [ids[0]]) == result
    assert conn.execute('select code,status,is_rentable,is_bookable,deleted_at is not null from rental_inventory where id=%s', (ids[0],)).fetchone() == ('+001', 'retired', False, False, True)
    with pytest.raises(psycopg.Error), conn.transaction():
        confirm(conn, payload(ids))
    assert conn.execute('select count(*) from rental_bookings').fetchone()[0] == 0


def test_archive_rental_items_rejects_whole_batch_if_one_is_booked(setup):
    conn, ids, *_ = setup
    confirm(conn, payload(ids))
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), conn.transaction():
        archive_rental_items(conn, ids)
    assert conn.execute('select count(*) from rental_inventory where id=any(%s::uuid[]) and deleted_at is not null', (ids,)).fetchone()[0] == 0


def test_archive_rental_item_keeps_completed_rental_and_repair_history(setup):
    conn, ids, *_ = setup
    repair = send_for_repair(conn)
    finish_repair(conn, repair['id'], ids[0])
    booking_id = str(uuid4())
    confirm(conn, payload(ids), booking_id=booking_id)
    conn.execute('reset role')
    conn.execute('update rental_booking_items set returned_at=now() where rental_inventory_id=%s', (ids[0],))
    conn.execute("update rental_bookings set status='completed' where id=%s", (booking_id,))
    conn.execute('set local role authenticated')
    archive_rental_items(conn, [ids[0]])
    assert conn.execute('select count(*) from rental_booking_items where rental_inventory_id=%s', (ids[0],)).fetchone()[0] == 1
    assert conn.execute('select status from material_repairs where id=%s', (repair['id'],)).fetchone()[0] == 'completed'
    assert conn.execute('select count(*) from rental_bookings where id=%s', (booking_id,)).fetchone()[0] == 1


def test_archive_rental_item_rejects_open_repair(setup):
    conn, ids, *_ = setup
    send_for_repair(conn)
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), conn.transaction():
        archive_rental_items(conn, [ids[0]])
    assert conn.execute('select deleted_at from rental_inventory where id=%s', (ids[0],)).fetchone()[0] is None


def test_archive_rental_item_rejects_generic_and_other_locations(setup):
    conn, ids, *_ = setup
    generic_id = conn.execute("select id from rental_inventory where code='1'").fetchone()[0]
    with pytest.raises(psycopg.errors.InvalidParameterValue), conn.transaction():
        archive_rental_items(conn, [str(generic_id)])
    with pytest.raises(psycopg.errors.NoDataFound), conn.transaction():
        archive_rental_items(conn, [ids[0]], SITE_B)
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        archive_rental_items(conn, [ids[0]], SITE_B)


def rental_arrival(conn, shared, units, request_id=None, site=SITE_A):
    return conn.execute('select skirenting_register_rental_arrival(%s,%s,%s,%s)',
                        (site, request_id or str(uuid4()), Jsonb(shared), Jsonb(units))).fetchone()[0]


def rental_arrival_data(conn):
    category, group = conn.execute("select c.id,g.id from material_categories c join material_groups g on g.category_id=c.id where c.code='ski' and g.name='ALLMOUNTAIN'").fetchone()
    return {'category_id': str(category), 'group_id': str(group),
            'new_variant': {'brand': 'Marca arrivo', 'model': 'Modello arrivo', 'details': {'length_cm': 170}},
            'purchase_price': 150.50, 'notes': 'Carico multiplo'}


def test_rental_arrival_creates_ten_distinct_codes_with_one_variant_and_is_idempotent(setup):
    conn, *_ = setup
    shared = rental_arrival_data(conn)
    units = [{'code': f'ARR{i:03}', 'serial_number': f'SN{i:03}'} for i in range(10)]
    request_id = str(uuid4())
    before = conn.execute('select count(*) from rental_inventory').fetchone()[0]
    first = rental_arrival(conn, shared, units, request_id)
    assert first['quantity'] == 10 and len(first['items']) == 10
    assert len({row['variant_id'] for row in first['items']}) == 1
    assert len({row['id'] for row in first['items']}) == len({row['code'] for row in first['items']}) == 10
    assert rental_arrival(conn, shared, units, request_id) == first
    assert conn.execute('select count(*) from rental_inventory').fetchone()[0] == before + 10
    assert conn.execute('select quantity from rental_stock_arrivals where id=%s', (request_id,)).fetchone()[0] == 10
    assert conn.execute("select serial_number,purchase_price from rental_inventory where code='ARR005'").fetchone() == ('SN005', Decimal('150.50'))


def test_rental_arrival_creates_new_category_group_and_variant_once(setup):
    conn, *_ = setup
    shared = {'new_category': {'name': 'Categoria arrivo', 'code': 'arrival_snow', 'detail_type': 'snowboard'},
              'new_group': 'Gruppo arrivo', 'new_variant': {'brand': 'Marca', 'model': 'Tavola', 'details': {'length_cm': 155}}}
    result = rental_arrival(conn, shared, [{'code': 'NEW-SNOW-1'}, {'code': 'NEW-SNOW-2'}])
    assert len({row['category_id'] for row in result['items']}) == len({row['group_id'] for row in result['items']}) == len({row['variant_id'] for row in result['items']}) == 1
    assert conn.execute("select count(*) from material_categories where code='arrival_snow'").fetchone()[0] == 1


def test_rental_arrival_rolls_back_earlier_codes_and_catalog_on_late_duplicate(setup):
    conn, *_ = setup
    shared = rental_arrival_data(conn)
    before = conn.execute('select count(*) from material_variants').fetchone()[0]
    with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
        rental_arrival(conn, shared, [{'code': 'NEW-BEFORE-DUPLICATE'}, {'code': '+001'}])
    assert conn.execute('select count(*) from material_variants').fetchone()[0] == before
    assert conn.execute("select count(*) from rental_inventory where code='NEW-BEFORE-DUPLICATE'").fetchone()[0] == 0
    assert conn.execute('select count(*) from rental_stock_arrivals').fetchone()[0] == 0


@pytest.mark.parametrize('units', [[], [{'code': ''}], [{'code': 'SAME'}, {'code': 'same'}]])
def test_rental_arrival_rejects_missing_or_repeated_codes(setup, units):
    conn, *_ = setup
    with pytest.raises(psycopg.errors.InvalidParameterValue), conn.transaction():
        rental_arrival(conn, rental_arrival_data(conn), units)


def test_rental_arrival_checks_membership_and_changed_retry(setup):
    conn, *_ = setup
    shared = rental_arrival_data(conn)
    units = [{'code': 'RETRY-1'}, {'code': 'RETRY-2'}]
    request_id = str(uuid4())
    rental_arrival(conn, shared, units, request_id)
    with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
        rental_arrival(conn, shared, [{'code': 'OTHER-1'}, {'code': 'OTHER-2'}], request_id)
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        rental_arrival(conn, shared, units, site=SITE_B)
    assert conn.execute('select count(*) from rental_stock_arrivals where location_id=%s', (SITE_B,)).fetchone()[0] == 0


def reactivate_rental_item(conn, item_id, site=SITE_A):
    return conn.execute('select skirenting_reactivate_rental_item(%s,%s)', (site, item_id)).fetchone()[0]


def test_reactivate_item_preserves_identity_repairs_and_allows_rental(setup):
    conn, ids, *_ = setup
    repair = send_for_repair(conn)
    finish_repair(conn, repair['id'], ids[0])
    archive_rental_items(conn, [ids[0]])
    first = reactivate_rental_item(conn, ids[0])
    assert first == {'id': ids[0], 'code': '+001', 'location_id': SITE_A}
    assert reactivate_rental_item(conn, ids[0]) == first
    assert conn.execute('select status,is_rentable,is_bookable,deleted_at,deleted_by from rental_inventory where id=%s', (ids[0],)).fetchone() == ('active', True, True, None, None)
    assert conn.execute('select status from material_repairs where id=%s', (repair['id'],)).fetchone()[0] == 'completed'
    confirm(conn, payload(ids))
    assert conn.execute('select count(*) from rental_booking_items where rental_inventory_id=%s', (ids[0],)).fetchone()[0] == 1


def test_reactivate_original_retired_item_without_archive_date(setup):
    conn, ids, *_ = setup
    conn.execute('reset role')
    conn.execute("update rental_inventory set status='retired',is_rentable=false,is_bookable=false where id=%s", (ids[0],))
    conn.execute('set local role authenticated')
    reactivate_rental_item(conn, ids[0])
    assert conn.execute('select status from rental_inventory where id=%s', (ids[0],)).fetchone()[0] == 'active'


def test_reactivate_checks_site_and_disabled_catalog(setup):
    conn, ids, *_ = setup
    archive_rental_items(conn, [ids[0]])
    with pytest.raises(psycopg.errors.NoDataFound), conn.transaction():
        reactivate_rental_item(conn, ids[0], SITE_B)
    conn.execute('reset role')
    conn.execute('update material_groups set is_active=false where id=(select group_id from rental_inventory where id=%s)', (ids[0],))
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), conn.transaction():
        reactivate_rental_item(conn, ids[0])
    assert conn.execute('select deleted_at is not null from rental_inventory where id=%s', (ids[0],)).fetchone()[0]
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        reactivate_rental_item(conn, ids[0], SITE_B)


def test_reactivate_blocks_open_repair_and_retry_does_not_close_new_repair(setup):
    conn, ids, *_ = setup
    archive_rental_items(conn, [ids[0]])
    reactivate_rental_item(conn, ids[0])
    repair = send_for_repair(conn)
    reactivate_rental_item(conn, ids[0])
    assert conn.execute('select status from rental_inventory where id=%s', (ids[0],)).fetchone()[0] == 'maintenance'
    conn.execute('reset role')
    conn.execute("update rental_inventory set status='retired' where id=%s", (ids[0],))
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), conn.transaction():
        reactivate_rental_item(conn, ids[0])
    assert conn.execute('select status from material_repairs where id=%s', (repair['id'],)).fetchone()[0] == 'in_progress'


@pytest.mark.parametrize('kind', ['daily', 'seasonal'])
def test_new_booking_requires_phone_but_customer_can_remain_without_phone(setup,kind):
    conn, ids, *_ = setup
    conn.execute('reset role')
    conn.execute('update customers set phone=null where id=%s', (USER_A,))
    conn.execute('set local role authenticated')
    assert conn.execute('select phone from customers where id=%s', (USER_A,)).fetchone()[0] is None
    if kind == 'seasonal':
        season, data = seasonal_setup(conn, ids)
        request = {**data, 'customer_id': USER_A, 'expected_return_date': season['return_date'], 'expected_total': '150', 'payment': None}
        def create():
            return conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)', (SITE_A, str(uuid4()), Jsonb(request))).fetchone()[0]
    else:
        def create():
            return confirm(conn, payload(ids))
    with pytest.raises(psycopg.errors.InvalidParameterValue, match='cellulare'), conn.transaction():
        create()
    conn.execute('update customers set phone=%s where id=%s', ('+39 333123456', USER_A))
    assert create()


def test_customer_document_bucket_is_private_and_paths_require_operator_and_existing_customer(setup):
    conn, *_ = setup
    assert conn.execute('select public,file_size_limit from storage.buckets where id=%s', ('customer-documents',)).fetchone() == (False, 5242880)
    key = f'{USER_A}/00000000-0000-0000-0000-000000000001.jpg'
    conn.execute('insert into storage.objects(bucket_id,name) values(%s,%s)', ('customer-documents', key))
    assert conn.execute('select name from storage.objects').fetchone()[0] == key
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('insert into storage.objects(bucket_id,name) values(%s,%s)', ('customer-documents', f'{uuid4()}/photo.jpg'))
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(uuid4()),))
    assert conn.execute('select count(*) from storage.objects').fetchone()[0] == 0


@pytest.mark.parametrize('code', ['ScI001', '+00A.*%_', 'A,B(02)', 'A\\B'])
def test_historical_code_equality_is_literal_and_case_insensitive_in_postgres(setup,code):
    from app.services.rental_item_details_service import historical_code_filter
    conn, *_ = setup
    pattern = historical_code_filter(code).removeprefix('imatch.')
    assert conn.execute('select %s ~* %s', (code.lower(), pattern)).fetchone()[0]
    assert conn.execute('select %s ~* %s', (code.upper(), pattern)).fetchone()[0]
    assert not conn.execute('select %s ~* %s', ('prefix' + code, pattern)).fetchone()[0]
    assert not conn.execute('select %s ~* %s', (code + 'suffix', pattern)).fetchone()[0]


def confirm_sale(conn, stock, sale_id=None, site=SITE_A, **changes):
    data = {'customer_id': USER_A, 'items': [{'inventory_id': stock['inventory_id'], 'quantity': 2,
            'expected_unit_price': '199.90'}], 'expected_total': '399.80', 'payment_method': 'Carta', 'notes': 'Vendita test', **changes}
    return conn.execute('select skirenting_confirm_sale(%s,%s,%s)',
                        (site, sale_id or str(uuid4()), Jsonb(data))).fetchone()[0]


def delete_sale(conn, sale_id, site=SITE_A):
    conn.execute('select skirenting_delete_sale(%s,%s)', (site, sale_id))


def test_sale_confirmation_records_snapshots_deducts_once_and_survives_catalog_edits(setup):
    conn, *_ = setup
    stock = sale_arrival(conn, sale_payload(conn))
    request_id = str(uuid4())
    result = confirm_sale(conn, stock, request_id)
    assert result['total'] == 399.8
    assert result['customer_snapshot']['last_name'] == 'Rossi'
    assert result['items'][0]['material_snapshot']['details']['length_cm'] == 170
    assert result['items'][0]['quantity'] == 2
    assert result['items'][0]['unit_price'] == 199.9
    assert 'request_data' not in result
    assert confirm_sale(conn, stock, request_id) == result
    assert conn.execute('select quantity from sale_inventory where id=%s', (stock['inventory_id'],)).fetchone()[0] == 2
    conn.execute('reset role')
    conn.execute("update material_variants set brand='Nuova marca' where id=%s", (stock['variant_id'],))
    conn.execute("update customers set email='nuova@example.test' where id=%s", (USER_A,))
    conn.execute('set local role authenticated')
    assert confirm_sale(conn, stock, request_id) == result
    with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
        confirm_sale(conn, stock, request_id, payment_method='Contanti')


@pytest.mark.parametrize('changes', [
    {'expected_total': '1'}, {'expected_total': '-1'}, {'expected_total': 'NaN'},
    {'payment_method': ' '}, {'items': []}, {'items': None},
])
def test_invalid_sale_does_not_change_stock(setup, changes):
    conn, *_ = setup
    stock = sale_arrival(conn, sale_payload(conn))
    with pytest.raises(psycopg.Error), conn.transaction():
        confirm_sale(conn, stock, **changes)
    assert conn.execute('select quantity from sale_inventory where id=%s', (stock['inventory_id'],)).fetchone()[0] == 4
    assert conn.execute('select count(*) from sales').fetchone()[0] == 0


@pytest.mark.parametrize('quantity,price', [(5,'199.90'),(0,'199.90'),(-1,'199.90'),('1.5','199.90'),(1,'1.00'),(1,None)])
def test_invalid_sale_line_does_not_change_stock(setup, quantity, price):
    conn, *_ = setup
    stock = sale_arrival(conn, sale_payload(conn))
    with pytest.raises(psycopg.Error), conn.transaction():
        confirm_sale(conn, stock, items=[{'inventory_id': stock['inventory_id'], 'quantity': quantity, 'expected_unit_price': price}])
    assert conn.execute('select quantity from sale_inventory where id=%s', (stock['inventory_id'],)).fetchone()[0] == 4


def test_sale_rolls_back_all_lines_if_another_line_is_invalid(setup):
    conn, *_ = setup
    first = sale_arrival(conn, sale_payload(conn))
    second = sale_arrival(conn, sale_payload(conn, details={'length_cm': 180}))
    lines = [{'inventory_id': s['inventory_id'], 'quantity': n, 'expected_unit_price': '199.90'} for s,n in [(first,2),(second,5)]]
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        confirm_sale(conn, first, items=lines, expected_total='1399.30')
    assert conn.execute('select sum(quantity) from sale_inventory').fetchone()[0] == 8
    assert conn.execute('select count(*) from sale_items').fetchone()[0] == 0


def test_sale_missing_price_archived_customer_or_stock_and_duplicates_are_blocked(setup):
    conn, *_ = setup
    stock = sale_arrival(conn, sale_payload(conn, price=None))
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        confirm_sale(conn, stock)
    conn.execute('reset role')
    conn.execute('update sale_inventory set price=199.90 where id=%s', (stock['inventory_id'],))
    conn.execute('set local role authenticated')
    line = {'inventory_id': stock['inventory_id'], 'quantity': 1, 'expected_unit_price': '199.90'}
    with pytest.raises(psycopg.errors.InvalidParameterValue), conn.transaction():
        confirm_sale(conn, stock, items=[line,line])
    conn.execute('select skirenting_archive_sale_stock(%s,%s)', (SITE_A,stock['inventory_id']))
    with pytest.raises(psycopg.errors.NoDataFound), conn.transaction():
        confirm_sale(conn, stock)


def test_sale_delete_restores_stock_once_and_keeps_historical_items(setup):
    conn, *_ = setup
    stock = sale_arrival(conn, sale_payload(conn))
    sale_id = str(uuid4())
    result = confirm_sale(conn, stock, sale_id)
    delete_sale(conn, sale_id)
    delete_sale(conn, sale_id)
    assert conn.execute('select quantity from sale_inventory where id=%s', (stock['inventory_id'],)).fetchone()[0] == 4
    assert conn.execute('select deleted_at is not null,deleted_by from sales where id=%s',(sale_id,)).fetchone() == (True,UUID(USER_A))
    assert conn.execute('select count(*) from sale_items where sale_id=%s',(sale_id,)).fetchone()[0] == 1
    replay = confirm_sale(conn, stock, sale_id)
    assert replay['deleted_at'] is not None and replay['items'] == result['items']
    assert conn.execute('select quantity from sale_inventory where id=%s',(stock['inventory_id'],)).fetchone()[0] == 4


def test_sale_delete_reopens_archived_stock_only_with_returned_quantity(setup):
    conn, *_ = setup
    stock = sale_arrival(conn, sale_payload(conn))
    result = confirm_sale(conn, stock)
    conn.execute('select skirenting_archive_sale_stock(%s,%s)',(SITE_A,stock['inventory_id']))
    delete_sale(conn,result['id'])
    assert conn.execute('select quantity,deleted_at from sale_inventory where id=%s',(stock['inventory_id'],)).fetchone() == (2,None)


def test_sale_rls_direct_writes_and_cross_site_delete_are_blocked(setup):
    conn, *_ = setup
    stock = sale_arrival(conn, sale_payload(conn), site=SITE_B)
    result = confirm_sale(conn, stock, site=SITE_B)
    with pytest.raises(psycopg.errors.NoDataFound), conn.transaction():
        delete_sale(conn,result['id'],site=SITE_A)
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
    assert conn.execute('select count(*) from sales').fetchone()[0] == 0
    assert conn.execute('select count(*) from sale_items').fetchone()[0] == 0
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        confirm_sale(conn, stock, site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        delete_sale(conn,result['id'],site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('update sales set total=0')
    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
        conn.execute('delete from sale_items')


def test_two_sales_cannot_oversell_same_stock(confirmation_database):
    owner, kwargs, *_ = confirmation_database
    owner.execute("select set_config('request.jwt.claim.sub',%s,false)",(USER_A,))
    owner.execute('set role authenticated')
    stock = sale_arrival(owner, sale_payload(owner, quantity=2, new_variant={
        'brand':'Concorrenza','model':str(uuid4()),'details':{'length_cm':170}}))
    owner.execute('reset role')
    sale_ids=[str(uuid4()),str(uuid4())]; barrier=Barrier(2)
    def run(index):
        try:
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set local role authenticated')
                conn.execute("select set_config('request.jwt.claim.sub',%s,true)",([USER_A,USER_B][index],))
                barrier.wait(timeout=10)
                return confirm_sale(conn,stock,sale_ids[index])
        except psycopg.errors.RaiseException:
            return None
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(run,[0,1]))
        assert sum(r is not None for r in results)==1
        assert owner.execute('select quantity from sale_inventory where id=%s',(stock['inventory_id'],)).fetchone()[0]==0
    finally:
        owner.execute('delete from sale_items where sale_id=any(%s::uuid[])',(sale_ids,))
        owner.execute('delete from sales where id=any(%s::uuid[])',(sale_ids,))
        owner.execute('delete from sale_stock_arrivals where inventory_id=%s',(stock['inventory_id'],))
        owner.execute('delete from sale_inventory where id=%s',(stock['inventory_id'],))


def retired_action(conn,item_id,kind,action,site=SITE_A):
    conn.execute('select skirenting_retired_inventory_action(%s,%s,%s,%s)',(site,item_id,kind,action))


def test_hide_retired_rental_preserves_record_code_and_repeated_action(setup):
    conn,ids,*_=setup
    archive_rental_items(conn,[ids[0]])
    retired_action(conn,ids[0],'rental','hide')
    first=conn.execute('select dismissed_hidden_at,code from rental_inventory where id=%s',(ids[0],)).fetchone()
    assert first[0] is not None and first[1]=='+001'
    retired_action(conn,ids[0],'rental','hide')
    assert conn.execute('select dismissed_hidden_at,code from rental_inventory where id=%s',(ids[0],)).fetchone()==first
    with pytest.raises(psycopg.errors.InvalidParameterValue),conn.transaction():
        retired_action(conn,ids[1],'rental','hide')


def test_restore_and_hide_sale_inventory_preserves_quantity_and_is_idempotent(setup):
    conn,*_=setup
    stock=sale_arrival(conn,sale_payload(conn))
    conn.execute('select skirenting_archive_sale_stock(%s,%s)',(SITE_A,stock['inventory_id']))
    retired_action(conn,stock['inventory_id'],'sale','hide')
    assert conn.execute('select dismissed_hidden_at is not null from sale_inventory where id=%s',(stock['inventory_id'],)).fetchone()[0]
    retired_action(conn,stock['inventory_id'],'sale','reactivate')
    retired_action(conn,stock['inventory_id'],'sale','reactivate')
    assert conn.execute('select quantity,deleted_at,dismissed_hidden_at from sale_inventory where id=%s',(stock['inventory_id'],)).fetchone()==(4,None,None)
    conn.execute('select skirenting_archive_sale_stock(%s,%s)',(SITE_A,stock['inventory_id']))
    assert conn.execute('select dismissed_hidden_at from sale_inventory where id=%s',(stock['inventory_id'],)).fetchone()[0] is None
    assert conn.execute('select count(*) from sale_stock_arrivals where inventory_id=%s',(stock['inventory_id'],)).fetchone()[0]==1


def test_retired_actions_enforce_sites_and_active_state(setup):
    conn,ids,*_=setup
    stock=sale_arrival(conn,sale_payload(conn))
    with pytest.raises(psycopg.errors.InvalidParameterValue),conn.transaction():
        retired_action(conn,stock['inventory_id'],'sale','hide')
    with pytest.raises(psycopg.errors.NoDataFound),conn.transaction():
        retired_action(conn,stock['inventory_id'],'sale','hide',site=SITE_B)
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        retired_action(conn,ids[0],'rental','hide',site=SITE_B)


def extension_quote(conn,booking_id,end='2026-12-04',site=SITE_A):
    return conn.execute('select skirenting_rental_extension_quote(%s,%s,%s)',(site,booking_id,end)).fetchone()[0]


def extend_booking(conn,quote,request_id=None,site=SITE_A):
    body={'ends_on':quote['ends_on'],'previous_ends_on':quote['previous_ends_on'],'quote_hash':quote['quote_hash']}
    return conn.execute('select skirenting_confirm_rental_extension(%s,%s,%s,%s)',(site,quote['booking_id'],request_id or str(uuid4()),Jsonb(body))).fetchone()[0]


def test_extension_preview_confirm_and_retry_preserve_payment_and_record_previous_prices(setup):
    conn,ids,*_=setup
    booking=confirm(conn,payload(ids,payment={'amount':'20','payment_method':'Carta','paid_at':'2026-12-01T09:00:00Z'}))
    quote=extension_quote(conn,booking['id'])
    assert quote['previous_total']==48 and quote['total']==60 and quote['paid_amount']==20 and quote['balance']==40
    assert quote['previous_days']==3 and quote['days']==4 and quote['items'][0]['daily_price']==15
    assert str(conn.execute('select ends_on from rental_bookings where id=%s',(booking['id'],)).fetchone()[0])=='2026-12-03'
    request_id=str(uuid4())
    assert extend_booking(conn,quote,request_id)==extend_booking(conn,quote,request_id)
    assert str(conn.execute('select ends_on from rental_bookings where id=%s',(booking['id'],)).fetchone()[0])=='2026-12-04'
    assert conn.execute('select daily_price,amount from rental_booking_items where booking_id=%s',(booking['id'],)).fetchone()==(Decimal('15'),Decimal('60'))
    assert conn.execute('select sum(amount),count(*) from rental_payments where booking_id=%s',(booking['id'],)).fetchone()==(Decimal('20'),1)
    audit=conn.execute('select quote_snapshot,previous_items from rental_extensions where booking_id=%s',(booking['id'],)).fetchone()
    assert audit[0]['previous_total']==48 and audit[1][0]['amount']==48
    assert conn.execute('select count(*) from rental_extensions where booking_id=%s',(booking['id'],)).fetchone()[0]==1
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        extend_booking(conn,{**quote,'quote_hash':'0'*32},request_id)


def test_extension_conflict_added_after_preview_is_atomic(setup):
    conn,ids,*_=setup
    booking=confirm(conn,payload(ids));quote=extension_quote(conn,booking['id'])
    confirm(conn,payload(ids,starts_on='2026-12-04',ends_on='2026-12-06'))
    with pytest.raises(psycopg.errors.RaiseException,match='già assegnati'),conn.transaction():extend_booking(conn,quote)
    assert str(conn.execute('select ends_on from rental_bookings where id=%s',(booking['id'],)).fetchone()[0])=='2026-12-03'
    assert conn.execute('select count(*) from rental_extensions').fetchone()[0]==0


def test_extension_rejects_stale_rate_quote(setup):
    conn,ids,_,group=setup
    booking=confirm(conn,payload(ids));quote=extension_quote(conn,booking['id'])
    conn.execute('update rental_rates set daily_price_4_days=17 where group_id=%s',(group,))
    with pytest.raises(psycopg.errors.RaiseException,match='Ricalcola'),conn.transaction():extend_booking(conn,quote)
    assert conn.execute('select amount from rental_booking_items where booking_id=%s',(booking['id'],)).fetchone()[0]==48


@pytest.mark.parametrize('end',['2026-12-03','2026-12-02','infinity'])
def test_extension_rejects_non_later_or_infinite_date(setup,end):
    conn,ids,*_=setup;booking=confirm(conn,payload(ids))
    with pytest.raises(psycopg.errors.InvalidParameterValue),conn.transaction():extension_quote(conn,booking['id'],end)


def test_extension_missing_tariff_and_overpayment_do_not_change_booking(setup):
    conn,ids,_,group=setup
    booking=confirm(conn,payload(ids,payment={'amount':'48','payment_method':'Carta','paid_at':'2026-12-01T09:00:00Z'}))
    conn.execute('update rental_rates set daily_price_4_days=null where group_id=%s',(group,))
    with pytest.raises(psycopg.errors.RaiseException,match='Tariffa'),conn.transaction():extension_quote(conn,booking['id'])
    conn.execute('update rental_rates set daily_price_4_days=10 where group_id=%s',(group,))
    with pytest.raises(psycopg.errors.RaiseException,match='credito'),conn.transaction():extension_quote(conn,booking['id'])
    assert conn.execute('select count(*) from rental_extensions').fetchone()[0]==0


def test_extension_preserves_pack_links_and_repeated_generic_poles(setup):
    conn,ids,_,group=setup
    _,selection=seasonal_setup(conn,ids)
    boot=selection['inventory_ids'][1]
    generic,pole_group=conn.execute("select id::text,group_id from rental_inventory where code='1' and is_generic").fetchone()
    conn.execute('update rental_rates set pack_price_3_days=25,pack_price_4_days=24 where group_id=%s',(group,))
    conn.execute('update rental_rates set daily_price_3_days=5,daily_price_4_days=4 where group_id=%s',(pole_group,))
    booking=confirm(conn,payload(ids,inventory_ids=[ids[0],boot,generic],pole_quantity=2,expected_total='90'))
    before=conn.execute('select id,seasonal_pricing,seasonal_pack_main_id from rental_booking_items where booking_id=%s order by id',(booking['id'],)).fetchall()
    quote=extension_quote(conn,booking['id']);assert quote['total']==112
    extend_booking(conn,quote)
    after=conn.execute('select id,seasonal_pricing,seasonal_pack_main_id from rental_booking_items where booking_id=%s order by id',(booking['id'],)).fetchall()
    assert after==before and len(after)==4
    assert sorted(conn.execute('select amount from rental_booking_items where booking_id=%s',(booking['id'],)).fetchall())==[(0,),(0,),(16,),(96,)]


def test_extension_expires_daily_promotion_and_falls_back_to_hotel(setup):
    conn,ids,hotel,_=setup
    conn.execute("insert into promotions(name,promotion_date,discount_percent) values('Promo giorno','2026-12-01',30)")
    booking=confirm(conn,payload(ids,ends_on='2026-12-01',hotel_id=hotel,expected_total='14'))
    quote=extension_quote(conn,booking['id'],'2026-12-02')
    assert Decimal(str(quote['total']))==Decimal('30.60') and quote['discount_percent']==15
    assert quote['discount_note'] is not None
    extend_booking(conn,quote)
    assert conn.execute('select promotion_id,promotion_name,discount_percent from rental_bookings where id=%s',(booking['id'],)).fetchone()==(None,None,Decimal('15'))


@pytest.mark.parametrize('condition',['completed','cancelled','returned','deleted','seasonal'])
def test_extension_rejects_ineligible_bookings(setup,condition):
    conn,ids,*_=setup
    season=None
    if condition=='seasonal':season,_=seasonal_setup(conn,ids)
    booking=confirm(conn,payload(ids))
    conn.execute('reset role')
    if condition in ('completed','cancelled'):conn.execute('update rental_bookings set status=%s where id=%s',(condition,booking['id']))
    elif condition=='returned':conn.execute('update rental_booking_items set returned_at=now() where booking_id=%s',(booking['id'],))
    elif condition=='deleted':conn.execute('update rental_bookings set deleted_at=now() where id=%s',(booking['id'],))
    else:conn.execute("update rental_bookings set rental_kind='seasonal',season_id=%s where id=%s",(season['id'],booking['id']))
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():extension_quote(conn,booking['id'])


def test_extension_checks_site_and_prevents_direct_audit_writes(setup):
    conn,ids,*_=setup;booking=confirm(conn,payload(ids))
    with pytest.raises(psycopg.errors.NoDataFound),conn.transaction():extension_quote(conn,booking['id'],site=SITE_B)
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():extension_quote(conn,booking['id'],site=SITE_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():conn.execute('update rental_extensions set ends_on=ends_on+1')


def test_two_concurrent_extensions_apply_only_once(confirmation_database):
    owner,kwargs,ids,_,_=confirmation_database
    owner.execute("select set_config('request.jwt.claim.sub',%s,false)",(USER_A,));owner.execute('set role authenticated')
    booking=confirm(owner,payload(ids,starts_on='2031-01-01',ends_on='2031-01-03'))
    quote=extension_quote(owner,booking['id'],'2031-01-04');owner.execute('reset role')
    barrier=Barrier(2)
    def run(index):
        try:
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set local role authenticated');conn.execute("select set_config('request.jwt.claim.sub',%s,true)",([USER_A,USER_B][index],))
                barrier.wait(timeout=10);return extend_booking(conn,quote)
        except psycopg.Error:return None
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,[0,1]))
        assert sum(result is not None for result in results)==1
        assert owner.execute('select count(*) from rental_extensions where booking_id=%s',(booking['id'],)).fetchone()[0]==1
    finally:
        owner.execute('delete from rental_extensions where booking_id=%s',(booking['id'],))
        owner.execute('delete from rental_booking_items where booking_id=%s',(booking['id'],))
        owner.execute('delete from rental_bookings where id=%s',(booking['id'],))


def test_extension_and_future_booking_cannot_both_use_added_days(confirmation_database):
    owner,kwargs,ids,_,_=confirmation_database
    owner.execute("select set_config('request.jwt.claim.sub',%s,false)",(USER_A,));owner.execute('set role authenticated')
    booking=confirm(owner,payload(ids,starts_on='2032-01-01',ends_on='2032-01-03'))
    quote=extension_quote(owner,booking['id'],'2032-01-05');owner.execute('reset role')
    next_id=str(uuid4());barrier=Barrier(2)
    def run(index):
        try:
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set local role authenticated');conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_A,))
                barrier.wait(timeout=10)
                return extend_booking(conn,quote) if index==0 else confirm(conn,payload(ids,starts_on='2032-01-04',ends_on='2032-01-06'),next_id)
        except psycopg.Error:return None
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,[0,1]))
        assert sum(result is not None for result in results)==1
    finally:
        all_ids=[booking['id'],next_id]
        owner.execute('delete from rental_extensions where booking_id=any(%s::uuid[])',(all_ids,))
        owner.execute('delete from rental_booking_items where booking_id=any(%s::uuid[])',(all_ids,))
        owner.execute('delete from rental_bookings where id=any(%s::uuid[])',(all_ids,))


def exchange_current_booking(conn, ids, **changes):
    from datetime import timedelta
    today=conn.execute("select (statement_timestamp() at time zone 'Europe/Rome')::date").fetchone()[0]
    return confirm(conn,payload(ids,starts_on=today.isoformat(),ends_on=(today+timedelta(days=2)).isoformat(),**changes))


def exchange_line(conn, booking_id, old_id, new_id, request_id=None, item_id=None, site=SITE_A):
    item_id=item_id or conn.execute('select id from rental_booking_items where booking_id=%s and rental_inventory_id=%s',(booking_id,old_id)).fetchone()[0]
    return conn.execute('select skirenting_exchange_rental_item(%s,%s,%s,%s,%s,%s)',
                        (site,booking_id,item_id,old_id,new_id,request_id or uuid4())).fetchone()[0]


def test_exchange_releases_original_preserves_price_payment_and_is_idempotent(setup):
    conn,ids,_,_=setup
    booking=exchange_current_booking(conn,ids,payment={'amount':'20','payment_method':'Carta','paid_at':'2026-01-01T10:00:00Z'})
    booking_id=booking['id']
    line_id=conn.execute('select id from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()[0]
    request_id=uuid4()
    first=exchange_line(conn,booking_id,ids[0],ids[1],request_id,line_id)
    assert exchange_line(conn,booking_id,ids[0],ids[1],request_id,line_id)==first
    row=conn.execute('select rental_inventory_id,code_snapshot,amount,daily_price,delivered_at,returned_at from rental_booking_items where id=%s',(line_id,)).fetchone()
    assert str(row[0])==ids[1] and row[1]=='0002' and row[2:4]==(Decimal(48),Decimal(16))
    assert row[4] is not None and row[5] is None
    assert conn.execute('select sum(amount) from rental_payments where booking_id=%s',(booking_id,)).fetchone()[0]==20
    audit=conn.execute('select previous_item,replacement_item,created_at from rental_item_exchanges where id=%s',(request_id,)).fetchone()
    assert audit[0]['code_snapshot']=='+001' and audit[0]['returned_at'] and audit[1]['code_snapshot']=='0002'
    assert conn.execute('select count(*) from rental_item_exchanges').fetchone()[0]==1
    # L'originale è di nuovo prenotabile, il sostituto rimane occupato.
    assert exchange_current_booking(conn,ids)['total']==48
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        exchange_current_booking(conn,ids,inventory_ids=[ids[1]])
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        exchange_line(conn,booking_id,ids[0],ids[1],uuid4(),line_id)
    with pytest.raises(psycopg.errors.RaiseException),conn.transaction():
        exchange_line(conn,booking_id,ids[1],ids[0],request_id,line_id)


def test_exchange_roundtrip_keeps_both_events_and_return_works(setup):
    conn,ids,_,_=setup
    booking_id=exchange_current_booking(conn,ids)['id']
    exchange_line(conn,booking_id,ids[0],ids[1])
    exchange_line(conn,booking_id,ids[1],ids[0])
    assert conn.execute('select count(*) from rental_item_exchanges where booking_id=%s',(booking_id,)).fetchone()[0]==2
    conn.execute('select skirenting_register_rental_return(%s,%s,%s)',(SITE_A,uuid4(),'+001'))
    assert conn.execute('select returned_at is not null from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()[0]


@pytest.mark.parametrize('problem',['busy','overlap','maintenance','repair','retired','location','category','inactive','not_rentable','not_bookable','same','generic'])
def test_exchange_invalid_replacement_rolls_back_everything(setup,problem):
    conn,ids,_,group=setup
    booking_id=exchange_current_booking(conn,ids)['id']
    target=ids[1]
    conn.execute('reset role')
    if problem in ('busy','overlap'):
        conn.execute('set local role authenticated')
        other=exchange_current_booking(conn,ids,inventory_ids=[target])
        if problem=='busy':
            conn.execute('reset role')
            conn.execute("update rental_bookings set status='active' where id=%s",(other['id'],))
    if problem in ('maintenance','retired'):
        conn.execute('update rental_inventory set status=%s where id=%s',(problem,target))
    if problem=='repair':
        conn.execute("insert into material_repairs(rental_inventory_id,repair_type,created_by) values(%s,'wax',%s)",(target,USER_A))
    if problem=='location':conn.execute('update rental_inventory set location_id=%s where id=%s',(SITE_B,target))
    if problem=='category':
        cat=conn.execute("select id from material_categories where code='snowboard'").fetchone()[0]
        variant=conn.execute("insert into material_variants(category_id,brand,model) values(%s,'Test','Tavola') returning id",(cat,)).fetchone()[0]
        other_group=conn.execute('select id from material_groups where category_id=%s limit 1',(cat,)).fetchone()[0]
        conn.execute('update rental_inventory set variant_id=%s,group_id=%s where id=%s',(variant,other_group,target))
    if problem=='inactive':conn.execute('update material_groups set is_active=false where id=%s',(group,))
    if problem in ('not_rentable','not_bookable'):
        column='is_rentable' if problem=='not_rentable' else 'is_bookable'
        conn.execute(sql.SQL('update rental_inventory set {}=false where id=%s').format(sql.Identifier(column)),(target,))
    if problem=='same':target=ids[0]
    if problem=='generic':target=str(conn.execute("select id from rental_inventory where code='1'").fetchone()[0])
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.Error),conn.transaction():exchange_line(conn,booking_id,ids[0],target)
    assert conn.execute('select rental_inventory_id,returned_at,amount from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()==(UUID(ids[0]),None,Decimal(48))
    assert conn.execute('select count(*) from rental_item_exchanges').fetchone()[0]==0


@pytest.mark.parametrize('problem',['completed','cancelled','deleted','returned','future','wrong_site'])
def test_exchange_refuses_ineligible_booking(setup,problem):
    conn,ids,_,_=setup
    booking_id=exchange_current_booking(conn,ids)['id']
    conn.execute('reset role')
    if problem in ('completed','cancelled'):conn.execute('update rental_bookings set status=%s where id=%s',(problem,booking_id))
    if problem=='deleted':conn.execute('update rental_bookings set deleted_at=now() where id=%s',(booking_id,))
    if problem=='returned':conn.execute('update rental_booking_items set returned_at=clock_timestamp() where booking_id=%s',(booking_id,))
    if problem=='future':conn.execute('update rental_bookings set starts_on=ends_on where id=%s',(booking_id,))
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.Error),conn.transaction():exchange_line(conn,booking_id,ids[0],ids[1],site=SITE_B if problem=='wrong_site' else SITE_A)
    assert conn.execute('select count(*) from rental_item_exchanges').fetchone()[0]==0


def test_exchange_pack_main_updates_links_and_preserves_included_items(setup):
    conn,ids,_,group=setup
    _,selection=seasonal_setup(conn,ids)
    boot=selection['inventory_ids'][1]
    conn.execute('reset role')
    conn.execute('update rental_rates set pack_price_3_days=25 where group_id=%s',(group,))
    conn.execute('set local role authenticated')
    booking_id=exchange_current_booking(conn,ids,inventory_ids=[ids[0],boot],expected_total='75')['id']
    exchange_line(conn,booking_id,ids[0],ids[1])
    rows=conn.execute('select rental_inventory_id,seasonal_pricing,seasonal_pack_main_id,amount from rental_booking_items where booking_id=%s',(booking_id,)).fetchall()
    assert {str(row[2]) for row in rows}=={ids[1]}
    assert sum(row[3] for row in rows)==75
    assert {row[1] for row in rows}=={'pack','included'}


def test_exchange_permissions_and_audit_visibility(setup):
    conn,ids,_,_=setup
    booking_id=exchange_current_booking(conn,ids)['id']
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():exchange_line(conn,booking_id,ids[0],ids[1],site=SITE_B)
    exchange_line(conn,booking_id,ids[0],ids[1])
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():conn.execute('delete from rental_item_exchanges')
    conn.execute('reset role')
    conn.execute('delete from operator_locations where operator_id=%s and location_id=%s',(USER_B,SITE_A))
    conn.execute('set local role authenticated')
    assert conn.execute('select count(*) from rental_item_exchanges').fetchone()[0]==0


def test_exchange_concurrent_bookings_cannot_take_same_replacement(confirmation_database):
    owner,kwargs,ids,_,_=confirmation_database
    booking_ids=[]
    target=uuid4()
    try:
        owner.execute('''insert into rental_inventory(id,variant_id,group_id,location_id,code)
            select %s,variant_id,group_id,location_id,'EXCHANGE-CONCURRENT' from rental_inventory where id=%s''',(target,ids[0]))
        owner.execute("select set_config('request.jwt.claim.sub',%s,false)",(USER_A,))
        owner.execute('set role authenticated')
        for identifier in ids:
            booking_ids.append(exchange_current_booking(owner,ids,inventory_ids=[identifier])['id'])
        barrier=Barrier(2)
        def work(index):
            with psycopg.connect(**kwargs) as conn:
                conn.execute('set role authenticated')
                conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_A,))
                barrier.wait(timeout=10)
                try:
                    exchange_line(conn,booking_ids[index],ids[index],target)
                    conn.commit()
                    return 'ok'
                except psycopg.errors.RaiseException:
                    conn.rollback()
                    return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as executor:
            assert sorted(executor.map(work,[0,1]))==['conflict','ok']
        assert owner.execute('select count(*) from rental_booking_items where rental_inventory_id=%s and returned_at is null',(target,)).fetchone()[0]==1
    finally:
        owner.execute('reset role')
        owner.execute('delete from rental_item_exchanges where booking_id=any(%s::uuid[])',(booking_ids,))
        owner.execute('delete from rental_booking_items where booking_id=any(%s::uuid[])',(booking_ids,))
        owner.execute('delete from rental_bookings where id=any(%s::uuid[])',(booking_ids,))
        owner.execute('delete from rental_inventory where id=%s',(target,))


def test_seasonal_exchange_preserves_pack_global_end_and_amount(setup):
    conn,ids,_,_=setup
    season,data=seasonal_setup(conn,ids)
    data['starts_on']=conn.execute("select (statement_timestamp() at time zone 'Europe/Rome')::date::text").fetchone()[0]
    booking_id=str(uuid4())
    conn.execute('select skirenting_confirm_seasonal_rental(%s,%s,%s)',(SITE_A,booking_id,Jsonb({**data,'customer_id':USER_A,
        'expected_return_date':season['return_date'],'expected_total':'150','payment':None})))
    exchange_line(conn,booking_id,ids[0],ids[1])
    row=conn.execute('select rental_kind,ends_on::text from rental_bookings where id=%s',(booking_id,)).fetchone()
    assert row==('seasonal',season['return_date'])
    assert conn.execute('select sum(amount) from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()[0]==150
    assert {str(row[0]) for row in conn.execute('select seasonal_pack_main_id from rental_booking_items where booking_id=%s and seasonal_pack_main_id is not null',(booking_id,))}=={ids[1]}
    assert conn.execute("select seasonal_pack_main_id from rental_booking_items where booking_id=%s and code_snapshot='POLE-ST'",(booking_id,)).fetchone()[0] is None


def send_with_return(conn,repair_id,booking_id=None,code='+001',site=SITE_A,kind='edges_and_wax',notes='Lavoro'):
    return conn.execute('select skirenting_create_repair_with_return(%s,%s,%s,%s,%s,%s)',
                        (site,repair_id,code,kind,notes,booking_id)).fetchone()[0]


def test_repair_return_requires_consent_then_returns_only_that_item_and_preserves_money(setup):
    import json
    conn,ids,_,_=setup
    booking_id=exchange_current_booking(conn,ids,inventory_ids=ids,expected_total='96',payment={
        'amount':'20','payment_method':'Carta','paid_at':'2026-01-01T10:00:00Z'})['id']
    request_id=uuid4()
    with pytest.raises(psycopg.errors.RaiseException) as failure,conn.transaction():
        send_with_return(conn,request_id)
    assert "L'articolo è attualmente noleggiato" in str(failure.value)
    assert json.loads(failure.value.diag.message_detail)=={'code':'repair_return_required','booking_id':booking_id}
    assert conn.execute('select count(*) from material_repairs').fetchone()[0]==0
    assert conn.execute('select count(*) from rental_booking_items where booking_id=%s and returned_at is not null',(booking_id,)).fetchone()[0]==0
    first=send_with_return(conn,request_id,booking_id)
    assert send_with_return(conn,request_id,booking_id)==first
    assert conn.execute('select count(*) from material_repairs').fetchone()[0]==1
    conn.execute('reset role')
    assert conn.execute('select count(*) from rental_return_requests where id=%s',(request_id,)).fetchone()[0]==1
    assert conn.execute('select status from rental_inventory where id=%s',(ids[0],)).fetchone()[0]=='maintenance'
    assert conn.execute('select returned_at is not null from rental_booking_items where booking_id=%s and rental_inventory_id=%s',(booking_id,ids[0])).fetchone()[0]
    assert conn.execute('select returned_at from rental_booking_items where booking_id=%s and rental_inventory_id=%s',(booking_id,ids[1])).fetchone()[0] is None
    assert conn.execute('select sum(amount) from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()[0]==96
    assert conn.execute('select sum(amount) from rental_payments where booking_id=%s',(booking_id,)).fetchone()[0]==20


def test_repair_return_rolls_back_if_opening_the_repair_fails(setup):
    conn,ids,_,_=setup
    booking_id=exchange_current_booking(conn,ids)['id']
    conn.execute('reset role')
    conn.execute("""create function public.test_block_repair_insert() returns trigger language plpgsql as $$
      begin raise exception 'Test: apertura intervento non riuscita'; end $$;
      create trigger test_block_repair_insert before insert on material_repairs for each row execute function public.test_block_repair_insert();""")
    conn.execute('set local role authenticated')
    with pytest.raises(psycopg.errors.RaiseException,match='apertura intervento'),conn.transaction():
        send_with_return(conn,uuid4(),booking_id)
    assert conn.execute('select returned_at from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()[0] is None
    conn.execute('reset role')
    assert conn.execute('select count(*) from rental_return_requests').fetchone()[0]==0
    assert conn.execute('select count(*) from material_repairs').fetchone()[0]==0
    assert conn.execute('select status from rental_inventory where id=%s',(ids[0],)).fetchone()[0]=='active'


def test_repair_return_consent_cannot_be_reused_for_another_booking(setup):
    conn,ids,_,_=setup
    first=exchange_current_booking(conn,ids)['id']
    conn.execute('select skirenting_register_rental_return(%s,%s,%s)',(SITE_A,uuid4(),'+001'))
    second=exchange_current_booking(conn,ids)['id']
    with pytest.raises(psycopg.errors.RaiseException,match='noleggio è cambiato'),conn.transaction():
        send_with_return(conn,uuid4(),first)
    assert conn.execute('select returned_at from rental_booking_items where booking_id=%s',(second,)).fetchone()[0] is None
    assert conn.execute('select count(*) from material_repairs').fetchone()[0]==0


def test_repair_with_return_can_create_a_normal_repair_and_checks_site_and_category(setup):
    conn,ids,_,_=setup
    request_id=uuid4()
    assert send_with_return(conn,request_id)==send_with_return(conn,request_id)
    finish_repair(conn,request_id,ids[0])
    booking_id=exchange_current_booking(conn,ids)['id']
    conn.execute("select set_config('request.jwt.claim.sub',%s,true)",(USER_B,))
    with pytest.raises(psycopg.errors.InsufficientPrivilege),conn.transaction():
        send_with_return(conn,uuid4(),booking_id,site=SITE_B)
    with pytest.raises(psycopg.errors.InvalidParameterValue),conn.transaction():
        send_with_return(conn,uuid4(),booking_id,kind='invalid')
    assert conn.execute('select returned_at from rental_booking_items where booking_id=%s',(booking_id,)).fetchone()[0] is None
