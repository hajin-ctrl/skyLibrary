"""TASK-08 HTTP routes. Public catalog is explicitly opt-in for isolated development only."""
from uuid import UUID
from fastapi import APIRouter, Depends, Request, Header
from pydantic import ValidationError
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError
from backend.app.core.access import require_active
from backend.app.core.db import transaction
from backend.app.api.router import success
from backend.app.api.auth_router import body
from backend.app.services.learning import LearningService, bad
from backend.contracts import models as d

def catalog_gate():
    s=get_settings(); s.assert_development()
    if not s.enable_learning_test: raise ServiceError(403,'POLICY_BLOCKED','개발용 학습 기능이 비활성화되어 있습니다.')

def query(cls):
    def parse(request:Request):
        params=request.query_params
        if set(params.keys())-set(cls.model_fields) or len(params.multi_items())!=len(params): raise bad()
        values=dict(params)
        try:
            if 'limit' in values: values['limit']=int(values['limit'])
            for key in ('category_id','parent_id'):
                if key in values: values[key]=UUID(values[key])
            return cls.model_validate(values)
        except (ValidationError,ValueError): raise bad() from None
    return parse

def run(request,method,*args):
    from backend.app.core.db import session_factory
    try: factory=session_factory()
    except (RuntimeError,ImportError): raise ServiceError(503,'UPSTREAM_UNAVAILABLE','데이터베이스를 이용할 수 없습니다.',True) from None
    with transaction(factory) as session:
        data=getattr(LearningService(session),method)(*args)
        return success(request,data)

learning_router=APIRouter(prefix='/api/v1',dependencies=[Depends(catalog_gate)])
@learning_router.get('/education/categories',operation_id='categories')
def categories(request:Request,q=Depends(query(d.CategoryQuery))): return run(request,'categories',q)
@learning_router.get('/education/videos',operation_id='videos')
def videos(request:Request,q=Depends(query(d.CatalogQuery))): return run(request,'catalog','video',q)
@learning_router.get('/education/videos/{id}',operation_id='video')
def video(id:UUID,request:Request): return run(request,'detail','video',id)
@learning_router.post('/education/progress',operation_id='progress_write')
def progress_write(request:Request,p=Depends(body(d.ProgressIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')): return run(request,'progress',actor,p,idempotency_key)
@learning_router.get('/education/progress',operation_id='progress_read')
def progress_read(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(require_active)): return run(request,'progress_list',actor,q)
@learning_router.get('/education/history',operation_id='history')
def history(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(require_active)): return run(request,'progress_list',actor,q,True)
@learning_router.get('/quizzes/history',operation_id='quiz_history')
def quiz_history(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(require_active)): return run(request,'quiz_history',actor,q)
@learning_router.get('/quizzes/wrong-answers',operation_id='wrong_answers')
def wrong_answers(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(require_active)): return run(request,'wrong_answers',actor,q)
@learning_router.get('/quizzes',operation_id='quizzes')
def quizzes(request:Request,q=Depends(query(d.CatalogQuery))): return run(request,'catalog','quiz',q)
@learning_router.get('/quizzes/{id}',operation_id='quiz')
def quiz(id:UUID,request:Request): return run(request,'detail','quiz',id)
@learning_router.post('/quizzes/start',status_code=201,operation_id='quiz_start')
def quiz_start(request:Request,p=Depends(body(d.QuizStartIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')): return run(request,'quiz_start',actor,p,idempotency_key)
@learning_router.post('/quizzes/submit',operation_id='quiz_submit')
def quiz_submit(request:Request,p=Depends(body(d.QuizSubmitIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')): return run(request,'quiz_submit',actor,p,idempotency_key)
@learning_router.get('/simulations/history',operation_id='simulation_history')
def simulation_history(request:Request,q=Depends(query(d.PageQuery)),actor=Depends(require_active)): return run(request,'simulation_history',actor,q)
@learning_router.get('/simulations',operation_id='simulations')
def simulations(request:Request,q=Depends(query(d.CatalogQuery))): return run(request,'catalog','simulation',q)
@learning_router.get('/simulations/{id}',operation_id='simulation')
def simulation(id:UUID,request:Request): return run(request,'detail','simulation',id)
@learning_router.post('/simulations/start',status_code=201,operation_id='simulation_start')
def simulation_start(request:Request,p=Depends(body(d.SimulationStartIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')): return run(request,'simulation_start',actor,p,idempotency_key)
@learning_router.post('/simulations/answer',operation_id='simulation_answer')
def simulation_answer(request:Request,p=Depends(body(d.SimulationAnswerIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')): return run(request,'simulation_answer',actor,p,idempotency_key)
@learning_router.post('/simulations/complete',operation_id='simulation_complete')
def simulation_complete(request:Request,p=Depends(body(d.SimulationCompleteIn)),actor=Depends(require_active),idempotency_key:str=Header(default='')): return run(request,'simulation_complete',actor,p,idempotency_key)
@learning_router.get('/simulations/sessions/{id}',operation_id='simulation_session')
def simulation_session(id:UUID,request:Request,actor=Depends(require_active)): return run(request,'simulation_session',actor,id)
