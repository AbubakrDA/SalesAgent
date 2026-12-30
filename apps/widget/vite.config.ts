import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Library build: one self-contained IIFE file a store embeds with a single <script> tag.
export default defineConfig(({ command }) => ({
  plugins: [react()],
  // The IIFE bundle has no bundler around it, so replace NODE_ENV at build time only (not in tests).
  define: command === "build" ? { "process.env.NODE_ENV": JSON.stringify("production") } : {},
  build: {
    lib: { entry: "src/embed.tsx", name: "SalesAgentWidgetBundle", formats: ["iife"], fileName: () => "sales-agent-widget.js" },
    cssCodeSplit: false,
  },
  test: { environment: "jsdom", globals: true, css: true, setupFiles: ["./src/test-setup.ts"] },
}));
