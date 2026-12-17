#!/bin/bash
# Build the workspace (fast when nothing changed) and source it before running the command.
set -e
source /opt/ros/noetic/setup.bash
cd /ws
STAMP=devel/.psr_built
if [ ! -f "$STAMP" ] || [ -n "$(find src -newer "$STAMP" -type f 2>/dev/null | head -1)" ]; then
  echo "[hero_sim] building the catkin workspace..." >&2
  catkin_make -DCMAKE_BUILD_TYPE=Release > /tmp/catkin_make.log 2>&1 || { cat /tmp/catkin_make.log; exit 1; }
  touch "$STAMP"
fi
source devel/setup.bash
exec "$@"
