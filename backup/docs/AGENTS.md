# VLAI L1 onboard operation notes

These notes describe the verified teleoperation setup on this onboard host. Use
them before touching the CAN buses or robot-arm enable state.

## Boot-to-teleop checklist

Use this checklist after powering on the onboard computer and before starting
teleoperation.

1. Confirm the physical workspace is clear and the robot is mechanically safe.
   Do not stand in the arm workspace during startup.
2. Confirm the four arm CAN cables are connected according to the verified
   mapping below, and that the arm power supplies are on.
3. Confirm the persistent setup services ran:

   ```bash
   systemctl is-active xarm-can-rename.service xarm-cpu-performance.service
   ```

   Expected output is `active` for both services.

4. Confirm the CAN mapping and that all arm buses are stopped before startup:

   ```bash
   for i in can0 can1 can2 can3; do
     echo "### $i"
     ip -details link show "$i" | sed -n '1,8p'
   done
   ```

   Expected mapping:

   - `can0`: leader right arm
   - `can1`: leader left arm
   - `can2`: follower right arm
   - `can3`: follower left arm

   Expected pre-start state is `DOWN` / `STOPPED`.

5. Start teleoperation with the systemd services:

   ```bash
   sudo systemctl start xarm-teleop-left.service xarm-teleop-right.service
   ```

6. Immediately check that both services and all four CAN buses are healthy:

   ```bash
   systemctl is-active xarm-teleop-left.service xarm-teleop-right.service
   for i in can0 can1 can2 can3; do
     echo "### $i"
     ip -details -statistics link show "$i" | sed -n '1,18p'
   done
   ```

   Healthy state means both services are `active`, all four CAN buses are
   `ERROR-ACTIVE`, and `bus-off` counters are not increasing.

7. For the first motion after boot, move the leader arms gently and watch for
   stutter, abnormal sound, unexpected force, or rising CAN error counters.

8. Stop both sides after the test or immediately on any abnormal behavior:

   ```bash
   sudo systemctl stop xarm-teleop-left.service xarm-teleop-right.service
   ```

   After stopping, verify that both services are `inactive`, no control process
   remains, and `can0`-`can3` are `DOWN` / `STOPPED`.

## Safety first

- Do not start teleoperation unless the user confirms the workspace is clear.
- Do not run zeroing, calibration, MIT trajectory tests, or any motion test
  unless the user explicitly asks for that exact operation.
- If a CAN bus enters `ERROR-PASSIVE` or `bus-off`, stop teleoperation first and
  inspect the wiring/power/logs before trying again.
- Red steady motor LEDs mean powered but disabled. Green steady means enabled.
- The safe stop path is `systemctl stop` on the teleop services below; their
  stop hook sends disable frames and brings the relevant CAN links down.

## Verified CAN mapping

The physical wiring has been verified with LED tests and teleoperation:

- `can0`: leader right arm, `parentdev 1-1.4.1:1.0`
- `can1`: leader left arm, `parentdev 1-1.4.2:1.0`
- `can2`: follower right arm, `parentdev 1-1.4.3:1.0`
- `can3`: follower left arm, `parentdev 1-1.4.4:1.0`
- `tmp_can0`: onboard SPI CAN, not used for the L1 arm teleoperation flow.

Persistent setup:

- Mainline `peak_usb` is used for PCAN-USB FD adapters.
- The out-of-tree `kcan` module is blacklisted because it produced kernel
  `sleeping function called from invalid context` warnings under high-rate CAN.
- `xarm-can-rename.service` assigns the stable names above at boot.
- `xarm-cpu-performance.service` sets CPU governors to `performance`.
- Teleoperation services are intentionally manual-start only.

## Preferred startup

Use the systemd services. They bring up CAN-FD at `1M/5M`, set CPU performance,
and run the control process as `SCHED_FIFO` RT priority 20.

Start left arm only:

```bash
sudo systemctl start xarm-teleop-left.service
```

Start right arm only:

```bash
sudo systemctl start xarm-teleop-right.service
```

Start both arms:

```bash
sudo systemctl start xarm-teleop-left.service xarm-teleop-right.service
```

Expected mapping used by the services:

- left teleop: leader `can1`, follower `can3`
- right teleop: leader `can0`, follower `can2`

## Stop / disable

Stop one side:

```bash
sudo systemctl stop xarm-teleop-left.service
sudo systemctl stop xarm-teleop-right.service
```

Stop both sides:

```bash
sudo systemctl stop xarm-teleop-left.service xarm-teleop-right.service
```

The service stop hook runs `/opt/xarm_teleop/disable_unilateral_pair.sh`, which
sends Damiao disable frames to motor IDs 1-8 on the relevant leader/follower CAN
buses, then brings those CAN links down.

## Health checks

Check service state:

```bash
systemctl --no-pager --full status xarm-teleop-left.service xarm-teleop-right.service
```

Check logs:

```bash
journalctl -u xarm-teleop-left.service -u xarm-teleop-right.service -n 200 --no-pager
```

Check CAN states and counters:

```bash
for i in can0 can1 can2 can3; do
  echo "### $i"
  ip -details -statistics link show "$i" | sed -n '1,18p'
done
```

Check RT scheduling:

```bash
for pid in $(pgrep -f '/home/sunrise/xarm_ros2_ws/src/xarm_teleop/bin/unilateral_control' || true); do
  echo "PID $pid"
  ps -eLo pid,tid,user,cls,rtprio,pri,ni,pcpu,stat,comm | awk -v p="$pid" '$1==p {print}'
done
```

Healthy running state should show:

