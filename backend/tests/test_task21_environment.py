from uuid import UUID as UUIDValue
from sqlalchemy import UUID, Column, MetaData, Table, create_engine, select
from sqlalchemy.dialects import postgresql, sqlite


def test_sqlite_uuid_text_roundtrip_for_numeric_and_exponent_values():
    table=Table('uuid_probe', MetaData(), Column('id', UUID(as_uuid=True), primary_key=True))
    engine=create_engine('sqlite://')
    ids=[UUIDValue('12345678123442348123456789012345'), UUIDValue('66986229013641615123456789012e03')]
    with engine.begin() as conn:
        table.create(conn)
        conn.execute(table.insert(),[{'id':v} for v in ids])
        assert set(conn.execute(select(table.c.id)).scalars())==set(ids)
        assert conn.exec_driver_sql('select distinct typeof(id) from uuid_probe').scalar_one()=='text'
    engine.dispose()


def test_uuid_postgresql_type_unchanged():
    assert UUID().compile(dialect=postgresql.dialect())=='UUID'
    assert UUID().compile(dialect=sqlite.dialect())=='CHAR(32)'


def test_operator_probe_scripts_are_packaged():
    from pathlib import Path
    root=Path(__file__).resolve().parents[2]
    docker=(root/'backend/Dockerfile').read_text()
    for name in ('verify_task21_pg.py','verify_task18_pg_refresh.py','task20_operator.py','task20_retention.py','task20_fcm_validate.py'):
        assert (root/'scripts'/name).is_file()
        assert f'scripts/{name}' in docker


def test_environment_inventory_does_not_authorize_release():
    from scripts.task21_environment import inventory
    import json
    report=inventory()
    assert report['release_decision']=='NO_GO' and report['production_authorized'] is False
    assert 'database_url' not in json.dumps(report).lower()
