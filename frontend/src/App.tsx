import { useEffect, useState } from 'react'
import axios from 'axios'
import { Activity, Bot, Boxes, ChevronDown, CircleHelp, GitBranch, GitPullRequest, LayoutDashboard, Search, Settings2, ShieldCheck, Sparkles } from 'lucide-react'
import { api, currentUser, login, logout, register, type User } from './services/api'
import { RepositoryAnalysisPanel } from './RepositoryAnalysis'
import { PullRequestsPage } from './PullRequests'
import { WorkspaceSection } from './WorkspacePages'

const links = [
  { name: 'Overview', icon: LayoutDashboard }, { name: 'New task', icon: Sparkles },
  { name: 'Repositories', icon: Boxes }, { name: 'AI agents', icon: Bot },
  { name: 'Task history', icon: Activity }, { name: 'Pull requests', icon: GitPullRequest },
]

function SignIn({ onAuthenticated }: { onAuthenticated: (token: string, user: User) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('')
    const form = new FormData(event.currentTarget)
    const email = String(form.get('email') ?? '')
    const password = String(form.get('password') ?? '')
    try {
      const result = mode === 'login' ? await login(email, password) : await register(email, String(form.get('name') ?? ''), password)
      onAuthenticated(result.access_token, result.user)
    } catch (cause) {
      if (axios.isAxiosError(cause)) setError(cause.response?.data?.detail ?? 'Could not reach the DevPilot API. Check that the backend is running.')
      else setError('Something went wrong. Please try again.')
    } finally { setBusy(false) }
  }
  return <div className="auth-page"><div className="auth-orb orb-one"/><div className="auth-orb orb-two"/><div className="auth-brand"><span className="mark"><Sparkles size={18}/></span><span>devpilot<span className="lavender">.ai</span></span></div><div className="auth-layout"><div className="auth-copy"><div className="live-label"><span/> ENGINEERING WORKSPACE</div><h1>Engineering<br/>starts <em>here.</em></h1><p>Move from a plain-language task to reviewed, tested code with an AI engineering workflow that keeps you in control.</p><div className="auth-points"><div><ShieldCheck size={17}/><span>Human approval at every important step</span></div><div><GitBranch size={17}/><span>Built around your real repositories</span></div><div><Bot size={17}/><span>Agent workflows with clear, auditable history</span></div></div></div><form className="auth-card" onSubmit={submit}><div className="card-icon"><Sparkles size={17}/></div><h2>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h2><p className="auth-sub">{mode === 'login' ? 'Sign in to continue to your workspace.' : 'Start building with your AI engineering team.'}</p>{mode === 'register' && <label>Your name<input name="name" autoComplete="name" required minLength={1} maxLength={120} placeholder="Ada Lovelace"/></label>}<label>Email address<input name="email" type="email" autoComplete="email" required placeholder="you@company.com"/></label><label>Password<input name="password" type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} minLength={mode === 'login' ? 1 : 12} maxLength={128} required placeholder={mode === 'login' ? 'Enter your password' : 'At least 12 characters'}/></label>{error && <div className="form-error" role="alert">{error}</div>}<button className="submit" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}<span>→</span></button><div className="auth-switch">{mode === 'login' ? 'New to DevPilot?' : 'Already have an account?'} <button type="button" onClick={()=>{setMode(mode === 'login' ? 'register' : 'login');setError('')}}>{mode === 'login' ? 'Create account' : 'Sign in'}</button></div><div className="auth-secure"><ShieldCheck size={13}/> Protected with secure, server-side authentication</div></form></div><div className="auth-footer"><span>DEVpilot AI · PRIVATE ENGINEERING WORKSPACE</span><span>Thoughtful engineering, with you in control.</span></div></div>
}

type RepositoryItem = {
  id: string; full_name: string; description: string | null; source: string; default_branch: string
  language: string | null; languages: Record<string, number>; frameworks: string[]
  indexing_status: string; file_count: number; github_html_url: string | null; created_at: string
}

