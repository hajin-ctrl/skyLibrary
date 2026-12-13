"""Private staging configuration. No credentials printed or written into source tree."""
import argparse, ipaddress, os, re, secrets, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OPS=ROOT/'infrastructure/staging'
ROLES=('owner','api','ai','content','live','scheduler')

def private_file(path,body,mode=0o600):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,mode)
    with os.fdopen(fd,'w',encoding='utf-8') as f:f.write(body)

def env(path,values):
    private_file(path,''.join(f'{k}={v}\n' for k,v in values.items()))

def init(path,release,port):
    path=path.resolve()
    if path.is_relative_to(ROOT) or not re.fullmatch(r'/[A-Za-z0-9_./-]+',str(path)) or not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{0,39}',release) or not 1024<=port<=65535:raise ValueError('invalid staging path/release/port; use private path outside repository')
    path.mkdir(mode=0o700,parents=False,exist_ok=False)
    pwd={r:secrets.token_hex(32) for r in ROLES}; pg=secrets.token_hex(32); redis=secrets.token_hex(32)
    common={'APP_ENV':'development','ENABLE_ACCOUNT_REGISTRATION':'false','ENABLE_AI_CHAT':'false','ENABLE_PUBLIC_CONTENT':'false','ENABLE_CONTENT_SCHEDULE':'false'}
    flags={k:'false' for k in ('ENABLE_AUTH_TEST','ENABLE_LEARNING_TEST','ENABLE_AI_TEST','ENABLE_ADMIN_TEST','ENABLE_ADMIN_SCHEDULE_TEST','ENABLE_RAG_REINDEX_SCHEDULE_TEST','ENABLE_EMERGENCY_TEST','ENABLE_INTEGRATIONS_TEST','ENABLE_LIVE_REFRESH','ENABLE_EXTERNAL_GEOCODER_TEST','ENABLE_PRIVACY_TEST','ENABLE_RELEASE_TEST')}
    env(path/'compose.env',{'STAGE_DIR':path,'STAGE_RELEASE':release,'STAGE_PORT':port,'PG_IMAGE':'pgvector/pgvector:0.8.1-pg16','REDIS_IMAGE':'redis:7.4-alpine','OLLAMA_IMAGE':'ollama/ollama:latest'})
    env(path/'postgres.env',{'POSTGRES_USER':'sky_bootstrap','POSTGRES_DB':'skylibrary_stage','POSTGRES_PASSWORD':pg,'POSTGRES_INITDB_ARGS':'--auth-host=scram-sha-256 --auth-local=scram-sha-256'})
    # TCP SCRAM; no trust authentication.
    connect={'PGHOST':'postgres','PGUSER':'sky_bootstrap','PGDATABASE':'skylibrary_stage','PGPASSWORD':pg}
    env(path/'bootstrap.env',connect|{f'SKY_{r.upper()}_PASSWORD':v for r,v in pwd.items()});env(path/'grants.env',connect)
    auth={'JWT_SECRET_KEY':secrets.token_hex(48),'AUTH_CRYPTO_KEY':secrets.token_hex(48)}
    env(path/'features.env',common|flags|{'OLLAMA_BASE_URL':'http://ollama:11434','AI_LLM_DIGEST':'','RAG_EMBEDDING_DIGEST':'','AUTH_TEST_EMAIL_ALLOWLIST':'','AUTH_TEST_POLICY_IDS':'','ADMIN_SCHEDULE_ACTOR_ID':'','RAG_REINDEX_MODEL_ID':'','EMERGENCY_SIGNING_KEY_ID':'','EMERGENCY_PUBLIC_KEY_B64':'','LIVE_REVIEWED_PROVIDERS':'','LIVE_MAPPING_PATH':'','LIVE_MAPPING_SHA256':''})
    for r in ROLES:
        values=common|{'DATABASE_URL':f'postgresql+psycopg://sky_{r}:{pwd[r]}@postgres:5432/skylibrary_stage'}
        if r!='owner':values|={'REDIS_URL':f'redis://:{redis}@redis:6379/1','CELERY_BROKER_URL':f'redis://:{redis}@redis:6379/0'}
        if r in ('api','ai','content','scheduler'):values|=auth
        if r=='api':values|={'SMTP_HOST':'','SMTP_PORT':'587','SMTP_USERNAME':'','SMTP_PASSWORD':'','SMTP_FROM':'','SMTP_TLS_MODE':'starttls','SMTP_TEST_RECIPIENT':'','MAP_SERVER_API_KEY':''}
        if r=='live':values|={k:'' for k in ('AED_API_KEY','SHELTER_API_KEY','DISASTER_API_KEY','AIRKOREA_API_KEY','AIRKOREA_STATION_API_KEY','AIRKOREA_ALERT_API_KEY')}
        env(path/('migrate.env' if r=='owner' else f'{r}.env'),values)
    private_file(path/'redis.conf',f'bind 0.0.0.0\nprotected-mode yes\nrequirepass {redis}\nsave ""\nappendonly no\nmaxmemory 256mb\nmaxmemory-policy noeviction\n',0o644)
    (path/'raw').mkdir(mode=0o700);(path/'processed').mkdir(mode=0o700);(path/'mapping').mkdir(mode=0o755)
    print('Created private staging configuration; configure raw/mapping permissions before starting.')

