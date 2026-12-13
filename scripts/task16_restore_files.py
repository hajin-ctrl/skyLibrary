"""Verify our archive structure/hash, extract regular files only, no links or path traversal."""
import hashlib,sys,tarfile
from pathlib import Path

def unpack(archive,dest,allowed):
    with tarfile.open(archive,'r:') as t:
        seen=set(); total=0
        for m in t:
            p=Path(m.name)
            if p.is_absolute() or '..' in p.parts or not p.parts or p.parts[0] not in allowed or m.name in seen or not (m.isfile() or m.isdir()):raise ValueError('unsafe archive')
            seen.add(m.name);total+=m.size
            if len(seen)>100000 or total>20*1024**3:raise ValueError('archive limit')
            target=dest/p
            if m.isdir():target.mkdir(parents=True,exist_ok=True);continue
            target.parent.mkdir(parents=True,exist_ok=True)
            with t.extractfile(m) as src,target.open('xb') as out:
                while chunk:=src.read(1024*1024):out.write(chunk)

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def verify(tmp):
    unpack(tmp/'archive.tar',tmp,{'db.dump','content.tar','SHA256SUMS'})
    expected={f'{digest(tmp/n)}  {n}' for n in ('db.dump','content.tar')}
    if set((tmp/'SHA256SUMS').read_text().splitlines())!=expected:raise ValueError('hash mismatch')
    unpack(tmp/'content.tar',tmp/'files',{'raw','mapping'})
    if not all((tmp/'files'/x).is_dir() for x in ('raw','mapping')):raise ValueError('missing content directory')
if __name__=='__main__':verify(Path(sys.argv[1]))
