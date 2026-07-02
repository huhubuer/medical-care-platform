// pages/knowledge/detail.js
const app = getApp()

Page({
  data: {
    articleId: null,
    article: {},
    content: ''
  },

  onLoad(options) {
    if (options.id) {
      this.setData({ articleId: options.id })
      this.loadArticle(options.id)
    }
  },

  async loadArticle(id) {
    try {
      const res = await app.request({
        url: '/mp/knowledge/' + id
      })
      if (res.code === 0) {
        const article = res.data
        // 处理标签
        if (article.tags) {
          article.tagsList = article.tags.split(',').map(t => t.trim()).filter(t => t)
        }
        // 处理内容：简单处理换行
        if (article.content) {
          article.content = article.content.replace(/\n/g, '<br/>')
        }
        this.setData({ article })
      }
    } catch (err) {
      wx.showToast({ title: '加载失败', icon: 'none' })
    }
  }
})
