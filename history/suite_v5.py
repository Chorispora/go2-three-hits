"""Run all groups on paired, previously unused trials."""
import hashlib,importlib.metadata,json,platform,sys,subprocess,os
from pathlib import Path

from sim import ROOT, design
from evaluate import batch

START=32140000
COUNT=500
POLICIES=[f'history/v{n}.cpp' for n in range(5)]+['policy.cpp']
GROUPS=['unitree','stock','stress']

def digest(path):
    return hashlib.sha256((ROOT/path).read_bytes()).hexdigest()

if __name__=='__main__':
    dest=Path(sys.argv[1] if len(sys.argv)>1 else 'rerun')
    dest.mkdir(parents=True,exist_ok=False)
    revision='archive'
    if (ROOT/'.git').exists():
        revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    spec=dict(start=START,count=COUNT,commit=revision,host=platform.platform(),python=sys.version,
        dependencies={p:importlib.metadata.version(p) for p in ('numpy','mujoco-core')},
        compiler=subprocess.check_output([os.getenv('CXX','c++'),'--version'],text=True).splitlines()[0],
        sha256={p:digest(p) for p in POLICIES+['sim.py','suite.py','evaluate.py','unitree/go2.xml','model/go2.xml']})
    (dest/'manifest.json').write_text(json.dumps(spec,indent=2)+'\n')
    with open(dest/'configs.jsonl','w') as f:
        for group in ['course']+GROUPS:
            for i in range(START,START+COUNT):
                f.write(json.dumps(design(i,group))+'\n')
    jobs=int(os.getenv('JOBS',5))
    batch(['policy.cpp'],['course']+GROUPS,START,COUNT,dest/'final.csv',jobs)
    batch(POLICIES[:-1],['course'],START,COUNT,dest/'versions.csv',jobs)
