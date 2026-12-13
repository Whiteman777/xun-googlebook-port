#!/usr/bin/env python3
"""Build the gbos hybrid for xun: emulator A17-desktop base (ARMv8.0-safe) + mica Googlebook Java layer.

Edits the emulator ext4 partition images in place with debugfs (rootless), then (step 2) re-signs
build-key APKs with AOSP test keys and (step 3) assembles super.img.
"""
import os, re, subprocess, shutil, sys, hashlib, tempfile

W = '/home/whiteman/outputs/googlebook-xun/work'
H = f'{W}/hybrid'
BT = '/home/whiteman/Android/Sdk/build-tools/37.0.0'
APKSIGNER = f'{BT}/apksigner'
ZIPALIGN = f'{BT}/zipalign'
M = f'{W}/donor-root'          # mica: M/system/system = /system, M/system_ext, M/product
KEYS = f'{H}/keys'
STAGE = f'{H}/work'
os.makedirs(f'{STAGE}/imgs', exist_ok=True)
os.makedirs(f'{H}/out', exist_ok=True)

def log(*a): print(*a, flush=True)

# ---------------- debugfs helpers ----------------
def dbg_list(img, path):
    out = subprocess.run(['debugfs', '-R', f'ls -l {path}', img], capture_output=True, text=True).stdout
    entries = []
    for line in out.splitlines():
        m = re.match(r'\s*(\d+)\s+([0-7]+)\s+\(\d+\)\s+\d+\s+\d+\s+\d+\s+\S+\s+\S+\s+(.+?)\s*$', line)
        if not m: continue
        name, mode = m.group(3), m.group(2)
        if name in ('.', '..'): continue
        entries.append((name, mode))
    return entries

def rmtree_cmds(img, path):
    cmds = []
    for name, mode in dbg_list(img, path):
        p = f'{path}/{name}'
        if mode.startswith('4'):
            cmds += rmtree_cmds(img, p)
        else:
            cmds.append(f'rm {p}')
    cmds.append(f'rmdir {path}')
    return cmds

class Img:
    def __init__(self, img):
        self.img = img; self.cmds = []
    def mkdir(self, p, mode=0o40755, uid=0, gid=0, label='u:object_r:system_file:s0'):
        self.cmds.append(f'mkdir {p}')
        self.cmds += [f'set_inode_field {p} mode 0{mode:o}', f'set_inode_field {p} uid {uid}',
                      f'set_inode_field {p} gid {gid}', f'ea_set {p} security.selinux "{label}\\0"']
    def rm(self, p): self.cmds.append(f'rm {p}')
    def rmtree(self, p): self.cmds += rmtree_cmds(self.img, p)
    def addfile(self, host, dst, mode=None, uid=None, gid=None, label='u:object_r:system_file:s0'):
        st = os.stat(host)
        mode = st.st_mode if mode is None else mode
        uid = st.st_uid if uid is None else uid
        gid = st.st_gid if gid is None else gid
        self.cmds.append(f'rm {dst}')
        self.cmds.append(f'write {host} {dst}')
        self.cmds += [f'set_inode_field {dst} mode 0{mode:o}', f'set_inode_field {dst} uid {uid}',
                      f'set_inode_field {dst} gid {gid}', f'ea_set {dst} security.selinux "{label}\\0"']
    def mirror(self, hostdir, dstprefix, label='u:object_r:system_file:s0'):
        # replace dstprefix entirely (skip symlinks; debugfs can't create them)
        self.rmtree(dstprefix)
        self.mkdir(dstprefix)
        dirs, files = [], []
        for root, ds, fs in os.walk(hostdir):
            ds.sort(); fs.sort()
            for d in ds:
                p = os.path.join(root, d)
                if os.path.islink(p):
                    continue
                dirs.append(p)
            for f in fs:
                files.append(os.path.join(root, f))
        for d in dirs:
            rel = os.path.relpath(d, hostdir)
            self.mkdir(f'{dstprefix}/{rel}')
        for f in files:
            if os.path.islink(f):
                log(f'  skip symlink {f}')
                continue
            rel = os.path.relpath(f, hostdir)
            self.addfile(f, f'{dstprefix}/{rel}', label=label)
    def commit(self):
        cf = f'{STAGE}/dbg-{os.path.basename(self.img)}.txt'
        with open(cf, 'w') as fh: fh.write('\n'.join(self.cmds) + '\n')
        r = subprocess.run(['debugfs', '-w', '-f', cf, self.img], capture_output=True, text=True)
        errs = [l for l in (r.stdout + r.stderr).splitlines()
                if re.search(r'error|Ext2|while trying|Could not allocate|No space|Could not create', l, re.I)
                and 'File not found' not in l]
        log(f'  debugfs {os.path.basename(self.img)}: {len(self.cmds)} ops, {len(errs)} issues')
        for e in errs[:5]: log('    !', e)

