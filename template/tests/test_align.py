import tempfile, unittest, sys, shutil
from pathlib import Path
from PIL import Image,ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import align_and_compose as a

class Alignment(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d=Path(self.tmp.name)
        self.im=Image.new('RGB',(832,1248),'white')
        self.draw=ImageDraw.Draw(self.im)
        self.draw.rectangle((300,32,531,1202),fill='black')
        self.draw.point((1,0),'black')
        self.draw.point((830,1247),'black')
        self.src=self.d/'正面.png'
        self.im.save(self.src)
        self.out=self.d/'out.png'

    def test_noise_and_protection(self):
        before=self.src.read_bytes()
        self.assertEqual(a.align_single(self.src,self.out),1)
        self.assertEqual(a.bounds(a.read_image(self.out)),(300,32,531,1202))
        for p in [self.out,self.src]:
            with self.assertRaises(FileExistsError):
                a.align_single(self.src,p)
        self.assertEqual(self.src.read_bytes(),before)

    def test_manual_and_clipping(self):
        self.draw.rectangle((399,4,414,60),fill='blue')
        self.im.save(self.src)
        self.assertEqual(a.align_single(self.src,self.out,src_top=32,src_bottom=1202),1)
        self.assertEqual(a.bounds(a.read_image(self.out))[1],4)
        with self.assertRaises(ValueError):
            a.align_single(self.src,self.d/'x.png',src_top=120,src_bottom=1202)
        self.draw.rectangle((0,200,831,300),fill='red')
        self.im.crop((0,190,832,320)).save(self.src)
        with self.assertRaises(ValueError):
            a.align_single(self.src,self.d/'x.png')
        self.assertFalse((self.d/'x.png').exists())

    def test_sheets(self):
        with self.assertRaises(FileNotFoundError):
            a.compose_master(self.d,None,self.out,'title','A','B')
        self.assertFalse(self.out.exists())
        for fn in ['右側面.png','左側面.png','背面.png']:
            shutil.copyfile(self.src,self.d/fn)
        a.compose_master(self.d,None,self.out,'title','A','B',158)
        with Image.open(self.out) as img:
            self.assertEqual(img.getpixel((111,176+32)),(232,238,245))
            self.assertEqual(img.size,(3664,1484))
        a.compose_master(self.d,self.d,self.d/'double.png','title','A','B')
        a.compose_strip5([self.src]*5,self.d/'strip.png','strip')
        a.format_overhead(self.src,self.d/'top.png','top')
        self.im.resize((100,100)).save(self.src)
        with self.assertRaises(ValueError):
            a.compose_master(self.d,None,self.d/'invalid.png','title','A','B')

if __name__=='__main__':
    unittest.main()
