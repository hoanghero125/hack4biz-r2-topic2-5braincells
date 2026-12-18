const MARK = 'R'

/** The brand mark: a rounded square holding the letter R. */
export function BrandMark() {
  return (
    <span className="grid size-8 flex-none place-items-center rounded-control bg-brand text-[17px] font-bold text-white">
      {MARK}
    </span>
  )
}
