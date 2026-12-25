/* Minimal tar reader for UMD/browser + node: supports ustar, GNU longname (L), PAX (x). */
(function (g) {
  function readStr(u8, off, len) {
    var end = off;
    var max = off + len;
    while (end < max && u8[end] !== 0) end++;
    var s = '';
    for (var i = off; i < end; i++) s += String.fromCharCode(u8[i]);
    return s;
  }
  function utf8(u8) {
    if (typeof TextDecoder !== 'undefined') return new TextDecoder('utf-8').decode(u8);
    var s = '';
    for (var i = 0; i < u8.length; i++) s += String.fromCharCode(u8[i]);
    try { return decodeURIComponent(escape(s)); } catch (e) { return s; }
  }
  function untarPack(buf) {
    var u8 = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
    var out = {};
    var off = 0;
    var longName = null, paxPath = null;
    while (off + 512 <= u8.length) {
      var zero = true;
      for (var i = 0; i < 512; i++) { if (u8[off + i] !== 0) { zero = false; break; } }
      if (zero) { off += 512; continue; }
      var name = readStr(u8, off, 100);
      var sizeStr = readStr(u8, off + 124, 12).replace(/\0/g, '').trim();
      var size = parseInt(sizeStr, 8) || 0;
      var type = String.fromCharCode(u8[off + 156] || 48);
      var dataStart = off + 512;
      var data = u8.subarray(dataStart, dataStart + size);
      if (type === 'x' || type === 'X') {
        var txt = utf8(data);
        var lines = txt.split('\n');
        for (var j = 0; j < lines.length; j++) {
          var m = /^\d+ ([^=]+)=(.*)$/.exec(lines[j]);
          if (m && m[1] === 'path') paxPath = m[2];
        }
      } else if (type === 'L') {
        var e = 0;
        while (e < data.length && data[e] !== 0) e++;
        longName = utf8(data.subarray(0, e));
      } else if (type === '0' || type === '\0' || type === '7') {
        out[paxPath || longName || name] = data;
        paxPath = null; longName = null;
      } else {
        paxPath = null; longName = null;
      }
      off = dataStart + Math.ceil(size / 512) * 512;
    }
    return out;
  }
  g.untarPack = untarPack;
  if (typeof module !== 'undefined' && module.exports) module.exports = untarPack;
})(typeof globalThis !== 'undefined' ? globalThis : this);
