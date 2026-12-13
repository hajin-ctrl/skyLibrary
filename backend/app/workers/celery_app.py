from celery import Celery
from backend.app.core.config import get_settings
settings = get_settings()
settings.assert_development()
broker = settings.celery_broker_url.get_secret_value()
if not broker:
    raise RuntimeError('Configure CELERY_BROKER_URL.')
app = Celery('skylibrary', broker=broker)
app.conf.update(task_serializer='json', accept_content=['json'], result_serializer='json',
                task_ignore_result=True, task_routes={'skylibrary.ai.chat': {'queue':'ai'}, 'skylibrary.probe.ai': {'queue':'ai'}, 'skylibrary.probe.content': {'queue':'content'}},
                worker_prefetch_multiplier=1, task_soft_time_limit=20, task_time_limit=30,
                broker_connection_retry_on_startup=True, task_send_sent_event=False,
                worker_send_task_events=False)

@app.task(name='skylibrary.probe.ai')
def ai_probe():
    return 'ok'

@app.task(name='skylibrary.probe.content')
def content_probe():
    return 'ok'

@app.task(name="skylibrary.ai.chat", ignore_result=True, soft_time_limit=25, time_limit=30)
def chat_worker(uid,family,version,mfa,jid):
    from backend.app.agent.runtime import worker
    try: worker(uid,family,version,mfa,jid)
    except Exception: return None # no raw exception or payload logging; deadline expires abandoned jobs

@app.task(name='skylibrary.live.refresh', ignore_result=True, soft_time_limit=3000, time_limit=3100)
def live_refresh(kind):
    from backend.app.integrations.refresh import refresh
    if kind not in {'aed','earthquake','disaster','air','alert','infection'}: return None
    try: refresh(kind)
    except Exception: return None # status is recorded by refresh; no secret-bearing exceptions logged

@app.task(name='skylibrary.live.purge', ignore_result=True)
def live_purge():
    from backend.app.integrations.store import SnapshotStore
    if settings.enable_integrations_test and settings.enable_live_refresh:
        try: SnapshotStore().purge()
        except Exception: return None

@app.task(name='skylibrary.admin.poll',ignore_result=True,soft_time_limit=300,time_limit=310)
def admin_poll():
    from backend.app.services.admin_jobs import poll
    try:return poll()
    except Exception:return None
