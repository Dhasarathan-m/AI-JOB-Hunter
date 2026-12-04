export interface Job {
  id?: number | null;
  title: string;
  company: string;
  location: string;
  experience?: string | null;
  experience_level?: string | null;
  salary?: string | null;
  education?: string | null;
  description?: string | null;
  skills?: string[] | null;
  category?: string | null;
  location_type?: string | null;
  india_eligible?: boolean | null;
  job_type?: string | null;
  status?: string | null;
  relevance_score?: number | null;
  match_explanation?: string | null;
  apply_link: string;
  source: string;
  posted_date?: string | null;
  created_at?: string | null;
}

export interface ResumeUploadResponse {
  resume_id: number;
  filename: string;
  parsed_data: Record<string, unknown>;
  created_at: string;
}

export interface ResumeSummary {
  resume_id: number;
  filename: string;
  name?: string | null;
  skills: string[];
  created_at: string;
}

export interface MatchRecord {
  job_id: number;
  match_score: number;
  matched_skills: string[];
  missing_skills: string[];
  experience_match: string;
  education_match: string;
  recommendation: string;
  priority: string;
  explanation: string;
  created_at: string;
  job_title?: string;
  company?: string;
  location?: string;
  apply_link?: string;
}

export interface MatchResponse {
  resume_id: number;
  matches: MatchRecord[];
}

export interface ScrapeSourceResult {
  source: string;
  company: string;
  jobs_found: number;
  jobs_created: number;
  jobs_skipped: number;
  jobs_filtered: number;
  error?: string | null;
}

export interface ScrapeRunResponse {
  total_found: number;
  total_created: number;
  total_skipped: number;
  total_filtered: number;
  results: ScrapeSourceResult[];
}
