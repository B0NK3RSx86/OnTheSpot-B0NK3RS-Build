#!/bin/bash
# Release zips (+ test zips v${T}) for OnTheSpot-B0NK3RS-Build from /root/build output.
set -e
V=2.5.0; T=2.5.9; N=OnTheSpot-B0NK3RS-Build
SRC=/home/claude/src/onthespot-2.0.3
# Every folder must be enterable and every file readable for all users, otherwise
# macOS cannot load the app code (2.5.0: folders with mode 0600 -> "No module named onthespot.main").
for D in /root/macbuild /root/macarm /root/build/dist/OnTheSpot; do
  find "$D" -type d -exec chmod u+rwx,go+rx {} +
  BAD=$(find "$D" \( -type d ! -perm -755 \) -o \( -type f ! -perm -444 \) | head -1)
  [ -z "$BAD" ] || { echo "Permission problem: $BAD"; exit 1; }
done
Z=/home/claude/wtest/zips; rm -rf $Z; mkdir -p $Z/ordner $Z/one $Z/t9o $Z/t9e
cp -r /root/build/dist/OnTheSpot $Z/ordner/OnTheSpot
cp /root/build/Windows-Hinweise.txt $Z/ordner/OnTheSpot/
cp $SRC/LICENSE $Z/ordner/OnTheSpot/LICENSE.txt; cp $SRC/DISCLAIMER.md $Z/ordner/OnTheSpot/
cp /root/build/THIRD-PARTY-NOTICES-windows.txt $Z/ordner/OnTheSpot/THIRD-PARTY-NOTICES.txt
(cd $Z/ordner && zip -qr -X ../$N-${V}-Windows-Ordner.zip OnTheSpot)
cp /root/build/out/OnTheSpot.exe $Z/one/$N-${V}.exe
cp $SRC/LICENSE $Z/one/LICENSE.txt; cp $SRC/DISCLAIMER.md $Z/one/; cp /root/build/THIRD-PARTY-NOTICES-windows.txt $Z/one/THIRD-PARTY-NOTICES.txt
(cd $Z/one && zip -q -X ../$N-${V}-Windows.zip $N-${V}.exe LICENSE.txt DISCLAIMER.md THIRD-PARTY-NOTICES.txt)
# test versions
cp -r $Z/ordner/OnTheSpot $Z/t9o/OnTheSpot
sed -i "s/\"version\": \"v${V}\"/\"version\": \"v${T}\"/" $Z/t9o/OnTheSpot/_internal/onthespot/otsconfig_default.json
grep '"version"' $Z/t9o/OnTheSpot/_internal/onthespot/otsconfig_default.json
(cd $Z/t9o && zip -qr -X ../TEST-${T}-Windows-Ordner.zip OnTheSpot)
cp /root/build/out/OnTheSpot.exe $Z/t9e/$N-${T}.exe
(cd $Z/t9e && zip -q -X ../TEST-${T}-Windows.zip $N-${T}.exe)
# macOS
for pair in "macbuild:Intel" "macarm:AppleSilicon"; do
  D=${pair%%:*}; L=${pair##*:}
  cp $SRC/LICENSE /root/$D/LICENSE.txt; cp $SRC/DISCLAIMER.md /root/$D/; cp /root/build/THIRD-PARTY-NOTICES-mac.txt /root/$D/THIRD-PARTY-NOTICES.txt
  (cd /root/$D && zip -qry -X $Z/$N-${V}-macOS-$L.zip OnTheSpot.app "Anleitung - zuerst lesen.txt" LICENSE.txt DISCLAIMER.md THIRD-PARTY-NOTICES.txt)
done
python3 /root/build/make_notices.py mac /root/macbuild/OnTheSpot.app --out /tmp/check-notices.txt >/dev/null
ls -la $Z/*.zip
