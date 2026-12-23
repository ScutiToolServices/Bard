import { ref } from 'vue'
import type { Api } from '../api/api'
import { refresh } from '../lib/data'
import { errorText } from '../lib/format'
import { toast } from '../ui/toast'

/** Outside the page, so it is still there when the user comes back. */
export const downloading = ref(false)

export async function download(api: Api) {
  if (downloading.value) return
  downloading.value = true
  try {
    toast(await api.download(), 'positive')
  } catch (error) {
    if (!(error instanceof DOMException)) toast(errorText(error), 'error') // else signed out
  } finally {
    downloading.value = false
    if (await api.signedIn()) for (const name of ['health', 'status'] as const) refresh(api, name).catch(() => {})
  }
}
