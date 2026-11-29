import { useEffect, useState } from 'react'
import { profileApi } from '../services/api'
import { Save, Loader2, AlertCircle, CheckCircle } from 'lucide-react'

interface Profile {
  id: number
  email: string
  full_name?: string
  headline?: string
  location?: string
  remote_ok?: boolean
  phone?: string
  linkedin_url?: string
  github_url?: string
  portfolio_url?: string
  years_experience?: number
  desired_roles?: string[]
  desired_locations?: string[]
  skills?: string[]
  salary_min?: number
  salary_max?: number
  currency?: string
  notice_period_weeks?: number
  summary?: string
  work_auth?: string
  created_at: string
  updated_at: string
}

export default function Profile() {
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const [profile, setProfile] = useState<Profile | null>(null)

  // Used in fetchProfile and handleSubmit effects
  void profile

  const [formData, setFormData] = useState({
    full_name: '',
    headline: '',
    location: '',
    remote_ok: false,
    phone: '',
    linkedin_url: '',
    github_url: '',
    portfolio_url: '',
    years_experience: '',
    desired_roles: '',
    desired_locations: '',
    skills: '',
    salary_min: '',
    salary_max: '',
    currency: 'USD',
    notice_period_weeks: '',
    summary: '',
    work_auth: '',
  })

  useEffect(() => {
    const fetchProfile = async () => {
      try {
        setLoading(true)
        const response = await profileApi.getProfile()
        const data = response.data
        setProfile(data)
        if (data) {
          setFormData({
            full_name: data.full_name || '',
            headline: data.headline || '',
            location: data.location || '',
            remote_ok: data.remote_ok || false,
            phone: data.phone || '',
            linkedin_url: data.linkedin_url || '',
            github_url: data.github_url || '',
            portfolio_url: data.portfolio_url || '',
            years_experience: data.years_experience?.toString() || '',
            desired_roles: data.desired_roles?.join(', ') || '',
            desired_locations: data.desired_locations?.join(', ') || '',
            skills: data.skills?.join(', ') || '',
            salary_min: data.salary_min?.toString() || '',
            salary_max: data.salary_max?.toString() || '',
            currency: data.currency || 'USD',
            notice_period_weeks: data.notice_period_weeks?.toString() || '',
            summary: data.summary || '',
            work_auth: data.work_auth || '',
          })
        }
      } catch (err: any) {
        if (err.response?.status !== 404) {
          setError(err.response?.data?.detail || 'Failed to load profile')
        }
      } finally {
        setLoading(false)
      }
    }
    fetchProfile()
  }, [])

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value, type } = e.target
    if (type === 'checkbox') {
      setFormData(prev => ({ ...prev, [name]: (e.target as HTMLInputElement).checked }))
    } else {
      setFormData(prev => ({ ...prev, [name]: value }))
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    setSaving(true)

    try {
      const payload = {
        full_name: formData.full_name || undefined,
        headline: formData.headline || undefined,
        location: formData.location || undefined,
        remote_ok: formData.remote_ok,
        phone: formData.phone || undefined,
        linkedin_url: formData.linkedin_url || undefined,
        github_url: formData.github_url || undefined,
        portfolio_url: formData.portfolio_url || undefined,
        years_experience: formData.years_experience ? parseInt(formData.years_experience) : undefined,
        desired_roles: formData.desired_roles.split(',').map(s => s.trim()).filter(Boolean),
        desired_locations: formData.desired_locations.split(',').map(s => s.trim()).filter(Boolean),
        skills: formData.skills.split(',').map(s => s.trim()).filter(Boolean),
        salary_min: formData.salary_min ? parseInt(formData.salary_min) : undefined,
        salary_max: formData.salary_max ? parseInt(formData.salary_max) : undefined,
        currency: formData.currency,
        notice_period_weeks: formData.notice_period_weeks ? parseInt(formData.notice_period_weeks) : undefined,
        summary: formData.summary || undefined,
        work_auth: formData.work_auth || undefined,
      }

      await profileApi.updateProfile(payload)
      setSuccess('Profile updated successfully')
      // Refresh profile data
      const response = await profileApi.getProfile()
      setProfile(response.data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update profile')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64" data-testid="loading">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Profile</h1>
        <p className="text-gray-600 mt-1">Manage your candidate profile and preferences</p>
      </div>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-center gap-2" role="alert">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          {error}
        </div>
      )}

      {success && (
        <div className="p-4 rounded-lg bg-green-50 border border-green-200 text-green-700 flex items-center gap-2" role="status">
          <CheckCircle className="w-5 h-5 flex-shrink-0" />
          {success}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Basic Info */}
        <section className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Basic Information</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label htmlFor="full_name" className="label">Full Name</label>
                <input
                  id="full_name"
                  name="full_name"
                  type="text"
                  value={formData.full_name}
                  onChange={handleChange}
                  className="input"
                  placeholder="John Doe"
                />
              </div>
              <div>
                <label htmlFor="headline" className="label">Headline</label>
                <input
                  id="headline"
                  name="headline"
                  type="text"
                  value={formData.headline}
                  onChange={handleChange}
                  className="input"
                  placeholder="Senior Software Engineer"
                />
              </div>
              <div>
                <label htmlFor="location" className="label">Location</label>
                <input
                  id="location"
                  name="location"
                  type="text"
                  value={formData.location}
                  onChange={handleChange}
                  className="input"
                  placeholder="San Francisco, CA"
                />
              </div>
              <div>
                <label htmlFor="phone" className="label">Phone</label>
                <input
                  id="phone"
                  name="phone"
                  type="tel"
                  value={formData.phone}
                  onChange={handleChange}
                  className="input"
                  placeholder="+1 (555) 123-4567"
                />
              </div>
              <div className="md:col-span-2">
                <label htmlFor="summary" className="label">Professional Summary</label>
                <textarea
                  id="summary"
                  name="summary"
                  value={formData.summary}
                  onChange={handleChange}
                  rows={4}
                  className="input"
                  placeholder="Brief overview of your experience and career goals..."
                />
              </div>
            </div>
          </div>
        </section>

        {/* Links */}
        <section className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Links</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label htmlFor="linkedin_url" className="label">LinkedIn</label>
                <input
                  id="linkedin_url"
                  name="linkedin_url"
                  type="url"
                  value={formData.linkedin_url}
                  onChange={handleChange}
                  className="input"
                  placeholder="https://linkedin.com/in/..."
                />
              </div>
              <div>
                <label htmlFor="github_url" className="label">GitHub</label>
                <input
                  id="github_url"
                  name="github_url"
                  type="url"
                  value={formData.github_url}
                  onChange={handleChange}
                  className="input"
                  placeholder="https://github.com/..."
                />
              </div>
              <div>
                <label htmlFor="portfolio_url" className="label">Portfolio / Website</label>
                <input
                  id="portfolio_url"
                  name="portfolio_url"
                  type="url"
                  value={formData.portfolio_url}
                  onChange={handleChange}
                  className="input"
                  placeholder="https://yourportfolio.com"
                />
              </div>
            </div>
          </div>
        </section>

        {/* Experience & Preferences */}
        <section className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Experience & Preferences</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label htmlFor="years_experience" className="label">Years of Experience</label>
                <input
                  id="years_experience"
                  name="years_experience"
                  type="number"
                  min="0"
                  max="50"
                  value={formData.years_experience}
                  onChange={handleChange}
                  className="input"
                  placeholder="5"
                />
              </div>
              <div>
                <label htmlFor="work_auth" className="label">Work Authorization</label>
                <input
                  id="work_auth"
                  name="work_auth"
                  type="text"
                  value={formData.work_auth}
                  onChange={handleChange}
                  className="input"
                  placeholder="US Citizen, H1B, Green Card, etc."
                />
              </div>
              <div>
                <label htmlFor="notice_period_weeks" className="label">Notice Period (weeks)</label>
                <input
                  id="notice_period_weeks"
                  name="notice_period_weeks"
                  type="number"
                  min="0"
                  max="52"
                  value={formData.notice_period_weeks}
                  onChange={handleChange}
                  className="input"
                  placeholder="2"
                />
              </div>
              <div>
                <label className="label">Remote OK</label>
                <div className="flex items-center">
                  <input
                    id="remote_ok"
                    name="remote_ok"
                    type="checkbox"
                    checked={formData.remote_ok}
                    onChange={handleChange}
                    className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                  />
                  <label htmlFor="remote_ok" className="ml-2 text-sm text-gray-700">Open to remote positions</label>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Desired Roles & Locations */}
        <section className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Desired Roles & Locations</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label htmlFor="desired_roles" className="label">Desired Roles</label>
                <input
                  id="desired_roles"
                  name="desired_roles"
                  type="text"
                  value={formData.desired_roles}
                  onChange={handleChange}
                  className="input"
                  placeholder="Software Engineer, Backend Engineer, Tech Lead"
                />
                <p className="mt-1 text-xs text-gray-500">Comma-separated</p>
              </div>
              <div>
                <label htmlFor="desired_locations" className="label">Desired Locations</label>
                <input
                  id="desired_locations"
                  name="desired_locations"
                  type="text"
                  value={formData.desired_locations}
                  onChange={handleChange}
                  className="input"
                  placeholder="San Francisco, New York, Remote"
                />
                <p className="mt-1 text-xs text-gray-500">Comma-separated</p>
              </div>
            </div>
          </div>
        </section>

        {/* Skills */}
        <section className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Skills</h2>
            <div>
              <label htmlFor="skills" className="label">Technical Skills</label>
              <textarea
                id="skills"
                name="skills"
                value={formData.skills}
                onChange={handleChange}
                rows={3}
                className="input"
                placeholder="Python, TypeScript, React, PostgreSQL, AWS, Docker, Kubernetes"
              />
              <p className="mt-1 text-xs text-gray-500">Comma-separated. These are used for job matching.</p>
            </div>
          </div>
        </section>

        {/* Salary Expectations */}
        <section className="card">
          <div className="card-body">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Salary Expectations</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label htmlFor="salary_min" className="label">Minimum</label>
                <input
                  id="salary_min"
                  name="salary_min"
                  type="number"
                  min="0"
                  value={formData.salary_min}
                  onChange={handleChange}
                  className="input"
                  placeholder="120000"
                />
              </div>
              <div>
                <label htmlFor="salary_max" className="label">Maximum</label>
                <input
                  id="salary_max"
                  name="salary_max"
                  type="number"
                  min="0"
                  value={formData.salary_max}
                  onChange={handleChange}
                  className="input"
                  placeholder="180000"
                />
              </div>
              <div>
                <label htmlFor="currency" className="label">Currency</label>
                <select
                  id="currency"
                  name="currency"
                  value={formData.currency}
                  onChange={handleChange}
                  className="input"
                >
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                  <option value="CAD">CAD ($)</option>
                  <option value="AUD">AUD ($)</option>
                </select>
              </div>
            </div>
          </div>
        </section>

        {/* Submit */}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={saving}
            className="btn-primary"
          >
            {saving ? (
              <>
                <Loader2 className="animate-spin w-4 h-4 mr-2" />
                Saving...
              </>
            ) : (
              <>
                <Save className="w-4 h-4 mr-2" />
                Save Profile
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  )
}