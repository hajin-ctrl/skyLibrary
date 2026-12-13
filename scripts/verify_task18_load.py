"""Bounded local HTTP smoke; never runs against a remote URL or measures AI throughput."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, os, subprocess, sys, time, socket, statistics
import httpx

def main():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}/api/v1/'
    env={k:v for k,v in os.environ.items() if not k.startswith('ENABLE_')};env.update(APP_ENV='development',DATABASE_URL='',**{k:'false' for k in ('ENABLE_ACCOUNT_REGISTRATION','ENABLE_AI_CHAT','ENABLE_PUBLIC_CONTENT','ENABLE_CONTENT_SCHEDULE','ENABLE_AUTH_TEST','ENABLE_EMERGENCY_TEST','ENABLE_INTEGRATIONS_TEST','ENABLE_ADMIN_TEST','ENABLE_LEARNING_TEST','ENABLE_PRIVACY_TEST','ENABLE_RELEASE_TEST','ENABLE_AI_TEST')})
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(timeout=3,trust_env=False) as cli:
            for _ in range(100):
                try:
                    if cli.get(url+'health').status_code==200:break
                except httpx.HTTPError:pass
                time.sleep(.1)
            else:raise RuntimeError('loopback server failed to start')
            def call(i):
                t=time.perf_counter()
                r=cli.get(url+'health') if i%2==0 else cli.post(url+'emergency/analyze',json={'message':'합성 시험 입력'})
                elapsed=(time.perf_counter()-t)*1000
                assert r.status_code==200 and r.json()['success'] is True and r.headers['cache-control']=='no-store'
                if i%2:assert r.json()['data']['mode']=='fallback' and r.json()['data']['approved_text'] is None
                return elapsed
            t=time.perf_counter()
            with ThreadPoolExecutor(max_workers=8) as pool:times=list(pool.map(call,range(120)))
            elapsed=time.perf_counter()-t;sorted_times=sorted(times)
            print(json.dumps({'requests':len(times),'concurrency':8,'health':60,'guest_fallback':60,'failures':0,'elapsed_s':round(elapsed,3),'median_ms':round(statistics.median(times),2),'p95_ms_nearest_rank':round(sorted_times[113],2),'scope':'local loopback only; no DB, AI, TLS or target production capacity'}))
    finally:
        proc.terminate();proc.wait(timeout=10)
if __name__=='__main__':main()
