#!/usr/bin/env bash
# One entry point for the HeRo simulator. Run ./run.sh help.
set -euo pipefail
CALLER_DIR=$PWD  # relative paths of controller files are taken from where run.sh was called
cd "$(dirname "$0")"

COMPOSE_FILE=docker/compose.yml
WEB_PORT=${WEB_PORT:-8765}
REGISTRY=${HERO_SIM_REGISTRY:-ghcr.io/verlab}
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' sim/psr_sim/__init__.py)

usage() {
  cat <<USAGE
hero_sim ${VERSION}: teaching platform for the HeRo robot (Genesis physics + ROS 1 Noetic)

Everything in Docker (amd64 and arm64; Linux, macOS, Windows with WSL2):
  ./run.sh setup [--gpu] [--pull]      build the images (first time, a few minutes);
                                       --pull downloads the released images (VeRLab members,
                                       after docker login ghcr.io)
  ./run.sh up <scenario> [-n N] [--gpu]  start the simulator and ROS (roscore + bridge)
  ./run.sh demo <scenario> [-n N]      up + the example (avoid, goto) or baseline nodes
  ./run.sh demo <scenario> <file.py>   up + your controller file against the baseline, e.g.
                                       ./run.sh demo sumo my_sumo.py
                                       (the other side: robot1:=other.py, red:=other.py)
  ./run.sh launch <scenario> [args]    run a launch file, e.g. sumo robot0:=template
  ./run.sh check <folder|file.py>      check controller files against the league rules
  ./run.sh node <script.py> [args]     run one node, e.g. avoid_template.py _robot:=0
  ./run.sh shell                       bash inside the ROS container (rostopic, rqt_graph, ...)
  ./run.sh logs                        follow the logs of both containers
  ./run.sh down                        stop everything
  ./run.sh --version                   print the version

Simulator on the host instead of Docker (Genesis 3D window, needs Python 3.10-3.13):
  ./run.sh native <scenario> [-n N] [--viewer] [--gpu]   creates .venv on first use
  ./run.sh ros                         ROS container that connects to the host simulator
  ./run.sh showcase                    all five scenarios at once, each with a Genesis window
                                       and a ROS container (web views on ports 8765..8769)

Scenarios: avoid (1-2 robots), goto (1-2), ctf (2 or 4), sumo (2), soccer (6).
Options:   -n N robots   --gpu NVIDIA GPU (Linux + NVIDIA Container Toolkit)
           --no-open do not open the browser   --port P web view port (default 8765)
Sensor noise: on by default; PSR_NOISE=0 ./run.sh up ... gives exact sensor values.
Web view:  http://localhost:8765

Real HeRo robots (see docs/real-robot.md):
  ./run.sh real <file.py> [ros args]   run a controller file on the robots of a ROS master that
                                       runs hero_bringup and the tag localization, e.g.
                                       ROS_MASTER_URI=http://10.0.0.5:11311 ./run.sh real sumo.py _robot:=0 _opponent:=1

Reinforcement learning (see docs/reinforcement-learning.md):
  ./run.sh train sumo [args]           train a sumo policy with PPO (many rings in parallel; needs the
                                       GPU image of ./run.sh setup --gpu), e.g. --phase 1 --name p1
  ./run.sh export sumo <checkpoint> <file.py> [--fusion]
                                       write the trained policy as one controller file, then
                                       ./run.sh demo sumo <file.py>

League (for the teacher; see docs/league.md):
  ./run.sh league <league.json> [--final] [--port P]
                                       fetch the teams' code from Git every minute, check it,
                                       play every match headless and publish a web page
USAGE
}

die() { echo "error: $*" >&2; exit 1; }

default_robots() {
  case "$1" in
    avoid|goto) echo 1 ;;
    sumo) echo 2 ;;
    ctf) echo 4 ;;
    soccer) echo 6 ;;
    *) die "unknown scenario '$1' (avoid, goto, ctf, sumo, soccer)" ;;
  esac
}

