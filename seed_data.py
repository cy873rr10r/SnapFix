"""
One-time seed script: pushes published support_article entries into
Contentstack for a fictional printer line (PX series), via the Management
API (create + publish).

Run once after creating the `support_article` content type in Contentstack:
    python seed_data.py

Deliberately leaves a few codes un-seeded (see GAP_CODES below) — those
appear in the sample test images but have no matching article, to trigger
the auto-draft demo path.
"""

from dotenv import load_dotenv

load_dotenv()

from contentstack_client import ContentstackClient, ContentstackConfig

SEED_ARTICLES = [
    {
        "title": "Error E-04: Paper Jam Sensor Fault",
        "product_code": "PX-200",
        "error_code": "E-04",
        "body": (
            "1. Power off the printer and unplug it.\n"
            "2. Open the rear access panel and remove any jammed paper, pulling gently in the "
            "direction of the paper path.\n"
            "3. Check the paper jam sensor (small black lever near the rear rollers) for debris "
            "and clean with a dry cloth.\n"
            "4. Reload paper, ensuring the stack doesn't exceed the fill line.\n"
            "5. Power on. If E-04 persists, the sensor may need replacement — contact support."
        ),
    },
    {
        "title": "Error E-07: Toner Cartridge Not Recognized",
        "product_code": "PX-200",
        "error_code": "E-07",
        "body": (
            "1. Remove the toner cartridge and check for the pull-tab seal — it must be fully "
            "removed before first use.\n"
            "2. Wipe the gold contact strip on the cartridge with a dry, lint-free cloth.\n"
            "3. Reinsert until it clicks into place.\n"
            "4. If using a refilled/third-party cartridge, note the PX-200 only recognizes "
            "cartridges with genuine contact chips.\n"
            "5. Still failing? Try a known-good cartridge to isolate a reader fault."
        ),
    },
    {
        "title": "Error E-11: Printhead Overheat",
        "product_code": "PX-200",
        "error_code": "E-11",
        "body": (
            "1. Power off and let the printer sit for 30 minutes to cool.\n"
            "2. Ensure vents on the rear and sides aren't blocked by walls or paper stacks.\n"
            "3. Check ambient temperature — PX-200 is rated for use below 32°C / 90°F.\n"
            "4. If large print jobs (100+ pages) trigger this repeatedly, split jobs into "
            "smaller batches to allow cooldown between them.\n"
            "5. Persistent overheating on light jobs indicates a fan fault — contact support."
        ),
    },
    {
        "title": "Error E-02: Paper Tray Empty",
        "product_code": "PX-350",
        "error_code": "E-02",
        "body": (
            "1. Pull out the paper tray fully and load paper, aligning it against the side guides.\n"
            "2. Confirm the tray is pushed all the way back in until it clicks.\n"
            "3. Check the paper-level sensor arm inside the tray isn't stuck (small plastic flag "
            "on the right side) — it should move freely.\n"
            "4. If the tray reads empty with paper loaded, the sensor arm likely needs cleaning "
            "or realignment."
        ),
    },
    {
        "title": "Error E-09: Wireless Connection Lost",
        "product_code": "PX-350",
        "error_code": "E-09",
        "body": (
            "1. On the printer panel, go to Settings > Network > Wi-Fi Setup Wizard.\n"
            "2. Re-select your network and re-enter the password.\n"
            "3. Confirm the printer and your device are on the same 2.4GHz/5GHz band as your "
            "router (PX-350 supports both).\n"
            "4. Move the printer closer to the router temporarily to rule out signal strength.\n"
            "5. Restart the router if the printer still won't reconnect after re-pairing."
        ),
    },
    {
        "title": "Error E-15: Firmware Update Failed",
        "product_code": "PX-350",
        "error_code": "E-15",
        "body": (
            "1. Do not power off the printer during an update attempt.\n"
            "2. Ensure the printer has a stable Wi-Fi connection before retrying "
            "Settings > Maintenance > Update Firmware.\n"
            "3. If the update repeatedly fails at the same percentage, download the firmware "
            "file from the support site and update via USB instead.\n"
            "4. After a failed update, power-cycle the printer once before retrying."
        ),
    },
    {
        "title": "Error E-03: Duplex Unit Jam",
        "product_code": "PX-500",
        "error_code": "E-03",
        "body": (
            "1. Remove the duplex (double-sided printing) unit from the back of the printer — "
            "press the release tabs on both sides.\n"
            "2. Check inside the unit and the cavity it sits in for jammed paper.\n"
            "3. Reinsert the duplex unit until it clicks fully into place.\n"
            "4. If jams recur specifically on duplex jobs, try disabling automatic duplexing for "
            "heavier paper stock (above 24lb/90gsm isn't supported for two-sided printing)."
        ),
    },
    {
        "title": "Error E-06: Ink Low Warning",
        "product_code": "PX-500",
        "error_code": "E-06",
        "body": (
            "1. This is a warning, not a hard stop — printing will continue until ink is fully "
            "depleted.\n"
            "2. Check estimated levels under Settings > Supplies.\n"
            "3. Order genuine PX-500 ink cartridges; the model does not support ink tank refill "
            "kits.\n"
            "4. If the warning appears immediately after replacing a cartridge, remove and "
            "reseat it — the level sensor may not have registered the new cartridge."
        ),
    },
    {
        "title": "Error E-12: USB Port Not Detected",
        "product_code": "PX-500",
        "error_code": "E-12",
        "body": (
            "1. Try a different USB cable — thin/low-quality cables are the most common cause.\n"
            "2. Connect directly to a computer USB port rather than through a hub.\n"
            "3. On Windows, check Device Manager for a flagged/unknown device and reinstall the "
            "PX-500 driver.\n"
            "4. On Mac, reset the printing system under System Settings > Printers & Scanners.\n"
            "5. If wireless printing works fine, this confirms the fault is USB-specific."
        ),
    },
]

# Deliberately NOT seeded — appear in sample test images to trigger the
# auto-draft ("no article found") demo path.
GAP_CODES = [
    ("PX-720", "E-21"),  # new model, no articles written yet
    ("PX-200", "E-19"),  # rare error, never documented
    ("PX-500", "E-25"),
]


def seed():
    client = ContentstackClient(ContentstackConfig())
    if not client.cfg.is_configured():
        print("Missing Contentstack credentials in .env — aborting seed.")
        return

    created = []
    for article in SEED_ARTICLES:
        entry = client.create_draft_entry(
            title=article["title"],
            body=article["body"],
            product_code=article["product_code"],
            error_code=article["error_code"],
            version=1,
        )
        uid = entry["uid"]
        client.publish_entry(uid)
        created.append((uid, article["title"]))
        print(f"  seeded + published: {article['product_code']} {article['error_code']} — {article['title']}")

    print(f"\nDone. {len(created)} published articles seeded.")
    print("\nGap codes (present in sample images, no article — will trigger auto-draft):")
    for pc, ec in GAP_CODES:
        print(f"  {pc} {ec}")


if __name__ == "__main__":
    seed()
