# Snapshot manifest

Snapshot date: 2026-07-16 (Asia/Shanghai)

| Backup path | Source path |
| --- | --- |
| `workspace/src/openarm_description` | `D:\openarm_description` |
| `workspace/src/xarm_can` | `/home/sunrise/xarm_ros2_ws/src/xarm_can` |
| `workspace/src/xarm_description` | `/home/sunrise/xarm_ros2_ws/src/xarm_description` |
| `workspace/src/xarm_ros2` | `/home/sunrise/xarm_ros2_ws/src/xarm_ros2` |
| `workspace/src/xarm_teleop` | `/home/sunrise/xarm_ros2_ws/src/xarm_teleop` |
| `workspace/hand` | `/home/sunrise/xarm_ros2_ws/hand` |
| `runtime/opt/xarm_can` | `/opt/xarm_can` |
| `runtime/opt/xarm_teleop` | `/opt/xarm_teleop` |
| `runtime/systemd` | selected `/etc/systemd/system/xarm-*.service` units |
| `runtime/modprobe` | selected xArm/CAN files from `/etc/modprobe.d` |
| `runtime/udev` | `/etc/udev/rules.d/45-kcan.rules` |
| `docs` | `/home/sunrise/AGENTS.md`, `ROBOT_NOTES.md`, and operation summary |

Excluded from this snapshot:

- ROS 2 `build`, `install`, and `log` trees
- April workspace copies and compressed vendor/archive snapshots
- PCAN and KUNHONG driver source trees that are not part of the active control workspace
- user credentials, shell history, SSH files, editor data, and temporary logs

The current CAN mapping represented by the deployed files is:

- `can0`: leader right
- `can1`: leader left
- `can2`: follower right
- `can3`: follower left
