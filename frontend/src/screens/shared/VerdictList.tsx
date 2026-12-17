import type { ChannelVerdict } from '../../api/types'
import { useT } from '../../i18n'
import { VerdictCard } from './VerdictCard'

/** The verdict cards of a recommendation: one per channel, then the ones about the whole business. */
export function VerdictList({ verdicts, wholeBusiness = [] }: { verdicts: ChannelVerdict[]; wholeBusiness?: ChannelVerdict[] }) {
  const { t } = useT()
  return (
    <div aria-label={t.channels.advice.cardsLabel} role="group" className="flex flex-col gap-4">
      {verdicts.map((verdict, index) => (
        <VerdictCard key={`${verdict.channel}-${verdict.provider ?? ''}-${index}`} verdict={verdict} />
      ))}
      {wholeBusiness.map((verdict, index) => (
        <VerdictCard key={`whole-${verdict.rule}-${index}`} verdict={verdict} wholeBusiness />
      ))}
    </div>
  )
}
