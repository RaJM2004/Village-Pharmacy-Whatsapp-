/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        sage: {
          50: "#F4F7F4",
          100: "#E6EDE7",
          200: "#CEDCD1",
          300: "#AAC4B0",
          400: "#7FA488",
          500: "#587F63",
          600: "#43644D",
          700: "#35503E",
          800: "#2A3F32",
          900: "#1F2E25",
        },
        khaki: {
          50: "#FAF8F3",
          100: "#F2ECE0",
          200: "#E4D9C2",
          300: "#CFC09E",
          400: "#B8A47B",
          500: "#9C865D",
          600: "#7E6B49",
        },
        cream: "#FAF9F6",
        ink: "#1B241F",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
};
