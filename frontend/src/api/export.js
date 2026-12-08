import api from './client'

// The server sends a file; we ask Axios for the raw bytes (a "blob") and the file name.
async function download(url) {
  const r = await api.get(url, { responseType: 'blob' })
  const match = /filename="([^"]+)"/.exec(r.headers['content-disposition'] || '')
  return { blob: r.data, filename: match ? match[1] : 'studyroom-export' }
}

export const exportApi = {
  all: () => download('/api/export'), // everything, as JSON
  mockTestsCsv: () => download('/api/export/mock-tests.csv'), // mock tests, as a spreadsheet
}