function RepositoryWorkspace({ token, user, onBack, onNavigate }: { token: string; user: User; onBack: () => void; onNavigate: (page: string) => void }) {
  const [items, setItems] = useState<RepositoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const headers = { Authorization: `Bearer ${token}` }
  async function refresh() {
    setLoading(true)
    try { const { data } = await api.get<{ items: RepositoryItem[] }>('/api/v1/repositories', { headers }); setItems(data.items); setError('') }
    catch { setError('Could not load repositories. Check that the API is online.') }
    finally { setLoading(false) }
  }
  useEffect(() => { void refresh() }, [])
  async function importGitHub(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    const form = event.currentTarget
    const data = new FormData(form)
    const url = String(data.get('url') ?? '')
    const access_token = String(data.get('access_token') ?? '').trim()
    try {
      await api.post('/api/v1/repositories/github', { url, ...(access_token ? { access_token } : {}) }, { headers })
      form.reset(); setNotice('Repository imported and analyzed.'); await refresh()
    } catch (cause) { setError(axios.isAxiosError(cause) ? cause.response?.data?.detail ?? 'GitHub import failed.' : 'GitHub import failed.') }
    finally { setBusy(false) }
  }
  async function uploadZip(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file) return
    setBusy(true); setError(''); setNotice('')
    const data = new FormData(); data.append('archive', file)
    try { await api.post('/api/v1/repositories/upload', data, { headers }); setNotice('ZIP archive imported and analyzed.'); await refresh() }
    catch (cause) { setError(axios.isAxiosError(cause) ? cause.response?.data?.detail ?? 'ZIP import failed.' : 'ZIP import failed.') }
    finally { setBusy(false); event.target.value = '' }
  }
  async function remove(item: RepositoryItem) {
    if (!window.confirm(`Remove ${item.full_name} and its stored source files?`)) return
    try { await api.delete(`/api/v1/repositories/${item.id}`, { headers }); await refresh() }
    catch { setError('Could not remove this repository.') }
  }
  return <div className="app-shell"><aside className="sidebar"><div className="brand"><span className="mark"><Sparkles size={17}/></span><span>devpilot<span className="lavender">.ai</span></span></div><button className="repo-switch" onClick={onBack}><span className="repo-mark">D</span><span><b>Workspace</b><small>All repositories</small></span><ChevronDown size={14}/></button><p className="nav-label">WORKSPACE</p><nav>{links.map(({name,icon:Icon})=><button key={name} onClick={name==='Repositories'?()=>{}:()=>onNavigate(name)} className={`nav-link ${name==='Repositories'?'selected':''}`}><Icon size={16}/><span>{name}</span>{name==='New task'&&<i/>}</button>)}</nav><div className="side-bottom"><div className="setup-card"><span className="setup-icon"><Sparkles size={15}/></span><b>Repository insights</b><p>Source files stay in your configured workspace storage.</p></div><button className="profile-row" onClick={onBack}><span className="profile-avatar">{(user.full_name || user.email).slice(0,1).toUpperCase()}</span><span className="profile-label"><b>{user.full_name || user.email}</b><small>{user.email}</small></span></button></div></aside><main className="main"><header className="topbar"><div className="crumb">Workspace <span>/</span> <b>Repositories</b></div><div className="top-right"><span className="health health-online"><i/>API online</span><span className="mini-avatar">{(user.full_name || user.email).slice(0,1).toUpperCase()}</span></div></header><section className="content"><div className="welcome-row"><div><p className="eyebrow">CODEBASE MANAGEMENT</p><h1>Repositories</h1><p className="muted">Import source code for analysis and engineering tasks.</p></div><button className="primary" onClick={refresh}><Activity size={14}/> Refresh</button></div>{error&&<div className="repo-alert" role="alert">{error}</div>}{notice&&<div className="repo-success" role="status">{notice}</div>}<div className="repo-import-grid"><form className="repo-form" onSubmit={importGitHub}><div className="form-heading"><span className="empty-symbol"><GitBranch size={17}/></span><div><h2>Import from GitHub</h2><p>Public repositories work without a token. Private repositories need a GitHub token with read access.</p></div></div><label>Repository URL<input name="url" type="url" required placeholder="https://github.com/owner/repository" pattern="https://github\.com/[^/]+/[^/]+/?" /></label><label>GitHub token <span className="optional">optional · encrypted at rest</span><input name="access_token" type="password" autoComplete="off" placeholder="ghp_…" /></label><button className="primary" disabled={busy}>{busy?'Importing…':'Import repository'} <span>→</span></button></form><div className="repo-form upload-card"><div className="form-heading"><span className="empty-symbol"><Boxes size={17}/></span><div><h2>Upload a ZIP</h2><p>Import a source archive up to 25 MB. Unsafe paths and symlinks are rejected.</p></div></div><label className="file-picker">Choose ZIP archive<input type="file" accept=".zip,application/zip" disabled={busy} onChange={uploadZip}/></label><p className="small-note">Source files are stored privately and are not executed during import.</p></div></div><div className="section-row repo-list-heading"><div><h2>Connected repositories <span className="count-pill">{items.length}</span></h2><p>Languages and frameworks are detected from the imported source tree.</p></div></div>{loading?<div className="repo-loading">Loading repository records…</div>:items.length===0?<div className="empty-state"><div className="empty-symbol"><GitBranch size={20}/></div><h3>No repositories connected</h3><p>Import a GitHub repository or upload a ZIP archive to start.</p></div>:<div className="repo-list">{items.map(item=><article className="repo-item" key={item.id}><div className="repo-item-top"><span className="repo-mark">{item.source==='github'?'GH':'ZIP'}</span><div className="repo-name"><h3>{item.full_name}</h3><p>{item.description||'No repository description provided.'}</p></div><button className="remove-repo" onClick={()=>void remove(item)} aria-label={`Remove ${item.full_name}`}>Remove</button></div><div className="repo-meta"><span><i className="green-dot"/>{item.indexing_status}</span><span><GitBranch size={12}/>{item.default_branch}</span><span>{item.file_count.toLocaleString()} files</span>{item.language&&<span>{item.language}</span>}{item.frameworks.map(framework=><span key={framework}>{framework}</span>)}{item.github_html_url&&<a href={item.github_html_url} target="_blank" rel="noreferrer">View on GitHub ↗</a>}</div><RepositoryAnalysisPanel token={token} repositoryId={item.id}/></article>)}</div>}</section></main></div>
}

