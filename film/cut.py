"""Generate the short film from simulation traces. macOS, Metal, ffmpeg, Pillow."""
from scene import *
from PIL import ImageDraw,ImageFont
from functools import lru_cache
import glob, math, csv, os, json, wave, tempfile
from collections import Counter
W,H=1920,1080
FPS=50
BG='#0A111B'; LO='#9DAFC3'; FG='#F4F8FF'; GREEN='#C4FA54'; ORANGE='#FF6846'; LINE='#2D3A49'
HEAD=160
BEND=240
TOE=185
RACE=515
END=225
PARTS=np.cumsum([0,HEAD,BEND,TOE,RACE,END])
ALL=int(PARTS[-1])
D=(DIR.parent/'results/frozen')
PF=glob.glob('/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/PingFang.ttc')[0]
@lru_cache(maxsize=None)
def font(size,face='c'):
    f,n={'c':(PF,11),'p':(PF,7),'m':('Menlo.ttc',1),'r':('Menlo.ttc',0),
         'n':('HelveticaNeue.ttc',1),'d':('Avenir Next Condensed.ttc',9)}[face]
    return ImageFont.truetype(f if f==PF else '/System/Library/Fonts/'+f,size,index=n)
def txt(x,y,s,size,face='c',col=FG,anchor='ls'):
    draw.text((x,y),s,font=font(size,face),anchor=anchor,fill=col)
def rect(x,y,w,h,col):draw.rectangle((round(x),round(y),round(x+w),round(y+h)),fill=col)
def plot(points,col,w=4):
    if len(points)>1:draw.line(points,fill=col,width=w,joint='curve')
def header(label,right,split=False):
    for i in range(3):
        x=62+i*16
        draw.polygon([(x,76),(x+10,76),(x+24,46),(x+14,46)],fill=GREEN)
    txt(132,74,'GO2',38,'d')
    txt(225,72,'/',26,'r',LO)
    txt(263,72,label,25,'m')
    txt(W-60,72,right,26,'p',FG,'rs')
def setimage(base):
    global im,draw
    im=base
    draw=ImageDraw.Draw(im)
@lru_cache(None)
def mask(top,bottom):
    y=np.arange(H)
    a=np.maximum(np.clip(1-y/top,0,1)**1.4*.93,np.clip(1-(H-y)/bottom,0,1)**1.15)
    return Image.fromarray(np.repeat((255*a).astype('uint8')[:,None],W,1))
def shade(base,top,bottom):
    base.paste((5,12,22),(0,0,W,H),mask(top,bottom))
    setimage(base)
def pos(a,t):
    return a[min(len(a)-1,max(0,round(t*500)-1))]
def tilt(row):
    return math.degrees(math.acos(min(1.,1-2*(row[5]**2+row[6]**2))))
def clip(t):
    return max(0,min(1,t))
def count(p,g):
    path='final' if p=='policy' else 'versions'
    rows=list(csv.DictReader((D/(path+'.csv')).open()))
    rows=[a for a in rows if a['group']==g and a['policy']==p]
    assert len(rows)==500
    return sum(int(a['ok']) for a in rows)
w0=count('v0','course')
wins=[count('policy',g) for g in ('course','unitree','stock','stress')]
@lru_cache(None)
def trail(seed,policy='policy.cpp',group='course'):
    r,a=run(seed,policy,group,record=True)
    return r,a
def axes(cam,row,dx,dy,z,focus,offset,fov,ytrack=.4):
    x=row[1];y=row[2]*ytrack
    return cam.draw(row,[x+dx,y+dy,z],[x+offset,y,focus],fov)
