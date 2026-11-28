import { useCallback, useEffect, useState } from 'react'
import { Activity, Bot, Boxes, CheckCircle2, Clock3, GitBranch, GitPullRequest, Layers3, Plus, ShieldCheck, Sparkles, Trash2, Workflow } from 'lucide-react'
import { api, type User } from './services/api'
import './workspace-pages.css'

type Repository = { id: string; full_name: string; source: string; file_count: number; indexing_status: string; language: string | null; frameworks: string[]; created_at: string }
type Draft = { id: string; repository_id: string; repository_name: string; prompt: string; created_at: string }
type PageProps = { active: string; token: string; user: User; health: string; onNavigate: (page: string) => void }
const draftsKey = (userId: string) => `devpilot_task_drafts_${userId}`

function readDrafts(userId: string): Draft[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(draftsKey(userId)) || '[]')
    return Array.isArray(value) ? value as Draft[] : []
  } catch { return [] }
}

function useRepositories(token: string) {
  const [repositories, setRepositories] = useState<Repository[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const { data } = await api.get<{ items: Repository[] }>('/api/v1/repositories', { headers: { Authorization: `Bearer ${token}` } })
      setRepositories(data.items)
      setError('')
    } catch { setError('Could not load repository data from the API.') }
    finally { setLoading(false) }
  }, [token])
  useEffect(() => { void refresh() }, [refresh])
  return { repositories, loading, error }
}

function OverviewPage({ token, health, onNavigate }: PageProps) {
  const { repositories, loading, error } = useRepositories(token)
  const fileCount = repositories.reduce((total, repository) => total + repository.file_count, 0)
  const languages = new Set(repositories.map(repository => repository.language).filter(Boolean)).size
  const indexed = repositories.filter(repository => repository.indexing_status.startsWith('indexed')).length
  return <div className="content page-content overview-page">
    <div className="welcome-row"><div><p className="eyebrow">ENGINEERING WORKSPACE</p><h1>Workspace overview</h1><p className="muted">A live snapshot of your connected codebases.</p></div><button className="primary" onClick={() => onNavigate('New task')}><Sparkles size={14}/> Prepare a task</button></div>
    {error && <div className="repo-alert" role="alert">{error}</div>}
    <div className="overview-status"><span className={`pulse ${health === 'online' ? 'online' : 'offline'}`}/><b>API {health}</b><span>Repository analysis and GitHub review are available.</span><button onClick={() => onNavigate('Repositories')}>Manage repositories</button></div>
    <div className="metric-grid">
      <article><span className="metric-icon violet"><Boxes size={16}/></span><small>Connected repositories</small><b>{loading ? '—' : repositories.length}</b><span>GitHub and ZIP imports</span></article>
      <article><span className="metric-icon blue"><Layers3 size={16}/></span><small>Source files</small><b>{loading ? '—' : fileCount.toLocaleString()}</b><span>Files in imported codebases</span></article>
      <article><span className="metric-icon green"><CheckCircle2 size={16}/></span><small>Indexed repositories</small><b>{loading ? '—' : indexed}</b><span>Ready for local code search</span></article>
      <article><span className="metric-icon amber"><GitPullRequest size={16}/></span><small>Language families</small><b>{loading ? '—' : languages}</b><span>Primary languages detected</span></article>
    </div>
    <div className="overview-columns"><section className="page-card"><div className="card-heading"><div><h2>Connected codebases</h2><p>Latest imported repositories and indexing state.</p></div><button className="text-button" onClick={() => onNavigate('Repositories')}>View all →</button></div>
      {loading ? <p className="page-muted">Loading repositories…</p> : repositories.length === 0 ? <div className="compact-empty"><GitBranch size={18}/><b>No codebases yet</b><span>Connect GitHub or upload a ZIP to start.</span><button className="secondary" onClick={() => onNavigate('Repositories')}>Connect repository</button></div> : <div className="overview-repository-list">{repositories.slice(0, 5).map(repository => <div className="overview-repository" key={repository.id}><span className="repo-mark">{repository.source === 'github' ? 'GH' : 'ZIP'}</span><div><b>{repository.full_name}</b><small>{repository.language || 'Language not detected'} · {repository.file_count} files</small></div><span className="index-state">{repository.indexing_status}</span></div>)}</div>}
    </section><section className="page-card workflow-card"><div className="card-heading"><div><h2>Development workflow</h2><p>What DevPilot can do today.</p></div><Workflow size={17}/></div><ol><li className="done"><span>1</span><div><b>Connect and analyze</b><small>GitHub / ZIP import, language detection, source parsing</small></div></li><li className="done"><span>2</span><div><b>Search repository code</b><small>Local Qdrant retrieval with token-overlap ranking</small></div></li><li className="partial"><span>3</span><div><b>Review pull requests</b><small>Read-only listing from connected GitHub repositories</small></div></li><li className="later"><span>4</span><div><b>Plan, change, and test code</b><small>Task execution is not enabled yet</small></div></li></ol><button className="text-button" onClick={() => onNavigate('AI agents')}>See agent roadmap →</button></section></div>
  </div>
}

