# Native material checks. Compare with the same season, quality and resolution.
save tests/adriatic-slot.json
window 1920 1080
upscale none 0
lang tr
roam
testtraffic 0
drive 11
view 0
clean 1
set music 0
put -3672.73 -1063.25 135
hour 8.77 1
lens -3444 69 -932 -3672.73 21 -1063.25 45 0
run .65
shot adriatic-pag
hour 18.39 1
lens -3526 11 -978 -3672.73 22 -1063.25 56 0
run .65
shot adriatic-waterline
hour 8.94 1
lens -3628 38.6 -1107 -3711 36.35 -1024 44.5 0
run .6
shot adriatic-dry
hour 8.94 3
run 28
shot adriatic-rain
hour 8.94 1
run 1
shot adriatic-drying
hour 16.26 1
put -2016 608 135
lens -2061 5.5 781 -2051 3 792 30.68 0
run 35
shot adriatic-marina
hour 22 1
run .65
shot adriatic-night
