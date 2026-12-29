import tempfile,unittest
from pathlib import Path
from PIL import Image,ImageDraw
from escriba.r21_mining import MiningStore,sha256
class Folios(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.s=MiningStore(self.p/'store');self.s.configure_book('Livro de atas sem margem',100,200,298,'folios')
 def tearDown(self):self.t.cleanup()
 def fake(self,index,source='1 a 13.png'):
  p=self.p/source
  if not p.exists():Image.new('RGB',(80,110),(90+index,200,220)).save(p)
  sid=self.s.source(p);im=Image.new('RGB',(100,140),(90+index,140,220));ImageDraw.Draw(im).text((5,5),str(index),fill='black');cid,_=self.s.add(sid,index,im,[0,0,100,140],'fixture');return sid,cid
 def test_mapping(self):
  self.assertEqual(self.s.face_id(15,'frente'),29);self.assertEqual(self.s.face_id(15,'verso'),30);self.assertEqual(self.s.face_id(100,'verso'),200)
 def test_review_and_independent_quality(self):
  a,c=self.fake(1);e=self.s.review_face(c,'correct',15,'verso',[0,0,.5,.5]);self.assertEqual(e['label'],30);self.assertIsNone(e['printed_number']);self.assertFalse((self.s.root/'ml-folios').exists());self.s.quality_review(c,'nitida');self.assertEqual(self.s.accounting()['confirmed_numbers'],[30]);self.assertEqual(self.s.state['candidates'][c]['capture_quality'],'nitida');self.s.quality_review(c,'recapturar');self.assertEqual(self.s.accounting()['confirmed_numbers'],[30])
 def test_front_label(self):
  a,c=self.fake(2);e=self.s.review_face(c,'correct',15,'frente');self.assertEqual(e['printed_number'],15);self.assertEqual(e['label'],29)
 def test_range_and_source_isolation(self):
  a,c=self.fake(3);b,d=self.fake(4,'14 a 26.png');self.assertEqual(self.s.source_range_hint(a),(1,13));self.assertEqual(self.s.source_range_hint(b),(14,26));self.s.set_source_range(a,1,13,'frente','verso',26,True);self.s.review_face(c,'correct',1,'frente');self.s.review_face(d,'correct',2,'frente');z=self.s.source_report(a);self.assertEqual(z['confirmed'],1);self.assertEqual(z['missing_count'],25);self.assertTrue(z['needs_reanalysis']);self.assertTrue(z['automatic_retry_justified']);self.assertEqual(z['candidates'],1);self.assertEqual(self.s.source_report(b)['candidates'],1)
 def test_unknown_visibility(self):
  a,c=self.fake(5);self.s.set_source_range(a,1,13,'frente','verso',26,False);self.assertFalse(self.s.source_report(a)['needs_reanalysis']);self.assertFalse(self.s.source_report(a)['automatic_retry_justified'])
 def test_range_persist_and_validate(self):
  a,c=self.fake(6);self.s.set_source_range(a,1,13,'verso','frente',24,True);s=MiningStore(self.s.root);self.assertEqual(s.book_config()['kind'],'Livro de atas sem margem');self.assertEqual(s.source_report(a)['range']['first'],2);self.assertEqual(s.source_report(a)['range']['last'],25)
  with self.assertRaises(ValueError):s.set_source_range(a,13,1,'verso','frente',1,True)
  with self.assertRaises(ValueError):s.set_source_range(a,1,2,'frente','verso',5,True)
 def test_no_ocr_auto_confirm_in_folio(self):
  a,c=self.fake(7);self.s.state['candidates'][c]['ocr']['value']=7
  with self.assertRaises(ValueError):self.s.review(c,'confirm')
  with self.assertRaises(ValueError):self.s.review_face(c,'confirm',7,'Escolher lado')
 def test_preserve_original(self):
  a,c=self.fake(8);f=self.s.verify_source(a);h=sha256(f);self.s.review_face(c,'confirm',15,'frente');self.s.quality_review(c,'nitida');self.assertEqual(sha256(f),h)
  with self.assertRaises(ValueError):self.s.configure_book('outro',10,200,298,'folios')
 def test_legacy_confirmation_not_reinterpreted(self):
  self.s.configure_book('paginado',100,200,298,'faces');a,c=self.fake(9);old=self.s.review(c,'correct',15);self.assertEqual(self.s.accounting()['confirmed_numbers'],[15])
  self.s.configure_book('Livro de atas sem margem',100,200,298,'folios');self.assertEqual(self.s.accounting()['confirmed_unique'],0);self.assertTrue(self.s.state['candidates'][c]['identity_needs_review']);self.assertEqual(self.s.state['feedback'][0]['id'],old['id'])
  self.s.review_face(c,'correct',15,'frente');self.assertEqual(self.s.accounting()['confirmed_numbers'],[29]);self.assertEqual(len(self.s.state['feedback']),2)
if __name__=='__main__':unittest.main(verbosity=2)