function NewTaskPage({ token, user, onNavigate }: PageProps) {
  const { repositories, loading, error } = useRepositories(token)
  const [repositoryId, setRepositoryId] = useState('')
  const [prompt, setPrompt] = useState('')
  const [saved, setSaved] = useState(false)
  const [storageError, setStorageError] = useState('')
  useEffect(() => { if (!repositoryId && repositories.length) setRepositoryId(repositories[0].id) }, [repositories, repositoryId])
  function saveDraft(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const repository = repositories.find(item => item.id === repositoryId)
    if (!repository) return
    const draft: Draft = { id: crypto.randomUUID(), repository_id: repository.id, repository_name: repository.full_name, prompt: prompt.trim(), created_at: new Date().toISOString() }
    try {
      localStorage.setItem(draftsKey(user.id), JSON.stringify([draft, ...readDrafts(user.id)]))
      setPrompt('')
      setSaved(true)
      setStorageError('')
    } catch { setStorageError('Could not save this draft in browser storage.') }
  }
  return <div className="content page-content task-page">
    <div className="welcome-row"><div><p className="eyebrow">TASK BRIEF</p><h1>Prepare a task</h1><p className="muted">Choose a repository and describe the engineering work you want done.</p></div><span className="phase-chip">Draft mode</span></div>
    <div className="task-layout"><form className="page-card task-form" onSubmit={saveDraft}><label>Repository<select required value={repositoryId} onChange={event => setRepositoryId(event.target.value)} disabled={loading || repositories.length === 0}><option value="">{loading ? 'Loading repositories…' : 'Select a repository'}</option>{repositories.map(repository => <option key={repository.id} value={repository.id}>{repository.full_name}</option>)}</select></label><label>Task description<textarea required minLength={10} maxLength={10000} rows={8} value={prompt} onChange={event => { setPrompt(event.target.value); setSaved(false) }} placeholder="Describe the change, expected behavior, and any constraints…"/></label><div className="task-form-footer"><span>{prompt.length.toLocaleString()} / 10,000</span><button className="primary" type="submit" disabled={!repositoryId || prompt.trim().length < 10}><Plus size={14}/> Save draft</button></div>{saved && <div className="repo-success" role="status">Draft saved in this browser. It has not been sent to an AI agent.</div>}{(error || storageError) && <div className="repo-alert" role="alert">{error || storageError}</div>}</form><aside className="page-card task-guidance"><span className="metric-icon violet"><ShieldCheck size={16}/></span><h2>What happens next</h2><p>Task execution is not enabled in this build. You can keep a local draft and review it later from Task history.</p><div><CheckCircle2 size={14}/><span>Drafts stay in this browser profile.</span></div><div><CheckCircle2 size={14}/><span>No repository files are changed.</span></div><button className="text-button" onClick={() => onNavigate('Task history')}>Open saved drafts →</button></aside></div>
  </div>
}

