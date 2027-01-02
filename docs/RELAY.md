# The report box

"Send to dev" in the app makes an issue in this repo. GitHub only takes an issue from somebody with a token, and a token inside the app could be read out of it by anyone who has the app. So there's a small program in between,
[app/relay](../app/relay), that has the token and runs on Cloudflare. Their free plan is enough for it.

Until that's set up, and whenever it doesn't answer, the app opens GitHub's own "new issue" page with the report filled in. That works too, but the tester needs a GitHub account.

## Setting it up

You do this once, and a phone is fine.

1. **Make the token.** Open <https://github.com/settings/personal-access-tokens/new>. Call it "upgrade reports". Pick an expiry date you can live with, because reports stop when it runs out. Under Repository access pick "Only select repositories" and pick Pokemon-Upgrade-Project.
   Under Permissions add **Issues** and set it to **Read and write**. Leave everything else alone. Generate it and copy it.
2. **Put the program on Cloudflare.** Open <https://deploy.workers.cloudflare.com/?url=https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/tree/main/app/relay>. Sign in or make a free account, and connect GitHub when it asks. It copies the program into a small repo of yours.
   Paste the token where it asks for `GITHUB_TOKEN`, then deploy.
3. **Check it.** Open the address it gives you, which ends in `workers.dev`. It should say "Ready". If not, it says what's wrong.
4. **Tell the app.** [Edit app/relay.txt](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/edit/main/app/relay.txt) and put the address on a line of its own. Every copy of the app reads that file, so nobody needs an update. It can take a few minutes.

Don't put the token in a file, an issue or a chat. If it ever gets out, delete it on GitHub and make a new one. All it can do is write issues in this repo.

To turn the box off, take the address out of `app/relay.txt`.

## What it does

It only takes reports of up to 100 KB that look like one from the app, and writes the issue itself. Links, pictures and @names in a report turn into plain words. One address can send six in ten minutes, and everybody together 40 an hour.
The same report sent twice stays one issue. It doesn't keep anything: an address is only held in memory to count, and never ends up in the issue.

`.github/workflows/beta-report.yml` then gives the issue its label and says which earlier reports are about the same ROM.

`app/web/report.js` and `app/relay/src/worker.js` share the part that writes the issue. `tests/report.test.js` fails when they differ.
