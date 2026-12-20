# ROS 1 Noetic with the psr_hero workspace (bridge, examples, baselines, templates).
# Runs on amd64 and arm64. docker/compose.yml mounts ros_ws/ at /ws, so edits on the
# host are picked up without rebuilding; the copy below makes the image usable alone.
FROM ros:noetic-ros-base

LABEL org.opencontainers.image.source="https://github.com/verlab/hero_sim" \
      org.opencontainers.image.description="ROS 1 Noetic bridge and example nodes for the HeRo simulator" \
      org.opencontainers.image.licenses="MIT"
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1

# The ros:noetic image points apt at snapshots.ros.org, which can answer 403 Forbidden;
# packages.ros.org still serves Noetic for focal, so fall back to it when the update fails.
RUN if ! apt-get update; then \
      curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
         | gpg --dearmor -o /usr/share/keyrings/ros-archive-keyring.gpg \
      && echo 'deb [signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros/ubuntu focal main' \
         > /etc/apt/sources.list.d/ros1-snapshots.list \
      && apt-get update; \
    fi \
    && apt-get install -y --no-install-recommends \
      build-essential cmake python3-numpy python3-scipy python3-matplotlib \
      ros-noetic-rqt-graph ros-noetic-rqt-plot \
    && rm -rf /var/lib/apt/lists/*

COPY docker/ros-entrypoint.sh /ros-entrypoint.sh
COPY ros_ws/src /ws/src
RUN chmod +x /ros-entrypoint.sh

WORKDIR /ws
ENTRYPOINT ["/ros-entrypoint.sh"]
CMD ["roslaunch", "psr_hero", "bridge.launch"]
