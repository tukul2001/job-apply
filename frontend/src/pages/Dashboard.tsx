import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { analyticsApi } from '../services/api'
import {
  Briefcase,
  ClipboardList,
  TrendingUp,
  Target,
  Bot,
  ArrowRight,
  Users,
  CheckCircle,
  AlertCircle,
} from 'lucide-react'
import { clsx } from 'clsx'

interface OverviewData {
  applications: {
    total: number
    by_status: Record<string, number>
    response_rate_pct: number | null
    interview_rate_pct: number | null
  }
  matches: {
    computed: number
    avg_score: number | null
    best_score: number | null
    worst_score: number | null
    verdicts: Record<string, number>
  }
  jobs: {
    total: number
    analyzed: number
  }
  artifacts: {
    resumes: number
    interview_sessions: number
    browser_runs: number
  }
  hired: number
}

interface TimelineEvent {
  ts: string
  type: string
  detail: string
}

export default function Dashboard() {
  const [overview, setOverview] = useState<OverviewData | null>(null)
  const [timeline, setTimeline] = useState<TimelineEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true)
        const [overviewRes, timelineRes] = await Promise.all([
          analyticsApi.getOverview(),
          analyticsApi.getTimeline(),
        ])
        setOverview(overviewRes)
        setTimeline(timelineRes)
      } catch (err: any) {
        if (err.response?.status !== 401) {
          setError(err.response?.data?.detail || 'Failed to load dashboard data')
        }
      } finally {
        setLoading(false)
      }
    }
    fetchData()
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64" data-testid="loading-spinner">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-6 rounded-lg bg-red-50 border border-red-200 text-red-700">
        {error}
      </div>
    )
  }

  const responseRate = overview?.applications.response_rate_pct
  const interviewRate = overview?.applications.interview_rate_pct
  const avgScore = overview?.matches.avg_score

  const stats = [
    {
      name: 'Total Applications',
      value: overview?.applications.total ?? 0,
      icon: Briefcase,
      color: 'bg-blue-500',
      href: '/applications',
    },
    {
      name: 'Response Rate',
      value: responseRate !== null && responseRate !== undefined ? `${responseRate.toFixed(1)}%` : '—',
      icon: TrendingUp,
      color: 'bg-green-500',
      href: '/analytics',
    },
    {
      name: 'Interview Rate',
      value: interviewRate !== null && interviewRate !== undefined ? `${interviewRate.toFixed(1)}%` : '—',
      icon: Target,
      color: 'bg-purple-500',
      href: '/analytics',
    },
    {
      name: 'Avg Match Score',
      value: avgScore !== null && avgScore !== undefined ? `${avgScore.toFixed(1)}%` : '—',
      icon: CheckCircle,
      color: 'bg-orange-500',
      href: '/jobs',
    },
  ]

  const recentStatuses = [
    { key: 'APPLIED', label: 'Applied', icon: ClipboardList, color: 'bg-blue-100 text-blue-700' },
    { key: 'SCREENING_CALL', label: 'Screening', icon: Users, color: 'bg-purple-100 text-purple-700' },
    { key: 'TECHNICAL_INTERVIEW', label: 'Technical', icon: Bot, color: 'bg-indigo-100 text-indigo-700' },
    { key: 'OFFER_RECEIVED', label: 'Offers', icon: CheckCircle, color: 'bg-green-100 text-green-700' },
    { key: 'REJECTED', label: 'Rejected', icon: AlertCircle, color: 'bg-red-100 text-red-700' },
  ]

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-600 mt-1">Track your job search progress at a glance</p>
        </div>
        <div className="flex gap-3">
          <Link to="/jobs" className="btn-primary">
            <Briefcase className="w-4 h-4 mr-2" />
            Browse Jobs
          </Link>
          <Link to="/applications/new" className="btn-secondary">
            <ClipboardList className="w-4 h-4 mr-2" />
            New Application
          </Link>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((stat) => (
          <Link
            key={stat.name}
            to={stat.href}
            className="card hover:shadow-md transition-shadow"
          >
            <div className="card-body">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-gray-500">{stat.name}</p>
                  <p className="text-3xl font-bold text-gray-900 mt-1">{stat.value}</p>
                </div>
                <div className={clsx('w-12 h-12 rounded-xl flex items-center justify-center', stat.color)}>
                  <stat.icon className="w-6 h-6 text-white" />
                </div>
              </div>
            </div>
          </Link>
        ))}
      </div>

      {/* Pipeline & Quick Actions */}
      <div className="grid lg:grid-cols-3 gap-6">
        {/* Application Pipeline */}
        <div className="lg:col-span-2 card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Application Pipeline</h2>
            <div className="space-y-3">
              {recentStatuses.map((status) => {
                const count = overview?.applications.by_status?.[status.key] ?? 0
                return (
                  <Link
                    key={status.key}
                    to={`/applications?status=${status.key}`}
                    className="flex items-center justify-between p-3 rounded-lg hover:bg-gray-50 transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className={clsx('w-10 h-10 rounded-lg flex items-center justify-center', status.color)}>
                        <status.icon className="w-5 h-5" />
                      </div>
                      <div>
                        <p className="font-medium text-gray-900">{status.label}</p>
                        <p className="text-sm text-gray-500">{count} application{count !== 1 ? 's' : ''}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 text-gray-400">
                      <span className="text-lg font-semibold text-gray-900">{count}</span>
                      <ArrowRight className="w-4 h-4" />
                    </div>
                  </Link>
                )
              })}
            </div>
          </div>
        </div>

        {/* Quick Actions */}
        <div className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Quick Actions</h2>
            <div className="space-y-3">
              <Link
                to="/resumes"
                className="flex items-center gap-3 p-3 rounded-lg hover:bg-gray-50 transition-colors"
              >
                <div className="w-10 h-10 rounded-lg bg-blue-100 flex items-center justify-center">
                  <Bot className="w-5 h-5 text-blue-600" />
                </div>
                <div>
                  <p className="font-medium text-gray-900">Tailor Resume</p>
                  <p className="text-sm text-gray-500">Optimize for a specific job</p>
                </div>
              </Link>
              <Link
                to="/interview"
                className="flex items-center gap-3 p-3 rounded-lg hover:bg-gray-50 transition-colors"
              >
                <div className="w-10 h-10 rounded-lg bg-purple-100 flex items-center justify-center">
                  <Target className="w-5 h-5 text-purple-600" />
                </div>
                <div>
                  <p className="font-medium text-gray-900">Interview Prep</p>
                  <p className="text-sm text-gray-500">Practice questions & get feedback</p>
                </div>
              </Link>
              <Link
                to="/assistant"
                className="flex items-center gap-3 p-3 rounded-lg hover:bg-gray-50 transition-colors"
              >
                <div className="w-10 h-10 rounded-lg bg-green-100 flex items-center justify-center">
                  <Users className="w-5 h-5 text-green-600" />
                </div>
                <div>
                  <p className="font-medium text-gray-900">AI Assistant</p>
                  <p className="text-sm text-gray-500">Ask about your job search</p>
                </div>
              </Link>
              <Link
                to="/analytics"
                className="flex items-center gap-3 p-3 rounded-lg hover:bg-gray-50 transition-colors"
              >
                <div className="w-10 h-10 rounded-lg bg-orange-100 flex items-center justify-center">
                  <TrendingUp className="w-5 h-5 text-orange-600" />
                </div>
                <div>
                  <p className="font-medium text-gray-900">View Analytics</p>
                  <p className="text-sm text-gray-500">Detailed reports & insights</p>
                </div>
              </Link>
            </div>
          </div>
        </div>
      </div>

      {/* Recent Activity Timeline */}
      {timeline.length > 0 && (
        <div className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Recent Activity</h2>
            <div className="space-y-4">
              {timeline.slice(0, 10).map((event, index) => (
                <div
                  key={index}
                  className="flex items-start gap-4"
                >
                  <div className="flex flex-col items-center">
                    <div className="w-3 h-3 rounded-full bg-primary-500" />
                    {index < timeline.length - 1 && (
                      <div className="w-0.5 h-full bg-gray-200 mt-1" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-gray-900">
                      {event.type.replace(/_/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase())}
                    </p>
                    <p className="text-sm text-gray-500">
                      {event.detail} on {new Date(event.ts).toLocaleDateString()}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}