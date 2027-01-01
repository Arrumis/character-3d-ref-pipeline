"""3Dキャラクター資料作成 v3。Python 3.10+"""
import argparse, csv, hashlib, json, re, shutil, sys, tempfile
from pathlib import Path
from urllib.parse import unquote
from html.parser import HTMLParser
from PIL import Image
from align_and_compose import bounds
from gallery import render
from order import sequence,phase,STAGES
from progress import run

ROOT=Path(__file__).resolve().parents[1]
OPTIONS="外装 寸法 隠れ部位 顔 表情 髪 頭部装飾 犬耳 衣装 小物 手指 靴底 質感 発光 可動区分 マスター スケール ターンテーブル 動画".split()
DEFAULT="寸法 隠れ部位 顔 表情 髪 衣装 手指 靴底 質感 可動区分 マスター スケール".split()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def safe(s):
    require(isinstance(s,str) and 0<len(s)<=60 and not re.search(r'[<>:"/\\|?*\x00-\x1f]',s) and s.strip(' .')==s and not re.match(r'(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)',s),'名前を確認してください '+str(s))
    return s
def inside(root,rel):
    p=root/rel
    require(not Path(rel).is_absolute() and '..' not in Path(rel).parts and p.resolve()==p,'リンクまたは範囲外 '+str(rel))
    return p
def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,obj):
    text=json.dumps(obj,ensure_ascii=False,indent=2)
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=p.parent,delete=False) as f:
        f.write(text)
    Path(f.name).replace(p)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def checkspec(s):
    for k in ['キャラクター','基本衣装名','外装名']:safe(s[k])
    require(set(s['工程'])==set(OPTIONS) and all(type(v)==bool for v in s['工程'].values()),'工程は全キーを残し true / false で指定')
    top,foot=s['基準線_y']
    require(0<top<foot<1247 and s['上端の定義'] in ('全体','人体頭頂'),'基準線または上端の定義が不正')
    h=s['基準身長_cm']
    require(type(h) in (float,int) and 0<h<10000,'身長は正の数値')
    require(not re.search(r'\{\{[^{}]*\}\}|未記入|要記入',json.dumps(s,ensure_ascii=False)),'未記入の設定あり')
    for val in s.get('カラーパレット',{}).values():
        code=val['hex'] if isinstance(val,dict) else val
        require(re.fullmatch('#[0-9A-Fa-f]{6}',code),'色は #RRGGBB')
def tasks(s):
    checkspec(s)
    on=s['工程'];base=s['基本衣装名'];coat=s['外装名'];r={}
    def add(section,title,check,ext='png',stem=None):
        key=section+'/'+(stem or title)+'.'+ext
        r[key]=(section,title,check)
    dirs=['01_'+base]+(['02_'+coat] if on['外装'] else [])
    views=['正面','右側面','左側面','背面']
    for d in dirs:
        for v in views:add(d,v,'本人の左右と視点を明記。832×1248、基準の上端と足底の差は各1px以内。輪郭の欠け・裾・左右差を照合。')
    if on['マスター']:add('00_全体','マスター設定シート','4方向を規定順で並べ、段の間で縮尺・顔・服の高さを比較。')
    if on['寸法']:add('03_設定データ','人体寸法','身長、幅や長さをcmで記入。測り方と出典を明記。','csv')
    if on['スケール']:add('04_ターンテーブル用素材',format(s['基準身長_cm'],'g')+'cmスケール図','足底0、基準身長の上端、頭飾りを含めるかを確認。')
    for d in dirs+['03_頭部']:
        if on['ターンテーブル']:
            for v in views:add('04_ターンテーブル用素材',d+'・'+v,'首の境界で分け、反対側の部位の消し残しを拡大確認。',stem=d+'/'+v)
        if on['動画']:add('04_ターンテーブル用素材',d+'・一周動画','一周再生し、台座、接続ダボ、余分な光沢を設定に入れない。','mp4')
    hidden='05_隠れ部位確認'
    if on['隠れ部位']:
        for d in dirs:add(hidden,d+'・背面','頭部全体を省き、背中の線の連続性を確認。')
        for t in ['腕なし側面','半回転5面']:add(hidden,t,'脇から腰のつながりを比較。5方向は正面から45度刻み。')
    if on['髪']:
        add(hidden,'頭頂と斜め上・装飾なし','つむじ、分け目、襟足の接続を確認。')
        add('09_髪の構造','毛束・生え際・重なり','根元から毛先の流れと長さ、前後の層、断面を記す。')
        if on['顔']:add(hidden,'髪なし顔正面','顔の幅、耳、額が正面画と一致。')
    if on['頭部装飾']:add(hidden,'頭頂と斜め上・装飾あり','取付部、厚み、左右の位置を比較。')
    if on['犬耳']:add('07_衣装と小物三面図','犬耳の構造','根元、内側と外側、傾き、頭部との境界を確認。')
    if on['顔']:add('06_顔と表情','顔正面','正面マスターと目・眉・輪郭を比較。')
    if on['表情']:
        for t in ['感情6種','実用6種','母音と閉じ口','まばたき']:add('06_顔と表情',t,'同一人物のまま変化。母音はあいうえお、閉眼は開・半・閉を確認。')
    for opt,title,check in [
        ('衣装','衣装三面図と断面','襟、袖、留め具、内外の重なりと着脱順を明記。'),
        ('小物','小物三面図','表裏・厚さ・取付位置・見えない方向を記す。'),
        ('手指','手指と爪','甲、手のひら、側面、指先、爪と袖口を確認。'),
        ('靴底','靴と靴底','側面、かかと、底の模様と厚みを確認。')]:
        if on[opt]:add('07_衣装と小物三面図',title,check)
    if on['質感']:add('08_質感と発光指定','色と素材','採色元、HEX、つやと透明度を確認。')
    if on['発光']:add('08_質感と発光指定','発光マップ','暗色背景。通常発光、微発光、非発光を区別。')
    if on['可動区分']:add('10_動きの指定','固定部と揺れる部分','静止画に固定範囲、動く部分、方向と可動の限度を記入。')
    extra=s.get('追加図',[])
    require(isinstance(extra,list) and len(set(safe(x).casefold() for x in extra))==len(extra),'追加図の名前を確認してください')
    for x in extra:
        add('11_個別資料',safe(x),'原画との一致、裏側の推定箇所を確認。')
    return dict(sorted(r.items(),key=lambda pair:pair[1][0][:2]))
