import type { Achievement, Education } from '../types'

export const education: Education = {
  institution: 'Universitas Gadjah Mada',
  location: 'Yogyakarta, Indonesia',
  degree: 'Bachelor of Information Engineering',
  period: 'Aug 2022 — Aug 2026',
  academicWork: [
    { title: 'Miniweather AI-Powered IoT Weather Monitoring & Early Warning System' },
    {
      title: 'Coastal Disaster Early Warning System (Undergraduate Thesis)',
      linkLabel: 'You can read my thesis',
      linkUrl: 'https://drive.google.com/file/d/1O3MlK8hl-1xNO_X-JRhrzhKRNBJtZsQ7/view?usp=sharing',
    },
  ],
}

export const achievements: Achievement[] = [
  {
    name: 'English Proficiency Test',
    year: 2026,
    administeredBy:
      'Research and Development for Societal Impact (RDSI), Faculty of Economics and Business, Universitas Gadjah Mada',
    totalScore: 517,
    certificationUrl: 'https://drive.google.com/file/d/1eEc9vFXl69TySe1Q4gOMtnqYJwr0VRrH/view?usp=sharing',
  },
]
