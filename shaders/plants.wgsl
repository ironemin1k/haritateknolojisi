// Records shared by the culling pass and every plant, tree and rock shader.
struct Plant { p: vec3f, w: u32 };       // kind 6 bits, yaw 8, scale 8 (255: posed), colour 10
// centre, radius | tint, scale | reach, class, far image (-2: zero-based scale), height | autumn colour, share of leaves shed (-1: herb)
struct Kind { centre: vec4f, tint: vec4f, info: vec4f, leaf: vec4f };
struct Pose { m: mat4x4f, plant: vec4f, w: vec4u };
struct Rooted { p: vec3f, yaw: f32, scale: f32, kind: u32, shade: u32, pose: i32 };
fn rooted(a:Plant) -> Rooted {
  let q=(a.w>>14u)&255u;
  return Rooted(a.p,f32((a.w>>6u)&255u)*.02454369,f32(q)/255.*1.7+.3,a.w&63u,a.w>>22u,-1);
}
fn turn(p:vec3f,yaw:f32) -> vec3f {
  let c=cos(yaw); let s=sin(yaw);
  return vec3f(c*p.x+s*p.z,p.y,c*p.z-s*p.x);
}
