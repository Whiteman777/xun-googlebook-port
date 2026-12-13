# Debug findings — recovery boot, ABL log, persistent logs, and the composer question

Session date: Dec 11 2026. Device serial <serial>. Slot A.

## 1. Recovery uses `boot_a`'s kernel  (important)

ABL log (from the `logfs` partition) shows, for a recovery boot:

```
Fastboot=0, Recovery:1
Loading Image recovery_a Done ...
Loading Image init_boot_a Done ...
Booting from slot (_a)
Booting into Recovery Mode via Boot
Loading Image boot_a Done ...
```

So on xun the `recovery` partition is a **ramdisk-only** recovery that runs on the
kernel from **`boot_a`**. Consequences:
- When `boot_a` held our **6.18 kernel**, recovery came up but **USB adb did not**
  (that is why the device was invisible on `lsusb`). Not a cable problem.
- With `boot_a` = lineage stock (5.15.167) recovery has root adb again.
- To run a recovery-based flash (AK3) you must have a kernel in `boot_a` that can
  bring up the recovery userspace.

## 2. Verified boot state (unlocked, tolerated)

```
VB2: boot state: orange(1)      <- unlocked
avb_slot_verify.c:790: ERROR: vbmeta_a: Error verifying vbmeta image: OK_NOT_SIGNED
avb_slot_verify.c:896: ERROR: vbmeta_a: Public key used to sign data rejected.
```

`OK_NOT_SIGNED` on an orange (unlocked) bootloader is tolerated — the boot proceeds.
So AVB signature is *not* the blocker for our custom vbmeta.

## 3. Persistent log channels that DO exist on xun

| Partition | Size | Content | Usable? |
|---|---|---|---|
| `logfs` | 8 MB | **ABL/EFI log** (UEFILOG0..4.TXT, FAT12) — boot decisions, AVB, reasons | ✅ reliably readable from recovery |
| `minidump` | 128 MB | Qualcomm minidump: `md_kmsg` (kernel log) + a captured **logcat** | ✅ but currently **stale (stock MIUI, 11-10)** |
| `logdump` | 64 MB | empty in our case | ✗ |
| `rawdump` | 200 MB | ramdump container | ? |
| `pstore` (`/sys/fs/pstore`) | — | **empty** — our failed boots persist nothing | ✗ |
| `minidump`/`rawdump` for our 6.18 boots | — | not captured (no kernel crash) | ✗ |

**So our failed Android boots leave no readable userspace/kernel log.** The kernel
doesn't crash; `init` fails late and falls back to recovery. `pstore` is empty.

Also: **there is no `cache` partition** on xun (not in by-name), so
`/cache/recovery/last_log` does not exist. Recovery's `reason is []` because we
rebooted recovery manually (`fastboot reboot recovery`), which wrote a fresh BCB
with no reason; the automatic fallback's reason was already cleared.

## 4. The composer3 "wall" is level-gated — and the 209 vendor is on the OK side

Googlebook FCM levels (in the Googlebook `system`):

| level | graphics composer requirement |
|---|---|
| `202404` | **HIDL** `android.hardware.graphics.composer` 2.1-4 (+ HIDL allocator) — **no composer3** |
| `7` | HIDL composer **and** AIDL `composer3` |
| `8` | AIDL `composer3` (+ HIDL mapper) |
| `202504` | AIDL `composer3` v4 (+ AIDL allocator) |
| `202604` | AIDL `composer3` v4-5 |

The 209 xun vendor declares:
- `target-level="7"`, **`ro.board.api_level=202404`**, `ro.board.api_frozen=true`
- provides **HIDL** `graphics.composer` 2.1–2.4, HIDL `graphics.mapper` (4.0 qti), HIDL
  `graphics.allocator` (2.0/3.0/4.0) via `vendor.qti.hardware.display.composer-service`
- **no AIDL `composer3`**

=> If the framework selects matrix **202404** (matching `ro.board.api_level`), the 209
vendor's HIDL composer is **accepted** and composer3 is **not** required. Only if it
selects legacy `target-level=7` does composer3 get required. This boundary is the thing
to confirm empirically. **The earlier "composer3 wall" may be a red herring for the
209-vendor config** (it was true for the Googlebook/mica *vendor*, which is 202604).

## 5. Metadata / fstab

The 209 vendor `fstab` wires `/metadata` (`f2fs, wait, check, formattable,
first_stage_mount`) and `/data` with `checkpoint=fs` + metadata encryption, and a
`metadata` partition exists (64 MB). So the "no /metadata partition" lesson from the
Galaxy Tab S5e A17 port does **not** apply here.

## 6. What is still unknown, and how to get it

Unknown: the exact late failure of the Googlebook-system + 209-vendor boot (init
mount/verify, VINTF, SELinux, or an HAL bring-up). To see it we must **persist the
failed boot's log**. Options, cheapest first:

1. **Boot with debug knobs** and try to catch adb before the fallback:
   `androidboot.selinux=permissive`, `loglevel=8`, `androidboot.force_normal_boot=1`.
   The system showed a white flash (panel up) then fell back — so it starts init; if it
   survives a few seconds, `adb logcat` works.
2. **Add a `ramoops` reserved-memory node to the DTB** (inside the AK3-repacked
   vendor_boot) so `CONFIG_PSTORE_CONSOLE`/ramoops persists the kernel+init log across
   the fallback; read it from recovery's `/sys/fs/pstore`. Bounded but fiddly.
3. **Read `logfs`/`minidump` after an *automatic* fallback** (do not manually reboot),
   to catch the BCB reason and any captured kmsg.
4. **Serial console**: `console=ttyMSM0,115200n8` exists but
   `qcom_geni_serial.con_enabled=0`; no exposed UART on xun (earlier finding).

## 7. Implemented: partition-backed persistent console log (pstore_blk)

Findings that drove this:
- ramoops (RAM, @0x5D000000) is **wiped by the bootloader on every boot** — proven:
  a deliberate kernel panic (`echo c > /proc/sysrq-trigger`) left **no** record in
  `/sys/fs/pstore/` after the reset. So pstore/ram is a dead end on xun.
- The kernel tree **has `pstore_blk`** (console-capable: `CONFIG_PSTORE_CONSOLE`
  "log all kernel messages, even if no oops/panic"), and `PSTORE_BLK_CONSOLE_SIZE`.
  A **partition** is not wiped by the bootloader, so this persists.
- `logdump` partition (64 MB, zeroed, unused) = `mmcblk0p82`,
  PARTUUID `80a34673-a076-342f-e62d-a98e026109a9`.

Rebuild changes (kernel `port/sm6225/kernel-618`):
- `common/fs/pstore/blk.c`: `static bool best_effort = true;` (built-in needs
  best-effort; avoids cmdline surgery).
- config: `CONFIG_PSTORE_BLK=y`, `CONFIG_PSTORE_RAM` off (so the console writes only
  to the blk zone), `PSTORE_BLK_CONSOLE_SIZE=4096`, `KMSG_SIZE=4096`,
  `BLKDEV="PARTUUID=80a34673-a076-342f-e62d-a98e026109a9"`.

Read-back: after the (failing) boot, `adb exec-out dd if=/dev/block/by-name/logdump`
from recovery (stock kernel works — we read the raw partition, no driver needed).
