// useApiData.js — Loads data for a page and keeps track of the loading state
// Loads again when fetchData changes (e.g. a new filter) or reload() is called
// Pass a stable fetchData: define it outside the component or use useCallback

import { useCallback, useEffect, useState } from 'react';

export function useApiData(fetchData, initialData) {
  const [version, setVersion] = useState(0); // goes up on every reload()
  const [result, setResult]   = useState({ data: initialData, fetchData: null, version: 0 });

  useEffect(() => {
    // Ignore answers that arrive after the filter has changed again
    let current = true;
    const finish = (update) => {
      if (current) setResult(prev => ({ ...prev, ...update, fetchData, version }));
    };

    fetchData()
      .then(data => finish({ data }))
      .catch(err => {
        console.error('Could not load data:', err);
        finish({}); // stop loading, keep the data we already have
      });

    return () => { current = false; };
  }, [fetchData, version]);

  const reload = useCallback(() => setVersion(v => v + 1), []);

  // Loading until the result belongs to the latest request
  const loading = result.fetchData !== fetchData || result.version !== version;

  return { data: result.data, loading, reload };
}
