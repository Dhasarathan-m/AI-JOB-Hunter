'use client';

import Link from 'next/link';
import { useLocalStorage } from '../hooks/useLocalStorage';
import { Job } from '../types';

export function JobCard({ job }: { job: Job }) {
  const [bookmarked, setBookmarked] = useLocalStorage<string[]>('bookmarkedJobs', []);
  const isBookmarked = bookmarked.includes(job.apply_link);

  const toggleBookmark = () => {
    const updated = isBookmarked ? bookmarked.filter((link) => link !== job.apply_link) : [...bookmarked, job.apply_link];
    setBookmarked(updated);
  };

  const detailsHref = job.id
    ? `/jobs/${job.id}`
    : `/jobs/${encodeURIComponent(job.apply_link)}`;

  const formattedDate = job.posted_date
    ? job.posted_date.slice(0, 10)
    : 'Recent';

  const categoryLabel = job.category
    ? job.category.replace(/_/g, ' ').replace(/\b\w/g, (ch) => ch.toUpperCase())
    : null;

  return (
    <article className="rounded-3xl border border-slate-200 bg-slate-50 p-6 transition hover:shadow-lg">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-xl font-semibold text-slate-900">{job.title}</h2>
            {typeof job.relevance_score === 'number' && job.relevance_score > 0 && (
              <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-900">
                Match {job.relevance_score}%
              </span>
            )}
            {categoryLabel && (
              <span className="rounded-full bg-slate-200 px-3 py-1 text-xs font-medium text-slate-800">
                {categoryLabel}
              </span>
            )}
          </div>
          <p className="mt-2 text-slate-600">
            {job.company} • {job.location || 'Remote'} • Posted: {formattedDate}
          </p>
        </div>
        <button onClick={toggleBookmark} className="rounded-full border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-900 transition hover:border-slate-400">
          {isBookmarked ? 'Bookmarked' : 'Bookmark'}
        </button>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <span className="rounded-2xl bg-white px-4 py-2 text-sm font-medium text-slate-700">{job.experience || 'Not Specified'}</span>
        <span className="rounded-2xl bg-white px-4 py-2 text-sm font-medium text-slate-700">{job.salary || 'Salary N/A'}</span>
        <span className="rounded-2xl bg-white px-4 py-2 text-sm font-medium text-slate-700">Source: {job.source}</span>
      </div>
      {job.match_explanation && (
        <p className="mt-3 text-xs text-slate-500">{job.match_explanation}</p>
      )}
      <div className="mt-4 flex flex-wrap gap-3">
        <Link href={detailsHref} className="rounded-full bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-700">
          View details
        </Link>
        <a href={job.apply_link} target="_blank" rel="noreferrer" className="rounded-full border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-900 transition hover:border-slate-400">
          Apply externally
        </a>
      </div>
    </article>
  );
}
