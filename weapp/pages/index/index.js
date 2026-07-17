const config = require('../../config.js')

Page({
  data: {
    prompt: '',
    materialPath: '',   // 用户选的素材临时路径（wx.chooseMedia 返回）
    resultPath: '',     // 生成结果临时路径（用于预览 + 存相册）
    generating: false
  },

  onPromptInput(e) {
    this.setData({ prompt: e.detail.value })
  },

  // 1) 选用户素材：wx.chooseMedia（替代已废弃的 wx.chooseImage）
  onChooseMaterial() {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      sourceType: ['album', 'camera'],
      success: (res) => {
        this.setData({ materialPath: res.tempFiles[0].tempFilePath })
      }
    })
  },

  // 2) 生成：有素材先 uploadFile，再 request 调后端生图
  onGenerate() {
    if (!this.data.prompt) return
    this.setData({ generating: true })

    const doRequest = (materialUrl) => {
      wx.request({
        url: config.API_BASE + config.GENERATE_URL,
        method: 'POST',
        timeout: config.TIMEOUT,
        header: { 'content-type': 'application/json' },
        data: { prompt: this.data.prompt, image: materialUrl || '' },
        success: (res) => this.onGenerated(res.data),
        fail: () => {
          this.setData({ generating: false })
          wx.showToast({ title: '生成失败，请检查网络/域名', icon: 'none' })
        }
      })
    }

    if (this.data.materialPath) {
      // 把素材通过 uploadFile 传后端，拿到素材 URL 后再生图
      wx.uploadFile({
        url: config.API_BASE + config.UPLOAD_URL,
        filePath: this.data.materialPath,
        name: 'file',
        success: (up) => {
          const materialUrl = JSON.parse(up.data).url
          doRequest(materialUrl)
        },
        fail: () => {
          this.setData({ generating: false })
          wx.showToast({ title: '素材上传失败', icon: 'none' })
        }
      })
    } else {
      doRequest('')
    }
  },

  // 后端返回：{ url } 网络图 或 { base64 } base64 字符串
  onGenerated(data) {
    if (data && data.url) {
      // 网络图先下载到本地临时文件，才能存相册
      wx.downloadFile({
        url: data.url,
        success: (d) => this.showResult(d.tempFilePath),
        fail: () => this.finishFail()
      })
    } else if (data && data.base64) {
      // base64 写入本地文件再预览/保存
      const fs = wx.getFileSystemManager()
      const path = `${wx.env.USER_DATA_PATH}/sticker_${Date.now()}.png`
      fs.writeFile({
        filePath: path,
        data: data.base64,
        encoding: 'base64',
        success: () => this.showResult(path),
        fail: () => this.finishFail()
      })
    } else {
      this.finishFail()
    }
  },

  showResult(path) {
    this.setData({ resultPath: path, generating: false })
  },

  finishFail() {
    this.setData({ generating: false })
    wx.showToast({ title: '生成失败', icon: 'none' })
  },

  // 3) 存到相册：wx.saveImageToPhotosAlbum（需 scope.writePhotosAlbum）
  onSaveToAlbum() {
    if (!this.data.resultPath) return
    wx.saveImageToPhotosAlbum({
      filePath: this.data.resultPath,
      success: () => wx.showToast({ title: '已保存到相册' }),
      fail: (err) => {
        if (/auth deny|authorize/.test(err.errMsg)) {
          wx.showModal({
            title: '需要相册权限',
            content: '请在设置中允许保存到相册',
            confirmText: '去设置',
            success: (r) => r.confirm && wx.openSetting()
          })
        } else {
          wx.showToast({ title: '保存失败', icon: 'none' })
        }
      }
    })
  },

  // 4) 转发卡片：分享的是小程序卡片（非图片消息），imageUrl 用结果图
  onShareAppMessage() {
    return {
      title: '我用 AI 生成了一个表情包',
      path: '/pages/index/index',
      imageUrl: this.data.resultPath || ''
    }
  }
})