def plan(root,s):
    r=tasks(s);out=inside(root,'制作中')
    lines=['# '+s['キャラクター']+'　制作・検品リスト','', '設定から自動生成。チェック結果は承認台帳に記録します。','']
    for key in sequence(r):
        hint=r[key][2]
        p=inside(out,key);p.parent.mkdir(parents=True,exist_ok=True)
        if key.endswith('.csv') and not p.exists():
            body=(ROOT/'resources/人体寸法.csv').read_text(encoding='utf-8-sig').replace('身長,,','身長,'+format(s['基準身長_cm'],'g')+',')
            p.write_text(body,encoding='utf-8-sig')
        lines.append('- [ ] '+key+'　'+hint)
    if s['上端の定義']=='人体頭頂':lines.append('装飾を除く頭頂線は各方向を目視して承認する。自動検査は足底と外周のみ。')
    text='\n'.join(lines)+'\n'
    inside(root,'作業リスト.md').write_text(text,encoding='utf8')
    print('有効な資料',len(r),'件。作業リスト.md を確認してください。')
def validate(p,s,key):
    require(p.is_file() and p.stat().st_size>0,'ファイル不足')
    if key.endswith('.png'):
        with Image.open(p) as im:
            require(im.format=='PNG','PNG形式が必要')
            im.load()
            if key.startswith(('01_','02_')):
                require(im.size==(832,1248),'4面図の規格は832×1248')
                require(im.mode=='RGB','RGB画像が必要')
                x0,y0,x1,y1=bounds(im)
                require(x0>0 and x1<831 and y0>0 and y1<1247,'輪郭が端に接触')
                top,foot=s['基準線_y']
                # Keep the original silhouette, ignore isolated pixels just below the soles.
                import numpy as np
                lines=(np.asarray(im).min(axis=2)<245).sum(axis=1)
                soles=np.flatnonzero(lines[:y1+1]>=5)
                require(len(soles)>0 and abs(int(soles[-1])-foot)<=1 and y1-soles[-1]<=2,'足底の高さを確認')
                if s['上端の定義']=='全体':
                    require(abs(y0-top)<=1,'全体上端を確認')
                else:
                    require(y0<=top+1,'頭頂の位置を確認')
    elif key.endswith('.csv'):
        with p.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
        require(len(rows)>=2 and rows[0]['項目']=='身長' and float(rows[0]['cm'])==s['基準身長_cm'],'身長と他の寸法を記入')
        for x in rows:
            require(0<float(x['cm'])<10000 and all(x[k].strip() for k in ('項目','測り方','根拠')),'寸法の未記入')
    else:
        with p.open('rb') as f:require(f.read(12)[4:8]==b'ftyp','MP4のヘッダ不正')


class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.urls=[];self.ids=set()
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k=='id':self.ids.add(v)
            if k in ('src','href') and v:self.urls.append(v)
def verify_links(path):
    parser=Links();parser.feed(path.read_text(encoding='utf8'))
    for url in parser.urls:
        require(url[1:] in parser.ids if url.startswith('#') else inside(path.parent,unquote(url)).is_file(),'リンク切れ '+url)
    return len(parser.urls)
VIEW_PRIORITY = '原画どうしで同じ箇所の描写が食い違う場合は、正面を1位、左右の側面と背面を同率2位、その他の角度（斜め45度・斜め上・真上など）をすべて同率4位とします。上位の原画で見えない部分は、その部分が見える原画の中で最も順位の高いものを使います。同順位で判断がつかない場合は、違いを示してユーザーに確認します。'

