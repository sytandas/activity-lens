# job is to take the folder of fit file and analyze
"""
Run:    python folder-analyze.py path/to/folder
"""
import sys
from pathlib import Path

import fitdecode
import matplotlib.pyplot as plt
import pandas as pd


# read the file
def read_session(path):
    """Return the summary of each running session in a FIT file.
    A FIT file is a series of messages. "record" messages are the
    moment-by-moment samples; "session" messages are the totals.
    """
    runs = []
    with fitdecode.FitReader(path) as fit:
        for frame in fit:
            if frame.frame_type != fitdecode.FIT_FRAME_DATA or frame.name != "session":
                continue

            def get(name):
                return frame.get_value(name, fallback=None)

            if get("sport") != "running":
                continue

            cadence = get("avg_running_cadence") or get("avg_cadence")
            runs.append({
                "file": path.name,
                "date": get("start_time"),  # stored in UTC
                "km": (get("total_distance") or 0) / 1000,
                "minutes": (get("total_timer_time") or 0) / 60,
                "avg_hr": get("avg_heart_rate"),
                # FIT counts one leg, so double it for steps per minute
                "cadence": cadence * 2 if cadence else None,
                "ascent_m": get("total_ascent"),
            })
    return runs


# read the whole folder
def load_folder(folder):
    runs = []
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix.lower() != ".fit":
            continue
        try:
            runs.extend(read_session(path))
        except Exception as error:  # one bad file shouldn't stop the rest
            print(f"Skipped {path.name}: {error}")

    if not runs:
        sys.exit("No running activities found.")

    df = pd.DataFrame(runs)
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df = df[df["km"] > 0].sort_values("date")
    df["pace"] = df["minutes"] / df["km"]  # minutes per km
    return df


# summarize by week
def weekly_summary(df):
    weekly = df.set_index("date").resample("W").agg(
        {"km": "sum", "minutes": "sum", "file": "count"}
    )
    return weekly.rename(columns={"file": "runs"})


# draw
def plot(df, weekly, out_file):
    fig, axes = plt.subplots(3, 1, figsize=(10, 11))

    axes[0].bar(weekly.index, weekly["km"], width=5)
    axes[0].set_title("Weekly distance (km)")

    axes[1].plot(df["date"], df["pace"], "o")
    axes[1].set_title("Average pace (min/km, higher on chart = faster)")
    axes[1].invert_yaxis()

    axes[2].plot(df["date"], df["avg_hr"].astype(float), "o", color="red")
    axes[2].set_title("Average heart rate (bpm)")

    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(out_file, dpi=120)


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else Path.cwd()
    df = load_folder(folder)
    weekly = weekly_summary(df)

    print(f"{len(df)} runs, {df['km'].sum():.1f} km, "
          f"{df['minutes'].sum() / 60:.1f} hours")
    print("\nLast 8 weeks:")
    print(weekly.tail(8).round(1))

    df.to_csv("runs.csv", index=False)
    plot(df, weekly, "running_report.png")
    print("\nSaved runs.csv and running_report.png")


if __name__ == "__main__":
    main()