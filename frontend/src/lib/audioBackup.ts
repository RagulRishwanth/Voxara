/**
 * Local IndexedDB audio backup so recordings are NEVER lost if an upload fails
 * or the mobile browser refreshes before submission completes.
 */

const DB_NAME = "insurevoice_audio_backup";
const STORE_NAME = "pending_recordings";
const DB_VERSION = 1;

export interface SavedAudioBackup {
  key: string;
  blob: Blob;
  filename: string;
  mimeType: string;
  durationSeconds: number;
  customerId: string;
  title: string;
  language: string;
  savedAt: string;
}

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof window === "undefined" || !("indexedDB" in window)) {
      reject(new Error("IndexedDB unavailable"));
      return;
    }
    const req = window.indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "key" });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function saveAudioBackup(record: SavedAudioBackup): Promise<void> {
  try {
    const db = await openDB();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      tx.objectStore(STORE_NAME).put(record);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // Non-fatal fallback if browser restricts IndexedDB in private mode
  }
}

export function backupKeyForAgent(agentId?: string | null): string {
  return agentId ? `latest_${agentId}` : "latest";
}

export async function loadLatestAudioBackup(agentId?: string | null): Promise<SavedAudioBackup | null> {
  try {
    const db = await openDB();
    const key = backupKeyForAgent(agentId);
    return await new Promise<SavedAudioBackup | null>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readonly");
      const req = tx.objectStore(STORE_NAME).get(key);
      req.onsuccess = () => resolve((req.result as SavedAudioBackup) || null);
      req.onerror = () => reject(req.error);
    });
  } catch {
    return null;
  }
}

export async function clearAudioBackup(agentId?: string | null): Promise<void> {
  try {
    const db = await openDB();
    const key = backupKeyForAgent(agentId);
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      tx.objectStore(STORE_NAME).delete(key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  } catch {
    // ignore
  }
}
