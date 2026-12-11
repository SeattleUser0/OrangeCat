#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Orange Cat: build/host/web/engines.json, every engine a unit can hold as the firmware itself shows it (tests/web_engines.c).
#   tests/web_engines.sh [OUTDIR]       (CC may be given; the switches are tools/orangecat_engines.sh's, the build set)
set -e
cd "$(dirname "$0")/.."
OUT=${1:-build/host}
CC=${CC:-cc -O1}
BS=$(grep '^export OC_' tools/orangecat_engines.sh | grep -o 'OC_[A-Z0-9_]*=1' | sed 's/^/-D/' | tr '\n' ' ')
BE=$(grep '^export MELODEE_' tools/orangecat_engines.sh | grep -o 'MELODEE_[A-Z0-9_]*=[01]' | sed 's/^/-D/' | tr '\n' ' ')
F="$BS $BE -DMELODEE_USB_AUDIO=1 -w -Ibuild/gen -Ifirmware/src -Itests -Itools/module"
mkdir -p "$OUT/web"
sep='['
{
# engine:unit:extra flags ('-' no unit: built in)
for row in DRUMX:-: MACRO:-: SHAPES:module_host_tu: WHEEL:module_host_wheel_tu: PROPHET:module_host_prophet_tu:-DMELODEE_DUAL_CORE=0 \
           X0X303:module_host_x0x303_tu: SUPERSAW:module_host_supersaw_tu: BRASS:module_host_brassophone_tu: MIXTUR:module_host_mixtur_tu: \
           FMBELL:module_host_fmbell_tu: DDDD:module_host_dddd_tu: AETHER:module_host_aether_tu: ARC:module_host_arc_tu: WAVE:module_host_wave_tu: ; do
    name=${row%%:*}; rest=${row#*:}; unit=${rest%%:*}; extra=${rest#*:}
    link=
    if [ "$unit" != - ]; then
        $CC -c $F $extra -Itools/module/op1r -Ifirmware/src/x0x -o "$OUT/web_eng_${name}_tu.o" "tests/$unit.c"
        link="-DDUMP_UNIT $OUT/web_eng_${name}_tu.o"
    fi
    $CC $F $extra -DDUMP_ENGINE=ENGI_$name tests/web_engines.c $link -o "$OUT/web_eng_$name" -lm
    printf '%s\n' "$sep"; sep=,
    "$OUT/web_eng_$name"
done
echo ']'
} > "$OUT/web/engines.json"
