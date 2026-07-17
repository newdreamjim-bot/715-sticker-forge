# 715-sticker-forge · 微信小程序接入方案调研

> 调研日期：2026-07-17
> 背景：715-sticker-forge 是一个开源的 AI 表情包生成工具（Python 端 `generate.py` 已能产出 240×240 PNG 表情包，流程：调用本地 FLUX → rembg 去背景 → Pillow 缩放/叠字 → 输出）。
> 本调研回答「如何把这套能力搬到微信小程序端」的关键问题，并附一个最小骨架。

## 0. 结论先行（TL;DR）

1. **保存图片到相册**：用 `wx.saveImageToPhotosAlbum`，需 `scope.writePhotosAlbum` 授权；图片必须是**本地临时文件路径**，网络图要先 `wx.downloadFile` 或把 base64 写入文件。
2. **调用外部 API**：`wx.request` 只能 HTTPS，且域名必须在小程序后台「服务器域名」里配置（需备案）。本地 FLUX（http://localhost / 局域网 IP）**只在开发者工具勾选「不校验合法域名」或真机开启调试时可用**，上线必须有一个公网 HTTPS + 备案域名。
3. **用户素材上传**：用 `wx.chooseMedia` 选图 + `wx.uploadFile` 上传（同样要配 `uploadFile 合法域名`）。
4. **在聊天里用图**：
   - 小程序**无法**直接把一张图作为「图片消息」塞进聊天会话。
   - 可行路径：生成 → `saveImageToPhotosAlbum` 存到用户相册 → 用户在微信聊天里从相册手动发送。这正好满足「不经过表情商店审核、存自己相册、聊天里直接用相册的图」的需求。
   - 转发卡片（`onShareAppMessage` + `imageUrl`）：转发的是**小程序卡片**（点开回到小程序），不是把图当表情贴进聊天。
   - 小程序码（`getwxacode*`）：用于分享「生成入口/某种子的海报」，需后端用 `access_token` 调用，纯前端做不了。
5. **表情商店**：本方案完全不依赖微信表情开放平台审核，合规边界更简单（图留在用户自己手机，不上架）。

---

## 1. 微信小程序保存图片到相册

### 1.1 API 与基本用法
- 接口：`wx.saveImageToPhotosAlbum({ filePath, success, fail })`（基础库 1.2.0+，支持 Promise 风格）。
- `filePath` **必须是本地临时文件路径**（如 `wx.downloadFile` 的 `tempFilePath`，或 `wx.canvasToTempFilePath` 的结果，或 `FileSystemManager.writeFile` 写出的路径）。**不支持直接传网络 URL**。
- `fileType` 可选 `'jpg' | 'png'`，默认 jpg。透明背景的表情包要传 `'png'`。

```js
wx.saveImageToPhotosAlbum({
  filePath: tempFilePath, // 本地路径，不是 https://...
  success() { wx.showToast({ title: '已保存到相册' }) },
  fail(err) {
    if (/auth deny|authorize|auth/.test(err.errMsg)) {
      // 引导去设置页重新授权
      wx.showModal({
        title: '需要相册权限',
        content: '请在设置中允许保存到相册',
        confirmText: '去设置',
        success: (r) => r.confirm && wx.openSetting()
      })
    }
  }
})
```

### 1.2 授权（scope.writePhotosAlbum）
- 首次调用 `saveImageToPhotosAlbum` 时，微信会**自动弹出**授权框，用户允许后拿到 `scope.writePhotosAlbum`。
- 用户**拒绝**后，再次调用不会弹框，会直接进入 `fail`（errMsg 含 `auth deny`）。此时只能引导用户 `wx.openSetting()` 手动开启——**不能再次代码弹框**。这是小程序权限机制的关键坑。
- 建议：在「保存」按钮的点击事件里才触发保存/授权，不要在 `onLoad` 里提前 `wx.authorize`，否则首次被拒后体验很差。可用 `wx.getSetting` 先查授权状态再决定是直接保存还是先提示。

