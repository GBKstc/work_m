<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { read, utils } from 'xlsx'
import { UploadFilled } from '@element-plus/icons-vue'

const props = defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'success'): void
}>()

const loading = ref(false)
const validationStatus = ref<'idle' | 'validating' | 'success' | 'error'>('idle')
const validationMessage = ref('')
const selectedFile = ref<File | null>(null)
const detectedType = ref('')

// Expected headers for known file types
const SCHEMAS = {
  'vehicle_ledger': {
    name: '车辆台账',
    required: ['所属公司', '所属部门', '所属线路', '车辆编号']
  },
  'operation_plan': {
    name: '排班明细',
    required: ['日期', '车队', '路别', '车号', '班次'] // Adjust based on actual file
  }
}

const handleFileChange = async (file: any) => {
  const rawFile = file.raw
  if (!rawFile) return
  
  selectedFile.value = rawFile
  validationStatus.value = 'validating'
  detectedType.value = ''
  
  if (rawFile.name.endsWith('.xlsx') || rawFile.name.endsWith('.xls') || rawFile.name.endsWith('.csv')) {
    try {
      const data = await rawFile.arrayBuffer()
      const workbook = read(data)
      const firstSheetName = workbook.SheetNames[0]
      if (!firstSheetName) throw new Error('Excel is empty')
      
      const worksheet = workbook.Sheets[firstSheetName]
      if (!worksheet) throw new Error('Sheet not found')
      
      const headers = utils.sheet_to_json(worksheet, { header: 1 })[0] as string[]
      
      validateHeaders(headers)
    } catch (e) {
      console.error(e)
      validationStatus.value = 'error'
      validationMessage.value = '文件读取失败，请检查格式'
    }
  } else {
    validationStatus.value = 'error'
    validationMessage.value = '仅支持 .xlsx, .xls, .csv 格式'
  }
}

const validateHeaders = (headers: string[]) => {
  const cleanHeaders = headers.map(h => String(h).trim())
  
  // Check against schemas
  for (const schema of Object.values(SCHEMAS)) {
    const missing = schema.required.filter(h => !cleanHeaders.includes(h))
    if (missing.length === 0) {
      validationStatus.value = 'success'
      detectedType.value = schema.name
      validationMessage.value = `格式正确: 识别为 ${schema.name}`
      return
    }
  }
  
  validationStatus.value = 'error'
  validationMessage.value = `格式不匹配: 未找到符合的模板 (缺少关键列)`
}

const handleUpload = async () => {
    if (!selectedFile.value || validationStatus.value !== 'success') return
    
    loading.value = true
    // Simulate upload for now, or connect to backend
    setTimeout(() => {
        loading.value = false
        ElMessage.success('导入成功')
        emit('update:modelValue', false)
        emit('success')
    }, 1000)
}

const uploadRef = ref()

const handleClose = () => {
  emit('update:modelValue', false)
  selectedFile.value = null
  validationStatus.value = 'idle'
  if (uploadRef.value) {
    uploadRef.value.clearFiles()
  }
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="导入数据"
    width="500px"
    @close="handleClose"
  >
    <div class="import-container">
      <el-upload
        ref="uploadRef"
        class="upload-area"
        drag
        action="#"
        :auto-upload="false"
        :show-file-list="false"
        :on-change="handleFileChange"
      >
        <el-icon class="el-icon--upload"><upload-filled /></el-icon>
        <div class="el-upload__text">
          Drop file here or <em>click to upload</em>
        </div>
        <template #tip>
            <div class="el-upload__tip">
                支持 Excel/CSV 文件，系统将自动校验格式
            </div>
        </template>
      </el-upload>
      
      <div v-if="selectedFile" class="file-status">
        <p><strong>已选文件:</strong> {{ selectedFile.name }}</p>
        
        <el-alert
          v-if="validationStatus === 'validating'"
          title="正在校验格式..."
          type="info"
          show-icon
          :closable="false"
        />
        <el-alert
          v-if="validationStatus === 'success'"
          :title="validationMessage"
          type="success"
          show-icon
          :closable="false"
        />
        <el-alert
          v-if="validationStatus === 'error'"
          :title="validationMessage"
          type="error"
          show-icon
          :closable="false"
        />
      </div>
    </div>
    
    <template #footer>
      <span class="dialog-footer">
        <el-button @click="handleClose">取消</el-button>
        <el-button type="primary" :loading="loading" :disabled="validationStatus !== 'success'" @click="handleUpload">
          开始导入
        </el-button>
      </span>
    </template>
  </el-dialog>
</template>

<style scoped>
.import-container {
    padding: 10px;
}
.file-status {
    margin-top: 20px;
}
</style>
