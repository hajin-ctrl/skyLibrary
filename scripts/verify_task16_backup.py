"""Actual GPG encryption/decryption and archive validation; synthetic files, no database dump."""
import os,subprocess,tarfile,tempfile,json
from pathlib import Path
from scripts.task16_restore_files import digest,verify

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);home=root/'gnupg';home.mkdir(mode=0o700)
        def gpg(*args,**kwargs):return subprocess.run(['gpg','--homedir',str(home),'--batch',*args],check=True,stderr=subprocess.DEVNULL,**kwargs)
        gpg('--pinentry-mode','loopback','--passphrase','','--quick-generate-key','SkyLibrary synthetic backup <fixture@example.invalid>','rsa2048','encr','1d',stdout=subprocess.DEVNULL)
        out=gpg('--with-colons','--list-keys',capture_output=False,stdout=subprocess.PIPE).stdout.decode()
        fp=next(x.split(':')[9] for x in out.splitlines() if x.startswith('fpr:'))
        a=root/'input';a.mkdir();(a/'raw').mkdir();(a/'mapping').mkdir();(a/'raw'/'test.txt').write_text('synthetic fixture only');(a/'db.dump').write_bytes(b'not an actual database dump')
        with tarfile.open(a/'content.tar','w') as t:
            for name in ('raw','mapping'):t.add(a/name,arcname=name)
        (a/'SHA256SUMS').write_text(''.join(f'{digest(a/n)}  {n}\n' for n in ('db.dump','content.tar')))
        with tarfile.open(root/'plain.tar','w') as t:
            for n in ('db.dump','content.tar','SHA256SUMS'):t.add(a/n,arcname=n)
        gpg('--trust-model','always','--recipient',fp,'--output',str(root/'archive.gpg'),'--encrypt',str(root/'plain.tar'))
        assert b'synthetic fixture only' not in (root/'archive.gpg').read_bytes()
        b=root/'restored';b.mkdir()
        with (b/'archive.tar').open('wb') as f:gpg('--decrypt',str(root/'archive.gpg'),stdout=f)
        verify(b);assert (b/'files/raw/test.txt').read_text()=='synthetic fixture only'
        print(json.dumps({'gpg_encrypt_decrypt':True,'archive_sha256_verified':True,'safe_file_extraction':True,'postgres_dump_restore_tested':False}))
if __name__=='__main__':main()
