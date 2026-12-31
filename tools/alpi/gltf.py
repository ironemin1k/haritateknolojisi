"""Minimal glTF reader and an off-screen renderer for baking plants and rocks."""
import json, os, numpy as np
from PIL import Image
import moderngl

TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


class Mesh:
    """Triangles as flat arrays: p, n, t of shape (count, 3, k), with one material name each."""
    def __init__(self, name, material, p, n, t):
        self.name, self.material, self.p, self.n, self.t = name, material, p, n, t


def load(folder):
    g = [f for f in os.listdir(folder) if f.endswith('.gltf')][0]
    d = json.load(open(os.path.join(folder, g), encoding='utf-8'))
    buffers = []
    for b in d['buffers']:
        path = os.path.realpath(os.path.join(folder, b['uri']))
        if not path.startswith(os.path.realpath(folder)): raise ValueError('Outside folder')
        buffers.append(np.memmap(path, np.uint8, 'r'))
    def read(i):
        a = d['accessors'][i]; v = d['bufferViews'][a['bufferView']]
        T = TYPES[a['componentType']]; k = WIDTH[a['type']]
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0); s = v.get('byteStride', 0)
        item = np.dtype(T).itemsize * k
        raw = buffers[v['buffer']]
        if s and s != item:
            q = np.lib.stride_tricks.as_strided(raw[o:], (a['count'], item), (s, 1)).copy()
            return q.view(T).reshape(-1, k)
        return np.frombuffer(raw[o:o + item * a['count']].tobytes(), T).reshape(-1, k)
    def texture(i):
        if i is None: return None
        t = d['textures'][i['index']]
        s = t.get('source', t.get('extensions', {}).get('EXT_texture_webp', {}).get('source'))
        return os.path.join(folder, d['images'][s]['uri'])
    materials = {}
    for m in d['materials']:
        q = m.get('pbrMetallicRoughness', {})
        materials[m['name']] = dict(colour=texture(q.get('baseColorTexture')), normal=texture(m.get('normalTexture')),
                                    arm=texture(q.get('metallicRoughnessTexture')), mode=m.get('alphaMode', 'OPAQUE'),
                                    cut=m.get('alphaCutoff', .5))
    out = []
    for n in d['nodes']:
        if 'mesh' not in n: continue
        for p in d['meshes'][n['mesh']]['primitives']:
            i = read(p['indices']).ravel().astype(np.int64)
            f = lambda k: read(p['attributes'][k]).astype(np.float32)[i].reshape(-1, 3, WIDTH[d['accessors'][p['attributes'][k]]['type']])
            pos, nor = f('POSITION'), f('NORMAL')
            uv = f('TEXCOORD_0') if 'TEXCOORD_0' in p['attributes'] else np.zeros((len(pos), 3, 2), np.float32)
            sc = np.array(n.get('scale', [1, 1, 1]), np.float32)
            out.append(Mesh(n['name'], d['materials'][p['material']]['name'], pos * sc, nor, uv))
    return out, materials


VERT = '''#version 330
uniform mat4 vp; uniform mat3 frame;
in vec3 p; in vec3 n; in vec2 t; in float o;
out vec3 N; out vec2 T; out float D; out float O; out vec3 P;
void main(){ gl_Position=vp*vec4(p,1.); N=frame*n; T=t; D=gl_Position.z; O=o; P=p; }'''
FRAG = '''#version 330
uniform sampler2D colour; uniform sampler2D bump; uniform float cut; uniform vec3 tint; uniform bool two; uniform mat3 frame;
in vec3 N; in vec2 T; in float D; in float O; in vec3 P;
layout(location=0) out vec4 c; layout(location=1) out vec4 m;
void main(){
  vec4 a=texture(colour,T);
  if(cut>0. && a.a<cut) discard;
  vec3 n=normalize(N);
  vec3 dx=dFdx(P), dy=dFdy(P); vec2 ux=dFdx(T), uy=dFdy(T);
  vec3 q=frame*cross(dy,dx); 
  vec3 tx=frame*(dx*uy.y-dy*ux.y), ty=frame*(dy*ux.x-dx*uy.x);
  float det=ux.x*uy.y-uy.x*ux.y;
  if(!gl_FrontFacing && two) n=-n;
  vec3 b=texture(bump,T).xyz*2.-1.;
  if(abs(det)>1e-12){
    tx=tx/det; ty=ty/det;
    tx=normalize(tx-n*dot(n,tx)+1e-9); ty=normalize(ty-n*dot(n,ty)+1e-9);
    n=normalize(tx*b.x+ty*b.y+n*max(.2,b.z));
  }
  if(n.z<0. && two) n.z=-n.z;
  c=vec4(pow(a.rgb,vec3(2.2))*tint*O,1.); m=vec4(n*.5+.5,D*.5+.5);
}'''


