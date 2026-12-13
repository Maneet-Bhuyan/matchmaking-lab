# Matchmaking Lab

Most dating apps rely on two assumptions: that people actually pick what they wrote on their signup form, and that letting everyone chase the same popular profiles works out fine. I ran two Python experiments on 8,378 real Columbia University speed dates to test both ideas, and neither held up.

**[Live Demo](https://maneet-bhuyan.github.io/matchmaking-lab/)** (includes the interactive 2-tab sandbox, 21-room market replay, 1-minute narrated explainer video, and full technical appendix).

## What I Tested & Key Findings

I didn't want to test toy profiles I invented myself, so I used the public speed-dating dataset collected by Fisman, Iyengar, Kamenica, and Simonson across 21 evenings (551 participants, 8,378 four-minute dates). Before each event, daters split 100 points across six partner traits. After each date, they scored their partner on those same six traits and voted Yes or No.

| Experiment | Metric | Result |
| :--- | :--- | :--- |
| **1. Stated vs. Revealed** | Survey #1 trait matched actual #1 driver | **26.6%** (`93 / 350` daters) |
| **1. Stated vs. Revealed** | Decision prediction ROC-AUC (Survey -> Behavior) | **0.762 -> 0.824** (5-fold CV: `0.821`) |
| **1. Stated vs. Revealed** | Real positive weight on Spark + Shared Vibe + Fun | **98.3%** (`48.3%` / `26.0%` / `24.0%`) |
| **1. Stated vs. Revealed** | Live shared vibe vs. bio hobby overlap correlation | **r = +0.401** vs. **+0.031** (`12.9x`) |
| **1. Stated vs. Revealed** | Hesitant No votes (rated 7+/10) with a Yes waiting | **51.7%** (`600 / 1,160`) |
| **2. Market Replay** | Left with zero matches (Top-1 Rush -> Gale-Shapley) | **49.2% -> 2.7%** (`271 -> 15` of `551`) |
| **2. Market Replay** | Regret / blocking pairs across all 21 rooms | **1,367 -> 0** (`-100.0%`) |
| **2. Market Replay** | Confirmed real mutual dates captured | **68 -> 117** (`+72.1%`) |
| **2. Market Replay** | Peak pitches hitting #1 woman per room | **4.4 -> 1.0** |
| **2. Choice Overload** | Mutual match rate (Small `<=10` vs. Large `16+` rooms) | **20.2% vs. 15.9%** |

A few things surprised me when I looked at the numbers:

- **People don't date their checklist.** Daters put Intelligence (`20.2%`) and Warmth (`17.3%`) near the top on paper, yet standardized logistic regression shows Physical Spark (`48.3%`), Shared Vibe (`26.0%`), and Fun (`24.0%`) carry `98.3%` of the positive Yes weight. Because these dates were face-to-face, visual first impressions hit immediately, though Shared Vibe and Fun still drove half the real choice.
- **Bio tags are noisy, and fear of rejection kills real matches.** Shared hobbies on signup forms barely correlated with mutual matches (`r = +0.031`), while conversational vibe hit `r = +0.401`. People are also bad at guessing whether someone likes them back (`r = +0.151`): over half (`51.7%`) of daters who liked someone `7+/10` yet voted No actually had a Yes waiting on the other side.
- **Unregulated queues starve half the room.** When everyone pitches their single #1 favorite at once (Winner-Take-All Top-1 Rush), `49.2%` walk away with zero matches while the top woman per evening fields `4.4` competing offers. Running deferred acceptance (Gale-Shapley) across those same 21 rooms clears all `1,367` regret pairs, cuts empty-handed daters to `2.7%`, and finds `+72.1%` more real mutual couples (`68` to `117`).

## Interactive Walkthrough

### 1. Stated vs. Revealed Preferences (`Tab 1`)
Filter by gender cohort or shuffle through 14 real anonymized profiles to see how pre-date surveys stack up against what actually moved their Yes votes.

![Stated vs. revealed trait preferences](assets/screenshots/tab1-stated-vs-revealed.png)

### 2. 21-Room Market Replay (`Tab 2`)
Drag the slider from Winner-Take-All crowding through 2-round and 3-round redirects to full Gale-Shapley stable matching across all 21 Columbia rooms.

![21-room market replay under Gale-Shapley stable matching](assets/screenshots/tab2-stable-matching.png)

### 3. Wave-by-Wave Audit (`Technical Appendix`)
Room-by-room check of confirmed mutual couples (where both people actually voted Yes in real life) captured by Top-1 Rush versus Gale-Shapley across Waves 1 to 21.

![Wave-by-wave audit of confirmed mutual couples across all 21 rooms](assets/screenshots/appendix-21-wave-audit.png)

## Run It Locally

The repository includes `data/speed_dating_data.csv` (~5 MB, sourced from the public [Columbia University Speed Dating dataset on Kaggle](https://www.kaggle.com/datasets/annavictoria/speed-dating-experiment), Fisman et al., *QJE* 2006). If you download a fresh copy from Kaggle, place the CSV at `data/speed_dating_data.csv`.

```bash
git clone https://github.com/Maneet-Bhuyan/matchmaking-lab.git
cd matchmaking-lab

python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt

# Recompute all statistics and regenerate docs/data/results.json & results.js
python src/run_experiments.py

# Serve the zero-build static site locally
python -m http.server 8000 --directory docs
```

Then open `http://localhost:8000` in your browser.

## Repository Layout

```text
matchmaking-lab/
├── assets/
│   └── screenshots/          # README screenshots captured via Playwright (1280x800)
├── data/
│   └── speed_dating_data.csv # Public Columbia Speed Dating dataset (8,378 dates, 21 waves)
├── docs/                     # GitHub Pages root (served directly from main -> /docs)
│   ├── assets/               # 1080p narrated 1-minute explainer video & poster
│   ├── data/                 # Generated results.json and results.js payload
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── src/
│   ├── run_experiments.py    # Analysis & 21-wave Gale-Shapley simulation pipeline
│   ├── explainer_animation.html
│   └── record_explainer.py   # Playwright + edge-tts + ffmpeg explainer video builder
├── requirements.txt
├── LICENSE
└── README.md
```

## Honest Limitations

- **2002-2004 US grad students aren't every city:** All 551 participants were Columbia graduate and professional students, so cultural norms and age distributions differ from modern urban dating pools.
- **Four minutes across a table isn't voice or async chat:** Seeing each other right away explains why Physical Spark carried `48.3%` weight; voice-first or text-first flows change when personality registers.
- **Static rooms aren't rolling signups:** Classic Gale-Shapley assumes everyone enters the room together with full preference rankings, whereas live products approximate this with batched drops or queue caps.
- **A second-date Yes isn't a long-term relationship:** Traits people overlook in four minutes, like kindness or ambition, likely matter much more past the first date.

## License

Released under the [MIT License](LICENSE).
