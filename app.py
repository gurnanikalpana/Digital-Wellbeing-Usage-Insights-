import gradio as gr
import pandas as pd
import matplotlib.pyplot as plt
from datetime import date

# In-memory "database". In Colab/ephemeral runs this will reset when you restart.
ENTRIES = []

def compute_score(screen_time_hours, pickups, bedtime_minutes, social_df, focus_sessions):
    # Basic validation & defaults
    try:
        st = float(screen_time_hours) if screen_time_hours is not None else 0.0
    except:
        st = 0.0
    pk = int(pickups) if pickups is not None else 0
    bt = int(bedtime_minutes) if bedtime_minutes is not None else 0
    fs = int(focus_sessions) if focus_sessions is not None else 0

    # Sum social minutes from dataframe if provided
    sm_total = 0
    if social_df is not None and len(social_df) > 0:
        try:
            # Expect columns: App, Minutes
            sm_total = pd.to_numeric(social_df.get("Minutes", 0), errors="coerce").fillna(0).sum()
        except Exception:
            sm_total = 0

    # Scoring heuristic (simple, transparent)
    score = 100.0
    # Screen time penalty (beyond 3h/day)
    if st > 3:
        score -= 5 * (st - 3)
    # Pickups penalty (beyond 50/day)
    if pk > 50:
        score -= 0.5 * (pk - 50)
    # Bedtime phone use penalty (beyond 30 min)
    if bt > 30:
        score -= 0.5 * (bt - 30)
    # Social media total penalty (beyond 90 min)
    if sm_total > 90:
        score -= 0.2 * (sm_total - 90)
    # Focus sessions bonus (beyond 2 sessions)
    if fs > 2:
        score += min(10, 2 * (fs - 2))

    # Clamp
    score = max(0, min(100, score))

    # Category
    if score >= 80:
        cat = "Healthy"
    elif score >= 60:
        cat = "Manageable"
    elif score >= 40:
        cat = "At Risk"
    else:
        cat = "Burnout Risk"

    # Suggestions (data-driven)
    suggestions = []
    if st > 4:
        suggestions.append("Try a 20-minute 'no-screen' block every 2 hours; use a timer.")
    if pk > 60:
        suggestions.append("Disable non-essential notifications for a day and compare pickups.")
    if bt > 45:
        suggestions.append("Park your phone outside the bedroom or use 'bedtime mode'.")
    if sm_total > 120:
        suggestions.append("Set a daily limit for the most-used app (start with 15% less than today).")
    if fs < 3:
        suggestions.append("Schedule two short (25 min) focus sessions with breaks.")

    if not suggestions:
        suggestions = ["Nice balance! Keep doing weekly check-ins to maintain awareness."]

    return score, cat, suggestions, sm_total

def plot_social_usage(social_df):
    if social_df is None or len(social_df) == 0:
        return None
    # Ensure proper types
    try:
        df = social_df.copy()
        if "App" not in df.columns or "Minutes" not in df.columns:
            return None
        df["Minutes"] = pd.to_numeric(df["Minutes"], errors="coerce").fillna(0)
        df = df.groupby("App", as_index=False)["Minutes"].sum().sort_values("Minutes", ascending=False)
        fig, ax = plt.subplots(figsize=(6,4))
        ax.bar(df["App"], df["Minutes"])
        ax.set_title("Social / App Usage (minutes)")
        ax.set_xlabel("App")
        ax.set_ylabel("Minutes")
        ax.tick_params(axis='x', rotation=45)
        fig.tight_layout()
        return fig
    except Exception:
        return None

def analyze_and_save(the_date, screen_time_hours, pickups, bedtime_minutes, social_df, focus_sessions, save_entry):
    score, cat, suggestions, sm_total = compute_score(screen_time_hours, pickups, bedtime_minutes, social_df, focus_sessions)
    chart = plot_social_usage(social_df)

    # Prepare human summary
    summary = f"Score: {score:.0f}/100  •  Status: {cat}\n"               f"Screen time: {screen_time_hours} h  |  Pickups: {pickups}  |  Bedtime use: {bedtime_minutes} min\n"               f"Social total: {int(sm_total)} min  |  Focus sessions: {focus_sessions}"

    # Save row if requested
    saved_path = None
    if save_entry:
        row = {
            "date": str(the_date) if the_date else str(date.today()),
            "screen_time_hours": float(screen_time_hours or 0),
            "pickups": int(pickups or 0),
            "bedtime_minutes": int(bedtime_minutes or 0),
            "social_minutes_total": int(sm_total or 0),
            "focus_sessions": int(focus_sessions or 0),
            "score": float(score),
            "category": cat
        }
        ENTRIES.append(row)
        # Also write CSV so user can download from Colab filesystem
        df = pd.DataFrame(ENTRIES)
        df.to_csv("wellbeing_log.csv", index=False)
        saved_path = os.path.abspath("wellbeing_log.csv")

    # Suggestions as bullet list string
    suggestions_text = "\n".join([f"- {s}" for s in suggestions])

    return summary, suggestions_text, chart, saved_path

def export_csv():
    if not ENTRIES:
        return None
    df = pd.DataFrame(ENTRIES)
    df.to_csv("wellbeing_log.csv", index=False)
    return "wellbeing_log.csv"

import os

with gr.Blocks(title="Digital Wellbeing Check") as demo:
    gr.Markdown("# 🧘 Digital Wellbeing Check\nTrack your daily digital habits and get friendly, data-driven suggestions.")
    with gr.Row():
        the_date = gr.Date(value=None, label="Date (optional)")
        screen_time_hours = gr.Number(value=3.0, label="Screen Time (hours/day)")
        pickups = gr.Number(value=40, label="Phone Pickups (per day)", precision=0)
        bedtime_minutes = gr.Number(value=20, label="Bedtime Phone Use (minutes)")
    with gr.Row():
        social_df = gr.Dataframe(
            headers=["App", "Minutes"],
            row_count=(4, "dynamic"),
            col_count=2,
            datatype=["str", "number"],
            value=[["Instagram", 30], ["YouTube", 25], ["WhatsApp", 20], ["Other", 10]],
            label="App/Social usage (minutes)"
        )
        focus_sessions = gr.Number(value=2, label="Focus Sessions (Pomodoros)")
        save_entry = gr.Checkbox(value=True, label="Save this entry to CSV (wellbeing_log.csv)")

    analyze_btn = gr.Button("Analyze")
    summary = gr.Textbox(label="Summary", interactive=False, lines=3)
    tips = gr.Textbox(label="Personalized Suggestions", interactive=False, lines=6)
    chart = gr.Plot(label="Usage Chart")
    saved_path = gr.Textbox(label="Saved CSV Path (if saved)", interactive=False)

    analyze_btn.click(
        analyze_and_save,
        inputs=[the_date, screen_time_hours, pickups, bedtime_minutes, social_df, focus_sessions, save_entry],
        outputs=[summary, tips, chart, saved_path]
    )

    gr.Markdown("### Export your log")
    export_btn = gr.Button("Export CSV")
    export_file = gr.File(label="Download wellbeing_log.csv")
    export_btn.click(fn=export_csv, inputs=None, outputs=export_file)

if __name__ == "__main__":
    demo.launch()