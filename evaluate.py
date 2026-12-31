"""Batch tests. One deterministic trial per seed, policy and condition."""
import argparse
import concurrent.futures as fut
import csv
import itertools
from collections import Counter
from pathlib import Path
import numpy as np
from sim import run,compile_policy

def worker(a):
    return run(*a)[0]

def report(rows):
    for (pol,g),r in itertools.groupby(rows,lambda a:(a['policy'],a['group'])):
        r=list(r)
        wins=sum(i["ok"] for i in r)
        print(f'{pol:10}  {g:8} {wins}/{len(r)} {dict(Counter(a["reason"] for a in r))}',end=" ")
        for field in ['x','time','peak_offset','tilt']:
            print(field,round(np.median([i[field] for i in r]).item(),3),end=" ")
        print()

def batch(pols,groups,start,count,path,jobs):
    for p in pols: compile_policy(p)
    args=[(k,p,g) for p in pols for g in groups for k in range(start,start+count)]
    with fut.ProcessPoolExecutor(jobs) as pool:
        rows=list(pool.map(worker,args,chunksize=2))
    report(rows)
    if path:
        with open(path,'w',newline='') as f:
            wr=csv.DictWriter(f,fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    return rows

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--start',type=int,default=0)
    a.add_argument('--count',type=int,default=12)
    a.add_argument('--jobs',type=int,default=5)
    a.add_argument('--policy',nargs='+',default=['policy.cpp'])
    a.add_argument('--group',nargs='+',default=['course'],choices=['course','tiles','impact','flat','unitree','stock','stress'])
    a.add_argument('--out',type=Path)
    args=a.parse_args()
    batch(args.policy,args.group,args.start,args.count,args.out,args.jobs)
