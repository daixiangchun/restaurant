import { defineStore } from 'pinia'

import { getQueueStatus } from '../api/ticket'

// 大屏用的排队数据。只在大屏页面使用，轮询由页面的 useQueuePolling 驱动。
export const useQueueStore = defineStore('queue', {
  state: () => ({
    currentCalling: [],
    waitingList: [],
    updatedAt: null,
    error: '',
  }),

  actions: {
    async refresh() {
      try {
        const data = await getQueueStatus()
        this.currentCalling = data.current_calling
        this.waitingList = data.waiting_list
        this.updatedAt = new Date()
        this.error = ''
      } catch {
        // 保留上一次的数据，只提示网络问题，屏幕不会突然变空
        this.error = '网络异常，正在重新连接…'
      }
    },
  },
})