def compare(cam,a,b,t1,t2,toe=False):
    r1=pos(a,t1);r2=pos(b,t2)
    setimage(Image.new('RGB',(W,H),BG))
    header('HEURISTIC LEARNING','MuJoCo 仿真    /    开发回放')
    txt(59,171,'脚尖卡住时，先收腿再迈步' if toe else '同一条跑道，同一组摆锤',61)
    txt(1857,163,'同一时刻对比   ·   0.5×' if toe else '按首次碰撞对齐   ·   0.5×',31,'p',LO,'rs')
    for i,r in enumerate([r1,r2]):
        x=56+i*916
        col=[ORANGE,GREEN][i]
        if toe:
            view=axes(cam,r,.13,-1.21,.53,.21,.01,36,.85)
        else:
            view=axes(cam,r,1.18,-1.12,.91,.34,.025,33,.72)
        im.paste(view,(x,214))
        rect(x,214,890,5,col)
        rect(x,214,130,77,BG)
        txt(x+16,271,('V5' if toe else 'V2') if i==0 else 'V6',51,'d',col)
        if toe:
            val='%.2f m'%r[1]
            label='前进距离'
            detail='持续前推，后脚卡在板缝' if i==0 else '检测到受力，先向后收腿'
        else:
            val='%.1f°'%tilt(r)
            label='机身倾角'
            detail='侧倾后失去支撑' if i==0 else '降低机身，扩大支撑范围'
        txt(x+3,958,detail,36,'c')
        txt(x+886,960,val,50,'m',col,'rs')
        txt(x+884,1012,label,27,'p',LO,'rs')
        if not toe and i==0 and t1>=a[-1,0]:
            rect(x+612,790,261,69,'#C83D26')
            txt(x+744,837,'倾角超过 55°',34,'c',FG,'ms')
        if not toe and i==1 and t2>b[0,0]+3.77:
            rect(x+666,790,206,69,GREEN)
            txt(x+769,837,'继续前进',34,'c',BG,'ms')
    txt(59,1021,'SEED 32140023' if toe else 'SEED 73',24,'r',LO)
    txt(975,1021,'500 Hz    /    12 MOTORS',24,'r',LO)

def setup(idx):
    global viewer
    if idx==0:viewer=Scene(design(90031000))
    if idx==1:viewer=Scene(design(73),890,670)
    if idx==2:viewer=Scene(design(32140023),890,670)
    if idx==3:viewer=Scene(design(90031000))
    if idx==4:viewer=Scene(design(90031000),902,734)
def compose(j):
    part=int(np.searchsorted(PARTS[1:],j,side='right'))
    k=j-PARTS[part]
    u=k/(PARTS[part+1]-PARTS[part]-1)
    t=k/FPS
    if part==0:
        r,a=trail(90031000)
        row=pos(a,r['t2']-.20+t*.25)
        # A slow pass around the second bob.
        base=axes(viewer,row,1.22-.51*u,-.98-.19*u,1.02-.18*u,.269-.12*min(1.,u*2.5),.102,37-1.6*u,.25)
        shade(base,242,428)
        header('HEURISTIC LEARNING','MuJoCo 仿真    /    0.25×')
        rect(66,835,8,145,GREEN)
        txt(106,899,'被撞三次，还能走直线吗？',78)
        txt(107,974,'4,195 字节的 C++ 控制器    /    无神经网络',40,'p')
    elif part==1:
        r,a=trail(73,'history/v2.cpp')
        q,b=trail(73)
        compare(viewer,a,b,r['t1']-.45+.5*t,q['t1']-.45+.5*t)
    elif part==2:
        _,a=trail(32140023,'history/v5.cpp')
        _,b=trail(32140023)
        compare(viewer,a,b,1.25+.5*t,1.25+.5*t,True)
    elif part==3:
        r,a=trail(90031000)
        row=pos(a,t+.01)
        u=min(k/479.,1.)
        sway=math.sin(u*math.pi)
        dx=.94+.32*math.cos(1.84*math.pi*u)
        base=axes(viewer,row,dx,-1.39,1.03+.36*sway,.28,.114,35.5+.6*sway,.24)
        shade(base,225,290)
        header('SEED 90031000','MuJoCo 仿真    /    全程原速' if k<480 else 'MuJoCo 仿真    /    终点定格')
        cfg=design(90031000)
        for l in range(3):
            x=59+l*190
            hit=row[-3+l]>=.5
            if r['release'+str(l+1)]<=row[0]<r['t'+str(l+1)]: color=ORANGE
            else: color=GREEN if hit else FG
            rect(x,112,175,60,BG)
            rect(x,112,7,60,color)
            txt(x+25,154,'%.2f kg'%cfg['mass'][l],31,'m',color)
        active=np.argmax([r['t'+str(l+1)]<=row[0]<r['t'+str(l+1)]+.58 for l in range(3)])
        elapsed=row[0]-r['t'+str(active+1)]
        if 0<=elapsed<.58:
            rect(59+190*active,172,175,45,GREEN)
            txt(146+190*active,205,'接触',25,'c',BG,'ms')
        txt(61,966,'%.2f'%max(row[1],0),64,'m')
        txt(235,966,'/ 6.40 m',32,'m',FG)
        txt(961,961,'已承受 %d / 3 次撞击'%sum(row[-3:]>=.5) if (row[-3:]>=.5).any() else '行进中',38,'c',FG,'ms')
        if row[1]>=6.4:
            rect(824,905,274,76,GREEN)
            txt(961,958,'通过终点',40,'c',BG,'ms')
        txt(1858,966,'%05.2f s'%row[0],52,'m',FG,'rs')
        rect(64,1006,1793,7,'#748297')
        rect(64,1006,1793*clip(row[1]/6.4),7,GREEN)
        for x in STATIONS:
            j0=64+1793*x/6.4
            rect(j0-4,998,8,23,FG)
    else:
        r,a=trail(90031000)
        row=pos(a,7.39+t*.38)
        setimage(Image.new('RGB',(W,H),BG))
        header('TEST REPORT','仿真结果    /    尚未上真机')
        base=axes(viewer,row,1.25,-.88,1.09,.32,.03,38,.38)
        im.paste(base,(959,180))
        rect(959,180,902,6,GREEN)
        txt(62,205,'冻结代码后，四组复测',55)
        txt(56,388,'{:,}'.format(sum(wins)),163,'n',GREEN)
        txt(535,383,'/ 2,000',65,'n',FG)
        txt(63,459,'每组使用相同的 500 个新随机种子',33,'p',LO)
        for i,(title,stat) in enumerate(zip(['标准跑道','宇树模型','低摩擦地面','延迟、负载和传感器噪声'],wins)):
            y=555+103*i
            rect(65,y-51,805,2,LINE)
            txt(64,y+15,title,36,'c')
            txt(860,y+15,f'{stat} / 500',38,'m',FG,'rs')
        rect(65,946,1795,2,LINE)
        txt(65,1014,f'标准跑道从第一版的 {w0}/500 提高到 {wins[0]}/500',36)
        txt(1860,1011,'V6   /   343ede7',28,'m',LO,'rs')
    return im

