"""Kotlin PSI syntax parse only: no type resolution, Compose transform or Android compilation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
from shutil import which
from os import pathsep

def main():
    root=Path(__file__).resolve().parents[1]
    compiler=Path(which('kotlinc') or '').resolve().parent.parent/'lib'
    if not (compiler/'kotlin-compiler.jar').is_file():raise SystemExit('Kotlin compiler with PSI not available')
    sources=sorted((root/'android/app/src').rglob('*.kt'))
    with TemporaryDirectory() as tmp:
        jar=Path(tmp)/'syntax.jar'
        run(['kotlinc','-cp',str(compiler/'kotlin-compiler.jar'),str(root/'android/verification/Task15Syntax.kt'),'-d',str(jar)],check=True,timeout=120)
        run(['java','-cp',str(jar)+pathsep+str(compiler/'*'),'Task15SyntaxKt',*map(str,sources)],check=True,timeout=30)
if __name__=='__main__':main()
