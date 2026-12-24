---
name: garmin-to-strava
description: Import old Garmin Connect activities into Strava with this repo's ./garmin-to-strava command - check a Garmin data export, authorize the Strava app, upload activities, resume an import or explain its results. Use when the user wants to upload, scan, resume or check their Garmin history, or says things like "sube mis actividades de Garmin a Strava", "how is the import going" or "solo las anteriores a 2020".
argument-hint: "[scan | login | upload | status] [folder] [before YYYY-MM-DD] [first N]"
allowed-tools: Bash(./garmin-to-strava scan), Bash(./garmin-to-strava scan *), Bash(./garmin-to-strava status)
---

# Garmin to Strava

Run the importer for the user and explain the results, in the user's language.
What they asked for: $ARGUMENTS

Run every command from the repository root, the folder with the `garmin-to-strava` launcher.
The first run installs its dependencies in `.venv`.

## From request to command

| The user wants | Command |
|---|---|
| See what the export contains | `./garmin-to-strava scan` |
| Authorize the Strava app | `./garmin-to-strava login` |
| Try a few | `./garmin-to-strava upload --limit 5` |
| Only activities before a date | add `--before YYYY-MM-DD` to `scan` or `upload` (that day is excluded) |
| Upload or resume everything | `./garmin-to-strava upload` |
| Use another folder | add its path after `scan` or `upload` |
| Check progress | `./garmin-to-strava status` |
| Forget saved tokens and credentials | `./garmin-to-strava logout` |

With no specific request, run `status` and `scan`, then propose the next step.

## Full import

1. **Export.** The Garmin zip goes in `data/garmin_export`, without unzipping. If it is missing, point
   the user to https://www.garmin.com/account/datamanagement/ ("Export Your Data"). It can take days,
   and the download link expires soon.
2. **Scan.** Show the totals per year. Point out anything odd, such as impossible years.
3. **Login.** Only needed once. If it answers that there are no credentials, the user must run
   `./garmin-to-strava login` in their own terminal: it asks for the secret with hidden input.
   Otherwise run it with a timeout of at least 5 minutes, because it waits for the browser.
4. **Trial.** Tell the user that uploads use their default Strava visibility and that there is no bulk
   undo. Once they agree, upload with `--limit 5` and share the links:
   `https://www.strava.com/activities/<id>`.
5. **Everything.** Ask the user to check those activities, visibility included, and wait for a clear yes.
   Then run the upload in the background; on macOS, as `caffeinate -i ./garmin-to-strava upload`.
   Expect about 95 activities every 15 minutes. "15-minute limit reached, waiting" is normal.
6. **Summary.** Explain the final counts and list the files with errors.

## Results

- `ok`: created. `duplicate`: already in Strava. Neither is sent again.
- `pending`: Strava is still processing it. The next run checks it.
- `error`: retried on the next run. "The file is empty" is permanent: usually an activity typed by hand
  in Garmin, with nothing to upload.
- `not_activity`: sleep, settings and other device files. A Garmin export has thousands.
- `excluded_folder`: map data from Garmin Explore (`INREACH`), often copies of real activities.
- "Strava daily limit reached": run the same command after midnight UTC.

## Rules

- Never ask for the Client Secret or tokens in the chat, and never print, read or store them.
- Never start a second upload while one is running: check with `pgrep -f "garmin_to_strava upload"`.
- Never delete `data/upload_state.json`: it is what makes resuming possible.
- `upload` creates real activities. Never run it just to test something.
