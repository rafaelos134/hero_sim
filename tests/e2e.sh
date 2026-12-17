#!/usr/bin/env bash
# End-to-end check in Docker: simulator + bridge + the demo nodes of one scenario.
# Usage: tests/e2e.sh [scenario] [seconds] [roslaunch args...]     (default: avoid, 20 s)
#   tests/e2e.sh sumo 30 robot0:=template robot1:=baseline
# Needs the images (./run.sh setup). Fails if a topic is missing or a node died.
set -euo pipefail
cd "$(dirname "$0")/.."

scenario=${1:-avoid}
seconds=${2:-20}
shift $(( $# > 2 ? 2 : $# ))
ros() { docker exec hero-sim-ros /ros-entrypoint.sh bash -c "$1"; }

./run.sh up "$scenario" --no-open
trap './run.sh down >/dev/null 2>&1 || true' EXIT

echo "--- topics"
ros "rostopic list | sort"

extra=()
case "$scenario" in avoid|goto) extra=("robots:=${ROBOTS:-1}") ;; esac
docker exec -d hero-sim-ros /ros-entrypoint.sh roslaunch psr_hero "${scenario}.launch" ${extra[@]+"${extra[@]}"} "$@"
sleep "$seconds"

echo "--- /hero_0/odom"
ros "rostopic echo -n 1 /hero_0/odom | head -14"
echo "--- /hero_0/laser ranges"
ros "rostopic echo -n 1 /hero_0/laser/ranges"
echo "--- /game/state"
ros "rostopic echo -n 1 /game/state"
echo "--- web state"
curl -fs "http://localhost:${WEB_PORT:-8765}/state" | head -c 300; echo
echo "--- nodes"
nodes=$(ros "rosnode list")
echo "$nodes"
grep -q "^/${scenario}_" <<<"$nodes" || { echo "FAIL: no ${scenario} node is running" >&2; exit 1; }
echo "OK: $scenario"