class Renderer:
    """Orthographic captures with supersampling: linear colour + coverage, normal in view space + depth."""
    def __init__(self):
        self.ctx = moderngl.create_standalone_context()
        self.prog = self.ctx.program(vertex_shader=VERT, fragment_shader=FRAG)
        self.textures, self.targets, self.plain = {}, {}, False   # plain: keep normals in object space
        self.flat = self.ctx.texture((1, 1), 3, bytes([128, 128, 255]))
        self.white = self.ctx.texture((1, 1), 4, bytes([255] * 4))

    def texture(self, path):
        if path is None: return self.white
        if path not in self.textures:
            im = Image.open(path)
            im = im.convert('RGBA')
            t = self.ctx.texture(im.size, 4, im.tobytes()); t.build_mipmaps(); t.anisotropy = 8.
            self.textures[path] = t
        return self.textures[path]

    def upload(self, mesh, shade=None):
        o = np.ones((len(mesh.p), 3, 1), np.float32) if shade is None else np.broadcast_to(np.asarray(shade, np.float32).reshape(-1, 1, 1), (len(mesh.p), 3, 1))
        data = np.concatenate([mesh.p, mesh.n, mesh.t, o], 2).astype('f4')
        b = self.ctx.buffer(data.tobytes())
        return self.ctx.vertex_array(self.prog, [(b, '3f 3f 2f 1f', 'p', 'n', 't', 'o')]), b

    def target(self, w, h):
        if (w, h) not in self.targets:
            c = self.ctx.texture((w, h), 4, dtype='f2'); m = self.ctx.texture((w, h), 4, dtype='f2')
            self.targets[(w, h)] = (self.ctx.framebuffer([c, m], self.ctx.depth_renderbuffer((w, h))), c, m)
        return self.targets[(w, h)]

    def draw(self, items, right, up, forward, centre, half, w, h, ss=4, depth=None):
        """items: (vao, colour path, normal path, cut, tint). Returns colour (h,w,4) premultiplied average and normal/depth."""
        W, H = w * ss, h * ss
        fb, c, m = self.target(W, H)
        fb.use(); self.ctx.viewport = (0, 0, W, H)
        self.ctx.enable(moderngl.DEPTH_TEST); self.ctx.disable(moderngl.CULL_FACE); self.ctx.disable(moderngl.BLEND)
        fb.clear(0, 0, 0, 0, 1.)
        r, u, f = (np.asarray(v, np.float64) for v in (right, up, forward))
        hz = depth or max(half) * 4
        M = np.eye(4)
        M[0, :3], M[1, :3], M[2, :3] = r / half[0], u / half[1], f / hz
        M[:3, 3] = -M[:3, :3] @ np.asarray(centre, np.float64)
        F = np.stack([r, u, -f])
        self.prog['vp'].write(M.T.astype('f4').tobytes())
        if self.plain: F = np.eye(3)
        self.prog['frame'].write(F.T.astype('f4').tobytes())
        for vao, col, nor, cut, tint in items:
            self.texture(col).use(0); (self.texture(nor) if nor else self.flat).use(1)
            for k, v in dict(colour=0, bump=1, cut=cut, tint=tuple(tint), two=cut > 0).items():
                if k in self.prog: self.prog[k] = v
            vao.render()
        import torch
        read = lambda t: torch.frombuffer(bytearray(t.read()), dtype=torch.float16).cuda().view(H, W, 4).flip(0).float()
        A, B = read(c), read(m)
        B = B * (A[..., 3:] > 0)
        down = lambda X: X.view(h, ss, w, ss, 4).mean((1, 3)).cpu().numpy()
        return down(A), down(B)


def srgb8(c):
    c = np.clip(c, 0, 1)
    return (np.where(c < .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255 + .5).astype(np.uint8)
