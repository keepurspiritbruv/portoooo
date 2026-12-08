import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import HoverCursor from './components/HoverCursor'
import HomePage from './pages/HomePage'
import { MotionSettingsProvider, useMotionSettings } from './hooks/useMotionSettings'

const PortfolioScene = lazy(() => import('./components/spatial/PortfolioScene'))

function Portfolio() {
  const { paused, reducedMotion } = useMotionSettings()
  return (
    <div className="portfolio-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <Suspense fallback={null}>
        <PortfolioScene paused={paused} reducedMotion={reducedMotion} />
      </Suspense>
      <Navbar />
      <main id="main-content" className="portfolio-page">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <Footer />
      <HoverCursor />
    </div>
  )
}

export default function App() {
  return <MotionSettingsProvider><Portfolio /></MotionSettingsProvider>
}
