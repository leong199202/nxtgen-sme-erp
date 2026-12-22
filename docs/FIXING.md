# Fixing problems

For the owner, and for any AI assistant or helper the owner asks.

## Step 1: get a problem report

| If... | Do this |
| --- | --- |
| The system opens | SME Settings > **Help > Check system health**. If something is red, **Help > Copy problem report for AI**, paste it into your AI assistant, and add what you were doing. |
| The system does not open | On the office PC: `sudo /opt/nxtgen-erp/deploy/office-pc/problem-report.sh`, copy everything it prints into your AI assistant. |
| A worker's phone shows an error | Write down which screen and what it said, then do the row above. |

The report removes passwords, API keys, emails and phone numbers. Read it once
before sending in case a customer name appears in an error.

## Step 2: for the AI or helper

1. Read `AGENTS.md` (rules), `docs/ARCHITECTURE.md` (where things are), then this file.
2. Reproduce in the sandbox, never on the office PC: `./dev/sandbox.sh up`, load
   demo data, make the change, run `./dev/check.sh`.
3. Ship the fix as a pull request with a plain-words `CHANGES.md` entry; the
   owner installs it with `update.sh` (which backs up first and rolls back on failure).
4. Before any step that changes the owner's data (restore, delete, cancel), say
   what it does and wait for a yes.

## Common problems

| What you see | Likely cause | Fix |
| --- | --- | --- |
| Nothing opens at the office address | PC off, network cable out, containers stopped | Restart the PC and wait 3 minutes. Still down: run `problem-report.sh`, look at "Containers". |
| "Automatic jobs ran in the last hour" is red | Scheduler container stopped or disabled | `sudo docker compose --env-file .env -f compose.yml up -d scheduler` in `deploy/office-pc`; check `bench --site <site> enable-scheduler`. |
| "A backup was made in the last 2 days" is red | USB drive unplugged or full; cron not installed | Plug in the drive, run `sudo deploy/office-pc/backup.sh`, read `/var/log/nxtgen-erp-backup.log`. |
| "No stuck requests" is red | An outside tool sent something ERPNext refused (unknown item, closed period...) | Open **Integration Inbox**, filter Status = Gave up, read **Last error**. Fix the cause (for example add the missing item), then press **Try again now** on that row. |
| Member app or Delivery Planner says 401 | Wrong or rotated API key | `bench --site <site> sme-create-api-user <tool>` prints a new key; put it in the tool. |
| Tool says "This API key may not call that endpoint" | The tool is calling another tool's endpoint prefix | Check the endpoint name; each tool has its own prefix (`api/v1.py`, `ENDPOINT_ROLES`). |
| Worker sees "Too many wrong PINs" | 5 wrong PINs, locked 15 minutes | A supervisor opens the worker's **SME Floor Worker** record and sets a new PIN (that clears the lock). |
| Worker cannot sign in, "Ask your supervisor" | The user is disabled, has no SME Floor Worker role, or has a manager role | Fix the roles on the User; managers sign in with a password, not a PIN. |
| Floor app shows old screens after an update | Phone cached the old app | Close and reopen the app twice; the app updates itself on the next load. |
| QR scan does nothing | Camera permission refused, or label damaged | Allow the camera in the phone's browser settings, or tap the rack plate instead. |
| Rack missing from the floor app | Rack has no rack code, or is disabled | Re-run **Racks > Create racks** on SME Settings; check the warehouse's "Rack code" field. |
| AutoCount import skips rows | Missing code or name, duplicate, or inactive in AutoCount | The **Check files** report lists every skipped row and why. Column names not recognised: add the spelling to `CUSTOMER_ALIASES` / `ITEM_ALIASES` in `autocount/importer.py` with a test. |
| `update.sh` says it went back to the previous version | A database update (migrate) failed | Nothing is lost. Run `problem-report.sh` and give it to your AI or helper with the update.sh output. |
| Reading a photo says the AI is not available, or misreads handwriting | AI helper is Off or unreachable, or the model is too small for Tamil or messy handwriting | SME AI Settings > Test connection. A bigger model (Claude API) reads Tamil and messy handwriting best. Always check the draft; doubtful numbers are marked. |

## Useful commands (office PC, inside `deploy/office-pc`)

```
sudo docker compose --env-file .env -f compose.yml ps            # what is running
sudo docker compose --env-file .env -f compose.yml logs --tail 100 backend
sudo docker compose --env-file .env -f compose.yml exec backend bench --site erp.localhost sme-problem-report
sudo ./backup.sh        sudo ./restore.sh        sudo ./update.sh
```

## Useful commands (sandbox)

```
./dev/sandbox.sh up | serve | test | shell | down
./dev/check.sh            # every check, run before committing
```
