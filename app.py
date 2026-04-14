import random
from typing import Any, Dict, List

import gradio as gr
import pandas as pd
import nflreadpy as nfl


SEASON = 2025
REQUIRED_POSITIONS = ["QB", "RB", "WR", "TE"]


def _find_first_existing_column(df: pd.DataFrame, candidates: List[str]) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise ValueError(f"Could not find any of these columns: {candidates}")


def render_action_message(message: str, kind: str = "error") -> str:
    if not message:
        return ""

    colors = {
        "error": "#b91c1c",
        "success": "#166534",
        "info": "#1d4ed8",
    }

    bg_colors = {
        "error": "#fee2e2",
        "success": "#dcfce7",
        "info": "#dbeafe",
    }

    return f"""
    <div style="
        padding: 10px 12px;
        border-radius: 8px;
        font-weight: 600;
        color: {colors[kind]};
        background: {bg_colors[kind]};
        border: 1px solid {colors[kind]};
        margin-bottom: 8px;
    ">
        {message}
    </div>
    """


def calculate_fantasy_score(row: pd.Series) -> float:
    return round(
        row.get("passing_yards", 0) / 25
        + row.get("passing_tds", 0) * 4
        - row.get("interceptions", 0) * 2
        + row.get("rushing_yards", 0) / 10
        + row.get("rushing_tds", 0) * 6
        + row.get("receptions", 0)
        + row.get("receiving_yards", 0) / 10
        + row.get("receiving_tds", 0) * 6,
        2,
    )


def assign_letter_grade(row: pd.Series) -> str:
    rank = int(row["pos_rank"])
    pos = row["position"]

    if pos == "QB":
        return "A" if rank <= 3 else "B" if rank <= 6 else "C" if rank <= 10 else "D" if rank <= 14 else "F"
    if pos == "RB":
        return "A" if rank <= 8 else "B" if rank <= 16 else "C" if rank <= 24 else "D" if rank <= 32 else "F"
    if pos == "WR":
        return "A" if rank <= 10 else "B" if rank <= 20 else "C" if rank <= 30 else "D" if rank <= 40 else "F"
    if pos == "TE":
        return "A" if rank <= 3 else "B" if rank <= 6 else "C" if rank <= 10 else "D" if rank <= 14 else "F"

    return "F"


# Data loading
def load_and_prepare_player_data(season: int = SEASON) -> pd.DataFrame:
    raw = nfl.load_player_stats([season])
    df = raw.to_pandas() if hasattr(raw, "to_pandas") else pd.DataFrame(raw)

    if df.empty:
        raise ValueError("No player data was returned.")

    name_col = _find_first_existing_column(df, ["player_display_name", "player_name", "full_name", "name"])
    pos_col = _find_first_existing_column(df, ["position", "position_group", "pos"])
    team_col = _find_first_existing_column(df, ["recent_team", "team", "posteam", "club_code"])

    stat_map = {
        "passing_yards": ["passing_yards", "pass_yards"],
        "passing_tds": ["passing_tds", "pass_tds", "passing_touchdowns"],
        "interceptions": ["interceptions", "pass_int", "passing_ints"],
        "rushing_yards": ["rushing_yards", "rush_yards"],
        "rushing_tds": ["rushing_tds", "rush_tds"],
        "receptions": ["receptions", "rec"],
        "receiving_yards": ["receiving_yards", "rec_yards"],
        "receiving_tds": ["receiving_tds", "rec_tds"],
    }

    prepared = pd.DataFrame()
    prepared["player_name"] = df[name_col].astype(str)
    prepared["position"] = df[pos_col].astype(str).str.upper()
    prepared["team"] = df[team_col].astype(str)

    for new_col, candidates in stat_map.items():
        existing = next((c for c in candidates if c in df.columns), None)
        if existing:
            prepared[new_col] = pd.to_numeric(df[existing], errors="coerce").fillna(0)
        else:
            prepared[new_col] = 0

    prepared = prepared[prepared["position"].isin(REQUIRED_POSITIONS)].copy()
    prepared = prepared.drop_duplicates(subset=["player_name", "position", "team"])
    prepared["fantasy_score"] = prepared.apply(calculate_fantasy_score, axis=1)
    prepared = prepared[prepared["fantasy_score"] > 0].copy()

    # Rank players only against others at the same position
    prepared["pos_rank"] = (
        prepared.groupby("position")["fantasy_score"]
        .rank(method="dense", ascending=False)
        .astype(int)
    )

    prepared["grade"] = prepared.apply(assign_letter_grade, axis=1)

    prepared = prepared.sort_values(
        ["position", "fantasy_score", "player_name"],
        ascending=[True, False, True]
    ).reset_index(drop=True)

    return prepared


PLAYER_DATA_CACHE: pd.DataFrame | None = None


