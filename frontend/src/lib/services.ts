// Streaming services shown on the Links screen. Same destinations, logos and order as the services on the
// desktop «Домашній екран» (dashboard/content/home.json): the logos are the dashboard's own local files and
// the PC opens the URL it has for each id (POST /api/open/<id>), never one sent by the phone.
import hbomaxLogo from '../../../dashboard/images/logos/hbomax.svg'
import kyivstarLogo from '../../../dashboard/images/logos/kyivstar.svg'
import netflixLogo from '../../../dashboard/images/logos/netflix.svg'
import youtubeLogo from '../../../dashboard/images/logos/youtube.svg'

export type ServiceId = 'youtube' | 'netflix' | 'hbomax' | 'kyivstar'

export interface Service {
  id: ServiceId
  name: string
  logo: string
  badge?: string
}

export const SERVICES: Service[] = [
  { id: 'youtube', name: 'YouTube', logo: youtubeLogo },
  { id: 'netflix', name: 'Netflix', logo: netflixLogo },
  { id: 'hbomax', name: 'HBO Max', logo: hbomaxLogo },
  { id: 'kyivstar', name: 'Київстар ТБ', logo: kyivstarLogo, badge: 'ТБ' },
]
