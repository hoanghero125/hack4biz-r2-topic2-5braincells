/**
 * The sign-in panel's backdrop: two ledgers side by side, their rows matched across the gap, and the logo's ring
 * opening around the amber dot. Strokes follow the panel's text colour at a low opacity, so it reads in both themes.
 */
const ROWS = Array.from({ length: 22 }, (_, i) => 40 + i * 36)
// Rows of the left ledger joined to rows of the right one: most straight across, a few found further down.
const PAIRS: [number, number][] = [
  [2, 2], [3, 4], [5, 5], [6, 7], [8, 8], [9, 11], [10, 10], [11, 12],
]
const LEFT = 330
const RIGHT = 520

export function SignInPattern() {
  return (
    <svg aria-hidden="true" focusable="false" className="pointer-events-none absolute inset-0 size-full" viewBox="0 0 600 840" preserveAspectRatio="xMaxYMid slice">
      <g stroke="currentColor" fill="none">
        {/* The ledger rules. */}
        <g strokeOpacity="0.07" strokeWidth="1">
          {ROWS.map((y) => (
            <line key={y} x1="0" x2="600" y1={y} y2={y} />
          ))}
          <line x1={LEFT} x2={LEFT} y1="0" y2="840" strokeDasharray="2 6" />
          <line x1={RIGHT} x2={RIGHT} y1="0" y2="840" strokeDasharray="2 6" />
        </g>
        {/* Records matched across the two ledgers. */}
        <g strokeOpacity="0.16" strokeWidth="1">
          {PAIRS.map(([a, b]) => (
            <path key={`${a}-${b}`} d={`M${LEFT} ${ROWS[a]} C ${LEFT + 70} ${ROWS[a]}, ${RIGHT - 70} ${ROWS[b]}, ${RIGHT} ${ROWS[b]}`} />
          ))}
        </g>
        {/* The logo's ring, opening outwards from the dot. */}
        <g strokeOpacity="0.1" strokeWidth="1.25">
          {[70, 130, 200, 280, 370].map((r) => (
            <circle key={r} cx="520" cy="110" r={r} />
          ))}
        </g>
      </g>
      <g fill="currentColor" fillOpacity="0.32">
        {PAIRS.map(([a, b]) => (
          <g key={`${a}-${b}`}>
            <circle cx={LEFT} cy={ROWS[a]} r="2.5" />
            <circle cx={RIGHT} cy={ROWS[b]} r="2.5" />
          </g>
        ))}
      </g>
      {/* One record still open: the amber dot, as over the i in the logo. */}
      <circle cx="520" cy="110" r="9" className="fill-amber" />
      <circle cx="520" cy="110" r="22" className="stroke-amber" fill="none" strokeOpacity="0.45" strokeWidth="1.25" />
    </svg>
  )
}
