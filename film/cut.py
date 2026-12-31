"""Uninterrupted 1x camera on one measured run, followed by a finish hold."""
from scene import Scene, DIR
from PIL import Image, ImageFont, ImageDraw
from functools import lru_cache
import csv, json, glob, math, numpy as np, wave, tempfile, subprocess, sys
from pathlib import Path

W,H=1920,1080
FPS=50
data=np.load(DIR.parent/'traces/course-90031000.npz',allow_pickle=False)
cfg=json.loads(str(data['config']))
r=json.loads(str(data['summary']))
assert r['ok'] and r['seed']==90031000
trace=np.column_stack([data['time'],data['qpos'],data['qvel'],
                       data['input_packet'],data['applied_torque'],data['normal_impulse']])
hits=np.array([r['t1'],r['t2'],r['t3']])
N=math.ceil(r['time']*FPS)
total=N+75
bg='#07111E'; fg='#FFFFFF'; accent='#C6FA52'
pf=glob.glob('/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/PingFang.ttc')[0]
@lru_cache(None)
def font(s,k):
    face,idx={'cn':(pf,11),'en':('HelveticaNeue.ttc',1),'label':('HelveticaNeue.ttc',10),
              'mark':('Avenir Next Condensed.ttc',9),'num':('Menlo.ttc',1)}[k]
    return ImageFont.truetype(face if face==pf else '/System/Library/Fonts/'+face,s,index=idx)

def ease(x):
    v=max(0,min(1,x))
    return v*v*(3-2*v)
def key(t,frames):
    for (t0,y0),(t1,y1) in zip(frames,frames[1:]):
        if t<=t1:return y0+(y1-y0)*ease((t-t0)/(t1-t0))
    return frames[-1][-1]
def camera(viewer, row):
    t,x,y=row[:3]
    # The camera follows the observation only. No physics or contact edits.
    angle=math.radians(key(t,[(0,-76),(2.8,-27),(5.40,27),(7.45,-12),(9.59,40)]))
    arm=key(t,[(0,1.47),(1.4,1.39),(2.45,1.34),(3.9,1.49),(5.3,1.37),(7.85,1.30),(9.59,1.41)])
    eyeZ=key(t,[(0,.83),(1.1,.87),(2.82,1.28),(4.15,.97),(5.35,1.10),(7.88,1.29),(9.59,.83)])
    fov=key(t,[(0,46),(1.50,39),(2.54,38.5),(3.8,34.0),(5.4,36.5),(7.7,39),(9.59,34.5)])
    focus=key(t,[(0,.243),(1.55,.16),(2.82,.14),(4.1,.206),(5.32,.26),(7.9,.15),(9.59,.183)])
    ahead=key(t,[(0,.185),(1.8,.062),(2.9,.065),(4.0,.115),(5.4,.015),(6.6,.13),(7.8,.07),(9.59,.055)])
    return viewer.draw(row,[x+arm*math.sin(angle),-arm*math.cos(angle)+y*.26,eyeZ],
                       [x+ahead,y*.24,focus],fov)
@lru_cache(None)
def gradient():
    y=np.arange(H)
    alpha=np.maximum(np.clip(1-y/235,0,1)**1.25*.92,np.clip(1-(H-y)/304,0,1)**1.08*.96)
    return Image.fromarray(np.repeat((255*alpha).astype('uint8')[:,None],W,1))
