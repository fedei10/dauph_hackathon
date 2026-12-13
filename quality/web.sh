#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../frontend"
# A second production-mode build exercises service workers without any .env,
# session cookies, auth bypass flag or test routes in the real application.
stage=$(mktemp -d ../.fahm-web-XXXXXXXX)
stage=$(realpath "$stage")
trap 'rm -rf -- "$stage"' EXIT
trap 'exit 143' TERM
cp -R app components lib public next.config.ts package*.json tsconfig.json "$stage"
cp -al node_modules "$stage/"
cp ../quality/clerk.tsx "$stage/"
cd "$stage"
echo 'self.addEventListener("install", () => self.skipWaiting());' > public/previous-sw.js
node -e 'const t = require("./tsconfig.json"); t.compilerOptions.paths["@clerk/nextjs"] = ["./clerk.tsx"]; require("fs").writeFileSync("tsconfig.json", JSON.stringify(t))'
export NEXT_PUBLIC_API_URL=http://127.0.0.1:8310/api/v1 NEXT_TELEMETRY_DISABLED=1
node_modules/.bin/next build
node_modules/.bin/next start -H 127.0.0.1 -p 3310
