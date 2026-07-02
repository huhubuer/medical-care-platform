// pages/mine/mine.js
const app = getApp()

Page({
  data: {
    isElderly: false,
    userName: '',
    unresolvedCount: 0
  },

  onShow() {
    const role = wx.getStorageSync('role')
    const isElderly = role === 'elderly'
    const elderlyName = wx.getStorageSync('elderlyName')
    const familyPhone = wx.getStorageSync('familyPhone')

    this.setData({
      isElderly,
      userName: isElderly ? elderlyName : (familyPhone || '用户')
    })
    this.loadUnresolvedCount()
  },

  async loadUnresolvedCount() {
    const token = wx.getStorageSync('token')
    if (!token) return
    try {
      const res = await app.request({ url: '/mp/warnings' })
      if (res.code === 0) {
        this.setData({ unresolvedCount: res.data?.unresolved || 0 })
      }
    } catch (e) {}
  },

  goHealthInput() {
    wx.navigateTo({ url: '/pages/health-input/health-input' })
  },

  goKnowledge() {
    wx.switchTab({ url: '/pages/knowledge/knowledge' })
  },

  goAlerts() {
    wx.navigateTo({ url: '/pages/alert/alert' })
  },

  goDispatch() {
    wx.navigateTo({ url: '/pages/dispatch/dispatch' })
  },

  goMyHealth() {
    const elderlyId = wx.getStorageSync('elderlyId')
    wx.navigateTo({ url: '/pages/detail/detail?id=' + elderlyId })
  },

  showAbout() {
    wx.showModal({
      title: '关于系统',
      content: '智慧医养大数据公共服务平台 v1.0\n为老年人提供健康管理、预警监测、知识科普服务',
      showCancel: false
    })
  },

  handleLogout() {
    wx.showModal({
      title: '提示',
      content: '确定退出登录？',
      success: (res) => {
        if (res.confirm) {
          wx.clearStorageSync()
          wx.reLaunch({ url: '/pages/login/login' })
        }
      }
    })
  }
})
