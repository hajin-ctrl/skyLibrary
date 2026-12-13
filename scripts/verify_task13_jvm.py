"""Run pure Kotlin cryptography/branch tests, NOT an Android/Room build."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
from hashlib import sha256
from uuid import uuid4
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from backend.app.emergency.bundles import b64,signing_bytes
from backend.contracts.models import OfflineManifest

def main():
    key=ec.generate_private_key(ec.SECP256R1());pin=b64(key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo));raw=b'{"synthetic":true}'
    t=datetime(2026,1,1,tzinfo=timezone.utc);m=OfflineManifest(bundle_id=uuid4(),bundle_no=2,schema_version=1,min_app_version=13,content_hash=sha256(raw).hexdigest(),signing_key_id='fixture',signature='pending',issued_at=t,expires_at=t+timedelta(hours=1))
    sig=b64(key.sign(signing_bytes(m),ec.ECDSA(hashes.SHA256())))
    root=Path(__file__).resolve().parents[1];d=root/'android/app/src/main/java/kr/skylibrary/app/emergency'
    with TemporaryDirectory() as tmp:
        jar=Path(tmp)/'test.jar';run(['kotlinc',str(d/'BundleCrypto.kt'),str(d/'ProtocolEngine.kt'),str(root/'android/verification/Task13Check.kt'),'-include-runtime','-d',str(jar)],check=True,timeout=120)
        run(['java','-jar',str(jar),pin,b64(raw),str(m.bundle_id),str(m.bundle_no),m.content_hash,sig,str(int(m.issued_at.timestamp())),str(int(m.expires_at.timestamp()))],check=True,timeout=30)
if __name__=='__main__':main()
