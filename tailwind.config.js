/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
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
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        'soft': '0 2px 10px rgba(13, 71, 43, 0.04)',
        'subtle': '0 1px 3px rgba(0, 0, 0, 0.05)',
      }
    },
  },
  plugins: [],
}

