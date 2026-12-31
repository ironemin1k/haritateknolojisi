// Reorder indices after normal generation. No vertices are duplicated or
// moved, and each triangle belongs to just one tile even across a seam.
export function landTiles(geometry) {
  const xyz = geometry.getAttribute('position').array;
  const indices = geometry.index.array;
  const inland = geometry.getAttribute('uv')?.array; // x wildness, y metres from the waterline
  const groups = new Map();
  const owner = new Uint32Array(indices.length / 3);
  const scale = 256;
  for (let i=0; i<indices.length; i+=3) {
    const v = 3*indices[i];
    const key = (Math.floor(xyz[v+2]/scale)+32768)*65536+Math.floor(xyz[v]/scale)+32768;
    let tile = groups.get(key);
    if (!tile) {
      tile = {key, count:0, shore:0, lo:[Infinity,Infinity,Infinity], hi:[-Infinity,-Infinity,-Infinity]};
      groups.set(key,tile);
    }
    owner[i/3] = key;
    tile.count += 3;
    for (let n=i; n<i+3; n++) {
      // 1 rocky shore, 2 the pebble beach of Plaza Jedra
      const x = xyz[3*indices[n]];
      if (!inland) tile.shore = 2;
      else if (inland[2*indices[n]+1]<50 && xyz[3*indices[n]+2]>-80) tile.shore = Math.max(tile.shore, x>90 && x<365 ? 2 : 1);
      for (let axis=0; axis<3; axis++) {
        const f = xyz[3*indices[n]+axis];
        tile.lo[axis] = Math.min(tile.lo[axis],f);
        tile.hi[axis] = Math.max(tile.hi[axis],f);
      }
    }
  }
  let total = 0;
  const tiles = [...groups.values()].sort((a,b)=>a.key-b.key);
  for (const tile of tiles) {
    tile.start = tile.next = total;
    total += tile.count;
  }
  const sorted = new indices.constructor(indices.length);
  for (let i=0; i<indices.length; i+=3) {
    const tile = groups.get(owner[i/3]);
    sorted[tile.next++] = indices[i];
    sorted[tile.next++] = indices[i+1];
    sorted[tile.next++] = indices[i+2];
  }
  if (total!==indices.length || tiles.some(t=>t.next!==t.start+t.count))
    throw Error('Incomplete land tile layout');
  indices.set(sorted);
  geometry.userData.landTiles = tiles.map(t=>[t.start,t.count,...t.lo,...t.hi,t.shore]);
}
