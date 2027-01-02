const DB_NAME = "cargoshare-offline";
const STORE_NAME = "kv";
const DB_VERSION = 1;

function openOfflineDb(): Promise<IDBDatabase | null> {
  if (typeof window === "undefined" || !("indexedDB" in window)) {
    return Promise.resolve(null);
  }
  return new Promise((resolve) => {
    try {
      const req = window.indexedDB.open(DB_NAME, DB_VERSION);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          db.createObjectStore(STORE_NAME);
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

export interface OfflineCachedEntry<T> {
  cachedAt: string;
  data: T;
}

export async function saveOfflineEntry<T>(key: string, data: T): Promise<string> {
  const cachedAt = new Date().toISOString();
  const entry: OfflineCachedEntry<T> = { cachedAt, data };
  const db = await openOfflineDb();
  if (!db) {
    try {
      window.localStorage.setItem(`cs_idb_${key}`, JSON.stringify(entry));
    } catch {
      // ignore storage quota errors
    }
    return cachedAt;
  }

  return new Promise((resolve) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    tx.objectStore(STORE_NAME).put(entry, key);
    tx.oncomplete = () => {
      db.close();
      resolve(cachedAt);
    };
    tx.onerror = () => {
      db.close();
      resolve(cachedAt);
    };
  });
}

export async function loadOfflineEntry<T>(
  key: string
): Promise<OfflineCachedEntry<T> | null> {
  const db = await openOfflineDb();
  if (!db) {
    try {
      const raw = window.localStorage.getItem(`cs_idb_${key}`);
      return raw ? (JSON.parse(raw) as OfflineCachedEntry<T>) : null;
    } catch {
      return null;
    }
  }

  return new Promise((resolve) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const req = tx.objectStore(STORE_NAME).get(key);
    req.onsuccess = () => {
      db.close();
      resolve((req.result as OfflineCachedEntry<T> | undefined) ?? null);
    };
    req.onerror = () => {
      db.close();
      resolve(null);
    };
  });
}
