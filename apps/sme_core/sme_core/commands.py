"""bench commands added by sme_core.

bench --site <site> sme-import-autocount --customers debtors.xlsx --items items.xlsx [--dry-run]
bench --site <site> sme-create-racks --company "Jin BBQ Meat Sdn Bhd" --file racks.txt [--dry-run]
bench --site <site> sme-create-api-user member_app
"""

import json
from pathlib import Path

import click
from frappe.commands import get_site, pass_context


def _connect(context):
	import frappe

	site = get_site(context)
	frappe.init(site=site)
	frappe.connect()
	return frappe


def _print_report(report: dict) -> None:
	for section, data in report.items():
		click.secho(f"\n{section}", bold=True)
		if not isinstance(data, dict):
			click.echo(f"  {data}")
			continue
		for key, value in data.items():
			if isinstance(value, list):
				click.echo(f"  {key}: {len(value)}")
				for line in value[:30]:
					click.echo(f"    {line}")
				if len(value) > 30:
					click.echo(f"    ... and {len(value) - 30} more")
			else:
				click.echo(f"  {key}: {value}")


@click.command("sme-import-autocount")
@click.option(
	"--customers",
	type=click.Path(exists=True, dir_okay=False),
	help="AutoCount Debtor Listing (.xlsx or .csv)",
)
@click.option(
	"--items",
	type=click.Path(exists=True, dir_okay=False),
	help="AutoCount Stock Item Listing (.xlsx or .csv)",
)
@click.option("--dry-run", is_flag=True, help="Read and report only; write nothing")
@pass_context
def import_autocount(context, customers=None, items=None, dry_run=False):
	"""Import customers and items from AutoCount listings."""
	if not customers and not items:
		raise click.UsageError("Give --customers, --items or both.")
	frappe = _connect(context)
	try:
		frappe.set_user("Administrator")
		from sme_core.autocount.importer import run_import

		report = run_import(customers=customers, items=items, dry_run=dry_run)
		_print_report(report)
		click.secho(
			"\nDry run: nothing was written." if dry_run else "\nImport saved.",
			fg="yellow" if dry_run else "green",
		)
	finally:
		frappe.destroy()


@click.command("sme-create-racks")
@click.option("--company", required=True)
@click.option(
	"--file",
	"path",
	required=True,
	type=click.Path(exists=True, dir_okay=False),
	help="Text file, one 'site / room / rack / levels' per line",
)
@click.option("--dry-run", is_flag=True)
@pass_context
def create_racks(context, company, path, dry_run=False):
	"""Create the site / room / rack / level warehouse tree."""
	frappe = _connect(context)
	try:
		frappe.set_user("Administrator")
		from sme_core.setup.warehouses import create_rack_tree

		report = create_rack_tree(Path(path).read_text(encoding="utf-8"), company, dry_run=dry_run)
		if not dry_run:
			frappe.db.commit()
		_print_report({"racks": report})
	finally:
		frappe.destroy()


@click.command("sme-create-api-user")
@click.argument("tool", type=click.Choice(["member_app", "delivery_planner", "floorstock", "autocount"]))
@click.option("--json", "as_json", is_flag=True, help="Print the key as JSON")
@pass_context
def create_api_user(context, tool, as_json=False):
	"""Create (or reset) the API user for one outside tool and print its key once."""
	frappe = _connect(context)
	try:
		frappe.set_user("Administrator")
		from sme_core.api.users import create_or_reset_api_user

		creds = create_or_reset_api_user(tool)
		frappe.db.commit()
		if as_json:
			click.echo(json.dumps(creds))
		else:
			click.secho(
				f"API user {creds['user']} is ready. Copy this now, it is not shown again:", fg="green"
			)
			click.echo(f"  Authorization: token {creds['api_key']}:{creds['api_secret']}")
	finally:
		frappe.destroy()


@click.command("sme-problem-report")
@pass_context
def problem_report(context):
	"""Print the health checks and recent errors, ready to paste into an AI assistant."""
	frappe = _connect(context)
	try:
		frappe.set_user("Administrator")
		from sme_core.support import build_report

		click.echo(build_report())
	finally:
		frappe.destroy()


commands = [import_autocount, create_racks, create_api_user, problem_report]
