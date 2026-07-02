// pages/dispatch/dispatch.js
const app = getApp()

Page({
  data: { tasks: [], page: 1, loading: false },

  onShow() { this.setData({ page: 1, tasks: [] }); this.loadTasks() },

  onReachBottom() { this.setData({ page: this.data.page + 1 }); this.loadTasks() },

  loadTasks() {
    if (this.data.loading) return
    this.setData({ loading: true })
    wx.request({
      url: app.globalData.baseUrl + '/mp/dispatch',
      data: { page: this.data.page, per_page: 20 },
      header: { 'Content-Type': 'application/json', 'X-Auth-Token': wx.getStorageSync('token') || '' },
      success: (res) => {
        const d = (res.data && res.data.data) || {}
        const tasks = this.data.page === 1 ? (d.tasks || []) : this.data.tasks.concat(d.tasks || [])
        this.setData({ tasks })
      },
      complete: () => this.setData({ loading: false })
    })
  },

  goCreate() { wx.navigateTo({ url: '/pages/dispatch/create' }) }
})
