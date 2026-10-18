#!/usr/bin/env python3
"""Inspect a compiled A15 binary policy; never load it into a kernel.

Usage: verify-imsmedia-policy.py ANDROID_TREE BINARY_POLICY
This is a build-policy gate, not proof of call audio on a handset.
"""
import json
from pathlib import Path
import sys


def main():
    tree, binary = map(Path, sys.argv[1:3])
    wrapper = tree / 'out/soong/.intermediates/system/sepolicy/tests/libsepolwrap/linux_glibc_x86_64_shared/libsepolwrap.so'
    sys.path.insert(0, str(tree / 'system/sepolicy/tests'))
    import policy
    compiled = policy.Policy(str(binary), None, str(wrapper))
    def perms(source, target, cls):
        rules = list(compiled.QueryTERule(scontext={source}, tcontext={target}, tclass={cls}))
        return set().union(*(r.perms for r in rules)) if rules else set()
    tests = []
    required = {'getattr', 'read', 'write', 'setopt', 'shutdown'}
    actual = perms('radio', 'platform_app', 'udp_socket')
    tests.append(dict(name='media receives and uses RTP/RTCP sockets', passed=required <= actual,
                      expected=sorted(required), actual=sorted(actual)))
    tests.append(dict(name='Binder FD use remains allowed', passed='use' in perms('radio', 'platform_app', 'fd')))
    # Do not widen the donor fix to other transports or untrusted receivers.
    for source, target, cls in [('radio', 'platform_app', 'tcp_socket'),
                                ('untrusted_app', 'platform_app', 'udp_socket'),
                                ('platform_app', 'radio', 'udp_socket')]:
        got = perms(source, target, cls)
        tests.append(dict(name=f'no cross-domain read/write {source}->{target}:{cls}',
                          passed=not bool({'read', 'write'} & got), actual=sorted(got)))
    passed = sum(t['passed'] for t in tests)
    print(json.dumps(dict(policy=str(binary), tests=tests, passed=passed, total=len(tests)), indent=2))
    return 0 if passed == len(tests) else 1


if __name__ == '__main__':
    raise SystemExit(main())
