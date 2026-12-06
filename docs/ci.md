# CI

Three workflows live in `.github/workflows/`.

- `tests.yml`: runs `python -m pytest tests -q` on every push and pull request, on Python 3.10 and 3.13. A second job does
  `pip install .` in a clean virtualenv and checks that the `upc` command runs and that the data and the two packs came with it.
  It needs nothing from you.
- `decomps.yml`: builds vanilla FireRed from pret/pokefirered, exports it into the expansion, builds the result and boots it.
  It is slow and it needs no secret.
- `real-roms.yml`: runs the tests that need real ROMs, and ports the clean FireRed v1.1 with `--no-build` (that step does a real
  vanilla build of pokefirered, a few minutes). It does nothing until the secret `TEST_ROMS_TOKEN` exists. Without it the run
  goes green and prints "TEST_ROMS_TOKEN is not set, so the ROM-backed tests are skipped", so a green tick there means nothing
  until the token is in.

I have not seen `real-roms.yml` run with the token, because there is no token yet. The steps in it are the ones I ran by hand,
but treat the first run as the test.

## Making the TEST_ROMS_TOKEN secret

The ROMs sit in the private repo `xbaconator9000x/TESTING-ENVIRONMENT`. The workflow clones it with a token that can only read
that one repo.

1. On GitHub, click your profile picture, then **Settings**.
2. Scroll to the bottom of the left menu: **Developer settings**, then **Personal access tokens**, then **Fine-grained tokens**.
3. Click **Generate new token**.
4. **Token name**: `upc test roms`. **Expiration**: 1 year is the longest GitHub offers for most accounts. Put a reminder in your calendar,
   because the workflow quietly skips again when the token expires.
5. **Resource owner**: `xbaconator9000x`.
6. **Repository access**: choose **Only select repositories**, then pick `TESTING-ENVIRONMENT` and nothing else.
7. **Permissions**, **Repository permissions**: set **Contents** to **Read-only**. Leave everything else at No access
   (Metadata read-only gets added by itself).
8. Click **Generate token** and copy it straight away. GitHub shows it once.
9. Open the public repo `xbaconator9000x/Pokemon-Upgrade-Project`, then **Settings**, **Secrets and variables**, **Actions**,
   **New repository secret**.
10. **Name**: `TEST_ROMS_TOKEN` (exactly). **Secret**: paste the token. Click **Add secret**.
11. Go to the **Actions** tab, pick **real-roms**, click **Run workflow** on `main`.

How to tell it worked: the "Skip when there is no token" step is skipped, "Fetch the clean ROMs" runs, and the "Test" step ends with
fewer skipped tests than the plain `tests` run (the ROM-backed ones now run). If "Fetch the clean ROMs" fails with a 404, the token
cannot see the repo: redo step 6. If the v1.1 file is not found, the file name in `TESTING-ENVIRONMENT` no longer matches the pattern
in the workflow (`*Fire Red*V1.1*.gba`).

The ROMs the workflow looks for in `TESTING-ENVIRONMENT`: a FireRed v1.0 file with `Squirrels` in the name, and a FireRed v1.1 file
with `Fire Red` and `V1.1` in the name.
