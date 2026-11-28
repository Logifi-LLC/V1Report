/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        // Hot/cold gauge zones
        'ice-cold': '#1e3a8a',
        'cold': '#3b82f6',
        'neutral': '#94a3b8',
        'warm': '#f59e0b',
        'hot': '#dc2626',
        // Logifi-feel dark theme tokens
        page: '#0a0e1a',
        card: '#141a28',
        panel: {
          DEFAULT: '#12203a',
          deep: '#172554',
        },
        // V1 primary: instrument teal (not Logifi blue #155dfc)
        // Reads cleanly on #0a0e1a and sits between cold cyan and warm amber
        // without colliding with the gauge arc.
        v1: {
          DEFAULT: '#14b8a6',
          hover: '#0f766e',
          muted: '#134e4a',
        },
        ink: {
          DEFAULT: '#f3f4f6',
          secondary: '#d1d5dc',
          muted: '#9ca3af',
        },
      },
      fontFamily: {
        sans: ['var(--font-quicksand)', 'Quicksand', 'sans-serif'],
      },
      keyframes: {
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'slide-up': {
          '0%': { opacity: '0', transform: 'translateY(20px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
      animation: {
        'fade-in': 'fade-in 1s ease-out both',
        'slide-up': 'slide-up 0.8s ease-out both',
      },
    },
  },
  plugins: [],
}
