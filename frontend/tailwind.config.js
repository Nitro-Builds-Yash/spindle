/** @type {import('tailwindcss').Config} */
// Spindle colours: warm greys for the page, navy for actions, and amber kept
// for whatever is live right now (the current stage, the call timer).
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        // Warm greys: a little brown in them so the page feels like paper, not metal.
        ink: {
          950: "#1C1A17",
          900: "#26231F",
          800: "#3A3631",
          700: "#4F4A43",
          600: "#67615A",
          500: "#817A72",
          400: "#A69F96",
        },
        steel: {
          50: "#FAF9F7",
          100: "#F3F1ED",
          200: "#E6E2DC",
          300: "#D3CDC5",
          400: "#B3ABA1",
        },
        navy: {
          DEFAULT: "#1F3A5F",
          50: "#EEF2F7",
          100: "#DCE4EE",
          200: "#B9C8DB",
          300: "#8DA5C2",
          400: "#5D7DA3",
          500: "#36577F",
          600: "#1F3A5F",
          700: "#192F4D",
          800: "#13243B",
          900: "#0E1A2B",
        },
        signal: { DEFAULT: "#F2A900", soft: "#FDF3D7", ink: "#6B4A00" },
        go: { DEFAULT: "#1F7A5A", soft: "#E3F1EB" },
        stop: { DEFAULT: "#B3261E", soft: "#F9E5E3" },
      },
      fontFamily: {
        sans: ['"Archivo Variable"', '"Archivo"', "system-ui", "sans-serif"],
        mono: ['"Archivo Variable"', '"Archivo"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        xs: "0 1px 0 0 rgba(20,26,34,0.04)",
        soft: "0 1px 2px rgba(20,26,34,0.06)",
        card: "0 1px 0 rgba(20,26,34,0.04), 0 1px 3px rgba(20,26,34,0.06)",
        float: "0 18px 40px -12px rgba(14,26,43,0.28)",
        blueGlow: "0 0 0 3px rgba(31,58,95,0.18)",
      },
      borderRadius: { lg2: "8px", xl2: "14px" },
    },
  },
  plugins: [],
};
