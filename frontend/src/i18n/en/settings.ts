import type { settings as vi } from '../vi/settings'

export const settings: typeof vi = {
  title: 'Settings',
  open: 'Settings',
  back: 'Back',
  sectionsLabel: 'Settings sections',
  savedHere: 'Settings are kept in this browser and apply at once.',
  sections: {
    appearance: 'Appearance',
    language: 'Language',
  },
  theme: {
    label: 'Colour mode',
    help: 'Light, dark, or follow the device setting.',
    options: { light: 'Light', dark: 'Dark', system: 'System' },
  },
  textSize: {
    label: 'Text size',
    help: 'Text on every screen grows or shrinks with this size.',
    options: { small: 'Small', default: 'Default', large: 'Large', xlarge: 'Extra large' },
    sampleLabel: 'Preview',
    sampleText: 'Money after reconciliation looks like this.',
  },
  language: {
    label: 'Interface language',
    help: 'The VI / EN switch at the top of each page changes the same setting.',
  },
  reset: {
    label: 'Reset to defaults',
    help: 'Puts colour mode and text size back to their defaults. The language stays.',
    button: 'Reset to defaults',
  },
  announce: {
    theme: 'Colour mode: {value}',
    textSize: 'Text size: {value}',
    language: 'Language: {value}',
    reset: 'Colour mode and text size are back to their defaults.',
  },
}
