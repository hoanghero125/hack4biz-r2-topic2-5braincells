import type { ChannelVerdict } from '../../api/types'
import { useT } from '../../i18n'
import { VerdictCard } from './VerdictCard'

/** The verdict cards of a recommendation: one per channel, then the ones about the whole business. */
/** `measuresTab` is false where the reader has no Measures tab to be sent to (the bank's page). */
export function VerdictList({ verdicts, wholeBusiness = [], measuresTab = true }: { verdicts: ChannelVerdict[]; wholeBusiness?: ChannelVerdict[]; measuresTab?: boolean }) {
  const { t } = useT()
  return (
    <div aria-label={t.channels.advice.cardsLabel} role="group" className="flex flex-col gap-4">
      {verdicts.map((verdict, index) => (
        <VerdictCard key={`${verdict.channel}-${verdict.provider ?? ''}-${index}`} verdict={verdict} measuresTab={measuresTab} />
      ))}
      {wholeBusiness.map((verdict, index) => (
        <VerdictCard key={`whole-${verdict.rule}-${index}`} verdict={verdict} wholeBusiness measuresTab={measuresTab} />
      ))}
    </div>
  )
}
