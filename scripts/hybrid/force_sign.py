#!/usr/bin/env python3
"""Force re-sign the mica-added apps with the AOSP platform test key (so they share UIDs with the platform)."""
import os, re, subprocess, hashlib
W='/home/whiteman/outputs/googlebook-xun/work'; H=f'{W}/hybrid'
BT='/home/whiteman/Android/Sdk/build-tools/37.0.0'; KEYS=f'{H}/keys'; TMP=f'{H}/work/force'; os.makedirs(TMP,exist_ok=True)
SYS=f'{H}/work/imgs/system.img'; SE=f'{H}/work/imgs/system_ext.img'
NAMES=('SystemUITitan','SettingsGoogle','NexusLauncherRelease','SetupWizardDesktopPrebuilt_cl3b','ChromePrewarm',
 'FauResetPreferences','SystemUIClocks-BigNum','SystemUIClocks-Calligraphy','SystemUIClocks-Growth','SystemUIClocks-Inflate',
 'SystemUIClocks-Metro','SystemUIClocks-NumOverlap','SystemUIClocks-Weather','WallpaperPickerGoogleRelease','YourWidgetsStub',
 'com.android.desktop.serviceability','dcf','snapshotservice','DisplayCaptureService',
 'PersistentBackgroundServices-desktop','PowerOffAlarm')
def dbg(img,cmd): return subprocess.run(['debugfs','-R',cmd,img],capture_output=True).stdout.decode(errors='replace')
def metas(img,p):
    st=dbg(img,f'stat {p}'); mode=0o100644; uid=gid=1000
    m=re.search(r'Mode:\s+([0-7]+)',st); mode=(int(m.group(1),8)|0o100000) if m else mode
    m=re.search(r'User:\s+(\d+)',st); uid=int(m.group(1)) if m else 1000
    m=re.search(r'Group:\s+(\d+)',st); gid=int(m.group(1)) if m else 1000
    lab='u:object_r:system_file:s0'; m=re.search(r'security\.selinux\s*\(\d+\)\s*=\s*"([^"]+)"',dbg(img,f'ea_get {p} security.selinux'))
    if m: lab=m.group(1).replace('\\000','')
    return mode,uid,gid,lab
def resign(img, apk):
    b=os.path.basename(apk); tmp=f'{TMP}/{b}.apk'
    if os.path.exists(tmp): os.remove(tmp)
    dbg(img,f'dump {apk} {tmp}')
    if not os.path.exists(tmp): print('  no dump',apk); return
    out=tmp+'.s'
    r=subprocess.run([f'{BT}/apksigner','sign','--key',f'{KEYS}/platform.pk8','--cert',f'{KEYS}/platform.x509.pem','--in',tmp,'--out',out],capture_output=True,text=True)
    if r.returncode!=0: print('  sign fail',b,r.stderr[:120]); return
    mode,uid,gid,lab=metas(img,apk)
    cf=f'{TMP}/c.txt'; open(cf,'w').write('\n'.join([f'rm {apk}',f'write {out} {apk}',f'set_inode_field {apk} mode 0{mode:o}',f'set_inode_field {apk} uid {uid}',f'set_inode_field {apk} gid {gid}',f'ea_set {apk} security.selinux "{lab}\\0"'])+'\n')
    subprocess.run(['debugfs','-w','-f',cf,img],capture_output=True)
    os.remove(tmp); os.remove(out); print('  resigned',b)
for img,root in ((SE,''),(SYS,'/system')):
    for a in NAMES:
        for d in ('priv-app','app'):
            p=f'{root}/{d}/{a}/{a}.apk'
            if 'File not found' not in dbg(img,f'stat {p}') and dbg(img,f'stat {p}').strip():
                resign(img,p)
# framework-res.apk
resign(SYS,'/system/framework/framework-res.apk')
print('DONE force-sign')
