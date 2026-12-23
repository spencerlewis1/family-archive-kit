# Publishing and sharing the archive

The archive is one web page that holds everything. There are three ways to get it to the family. All three keep it private. The person chooses; the AI assistant does the work it is able to do.

| | What the family gets | What it needs |
|---|---|---|
| **A. Private website with a live inbox** | An address such as `marlowe-family-archive.yourname.workers.dev` that opens with a family password. Relatives add photographs and memories straight into the archive's inbox. | A free Cloudflare account, Node.js, and an assistant that can run commands on the computer. |
| **B. Locked file on a free site** | An address such as `marlowe-archive.pages.dev` that opens with a family password. Relatives' contributions are saved as small files they send to the keeper. | A free Cloudflare account and a web browser. Nothing to install. |
| **C. Just the file** | `archive.html`, sent by email, message or USB stick. Works offline. | Nothing. |

## A. Private website with a live inbox

### What happens

`python3 tools/publish.py my-family` builds the archive, prepares `my-family/site/`, and publishes it to Cloudflare Workers on the free plan. A small program (`hosting/worker.js`) stands in front of the archive: without the family password, a visitor sees only a sign-in page. The archive is never indexed by search engines.

### The person's part (about five minutes, once)

1. **Create a free Cloudflare account** at https://dash.cloudflare.com/sign-up with an email address and a password of their own, and confirm the email Cloudflare sends. No payment card is needed.
2. **Install Node.js** if the computer does not have it: the LTS installer from https://nodejs.org. Then close and reopen the assistant's app.
3. **Click Allow** when the assistant runs `python3 tools/publish.py my-family --sign-in` and a browser window asks whether this computer may publish to their account.
4. **Open the setup link** the assistant gives them and choose the family password. The link works once.

### The assistant's part

1. Run `python3 tools/publish.py my-family` and act on what it prints:
   - A line starting `NEEDS`: it says what is missing and what to run next. Explain the step to the person in one or two plain sentences, wait for them, run it again. The full list: `NEEDS NODE.JS`, `NEEDS A NEWER NODE.JS`, `NEEDS SIGN-IN`, `NEEDS EMAIL CONFIRMED`, `NEEDS ONE CLICK`, `NEEDS AN ACCOUNT CHOICE`.
   - `NO CONNECTION`: check the internet. If the assistant works in a closed workspace that may not reach Cloudflare, use route B.
   - `STOP, NOT LOCKED`: the tool looked at the new address as a stranger would and could read the archive. Do not share the address; follow the message.
   - `PUBLISHED: https://…` and `SETUP LINK: https://…/__setup#…`: give the person both.
2. Never open the setup link, never ask what password was chosen, and never type the person's Cloudflare email or password for them.
3. After every later round of work, run `python3 tools/publish.py my-family` again to update the site. The password stays as it is.
4. If the sign-in window never opens, or ends on a page that cannot be reached, use `--sign-in-code` in place of `--sign-in`: it prints a web address and a short code to type there.
5. `python3 tools/publish.py my-family --new-password` issues a new setup link if the password is forgotten or should change. Choosing a new password signs everyone out.

Cloudflare's own tool sometimes suggests an API token or a temporary account. Do not use either.

### How the door is guarded

- Every page, photograph and inbox address needs the password. The tool checks this from outside after each publish.
- After five wrong passwords from one internet connection, that connection waits 30 seconds, then longer each time, up to ten minutes. Other people are not affected, so a stranger cannot lock the family out. Relatives in one house share a connection.
- The archive's name is visible on the sign-in page. Nothing else is.
- The password is stored only as a salted hash. Cloudflare, as the host, could technically reach the archive's contents, as with any ordinary website. A family that does not want that can use route B, where the file is encrypted before it is uploaded.

### The inbox

On the live site, **Add to the archive** sends a relative's photographs, documents and note to a private inbox inside the site. Only people who have the family password can add things. `python3 tools/inbox.py my-family` brings new items down into `my-family/inbox/` for the assistant to read and sort (README, section 12), and `--done <id>` clears each one from the site once it is in the archive. Limits: 12 files per contribution, 8 MB per file. If a relative's connection drops, pressing the button again carries on where it stopped.

### What is in `my-family/site/`

`worker.js` and `public/` (the page and its photographs, rewritten on every publish, so a photograph removed from the archive is removed from the site), `wrangler.jsonc` and `site.json` (the site's name, its address, the one-time setup code and the key the assistant uses to collect the inbox). Keep this folder private, like the rest of `my-family/`. It never contains the family password or the Cloudflare password.

### A custom address

The free address ends in `workers.dev`. A family that owns a domain name can attach it in the Cloudflare dashboard under the Worker's **Settings → Domains & Routes**. Buying a domain is the person's own decision and purchase.

## B. Locked file on a free site

1. Open the archive (`archive.html`, or `archive.json` in the [Viewer](https://spencerlewis1.github.io/family-archive-kit/)) and go to **About**.
2. Under **Put it on the web, behind a password**, choose a family password and download the locked copy. It is named `index.html`. Put it alone in a new, empty folder.
3. Create a free Cloudflare account at https://dash.cloudflare.com/sign-up.
4. In the dashboard open **Workers & Pages**, choose **Create application**, then **Get started** under Pages, then **Drag and drop your files**. Give the project a name, drop the folder in, and choose **Deploy site**.
5. The address is `the-name.pages.dev`. Share it and the password with the family.

To update: make a new locked copy, open the project in the dashboard, choose **Create a new deployment**, and drop the new folder in.

How it protects the archive: the locked copy contains the archive encrypted with a key made from the password (AES-256-GCM, PBKDF2-SHA-256 with 310,000 rounds). The password is never stored or sent anywhere. Because the locked file itself is public, the password is the only protection: use at least three or four unrelated words. The page title shows the archive's name, so the family surname is visible to anyone who finds the address.

Cloudflare's screens change. If the buttons differ from the words above, follow https://developers.cloudflare.com/pages/get-started/direct-upload/. Any other host for static files works the same way, because the locked copy is a single ordinary web page. Cloudflare Pages accepts files up to 25 MB: with a great many photographs, use route A, which stores them separately.

## C. Just the file

`my-family/archive.html` is the whole archive. It opens in any browser, on a computer or a phone, with no internet connection. Send it only to people the family trusts, because it is not locked. Some phones and email programs show only a preview of an attached `.html` file; saving it first and then opening it in a browser works. To send a locked one instead, make the locked copy described in B and send that.

To print: open any page and use the browser's Print command. The About page has a Print button.

## What not to do

- Do not put an unlocked archive on a public address, a public GitHub repository, or a file-sharing link that anyone can open.
- Do not send the address and the password in the same message.
- Do not add living people's details to make the site "more complete". The archive hides them on purpose.

## Keeping it safe

Keep a copy of the whole `my-family/` folder somewhere else (a USB stick or the person's own cloud drive). It holds the archive, the photographs and the research notes. The website can always be rebuilt from it.
