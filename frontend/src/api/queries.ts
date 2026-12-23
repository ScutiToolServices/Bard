import type { Api } from './api'

/** What `useData` can load. Pages that name the same data share it. */
export const QUERIES = {
  health: (api: Api) => api.getHealth(),
  status: (api: Api) => api.getStatus(),
  models: (api: Api) => api.getModels(),
  settings: (api: Api) => api.getSettings(),
  tokens: (api: Api) => api.listTokens(),
}
