'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { ErrorBanner } from '../../components/ErrorBanner';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { getMatches, listResumes, matchResume } from '../../lib/api';
import type { MatchRecord, ResumeSummary } from '../../types';

export default function ResumeMatchResultsPage() {
  const [resumeId, setResumeId] = useState('');
  const [resumes, setResumes] = useState<ResumeSummary[]>([]);
  const [matches, setMatches] = useState<MatchRecord[]>([]);
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const queryId = new URLSearchParams(window.location.search).get('resumeId');
      const storedId = window.localStorage.getItem('lastResumeId');
      if (queryId) {
        setResumeId(queryId);
      } else if (storedId) {
        setResumeId(storedId);
      }
    }

    void listResumes()
      .then((items) => setResumes(items))
      .catch(() => {
        // Non-blocking: manual resume ID input remains available.
      });
  }, []);

  const parseResumeId = (): number | null => {
    const id = Number(resumeId);
    if (!resumeId.trim() || !Number.isInteger(id) || id <= 0) {
      setError('Please enter a valid positive Resume ID.');
      return null;
    }
    return id;
  };

  const handleMatch = async (refresh = false) => {
    const id = parseResumeId();
    if (id === null) return;

    setError(null);
    setResult(null);
    setMatches([]);
    setIsLoading(true);

    try {
      const data = await matchResume(id, refresh);
      setMatches(data.matches);
      setResult(`Matched resume ${data.resume_id} against ${data.matches.length} jobs.`);
    } catch (err) {
      setError((err as Error).message || 'Resume matching failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleFetch = async () => {
    const id = parseResumeId();
    if (id === null) return;

    setError(null);
    setResult(null);
    setMatches([]);
    setIsLoading(true);

    try {
      const data = await getMatches(id);
      setMatches(data.matches);
      setResult(`Found ${data.matches.length} stored matches for resume ${data.resume_id}.`);
    } catch (err) {
      setError((err as Error).message || 'Fetching matches failed.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="rounded-3xl border border-slate-200 bg-white p-10 shadow-sm">
        <h1 className="text-3xl font-semibold text-slate-900">Resume Match Results</h1>
        <p className="mt-2 text-slate-600">Enter or select a resume ID to view the latest match results or fetch stored matches.</p>

        {resumes.length > 0 && (
          <div className="mt-6 flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium text-slate-600">Recent resumes:</span>
            {resumes.slice(0, 5).map((item) => (
              <button
                key={item.resume_id}
                type="button"
                onClick={() => setResumeId(String(item.resume_id))}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-800 transition hover:bg-slate-100"
              >
                #{item.resume_id} {item.filename}
              </button>
            ))}
          </div>
        )}

        <div className="mt-6 grid gap-4 sm:grid-cols-[1fr_auto]">
          <input
            value={resumeId}
            onChange={(event) => setResumeId(event.target.value)}
            type="number"
            min={1}
            placeholder="Resume ID"
            className="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-slate-900 outline-none transition focus:border-slate-400 focus:ring-2 focus:ring-slate-200"
          />
          <div className="flex flex-wrap gap-3">
            <button onClick={() => void handleMatch(false)} disabled={isLoading} className="rounded-full bg-slate-900 px-6 py-3 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60">
              Match Resume
            </button>
            <button onClick={() => void handleMatch(true)} disabled={isLoading} className="rounded-full border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60">
              Refresh Scores
            </button>
            <button onClick={() => void handleFetch()} disabled={isLoading} className="rounded-full border border-slate-200 bg-white px-6 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60">
              Load Stored Matches
            </button>
          </div>
        </div>

        {error && <div className="mt-6"><ErrorBanner message={error} /></div>}
        {result && <div className="mt-6 rounded-3xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900">{result}</div>}
        {isLoading && <div className="mt-6"><LoadingSpinner /></div>}

        {matches.length > 0 && (
          <div className="mt-8 grid gap-4">
            {matches.map((match) => (
              <div key={match.job_id} className="rounded-3xl border border-slate-200 bg-slate-50 p-6">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <p className="text-sm font-medium text-slate-500">
                      Job ID {match.job_id}{match.company ? ` • ${match.company}` : ''}
                    </p>
                    {match.job_title && (
                      <h2 className="mt-1 text-xl font-semibold text-slate-900">{match.job_title}</h2>
                    )}
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-slate-700">
                      Priority: {match.priority}
                    </span>
                    <span className="text-2xl font-semibold text-slate-900">{match.match_score}%</span>
                  </div>
                </div>
                <p className="mt-3 text-slate-700">{match.recommendation}</p>
                <p className="mt-1 text-sm text-slate-500">{match.explanation}</p>
                <div className="mt-4 grid gap-2 sm:grid-cols-2">
                  <p className="rounded-2xl bg-white p-3 text-sm font-medium text-slate-700">Matched skills: {match.matched_skills.join(', ') || 'None'}</p>
                  <p className="rounded-2xl bg-white p-3 text-sm font-medium text-slate-700">Missing skills: {match.missing_skills.join(', ') || 'None'}</p>
                </div>
                <div className="mt-4 flex flex-wrap gap-3">
                  <Link href={`/jobs/${match.job_id}`} className="rounded-full bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-700">
                    View Job
                  </Link>
                  {match.apply_link && (
                    <a href={match.apply_link} target="_blank" rel="noreferrer" className="rounded-full border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-900 transition hover:border-slate-400">
                      Apply Externally
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
