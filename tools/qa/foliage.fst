# Use the same season, wind and quality on both builds.
save tests/foliage-slot.json
window 1600 900
upscale none 0
lang tr
roam
testtraffic 0
drive 11
view 0
clean 1
set music 0
# Overlapping leaves in the shade of the field boundary.
hour 10.37 1
put 9132 -7526.57 0
lens 9137 605.4 -7524 9141.4 605 -7526.6 41.55 0
run .64
shot foliage-field
# Rain on the same hedge.
hour 16.48 3
lens 9138 605.5 -7526.12 9141.2 605.04 -7526.58 32.64 0
run 24
hour 16.48 1
run 2
shot foliage-broom
# Light through an oak with the sun behind the canopy.
hour 8.45 1
put 475 -3216 79
lens 468.4 339.6 -3220 476.1 341.1 -3216.6 33.30 0
run 35
shot foliage-oak
# High, wind-trained larches.
hour 16.52 1
put 6217.72 -7822.24 -168.61
lens 6225.22 1017.19 -7843.35 6221.2 1018.1 -7835.48 44.46 0
run .64
shot foliage-larch
# Pan across the distant crowns. Record frame times here on the target GPU.
hour 8.32 1
put 1894.6 -994.74 207.98
lens 1890.09 667.64 -997.15 1895.78 667.25 -994.11 43 0
run .64
shot foliage-ridge
pace 240
lens 1890.59 667.64 -997.15 1895.78 667.25 -994.11 43 0
run .5
shot foliage-ridge-offset
