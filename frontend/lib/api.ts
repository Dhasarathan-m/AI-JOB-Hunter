'use client';

import type {
  Job,
  MatchResponse,
  ResumeSummary,
  ResumeUploadResponse,
  ScrapeRunResponse,
} from '../types';

export const API_URL_STORAGE_KEY = 'ai_job_hunter_api_url';

export function getDefaultApiBaseUrl(): string {
  const configuredUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
  return configuredUrl ? configuredUrl.replace(/\/$/, '') : 'http://127.0.0.1:8000';
}

export function getApiBaseUrl(): string {
  if (typeof window !== 'undefined') {
    try {
      const override = window.localStorage.getItem(API_URL_STORAGE_KEY)?.trim();
      if (override) {
        return override.replace(/\/$/, '');
      }
    } catch {
      // Ignore storage access errors.
    }
  }
  return getDefaultApiBaseUrl();
}

async function extractErrorMessage(response: Response, fallback: string): Promise<string> {
  const text = await response.text();
  if (!text) return fallback;
  try {
    const parsed = JSON.parse(text) as { detail?: unknown };
    if (typeof parsed.detail === 'string' && parsed.detail.trim()) {
      return parsed.detail;
    }
  } catch {
    // Response is plain text.
  }
  return text;
}

export interface JobQueryParams {
  search?: string;
  source?: string;
  company?: string;
  experience?: string;
  location?: string;
  job_type?: string;
  category?: string;
  fresher_only?: boolean;
  include_excluded?: boolean;
  skip?: number;
  limit?: number;
}

function buildJobQueryString(params?: JobQueryParams): string {
  const query = new URLSearchParams();
  if (params?.search?.trim()) query.set('search', params.search.trim());
  if (params?.source?.trim()) query.set('source', params.source.trim());
  if (params?.company?.trim()) query.set('company', params.company.trim());
  if (params?.experience?.trim()) query.set('experience', params.experience.trim());
  if (params?.location?.trim()) query.set('location', params.location.trim());
  if (params?.job_type?.trim()) query.set('job_type', params.job_type.trim());
  if (params?.category?.trim()) query.set('category', params.category.trim());
  if (typeof params?.fresher_only === 'boolean') {
    query.set('fresher_only', params.fresher_only ? 'true' : 'false');
  }
  if (typeof params?.include_excluded === 'boolean') {
    query.set('include_excluded', params.include_excluded ? 'true' : 'false');
  }
  if (typeof params?.skip === 'number') query.set('skip', String(params.skip));
  if (typeof params?.limit === 'number') query.set('limit', String(params.limit));
  return query.toString();
}

export async function fetchJobs(params?: JobQueryParams): Promise<Job[]> {
  const qs = buildJobQueryString(params);

  const response = await fetch(`${getApiBaseUrl()}/api/v1/jobs${qs ? `?${qs}` : ''}`, {
    headers: {
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    const detail = await extractErrorMessage(response, 'Failed to load jobs from the backend.');
    throw new Error(detail);
  }

  return (await response.json()) as Job[];
}

export function getJobsExportUrl(params?: JobQueryParams): string {
  const qs = buildJobQueryString(params);
  return `${getApiBaseUrl()}/api/v1/jobs/export${qs ? `?${qs}` : ''}`;
}

export async function fetchJobById(jobId: number): Promise<Job> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/jobs/${jobId}`, {
    headers: {
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    const detail = await extractErrorMessage(response, 'Job not found.');
    throw new Error(detail);
  }

  return (await response.json()) as Job;
}

export async function runScrape(includePlaywright = false): Promise<ScrapeRunResponse> {
  const response = await fetch(
    `${getApiBaseUrl()}/scrape/run?include_playwright=${includePlaywright ? 'true' : 'false'}`,
    {
      method: 'POST',
      headers: {
        Accept: 'application/json',
      },
    }
  );

  if (!response.ok) {
    const detail = await extractErrorMessage(response, 'Failed to run job scraper.');
    throw new Error(detail);
  }

  return (await response.json()) as ScrapeRunResponse;
}

export async function uploadResume(file: File): Promise<ResumeUploadResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${getApiBaseUrl()}/resume/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const errorMessage = await extractErrorMessage(response, 'Resume upload failed.');
    throw new Error(`Upload failed: ${errorMessage}`);
  }

  return (await response.json()) as ResumeUploadResponse;
}

export async function listResumes(): Promise<ResumeSummary[]> {
  const response = await fetch(`${getApiBaseUrl()}/resume/list`, {
    headers: {
      Accept: 'application/json',
    },
  });

  if (!response.ok) {
    const detail = await extractErrorMessage(response, 'Failed to load uploaded resumes.');
    throw new Error(detail);
  }

  const data = (await response.json()) as { resumes: ResumeSummary[] };
  return data.resumes ?? [];
}

export async function matchResume(resumeId: number, refresh = false): Promise<MatchResponse> {
  const response = await fetch(
    `${getApiBaseUrl()}/resume/match?resume_id=${resumeId}&refresh=${refresh ? 'true' : 'false'}`,
    {
      method: 'POST',
    }
  );

  if (!response.ok) {
    const body = await extractErrorMessage(response, 'Resume matching failed.');
    throw new Error(`Match failed: ${body}`);
  }

  return (await response.json()) as MatchResponse;
}

export async function getMatches(resumeId: number): Promise<MatchResponse> {
  const response = await fetch(`${getApiBaseUrl()}/resume/matches?resume_id=${resumeId}`);

  if (!response.ok) {
    const body = await extractErrorMessage(response, 'Failed to load matches.');
    throw new Error(`Failed to load matches: ${body}`);
  }

  return (await response.json()) as MatchResponse;
}
