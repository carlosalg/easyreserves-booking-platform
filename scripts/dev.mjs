import { spawn, spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { createServer } from 'node:net'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const apiDir = join(root, 'backend')
const webDir = join(root, 'frontend')
const isWindows = process.platform === 'win32'
const services = new Map()
let shuttingDown = false
let exitCode = 0

function stopTree(child, force = false) {
  if (!child || child.exitCode !== null) return
  if (isWindows) {
    spawnSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' })
    return
  }
  const signal = force ? 'SIGKILL' : 'SIGTERM'
  try {
    process.kill(-child.pid, signal)
  } catch {
    child.kill(signal)
  }
}

function shutdown() {
  if (shuttingDown) return
  shuttingDown = true

  for (const child of services.values()) stopTree(child)

  const check = setInterval(() => {
    if (services.size === 0) {
      clearInterval(check)
      process.exit(exitCode)
    }
  }, 50)

  setTimeout(() => {
    clearInterval(check)
    for (const child of services.values()) stopTree(child, true)
    process.exit(exitCode)
  }, 2500)
}

function start(name, command, args, cwd) {
  const child = spawn(command, args, {
    cwd,
    env: process.env,
    stdio: 'inherit',
    shell: false,
    detached: !isWindows,
    windowsHide: true,
  })
  services.set(name, child)

  child.on('error', (error) => {
    console.error(`[${name}] no se pudo iniciar: ${error.message}`)
    services.delete(name)
    exitCode = 1
    shutdown()
  })

  child.on('exit', (code, signal) => {
    services.delete(name)
    if (shuttingDown) return
    if (signal || (code && code !== 0)) {
      console.error(
        `[${name}] terminó de forma inesperada${signal ? ` (${signal})` : ` con código ${code}`}.`,
      )
      exitCode = code || 1
    } else {
      console.error(`[${name}] terminó. Cerrando el entorno de desarrollo.`)
      exitCode = 1
    }
    shutdown()
  })

  return child
}

function portIsFree(port) {
  return new Promise((resolve) => {
    const server = createServer()

    server.once('error', (error) => {
      if (error.code === 'EADDRINUSE') {
        resolve(false)
      } else {
        console.error(`No se pudo comprobar el puerto ${port}: ${error.message}`)
        resolve(false)
      }
    })

    server.once('listening', () => {
      server.close(() => resolve(true))
    })

    server.listen({ port, host: '127.0.0.1', exclusive: true })
  })
}

async function checkPorts() {
  const [apiFree, webFree] = await Promise.all([portIsFree(8000), portIsFree(5173)])
  if (apiFree && webFree) return true

  if (!apiFree) {
    console.error('El puerto 8000 ya está ocupado por otro proceso.')
  }
  if (!webFree) {
    console.error('El puerto 5173 ya está ocupado por otro proceso.')
  }
  console.error(
    'No se inició ningún servicio. Cierra la instancia anterior de FastAPI o Vite y vuelve a ejecutar pnpm dev.',
  )
  return false
}

process.on('SIGINT', () => {
  exitCode = 130
  shutdown()
})

process.on('SIGTERM', () => {
  exitCode = 143
  shutdown()
})

if (!(await checkPorts())) {
  process.exit(1)
}

console.log('EasyReserves: iniciando API y frontend…')
console.log('API:      http://127.0.0.1:8000')
console.log('Frontend: http://127.0.0.1:5173')
console.log('Detén ambos procesos con Ctrl+C.')

const apiArgs = [
  'run',
  '--frozen',
  'uvicorn',
  'app.main:app',
  '--reload',
  '--host',
  '127.0.0.1',
  '--port',
  '8000',
]
const rootEnvFile = join(root, '.env')
if (existsSync(rootEnvFile)) {
  apiArgs.push('--env-file', rootEnvFile)
}

start('api', 'uv', apiArgs, apiDir)

const webCommand = isWindows ? process.env.ComSpec || 'cmd.exe' : 'pnpm'
const webArgs = isWindows ? ['/d', '/s', '/c', 'pnpm dev'] : ['dev']
start('web', webCommand, webArgs, webDir)