const agentRoster = [
  { name: 'Orchestrator', role: 'Coordinates the task workflow and approval gates.', icon: Workflow },
  { name: 'Repository analyst', role: 'Maps files, symbols, imports, and repository structure.', icon: Boxes },
  { name: 'Planner & researcher', role: 'Turns a request into a reviewed plan and technical research.', icon: Sparkles },
  { name: 'Coding & test agents', role: 'Propose changes, run tests, diagnose failures, and review diffs.', icon: Bot },
]

function AgentsPage() {
  return <div className="content page-content agents-page"><div className="welcome-row"><div><p className="eyebrow">AGENT OPERATIONS</p><h1>AI agents</h1><p className="muted">The roles planned for DevPilot’s engineering workflow.</p></div><span className="phase-chip muted-chip"><span/> Not running</span></div><div className="agent-summary"><div><Bot size={20}/><b>Agent execution is not active</b><p>This build can analyze repositories and list GitHub pull requests. It does not yet launch autonomous agents or modify repository files.</p></div><span>Phase 3+</span></div><div className="agent-grid">{agentRoster.map(({ name, role, icon: Icon }, index) => <article className="page-card agent-card" key={name}><div className="agent-card-top"><span className="metric-icon violet"><Icon size={16}/></span><span className="agent-number">0{index + 1}</span></div><h2>{name}</h2><p>{role}</p><div className="agent-state"><span/> Planned · not active</div></article>)}</div><section className="page-card agent-next"><h2>Next workflow milestone</h2><p>Persist a task plan, request human approval, then dispatch bounded agent steps with visible progress and audit events.</p><div><span>Plan approval</span><span>Agent event stream</span><span>Usage limits</span></div></section></div>
}

function TaskHistoryPage({ user }: { user: User }) {
  const [drafts, setDrafts] = useState<Draft[]>(() => readDrafts(user.id))
  function remove(id: string) {
    const next = drafts.filter(draft => draft.id !== id)
    setDrafts(next)
    localStorage.setItem(draftsKey(user.id), JSON.stringify(next))
  }
  return <div className="content page-content history-page"><div className="welcome-row"><div><p className="eyebrow">WORK LOG</p><h1>Task history</h1><p className="muted">Saved briefs and completed engineering runs.</p></div><span className="phase-chip">{drafts.length} saved draft{drafts.length === 1 ? '' : 's'}</span></div><section className="page-card history-section"><div className="card-heading"><div><h2>Saved drafts</h2><p>Drafts are local to this browser and have not been executed.</p></div><Clock3 size={16}/></div>{drafts.length === 0 ? <div className="compact-empty"><Activity size={18}/><b>No saved drafts</b><span>Task runs will appear here after the task engine is available.</span></div> : <div className="draft-list">{drafts.map(draft => <article className="draft-item" key={draft.id}><span className="draft-mark"><Sparkles size={14}/></span><div><b>{draft.repository_name}</b><p>{draft.prompt}</p><small>Draft · {new Date(draft.created_at).toLocaleString()}</small></div><button className="icon-button" onClick={() => remove(draft.id)} aria-label="Delete saved draft"><Trash2 size={14}/></button></article>)}</div>}</section><div className="history-note"><Activity size={15}/><span>Executed task history is not available yet. These entries are drafts only.</span></div></div>
}

