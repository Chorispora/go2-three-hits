"""Short audit: controls, contact accounting and exact determinism on one host."""
from sim import *

def check(group):
    cfg=design(73,group)
    m=scene(cfg)
    assert m.nu==12 and m.nq==22 and m.nv==21 and m.nsensordata==38
    assert m.opt.timestep==DT
    assert tuple(m.actuator(i).name for i in range(12)) == tuple(
        leg+'_'+joint for leg in LEGS for joint in ['hip','thigh','calf'])
    assert not m.neq
    assert np.array_equal(m.actuator_trnid[:,0],np.arange(1,13))
    assert np.array_equal(m.jnt_qposadr[1:13],np.arange(7,19))
    assert m.sensor_type.tolist()==[int(getattr(mj.mjtSensor,'mjSENS_'+n))
        for n in ['FRAMEQUAT','GYRO','ACCELEROMETER']+['JOINTPOS']*12+['JOINTVEL']*12+['TOUCH']*4]
    r,a=run(73,group=group,record=True)
    r2,b=run(73,group=group,record=True)
    assert r==r2 and np.array_equal(a,b)
    assert np.all(np.isfinite(a)) and np.all(np.abs(a[:,-15:-3])<=m.actuator_ctrlrange[:,1]+1e-6)
    assert np.all(np.diff(a[:,-3:],axis=0)>=0)
    for j in range(3):
        k=int(round(r['release'+str(j+1)]/DT))
        if k>0:
            assert np.ptp(a[:k,20+j])<1e-6  # held still until beam is crossed
            assert not np.any(a[:k,-3+j])
        if r['ok'] and cfg['active']:
            assert a[-1,-3+j]>=.5 and r['t'+str(j+1)]>r['release'+str(j+1)]>0
    if not cfg['active']: assert not np.any(a[:,-3:])
    # Replay from just the sensor stream. The executable does not see the course.
    if group!='stress':
        lib=compile_policy()
        controller=lib.create_policy()
        outputs=np.zeros((len(a),12))
        for obs,act in zip(a[:,44:82],outputs):
            lib.tick(controller,obs.ctypes.data,act.ctypes.data)
        lib.destroy_policy(controller)
        # Accelerometer and touch are post-step measurements in the trace,
        # so replay them with one tick of latency (initial obs from reset).
        sensors=a[:,44:82].copy()
        init=reset(m,cfg)
        mj.mj_step1(m,init)
        for sl in (slice(7,10),slice(34,38)):
            sensors[1:,sl]=a[:-1,44:82][:,sl]
            sensors[0,sl]=init.sensordata[sl]
        controller=lib.create_policy()
        for obs,act in zip(sensors,outputs):
            lib.tick(controller,obs.ctypes.data,act.ctypes.data)
        lib.destroy_policy(controller)
        np.testing.assert_allclose(outputs,a[:,-15:-3],atol=1e-10,rtol=1.e-10)
    print('checked',group,len(a),'ticks',r['reason'])

if __name__=='__main__':
    for g in ['flat','course','unitree','stock','stress']: check(g)
