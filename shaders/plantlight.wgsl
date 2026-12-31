// Shared by the two meshes of a fading plant. Keep the low nine bits for
// the coverage mask and pack wetness (8) and light (15) above them.
var<private> canopy:u32;
fn skyOver(p:vec3f) -> u32 {
  let wet=u32(clamp(weatherAt(p.xz).y,0.,1.)*255.);
  let light=u32(min(.998,mountainSun(p)*weatherLight(p))*32768.+.5);
  return (wet<<24u)|(light<<9u);
}
