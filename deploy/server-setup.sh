#!/usr/bin/env bash
# Prepare a fresh Ubuntu 24.04 server. Safe to run again. From your machine:
#   ssh deploy@HOST 'sudo bash -s' < deploy/server-setup.sh
set -euo pipefail

REPOSITORY=https://github.com/nateyuel/cited.git
ROOT=/srv/cited

main() {
    [ "$(id -u)" = 0 ] || { echo "run this with sudo" >&2; exit 1; }
    local user=${SUDO_USER:?run this with sudo from the account that will deploy}
    export DEBIAN_FRONTEND=noninteractive

    echo "== packages"
    apt-get update -q
    apt-get install -yq ca-certificates curl git unattended-upgrades

    echo "== docker"
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    chmod a+r /etc/apt/keyrings/docker.asc
    # shellcheck source=/dev/null
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc]" \
        "https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
        > /etc/apt/sources.list.d/docker.list
    apt-get update -q
    apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    systemctl enable --now docker
    usermod -aG docker "$user"

    echo "== swap"
    # Room for image builds on a 4 GB server.
    if [ ! -f /swapfile ]; then
        fallocate -l 2G /swapfile
        chmod 600 /swapfile
        mkswap /swapfile
        swapon /swapfile
        echo "/swapfile none swap sw 0 0" >> /etc/fstab
    fi

    echo "== ssh: keys only, no root login"
    # sshd keeps the first value it reads, so this file has to sort first.
    printf '%s\n' "PasswordAuthentication no" "KbdInteractiveAuthentication no" \
        "PermitRootLogin no" > /etc/ssh/sshd_config.d/00-cited.conf
    sshd -t
    # On demand through ssh.socket in 24.04, so the service may not be running.
    systemctl try-reload-or-restart ssh

    echo "== automatic security updates"
    printf '%s\n' 'APT::Periodic::Update-Package-Lists "1";' \
        'APT::Periodic::Unattended-Upgrade "1";' > /etc/apt/apt.conf.d/20auto-upgrades
    # Containers come back by themselves after the reboot.
    printf '%s\n' 'Unattended-Upgrade::Automatic-Reboot "true";' \
        'Unattended-Upgrade::Automatic-Reboot-Time "02:00";' > /etc/apt/apt.conf.d/52cited-reboot

    echo "== application"
    install -d -o "$user" -g "$user" "$ROOT" "$ROOT/backups" /srv/sites
    if [ ! -d "$ROOT/app/.git" ]; then
        sudo -u "$user" git clone -q "$REPOSITORY" "$ROOT/app"
    fi
    echo "15 1 * * * $user $ROOT/app/deploy/backup.sh" > /etc/cron.d/cited-backup

    echo "done. Log out and in again so the docker group applies."
}

# Read the whole script before running any of it: apt would otherwise eat the rest of
# a script piped in on stdin.
main "$@" < /dev/null