# ---------------- base images ----------------
log('== stage base images (grow to fit) ==')
base = {'system': (f'{W}/a17d/parts/system.img', 1792 << 20),
        'system_ext': (f'{W}/a17d/parts/system_ext.img', 640 << 20),
        'product': (f'{W}/a17d/parts/product.img', 2304 << 20)}
for n, (src, target) in base.items():
    dst = f'{STAGE}/imgs/{n}.img'
    if os.path.exists(dst): os.remove(dst)
    shutil.copy2(src, dst)
    if os.path.getsize(dst) < target:
        with open(dst, 'ab') as fh: fh.truncate(target)
        subprocess.run(['e2fsck', '-f', '-y', dst], capture_output=True)
        subprocess.run(['resize2fs', dst], capture_output=True)
    fs = subprocess.run(['dumpe2fs', '-h', dst], capture_output=True, text=True).stdout
    freesz = '?'
    m = re.search(r'Free blocks:\s+(\d+)', fs)
    if m: freesz = f'{int(m.group(1))*4096//(1<<20)} MiB free'
    log(f'  {n}: {os.path.getsize(dst)//(1<<20)} MiB ({freesz})')

SYS = Img(f'{STAGE}/imgs/system.img')      # SAR rootfs: files at /system/...
SE  = Img(f'{STAGE}/imgs/system_ext.img')  # content at /
PR  = Img(f'{STAGE}/imgs/product.img')

# ---------------- system: mica Java layer ----------------
log('== system: framework jars + classpaths + libs + vintf ==')
MSYS = f'{M}/system/system'   # mica /system
# 1. framework: drop ALL preopt + old jars, then copy mica's non-preopt files
SYS.rm('/system/framework/oat'); SYS.rm('/system/framework/arm64'); SYS.rm('/system/framework/arm')
for f in os.listdir(f'{MSYS}/framework'):
    src = f'{MSYS}/framework/{f}'
    if f in ('arm64', 'arm', 'oat') or f.endswith(('.vdex', '.oat', '.art', '.prof', '.fsv_meta')):
        continue
    if os.path.isfile(src):
        SYS.addfile(src, f'/system/framework/{f}')
# 2. classpaths
for f in os.listdir(f'{MSYS}/etc/classpaths'):
    if not f.endswith('.fsv_meta'):
        SYS.addfile(f'{MSYS}/etc/classpaths/{f}', f'/system/etc/classpaths/{f}')
# 3. mica-only JNI / rust deps (add if missing)
for l in ('libdesktop_power_jni.so', 'libsuper_partition_utils_aidl_V1.dylib.so',
          'libprocfs_reader_aidl.dylib.so'):
    src = f'{MSYS}/lib64/{l}'
    if os.path.exists(src): SYS.addfile(src, f'/system/lib64/{l}')
# 4. VINTF fragments for mica's system_server services
for f in ('com.android.desktop.drm_network', 'com.android.desktop.video_chat', 'com.google.android.snapshot'):
    src = f'{MSYS}/etc/vintf/manifest/{f}.xml'
    if os.path.exists(src): SYS.addfile(src, f'/system/etc/vintf/manifest/{f}.xml')
# 5. remove local.prop / add gbos marker
SYS.commit()