need_docker() {
  command -v docker >/dev/null || die "Docker not found. Install Docker Desktop (macOS/Windows) or Docker Engine (Linux)."
  docker info >/dev/null 2>&1 || die "Docker is installed but not running. Start Docker Desktop (or colima / the docker service)."
  docker compose version >/dev/null 2>&1 || die "'docker compose' (v2) not found. Update Docker."
}

arch_is_x86() { case "$(uname -m)" in x86_64|amd64) return 0 ;; *) return 1 ;; esac; }

# Sets FLAVOR, BACKEND and the compose command from GPU (0 or 1).
configure_flavor() {
  if [ "${GPU:-0}" = 1 ]; then
    [ "$(uname -s)" = Linux ] || die "--gpu needs a Linux host with an NVIDIA GPU (Docker Desktop cannot pass the GPU through)."
    arch_is_x86 || die "--gpu is only prepared for amd64 + NVIDIA."
    FLAVOR=gpu; BACKEND=gpu
    COMPOSE=(docker compose -f "$COMPOSE_FILE" -f docker/compose.gpu.yml)
  else
    FLAVOR=cpu; BACKEND=cpu
    COMPOSE=(docker compose -f "$COMPOSE_FILE")
  fi
  export FLAVOR BACKEND WEB_PORT
}

parse_opts() {  # sets SCENARIO, N, GPU, OPEN, VIEWER, REST (array)
  [ $# -ge 1 ] || die "missing scenario (avoid, goto, ctf, sumo, soccer)"
  SCENARIO=$1; shift
  N=$(default_robots "$SCENARIO"); GPU=0; OPEN=1; VIEWER=0; REST=()
  while [ $# -gt 0 ]; do
    case "$1" in
      -n|--robots) [ $# -ge 2 ] || die "-n needs a number"; N=$2; shift 2 ;;
      --gpu) GPU=1; shift ;;
      --cpu) GPU=0; shift ;;
      --no-open) OPEN=0; shift ;;
      --viewer) VIEWER=1; shift ;;
      --port) [ $# -ge 2 ] || die "--port needs a number"; WEB_PORT=$2; shift 2 ;;
      *) REST+=("$1"); shift ;;
    esac
  done
  export SCENARIO ROBOTS=$N
}

open_browser() {
  local url="http://localhost:${WEB_PORT}"
  echo "web view: $url"
  [ "${OPEN:-1}" = 1 ] || return 0
  if command -v open >/dev/null; then open "$url" >/dev/null 2>&1 || true
  elif command -v xdg-open >/dev/null; then xdg-open "$url" >/dev/null 2>&1 || true
  fi
}

wait_for_sim() {
  printf 'waiting for the simulator'
  for _ in $(seq 1 180); do
    if grep -q '"scenario"' <<<"$(curl -fs "http://localhost:${WEB_PORT}/layout" 2>/dev/null)"; then echo " ok"; return 0; fi
    printf '.'; sleep 1
  done
  echo; "${COMPOSE[@]}" logs --tail 40 sim; die "the simulator did not start"
}

start_stack() {
  need_docker; configure_flavor
  "${COMPOSE[@]}" down --remove-orphans >/dev/null 2>&1 || true
  "${COMPOSE[@]}" up -d  # builds the images only if they are missing (see ./run.sh setup)
  wait_for_sim; open_browser
}

pull_images() {
  [ "${GPU:-0}" = 1 ] && die "only the CPU simulator image is published; build the GPU one with ./run.sh setup --gpu"
  local sim="$REGISTRY/hero_sim-sim:$VERSION" ros="$REGISTRY/hero_sim-ros:$VERSION"
  { docker pull "$sim" && docker pull "$ros"; } || die "could not pull the images of version $VERSION (the images are private to VeRLab: docker login ghcr.io, or run ./run.sh setup without --pull)"
  docker tag "$sim" hero-sim-sim:cpu
  docker tag "$ros" hero-sim-ros:latest
}

