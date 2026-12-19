import lockup from '../assets/brand/revia-horizontal.svg'
import { useT } from '../i18n'

const SIZES = {
  // Clear space on every side is at least the diameter of the amber dot, a sixth of the logo's height.
  md: 'h-9 p-2',
  lg: 'h-14 p-2.5',
}

/** The REVIA logo: the ring with its amber dot and the wordmark, one image (the wordmark is drawn paths, not live text). */
export function BrandMark({ size = 'md' }: { size?: keyof typeof SIZES }) {
  const { t } = useT()
  return (
    <span className={`inline-flex flex-none box-content ${SIZES[size]}`}>
      <img src={lockup} alt={t.common.appName} className="h-full w-auto" />
    </span>
  )
}
