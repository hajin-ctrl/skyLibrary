"""Read-only release readiness inventory. Never activates release or contacts services.
A local executable/present setting is not evidence of successful deployment.
"""
import argparse, csv, importlib.metadata as md, importlib.util, json, os, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=('docker','psql','postgres','redis-server','ollama','gradle','sdkmanager','adb','apksigner','aapt2','java','kotlinc','nginx','gpg','pip-audit','trivy','bandit','syft')
MODULES=('psycopg','pgvector','redis','celery','apscheduler','langgraph')
PINS={'PyJWT':'2.15.1','cryptography':'51.0.1','pypdf':'7.3.1'}

def inventory():
    def version(name):
        try:return md.version(name)
        except md.PackageNotFoundError:return None
    with (ROOT/'docs/REQUIREMENTS_MATRIX.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    counts={k:sum(r['코드 상태']==k for r in rows) for k in ('MISSING','PARTIAL','IMPLEMENTED','VERIFIED')}
    installed={k:version(k) for k in PINS}
    sdk=[]
    for env in ('ANDROID_HOME','ANDROID_SDK_ROOT'):
        value=os.environ.get(env)
        if value:sdk.append({'variable':env,'platform_35_present':(Path(value)/'platforms/android-35/android.jar').is_file()})
    return {'decision':'NO_GO','scope':'inventory only; no signed operational authorization, no network, no secret values',
      'python':sys.version.split()[0], 'tools':{k:bool(shutil.which(k)) for k in TOOLS},
      'modules':{k:importlib.util.find_spec(k) is not None for k in MODULES},'sdk':sdk,
      'candidate_pins':PINS,'installed':installed,'pin_match':installed==PINS,
      'requirement_count':len(rows),'status_counts':counts,
      'full_requirements_verified':sum(r['검증 상태']=='VERIFIED' for r in rows),
      'apk_files':sum(1 for p in (ROOT/'android').rglob('*.apk') if p.is_file()),
      'production_authorized':False,'release_variant_authorized':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inventory-only',action='store_true');a=p.parse_args();print(json.dumps(inventory(),ensure_ascii=False,indent=2));return 0 if a.inventory_only else 2
if __name__=='__main__':raise SystemExit(main())