function SettingsPage({ token, user, health }: PageProps) {
  const { repositories, loading, error } = useRepositories(token)
  const githubCount = repositories.filter(repository => repository.source === 'github').length
  return <div className="content page-content settings-page"><div className="welcome-row"><div><p className="eyebrow">WORKSPACE PREFERENCES</p><h1>Settings</h1><p className="muted">Account identity, connected services, and current runtime status.</p></div></div><div className="settings-grid"><section className="page-card settings-card"><div className="card-heading"><div><h2>Account</h2><p>Your signed-in DevPilot identity.</p></div><ShieldCheck size={16}/></div><div className="account-detail"><span className="profile-avatar">{(user.full_name || user.email).slice(0, 1).toUpperCase()}</span><div><b>{user.full_name}</b><small>{user.email}</small></div></div><div className="settings-row"><span>Account status</span><b>{user.is_active ? 'Active' : 'Inactive'}</b></div><div className="settings-row"><span>Member since</span><b>{new Date(user.created_at).toLocaleDateString()}</b></div></section><section className="page-card settings-card"><div className="card-heading"><div><h2>Connected services</h2><p>Services currently visible to this workspace.</p></div><Activity size={16}/></div><div className="settings-row"><span>DevPilot API</span><b className={`service-pill ${health}`}>{health}</b></div><div className="settings-row"><span>GitHub repositories</span><b>{loading ? '…' : githubCount}</b></div><div className="settings-row"><span>Repository analysis</span><b>{loading ? '…' : repositories.length} codebases</b></div>{error && <div className="repo-alert" role="alert">{error}</div>}<p className="settings-help">GitHub access is stored encrypted by the backend. Provider keys and execution limits are server-managed; this page does not expose secret values.</p></section></div><section className="page-card settings-capabilities"><div className="card-heading"><div><h2>Feature availability</h2><p>Current phase status, so settings don’t imply unfinished capabilities are active.</p></div></div><div><span className="available">Available</span><p>Repository import, structural analysis, local code search, read-only pull request listing.</p></div><div><span className="planned">Planned</span><p>AI task execution, sandbox controls, GitHub Actions diagnostics, and usage analytics.</p></div></section></div>
}

function HelpPage({ health, onNavigate }: PageProps) {
  return <div className="content page-content help-page"><div className="welcome-row"><div><p className="eyebrow">GUIDES & SUPPORT</p><h1>Help and support</h1><p className="muted">How to use the connected repository features in this build.</p></div><span className={`service-pill ${health}`}>API {health}</span></div><div className="help-grid"><section className="page-card"><div className="card-heading"><div><h2>Get started</h2><p>Connect code before you create a task brief.</p></div></div><ol className="help-steps"><li><span>01</span><div><b>Import a repository</b><p>Use a GitHub URL or upload a ZIP from the Repositories page.</p></div></li><li><span>02</span><div><b>Review analysis</b><p>Expand a repository card to see parsed symbols, imports, and local code search.</p></div></li><li><span>03</span><div><b>Review pull requests</b><p>Open Pull requests to list current GitHub PRs for connected GitHub repositories.</p></div></li></ol><button className="primary" onClick={() => onNavigate('Repositories')}>Open repositories</button></section><section className="page-card"><div className="card-heading"><div><h2>Common questions</h2><p>Current behavior and limits.</p></div></div><div className="help-faq"><b>Why is my pull request missing?</b><p>Confirm the repository was added from GitHub, refresh the Pull requests page, and check that a private repository token can read pull requests.</p></div><div className="help-faq"><b>Can DevPilot change my code yet?</b><p>No. Task drafts are saved locally only. Agent execution, code changes, and sandbox testing are not enabled in this build.</p></div><div className="help-faq"><b>Do GitHub Actions failures show here?</b><p>Not yet. Actions status and failure reporting are planned but are not integrated.</p></div><button className="text-button" onClick={() => onNavigate('Settings')}>View service and feature status →</button></section></div></div>
}

export function WorkspaceSection(props: PageProps) {
  switch (props.active) {
    case 'New task': return <NewTaskPage {...props}/>
    case 'AI agents': return <AgentsPage/>
    case 'Task history': return <TaskHistoryPage user={props.user}/>
    case 'Settings': return <SettingsPage {...props}/>
    case 'Help & support': return <HelpPage {...props}/>
    default: return <OverviewPage {...props}/>
  }
}
