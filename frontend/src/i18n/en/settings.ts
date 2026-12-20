import type { settings as vi } from '../vi/settings'

export const settings: typeof vi = {
  title: 'Settings',
  open: 'Settings',
  close: 'Close settings',
  theme: {
    label: 'Colour mode',
    help: 'Light, dark or the device setting.',
    options: { light: 'Light', dark: 'Dark', system: 'System' },
  },
  textSize: {
    label: 'Text size',
    help: 'Applies to text on every screen.',
    options: { small: 'Small', default: 'Default', large: 'Large', xlarge: 'Extra large' },
    sampleLabel: 'Preview',
    sampleText: 'Sample text at the selected size.',
  },
  language: {
    label: 'Interface language',
    help: 'Applies to the whole interface.',
  },
  reset: {
    label: 'Reset to defaults',
    help: 'Restores colour mode and text size to their defaults. The language is unchanged.',
    button: 'Reset to defaults',
  },
  announce: {
    theme: 'Colour mode: {value}',
    textSize: 'Text size: {value}',
    language: 'Language: {value}',
    reset: 'Colour mode and text size have been reset to their defaults.',
  },
}
