# If something goes wrong

## "I can't open links"

Some assistants cannot read web pages. Do this instead:

1. Open [the copy page](https://spencerlewis1.github.io/family-archive-kit/start.html) and press **Copy**.
2. Paste into your assistant.
3. Type **Start**.

(If the Copy button does not work in your browser, open [START-PROMPT.txt](../START-PROMPT.txt), select all of it, and copy it by hand.)

It contains the same instructions as the link.

## The assistant just describes the kit instead of starting

Type: `Follow the "AI START HERE" section of that page. Start.`

## The assistant asks a lot of questions

Type: `Use what you have and keep going. Continue.`

## The assistant says it has no memory of my archive

In a new chat, attach your saved `archive.json` and `PROGRESS.md`, paste the kit link, and type **Continue**. If you never saved them, look in the earlier chat for the last "archive.json" block and copy it into a file with that name.

## I can't see my archive

- Open your **Family Archive** folder and double-click **Family Archive.html**. If it is not there, tell your assistant: "Please put my archive at the top of my folder." (The original is `archive.html`, inside the kit folder, in **my-family**.)
- If you only have `archive.json`, open the [Viewer](https://spencerlewis1.github.io/family-archive-kit/) and drop the file onto the page. Nothing is uploaded: it opens on your own device. Then use About → "Download as one file". If the archive has photographs, choose them at the same time as `archive.json`.
- If the Viewer says part of the file is missing, the copy was cut short. Tell your assistant: "The Viewer could not open archive.json. Please check it and give it to me again."
- If your phone shows a blank page or only text, save the file first and open it in Safari or Chrome, or use a computer.

## The assistant found something that is wrong

Type `Fix:` and say what is wrong. Example: `Fix: that is a different John Carter. Ours was born in Leeds.`

## The assistant says a record site needs a sign-in

Sign in to that site yourself in your browser (a free account), then type **Continue**. Never give the assistant your password.

## The assistant wants to pay for something or email someone

It should not. Type: `Follow the rules in the kit: do not pay, sign up, or contact anyone. Continue.`

## The research has stalled

Type **Status** to see what is unproven. Then help with what only you can do: ask an older relative, look at the backs of photographs, find certificates, family Bibles, funeral cards or old letters. Add what you learn with `Add:`.

## I want to start over

Rename or move your old `archive.json`, then type **Start**.

## The assistant says it cannot save files or build the website

It needs permission to use a folder on your computer. See "Step 1" in the [README](../README.md): in the Claude desktop app, click **+** in the message box and choose **Add folder**; in the ChatGPT desktop app, choose **Work** and open your folder. Assistants in a web browser or on a phone cannot do this, so they will give you a file to open in the [Viewer](https://spencerlewis1.github.io/family-archive-kit/) instead.

## Publishing stopped part-way

- **"Needs Node.js"**: install the LTS version from [nodejs.org](https://nodejs.org) (a normal installer), then type **Publish** again.
- **"Needs sign-in"**: create your free Cloudflare account at [dash.cloudflare.com/sign-up](https://dash.cloudflare.com/sign-up), confirm the email they send, then type **Publish** again and click **Allow** when a browser window asks.
- **You clicked Allow but the window says the page cannot be reached**: tell your assistant "use the sign-in code instead".
- **"Needs email confirmed"**: click the link in the email from Cloudflare (look in spam), then type **Publish** again.
- **"Stop, not locked"**: do not share the address. Let your assistant follow the message.
- **It asks for a payment card**: you are on the wrong page. The free plan needs no card. Go back to the dashboard home.
- **The address shows an error for the first minute**: a brand-new address can take a minute or two to start working. Wait and reload.

## I forgot the family password

Tell your assistant: "I forgot the family password." It will give you a new setup link (or, if you used a locked file, you make a new locked copy with a new password and upload it again). Nothing in the archive is lost.

## A relative cannot open the archive

Check they have the exact address and the exact password (capital letters matter). They can tick **Show what I type** to see it. After five wrong tries they must wait half a minute, a little longer each time; other people are not affected. The site keeps them signed in for 30 days on each device.

## A photograph is missing from the archive

Ask your assistant: "Were any photos left out when you built the archive?" The usual reasons are an iPhone HEIC picture (open it on the computer and save it as JPG), a very large file, or someone living in the picture: those are kept out on purpose.

## My assistant says the archive has errors

That is the kit checking its work, for example a child born before their parent. Type: `Fix every error the validator lists, then build again.` Your last good archive stays as it was until then.

## I want the newest version of the kit

Type: `Update the kit to the newest version and keep my-family exactly as it is.` Copy your **Family Archive** folder somewhere safe first.

## A relative added a photo but it is not in the archive

Things added through **Add to the archive** wait in an inbox until your assistant sorts them. Type **Continue**. If your archive is a single file or a locked file rather than the live site, the relative's device saved a small contribution file: they need to send that file to you, and you give it to your assistant.

## For the technically minded

- `python3 tools/validate.py my-family/archive.json` lists every problem in the archive.
- `python3 tools/build.py my-family` rebuilds `my-family/archive.html`.
- `python3 tools/inbox.py my-family` collects what relatives have added; `python3 tools/publish.py my-family` publishes.
- On Windows, write `py -3` instead of `python3`.
- The Python tools need only Python 3.8 or later. Publishing also needs Node.js, which runs Cloudflare's `wrangler` tool through `npx` without installing it permanently.
