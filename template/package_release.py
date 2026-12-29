from pathlib import Path
import sys,subprocess,zipfile,shutil,tempfile
root=Path(__file__).resolve().parent
slug='character-3d-ref-pipeline'
def check(p):
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        assert not any('..' in Path(i).parts for i in z.namelist())
files=[p.relative_to(root) for p in root.rglob('*') if p.is_file() and '配布用' not in p.parts and p.suffix!='.zip' and '__pycache__' not in p.parts]
out=root/'配布用';out.mkdir(exist_ok=True)
archives=[]
for ai in ['Codex','Claude-Code','Antigravity']:
    archive=out/(ai+'_'+slug+'_v3.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as pack:
        for f in files:pack.write(root/f,slug+'/'+f.as_posix())
    check(archive)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(archive) as z:z.extractall(tmp)
        entry=Path(tmp)/slug
        assert all((entry/f).read_bytes()==(root/f).read_bytes() for f in files)
        subprocess.run([sys.executable,'-B','scripts/pipeline.py','init','../案件','--name','試験','--height','158','--only','外装'],cwd=entry,stdout=subprocess.DEVNULL,check=True)
        assert (entry.parent/'案件/決定稿/一覧.html').is_file()
    archives.append(archive)
web=out/'3Dキャラ資料作成テンプレート_v3_配布用.zip'
with zipfile.ZipFile(web,'w',zipfile.ZIP_DEFLATED) as z:
    for f in ['00_ここから開始.html','README.md','references/使い方.txt']:z.write(root/f,f)
    z.write(root/'汎用システムプロンプト.md','配布用/汎用システムプロンプト.md')
    for f in archives:z.write(f,'配布用/'+f.name)
check(web);print(web,web.stat().st_size)

