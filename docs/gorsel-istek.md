# Görsel isteği

Bu sayfa bir görsel üretecine (ChatGPT) verilen iş listesidir. Komutlar İngilizce, çünkü modeller bitki adlarını ve çekim terimlerini İngilizce daha doğru anlıyor.

## Nasıl teslim edilir

1. `claude/electric-dreams-isik` dalından `gorsel/istek-1` adlı yeni bir dal açın.
2. Dosyaları aşağıdaki adlarla `gorsel/` klasörüne koyun. Kodda ve başka dosyalarda hiçbir şeyi değiştirmeyin.
3. PR'ı `main` dalına değil, `claude/electric-dreams-isik` dalına açın ve birleştirmeyin. Görseller oradan alınıp işlenecek.
4. Bölümleri sırayla yapın. A bölümü tek başına da işe yarar, biten bölüm beklemeden gönderilebilir.

Her dosya için: PNG, üretecin verdiği en büyük boy, küçültülmemiş, keskinleştirilmemiş. Yazı, imza, çerçeve, filigran yok. Göndermeden önce her görseli açıp "Kabul" satırına göre kontrol edin, tutmayanı yeniden üretin.

---

## A. Hedef kareler (önce bunlar)

`docs/hedef/` içindeki altı kare oyunun bugünkü hâli. Her birini girdi olarak verin, aynı açıdan 2026 düzeyinde bir oyun karesine çevirtin. Bu resimler oyuna girmeyecek, ışığın, rengin ve sıklığın hedefi olacak.

Ortak komut:

```
Use the attached game screenshot as the exact layout. Keep the camera, lens, horizon, road shape, road markings, mountains, and the position and size of every tree, bush and rock unchanged. Repaint it as a real in-engine frame from a 2026 AAA open-world game with top-tier realism, set in Dalmatia, Croatia. Photographic daylight, physically correct exposure, soft highlight roll-off, no HDR look, no oversharpening, no oversaturation. Dense natural vegetation with individually readable leaves, sunlight passing through leaves, soft sky light and bounced light filling the shadows, contact shadows under every plant and stone. Real weathered limestone, real ground cover with dry grass, needles, leaf litter and small stones. Air perspective that increases gently with distance. No people, no cars, no text, no logo, no HUD. 16:9.
```

Kareye özel ek cümle:

| Girdi | Çıktı | Komuta eklenecek cümle |
|---|---|---|
| `docs/hedef/sahil-yolu.jpg` | `gorsel/hedef/sahil-yolu.png` | `Late morning on a coastal road, maquis and garrigue between limestone outcrops, old sun-bleached asphalt.` |
| `docs/hedef/orman-kenari.jpg` | `gorsel/hedef/orman-kenari.png` | `Edge of a downy oak and manna ash wood, sun from behind the trees, translucent rim-lit leaves, deep but readable shade.` |
| `docs/hedef/koru.jpg` | `gorsel/hedef/koru.png` | `Mountain gravel road through black pine and beech, low morning sun, light shafts in the haze between the trunks.` |
| `docs/hedef/karst-yamac.jpg` | `gorsel/hedef/karst-yamac.png` | `Karst hillside with black pine, juniper and dry grass between pale limestone pavements, afternoon sun.` |
| `docs/hedef/ana-yol.jpg` | `gorsel/hedef/ana-yol.png` | `Four-lane main road towards a limestone peak, dusty verge with tall dry grass, worn galvanised guard rail.` |
| `docs/hedef/dag-yolu.jpg` | `gorsel/hedef/dag-yolu.png` | `Gravel mountain road under limestone cliffs, clear noon light, pale dust on the road.` |

Kabul: resim girdinin üstüne konduğunda yol, ufuk ve büyük ağaçlar aynı yerde duruyor.

---

## B. Ağaç dalları

Kullandığımız ücretsiz tarama arşivinde (Poly Haven) bu türler yok. Her tür için bir sayfa.

Ortak komut, `{SPECIES}` ve `{DETAIL}` yerine tablodaki sözler gelir:

```
Botanical scan sheet for game foliage. Six separate small twigs of {SPECIES}, each about 20 cm long, {DETAIL}. Laid out in a 3 by 2 grid with generous empty space between them, nothing touching or overlapping between twigs, nothing cropped. Every twig grows straight up from the bottom of its cell. Photographed straight from above with an orthographic macro lens, perfectly even shadowless diffuse light like a flatbed scanner, no specular highlights, no cast shadows, no depth of field blur, everything in focus. Natural colour, natural variation, a few blemishes, insect bites and yellowing spots. Each twig different. Fully transparent background, clean cut edges, no halo. Square image, maximum resolution.
```

