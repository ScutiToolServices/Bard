import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

const SERVICE = 'http://127.0.0.1:29400'

export default defineConfig(({ command }) => ({
  plugins: [vue()],
  // The page asks for `status` and `../api`, so in development it has to sit at /admin/ too.
  base: command === 'serve' ? '/admin/' : './',
  build: { outDir: '../src/scuti_bard/service/web', emptyOutDir: true },
  server: {
    port: 29915,
    proxy: { '^/admin/(state|setup|status|backends|connections|tokens|settings|download)\\b': SERVICE, '^/(api|health)\\b': SERVICE },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts'],
  },
}))
