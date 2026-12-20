# League server

The league server runs a class competition by itself. It fetches each team's controllers
from their Git repository every minute, checks them, plays every match headless in Docker
and publishes a web page with the standings, the version of each team, the result and the
logs of every match, and a live view of the match being played. Students fix their code,
push, and see the effect a few minutes later, without going through the teacher.

It needs one Linux machine with Docker and git (the images of `./run.sh setup`), and
Python 3.8 or newer. Each match uses about one CPU core.

## 1. What the teams hand in

Each team keeps a Git repository with one folder (`final-project/` in the example) that
holds one file per game: `sumo.py`, `ctf.py` and `soccer.py`. Each file is a complete ROS
node, like the templates, and the same file plays on both sides (the launch parameters
say which robot or team it drives). A push to the branch (`main` by default) is a new
version; a tag (`final` by default) marks the version for the final.

Students check their files with the same rules the server applies:

```bash
./run.sh check final-project/
```

```text
ok    final-project/sumo.py
FAIL  final-project/ctf.py
      line 3: import of 'subprocess' is not allowed
FAIL  final-project/soccer.py
      missing file soccer.py
```

The rules: valid Python 3.8 syntax (the interpreter of ROS Noetic); imports limited to the
standard library, `numpy`, `rospy`, the ROS message packages and `psr_hero`; no
`subprocess`, `socket`, `multiprocessing`, `ctypes`, `os.system` and similar; at most 5 MB
per file. They live in `league/hero_league/check.py`.

Students try a file against the baseline, or against another version, with

```bash
./run.sh demo sumo final-project/sumo.py
./run.sh demo sumo final-project/sumo.py robot1:=old/sumo.py
./run.sh demo soccer final-project/soccer.py red:=soccer_baseline.py
```

## 2. Configure the league

Copy `league/league.example.json` and list the teams:

```json
{
  "title": "Robotic Systems 2026/2: HeRo league",
  "games": ["sumo", "ctf", "soccer"],
  "folder": "final-project",
  "branch": "main",
  "final_tag": "final",
  "poll_seconds": 60,
  "duration": {"sumo": 120, "ctf": 90, "soccer": 90},
  "sumo_first_to": 2,
  "noise": true,
  "workers": 1,
  "port": 8800,
  "teams": [
    {"name": "Team A", "repo": "https://github.com/student-a/hero-project.git"},
    {"name": "Team B", "repo": "git@github.com:student-b/hero-project.git", "branch": "league"},
    {"name": "Baseline", "baseline": true, "podium": false}
  ]
}
```

| Key | Meaning |
|---|---|
| `games` | games of the league (`sumo`, `ctf`, `soccer`) |
| `folder` | folder of each repository with `<game>.py` (`""` = top level) |
| `branch`, `final_tag` | what the league and the final fetch; a team can override `branch` |
| `poll_seconds` | how often the repositories are fetched |
| `duration` | simulated seconds per match and game |
| `sumo_first_to` | a sumo match ends as soon as a robot wins this many rounds |
| `noise` | sensor noise on (as in `./run.sh demo`) |
| `workers` | matches played at the same time (one CPU core each) |
| `host`, `port` | address of the web page (`127.0.0.1:8800`: only this machine; see Tailscale below) |
| `data` | folder of the results (`league_data/` next to the config file) |
| `points` | points per win, draw and loss (3, 1, 0) |

A team comes from `repo` (a Git URL), `path` (a local folder, e.g. the teacher's
reference agent) or `baseline: true` (the baselines of `psr_hero`). With
`"podium": false` the team plays every match but is listed apart.

**Private repositories.** The server fetches without asking for a password. Either the
teams add the teacher's GitHub account as a collaborator and the server machine has that
account's SSH key (use `git@github.com:...` URLs), or each team adds a read-only
[deploy key](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys)
of the server machine. A team whose repository cannot be fetched is shown in red on the
page with the reason, and the others keep playing.

## 3. Run it

```bash
./run.sh setup                      # once: the images
./run.sh league league.json         # the league, round robin after round robin
```

