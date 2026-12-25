# The learner's machine. No Docker client, no compilers, no setuid binaries.
ARG BASE=debian:trixie-slim
FROM ${BASE}
RUN apt-get update \
 && apt-get install -y --no-install-recommends bash bash-completion ca-certificates curl git iproute2 jq less nano ncurses-term \
      netcat-openbsd procps psmisc python3 python3-yaml vim-tiny \
 && rm -rf /var/lib/apt/lists/* \
 && find / -xdev -perm /6000 -type f -exec chmod a-s {} + \
 && (getent passwd 1000 >/dev/null || useradd -u 1000 -m -s /bin/bash student)
COPY bashrc /etc/profile.d/academy.sh
USER 1000:1000
WORKDIR /home/student
CMD ["sleep", "3600"]
