import type { Project } from '../types'

import mealifyImg from '../assets/mealify.webp'
import ptPupuk from '../assets/ptpupuk.webp'
import kurbanImg from '../assets/kurban-207.webp'
import japanTripImg from '../assets/japan-trip.webp'
import hariIbuImg from '../assets/DSC01975.webp'
import nglolangImg from '../assets/DSC04629-170.webp'
import lembahImg from '../assets/DSC04752-72.webp'
import miniweatherImg from '../assets/miniweather-dashboard.webp'
import coastalWarningImg from '../assets/coastal-early-warning.webp'

export const projects: Project[] = [
  {
    id: 'miniweather',
    title: 'Miniweather AI-Powered IoT Weather Monitoring & Early Warning System',
    shortDesc: 'Four-service weather platform with LSTM rainfall and wind anomaly detection',
    longDesc:
      'Contributed to a four-service platform combining sensor monitoring, interactive dashboards, backend APIs, and LSTM-based rainfall and wind anomaly detection. The work included integrating machine-learning outputs into the weather dashboard.',
    techStack: ['IoT Monitoring', 'Backend APIs', 'LSTM Autoencoder'],
    category: 'fullstack',
    thumbnail: miniweatherImg,
    images: [miniweatherImg],
    githubUrl: 'https://github.com/Miniweather-Station-Dashboard',
    liveUrl: 'https://weather.context.my.id/dashboard',
    year: 2026,
    featured: true,
  },
  {
    id: 'coastal-early-warning',
    title: 'Coastal Disaster Early Warning System',
    shortDesc: 'Undergraduate thesis prototype spanning five coastal locations',
    longDesc:
      'Developed a rule-based early-warning prototype for five beaches, combining local fishermen knowledge with BMKG weather forecasts. This work was completed as an undergraduate thesis.',
    techStack: ['Rule-based Early Warning', 'BMKG Forecasts', 'Local Knowledge'],
    category: 'fullstack',
    thumbnail: coastalWarningImg,
    images: [coastalWarningImg],
    githubUrl: 'https://github.com/keepurspiritbruv/peringatancuacav3',
    liveUrl: 'https://samudraapp.id/',
    year: 2026,
    featured: true,
  },
  {
    id: 'mealify',
    title: 'Mealify',
    shortDesc: 'Web application for college course — UI/UX and Front End Engineering',
    longDesc:
      'A web application developed for my college course "Pengembangan Aplikasi Web", focusing on UI/UX design principles and Front End Engineering. The project demonstrates responsive design, clean component architecture, and modern CSS techniques.',
    techStack: ['HTML', 'CSS', 'JavaScript', 'Responsive Design'],
    category: 'web',
    thumbnail: mealifyImg,
    images: [mealifyImg],
    year: 2024,
    featured: true,
  },
  {
    id: 'pt-pupuk',
    title: 'Kabar Pusri — News Interface',
    shortDesc: 'Responsive company news interface built during a frontend internship',
    longDesc:
      'Delivered a responsive Kabar Pusri news interface for desktop and mobile using React and Tailwind CSS. Standardized responsive page layouts and interactive component presentation for consistent cross-device use.',
    techStack: ['React', 'Tailwind CSS'],
    category: 'web',
    thumbnail: ptPupuk,
    images: [ptPupuk],
    liveUrl: 'https://pusri.co.id/id/news',
    year: 2025,
    featured: true,
  },
  {
    id: 'japan-trip',
    title: 'Japan Trip',
    shortDesc: 'Travel and street photography from a trip across Japan',
    longDesc:
      'A travel photography collection capturing street scenes, cityscapes, and everyday moments from my trip across Japan, including Shinjuku and beyond.',
    techStack: ['Photography', 'Lightroom', 'Travel'],
    category: 'other',
    thumbnail: japanTripImg,
    images: [japanTripImg],
    liveUrl: 'https://drive.google.com/drive/folders/1mAyzuAL918RVgGYu0N1svTAvJFFIw04Z?usp=sharing',
    year: 2025,
    featured: false,
  },
  {
    id: 'qurban-2024',
    title: 'Nyangkringan Berqurban 2024',
    shortDesc: 'Photographing the Qurban moment at neighborhood mosque',
    longDesc:
      'I was in charge of photographing the Qurban ceremony at my neighborhood mosque to capture the special Qurban 2024 moment. The collection documents the community spirit and cultural significance of the event.',
    techStack: ['Photography', 'Lightroom', 'Photo Editing'],
    category: 'other',
    thumbnail: kurbanImg,
    images: [kurbanImg],
    liveUrl: 'https://drive.google.com/drive/folders/1uIEW78GoppRLSiaONw7RwqKSc7-a9P_p?usp=drive_link',
    year: 2024,
    featured: false,
  },
  {
    id: 'mothers-day-2023',
    title: "Mother's Day 2023",
    shortDesc: "Capturing the joyful Mother's Day celebration moments",
    longDesc:
      "I was in charge of capturing the very happy Mother's Day moment. A collection of candid and posed shots that celebrate the warmth and love of the occasion.",
    techStack: ['Photography', 'Lightroom', 'Portrait'],
    category: 'other',
    thumbnail: hariIbuImg,
    images: [hariIbuImg],
    liveUrl: 'https://drive.google.com/drive/folders/1jIGizeVsSGa-wUz42CwQbFG8r-S1RWLA?usp=sharing',
    year: 2023,
    featured: false,
  },
  {
    id: 'nglolang-beach',
    title: 'Nglolang Beach 2024',
    shortDesc: 'Beach photography trip — Gunungkidul, Yogyakarta',
    longDesc:
      "A small trip to a beach called 'Nglolang' in Gunungkidul, Yogyakarta. Capturing the moment while friends are enjoying the beach. Natural lighting and seascape photography techniques were used throughout.",
    techStack: ['Photography', 'Lightroom', 'Landscape'],
    category: 'other',
    thumbnail: nglolangImg,
    images: [nglolangImg],
    liveUrl: 'https://drive.google.com/drive/folders/1e8jr4IHsGupnhmPI2v9b0cE5CY8501-2?usp=drive_link',
    year: 2024,
    featured: false,
  },
  {
    id: 'lembah-manah',
    title: 'Lembah Manah 2024',
    shortDesc: 'Road trip photography — Girpasang, Klaten',
    longDesc:
      'A small trip with friends to Lembah Manah and Girpasang Klaten to capture the beautiful scenery and feel the sensation of riding a motorbike. A blend of landscape and adventure photography.',
    techStack: ['Photography', 'Lightroom', 'Adventure'],
    category: 'other',
    thumbnail: lembahImg,
    images: [lembahImg],
    liveUrl: 'https://drive.google.com/drive/folders/1MY8K_GspjQj8Wne9k6LkIWzUUnoldw-q?usp=drive_link',
    year: 2024,
    featured: false,
  },
]
