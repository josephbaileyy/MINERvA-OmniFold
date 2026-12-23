import sys,json,copy,shutil,unittest,numpy as np
from unittest import mock
sys.path[:0]=[sys.argv[1]+'/tests',sys.argv[1]]; W=sys.argv[1]; sys.argv=sys.argv[:1]
import test_v2_projection as T; pj=T.pj; va=T.va
class Plant(T.World):
    def test_a_n_stat(self):
        d=json.loads((self.base/'INPUTS.json').read_text()); print('\nA n_stat accepted by a passing run:',d['n_stat'],'rc',self.rc,'; n_stat named in outputs:', 'n_stat' in (self.base/'out/projection.json').read_text() or 'n_stat' in (self.base/'out/controls.json').read_text())
    def test_b_control7_leak(self):
        shutil.rmtree(self.base/'b7',ignore_errors=True); real=pj.matrix_problem
        # tighten nothing: hand matrix_problem the real matrix with one negative eigenvalue added
        def bad(C):
            e,v=np.linalg.eigh((C+C.T)/2); e[0]=-1e-3*e[-1]; m=(v*e)@v.T; return real((m+m.T)/2)
        with mock.patch.object(pj,'matrix_problem',bad): rc,_=self.go(self.doc(),'b7')
        c=json.loads((self.base/'b7/controls.json').read_text()); V=self.arrays()['TOT/V']
        print('\nB rc',rc,'failed',c['failed'],'; controls.json says',dict(list(c['controls']['7']['problems'].items())[:4])); print('  real TOT variance',V, 'largest eigenvalue P-W', np.linalg.eigvalsh(self.arrays()['P-W/V'])[-1])
    def test_c_control1(self):
        real=T.uc.common.check_union; n=[0]
        def off(*a,**k):
            r=dict(real(*a,**k)); r.update({'pass':False,'max_rel':3e-12}); return r
        T.SEEN.clear()
        with mock.patch.object(T.uc.common,'check_union',off):
            try: print('\nC rc',self.go(self.doc(),'b1'))
            except SystemExit as e: print('\nC refused:',str(e)[:200],'; controls.json written:',(self.base/'b1').exists())
        T.SEEN.clear()
    def test_d_go_any_file(self):
        print('\nD GO file accepted though in no repository:',self.base/'GO.md',self.rc)
if __name__=='__main__': unittest.main(defaultTest='Plant')
