
<template>
  <div class="min-h-screen bg-primary p-8">
    <div class="max-w-6xl mx-auto">
      <!-- 页面标题 -->
      <div class="mb-8 flex justify-between items-start">
        <div>
          <h1 class="text-3xl font-bold text-text-primary mb-2">关于我</h1>
          <p class="text-text-secondary">管理 Evan 对你的记忆</p>
        </div>
        <el-button @click="router.push('/chat')">
          <el-icon class="mr-1"><Back /></el-icon>
          返回聊天
        </el-button>
      </div>

      <!-- 记忆注入预览 -->
      <el-card class="mb-6 shadow-lg">
        <template #header>
          <div class="flex justify-between items-center">
            <span class="text-lg font-semibold flex items-center gap-2">
              <el-icon :size="18"><Document /></el-icon>
              当前记忆注入预览
            </span>
            <el-button size="small" @click="loadPreview" :loading="loadingPreview">
              <el-icon class="mr-1"><Refresh /></el-icon>
              刷新
            </el-button>
          </div>
        </template>
        <div
          v-if="injection?.injection"
          class="whitespace-pre-wrap text-sm text-text-secondary bg-secondary p-4 rounded-lg max-h-64 overflow-y-auto"
        >
          {{ injection.injection }}
        </div>
        <div v-else class="text-text-tertiary text-center py-8 flex flex-col items-center gap-2">
          <el-icon :size="32"><InfoFilled /></el-icon>
          <span>暂无记忆</span>
        </div>
        <div v-if="injection" class="mt-2 text-xs text-text-tertiary">
          字符数: {{ injection.char_count }}
        </div>
      </el-card>

      <!-- 添加新记忆按钮 -->
      <el-button type="primary" class="mb-4" @click="openAddDialog">
        <el-icon class="mr-2"><Plus /></el-icon>
        添加记忆
      </el-button>

      <!-- 按分类展示记忆 -->
      <div class="space-y-6">
        <div v-for="(items, category) in groupedMemories" :key="category">
          <h2 class="text-xl font-semibold text-text-primary mb-3 flex items-center gap-2">
            <el-icon :size="20"><component :is="categoryMeta[category]?.icon || Document" /></el-icon>
            <span>{{ categoryMeta[category]?.label || category }}</span>
            <el-tag size="small">{{ items.length }}</el-tag>
          </h2>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <el-card
              v-for="memory in items"
              :key="memory.id"
              class="shadow-md hover:shadow-lg transition-shadow"
            >
              <template #header>
                <div class="flex justify-between items-center">
                  <span class="font-semibold text-text-primary">{{ memory.key }}</span>
                  <div class="flex gap-2">
                    <el-button size="small" type="primary" text @click="editMemory(memory)">
                      <el-icon class="mr-1"><Edit /></el-icon>
                      编辑
                    </el-button>
                    <el-button size="small" type="danger" text @click="handleDelete(memory.id)">
                      <el-icon class="mr-1"><Delete /></el-icon>
                      删除
                    </el-button>
                  </div>
                </div>
              </template>
              <div class="text-sm text-text-secondary mb-2">
                {{ memory.value }}
              </div>
              <div class="flex justify-between items-center text-xs text-text-tertiary">
                <span class="flex items-center gap-1">
                  <el-icon><StarFilled /></el-icon>
                  重要性: {{ (memory.importance * 100).toFixed(0) }}%
                </span>
                <span class="flex items-center gap-1">
                  <el-icon><Guide /></el-icon>
                  来源: {{ memory.source }}
                </span>
              </div>
            </el-card>
          </div>
        </div>
      </div>

      <!-- 添加/编辑记忆对话框 -->
      <el-dialog
        v-model="showAddDialog"
        :title="editingMemory ? '编辑记忆' : '添加记忆'"
        width="600px"
      >
        <el-form :model="formData" label-width="80px">
          <el-form-item label="分类">
            <el-select
              v-model="formData.category"
              placeholder="选择分类"
              class="w-full"
              :disabled="!!editingMemory"
            >
              <el-option
                v-for="cat in categories"
                :key="cat"
                :label="categoryMeta[cat]?.label || cat"
                :value="cat"
              >
                <span class="flex items-center gap-2">
                  <el-icon><component :is="categoryMeta[cat]?.icon || Document" /></el-icon>
                  <span>{{ categoryMeta[cat]?.label || cat }}</span>
                </span>
              </el-option>
            </el-select>
          </el-form-item>
          <el-form-item label="标题">
            <el-input v-model="formData.key" placeholder="例如：name" :disabled="!!editingMemory" />
          </el-form-item>
          <el-form-item label="内容">
            <el-input
              v-model="formData.value"
              type="textarea"
              :rows="4"
              placeholder="记忆的详细内容"
            />
          </el-form-item>
          <el-form-item label="重要性">
            <el-slider v-model="formData.importance" :min="0" :max="1" :step="0.1" show-input />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showAddDialog = false">取消</el-button>
          <el-button type="primary" @click="handleSave" :loading="saving">
            <el-icon class="mr-1"><CircleCheck /></el-icon>
            保存
          </el-button>
        </template>
      </el-dialog>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRouter } from 'vue-router'
