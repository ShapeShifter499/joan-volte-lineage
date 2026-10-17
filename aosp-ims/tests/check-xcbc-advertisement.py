#!/usr/bin/env python3
"""Host regression for joan's XCBC advertisement and production Iwlan proposals.

Compiles the real Epdg*SaProposal classes against small framework policy doubles.
This tests proposal filtering/retention, NOT Android ABI, kernel crypto or ePDG.
The real product Soong build and on-device tests remain separate gates.
Usage: python3 check-xcbc-advertisement.py /build/los-joan
"""
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def main():
    tree = Path(sys.argv[1]).resolve()
    errors = 0
    overlay = tree / 'device/lge/joan-common/overlay/frameworks/base/core/res/res/values/config.xml'
    arrays = ET.parse(overlay).getroot().findall("string-array[@name='config_optionalIpSecAlgorithms']")
    values = [n.text.strip() for n in arrays[0]] if len(arrays) == 1 else []
    if values == ['xcbc(aes)']:
        print('PASS: joan advertises exactly xcbc(aes), without enabling unrelated algorithms', flush=True)
    else:
        print(f'FAIL: expected one xcbc(aes) declaration; got {values}', flush=True)
        errors += 1

    source = tree / 'packages/services/Iwlan/src/com/google/android/iwlan/epdg'
    framework = tree / 'packages/modules/IPsec/src/java/android/net/ipsec/ike/SaProposal.java'
    constants = re.findall(r'public static final int (\w+)\s*=\s*(\d+);', framework.read_text())
    decls = '\n'.join(f'public static final int {n}={v};' for n, v in constants)
    files = {
        'android/util/Log.java': '''package android.util;
public class Log {
 public static int e(String t,String m) { return 0; }
 public static int w(String t,String m) { return 0; }
}''',
        'android/util/Pair.java': '''package android.util;
public class Pair<A,B> {
 public final A first; public final B second;
 public Pair(A a,B b) {first=a;second=b;}
}''',
        'android/net/ipsec/ike/SaProposal.java': 'package android.net.ipsec.ike;\npublic class SaProposal {\n' + decls + '\n}',
        'android/net/ipsec/ike/ChildSaProposal.java': '''package android.net.ipsec.ike;
import java.util.*;
public class ChildSaProposal extends SaProposal {
 public static boolean xcbcEnabled;
 public static int unsupportedCalls;
 public final Set<Integer> integrity;
 public ChildSaProposal(Set<Integer> i) {integrity=new LinkedHashSet<>(i);}
 public static Set<Integer> getSupportedIntegrityAlgorithms() {
  Set<Integer> s=new HashSet<>(Set.of(0,2,12,13,14));
  if(xcbcEnabled) s.add(INTEGRITY_ALGORITHM_AES_XCBC_96);
  return s;
 }
 public static class Builder {
  Set<Integer> i=new LinkedHashSet<>(); int encr; boolean aead;
  public Builder addDhGroup(int x) {return this;}
  public Builder addEncryptionAlgorithm(int x,int k) {
   encr++;aead=x==18 || x==19 || x==20;return this;
  }
  public Builder addIntegrityAlgorithm(int x) {
   if(!getSupportedIntegrityAlgorithms().contains(x)) {
    unsupportedCalls++;throw new IllegalArgumentException("unsupported "+x);
   }
   i.add(x);return this;
  }
  public ChildSaProposal build() {
   if(encr==0 || (!aead && i.isEmpty())) throw new IllegalArgumentException("empty proposal");
   return new ChildSaProposal(i);
  }
 }
}''',
        'android/net/ipsec/ike/IkeSaProposal.java': '''package android.net.ipsec.ike;
import java.util.*;
public class IkeSaProposal extends SaProposal {
 public final Set<Integer> integrity;
 public IkeSaProposal(Set<Integer> i) {integrity=new LinkedHashSet<>(i);}
 public static class Builder {
  Set<Integer> i=new LinkedHashSet<>();
  public Builder addDhGroup(int x) {return this;}
  public Builder addEncryptionAlgorithm(int x,int k) {return this;}
  public Builder addIntegrityAlgorithm(int x) {i.add(x);return this;}
  public Builder addPseudorandomFunction(int x) {return this;}
  public IkeSaProposal build() {return new IkeSaProposal(i);}
 }
}''',
        'com/google/android/iwlan/epdg/XcbcRegression.java': '''package com.google.android.iwlan.epdg;
import android.net.ipsec.ike.*;
import java.util.*;
public class XcbcRegression {
 static int failures,checks;
 static void check(boolean b,String name) {
  checks++;System.out.println((b ? "PASS: " : "FAIL: ")+name);if(!b)failures++;
 }
 static void configure(EpdgSaProposal p) {
  p.addProposedIntegrityAlgorithm(new int[]{5,12});
  p.addProposedEncryptionAlgorithm(SaProposal.ENCRYPTION_ALGORITHM_AES_CBC,new int[]{128});
  p.addProposedAeadAlgorithm(SaProposal.ENCRYPTION_ALGORITHM_AES_GCM_16,new int[]{128});
  p.addProposedDhGroups(new int[]{SaProposal.DH_GROUP_2048_BIT_MODP});
 }
 public static void main(String[] args) {
  for(boolean enabled:new boolean[]{true,false}) {
   ChildSaProposal.xcbcEnabled=enabled;ChildSaProposal.unsupportedCalls=0;
   EpdgChildSaProposal child=new EpdgChildSaProposal();configure(child);
   ChildSaProposal proposed=child.buildProposedChildSaProposal();
   ChildSaProposal supported=child.buildSupportedChildSaProposal();
   check(proposed.integrity.contains(5)==enabled,"carrier XCBC follows advertised capability="+enabled);
   check(supported.integrity.contains(5)==enabled,"fallback XCBC follows advertised capability="+enabled);
   check(proposed.integrity.contains(12)&&supported.integrity.contains(12),"SHA256 retained capability="+enabled);
   check(ChildSaProposal.unsupportedCalls==0,"unsupported Child algorithms filtered before builder="+enabled);
   check(child.buildProposedChildSaAeadProposal().integrity.isEmpty(),"carrier AEAD unchanged="+enabled);
   check(child.buildSupportedChildSaAeadProposal().integrity.isEmpty(),"fallback AEAD unchanged="+enabled);
   EpdgIkeSaProposal ike=new EpdgIkeSaProposal();configure(ike);
   ike.addProposedPrfAlgorithm(new int[]{SaProposal.PSEUDORANDOM_FUNCTION_HMAC_SHA1});
   check(ike.buildProposedIkeSaProposal().integrity.contains(5),"IKE carrier XCBC independent of ESP capability="+enabled);
   check(ike.buildSupportedIkeSaProposal().integrity.contains(5),"IKE fallback XCBC independent of ESP capability="+enabled);
  }
  System.out.println("Proposal logic: "+checks+" checks, "+failures+" failures (host policy doubles, not kernel proof)");
  if(failures>0)System.exit(1);
 }
}''',
    }
    tmp_root = tree.parent / 'xcbc-host-tests'
    tmp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='logic-', dir=tmp_root) as tmp:
        root = Path(tmp)
        for name, text in files.items():
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        for name in ['EpdgSaProposal.java', 'EpdgChildSaProposal.java', 'EpdgIkeSaProposal.java']:
            (root / 'com/google/android/iwlan/epdg' / name).write_text((source / name).read_text())
        java = tree / 'prebuilts/jdk/jdk21/linux-x86/bin'
        subprocess.run([str(java / 'javac'), '-d', str(root / 'classes'),
                        *map(str, root.rglob('*.java'))], check=True)
        result = subprocess.run([str(java / 'java'), '-cp', str(root / 'classes'),
                                 'com.google.android.iwlan.epdg.XcbcRegression'])
        errors += result.returncode != 0
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
