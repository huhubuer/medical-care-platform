// app.js
App({
  globalData: {
    baseUrl: 'http://192.168.20.93:5000/api'
  },

  request(options) {
    const token = wx.getStorageSync('token') || ''
    return new Promise((resolve, reject) => {
      wx.request({
        url: this.globalData.baseUrl + options.url,
        method: options.method || 'GET',
        data: options.data || {},
        header: {
          'Content-Type': 'application/json',
          ...(token ? { 'X-Auth-Token': token } : {})
        },
        success(res) { resolve(res.data) },
        fail(err) { reject(err) }
      })
    })
  },

  onLaunch() {
    const token = wx.getStorageSync('token')
    if (!token) {
      wx.reLaunch({ url: '/pages/login/login' })
    }
  }
})
