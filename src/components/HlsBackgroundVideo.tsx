import { useEffect, useRef } from 'react'
import Hls from 'hls.js'

interface HlsBackgroundVideoProps {
  className?: string
  flipped?: boolean
}

const stream = 'https://stream.mux.com/Aa02T7oM1wH5Mk5EEVDYhbZ1ChcdhRsS2m1NYyx4Ua1g.m3u8'

const HlsBackgroundVideo = ({ className = '', flipped = false }: HlsBackgroundVideoProps) => {
  const videoRef = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const video = videoRef.current
    if (!video) return
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)')
    let hls: Hls | undefined
    const stop = () => {
      video.style.opacity = '0'
      video.pause()
      hls?.destroy()
      hls = undefined
      video.removeAttribute('src')
      video.load()
    }
    const play = () => { void video.play().catch(stop) }
    const reveal = () => { video.style.opacity = '1' }
    const setup = () => {
      stop()
      if (preference.matches) return
      if (Hls.isSupported()) {
        hls = new Hls()
        hls.on(Hls.Events.ERROR, (_event, data) => {
          if (data.fatal) stop()
        })
        hls.loadSource(stream)
        hls.attachMedia(video)
      } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
        video.src = stream
      }
    }
    video.addEventListener('canplay', play)
    video.addEventListener('playing', reveal)
    video.addEventListener('error', stop)
    preference.addEventListener('change', setup)
    setup()
    return () => {
      video.removeEventListener('canplay', play)
      video.removeEventListener('playing', reveal)
      video.removeEventListener('error', stop)
      preference.removeEventListener('change', setup)
      stop()
    }
  }, [])

  return (
    <div aria-hidden="true" className={`pointer-events-none overflow-hidden bg-surface ${className}`}>
      <video ref={videoRef} muted loop playsInline tabIndex={-1}
        className="h-full w-full object-cover opacity-0"
        style={flipped ? { transform: 'scaleY(-1)' } : undefined}
      />
    </div>
  )
}

export default HlsBackgroundVideo
