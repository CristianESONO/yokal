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
        sans: ['"Plus Jakarta Sans"', 'sans-serif'],
      },
      colors: {
        primary: {
          DEFAULT: '#3B82F6',
          hover: '#2563EB',
          text: '#ffffff',
        },
        fidup: {
          500: '#3B82F6',
          600: '#2563EB',
        },
      },
    },
  },
  plugins: [],
};
