#!/bin/bash
# Real-robot sumo: sumo_bridge.py + one unmodified hero_sim kit sumo node, in the ROS Noetic image, host network.
#
#   ./run_sumo_real.sh [controller.py] [extra bridge params...]
#       controller.py  default: sumo_state_machine.py (this folder)
#   e.g. ./run_sumo_real.sh sumo_state_machine.py _opp_tag:=4 _speed_gain:=0.7
#   CTRL_ARGS="_speed:=0.4" ./run_sumo_real.sh sumo_push.py _opp_tag:=4 _v_max:=0.4   (params for the controller)
#
# Needs: si.local (~/mestrado/cross/si_aruco) seeing the robot's tag and with the ring set, and the robot on
# rosserial. Then, from another terminal:  ./sumo_ctl.sh start | stop | reset | state
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PSR="$(cd "$HERE/../ros_ws/src/psr_hero/src" && pwd)"
CTRL="${1:-$HERE/sumo_state_machine.py}"
[ $# -ge 1 ] && shift
CTRL="$(cd "$(dirname "$CTRL")" && pwd)/$(basename "$CTRL")"
ROBOT="${ROBOT:-0}"; OPP="${OPP:-1}"
MASTER_IP="${MASTER_IP:-150.164.212.211}"
IMAGE="${IMAGE:-hero_common:ros1-lab}"
TTY=""; [ -t 0 ] && TTY="-it"

exec docker run --rm $TTY --name sumo_real --net=host \
  -e ROS_MASTER_URI="http://$MASTER_IP:11311" -e ROS_IP="$MASTER_IP" -e PYTHONUNBUFFERED=1 \
  -e PYTHONPATH="/psr" \
  -v "$HERE:/real:ro" -v "$PSR:/psr:ro" -v "$CTRL:/ctrl/controller.py:ro" -w /real \
  --entrypoint bash "$IMAGE" -c '
    source /opt/ros/noetic/setup.bash
    python3 /real/sumo_bridge.py _robot:='"$ROBOT"' _opponent:='"$OPP"' '"$*"' &
    BR=$!
    sleep 3
    python3 /ctrl/controller.py _robot:='"$ROBOT"' _opponent:='"$OPP"' '"${CTRL_ARGS:-}"' \
      /hero_'"$ROBOT"'/cmd_vel:=/sumo/hero_'"$ROBOT"'/cmd_vel \
      /hero_'"$ROBOT"'/odom:=/sumo/hero_'"$ROBOT"'/odom \
      /hero_'"$OPP"'/odom:=/sumo/hero_'"$OPP"'/odom \
      /hero_'"$ROBOT"'/sumo_state:=/sumo/hero_'"$ROBOT"'/fsm_state &
    CT=$!
    trap "kill $CT $BR 2>/dev/null; wait" INT TERM
    wait -n; kill $CT $BR 2>/dev/null; wait'
