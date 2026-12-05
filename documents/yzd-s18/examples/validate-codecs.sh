#!/bin/bash
set -euo pipefail
# Run with permission to access /dev/video*. Use a new output directory.
out=${1:?Usage: validate-codecs.sh NEW_OUTPUT_DIRECTORY}
mkdir "$out"
for codec in h264 hevc; do
    timeout -k 5 90 ffmpeg -nostdin -hide_banner -f lavfi -i testsrc2=size=1920x1080:rate=30 -frames:v 60 -pix_fmt nv12 -c:v "${codec}_v4l2m2m" -b:v 6M "$out/$codec.mp4" > "$out/encode-$codec.log" 2>&1
    timeout -k 5 90 ffmpeg -nostdin -hide_banner -c:v "${codec}_v4l2m2m" -i "$out/$codec.mp4" -pix_fmt nv12 -f framemd5 "$out/$codec-hardware.md5" > "$out/decode-$codec.log" 2>&1
    timeout -k 5 90 ffmpeg -nostdin -hide_banner -i "$out/$codec.mp4" -pix_fmt nv12 -f framemd5 "$out/$codec-software.md5" > "$out/software-$codec.log" 2>&1
    for mode in hardware software; do
        awk -F, '!/^#/ {gsub(/ /,"",$6); print $6}' "$out/$codec-$mode.md5" > "$out/$codec-$mode.hash"
    done
    [[ $(wc -l < "$out/$codec-hardware.hash") == 60 ]]
    diff "$out/$codec-hardware.hash" "$out/$codec-software.hash"
done
timeout -k 5 90 ffmpeg -nostdin -hide_banner -c:v hevc_v4l2m2m -i "$out/hevc.mp4" -pix_fmt nv12 -c:v h264_v4l2m2m -b:v 6M "$out/hevc-to-h264.mp4" > "$out/transcode.log" 2>&1
echo '60-frame H.264/HEVC pixel comparisons and hardware transcode passed.'