- both requested services `active`
- CAN state `ERROR-ACTIVE`
- no increasing `bus-off` count
- control threads as `FF` / `SCHED_FIFO`, `rtprio 20`

After stopping, expected state is:

- both services `inactive`
- no `unilateral_control` or `launch_unilateral.sh` processes
- `can0`-`can3` down / `STOPPED`

## Legacy manual launch

The original manual script still exists:

```bash
cd ~/xarm_ros2_ws/src/xarm_teleop
./script/launch_unilateral.sh left_arm
./script/launch_unilateral.sh right_arm
```

Defaults in that script now match the verified mapping:

- `left_arm`: leader `can1`, follower `can3`
- `right_arm`: leader `can0`, follower `can2`

Prefer the systemd services for real tests because they apply RT scheduling and
CPU performance settings.

## Bilateral and gravity compensation scripts

Bilateral control is disabled for normal use. On 2026-07-06, a left-arm test
with `./script/launch_bilateral.sh left_arm can1 can3` produced severe tremor.
Do not use `launch_bilateral.sh` for routine teleoperation. Use the unilateral
systemd services instead.

Bilateral control is still one leader/follower pair per process, not both left
and right arms in one process. If a future debugging session intentionally
revisits it, keep the arm workspace clear, test only one side, monitor CAN
counters continuously, and be ready to cut power. The current wiring defaults in
the script are:

- `right_arm`: leader `can0`, follower `can2`
- `left_arm`: leader `can1`, follower `can3`

Gravity compensation controls one CAN bus. By default it uses the leader arm for
the requested side, matching the original script's intent. Treat it as higher
risk than unilateral teleoperation: test one arm at a time, keep a hand near the
power switch, and stop immediately on unexpected J2 motion, oscillation, or
wrong-direction force.

The sudo password is the normal `sunrise` account login password. Do not store
the plaintext password in this file; configure SSH key login or narrow sudoers
rules if frequent unattended operation is needed.

On 2026-07-06, `right_arm leader` (`can0`, leader right) was tested for about
20 seconds: `gravity_comp` ran as `SCHED_FIFO 20`, loop frequency was about
220 Hz, CAN stayed `ERROR-ACTIVE`, and no CAN errors increased. However, J2
behavior is still suspicious across unilateral and gravity-comp modes; see the
debugging notes below.

Basic use:

```bash
cd ~/xarm_ros2_ws/src/xarm_teleop
./script/launch_grav_comp.sh right_arm        # can0, leader right
./script/launch_grav_comp.sh left_arm         # can1, leader left
```

To run gravity compensation on follower arms, pass the `follower` role
explicitly:

```bash
./script/launch_grav_comp.sh right_arm follower   # can2, follower right
./script/launch_grav_comp.sh left_arm follower    # can3, follower left
```

You can also pass a CAN interface explicitly, for example:

```bash
./script/launch_grav_comp.sh right_arm can2
```

Before starting gravity compensation manually, bring up only the target CAN bus:

```bash
sudo ip link set can0 down 2>/dev/null || true
sudo ip link set can0 type can bitrate 1000000 dbitrate 5000000 fd on restart-ms 100
sudo ip link set can0 up
```

For the verified right-leader case, a cautious RT launch is:

```bash
cd ~/xarm_ros2_ws/src/xarm_teleop
sudo env HOME=/home/sunrise USER=sunrise LOGNAME=sunrise \
  XARM_WS_DIR=/home/sunrise/xarm_ros2_ws \
  chrt -f 20 ./script/launch_grav_comp.sh right_arm leader
```

Stop with `Ctrl-C` if it is running in the foreground. If it was backgrounded or
you need a hard stop:

```bash
sudo pkill -INT -f '/home/sunrise/xarm_ros2_ws/src/xarm_teleop/bin/gravity_comp|launch_grav_comp.sh'
sleep 1
sudo pkill -TERM -f '/home/sunrise/xarm_ros2_ws/src/xarm_teleop/bin/gravity_comp|launch_grav_comp.sh' || true
sudo ip link set can0 up 2>/dev/null || true
for id in 1 2 3 4 5 6 7 8; do
  cansend can0 "$(printf '%03X##1FFFFFFFFFFFFFFFD' "$id")" || true
  sleep 0.03
done
sudo ip link set can0 down 2>/dev/null || true
```

Replace `can0` with the tested CAN interface when stopping another arm.

## Debugging notes from 2026-07-06

- The original left-arm stutter was strongly reduced by switching from `kcan`
  to `peak_usb`, setting CPU governors to `performance`, and running the control
  threads as `SCHED_FIFO` priority 20.
- When testing both arms, `can2` briefly accumulated CAN errors and reached
  `bus-off` once, then recovered to `ERROR-ACTIVE`; this is a signal to inspect
  power, wiring, termination, load, or bus timing if it reappears.
- Kernel line `sched: RT throttling activated` can appear when RT threads are
  running. If motion stutters again, inspect RT throttling together with CAN
  counters and service logs.
- J2 can show unexpected motion in both unilateral and gravity-comp modes. A
  read-only J2 query on 2026-07-06 showed `can0` leader-right J2 increased from
  about `+0.0078` to `+0.0193` rad when the joint was moved physically forward.
  `XArmJointConverter::motor_to_joint` / `joint_to_motor` in the current
  `unilateral_control` binary appears to copy motor and joint state directly,
  without J2-specific sign or offset correction. The most likely root cause is a
  J2 coordinate/sign/zero mismatch between the real motor direction and the
  URDF/KDL/control convention. Do not tune gravity compensation around J2 until
  all four J2 directions are checked read-only.
