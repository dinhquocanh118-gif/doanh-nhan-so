export type Tier = 'self_declared' | 'documented' | 'verified'

export type FieldKey =
  | 'name'
  | 'role'
  | 'company'
  | 'bio'
  | 'skills'
  | 'experience'
  | 'education'
  | 'credentials'
  | 'projects'
  | 'goals'
  | 'contact'

export interface OwnField {
  key: FieldKey
  value: string
  tier: Tier
  verified_by: string | null
  source_ids: string[]
  summary: string | null
}

export interface OwnProfile {
  id: string
  revision: number
  fields: OwnField[]
  share_id: string | null
  published_at: string | null
  sharing: boolean
  published_keys: FieldKey[]
}

export interface PublicField {
  key: FieldKey
  value: string
  tier: Tier
  verified_by: string | null
  verified_at: string | null
  summary: string | null
}

export interface PublicProfile {
  published_at: string
  fields: PublicField[]
}

export interface OrgSummary {
  id: string
  name: string
  invite_code: string | null
  member_count: number
  pending_count: number
}

export interface Member {
  id: string
  name: string
  fields: OwnField[]
}

export interface OrgMembers {
  id: string
  name: string
  members: Member[]
  pending: { id: string; name: string }[]
}

export interface Session {
  token: string
  username: string
}

export interface AskPoint {
  text: string
  source_id: string
  tier: Tier
  verified_by: string | null
}

export interface AskSource {
  id: string
  key: FieldKey
  label: string
  value: string
  tier: Tier
  verified_by: string | null
  verified_at: string | null
}

export interface AskAnswer {
  mode: 'llm' | 'fallback' | 'none'
  message: string | null
  points: AskPoint[]
  sources: AskSource[]
}

export interface Proposal {
  key: FieldKey
  label: string
  value: string
  summary: string | null
  current: string
  current_tier: Tier
}

export interface ImportResult {
  truncated: boolean
  proposals: Proposal[]
}
