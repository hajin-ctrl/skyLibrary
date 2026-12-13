"""Real PostgreSQL lock/transaction probe, no production data writes. Not full service race test."""
import argparse,json
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from backend.app.core.config import get_settings
from backend.app.core.db import engine,check_database

def main():
    p=argparse.ArgumentParser();p.add_argument('--disposable',action='store_true',required=True);p.parse_args();get_settings().assert_development();assert check_database()
    checks=[]
    with engine().connect() as a,engine().connect() as b:
        assert a.execute(text('select count(*) from skylibrary.users')).scalar_one()==0,'empty isolated DB required';a.rollback()
        a.execute(text('select pg_advisory_xact_lock(140014)'))
        assert b.execute(text('select pg_try_advisory_xact_lock(140014)')).scalar_one() is False;b.rollback();a.commit()
        assert b.execute(text('select pg_try_advisory_xact_lock(140014)')).scalar_one() is True;b.commit();checks.append('admin advisory lock across separate sessions')
        # Both connections use reference row locks only. No data changes are committed.
        a.execute(text("select code from skylibrary.education_grades where code='H' for update"))
        try:b.execute(text("select code from skylibrary.education_grades where code='H' for update nowait"))
        except DBAPIError as e:assert getattr(e.orig,'sqlstate',None)=='55P03';b.rollback()
        else:raise AssertionError('row lock failed')
        a.rollback();assert b.execute(text("select code from skylibrary.education_grades where code='H' for update nowait")).scalar_one()=='H';b.rollback();checks.append('row lock and release across separate sessions')
    print(json.dumps({'result':'PASS','checks':checks,'scope':'actual PostgreSQL lock primitives, not full model/revoke/worker concurrency'}))
if __name__=='__main__':main()
