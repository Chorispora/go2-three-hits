#include <metal_stdlib>
using namespace metal;
struct Vertex { float4 p,n; };
struct Vary {
 float4 pos [[position]];
 float3 wc, normal, local;
 float mat [[flat]];
};
float3 project(float3 p, constant float4* c) {
 float3 v=p-c[4].xyz;
 return float3(dot(v,c[6].xyz),dot(v,c[7].xyz),.5-dot(v,c[5].xyz)*.066);
}
float3 transform(float3 a,constant float4 *b){
 return a.x*b[1].xyz+a.y*b[2].xyz+a.z*b[3].xyz;
}
vertex float4 shadowVertex(uint id [[vertex_id]], device const Vertex *v [[buffer(0)]],constant float4 *c [[buffer(1)]]) {
 constant float4 *b=c+32+4*int(v[id].p.w);
 return float4(project(transform(v[id].p.xyz,b)+b[0].xyz,c),1);
}
vertex Vary mainVertex(uint id [[vertex_id]], device const Vertex *v [[buffer(0)]], constant float4 *c [[buffer(1)]]){
 Vary a;
 constant float4 *b=c+32+4*int(v[id].p.w);
 a.wc=transform(v[id].p.xyz,b)+b[0].xyz;
 a.normal=transform(v[id].n.xyz,b);
 a.local=v[id].p.xyz;
 a.mat=v[id].n.w;
 float3 d=a.wc-c[0].xyz;
 float z=dot(d,c[1].xyz);
 a.pos=float4(dot(d,c[2].xyz),dot(d,c[3].xyz),z*1.001-.038,z);
 return a;
}
float visibility(float3 p,depth2d<float> shadow,constant float4 *c) {
 constexpr sampler samp(coord::normalized,filter::linear,address::clamp_to_edge,compare_func::less_equal);
 float3 pr=project(p,c);
 float2 uv=.5+pr.xy*float2(.5,-.5);
 if(any(uv<0)||any(uv>1)) return 1;
 float mask=0.;
 for(int i=0;i<12;i++){
   float theta=2.399963*i; float r=.00039*sqrt(float(i)+.1);
   mask+=shadow.sample_compare(samp,uv+r*float2(cos(theta),sin(theta)),pr.z-.00016);
 }
 return mask/12.;
}
float hash21(float2 p){
 float3 q=fract(float3(p.xyx)*.1031);
 q+=dot(q,q.yzx+33.33);
 return fract((q.x+q.y)*q.z);
}
float sq(float x){return x*x;}
float edge(float x,float width) {
 float d=max(fwidth(x),.0002f);
 return 1-smoothstep(width-d,width+d,abs(x));
}
fragment float4 shade(Vary a [[stage_in]],depth2d<float> shadow [[texture(0)]],constant float4 *c [[buffer(1)]]) {
 int m=int(a.mat);
 float3 p=a.wc,N=normalize(a.normal),E=normalize(c[0].xyz-p),L=c[5].xyz;
 float3 R=reflect(-E,N);
 float occ=1,shine=.08,expo=42.,em=0;
 float3 white=float3(.84,.88,.94), carbon=float3(.012,.018,.026),ink=float3(.042,.059,.09);
 float3 red=float3(1.0,.063,.009),lime=float3(.60,1.,.06),blue=float3(.048,.20,.79);
 float3 col=white;
 if(m<=3){
   if(m==0){col=float3(.16,.19,.25); shine=.44;}
   if(m==1){col=carbon; shine=.095; expo=75.;}
   if(m==2){col=white;shine=.26;}
   if(m==3){col=float3(.175,.218,.286);shine=.29;expo=70.;}
   float3 v=p-c[8].xyz;
   occ=clamp(.64+length(v)*.96+N.z*.09,.36,1.);
   occ*=.64+.36*smoothstep(.017,.115,p.z);
 } else if(m==4 || m==5){
   col=m==4?float3(.36,.432,.508):float3(.31,.375,.45);
   shine=.018;
   float y=abs(p.y);
   if(N.z>.9){
    float fx=fract(p.x/.27);
    float seam=(.5-abs(fx-.5))*.27;
    if(p.x>0 && p.x<7.02) col=mix(col,ink,edge(seam,.0016)*.66);
    col*=1-.15*exp(-seam*120.);
    if(y>.60) col=ink;
    if(y>.715)col=carbon;
    if(y>.618 && y<.693 && fract(p.x*8.-y*7.)<.45) col=white*.6;
    col=mix(col,white,edge(y-.593,.005));
    if(fract(p.x*3.7)<.57) col=mix(col,white,edge(y,.007)*.9);
    for(int i=0;i<3;i++){
     float dx=abs(p.x-c[16+i].x);
     if(dx<.035 && y>.37)col=red;
     if(dx<.015 && y<.37)col=mix(col,red,.67);
    }
    if(p.x>=6.40&&p.x<=6.56) col=(int((p.x-6.40)*12.5)+int((p.y+1.6)*12.5))%2==0?white:ink;
    if(abs(p.x-6.35)<.024)col=lime;
    if(p.x<.04&&p.x>-.02) col=blue;
    occ*=1-.46*exp(-10.*sq(p.x-c[8].x)-28.*sq(p.y-c[8].y));
    for(int i=9;i<=12;i++){
      float3 foot=c[i].xyz-p;
      occ*=1.-.80*exp(-dot(foot,foot)*522.);
    }
    for(int i=13;i<=15;i++){
      float3 d=c[i].xyz-p;
      occ*=1.-.57*exp(-dot(d,d)*10.);
    }
    col*=.975+.05*hash21(floor(p.xy*810));
   } else col*=.35;
 }else if(m==6){
   float z=abs(a.local.z+1.07);
   col=red;shine=.15;expo=38.;
   if(z<.033)col=carbon;
   if(z<.024 && fract(atan2(a.local.y,a.local.x)*3.18+a.local.z*9)<.56) col=white*.88;
   if(z>.155)col=ink;
   if(z>.133 && z<.137)col=carbon;
   if(z>.04 && z<.043)col=white;
 }else if(m==7){col=float3(.21,.26,.33);shine=.56;expo=110.;}
 else if(m==8){col=ink;}
 else if(m==9){col=red;}
 else if(m==10){col=lime;em=.18;}
 else if(m==11){
   col=float3(.008,.015,.032);
   float2 g=abs(fract(p.xy*2+.5)-.5)*.5;
   col+=float3(.045,.055,.075)*edge(min(g.x,g.y),.002);
   if(all(g<float2(.009))) col=white*.22;
   occ=.48+.52*smoothstep(.7,1.6,abs(p.y));
 }else if(m==12){col=blue;}
 else if(m==13){col=white;em=.5;}
 else if(m==14){col=carbon;}
 else if(m==15){col=white*.45;}
 float lit=saturate(dot(N,L));
 float shadowing=lit>0?visibility(p+N*.002,shadow,c):0;
 float3 sky=mix(float3(.26,.31,.39),float3(.79,.88,1.08),saturate(N.z*.5+.5));
 float rim=sq(sq(1.-saturate(dot(E,N))));
 float3 env=mix(float3(.10,.14,.23),float3(.6,.78,1.1),smoothstep(-.3,.3,R.z));
 env+=2.*smoothstep(.93,.98,abs(R.y))*smoothstep(.02,.14,R.z);
 env+=2.3*smoothstep(.72,.8,R.z)*(1-smoothstep(.84,.90,R.z));
 env+=2.*smoothstep(.92,.98,abs(R.x));
 float3 spec=env*(shine*.24+rim*.28);
 spec+=shine*float3(1,.91,.82)*5.*pow(saturate(dot(R,L)),expo)*shadowing;
 float3 rgb=col*(sky*.50*occ+lit*shadowing*float3(1.36,1.22,1.05)+em)+spec*occ;
 float fog=smoothstep(2.8,11.,distance(c[0].xyz,p));
 rgb=mix(rgb,float3(.036,.066,.105),fog*.75);
 rgb=rgb*(1.25+.23*rgb)/(1.+.73*rgb);
 rgb=pow(saturate((rgb-.010)*1.05),float3(1./2.15));
 return float4(rgb,1);
}
