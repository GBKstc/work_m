# Bus Scheduling System Frontend (公交排班系统前端)

这是一个基于 Vue 3 + TypeScript + Vite + Element Plus 的公交排班系统前端项目。

## 📋 环境要求
- **Node.js**: >= 16.0.0
- **npm**: >= 7.0.0

## 🚀 快速开始

### 1. 安装依赖
在项目根目录下运行：
```bash
npm install
```

### 2. 启动开发服务器
启动本地开发环境，支持热重载：
```bash
npm run dev
```
启动后访问: `http://localhost:5173` (或控制台显示的地址)

### 3. 项目打包
构建生产环境代码：
```bash
npm run build
```
打包后的文件位于 `dist` 目录。

### 4. 代码预览
预览打包后的效果：
```bash
npm run preview
```

## 📂 项目结构
```
src/
├── api/             # Mock API 定义
├── assets/          # 静态资源 (SCSS, Images)
├── components/      # 公共组件
│   ├── charts/      # 图表组件 (Gantt, ECharts)
│   ├── common/      # 通用 UI (Card, Table, Panel)
│   └── layout/      # 布局组件 (Header, Sidebar)
├── router/          # 路由配置
├── stores/          # Pinia 状态管理
├── utils/           # 工具函数 (Request, etc.)
└── views/           # 页面视图
    ├── analysis/    # 运营分析模块
    ├── dashboard/   # 数据看板
    ├── data/        # 基础数据管理
    ├── optimization/# 智能优化模块
    └── scheduling/  # 排班工作台
```

## 🛠️ 主要技术栈
- **Vue 3**: 渐进式 JavaScript 框架
- **TypeScript**: 强类型支持
- **Vite**: 下一代前端构建工具
- **Element Plus**: 基于 Vue 3 的组件库
- **ECharts**: 强大的数据可视化库
- **Pinia**: Vue 的专属状态管理库
- **Sass**: CSS 预处理器

## 🎨 特色功能
- **排班甘特图**: 自定义 ECharts 渲染，支持大规模任务展示
- **智能优化面板**: 参数配置与结果对比分析
- **响应式布局**: 适配不同屏幕尺寸
- **Mock 数据集成**: 完整的模拟数据流，方便演示与开发

## 📄 脚本说明
- `dev`: 启动开发服务器
- `build`: 类型检查并构建生产包
- `preview`: 预览构建产物
