#!/usr/bin/env bash
# Build the OS2.0.209 xun kernel (ACK android13-8 @ 6f2f96be86b9) with the LSE
# atomic emulation patch, matching the 209 vendor modules' vermagic.
set -euo pipefail
W=/home/whiteman/outputs/googlebook-xun/work
SRC=$W/kernel209/src
PATCH=$W/kernel-patch
TARGET_REL="5.15.178-android13-8-00021-g6f2f96be86b9-ab13729987"
LOCALV="-android13-8-00021-g6f2f96be86b9-ab13729987"
[ -f "$SRC/Makefile" ] || { echo "source not extracted"; exit 1; }
export PATH="$W/tools/clang-r450784e/bin:$W/tools/usr/bin:$PATH"
cd "$SRC"

echo "== apply LSE patch =="
cp "$PATCH/lse_emu.c" arch/arm64/kernel/lse_emu.c
cp "$PATCH/lse_emu.h" arch/arm64/include/asm/lse_emu.h
python3 - <<'PY'
import pathlib
t=pathlib.Path('arch/arm64/kernel/traps.c'); s=t.read_text()
if '#include <asm/lse_emu.h>' not in s:
    assert '#include <asm/traps.h>' in s
    s=s.replace('#include <asm/traps.h>','#include <asm/traps.h>\n#include <asm/lse_emu.h>',1)
if 'lse_emulate(regs, insn)' not in s:
    a='if (try_emulate_mrs(regs, insn))\n\t\treturn;'
    assert a in s
    s=s.replace(a,a+'\n\n\tif (lse_emulate(regs, insn))\n\t\treturn;',1)
t.write_text(s)
m=pathlib.Path('arch/arm64/kernel/Makefile'); ms=m.read_text()
if 'lse_emu.o' not in ms: m.write_text(ms.rstrip()+'\nobj-y += lse_emu.o\n')
# OpenSSL 4: drop the PKCS#11/ENGINE path in extract-cert so it links
import re
e=pathlib.Path('scripts/extract-cert.c'); es=e.read_text()
if 'PKCS#11 not supported' not in es:
    es=re.sub(r'#ifdef OPENSSL_IS_BORINGSSL.*?#endif\n','\t\tERR(1, "PKCS#11 not supported");\n\t\texit(1);\n',es,count=1,flags=re.S)
    e.write_text(es)
print("patched")
PY

echo "== config =="
cp /tmp/opencode/xun209.config .config
scripts/config --file .config --disable TRIM_UNUSED_KSYMS
scripts/config --file .config --set-str UNUSED_KSYMS_WHITELIST ""
make ARCH=arm64 LLVM=1 olddefconfig >/dev/null
echo "kernelrelease: $(make ARCH=arm64 LLVM=1 LOCALVERSION="$LOCALV" kernelrelease 2>/dev/null | tail -1)"
# sanity: release must equal target
REL=$(make ARCH=arm64 LLVM=1 LOCALVERSION="$LOCALV" kernelrelease 2>/dev/null | tail -1)
[ "$REL" = "$TARGET_REL" ] || { echo "RELEASE MISMATCH: $REL != $TARGET_REL"; exit 1; }

echo "== build Image $(date) =="
make ARCH=arm64 LLVM=1 LOCALVERSION="$LOCALV" -j16 Image > ../build.log 2>&1
rc=$?
echo "build rc=$rc $(date)"
tail -20 ../build.log
ls -lh arch/arm64/boot/Image 2>/dev/null
grep -c "T lse_emulate" System.map 2>/dev/null || true