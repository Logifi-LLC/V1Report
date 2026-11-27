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
        'ice-cold': '#1e3a8a',
        'cold': '#3b82f6',
        'neutral': '#94a3b8',
        'warm': '#f59e0b',
        'hot': '#dc2626',
      },
    },
  },
  plugins: [],
}
