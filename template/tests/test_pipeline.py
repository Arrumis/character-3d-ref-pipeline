from pathlib import Path
import unittest,sys,tempfile,shutil,json
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import pipeline as p
class Flow(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.r=Path(tmp.name)/'テスト';self.f=self.r/'設定.json'
  self.cmd('init','--name','確認 #1','--base','私服','--coat','コート','--height','158','--only')
 def cmd(self,op,*args):p.main([op,str(self.r),*args])
 def approve(self,keys):
  self.cmd('approve','--origin','推定','--note','合成試験',*[x for k in keys for x in ('--file',k)])
 def make(self,keys):
  for k in keys:
   f=self.r/'制作中'/k
   if k.endswith('.png'):
    im=Image.new('RGB',(832,1248),'white');ImageDraw.Draw(im).rectangle((250,32,550,1202),fill='#405060');im.save(f)
 def test_switch(self):
  s=p.read(self.f)
  self.assertEqual(len(p.tasks(s)),4)
  with self.assertRaises(ValueError):self.cmd('check')
  s['工程'].update(外装=True,発光=True,表情=True,犬耳=True)
  p.write(self.f,s);self.cmd('plan')
  keys=p.tasks(s);self.make(keys)
  with self.assertRaisesRegex(ValueError,'未承認'):self.cmd('check')
  self.approve(keys)
  extra=self.r/'制作中/01_私服/候補.png';extra.write_bytes(b'bad')
  for k in s['工程']:s['工程'][k]=False
  p.write(self.f,s);self.cmd('plan')
  self.cmd('publish','--version','v001')
  page=self.r/'決定稿/v001/一覧.html'
  h=page.read_text(encoding='utf8')
  self.assertEqual(h.count('<img loading='),4)
  for t in ('コート','発光','表情','犬耳','候補'):self.assertNotIn(t,h)
  self.assertTrue(extra.exists())
  with self.assertRaises(ValueError):self.cmd('publish','--version','v001')
  s['工程']['外装']=True;p.write(self.f,s);self.cmd('plan')
  for k in p.sequence(p.tasks(s)):
   if p.read(self.r/'制作進捗.json')['資料'][k].get('影響'):self.cmd('review','--file',k,'--verdict','keep','--note','照合して差異なし')
  self.cmd('publish','--version','v002')
  self.assertEqual((self.r/'決定稿/v002/一覧.html').read_text(encoding='utf8').count('<img loading='),8)
  self.assertEqual(page.read_text(encoding='utf8'),h)
  f=self.r/'制作中/01_私服/正面.png';im=Image.open(f);im.load();im.putpixel((300,400),(0,0,0));im.save(f)
  with self.assertRaisesRegex(ValueError,'再承認'):self.cmd('check')
 def test_invalid(self):
  s=p.read(self.f);s['工程']['寸法']=True;p.write(self.f,s);self.cmd('plan')
  with self.assertRaises(ValueError):self.approve(['03_設定データ/人体寸法.csv'])
  with self.assertRaises(ValueError):self.approve(['../別.png'])
  with self.assertRaises(ValueError):self.cmd('init','--name','別','--height','150')
  s['引き継ぎ']='{{未記入}}'
  with self.assertRaises(ValueError):p.tasks(s)
 def test_reference_height(self):
  s=p.read(self.f);k=next(iter(p.tasks(s)));f=self.r/'制作中'/k
  im=Image.new('RGB',(832,1248),'white');ImageDraw.Draw(im).rectangle((210,32,570,1202),fill='teal')
  im.putpixel((220,1204),(0,0,0));im.save(f);p.validate(f,s,k)
  ImageDraw.Draw(im).rectangle((210,1203,570,1206),fill='teal');im.save(f)
  with self.assertRaises(ValueError):p.validate(f,s,k)
 def test_full(self):
  s=p.read(self.f);s['工程']=dict.fromkeys(p.OPTIONS,True);s['工程']['動画']=False
  s['追加図']=['差分 #1'];s['カラーパレット']={'髪':'#8392AB'}
  p.write(self.f,s);self.cmd('plan');keys=p.tasks(s);self.make(keys)
  (self.r/'制作中/03_設定データ/人体寸法.csv').write_text('項目,cm,測り方,根拠\n身長,158,頭頂,指定\n肩幅,34,水平,推定\n',encoding='utf8')
  self.approve(keys);self.cmd('publish','--version','v001')
  self.assertEqual(len(p.read(self.r/'決定稿/v001/03_設定データ/採用資料.json')),len(keys))
if __name__=='__main__':unittest.main()


