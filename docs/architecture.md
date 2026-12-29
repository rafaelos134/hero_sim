# Simulator architecture

![Architecture](assets/architecture.svg)

hero_sim has two processes that talk over one TCP connection:

1. **The simulator** (`sim/psr_sim`, Python 3.10+, Genesis): physics, lidar, scenario and
   referee, optional web view. It knows nothing about ROS.
2. **The ROS bridge** (`ros_ws/src/psr_hero/scripts/hero_bridge.py`, ROS 1 Noetic,
   Python 3.8): translates the simulator state into ROS topics, adds sensor noise and
   forwards velocity commands.

Splitting them keeps the heavy dependencies (PyTorch, Genesis) out of the ROS image, lets
the simulator run natively on macOS with its 3D window while ROS stays in Docker, and
makes the bridge replaceable (a ROS 2 bridge only needs to speak the same protocol).

## Simulator modules

| Module | Role |
|---|---|
| `__main__.py` | command line: `python -m psr_sim --scenario soccer --http-port 8000 [--viewer] [--fast]` |
| `world.py` | Genesis scene: arena, robots (URDF built on the fly from the HeRo meshes), ball, flags; velocity control, stepping, lidar, captions in the 3D window |
| `geometry.py` | the lidar model: vectorised ray casts against circles and segments |
| `scenarios/` | one class per scenario (arena, spawn, referee, public state), registered in `SCENARIOS` |
| `server.py` | `Hub`: TCP server for the bridge and the real-time loop |
| `web.py`, `web/index.html` | HTTP server and the top-down canvas view |

### Planar bodies with 3D contact

Every movable body hangs from a fixed anchor through two prismatic joints and one
revolute joint (x, y, yaw), so the motion is planar while Genesis still resolves 3D
contacts between the meshes and primitive shapes. Robots are driven by a velocity
controller on those joints with a force limit (traction), which keeps the
differential-drive constraint and makes pushing contests realistic. In `sumo` a fourth,
vertical joint lets a robot fall off the raised ring.

### Main loop

`Hub.run` repeats, paced to real time (or as fast as possible with `--fast`):

1. read the state of all bodies and cast the 8 lidar beams of each robot;
2. run the referee (`Scenario.referee`); an `Event` freezes the game for a moment and
   then teleports bodies back to the spawn poses;
3. apply the latest velocity commands (zero after 0.5 s without a command, or while
   frozen or held);
4. step the physics twice (2 × 10 ms);
5. broadcast the state to every connected bridge and keep it for the web view.

## Protocol between simulator and bridge

TCP, port 11312, one JSON object per line (UTF-8, `\n`-terminated).

Simulator → bridge:

```json
{"type": "layout", "layout": {"version": "1.0.0", "scenario": "sumo", "title": "Sumo",
  "arena": {"shape": "circle", "r": 0.4}, "statics": [...], "colors": [[...], [...]],
  "teams": [null, null], "puck": null}}
{"type": "state", "t": 12.34, "robots": [{"id": 0, "x": -0.1, "y": 0.02, "yaw": 0.1,
  "z": 0.06, "v": 0.12, "w": 0.3, "ranges": [0.5, ...], "color": [...], "held": false}, ...],
  "puck": null, "goals": [null, null], "markers": [], "message": "", "game": {"wins": [0, 0], ...}}
```

`layout` is sent once on connection; `state` follows at 50 Hz. Bridge → simulator:

```json
{"type": "cmd_vel", "id": 0, "lin": 0.15, "ang": -0.8}
{"type": "led", "id": 0, "r": 1.0, "g": 0.2, "b": 0.2}
```

Any program that speaks TCP and JSON can replace the bridge: a ROS 2 node, a Jupyter
notebook, or a test harness.

## Web view

With `--http-port P` the simulator serves:

| Path | Method | Content |
|---|---|---|
| `/` | GET | the canvas view |
| `/layout` | GET | the layout JSON (static arena, colours, version) |
| `/state` | GET | the latest state JSON |
| `/reset` | POST | restart the scenario and the score |
| `/goal` | POST | `{"id": 0, "x": 0.3, "y": -0.2}` moves a goal (`goto`) |

![Web view](assets/media/web-soccer.png){ .shot }

## Deployment variants

| Variant | Simulator | ROS | View |
|---|---|---|---|
| `./run.sh up/demo` | container `hero-sim-sim` | container `hero-sim-ros` | browser, port 8765 |
| `./run.sh native` + `./run.sh ros` | host `.venv` | container | Genesis window and browser |
| student kit | container with X11 (Linux, WSL2) or host `.venv` (macOS) | container | Genesis window |

## Around the simulator

Two parts of the platform reuse the simulator without changing it:

- the **league server** (`league/hero_league`) starts one headless simulator container and
  one ROS container per match, on a Docker network without internet access, with the team
  files mounted read-only; it reads the score from `/state` like the web view
  ([League server](league.md));
- the **batched training environment** (`rl/sumo_env.py`) imports the robot builder, the
  gains and the force limits of `world.py` and replays the referee's order of checks, with
  thousands of rings in one Genesis scene ([Reinforcement learning](reinforcement-learning.md)).

## Adding a scenario

1. Create `sim/psr_sim/scenarios/<name>.py` with a subclass of `Scenario`: set `name`,
   `title`, `robots_allowed`, `arena`, and implement `statics`, `spawn`, `referee`,
   `public` and `scoreboard` (plus `puck_spec`, `flags`, `platform` or `goals` if needed).
2. Register it in `scenarios/__init__.py`.
3. Add `<name>.launch`, a template and an example or baseline to `ros_ws/src/psr_hero`, a
   branch in `run.sh` `default_robots`, and unit tests of the referee in
   `tests/test_scenarios.py`.
