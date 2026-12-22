# Broch squad sponsors

Builds the Squad Sponsors graphic for thebroch.online from `sponsors.ods`.

## Updating a sponsor
1. Edit the spreadsheet. Keep the headings as they are. Type `Available` for an unsold slot.
2. Save it as `sponsors.ods` and upload it here (Add file > Upload files), replacing the old one.
3. GitHub rebuilds `output/squad-sponsors.png`. The run summary (Actions tab) lists who was added, removed or changed.
4. The Squad Sponsors page loads the graphic straight from this repo, so it updates itself within about 10 minutes. Check it looks right.

This repo is public: don't put anything private in the spreadsheet.

If a heading is missing or a name is listed twice, the run fails with the reason and the old graphic stays.

## Other files
- `output/sponsors.json`: the same list, for other bots to read. `null` means available.
- `build.py`: the title, price and contact email are at the top.

## Run it yourself
    pip install -r requirements.txt
    python build.py
