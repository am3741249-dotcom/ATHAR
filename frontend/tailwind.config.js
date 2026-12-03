/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        athar: {
          black: '#050811',
          deep: '#030712',
          navy: '#0B1324',
          navyLight: '#13203B',
          gold: '#D4AF37',
          goldSoft: '#E9CE74',
          cyan: '#06B6D4',
          cyanGlow: '#22D3EE',
          blue: '#2563EB',
          blueGlow: '#3B82F6',
          slate: '#94A3B8',
        },
      },
      fontFamily: {
        sans: ['Tajawal', 'Cairo', 'Segoe UI', 'Tahoma', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
