import { Component, type ReactNode } from 'react'
import { useT } from '../i18n'

function Fallback() {
  const { t } = useT()
  return (
    <div role="alert" className="m-6 max-w-xl rounded-control bg-danger-bg px-4 py-3 text-danger">
      {t.common.errors.INTERNAL}
    </div>
  )
}

/** Keeps a render failure on one screen from blanking the whole app. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    return this.state.failed ? <Fallback /> : this.props.children
  }
}
