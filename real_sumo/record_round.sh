#!/bin/bash
# Record one real-robot sumo round: si.local video (ring, red circle, robots) as MP4 + a rosbag of the round topics,
# then start the round through the bridge (sumo_real container must be running and IDLE).
#
#   ./record_round.sh NAME [round_seconds]
# Output: videos/NAME.mp4, logs/NAME.bag, logs/NAME_state.csv
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
NAME="${1:?usage: $0 NAME [round_seconds]}"
ROUND="${2:-40}"
LAG=8   # s: si.local's /video lags ~4-8 s behind reality, so keep recording after the round ends
mkdir -p "$HERE/videos" "$HERE/logs"

ffmpeg -loglevel error -y -f mjpeg -i http://127.0.0.1:8091/video -vf "pad=ceil(iw/2)*2:ceil(ih/2)*2" -c:v libx264 -preset veryfast -pix_fmt yuv420p \
  -t $((ROUND + 2 * LAG + 6)) "$HERE/videos/$NAME.mp4" &
FF=$!
docker exec -d sumo_real bash -c "source /opt/ros/noetic/setup.bash; cd /tmp; \
  timeout $((ROUND + 10)) rosbag record -O /tmp/$NAME.bag /sumo/state /sumo/hero_0/odom /sumo/hero_1/odom \
    /sumo/hero_0/cmd_vel /sumo/hero_0/fsm_state /hero_0/velocity_controller/cmd_vel /hero_0/odom & \
  timeout $((ROUND + 10)) rostopic echo -p /sumo/state > /tmp/${NAME}_state.csv"
sleep $LAG
docker exec sumo_real bash -c "source /opt/ros/noetic/setup.bash; rostopic pub -1 /sumo/start std_msgs/Empty '{}'" >/dev/null
echo "round started ($(date +%T)); recording ${ROUND}s + tail"
sleep $((ROUND + 10))
docker cp "sumo_real:/tmp/$NAME.bag" "$HERE/logs/$NAME.bag" 2>/dev/null || echo "no bag"
docker cp "sumo_real:/tmp/${NAME}_state.csv" "$HERE/logs/${NAME}_state.csv" 2>/dev/null || true
wait $FF || true
echo "saved videos/$NAME.mp4 logs/$NAME.bag logs/${NAME}_state.csv"
