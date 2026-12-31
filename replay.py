"""Re-run one trace and optionally export its sensor stream or a plain MP4."""
import argparse
import json
import subprocess
import numpy as np
from sim import design, mj, reset, run, scene

def movie(path, cfg, trace):
    m=scene(cfg,visual=True)
    d=reset(m,cfg)
    m.vis.global_.offwidth=1280
    m.vis.global_.offheight=720
    m.vis.headlight.ambient[:]=[.52,.52,.52]
    m.vis.headlight.diffuse[:]=[.6,.6,.6]
    camera=mj.MjvCamera()
    mj.mjv_defaultCamera(camera)
    camera.azimuth=115
    camera.elevation=-32
    camera.distance=1.62
    params=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24',
        '-s','1280x720','-r','25','-i','-','-an','-c:v','libx264','-crf','17',
        '-pix_fmt','yuv420p','-movflags','+faststart',str(path)]
    with mj.Renderer(m,height=720,width=1280) as rdr:
        enc=subprocess.Popen(params,stdin=subprocess.PIPE)
        try:
            for row in trace[::20]:
                d.qpos[:]=row[1:23]
                mj.mj_forward(m,d)
                camera.lookat[:]=[row[1]+.07,.4*row[2],.30]
                rdr.update_scene(d,camera=camera)
                enc.stdin.write(rdr.render().tobytes())
        finally:
            enc.stdin.close()
            if enc.wait(): raise RuntimeError('ffmpeg failed')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=int,default=90031000)
    p.add_argument('--group',choices=['course','unitree','stress','stock','flat','tiles','impact'],default='course')
    p.add_argument('--version',type=int,choices=range(7),default=6)
    p.add_argument('--npz')
    p.add_argument('--mp4')
    args=p.parse_args()
    cfg=design(args.seed,args.group)
    policy='policy.cpp' if args.version==6 else f'history/v{args.version}.cpp'
    summary,trace=run(args.seed,policy,args.group,True)
    print(json.dumps(summary,indent=2))
    if args.npz:
        np.savez_compressed(args.npz,config=json.dumps(cfg),summary=json.dumps(summary),
            time=trace[:,0],qpos=trace[:,1:23],qvel=trace[:,23:44],
            input_packet=trace[:,44:82],applied_torque=trace[:,82:94],normal_impulse=trace[:,94:])
    if args.mp4: movie(args.mp4,cfg,trace)