def frame(viewer,i):
    row=trace[min(i*10+4,len(trace)-1)]
    t,x,y=row[:3]
    shot=camera(viewer,row)
    shot.paste((3,9,17),(0,0,W,H),gradient())
    d=ImageDraw.Draw(shot)
    def text(x,y,st,size,k='cn',fill=fg,anchor='ls'):
        d.text((x,y),st,font=font(size,k),fill=fill,anchor=anchor)
    def box(x,y,w,h,c):
        d.rectangle((x,y,x+w,y+h),fill=c)
    for n in range(3):
        u=62+n*15
        d.polygon([(u,81),(u+9,81),(u+23,49),(u+14,49)],fill=accent)
    text(127,82,'Go2',48,'mark')
    box(224,49,2,34,'#B3BFCD')
    text(251,79,'无神经网络控制',35)
    text(W-60,79,'MuJoCo 仿真   ·   原速' if i<N else 'MuJoCo 仿真   ·   终点',32,anchor='rs')
    text(60,984,f'{max(x,0):.2f}',61,'num')
    text(225,984,'/ 6.40 m',34,'en')
    text(W-63,984,f'{t:.2f} s',52,'num',anchor='rs')
    if i<N-1:
        text(636,978,'摆锤',35,'cn',fg,'rs')
        for index,mass in enumerate(cfg['mass']):
            mid=1005+(index-1)*226
            hit=row[94+index]>=.5
            color=accent if hit else fg
            text(mid,978,f'{mass:.2f} kg',39,'num',color,'ms')
            if index<2: box(mid+113,953,2,26,'#9AACBD')
    else:
        text(960,980,f'3 次侧撞    ·    终点偏差 {abs(y)*1000:.0f} mm',45,'cn',accent,'ms')
    left=63; span=W-2*left
    box(left,1015,span,5,'#778496')
    box(left,1015,round(span*min(1,max(x,0)/6.4)),5,accent)
    for idx,hit in enumerate(hits):
        px=left+round(span*trace[round(hit*500)-1,1]/6.4)
        color=accent if row[94+idx]>=.5 else fg
        rad=8+round(6*max(0,1-abs((t-hit)/.17)))
        d.ellipse((px-rad,1017-rad,px+rad,1017+rad),fill=color)
    return shot
# Foley only. Short non-musical contact and friction bursts from measured events.
def foley(path):
    rate=48000
    rng=np.random.default_rng(4381)
    sound=np.zeros((round(total/FPS*rate),2))
    def noise(n,size):
        w=np.hanning(size)
        return np.convolve(rng.normal(size=n),w/np.linalg.norm(w),mode='same')
    def put(sec,data,gain,pan):
        i=round(sec*rate)
        if i<0 or i>=len(sound):return
        s=sound[i:i+len(data)]
        s+=gain*data[:len(s),None]*np.sqrt([.5-.40*pan,.5+.4*pan])
    def impact(sec,vol,pan,strong):
        length=.55 if strong else .14
        t=np.arange(int(rate*length))/rate
        low=noise(len(t),535 if strong else 163)
        high=noise(len(t),26)
        decay=6 if strong else 23
        y=(.66*low*np.exp(-t*decay)+high*.37*np.exp(-t*decay*4.)+rng.normal(size=len(t))*.24*np.exp(-t*decay*18))
        y*=1-np.exp(-t*3000)
        put(sec,y,vol,pan)
        put(sec+.048,y,vol*.14,-pan)

    for i,hit in enumerate(hits):
        t=np.arange(round(rate*.37))/rate
        pan=-.5*cfg['sides'][i]
        put(hit-.33,noise(len(t),77)*np.sin(t*np.pi/.37)**2,.065,pan)
        impact(hit,.61,pan,True)
    prev=-1
    f=trace[:,78:82].max(axis=1)
    for k in np.flatnonzero((f[1:]>96)&(f[:-1]<=96))+1:
        sec=trace[k,0]
        if sec-prev<.087: continue
        prev=sec
        impact(sec,min(.13,np.max(f[k:k+6])*.00063),.0,False)
    sound=np.tanh(sound*1.9)
    sound[-rate//3:]*=np.linspace(1,0,rate//3)[:,None]
    with wave.open(str(path),'wb') as w:
        w.setparams((2,2,rate,0,'NONE','NONE'))
        w.writeframes((sound*28500).astype('<i2').tobytes())
def render(dest):
    with tempfile.TemporaryDirectory() as tmp:
        soundtrack=Path(tmp)/'contact.wav'
        foley(soundtrack)
        cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','rgb24',
             '-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(soundtrack),'-c:v','libx264','-threads','5',
             '-preset','veryfast','-crf','16','-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p',
             '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','160k','-movflags','+faststart',str(dest)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            viewer=Scene(cfg)
            for j in range(total):
                if j<N: last=frame(viewer,j).tobytes()
                elif j==N: last=frame(viewer,N).tobytes()
                proc.stdin.write(last)
        finally:
            proc.stdin.close()
            if proc.wait()!=0: raise RuntimeError('ffmpeg failed')
if __name__=='__main__' and len(sys.argv)>1:
    render(sys.argv[1])