import {
  User,Notebook,WarnTriangleFilled,StarFilled,Aim,Medal
  ,Connection,Document,Refresh,Plus,Edit,Delete,Guide,InfoFilled,CircleCheck,Back,
} from '@element-plus/icons-vue'
import {
  getMemories,
  createMemory,
  updateMemory,
  deleteMemory,
  previewMemoryInjection,
} from '@/api/memories'

// 分类元信息：显示文字 + 图标组件
const categoryMeta = {
  profile: { label: '用户画像', icon: User },
  experience: { label: '重要经历', icon: Notebook },
  trigger: { label: '触发器', icon: WarnTriangleFilled },
  preference: { label: '偏好', icon: StarFilled },
  goal: { label: '目标', icon: Aim },
  value: { label: '价值观', icon: Medal },
  relationship: { label: '关系模式', icon: Connection },
}

const router = useRouter()

const categories = ref([])
const memories = ref([])
const injection = ref(null)
const loadingPreview = ref(false)
const showAddDialog = ref(false)
const editingMemory = ref(null)
const saving = ref(false)

const formData = reactive({
  category: 'profile',
  key: '',
  value: '',
  importance: 0.8,
})

// 按分类分组显示记忆（按照 categoryMeta 顺序）
const groupedMemories = computed(() => {
  const grouped = {}
  // 按照 categoryMeta 的顺序遍历，保证展示顺序固定
  for (const cat of Object.keys(categoryMeta)) {
    const items = memories.value.filter((m) => m.category === cat)
    if (items.length > 0) {
      grouped[cat] = items
    }
  }
  // 兜底：如果后端返回了前端还不认识的分类，也显示出来
  for (const m of memories.value) {
    if (!categoryMeta[m.category]) {
      if (!grouped[m.category]) grouped[m.category] = []
      grouped[m.category].push(m)
    }
  }
  return grouped
})

// 加载记忆列表
async function loadMemories() {
  try {
    const res = await getMemories()
    memories.value = res.data.memories
    categories.value = res.data.categories
  } catch (err) {
    ElMessage.error('加载记忆失败')
  }
}

// 加载注入预览
async function loadPreview() {
  loadingPreview.value = true
  try {
    const res = await previewMemoryInjection()
    injection.value = res.data
  } catch (err) {
    ElMessage.error('加载预览失败')
  } finally {
    loadingPreview.value = false
  }
}

// 打开添加对话框
function openAddDialog() {
  resetForm()
  showAddDialog.value = true
}

// 编辑记忆
function editMemory(memory) {
  editingMemory.value = memory
  formData.category = memory.category
  formData.key = memory.key
  formData.value = memory.value
  formData.importance = memory.importance
  showAddDialog.value = true
}

// 保存记忆（新增或更新）
async function handleSave() {
  if (!formData.key || !formData.value) {
    ElMessage.warning('请填写完整信息')
    return
  }

  saving.value = true
  try {
    if (editingMemory.value) {
      // 更新现有记忆
      await updateMemory(editingMemory.value.id, {
        value: formData.value,
        importance: formData.importance,
      })
      ElMessage.success('更新成功')
    } else {
      // 创建新记忆
      await createMemory({
        category: formData.category,
        key: formData.key,
        value: formData.value,
        importance: formData.importance,
      })
      ElMessage.success('添加成功')
    }

    showAddDialog.value = false
    resetForm()
    // 重新加载列表和预览
    await Promise.all([loadMemories(), loadPreview()])
  } catch (err) {
    ElMessage.error(editingMemory.value ? '更新失败' : '添加失败')
  } finally {
    saving.value = false
  }
}

// 删除记忆
async function handleDelete(memoryId) {
  try {
    await ElMessageBox.confirm('确定要删除这条记忆吗？', '确认删除', { type: 'warning' })
    await deleteMemory(memoryId)
    ElMessage.success('删除成功')
    // 重新加载列表和预览
    await Promise.all([loadMemories(), loadPreview()])
  } catch (err) {
    if (err !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

// 重置表单
function resetForm() {
  editingMemory.value = null
  formData.category = 'profile'
  formData.key = ''
  formData.value = ''
  formData.importance = 0.8
}

// 页面加载时获取数据
onMounted(() => {
  loadMemories()
  loadPreview()
})
</script>
