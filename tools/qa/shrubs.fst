# #69. No F1 data or personal save required. 1) Stationary load and release.
# 2) Grazing contact on one side. 3) Moving tyre and branch sound events.
save tests/shrub-regression-slot.json
window 1600 900
upscale none 0
lang tr
roam
drive 11
view 0
clean 1
testtraffic 0
hour 12.5850609466667 1
put 6217.723706946983 -7822.240453311184 -168.61130660574204
lens 6218.795707006921 1015.9759877399415 -7817.502257891412 6217.723663955304 1013.8855772620027 -7822.2404585080385 50.000000000001336 5.24434505008289e-06
run .32
brush .54 .91 0
shot shrub-regression-69
lens 6216.3 1014.4 -7817.7 6218.26 1013.2 -7821.6 43 0
run .4
brush .52 .91 0
shot shrub-regression-near
put 6230 -7805 155
run .28
brush .03 .26 0
shot shrub-regression-left
run .66
brush .015 .16 0
shot shrub-regression-1
run 2.5
brush 0 .07 0
shot shrub-regression-4
run 10
brush 0 .001 0
shot shrub-regression-rest
put 6217.7 -7822.98 180
run .48
brush .07 .38 0
shot shrub-regression-light
put 6230 -7805 155
run .15
brush 0 .07 0
shot shrub-regression-brush
run 1
brush 0 .001 0
shot shrub-regression-recover
lens 6215.9 1014.77 -7818.7 6219.37 1013.4 -7821.96 51 0
set music 0
listen shrub-regression-dal
put 6225.5 -7822.72 180 24
surface
run .28
brush 0 .03 0
nextframe shrub-regression-n1
run .27
brush .30 .98 1
nextframe shrub-regression-n2
run .32
brush .44 .99 1
nextframe shrub-regression-n3
run .39
brush .15 .95 1
nextframe shrub-regression-n4
run .53
brush .05 .63 1
nextframe shrub-regression-n5
surface
run 1.4
brush .025 .43 1
shot shrub-regression-n6
brush .01 .43 1
listen
run 12
brush 0 .001 1
