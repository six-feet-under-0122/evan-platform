import request from './request'

/**
 * 获取所有核心记忆
 * @param {string} category - 可选，按分类过滤
 */
export function getMemories(category = null) {
  return request.get('/memories/', {
    params: category ? { category } : {}
  })
}

/**
 * 创建新记忆
 */
export function createMemory(data) {
  return request.post('/memories/', data)
}

/**
 * 更新记忆
 */
export function updateMemory(memoryId, data) {
  return request.patch(`/memories/${memoryId}`, data)
}

/**
 * 删除记忆
 */
export function deleteMemory(memoryId) {
  return request.delete(`/memories/${memoryId}`)
}

/**
 * 预览记忆注入效果
 */
export function previewMemoryInjection() {
  return request.get('/memories/preview')
}