# ---------------- system_ext: mica apps / services ----------------
log('== system_ext: swap shell for Googlebook UI + lazy HALs ==')
MSE = f'{M}/system_ext'
# remove AOSP shell apps
for a in ('SystemUI', 'Launcher3QuickStep', 'Settings', 'GoogleSdkSetup'):
    SE.rmtree(f'/priv-app/{a}')
# add mica apps
privapps = ('SystemUITitan SettingsGoogle NexusLauncherRelease SetupWizardDesktopPrebuilt_cl3b ChromePrewarm '
            'FauResetPreferences SystemUIClocks-BigNum SystemUIClocks-Calligraphy SystemUIClocks-Growth '
            'SystemUIClocks-Inflate SystemUIClocks-Metro SystemUIClocks-NumOverlap SystemUIClocks-Weather '
            'WallpaperPickerGoogleRelease YourWidgetsStub com.android.desktop.serviceability dcf '
            'snapshotservice').split()
for a in privapps:
    d = f'{MSE}/priv-app/{a}'
    if os.path.isdir(d): SE.mirror(d, f'/priv-app/{a}')
apps = ('DisplayCaptureService PersistentBackgroundServices-desktop PowerOffAlarm').split()
for a in apps:
    d = f'{MSE}/app/{a}'
    if os.path.isdir(d): SE.mirror(d, f'/app/{a}')
# overlays
if os.path.isdir(f'{MSE}/overlay'):
    SE.mirror(f'{MSE}/overlay', '/overlay')
# super-partition-utils lazy HAL (runs as su)
SE.addfile(f'{MSE}/bin/hw/com.google.android.desktop.super-partition-utils',
           '/bin/hw/com.google.android.desktop.super-partition-utils', mode=0o100755)
if os.path.isdir(f'{MSE}/etc/init'):
    pass
rc = f'{MSE}/etc/init/super-partition-utils.rc'
if os.path.exists(rc):
    txt = open(rc).read()
    txt = re.sub(r'(^service .*$)', r'\1\n    seclabel u:r:su:s0', txt, count=1, flags=re.M)
    tmp = f'{STAGE}/super-partition-utils.rc'; open(tmp, 'w').write(txt)
    SE.addfile(tmp, '/etc/init/super-partition-utils.rc', mode=0o100644)
xml = f'{MSE}/etc/vintf/manifest/com.google.android.desktop.super-partition-utils.xml'
if os.path.exists(xml): SE.addfile(xml, '/etc/vintf/manifest/com.google.android.desktop.super-partition-utils.xml')
# permissions / sysconfig / default-permissions (skip qti/qualcomm)
for d in ('permissions', 'sysconfig', 'default-permissions'):
    src = f'{MSE}/etc/{d}'
    if not os.path.isdir(src): continue
    if not os.path.isdir(f'{STAGE}/dummy'): os.makedirs(f'{STAGE}/dummy', exist_ok=True)
    for f in sorted(os.listdir(src)):
        if re.search(r'qti|qualcomm|qcom|ims|cne', f, re.I): continue
        SE.addfile(f'{src}/{f}', f'/etc/{d}/{f}')
SE.commit()

# ---------------- product: drop device-bound bits, add overlays ----------------
log('== product: remove qti display / cellbroadcast / repairmode ==')
PR.rm('/etc/init/init.qti.display.rc'); PR.rm('/bin/init.qti.display.sh')
PR.rm('/overlay/CellBroadcastReceiverResCommon_Sys.apk')
PR.rm('/overlay/RepairModeDesktopOverlay-Common.apk')
# build.prop edits: no network requirement for setup, keep isa variant
bp = subprocess.run(['debugfs', '-R', 'cat /etc/build.prop', f'{STAGE}/imgs/product.img'],
                    capture_output=True, text=True).stdout
bp = re.sub(r'^ro\.setupwizard\.require_network=.*$', '', bp, flags=re.M)
tmp = f'{STAGE}/product.build.prop'; open(tmp, 'w').write(bp)
PR.addfile(tmp, '/etc/build.prop', mode=0o100644)
PR.commit()

log('DONE graft (step 1)')
