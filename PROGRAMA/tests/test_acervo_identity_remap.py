import ast,copy,hashlib,json,pathlib,shutil,tempfile,unittest
from escriba.acervo_identity_alias import *
from escriba.r21_remap_plan import plan_r21_remap
H=lambda b:hashlib.sha256(b).hexdigest()
class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name);self.old=self.root/'old';self.new=self.root/'new'
        self.old.mkdir();(self.old/'PROCESSAR').mkdir()
        sources=[]
        for name,b in [('a.jpg',b'fixture-own-a'),('b.jpg',b'fixture-own-b')]:
            f=self.old/'PROCESSAR'/name;f.write_bytes(b);sources.append({'arquivo':'PROCESSAR/'+name,'sha256':H(b)})
        (self.old/'MANIFESTO.json').write_text(json.dumps({'videos':[{'imagens':sources}],'fotos':[]}))
        shutil.copytree(self.old,self.new)
        self.prior=identity(self.old);self.reg=self.root/'identity.json'
    def tearDown(self):self.tmp.cleanup()
    def alias(self):
        r=plan_alias('@acervo',str(self.old.resolve()),self.new,self.prior,authority_digest='a'*64)
        self.reg.write_text(json.dumps({'schema':SCHEMA,'aliases':[r]}))
        return r
    def test_exact_move_alias_and_namespace_ledger_key(self):
        a=self.alias()
        self.assertEqual(resolve_acervo_namespace('@acervo',self.new,self.reg),old_namespace('@acervo',str(self.old.resolve())))
        self.assertNotEqual(old_namespace('@acervo',str(self.new.resolve())),a['old_namespace'])
        self.assertEqual(resolve_acervo_namespace('@manual',self.new,self.reg),old_namespace('@manual',str(self.new.resolve())))
    def test_same_name_different_bytes_and_manifest_hold(self):
        self.alias();(self.new/'PROCESSAR/a.jpg').write_bytes(b'altered')
        with self.assertRaises(ValueError):resolve_acervo_namespace('@acervo',self.new,self.reg)
        with self.assertRaises(ValueError):plan_alias('@acervo',str(self.old),self.new,self.prior,authority_digest='a'*64)
    def test_no_automatic_inference_and_duplicate_alias(self):
        self.assertNotEqual(resolve_acervo_namespace('@acervo',self.new,self.reg),old_namespace('@acervo',str(self.old)))
        a=self.alias();self.reg.write_text(json.dumps({'schema':SCHEMA,'aliases':[a,a]}))
        with self.assertRaises(ValueError):resolve_acervo_namespace('@acervo',self.new,self.reg)
    def test_original_missing_still_requires_pinned_prior(self):
        a=self.alias();self.old.rename(self.root/'old-moved')
        self.assertEqual(resolve_acervo_namespace('@acervo',self.new,self.reg),a['old_namespace'])
        with self.assertRaises(ValueError):plan_alias('@acervo',str(self.old),self.new,{'manifest_sha256':'0'*64,'inventory_sha256':self.prior['inventory_sha256'],'count':2},authority_digest='a'*64)
    def test_tampered_registry_digest_refused(self):
        a=self.alias();a['old_namespace']='@acervo:'+'0'*64;self.reg.write_text(json.dumps({'schema':SCHEMA,'aliases':[a]}))
        with self.assertRaises(ValueError):resolve_acervo_namespace('@acervo',self.new,self.reg)
    def test_native_archive_constructor_source_regression(self):
        a=self.alias()
        source=pathlib.Path(__file__).resolve().parents[1]/'escriba'/'projeto_revisao.py'
        node=next(x for x in ast.parse(source.read_text(encoding='utf-8-sig')).body if isinstance(x,ast.ClassDef) and x.name=='Archive')
        call=lambda ident,base:resolve_acervo_namespace(ident,base,self.reg)
        env={'resolve_acervo_namespace':call,'LivroPesquisado':lambda p:None}
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),env)
        archive=env['Archive']('@acervo',{'base':self.new,'name':'fixture','ready':False})
        self.assertEqual(archive.namespace,a['old_namespace'])
    def state(self):
        journal=self.root/'journal';journal.mkdir();(journal/'frames').mkdir();(journal/'frames/c.png').write_bytes(b'own-crop')
        src=self.new/'PROCESSAR/a.jpg';sha=sha_file(src)
        d={'schema':1,'session':'fixture','sources':{sha:{'path':'E:\\old\\a.jpg','sha256':sha,'size':src.stat().st_size,'mtime_ns':0,'name':'a.jpg','kind':'photo'}},
           'candidates':{'c1':{'id':'c1','source':sha,'image':'E:\\old\\a.jpg','image_sha256':sha,'status':'confirmed','native_group_id':'g'},
                         'c2':{'id':'c2','source':sha,'image':'frames/c.png','image_sha256':H(b'own-crop'),'status':'pending'}},
           'feedback':[{'id':'unchanged','candidate':'c1'}],'checkpoint':{sha:{'status':'complete'}},'book_config':{'title':'fixture'},'updated':'unchanged','expected_leaves':100,'expected_faces':200}
        return journal,src,sha,d
    def plan(self,j,src,sha,d,**kwargs):
        b=json.dumps(d).encode();return plan_r21_remap(b,expected_state_sha256=H(b),new_journal_root=j,source_map=kwargs.get('source_map',{sha:src}),approved_source_roots=[self.new])
    def test_r21_both_paths_and_immutable_feedback(self):
        j,s,h,d=self.state();r=self.plan(j,s,h,d);self.assertEqual(r['state'],'verified_review_only',r['errors']);p=r['proposed_state']
        self.assertEqual(p['sources'][h]['path'],str(s.resolve()));self.assertEqual(p['candidates']['c1']['image'],str(s.resolve()));self.assertEqual(p['candidates']['c2']['image'],'frames/c.png')
        for k in ['feedback','checkpoint','session','book_config','updated','expected_faces']:self.assertEqual(p[k],d[k])
        self.assertEqual(d['sources'][h]['path'],'E:\\old\\a.jpg');self.assertFalse(r['production_changed'])
    def test_missing_source_or_frame_blocks_all(self):
        j,s,h,d=self.state()
        r=self.plan(j,s,h,d,source_map={});self.assertEqual(r['state'],'hold');self.assertNotIn('proposed_state',r)
        (j/'frames/c.png').unlink();r=self.plan(j,s,h,d);self.assertEqual(r['state'],'hold');self.assertNotIn('proposed_state',r)
    def test_wrong_hash_outside_root_or_stale_state_no_proposal(self):
        j,s,h,d=self.state();r=self.plan(j,s,h,d,source_map={h:self.new/'PROCESSAR/b.jpg'});self.assertEqual(r['state'],'hold')
        r=self.plan(j,s,h,d,source_map={h:self.old/'PROCESSAR/a.jpg'});self.assertEqual(r['state'],'hold')
        b=json.dumps(d).encode()
        with self.assertRaises(ValueError):plan_r21_remap(b,expected_state_sha256='0'*64,new_journal_root=j,source_map={h:s},approved_source_roots=[self.new])
if __name__=='__main__':unittest.main()
