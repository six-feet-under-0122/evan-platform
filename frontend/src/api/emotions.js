import request from './request'

/**
 * 获取当前情绪状态
 */
export function getEmotionState() {
  return request.get('/emotions/')
}

/**
 * 手动设置情绪（调试用）   
 */
export function setEmotion(emotion, intensity) {
  return request.post('/emotions/set', { emotion, intensity })
}