### 1.3 iOS / Android 差异
| 维度 | iOS | Android |
|---|---|---|
| 相册权限 | 除微信的 `scope.writePhotosAlbum` 外，还会触发**系统 Photos 权限**（iOS 14+ 可能出现「仅允许添加照片」的有限访问弹窗） | 微信内部处理存储写入，通常更顺滑，无额外系统弹窗 |
| 透明背景 PNG | 相册预览可能显示棋盘格背景；聊天里发出去一般能保留透明 | 部分机型相册预览会把透明区域渲染成白色 |
| 网络图保存 | 先 downloadFile 再保存（同 Android） | 同 iOS |

**透明背景坑（重要）**：表情包是去背景透明 PNG，但相册/图片查看器普遍不友好处理透明通道。如果希望用户在聊天里发出去也是「贴纸感」，建议：
- 方案 A：保存 PNG，由用户在微信聊天里从相册选图发送（微信发送 PNG 会尽量保留透明）。
- 方案 B：导出时额外生成一张「白底 JPG」做兜底预览，透明 PNG 供真正发送用。
- 不建议在小程序里强求透明，接受「存相册后由用户选择发送」的链路即可。

### 1.4 其它限制
- 仅支持静态图，GIF 不能用 `saveImageToPhotosAlbum`（动态表情需求要用 `wx.saveImageToPhotosAlbum` 不支持，需另寻方案或不支持）。
- 保存到相册是**存到用户本地**，不会上传到任何服务器，符合「图留在自己手机」的诉求。

---

## 2. 小程序调用外部 API（本地 FLUX 接口）

### 2.1 wx.request 的硬约束
- 仅支持 **HTTPS**，且请求域名必须在 **小程序管理后台 → 开发 → 开发设置 → 服务器域名 → request 合法域名** 中配置。
- 域名要求：
  - 必须是**已备案**的域名；
  - 不支持 `localhost`、不支持局域网 IP（如 `192.168.x.x`）、不支持 `http://`；
  - 不能带自定义端口（默认 443），填写时只写域名不带协议和端口。
- 配置后需约 **5–10 分钟生效**，且微信客户端有缓存，必要时清缓存/重编译。

### 2.2 本地开发的绕过小技巧
- **微信开发者工具**：右上角「详情 → 本地设置 → 不校验合法域名、TLS 版本以及 HTTPS 证书」勾上，即可在模拟器里直连 `http://localhost:7860` 这类本地 FLUX。
- **真机调试**：手机上「右上角 ≡ → 打开调试（vConsole）」开启后，真机也会跳过域名校验。
- ⚠️ 这两个都是**开发态**开关，提交审核/上线后**失效**。上线必须有公网 HTTPS + 备案域名。

### 2.3 上线架构建议（关键决策）
本地 FLUX 是 `http://<内网IP>:<port>`，无法直接给真实用户用。推荐把 Python 核心包成 HTTP 服务，再放到公网：

```
小程序 wx.request ──HTTPS──> 公网网关/域名(备案) ──> 后端(Flask/FastAPI 包 generate.py) ──> 本地 FLUX
```

- 后端用 FastAPI/Flask 暴露 `/api/generate`（接收 prompt + 可选素材，调用 `generate.py`，返回 240×240 PNG 的 URL 或 base64）。
- 注意 FLUX 生图慢（数秒到十几秒），`wx.request` 默认超时 60s，要在 `wx.request` 里把 `timeout` 调大（如 60000ms），并做 loading 态。
- 如果纯个人/小范围使用，可用 Cloudflare Tunnel / ngrok 临时把本地服务暴露成临时 HTTPS 域名做演示，但仍需在小程序后台配该域名（且不稳定，不适合正式）。

### 2.4 上传用户素材图片
- 选图：`wx.chooseMedia({ count, mediaType: ['image'], sourceType: ['album','camera'] })`（新接口，替代已废弃的 `wx.chooseImage`）。返回 `tempFiles[].tempFilePath`。
- 上传：`wx.uploadFile({ url, filePath, name: 'file', formData })`。
  - `uploadFile` 同样要配后台「uploadFile 合法域名」（和 request 分开配）。
  - 它自动以 `multipart/form-data` 发送，后端按普通文件上传接收即可（和 `generate.py` 接收素材图片一致）。
