# Compare with identical graphics, relief, wind and season settings.
save tests/karst-slot.json
window 1600 900
upscale none 0
lang tr
roam
testtraffic 0
drive 11
view 0
clean 1
set music 0
# A tilted ridge in grazing light.
hour 16.75 1
put 5812 2780 0
lens 5812 870 2780 5721 878 2634 40.84 0
run .64
shot karst-spires
# Gravel close to the lens.
hour 16.45 1
put 6217.72 -7822.24 -168.61
lens 6225.22 1017.19 -7843.35 6222.38 1014.6 -7839.7 38.73 0
run .64
shot karst-rock
# Cross 24 and 60 metres along the same ray to a surveyed scree patch.
lens 6224 1034.983 -7856.28 6224 1015.943 -7842 26 0
run .48
shot karst-23-8
lens 6224 1035.303 -7856.52 6224 1015.943 -7842 26 0
run .48
shot karst-24-2
lens 6224 1063.783 -7877.88 6224 1015.943 -7842 26 0
run .48
shot karst-59-8
lens 6224 1064.103 -7878.12 6224 1015.943 -7842 26 0
run .48
shot karst-60-2
# Mixed slopes in the middle distance.
hour 16.7 1
lens 6245 1040 -7864 6195 1009 -7801 24.99 0
run .64
shot karst-alpine
pace 240
# Eroded road cut and exposed ledges.
hour 6.4 1
put 1894.6 -994.74 207.98
lens 1890.09 667.64 -997.15 1894.4 666.5 -992.6 48.21 0
run .64
shot karst-pass
