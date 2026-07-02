// pages/login/login.js
const app = getApp()

Page({
  data: {
    phone: '',
    relation: '本人',
    relationIndex: 0,
    relationOptions: ['本人', '儿子', '女儿', '配偶', '兄弟', '姐妹', '孙子/孙女', '其他'],
    loading: false
  },

  onLoad() {
    const token = wx.getStorageSync('token')
    if (token) {
      wx.switchTab({ url: '/pages/index/index' })
    }
  },

  onPhoneInput(e) {
    this.setData({ phone: e.detail.value })
  },

  onRelationPick(e) {
    const idx = parseInt(e.detail.value)
    this.setData({
      relation: this.data.relationOptions[idx],
      relationIndex: idx
    })
  },

  async handleLogin() {
    const { phone, relation } = this.data
    if (!phone || phone.length < 11) {
      wx.showToast({ title: '请输入完整手机号', icon: 'none' })
      return
    }
    this.setData({ loading: true })
    try {
      const isElderly = relation === '本人'
      const res = await app.request({
        url: '/mp/login',
        method: 'POST',
        data: { phone, role: isElderly ? 'elderly' : 'family', ...(isElderly ? {} : { relation }) }
      })

      if (res.code === 0) {
        const d = res.data
        if (isElderly) {
          wx.setStorageSync('token', d.token)
          wx.setStorageSync('role', 'elderly')
          wx.setStorageSync('elderlyId', d.elderly_id)
          wx.setStorageSync('elderlyName', d.elderly_name || d.name || '')
        } else {
          wx.setStorageSync('token', d.token)
          wx.setStorageSync('role', 'family')
          wx.setStorageSync('familyPhone', phone)
          wx.setStorageSync('elderlyList', d.elderly_list || [])
          if (d.elderly_list && d.elderly_list.length > 0) {
            wx.setStorageSync('currentElderlyId', d.elderly_list[0].id)
          }
        }
        wx.showToast({ title: '登录成功', icon: 'success' })
          setTimeout(() => {
            wx.switchTab({ url: '/pages/index/index' })
          }, 800)
      } else {
        wx.showToast({ title: res.msg || '登录失败', icon: 'none' })
      }
    } catch (err) {
      wx.showToast({ title: '网络错误', icon: 'none' })
    }
    this.setData({ loading: false })
  }
})
