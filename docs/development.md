# Development

## Repository layout

```
run.sh                  entry point
docker/                 sim.Dockerfile (slim, cpu|gpu), ros.Dockerfile, compose files
sim/psr_sim/            simulator package (version in __init__.py)
ros_ws/src/psr_hero/    ROS package: bridge, noise model, utils, examples, baselines, templates,
                        run_file.py (any controller file), hero_real_adapter.py (real robots)
league/hero_league/     league server (standard library only): Git, checks, matches, web page
rl/                     reinforcement learning for sumo: batched Genesis env, PPO, export
kit/                    student kit sources
tests/                  pytest suite, headless runs, Docker end-to-end script
tools/                  build_kit.sh, render_media.py, capture_web.mjs, frames_to_gif.py
docs/                   this site (MkDocs Material)
.github/workflows/      ci.yml, docs.yml, release.yml
```

## Tests

| Command | What it checks | Needs |
|---|---|---|
| `pytest` | lidar geometry, referees of all scenarios, noise model, examples/baselines/templates, launch files, league (checks, schedule, standings, Git snapshots), version consistency | Python 3.10+, `numpy`, `pytest`, `git` |
| `ruff check .` | lint (pyflakes, pycodestyle, import order, bugbear) | `ruff` |
| `shellcheck -S warning run.sh kit/run.sh tools/*.sh tests/*.sh docker/*.sh` | shell scripts | `shellcheck` |
| `python tests/headless.py <scenario>` | controllers against the real physics, faster than real time, no ROS | Genesis (`.venv` or the simulator image) |
| `tests/e2e.sh <scenario> [seconds] [launch args]` | simulator + bridge + nodes in Docker, topics present, node alive | Docker, images built |
| `mkdocs build --strict` | documentation | `mkdocs-material` |

```bash
python -m venv .venv-dev && . .venv-dev/bin/activate
pip install pytest numpy ruff mkdocs-material
pytest && ruff check . && mkdocs build --strict
```

The unit tests import the simulator modules that do not need Genesis (`geometry`,
`scenarios`) and load the ROS scripts with the ROS modules replaced by mocks, so they
run anywhere in a second.

End-to-end examples:

```bash
./run.sh setup
tests/e2e.sh avoid 20
tests/e2e.sh sumo 30 robot0:=template robot1:=baseline
tests/e2e.sh ctf 30 blue:=template red:=baseline
```

## Continuous integration

`ci.yml` runs on every push and pull request:

- **lint**: ruff and shellcheck;
- **tests**: pytest on Python 3.10 and 3.12;
- **ros**: `catkin_make` and `catkin_lint` of `psr_hero` in `ros:noetic`, plus a Python
  syntax check of every script with the Noetic interpreter;
- **docs**: `mkdocs build --strict`;
- **docker**: builds the ROS image and the CPU simulator image, then starts the simulator
  headless and checks that it answers on the web port.

`docs.yml` builds the site and deploys it to GitHub Pages on every push to `main` and on
release tags. The address follows the repository (`https://<owner>.github.io/<repo>/`), so a
fork publishes its own copy: enable it once in **Settings → Pages → Source: GitHub
Actions**, then run the *Docs* workflow (or push to `main`).

To try the league server locally, point a configuration at a local Git repository
(`"repo": "file:///path/to/repo"`) or a folder (`"path"`) and run `./run.sh league`; the
matches need the Docker images of `./run.sh setup`.

## Versioning and releases

The project follows [Semantic Versioning](https://semver.org/). The single source of
truth is `__version__` in `sim/psr_sim/__init__.py`; `run.sh --version`, the web view, the
simulator banner and the kit read it from there. A unit test checks that both
`package.xml` files, `CHANGELOG.md` and `CITATION.cff` carry the same version.

To release version `X.Y.Z`:

1. Update `__version__`, the `<version>` of `ros_ws/src/psr_hero/package.xml` and
   `kit/exercises/package.xml`, and `version`/`date-released` in `CITATION.cff`.
2. Move the `[Unreleased]` notes of `CHANGELOG.md` into a new `## [X.Y.Z] - YYYY-MM-DD`
   section and update the links at the bottom.
3. Commit on `main`, wait for CI, then tag and push:

    ```bash
    git tag -a vX.Y.Z -m "hero_sim X.Y.Z"
    git push origin vX.Y.Z
    ```

`release.yml` then:

- checks that the tag matches `__version__`;
- builds the student kit with `tools/build_kit.sh` and creates the GitHub release with
  the notes of that version from `CHANGELOG.md` and the kit zip attached;
- builds the CPU simulator image and the ROS image for `linux/amd64` and `linux/arm64`
  (native runners), pushes them to `ghcr.io/verlab/hero_sim-sim` and
  `ghcr.io/verlab/hero_sim-ros` with the tags `X.Y.Z`, `X.Y` and `latest`.

The packages are private to the organization; `./run.sh setup --pull` uses them
after `docker login ghcr.io` with an account that has access.

## Documentation media

The GIFs and stills are rendered from the simulator itself, not drawn:

```bash
# 3D GIF + still per scenario (offscreen Genesis camera, EGL, inside the simulator image)
docker run --rm -v "$PWD:/repo" -w /repo -e PYOPENGL_PLATFORM=egl hero-sim-sim:cpu \
    python tools/render_media.py --out docs/assets/media

# web view screenshots (Playwright), with a scenario running on port 8765
./run.sh demo soccer --no-open &
docker run --rm --network host -v "$PWD:/repo" -w /repo mcr.microsoft.com/playwright:v1.48.2-noble \
    bash -c "npm i -s playwright@1.48.2 && node tools/capture_web.mjs http://localhost:8765 docs/assets/media/web-soccer"
```

`tools/render_media.py` drives the scenarios with the same controllers as
`tests/headless.py` (examples for `avoid` and `goto`, baselines for the games) and draws
the scoreboard, the referee's message and the `goto` goals on each frame. Each shot is a
fixed window of a seeded run; the script fails if the expected outcome (a goal, a point,
a robot pushed off the ring) is not announced by the referee inside the window, or if the
`avoid` robot gets closer than 10 cm to anything. The sumo figure uses `ChargeDemo`, a
small demo driver defined in the script for the figure only (it is not a sumo strategy).
