// pm2 config for the production frontend. On the server:
//   cd frontend && pnpm install && pnpm build
//   pm2 start ecosystem.config.cjs && pm2 save
// After deploying a new build: pm2 restart whileisleep-sales-frontend
//
// Runs Next's own binary, not `pnpm start`, so pm2 watches the real server:
// its memory and restarts would otherwise be pnpm's.
// cwd is this folder, so Next finds frontend/.env wherever pm2 starts from.
// API_URL, SITE_URL and COMPANY_ values are read by `pnpm build`; changing one needs a build.
module.exports = {
  apps: [
    {
      name: "whileisleep-sales-frontend",
      cwd: __dirname,
      script: "node_modules/next/dist/bin/next",
      // The script has no extension for pm2 to guess from.
      interpreter: "node",
      args: "start -p 3014",
      exec_mode: "fork",
      instances: 1,
      max_memory_restart: "512M",
      time: true,
      env: { NODE_ENV: "production" },
    },
  ],
};
