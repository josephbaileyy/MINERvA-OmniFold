import sys,unittest; T=sys.argv[1]; mut=sys.argv[2]=='mut'; sys.path[:0]=[T+'/tests',T]; sys.dont_write_bytecode=True
from pathlib import Path
R=Path.read_text
def rt(self,*a,**k):
    s=R(self,*a,**k)
    if mut and self.name=='login_arrays_a.sh':
        assert s.count('^periods(fix|139r)$')==1; s=s.replace('^periods(fix|139r)$','^periodsfix$')
    return s
Path.read_text=rt
import test_arrays_a_scripts as t
c=next(x for x in vars(t).values() if isinstance(x,type) and 'test_the_login_names_the_seeds_tables_producer' in vars(x))
r=unittest.TextTestRunner(verbosity=0).run(unittest.TestSuite([c('test_the_login_names_the_seeds_tables_producer')])); print(sys.argv[2],c.__name__,'fail',len(r.failures),'err',len(r.errors))
