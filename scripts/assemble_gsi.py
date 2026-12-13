#!/usr/bin/env python3
"""Assemble a merged Googlebook GSI rootfs from the extracted mica donor.

Layout preserved from the donor: /system (system-as-root), /system_ext and
/product as real root-level dirs (the donor symlinks /system/system_ext ->
/system_ext and /system/product -> /product). Adaptations mirror AluminumDSU.
"""
import pathlib, shutil, sys

W = pathlib.Path('/home/whiteman/outputs/googlebook-xun/work')
DON = W / 'donor-root'
GSI = W / 'gsi-root'

def log(*a): print(*a, flush=True)

def setprop(text, key, val):
    out, found = [], False
    for ln in text.splitlines():
        if ln.startswith(key + '='):
            out.append(f'{key}={val}'); found = True
        else:
            out.append(ln)
    if not found:
        out.append(f'{key}={val}')
    return '\n'.join(out) + '\n'

log('== copy donor system tree ==')
if GSI.exists():
    shutil.rmtree(GSI)
GSI.mkdir(parents=True)
shutil.copytree(DON / 'system', GSI, symlinks=True, dirs_exist_ok=True)
log('== merge system_ext ==')
shutil.copytree(DON / 'system_ext', GSI / 'system_ext', symlinks=True, dirs_exist_ok=True)
log('== merge product ==')
shutil.copytree(DON / 'product', GSI / 'product', symlinks=True, dirs_exist_ok=True)

log('== adaptations ==')
# skip_mount.cfg: system_ext + product live in this image, not separate partitions
cfg = GSI / 'system_ext/etc/init/config/skip_mount.cfg'
cfg.parent.mkdir(parents=True, exist_ok=True)
cfg.write_text('/product\n/system_ext\n')

# Authenticated adb (our host key) for early logs
ak = GSI / 'product/etc/security/adb_keys'
ak.parent.mkdir(parents=True, exist_ok=True)
ak.write_bytes(pathlib.Path('/home/whiteman/.android/adbkey.pub').read_bytes())

# Remove laptop-only overlays / tablet overrides that break or block desktop boot
for rel in [
    'product/overlay/DesktopServicesOverlay.apk',
    'product/overlay/LargeScreenConfigOverlay.apk',
    'product/overlay/SettingsDesktopMicaOverlay.apk',
    'product/overlay/GmsCoreOtaDesktopOverlay.apk',
    'product/etc/sysconfig/pixel_tablet_experience_2023.xml',
]:
    p = GSI / rel
    if p.exists():
        p.unlink(); log('  removed', rel)

# Props: debuggable + density + desktop
bp = GSI / 'system/build.prop'
t = bp.read_text()
for k, v in {
    'ro.debuggable': '1',
    'ro.adb.secure': '0',
    'ro.sf.lcd_density': '300',
    'trusty.security_vm.enabled': '0',
}.items():
    t = setprop(t, k, v)
bp.write_text(t)

# Stage markers for early-boot diagnostics
mk = GSI / 'system/etc/init/gsiport.rc'
mk.parent.mkdir(parents=True, exist_ok=True)
mk.write_text(
    'on early-init\n    write /metadata/gsi/dsu/MARK_early_init 1\n'
    'on post-fs\n    write /metadata/gsi/dsu/MARK_post_fs 1\n'
    'on boot\n    write /metadata/gsi/dsu/MARK_boot 1\n')

log('== build fs_config + file_contexts ==')
def cat(parts, out):
    with open(out, 'wb') as o:
        for p in parts:
            if not p.exists():
                sys.exit(f'missing {p}')
            o.write(p.read_bytes())

cat([DON/'system/system/etc/fs_config_dirs', DON/'system_ext/etc/fs_config_dirs', DON/'product/etc/fs_config_dirs'], W/'fs_config_dirs')
cat([DON/'system/system/etc/fs_config_files', DON/'system_ext/etc/fs_config_files', DON/'product/etc/fs_config_files'], W/'fs_config_files')
cat([DON/'system/system/etc/selinux/plat_file_contexts', DON/'system_ext/etc/selinux/system_ext_file_contexts', DON/'product/etc/selinux/product_file_contexts'], W/'file_contexts')
with open(W/'fs_config', 'wb') as o:
    o.write((W/'fs_config_dirs').read_bytes())
    o.write((W/'fs_config_files').read_bytes())

log('== done; rootfs at', GSI)
