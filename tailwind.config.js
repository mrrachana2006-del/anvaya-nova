/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // New Indigo/Slate palette
        brand: {
          primary: '#4338CA',
          'primary-hover': '#3730A3',
          'primary-light': '#EEF2FF',
        },
        canvas: '#F8FAFC',
        surface: '#FFFFFF',
        border: '#E5E7EB',
        text: {
          primary: '#0F172A',
          muted: '#64748B',
        },
        success: {
          DEFAULT: '#059669',
          bg: '#ECFDF5',
          border: '#A7F3D0',
        },
        warning: {
          DEFAULT: '#D97706',
          bg: '#FEF3C7',
          border: '#FDE68A',
        },
        danger: {
          DEFAULT: '#E11D48',
          bg: '#FEF2F2',
          border: '#FECACA',
        },
        // Keep old agri colors for backwards compatibility during transition
        agri: {
          bg: '#F3F8F4',
          card: '#FFFFFF',
          border: '#E1EBE4',
          dark: '#0D472B',
          'dark-surface': '#0B3B24',
          primary: '#135835',
          secondary: '#1B7347',
          mint: '#E8F6ED',
          'mint-dark': '#0F6E3B',
          accent: '#10B981',
          gold: '#F59E0B',
          amber: '#D97706',
          danger: '#DC2626',
          'danger-bg': '#FEE2E2',
          muted: '#61796F',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      borderRadius: {
        'card': '8px',
      },
      boxShadow: {
        'card': '0 1px 2px rgba(15, 23, 42, 0.05)',
        'card-hover': '0 4px 12px rgba(15, 23, 42, 0.08)',
      },
    },
  },
  plugins: [],
}