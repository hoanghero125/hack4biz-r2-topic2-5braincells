import { useAppearance } from '../appearance'
import lockup from '../assets/brand/revia-horizontal.svg'
import lockupOnDark from '../assets/brand/revia-horizontal-on-dark.svg'
import { useT } from '../i18n'

const SIZES = {
  // Clear space on every side is at least the diameter of the amber dot, a sixth of the logo's height.
  md: 'h-9 p-2',
  lg: 'h-14 p-2.5',
}

/** The REVIA logo: the ring with its amber dot and the wordmark, one image (the wordmark is drawn paths, not live text). On the dark theme it is the light-on-dark file. */
export function BrandMark({ size = 'md', onDark = false }: { size?: keyof typeof SIZES; /** On a dark surface whatever the theme. */ onDark?: boolean }) {
  const { t } = useT()
  const { resolved } = useAppearance()
  return (
    <span className={`inline-flex flex-none box-content ${SIZES[size]}`}>
      <img src={onDark || resolved === 'dark' ? lockupOnDark : lockup} alt={t.common.appName} className="h-full w-auto" />
    </span>
  )
}
