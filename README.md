# 🏃 Activity History Import

[![CI](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml/badge.svg)](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/beltranrengifo/activity-history-import/badges/tests.json)](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/beltranrengifo/activity-history-import/badges/coverage.json)](https://github.com/beltranrengifo/activity-history-import/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/beltranrengifo/activity-history-import)](https://github.com/beltranrengifo/activity-history-import/releases)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Español](README.es.md)

Upload your old Garmin Connect activities to Strava, so they count towards your history and Best Efforts. Connecting both accounts only syncs new activities; this tool imports the rest from your Garmin data export.

- **Yours only:** it runs on your computer with your own Strava app. No server involved.
- **Resumable:** stop it whenever you want and run it again.
- **Careful:** it skips files that are not activities, avoids duplicates and respects Strava's rate limits.

## ⚡ Quick start

```bash
git clone https://github.com/beltranrengifo/activity-history-import.git
cd activity-history-import
./activity-history-import setup
```

`setup` guides you step by step:

1. It opens the Garmin page to request your data, or adds the zip if you already have it.
2. It helps you create your Strava app and authorizes it.
3. It uploads 5 activities as a trial and, if you like the result, the rest.

It installs what it needs inside the project folder, asks before uploading anything, and can be stopped and run again at any point. The steps below explain each part, in case you prefer to do it by hand.

## ✅ Requirements

- Python 3.9 or later.
- A Strava subscription: Strava requires one to create an API app.
- macOS. Linux, or Windows through WSL, should work but has not been tested yet.
- On Linux, a keychain service such as GNOME Keyring, to save the tokens.

## 1️⃣ Request your Garmin data

1. Open <https://www.garmin.com/account/datamanagement/>. This is your Garmin account site, not the Garmin Connect settings.
2. Choose **Export Your Data** → **Request Data Export**.
3. Wait for the email: usually about 48 hours, up to 30 days. Download the zip soon, because the link expires after a few days.
4. Put it in `data/garmin_export` inside the project (create the folder if needed). Do not unzip it. Git ignores everything in `data/`.

## 2️⃣ Create your Strava app

1. Open <https://www.strava.com/settings/api>.
2. Fill in the form:
   - **Website**: `http://localhost`
   - **Authorization Callback Domain**: `localhost`
3. Upload any square image as the icon: Strava hides the credentials until you do.
4. You will need the **Client ID** and the **Client Secret**.

## 3️⃣ Choose where your credentials live

You do not have to configure anything: `login` asks for them once and keeps them in the system keychain. If you prefer another way, this is the order in which they are looked up:

| Option | How |
|---|---|
| Environment variables | `STRAVA_CLIENT_ID` and `STRAVA_CLIENT_SECRET` |
| Any password manager | `client_id_command` and `client_secret_command` in `config/local.ini` |
| LastPass | `lastpass_entry` in `config/local.ini`: Client ID as username, Client Secret as password |
| System keychain | Default: type them at `login` |

For example, with 1Password:

```ini
[credentials]
client_id_command = op read "op://Private/Strava API/username"
client_secret_command = op read "op://Private/Strava API/password"
```

`config/local.ini` is created on the first run and ignored by git. Never write the Client Secret itself in it.

## 4️⃣ Upload

> ⚠️ Strava has no sandbox: `upload` creates real activities with your default visibility, and there is no bulk undo. Check that setting in Strava and try `--limit 5` first.

| Command | What it does |
|---|---|
| `./activity-history-import setup` | Guides you through everything |
| `./activity-history-import scan` | Counts activities per year, offline |
| `./activity-history-import login` | Authorizes the app in your browser |
| `./activity-history-import upload` | Uploads whatever is pending |
| `./activity-history-import status` | Shows saved progress |
| `./activity-history-import logout` | Forgets tokens and credentials saved in the keychain |

Options for `scan` and `upload`:

- `--before 2020-01-01`: only activities **before** that date. Useful if Strava already has everything since then, because each duplicate uses up requests. Without it, everything is uploaded and Strava discards duplicates.
- `--limit 5` (`upload` only): stop after that many files.
- A folder, if the export is somewhere else: `./activity-history-import scan ~/other_folder`.

On macOS the computer stays awake during the import. The screen can turn off, but leave the lid open.

## 🤖 Ask Claude Code

The repo includes an optional skill that helps you in plain words. Open [Claude Code](https://claude.com/claude-code) in the project folder and type `/activity-history-import`, or ask:

- "What is in my Garmin export?"
- "I only want what is before 2020"
- "What does this error mean?"

It analyzes your export, which stays on your computer except for the summary Claude reads, and gives you the exact command. **You run the login and the upload yourself in a terminal**: Strava's API Policy forbids using data from its API with AI applications, so the skill is told to stay away from it.

## 📋 Results

| Result | Meaning | Next run |
|---|---|---|
| `ok` | Uploaded | Skipped |
| `duplicate` | Already in Strava | Skipped |
| `pending` | Strava is still processing it | Checked again |
| `error` | Failed | Retried |
| `not_activity` | Sleep, settings and other device files | Not uploaded |
| `excluded_folder` | In an ignored folder (`exclude_folders`) | Not uploaded |
| `out_of_range` | Outside `--before` | Not uploaded |
| `already_done` | Finished in an earlier run | Skipped |

- `INREACH` is ignored by default: it holds Garmin Explore map data, often copies of real activities.
- `The file is empty` means there is nothing to upload, usually an activity typed by hand in Garmin.

## ⏱️ Rate limits

| Strava default | Every 15 min | Per day |
|---|---|---|
| Total | 200 | 2,000 |
| Reads (everything except uploads) | 100 | 1,000 |

- Expect about 95 activities every 15 minutes, and just under 1,000 a day.
- At the 15-minute limit it waits on its own.
- At the daily limit it stops. Run the same command after midnight UTC.

## 🆘 Troubleshooting

| Message | What to do |
|---|---|
| `Export folder not found` | Create `data/garmin_export` and put the Garmin zip in it |
| `No Strava app credentials found` | Run `./activity-history-import login` in a terminal |
| `Could not read ...` | Unlock your password manager and check the entry name |
| `Not logged in` | Run `./activity-history-import login` |
| `Strava rejected the request` | Run `login` again and check your app at <https://www.strava.com/settings/api> |
| `The system keychain is not available` | Unlock it, or on Linux install a service such as GNOME Keyring |
| Wrong credentials saved | Run `logout`, then `login` |
| A Best Effort is missing | The GPS track may have gaps; you can edit the time in Strava |

## 🔒 Your data

- Activities go from your computer to Strava, and nowhere else.
- Strava tokens are kept in the system keychain.
- Of what Strava answers, only the result of each file is saved, so that the import can resume.
- The export and the progress file stay in `data/`, ignored by git.

## ⚖️ Legal

- Unofficial project, not affiliated with, endorsed or sponsored by Garmin or Strava. Their names are trademarks of their owners and are used here only to describe what the tool does.
- You use your own Strava app, so you accept the [Strava API Agreement](https://www.strava.com/legal/api) and its [API Policy](https://www.strava.com/legal/api_policy). Never share your Client Secret, and do not name your app with the word Strava.
- Upload only your own activities.
- This is not legal advice.

## 🧪 Development

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [changelog](CHANGELOG.md). What we learned about both platforms is in [docs/garmin-y-strava.md](docs/garmin-y-strava.md) (Spanish).

## 📄 License

[MIT](LICENSE)
