import { cpSync, existsSync } from 'node:fs'
import { join } from 'node:path'

const standaloneDir = join('.next', 'standalone')

if (!existsSync(standaloneDir)) {
  throw new Error('Build standalone não encontrado em .next/standalone')
}

const staticDir = join('.next', 'static')
if (existsSync(staticDir)) {
  cpSync(staticDir, join(standaloneDir, '.next', 'static'), { recursive: true })
}

if (existsSync('public')) {
  cpSync('public', join(standaloneDir, 'public'), { recursive: true })
}
