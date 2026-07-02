// pages/health-input/health-input.js
const app = getApp()

Page({
  data: {
    isElderly: false,
    elderlyList: [],
    selectedElderlyId: null,
    selectedElderlyName: '',
    systolicBp: '',
    diastolicBp: '',
    bloodSugar: '',
    heartRate: '',
    spo2: '',
    steps: '',
    notes: '',
    loading: false
  },

  onLoad() {
    const role = wx.getStorageSync('role')
    const isElderly = role === 'elderly'
    this.setData({ isElderly })

    if (isElderly) {
      const elderlyId = wx.getStorageSync('elderlyId')
      this.setData({ selectedElderlyId: elderlyId })
    } else {
      const list = wx.getStorageSync('elderlyList') || []
      this.setData({ elderlyList: list })
      if (list.length > 0) {
        this.setData({
          selectedElderlyId: list[0].id,
          selectedElderlyName: list[0].name
        })
      }
    }
  },

  onElderlyChange(e) {
    const idx = e.detail.value
    const list = this.data.elderlyList
    this.setData({
      selectedElderlyId: list[idx].id,
      selectedElderlyName: list[idx].name
    })
  },

  onInput(e) {
    const field = e.currentTarget.dataset.field
    this.setData({ [field]: e.detail.value })
  },

  async handleSubmit() {
    const { selectedElderlyId, systolicBp, diastolicBp, bloodSugar, heartRate, spo2, steps } = this.data

    if (!selectedElderlyId) {
      wx.showToast({ title: '请选择老人', icon: 'none' })
      return
    }

    // 至少填一项
    if (!systolicBp && !diastolicBp && !bloodSugar && !heartRate) {
      wx.showToast({ title: '请至少填写一项指标', icon: 'none' })
      return
    }

    this.setData({ loading: true })

    const data = {
      elderly_id: selectedElderlyId,
      systolic_bp: systolicBp ? parseFloat(systolicBp) : null,
      diastolic_bp: diastolicBp ? parseFloat(diastolicBp) : null,
      blood_sugar: bloodSugar ? parseFloat(bloodSugar) : null,
      heart_rate: heartRate ? parseInt(heartRate) : null,
      spo2: spo2 ? parseFloat(spo2) : null,
      steps: steps ? parseInt(steps) : null,
      notes: this.data.notes
    }

    try {
      const res = await new Promise((resolve, reject) => {
        wx.request({
          url: app.globalData.baseUrl + '/mp/health-record',
          method: 'POST',
          data,
          header: { 'Content-Type': 'application/json', 'X-Auth-Token': wx.getStorageSync('token') || '' },
          success: resolve,
          fail: reject,
        })
      })
      const d = res.data
      if (d && d.code === 0) {
        wx.showToast({ title: '提交成功', icon: 'success' })
        setTimeout(() => {
          wx.navigateBack()
        }, 800)
      } else {
        wx.showToast({ title: (d && d.msg) || '提交失败', icon: 'none' })
      }
    } catch (err) {
      wx.showToast({ title: '网络错误', icon: 'none' })
    }
    this.setData({ loading: false })
  }
})
