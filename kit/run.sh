#!/usr/bin/env bash
# Entry point of the HeRo simulation kit. Run ./run.sh help.
set -euo pipefail
CALLER_DIR=$PWD  # ./run.sh check takes paths from where it was called
cd "$(dirname "$0")"

TORCH_VERSION=2.14.1
GENESIS_VERSION=1.4.3
SIM_PORT=11312
NET=hero-sim-kit

usage() {
  cat <<'USAGE'
HeRo simulation kit (Genesis + ROS 1 Noetic)

  ./run.sh build [cpu|gpu]           prepare the environment (first time only; gpu = NVIDIA on Linux)
  ./run.sh run <scenario> [-n N] [roslaunch args]
                                     open the simulator (if it is not open yet) and run your code
  ./run.sh sim <scenario> [-n N]     only open the simulator
  ./run.sh shell                     terminal in the running ROS container (rostopic, rosnode, ...)
  ./run.sh logs                      simulator messages
  ./run.sh check <folder|file.py>    check your files against the league rules (before you push)
  ./run.sh down                      close everything
  ./run.sh version                   print the version of the kit

Scenarios: avoid (1 robot), goto (1), sumo (2), soccer (6), ctf (2 or 4).
Options:   -n N  number of robots     --cpu / --gpu  choose the simulator image

Examples:
  ./run.sh build
  ./run.sh run avoid
  ./run.sh run goto
  ./run.sh run sumo robot1:=none                 only hero_0, driven by your code
  ./run.sh run sumo robot1:=sumo_baseline.py     your robot against the simple baseline
  ./run.sh run soccer red:=soccer_v2.py          your blue team against another version
USAGE
}

die() { echo "error: $*" >&2; exit 1; }
info() { echo "[hero_sim] $*"; }

OS=$(uname -s)
is_mac() { [ "$OS" = Darwin ]; }
is_wsl() { grep -qi microsoft /proc/version 2>/dev/null; }

default_robots() {
  case "$1" in
    avoid|goto) echo 1 ;;
    sumo) echo 2 ;;
    ctf) echo 4 ;;
    soccer) echo 6 ;;
    *) die "unknown scenario '$1' (avoid, goto, sumo, soccer, ctf)" ;;
  esac
}

check_robots() {  # scenario n
  case "$1:$2" in
    avoid:1|goto:1|sumo:2|soccer:6|ctf:2|ctf:4) ;;
    *) die "scenario '$1' does not take $2 robot(s)" ;;
  esac
}

need_docker() {
  command -v docker >/dev/null || die "Docker not found (see README.md)."
  docker info >/dev/null 2>&1 || die "Docker is installed but not running (start Docker Desktop or the docker service)."
}

flavor() {  # cpu | gpu, from the option or from the last build
  if [ -n "${FLAVOR:-}" ]; then echo "$FLAVOR"
  elif [ -f .flavor ]; then cat .flavor
  else echo cpu
  fi
}

# --- build -----------------------------------------------------------------------

pip_install() {  # pip install, hiding the expected "genesis-world requires X" warnings (the slim
  # environment leaves those packages out on purpose) but showing everything on failure
  local log
  log=$(mktemp)
  if ! .venv/bin/pip install -q "$@" >"$log" 2>&1; then cat "$log"; rm -f "$log"; return 1; fi
  grep -vE "requires .*which is not installed|dependency resolver|dependency conflicts" "$log" || true
  rm -f "$log"
}

build_venv() {  # macOS: the simulator runs natively (Docker Desktop has no OpenGL for windows)
  local py
  py=$(command -v python3.12 || command -v python3.11 || command -v python3.13 || command -v python3.10 || true)
  [ -n "$py" ] || die "the simulator needs Python 3.10 to 3.13 (install it with: brew install python@3.12)"
  if [ ! -x .venv/bin/python ]; then
    info "creating .venv with $py"
    "$py" -m venv .venv
  fi
  pip_install --upgrade pip
  pip_install "torch==$TORCH_VERSION"
  pip_install --no-deps "genesis-world==$GENESIS_VERSION"
  pip_install -r docker/sim-requirements.txt
  local site
  site=$(.venv/bin/python -c "import sysconfig; print(sysconfig.get_paths()['purelib'])")
  cp docker/psr_slim_stubs.py "$site/"
  echo "import psr_slim_stubs" > "$site/psr_slim_stubs.pth"
}

