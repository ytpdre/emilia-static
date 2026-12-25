// ==UserScript==
// @name         emilia-static 跨域直取
// @namespace    https://ytpdre.github.io/emilia-static/
// @version      1.0.0
// @description  让 emilia-static 浏览站可以直接从 AtomGit / GitHub Release 按 Range 拉取 GLB 分包并本地解包，绕过浏览器 CORS 限制。
// @author       marvis
// @match        https://ytpdre.github.io/emilia-static/*
// @match        http://localhost:*/*
// @grant        GM_xmlhttpRequest
// @connect      atomgit.com
// @connect      file-cdn.gitcode.com
// @connect      github.com
// @connect      objects.githubusercontent.com
// @connect      release-assets.githubusercontent.com
// @connect      gh.jsdelivr.fyi
// @connect      github.fxxk.dedyn.io
// @connect      gh-proxy.com
// @run-at       document-start
// @noframes
// ==/UserScript==

/*
 * 作用：GM_xmlhttpRequest 走扩展网络层，不受页面 CORS 限制。
 * 页面侧只用 window.__mlBridge.range(url, start, end) 取回 ArrayBuffer 片段，
 * 未安装本脚本时页面自动回退到原有 CORS 代理链路，功能不受影响，只是没有 AtomGit 直连。
 */
(function () {
  'use strict';
  var page = (typeof unsafeWindow !== 'undefined' && unsafeWindow) ? unsafeWindow : window;
  var TIMEOUT = 25000;

  function get(url, start, end, timeout) {
    return new Promise(function (resolve, reject) {
      var done = false;
      function fail(m) { if (!done) { done = true; reject(new Error(m)); } }
      try {
        GM_xmlhttpRequest({
          method: 'GET',
          url: url,
          responseType: 'arraybuffer',
          timeout: timeout || TIMEOUT,
          headers: { 'Range': 'bytes=' + start + '-' + end, 'Accept': '*/*' },
          onload: function (res) {
            if (done) return;
            if (res.status !== 206 && res.status !== 200) { fail('HTTP ' + res.status); return; }
            if (!res.response) { fail('空响应'); return; }
            var u8 = new Uint8Array(res.response);
            var want = end - start + 1;
            if (res.status === 200 && start !== 0) { fail('服务端忽略 Range'); return; }
            if (u8.length < want) { fail('短响应 ' + u8.length + '/' + want); return; }
            if (u8.length > want) u8 = u8.subarray(0, want);
            done = true;
            resolve(u8.buffer.slice(u8.byteOffset, u8.byteOffset + u8.byteLength));
          },
          onerror: function () { fail('网络错误'); },
          ontimeout: function () { fail('超时'); },
          onabort: function () { fail('中断'); }
        });
      } catch (e) { fail(e && e.message ? e.message : 'GM_xmlhttpRequest 异常'); }
    });
  }

  var bridge = {
    v: 1,
    ready: true,
    engine: (typeof GM_info !== 'undefined' && GM_info.scriptHandler) || 'userscript',
    range: function (url, start, end, timeout) { return get(url, start, end, timeout); }
  };

  try { page.__mlBridge = bridge; } catch (e) {}
  try { window.__mlBridge = bridge; } catch (e) {}
  try { document.documentElement.setAttribute('data-ml-bridge', '1'); } catch (e) {}
})();
