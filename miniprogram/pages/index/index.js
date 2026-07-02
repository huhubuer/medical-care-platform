// pages/index/index.js
const app = getApp()

Page({
  data: {
    isElderly: false,
    userName: '',
    greetingSubtitle: '',
    elderlyList: [],
    healthData: [],
    alerts: [],
    currentElderlyId: null
  },

  onShow() {
    this.initUser()
    this.loadData()
  },

  initUser() {
    const role = wx.getStorageSync('role')
    const isElderly = role === 'elderly'
    const elderlyName = wx.getStorageSync('elderlyName')
    const familyName = wx.getStorageSync('familyPhone')

    this.setData({
      isElderly,
      userName: isElderly ? elderlyName : (familyName || '用户'),
      greetingSubtitle: isElderly ? '关注您的健康数据' : '关注家人健康',
      elderlyList: wx.getStorageSync('elderlyList') || [],
      currentElderlyId: wx.getStorageSync('currentElderlyId')
    })
  },

  async loadData() {
    const token = wx.getStorageSync('token')
    if (!token) return
    const role = wx.getStorageSync('role')
    if (role === 'elderly') {
      await this.loadElderlyData()
    } else {
      await this.loadFamilyData()
    }
    await this.loadAlerts()
  },

  // 老人视角：加载自己的健康数据
  async loadElderlyData() {
    const elderlyId = wx.getStorageSync('elderlyId')
    try {
      const res = await new Promise((resolve, reject) => {
        wx.request({
          url: app.globalData.baseUrl + '/mp/elderly/' + elderlyId,
          header: { 'Content-Type': 'application/json', 'X-Auth-Token': wx.getStorageSync('token') || '' },
          success: resolve,
          fail: reject,
        })
      })
      const d = res.data
      if (d && d.code === 0 && d.data && d.data.current) {
        const c = d.data.current
        this.setData({
          healthData: [
            { label: '收缩压', value: c.systolic_bp || '--', unit: 'mmHg', status: this._bpStatus(c.systolic_bp) },
            { label: '舒张压', value: c.diastolic_bp || '--', unit: 'mmHg', status: this._bpStatus(c.diastolic_bp) },
            { label: '血糖', value: c.blood_sugar || '--', unit: 'mmol/L', status: this._bsStatus(c.blood_sugar) },
            { label: '心率', value: c.heart_rate || '--', unit: 'bpm', status: 'normal' },
            { label: '血氧', value: c.spo2 || '--', unit: '%', status: 'normal' },
            { label: '步数', value: c.steps || '--', unit: '步', status: 'normal' }
          ]
        })
      }
    } catch (err) {
      console.error('加载健康数据失败', err)
    }
  },

  // 家属视角：加载绑定老人的简要数据
  async loadFamilyData() {
    const list = wx.getStorageSync('elderlyList') || []
    if (list.length === 0) return
    this.setData({ elderlyList: list })
  },

  // 加载预警列表（最新在前）
  async loadAlerts() {
    const role = wx.getStorageSync('role')
    let url = app.globalData.baseUrl + '/mp/warnings'
    if (role === 'elderly') {
      const elderlyId = wx.getStorageSync('elderlyId')
      url += '?elderly_id=' + elderlyId
    }
    try {
      const res = await new Promise((resolve, reject) => {
        wx.request({
          url,
          header: { 'Content-Type': 'application/json', 'X-Auth-Token': wx.getStorageSync('token') || '' },
          success: resolve,
          fail: reject,
        })
      })
      if (res.data && res.data.code === 0) {
        this.setData({ alerts: res.data.data?.warnings || [] })
      }
    } catch (err) {
      console.error('加载预警失败', err)
    }
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.setStorageSync('currentElderlyId', id)
    wx.navigateTo({ url: '/pages/detail/detail?id=' + id })
  },

  goHealthInput() {
    wx.navigateTo({ url: '/pages/health-input/health-input' })
  },

  goAlertDetail(e) {
    wx.navigateTo({ url: '/pages/alert/alert?id=' + e.currentTarget.dataset.id })
  },

  _bpStatus(val) {
    if (!val) return 'normal'
    if (val >= 140 || val <= 90) return 'warning'
    return 'normal'
  },

  _bsStatus(val) {
    if (!val) return 'normal'
    if (val >= 7.0 || val <= 3.9) return 'warning'
    return 'normal'
  }
})
