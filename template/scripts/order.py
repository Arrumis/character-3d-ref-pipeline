"""制作順の唯一の基準。フォルダ名の辞書順では並べない。"""
from pathlib import Path
import json

INTRO='正面の絵が決まったら、ここに並んだ資料をそろえていきましょう。順番は目安です。描きたい絵から始めてもかまいません。'
STAGES=[
 ('正面原画の確定', 'まずは正面の絵で、顔立ち、頭身、服の丈、左右の飾りを決めておくと、横や後ろを描くときに迷いません。'),
 ('4面図と整列', '基本衣装の右側面、左側面、背面を1枚ずつ描きます。上着を着た絵も同じ順で描くと、体の幅や服の丈を見比べやすくなります。'),
 ('寸法と隠れ部位', '4方向の絵で高さと左右を見比べます。髪や腕に隠れたところを想像で補ったら、どこを補ったか書き添えておきましょう。'),
 ('顔と表情', '笑った顔も驚いた顔も同じ人に見えるように、まずは基準になる顔を原画と見比べます。'),
 ('衣装・細部', '服をどこで留めるか、どの布が上に重なるかを決めておくと、素材や動きを指定しやすくなります。'),
 ('質感と可動区分', 'どこで素材が切り替わるかを決めたら、色や動きを指定します。回転用の絵を作る前に、向きによって色が違うところがあれば直します。'),
 ('回転用素材と身長図', '決定した絵を並べて、首の切り分け位置と絵の大きさがそろっているか見ておきましょう。'),
 ('一周動画', '静止画を見比べてから動画を作ります。動画にだけ現れた形は設定に加えません。'),
 ('最終照合と引き継ぎ', '選んだ資料がそろったら、変更したところをもう一度見比べて、決定稿をまとめます。')]
def phase(key):
    prefix=key[:2]
    if prefix in ('01','02'):return 0 if key.endswith('/正面.png') else 1
    if prefix=='04':return 7 if key.endswith('.mp4') else 6
    return {'00':1,'03':2,'05':2,'09':2,'06':3,'07':4,'11':4,'08':5,'10':5}[prefix]
def sortkey(key):
    p=phase(key)
    priority={'01':0,'02':1,'00':2,'03':0,'05':1,'09':2,'07':0,'11':1,'08':0,'10':1}
    return (p,priority.get(key[:2],0),int(key.endswith('スケール図.png')))
def sequence(rows):
    return sorted(rows,key=sortkey)
def describe(keys):
    lines=['# おすすめの制作順',INTRO,'']
    last=-1
    for i,k in enumerate(keys,1):
        p=phase(k)
        if last!=p:
            lines+=['',f'## {p}　{STAGES[p][0]}',STAGES[p][1],'']
            last=p
        lines.append(f'{i}. '+k)
    lines+=['','## 8　'+STAGES[8][0],STAGES[8][1]]
    return '\n'.join(lines)
def generate():
    from pipeline import tasks,OPTIONS,read,ROOT
    s=read(ROOT/'resources/設定ひな形.json')
    s.update(基本衣装名='__BASE__',外装名='__COAT__',基準身長_cm=9321,工程=dict.fromkeys(OPTIONS,True))
    off={o:tasks(dict(s,工程={**s['工程'],o:False})) for o in OPTIONS}
    data=[[phase(k),k,[o for o,t in off.items() if k not in t]] for k in sequence(tasks(s))]
    js='window.projectOrder=function(s){\nconst stages='+json.dumps(STAGES,ensure_ascii=False)+',data='+json.dumps(data,ensure_ascii=False)+';\n'+r"""
const out=['# おすすめの制作順','正面の絵が決まったら、ここに並んだ資料をそろえていきましょう。順番は目安です。描きたい絵から始めてもかまいません。',''];
let n=0;
for(let i=0;i<=8;i++){
 const files=data.filter(([p,k,deps])=>p===i&&deps.every(d=>s.工程[d])).map(([p,k])=>k.replace(/__BASE__|__COAT__|9321/g,x=>({__BASE__:s.基本衣装名,__COAT__:s.外装名,9321:s.基準身長_cm})[x]));
 if(i===4)for(const name of s.追加図||[])files.push('11_個別資料/'+name+'.png');
 if(!files.length&&i!==8)continue;
 out.push('','## '+i+'　'+stages[i][0],stages[i][1]);
 if(files.length)out.push('');
 for(const k of files)out.push((++n)+'. '+k);
}
return out.join('\n');
};"""
    (ROOT/'scripts/order.js').write_text(js,encoding='utf8')
if __name__=='__main__':generate()

