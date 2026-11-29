import { useEffect, useState } from 'react'
import { aiSettingsApi } from '../services/api'
import { CheckCircle, AlertCircle, Sparkles, Eye, EyeOff } from 'lucide-react'

interface Provider {
  name: string
  enabled: boolean
  api_key?: string
  model?: string
  base_url?: string
  models?: string[]
  default_model?: string
  preferred_model?: string
  capabilities?: string[]
  status?: string
}

interface Routing {
  chat?: string
  jd_analysis?: string
  resume_tailoring?: string
  cover_letter?: string
  interview_prep?: string
  career_advice?: string
  document_extraction?: string
}

const TASK_LABELS: Record<string, string> = {
  chat: 'Chat',
  jd_analysis: 'JD Analysis',
  resume_tailoring: 'Resume Tailoring',
  cover_letter: 'Cover Letter',
  interview_prep: 'Interview Prep',
  career_advice: 'Career Advice',
  document_extraction: 'Document Extraction',
}

export default function Settings() {
  const [providers, setProviders] = useState<Provider[]>([])
  const [routing, setRouting] = useState<Routing>({})
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showKey, setShowKey] = useState<Record<string, boolean>>({})

  useEffect(() => {
    fetchSettings()
  }, [])

  const fetchSettings = async () => {
    try {
      setLoading(true)
      const [providersRes, routingRes] = await Promise.all([
        aiSettingsApi.getProviders(),
        aiSettingsApi.getRouting(),
      ])
      // The api client returns response.data already (arrays/objects), not axios responses.
      // Map API response to component's Provider type
      const providers = (providersRes as any[] || []).map((p: any) => {
        const model = p.preferred_model || p.default_model
        return {
          name: p.name,
          enabled: Boolean(p.enabled),
          api_key: undefined, // API doesn't expose API keys
          model: model,
          base_url: undefined,
          models: model ? [model] : [],
          capabilities: p.capabilities || [],
          status: p.status,
        }
      }) as Provider[]
      setProviders(providers)
      setRouting((routingRes as unknown as Routing) || {})
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load settings')
    } finally {
      setLoading(false)
    }
  }

  const handleProviderUpdate = async (providerName: string, data: Partial<Provider>) => {
    setSaving(true)
    setError('')
    try {
      await aiSettingsApi.updateProvider(providerName, data)
      setProviders(prev => prev.map(p => p.name === providerName ? { ...p, ...data } : p))
      setSuccess(`${providerName} settings saved`)
    } catch (err: any) {
      setError(err.response?.data?.detail || `Failed to update ${providerName}`)
    } finally {
      setSaving(false)
    }
  }

  const handleRoutingUpdate = async (newRouting: Record<string, string>) => {
    setSaving(true)
    setError('')
    try {
      await aiSettingsApi.updateRouting(newRouting)
      setRouting(newRouting as Routing)
      setSuccess('Routing updated')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update routing')
    } finally {
      setSaving(false)
    }
  }

  const toggleProvider = (provider: Provider) => {
    handleProviderUpdate(provider.name, { enabled: !provider.enabled })
  }

  const handleKeyChange = (providerName: string, value: string) => {
    handleProviderUpdate(providerName, { api_key: value })
  }

  const handleModelChange = (providerName: string, value: string) => {
    handleProviderUpdate(providerName, { model: value })
  }

  const handleBaseUrlChange = (providerName: string, value: string) => {
    handleProviderUpdate(providerName, { base_url: value })
  }

  const handleRoutingChange = (task: string, provider: string | null) => {
    handleRoutingUpdate({ ...routing, [task]: provider || undefined })
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
        <p className="text-gray-600 mt-1">Configure AI providers and routing</p>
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

      {/* AI Providers */}
      <section className="card">
        <div className="card-body">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
              <Sparkles className="w-5 h-5" />
              AI Providers
            </h2>
          </div>

          <p className="text-sm text-gray-500 mb-6">
            Configure your AI providers. All features work in deterministic mode without any provider configured.
            Add API keys to enable LLM-enhanced responses.
          </p>

          {providers.length === 0 ? (
            <div className="text-center py-8 text-gray-500">
              <Sparkles className="w-12 h-12 mx-auto text-gray-300 mb-3" />
              <p>No providers configured</p>
            </div>
          ) : (
            <div className="space-y-6">
              {providers.map((provider) => (
                <div key={provider.name} className="border border-gray-200 rounded-xl p-6">
                  <div className="flex items-start justify-between mb-4">
                    <div>
                      <h3 className="font-semibold text-gray-900 capitalize">{provider.name}</h3>
                      <p className="text-sm text-gray-500 mt-1">
                        {provider.enabled ? 'Enabled' : 'Disabled'}
                        {provider.model && ` • Model: ${provider.model}`}
                      </p>
                    </div>
                    <label className="relative inline-flex items-center cursor-pointer">
                      <input
                        type="checkbox"
                        checked={provider.enabled}
                        onChange={() => toggleProvider(provider)}
                        className="sr-only peer"
                        disabled={saving}
                      />
                      <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary-600" />
                    </label>
                  </div>

                  {provider.enabled && (
                    <div className="space-y-4">
                      <div>
                        <label className="label">API Key</label>
                        <div className="relative">
                          <input
                            type={showKey[provider.name] ? 'text' : 'password'}
                            value={provider.api_key || ''}
                            onChange={e => handleKeyChange(provider.name, e.target.value)}
                            placeholder="Enter API key"
                            className="input pr-10"
                            disabled={saving}
                          />
                          <button
                            type="button"
                            onClick={() => setShowKey(prev => ({ ...prev, [provider.name]: !prev[provider.name] }))}
                            className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                          >
                            {showKey[provider.name] ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                          </button>
                        </div>
                        <p className="mt-1 text-xs text-gray-500">Stored securely on your local machine only</p>
                      </div>

                      {provider.models && provider.models.length > 0 && (
                        <div>
                          <label className="label">Model</label>
                          <select
                            value={provider.model || provider.models[0]}
                            onChange={e => handleModelChange(provider.name, e.target.value)}
                            className="input"
                            disabled={saving}
                          >
                            {provider.models.map(m => (
                              <option key={m} value={m}>{m}</option>
                            ))}
                          </select>
                        </div>
                      )}

                      {provider.base_url && (
                        <div>
                          <label className="label">Base URL (Optional)</label>
                          <input
                            type="text"
                            value={provider.base_url}
                            onChange={e => handleBaseUrlChange(provider.name, e.target.value)}
                            placeholder="https://api.example.com/v1"
                            className="input"
                            disabled={saving}
                          />
                          <p className="mt-1 text-xs text-gray-500">For custom endpoints (Ollama, local models, etc.)</p>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="mt-6 p-4 rounded-lg bg-gray-50">
            <h4 className="font-medium text-gray-900 mb-2">Supported Providers</h4>
            <div className="flex flex-wrap gap-2 text-sm text-gray-600">
              {['openai', 'anthropic', 'ollama', 'openrouter', 'groq', 'together', 'azure'].map(p => (
                <span key={p} className="badge-outline capitalize">{p}</span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Task Routing */}
      <section className="card">
        <div className="card-body">
          <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Sparkles className="w-5 h-5" />
            Task Routing
          </h2>

          <p className="text-sm text-gray-500 mb-6">
            Assign specific providers to each AI task. Leave empty to use the default provider.
          </p>

          <div className="space-y-4">
            {Object.entries(TASK_LABELS).map(([task, label]) => (
              <div key={task}>
                <label className="label">{label}</label>
                <select
                  value={routing[task as keyof Routing] || ''}
                  onChange={e => handleRoutingChange(task, e.target.value || null)}
                  className="input"
                  disabled={saving}
                >
                  <option value="">Default (auto)</option>
                  {providers.filter(p => p.enabled).map(p => (
                    <option key={p.name} value={p.name}>{p.name} ({p.model || 'default'})</option>
                  ))}
                </select>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Info */}
      <section className="card">
        <div className="card-body">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">About</h2>
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between">
              <dt className="text-gray-500">Version</dt>
              <dd className="font-medium text-gray-900">0.1.0</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Mode</dt>
              <dd className="font-medium text-gray-900">Local-first</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Data Storage</dt>
              <dd className="font-medium text-gray-900">SQLite (local)</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">AI Providers</dt>
              <dd className="font-medium text-gray-900">Optional</dd>
            </div>
          </dl>
        </div>
      </section>
    </div>
  )
}