cmd_build() {
  need_docker
  local f=${1:-cpu}
  case "$f" in cpu|gpu) ;; *) die "usage: ./run.sh build [cpu|gpu]" ;; esac
  info "ROS image (hero-sim-kit-ros)"
  docker build -t hero-sim-kit-ros -f docker/ros.Dockerfile .
  if is_mac; then
    info "native simulator on macOS (.venv)"
    build_venv
  else
    info "simulator image (hero-sim-kit-sim:$f)"
    docker build -t "hero-sim-kit-sim:$f" --build-arg FLAVOR="$f" -f docker/sim.Dockerfile .
  fi
  echo "$f" > .flavor
  info "ready. Next step: ./run.sh run avoid"
}

# --- simulator -------------------------------------------------------------------

sim_running() {  # prints "scenario robots" of the running simulator, if any
  if is_mac; then
    [ -f .sim.pid ] && kill -0 "$(cat .sim.pid)" 2>/dev/null && cat .sim.state 2>/dev/null || true
  else
    docker inspect -f '{{.State.Running}} {{index .Config.Labels "psr.scenario"}} {{index .Config.Labels "psr.robots"}}' hero-sim-kit-sim 2>/dev/null \
      | awk '$1 == "true" {print $2, $3}' || true
  fi
}

sim_stop() {
  if is_mac; then
    if [ -f .sim.pid ]; then kill "$(cat .sim.pid)" 2>/dev/null || true; fi
    rm -f .sim.pid .sim.state
  else
    docker rm -f hero-sim-kit-sim >/dev/null 2>&1 || true
  fi
}

x11_socket_dir() {
  if is_wsl && grep -qi "docker desktop" <<<"$(docker info --format '{{.OperatingSystem}}' 2>/dev/null)"; then
    echo /run/desktop/mnt/host/wslg/.X11-unix  # WSLg as seen by the Docker Desktop VM
  else
    echo /tmp/.X11-unix
  fi
}

sim_start_docker() {  # scenario n
  local f backend args
  f=$(flavor); backend=cpu
  docker image inspect "hero-sim-kit-sim:$f" >/dev/null 2>&1 || die "image hero-sim-kit-sim:$f does not exist: run ./run.sh build $f"
  [ -n "${DISPLAY:-}" ] || die "DISPLAY is not set: run this in a terminal of the graphical session (on Windows, inside WSL2)"
  command -v xhost >/dev/null && xhost +local: >/dev/null 2>&1 || true
  docker network inspect "$NET" >/dev/null 2>&1 || docker network create "$NET" >/dev/null
  args=(-d --name hero-sim-kit-sim --network "$NET" --label "psr.scenario=$1" --label "psr.robots=$2"
        -e DISPLAY="$DISPLAY" -v "$(x11_socket_dir):/tmp/.X11-unix"
        -v "hero-sim-kit-cache-$f:/root/.cache")  # compiled kernels: the next start is much faster
  if [ -n "${XAUTHORITY:-}" ] && [ -f "$XAUTHORITY" ]; then
    args+=(-e XAUTHORITY=/tmp/.Xauthority -v "$XAUTHORITY:/tmp/.Xauthority:ro")
  fi
  [ -e /dev/dri ] && args+=(--device /dev/dri)  # Intel/AMD graphics
  if [ "$f" = gpu ]; then
    backend=gpu
    args+=(--gpus all -e NVIDIA_DRIVER_CAPABILITIES=all)
  fi
  docker run "${args[@]}" "hero-sim-kit-sim:$f" \
    python -m psr_sim --viewer --scenario "$1" --robots "$2" --backend "$backend" >/dev/null
}

sim_start_mac() {  # scenario n
  [ -x .venv/bin/python ] || die "environment not ready: run ./run.sh build"
  local backend=cpu
  [ "$(flavor)" = gpu ] && backend=gpu  # Metal on Apple silicon
  (cd sim && exec nohup ../.venv/bin/python -m psr_sim --viewer --scenario "$1" --robots "$2" \
     --backend "$backend" --tcp-port "$SIM_PORT" >../.sim.log 2>&1) &
  echo $! > .sim.pid
  echo "$1 $2" > .sim.state
}

sim_logs() {
  if is_mac; then cat .sim.log 2>/dev/null; else docker logs hero-sim-kit-sim 2>&1; fi
}

