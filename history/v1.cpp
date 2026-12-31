// Go2, FL FR RL RR. SI. No simulator include or state access.
#include <algorithm>
#include <cmath>
using std::clamp;
constexpr double dt = .002, L = .213, pi = 3.141592653589793;
struct Policy {
    double turn=0;
    double t = 0, prev[12]{};
    void tick(const double *s, double *out) {
        const double *q = s+10, *dq = q+12;
        constexpr double period=.38, duty=.60, height=.292;
        double ramp=clamp((t-.30)/.48,0.,1.);
        double yaw=atan2(2*(s[0]*s[3]+s[1]*s[2]),1-2*(s[2]*s[2]+s[3]*s[3]));
        turn+=dt/.06*(clamp(-3.5*yaw-.28*s[6],-1.8,1.8)-turn);
        for(int i=0;i<4;i++) {
            double side=(i%2 ? -1:1), b=.0955*side;
            double phase=fmod(t/period + (i==1||i==2 ? .5:0.),1.);
            double f=clamp((phase-duty)/(1-duty),0.,1.);
            double vx=.74-turn*side*.166, vy=turn*(i<2?.1934:-.1934);
            double path=ramp*period*duty*(.5 - (phase<duty ? phase/duty : cos(pi*f)*.5+.5));
            double x=.01 + vx*path;
            double y=b+.024*side+vy*path, z=-height+ramp*.074*pow(sin(pi*f),2);
            double d=sqrt(y*y+z*z-b*b);
            double bend=acos(clamp(hypot(x,d)/(2*L),.49,.92));
            double cmd[3]={atan2(y,-z)-atan2(b,d),atan2(-x,d)+bend,-2*bend};
            double force=35.+ramp*((phase<duty ? 58.:0.)-35.);
            double ff[3]={-force*y,force*x,-force*L*sin(cmd[1]+cmd[2])};
            for(int k=0;k<3;k++) {
                int j=3*i+k;
                double desired=t>0 ? clamp((cmd[k]-prev[j])/dt,-15.,15.):0.;
                double u=ff[k]+90*(cmd[k]-q[j])+1.6*(desired-dq[j])+2.*desired;
                double limit=k==2 ? 45.43:23.7;
                out[j]=clamp(u,-limit,limit);
                prev[j]=cmd[k];
            }
        }
        t+=dt;
    }
};
extern "C" void *create_policy(){return new Policy;}
extern "C" void tick(void* p,const double* sensors,double* torques){
    static_cast<Policy*>(p)->tick(sensors,torques);
}
extern "C" void destroy_policy(void* p){delete static_cast<Policy*>(p);}
