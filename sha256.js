// SHA-256，纯 JavaScript 实现。网页和 worker 共用。
// 页面上所有哈希都在这里算，不发给任何服务器。
(function (root) {
  "use strict";

  const K = new Int32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ]);
  const IV = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];

  const hex8 = (x) => (x >>> 0).toString(16).padStart(8, "0");

  // 任意长度的字节 → 32 字节摘要
  function digest(bytes) {
    const len = bytes.length;
    const total = ((len + 9 + 63) >>> 6) << 6;
    const buf = new Uint8Array(total);
    buf.set(bytes);
    buf[len] = 0x80;
    const dv = new DataView(buf.buffer);
    dv.setUint32(total - 8, Math.floor(len / 0x20000000));
    dv.setUint32(total - 4, (len << 3) >>> 0);

    const W = new Int32Array(64);
    let h0 = IV[0] | 0, h1 = IV[1] | 0, h2 = IV[2] | 0, h3 = IV[3] | 0;
    let h4 = IV[4] | 0, h5 = IV[5] | 0, h6 = IV[6] | 0, h7 = IV[7] | 0;

    for (let off = 0; off < total; off += 64) {
      for (let i = 0; i < 16; i++) W[i] = dv.getInt32(off + (i << 2));
      for (let i = 16; i < 64; i++) {
        const a = W[i - 15], b = W[i - 2];
        const s0 = ((a >>> 7) | (a << 25)) ^ ((a >>> 18) | (a << 14)) ^ (a >>> 3);
        const s1 = ((b >>> 17) | (b << 15)) ^ ((b >>> 19) | (b << 13)) ^ (b >>> 10);
        W[i] = (W[i - 16] + s0 + W[i - 7] + s1) | 0;
      }
      let a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
      for (let i = 0; i < 64; i++) {
        const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
        const t1 = (h + S1 + ((e & f) ^ (~e & g)) + K[i] + W[i]) | 0;
        const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
        const t2 = (S0 + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      h0 = (h0 + a) | 0; h1 = (h1 + b) | 0; h2 = (h2 + c) | 0; h3 = (h3 + d) | 0;
      h4 = (h4 + e) | 0; h5 = (h5 + f) | 0; h6 = (h6 + g) | 0; h7 = (h7 + h) | 0;
    }
    return [h0, h1, h2, h3, h4, h5, h6, h7].map(hex8).join("");
  }

  const encoder = new TextEncoder();
  const text = (str) => digest(encoder.encode(str));

  // 暴力穷举：按长度从 1 开始，把字符集里的组合挨个试一遍。
  // 只处理不超过 55 字节的原文，正好装进一个 64 字节的块。
  function cracker(targetHex, charset) {
    const T = new Int32Array(8);
    for (let i = 0; i < 8; i++) T[i] = parseInt(targetHex.slice(i * 8, i * 8 + 8), 16) | 0;
    const CC = Array.from(charset, (ch) => ch.charCodeAt(0));
    const N = CC.length;
    const msg = new Uint8Array(64);
    const idx = new Uint8Array(56);
    const W = new Int32Array(64);
    const T0 = T[0], T1 = T[1], T2 = T[2], T3 = T[3], T4 = T[4], T5 = T[5], T6 = T[6], T7 = T[7];

    const state = { count: 0, len: 1, best: -1, bestStr: "", bestHex: "", found: null };
    msg[0] = CC[0];
    msg[1] = 0x80;

    const current = () => String.fromCharCode.apply(null, msg.subarray(0, state.len));

    function step(n) {
      let len = state.len;
      for (let k = 0; k < n; k++) {
        for (let i = 0; i < 14; i++) {
          const o = i << 2;
          W[i] = (msg[o] << 24) | (msg[o + 1] << 16) | (msg[o + 2] << 8) | msg[o + 3];
        }
        W[14] = 0;
        W[15] = len << 3;
        for (let i = 16; i < 64; i++) {
          const a = W[i - 15], b = W[i - 2];
          const s0 = ((a >>> 7) | (a << 25)) ^ ((a >>> 18) | (a << 14)) ^ (a >>> 3);
          const s1 = ((b >>> 17) | (b << 15)) ^ ((b >>> 19) | (b << 13)) ^ (b >>> 10);
          W[i] = (W[i - 16] + s0 + W[i - 7] + s1) | 0;
        }
        let a = IV[0] | 0, b = IV[1] | 0, c = IV[2] | 0, d = IV[3] | 0;
        let e = IV[4] | 0, f = IV[5] | 0, g = IV[6] | 0, h = IV[7] | 0;
        for (let i = 0; i < 64; i++) {
          const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
          const t1 = (h + S1 + ((e & f) ^ (~e & g)) + K[i] + W[i]) | 0;
          const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
          const t2 = (S0 + ((a & b) ^ (a & c) ^ (b & c))) | 0;
          h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
        }
        a = (a + IV[0]) | 0; b = (b + IV[1]) | 0; c = (c + IV[2]) | 0; d = (d + IV[3]) | 0;
        e = (e + IV[4]) | 0; f = (f + IV[5]) | 0; g = (g + IV[6]) | 0; h = (h + IV[7]) | 0;

        // 从头数，有几位十六进制和目标一样
        let m, x;
        if ((x = a ^ T0)) m = Math.clz32(x) >>> 2;
        else if ((x = b ^ T1)) m = 8 + (Math.clz32(x) >>> 2);
        else if ((x = c ^ T2)) m = 16 + (Math.clz32(x) >>> 2);
        else if ((x = d ^ T3)) m = 24 + (Math.clz32(x) >>> 2);
        else if ((x = e ^ T4)) m = 32 + (Math.clz32(x) >>> 2);
        else if ((x = f ^ T5)) m = 40 + (Math.clz32(x) >>> 2);
        else if ((x = g ^ T6)) m = 48 + (Math.clz32(x) >>> 2);
        else if ((x = h ^ T7)) m = 56 + (Math.clz32(x) >>> 2);
        else m = 64;

        state.count++;
        if (m > state.best) {
          state.best = m;
          state.bestStr = current();
          state.bestHex = [a, b, c, d, e, f, g, h].map(hex8).join("");
          if (m === 64) {
            state.found = state.bestStr;
            return "found";
          }
        }

        // 下一个候选：像里程表一样进位
        let p = len - 1;
        for (;;) {
          if (p < 0) {
            len++;
            if (len > 55) { state.len = 55; return "exhausted"; }
            for (let i = 0; i < len; i++) { idx[i] = 0; msg[i] = CC[0]; }
            msg[len] = 0x80;
            for (let i = len + 1; i < 64; i++) msg[i] = 0;
            state.len = len;
            break;
          }
          const v = idx[p] + 1;
          if (v < N) { idx[p] = v; msg[p] = CC[v]; break; }
          idx[p] = 0;
          msg[p] = CC[0];
          p--;
        }
      }
      return "";
    }

    return { state, step, current };
  }

  root.SHA256 = { digest, text, cracker };
})(self);
