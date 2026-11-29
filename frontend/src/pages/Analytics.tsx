import { useEffect, useState } from 'react'
import { analyticsApi } from '../services/api'
import { TrendingUp, Target, Users, Briefcase, AlertCircle } from 'lucide-react'
import {
  BarChart as RechartsBarChart,
  Bar as RechartsBar,
  XAxis as RechartsXAxis,
  YAxis as RechartsYAxis,
  CartesianGrid as RechartsCartesianGrid,
  Tooltip as RechartsTooltip,
  ResponsiveContainer as RechartsResponsiveContainer,
  PieChart as RechartsPieChart,
  Pie as RechartsPie,
  Cell as RechartsCell,
  AreaChart as RechartsAreaChart,
  Area as RechartsArea,
} from 'recharts'

// Shapes match the backend /api/v1/analytics endpoints exactly.
interface OverviewData {
  source: string
  applications: {
    total: number
    by_status: Record<string, number>
    reached_stages: string[]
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
  jobs: { total: number; analyzed: number }
  artifacts: { resumes: number; interview_sessions: number; browser_runs: number }
  hired: number
}

interface SkillCoverageData {
  source: string
  profile_skills: string[]
  job_demand: { skill: string; jobs: number }[]
  covered: string[]
  gaps: { skill: string; jobs: number }[]
  coverage_pct: number | null
  analyzed_jobs: number
}

interface TimelineEvent {
  ts: string
  type: string
  detail: string
}

const STATUS_COLORS: Record<string, string> = {
  INTERESTED: '#9ca3af',
  APPLIED: '#3b82f6',
  SCREENING_CALL: '#a855f7',
  TECHNICAL_INTERVIEW: '#6366f1',
  BEHAVIORAL_INTERVIEW: '#8b5cf6',
  ON_SITE_INTERVIEW: '#ec4899',
  OFFER_RECEIVED: '#22c55e',
  NEGOTIATION: '#f97316',
  HIRED: '#10b981',
  REJECTED: '#ef4444',
  WITHDRAWN: '#64748b',
  ON_HOLD: '#f59e0b',
  FOLLOW_UP: '#14b8a6',
}

const STATUS_LABELS: Record<string, string> = {
  INTERESTED: 'Interested',
  APPLIED: 'Applied',
  SCREENING_CALL: 'Screening',
  TECHNICAL_INTERVIEW: 'Technical',
  BEHAVIORAL_INTERVIEW: 'Behavioral',
  ON_SITE_INTERVIEW: 'On-Site',
  OFFER_RECEIVED: 'Offer',
  NEGOTIATION: 'Negotiation',
  HIRED: 'Hired',
  REJECTED: 'Rejected',
  WITHDRAWN: 'Withdrawn',
  ON_HOLD: 'On Hold',
  FOLLOW_UP: 'Follow Up',
}

const VERDICT_COLORS: Record<string, string> = {
  strong_match: '#22c55e',
  likely_match: '#3b82f6',
  weak_match: '#f97316',
}

export default function Analytics() {
  const [overview, setOverview] = useState<OverviewData | null>(null)
  const [skillCoverage, setSkillCoverage] = useState<SkillCoverageData | null>(null)
  const [timeline, setTimeline] = useState<TimelineEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    fetchData()
  }, [])

  const fetchData = async () => {
    try {
      setLoading(true)
      const [overview, skills, timeline] = await Promise.all([
        analyticsApi.getOverview(),
        analyticsApi.getSkillCoverage(),
        analyticsApi.getTimeline(),
      ])
      setOverview(overview)
      setSkillCoverage(skills)
      setTimeline(timeline)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load analytics')
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64" data-testid="loading-spinner">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-6 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-center gap-2">
        <AlertCircle className="w-5 h-5 flex-shrink-0" />
        {error}
      </div>
    )
  }

  // Prepare chart data
  const pipelineData = Object.entries(overview?.applications.by_status || {})
    .map(([status, count]) => ({
      status: STATUS_LABELS[status] || status,
      count,
      color: STATUS_COLORS[status] || '#9ca3af',
    }))
    .sort((a, b) => b.count - a.count)

  const verdictData = Object.entries(overview?.matches.verdicts || {}).map(([verdict, count]) => ({
    verdict: verdict.replace('_', ' '),
    count,
    color: VERDICT_COLORS[verdict] || '#9ca3af',
  }))

  const timelineData = (timeline || []).slice(0, 30).map(t => ({
    date: new Date(t.ts).toLocaleDateString(),
    count: 1,
    detail: t.detail,
    type: t.type,
  }))

  const skillCoverageData = [
    ...(skillCoverage?.covered || []).map(skill => ({
      skill,
      demand: skillCoverage?.job_demand.find(d => d.skill === skill)?.jobs || 0,
      inProfile: true,
    })),
    ...(skillCoverage?.gaps || []).map(g => ({
      skill: g.skill,
      demand: g.jobs,
      inProfile: false,
    })),
  ]
    .sort((a, b) => b.demand - a.demand)
    .slice(0, 15)

  const matches = overview?.matches
  const hasScoreStats = matches && (matches.avg_score !== null || matches.best_score !== null || matches.worst_score !== null)

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Analytics</h1>
        <p className="text-gray-600 mt-1">Insights into your job search performance</p>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-500">Total Applications</p>
                <p className="text-3xl font-bold text-gray-900">{overview?.applications.total ?? 0}</p>
              </div>
              <div className="w-12 h-12 rounded-xl bg-blue-100 flex items-center justify-center">
                <Briefcase className="w-6 h-6 text-blue-600" />
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-500">Response Rate</p>
                <p className="text-3xl font-bold text-gray-900">
                  {overview?.applications.response_rate_pct !== null && overview?.applications.response_rate_pct !== undefined
                    ? `${overview.applications.response_rate_pct.toFixed(1)}%`
                    : '—'}
                </p>
              </div>
              <div className="w-12 h-12 rounded-xl bg-green-100 flex items-center justify-center">
                <TrendingUp className="w-6 h-6 text-green-600" />
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-500">Interview Rate</p>
                <p className="text-3xl font-bold text-gray-900">
                  {overview?.applications.interview_rate_pct !== null && overview?.applications.interview_rate_pct !== undefined
                    ? `${overview.applications.interview_rate_pct.toFixed(1)}%`
                    : '—'}
                </p>
              </div>
              <div className="w-12 h-12 rounded-xl bg-purple-100 flex items-center justify-center">
                <Target className="w-6 h-6 text-purple-600" />
              </div>
            </div>
          </div>
        </div>

        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-500">Avg Match Score</p>
                <p className="text-3xl font-bold text-gray-900">
                  {matches?.avg_score !== null && matches?.avg_score !== undefined ? `${matches.avg_score.toFixed(1)}` : '—'}
                </p>
              </div>
              <div className="w-12 h-12 rounded-xl bg-orange-100 flex items-center justify-center">
                <Users className="w-6 h-6 text-orange-600" />
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Charts Row 1 */}
      <div className="grid lg:grid-cols-2 gap-6">
        {/* Pipeline Funnel */}
        <div className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Application Pipeline</h2>
            <div className="h-64">
              <RechartsResponsiveContainer width="100%" height="100%">
                <RechartsBarChart data={pipelineData} layout="vertical">
                  <RechartsCartesianGrid strokeDasharray="3 3" vertical={false} />
                  <RechartsXAxis type="number" hide={true} />
                  <RechartsYAxis dataKey="status" type="category" width={120} tick={{ fontSize: 12 }} />
                  <RechartsTooltip formatter={(value: number) => [value, 'applications']} />
                  <RechartsBar dataKey="count" radius={[0, 4, 4, 0]}>
                    {pipelineData.map((entry, index) => (
                      <RechartsCell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </RechartsBar>
                </RechartsBarChart>
              </RechartsResponsiveContainer>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {pipelineData.map((entry) => (
                <span key={entry.status} className="badge-secondary" style={{ backgroundColor: entry.color + '20', color: entry.color }}>
                  {entry.status}: {entry.count}
                </span>
              ))}
            </div>
          </div>
        </div>

        {/* Verdict Distribution */}
        <div className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Match Verdicts</h2>
            <div className="h-64 flex items-center justify-center">
              <RechartsResponsiveContainer width="100%" height="100%">
                <RechartsPieChart>
                  <RechartsPie
                    data={verdictData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={100}
                    paddingAngle={2}
                    dataKey="count"
                    nameKey="verdict"
                    label={({ verdict, percent }) => `${verdict} ${((percent || 0) * 100).toFixed(0)}%`}
                    labelLine={false}
                  >
                    {verdictData.map((entry, index) => (
                      <RechartsCell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </RechartsPie>
                  <RechartsTooltip formatter={(value: number) => [value, 'matches']} />
                </RechartsPieChart>
              </RechartsResponsiveContainer>
            </div>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid lg:grid-cols-2 gap-6">
        {/* Skill Coverage */}
        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-gray-900">Skill Coverage</h2>
              {skillCoverage && (
                <div className="text-center">
                  <p className="text-2xl font-bold text-primary-600">
                    {skillCoverage.coverage_pct !== null ? `${skillCoverage.coverage_pct.toFixed(1)}%` : '—'}
                  </p>
                  <p className="text-xs text-gray-500">Profile covers demanded skills</p>
                </div>
              )}
            </div>
            <div className="h-72">
              <RechartsResponsiveContainer width="100%" height="100%">
                <RechartsBarChart data={skillCoverageData} layout="vertical">
                  <RechartsCartesianGrid strokeDasharray="3 3" vertical={false} />
                  <RechartsXAxis type="number" hide={true} />
                  <RechartsYAxis dataKey="skill" type="category" width={120} tick={{ fontSize: 11 }} />
                  <RechartsTooltip formatter={(value: number) => [value, 'job postings']} />
                  <RechartsBar dataKey="demand" radius={[0, 4, 4, 0]}>
                    {skillCoverageData.map((entry, index) => (
                      <RechartsCell key={`cell-${index}`} fill={entry.inProfile ? '#22c55e' : '#ef4444'} />
                    ))}
                  </RechartsBar>
                </RechartsBarChart>
              </RechartsResponsiveContainer>
            </div>
            <div className="mt-4 flex items-center gap-4 text-sm">
              <div className="flex items-center gap-1">
                <span className="w-3 h-3 rounded bg-green-500" />
                <span className="text-gray-600">In your profile</span>
              </div>
              <div className="flex items-center gap-1">
                <span className="w-3 h-3 rounded bg-red-500" />
                <span className="text-gray-600">Missing</span>
              </div>
            </div>
            {skillCoverage && skillCoverage.profile_skills.length > 0 && (
              <div className="mt-4">
                <p className="text-sm font-medium text-gray-900 mb-2">Your Skills</p>
                <div className="flex flex-wrap gap-1">
                  {skillCoverage.profile_skills.map((skill) => (
                    <span key={skill} className="badge-secondary">{skill}</span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Timeline */}
        <div className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Recent Activity</h2>
            <div className="h-72">
              <RechartsResponsiveContainer width="100%" height="100%">
                <RechartsAreaChart data={timelineData}>
                  <RechartsCartesianGrid strokeDasharray="3 3" />
                  <RechartsXAxis dataKey="date" tick={{ fontSize: 11 }} interval="preserveStartEnd" />
                  <RechartsYAxis hide={true} />
                  <RechartsTooltip formatter={(value: number, _name: string, item: any) => [`${value} event`, item?.payload?.type || 'activity']} />
                  <RechartsArea
                    type="monotone"
                    dataKey="count"
                    stroke="#3b82f6"
                    fill="#3b82f6"
                    fillOpacity={0.1}
                    strokeWidth={2}
                  />
                </RechartsAreaChart>
              </RechartsResponsiveContainer>
            </div>
            <div className="mt-4 text-sm text-gray-500">
              {timelineData.length > 0 ? (
                <>
                  {timelineData.length} recent events
                </>
              ) : (
                'No activity data available yet'
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Match Score Stats */}
      {hasScoreStats && matches && (
        <div className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Match Score Stats</h2>
            <div className="grid grid-cols-3 gap-4">
              <div className="text-center p-4 rounded-xl bg-gray-50">
                <p className="text-2xl font-bold text-gray-900">{matches.avg_score !== null ? matches.avg_score.toFixed(1) : '—'}</p>
                <p className="text-sm text-gray-500">Average</p>
              </div>
              <div className="text-center p-4 rounded-xl bg-gray-50">
                <p className="text-2xl font-bold text-gray-900">{matches.best_score !== null ? matches.best_score.toFixed(1) : '—'}</p>
                <p className="text-sm text-gray-500">Highest</p>
              </div>
              <div className="text-center p-4 rounded-xl bg-gray-50">
                <p className="text-2xl font-bold text-gray-900">{matches.worst_score !== null ? matches.worst_score.toFixed(1) : '—'}</p>
                <p className="text-sm text-gray-500">Lowest</p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