if __name__=='__main__' and len(sys.argv)==1:
    for i,jj in enumerate(([0,59,109],[95,217],[110],[2,122,140,170,264,380,465],[47])):
        setup(i)
        for j in jj:
            image=compose(PARTS[i]+j)
            image.resize((960,540),Image.Resampling.LANCZOS).save(DIR.parent.parent/f'shot{i}_{j}.jpg',quality=93)

# Foley only. Short non-musical contact and friction bursts from measured events.
def foley(path):
    rate=48000
    rng=np.random.default_rng(4381)
    sound=np.zeros((round(ALL/FPS*rate),2))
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
    def score(part,key,begin,speed,gain,pan):
        r,a=trail(*key)
        start=PARTS[part]/FPS
        dur=(PARTS[part+1]-PARTS[part])/FPS
        for i in range(3):
            at=(r[f't{i+1}']-begin)/speed
            if r[f't{i+1}']<0 or not 0<=at<dur:continue
            when=at+start
            t=np.arange(round(rate*.37))/rate
            put(when-.33,noise(len(t),77)*np.sin(t*np.pi/.37)**2,.07*gain,pan)
            impact(when,gain*.72,pan,True)
        prev=-1
        for k in np.flatnonzero((a[1:,78:82].max(axis=1)>96)&(a[:-1,78:82].max(axis=1)<=96))+1:
            at=(a[k,0]-begin)/speed
            if not 0<=at<dur or at-prev<.087:continue
            prev=at
            impact(start+at,gain*min(.14,np.max(a[k:k+6,78:82])*.00065),pan,False)
    key=(90031000,)
    main,_=trail(*key)
    score(0,key,main['t2']-.20,.25,1,0)
    for side,version in [(-.63,'history/v2.cpp'),(.63,'policy.cpp')]:
        r,_=trail(73,version)
        score(1,(73,version),r['t1']-.45,.5,.53,side)
    score(2,(32140023,'history/v5.cpp'),1.25,.5,.60,-.6)
    score(2,(32140023,),1.25,.5,.60,.6)
    score(3,key,.01,1,.86,.0)
    score(4,key,7.39,.38,.48,.45)
    for j in PARTS[1:-1]:
        t=np.arange(round(rate*.23))/rate
        put(j/FPS-.126,noise(len(t),83)*np.sin(t*np.pi/.23)**3,.06,0)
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
            for part in range(5):
                setup(part)
                for j in range(PARTS[part],PARTS[part+1]):
                    if j%100==0:print(j,ALL,flush=True)
                    proc.stdin.write(compose(j).tobytes())
        finally:
            proc.stdin.close()
            if proc.wait()!=0: raise RuntimeError('ffmpeg failed')
if __name__=='__main__' and len(sys.argv)>1:
    render(sys.argv[1])