function Workspace({ user, token, onSignOut }: { user: User; token: string; onSignOut: () => void }) {
  const [active, setActive] = useState('Overview')
  const [health, setHealth] = useState<'checking'|'online'|'offline'>('checking')
  useEffect(() => { api.get('/health').then(()=>setHealth('online')).catch(()=>setHealth('offline')) }, [])
  async function signOut() { try { await logout(token) } catch { /* local sign-out still works when the API is offline */ } onSignOut() }
  if (active === 'Repositories') return <RepositoryWorkspace token={token} user={user} onBack={()=>setActive('Overview')} onNavigate={setActive}/>
  if (active === 'Pull requests') return <PullRequestsPage token={token} onBack={()=>setActive('Overview')}/>
  return <div className="app-shell"><aside className="sidebar"><div className="brand"><span className="mark"><Sparkles size={17}/></span><span>devpilot<span className="lavender">.ai</span></span></div><button className="repo-switch"><span className="repo-mark">D</span><span><b>Workspace</b><small>All repositories</small></span><ChevronDown size={14}/></button><p className="nav-label">WORKSPACE</p><nav>{links.map(({name,icon:Icon})=><button key={name} onClick={()=>setActive(name)} className={`nav-link ${active===name?'selected':''}`}><Icon size={16}/><span>{name}</span>{name==='New task'&&<i/>}</button>)}</nav><div className="side-bottom"><div className="setup-card"><span className="setup-icon"><Sparkles size={15}/></span><b>Your AI workspace</b><p>Connect a repository to begin your engineering workflow.</p><button onClick={()=>setActive('Repositories')}>Connect repository <span>↗</span></button></div><button className={`nav-link ${active==='Settings'?'selected':''}`} onClick={()=>setActive('Settings')}><Settings2 size={16}/><span>Settings</span></button><button className={`nav-link ${active==='Help & support'?'selected':''}`} onClick={()=>setActive('Help & support')}><CircleHelp size={16}/><span>Help & support</span></button><button className="profile-row" onClick={signOut}><span className="profile-avatar">{(user.full_name || user.email).slice(0,1).toUpperCase()}</span><span className="profile-label"><b>{user.full_name || user.email}</b><small>{user.email}</small></span><span className="signout">↗</span></button></div></aside><main className="main"><header className="topbar"><div className="crumb">Workspace <span>/</span> <b>{active}</b></div><div className="top-right"><button className="search"><Search size={14}/><span>Search workspace</span><kbd>⌘ K</kbd></button><span className={`health health-${health}`} title={`API ${health}`}><i/>{health==='online'?'API online':health==='offline'?'API offline':'Checking API'}</span><span className="mini-avatar">{(user.full_name || user.email).slice(0,1).toUpperCase()}</span></div></header><WorkspaceSection active={active} token={token} user={user} health={health} onNavigate={setActive}/></main></div>
}

export default function App() {
  const [auth, setAuth] = useState<{token:string;user:User}|null>(null)
  const [checking, setChecking] = useState(true)
  useEffect(()=>{const token=sessionStorage.getItem('devpilot_token');if(!token){setChecking(false);return}currentUser(token).then(user=>setAuth({token,user})).catch(()=>sessionStorage.removeItem('devpilot_token')).finally(()=>setChecking(false))},[])
  function authenticated(token:string,user:User){sessionStorage.setItem('devpilot_token',token);setAuth({token,user})}
  function signedOut(){sessionStorage.removeItem('devpilot_token');setAuth(null)}
  if(checking)return <div className="loading-screen"><span className="mark"><Sparkles size={18}/></span><span>Opening your workspace…</span></div>
  return auth ? <Workspace user={auth.user} token={auth.token} onSignOut={signedOut}/> : <SignIn onAuthenticated={authenticated}/>
}