- 也能把选好的图先 `wx.getFileSystemManager().readFile({ encoding:'base64' })` 转 base64，再用 `wx.request` POST 出去（但大图 base64 体积大，优先用 `uploadFile`）。

---

## 3. 在聊天中直接使用生成的图片

### 3.1 核心事实
小程序**没有 API 能直接把一张图作为图片消息插入到任意聊天会话**。表情「贴纸」面板是微信表情开放平台（表情商店）的能力，本方案明确**不走审核**，所以不走这条路。

可行且符合需求的链路：
1. 后端返回表情图（URL 或 base64）→ 小程序 `downloadFile`/`writeFile` 拿到本地路径；
2. `wx.saveImageToPhotosAlbum` 存到用户相册；
3. 用户在微信任意聊天里：➕ → 相册 → 选中刚存的图 → 发送。
这就满足「用户生成的图保存在自己手机相册、可以在聊天里直接用相册里的图」。体验上多一步「从相册发」，但零审核、零上架。

### 3.2 转发卡片（onShareAppMessage）
- 页面里放 `<button open-type="share">` 或 `wx.showShareMenu` 开启右上角转发。
- `onShareAppMessage` 返回的 `imageUrl` 支持：本地路径、代码包路径、网络图片路径。
- ⚠️ 转发的是**小程序卡片消息**（好友点开回到小程序），卡片缩略图用 `imageUrl`，**不是把图当表情贴进聊天**。可作为「把我的表情生成器分享给好友」的入口，而非发送表情本身。
- 若 `imageUrl` 用网络图，该域名要配「downloadFile 合法域名」。

### 3.3 小程序码（getwxacode*）
- 用途：生成带参数的小程序码海报（例如「扫码用这个 prompt 生成同款表情」），用于朋友圈/群分享引流。
- 接口：`wxacode.getwxacode`（有限次）/ `wxacode.getwxacodeunlimit`（无限，但 path 长度有限）。
- **必须在后端调用**：需要 `access_token`（用 AppID + AppSecret 换取，AppSecret 绝不能放前端）。后端生成图片后下发给小程序展示/保存。
- 对「聊天里用图」本身不是必需，属于锦上添花的分享入口，优先级低于「存相册」主链路。

---

## 4. 落地建议（按优先级）

1. **主链路**（必须）：`chooseMedia` 选素材 → `uploadFile` 上传 → `request` 调公网 HTTPS 后端 → 拿图 → `saveImageToPhotosAlbum` 存相册 → 提示「去聊天从相册发送」。
2. **分享入口**（可选）：`onShareAppMessage` 转发小程序卡片；后端 `getwxacodeunlimit` 生成小程序码做海报。
3. **后端**：把现有 `generate.py` 包成 FastAPI/Flask 服务，统一处理生图、去背景、缩放到 240×240、返回 PNG（URL 或 base64）。
4. **上线前置**：申请一个备案域名 + HTTPS 证书，在小程序后台配好 request / uploadFile / downloadFile 三类合法域名。

---

## 5. 最小骨架说明
`weapp/` 下已放一个可运行的最小小程序骨架：
- `app.json`：注册 `pages/index/index` 页面与窗口标题。
- `config.js`：集中放 API 基址（开发态可填本地 FLUX，上线改成备案 HTTPS 域名）。
- `pages/index/`：包含输入框（prompt）、选素材、生成（request/uploadFile）、结果预览、`保存到相册`、`分享` 按钮，演示了上面所有 API。
- `project.config.json` / `sitemap.json`：开发者工具与索引配置。

> 注意：骨架里的 `request`/`uploadFile` 默认会命中域名校验，首次跑请按 2.2 在开发者工具勾选「不校验合法域名」，或把 `config.js` 的 `API_BASE` 改成已备案的 HTTPS 域名并在后台配好。
