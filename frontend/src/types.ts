export interface CurrentUser {
  id: number
  username: string
  email: string
  name: string
}

export interface UserProfile {
  email: string
  name: string
  avatar_url: string
  tech_stacks: string[]
  project_experiences: ProjectExperience[]
  desired_roles: string[]
  desired_companies: string[]
  desired_industries: string[]
  career_level: string
  preferred_process_types: string[]
  portfolio_url: string
  github_url: string
  resume_text?: string
  cover_letter_text?: string
  document_storage_consented: boolean
  document_storage_consented_at: string | null
  document_storage_consent_version: string | null
  documents_deleted_at?: string | null
  has_resume_text?: boolean
  has_cover_letter_text?: boolean
  updated_at: string
}

export interface ProjectExperience {
  project_name?: string
  summary?: string
  role?: string
  outcomes?: string[]
  tech_stacks?: string[]
}

export interface AuthMeResponse {
  user: CurrentUser
  profile: UserProfile
}

export interface JobPosting {
  id: number
  raw_text: string
  created_at: string
  updated_at: string
}

export interface AnalysisSummary {
  analysis_id: number
  job_posting_id: number
  status: string
  generation_method: string
  summary: string
  recommendation: string
  created_at: string
  updated_at: string
}

export interface SkillItem {
  id: number
  skill_id: number
  name: string
  category: string
  description: string
  importance?: number
  proficiency?: number
  evidence: string
  confidence: number
}

export interface SkillGap {
  id: number
  skill_id: number
  name: string
  gap_level: number
  priority: number
  reason: string
  recommendation: string
  required_skill_id: number
  user_skill_id: number | null
  evidence_source_ids: number[]
}

export interface EvidenceSource {
  id: number
  source_type: string
  title: string
  url: string
  summary: string
}

export interface AnalysisInputSnapshot {
  process_types: string[]
}

export interface AnalysisDetail extends AnalysisSummary {
  job_posting: JobPosting | null
  failure_code: string
  failure_message: string
  input_snapshot: AnalysisInputSnapshot | null
  required_skills: SkillItem[]
  user_skills: SkillItem[]
  skill_gaps: SkillGap[]
  evidence_sources: EvidenceSource[]
  next_actions: Array<{ type: string; method: string; endpoint: string }>
}

export interface PlanTask {
  id: number
  week_no: number
  day_no: number
  title: string
  description: string
  related_gap_id: number
  related_gap_key: string
}

export interface PreparationPlan {
  plan_id: number
  analysis_id: number
  title: string
  summary: string
  image_url: string | null
  generation_method: string
  image_generation_requested: boolean
  image_generation_enabled: boolean
  image_generation_status: string
  tasks: PlanTask[]
  created_at: string
}

export interface InterviewQuestion {
  question_id: number
  question_key: string
  question: string
  intent: string
  related_skill_name: string | null
  related_gap_key: string | null
  evaluation_reason: string
  confidence: number
}

export interface AnswerDraft {
  answer_draft_id: number
  question_id: number
  question_key: string
  draft: string
  source_project: string
  highlight_skill: string
  evaluation_reason: string
  confidence: number
}

export interface InterviewPrep {
  analysis_id: number
  questions: InterviewQuestion[]
  answer_drafts: AnswerDraft[]
}
