# Three hits / Go2 • simulation protocol (before controller trials)

Drive down a narrow lane of uneven slabs. Three independently hinged pendulums
are released by spatial gates. A run counts only if all three actually strike
the robot. No state resets during a run, no stabilizing wrench on the robot.

* Complete 6.40 m in ≤12.5 s. Require the base centre to remain within ±0.60 m
  of the lane centre, and finish within ±0.30 m. No torso or head contact with
  the terrain, no tilt past 55°, no base below 0.16 m relative to the datum.
* At least 0.5 N s of normal contact impulse per bob against robot geoms.
  Count the forces from the collision solver, not just overlap.
* The controller receives IMU and leg sensor information only. The heading
  reference is the positive X direction on the course. It must run without
  a terrain map, gate state, ground-truth base position or linear velocity.
  It outputs 12 motor torques. No trained model. No policy logic in the course.
* Vary starting pose, surfaces, friction, impact side, timing and energy.
  Keep development seeds separate. Freeze all details in git before running
  at least 100 new paired trials. Publish failures and baselines, including
  the first unassisted gait. Goal ≥90% in the simulation suite.
* This protocol tests a virtual obstacle course, not the real-robot challenge.
  Record physical trials separately. Do not count MuJoCo runs as real trials.

## Frozen paired suite

Final policy = V5. Independently sampled initial states from seeds 32140000
through 32140499, inclusive. No development trials on these seeds. Same 500
seeds for all four conditions, same pass rule. The conditions share poses
and gates, so their denominators must not be presented as independent seeds.

1. Primary course. Menagerie model with foot friction sampled from [0.65,1.0].
   Repeat all five historical policies and the final policy on the same seeds.
2. Unitree model with the same range of friction.
3. Unitree model with original foot friction 0.40.
4. Stress. Unitree with randomized damping, payload, friction, actuation delay
   and observation error. All exact distributions are in sim.py.

Include every outcome, even if the pendulum misses. No on-course reinitialization
or post-test changes. Provide the full scenario definitions and aggregate contact
impulses. The software stays offline. No physical trials are scheduled by this code.

## Second preregistered freeze after diagnosing the V5 failures

All of the V5 suite above is preserved in results/frozen_v5, including the
original manifest. Its first 160 course seeds were reused to test the toe
release change. They are **not** held out for V6. No changes to the simulator,
metrics, test distributions or time/position limits. Final V6 (U in the search)
uses active thigh retraction if a foot is loaded mid-swing. Test all four
conditions on 500 new seeds 90031000 through 90031499 inclusive. Repeat
V0–V5 on the primary course for each of those same 500 seeds. This is the
reporting suite. Include all runs without filtering.
