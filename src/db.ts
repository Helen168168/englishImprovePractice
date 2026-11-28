import type { Exercise } from './types'

const DB_NAME = 'english-practice-db'
const STORE = 'exercises'

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, 1)
    request.onupgradeneeded = () => {
      const db = request.result
      if (!db.objectStoreNames.contains(STORE)) {
        const store = db.createObjectStore(STORE, { keyPath: 'id' })
        store.createIndex('date', 'date')
        store.createIndex('topic', 'topic')
      }
    }
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

async function request<T>(mode: IDBTransactionMode, action: (store: IDBObjectStore) => IDBRequest<T>) {
  const db = await openDb()
  return new Promise<T>((resolve, reject) => {
    const tx = db.transaction(STORE, mode)
    const req = action(tx.objectStore(STORE))
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
    tx.oncomplete = () => db.close()
  })
}

export const exerciseDb = {
  all: () => request<Exercise[]>('readonly', s => s.getAll()),
  get: (id: string) => request<Exercise | undefined>('readonly', s => s.get(id)),
  put: (item: Exercise) => request<IDBValidKey>('readwrite', s => s.put(item)),
  remove: (id: string) => request<undefined>('readwrite', s => s.delete(id) as IDBRequest<undefined>),
}
