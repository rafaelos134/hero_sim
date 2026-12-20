#!/usr/bin/env bash
# Assemble the student kit (dist/hero_sim-kit/ and dist/hero_sim-kit-v<version>.zip):
# the kit files in kit/, the slim simulator image recipe, the simulator without the web
# view, the ROS bridge, the student templates (one folder per exercise) and the simple
# baseline opponents. The worked examples of avoid and goto are not included.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' sim/psr_sim/__init__.py)
[ -n "$VERSION" ] || { echo "error: no __version__ in sim/psr_sim/__init__.py" >&2; exit 1; }
NAME=hero_sim-kit
OUT=dist/$NAME
ZIP=dist/$NAME-v$VERSION.zip
rm -rf "$OUT" "$ZIP"
mkdir -p "$OUT"

# kit skeleton: run.sh, docker/ (ROS image), exercises/ (launch files + READMEs), README.md
cp -R kit/. "$OUT/"
echo "$VERSION" > "$OUT/VERSION"

# simulator image recipe, shared with the full Docker setup
cp docker/sim.Dockerfile docker/sim-requirements.txt docker/psr_slim_stubs.py "$OUT/docker/"

# simulator, without the web view
mkdir -p "$OUT/sim"
cp -R sim/assets "$OUT/sim/"
cp -R sim/psr_sim "$OUT/sim/"
rm -rf "$OUT/sim/psr_sim/web" "$OUT/sim/psr_sim/web.py"
cp LICENSE NOTICE.md "$OUT/"

# the static checks of the league server (./run.sh check)
mkdir -p "$OUT/tools"
cp league/hero_league/check.py "$OUT/tools/check.py"

# ROS bridge package (baked into the ROS image)
B="$OUT/ros/psr_hero"
mkdir -p "$B/launch" "$B/scripts" "$B/src"
cp ros_ws/src/psr_hero/package.xml "$B/"
cp ros_ws/src/psr_hero/launch/bridge.launch "$B/launch/"
cp ros_ws/src/psr_hero/scripts/hero_bridge.py "$B/scripts/"
cp -R ros_ws/src/psr_hero/src/psr_hero "$B/src/"

# student templates: exercises/<scenario>/<scenario>.py, with the kit's run command
for s in avoid goto sumo soccer ctf; do
  mkdir -p "$OUT/exercises/$s"
  python3 - "$s" "ros_ws/src/psr_hero/scripts/${s}_template.py" "$OUT/exercises/$s/$s.py" <<'PY'
import re
import sys

scenario, src, dst = sys.argv[1:]
with open(src) as f:
    text = f.read()
# replace the "Run:" block of the docstring (up to the closing quotes) with the kit command
text = re.sub(r'\nRun:.*?(?=\n""")', "\nRun:  ./run.sh run %s      (see README.md in this folder)" % scenario, text, count=1, flags=re.S)
text = text.replace('rospy.init_node("%s_template")' % scenario, 'rospy.init_node("%s")' % scenario)
# avoid and goto use a single robot in the kit
text = text.replace("middle, the walls or (with two robots) the other robot.", "middle or the walls.")
with open(dst, "w") as f:
    f.write(text)
PY
  chmod +x "$OUT/exercises/$s/$s.py"
done

# simple opponents for the game scenarios: exercises/<scenario>/<scenario>_baseline.py
for s in sumo soccer ctf; do
  case "$s" in sumo) side=robot1 ;; *) side=red ;; esac
  sed "s#^Run:  ./run.sh launch .*#Run:  ./run.sh run $s $side:=${s}_baseline.py#" \
    "ros_ws/src/psr_hero/scripts/${s}_baseline.py" > "$OUT/exercises/$s/${s}_baseline.py"
  chmod +x "$OUT/exercises/$s/${s}_baseline.py"
done

find "$OUT" -name __pycache__ -prune -exec rm -rf {} +
find "$OUT" -name .DS_Store -delete
(cd dist && zip -qr -X "$(basename "$ZIP")" "$NAME")
echo "kit: $OUT"
echo "zip: $ZIP ($(du -h "$ZIP" | cut -f1))"
