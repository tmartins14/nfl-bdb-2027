# Read the Clip: technical packet

*Companion notebook to the Kaggle Writeup "Read the Clip, Not Just the Stopwatch". It is for a club's analytics staff: how every number was made, what was fixed in advance, what came after, and what the data can't support.*

**How to read the labels.** Every result is tagged one of two ways:
- **Pre-registered:** fixed before any Combine measure was joined to a game outcome, and run once under a code lock.
- **Post-lock, exploratory:** computed after the lock. It describes; it doesn't confirm.

**Where the numbers come from.** Section 2b recomputes the main result (0.42) and its comparisons from the raw Combine and game tracking, here in the notebook. Every other number is read from a `results/*.json` file, attached as a dataset and written by the script named in each section.

```python
import json
import os
from pathlib import Path

def findFolder(marker, *places):
    """The first folder that holds `marker`: the given places, then anything attached to this Kaggle notebook."""
    for d in places:
        if d and (Path(d) / marker).exists():
            return Path(d)
    for hit in sorted(Path("/kaggle/input").rglob(marker)):
        return hit.parent
    raise FileNotFoundError(f"{marker} not found: attach the dataset that holds it (see section 12)")

R = findFolder("speed-carry.json", "results")

def J(name):
    return json.loads((R / name).read_text())

def show(*names):
    """Display figures from results/figures."""
    from IPython.display import Image, display
    for name in names:
        display(Image(filename=str(R / "figures" / name), width=900))

carry, meter, queue = J("speed-carry.json"), J("film-meter.json"), J("film-queue.json")
validity, numbers, bh = J("queue-validity.json"), J("writeup-numbers.json"), J("bh-family.json")
print("pre-registered code commit:", queue["code_commit"][:7])
```

## 1. Figure map

