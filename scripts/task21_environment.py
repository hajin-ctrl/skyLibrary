"""Private, read-only toolchain inventory. No account, key, deployment or release creation."""
import argparse, importlib.metadata as md, json, os, platform, re, shutil, subprocess, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def command(args):
    if not shutil.which(args[0]):return {'status':'MISSING'}
    try:
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=20)
        return {'status':'OK' if p.returncode==0 else 'FAILED','exit_code':p.returncode,'output':p.stdout[:3000]}
    except (OSError,subprocess.TimeoutExpired):return {'status':'FAILED_OR_TIMEOUT'}

def inventory():
    tools={x:bool(shutil.which(x)) for x in ('docker','psql','postgres','redis-server','ollama','gradle','sdkmanager','adb','apksigner','aapt2','java','kotlinc','nginx','gpg','pip-audit','trivy','bandit','syft')}
    java=command(['java','-version']);gradle=command(['gradle','--version'])
    roots=[Path(os.environ[k]) for k in ('ANDROID_HOME','ANDROID_SDK_ROOT') if os.environ.get(k)]
    sdk=[{'platform35':(p/'platforms/android-35/android.jar').is_file(),'build_tools35':(p/'build-tools/35.0.0').is_dir(),'adb':any((p/'platform-tools'/n).is_file() for n in ('adb','adb.exe'))} for p in roots]
    packages={}
    for n in ('PyJWT','cryptography','pypdf','fastapi','sqlalchemy','psycopg','pgvector','redis','celery','APScheduler','langgraph'):
        try:packages[n]=md.version(n)
        except md.PackageNotFoundError:packages[n]=None
    return {'scope':'local inventory only; present tools do not imply running services','platform':platform.system(),'python':platform.python_version(),'python312':sys.version_info[:2]==(3,12),'venv':sys.prefix!=sys.base_prefix,'java':java,'java17':bool(re.search(r'version "17(?:\.|\")',java.get('output',''))),'gradle':gradle,'gradle89':bool(re.search(r'^Gradle 8\.9\s*$',gradle.get('output',''),re.M)),'android_sdk':sdk,'tools':tools,'packages':packages,'docker_compose':command(['docker','compose','version']),'release_decision':'NO_GO','production_authorized':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);a=p.parse_args();result=json.dumps(inventory(),ensure_ascii=False,indent=2)
    if a.output:
        with a.output.open('x',encoding='utf-8') as f:f.write(result+'\n')
    else:print(result)
if __name__=='__main__':main()
