#!/usr/bin/env python3
"""Exercise extracted production netd address-removal decision methods.

Aurel Nymvale; Hermes-Agent:gpt-6.1-sol.
This is a host policy regression with network-state doubles. It does NOT run
NetworkController's constructor (which modifies tc), touch real sockets, prove
kernel routing or modem behavior, or replace an Android product build.
Usage: check-netd-handover.py ANDROID_TREE [--cxx CXX] [--scratch DIRECTORY]
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


def extract(text, marker):
    start = text.index(marker)
    brace = text.index('{', start)
    depth = 0
    for end in range(brace, len(text)):
        depth += (text[end] == '{') - (text[end] == '}')
        if depth == 0:
            return text[start:end + 1]
    raise ValueError('unclosed method: ' + marker)


PRELUDE = r'''
#include <arpa/inet.h>
#include <cstring>
#include <functional>
#include <iostream>
#include <map>
#include <mutex>
#include <set>
#include <shared_mutex>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#define ALOGE(...) ((void)0)
#define ALOGW(...) ((void)0)
#define ALOGI(...) ((void)0)
using ScopedWLock = std::unique_lock<std::shared_mutex>;
constexpr unsigned MIN_NET_ID = 100, MAX_NET_ID = 65535;
struct Network {
    bool physical = true;
    bool virtualNetwork = false;
    bool isPhysical() { return physical; }
};
class NetworkController {
public:
    std::shared_mutex mRWLock;
    std::unordered_map<std::string, std::unordered_set<unsigned>> mAddressToIfindices;
    std::unordered_map<unsigned, unsigned> mIfindexToLastNetId;
    std::map<unsigned, unsigned> currentMembership;
    std::map<unsigned, Network> networks;
    Network* getNetworkLocked(unsigned n) {
        auto it = networks.find(n);
        return it == networks.end() ? nullptr : &it->second;
    }
    bool isVirtualNetworkLocked(unsigned n) {
        Network* p = getNetworkLocked(n);
        return p && p->virtualNetwork;
    }
    unsigned getNetworkForInterfaceLocked(int idx) const {
        auto it = currentMembership.find(idx);
        return it == currentMembership.end() ? 0 : it->second;
    }
    void addInterfaceAddress(unsigned, const char*);
    bool removeInterfaceAddress(unsigned, const char*);
};
'''

TESTS = r'''
int checks = 0, failures = 0;
void check(bool value, const std::string& name) {
    ++checks;
    if (!value) ++failures;
    std::cout << (value ? "PASS " : "FAIL ") << name << '\n';
}
using Setup = std::function<void(NetworkController&, const char*)>;
void run(const char* name, const char* addr, bool expected, Setup setup = {}) {
    NetworkController c;
    c.addInterfaceAddress(32, addr);
    c.addInterfaceAddress(11, addr);
    c.mIfindexToLastNetId = {{32, 104}, {11, 104}};
    c.currentMembership = {{11, 104}};
    c.networks.emplace(104, Network{});
    if (setup) setup(c, addr);
    check(c.removeInterfaceAddress(32, addr) == expected, name);
}
int main() {
    const char* v6 = "2001:db8::123/64";
    run("same physical network IPv6 handover preserves sockets", v6, false);
    run("same physical network IPv4 handover preserves sockets", "10.23.4.5/32", false);
    run("same physical network IPv6 without prefix preserves sockets", "2001:db8::123", false);
    run("VPN duplicate-address preservation unchanged", v6, false,
        [](auto& c, auto) { c.networks[104] = {false, true}; c.currentMembership.clear(); });
    run("different networks still request cleanup", v6, true,
        [](auto& c, auto) { c.mIfindexToLastNetId[11] = 105; c.currentMembership[11] = 105; });
    run("last address removal requests cleanup", v6, true,
        [](auto& c, auto addr) { c.mAddressToIfindices[addr].erase(11); });
    run("stale surviving interface history cannot preserve", v6, true,
        [](auto& c, auto) { c.currentMembership.clear(); });
    run("surviving interface moved to other network cannot preserve", v6, true,
        [](auto& c, auto) { c.currentMembership[11] = 105; });
    run("unknown old interface cannot preserve", v6, true,
        [](auto& c, auto) { c.mIfindexToLastNetId.erase(32); });
    run("unknown surviving interface cannot preserve", v6, true,
        [](auto& c, auto) { c.mIfindexToLastNetId.erase(11); });
    run("absent network cannot preserve", v6, true,
        [](auto& c, auto) { c.networks.clear(); });
    run("nonphysical nonVPN network cannot preserve", v6, true,
        [](auto& c, auto) { c.networks[104] = {false, false}; });
    run("OEM netId not exempted", v6, true,
        [](auto& c, auto) {
            c.mIfindexToLastNetId = {{32, 10}, {11, 10}};
            c.currentMembership = {{11, 10}}; c.networks.emplace(10, Network{});
        });
    run("unset netId not exempted", v6, true,
        [](auto& c, auto) {
            c.mIfindexToLastNetId = {{32, 0}, {11, 0}};
            c.currentMembership = {{11, 0}}; c.networks.emplace(0, Network{});
        });
    for (const char* addr : {"fe80::1/64", "fe90::1/64", "169.254.2.3/16",
                            "::/128", "::1/128", "ff02::1/128", "0.0.0.0/32",
                            "127.0.0.1/8", "224.0.0.1/32", "255.255.255.255/32",
                            "not-an-address"}) {
        run((std::string("scoped/nonunicast/invalid address not exempted: ") + addr).c_str(),
            addr, true);
    }
    {
        NetworkController c;
        c.addInterfaceAddress(32, v6); c.addInterfaceAddress(11, v6);
        c.mIfindexToLastNetId = {{32, 104}, {11, 104}};
        c.currentMembership = {{11, 104}}; c.networks.emplace(104, Network{});
        check(!c.removeInterfaceAddress(32, v6), "first removal preserves same-network handover");
        check(c.removeInterfaceAddress(11, v6), "later last-address loss still requests cleanup");
    }
    {
        NetworkController c;
        check(c.removeInterfaceAddress(32, v6), "unknown address fails closed to cleanup");
        c.addInterfaceAddress(0, v6);
        check(c.mAddressToIfindices.empty(), "zero ifindex remains rejected");
    }
    std::cout << checks << " checks, " << failures
              << " failures (extracted production policy, network-state doubles only)\n";
    return failures ? 1 : 0;
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('tree', type=Path)
    p.add_argument('--cxx', default='c++')
    p.add_argument('--scratch', type=Path)
    args = p.parse_args()
    tree = args.tree.resolve()
    source = tree / 'system/netd/server/NetworkController.cpp'
    text = source.read_text()
    methods = [extract(text, marker) for marker in [
        'void NetworkController::addInterfaceAddress(',
        'bool NetworkController::removeInterfaceAddress(']]
    helper = ''
    if 'bool isUnscopedUnicastAddress(' in text:
        helper = extract(text, 'bool isUnscopedUnicastAddress(')
    scratch = args.scratch or (tree.parent / 'netd-handover-host-tests')
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='policy-', dir=scratch) as tmp:
        root = Path(tmp)
        code = root / 'regression.cpp'
        code.write_text(PRELUDE + '\n' + helper + '\n' + '\n\n'.join(methods) + TESTS)
        binary = root / 'regression'
        subprocess.run([args.cxx, '-std=c++20', '-Wall', '-Wextra', '-Werror',
                        '-pthread', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                        str(code), '-o', str(binary)], check=True)
        return subprocess.run([str(binary)]).returncode


if __name__ == '__main__':
    raise SystemExit(main())
