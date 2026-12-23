# hosting

`worker.js` is the small program that guards a published archive: the family password, the one-time setup link where the family chooses that password, and the private inbox for relatives' contributions. It runs on Cloudflare Workers (free plan) with one SQLite-backed Durable Object and has no dependencies.

You do not run or edit anything here by hand. `python3 tools/publish.py my-family` copies it into `my-family/site/` and publishes it. It is tested in Cloudflare's local emulator by `tests/e2e/publish.test.cjs`. See [guide/HOSTING.md](../guide/HOSTING.md).
