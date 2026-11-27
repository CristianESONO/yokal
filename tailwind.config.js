const glob = require('fast-glob');
const fs = require('fs');

const templateFiles = glob.sync(['templates/**/*.html', 'apps/**/*.html']);
const rawContent = templateFiles.map(file => ({
  raw: fs.readFileSync(file, 'utf8'),
  extension: 'html',
}));

/** @type {import('tailwindcss').Config} */
module.exports = {
  content: rawContent,
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Manrope"', 'system-ui', 'sans-serif'],
        display: ['"Manrope"', 'system-ui', 'sans-serif'],
      },
      colors: {
        brand: {
          50: '#eef3ff',
          100: '#dce6ff',
          400: '#4f74ff',
          500: '#2c53f0',
          600: '#1e40d8',
          700: '#1833a8',
          900: '#0a1f5c',
          950: '#071438',
        },
        accent: {
          DEFAULT: '#facc15',
          600: '#eab308',
        },
        primary: {
          DEFAULT: '#1e40d8',
          hover: '#1833a8',
          text: '#ffffff',
        },
        fidup: {
          500: '#2c53f0',
          600: '#1e40d8',
        },
      },
      boxShadow: {
        brand: '0 10px 40px -10px rgba(30, 64, 175, 0.25)',
        card: '0 1px 3px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(0, 0, 0, 0.03)',
      },
    },
  },
  plugins: [],
};