# Filtering
def get_team_choices(df: pd.DataFrame) -> List[str]:
    teams = sorted(df["team"].dropna().astype(str).unique().tolist())
    return ["All Teams"] + teams


def filter_players(position_filter, team_filter, min_score):
    global PLAYER_DATA_CACHE

    if PLAYER_DATA_CACHE is None or PLAYER_DATA_CACHE.empty:
        return pd.DataFrame(columns=["player_name", "team", "position", "fantasy_score", "pos_rank", "grade"])

    df = PLAYER_DATA_CACHE.copy()

    try:
        min_score = float(min_score)
    except Exception:
        min_score = 0.0

    if min_score < 0:
        min_score = 0.0
    if min_score > 1000:
        min_score = 1000.0

    if position_filter != "All":
        df = df[df["position"] == position_filter]

    if team_filter != "All Teams":
        df = df[df["team"] == team_filter]

    df = df[df["fantasy_score"] >= min_score]

    return df[
        ["player_name", "team", "position", "fantasy_score", "pos_rank", "grade"]
    ].sort_values(
        ["position", "fantasy_score", "player_name"],
        ascending=[True, False, True]
    ).reset_index(drop=True)


# Team logic
def empty_team() -> Dict[str, str | None]:
    return {"QB": None, "RB1": None, "RB2": None, "WR1": None, "WR2": None, "TE": None}


def team_df(team: Dict[str, str | None]) -> pd.DataFrame:
    return pd.DataFrame([{"slot": k, "player": v or ""} for k, v in team.items()])


def next_slot(team: Dict[str, str | None], pos: str) -> str | None:
    if pos == "QB":
        return "QB" if not team["QB"] else None
    if pos == "RB":
        return "RB1" if not team["RB1"] else "RB2" if not team["RB2"] else None
    if pos == "WR":
        return "WR1" if not team["WR1"] else "WR2" if not team["WR2"] else None
    if pos == "TE":
        return "TE" if not team["TE"] else None
    return None


def append_hist(hist: str, msg: str) -> str:
    return msg if not hist else hist + "\n" + msg


def get_open_positions(team: Dict[str, str | None]) -> List[str]:
    open_pos = []
    if next_slot(team, "QB"):
        open_pos.append("QB")
    if next_slot(team, "RB"):
        open_pos.append("RB")
    if next_slot(team, "WR"):
        open_pos.append("WR")
    if next_slot(team, "TE"):
        open_pos.append("TE")
    return open_pos


def team_complete(team: Dict[str, str | None]) -> bool:
    return all(team.values())


# Merge sort
def build_pick_record(df: pd.DataFrame, slot: str, position: str, player_name: str) -> Dict[str, Any]:
    match = df[(df["position"] == position) & (df["player_name"] == player_name)]
    row = match.iloc[0]

    # Lower positional rank means a stronger player,
    # so convert it into a larger quality score for sorting.
    pick_quality_score = 1000 - float(row["pos_rank"])

    return {
        "slot": slot,
        "position": row["position"],
        "player_name": row["player_name"],
        "team": row["team"],
        "fantasy_score": float(row["fantasy_score"]),
        "pos_rank": int(row["pos_rank"]),
        "grade": row["grade"],
        "pick_quality_score": pick_quality_score,
    }

def merge_sort_picks(items: List[Dict[str, Any]], steps: List[str]) -> List[Dict[str, Any]]:
    # Base case: a list of length 0 or 1 is already sorted
    if len(items) <= 1:
        return items

    # Split the list into two halves
    mid = len(items) // 2
    left = items[:mid]
    right = items[mid:]

    steps.append(
        f"Split into left = {[p['slot'] + ':' + p['player_name'] for p in left]} "
        f"and right = {[p['slot'] + ':' + p['player_name'] for p in right]}"
    )

    # sort both halves
    sorted_left = merge_sort_picks(left, steps)
    sorted_right = merge_sort_picks(right, steps)

    # Merge the two sorted halves into one sorted list
    return merge(sorted_left, sorted_right, steps)


def merge(left: List[Dict[str, Any]], right: List[Dict[str, Any]], steps: List[str]) -> List[Dict[str, Any]]:
    merged = []
    i = 0
    j = 0

    # Compare the front item of each list and place the better one first
    while i < len(left) and j < len(right):
        l = left[i]
        r = right[j]

        steps.append(
            f"Compare {l['player_name']} ({l['slot']}, quality {l['pick_quality_score']:.2f}) "
            f"vs {r['player_name']} ({r['slot']}, quality {r['pick_quality_score']:.2f})"
        )

        if l["pick_quality_score"] >= r["pick_quality_score"]:
            merged.append(l)
            steps.append(f"Place {l['player_name']} first")
            i += 1
        else:
            merged.append(r)
            steps.append(f"Place {r['player_name']} first")
            j += 1

    # Once one side runs out, add the remaining items from the other side
    while i < len(left):
        merged.append(left[i])
        steps.append(f"Add remaining left item: {left[i]['player_name']}")
        i += 1

    while j < len(right):
        merged.append(right[j])
        steps.append(f"Add remaining right item: {right[j]['player_name']}")
        j += 1

    return merged


