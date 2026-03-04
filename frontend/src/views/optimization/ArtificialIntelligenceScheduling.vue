<script setup lang="ts">
import { ref, onUnmounted } from 'vue'
import { runAISchedulingOptimization, getAISchedulingStatus, downloadAISchedulingResult } from '@/api/optimization'

const loading = ref(false)
const taskId = ref<string>('')
const logs = ref<string[]>([])
const progress = ref(0)
const status = ref('')
const resultFile = ref('')
const errorMsg = ref('')

// Inputs
const apiKey = ref('')
const initialPositions = ref('**Initial vehicle position**: At this time, vehicle with ID 5253 is at stop 5, vehicle with ID 5255 is at stop 5, vehicle with ID 51849 is at stop 5, vehicle with ID 51850 is at stop 163, vehicle with ID 51851 is at stop 163, vehicle with ID 5260 is at stop 5, vehicle with ID 51852 is at stop 163, vehicle with ID 51853 is at stop 5, vehicle with ID 51855 is at stop 163, vehicle with ID 51857 is at stop 5, vehicle with ID 51867 is at stop 5, vehicle with ID 51868 is at stop 5, vehicle with ID 51869 is at stop 163, vehicle with ID 51870 is at stop 163, vehicle with ID 52006 is at stop 5, vehicle with ID 52007 is at stop 242, vehicle with ID 51113 is at stop 5, vehicle with ID 51123 is at stop 5, vehicle with ID 51129 is at stop 5, vehicle with ID 51136 is at stop 5, vehicle with ID 52176 is at stop 5, vehicle with ID 52178 is at stop 5, vehicle with ID 52179 is at stop 5, vehicle with ID 52310 is at stop 5, vehicle with ID 52312 is at stop 5, vehicle with ID 52219 is at stop 5, vehicle with ID 52220 is at stop 5, vehicle with ID 52221 is at stop 5.')

const scheduleFile = ref<File | null>(null)
const timetableFile = ref<File | null>(null)
const lineInfoFile = ref<File | null>(null)

let pollInterver: any = null

const handleFileChange = (e: Event, type: string) => {
    const target = e.target as HTMLInputElement
    if (target.files && target.files.length > 0) {
        if (type === 'schedule') scheduleFile.value = target.files[0] || null
        if (type === 'timetable') timetableFile.value = target.files[0] || null
        if (type === 'line') lineInfoFile.value = target.files[0] || null
    }
}

const startOptimization = async () => {
    if (!scheduleFile.value || !timetableFile.value || !lineInfoFile.value) {
        return alert("请上传所有必需的文件")
    }
    if (!apiKey.value) {
         if (!confirm("未填写 API Key，将尝试使用后端默认配置 (如果有)。确定继续吗？")) return
    }

    loading.value = true
    errorMsg.value = ''
    logs.value = []
    progress.value = 0
    status.value = 'starting'
    resultFile.value = ''

    try {
        const formData = new FormData()
        formData.append('schedule_file', scheduleFile.value)
        formData.append('timetable_file', timetableFile.value)
        formData.append('line_info_file', lineInfoFile.value)
        formData.append('initial_positions', initialPositions.value)
        formData.append('api_key', apiKey.value)

        const res: any = await runAISchedulingOptimization(formData)
        if (res.task_id) {
            taskId.value = res.task_id
            pollStatus()
        } else {
            throw new Error("未能获取任务ID")
        }
    } catch (e: any) {
        console.error(e)
        errorMsg.value = e.message || "启动失败"
        loading.value = false
    }
}

const pollStatus = () => {
    if (pollInterver) clearInterval(pollInterver)
    
    pollInterver = setInterval(async () => {
        try {
            const res: any = await getAISchedulingStatus(taskId.value)
            status.value = res.status
            progress.value = res.progress || 0
            
            if (res.logs && res.logs.length > 0) {
                // Determine new logs
                // Simple approach: replace logs or append if we track index. 
                // Since logs array in backend grows, we can just replace.
                logs.value = res.logs
            }
            
            if (res.status === 'completed') {
                clearInterval(pollInterver)
                loading.value = false
                if (res.result) {
                    // Success
                }
            } else if (res.status === 'failed') {
                clearInterval(pollInterver)
                loading.value = false
                errorMsg.value = res.error || "任务失败"
            }
        } catch (e) {
            console.error("Poll failed", e)
        }
    }, 2000)
}

const downloadResult = () => {
    if (taskId.value) {
        const url = downloadAISchedulingResult(taskId.value)
        window.open(url, '_blank')
    }
}

onUnmounted(() => {
    if (pollInterver) clearInterval(pollInterver)
})
</script>

