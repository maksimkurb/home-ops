// Blocks prompts and tool calls while decrypted SOPS files exist in the repo.
// OpenCode 2 plugin.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const script = fileURLToPath(new URL("../../scripts/check-decrypted-secrets", import.meta.url));

function check() {
  const result = spawnSync("python3", ["-I", script], { encoding: "utf8" });
  if (result.status !== 0) {
    throw new Error(result.stderr || "Blocked: cannot check for decrypted secrets");
  }
}

export default {
  id: "local.block-decrypted-secrets",
  setup: async (context) => {
    await context.session.hook("prompt", async () => check());
    await context.tool.hook("execute.before", async () => check());
  },
};
