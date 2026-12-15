import { lazy, Suspense } from 'react'
import { createBrowserRouter } from 'react-router-dom'
import { LoadingState } from '@/components/common/LoadingState'
import { NotFoundPage } from '@/features/NotFoundPage'
import { AppShell } from './AppShell'

const Dashboard = lazy(() => import('@/features/dashboard/DashboardPage'))
const Studio = lazy(() => import('@/features/optimization/OptimizationStudioPage'))
const ModelLibrary = lazy(() => import('@/features/model-library/ModelLibraryPage'))
const ModelDetails = lazy(() => import('@/features/model-library/ModelDetailsPage'))
const ImportModel = lazy(() => import('@/features/import-model/ImportModelPage'))
const Jobs = lazy(() => import('@/features/jobs/JobsPage'))
const JobDetails = lazy(() => import('@/features/jobs/JobDetailsPage'))
const OllamaModels = lazy(() => import('@/features/ollama/OllamaModelsPage'))
const Settings = lazy(() => import('@/features/settings/SettingsPage'))
const Evaluation = lazy(() => import('@/features/evaluation/EvaluationPage'))
const Benchmarks = lazy(() => import('@/features/benchmarks/BenchmarksPage'))
const Experiments = lazy(() => import('@/features/experiments/ExperimentsPage'))

const wrap = (el: React.ReactNode) => <Suspense fallback={<LoadingState />}>{el}</Suspense>

export const router = createBrowserRouter([
  {
    path: '/', element: <AppShell />, errorElement: <NotFoundPage />,
    children: [
      { index: true, element: wrap(<Dashboard />) },
      { path: 'optimize', element: wrap(<Studio />) },
      { path: 'models', element: wrap(<ModelLibrary />) },
      { path: 'models/:id', element: wrap(<ModelDetails />) },
      { path: 'import', element: wrap(<ImportModel />) },
      { path: 'ollama', element: wrap(<OllamaModels />) },
      { path: 'jobs', element: wrap(<Jobs />) },
      { path: 'jobs/:id', element: wrap(<JobDetails />) },
      { path: 'evaluation', element: wrap(<Evaluation />) },
      { path: 'benchmarks', element: wrap(<Benchmarks />) },
      { path: 'experiments', element: wrap(<Experiments />) },
      { path: 'settings', element: wrap(<Settings />) },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
