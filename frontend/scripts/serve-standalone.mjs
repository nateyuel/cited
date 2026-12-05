// Runs the production build the way the Docker image does. The standalone output
// leaves out static and public files, so they are copied beside it first.
import { cp } from "node:fs/promises";

const app = new URL("../", import.meta.url);
const server = new URL(".next/standalone/", app);

for (const folder of [".next/static", "public"]) {
  await cp(new URL(`${folder}/`, app), new URL(`${folder}/`, server), { recursive: true });
}
await import(new URL("server.js", server).href);
