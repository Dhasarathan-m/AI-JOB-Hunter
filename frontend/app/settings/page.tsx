'use client';

import { useEffect, useState } from 'react';
import { API_URL_STORAGE_KEY, getApiBaseUrl, getDefaultApiBaseUrl } from '../../lib/api';

export default function SettingsPage() {
  const [apiUrl, setApiUrl] = useState(getDefaultApiBaseUrl());
  const [savedMessage, setSavedMessage] = useState<string | null>(null);

  useEffect(() => {
    setApiUrl(getApiBaseUrl());
  }, []);

  const handleSave = () => {
    const trimmed = apiUrl.trim().replace(/\/$/, '');
    if (typeof window !== 'undefined') {
      if (trimmed) {
        window.localStorage.setItem(API_URL_STORAGE_KEY, trimmed);
      } else {
        window.localStorage.removeItem(API_URL_STORAGE_KEY);
      }
    }
    setApiUrl(trimmed || getDefaultApiBaseUrl());
    setSavedMessage(`API Base URL saved: ${trimmed || getDefaultApiBaseUrl()}`);
  };

  const handleReset = () => {
    if (typeof window !== 'undefined') {
      window.localStorage.removeItem(API_URL_STORAGE_KEY);
    }
    const fallback = getDefaultApiBaseUrl();
    setApiUrl(fallback);
    setSavedMessage(`Reset API Base URL to default: ${fallback}`);
  };

  return (
    <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="rounded-3xl border border-slate-200 bg-white p-10 shadow-sm">
        <h1 className="text-3xl font-semibold text-slate-900">Settings</h1>
        <p className="mt-2 text-slate-600">Configure frontend behavior and backend API settings.</p>

        <div className="mt-8 grid gap-4">
          <div className="rounded-3xl border border-slate-200 bg-slate-50 p-6">
            <label className="text-sm font-medium text-slate-700">API Base URL</label>
            <input
              value={apiUrl}
              onChange={(event) => setApiUrl(event.target.value)}
              className="mt-3 w-full rounded-3xl border border-slate-200 bg-white px-4 py-3 text-slate-900 outline-none transition focus:border-slate-400 focus:ring-2 focus:ring-slate-200"
            />
            <p className="mt-3 text-sm text-slate-500">
              Defaults to NEXT_PUBLIC_API_URL or the local FastAPI backend.
            </p>
            <div className="mt-4 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={handleSave}
                className="rounded-full bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-700"
              >
                Save Settings
              </button>
              <button
                type="button"
                onClick={handleReset}
                className="rounded-full border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-100"
              >
                Reset to Default
              </button>
            </div>
            {savedMessage && (
              <p className="mt-3 text-sm font-medium text-emerald-700">{savedMessage}</p>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
