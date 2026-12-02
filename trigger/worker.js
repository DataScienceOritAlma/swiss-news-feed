// Starts the "pull headlines" GitHub workflow on a reliable clock.
// GitHub's own schedule for this repo ran only 1 of 12 times in a day (2.12.2026),
// so this Cloudflare cron trigger asks GitHub to run it every hour instead.
// GITHUB_TOKEN: fine-grained token, only this repo, Actions read and write.
export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(start(env));
  },
};

async function start(env) {
  const res = await fetch(
    "https://api.github.com/repos/DataScienceOritAlma/swiss-news-feed/actions/workflows/pull.yml/dispatches",
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GITHUB_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "swiss-news-trigger",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      body: JSON.stringify({ ref: "main" }),
    },
  );
  if (res.status !== 204) {
    throw new Error(`GitHub answered ${res.status}: ${await res.text()}`);
  }
}