def grade_to_points(letter: str) -> float:
    return {"A": 4.0, "B": 3.0, "C": 2.0, "D": 1.0, "F": 0.0}.get(letter, 0.0)


def points_to_letter(avg_points: float) -> str:
    if avg_points >= 3.7:
        return "A"
    if avg_points >= 2.7:
        return "B"
    if avg_points >= 1.7:
        return "C"
    if avg_points >= 0.7:
        return "D"
    return "F"

# Table selection
def autofill_selected_player(table_data, evt: gr.SelectData):
    if table_data is None:
        return ""

    try:
        df = table_data if isinstance(table_data, pd.DataFrame) else pd.DataFrame(table_data)
        row_index = evt.index[0] if isinstance(evt.index, (list, tuple)) else evt.index

        if row_index is None or row_index >= len(df):
            return ""

        return str(df.iloc[row_index]["player_name"]) if "player_name" in df.columns else ""
    except Exception:
        return ""

# Actions
def load_data():
    global PLAYER_DATA_CACHE

    try:
        PLAYER_DATA_CACHE = load_and_prepare_player_data()
        teams = get_team_choices(PLAYER_DATA_CACHE)
        t = empty_team()

        return (
            "Data Loaded",
            PLAYER_DATA_CACHE[["player_name", "team", "position", "fantasy_score", "pos_rank", "grade"]],
            t,
            team_df(t),
            "",
            gr.Dropdown(choices=teams, value="All Teams"),
            render_action_message("Loaded successfully.", "success")
        )
    except Exception as e:
        t = empty_team()
        return (
            f"Error loading data: {e}",
            pd.DataFrame(columns=["player_name", "team", "position", "fantasy_score", "pos_rank", "grade"]),
            t,
            team_df(t),
            "",
            gr.Dropdown(choices=["All Teams"], value="All Teams"),
            render_action_message(f"Error loading data: {e}", "error")
        )


def draft(name, team, hist):
    global PLAYER_DATA_CACHE

    if PLAYER_DATA_CACHE is None or PLAYER_DATA_CACHE.empty:
        return team, team_df(team), hist, render_action_message("Load data first.", "error"), ""

    if not name or name.strip() == "":
        return team, team_df(team), hist, render_action_message("Enter a name.", "error"), ""

    name = name.strip()

    row = PLAYER_DATA_CACHE[PLAYER_DATA_CACHE["player_name"] == name]
    if row.empty:
        return team, team_df(team), hist, render_action_message("Invalid player.", "error"), ""

    pos = row.iloc[0]["position"]

    if name in team.values():
        return team, team_df(team), hist, render_action_message("Duplicate player.", "error"), ""

    slot = next_slot(team, pos)
    if not slot:
        return team, team_df(team), hist, render_action_message("No slot available for that position.", "error"), ""

    new_team = dict(team)
    new_team[slot] = name
    hist = append_hist(hist, f"{name} -> {slot}")

    return new_team, team_df(new_team), hist, render_action_message("Drafted.", "success"), ""


def random_pick(team, hist):
    global PLAYER_DATA_CACHE

    if PLAYER_DATA_CACHE is None or PLAYER_DATA_CACHE.empty:
        return team, team_df(team), hist, render_action_message("Load data first.", "error")

    open_pos = get_open_positions(team)
    if not open_pos:
        return team, team_df(team), hist, render_action_message("Team full.", "error")

    pos = random.choice(open_pos)
    df = PLAYER_DATA_CACHE[PLAYER_DATA_CACHE["position"] == pos]
    df = df[~df["player_name"].isin([v for v in team.values() if v])]

    if df.empty:
        return team, team_df(team), hist, render_action_message("No player available.", "error")

    row = df.sample(1).iloc[0]
    name = row["player_name"]

    slot = next_slot(team, pos)
    new_team = dict(team)
    new_team[slot] = name
    hist = append_hist(hist, f"Random {name} -> {slot}")

    return new_team, team_df(new_team), hist, render_action_message("Random drafted.", "success")


def clear():
    t = empty_team()
    return t, team_df(t), "", pd.DataFrame(), "", "", "", render_action_message("Cleared.", "info")