| Writeup figure | What it shows | Produced by | Status |
|---|---|---|---|
| F1 (round 9b): the race and Sunday | Animated left: McMillan's and Thrash's chosen Combine forties as a race by distance (Tyler, 2026-11-28; a clock race would show a gap the official forties don't, because tracking times them at 4.46 s and 4.74 s from the first frame at 1 yd/s), each a straight lane with a running top-speed readout above both speed curves. Static right: the Sunday panel below. Same numbers; no new analysis | `notebooks/fig_race_sunday.py` → `f1_race_sunday.gif` | Post-lock, exploratory; pair picked on Combine data first |
| Notebook only since round 9b: F1 (round 9): same forty, two days | Static two panels: McMillan's and Thrash's Combine clips by yards run (dotted lines at each one's mean top speed over his attempts, gap 0.20 yd/s), then their average Sunday vertical peaks with game-bootstrap intervals (0.45, 0.12 to 0.69) against the 0.13 the forty-held slope predicts (`same-forty-pair.json`, `hero-routes.json` `peak_dots`, `clip-edge-yards.json`). Same numbers as the GIF below; no new analysis | `notebooks/fig_hero_static.py` → `f1_same_forty_two_days.png` | Post-lock, exploratory; pair picked on Combine data first |
| Notebook only since round 9: the F1 hero GIF, same forty, different clip | A rule-picked pair with near-identical stopwatch forties, raced on distance, ending (round 4) on a drawn Sunday frame, then a ghost beat (round 6: on McMillan's rule-picked targeted late-throw post, 2024 week 16 vs DAL, `hero-routes.json` `ghost_targeted`, trailing 0.327 yd; 2 qualifying reps, tie to the earlier game; the round-5 ghost below is superseded). Round 5 ghost: on McMillan's rule-picked late-throw rep: a receiver with Thrash's clip speed runs 0.126 yd/s slower once McMillan reaches 95% of his peak (the forty-held Sunday difference, `clip-edge-yards.json`), trailing 0.36 yd at the ball's arrival (`hero-routes.json` `ghost`; arrival is his position at pass_arrived, he was not targeted); both players' average vertical peaks with game-bootstrap intervals and their gap, 0.45 yd/s (0.12 to 0.69; `results/hero-routes.json` `peak_dots`, used by the figure despite that block's older 'not used' note). Round 3 re-picked late-throw reps (`late_throw_routes`, rule `docs/task-history/2026-11-23-r3-hero-late-reps.md`): McMillan 8 qualifying, Thrash 2; Thrash's pick read as a clear-out (scout), so Tyler dropped those reps; built by `notebooks/fig_race_routes.py`) | `notebooks/fig_same_forty.py`, from `same_forty_pair.py` and `same-forty-clips.json` | Post-lock, exploratory, rule written first, pick committed before the join |
| Notebook only: Monday page, Odunze hero and review log (`f5_monday_page.png`, `f1_hero_odunze.gif`). Since round 9 the coaching PDF uses McMillan instead: his week-8 rep (page 1 and 2 card), his 2024 week-8 Monday page (`film_card.py f5 --hero-key 2024102706-3539-57213`, `COACH_FIGS=1`) and his 2024 review log (`writeup_figures.py f7 --player 57213 --season 2024`) | Film clips on real reps | `notebooks/film_card.py f5`, `f1 --anchor v1` | Post-lock, exploratory |
| F2 runway | Time at throw minus time to top speed, all vertical reps | `notebooks/figs_evidence.py f2`, from `writeup_numbers.py` | Post-lock, exploratory |
| F3 carry scatter | The pre-registered test | `writeup_figures.py f3`, from `speed_carry_stage2.py` | Pre-registered |
| F4 comparison | Tracked top speed vs stopwatch, ten split, pick, NGS | `writeup_figures.py f4` | Mixed (marked on the figure) |
| Notebook only: Ferguson pacer clip (`f1_hero.gif`, `results/anchor-v2.json`) | Terrance Ferguson's 32-yard go catch beside the pacer | `notebooks/film_card.py f1 --anchor v2` | Post-lock, exploratory; outcome-based pick made after results were seen |
| Notebook only: meter stability (`f6_stability.png`) | Q-E1 meter repeatability | `notebooks/figs_evidence.py f6`, from `queue_validity.py` | Post-lock, exploratory, rule written first |
| F5 forty vs clip | Official forty against tracked Combine top speed, 79 players: correlation WR −0.83, TE −0.88; a typical receiver sits 0.16 yd/s (WR) off his position's line; same-forty pairs differ by a median 0.15 and up to 0.63 yd/s (`results/forty-vs-clip.json`) | `notebooks/forty_vs_clip.py`; `notebooks/fig_forty_vs_clip.py` | Post-lock, descriptive; Combine data only |
| Notebook only: same-forty pairs test | 97 pairs: does the faster clip peak higher on Sunday? 62 of 97 (64%, 47% to 80%) (`results/same-forty-pairs.json`) | `notebooks/same_forty_pairs.py --stage pairs` then `--stage sunday`; `notebooks/fig_same_forty_pairs.py` | Post-lock, exploratory; rule written first (`ca89b7b`) |
| F6 review log GIF | Jalen McMillan's 2024 review log, redrawn in round 9b with each scored rep as one boxed group of three cells (`writeup_figures.drawWeekReps`; the Combine-forty opening is dropped), with the log faded and only the picked rep's three blocks (release, stem, finish) outlined (round 9; it used to outline the whole week, "one of these 3"), then that rep with the pacer (`results/mcmillan-pick.json`) | `notebooks/fig6_pick.py --nfl-id 57213 --season 2024`, `notebooks/fig7_legette_gif.py --nfl-id 57213 --season 2024` | Post-lock, exploratory; rep rule written first (`ca89b7b`) |
| T2 Speed as he's used (T1 before round 9) | Top and bottom 5 by Speed Carry | `notebooks/leaderboard.py` | Post-lock, exploratory |
| Notebook only (moved from the writeup in round 3): Wednesday table | Call pattern → film question → drill → lever | Football reasoning, no numbers | — |

**The writeup's six figures, in order:**

```python
show("f1_race_sunday.gif", "f2_runway.png", "f3_combine_speed_carries.png",
     "f4_what_carries.png", "f5_forty_vs_clip.png", "f7_mcmillan_log.gif")
```

**The main notebook-only figures:** the static two-day hero, the ghost race, the same-forty pairs, the Monday page, the season strip, meter stability and the "where they disagree" card.

```python
show("f1_same_forty_two_days.png", "f1_race_routes.gif", "f5_same_forty_pairs.png", "f5_monday_page.png",
     "f7_season_strip.png", "f6_stability.png", "qe3_disagreement_pair.png")
```

## 2. Data and who is in it

- **Data.** NFL Big Data Bowl 2027: 10 Hz Combine tracking (2023–25 classes) and 10 Hz regular-season game tracking (2023–25).
- **Who is tracked in games.** Game tracking includes only Combine-tracked players. Every player here is in his first three seasons, and most defenders on any play are not tracked.
- **Who is in the sample.** Combine WR and TE with at least 2 usable forty attempts and at least 10 regular-season vertical routes (GO, POST, CORNER, WHEEL): **79 players** (58 WR, 21 TE). They ran **10,908** vertical routes.
- **What counts as a route.** The play isn't nullified, the player is tracked at least 2 s after the snap, and the route-window peak is defined.
- **Paths.** The repository scripts read data through `bowl.paths.rawDataDir()`. This notebook finds the attached competition data itself.

```python
p = carry["results"]["primary"]
print("n =", p["n"], p["by_position"])
```

## 2b. The main result, recomputed from the tracking data

These cells start from the competition's CSV files and use nothing saved. They follow the locked test's definitions and must land on the same 79 players and the same correlation; the last cell stops with an error if they don't.

**Combine side.** For every forty clip: find the start (the last frame at or under 0.5 yd/s before he first passes 1 yd/s), smooth speed over 5 frames, and take the peak. Average his clips; he needs at least 2.

```python
import numpy as np
import polars as pl

RAW = findFolder("combine_tracking.csv", os.environ.get("BDB_DATA_DIR"), "data/raw")
KEY, PLAY = ["game_id", "play_id", "nfl_id"], ["game_id", "play_id"]

def clipTopSpeed(s):
    """Peak of the 5-frame smoothed speed from the start of the run; None if he never starts."""
    run = np.where(s >= 1.0)[0]
    if len(s) < 5 or len(run) == 0:
        return None
    still = np.where(s[:run[0]] <= 0.5)[0]
    start = int(still[-1]) if len(still) else 0
    ones = np.ones(5)
    smooth = np.convolve(s, ones, mode="same") / np.convolve(np.ones(len(s)), ones, mode="same")
    return float(smooth[start:].max())

forties = (pl.scan_csv(RAW / "combine_tracking.csv", null_values=["NA"], infer_schema_length=20000)
           .filter((pl.col("entity_type") == "PLAYER") & (pl.col("drill_name") == "FORTY_YARD_DASH"))
           .select("nfl_id", "event_id", "attempt", "time", "s").collect().sort("nfl_id", "event_id", "attempt", "time"))
clips = [{"nfl_id": k[0], "top": clipTopSpeed(g["s"].to_numpy())}
         for k, g in forties.group_by(["nfl_id", "event_id", "attempt"], maintain_order=True)]
combine = (pl.DataFrame(clips).drop_nulls("top").group_by("nfl_id").agg(pl.len().alias("clips"), pl.col("top").mean().alias("clip_top_speed"))
           .join(pl.read_csv(RAW / "combine_results.csv", null_values=["NA"]).select("nfl_id", "draft_year", "combine_position", "forty", "ten_yd_split", "ngs_athleticism_score"), on="nfl_id")
           .join(pl.read_csv(RAW / "players.csv", null_values=["NA"]).select("nfl_id", "display_name", "draft_overall_pick"), on="nfl_id")
           .filter(pl.col("combine_position").is_in(["WR", "TE"])))
print(combine.height, "receivers and tight ends with a usable forty clip")
```

**Game side.** For every regular-season vertical route: his peak speed from the snap to the ball's arrival (snap + 6 s if there is no arrival). Speeds are put on a common scale within season and position, then averaged per player; he needs at least 10 routes. This reads about 2 GB, one season at a time.

```python
def seasonPeaks(season):
    """Peak speed from snap to arrival for every tracked player on every play of a season."""
    track = (pl.scan_csv(RAW / f"game_tracking_{season}.csv", null_values=["NA"], schema_overrides={"time": pl.Utf8, "event": pl.Utf8})
             .select(*KEY, "s", "event", pl.col("time").str.to_datetime("%Y-%m-%dT%H:%M:%S%.f").alias("t")))
    first = lambda name: pl.col("t").filter(pl.col("event") == name).min()
    events = (track.filter(pl.col("event").is_in(["ball_snap", "pass_arrived"])).group_by(PLAY)
              .agg(first("ball_snap").alias("snap"), first("pass_arrived").alias("arrived"))
              .filter(pl.col("snap").is_not_null())
              .with_columns(pl.coalesce("arrived", pl.col("snap") + pl.duration(seconds=6)).alias("end")).collect())
    return (track.join(events.lazy(), on=PLAY).filter(pl.col("t") >= pl.col("snap")).group_by(KEY)
            .agg(pl.col("s").filter(pl.col("t") <= pl.col("end")).max().alias("peak"),
                 (pl.col("t").max() >= pl.col("snap").first() + pl.duration(seconds=2)).alias("tracked_2s"))
            .filter(pl.col("tracked_2s") & pl.col("peak").is_not_null())
            .with_columns(pl.lit(season).alias("season")).collect(engine="streaming"))

regular = pl.read_csv(RAW / "games.csv", null_values=["NA"]).filter(pl.col("season_type") == "REG").select("game_id")
routes = (pl.scan_csv(RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
          .filter((pl.col("play_nullified_by_penalty") != "Y") & pl.col("route_ran").is_in(["GO", "POST", "CORNER", "WHEEL"]))
          .select(KEY).collect().join(regular, on="game_id"))
positions = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"]).select("nfl_id", "combine_position").filter(pl.col("combine_position").is_in(["WR", "TE"]))
verticals = pl.concat([seasonPeaks(y).join(routes, on=KEY).join(positions, on="nfl_id") for y in (2023, 2024, 2025)])
verticals = verticals.filter(pl.len().over("nfl_id") >= 10)
group = ["season", "combine_position"]
sunday = (verticals.with_columns(((pl.col("peak") - pl.col("peak").mean().over(group)) / pl.col("peak").std().over(group)).alias("z"))
          .group_by("nfl_id").agg(pl.len().alias("routes"), pl.col("z").mean().alias("sunday_peak")))
players = combine.filter(pl.col("clips") >= 2).join(sunday, on="nfl_id").sort("nfl_id")
print(players.height, "players,", players["routes"].sum(), "vertical routes")
```

**The link.** The correlation between the two, comparing players with others at the same position and from the same Combine class. The interval resamples players 2,000 times.

```python
def linkTo(feature, d, beyond=()):
    """Correlation of `feature` with Sunday peak speed, given position, class and any columns in `beyond`."""
    dummies = [(d[c] == v).cast(pl.Float64).to_numpy() for c in ("combine_position", "draft_year") for v in sorted(d[c].unique().to_list())[1:]]
    F = np.column_stack([np.ones(d.height), *dummies, *[d[c].to_numpy().astype(float) for c in beyond]])
    a, b = (v - F @ np.linalg.lstsq(F, v, rcond=None)[0] for v in (d[feature].to_numpy().astype(float), d["sunday_peak"].to_numpy()))
    return float(a @ b / np.sqrt((a @ a) * (b @ b)))

r = linkTo("clip_top_speed", players)
rng = np.random.default_rng(20261118)
draws = [linkTo("clip_top_speed", players[rng.integers(0, players.height, players.height).tolist()]) for _ in range(2000)]
print(f"clip top speed -> Sunday peak speed: r = {r:.2f}, 95% range {np.percentile(draws, 2.5):.2f} to {np.percentile(draws, 97.5):.2f}")
print(f"official forty -> Sunday peak speed: r = {-linkTo('forty', players):.2f} (sign flipped: faster is positive)")
print(f"ten-yard split -> Sunday peak speed: r = {-linkTo('ten_yd_split', players):.2f} (sign flipped)")

saved = carry["results"]["primary"]
assert players.height == saved["n"] and abs(r - saved["r"]) < 1e-4, "the recomputed result differs from the locked one"
print("matches the locked result:", saved["n"], "players, r", round(saved["r"], 4))
```

## 3. The pre-registration

- **Order of work.**
  1. The test, its population, the outcome, five sensitivities and six pre-written verdicts were committed.
  2. Outcome-blind power simulations on the real Combine values with simulated outcomes: 2,000 × 2,000 (`results/speed-carry-sim.json`).
  3. A shuffled-outcome dry run.
  4. A lock file (`docs/prereg/speed-carry.lock`) pinning code commit `8ebddd1` and the hash of the player-id set.
- **The lock.** The Stage 2 scripts refuse to run unless `notebooks/` and `src/` match the locked commit byte for byte. Stage 2 ran at `1b9e0a7`, whose code is identical to `8ebddd1`.
- **What the simulations told me before the data.**
  - At n = 79, the 95% interval is about ±0.21.
  - "Carries weakly" (detectable and bounded below 0.3) was unreachable, so it was never a possible claim.
- **The six verdicts, in plain words.**
  - Lower end above 0.3: carries.
  - Lower end between 0 and 0.3, and the corrected upper end at least 0.3: carries, strength not settled.
  - Detectable but bounded below 0.3: carries weakly.
  - Two "no detectable carry" variants.
  - Unexpected sign.
  - If any of four sensitivities flips the sign, the verdict drops one step.

```python
print(carry["results"]["wording"])
```

### Disclosure: this is the eleventh test
None of the ten earlier pre-registered tests reached its pre-written verdict or survived BH (VSP had raw p 0.043, C-prime 0.073). Tests listed at p = 1.0 died at a pre-registered gate (for example a feature-reliability gate) before an effect was estimated, and the pre-registration counts a test that dies at a gate as p = 1 (`docs/task-history/2026-11-11-vsrp-zrange-prereg.md`). They are listed with their p-values and adjusted together by Benjamini-Hochberg, at m = 11 for the confirmatory family, at m = 12 with the descriptive #12 shown alongside, at m = 13 adding the revision's separation check (§4, `notebooks/bh_family.py`), at m = 14 adding speed to completion (test 14, §10b), and at m = 16 adding Rule E's deep targets and completion (tests 15 and 16, §10b; Speed Carry's adjusted p is 0.016). The adjusted p is reported, not required.

```python
ruleE = J("rule-e-outcomes.json")
for f, fam in [(f, bh[f]) for f in ("primary_family", "alongside_m12", "alongside_m13")] + [("all 16 tests", ruleE["bh_family_m16"])]:
    print(f, "m =", fam["m"])
    for t in fam["tests"]:
        print(f"  {t['test']:<40} p={t['p']:.3f}  BH={t['bh_adjusted_p']:.3f}")
```

## 3b. How I kept myself honest

In round 4 the writeup's process wording was cut to one sentence in §2 ("How I Tested It"), so the method speaks through intervals, checks and baselines. Everything removed is kept here, word for word, so nothing is lost. The status of every figure:
- **Locked test:** Speed Carry (#11) and its four checks (notebook §4).
- **Post-lock and exploratory, each written down and approved before it ran:** in the writeup, Figures 1, 2 and 5; Figure 4's added (hollow) comparisons; §3's yards; §4 (separation, test 13; speed to completion, test 14; deep targets and completion beyond the forty, tests 15 and 16); §5 (Speed Carry table); and §6 (the pacer).

- Abstract (round 3): "Does the Combine's tracking clip say anything the stopwatch doesn't about how fast a receiver will play on Sunday? I used 79 Combine-tracked receivers and tight ends (2023–25 classes) and their 10,908 regular-season vertical routes. The top speed in a receiver's Combine clip goes with his peak speed on verticals (correlation 0.42, against 0.30 for the stopwatch time). It still adds 0.32 beyond the stopwatch, the ten-yard split, draft slot and the NGS score, and the last two show no detectable link on their own. Whether that speed gets him open isn't settled. From it I build Speed Carry, which sorts receivers by whether they play above or below their Combine speed, and the pacer, a film-room prototype. For a team looking for a deep threat in rounds 2 and 3, the clip is worth reading alongside the time, as a tiebreaker: on a deep ball where the ball waits, the typical same-forty gap is worth about a quarter-yard of ground, not separation."
- Figure 1 caption (round 3): "Same stopwatch, different clip: Jalen McMillan (4.47) and Jamari Thrash (4.46), paired from Combine data by a rule fixed beforehand, drawn by distance through their clips; McMillan's top speed is 0.20 yd/s higher over all attempts. On Sunday, over all their verticals, his peaks run 0.45 yd/s higher (0.12 to 0.69); the 79-player slope expects about 0.13 of that."
- Writeup §2 "Pre-Registration" (round 3): "Before joining any Combine number to a game number, I wrote down the test and six possible verdicts, then locked the code. It was my eleventh pre-registered test on these data; none of the first ten reached its verdict. Adjusted across all 13 tests, its p is 0.013 (its raw p sits at the bootstrap's floor). Everything after the lock (Figures 1, 2 and 5, Figure 4's hollow marks, §3's yards, §4, §5 and §6) is labelled exploratory, and each piece was written down before it ran (the yards slope was amended once, before a re-run)."
- Writeup §3 (round 3): "Within position, faster Combine receivers reach higher peaks on verticals. The correlation is **0.42 (95% range 0.24 to 0.57)**; corrected for measurement noise, 0.47 (0.27 to 0.64). That lands on the verdict I had written in advance: it carries, and how strongly is not settled. All four checks that could have downgraded it keep it (0.36 to 0.46): drafted only, rookie season only, single-attempt players added, deployment controlled."
- Writeup §3 yards paragraph (round 3), with the post-lock note that the yards slope was amended once, before a re-run: "**In Yards, the Edge Is Small.** On deep balls where the ball waited, a median 2.6 s (middle half 2.0 to 3.6) passes between first reaching 95% of his peak and the ball's arrival. Over it, the median same-forty gap (0.15 yd/s) is 0.4 yards; holding the forty fixed, about 0.25 carries to Sunday (0.08 to 0.43, slope uncertainty only), 1.0 for the largest gap. That is ground, not separation (defenders aren't tracked): a tiebreaker."
- Figure 4 caption (round 3): "Hollow marks: added after the lock."
- Writeup §4 (round 3): "Faster on Sunday is only half a football answer: a coordinator wants to know whether it gets a receiver open. So I wrote down one more test before running it. It re-tests, on these late throws, a separation null I had already seen on all deep verticals. On deep routes thrown late enough for top speed to matter (1,534 reps, a fixed time per position), does Combine top speed go with his separation at the throw? Separation was picked as the one outcome settled between him and his defender, not by the quarterback's choice; target rate, air yards and yards per route measure usage or depth, or were already too noisy. **As an added exploratory look (test 13), it isn't settled at 59 players (r 0.05, −0.15 to 0.25).** I report it as is and tried no second outcome."
- Figure 6 caption (round 3): "I made him the example after seeing his Sunday results; a rule written beforehand picked the rep."
- Writeup §7 Limits (round 3): "My locked film rule failed as a filter (it flagged 1,343 of the 1,349 reps it kept), so the pacer's calls replaced it."
- Writeup §7 Limits (round 3): "Every test, rule and miss is in the notebook."

- Figure 1 caption, ghost sentence (round 6 to round 8; the GIF moved to the notebook in round 9): "On a late post thrown to him, a receiver with Thrash's clip speed would be expected to trail by 0.33 yd (0.11 to 0.56), about a foot, when the ball arrived."
- Writeup §6 (round 3 to round 8): "the position group does most of the scoring, and his forty is mostly the reference line" and "short of my pre-set bar, so it is a prototype review aid".
- Writeup §3 yards paragraph (to round 9): "The same slope expects about 0.13 yd/s of McMillan's 0.45 (Figure 1), so McMillan shows the idea; the slope gives the size to expect." (Figure 1's caption keeps the 0.13.)
- Figure 5 caption (to round 9): "Figure 4's 0.32 credits that leftover."
- Table 1 caption (to round 9): "A tiebreaker, not a draft grade."
- Writeup §7 (to round 9): "Every test and miss is in the notebook." (§2 says it.)
- Figure 6 (to round 9): the GIF opened on McMillan's Combine forty, "His forty becomes the pacer in the rep that follows"; the forty now runs in Figure 1's race.
- Writeup §5 Gut Check (to round 4): "Film: Bell's verticals thrown after he could reach top speed (still gaining at 20 yards?); Rice's, split by throws before and after that point (low only on early throws points to role)."

## 4. Speed Carry (#11), pre-registered

- **Feature:** the mean forty top speed (yd/s) over usable attempts. Reliability as used is 0.95.
- **Outcome:** the peak speed on each vertical route from the snap to the pass's arrival (snap + 6 s if none). It is z-scored within season × position, then averaged per player. Week-to-week reliability is 0.84.
- **Estimate:** the partial correlation given position and Combine-class fixed effects, with a 2,000-draw player bootstrap.

```python
p = carry["results"]["primary"]
print(f"r = {p['r']:.2f} [{p['r_lo95']:.2f}, {p['r_hi95']:.2f}]  (99.5%: [{p['r_lo995']:.2f}, {p['r_hi995']:.2f}])")
print(f"disattenuated rho = {p['rho']:.2f} [{p['rho_lo95']:.2f}, {p['rho_hi95']:.2f}]")
for k, s in carry["results"]["sensitivities"].items():
    print(f"  {k:<28} n={s['n']:<3} r={s['r']:.2f} [{s['r_lo95']:.2f}, {s['r_hi95']:.2f}]")
```

**Result.** r = 0.42 [0.24, 0.57], n 79. The pre-written verdict: "carries; at least r = 0.24, strength not resolved". The four sign-flip sensitivities keep the verdict, and none flips the sign. The beyond-stopwatch sensitivity is interval only: 0.32 [0.07, 0.52].

**What the outcome is not.** It averages **all** vertical routes, not only those where the ball waited. The runway excuse in §7 is a film-queue rule; it does not condition this test.

**What this does not say:**
- An absolute share of Combine speed is not identified.
- The slope is not interpreted (a slope below 1 is regression to the mean).
- Nothing is said about separation or production. (The revision's post-lock separation check, test 13, is in its own subsection below.)
- The descriptive game-to-Combine SD ratio is reported in the JSON but carries no claim.

### Draft pick and NGS
Under the transfer-estimand exception (`docs/WORKFLOW.md` rule 1), these are reported alongside the result, not partialled out:
- log pick: r 0.03;
- NGS athleticism: r 0.01.

The "beyond the stopwatch" sensitivity partials out pick, NGS, the forty time and the ten split: 0.32 [0.07, 0.52]. Its simulated power was 0.19, so it is reported as an interval only.

### Deployment
The deployment-adjusted sensitivity uses a compact covariate set (route mix, alignment, timing) on LOS-filtered routes.
- With that set, deployment accounts for **2–5%** of the WR between-player variance.
- Adding route depth reached raises this to **73–98%**.
- Depth was excluded in advance as a mediator: speed causes depth by the time the ball arrives (`results/reframe-deployment-check.json`).

Both figures (now reported here only, cut from the Writeup for space) are WR only (n 61), from a game-only check run before the lock. The compact set was fixed after a first full-set pass saturated the model (full set: player-level share 0.43). Both figures are shown so the reader can judge.

### Late-throw verticals (Q-E4, post-lock; rule written and approved first, stopped at its gate)
§1 says most verticals grade the quarterback's clock, while the outcome above averages all verticals. A pre-written check asked whether the carry also shows on reps with a late throw (at or after a fixed per-position line, set from Combine traces only and committed first: WR 3.65 s, TE 3.60 s).
- 1,517 of 10,908 verticals qualify; 41 of the 79 have at least 12 (34 WR, 7 TE).
- The outcome repeats: odd vs even weeks 0.79 [0.50, 0.91], n 39 (gate 0.3).
- Outcome-blind power at 41 players was too low: P(lower95 > 0) is 0.16 / 0.41 / 0.77 at ρ 0.15 / 0.3 / 0.45, under the 0.5 bar at ρ 0.3. **Tyler stopped it there; no Combine feature was joined to a late-throw outcome** (`results/qe4-gates.json`, `notebooks/qe4_late_throw.py`).
- Even a clear result would have described late throws only: which reps qualify depends on throw timing, which a receiver's speed can affect.

### Separation on late-throw verticals (revision A, post-lock; rule written and approved first; test 13)
Does Combine top speed go with a football outcome on verticals thrown late enough for top speed to matter? The scout picked separation at the throw (`player_play.csv` `separation_at_pass_forward`, all reps, targeted or not) as the one outcome a defender produces; it re-tests the Phase C VSP null on a subset chosen after that null.
- **Gates, outcome-blind** (`results/football-consequence-gates.json`): separation repeats at 0.50 [0.11, 0.70]; target rate fails (0.17); air yards and catch rate are untestable (about 14 players with 2+ targets per half). Power at ρ 0.3 was 0.28 (player level) to 0.34 (rep level), under the 0.5 bar. The own-curve rep set (1,721) depends on the feature, so the fixed T_pos set (1,534) is primary.
- **Tyler chose to run the pre-written estimate anyway**, with the critic's fixes (P2–P4 keyed on the disattenuated upper bound; rule locked at `f98c59c`).
- **Result, row P2:** r 0.05 [−0.15, 0.25], n 59 — not settled. Every sensitivity (own-curve set, WR only, pick and NGS, winsorised) and both selection checks cover 0.
- **Not done:** the planned check of the separation column against tracking. Game tracking holds only Combine-matched players, so there are no defenders to measure.

```python
fc = J("football-consequence.json")
print(fc["verdict"]["row"], fc["verdict"]["sentence"])
print({k: round(fc["primary"][k], 3) for k in ("r", "r_lo95", "r_hi95", "rho", "rho_lo95", "rho_hi95", "n")})
```

## 5. Comparators, post-lock

Each is run through the same model, fixed effects and bootstrap as the primary:
- the stopwatch forty alone: r 0.30 [0.11, 0.47];
- the ten-yard split alone: 0.09 [−0.14, 0.32].

The 0.42 vs 0.30 difference is **not** itself resolved at n 79.

```python
f = meter["F_forty_alone"]
for k in ("forty_alone", "ten_split_alone"):
    print(k, round(f[k]["r"], 2), [round(f[k]["r_lo95"], 2), round(f[k]["r_hi95"], 2)])
```

## 5b. Same forty, different clip (post-lock; rule written and approved first)

The rule is in `docs/task-history/2026-11-20-phase-e-build.md`.

**How the pair was picked:**
1. **Pool:** the 79 #11 players.
2. **Eligible pairs:** same position and class, with official forties within 0.02 s (97 pairs).
3. **Clean clips:** every attempt `ok`, and every attempt of the faster-clip player beats every attempt of the slower one (30 pairs).
4. **The pick:** the pair whose top-speed gap is closest to the median gap (0.20 yd/s).

**The pick was committed before any game value was joined** (commit `ee6f47d`, `pick_sha256` in the file).

**The pre-join check:** 6 of the 10 largest raw gaps were not clean, mostly `peak_at_end` clips. That is why the rule picks at the median gap, not the largest.

```python
sf = J("same-forty-pair.json")
print(json.dumps(sf["pick"], indent=1)[:1200])
print(json.dumps(sf["show"], indent=1)[:1500])
```

**Result:**
- **The pair:** Jalen McMillan (forty 4.47, mean tracked top speed 11.04 yd/s) and Jamari Thrash (4.46, 10.84 yd/s), both 2024 WRs.
- **On Sunday verticals,** McMillan's peak outcome is higher by 0.43 [0.11, 0.67] position-group units (game bootstrap). The rule's "difference interval above 0" wording applies.

**Disclosures:**
- The chosen clips' tracked times to 40 yd differ (4.64 s vs 5.03 s), so the attempt shown may not be the one that set the official time.
- Thrash is in the leaderboard's bottom 10 (rank 71). Both players' outcomes fed the leaderboard before the pick, but the rule was fixed first.
- One pair is an illustration, not evidence. Across all 79 the beyond-stopwatch link is r 0.32 [0.07, 0.52].

## 6. The Combine reference and alignment

- **The reference curve.** Each usable forty attempt is trimmed from the last frame at or under 0.5 yd/s before the first frame at or over 1.0 yd/s. The attempts are averaged on a 0.5-yd distance grid (`film_queue.meanGhost`).
- **Alignment.** Game reps are aligned to the reference by **distance run since the snap**, not by time.
- **Clip starts.** Many forty clips start with the player already moving. After trimming, the player-mean clip-start speed has a median of 0.60 yd/s. A virtual standing-start correction would move the reference by about 0.1 yd, below the grid. A matched-start version (both traces zeroed at their first frame at or above 1.0 yd/s) is reported in §9 as C′.
- **The pacer.** The cards draw **pace**: his forty speed at each distance, plus the median (game − forty) gap for his position in that phase. That is, his forty slowed by what a typical receiver loses there.
  - Release is 2–10 yd, stem 10 yd to the throw, finish the throw to arrival. Before 2 yd, the release median is used.
  - Pace is floored at 0.5 yd/s.
  - The pacer dot's position is drawn for illustration only. Its "yards ahead or behind at arrival" depends on how the first 2 yd are handled (median +0.07 yd under the rule as written, −2.2 yd with no offset before 2 yd), so **no such number is reported anywhere**.

## 7. The runway excuse, post-lock

A rep is excused as "ball out before runway" when the throw comes before the reference's time to 95% of its peak, plus 0.3 s for reacting to the snap.

```python
q = queue["reps_by_excuse_reason"]; print(q)
print("runway share:", meter["E_Q4_runway"]["share"])
```

**7,803 of 10,908 vertical reps (71.5%) are excused this way.** The other excuses (no pass, back-shoulder or timing, play over elsewhere, TE chip) bring the total to 9,559, which leaves 1,349 non-excused reps.

## 8. The locked film queue, and why it was replaced

The pre-registered queue rule tagged non-excused reps by trace shape against the raw reference: late to speed, dropped before the ball, never reached.
- It tagged **1,343 of 1,349 (99.6%)**, so it does not discriminate.
- Its cause repeatability (0.80 [0.62, 0.92], odd vs even weeks, n 35) was computed against each player's fixed curve, so any error in that curve repeats automatically.
- Its share also tracked the clip-start speed: ρ 0.25 [0.01, 0.47], n 76.

It is reported as pre-registered, and the cause tags are not used on the cards.

**The meter** (post-lock) scores each phase as the game − forty gap minus the position × phase median gap. The bins are ±1.0 yd/s, the locked gap threshold, not retuned.

```python
print(meter["A_meter"]["bin_distribution_by_phase"])
```

## 9. Q-E1: is the meter stable for the same player? (post-lock; rule written and approved first)

The rule and its revision are in `docs/task-history/2026-11-20-phase-e-build.md`. It was written before running, reviewed by the critic and approved by Tyler.

**Three versions of the meter, on the same cells:**
- **G, room-only:** the phase's mean game speed against the position × phase median, with no Combine curve.
- **C:** the card's meter.
- **C′:** C with matched starts.

**The outcome:** each player's share of release and finish cells that are behind, odd vs even weeks, Spearman-Brown, 95% player bootstrap. Players need at least 5 scored reps in each half.

**Pre-written wording:** "describes the player" only if G and C both reach at least 0.3 with the lower bound above 0.

```python
v = validity["primary_oddEven_scored_cells_behind_share"]
print(json.dumps(v, indent=1)[:1500])
print(validity["wording"]["final_wording"])
print("clip-start:", validity["clip_start_rho"])
```

**Result** (n 35):
- G: 0.60 [0.02, 0.81];
- C: 0.62 [−0.06, 0.82];
- C′: 0.63 [−0.19, 0.83];
- C − G: +0.02 [−0.19, 0.17].

**The coded wording: "The meter is a review aid, not a diagnosis."** Whether the Combine curve adds to the repeatability is not resolved: C − G is +0.02 [−0.19, 0.17], and the secondary splits lean positive (release-only +0.37, weeks 1–8 vs 9–18 +0.30). The behind-share doesn't clearly track clip start (ρ 0.09 [−0.15, 0.32], n 76), but the meter's release score leans that way (−0.23 [−0.46, 0.02], `film-meter.json` `B_Q1_clip_start`). At 35 players, the card's version doesn't clear the bar. G and C both give 502 any-behind reps; 62 reps differ between them, so the match is a coincidence of counts.

**Secondary splits and role stability** are in `results/queue-validity.json`. All their intervals span 0.

## 10. The hero rep and the gallery

The hero rep (F1) is chosen by a rule fixed before rendering:
1. take the rookie WR with the most non-excused vertical reps;
2. find the most common league-wide GO meter pattern with at least one cell not on pace;
3. take his GO rep with that pattern closest to the pattern's median peer scores;
4. break ties by the earliest week.

The next five picks are rendered in `results/figures/hero_next5.png`. The Monday page (F5) uses the hero's week when it has at least 2 scored reps; his week 4 had fewer, so it shows his rookie week with the most scored reps (2024 week 9).

```python
print(json.dumps(numbers["hero"], indent=1)[:800])
```

## 9b. Q-E3: what the Combine half of the card adds (post-lock; rule written and approved first)

The rule is in `docs/task-history/2026-11-20-phase-e-build.md`. G (room only) and C (the card) are compared cell by cell over the 1,349 non-excused reps (3,070 scored cells).

```python
q3 = J("qe3-disagreement.json")
print(json.dumps({k: q3[k] for k in q3 if k not in ("implementation_choices",)}, indent=1)[:1800])
```

- **The pacer and the room disagree on 9.1% [7.6%, 10.6%] of scored cells:**
  - release 3.9%;
  - stem 15.7%;
  - finish 11.9%.
- **They never flip.** Behind never meets ahead.
- **Who drives it:** disagreement leans with how far his forty sits from his position's average, ρ 0.20 [−0.02, 0.43]. That is expected by construction, and the interval spans 0.
- **The coded wording, below 15%:** "The pacer and the room rarely disagree (9% [8%, 11%]). The card is effectively scored against the room, with his forty drawn for reference." From here on, all three deliverables describe the card as room-relative, with his Combine forty as the reference line.
- **The scaled band (sensitivity only; the cards keep ±1.0):**
  - finish behind-share falls from 34.4% to 5.3%;
  - C's reliability falls from 0.62 to 0.21 [−1.27, 0.77].
  - The scaled band evens out each part's spread by construction, so a smaller finish behind-share under it is expected and says nothing about the artifact's cause.
- **The "where they disagree" card,** chosen by rule ("a typical case"), is `results/figures/qe3_disagreement_pair.png`. The next five picks are listed in `results/qe3-disagreement.json`. Both cards draw the pacer's line and shading; only the meter row differs.

## 10b. The anchor and the leaderboard (post-lock; rules written and approved first)

**The new anchor** (`results/anchor-v2.json`, revision F) is Terrance Ferguson's 32-yard go catch. It was the Figure 1 rep until round 2, when the same-forty race became the hero; the clip now lives here (the coaching packet moved to McMillan in round 9). The rule (his longest completed vertical thrown after he could reach top speed, from the Speed Carry top end with an interval excluding 0) was written after every result had been seen, so the pick illustrates and is not evidence. Its top-5 pool had no qualifying rep, so the fallback extended it to the top 10, which gave two reps, both Ferguson's.

**Legette's rep** (`results/fig6-pick.json`, round 2; superseded by McMillan's) comes from Xavier Legette's 2024 review log. Tyler chose Legette (a first-round pick with a fast Combine top speed and a Speed Carry of −0.33) after his results were seen. The rep rule was written and committed (`1a75496`) before `notebooks/fig6_pick.py` ran: in his worst part of the route (the finish), the rep behind in the most parts. None of his 16 scored 2024 reps was thrown to him, so the fallback dropped that condition. The pick is his week-14 go route: on pace off the line, behind in the stem and at the finish, with the pass going elsewhere.

**The pacer in full** (moved from the writeup's §6 in round 3; the writeup keeps one paragraph and Figure 6).

The same idea can sit beside the tape. **The pacer** is his own forty, slowed by what receivers at his position typically lose in each part of a route; each deep rep gets a call for the release, the stem and the finish (on pace within ±1 yd/s, behind or ahead). Reps where speed wasn't the point are skipped first: the ball out early, back-shoulder or timing throws, the play over elsewhere, no pass, a tight end chipping. That leaves 1,349 of 10,908 across 1,695 player-weeks, fewer than one a week per player, and it needs no game history (107 of 178 rookie player-weeks in weeks 1–4 have none). Each call asks one film question and never grades.

The forty adds little to the call: scored against his position group alone, the calls differ on only 9% (8% to 11%) of route parts, so his forty works as the reference line more than as the judge. The calls don't yet describe the player: they repeat at 0.62 (−0.06 to 0.82) over 35 players, short of my pre-set bar, so this is a review aid.



| The calls show | Watch for | Practice, once the tape confirms it | Game plan |
|---|---|---|---|
| Release behind, often against press or man | Jammed, a planned hesitation, or squeezed to the sideline? | Releases vs. press | Free him: motion, stack, bunch, off the ball |
| Stem behind | Selling something, reading the safety, or a hand-fight? | Stem at full tempo, eat the cushion | Simplify his reads |
| Finish behind with the ball in the air | Came back for an underthrow, or slowed to find the ball? Check the throw first. | Ball-tracking at speed | Timing throws over shots |

**Wednesday table.** Each call asks a film question first; drills and game plan follow once the tape confirms it.

**The same-forty pairs test** (`results/same-forty-pairs.json`, round 2): every same-position, same-class pair with official forties within 0.02 s (97 pairs, 64 players). The faster clip had the higher Sunday peak in 62 (64%, 95% player bootstrap 47% to 80%); mean within-pair difference +0.125 (−0.050 to +0.287) of a position group's spread. WR 54 of 86; TE 8 of 11 (descriptive). Not settled on its own. Tracked clips run a median 0.16 s slower than official forties (6 of 73 players within 0.05 s), so the Figure 1 clips are drawn by distance, not raced on a clock. Its figure (`f5_same_forty_pairs.png`) stays in this notebook; the writeup's Figure 5 is the forty-vs-clip scatter instead.

**The same-forty board (writeup Table 1 since round 9; Table 2 before)** (`results/same-forty-board.json`, round 5, Combine data only; design in `docs/task-history/2026-11-24-r5-ghost-board.md`). Every 2023–25 Combine WR and TE with an official forty and a usable clip: 94 WR and 34 TE, of whom 36 WR and 13 TE are outside the 79. Residual = mean clip top speed minus the within-position line on the official forty (WR residual SD 0.157 yd/s). Round 6 (rule C): between-clip reliability 0.82 (0.70 to 0.90; single-clip ICC 0.70); rebuilt from the clip with the fastest tracked 40 yd as a stand-in for the official attempt, the WR board's rank correlation is 0.91 with 4 of each top and bottom 5 retained, verdict "holds" (TE 0.84). Per-player ranges are in `rule_c`. The full board, 94 receivers:

```python
board = J("same-forty-board.json")
spread = {p["nfl_id"]: p["range_ydps"] for p in board["rule_c"]["by_position"]["WR"]["players"]}
print("rank  receiver                   class  forty   clip vs. forty (range over his clips)   scored Sunday")
for p in sorted((p for p in board["players"] if p["position"] == "WR"), key=lambda p: p["rank_in_position"]):
    s = spread[p["nfl_id"]]
    text = f"({s[0]:+.2f} to {s[1]:+.2f})" if s else "(one clip)"
    print(f"{p['rank_in_position']:>4}  {p['name']:<26} {p['class']}   {p['official_forty_s']:.2f}   {p['residual_ydps']:+.2f} {text:<32}  {'yes' if p['in_sunday_sample'] else 'no'}")
```

**What the board sorts (Rule F, round 10)** (`results/rule-f-why-care.json`; rule written before it ran, `docs/task-history/2026-12-30-r10-why-care.md`). Descriptive, and asked after the names were seen: well-known receivers sit at the bottom of the board. No part joins a player's Combine number to a game outcome, so the family of 16 tests is unchanged.
- **My guess was wrong.** I expected the board to separate late speed from early burst. At the same forty, it doesn't: partial correlation with the ten-yard split −0.06 (−0.29 to 0.16), and the top and bottom thirds average 1.53 s and 1.54 s.
- **It is unrelated to draft slot:** rank correlation 0.02 (−0.20 to 0.23), 94 receivers, undrafted counted as pick 260.
- **Late vertical throws weren't worth more than early ones.** On 1,580 vertical targets to 75 WRs from these classes, 288 thrown after 3.65 s and 1,292 before: EPA per target 0.21 against 0.31 (difference −0.10, −0.36 to 0.17), and 24% against 26% gained 20 or more yards. This describes the throws, not the effect of speed.

```python
why = J("rule-f-why-care.json")
print(json.dumps({k: v for k, v in why["board_meaning"].items() if k != "table_1"}, indent=1))
print(json.dumps(why["draft_price"], indent=1))
print(json.dumps(why["late_stakes"], indent=1))
```

**Change 1** (round 5, post-lock and exploratory; rules approved before they ran, `docs/task-history/2026-11-24-r5-change1.md`).
- **Rule A, the reaction-allowance sensitivity** (`results/allowance-sensitivity.json`). Ball out before his top-speed time plus a:
  - 0.2 s: 7,562 (79.3% of 9,536 throws; 69.3% of 10,908 routes);
  - 0.3 s: 7,815 (82.0%; 71.6%);
  - 0.4 s: 7,978 (83.7%; 73.1%);
  - 0.5 s: 8,147 (85.4%; 74.7%).
  Ties count as not before. The writeup's 7,803 is the 0.3 s count after the no-pass rule.
- **Rule B, speed to completion** (`results/speed-to-result.json`). On 1,154 targeted verticals (75 players, 72 team-seasons), with player fixed effects, controls for throw time, man/zone and route, and team-season clustered errors:
  - completion: −2.66 pp per yd/s of pre-throw peak (95% −5.64 to +0.31; p 0.079). Verdict, computed in code: "any effect is small".
  - air yards (secondary, no verdict): +7.53 yd per yd/s (6.91 to 8.14). This is likely mechanical: deeper throws come later, after more acceleration.
  - Test 14 joins the BH family: its adjusted p is 0.276, and Speed Carry's becomes 0.014 at m = 14.
- **Rule E, the clip against deep targets and completion beyond the forty** (round 7, post-lock and exploratory; rule approved before it ran, `docs/task-history/2026-11-25-r7-rule-e.md`; `results/rule-e-outcomes.json`, step 0 in `results/rule-e-step0.json`). Board WRs, player-level OLS on mean clip top speed, the official forty and class; Smith residual permutation with max-T across both outcomes (10,000).
  - Step 0, before the join: clip–forty r −0.85 (−0.91 to −0.79); power at a true ρ of 0.3 was 0.19 (deep) and 0.15 (completion).
  - Test 15, deep targets per vertical route over expected (68 players): −0.0003 per 0.1 yd/s (−0.0067 to +0.0042), family p 0.998. No detectable link.
  - Test 16, completion per target with QB context (63 players): −0.018 per 0.1 yd/s (−0.039 to +0.007), family p 0.237. No detectable link.
  - Bounds, outcome SD per clip SD: deep −0.40 to +0.26; completion −0.91 to +0.17. Only large positive effects are ruled out.
  - BH at m = 16: #15 1.000, #16 0.438; Speed Carry's adjusted p becomes 0.016.

**Forty vs clip (Figure 5)** (`results/forty-vs-clip.json`, round 2, Combine data only): official forty against mean tracked top speed for the 79. The forty explains most of top speed (r −0.83 WR, −0.88 TE), and a typical receiver sits 0.16 yd/s off his position's line (0.15 TE). Over the 97 same-forty pairs, the top-speed gap has a median of 0.15 and a maximum of 0.63 yd/s. No Sunday value is read.

**The clip's edge in yards** (`results/clip-edge-yards.json`, round 3, post-lock, descriptive; rule `docs/task-history/2026-11-23-r3-clip-yards.md`). On the 1,721 late-throw reps, 1,091 have a ball-arrival event (76 players); 630 without one are dropped. Time near top speed (first frame at 95% of the rep's peak to arrival): median 2.6 s (IQR 2.0 to 3.6; median of player medians 2.7). Combine gap × that time: 0.15 yd/s → 0.40 yd (0.31 to 0.55 over the IQR); 0.63 → 1.63; McMillan–Thrash 0.20 → 0.52. Sunday slope of mean raw-centred vertical peak on Combine top speed, holding the official forty fixed (position and class FE, 79 players; amended before the re-run, see the task record): 0.63 yd/s per yd/s (0.21 to 1.07, player bootstrap; a slope, not the 0.42 correlation). Without the forty it was 0.43, giving 0.17 yd for the median gap (superseded; the amendment raised the number and is recorded in the task doc). Sunday yards at median time (intervals from b's bootstrap only, time at its median): 0.25 (0.08 to 0.43) for 0.15 yd/s, 1.02 (0.34 to 1.74) for 0.63, 0.33 (0.11 to 0.56) for McMillan–Thrash. Time is measured from first reaching 95% of the rep's peak to the ball's arrival. Distance, not separation: defenders are untracked. The lock made no slope claim, so this slope is post-lock and descriptive.

**The running example** is Jalen McMillan (`results/mcmillan-pick.json`). His 2024 review-log rep: worst phase finish; no rep thrown to him qualified, so the fallback dropped that condition; week-8 go route, stem and finish behind, ball thrown elsewhere. Legette's figures (below) moved to the notebook.

**Legette's same-forty partner** (`results/legette-pair.json`, round 2) is Ladd McConkey: the clean 2024 WR within 0.02 s of Legette's 4.39 with the largest top-speed gap (0.47 yd/s; Pearsall 0.32 and Wilson 0.27 also clean, Cowing not clean). Sunday difference +0.10 [−0.09, +0.29], not settled. Tracked 40-yd clip times (4.97 s, 4.52 s) are not the official ones.

**The earlier anchor** (`results/anchor.json`) is Rome Odunze, kept here (the coaching packet used him until round 9).
- His Speed Carry is +0.002.
- The prologue shows his first usable forty attempt. Both attempts are equally close to his mean, so the earlier one is shown. The card's pacer is built from the mean of his attempts.

**The leaderboard** (`results/leaderboard.json`). The gate was computed from ids only, before any names were read.
- **Speed Carry's odd/even-week reliability is 0.780** (73 players).
- **Player-resampled 95% range: [0.639, 0.868]** (`ci95_player_bootstrap`). This was added after the critic's final read. It is centred on the estimate, and its low end is below the 0.7 bar.
- **The game-block bootstrap range is [0.489, 0.776], and it does not cover its own estimate.** Every draw resamples games within both halves, which adds noise and pulls the correlation down, so the range is biased low by construction. The gate used the point estimate, as the rule is written. Under a lower-bound reading it would have failed. We report both.
- **The P(top 10) check:** 9 of the top 10 have P(top 10) ≥ 0.5.
- **Tyler's call:** the Writeup shows the top and bottom 10 as two unranked ends, with each player's rank range, not as a ranking.
- **Intervals:**
  - 17 players' intervals sit entirely above 0, and 15 entirely below.
  - All intervals cover game-to-game noise only, not model-fit error, so they are too narrow, most for extreme forties.
- **The metric is not adjusted** for draft slot, athleticism, role or targets.

```python
lb = J("leaderboard.json")
for end in ("top", "bottom"):
    for r in lb["table"][end]:
        print(r["rank"], r["name"], r["position"], r["class"], r["draft_slot"], r["vertical_routes"], round(r["speed_carry"], 2),
              [round(x, 2) for x in r["speed_carry_ci95_game_bootstrap"]], r["rank_ci95"], round(r["combine_top_speed_z_within_position"], 2))
```

## 11. Limitations

- **Separation cost.** The cost of a slow release is not identified. An outcome-blind power simulation bounded it to about ±0.4 yd at the throw, so it was dropped (`results/q5-power-sim.json`).
- **What the tracking can't see.** Most defenders are untracked, so coverage is known only from play-level labels. A behind finish can be an underthrow.
- **TE sample.** There are 21 TEs. Nothing is claimed for them separately.
- **No out-of-time test.** There is no 2026 game data. A leave-one-season-out check would be post-lock and exploratory, and was not run.
- **Meter stability.** It is not established at 35 players.
- **Speed is not production.** Peak speed is not linked to separation, catches or yards. A pre-written check (Q-E2) stopped at its gates: yards per vertical route run repeats too little between odd and even weeks to test (reliability 0.27 [−0.17, 0.62], gate 0.3; `results/qe2-gates.json`), and no version had even odds of a clear answer at 76 players.
- **The band.** It's ±1 yd/s in every part of the route, while the typical finish loss is much larger than the release loss, so finish cells leave the band more easily.
- **Value to clubs.** The card's value is argued, not measured.

## 12. Reproducing

- **On Kaggle:** attach two inputs, the competition data and the results dataset (built by `scripts/build_kaggle_bundle.py`). The notebook finds both. The locked Stage 2 scripts check a git commit, so they can't rerun on Kaggle; they run locally at `1b9e0a7`.
- **Environment:** Python 3.12, with numpy, polars and matplotlib. Pillow is used for the GIF, and it ships with matplotlib.
- **Order:**
  1. `notebooks/speed_carry_stage2.py --stage2`, `h2h_stage2.py --stage2` and `film_queue.py --run-post-lock`, at commit `1b9e0a7` with `SPEED_CARRY_STAGE2=1`. These are the locked runs.
  2. `notebooks/film_meter.py`
  3. `notebooks/queue_validity.py`
  4. `notebooks/writeup_numbers.py`
  5. `notebooks/bh_family.py`
  6. `notebooks/fig6_pick.py`, `notebooks/fig7_legette_gif.py`, `notebooks/legette_pair.py --stage pick` then `--stage sunday`, `notebooks/fig_same_forty.py --pair legette`, `notebooks/same_forty_pairs.py`, `notebooks/fig_same_forty_pairs.py`, `notebooks/forty_vs_clip.py`, `notebooks/fig_forty_vs_clip.py`, `notebooks/clip_edge_yards.py`, `notebooks/fig_race_routes.py`, `notebooks/writeup_figures.py f3 f4 f7 --player 57130`, `notebooks/figs_evidence.py f2 f6`, `notebooks/film_card.py all`
  7. `notebooks/coaching_packet.py`
  8. Gate-only checks: `notebooks/qe2_gates.py`, `notebooks/qe4_late_throw.py --stage tpos` then `--stage gates`
- **Hashes:** the lock file pins the player-id set (`carry_idset_sha256`), and every post-lock script re-checks it before reading reps.
