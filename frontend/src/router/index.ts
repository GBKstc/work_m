import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '@/components/layout/MainLayout.vue'

const router = createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes: [
        {
            path: '/',
            component: MainLayout,
            redirect: '/dashboard',
            children: [
                {
                    path: 'dashboard',
                    name: 'dashboard',
                    component: () => import('@/views/dashboard/DashboardView.vue')
                },
                // Scheduling
                {
                    path: 'scheduling',
                    children: [
                        { path: '', redirect: 'gantt' },
                        { path: 'gantt', component: () => import('@/views/scheduling/SchedulingView.vue') },
                        { path: 'plans', component: () => import('@/views/scheduling/SchedulePlanList.vue') },
                        { path: 'execution', component: () => import('@/views/scheduling/ExecutionTable.vue') },
                        { path: 'departure', component: () => import('@/views/scheduling/DepartureTable.vue') },
                    ]
                },
                // Analysis
                { path: 'analysis', component: () => import('@/views/analysis/AnalysisView.vue') },
                { path: 'supply-demand', component: () => import('@/views/analysis/SupplyDemandView.vue') },
                // Optimization
                {
                    path: 'optimization',
                    children: [
                        { path: 'new-timetable', component: () => import('@/views/timetable/NewTimetable.vue') },
                        { path: 'existing-timetable', component: () => import('@/views/optimization/ExistingTimetableOptimization.vue') },
                        { path: 'circular-timetable', component: () => import('@/views/optimization/CircularTimetableAdjustment.vue') },
                        { path: 'no-shift-change-timetable', component: () => import('@/views/optimization/NoShiftChangeTimetableAdjustment.vue') },
                        { path: 'driver-vehicle', component: () => import('@/views/optimization/DriverVehicleBind.vue') },
                        { path: 'multi-driver', component: () => import('@/views/optimization/MultiDriverVehicle.vue') },
                        { path: 'multi-route', component: () => import('@/views/optimization/MultiRouteVehicle.vue') },
                        { path: 'vehicle-allocation', component: () => import('@/views/optimization/VehicleAllocation.vue') },
                        { path: 'shift-sequence', component: () => import('@/views/optimization/ShiftSequenceOptimization.vue') },
                        { path: 'ai-scheduling', component: () => import('@/views/optimization/ArtificialIntelligenceScheduling.vue') },
                    ]
                },
                // Data
                { path: 'data', component: () => import('@/views/data/DataManagement.vue') },
            ]
        }
    ]
})

export default router
