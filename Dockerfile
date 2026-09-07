# The console, as the one service in `monitoring` that is always up.
#
# It was a foreground process in somebody's terminal, which is a fine way to run
# a tool and a bad way to keep one: close the tab, reboot the Mac, and the thing
# that answers "what is running, what failed, what is open" is the thing that
# is not running. In the Compose project it restarts with Docker.
#
# The source is NOT copied in — the project is bind-mounted at /repo, and the
# console reads that project's .console/ off disk on every request. Editing
# tools/console/*.py and restarting the container is the whole edit loop, and
# there is no image to rebuild when a script is added.
#
# COCKPIT_PROJECT names the project inside the container. It is the one thing
# that has to change to point this image at a different repository — mount it
# at a different path and set this to match.
#
# What it can do in here: the boards, the logs (the host's own containers,
# through the mounted socket), health, git, and every script that is really
# docker or curl. What it cannot do is the Mac — see runner.blocked().
FROM python:3.12-slim

# The client only. The daemon is the host's, reached over the mounted socket;
# apt's docker.io would drag in a daemon this container must never start.
# The plugins come too: `docker compose` is a plugin, not a subcommand, and
# three of the registry's scripts are docker compose calls.
COPY --from=docker:27-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker:27-cli /usr/local/libexec/docker/cli-plugins/ /usr/local/libexec/docker/cli-plugins/

RUN apt-get update && apt-get install -y --no-install-recommends \
        git curl ca-certificates openssh-client rsync \
    && rm -rf /var/lib/apt/lists/* \
    # Pillow is the one optional import in the tool: with it, a screenshot
    # attached through the browser is flattened and capped the same way the CLI
    # does it, and without it the file is simply stored as it arrived. The
    # console is stdlib-only by design, so this is the image's dependency
    # rather than the code's.
    && pip install --no-cache-dir 'pillow>=11,<12' \
    # The bind-mounted repo is owned by the Mac's user, not this container's, and
    # git refuses to read a tree it thinks somebody else owns. health.repo()
    # shells out to git on every poll, so without this the home page shows no
    # branch and no commit and gives no clue why.
    && git config --global --add safe.directory /repo

# Compose names a project after the directory it is run from, and in here that
# directory is /repo. Without this, `docker compose up -d` would not bring up
# the local stack — it would build a second one called `repo-*` beside it, with
# a second postgres fighting for 5432. The host runs the same file from
# .../trynbuy, so this is the name to keep answering to.
ENV COMPOSE_PROJECT_NAME=trynbuy \
    COCKPIT_PROJECT=/repo \
    CONSOLE_HOST=0.0.0.0 \
    CONSOLE_PORT=7777 \
    CONSOLE_IN_CONTAINER=1 \
    PYTHONUNBUFFERED=1 \
    PAGER=cat \
    GIT_PAGER=cat

WORKDIR /repo
EXPOSE 7777

# --no-open: there is no browser in here to open.
CMD ["python3", "tools/console/serve.py", "--no-open"]
