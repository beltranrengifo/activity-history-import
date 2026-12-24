# 🏃 Garmin → Strava

[Español](README.es.md)

Upload your old Garmin Connect activities to Strava, so they count towards your history and Best Efforts. Connecting both accounts only syncs new activities; this tool imports the rest from your Garmin data export.

- **Yours only:** it runs on your computer with your own Strava app. No server involved.
- **Resumable:** stop it whenever you want and run it again.
- **Careful:** it skips files that are not activities, avoids duplicates and respects Strava's rate limits.

## ⚡ Quick start

1. Request your Garmin data and put the zip in `data/garmin_export`.
2. Create a Strava app.
3. From the project folder:

```bash
./garmin-to-strava scan             # see what is there; uploads nothing
./garmin-to-strava login            # authorize the app; first time only
./garmin-to-strava upload --limit 5 # try a few activities
./garmin-to-strava upload           # upload everything
```

Prefer not to type commands? [Use it from Claude Code](#-use-it-from-claude-code).

## ✅ Requirements

- Python 3.9 or later.
- A Strava subscription: Strava requires one to create an API app.
- macOS. Linux, or Windows through WSL, should work but has not been tested.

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
| `./garmin-to-strava scan` | Counts activities per year, offline |
| `./garmin-to-strava login` | Authorizes the app in your browser |
| `./garmin-to-strava upload` | Uploads whatever is pending |
| `./garmin-to-strava status` | Shows saved progress |
| `./garmin-to-strava logout` | Forgets tokens and credentials saved in the keychain |

Options for `scan` and `upload`:

- `--before 2020-01-01`: only activities **before** that date. Useful if Strava already has everything since then, because each duplicate uses up requests. Without it, everything is uploaded and Strava discards duplicates.
- `--limit 5` (`upload` only): stop after that many files.
- A folder, if the export is somewhere else: `./garmin-to-strava scan ~/other_folder`.

On macOS, keep the computer awake during a long import. The screen can turn off, but leave the lid open:

```bash
caffeinate -i ./garmin-to-strava upload
```

## 🤖 Use it from Claude Code

The repo includes a skill, so you can ask in plain words instead of typing commands:

1. Open [Claude Code](https://claude.com/claude-code) in the project folder.
2. Type `/garmin-to-strava`, or just say what you want:

| You say | It runs |
|---|---|
| `/garmin-to-strava` | A summary and the next step |
| "What is in my Garmin export?" | `scan` |
| "Try the first 5" | `upload --limit 5` |
| "Upload only what is before 2020" | `upload --before 2020-01-01` |
| "How is it going?" | `status` |

- Claude is told to ask you before uploading everything, and never to ask for your Client Secret.
- If you type your credentials by hand, run the first `./garmin-to-strava login` yourself in a terminal.
- It has to run on your computer. It does not work in the claude.ai chat or in cloud sessions, which cannot reach your files, browser or keychain.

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
| `No Strava app credentials found` | Run `./garmin-to-strava login` in a terminal |
| `Could not read ...` | Unlock your password manager and check the entry name |
| `Not logged in` | Run `./garmin-to-strava login` |
| `Strava rejected the request` | Run `login` again and check your app at <https://www.strava.com/settings/api> |
| Wrong credentials saved | Run `logout`, then `login` |
| A Best Effort is missing | The GPS track may have gaps; you can edit the time in Strava |

## 🔒 Your data

- Activities go from your computer to Strava, and nowhere else.
- Strava tokens are kept in the system keychain.
- The export and the progress file stay in `data/`, ignored by git.

## 🧪 Development

```bash
.venv/bin/pytest
```

The tests use synthetic files and a local fake of the Strava API: no account, credentials or connection needed. What we learned about both platforms is in [docs/garmin-y-strava.md](docs/garmin-y-strava.md) (Spanish).

## 📄 License

[MIT](LICENSE). Unofficial project, not affiliated with Garmin or Strava.
