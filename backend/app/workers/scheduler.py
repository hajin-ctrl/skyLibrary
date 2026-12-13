"""One development scheduler process; only a local heartbeat, no content publication."""
import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from backend.app.core.config import get_settings

def main():
    get_settings().assert_development()
    logging.basicConfig(level=logging.INFO)
    scheduler = BlockingScheduler(timezone='Asia/Seoul')
    scheduler.add_job(lambda: logging.info('development scheduler heartbeat'), 'interval', minutes=5, id='dev-heartbeat', max_instances=1, coalesce=True)
    cfg=get_settings()
    if cfg.enable_integrations_test and cfg.enable_live_refresh:
        from backend.app.workers.celery_app import app
        from backend.app.integrations.store import reviewed
        intervals={'aed':720,'earthquake':720,'disaster':3,'air':30,'alert':10,'infection':720}
        def enqueue(kind,minutes):
            try: app.send_task('skylibrary.live.refresh',args=[kind],queue='live',expires=minutes*60)
            except Exception: logging.warning('live enqueue failed: %s',kind)
        for kind,minutes in intervals.items():
            if reviewed(kind,cfg): scheduler.add_job(enqueue,'interval',minutes=minutes,args=[kind,minutes],id='live-'+kind,max_instances=1,coalesce=True)
        scheduler.add_job(lambda: app.send_task('skylibrary.live.purge',queue='live',expires=3600),'interval',hours=6,id='live-purge',max_instances=1,coalesce=True)
    if cfg.enable_admin_test:
        from backend.app.workers.celery_app import app
        from backend.app.services.admin_jobs import schedule_daily,schedule_reindex
        def admin_enqueue():
            try:app.send_task('skylibrary.admin.poll',queue='content',expires=60)
            except Exception:logging.warning('admin outbox poll unavailable')
        def daily():
            try:schedule_daily()
            except Exception:logging.warning('card scheduling unavailable')
        def reindex():
            try:schedule_reindex()
            except Exception:logging.warning('private RAG scheduling unavailable')
        if cfg.enable_rag_reindex_schedule_test:scheduler.add_job(reindex,'cron',hour=5,minute=30,id='rag-private-reindex',max_instances=1,coalesce=True)
        scheduler.add_job(admin_enqueue,'interval',seconds=30,id='admin-outbox',max_instances=1,coalesce=True)
        if cfg.enable_admin_schedule_test:scheduler.add_job(daily,'cron',hour=6,minute=0,id='card-daily',max_instances=1,coalesce=True)
    scheduler.start()

if __name__ == '__main__':
    main()
