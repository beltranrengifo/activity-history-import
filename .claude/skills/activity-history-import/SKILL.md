---
name: activity-history-import
description: Guide the import of old Garmin Connect activities into Strava with this repo's ./activity-history-import command - set it up, analyze a Garmin data export offline, choose the options and get the exact command to run. Use when the user wants to import, scan or upload their Garmin history, or says things like "sube mis actividades de Garmin a Strava", "what is in my Garmin export" or "solo las anteriores a 2020".
argument-hint: "[what you want, e.g. scan, or only before 2020]"
allowed-tools: Bash(./activity-history-import scan), Bash(./activity-history-import scan *), Bash(./activity-history-import --help)
---

# Activity history import

Help the user import their Garmin history, in their language. What they asked for: $ARGUMENTS

## What you run and what the user runs

Strava's API Policy forbids using data from its API with AI applications, so stay on the local side:

- **You may run** `scan` and `--help`. They work offline and only read the Garmin export.
- **The user runs** `setup`, `login`, `upload` and `status`, in a separate terminal. Give the exact command,
  ready to paste. Do not suggest the `!` prefix, because its output would reach this conversation.
- Never run those four yourself, call the Strava API, or read `data/upload_state.json`.
- Never ask for the Client Secret or tokens. Do not ask the user to paste what `upload` prints; explain
  the results with the table below.

Run commands from the repository root, the folder with the `activity-history-import` launcher.

## From request to command

| The user wants | Command | Who |
|---|---|---|
| Start from zero | `./activity-history-import setup` | User |
| See what the export contains | `./activity-history-import scan` | You |
| Authorize the Strava app | `./activity-history-import login` | User |
| Try a few | `./activity-history-import upload --limit 5` | User |
| Upload or resume everything | `./activity-history-import upload` | User |
| Only activities before a date | add `--before YYYY-MM-DD` to `scan` or `upload` (that day is excluded) | |
| Use another folder | add its path after `scan` or `upload` | |
| Check progress | `./activity-history-import status` | User |

With no specific request, run `scan`, explain the totals and propose the next step.

## Advice to give

- The Garmin zip goes in `data/garmin_export`, without unzipping. If it is missing, `setup` helps to request it.
- Point out anything odd in the scan, such as impossible years.
- Before the first upload: activities are created with the default Strava visibility and there is no bulk undo.
  Suggest `--limit 5`, checking those in Strava, and then the rest.
- Expect about 95 activities every 15 minutes. "15-minute limit reached, waiting" is normal.
- After "Strava daily limit reached", run the same command after midnight UTC.
- Never delete `data/upload_state.json`: it is what makes resuming possible.

## Results

| Result | Meaning |
|---|---|
| `ok` | Created in Strava |
| `duplicate` | It was already in Strava |
| `pending` | Strava is still processing it; the next run checks it |
| `error` | Retried on the next run. "The file is empty" is permanent: usually an activity typed by hand |
| `not_activity` | Sleep, settings and other device files. An export has thousands |
| `excluded_folder` | Garmin Explore map data (`INREACH`), often copies of real activities |