def cidr(value):
    n=ipaddress.ip_network(value,strict=True)
    if n.prefixlen==0 or n.is_multicast or n.is_unspecified:raise ValueError('restricted tester/admin CIDR required')
    return str(n)

def nginx_config(domain,bind,cert,key,testers,admins,port):
    if not re.fullmatch(r'(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}',domain):raise ValueError('real DNS hostname required')
    ip=ipaddress.ip_address(bind)
    if ip.is_unspecified or ip.is_multicast:raise ValueError('explicit bound address required')
    if not 1024<=port<=65535:raise ValueError('invalid backend port')
    for p in (cert,key):
        if not re.fullmatch(r'/[A-Za-z0-9_./-]+',str(p)) or not Path(p).is_file():raise ValueError('existing TLS file required')
    if not testers or not admins:raise ValueError('explicit tester and admin networks required')
    users='\n'.join(f'        allow {cidr(x)};' for x in testers+admins)
    operators='\n'.join(f'        allow {cidr(x)};' for x in admins)
    listen=f'[{ip}]' if ip.version==6 else str(ip)
    proxy='''        proxy_pass http://127.0.0.1:PORT;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_connect_timeout 2s;
        proxy_read_timeout 35s;
        proxy_send_timeout 10s;
        proxy_hide_header Cache-Control;
        add_header Cache-Control "no-store" always;
        add_header X-Content-Type-Options nosniff always;
        limit_req zone=sky_stage burst=20 nodelay;
        limit_req_status 429;
'''.replace('PORT',str(port))
    return f'''# Include inside host nginx http context. PRIVATE TEST ONLY.
limit_req_zone $binary_remote_addr zone=sky_stage:10m rate=10r/s;
server {{
    listen {listen}:443 ssl default_server;
    ssl_reject_handshake on;
}}
server {{
    listen {listen}:443 ssl;
    server_name {domain};
    ssl_certificate {cert};
    ssl_certificate_key {key};
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_tickets off;
    access_log off;
    error_log /var/log/nginx/skylibrary-stage-error.log crit;
    server_tokens off;
    client_max_body_size 128k;
    client_body_timeout 10s;
    if ($request_uri ~ "^[^?]*%") {{ return 400; }}
    if ($request_uri ~ "^[^?]*//") {{ return 400; }}
    # Regex takes priority over generic prefix. Encoded or rewritten URIs use nginx normalized path.
    location ~ ^/api/v1/(admin(/|$)|ready$) {{
{operators}
        deny all;
        client_max_body_size 28m;
{proxy}    }}
    location /api/v1/ {{
{users}
        deny all;
{proxy}    }}
    location / {{ return 404; }}
}}
'''

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('init');i.add_argument('path',type=Path);i.add_argument('--release',required=True);i.add_argument('--port',type=int,default=18000)
    n=sub.add_parser('nginx');n.add_argument('--domain',required=True);n.add_argument('--bind',required=True);n.add_argument('--cert',type=Path,required=True);n.add_argument('--key',type=Path,required=True);n.add_argument('--tester',action='append',required=True);n.add_argument('--admin',action='append',required=True);n.add_argument('--port',type=int,default=18000);n.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    try:
        if a.cmd=='init':init(a.path,a.release,a.port)
        else:private_file(a.output,nginx_config(a.domain,a.bind,a.cert,a.key,a.tester,a.admin,a.port),0o644);print('Private nginx configuration generated; run nginx -t before install/reload.')
    except (ValueError,OSError):p.exit(2,'Invalid configuration or existing path; no public deployment performed.\n')
if __name__=='__main__':main()
