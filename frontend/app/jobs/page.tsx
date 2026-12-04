'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { ErrorBanner } from '../../components/ErrorBanner';
import { JobCard } from '../../components/JobCard';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { fetchJobs, getJobsExportUrl, runScrape } from '../../lib/api';
import type { Job } from '../../types';

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [experienceFilter, setExperienceFilter] = useState('all');
  const [locationFilter, setLocationFilter] = useState('all');
  const [workModeFilter, setWorkModeFilter] = useState('all');
  const [sourceFilter, setSourceFilter] = useState('all');
  const [fresherOnly, setFresherOnly] = useState(true);

  const [isScraping, setIsScraping] = useState(false);
  const [scrapeMessage, setScrapeMessage] = useState<string | null>(null);
  const [scrapeError, setScrapeError] = useState<string | null>(null);

  const activeQueryParams = useMemo(() => {
    const resolvedLocation =
      workModeFilter !== 'all'
        ? workModeFilter
        : locationFilter !== 'all'
          ? locationFilter
          : undefined;
    return {
      search: search.trim() || undefined,
      category: categoryFilter !== 'all' ? categoryFilter : undefined,
      experience: experienceFilter !== 'all' ? experienceFilter : undefined,
      location: resolvedLocation,
      source: sourceFilter !== 'all' ? sourceFilter : undefined,
      fresher_only: fresherOnly,
      include_excluded: !fresherOnly,
      limit: 200,
    };
  }, [search, categoryFilter, experienceFilter, locationFilter, workModeFilter, sourceFilter, fresherOnly]);

  const loadJobs = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await fetchJobs(activeQueryParams);
      setJobs(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load jobs.');
      setJobs([]);
    } finally {
      setIsLoading(false);
    }
  }, [activeQueryParams]);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs]);

  const sources = useMemo(() => {
    const base = ['remoteok', 'remotive', 'jobicy', 'himalayas', 'greenhouse', 'lever'];
    const discovered = jobs.map((job) => job.source).filter(Boolean);
    return Array.from(new Set([...base, ...discovered])).sort();
  }, [jobs]);

  const displayedJobs = useMemo(() => {
    return jobs.filter((job) => {
      if (locationFilter !== 'all' && workModeFilter !== 'all') {
        const locText = `${job.location} ${job.location_type ?? ''}`.toLowerCase();
        if (!locText.includes(locationFilter.toLowerCase())) {
          return false;
        }
      }
      return true;
    });
  }, [jobs, locationFilter, workModeFilter]);

  const handleScrape = async () => {
    setIsScraping(true);
    setScrapeError(null);
    setScrapeMessage(null);
    try {
      const summary = await runScrape(false);
      setScrapeMessage(
        `Scrape complete: ${summary.total_found} found, ${summary.total_created} new saved, ${summary.total_skipped} duplicates skipped, ${summary.total_filtered} filtered.`
      );
      await loadJobs();
    } catch (err) {
      setScrapeError(err instanceof Error ? err.message : 'Job scraping failed.');
    } finally {
      setIsScraping(false);
    }
  };

  const exportUrl = getJobsExportUrl(activeQueryParams);

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-3xl font-semibold text-slate-900">Job Listings</h1>
            <p className="mt-2 text-slate-600">
              Fresher &amp; entry-level tech jobs across India and Remote opportunities.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <a
              href={exportUrl}
              className="inline-flex items-center justify-center rounded-full border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-50"
            >
              Export Excel
            </a>
            <button
              onClick={handleScrape}
              disabled={isScraping}
              className="inline-flex items-center justify-center rounded-full bg-slate-900 px-6 py-3 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isScraping ? 'Scraping...' : 'Scrape Latest Jobs'}
            </button>
          </div>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <input
            type="text"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search title, company, skills, keyword..."
            className="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-slate-900 outline-none transition focus:border-slate-400 focus:ring-2 focus:ring-slate-200 sm:col-span-2 lg:col-span-3"
          />

          <select
            aria-label="Category filter"
            value={categoryFilter}
            onChange={(event) => setCategoryFilter(event.target.value)}
            className="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-slate-400"
          >
            <option value="all">All Categories</option>
            <option value="cybersecurity">Cybersecurity</option>
            <option value="networking">Networking</option>
            <option value="it_support">IT Support</option>
            <option value="python_dev">Python &amp; Development</option>
            <option value="other_fresher">Other Fresher Roles</option>
          </select>

          <select
            aria-label="Experience filter"
            value={experienceFilter}
            onChange={(event) => setExperienceFilter(event.target.value)}
            className="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-slate-400"
          >
            <option value="all">All Eligible Experience</option>
            <option value="fresher">Fresher / Entry Level</option>
            <option value="0-1">0–1 Years</option>
            <option value="0-2">0–2 Years (Entry-Level Eligible)</option>
            <option value="not_specified">Not Specified</option>
          </select>

          <select
            aria-label="Location filter"
            value={locationFilter}
            onChange={(event) => setLocationFilter(event.target.value)}
            className="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-slate-400"
          >
            <option value="all">All India + Remote</option>
            <option value="India">All India</option>
            <option value="Bengaluru">Bengaluru</option>
            <option value="Hyderabad">Hyderabad</option>
            <option value="Chennai">Chennai</option>
            <option value="Pune">Pune</option>
            <option value="Mumbai">Mumbai</option>
            <option value="Delhi">Delhi / NCR</option>
          </select>

          <select
            aria-label="Work mode filter"
            value={workModeFilter}
            onChange={(event) => setWorkModeFilter(event.target.value)}
            className="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-slate-400"
          >
            <option value="all">Remote &amp; On-Site</option>
            <option value="remote">Remote Only</option>
            <option value="onsite">On-Site (India)</option>
          </select>

          <select
            aria-label="Source filter"
            value={sourceFilter}
            onChange={(event) => setSourceFilter(event.target.value)}
            className="rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-slate-400"
          >
            <option value="all">All Sources</option>
            {sources.map((src) => (
              <option key={src} value={src}>
                {src}
              </option>
            ))}
          </select>

          <label className="flex cursor-pointer items-center gap-3 rounded-3xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-medium text-slate-800">
            <input
              type="checkbox"
              checked={fresherOnly}
              onChange={(event) => setFresherOnly(event.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-slate-900"
            />
            Fresher-only (hide senior/excluded)
          </label>
        </div>

        {scrapeError && (
          <div className="mt-6">
            <ErrorBanner message={scrapeError} />
          </div>
        )}
        {scrapeMessage && (
          <div className="mt-6 rounded-3xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
            {scrapeMessage}
          </div>
        )}

        {isLoading ? (
          <div className="mt-10 flex justify-center py-12">
            <LoadingSpinner />
          </div>
        ) : error ? (
          <div className="mt-6">
            <ErrorBanner message={error} />
          </div>
        ) : displayedJobs.length === 0 ? (
          <div className="mt-8 rounded-3xl border border-dashed border-slate-300 bg-slate-50 p-10 text-center text-slate-600">
            No matching jobs found for these filters. Try adjusting filters or clicking &quot;Scrape Latest Jobs&quot;.
          </div>
        ) : (
          <div className="mt-8 grid gap-4">
            <p className="text-sm text-slate-500">
              Showing {displayedJobs.length} ranked opportunities
            </p>
            {displayedJobs.map((job, index) => (
              <JobCard key={`${job.id ?? job.apply_link}-${index}`} job={job} />
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
