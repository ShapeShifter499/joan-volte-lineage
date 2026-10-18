# Standalone IMS media SELinux integration

Author: Aurel Nymvale; harness:model Hermes-Agent:gpt-6.1-sol.
Generator: exact-source policy audit and `brunch joan`; no phone deployment.

## Source-backed cause and ownership

The standalone AOSP ImsStack creates RTP/RTCP UDP sockets and hands their FDs to
ImsMedia over Binder. ImsStack has the platform-app domain; the phone-UID media
service has the radio domain. Binder `fd use` permission alone does not permit
UDP read/write. The source-build policy must authorize those socket operations.
A recovery ZIP's combined-APK/same-domain packaging is a different integration.

AOSP `android-17.0.0_r1` does not supply an inherited grant for this pair in the
audited platform configuration. An offline compilation using the tag's policy,
its `aosp_current=cp2a` release-flag inheritance, and its SELinux compiler/library
also denies radio access to platform_app and platform_app_36 UDP sockets.
Radio self-sockets and system_server access pass the positive controls. Main
and debuggable manifests keep the same process/UID arrangement; the debuggable
manifest only adds an Android permission, not a SELinux exemption. This is not
evidence about private OEM policy or a hardware-tested A17 phone.

The donor is **krazey/ImsMedia**, a community integration, not a vanilla-AOSP17
backport or proof that any named phone was independently tested here:

- https://github.com/krazey/ImsMedia/commit/77ce4a7b42fe34d7fe43a6443bf6841d974f066f4
- https://github.com/krazey/ImsMedia/commit/45284b2a898c482e952c79f71fbc38c2c2dfdcce

Carry exactly their resulting UDP permission set:
`allow radio platform_app:udp_socket { getattr read write setopt shutdown };`
Place it under ImsMedia `sepolicy/system_ext/private` and explicitly include
that directory in device BoardConfig's SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS.
The grant is **domain-scoped, not package-exclusive**; it covers the named
domains, not just the two package names. Dedicated domains would be a separate
hardening design. Never replace it with permissive mode or blanket audit2allow.

The donor also permits scheduling_policy lookup. This lane already contains
ImsMedia 0005's direct-kernel thread-priority implementation and does not call
that lookup. Do not grant unused service access or change the priority backend
in the same causal test; revisit that older delta separately.

## Policy-only comparison candidate

Use attempt10's exact Iwlan and device-overlay base, NOT the later XCBC
advertisement experiment. Preserve attempt11 and its source refs/artifacts.
Only the UDP rule and its build hook differ from attempt10's production
sources. `aosp-ims/tests/verify-imsmedia-policy.py` checks the real compiled
policy for the required operations, existing FD use, and denial controls.

The kit still retains the XCBC experiment as its own documented patch series;
that experiment's default replay is not the policy-only artifact recipe. Bind
this candidate to the exact per-project HEADs in its artifact manifest.

Acceptance still requires a separately approved no-wipe sideload, verification
of the **live loaded policy**, and Lance's inbound/outbound call tests for
sustained two-way audio. Registration, a compiled allow rule, and even successful
openSession do not alone prove audio, call stability, or WiFi/LTE handover.
