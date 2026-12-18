#!/bin/sh
set -eu
umask 077
printf 'loomspan-lab\n' >/guest/etc/hostname
printf '127.0.0.1 localhost\n10.0.2.15 loomspan-lab\n' >/guest/etc/hosts
printf 'nameserver 192.0.2.1\n' >/guest/etc/resolv.conf
chmod 644 /guest/etc/hostname /guest/etc/hosts /guest/etc/resolv.conf
ssh-keygen -q -t ed25519 -N '' -f /run/client
cp /run/client.pub /guest/root/.ssh/authorized_keys
ssh-keygen -q -t ed25519 -N '' -f /guest/etc/ssh/ssh_host_ed25519_key
truncate -s 24G /lab.raw
mkfs.ext4 -q -m 1 -d /guest /lab.raw
exec qemu-system-x86_64 -accel kvm -cpu host -smp 4 -m 6144 -no-reboot \
    -nodefaults -display none -serial stdio -monitor none \
    -drive file=/lab.raw,format=raw,if=virtio,discard=unmap \
    -kernel /guest/boot/vmlinuz-* -initrd /guest/boot/initrd.img-* \
    -append 'root=/dev/vda rw console=ttyS0 net.ifnames=0 noresume quiet' \
    -nic user,model=virtio-net-pci,ipv6=off,restrict=on,hostfwd=tcp:127.0.0.1:2222-:22
