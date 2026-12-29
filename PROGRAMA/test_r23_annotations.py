import tempfile,unittest,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
from escriba.r21_mining import MiningStore,sha256
from escriba.r23_annotations import normalize,similar_examples
class R23(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.s=MiningStore(self.p/'store');self.s.configure_book('Livro de atas sem margem',100,200,298,'folios',title='Caderno de teste');self.s.set_special_surfaces()
 def tearDown(self):self.t.cleanup()
 def add(self,i,source=0):
  f=self.p/f'source{source}.png'
  if not f.exists():Image.new('RGB',(100,140),(220,210-source,180)).save(f)
  sid=self.s.source(f);im=Image.new('RGB',(100,140),(210,210,190));d=ImageDraw.Draw(im);d.rectangle((6,6,94,134),outline='black');d.text((77,10),'15',fill='black');d.point((1,i+1),fill=(i,0,0))
  cid,_=self.s.add(sid,i,im,[0,0,100,140],'fixture');return sid,cid
 def test_metadata_and_extras_not_counted(self):
  cfg=self.s.book_config();self.assertEqual(cfg['title'],'Caderno de teste');self.assertEqual(len(cfg['special_surfaces']),9);self.assertEqual(self.s.accounting()['expected_faces'],200)
  sid,cid=self.add(1);self.s.save_surface_note('folha-inicial-verso','Esboço; fundo azul');ev=self.s.review_special(cid,'folha-inicial-verso');self.assertEqual(ev['surface'],'folha-inicial-verso');self.assertEqual(self.s.accounting()['confirmed_unique'],0);self.assertEqual(self.s.state['candidates'][cid]['special_surface_id'],'folha-inicial-verso')
 def test_annotations_are_independent(self):
  sid,cid=self.add(2);r=self.s.state['candidates'][cid];h=sha256(self.s.root/r['image'])
  a=self.s.record_annotation(cid,'pagina',[[.1,.1],[.9,.1],[.9,.9],[.1,.9]]);b=self.s.record_annotation(cid,'numeral',[[.7,.05],[.9,.2]]);c=self.s.record_annotation(cid,'simbolo',[[.1,.4],[.7,.4]])
  self.assertEqual(len(r['annotations']),3);self.assertEqual(r['manual_digit_box'],b['box']);self.assertEqual(self.s.accounting()['confirmed_unique'],0)
  self.assertEqual(h,sha256(self.s.root/r['image']));self.assertTrue((self.s.root/'annotation-feedback'/(a['id']+'.json')).is_file())
  z=MiningStore(self.s.root);self.assertEqual(len(z.state['candidates'][cid]['annotations']),3)
 def test_folio_uses_saved_numeral_only_on_front(self):
  sid,cid=self.add(3);self.s.record_annotation(cid,'numeral',[[.7,.04],[.95,.22]]);e=self.s.review_face(cid,'correct',15,'frente');self.assertEqual(e['printed_number'],15);self.assertTrue((self.s.root/'ml-folios'/'updates'/(e['id']+'.json')).exists())
  _,d=self.add(4);self.s.record_annotation(d,'numeral',[[.7,.04],[.95,.22]]);v=self.s.review_face(d,'correct',15,'verso');self.assertIsNone(v['printed_number']);self.assertFalse((self.s.root/'ml-folios'/'updates'/(v['id']+'.json')).exists())
 def test_retrieval_only_near_same_source(self):
  sid,a=self.add(5);_,b=self.add(6);_,d=self.add(7,source=1);self.s.record_annotation(a,'pagina',[[.1,.1],[.9,.1],[.9,.9],[.1,.9]])
  m=similar_examples(self.s,b,'pagina');self.assertIsNotNone(m);self.assertEqual(m['status'],'suggestion_only');self.assertIsNone(similar_examples(self.s,d,'pagina'))
 def test_explicit_recapture_blocks_inventory_not_identity(self):
  self.s.configure_book('test',1,200,298,'folios',title='fixture');_,a=self.add(8);_,b=self.add(9);self.s.review_face(a,'confirm',1,'frente');self.s.review_face(b,'confirm',1,'verso');self.s.quality_review(a,'recapturar');z=self.s.accounting();self.assertEqual(z['confirmed_unique'],2);self.assertEqual(z['quality_blocked'],[1]);self.assertFalse(z['complete'])
  with self.assertRaises(ValueError):self.s.export_inventory()
  self.s.quality_review(a,'nitida');self.assertTrue(self.s.accounting()['complete'])
 def test_invalid_annotation(self):
  _,c=self.add(1)
  with self.assertRaises(ValueError):self.s.record_annotation(c,'pagina',[[0,0],[1,1]])
  with self.assertRaises(ValueError):self.s.record_annotation(c,'numeral',[[.1,.1],[1.1,.2]])
if __name__=='__main__':unittest.main(verbosity=2)
