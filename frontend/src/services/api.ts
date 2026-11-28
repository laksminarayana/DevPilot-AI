import axios from 'axios'

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || '', headers: { 'Content-Type': 'application/json' } })

export type User = { id: string; email: string; full_name: string; is_active: boolean; created_at: string }
export type AuthResult = { access_token: string; token_type: string; user: User }

export async function login(email: string, password: string) {
  const { data } = await api.post<AuthResult>('/api/v1/auth/login', { email, password })
  return data
}

export async function register(email: string, full_name: string, password: string) {
  const { data } = await api.post<AuthResult>('/api/v1/auth/register', { email, full_name, password })
  return data
}

export async function currentUser(token: string) {
  const { data } = await api.get<User>('/api/v1/auth/me', { headers: { Authorization: `Bearer ${token}` } })
  return data
}

export async function logout(token: string) {
  await api.post('/api/v1/auth/logout', {}, { headers: { Authorization: `Bearer ${token}` } })
}
