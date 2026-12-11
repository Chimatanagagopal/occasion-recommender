import { useEffect, useState } from 'react'
import { getHealth } from './api/client.js'

function App() {
  const [apiStatus, setApiStatus] = useState('checking')
  const [catalogSize, setCatalogSize] = useState(null)

  useEffect(() => {
    getHealth()
      .then((health) => {
        setCatalogSize(health.catalog_size)
        setApiStatus('connected')
      })
      .catch(() => {
        setApiStatus('unreachable')
      })
  }, [])

  return (
    <main className="min-h-screen bg-slate-50 px-6 py-16 text-slate-900">
      <section className="mx-auto max-w-3xl">
        <h1 className="text-3xl font-semibold tracking-tight">
          Occasion-Based Product Recommendation System
        </h1>
        <p className="mt-4 text-base text-slate-600" role="status">
          {apiStatus === 'checking' && 'Checking API...'}
          {apiStatus === 'connected' &&
            `API connected (${catalogSize} products)`}
          {apiStatus === 'unreachable' && 'API unreachable'}
        </p>
      </section>
    </main>
  )
}

export default App
