"""League server for hero_sim: fetch the teams' controllers from Git, check them, play every
match headless in Docker and publish standings, live view and logs on a web page.

    ./run.sh league league.json          continuous league (round robin, forever)
    ./run.sh league league.json --final  one round robin with the final tag of every team
    ./run.sh check projeto-final/        the same checks the server runs, for students

It needs only the Python standard library, git and Docker on the host.
"""
