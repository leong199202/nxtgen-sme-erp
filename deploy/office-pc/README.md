# Setting up the office PC

This puts NxtGen SME ERP on one PC in the office. Staff open it in a web
browser on the office network; phones on the office Wi-Fi open the floor app.
The person setting it up needs to type a few commands once; after that the
owner never needs the command line.

## What you need

- A PC that stays on: 4 processor cores, 8 GB memory, an SSD with 40 GB free
  or more. A small "mini PC" is fine.
- **Ubuntu 24.04 LTS** installed on it (the free Ubuntu Server or Desktop).
- A wired network cable to the office router, and a small UPS so short power
  cuts do not switch it off.
- A USB drive for nightly backups (recommended).

## Install (about 20 minutes)

1. On the PC, open Terminal and get the system:

   ```
   sudo apt install -y git
   sudo git clone https://github.com/leong199202/nxtgen-sme-erp.git /opt/nxtgen-erp
   ```

2. Run the installer and answer its three questions:

   ```
   sudo /opt/nxtgen-erp/deploy/office-pc/install.sh
   ```

   - Business name: as on your invoices.
   - Backups: the folder of your USB drive (for example `/media/usb/erp-backups`),
     or press Enter to keep them on the PC.
   - Tunnel token: press Enter for now. It is only needed when the member app
     or Delivery Planner must reach the system from outside the office.

3. At the end it shows the address to open (for example `http://192.168.1.20/`)
   and where the Administrator password is saved. Print it, keep it safe,
   then delete the file.

4. Give the PC a fixed address in the router (DHCP reservation), so the
   address never changes.

## After installing

1. Open the address in a browser, sign in as Administrator, and finish the
   short ERPNext setup (country Malaysia, currency MYR).
2. Open **SME Settings**:
   - pick the company,
   - type the rack list and press **Racks > Create racks**,
   - attach AutoCount's Debtor and Stock Item listings (exported to Excel) and
     press **AutoCount > Check files**, then **Import now**.
3. For each floor worker: create a User with the role **SME Floor Worker**,
   then an **SME Floor Worker** record with their photo, language and PIN.
4. On each phone, open `http://<address>/floor` and "Add to Home screen".

## Everyday care

| Task | How |
| --- | --- |
| Backups | Automatic every night at 1 am. Log: `/var/log/nxtgen-erp-backup.log` |
| Update to a new version | `sudo /opt/nxtgen-erp/deploy/office-pc/update.sh` (backs up first, rolls back if it fails) |
| Put a backup back | `sudo /opt/nxtgen-erp/deploy/office-pc/restore.sh` (pick the day from a list) |
| Restart everything | Restart the PC. Everything starts by itself. |

## Letting the member app and Delivery Planner in (tunnel)

1. In a free Cloudflare account: Zero Trust > Networks > Tunnels > Create a tunnel
   (type Cloudflared). Copy the token.
2. Add a public hostname (for example `api.yourcompany.com`) with service
   `http://api-gateway:8080`. Do not point it anywhere else.
3. Put the token in `/opt/nxtgen-erp/deploy/office-pc/.env` as `TUNNEL_TOKEN=...`
   and run `install.sh` again.

Only `/api/method/sme_core.api.v1.ping`, `submit` and `status` pass through;
the ERPNext desk and the floor app stay inside the office. See `docs/security.md`.
