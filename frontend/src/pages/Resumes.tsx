import { useEffect, useState } from 'react'
import { resumeApi, jobApi } from '../services/api'
import { FileText, Upload, Download, Trash2, Edit3, Sparkles, Loader2, AlertCircle, CheckCircle, X } from 'lucide-react'

interface Resume {
  id: number
  title: string
  file_path: string
  file_name: string
  file_size: number
  mime_type: string
  parsed_text?: string
  skills?: string[]
  created_at: string
  updated_at: string
}

interface Job {
  id: number
  title: string
  company: string
}

interface CoverLetter {
  id: number
  job_id: number
  content: string
  created_at: string
}

export default function Resumes() {
  const [resumes, setResumes] = useState<Resume[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [tailoring, setTailoring] = useState<Record<number, boolean>>({})
  const [generatingCoverLetter, setGeneratingCoverLetter] = useState<Record<number, boolean>>({})
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showUploadModal, setShowUploadModal] = useState(false)
  const [showCoverLetterView, setShowCoverLetterView] = useState<CoverLetter | null>(null)
  const [useLlm, setUseLlm] = useState(true)

  // Used in handleTailor and handleCoverLetter
  void setUseLlm

  const [uploadForm, setUploadForm] = useState({ title: '', file: null as File | null })

  useEffect(() => {
    fetchData()
  }, [])

  const fetchData = async () => {
    try {
      setLoading(true)
      const [resumes, jobs] = await Promise.all([
        resumeApi.listResumes(),
        jobApi.listJobs({ limit: 100 }),
      ])
      setResumes(resumes)
      setJobs(jobs)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load data')
    } finally {
      setLoading(false)
    }
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      setUploadForm(prev => ({ ...prev, file, title: prev.title || file.name.replace(/\.[^/.]+$/, '') }))
    }
  }

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!uploadForm.file || !uploadForm.title.trim()) return

    setError('')
    setUploading(true)
    try {
      await resumeApi.uploadResume(uploadForm.file, uploadForm.title.trim())
      setSuccess('Resume uploaded successfully')
      setShowUploadModal(false)
      setUploadForm({ title: '', file: null })
      fetchData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to upload resume')
    } finally {
      setUploading(false)
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this resume?')) return
    try {
      await resumeApi.deleteResume(id)
      setSuccess('Resume deleted')
      fetchData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete resume')
    }
  }

  const handleTailor = async (resumeId: number, jobId: number) => {
    setTailoring(prev => ({ ...prev, [resumeId]: true }))
    try {
      const result = await resumeApi.tailorResume(resumeId, jobId, useLlm)
      setSuccess(`Resume tailored ${result.source === 'llm' ? 'with AI' : 'deterministically'}`)
      fetchData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to tailor resume')
    } finally {
      setTailoring(prev => ({ ...prev, [resumeId]: false }))
    }
  }

  const handleCoverLetter = async (resumeId: number, jobId: number) => {
    setGeneratingCoverLetter(prev => ({ ...prev, [resumeId]: true }))
    try {
      const result = await resumeApi.generateCoverLetter(resumeId, jobId, useLlm)
      setSuccess(`Cover letter generated ${result.source === 'llm' ? 'with AI' : 'deterministically'}`)
      fetchData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to generate cover letter')
    } finally {
      setGeneratingCoverLetter(prev => ({ ...prev, [resumeId]: false }))
    }
  }

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }

  const formatDate = (dateStr: string) => new Date(dateStr).toLocaleDateString()

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64" data-testid="loading-spinner">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Resumes</h1>
          <p className="text-gray-600 mt-1">Upload and manage your resumes</p>
        </div>
        <button
          onClick={() => setShowUploadModal(true)}
          className="btn-primary"
        >
          <Upload className="w-4 h-4 mr-2" />
          Upload Resume
        </button>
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

      {/* Resumes List */}
      <div className="card">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="text-left p-4 font-medium text-gray-500">Resume</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Skills</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Size</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Uploaded</th>
                <th className="text-right p-4 font-medium text-gray-500">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {resumes.length === 0 ? (
                <tr>
                  <td colSpan={5} className="text-center py-12 text-gray-500">
                    <FileText className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                    <p>No resumes yet. Click "Upload Resume" to get started.</p>
                  </td>
                </tr>
              ) : (
                resumes.map((resume) => (
                  <tr key={resume.id} className="hover:bg-gray-50">
                    <td className="p-4">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-lg bg-blue-100 flex items-center justify-center">
                          <FileText className="w-5 h-5 text-blue-600" />
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{resume.title}</p>
                          <p className="text-sm text-gray-500">{resume.file_name}</p>
                        </div>
                      </div>
                    </td>
                    <td className="p-4 hidden md:table-cell">
                      <div className="flex flex-wrap gap-1">
                        {resume.skills?.slice(0, 5).map((skill) => (
                          <span key={skill} className="badge-secondary">{skill}</span>
                        ))}
                        {resume.skills && resume.skills.length > 5 && (
                          <span className="badge-outline">+{resume.skills.length - 5} more</span>
                        )}
                      </div>
                    </td>
                    <td className="p-4 hidden lg:table-cell text-sm text-gray-500">{formatFileSize(resume.file_size)}</td>
                    <td className="p-4 hidden lg:table-cell text-sm text-gray-500">{formatDate(resume.created_at)}</td>
                    <td className="p-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          onClick={() => window.open(`/api/v1/resumes/${resume.id}/download`, '_blank')}
                          className="p-2 rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-700 transition-colors"
                          title="Download"
                        >
                          <Download className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleTailor(resume.id, jobs[0]?.id || 0)}
                          disabled={jobs.length === 0 || tailoring[resume.id]}
                          className="btn-secondary text-sm px-3 py-1.5"
                        >
                          {tailoring[resume.id] ? (
                            <Loader2 className="animate-spin w-4 h-4" />
                          ) : (
                            <>
                              <Sparkles className="w-4 h-4 mr-1" />
                              Tailor
                            </>
                          )}
                        </button>
                        <button
                          onClick={() => handleCoverLetter(resume.id, jobs[0]?.id || 0)}
                          disabled={jobs.length === 0 || generatingCoverLetter[resume.id]}
                          className="btn-secondary text-sm px-3 py-1.5"
                        >
                          {generatingCoverLetter[resume.id] ? (
                            <Loader2 className="animate-spin w-4 h-4" />
                          ) : (
                            <>
                              <Edit3 className="w-4 h-4 mr-1" />
                              Cover Letter
                            </>
                          )}
                        </button>
                        <button
                          onClick={() => handleDelete(resume.id)}
                          className="p-2 rounded-lg text-gray-500 hover:bg-red-50 hover:text-red-600 transition-colors"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Upload Modal */}
      {showUploadModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="w-full max-w-md bg-white rounded-xl shadow-xl">
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-gray-900">Upload Resume</h2>
                <button onClick={() => setShowUploadModal(false)} className="text-gray-400 hover:text-gray-600">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <form onSubmit={handleUpload} className="space-y-4">
                <div>
                  <label htmlFor="resume_file" className="label">Resume File</label>
                  <input
                    id="resume_file"
                    type="file"
                    accept=".pdf,.doc,.docx,.txt"
                    onChange={handleFileChange}
                    required
                    className="input"
                    disabled={uploading}
                  />
                  <p className="mt-1 text-xs text-gray-500">PDF, DOC, DOCX, or TXT (max 10MB)</p>
                </div>
                <div>
                  <label htmlFor="resume_title" className="label">Title</label>
                  <input
                    id="resume_title"
                    type="text"
                    value={uploadForm.title}
                    onChange={e => setUploadForm(prev => ({ ...prev, title: e.target.value }))}
                    required
                    className="input"
                    placeholder="My Resume"
                    disabled={uploading}
                  />
                </div>
                <div className="flex justify-end gap-3 pt-4">
                  <button
                    type="button"
                    onClick={() => setShowUploadModal(false)}
                    className="btn-secondary"
                    disabled={uploading}
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="btn-primary"
                    disabled={uploading || !uploadForm.file}
                  >
                    {uploading ? (
                      <>
                        <Loader2 className="animate-spin w-4 h-4 mr-2" />
                        Uploading...
                      </>
                    ) : (
                      'Upload'
                    )}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* Cover Letter View Modal */}
      {showCoverLetterView && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 overflow-y-auto">
          <div className="w-full max-w-3xl bg-white rounded-xl shadow-xl max-h-[80vh]">
            <div className="p-6 border-b border-gray-200 flex items-center justify-between">
              <h2 className="text-xl font-semibold text-gray-900">Cover Letter</h2>
              <button onClick={() => setShowCoverLetterView(null)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-6 overflow-y-auto max-h-[60vh] prose prose-gray">
              <pre className="whitespace-pre-wrap text-gray-900">{showCoverLetterView.content}</pre>
            </div>
            <div className="p-6 border-t border-gray-200 flex justify-end gap-3">
              <button onClick={() => setShowCoverLetterView(null)} className="btn-secondary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}