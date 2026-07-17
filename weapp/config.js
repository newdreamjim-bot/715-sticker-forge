// 集中配置 API 地址。
//
// 开发态：可在微信开发者工具勾选「详情 → 本地设置 → 不校验合法域名」，
// 之后这里可填本地 FLUX 服务（如 http://localhost:7860）。注意真机需开启调试模式。
//
// 上线态：必须改成「已备案的 HTTPS 域名」，并在小程序后台
// 「开发 → 开发设置 → 服务器域名」配好 request / uploadFile / downloadFile 合法域名。
//
// 对应后端是把 generate.py 包成 HTTP 服务（FastAPI/Flask）：
//   POST /api/generate  { prompt, image?(素材URL或文件) }  ->  240x240 PNG
const config = {
  // 后端根地址（不含末尾斜杠）
  API_BASE: 'https://your-domain.example.com',

  // 生图接口
  GENERATE_URL: '/api/generate',

  // 素材上传接口（wx.uploadFile 用）
  UPLOAD_URL: '/api/upload',

  // wx.request 超时（FLUX 生图较慢，单位 ms）
  TIMEOUT: 60000
}

module.exports = config
