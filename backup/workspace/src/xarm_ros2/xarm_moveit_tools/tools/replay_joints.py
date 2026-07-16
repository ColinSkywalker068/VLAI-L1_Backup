#!/usr/bin/env python3
"""
Replay saved joint states from a file with optional joint adjustments.

Usage:
    ros2 run xarm_moveit_tools replay_joints.py --file <path_to_joint_file> [OPTIONS]

Options:
    --file <path>         Path to the joint states file (required)
    --group <name>        Planning group: left_arm or right_arm (default: from file or left_arm)
    --filter-partial <bool>  Filter out non-moving joints (default: true)
    --velocity <factor>   Velocity scaling factor 0.0-1.0 (default: 0.3)
    --acceleration <factor> Acceleration scaling factor 0.0-1.0 (default: 0.2)
    --adjust <j1,j2,...>  Adjust each joint by adding/subtracting values (radians)
                          Positive = add, Negative = subtract
    --adjust-deg <j1,j2,...>  Adjust each joint by adding/subtracting values (degrees)
                              Positive = add, Negative = subtract

Example:
    # First, save joint states:
    ros2 run xarm_moveit_tools move_to_pose --group left_arm --mode pose --x 0.5 --y 0.0 --z 0.3 --qw 1.0 --save-to /tmp/my_pose.txt

    # Replay without adjustments:
    ros2 run xarm_moveit_tools replay_joints.py --file /tmp/my_pose.txt --group left_arm --filter-partial true

    # Replay with adjustments (add 0.1 rad to joint 1, subtract 0.05 rad from joint 3):
    ros2 run xarm_moveit_tools replay_joints.py --file /tmp/my_pose.txt --adjust 0.1,0,-0.05,0,0,0,0

    # Replay with adjustments in degrees (add 5 degrees to joint 2):
    ros2 run xarm_moveit_tools replay_joints.py --file /tmp/my_pose.txt --adjust-deg 0,5,0,0,0,0,0
"""

import argparse
import math
import subprocess
import sys
import os


def parse_joint_file(filepath):
    """Parse a joint states file and return group name and joint values."""
    if not os.path.exists(filepath):
        print(f"Error: File '{filepath}' not found.")
        sys.exit(1)

    group = None
    joints = None
    joint_names = []

    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line.startswith('#'):
                # Parse comment for group name
                if line.startswith('# Joint states for group:'):
                    group = line.split(':')[1].strip()
                elif line.startswith('# Joint names:'):
                    joint_names = line.split(':')[1].strip().split(',')
            elif line.startswith('joints:'):
                # Parse joint values
                joints_str = line.split(':')[1].strip()
                joints = [float(x) for x in joints_str.split(',')]

    if joints is None:
        print(f"Error: No joint values found in file '{filepath}'.")
        sys.exit(1)

    return group, joints, joint_names


def apply_adjustments(joints, adjustments):
    """Apply adjustments to joint values."""
    if len(adjustments) > len(joints):
        print(f"Warning: More adjustments ({len(adjustments)}) than joints ({len(joints)}). Ignoring extra values.")
        adjustments = adjustments[:len(joints)]
    
    adjusted = []
    for i in range(len(joints)):
        adj = adjustments[i] if i < len(adjustments) else 0.0
        adjusted.append(joints[i] + adj)
    
    return adjusted


def main():
    parser = argparse.ArgumentParser(
        description='Replay saved joint states from a file with optional adjustments.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Joint Adjustment Examples:
  --adjust 0.1,0,-0.05,0,0,0,0       Add 0.1 rad to joint 1, subtract 0.05 rad from joint 3
  --adjust-deg 0,5,0,0,0,0,0         Add 5 degrees to joint 2
  --adjust 0,0,0,0,0,0,0.1           Add 0.1 rad to the last joint
        """
    )
    parser.add_argument('--file', required=True, help='Path to the joint states file')
    parser.add_argument('--group', default=None, help='Planning group: left_arm or right_arm (default: from file)')
    parser.add_argument('--filter-partial', default='true', help='Filter out non-moving joints (default: true)')
    parser.add_argument('--velocity', default='0.3', help='Velocity scaling factor 0.0-1.0 (default: 0.3)')
    parser.add_argument('--acceleration', default='0.2', help='Acceleration scaling factor 0.0-1.0 (default: 0.2)')
    parser.add_argument('--adjust', default=None, help='Comma-separated adjustments in radians (positive=add, negative=subtract)')
    parser.add_argument('--adjust-deg', default=None, help='Comma-separated adjustments in degrees (positive=add, negative=subtract)')

    args = parser.parse_args()

    # Parse the joint file
    file_group, joints, joint_names = parse_joint_file(args.file)

    # Use group from file if not specified
    group = args.group if args.group else file_group
    if not group:
        group = 'left_arm'  # Default fallback

    # Apply adjustments if specified
    adjustments = []
    if args.adjust and args.adjust_deg:
        print("Error: Cannot specify both --adjust and --adjust-deg. Use only one.")
        sys.exit(1)
    
    if args.adjust:
        adjustments = [float(x) for x in args.adjust.split(',')]
    elif args.adjust_deg:
        adjustments = [math.radians(float(x)) for x in args.adjust_deg.split(',')]

    if adjustments:
        joints = apply_adjustments(joints, adjustments)

    # Build the command
    joints_str = ','.join([f'{j:.6f}' for j in joints])
    cmd = [
        'ros2', 'run', 'xarm_moveit_tools', 'move_to_pose',
        '--group', group,
        '--mode', 'joints',
        '--joints', joints_str,
        '--filter-partial', args.filter_partial,
        '--velocity', args.velocity,
        '--acceleration', args.acceleration
    ]

    print(f"Replaying joint states from: {args.file}")
    print(f"Group: {group}")
    
    # Print joint details
    print("\nJoint Values:")
    for i, (name, value) in enumerate(zip(joint_names, joints)):
        deg = value * 180.0 / math.pi
        print(f"  {i+1}. {name}: {value:.6f} rad ({deg:.2f} deg)")
    
    print(f"\nCommand: {' '.join(cmd)}")
    print()

    # Execute the command
    try:
        result = subprocess.run(cmd, check=True)
        sys.exit(result.returncode)
    except subprocess.CalledProcessError as e:
        print(f"Error: Command failed with exit code {e.returncode}")
        sys.exit(e.returncode)
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
        sys.exit(130)


if __name__ == '__main__':
    main()