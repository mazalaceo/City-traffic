// Unzip gzip data in plain JavaScript. Only used by old browsers that have no built-in unzip
// (DecompressionStream). It follows the public "deflate" recipe (RFC 1951).
function gunzip(data) {
  const n = data.length;
  if (data[0] !== 31 || data[1] !== 139 || data[3] !== 0) throw new Error("not the gzip data we expect");
  // the last four bytes of a gzip file say how long the unzipped data is
  const out = new Uint8Array((data[n - 4] | data[n - 3] << 8 | data[n - 2] << 16 | data[n - 1] << 24) >>> 0);
  let pos = 10, buf = 0, have = 0, o = 0;
  function bits(need) {
    let v = buf;
    while (have < need) { v |= data[pos++] << have; have += 8; }
    buf = v >>> need; have -= need;
    return v & ((1 << need) - 1);
  }
  // a Huffman table: how many codes there are of each length, and which symbols they stand for
  function table(lengths) {
    const count = new Array(16).fill(0), symbol = [], first = [0, 0];
    for (const l of lengths) count[l]++;
    count[0] = 0;
    for (let i = 1; i < 15; i++) first[i + 1] = first[i] + count[i];
    lengths.forEach((l, s) => { if (l) symbol[first[l]++] = s; });
    return { count, symbol };
  }
  function decode(t) {
    let code = 0, first = 0, index = 0;
    for (let len = 1; len < 16; len++) {
      code |= bits(1);
      const c = t.count[len];
      if (code - first < c) return t.symbol[index + code - first];
      index += c; first = (first + c) << 1; code <<= 1;
    }
    throw new Error("damaged data");
  }
  const LEN = [3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
  const LEN_X = [0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
  const DIST = [1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
  const DIST_X = [0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
  let last = 0;
  while (!last) {
    last = bits(1);
    const type = bits(2);
    if (type === 0) {                       // a block stored as it is
      buf = 0; have = 0;
      const len = data[pos] | data[pos + 1] << 8;
      pos += 4;
      out.set(data.subarray(pos, pos + len), o);
      pos += len; o += len;
      continue;
    }
    let lengths, dists;
    if (type === 1) {                       // the standard tables
      const l = [];
      for (let i = 0; i < 288; i++) l.push(i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8);
      lengths = table(l); dists = table(new Array(30).fill(5));
    } else {                                // tables sent inside the data
      const nl = bits(5) + 257, nd = bits(5) + 1, nc = bits(4) + 4;
      const order = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15], cl = new Array(19).fill(0);
      for (let i = 0; i < nc; i++) cl[order[i]] = bits(3);
      const codes = table(cl), all = [];
      while (all.length < nl + nd) {
        const s = decode(codes);
        if (s < 16) { all.push(s); continue; }
        const value = s === 16 ? all[all.length - 1] : 0;
        let times = s === 16 ? 3 + bits(2) : s === 17 ? 3 + bits(3) : 11 + bits(7);
        while (times--) all.push(value);
      }
      lengths = table(all.slice(0, nl)); dists = table(all.slice(nl));
    }
    for (;;) {
      const s = decode(lengths);
      if (s < 256) { out[o++] = s; continue; }
      if (s === 256) break;                 // end of the block
      let len = LEN[s - 257] + bits(LEN_X[s - 257]);
      const d = decode(dists);
      const back = DIST[d] + bits(DIST_X[d]);
      while (len--) { out[o] = out[o - back]; o++; }   // copy something seen before
    }
  }
  return out;
}