```text
[league] Robotic Systems 2026/2: HeRo league: 3 teams, league (branch 'main', every 60 s)
[league] web page: http://localhost:8800
[league] Team A: version 93eaef9750fb
[league] Team B: version 1c0d2e44a1b7 (check failed: ctf)
[league] cycle 1: 9 matches
[league] 00001 sumo: team-a 2 x 0 team-b
```

Each cycle plays every pair of teams once in every game; sides swap from one cycle to the
next. A match uses the latest version of each team at the moment it starts, so a push in
the middle of a match counts from the next one. In the league, a team whose file fails the
check skips that game until a new version passes. `Ctrl-C` stops the server and removes
the containers of the match being played, which is not counted. Results are kept in
`league_data/`, so the server can be restarted at any time.

The final is one round robin with the version tagged `final` of every team:

```bash
./run.sh league league.json --final
```

In the final, a missing or invalid file loses the match. The results go to
`league_data/final/`, apart from the league.

### How a match is played

Two containers per match, on a Docker network without internet access: the simulator
(no window) and ROS, with roscore, the bridge and the nodes of both teams. Each team's
files are mounted read-only, and each team's output goes to its own log. The clock starts
with a reset of the score once both teams' nodes are up, and the server reads the score
from the referee. A match that cannot be played for reasons that are not the teams' fault
(the simulator does not start, the machine is too slow) is shown on the page and not
counted.

!!! warning "What the checks do not catch"
    The checks are static. They do not stop a node from publishing on the other team's
    topics or from slowing the machine down with heavy computation. Read the code of the
    finalists, and say in the rules that doing so disqualifies the team.

## 4. The web page

- **Standings**: points (3 per win, 1 per draw) and, per game, wins/draws/losses and the
  score (wins + draws/2) / matches.
- **Teams**: the commit being played, its message and age, and the check of each file
  (click a failure to see why).
- **Matches**: the latest 300, with the score, a note when a team's log has a Python
  traceback, and links to the log of each team and of the simulator.
- **Now playing**: a link to the live view of the match being played.

The same data is available as JSON at `/api/state`. The page is read-only: spectators
cannot reset a match.

## 5. Open the page to the class with Tailscale

[Tailscale](https://tailscale.com/) gives the server machine an HTTPS address that works
from anywhere, without opening ports on the university network.

1. Install Tailscale on the server machine and log in:

    ```bash
    curl -fsSL https://tailscale.com/install.sh | sh
    sudo tailscale up
    ```

2. In the [admin console](https://login.tailscale.com/admin/dns), turn on **MagicDNS**
   and **HTTPS certificates**. The machine gets a name like `ryzen.tail1234.ts.net`.

3. Publish the page. Pick one:

    === "Only the class (tailnet)"

        Students install Tailscale and join your tailnet (invite them, or share the
        machine with their accounts from the admin console):

        ```bash
        sudo tailscale serve --bg --https=10000 http://127.0.0.1:8800
        ```

    === "Anyone with the link (Funnel)"

        No Tailscale needed on the students' side. Funnel must be allowed for the machine
        in the access controls of the tailnet; it accepts the ports 443, 8443 and 10000:

        ```bash
        sudo tailscale funnel --bg --https=10000 http://127.0.0.1:8800
        ```

    The page is then at `https://<machine>.<tailnet>.ts.net:10000/`, for example
    `https://ryzen.tail1234.ts.net:10000/`.

4. Check and stop:

    ```bash
    tailscale serve status        # or: tailscale funnel status
    sudo tailscale serve --https=10000 off
    ```

Keep `host` at `127.0.0.1` in the configuration: Tailscale reaches the page locally, and
nobody on the local network reaches it directly.

### Keep it running

To keep the league up during the semester, run it as a service that restarts with the
machine (replace the user and the paths):

```ini
# /etc/systemd/system/hero-league.service
[Unit]
Description=hero_sim league
After=docker.service network-online.target

[Service]
User=teacher
WorkingDirectory=/home/teacher/hero_sim
ExecStart=/home/teacher/hero_sim/run.sh league /home/teacher/league.json
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now hero-league
journalctl -u hero-league -f
```
