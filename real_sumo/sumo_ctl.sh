#!/bin/bash
# Control the real-robot sumo round:  ./sumo_ctl.sh start | stop | reset | state
set -euo pipefail
case "${1:-state}" in
  start|stop|reset) docker exec sumo_real bash -c "source /opt/ros/noetic/setup.bash; rostopic pub -1 /sumo/$1 std_msgs/Empty '{}'" ;;
  state) docker exec sumo_real bash -c "source /opt/ros/noetic/setup.bash; rostopic echo -n 1 /sumo/state" ;;
  *) echo "usage: $0 start|stop|reset|state" >&2; exit 1 ;;
esac
