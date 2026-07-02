// pages/detail/detail.js
const app = getApp()

Page({
  data: {
    elderly: null,
    current: {},
    trend: { dates: [], systolic: [], diastolic: [], sugar: [], heart_rate: [] },
    warnings: [],
    loading: true,
    errorMsg: '',
    // 趋势图用 canvas（尺寸在 drawTrend 时动态查询）
  },

  onLoad(options) {
    const id = options.id
    if (id) this.loadDetail(id)
  },

  onReady() {
    // 延迟查询：等 loadDetail 数据返回后 Canvas 才会渲染（wx:if）
  },

  async loadDetail(id) {
    this.setData({ loading: true, errorMsg: '' })
    const token = wx.getStorageSync('token')

    try {
      const res = await app.request({ url: '/mp/elderly/' + id })

      if (res.code === 0) {
        this.setData({
          elderly: res.data,
          current: res.data.current || {},
          trend: res.data.trend || {},
          warnings: res.data.warnings || [],
        })
        // 延迟画图
        setTimeout(() => this.drawTrend(), 300)
      } else if (res.code === 401) {
        wx.removeStorageSync('token')
        wx.removeStorageSync('role')
        wx.switchTab({ url: '/pages/index/index' })
      } else {
        this.setData({ errorMsg: res.msg || '加载失败' })
      }
    } catch (err) {
      this.setData({ errorMsg: '加载失败' })
    } finally {
      this.setData({ loading: false })
    }
  },

  drawTrend() {
    const { trend } = this.data
    if (!trend || trend.dates.length === 0) return

    // 每次绑图前重新查询 Canvas 实际尺寸（解决 wx:if 延迟渲染问题）
    const query = wx.createSelectorQuery().in(this)
    query.select('#trend-canvas').boundingClientRect()
    query.exec(res => {
      if (!res[0] || res[0].width <= 0) return
      const w = res[0].width
      const h = res[0].height || 300
      this._doDrawTrend(w, h)
    })
  },

  _doDrawTrend(w, h) {
    const { trend } = this.data
    // 至少需要2个数据点才能画折线图
    if (!trend.dates || trend.dates.length < 2) return

    const ctx = wx.createCanvasContext('trend-canvas', this)
    const pad = { top: 30, right: 20, bottom: 40, left: 50 }
    const pw = w - pad.left - pad.right
    const ph = h - pad.top - pad.bottom

    // 清空
    ctx.clearRect(0, 0, w, h)

    // 背景网格
    ctx.setStrokeStyle('#f0f0f0')
    ctx.setLineWidth(0.5)
    for (let i = 0; i <= 4; i++) {
      const y = pad.top + (ph / 4) * i
      ctx.beginPath()
      ctx.moveTo(pad.left, y)
      ctx.lineTo(w - pad.right, y)
      ctx.stroke()
    }

    // 计算Y范围
    const allSys = trend.systolic.filter(v => v != null)
    const yMin = 40
    const yMax = Math.max(180, ...allSys) + 10

    const scaleY = (val) => pad.top + ph - ((val - yMin) / (yMax - yMin)) * ph

    // X轴标签
    const step = Math.max(1, Math.floor(trend.dates.length / 6))
    ctx.setFillStyle('#999')
    ctx.setFontSize(11)
    for (let i = 0; i < trend.dates.length; i += step) {
      const x = pad.left + (pw / (trend.dates.length - 1)) * i
      ctx.fillText(trend.dates[i], x - 12, h - 10)
    }

    // 收缩压折线
    ctx.setStrokeStyle('#f5222d')
    ctx.setLineWidth(2)
    ctx.setLineJoin('round')
    ctx.beginPath()
    let first = true
    for (let i = 0; i < trend.systolic.length; i++) {
      if (trend.systolic[i] == null) continue
      const x = pad.left + (pw / (trend.systolic.length - 1)) * i
      const y = scaleY(trend.systolic[i])
      if (first) { ctx.moveTo(x, y); first = false }
      else ctx.lineTo(x, y)
    }
    ctx.stroke()

    // 舒张压折线
    ctx.setStrokeStyle('#fa8c16')
    ctx.setLineWidth(2)
    ctx.beginPath()
    first = true
    for (let i = 0; i < trend.diastolic.length; i++) {
      if (trend.diastolic[i] == null) continue
      const x = pad.left + (pw / (trend.diastolic.length - 1)) * i
      const y = scaleY(trend.diastolic[i])
      if (first) { ctx.moveTo(x, y); first = false }
      else ctx.lineTo(x, y)
    }
    ctx.stroke()

    // 图例
    ctx.setFillStyle('#f5222d')
    ctx.fillRect(w - 160, 6, 14, 8)
    ctx.setFillStyle('#666')
    ctx.setFontSize(10)
    ctx.fillText('收缩压', w - 142, 15)

    ctx.setFillStyle('#fa8c16')
    ctx.fillRect(w - 78, 6, 14, 8)
    ctx.setFillStyle('#666')
    ctx.fillText('舒张压', w - 60, 15)

    ctx.draw()
  },

  // 紧急联系人拨打
  onCallEmergency() {
    const phone = this.data.elderly?.emergency_phone
    if (phone) {
      wx.makePhoneCall({ phoneNumber: phone })
    } else {
      wx.showToast({ title: '暂无紧急联系电话', icon: 'none' })
    }
  },

  warnTypeText(t) {
    const map = {
      high_bp: '高血压', high_sugar: '高血糖',
      low_spo2: '低血氧', arrhythmia: '心律异常'
    }
    return map[t] || t
  },

  severityClass(s) {
    const map = {
      low: 'tag-normal', medium: 'tag-warning',
      high: 'tag-critical', critical: 'tag-critical'
    }
    return map[s] || ''
  },

  severityText(s) {
    const map = { low: '低', medium: '中', high: '高', critical: '紧急' }
    return map[s] || s
  },
})
