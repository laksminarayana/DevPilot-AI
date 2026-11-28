import { useCallback, useEffect, useState } from 'react'
import axios from 'axios'
import { ArrowUpRight, GitBranch, GitPullRequest, RefreshCw } from 'lucide-react'
import { api } from './services/api'
import './pull-requests.css'

type Repository = { id: string; full_name: string; source: string; github_html_url: string | null }
type PullRequest = {
  number: number; title: string; state: string; merged: boolean; draft: boolean; author: string
  head_branch: string; base_branch: string; url: string; created_at: string; updated_at: string
}
type RepositoryPullRequests = { repository: Repository; items: PullRequest[]; error: string }

export function PullRequestsPage({ token, onBack }: { token: string; onBack: () => void }) {
  const [repositories, setRepositories] = useState<RepositoryPullRequests[]>([])
  const [loading, setLoading] = useState(true)
  const [pageError, setPageError] = useState('')

  const refresh = useCallback(async () => {
    setLoading(true)
    setPageError('')
    const headers = { Authorization: `Bearer ${token}` }
    try {
      const { data } = await api.get<{ items: Repository[] }>('/api/v1/repositories', { headers })
      const connected = data.items.filter(repository => repository.source === 'github')
      const results = await Promise.all(connected.map(async repository => {
        try {
          const response = await api.get<PullRequest[]>(`/api/v1/repositories/${repository.id}/pull-requests`, { headers })
          return { repository, items: response.data, error: '' }
        } catch (cause) {
          const message = axios.isAxiosError(cause)
            ? cause.response?.data?.detail ?? 'Could not load pull requests from GitHub.'
            : 'Could not load pull requests from GitHub.'
          return { repository, items: [], error: message }
        }
      }))
      setRepositories(results)
    } catch {
      setPageError('Could not load connected repositories. Check that the API is online.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => { void refresh() }, [refresh])

  return <div className="app-shell pull-request-page">
    <main className="main">
      <header className="topbar"><div className="crumb">Workspace <span>/</span> <b>Pull requests</b></div><button className="text-button" onClick={onBack}>Back to workspace</button></header>
      <section className="content">
        <div className="welcome-row"><div><p className="eyebrow">GITHUB REVIEW</p><h1>Pull requests</h1><p className="muted">Recent pull requests from your connected GitHub repositories.</p></div><button className="primary" onClick={() => void refresh()} disabled={loading}><RefreshCw size={14}/>{loading ? 'Loading…' : 'Refresh'}</button></div>
        {pageError && <div className="repo-alert" role="alert">{pageError}</div>}
        {loading ? <div className="repo-loading">Loading pull requests from GitHub…</div> : repositories.length === 0 ? <div className="empty-state"><div className="empty-symbol"><GitPullRequest size={20}/></div><h3>No GitHub repositories connected</h3><p>Connect the repository that contains your pull request, then refresh this page.</p></div> : <div className="pull-request-repositories">
          {repositories.map(({ repository, items, error }) => <section className="pull-request-repository" key={repository.id}>
            <div className="section-row"><div><h2><GitBranch size={14}/>{repository.full_name}</h2><p>{items.length} pull request{items.length === 1 ? '' : 's'}</p></div>{repository.github_html_url && <a className="text-button" href={repository.github_html_url} target="_blank" rel="noreferrer">Open repository <ArrowUpRight size={13}/></a>}</div>
            {error ? <div className="repo-alert" role="alert">{error}</div> : items.length === 0 ? <p className="pull-request-empty">No pull requests found for this repository.</p> : <div className="pull-request-list">{items.map(item => <article className="pull-request-item" key={item.number}>
              <span className={`pull-request-state ${item.merged ? 'merged' : item.state}`}>{item.merged ? 'Merged' : item.state}{item.draft ? ' · Draft' : ''}</span>
              <div className="pull-request-details"><a href={item.url} target="_blank" rel="noreferrer"><b>#{item.number} {item.title}</b><ArrowUpRight size={12}/></a><p>{item.head_branch} → {item.base_branch} · opened by {item.author} · updated {new Date(item.updated_at).toLocaleDateString()}</p></div>
            </article>)}</div>}
          </section>)}
        </div>}
      </section>
    </main>
  </div>
}
