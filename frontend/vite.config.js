import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";
import { createHash } from "node:crypto";

function serverIdentity() {
  function attach(server, mode) {
    const project = createHash("sha256")
      .update(
        server.config.root.replace(/\\/g, "/").replace(/\/$/, "").toLowerCase(),
      )
      .digest("hex");
    server.middlewares.use("/__pcmaker/server-info", (request, response) => {
      if (request.method !== "GET") {
        response.statusCode = 405;
        response.end();
        return;
      }
      response.setHeader("Content-Type", "application/json; charset=utf-8");
      response.setHeader("Cache-Control", "no-store");
      response.end(JSON.stringify({ app: "PCMaker", project, mode }));
    });
  }
  return {
    name: "pcmaker-local-server-identity",
    configureServer: (server) => attach(server, "dev"),
    configurePreviewServer: (server) => attach(server, "preview"),
  };
}

const apiTarget = process.env.PCMAKER_API_TARGET || "http://127.0.0.1:8000";
const proxy = {
  "/media": { target: apiTarget, changeOrigin: true },
  "/api": { target: apiTarget, changeOrigin: true },
  "/backend-health": {
    target: apiTarget,
    changeOrigin: true,
    rewrite: () => "/",
  },
};

export default defineConfig({
  plugins: [react(), tailwindcss(), serverIdentity()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy,
  },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true, proxy },
});
