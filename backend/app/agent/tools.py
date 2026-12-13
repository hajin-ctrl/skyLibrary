"""Typed, bounded dispatch; emergency-only actions never callable by a model."""
import json,time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import BoundedSemaphore
from ai.contracts.tools import TOOLS
from backend.contracts import models as d
from backend.app.agent.ollama import AgentUnavailable

REGISTRY={t[0]:t for t in TOOLS}
POOL=ThreadPoolExecutor(max_workers=4,thread_name_prefix='ai-tool')
SLOTS=BoundedSemaphore(4)
INTERNAL={'search_emergency_guidelines','request_emergency_call_screen'}

def specs(mode):
    return [{'type':'function','function':{'name':name,'description':policy,'parameters':inp.model_json_schema()}} for name,inp,out,modes,seconds,policy in TOOLS if mode in modes and name not in INTERNAL]

class Dispatcher:
    def __init__(self,handlers,*,mode,authorized,grade=None,location_consented=False,deterministic=False):
        self.handlers=handlers; self.mode=mode; self.authorized=authorized; self.grade=grade; self.location_consented=location_consented; self.deterministic=deterministic; self.count=0
    def call(self,name,args):
        self.count+=1
        if self.count>2 or not self.authorized or name not in REGISTRY or (name in INTERNAL and not self.deterministic): raise AgentUnavailable('tool denied')
        _,inp,out,modes,seconds,_=REGISTRY[name]
        if self.mode not in modes or not isinstance(args,dict) or len(json.dumps(args,ensure_ascii=False).encode())>8192: raise AgentUnavailable('tool denied')
        try:
            p=inp.model_validate_json(json.dumps(args))
            if name in ('search_education_documents','get_learning_content'):
                if not self.grade or (p.grade_code and p.grade_code!=self.grade): raise AgentUnavailable('grade required')
                p=p.model_copy(update={'grade_code':self.grade})
            if getattr(p,'use_consented_location',False) and not self.location_consented: raise AgentUnavailable('location consent required')
            handler=self.handlers.get(name)
            if handler is None: raise AgentUnavailable('integration unavailable')
            if not SLOTS.acquire(blocking=False): raise AgentUnavailable('tool busy')
            try: future=POOL.submit(handler,p)
            except BaseException: SLOTS.release(); raise
            future.add_done_callback(lambda _: SLOTS.release())
            try: result=future.result(timeout=seconds)
            except TimeoutError: future.cancel(); raise AgentUnavailable('tool timeout') from None
            result=out.model_validate(result) if not isinstance(result,out) else out.model_validate_json(result.model_dump_json())
            if len(result.model_dump_json().encode())>65536: raise AgentUnavailable('tool output too large')
            return result
        except AgentUnavailable: raise
        except Exception: raise AgentUnavailable('tool unavailable') from None

def unavailable_meta(): return d.LiveMeta(freshness='unavailable',fetched_at=None,expires_at=None,observed_at=None,source=None)

def handlers(search,learning=None,simulation=None,cards=None,protocol=None,live=None):
    # Production remains disabled; typed cached provider adapters only in development.
    from backend.app.integrations.service import LiveService
    live=live or LiveService()
    return {'search_education_documents':search,
            'search_emergency_guidelines':protocol,
            'get_current_location':lambda _:d.LocationAction(),
            'find_nearby_aed':live.tool_aed,
            'find_nearby_shelters':live.tool_shelters,
            'get_disaster_alerts':live.tool_disasters,
            'get_air_quality':live.air,
            'get_infection_information':live.tool_infections,
            'get_learning_content':learning,'get_simulation_scenario':simulation,'get_card_news':cards,
            'request_emergency_call_screen':lambda p:d.CallScreenAction(action='dial_'+p.service)}
