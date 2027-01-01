#!/bin/bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
# This example requires separately built modules for this exact kernel.
[[ $(uname -r) == 6.18.18.c1278-trim ]] || {
    echo 'Rebuild and validate GPU/video modules for the running kernel.' >&2
    exit 1
}
modprobe panfrost
modprobe meson-vdec
modprobe amvenc_avc
modprobe amvenc_hevc
