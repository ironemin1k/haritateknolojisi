// Project the same opening onto the eye and both shadow maps. The vertical
// coordinate is the fraction of panel height. Horizontal values are metres.
fn railStripe(d:f32,halfWidth:f32,pixel:f32) -> f32 {
  let halfPixel=pixel*.5;
  return clamp((min(halfPixel,d+halfWidth)-max(-halfPixel,d-halfWidth))/pixel,0.,1.);
}
fn railFill(uv:vec2f,footprint:vec2f) -> f32 {
  let width=max(footprint,vec2f(.0002));
  let y=-uv.y;
  let top=clamp(.5+(y-.955)/width.y,0.,1.);
  let rails=max(top,railStripe(y-.10,.022,width.y));
  let d=(fract(uv.x/.115)-.5)*.115;
  let bars=railStripe(d,.0095,width.x)*(1.-smoothstep(.041,.093,width.x));
  return rails+(1.-rails)*bars;
}
