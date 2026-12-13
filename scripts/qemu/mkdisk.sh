#!/usr/bin/env bash
# Build a QEMU-bootable disk from the emulator A17-desktop partitions and boot it on -M virt -cpu cortex-a72 (v8.0).
set -euo pipefail
W=/home/whiteman/outputs/googlebook-xun/work
E=/home/whiteman/Android/Sdk/system-images/android-37.1/android-desktop/arm64-v8a
Q=$W/qemu
O=$Q/out
mkdir -p "$O"

echo "== unpack kernel/ramdisk =="
[ -f "$Q/kernel-ranchu.Image" ] || gunzip -c "$E/kernel-ranchu" > "$Q/kernel-ranchu.Image"
[ -f "$Q/ramdisk.cpio" ] || lz4 -d -f "$E/ramdisk.img" "$Q/ramdisk.cpio"

echo "== build super.img =="
SYS=$W/a17d/parts/system.img; SDE=$W/a17d/parts/system_ext.img; PRD=$W/a17d/parts/product.img; VND=$W/a17d/parts/vendor.img
# system_dlkm: extract from super if present, else empty placeholder
SDLK=$W/a17d/parts/system_dlkm.img
[ -f "$SDLK" ] || SDLK=$W/a17d/allparts/system_dlkm.img
if [ ! -f "$SDLK" ]; then
  truncate -s 1M "$Q/empty_sdlk.img"; mkfs.ext4 -q -F -L system_dlkm "$Q/empty_sdlk.img" >/dev/null 2>&1 || true
  SDLK=$Q/empty_sdlk.img
fi
lpmake --metadata-size 65536 --super-name super --metadata-slots 2 \
  --device super:4831838208 \
  --group emulator_dynamic_partitions:4700000000 \
  --partition system:readonly:"$(stat -c%s "$SYS")":emulator_dynamic_partitions \
  --partition system_ext:readonly:"$(stat -c%s "$SDE")":emulator_dynamic_partitions \
  --partition product:readonly:"$(stat -c%s "$PRD")":emulator_dynamic_partitions \
  --partition vendor:readonly:"$(stat -c%s "$VND")":emulator_dynamic_partitions \
  --partition system_dlkm:readonly:"$(stat -c%s "$SDLK")":emulator_dynamic_partitions \
  --image system="$SYS" --image system_ext="$SDE" --image product="$PRD" \
  --image vendor="$VND" --image system_dlkm="$SDLK" \
  --output "$O/super.img"
SUPER=$(stat -c%s "$O/super.img")
echo "super=$SUPER"

echo "== metadata + userdata =="
rm -f "$O/metadata.img" "$O/userdata.img"
mkfs.ext4 -q -F -L metadata "$O/metadata.img" 16M
truncate -s 4G "$O/userdata.img"; mkfs.ext4 -q -F -O ^encrypt,^verity,^quota -L userdata -b 4096 "$O/userdata.img"

echo "== disk.raw GPT =="
MB=$((1<<20))
SUPER_MB=$(( (SUPER + MB - 1) / MB + 1 ))
rm -f "$O/disk.raw"; truncate -s $(( (1 + SUPER_MB + 16 + 4096 + 8) * MB )) "$O/disk.raw"
sfdisk "$O/disk.raw" >/dev/null <<EOF
label: gpt
start=2048, size=2048, name="vbmeta"
size=$((SUPER_MB*2048)), name="super"
size=$((16*2048)), name="metadata"
size=$((4096*2048)), name="userdata"
EOF
off() { sfdisk -J "$O/disk.raw" | python3 -c "import json,sys;d=json.load(sys.stdin)['partitiontable']['partitions'];print([p for p in d if p['name']=='$1'][0]['start'])"; }
dd if=/dev/zero of="$O/disk.raw" bs=512 seek="$(off vbmeta)" count=2048 conv=notrunc status=none
dd if="$O/super.img" of="$O/disk.raw" bs=512 seek="$(off super)" conv=notrunc status=none
dd if="$O/metadata.img" of="$O/disk.raw" bs=512 seek="$(off metadata)" conv=notrunc status=none
dd if="$O/userdata.img" of="$O/disk.raw" bs=512 seek="$(off userdata)" conv=notrunc status=none
rm -f "$O/super.img" "$O/metadata.img" "$O/userdata.img"

echo "== initrd =="
R=$Q/rd; rm -rf "$R"; mkdir -p "$R/_extra/first_stage_ramdisk" "$R/_extra/lib/modules"
debugfs -R "cat /etc/fstab.ranchu" "$VND" > "$R/_extra/first_stage_ramdisk/fstab.ranchu" 2>/dev/null
sed -i -E \
  -e 's#^/dev/block/vdc #/dev/block/by-name/userdata #' \
  -e 's#^/dev/block/platform/[^ ]*/by-name/metadata#/dev/block/by-name/metadata#' \
  -e '/\s\/data\s/ s/,fileencryption=[^,]*//; s/,keydirectory=[^,]*//; s/,checkpoint=block//' \
  "$R/_extra/first_stage_ramdisk/fstab.ranchu"
for m in virtio_pci_modern_dev virtio_pci_legacy_dev virtio_pci virtio_blk; do
  cp "$Q/sdlkimg/lib/modules/$m.ko" "$R/_extra/lib/modules/" 2>/dev/null || true
done
printf '%s\n' virtio_pci_modern_dev.ko virtio_pci_legacy_dev.ko virtio_pci.ko virtio_blk.ko > "$R/_extra/lib/modules/modules.load"
cat > "$R/_extra/lib/modules/modules.dep" <<'DEP'
virtio_pci_modern_dev.ko:
virtio_pci_legacy_dev.ko:
virtio_pci.ko: virtio_pci_modern_dev.ko virtio_pci_legacy_dev.ko
virtio_blk.ko: virtio_pci.ko
DEP
: > "$R/_extra/lib/modules/modules.softdep"; : > "$R/_extra/lib/modules/modules.alias"
cp /home/whiteman/.android/adbkey.pub "$R/_extra/adb_keys"
cp "$R/_extra/first_stage_ramdisk/fstab.ranchu" "$R/_extra/fstab.ranchu"
cp -r "$R/_extra/lib" "$R/_extra/first_stage_ramdisk/" 2>/dev/null || true
# One fakeroot session: extract (keeps /dev device nodes) then merge extras and repack
fakeroot bash -c '
  set -e
  cd "'"$R"'"
  cpio -idm --quiet < "'"$Q"'/ramdisk.cpio"
  cp -a _extra/. .
  rm -rf _extra
  mkdir -p dev proc sys mnt metadata
  find . | sort | cpio -o -H newc -R 0:0 --quiet
' > "$O/initrd.img"
ls -lh "$O"
ls -l "$R/dev"
echo "DONE"
