// pages/alert/alert.js
const app = getApp()

Page({
  data: {
    total: 0,
    allTotal: 0,
    warnings: [],
    loading: true,
    errorMsg: '',
  },

  onShow() {
    const token = wx.getStorageSync('token')
    if (!token) { return }
    this.loadData()
  },

  async loadData() {
    this.setData({ loading: true, errorMsg: '' })
    try {
      const res = await new Promise((resolve, reject) => {
        wx.request({
          url: app.globalData.baseUrl + '/mp/warnings',
          header: { 'Content-Type': 'application/json', 'X-Auth-Token': wx.getStorageSync('token') || '' },
          success: resolve,
          fail: reject,
        })
      })
      const d = res.data
      if (d && d.code === 0) {
        this.setData({
          total: d.data?.unresolved || 0,
          allTotal: d.data?.total || 0,
          warnings: d.data?.warnings || [],
        })
      } else if (d && d.code === 401) {
        wx.removeStorageSync('token')
        wx.switchTab({ url: '/pages/index/index' })
      } else {
        this.setData({ errorMsg: (d && d.msg) || '加载失败' })
      }
    } catch (err) {
      this.setData({ errorMsg: '连接失败' })
    } finally {
      this.setData({ loading: false })
    }
  },

  onTapWarn(e) {
    const elderlyId = e.currentTarget.dataset.elderlyId
    wx.navigateTo({ url: `/pages/detail/detail?id=${elderlyId}` })
  },

  goDispatch() {
    wx.navigateTo({ url: '/pages/dispatch/dispatch' })
  },
})
