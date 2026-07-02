// pages/knowledge/knowledge.js
const app = getApp()

Page({
  data: {
    articles: [],
    keyword: '',
    activeCategory: '',
    page: 1,
    loading: false,
    noMore: false
  },

  onShow() {
    if (this.data.articles.length === 0) {
      this.loadArticles()
    }
  },

  onReachBottom() {
    if (!this.data.noMore && !this.data.loading) {
      this.setData({ page: this.data.page + 1 })
      this.loadArticles()
    }
  },

  onPullDownRefresh() {
    this.setData({ page: 1, articles: [], noMore: false })
    this.loadArticles(() => wx.stopPullDownRefresh())
  },

  onKeywordInput(e) {
    this.setData({ keyword: e.detail.value })
  },

  search() {
    this.setData({ page: 1, articles: [], noMore: false })
    this.loadArticles()
  },

  filterCategory(e) {
    const cat = e.currentTarget.dataset.cat
    this.setData({ activeCategory: cat, page: 1, articles: [], noMore: false })
    this.loadArticles()
  },

  loadArticles(cb) {
    this.setData({ loading: true })
    const { page, keyword, activeCategory } = this.data
    const params = { page, per_page: 10 }
    if (keyword) params.keyword = keyword
    if (activeCategory) params.category = activeCategory

    wx.request({
      url: app.globalData.baseUrl + '/mp/knowledge',
      method: 'GET',
      data: params,
      header: { 'Content-Type': 'application/json' },
      success: (res) => {
        const data = res.data
        if (data && data.code === 0) {
          const newArticles = (data.data && data.data.articles) || []
          this.setData({
            articles: page === 1 ? newArticles : this.data.articles.concat(newArticles),
            noMore: newArticles.length < 10
          })
        } else {
          wx.showToast({ title: '加载失败', icon: 'none' })
        }
      },
      fail: (err) => {
        wx.showToast({ title: '网络错误', icon: 'none' })
      },
      complete: () => {
        this.setData({ loading: false })
        if (cb) cb()
      }
    })
  },

  goDetail(e) {
    wx.navigateTo({ url: '/pages/knowledge/detail/detail?id=' + e.currentTarget.dataset.id })
  }
})
