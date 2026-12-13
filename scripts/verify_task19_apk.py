"""Offline read-only verification of a REAL externally supplied release candidate.
No signing, registration, install, network, or authority to turn on production.
Run on a trusted isolated build host, against an immutable artifact.
"""
import argparse, hashlib, json, re, shutil, subprocess
from pathlib import Path

class VerificationError(Exception): pass

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def validate_outputs(sign, badging, code, name, cert):
    certs=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})\s*$',sign,re.M)
    package=re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'",badging,re.M)
    if len(certs)!=1 or certs[0].lower()!=cert.lower(): raise VerificationError('signer mismatch')
    if not re.search(r'^Verified using v[23] scheme .*: true\s*$',sign,re.M): raise VerificationError('v2/v3 signature required')
    if not package or package.groups()!=('kr.skylibrary.app',str(code),name): raise VerificationError('package or version mismatch')
    if 'application-debuggable' in badging or 'android.permission.CALL_PHONE' in badging: raise VerificationError('debuggable or prohibited call permission')

def verify(path, *, expected_sha, cert, code, name):
    if not re.fullmatch('[0-9a-fA-F]{64}',expected_sha) or not re.fullmatch('[0-9a-fA-F]{64}',cert) or code<1 or not name: raise VerificationError('invalid independently supplied expectations')
    if path.is_symlink() or not path.is_file() or path.suffix!='.apk' or not 0<path.stat().st_size<=150_000_000: raise VerificationError('real bounded APK file required')
    signer=shutil.which('apksigner'); aapt=shutil.which('aapt2')
    if not signer or not aapt: raise VerificationError('official Android build tools not available')
    actual=sha(path)
    if actual!=expected_sha.lower(): raise VerificationError('file digest mismatch')
    sign=subprocess.run([signer,'verify','--verbose','--print-certs',str(path.resolve())],capture_output=True,text=True,check=True,timeout=60).stdout
    badging=subprocess.run([aapt,'dump','badging',str(path.resolve())],capture_output=True,text=True,check=True,timeout=60).stdout
    validate_outputs(sign,badging,code,name,cert)
    if sha(path)!=actual: raise VerificationError('artifact changed during verification')
    return {'artifact_signature_and_metadata':'PASS','sha256':actual,'certificate_sha256':cert.lower(),'package':'kr.skylibrary.app','version_code':code,'version_name':name,'release_decision':'NO_GO','scope':'offline artifact inspection only; not deployment authorization'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('apk',type=Path);p.add_argument('--sha256',required=True);p.add_argument('--certificate-sha256',required=True);p.add_argument('--version-code',required=True,type=int);p.add_argument('--version-name',required=True);a=p.parse_args()
    try: result=verify(a.apk,expected_sha=a.sha256,cert=a.certificate_sha256,code=a.version_code,name=a.version_name)
    except (VerificationError,OSError,subprocess.SubprocessError) as e:
        print(json.dumps({'artifact_signature_and_metadata':'FAIL_OR_BLOCKED','reason':str(e) if isinstance(e,VerificationError) else type(e).__name__,'release_decision':'NO_GO'}));return 2
    print(json.dumps(result));return 0

if __name__=='__main__':raise SystemExit(main())
