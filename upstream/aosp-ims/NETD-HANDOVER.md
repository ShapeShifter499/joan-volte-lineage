# Same-network physical-handover socket candidate

Author: Aurel Nymvale. Harness:model: Hermes-Agent:gpt-6.1-sol.
Date: 2026-10-18 UTC. Generator: source patch + extracted-policy regression +
`breakfast joan && m -j12 netd` in the existing LineageOS 22.2 product tree.

## Status and scope

**Offline-qualified hypothesis candidate, NOT a proven handover fix.** Nothing
was installed, flashed, rebooted or restarted on a phone. No calls were placed.
This directory is not a recovery ZIP. Do not push a replacement netd into a
running phone or restart the service as an installation shortcut.

The baseline `NetworkController::removeInterfaceAddress` preserves sockets for
duplicate-address handovers only on a VPN. On this AP-side IWLAN setup, one
physical Android network can migrate from an IPsec interface to an rmnet
interface with the same address. The old cleanup can destroy its TCP sockets.
The retained failed-call log confirms `networkAddInterface(104, rmnet_data1)`
at 22:21:16.774, before the socket aborts around 22:21:16.799; this supports,
but does not fully prove, the candidate's runtime membership precondition.

## Deliberately narrow A15 adaptation

This is locally authored A15 logic informed by the upstream network-address
lifetime design, **not** an exact backport of Android 17's coordinated
`connectivity_service_destroy_socket` migration. No A17 flag is enabled and
no cleanup owner is disabled. Do not describe this as the full A17 solution.

Preservation requires all of:

- the kernel address/prefix key is still recorded on another interface;
- the old and surviving interfaces have the same last non-local netId;
- that netId exists and is a managed physical network (100..65535);
- the surviving interface is a **current** member of that same network,
  rather than merely sharing its historical membership;
- the address is valid unicast IPv4 or non-scoped IPv6, excluding loopback,
  unspecified, multicast, broadcast, link-local and IPv4-mapped IPv6.

The existing VPN rule remains unchanged. Last-address loss, missing membership,
different networks and local/OEM nets retain cleanup. There is no carrier,
interface-name, UID or concrete-IP allowlist. Diagnostic output logs only
interface indexes and netId, never an address or a key:

```
Preserving sockets for physical handover: ifindex <old> -> <new>, netId <n>
```

Limitations: this is conservative when prefix lengths differ, address state is
missing after a netd restart, or RTM events race with interface membership. It
does not implement A17's per-network socket selection across unrelated networks
sharing an address. Those cases retain A15 behavior; this is not a claim that
all existing A15 cleanup semantics are correct.

## Exact source and offline evidence

- Baseline netd: `bc405f84541602df142fe470967cca349bee6af7`.
- Candidate netd: `a47216581da0e3fc25a2ca7193191408db325100`.
- Branch: `aurel/physical-handover-socket-preservation`.
- Candidate NetworkController.cpp SHA-256:
  `17e6a8ac14a119de9461867afb6b97bea4e00e1ea4589052731e622343874843`.
- Source-extracted host regression with network-state doubles and ASan/UBSan:
  baseline **29 checks, 4 failures**; candidate **29 checks, 0 failures**.
- Real joan Android `netd` compile, link, strip and install-to-build-staging:
  **exit 0**, 29 seconds. No phone install is implied by Soong's `Install` step.
- ELF64 AArch64 candidate: 588552 bytes; SHA-256
  `2d8fc6be8856af837558854bd2945a31673ed9c8442c3ceee1e56ef2c92546ed`.
- Retained baseline binary SHA-256:
  `deda86af047548acd27a981b30a9f300b024944e6cae081fefef68169933b376`.
- Skyforge evidence: `/build/netd-handover-qualification-20261018/`.

The host test extracts the actual production decision methods but substitutes
network/membership state. It does not instantiate NetworkController, touch tc
or real sockets, run Android's root-requiring native suites, or prove kernel,
radio, SIP or media continuity. No independent-review gate has run.

## Reproduce, explicitly opt-in

The normal `apply-patches.sh` intentionally does **not** apply this unproven
platform candidate automatically. In an approved clean A15 build project:

```sh
git -C "$TREE/system/netd" am \
  "$KIT/upstream/aosp-ims/netd/0001-netd-Preserve-sockets-during-same-network-physical-handover.patch"
python3 "$KIT/aosp-ims/tests/check-netd-handover.py" "$TREE"
cd "$TREE"
source env.sh
source build/envsetup.sh
breakfast joan
m -j12 netd
```

For the RED comparison, run the same host test against the clean baseline; its
four handover-preservation failures are the expected pre-fix result. The test
needs a C++20 host compiler with ASan/UBSan; no package installation was needed.

## Vendor existing-call finding

Static inspection was repeated on the exact donor `libril-qc-hal-qmi.so`:
SHA-256 `60de0168e73eef0c54d718d467a575e2073edbd52b36c559752f7fbf3f1529d3`.
In `rildata::ConnectedState::handleEvent` (`0x14f3d90`, 4008 bytes), a reason-3
request takes the handover branch only when the current network mask lacks the
requested target mask. Otherwise the handler's cached-response branch logs
`Respond with existing call because the request reason is`, copies the cached
address field at call-info `+0x58`, and sends a setup response. Eight static
opcode/string/call-site checks passed; these are not eight functional tests.

This branch is a legitimate reuse path when the existing PDN is usable. It is
not, by itself, a vendor defect and must not be patched to force a new WDS start.
The 5 ms response and already-addressed rmnet interface fit reuse but do not
establish which branch actually ran. Vendor binaries were not modified.

## Remaining gates before calling it fixed

1. Build and qualify one exact development ROM including the candidate; retain
   the known attempt-12 ROM and preserve all other source identities.
2. Obtain explicit per-instance recovery install/boot approval. No wipe or data
   format; preserve MindTheGapps and SELinux enforcing.
3. With Lance placing the call, reproduce the same-address Wi-Fi-to-LTE case.
   Capture the new preservation marker, TCP abort/loss events, radio bearer
   state and the call result together. Marker absence is evidence that the
   candidate's conditions did not match, not a reason to bypass them blindly.
4. Determine whether the later `0x848` bearer loss persists independently.
   Prove normal fresh LTE calling after recovery separately from handover.
5. Recheck LTE-to-Wi-Fi, Wi-Fi-to-LTE, normal hangup/re-registration, true address
   loss/network disconnect, and VPN cleanup. A surviving SIP socket alone is
   not proof of two-way audio or call continuity.

Rollback source is the one candidate commit's inverse; do not reset unrelated
projects. Phone rollback is a separately approved recovery sideload of the
retained known build, never a live netd swap. Source/build success does not
consume or imply that approval.
