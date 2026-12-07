// One brand kit per business. Every video reads from here so output stays consistent.
export type Brand = {
  name: string; bg: string; bg2: string; text: string; accent: string; muted: string;
  font: string; captionSize: number; safeTop: number; safeBottom: number; logoText: string;
};
export const brands: Record<string, Brand> = {
  riverview: { name: "Riverview Coffee Roasters", bg: "#1b120c", bg2: "#2c1d12", text: "#fff7ec", accent: "#e0a458", muted: "#c9b79f", font: "Poppins, sans-serif", captionSize: 74, safeTop: 220, safeBottom: 380, logoText: "RIVERVIEW COFFEE ROASTERS" },
  hidden_mechanics: { name: "Hidden Mechanics", bg: "#0b1220", bg2: "#13203a", text: "#f2f6ff", accent: "#5cc8ff", muted: "#93a4c3", font: "Poppins, sans-serif", captionSize: 72, safeTop: 220, safeBottom: 380, logoText: "HIDDEN MECHANICS" },
  brightkeel: { name: "Brightkeel", bg: "#0e1a1f", bg2: "#17303a", text: "#f4fbfd", accent: "#3ddc97", muted: "#9bb8c2", font: "Poppins, sans-serif", captionSize: 70, safeTop: 220, safeBottom: 380, logoText: "BRIGHTKEEL" },
};
