# emilia-static

Emilia's PLAYROOM 的 StaticMesh GLB 浏览站（1104 个网格）。

## 部署方式

- 站点只放前端代码 + `groups.json` 清单 + 分组 `tar.gz` 分包，总站点体积控制在 1GB 以内。
- 每个分包是一组 GLB 的 `tar.gz`，前端点击某个网格时才下载其所在分包，用 `fflate` 在浏览器本地 gunzip + untar，生成 Blob URL 交给 `model-viewer` 渲染。
- 完整包同时上传到本仓库 Release（默认 tag `static62-full`），页面底部提供直链下载，供整包取用。

## 来源

数据来自 `ytpdre/usmap-dump` 的 Release `emilia-extra-static-62`（1104 个 GLB，609MB）。

## 手动重跑

Actions → `deploy static glb site` → Run workflow，可调整：

| 输入 | 说明 |
|---|---|
| `src_repo` / `src_tag` | 源仓库与 Release tag |
| `pack_mb` | 每个分包原始体积上限（默认 120MB） |
| `title` | 站点标题 |
| `full_tag` | 本仓库完整包 Release tag |

> 注：GitHub Release 资产下载响应不带 `Access-Control-Allow-Origin`，浏览器无法跨域 `fetch`，因此前端解包的数据必须与页面同源，故分包放在 Pages 而非直接从 Release 读取。
