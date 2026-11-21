// Shared by the review page and its tests. Obfuscation only: anyone can run this code.
(function (root) {
  function fnv1a(s) {                       // 32-bit FNV-1a over UTF-16 code units
    var h = 2166136261 >>> 0;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
    return h >>> 0;
  }
  function stream(seed, n) {                // xorshift32 keystream, n bytes
    var x = seed >>> 0 || 1, out = [];
    for (var i = 0; i < n; i++) { x ^= x << 13; x >>>= 0; x ^= x >>> 17; x ^= x << 5; x >>>= 0; out.push(x & 255); }
    return out;
  }
  function reveal(b64, salt, code) {        // -> the JSON object stored for the item
    var bin = atob(b64), ks = stream(fnv1a(salt + ":" + code), bin.length), bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i) ^ ks[i];
    return JSON.parse(new TextDecoder().decode(bytes));
  }
  function order(codes, reviewer, salt) {   // a reviewer's own item order (Fisher-Yates driven by the same keystream)
    var a = codes.slice(), ks = stream(fnv1a(salt + ":order:" + reviewer), 4 * a.length);
    for (var i = a.length - 1; i > 0; i--) {
      var r = ((ks[4 * i] << 24) | (ks[4 * i + 1] << 16) | (ks[4 * i + 2] << 8) | ks[4 * i + 3]) >>> 0, j = r % (i + 1), t = a[i];
      a[i] = a[j]; a[j] = t;
    }
    return a;
  }
  var api = { fnv1a: fnv1a, stream: stream, reveal: reveal, order: order };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ReviewCore = api;
})(this);
