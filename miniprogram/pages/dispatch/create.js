// pages/dispatch/create.js
const app = getApp()

Page({
  data: {
    isElderly: false,
    elderlyList: [], elderlyNames: [], elderlyIndex: 0,
    serviceTypes: [], serviceTypeNames: [], serviceIndex: 0,
    scheduledDate: '', today: '',
    priorityIndex: 1, priorityOptions: ['低', '中', '高', '紧急'],
    timeSlotIndex: 0, timeSlotOptions: ['不指定', '上午', '下午', '晚上'],
    address: '', remark: '', submitting: false
  },

  onLoad() {
    const d = new Date()
    this.setData({ today: `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}` })
    this.initUser()
    this.loadServiceTypes()
  },

  initUser() {
    const role = wx.getStorageSync('role')
    const isElderly = role === 'elderly'
    if (isElderly) {
      const name = wx.getStorageSync('elderlyName') || ''
      this.setData({ isElderly, elderlyNames: [name] })
    } else {
      const list = wx.getStorageSync('elderlyList') || []
      this.setData({ elderlyList: list, elderlyNames: list.map(e => e.name) })
    }
  },

  loadServiceTypes() {
    wx.request({
      url: app.globalData.baseUrl + '/mp/service-types',
      header: { 'Content-Type': 'application/json', 'X-Auth-Token': wx.getStorageSync('token') || '' },
      success: (res) => {
        const types = (res.data && res.data.data && res.data.data.types) || []
        this.setData({ serviceTypes: types, serviceTypeNames: types.map(t => t.name) })
      }
    })
  },

  onServiceChange(e) { this.setData({ serviceIndex: +e.detail.value }) },
  onElderlyChange(e) { this.setData({ elderlyIndex: +e.detail.value }) },
  onDateChange(e) { this.setData({ scheduledDate: e.detail.value }) },
  onPriorityChange(e) { this.setData({ priorityIndex: +e.detail.value }) },
  onTimeSlotChange(e) { this.setData({ timeSlotIndex: +e.detail.value }) },
  onInput(e) { this.setData({ [e.currentTarget.dataset.field]: e.detail.value }) },

  submit() {
    const { isElderly, elderlyIndex, serviceIndex, scheduledDate, priorityIndex, timeSlotIndex, address, remark, elderlyList, serviceTypes, priorityOptions, timeSlotOptions } = this.data
    const eid = isElderly ? wx.getStorageSync('elderlyId') : (elderlyList[elderlyIndex] ? elderlyList[elderlyIndex].id : null)
    if (!eid) { wx.showToast({ title: '请选择老人', icon: 'none' }); return }
    if (!serviceTypes[serviceIndex]) { wx.showToast({ title: '请选择服务类型', icon: 'none' }); return }
    if (!scheduledDate) { wx.showToast({ title: '请选择预约日期', icon: 'none' }); return }

    this.setData({ submitting: true })
    wx.request({
      url: app.globalData.baseUrl + '/mp/dispatch',
      method: 'POST',
      data: {
        elderly_id: eid,
        service_type_id: serviceTypes[serviceIndex].id,
        scheduled_date: scheduledDate,
        priority: priorityOptions[priorityIndex] === '中' ? 'normal' : priorityOptions[priorityIndex] === '高' ? 'high' : priorityOptions[priorityIndex] === '紧急' ? 'urgent' : 'low',
        time_slot: timeSlotOptions[timeSlotIndex],
        address, remark
      },
      header: { 'Content-Type': 'application/json', 'X-Auth-Token': wx.getStorageSync('token') || '' },
      success: (res) => {
        if (res.data && res.data.code === 0) {
          wx.showToast({ title: '创建成功', icon: 'success' })
          setTimeout(() => wx.navigateBack(), 800)
        } else {
          wx.showToast({ title: (res.data && res.data.msg) || '创建失败', icon: 'none' })
        }
      },
      fail: () => wx.showToast({ title: '网络错误', icon: 'none' }),
      complete: () => this.setData({ submitting: false })
    })
  }
})
