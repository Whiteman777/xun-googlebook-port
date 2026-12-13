#!/usr/bin/env python3
"""Re-sign every build-key APK in the hybrid images with AOSP test keys, and rewrite mac_permissions.
Keymap is derived from each image's mac_permissions.xml (cert DER hex -> seinfo -> testkey name)."""
import os, re, subprocess, sys, tempfile, hashlib, shutil

W = '/home/whiteman/outputs/googlebook-xun/work'
H = f'{W}/hybrid'
BT = '/home/whiteman/Android/Sdk/build-tools/37.0.0'
KEYS = f'{H}/keys'
IMGS = {'system': (f'{H}/work/imgs/system.img', '/system'),
        'system_ext': (f'{H}/work/imgs/system_ext.img', ''),
        'product': (f'{H}/work/imgs/product.img', '')}
TMP = f'{H}/work/resign'; os.makedirs(TMP, exist_ok=True)

def log(*a): print(*a, flush=True)

def dbg(img, cmd, binary=False):
    r = subprocess.run(['debugfs', '-R', cmd, img], capture_output=True)
    return r.stdout if binary else r.stdout.decode(errors='replace')

def dbg_list(img, path):
    out = dbg(img, f'ls -l {path}')
    ent = []
    for line in out.splitlines():
        m = re.match(r'\s*(\d+)\s+([0-7]+)\s+\(\d+\)\s+\d+\s+\d+\s+\d+\s+\S+\s+\S+\s+(.+?)\s*$', line)
        if m and m.group(3) not in ('.', '..'): ent.append((m.group(3), m.group(2)))
    return ent

# --- seinfo -> testkey name ---
SEINFO2KEY = {'platform': 'platform', 'media': 'media', 'shared': 'shared',
              'sdk_sandbox': 'testkey', 'bluetooth': 'testkey', 'network_stack': 'testkey',
              'nfc': 'testkey'}

def cert_sha16(der_hex):
    return hashlib.sha256(bytes.fromhex(der_hex)).hexdigest()[:16]

def parse_macperm(path_in_img, img):
    txt = dbg(img, f'cat {path_in_img}')
    m = {}
    for signer, seinfo in re.findall(r'<signer signature="([0-9a-fA-F]+)"\s*>\s*<seinfo value="([^"]+)"', txt):
        m[cert_sha16(signer)] = (signer.lower(), seinfo)
    return m, txt

# build keymap from all mac_permissions
KEYMAP = {}
MACS = []
for name, (img, root) in IMGS.items():
    for p in (f'{root}/etc/selinux/plat_mac_permissions.xml', f'{root}/system/etc/selinux/plat_mac_permissions.xml',
              f'{root}/etc/selinux/system_ext_mac_permissions.xml', f'{root}/etc/selinux/product_mac_permissions.xml'):
        if 'File not found' in dbg(img, f'stat {p}') or not dbg(img, f'stat {p}').strip():
            continue
        mm, _ = parse_macperm(p, img)
        if mm:
            KEYMAP.update(mm); MACS.append((name, img, p, mm))
log('keymap (sha16 -> seinfo):', {k: v[1] for k, v in KEYMAP.items()})

# new AOSP cert der hex per key
NEWDER = {k: open(f'{KEYS}/{k}.x509.pem', 'rb').read() and
             subprocess.run(['openssl', 'x509', '-in', f'{KEYS}/{k}.x509.pem', '-outform', 'DER'],
                            capture_output=True).stdout.hex() for k in set(SEINFO2KEY.values())}

def all_apks(img, root):
    apks = []
    stack = [root or '']
    while stack:
        d = stack.pop()
        for n, mode in dbg_list(img, d or '/'):
            p = f'{d}/{n}'
            if mode.startswith('4'):
                stack.append(p)
            elif n.endswith('.apk'):
                apks.append(p)
    return apks

def metas(img, path):
    st = dbg(img, f'stat {path}')
    uid = gid = 0; mode = 0o100644
    m = re.search(r'Mode:\s+([0-7]+)', st)
    if m: mode = int(m.group(1), 8) | 0o100000
    m = re.search(r'User:\s+(\d+)', st);  uid = int(m.group(1)) if m else 0
    m = re.search(r'Group:\s+(\d+)', st); gid = int(m.group(1)) if m else 0
    lab = 'u:object_r:system_file:s0'
    m = re.search(r'security\.selinux\s*\(\d+\)\s*=\s*"([^"]+)"', dbg(img, f'ea_get {path} security.selinux'))
    if m: lab = m.group(1).replace('\\000', '')
    return mode, uid, gid, lab

resigned = {'platform': 0, 'testkey': 0, 'shared': 0, 'media': 0}; skipped = 0
for name, (img, root) in IMGS.items():
    apks = all_apks(img, root)
    log(f'== {name}: {len(apks)} apks ==')
    for apk in apks:
        base = os.path.basename(apk)
        if 'networkstack' in base:      # shared UID with APEX apps -> must NOT be re-signed
            skipped += 1; continue
        tmp = f'{TMP}/{base}'
        if os.path.exists(tmp): os.remove(tmp)
        dbg(img, f'dump {apk} {tmp}')
        if not os.path.exists(tmp): continue
        p = subprocess.run([f'{BT}/apksigner', 'verify', '--print-certs', tmp], capture_output=True, text=True)
        m = re.search(r'SHA-256 digest:\s*([0-9a-f]{16})', p.stdout)
        if not m: skipped += 1; continue
        sha = m.group(1)
        if sha not in KEYMAP: skipped += 1; continue
        seinfo = KEYMAP[sha][1]; key = SEINFO2KEY.get(seinfo, 'testkey')
        out = f'{tmp}.signed'
        r = subprocess.run([f'{BT}/apksigner', 'sign', '--key', f'{KEYS}/{key}.pk8',
                            '--cert', f'{KEYS}/{key}.x509.pem', '--in', tmp, '--out', out],
                           capture_output=True, text=True)
        if r.returncode != 0:
            log('  sign fail', base, r.stderr[:120]); skipped += 1; continue
        mode, uid, gid, lab = metas(img, apk)
        cmds = [f'rm {apk}', f'write {out} {apk}', f'set_inode_field {apk} mode 0{mode:o}',
                f'set_inode_field {apk} uid {uid}', f'set_inode_field {apk} gid {gid}',
                f'ea_set {apk} security.selinux "{lab}\\0"']
        cf = f'{TMP}/cmd.txt'; open(cf, 'w').write('\n'.join(cmds) + '\n')
        subprocess.run(['debugfs', '-w', '-f', cf, img], capture_output=True)
        resigned[key] += 1
        os.remove(tmp); os.remove(out)
log('resigned:', resigned, 'skipped:', skipped)

# rewrite mac_permissions: old der -> new der (per seinfo)
for name, img, path, mm in MACS:
    txt = dbg(img, f'cat {path}')
    for sha, (der, seinfo) in mm.items():
        new = NEWDER[SEINFO2KEY.get(seinfo, 'testkey')]
        if der != new:
            txt = txt.replace(der, new)
    tmp = f'{TMP}/macperm.xml'; open(tmp, 'w').write(txt)
    cf = f'{TMP}/cmd2.txt'
    open(cf, 'w').write(f'rm {path}\nwrite {tmp} {path}\nset_inode_field {path} mode 0100644\n')
    subprocess.run(['debugfs', '-w', '-f', cf, img], capture_output=True)
    log('patched', path)
log('DONE resign')