def publish(root,s,entries,version):
    require(re.fullmatch('v[0-9]{3,6}',version),'版は v001 形式')
    out=inside(root,'決定稿/'+version)
    require(not out.exists() and not out.with_suffix('.zip').exists(),'その版は発行済みです。別の版番号を指定してください')
    out.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/'output';stage.mkdir()
        items=[];sources={};guide=['# '+s['キャラクター']+'　'+version,'','## 3Dモデル制作時の原画の優先順位','',VIEW_PRIORITY,'','## 資料の見方','','正面と寸法、顔と髪、衣装と細部、色と質感の順に、有効な資料だけ参照してください。推定部分の由来は承認後も出典に残しています。']
        if s['工程']['動画']:guide.append('映像の台座、接続穴、余分な光沢は採用せず、静止画を優先します。')
        guide.extend(['',s.get('引き継ぎ',''),''])
        from urllib.parse import quote
        for k,(section,title,hint) in tasks(s).items():
            dst=inside(stage,k);dst.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(inside(root,entries[k]['場所']),dst)
            rec=entries[k]
            require(sha(dst)==rec['SHA256'],'検品後の変更 '+k)
            sources[k]={field:value for field,value in rec.items() if field not in ('場所','作業元')}
            items.append(dict(section=section,title=title,path=k,origin=rec['出典']+'・承認済み'))
            guide.append('- ['+title+']('+quote(k)+')　'+rec['出典']+'／'+rec['根拠'])
        spec=dict(s,版=version,原画の優先順位=VIEW_PRIORITY)
        if not s['工程']['外装']:spec.pop('外装名',None)
        spec['工程']=[k for k,v in s['工程'].items() if v]
        (stage/'03_設定データ').mkdir(exist_ok=True)
        write(stage/'03_設定データ/設定仕様.json',spec)
        write(stage/'03_設定データ/採用資料.json',sources)
        (stage/'引き継ぎ.md').write_text('\n'.join(guide),encoding='utf8')
        for f in ['引き継ぎ.md','03_設定データ/設定仕様.json','03_設定データ/採用資料.json']:
            items.append(dict(section='引き継ぎ',title=Path(f).stem,path=f,origin='自動作成'))
        page=stage/'一覧.html';page.write_text(render(spec,items),encoding='utf8')
        n=verify_links(page)
        require(n>=len(items),'一覧の項目が不足')
        stage.rename(out)
    import zipfile
    package=out.with_suffix('.zip')
    with zipfile.ZipFile(package,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for f in out.rglob('*'):
            if f.is_file():z.write(f,f.relative_to(out))
    with zipfile.ZipFile(package) as z:require(z.testzip() is None,'ZIP検査失敗')
    print(out/'一覧.html',n,'リンク検査済み',package)
def main(argv=None):
    p=argparse.ArgumentParser(description='資料作成 v3')
    p.add_argument('action',choices=['init','plan','approve','check','publish','add','status','back','reject','review'])
    p.add_argument('folder',type=Path)
    p.add_argument('--config',type=Path)
    p.add_argument('--name');p.add_argument('--height',type=float)
    p.add_argument('--only',nargs='*',choices=OPTIONS)
    p.add_argument('--base',default='ベース衣装');p.add_argument('--coat',default='外装着用')
    p.add_argument('--file',action='append');p.add_argument('--origin',choices=['原画','推定','原画と推定の混在','実測','指定'])
    p.add_argument('--note');p.add_argument('--version')
    p.add_argument('--number',type=int);p.add_argument('--steps',type=int,default=1)
    p.add_argument('--src',type=Path);p.add_argument('--verdict',choices=['keep','redo'])
    a=p.parse_args(argv);root=a.folder.resolve()
    specfile=inside(root,'設定.json');db=inside(root,'承認台帳.json')
    if a.action=='init':
        require(a.config or (a.name and a.height),'--name と --height が必要')
        require(not root.exists(),'新しいフォルダ名を指定してください')
        s=read(ROOT/'resources/設定ひな形.json')
        s.update(キャラクター=a.name,基準身長_cm=a.height,基本衣装名=a.base,外装名=a.coat)
        s['工程']={k:k in (DEFAULT if a.only is None else a.only) for k in OPTIONS}
        if a.config:
            require(a.only is None and a.name is None and a.height is None,'--config は単独指定してください')
            s=read(a.config)
        tasks(s);root.mkdir(parents=True)
        for sub in ('制作中','参考資料','過去の版','決定稿','没'):(root/sub).mkdir()
        write(specfile,s)
    else:
        require(inside(root,'制作進捗.json').is_file(),'未初期化。init で新規案件を作成してください')
        s=read(specfile)
    if a.action in ('init','plan'):plan(root,s)
    return run((tasks,inside,require,sha,read,write,validate,verify_links,publish),root,s,a)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError) as e:sys.exit('要確認　'+str(e))

