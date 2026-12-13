"""Actual loopback HTTPS proxy with ephemeral synthetic certificate, not public deployment."""
import json,os,socket,subprocess,sys,time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from scripts.task16_stage import nginx_config

def freeport():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def main():
    with TemporaryDirectory() as td:
        p=Path(td);port=freeport();tlsport=freeport();host='sky-stage.test'
        subprocess.run(['openssl','req','-x509','-nodes','-newkey','rsa:2048','-days','1','-subj',f'/CN={host}','-addext',f'subjectAltName=DNS:{host}','-keyout',str(p/'key.pem'),'-out',str(p/'cert.pem')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        conf=nginx_config(host,'127.0.0.1',p/'cert.pem',p/'key.pem',['127.0.0.1/32'],['127.0.0.2/32'],port).replace('127.0.0.1:443',f'127.0.0.1:{tlsport}').replace('/var/log/nginx/skylibrary-stage-error.log',str(p/'stage.log'))
        (p/'nginx.conf').write_text(f'pid {p}/nginx.pid; error_log {p}/error.log; worker_processes 1; events {{ worker_connections 128; }} http {{ client_body_temp_path {p}/body; proxy_temp_path {p}/proxy; fastcgi_temp_path {p}/fastcgi; uwsgi_temp_path {p}/uwsgi; scgi_temp_path {p}/scgi;\n{conf}\n}}')
        command=['nginx','-p',str(p),'-c',str(p/'nginx.conf')];subprocess.run(command+['-t'],check=True)
        env=os.environ.copy();env.update(APP_ENV='development',ENABLE_ACCOUNT_REGISTRATION='false',ENABLE_AI_CHAT='false',ENABLE_PUBLIC_CONTENT='false',ENABLE_CONTENT_SCHEDULE='false',ENABLE_AUTH_TEST='false',ENABLE_ADMIN_TEST='false',ENABLE_EMERGENCY_TEST='false',DATABASE_URL='')
        api=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app.main:app','--host','127.0.0.1','--port',str(port),'--no-access-log'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        proxy=None
        try:
            for _ in range(100):
                try:
                    with urlopen(f'http://127.0.0.1:{port}/api/v1/health',timeout=.5) as r:
                        if r.status==200:break
                except Exception:time.sleep(.1)
            else:raise RuntimeError('API not ready')
            proxy=subprocess.Popen(command+['-g','daemon off;'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(.35)
            def call(path,ip='127.0.0.1',host_=host,options=()):
                cmd=['curl','--silent','--show-error','--noproxy','*','--max-time','5','--interface',ip,'--resolve',f'{host_}:{tlsport}:127.0.0.1','--cacert',str(p/'cert.pem'),'--path-as-is','-o','/dev/null','-w','%{http_code}',*options,f'https://{host_}:{tlsport}{path}'];r=subprocess.run(cmd,capture_output=True,text=True)
                return r.returncode,r.stdout
            cases=[('tester_health','/api/v1/health','127.0.0.1',200),('tester_admin_denied','/api/v1/admin/videos','127.0.0.1',403),('tester_ready_denied','/api/v1/ready','127.0.0.1',403),('admin_ready_db_unavailable','/api/v1/ready','127.0.0.2',503),('admin_app_gate','/api/v1/admin/videos','127.0.0.2',403),('untrusted_denied','/api/v1/health','127.0.0.3',403),('outside_api','/docs','127.0.0.1',404),('encoded_path','/api/v1/%61dmin/videos','127.0.0.1',400),('double_slash','/api/v1//admin/videos','127.0.0.1',400),('guest_emergency','/api/v1/emergency/scenarios','127.0.0.1',200)]
            results={}
            for n,path,ip,want in cases:
                ret,code=call(path,ip);assert ret==0 and int(code)==want,(n,ret,code);results[n]=int(code)
            ret,code=call('/api/v1/health',host_='untrusted.test');assert ret!=0 and code=='000';results['wrong_sni']='rejected'
            ret,code=call('/api/v1/health',options=('--tls-max','1.1'));assert ret!=0 and code=='000';results['tls_1_1']='rejected'
            print(json.dumps(results,indent=2))
        finally:
            for proc in (proxy,api):
                if proc is not None:proc.terminate();proc.wait(timeout=10)
if __name__=='__main__':main()