showcase_stop() {
  local f
  for f in .showcase/*.pid; do
    if [ -e "$f" ]; then kill "$(cat "$f")" 2>/dev/null || true; fi
  done
  rm -f .showcase/*.pid
  docker ps -aq --filter "name=hero-sim-ros-" 2>/dev/null | xargs docker rm -f >/dev/null 2>&1 || true
}

main_side() {  # scenario: the launch argument that a bare file name drives
  case "$1" in
    avoid|goto) echo mode ;;
    sumo) echo robot0 ;;
    *) echo blue ;;
  esac
}

stage_file() {  # host path: copy a controller file into the ROS container, print its path there
  local src=$1
  case "$src" in /*) ;; *) src="$CALLER_DIR/$src" ;; esac
  [ -f "$src" ] || die "no such file: $1"
  local dst
  dst="/tmp/controllers/$(basename "$src")"
  ros_exec mkdir -p /tmp/controllers >/dev/null
  docker cp "$src" "hero-sim-ros:$dst" >/dev/null
  echo "$dst"
}

stage_args() {  # scenario args...: sets ARGS, with every controller file copied into the container
  local scenario=$1 a key val
  shift
  ARGS=()
  for a in "$@"; do
    case "$a" in
      *:=*.py) key=${a%%:=*}; val=${a#*:=}; ARGS+=("$key:=$(stage_file "$val")") ;;
      *.py) ARGS+=("$(main_side "$scenario"):=$(stage_file "$a")") ;;
      *) ARGS+=("$a") ;;
    esac
  done
}

ros_exec() {  # command...: run inside the ROS container (no TTY when stdin is not a terminal)
  local tty=()
  [ -t 0 ] || tty=(-T)
  "${COMPOSE[@]}" exec ${tty[@]+"${tty[@]}"} ros /ros-entrypoint.sh "$@"
}

cmd=${1:-help}; [ $# -gt 0 ] && shift || true

case "$cmd" in
  help|-h|--help) usage ;;

  version|-V|--version) echo "hero_sim $VERSION" ;;

  setup)
    need_docker
    GPU=0; PULL=0
    for arg in "$@"; do
      case "$arg" in
        --gpu) GPU=1 ;;
        --pull) PULL=1 ;;
        *) die "unknown option '$arg' (use --gpu, --pull)" ;;
      esac
    done
    configure_flavor
    export SCENARIO=avoid ROBOTS=1
    if [ "$PULL" = 1 ]; then pull_images; else "${COMPOSE[@]}" build; fi
    echo "images ready. Next: ./run.sh demo avoid"
    ;;

  up)
    parse_opts "$@"; start_stack
    echo "ROS is running (roscore + bridge). Try: ./run.sh launch ${SCENARIO}"
    ;;

  demo)
    parse_opts "$@"; start_stack
    extra=()
    case "$SCENARIO" in avoid|goto|ctf) extra=("robots:=$N") ;; esac
    stage_args "$SCENARIO" ${REST[@]+"${REST[@]}"}
    echo "running the nodes (Ctrl-C stops them; ./run.sh down stops the simulator)"
    ros_exec roslaunch psr_hero "${SCENARIO}.launch" ${extra[@]+"${extra[@]}"} ${ARGS[@]+"${ARGS[@]}"}
    ;;

  node)
    need_docker; GPU=0; configure_flavor
    [ $# -ge 1 ] || die "usage: ./run.sh node <script.py> [ros args]"
    script=$1; shift
    ros_exec rosrun psr_hero "$script" "$@"
    ;;

  launch)
    need_docker; GPU=0; configure_flavor
    [ $# -ge 1 ] || die "usage: ./run.sh launch <scenario> [roslaunch args]"
    name=$1; shift
    stage_args "$name" "$@"
    ros_exec roslaunch psr_hero "${name}.launch" ${ARGS[@]+"${ARGS[@]}"}
    ;;

  shell)
    need_docker; GPU=0; configure_flavor
    ros_exec bash
    ;;

  logs)
    need_docker; GPU=0; configure_flavor
    "${COMPOSE[@]}" logs -f
    ;;

  down)
    need_docker; GPU=0; configure_flavor
    showcase_stop
    "${COMPOSE[@]}" down --remove-orphans
    ;;

  check)
    [ $# -ge 1 ] || die "usage: ./run.sh check <folder|file.py> [--games sumo,ctf,soccer]"
    command -v python3 >/dev/null || die "python3 not found"
    lib=$PWD/league
    cd "$CALLER_DIR"
    PYTHONPATH=$lib exec python3 -m hero_league.check "$@"
    ;;

  real)
    need_docker
    [ $# -ge 1 ] || die "usage: ./run.sh real <file.py> [ros args], with ROS_MASTER_URI set"
    src=$1; shift
    case "$src" in /*) ;; *) src="$CALLER_DIR/$src" ;; esac
    [ -f "$src" ] || die "no such file: $1"
    docker image inspect hero-sim-ros >/dev/null 2>&1 || die "image hero-sim-ros does not exist: run ./run.sh setup"
    master=${ROS_MASTER_URI:-http://localhost:11311}
    echo "ROS master: $master (set ROS_MASTER_URI, and ROS_IP to this computer's address on the robots' network)"
    tty=(); [ -t 0 ] && tty=(-it)
    # host network: the robots and the master must reach the nodes of this container
    docker run --rm ${tty[@]+"${tty[@]}"} --network host -e ROS_MASTER_URI="$master" -e ROS_IP="${ROS_IP:-}" \
      -v "$PWD/ros_ws:/ws" -v "$(dirname "$src"):/controllers:ro" hero-sim-ros /ros-entrypoint.sh bash -c '
        [ -n "$ROS_IP" ] || unset ROS_IP
        rosrun psr_hero hero_real_adapter.py _robots:="[0, 1, 2, 3, 4, 5, 6, 7]" &
        exec python3 /ws/src/psr_hero/scripts/run_file.py --real "$@"' real "/controllers/$(basename "$src")" "$@"
    ;;

  train|export)
    need_docker
    [ "${1:-}" = sumo ] || die "usage: ./run.sh $cmd sumo ... (sumo is the game with a training pipeline)"
    shift
    img=hero-sim-sim:cpu; gpu=()
    if [ "$cmd" = train ]; then
      if docker image inspect hero-sim-sim:gpu >/dev/null 2>&1; then
        img=hero-sim-sim:gpu; gpu=(--gpus all)
      else
        echo "warning: no GPU image (./run.sh setup --gpu): training on the CPU is very slow (try --envs 64)" >&2
      fi
    fi
    docker image inspect "$img" >/dev/null 2>&1 || die "image $img does not exist: run ./run.sh setup first"
    script=/repo/rl/train_sumo.py; [ "$cmd" = export ] && script=/repo/rl/export_sumo.py
    user=()  # write the results as the host user (rootless Docker already does)
    grep -q rootless <<<"$(docker info -f '{{.SecurityOptions}}' 2>/dev/null)" || user=(--user "$(id -u):$(id -g)" -e HOME=/tmp)
    docker run --rm ${gpu[@]+"${gpu[@]}"} ${user[@]+"${user[@]}"} -e PYTHONUNBUFFERED=1 \
      -v "$PWD:/repo" -v "$CALLER_DIR:/work" -w /work "$img" python "$script" "$@"
    ;;

  league)
    [ $# -ge 1 ] || die "usage: ./run.sh league <league.json> [--final] [--port P] (start from league/league.example.json)"
    need_docker
    cfg=$1; shift
    case "$cfg" in /*) ;; *) cfg="$CALLER_DIR/$cfg" ;; esac
    [ -f "$cfg" ] || die "no such file: $cfg (copy league/league.example.json and fill in the teams)"
    docker image inspect hero-sim-sim:cpu >/dev/null 2>&1 && docker image inspect hero-sim-ros >/dev/null 2>&1 \
      || die "the images are missing: run ./run.sh setup first"
    docker run --rm -v "$PWD/ros_ws:/ws" hero-sim-ros /ros-entrypoint.sh true  # build the workspace once
    PYTHONPATH=$PWD/league exec python3 -m hero_league "$cfg" "$@"
    ;;

  showcase)
    need_docker; GPU=0; configure_flavor
    [ -d .venv ] || die "no .venv yet: run './run.sh native avoid' once (it creates it), then stop it"
    showcase_stop
    mkdir -p .showcase
    docker image inspect hero-sim-ros >/dev/null 2>&1 || "${COMPOSE[@]}" build ros
    # build the catkin workspace once, so the five containers do not race on it
    docker run --rm -v "$PWD/ros_ws:/ws" hero-sim-ros true
    items="avoid:1 goto:1 ctf:4 sumo:2 soccer:6"
    i=0
    for item in $items; do
      name=${item%%:*}; n=${item##*:}
      (cd sim && exec nohup ../.venv/bin/python -m psr_sim --scenario "$name" --robots "$n" \
         --tcp-port $((11312 + i)) --http-port $((WEB_PORT + i)) --viewer \
         >"../.showcase/$name.log" 2>&1) &
      echo $! >".showcase/$name.pid"
      i=$((i + 1))
    done
    i=0
    for item in $items; do
      name=${item%%:*}; n=${item##*:}; port=$((WEB_PORT + i))
      printf 'waiting for %s (web view on %s)' "$name" "http://localhost:$port"
      until grep -q '"scenario"' <<<"$(curl -fs "http://localhost:$port/layout" 2>/dev/null)"; do
        kill -0 "$(cat ".showcase/$name.pid")" 2>/dev/null || { echo; tail -n 20 ".showcase/$name.log"; die "$name stopped"; }
        printf '.'; sleep 1
      done
      echo " ok"
      args=""; case "$name" in avoid|goto|ctf) args="robots:=$n" ;; esac
      docker rm -f "hero-sim-ros-$name" >/dev/null 2>&1 || true
      docker run -d --name "hero-sim-ros-$name" --add-host host.docker.internal:host-gateway \
        -e PSR_NOISE="${PSR_NOISE:-1}" -v "$PWD/ros_ws:/ws" hero-sim-ros bash -c "
          roscore >/dev/null 2>&1 &
          until rostopic list >/dev/null 2>&1; do sleep 0.5; done
          rosrun psr_hero hero_bridge.py _host:=host.docker.internal _port:=$((11312 + i)) _noise:=\${PSR_NOISE} &
          until rostopic list 2>/dev/null | grep -q /hero_0/odom; do sleep 0.5; done
          exec roslaunch psr_hero ${name}.launch $args" >/dev/null
      if [ "${OPEN:-1}" = 1 ] && command -v open >/dev/null; then open "http://localhost:$port" >/dev/null 2>&1 || true; fi
      i=$((i + 1))
    done
    echo "all running. Closing a Genesis window stops that simulator. ./run.sh down stops everything."
    echo "logs: .showcase/<scenario>.log, docker logs hero-sim-ros-<scenario>"
    ;;

  native)
    parse_opts "$@"
    if [ ! -d .venv ]; then
      PY=$(command -v python3.12 || command -v python3.11 || command -v python3.13 || command -v python3.10 || true)
      [ -n "$PY" ] || die "Genesis needs Python 3.10-3.13; install python3.12"
      "$PY" -m venv .venv
      .venv/bin/pip install --upgrade pip
      if [ "$(uname -s)" = Linux ] && [ "$GPU" = 1 ]; then
        .venv/bin/pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu126
      elif [ "$(uname -s)" = Linux ]; then
        .venv/bin/pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cpu
      else
        .venv/bin/pip install torch==2.14.1  # macOS / Windows: the default wheel
      fi
      .venv/bin/pip install -r sim/requirements.txt
    fi
    backend=cpu; [ "$GPU" = 1 ] && backend=gpu
    viewer=(); [ "$VIEWER" = 1 ] && viewer=(--viewer)
    cd sim
    echo "web view: http://localhost:${WEB_PORT}  (stop with Ctrl-C)"
    exec ../.venv/bin/python -m psr_sim --scenario "$SCENARIO" --robots "$N" --backend "$backend" \
      --http-port "$WEB_PORT" ${viewer[@]+"${viewer[@]}"}
    ;;

  ros)
    need_docker; GPU=0; configure_flavor
    export SIM_HOST=host.docker.internal
    "${COMPOSE[@]}" up -d --no-deps ros
    echo "ROS container up, connecting to the simulator on the host. Try: ./run.sh launch avoid"
    ;;

  *) usage; exit 1 ;;
esac
