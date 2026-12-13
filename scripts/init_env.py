"""Create development .env without overwriting existing credentials."""
from pathlib import Path
import secrets
import os
ROOT = Path(__file__).resolve().parents[1]
def main():
    p = ROOT / '.env'
    if p.exists():
        print('.env already exists; not overwritten.')
        return
    replacements = {'POSTGRES_PASSWORD':secrets.token_hex(24), 'JWT_SECRET_KEY':secrets.token_hex(32), 'AUTH_CRYPTO_KEY':secrets.token_hex(32)}
    lines = (ROOT / '.env.example').read_text(encoding='utf-8').splitlines()
    out = [f'{line.split("=",1)[0]}={replacements[line.split("=",1)[0]]}' if line.split('=',1)[0] in replacements else line for line in lines]
    with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out)+'\n')
    p.chmod(0o600)
    print('Created local .env (development only).')
if __name__ == '__main__': main()
