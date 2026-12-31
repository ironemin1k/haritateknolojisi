"""One pack of raw bytes and a JSON index, merged part by part."""
import json, os


class Pack:
    """Each part keeps its own pair of files, so the ground can be rebuilt without the woods."""
    def __init__(self, folder, part):
        os.makedirs(folder, exist_ok=True)
        self.base = os.path.join(folder, part)
        self.f = open(self.base + '.bin', 'wb')
        self.db = {}

    def put(self, data):
        while self.f.tell() % 256: self.f.write(b'\0')
        start = self.f.tell()
        self.f.write(data if isinstance(data, bytes) else data.tobytes())
        return [start, self.f.tell() - start]

    def texture(self, name, fmt, w, h, chains, dim='2d'):
        """chains: one list of mip levels for every layer."""
        mips = len(chains[0])
        self.db.setdefault('textures', {})[name] = dict(format=fmt, w=w, h=h, layers=len(chains), mips=mips, dim=dim,
                                                        levels=[[self.put(c[m]) for m in range(mips)] for c in chains])

    def close(self):
        self.f.close()
        json.dump(self.db, open(self.base + '.json', 'w'))
        print(os.path.basename(self.base), round(os.path.getsize(self.base + '.bin') / 1e6, 1), 'MB', flush=True)
