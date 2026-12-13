"""Pure Kotlin/JVM checks, not an Android SDK build."""
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run

def main():
    root=Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as tmp:
        jar=Path(tmp)/'test.jar'
        run(['kotlinc',str(root/'android/app/src/main/java/kr/skylibrary/app/mobile/ContractRules.kt'),str(root/'android/verification/Task15Check.kt'),'-include-runtime','-d',str(jar)],check=True,timeout=120)
        run(['java','-jar',str(jar)],check=True,timeout=30)
if __name__=='__main__':main()