<template>
    <div class="ai-scheduling page-container">
        <div class="header-section">
            <h2>人工智能排班优化</h2>
            <p class="subtitle">利用大语言模型进行跨线路智能排班决策。</p>
        </div>

        <div class="content-grid">
            <!-- Configuration Panel -->
            <div class="config-panel common-card">
                <h3>🛠️ 参数配置</h3>
                
                <div class="form-group">
                    <label>API Key (ModelScope/OpenAI)</label>
                    <input type="password" v-model="apiKey" placeholder="输入 API Key" />
                </div>

                <div class="form-group">
                    <label>初始车辆位置 (Initial Status)</label>
                    <textarea v-model="initialPositions" rows="6" placeholder="输入初始车辆位置描述..."></textarea>
                    <small>格式参考: vehicle with ID [ID] is at stop [ID]</small>
                </div>

                <div class="file-group">
                    <div class="file-item">
                        <label>1. 时刻-调度-车辆文件 (.xlsx)</label>
                        <input type="file" accept=".xlsx" @change="(e) => handleFileChange(e, 'schedule')" />
                         <span class="file-name" v-if="scheduleFile">{{ scheduleFile.name }}</span>
                    </div>
                    <div class="file-item">
                        <label>2. 联合时刻表文件 (.xlsx)</label>
                        <input type="file" accept=".xlsx" @change="(e) => handleFileChange(e, 'timetable')" />
                         <span class="file-name" v-if="timetableFile">{{ timetableFile.name }}</span>
                    </div>
                    <div class="file-item">
                        <label>3. 各线路首站文件 (.xlsx)</label>
                        <input type="file" accept=".xlsx" @change="(e) => handleFileChange(e, 'line')" />
                         <span class="file-name" v-if="lineInfoFile">{{ lineInfoFile.name }}</span>
                    </div>
                </div>

                <div class="action-bar">
                    <button class="primary-btn" @click="startOptimization" :disabled="loading && status !== 'completed'">
                        {{ loading ? '运行中...' : '开始优化' }}
                    </button>
                    <div class="status-badge" :class="status" v-if="status">
                        {{ status }}
                    </div>
                </div>
                
                <div v-if="errorMsg" class="error-msg">
                    {{ errorMsg }}
                </div>
            </div>

            <!-- Status & Result Panel -->
            <div class="result-panel common-card">
                <div class="panel-header">
                    <h3>📊 运行状态与结果</h3>
                    <button class="secondary-btn" v-if="status === 'completed'" @click="downloadResult">
                        📥 导出结果 Excel
                    </button>
                </div>

                <div class="progress-bar-wrapper" v-if="status === 'running' || status === 'processing' || progress > 0">
                    <div class="progress-bar">
                        <div class="fill" :style="{ width: progress + '%' }"></div>
                    </div>
                    <span>{{ progress }}%</span>
                </div>

                <div class="log-window">
                    <div v-if="logs.length === 0" class="empty-logs">等待运行...</div>
                    <div v-for="(log, idx) in logs" :key="idx" class="log-line">
                        {{ log }}
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>

<style scoped lang="scss">
.ai-scheduling {
    display: flex;
    flex-direction: column;
    gap: $spacing-md;

    .header-section {
        h2 { font-size: 24px; margin-bottom: 8px; }
        .subtitle { color: $color-text-secondary; }
    }

    .content-grid {
        display: grid;
        grid-template-columns: 400px 1fr;
        gap: $spacing-lg;
        align-items: start;
    }

    .common-card {
        padding: $spacing-lg;
        h3 {
             border-left: 4px solid $color-primary;
             padding-left: 10px;
             margin-bottom: $spacing-md;
        }
    }

    .form-group {
        margin-bottom: 15px;
        label { display: block; margin-bottom: 5px; font-weight: 500; }
        input, textarea {
            width: 100%;
            padding: 8px;
            border: 1px solid $color-border;
            border-radius: 4px;
        }
        small { color: $color-text-secondary; font-size: 12px; }
    }

    .file-group {
        display: flex;
        flex-direction: column;
        gap: 15px;
        margin-bottom: 20px;

        .file-item {
            border: 1px dashed $color-border;
            padding: 10px;
            border-radius: 6px;
            
            label { display: block; font-size: 13px; margin-bottom: 5px; color: $color-text-secondary; }
            .file-name { display: block; margin-top: 5px; color: $color-primary; font-size: 13px; font-weight: 500;}
        }
    }

    .action-bar {
        display: flex;
        align-items: center;
        gap: 15px;
        margin-top: 20px;
    }
    
    .status-badge {
        padding: 4px 8px;
        border-radius: 4px;
        font-size: 12px;
        text-transform: uppercase;
        background: #eee;
        
        &.running, &.processing { background: #e3f2fd; color: #1976d2; }
        &.completed { background: #e8f5e9; color: #388e3c; }
        &.failed { background: #ffebee; color: #d32f2f; }
    }

    .error-msg {
        color: #d32f2f;
        margin-top: 10px;
        font-size: 13px;
    }

    .panel-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 15px;
    }

    .progress-bar-wrapper {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 15px;
        .progress-bar {
            flex: 1;
            height: 8px;
            background: #eee;
            border-radius: 4px;
            overflow: hidden;
            .fill {
                height: 100%;
                background: $color-primary;
                transition: width 0.3s;
            }
        }
        span { font-size: 12px; font-weight: 600; color: $color-primary; }
    }

    .log-window {
        background: #1e1e1e;
        color: #ddd;
        font-family: monospace;
        padding: 15px;
        border-radius: 6px;
        height: 500px;
        overflow-y: auto;
        font-size: 12px;
        line-height: 1.5;

        .empty-logs { color: #666; text-align: center; margin-top: 50px; }
        .log-line { margin-bottom: 4px; border-bottom: 1px solid #333; padding-bottom: 2px; }
    }

    .primary-btn {
        background: $color-primary; color: white; border: none; padding: 10px 24px; border-radius: 6px; cursor: pointer;
        &:disabled { opacity: 0.6; cursor: not-allowed; }
    }
    .secondary-btn {
         background: white; border: 1px solid $color-primary; color: $color-primary; padding: 6px 16px; border-radius: 6px; cursor: pointer;
    }
}
</style>
