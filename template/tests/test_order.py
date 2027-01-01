import sys,unittest,tempfile,zipfile
from pathlib import Path
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import pipeline as p

class Order(unittest.TestCase):
 def cmd(self,action,*args):
  p.main([action,str(self.r),*args])
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.r=Path(tmp.name)/'試験'
  self.cmd('init','--name','デモ','--height','158','--only')
  self.keys=self.state()['順序']
 def state(self):return p.read(self.r/'制作進捗.json')
 def offer(self,k,i):
  f=self.r/'参考資料'/('案%d.png'%i)
  im=Image.new('RGB',(832,1248),'white');ImageDraw.Draw(im).rectangle((150,32,520,1202),fill=(10*i,50,80));im.save(f)
  self.cmd('add','--file',k,'--src',str(f),'--origin','推定','--note','動作試験')
  return p.sha(f)
 def pick(self,k,i):
  self.cmd('approve','--file',k,'--number',str(i),'--note','テスト採用')
 def page(self):return (self.r/'決定稿/一覧.html').read_text(encoding='utf8')
 def test_order(self):
  self.assertEqual(self.page().count('class="placeholder"'),4)
  self.offer(self.keys[1],1);self.pick(self.keys[1],1)
  self.assertEqual(self.state()['次'],self.keys[0])
  s=p.read(self.r/'設定.json');s['工程']=dict.fromkeys(p.OPTIONS,True);p.write(self.r/'設定.json',s)
  self.cmd('plan')
  order=self.state()['順序']
  self.assertEqual([p.phase(k) for k in order],sorted(p.phase(k) for k in order))
  self.assertEqual(order[:3],[self.keys[0],'02_外装着用/正面.png',self.keys[1]])
  self.offer(self.keys[0],1);self.pick(self.keys[0],1)
  self.offer(self.keys[1],2);self.pick(self.keys[1],2)
  self.assertEqual(self.state()['次'],'02_外装着用/正面.png')
 def test_history(self):
  k=self.keys[0]
  hashes=[self.offer(k,i) for i in range(1,5)]
  self.assertIn('確認待ち',self.page())
  self.pick(k,4)
  self.assertEqual(len(list((self.r/'没').rglob('*.png'))),3)
  for key in self.keys[1:]:self.offer(key,1);self.pick(key,1)
  self.cmd('back','--file',k,'--steps','2')
  self.assertEqual(self.state()['資料'][k]['検討'],2)
  self.pick(k,2)
  self.assertEqual(p.sha(self.r/'決定稿/採用中'/k),hashes[1])
  self.assertEqual(self.page().count('class="placeholder"'),3)
  self.assertEqual(len(self.state()['履歴'][-1]['影響確認']),3)
  with self.assertRaises(ValueError):self.cmd('publish','--version','v001')
  self.cmd('review','--verdict','keep','--note','正面だけの変更')
  self.cmd('review','--verdict','redo','--note','丈変更')
  self.offer(self.keys[2],2);self.pick(self.keys[2],2)
  self.cmd('review','--verdict','keep','--note','変更なし')
  self.cmd('publish','--version','v001')
  with zipfile.ZipFile(self.r/'決定稿/v001.zip') as z:
   for path in ('引き継ぎ.md','一覧.html','03_設定データ/設定仕様.json'):
    text=z.read(path).decode('utf8')
    for phrase in ('正面を1位','左右の側面と背面を同率2位','その他の角度','すべて同率4位','ユーザーに確認'):
     self.assertIn(phrase,text,path)
   self.assertEqual(sum(k.endswith('.png') for k in z.namelist()),4)
   self.assertFalse(any('没/' in k for k in z.namelist()))
  self.assertEqual(len(list((self.r/'没').rglob('*.png'))),4)

