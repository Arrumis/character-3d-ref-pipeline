"""AIが実行する依存確認。--install は専用仮想環境だけに導入。"""
import argparse,subprocess,sys,os,venv
from pathlib import Path
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--install',action='store_true')
    a=parser.parse_args()
    if sys.version_info<(3,10):raise SystemExit('Python 3.10以上が必要です')
    path=Path(__file__).resolve().parents[1]
    folder=Path.home()/'.character-ref-tools'/('v3-py%d%d'%sys.version_info[:2])
    python=folder/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    def ready(exe):
        return subprocess.run([str(exe),'-I','-B','-c','import PIL,numpy;from PIL import Image,ImageDraw,ImageOps'],capture_output=True).returncode==0
    if ready(sys.executable):print(sys.executable);return
    if python.exists() and ready(python):print(python);return
    if not a.install:raise SystemExit('Pillow または NumPy が不足しています')
    if not python.exists():venv.EnvBuilder(with_pip=True).create(folder)
    subprocess.run([str(python),'-I','-m','pip','install','--only-binary=:all:','Pillow>=10','numpy>=1.24'],check=True)
    if not ready(python):raise SystemExit('依存関係を再確認してください')
    print(python)
if __name__=='__main__':main()