sim_ensure() {  # scenario n: start (or restart) the simulator when needed
  local want="$1 $2" have
  have=$(sim_running)
  if [ "$have" = "$want" ]; then return 0; fi
  [ -n "$have" ] && info "closing the current simulator ($have)"
  sim_stop
  info "opening the simulator: $1 with $2 robot(s) (the first start can take 1-2 min)"
  if is_mac; then sim_start_mac "$1" "$2"; else sim_start_docker "$1" "$2"; fi
  printf '[hero_sim] waiting for the simulator'
  for _ in $(seq 1 180); do
    if grep -q "bridge on tcp" <<<"$(sim_logs)"; then echo " ok"; return 0; fi
    if [ -z "$(sim_running)" ]; then echo; sim_logs | tail -n 25; die "the simulator closed (messages above)"; fi
    printf '.'; sleep 1
  done
  echo; sim_logs | tail -n 25; die "the simulator did not answer"
}

# --- ROS -------------------------------------------------------------------------

ros_run() {  # command...: a fresh ROS container with the exercises mounted
  docker image inspect hero-sim-kit-ros >/dev/null 2>&1 || die "image hero-sim-kit-ros does not exist: run ./run.sh build"
  docker rm -f hero-sim-kit-ros >/dev/null 2>&1 || true
  local args=(--rm --name hero-sim-kit-ros -v "$PWD/exercises:/ws/psr_exercises")
  [ -t 0 ] && args+=(-it)
  args+=(-e PSR_NOISE="${PSR_NOISE:-1}")  # sensor noise on odom/laser/ball (PSR_NOISE=0: exact values)
  if is_mac; then
    args+=(-e PSR_SIM_HOST=host.docker.internal -e PSR_SIM_PORT="$SIM_PORT")
  else
    args+=(--network "$NET" -e PSR_SIM_HOST=hero-sim-kit-sim -e PSR_SIM_PORT="$SIM_PORT")
  fi
  docker run "${args[@]}" hero-sim-kit-ros "$@"
}

parse_scenario() {  # sets SCENARIO, N, REST
  [ $# -ge 1 ] || die "missing scenario (avoid, goto, sumo, soccer, ctf)"
  SCENARIO=$1; shift
  N=$(default_robots "$SCENARIO"); REST=()
  while [ $# -gt 0 ]; do
    case "$1" in
      -n|--robots) [ $# -ge 2 ] || die "-n needs a number"; N=$2; shift 2 ;;
      --cpu) FLAVOR=cpu; shift ;;
      --gpu) FLAVOR=gpu; shift ;;
      *) REST+=("$1"); shift ;;
    esac
  done
  check_robots "$SCENARIO" "$N"
}

cmd_run() {
  need_docker
  parse_scenario "$@"
  sim_ensure "$SCENARIO" "$N"
  local extra=()
  [ "$SCENARIO" = ctf ] && extra=("robots:=$N")
  info "running exercises/$SCENARIO (Ctrl-C stops it; the simulator stays open)"
  ros_run roslaunch psr_exercises "$SCENARIO.launch" ${extra[@]+"${extra[@]}"} ${REST[@]+"${REST[@]}"}
}

cmd=${1:-help}; [ $# -gt 0 ] && shift || true
case "$cmd" in
  help|-h|--help) usage ;;
  version|--version) echo "hero_sim kit $(cat VERSION 2>/dev/null || echo dev)" ;;
  build) cmd_build "$@" ;;
  run) cmd_run "$@" ;;
  sim)
    need_docker; parse_scenario "$@"
    sim_ensure "$SCENARIO" "$N"
    info "simulator open. Now: ./run.sh run $SCENARIO"
    ;;
  shell)
    need_docker
    grep -q true <<<"$(docker inspect -f '{{.State.Running}}' hero-sim-kit-ros 2>/dev/null)" \
      || die "no ROS container is running: start a scenario with ./run.sh run <scenario> in another terminal"
    docker exec -it hero-sim-kit-ros /ros-entrypoint.sh bash
    ;;
  logs) sim_logs ;;
  check)
    [ $# -ge 1 ] || die "usage: ./run.sh check <folder|file.py> (e.g. ./run.sh check exercises/sumo/sumo.py)"
    command -v python3 >/dev/null || die "python3 not found"
    tool=$PWD/tools/check.py
    cd "$CALLER_DIR"
    exec python3 "$tool" "$@"
    ;;
  down)
    need_docker
    docker rm -f hero-sim-kit-ros >/dev/null 2>&1 || true
    sim_stop
    info "everything closed"
    ;;
  *) usage; exit 1 ;;
esac
