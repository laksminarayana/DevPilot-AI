import { useState } from 'react'
import axios from 'axios'
import { api } from './services/api'
import './repository-analysis.css'

type Analysis = {
  repository_id: string
  full_name: string
  summary: string | null
  parsed_file_count: number
  parse_errors: number
  symbols: Array<{ name: string; kind: string; path: string; start_line: number; end_line: number; signature: string }>
  dependencies: Array<{ path: string; line: number; import: string }>
}
type SearchResult = { path: string; start_line: number; end_line: number; text: string; score: number }

export function RepositoryAnalysisPanel({ token, repositoryId }: { token: string; repositoryId: string }) {
  const [open, setOpen] = useState(false)
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState('')

  async function search(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSearching(true)
    setSearchError('')
    try {
      const { data } = await api.post<SearchResult[]>(`/api/v1/repositories/${repositoryId}/search`, { query }, {
        headers: { Authorization: `Bearer ${token}` },
      })
      setSearchResults(data)
    } catch (cause) {
      setSearchError(axios.isAxiosError(cause) ? cause.response?.data?.detail ?? 'Repository search failed.' : 'Repository search failed.')
    } finally {
      setSearching(false)
    }
  }

  async function toggle() {
    const nextOpen = !open
    setOpen(nextOpen)
    if (!nextOpen || analysis || loading) return
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get<Analysis>(`/api/v1/repositories/${repositoryId}/analysis`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      setAnalysis(data)
    } catch (cause) {
      setError(axios.isAxiosError(cause) ? cause.response?.data?.detail ?? 'Could not load repository analysis.' : 'Could not load repository analysis.')
    } finally {
      setLoading(false)
    }
  }

  return <div className="analysis-panel">
    <button className="analysis-toggle" onClick={() => void toggle()} aria-expanded={open}>
      {open ? 'Hide code analysis' : 'Analyze code structure'}
    </button>
    {open && <div className="analysis-content">
      {loading && <p>Loading parsed symbols and imports…</p>}
      {error && <p className="repo-alert" role="alert">{error}</p>}
      {analysis && <>
        <p>{analysis.summary}</p>
        <p className="analysis-stats">Parsed {analysis.parsed_file_count} files · {analysis.symbols.length} symbols · {analysis.dependencies.length} imports · {analysis.parse_errors} files with syntax errors</p>
        <div className="analysis-columns">
          <div><h4>Functions, classes, and types</h4>{analysis.symbols.length === 0 ? <p>No declarations found in supported source files.</p> : <ul>{analysis.symbols.slice(0, 40).map((symbol, index) => <li key={`${symbol.path}:${symbol.start_line}:${index}`}><code>{symbol.kind} {symbol.name}</code><small>{symbol.path}:{symbol.start_line}</small></li>)}</ul>}</div>
          <div><h4>Imports and dependencies</h4>{analysis.dependencies.length === 0 ? <p>No imports found in supported source files.</p> : <ul>{analysis.dependencies.slice(0, 40).map((dependency, index) => <li key={`${dependency.path}:${dependency.line}:${index}`}><code>{dependency.import}</code><small>{dependency.path}:{dependency.line}</small></li>)}</ul>}</div>
        </div>
      </>}
      <form className="code-search" onSubmit={search}>
        <h4>Search code</h4>
        <div><input aria-label="Search repository code" minLength={2} maxLength={1000} required value={query} onChange={event => setQuery(event.target.value)} placeholder="Try: database connection or login handler"/><button disabled={searching}>{searching ? 'Searching…' : 'Search'}</button></div>
        <small>Local Qdrant search ranks code by token overlap; repository contents are not sent to an embedding service.</small>
      </form>
      {searchError && <p className="repo-alert" role="alert">{searchError}</p>}
      {searchResults.length > 0 && <ul className="search-results">{searchResults.map((result, index) => <li key={`${result.path}:${result.start_line}:${index}`}><b>{result.path}:{result.start_line}–{result.end_line}</b><pre>{result.text}</pre></li>)}</ul>}
      {query && !searching && searchResults.length === 0 && !searchError && <p>No matching code chunks found.</p>}
    </div>}
  </div>
}
