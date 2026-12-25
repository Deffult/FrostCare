/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#f0f6f9", 100: "#dcebf2", 200: "#bcd8e5", 300: "#8fbcce",
          400: "#5b98b1", 500: "#3b7c96", 600: "#1d6a86", 700: "#17556c",
          800: "#164659", 900: "#153c4c",
        },
        ink: {
          50: "#f6f8fa", 100: "#eef2f6", 200: "#dde5ec", 300: "#c3d0da",
          400: "#8fa1b0", 500: "#65788a", 600: "#4d6072", 700: "#394a5a",
          800: "#243444", 900: "#0e1a26",
        },
        ember: { 50: "#fdf6ec", 100: "#f8e7cc", 500: "#d97e2b", 600: "#b8620f", 700: "#944d0c" },
        frost: { 50: "#f4f7f9", 100: "#e7eef3", 200: "#d2e0e9" },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Arial", "sans-serif"],
        display: ["Fraunces", "Inter", "Georgia", "serif"],
        arabic: ["IBM Plex Sans Arabic", "Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(14, 26, 38, 0.04), 0 12px 32px -20px rgba(14, 26, 38, 0.28)",
        lift: "0 2px 4px rgba(14, 26, 38, 0.05), 0 24px 48px -28px rgba(14, 26, 38, 0.35)",
      },
      borderRadius: { xl: "0.875rem", "2xl": "1.25rem" },
    },
  },
  plugins: [],
};
