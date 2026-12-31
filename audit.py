"""Check all official rows against their hashes, configs and decision rule offline."""
import csv
import json
import math
import statistics
from collections import Counter
from sim import ROOT,design
from suite import START,COUNT,digest,GROUPS,POLICIES

folder=ROOT/'results'/'frozen'
manifest=json.loads((folder/'manifest.json').read_text())
assert manifest['start']==START and manifest['count']==COUNT
for path,expected in manifest['sha256'].items():
    assert digest(path)==expected,path
config=[json.loads(v) for v in (folder/'configs.jsonl').read_text().splitlines()]
seeds=range(START,START+COUNT)
assert config==[design(k,g) for g in ['course']+GROUPS for k in seeds]
for name in ('final','versions'):
    rows=list(csv.DictReader((folder/(name+'.csv')).open()))
    groups=(['course']+GROUPS if name=='final' else ['course'])
    policies=(['policy'] if name=='final' else [f'v{i}' for i in range(len(POLICIES)-1)])
    keys=[(r['group'],r['policy'],int(r['seed'])) for r in rows]
    assert keys==[(g,v,k) for v in policies for g in groups for k in seeds]
    for r in rows:
        def value(key): return float(r[key])
        ok=int(r['ok'])
        assert (ok==1)==(r['reason']=='pass')
        if ok:
            assert value('x')>=6.4 and value('time')<=12.500001
            assert abs(value('y'))<=.3 and value('peak_offset')<=.6 and value('tilt')<=55
            for j in '123':
                assert value('J'+j)>=.5
                assert 0<value('release'+j)<value('t'+j)<=value('time')
    for g in groups:
        for v in policies:
            runs=[r for r in rows if r['policy']==v and r['group']==g]
            outcomes=Counter(r['reason'] for r in runs)
            good=[r for r in runs if r['reason']=='pass']
            print(v,g,len(good),'/',len(runs),dict(outcomes),
                  'median time on successes',round(statistics.median(float(r['time']) for r in good),3))
print('Policy, evaluator and model fingerprints OK. Paired rows and configurations OK.')
