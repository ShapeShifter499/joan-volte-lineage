# Joan AES-XCBC capability-advertisement experiment

Written-by: Aurel Nymvale (agent-aurel)
Agent-harness: Hermes-Agent:gpt-6.1-sol
Date: 2026-10-17
Generator: source edits, git format-patch, exact-product Soong build

## Scope and evidence

Android 15 implements AES-XCBC. `ChildSaProposal` checks
`IpSecAlgorithm.getSupportedAlgorithms()` before accepting an ESP integrity
transform. This tree enables optional transforms from vendor API level plus
`config_optionalIpSecAlgorithms`. The US998 reports vendor API 25; its old
optional list is empty, while the running kernel has `CONFIG_CRYPTO_XCBC=y`.
Thus a rejected proposal does not demonstrate a missing crypto implementation.

- Device patch `device/0004-*`: advertise **only** `xcbc(aes)` through the
  joan framework overlay. Leave vendor API and other optional transforms alone.
- Iwlan patch `0008-*`: undo the global XCBC exclusion introduced by `0002`.
  Preserve upstream ordering and IKE support. Filter Child integrity proposals
  through `ChildSaProposal.getSupportedIntegrityAlgorithms()` before the builder;
  keep the existing defensive catches for builder rejections.
- Leave WFC user settings, the existing listener patch, QNS policy, VTI routing,
  encryption priority and every other carrier choice unchanged in this test.
- No new cryptography or IPsec-library backport; no public push, phone writes,
  reboot, or sideload is part of preparing this experiment.

`0002` remains in patch history for reproducibility. Its assertion that Android
15 cannot implement AES-XCBC is wrong; `0008` supersedes that workaround.
Do not ship only `0002` or add the declaration without restoring the proposal.

## Reproduction and gates

`upstream/aosp-ims/apply-patches.sh` already applies `device/*.patch` in sequence,
so it picks up device 0004. Its existing source-build path does **not** apply
Iwlan patches. Preserve that distinction: the bench source lane applies the
kit's Iwlan 0002 through 0008 to the pinned Lineage Iwlan base
`83bd43325c23f5ab0c9eb56cbda1b8138179eb6b`; do **not** apply Android 17 API patch
0001 to that Android 15 project. The standalone Android 17 lane instead applies
0001 through 0008 on `ddf0eb7f277ea6a5a62c63678d17218714f38071`.
Record the exact project HEADs. Do not infer that a patch sitting in the kit is
in the build tree. Do not apply only patch 0008 to an unpatched tree.

Run:

```
python3 aosp-ims/tests/check-xcbc-advertisement.py /build/los-joan
```

This compiles the three actual Epdg proposal classes against minimal framework
policy doubles and exercises advertised/unadvertised XCBC, carrier/fallback
proposals, IKE/Child separation, preserved SHA256, and unchanged AEAD. It is a
**host logic test**, not a kernel or Android-framework runtime test. Its temporary
compile directory is outside the Android source root to avoid Soong discovery.
A real joan product build is still required, and built resources must contain
the array item. Inspect the exact shipped Iwlan APK and same-partition allowlist.

After a separately approved install, check the **resolved** resource and runtime
supported set (the framework caches that set until reboot), then test the
kernel-backed transform and an ePDG negotiation. No call is placed by an agent.
`CONFIG_CRYPTO_XCBC=y`, a compiled overlay, or a host test alone does not prove
ESP installation, carrier algorithm selection, WFC registration or handover.
Existing listener concerns and other qualification gaps remain separate work;
this advertisement experiment does not claim to fix or qualify them.
