#!/usr/bin/python3
"""Run one argv in the disposable guest over the container's private loopback."""
import os
import shlex
import sys

os.execvp("ssh", ["ssh", "-T", "-oBatchMode=yes", "-oConnectTimeout=5",
                  "-oStrictHostKeyChecking=accept-new", "-oUserKnownHostsFile=/run/known_hosts",
                  "-i", "/run/client", "-p", "2222", "root@127.0.0.1",
                  "export KUBECONFIG=/etc/rancher/k3s/k3s.yaml "
                  "CRI_CONFIG_FILE=/var/lib/rancher/k3s/agent/etc/crictl.yaml; exec "
                  + shlex.join(sys.argv[1:])])
