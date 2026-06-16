/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        cyber: {
          bg: '#0a0e17',
          card: '#111827',
          border: '#1e293b',
          accent: '#00ff88',
          red: '#ff3333',
          amber: '#ff9900',
          blue: '#3399ff',
          text: '#e0e6ed',
          muted: '#667788',
        }
      }
    },
  },
  plugins: [],
}