def evaluate(team, current_results, current_summary, current_steps):
    global PLAYER_DATA_CACHE

    if PLAYER_DATA_CACHE is None or PLAYER_DATA_CACHE.empty:
        return current_results, current_summary, current_steps, render_action_message("Load data first.", "error")

    if not team_complete(team):
        return current_results, current_summary, current_steps, render_action_message("Complete your team first.", "error")

    picks = [
        build_pick_record(PLAYER_DATA_CACHE, "QB", "QB", team["QB"]),
        build_pick_record(PLAYER_DATA_CACHE, "RB1", "RB", team["RB1"]),
        build_pick_record(PLAYER_DATA_CACHE, "RB2", "RB", team["RB2"]),
        build_pick_record(PLAYER_DATA_CACHE, "WR1", "WR", team["WR1"]),
        build_pick_record(PLAYER_DATA_CACHE, "WR2", "WR", team["WR2"]),
        build_pick_record(PLAYER_DATA_CACHE, "TE", "TE", team["TE"]),
    ]

    steps = []
    sorted_picks = merge_sort_picks(picks, steps)

    results_df = pd.DataFrame(sorted_picks)[
        ["slot", "position", "player_name", "team", "fantasy_score", "pos_rank", "grade"]
    ].copy()
    results_df.insert(0, "sorted_order", range(1, len(results_df) + 1))

    avg_points = sum(grade_to_points(p["grade"]) for p in sorted_picks) / len(sorted_picks)
    overall_grade = points_to_letter(avg_points)

    summary = (
        f"Overall Team Grade: {overall_grade}\n"
        f"Average Grade Points: {avg_points:.2f}\n\n"
        f"Best Pick: {sorted_picks[0]['slot']} - {sorted_picks[0]['player_name']} ({sorted_picks[0]['grade']})\n"
        f"Worst Pick: {sorted_picks[-1]['slot']} - {sorted_picks[-1]['player_name']} ({sorted_picks[-1]['grade']})"
    )

    steps_text = "\n".join(f"Step {i + 1}: {step}" for i, step in enumerate(steps))

    return results_df, summary, steps_text, render_action_message("Team graded successfully.", "success")


# UI
with gr.Blocks(title="NFL Fantasy Draft Grader") as demo:
    team_state = gr.State(empty_team())

    gr.Markdown(
        """
        # NFL Fantasy Draft Grader

        Load real NFL player stats, filter the player pool, click a player row to auto-fill the name box, draft players into your team, and then grade your full team.
        """
    )

    with gr.Row():
        load_btn = gr.Button("Load Data")
        clear_btn = gr.Button("Clear Team")

    status = gr.Textbox(label="Data Status", interactive=False)
    msg = gr.HTML()

    with gr.Row():
        with gr.Column(scale=3):
            gr.Markdown("## Player Pool")

            with gr.Row():
                pos = gr.Dropdown(["All", "QB", "RB", "WR", "TE"], value="All", label="Position Filter")
                team_filter = gr.Dropdown(["All Teams"], value="All Teams", label="Team Filter")
                min_score = gr.Number(value=0, precision=0, label="Show Players With Fantasy Score At Least")

            table = gr.Dataframe(label="Available Players", interactive=False)

            name = gr.Textbox(
                label="Selected Player Name",
                placeholder="Click a player row in the table, or type a name manually"
            )

            draft_btn = gr.Button("Draft Selected Player", variant="primary")
            rand_btn = gr.Button("Random Select")

        with gr.Column(scale=2):
            gr.Markdown("## My Team")
            team_table = gr.Dataframe(label="My Team", interactive=False)
            history = gr.Textbox(label="Draft Status", lines=10, interactive=False)

    evaluate_btn = gr.Button("Grade My Team")

    results_table = gr.Dataframe(label="Sorted Picks (Best to Worst)", interactive=False)
    summary_box = gr.Textbox(label="Team Summary", lines=6, interactive=False)
    steps_box = gr.Textbox(label="Merge Sort Steps", lines=18, interactive=False)

    load_btn.click(
        load_data,
        [],
        [status, table, team_state, team_table, history, team_filter, msg]
    )

    pos.change(filter_players, [pos, team_filter, min_score], [table])
    team_filter.change(filter_players, [pos, team_filter, min_score], [table])
    min_score.input(filter_players, [pos, team_filter, min_score], [table])

    table.select(
        autofill_selected_player,
        inputs=[table],
        outputs=[name]
    )

    draft_btn.click(
        draft,
        [name, team_state, history],
        [team_state, team_table, history, msg, name]
    )

    rand_btn.click(
        random_pick,
        [team_state, history],
        [team_state, team_table, history, msg]
    )

    clear_btn.click(
        clear,
        [],
        [team_state, team_table, history, results_table, summary_box, steps_box, name, msg]
    )

    evaluate_btn.click(
        evaluate,
        [team_state, results_table, summary_box, steps_box],
        [results_table, summary_box, steps_box, msg]
    )

if __name__ == "__main__":
    demo.launch()
