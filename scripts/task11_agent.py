"""Explicit synthetic checks only. No real student data or public content writes."""
import argparse,json,secrets
from backend.app.core.config import get_settings
from backend.app.agent.ollama import OllamaChat
from backend.app.agent.state import RedisState
from backend.app.agent.tools import Dispatcher,handlers,specs
from backend.contracts import models as d

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['probe-model','probe-state']);args=p.parse_args();cfg=get_settings();cfg.assert_development()
    if args.command=='probe-model':
        from langgraph.graph import StateGraph
        with OllamaChat(cfg.ollama_base_url,cfg.ai_llm_digest) as llm:
            r=llm.chat([{'role':'system','content':'Call get_current_location with empty arguments. No other tool.'},{'role':'user','content':'Synthetic tool test.'}],tools=[x for x in specs('live') if x['function']['name']=='get_current_location'])
            calls=r.get('tool_calls',[]);assert len(calls)==1
            fun=calls[0]['function'];assert fun['name']=='get_current_location'
            result=Dispatcher(handlers(None),mode='live',authorized=True).call(fun['name'],fun['arguments']);assert isinstance(result,d.LocationAction)
            r=llm.chat([{'role':'system','content':'Return JSON with ok=true.'},{'role':'user','content':'Synthetic JSON test.'}],schema={'type':'object','properties':{'ok':{'type':'boolean'}},'required':['ok'],'additionalProperties':False});assert json.loads(r['content'])=={'ok':True}
            print(json.dumps({'actual_ollama_tool_call':True,'actual_structured_output':True,'model_digest':llm.digest}))
    else:
        s=RedisState();scope='probe:'+secrets.token_urlsafe(32)
        try:
            s.change(scope,lambda x:x.update(revision=0),create=True)
            s.change(scope,lambda x:x.update(revision=x['revision']+1));assert s.read(scope)=={'revision':1}
            assert 0<s.client.ttl(s.name(scope))<=900
            assert b'revision' not in s.client.get(s.name(scope))
            print(json.dumps({'actual_redis_cas':True,'actual_redis_ttl':True,'encrypted_state':True}))
        finally:s.delete(scope)
if __name__=='__main__':main()
