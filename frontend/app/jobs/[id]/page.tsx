'use client';

import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { ErrorBanner } from '../../../components/ErrorBanner';
import { LoadingSpinner } from '../../../components/LoadingSpinner';
import { useLocalStorage } from '../../../hooks/useLocalStorage';
import { fetchJobById, fetchJobs } from '../../../lib/api';
import type { Job } from '../../../types';

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const rawId = params?.id ?? '';
  const [job, setJob] = useState<Job | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [bookmarked, setBookmarked] = useLocalStorage<string[]>('bookmarkedJobs', []);

  useEffect(() => {
    let isMounted = true;

    const loadJob = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const decoded = decodeURIComponent(rawId);
        if (/^\d+$/.test(decoded)) {
          const data = await fetchJobById(Number(decoded));
          if (isMounted) setJob(data);
        } else {
          const allJobs = await fetchJobs({ limit: 500 });
          const matched = allJobs.find((item) => item.apply_link === decoded) ?? null;
          if (!matched) {
            throw new Error('Job listing not found.');
          }
          if (isMounted) setJob(matched);
        }
      } catch (err) {
        if (isMounted) {
          setError(err instanceof Error ? err.message : 'Unable to load job details.');
        }
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    if (rawId) {
      void loadJob();
    } else {
      setIsLoading(false);
      setError('Invalid job identifier.');
    }

    return () => {
      isMounted = false;
    };
  }, [rawId]);

  const isBookmarked = job ? bookmarked.includes(job.apply_link) : false;

  const toggleBookmark = () => {
    if (!job) return;
    const updated = isBookmarked
      ? bookmarked.filter((link) => link !== job.apply_link)
      : [...bookmarked, job.apply_link];
    setBookmarked(updated);
  };

  return (
    <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-4">
        <Link href="/jobs" className="text-sm font-medium text-slate-600 hover:text-slate-900">
          ← Back to Jobs
        </Link>
      </div>

      <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
        {isLoading ? (
          <div className="flex justify-center py-12">
            <LoadingSpinner />
          </div>
        ) : error ? (
          <ErrorBanner message={error} />
        ) : job ? (
          <div>
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <div className="flex flex-wrap items-center gap-3">
                  <h1 className="text-3xl font-semibold text-slate-900">{job.title}</h1>
                  {typeof job.relevance_score === 'number' && job.relevance_score > 0 && (
                    <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-900">
                      Match {job.relevance_score}%
                    </span>
                  )}
                </div>
                <p className="mt-2 text-lg text-slate-600">
                  {job.company} • {job.location || 'Remote'}
                </p>
                {job.match_explanation && (
                  <p className="mt-2 text-sm text-slate-500">{job.match_explanation}</p>
                )}
              </div>
              <button
                onClick={toggleBookmark}
                className="rounded-full border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-900 transition hover:border-slate-400"
              >
                {isBookmarked ? 'Bookmarked' : 'Bookmark'}
              </button>
            </div>

            <div className="mt-6 grid gap-3 sm:grid-cols-4">
              <div className="rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
                <span className="block text-xs text-slate-500">Source</span>
                <span className="font-medium">{job.source}</span>
              </div>
              <div className="rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
                <span className="block text-xs text-slate-500">Experience</span>
                <span className="font-medium">{job.experience || 'Not specified'}</span>
              </div>
              <div className="rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
                <span className="block text-xs text-slate-500">Salary</span>
                <span className="font-medium">{job.salary || 'Not specified'}</span>
              </div>
              <div className="rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
                <span className="block text-xs text-slate-500">Posted</span>
                <span className="font-medium">{job.posted_date || 'Recent'}</span>
              </div>
            </div>

            {job.skills && job.skills.length > 0 && (
              <div className="mt-6">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                  Detected Skills
                </h2>
                <div className="mt-3 flex flex-wrap gap-2">
                  {job.skills.map((skill) => (
                    <span
                      key={skill}
                      className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-800"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="mt-6">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
                Description
              </h2>
              <p className="mt-3 whitespace-pre-line text-sm leading-6 text-slate-700">
                {job.description || 'No description provided. Click Apply Externally to view full details.'}
              </p>
            </div>

            <div className="mt-8 flex flex-wrap gap-3">
              <a
                href={job.apply_link}
                target="_blank"
                rel="noreferrer"
                className="rounded-full bg-slate-900 px-6 py-3 text-sm font-semibold text-white transition hover:bg-slate-700"
              >
                Apply Externally
              </a>
              <Link
                href="/resume-match-results"
                className="rounded-full border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-50"
              >
                Match with Resume
              </Link>
            </div>
          </div>
        ) : null}
      </div>
    </main>
  );
}