| Dosya | `{SPECIES}` | `{DETAIL}` |
|---|---|---|
| `gorsel/dal/tuylu-mese.png` | downy oak, Quercus pubescens | 8 to 12 lobed leaves with rounded lobes, grey-green, clustered near the tip |
| `gorsel/dal/pirnal.png` | holm oak, Quercus ilex | 14 to 20 small leathery dark green leaves, some slightly toothed, grey underside visible on two or three |
| `gorsel/dal/kayin.png` | European beech, Fagus sylvatica | 8 to 12 oval leaves with parallel veins and wavy edge, alternate along a thin zigzag twig |
| `gorsel/dal/cicekli-disbudak.png` | manna ash, Fraxinus ornus | 3 or 4 compound leaves of 7 leaflets each |
| `gorsel/dal/zeytin.png` | olive, Olea europaea | 16 to 24 narrow leaves in opposite pairs, some showing the silvery underside |
| `gorsel/dal/karakavak.png` | black poplar, Populus nigra | 7 to 10 triangular leaves on long stalks |
| `gorsel/dal/halep-cami.png` | Aleppo pine, Pinus halepensis | soft thin light green needles in pairs, 7 to 10 cm, brush-like towards the tip |
| `gorsel/dal/karacam.png` | black pine, Pinus nigra | stiff dark green needles in pairs, 10 to 15 cm, dense brush around the shoot |
| `gorsel/dal/servi.png` | Italian cypress, Cupressus sempervirens | dark green scale-leaved fans, finely branched |
| `gorsel/dal/katran-ardici.png` | prickly juniper, Juniperus oxycedrus | short sharp needles in threes, a few red-brown berries |
| `gorsel/dal/sakiz.png` | mastic, Pistacia lentiscus | compound leaves with 8 to 10 small glossy leaflets, a few red berries |
| `gorsel/dal/zakkum.png` | oleander, Nerium oleander | long narrow leaves in threes, two of the six twigs carrying pink flowers |
| `gorsel/dal/katirtirnagi.png` | Spanish broom, Spartium junceum | thin green rush-like stems, almost no leaves, four of the six with yellow pea flowers |

Kabul: zemin gerçekten saydam, altı dal birbirine değmiyor, gölge ve parlama yok, tür doğru.

---

## C. Çayır ve yol kenarı bitkileri

Ortak komut:

```
Plant sprite sheet for game ground cover. Six different whole specimens of {PLANT}, {DETAIL}, each standing upright and seen straight from the side at ground level, roots and soil not shown, base of every stem on the same horizontal line within its cell. 3 by 2 grid with generous empty space, nothing touching between specimens, nothing cropped. Real photographic detail, perfectly even shadowless diffuse light, no specular highlights, no cast shadows, no blur. Fully transparent background, clean cut edges, no halo. Square image, maximum resolution.
```

| Dosya | `{PLANT}` | `{DETAIL}` |
|---|---|---|
| `gorsel/ot/kuru-ot.png` | dry Mediterranean bunch grass, Brachypodium and Stipa | straw yellow with a little green at the foot, thin seed heads, 30 to 60 cm |
| `gorsel/ot/taze-ot.png` | wild meadow grass | fresh green, mixed blade widths, some bent, 20 to 40 cm |
| `gorsel/ot/gelincik.png` | common poppy, Papaver rhoeas | open flowers, buds and seed heads on hairy stems, 30 to 50 cm |
| `gorsel/ot/adacayi.png` | Dalmatian sage, Salvia officinalis | grey-green bushy clump, half of them with violet flower spikes |
| `gorsel/ot/olmez-cicek.png` | immortelle, Helichrysum italicum | silvery narrow leaves, small yellow flower heads |
| `gorsel/ot/papatya.png` | wild chamomile and ox-eye daisy | loose clump, flowers at different heights |
| `gorsel/ot/rezene.png` | wild fennel, Foeniculum vulgare | feathery leaves, yellow umbels, 80 to 120 cm |
| `gorsel/ot/egrelti.png` | bracken fern, Pteridium aquilinum | full fronds, two of them turning brown |

Kabul: B bölümüyle aynı, ek olarak bitkilerin dibi aynı çizgide.

---

## D. Yol izleri

Ortak komut:

```
Decal sheet for a game road, seen straight from above, orthographic, perfectly even shadowless light. {CONTENT}. Each item separate with generous empty space between them, irregular natural edges, real photographic detail. Fully transparent background outside the items. Square image, maximum resolution.
```

| Dosya | `{CONTENT}` |
|---|---|
| `gorsel/yol/yama.png` | `Six asphalt repair patches of different age and darkness, hand-cut irregular outlines, sealed with thin black bitumen at the edge` |
| `gorsel/yol/catlak.png` | `Eight long natural asphalt cracks, some branching, some filled with black bitumen, some with dust and tiny weeds` |
| `gorsel/yol/leke.png` | `Ten road stains: oil drips, a diesel spill, dried mud from tractor tyres, a rubber skid mark pair, white dust` |
| `gorsel/yol/dokuntu.png` | `Scattered roadside litter of nature: dry pine needles in drifts, brown oak leaves, pine cones, small limestone chips, twigs` |

Kabul: her parça ayrı duruyor, zemin saydam, üstünde yazı yok.
