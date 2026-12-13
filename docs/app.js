(function () {
  "use strict";

  const PALETTE = {
    ink: "#212622",
    muted: "#657068",
    faint: "#8A908A",
    grid: "#E6DCC9",
    amber: "#EA9010",
    amberDark: "#B96F08",
    olive: "#2E5A44",
    clay: "#B84A32",
  };

  const state = {
    data: null,
    activeTab: "psych",
    cohort: "all",
    participantId: "",
    stageIdx: 0,
    roomId: "all",
    overloadMode: "room",
  };

  const els = {};

  function cacheElements() {
    els.summaryAlign = document.getElementById("summary-align");
    els.summaryVibe = document.getElementById("summary-vibe");
    els.summaryRadar = document.getElementById("summary-radar");
    els.summaryMarket = document.getElementById("summary-market");

    els.tabBtns = Array.from(document.querySelectorAll(".tab-btn"));
    els.tabPanels = {
      psych: document.getElementById("panel-psych"),
      market: document.getElementById("panel-market"),
    };
    els.cohortBtns = Array.from(document.querySelectorAll("[data-cohort]"));
    els.participantSelect = document.getElementById("participant-select");
    els.randomDaterBtn = document.getElementById("random-dater-btn");
    els.psychBars = document.getElementById("psych-bars");
    els.psychTakeaway = document.getElementById("psych-takeaway");
    els.t1KpiAlign = document.getElementById("t1-kpi-align");
    els.t1KpiAlignSub = document.getElementById("t1-kpi-align-sub");
    els.t1KpiAuc = document.getElementById("t1-kpi-auc");
    els.t1KpiBig3 = document.getElementById("t1-kpi-big3");
    els.hobbyMultiplier = document.getElementById("hobby-multiplier");
    els.hobbyCompare = document.getElementById("hobby-compare");
    els.radarPct = document.getElementById("radar-pct");
    els.radarVisual = document.getElementById("radar-visual");

    els.stageBtns = Array.from(document.querySelectorAll(".stage-btn"));
    els.stageSlider = document.getElementById("stage-slider");
    els.toggleGreedyGsBtn = document.getElementById("toggle-greedy-gs-btn");
    els.roomSelect = document.getElementById("room-select");
    els.stageDesc = document.getElementById("stage-description");
    els.t2KpiZero = document.getElementById("t2-kpi-zero");
    els.t2KpiZeroSub = document.getElementById("t2-kpi-zero-sub");
    els.t2KpiRegret = document.getElementById("t2-kpi-regret");
    els.t2KpiRegretSub = document.getElementById("t2-kpi-regret-sub");
    els.t2KpiMutual = document.getElementById("t2-kpi-mutual");
    els.t2KpiMutualSub = document.getElementById("t2-kpi-mutual-sub");
    els.t2KpiPeak = document.getElementById("t2-kpi-peak");
    els.t2KpiPeakSub = document.getElementById("t2-kpi-peak-sub");
    els.pileupTitle = document.getElementById("pileup-title");
    els.pileupSub = document.getElementById("pileup-sub");
    els.pileupChart = document.getElementById("pileup-chart");
    els.roomsChart = document.getElementById("rooms-chart");

    els.overloadBtns = Array.from(document.querySelectorAll(".overload-btn"));
    els.overloadChart = document.getElementById("overload-chart");
    els.overloadSummary = document.getElementById("overload-summary");

    els.ctoWeightsChart = document.getElementById("cto-weights-chart");
    els.ctoAucTable = document.getElementById("cto-auc-table");
    els.ctoWavesChart = document.getElementById("cto-waves-chart");
  }

  async function loadData() {
    if (window.location.protocol !== "file:") {
      try {
        const res = await fetch("data/results.json", { cache: "no-store" });
        if (res.ok) {
          return await res.json();
        }
      } catch (_err) {
        // Fall through to bundled results.js payload
      }
    }
    if (window.__MATCHMAKING_DATA__) {
      return window.__MATCHMAKING_DATA__;
    }
    throw new Error("Could not load results.json or results.js.");
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function cleanStageDescription(key, fallback) {
    return {
      greedy:
        "Everyone pitches their single favorite at once. Each recipient picks one person and turns down everyone else, leaving half the room empty-handed.",
      round_2:
        "People who got turned down get a second shot to pitch their #2 pick, rescuing dozens of overlooked pairs right away.",
      round_3:
        "A third wave of capacity-capped redirects clears most of the remaining bottlenecks across the room.",
      stable:
        "Offers keep redirecting down preference lists until zero regret pairs remain. Everybody who can match up does.",
    }[key] || fallback;
  }

  function switchTab(tabKey) {
    state.activeTab = tabKey;
    els.tabBtns.forEach((btn) => {
      const active = btn.dataset.tab === tabKey;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    Object.entries(els.tabPanels).forEach(([key, panel]) => {
      const active = key === tabKey;
      panel.hidden = !active;
      panel.classList.toggle("is-active", active);
    });
  }

  function populateSelectors() {
    const participants = state.data.tab1_psychology.participants;
    participants.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = String(p.id);
      opt.textContent = p.label + (p.aligned ? " (Aligned)" : "");
      els.participantSelect.appendChild(opt);
    });

    const waves = state.data.tab2_market.waves_meta;
    waves.forEach((w) => {
      const opt = document.createElement("option");
      opt.value = String(w.wave);
      opt.textContent = `Room ${w.wave} (${w.n_people} daters: ${w.n_women}W / ${w.n_men}M)`;
      els.roomSelect.appendChild(opt);
    });
  }

  function renderHeadlineSummaryAndTab1Static() {
    const psych = state.data.tab1_psychology;
    const allCohort = psych.cohorts.all;
    const insights = state.data.tab1_insights;
    const greedy = state.data.tab2_market.stages.greedy;
    const stable = state.data.tab2_market.stages.stable;

    if (els.summaryAlign) els.summaryAlign.textContent = `${psych.alignment.aligned_pct}%`;
    if (els.summaryVibe) els.summaryVibe.textContent = `${Math.round(insights.shared_hobbies_myth.multiplier)}×`;
    if (els.summaryRadar) els.summaryRadar.textContent = `${insights.rejection_radar.missed_yes_pct}%`;
    if (els.summaryMarket) {
      els.summaryMarket.textContent = `${greedy.zero_match_pct.toFixed(1)}% → ${stable.zero_match_pct.toFixed(1)}%`;
    }

    els.t1KpiAlign.textContent = `${psych.alignment.aligned_pct}%`;
    els.t1KpiAlignSub.textContent =
      `${psych.alignment.aligned_count} of ${psych.alignment.total_eligible} daters voted on the #1 trait they chose on paper.`;

    els.t1KpiAuc.textContent = `${allCohort.stated_auc.toFixed(3)} → ${allCohort.revealed_auc.toFixed(3)}`;
    els.t1KpiBig3.textContent = `${allCohort.top3_revealed_pct.toFixed(1)}%`;

    const hobby = insights.shared_hobbies_myth;
    els.hobbyMultiplier.textContent = `~${Math.round(hobby.multiplier)}× stronger`;
    const bioPct = Math.min(100, Math.max(4, (hobby.bio_match_r / 0.45) * 100));
    const vibePct = Math.min(100, Math.max(4, (hobby.vibe_yes_r / 0.45) * 100));
    els.hobbyCompare.innerHTML = `
      <div class="mini-bar-row">
        <div class="mini-bar-top">
          <span>Pre-date bio hobby overlap</span>
          <span>+0.031 link (near zero)</span>
        </div>
        <div class="mini-track"><div class="mini-fill-weak" style="width:${bioPct.toFixed(1)}%"></div></div>
      </div>
      <div class="mini-bar-row">
        <div class="mini-bar-top">
          <span>Live 4-minute shared vibe</span>
          <span>+0.401 link (13× stronger)</span>
        </div>
        <div class="mini-track"><div class="mini-fill-strong" style="width:${vibePct.toFixed(1)}%"></div></div>
      </div>
    `;

    const radar = insights.rejection_radar;
    els.radarPct.textContent = `${radar.missed_yes_pct}% missed`;
    els.radarVisual.innerHTML = `
      <div class="mini-bar-top">
        <span>Hesitant "No"s (liked 7+/10, still voted No)</span>
        <span>${radar.hesitant_no_had_yes_waiting} / ${radar.hesitant_no_total} had a Yes waiting</span>
      </div>
      <div class="radar-split-bar" role="img" aria-label="${radar.missed_yes_pct}% of hesitant No votes had a mutual Yes waiting">
        <div class="radar-yes" style="width:${radar.missed_yes_pct}%"></div>
        <div class="radar-no" style="width:${(100 - radar.missed_yes_pct).toFixed(1)}%"></div>
      </div>
      <div class="radar-stats">
        <span>Guessing mutual interest: <strong>+${radar.prob_actual_r.toFixed(2)} score (barely above guessing)</strong></span>
        <span>Perceived odds: <strong>${radar.hesitant_no_avg_perceived_odds}</strong> (No) vs. <strong>${radar.confident_yes_avg_perceived_odds}</strong> (Yes)</span>
      </div>
    `;
  }

  function renderPsychologyExplorer() {
    const psych = state.data.tab1_psychology;
    const traits = psych.traits;
    const selectedPerson = state.participantId
      ? psych.participants.find((p) => String(p.id) === String(state.participantId))
      : null;

    els.cohortBtns.forEach((btn) => {
      const isActive = !selectedPerson && btn.dataset.cohort === state.cohort;
      btn.classList.toggle("is-active", isActive);
    });

    const source = selectedPerson || psych.cohorts[state.cohort];
    const maxScale = selectedPerson ? 70 : 60;

    els.psychBars.innerHTML = traits
      .map((t) => {
        const statedVal = source.stated_pct[t.key] || 0;
        const revealedVal = source.revealed_pct[t.key] || 0;
        const statedW = Math.min(100, (statedVal / maxScale) * 100);
        const revealedW = Math.min(100, (revealedVal / maxScale) * 100);
        const extraNote = selectedPerson
          ? ` (link to Yes vote: ${source.revealed_corr[t.key] >= 0 ? "+" : ""}${source.revealed_corr[t.key].toFixed(2)})`
          : "";

        return `
          <div class="trait-row">
            <div class="trait-name">${escapeHtml(t.label)}</div>
            <div class="trait-bars">
              <div class="bar-track" title="Pre-Date Survey: ${statedVal.toFixed(1)}%">
                <div class="bar-fill bar-stated" style="width:${statedW.toFixed(1)}%"></div>
              </div>
              <div class="bar-track" title="Actual &quot;Yes&quot; Driver: ${revealedVal.toFixed(1)}%${extraNote}">
                <div class="bar-fill bar-revealed" style="width:${revealedW.toFixed(1)}%"></div>
              </div>
            </div>
            <div class="trait-values">
              <span class="val-stated">Survey ${statedVal.toFixed(1)}%</span>
              <span class="val-revealed">Actual ${revealedVal.toFixed(1)}%</span>
            </div>
          </div>
        `;
      })
      .join("");

    if (selectedPerson) {
      const badgeClass = selectedPerson.aligned ? "badge-olive" : "badge-clay";
      const badgeText = selectedPerson.aligned ? "Aligned (#1 Matched)" : "Survey Mismatch";
      const cleanTakeaway = selectedPerson.takeaway.replace(/:/g, ".").replace(/Checklist/g, "Pre-date survey");
      els.psychTakeaway.innerHTML = `
        <span class="badge ${badgeClass}">${badgeText}</span>
        <span>
          <strong>${escapeHtml(selectedPerson.label)}</strong> · ${selectedPerson.dates_count} dates,
          ${selectedPerson.yes_count} Yes votes, ${selectedPerson.match_count} mutual matches.
          ${escapeHtml(cleanTakeaway)}
        </span>
      `;
    } else {
      const cohortLabel =
        state.cohort === "women" ? "Women" : state.cohort === "men" ? "Men" : "All Daters";
      els.psychTakeaway.innerHTML = `
        <span class="badge badge-amber">${cohortLabel} (${source.n_dates.toLocaleString()} dates)</span>
        <span>
          On their pre-date survey, ${cohortLabel.toLowerCase()} say Intelligence and Warmth make up <strong>${source.intel_plus_sinc_stated_pct}%</strong> of what matters.
          In real 4-minute dates, Physical Spark, Shared Vibe, and Fun drive <strong>${source.top3_revealed_pct}%</strong> of positive decision weight (lifting prediction accuracy from <strong>${source.stated_auc.toFixed(3)} to ${source.revealed_auc.toFixed(3)}</strong>).
        </span>
      `;
    }
  }

  function getActiveMarketMetrics() {
    const market = state.data.tab2_market;
    const stageKey = market.stage_order[state.stageIdx];
    const stage = market.stages[stageKey];
    const greedyStage = market.stages.greedy;

    if (state.roomId === "all") {
      return {
        stage,
        isAllRooms: true,
        nPeople: stage.total_people,
        zeroMatches: stage.zero_matches,
        zeroPct: stage.zero_match_pct,
        zeroReductionPct: stage.zero_reduction_pct,
        regretPairs: stage.regret_pairs,
        regretReductionPct: stage.regret_reduction_pct,
        mutualMatches: stage.real_mutual_matches,
        mutualLiftPct: stage.mutual_lift_pct,
        peakPitches: stage.avg_top_woman_pitches,
        greedyMutual: greedyStage.real_mutual_matches,
        greedyZeroPct: greedyStage.zero_match_pct,
      };
    }

    const waveId = Number(state.roomId);
    const wave = stage.waves.find((w) => w.wave === waveId);
    const greedyWave = greedyStage.waves.find((w) => w.wave === waveId);
    const zeroRed =
      greedyWave.zero_matches > 0
        ? ((greedyWave.zero_matches - wave.zero_matches) / greedyWave.zero_matches) * 100
        : 0;
    const mutualLift =
      greedyWave.real_mutual_matches > 0
        ? ((wave.real_mutual_matches - greedyWave.real_mutual_matches) / greedyWave.real_mutual_matches) * 100
        : wave.real_mutual_matches > 0
          ? 100
          : 0;

    return {
      stage,
      wave,
      greedyWave,
      isAllRooms: false,
      nPeople: wave.n_people,
      zeroMatches: wave.zero_matches,
      zeroPct: wave.zero_match_pct,
      zeroReductionPct: zeroRed,
      regretPairs: wave.regret_pairs,
      regretReductionPct:
        greedyWave.regret_pairs > 0
          ? ((greedyWave.regret_pairs - wave.regret_pairs) / greedyWave.regret_pairs) * 100
          : 0,
      mutualMatches: wave.real_mutual_matches,
      mutualLiftPct: mutualLift,
      peakPitches: wave.top_woman_pitches,
      greedyMutual: greedyWave.real_mutual_matches,
      greedyZeroPct: greedyWave.zero_match_pct,
    };
  }

  function renderPileupChart(m) {
    const isGreedy = m.stage.key === "greedy";
    const items = m.isAllRooms
      ? m.stage.rank_curve.map((r) => ({
          label: `#${r.rank}`,
          greedy: r.greedy_avg_pitches,
          active: r.stage_avg_load,
          matchedRate: r.matched_rate_pct,
        }))
      : m.wave.profiles.map((p) => ({
          label: `#${p.rank}`,
          greedy: p.greedy_pitches,
          active: p.stage_load,
          matchedRate: p.matched * 100,
        }));

    if (m.isAllRooms) {
      els.pileupTitle.textContent = "From Attention Traffic Jams to Balanced Matching";
      els.pileupSub.textContent = isGreedy
        ? "In Winner-Take-All mode, the #1 profile draws an average of 4.4 competing pitches per room while ranks #6 to #10 get almost none."
        : "Dashed outline marks Winner-Take-All crowding. Solid olive bars show steady 1-to-1 slots after surplus pitches redirect down the line.";
    } else {
      els.pileupTitle.textContent = `Room ${m.wave.wave} Profiles Ordered by Initial Demand`;
      els.pileupSub.textContent = isGreedy
        ? `In Room ${m.wave.wave}, ${m.greedyWave.top_woman_pitches} men pitched the #1 woman at once while unchosen profiles received 0.`
        : `Dashed outline marks Room ${m.wave.wave} Winner-Take-All pile-up. Solid olive bars show balanced 1-to-1 matches in ${m.stage.key === "stable" ? "Stable Match" : m.stage.short_label}.`;
    }

    const W = 520;
    const H = 250;
    const pad = { top: 22, right: 16, bottom: 38, left: 38 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;

    const maxVal = Math.max(5, ...items.map((d) => Math.max(d.greedy, d.active)));
    const yMax = Math.ceil(maxVal);
    const barSlot = cw / Math.max(1, items.length);
    const barW = Math.max(8, Math.min(30, barSlot * 0.62));

    const yScale = (val) => pad.top + ch - (val / yMax) * ch;
    const ticks = [0, Math.round(yMax / 2), yMax];

    const gridSvg = ticks
      .map((t) => {
        const y = yScale(t);
        return `
          <line x1="${pad.left}" y1="${y}" x2="${W - pad.right}" y2="${y}" stroke="${PALETTE.grid}" stroke-dasharray="3 3" />
          <text x="${pad.left - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="${PALETTE.faint}">${t}</text>
        `;
      })
      .join("");

    const barsSvg = items
      .map((d, idx) => {
        const cx = pad.left + idx * barSlot + barSlot / 2;
        const x = cx - barW / 2;
        const gy = yScale(d.greedy);
        const gh = pad.top + ch - gy;
        const ay = yScale(d.active);
        const ah = pad.top + ch - ay;
        const fill = isGreedy ? PALETTE.clay : PALETTE.olive;

        return `
          <g>
            ${
              !isGreedy && d.greedy > 0
                ? `<rect x="${x}" y="${gy}" width="${barW}" height="${gh}" rx="3" fill="none" stroke="${PALETTE.muted}" stroke-width="1.5" stroke-dasharray="3 2" opacity="0.7">
                     <title>Profile ${d.label}: ${d.greedy} Winner-Take-All pitches</title>
                   </rect>`
                : ""
            }
            <rect x="${x}" y="${ay}" width="${barW}" height="${Math.max(0, ah)}" rx="3" fill="${fill}" opacity="0.92">
              <title>Profile ${d.label}: ${d.active} (${d.matchedRate.toFixed(0)}% matched)</title>
            </rect>
            ${
              items.length <= 16 || idx % 2 === 0
                ? `<text x="${cx}" y="${H - 16}" text-anchor="middle" font-size="10.5" fill="${PALETTE.muted}">${d.label}</text>`
                : ""
            }
          </g>
        `;
      })
      .join("");

    els.pileupChart.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Proposal pile-up and capacity-capped redistribution chart">
        ${gridSvg}
        ${barsSvg}
        <text x="${W / 2}" y="${H - 2}" text-anchor="middle" font-size="11" fill="${PALETTE.faint}">Profile Popularity Rank (Left = Most In-Demand)</text>
      </svg>
    `;
  }

  function renderRoomsChart(m) {
    const greedyWaves = state.data.tab2_market.stages.greedy.waves;
    const activeWaves = m.stage.waves;

    const W = 520;
    const H = 250;
    const pad = { top: 22, right: 12, bottom: 38, left: 40 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const slot = cw / activeWaves.length;
    const bw = Math.max(6, slot * 0.64);
    const yScale = (pct) => pad.top + ch - (pct / 100) * ch;

    const gridSvg = [0, 25, 50, 75]
      .map((t) => {
        const y = yScale(t);
        return `
          <line x1="${pad.left}" y1="${y}" x2="${W - pad.right}" y2="${y}" stroke="${PALETTE.grid}" stroke-dasharray="3 3" />
          <text x="${pad.left - 6}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="${PALETTE.faint}">${t}%</text>
        `;
      })
      .join("");

    const barsSvg = activeWaves
      .map((w, idx) => {
        const gw = greedyWaves[idx];
        const x = pad.left + idx * slot + (slot - bw) / 2;
        const gy = yScale(gw.zero_match_pct);
        const gh = pad.top + ch - gy;
        const ay = yScale(w.zero_match_pct);
        const ah = pad.top + ch - ay;
        const isSelected = String(w.wave) === String(state.roomId);
        const activeColor = m.stage.key === "greedy" ? PALETTE.clay : PALETTE.olive;

        return `
          <g class="room-bar-group" data-wave="${w.wave}">
            <rect class="room-bar-hit" x="${pad.left + idx * slot}" y="${pad.top}" width="${slot}" height="${ch + 20}" fill="${isSelected ? "rgba(33,38,34,0.07)" : "transparent"}"></rect>
            <rect x="${x}" y="${gy}" width="${bw}" height="${gh}" rx="2" fill="${PALETTE.muted}" opacity="0.22"></rect>
            <rect x="${x}" y="${ay}" width="${bw}" height="${Math.max(2, ah)}" rx="2" fill="${activeColor}" stroke="${isSelected ? PALETTE.ink : "none"}" stroke-width="1.5"></rect>
            <text x="${x + bw / 2}" y="${H - 16}" text-anchor="middle" font-size="9.5" font-weight="${isSelected ? "700" : "400"}" fill="${isSelected ? PALETTE.ink : PALETTE.muted}">${w.wave}</text>
            <title>Room ${w.wave} (${w.n_people} daters): Winner-Take-All ${gw.zero_match_pct}% empty-handed vs. ${m.stage.key === "greedy" ? "Winner-Take-All" : m.stage.key === "stable" ? "Stable Match" : m.stage.short_label} ${w.zero_match_pct}%</title>
          </g>
        `;
      })
      .join("");

    els.roomsChart.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Empty-handed percentage across all 21 Columbia rooms">
        ${gridSvg}
        ${barsSvg}
        <text x="${W / 2}" y="${H - 2}" text-anchor="middle" font-size="11" fill="${PALETTE.faint}">Columbia Room (#1 to #21) · Click any bar to filter</text>
      </svg>
    `;

    els.roomsChart.querySelectorAll(".room-bar-group").forEach((g) => {
      g.addEventListener("click", () => {
        const wave = g.getAttribute("data-wave");
        state.roomId = state.roomId === wave ? "all" : wave;
        els.roomSelect.value = state.roomId;
        renderMarketTab();
      });
    });
  }

  function renderMarketTab() {
    const m = getActiveMarketMetrics();
    const isGreedy = m.stage.key === "greedy";

    els.stageSlider.value = String(state.stageIdx);
    els.stageBtns.forEach((btn) => {
      btn.classList.toggle("is-active", Number(btn.dataset.stageIdx) === state.stageIdx);
    });
    els.toggleGreedyGsBtn.textContent =
      state.stageIdx === 3 ? "Back to Winner-Take-All" : "Jump to Stable Match";
    els.stageDesc.textContent = cleanStageDescription(m.stage.key, m.stage.description);

    els.t2KpiZero.textContent = `${m.zeroPct.toFixed(1)}%`;
    els.t2KpiZero.className = `kpi-value ${isGreedy ? "is-alert" : "is-good"}`;
    els.t2KpiZeroSub.textContent = isGreedy
      ? `${m.zeroMatches} of ${m.nPeople} daters left with 0 matches`
      : `${m.zeroMatches} of ${m.nPeople} unmatched (-${m.zeroReductionPct.toFixed(1)}% vs. Winner-Take-All ${m.greedyZeroPct.toFixed(1)}%)`;

    els.t2KpiRegret.textContent = m.regretPairs.toLocaleString();
    els.t2KpiRegret.className = `kpi-value ${m.regretPairs === 0 ? "is-good" : "is-alert"}`;
    els.t2KpiRegretSub.textContent =
      m.regretPairs === 0
        ? "Zero pairs who would both rather swap to each other"
        : "Pairs split up even though both liked each other more";

    els.t2KpiMutual.textContent = String(m.mutualMatches);
    els.t2KpiMutual.className = `kpi-value ${!isGreedy && m.mutualMatches > m.greedyMutual ? "is-good" : ""}`;
    els.t2KpiMutualSub.textContent = isGreedy
      ? "Verified Columbia mutual Yeses captured in Round 1"
      : `${m.mutualMatches >= m.greedyMutual ? "+" : ""}${m.mutualLiftPct.toFixed(1)}% vs. Winner-Take-All (${m.greedyMutual} mutual dates)`;

    els.t2KpiPeak.textContent = isGreedy ? `${m.peakPitches.toFixed(1)}×` : "1.0×";
    els.t2KpiPeakSub.textContent = isGreedy
      ? (m.isAllRooms ? "Average competing pitches on #1 profile per room" : `Competing pitches on #1 profile in Room ${m.wave.wave}`)
      : "Capacity-capped: overflow redirects to mutual #2/#3 fits";

    renderPileupChart(m);
    renderRoomsChart(m);
  }

  function renderOverloadInset() {
    const overload = state.data.tab2_choice_overload;
    const isRoom = state.overloadMode === "room";
    const rows = isRoom ? overload.by_room_size : overload.by_date_order;

    els.overloadBtns.forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.overload === state.overloadMode);
    });

    const W = 540;
    const H = 225;
    const pad = { top: 24, right: 20, bottom: 38, left: 42 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const yMax = 55;
    const yScale = (v) => pad.top + ch - (v / yMax) * ch;
    const slot = cw / rows.length;
    const bw = Math.min(34, slot * 0.28);

    const gridSvg = [0, 15, 30, 45]
      .map((t) => {
        const y = yScale(t);
        return `
          <line x1="${pad.left}" y1="${y}" x2="${W - pad.right}" y2="${y}" stroke="${PALETTE.grid}" stroke-dasharray="3 3" />
          <text x="${pad.left - 6}" y="${y + 4}" text-anchor="end" font-size="11" fill="${PALETTE.faint}">${t}%</text>
        `;
      })
      .join("");

    const barsSvg = rows
      .map((r, idx) => {
        const cx = pad.left + idx * slot + slot / 2;
        const yYes = yScale(r.yes_rate_pct);
        const hYes = pad.top + ch - yYes;
        const yMatch = yScale(r.match_rate_pct);
        const hMatch = pad.top + ch - yMatch;

        return `
          <g>
            <rect x="${cx - bw - 3}" y="${yYes}" width="${bw}" height="${hYes}" rx="4" fill="${PALETTE.muted}" opacity="0.82"></rect>
            <text x="${cx - bw / 2 - 3}" y="${yYes - 5}" text-anchor="middle" font-size="10.5" font-weight="600" fill="${PALETTE.muted}">${r.yes_rate_pct}%</text>

            <rect x="${cx + 3}" y="${yMatch}" width="${bw}" height="${hMatch}" rx="4" fill="${PALETTE.amberDark}"></rect>
            <text x="${cx + bw / 2 + 3}" y="${yMatch - 5}" text-anchor="middle" font-size="10.5" font-weight="700" fill="${PALETTE.amberDark}">${r.match_rate_pct}%</text>

            <text x="${cx}" y="${H - 12}" text-anchor="middle" font-size="11" fill="${PALETTE.ink}">${escapeHtml(r.label)}</text>
          </g>
        `;
      })
      .join("");

    els.overloadChart.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Choice overload Yes rate and Mutual match rate comparison">
        ${gridSvg}
        ${barsSvg}
      </svg>
    `;

    const summaryHeadline = isRoom
      ? "<strong>Small rooms win on chemistry.</strong> Daters in rooms of 10 or fewer said Yes more often (<strong>46.0%</strong>) and matched at <strong>20.2%</strong>, compared to <strong>15.9%</strong> in large 16+ rooms."
      : "<strong>Fatigue sets in fast.</strong> By dates #11 to #15 of the evening, both Yes rates (<strong>43.7% to 40.0%</strong>) and mutual matches (<strong>18.2% to 14.4%</strong>) drop sharply.";

    els.overloadSummary.innerHTML = `
      <div class="legend-inline" style="margin-bottom:10px">
        <span class="legend-item"><span class="swatch" style="background:${PALETTE.muted}"></span> Yes Rate</span>
        <span class="legend-item"><span class="swatch" style="background:${PALETTE.amberDark}"></span> Mutual Match Rate</span>
      </div>
      <p style="margin:0">${summaryHeadline}</p>
      <div class="overload-stat-list">
        ${rows
          .map(
            (r) => `
            <div class="overload-stat-item">
              <span>${escapeHtml(r.label)} <small>(n=${r.n_dates.toLocaleString()})</small></span>
              <span><strong>${r.match_rate_pct}%</strong> match · ${r.yes_rate_pct}% yes</span>
            </div>`
          )
          .join("")}
      </div>
    `;
  }

  function renderCtoWeightsAndAuc() {
    const psych = state.data.tab1_psychology;
    const allCohort = psych.cohorts.all;
    const traits = psych.traits;

    // 1. Diverging SVG bar chart of standardized logistic regression coefficients
    const W = 500;
    const H = 260;
    const pad = { top: 20, right: 48, bottom: 24, left: 132 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;
    const minCoef = -0.45;
    const maxCoef = 1.2;
    const xScale = (v) => pad.left + ((v - minCoef) / (maxCoef - minCoef)) * cw;
    const zeroX = xScale(0);
    const rowH = ch / traits.length;

    const gridLines = [-0.3, 0, 0.5, 1.0]
      .map((t) => {
        const x = xScale(t);
        return `
          <line x1="${x}" y1="${pad.top}" x2="${x}" y2="${H - pad.bottom}" stroke="${t === 0 ? PALETTE.ink : PALETTE.grid}" stroke-width="${t === 0 ? 1.4 : 1}" stroke-dasharray="${t === 0 ? "" : "3 3"}" />
          <text x="${x}" y="${H - 6}" text-anchor="middle" font-size="10.5" fill="${PALETTE.muted}">${t > 0 ? "+" : ""}${t.toFixed(1)}</text>
        `;
      })
      .join("");

    const rowsSvg = traits
      .map((t, i) => {
        const coef = allCohort.revealed_coef[t.key];
        const y = pad.top + i * rowH + 6;
        const bh = rowH - 12;
        const barX = coef >= 0 ? zeroX : xScale(coef);
        const barW = Math.abs(xScale(coef) - zeroX);
        const fill = coef >= 0 ? PALETTE.amber : PALETTE.clay;
        const textX = coef >= 0 ? barX + barW + 6 : barX - 6;
        const anchor = coef >= 0 ? "start" : "end";

        return `
          <g>
            <text x="${pad.left - 10}" y="${y + bh / 2 + 4}" text-anchor="end" font-size="11.5" font-weight="600" fill="${PALETTE.ink}">${escapeHtml(t.label)}</text>
            <rect x="${barX}" y="${y}" width="${Math.max(2, barW)}" height="${bh}" rx="3" fill="${fill}"></rect>
            <text x="${textX}" y="${y + bh / 2 + 4}" text-anchor="${anchor}" font-size="11" font-weight="700" fill="${PALETTE.ink}">${coef >= 0 ? "+" : ""}${coef.toFixed(3)}</text>
          </g>
        `;
      })
      .join("");

    els.ctoWeightsChart.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Standardized logistic regression coefficients for all 6 traits">
        ${gridLines}
        ${rowsSvg}
      </svg>
    `;

    // 2. Cohort ROC-AUC Table
    const rows = [
      { label: "All Daters", data: psych.cohorts.all },
      { label: "Women", data: psych.cohorts.women },
      { label: "Men", data: psych.cohorts.men },
    ];
    els.ctoAucTable.innerHTML = `
      <table class="reading-table">
        <thead>
          <tr>
            <th>Cohort</th>
            <th>Dates (n)</th>
            <th>Survey Score</th>
            <th>Behavior Score</th>
            <th>5-Fold Unseen Check</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .map(
              (r) => `
              <tr>
                <td><strong>${r.label}</strong></td>
                <td class="mono-cell">${r.data.n_dates.toLocaleString()}</td>
                <td class="mono-cell">${r.data.stated_auc.toFixed(3)}</td>
                <td class="mono-cell"><strong>${r.data.revealed_auc.toFixed(3)}</strong></td>
                <td class="mono-cell">${r.data.revealed_cv_auc.toFixed(3)}</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    `;
  }

  function renderCtoWavesChart() {
    const greedyWaves = state.data.tab2_market.stages.greedy.waves;
    const stableWaves = state.data.tab2_market.stages.stable.waves;

    const W = 940;
    const H = 265;
    const pad = { top: 28, right: 20, bottom: 42, left: 46 };
    const cw = W - pad.left - pad.right;
    const ch = H - pad.top - pad.bottom;

    const maxMutual = Math.max(12, ...stableWaves.map((w) => w.real_mutual_matches), ...greedyWaves.map((w) => w.real_mutual_matches));
    const yScale = (v) => pad.top + ch - (v / maxMutual) * ch;
    const slot = cw / greedyWaves.length;
    const bw = Math.max(7, slot * 0.34);

    const gridSvg = [0, 4, 8, 12]
      .filter((t) => t <= maxMutual)
      .map((t) => {
        const y = yScale(t);
        return `
          <line x1="${pad.left}" y1="${y}" x2="${W - pad.right}" y2="${y}" stroke="${PALETTE.grid}" stroke-dasharray="3 3" />
          <text x="${pad.left - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="${PALETTE.faint}">${t}</text>
        `;
      })
      .join("");

    const barsSvg = greedyWaves
      .map((gw, idx) => {
        const sw = stableWaves[idx];
        const cx = pad.left + idx * slot + slot / 2;
        const gy = yScale(gw.real_mutual_matches);
        const gh = pad.top + ch - gy;
        const sy = yScale(sw.real_mutual_matches);
        const sh = pad.top + ch - sy;

        return `
          <g>
            <rect x="${cx - bw - 1.5}" y="${gy}" width="${bw}" height="${Math.max(1, gh)}" rx="2" fill="${PALETTE.clay}" opacity="0.82">
              <title>Wave ${gw.wave} Winner-Take-All: ${gw.real_mutual_matches} real mutual matches (${gw.zero_match_pct}% empty-handed)</title>
            </rect>
            <rect x="${cx + 1.5}" y="${sy}" width="${bw}" height="${Math.max(1, sh)}" rx="2" fill="${PALETTE.olive}">
              <title>Wave ${sw.wave} Stable Match: ${sw.real_mutual_matches} real mutual matches (${sw.zero_match_pct}% empty-handed)</title>
            </rect>
            <text x="${cx}" y="${H - 18}" text-anchor="middle" font-size="10.5" fill="${PALETTE.muted}">W${gw.wave}</text>
          </g>
        `;
      })
      .join("");

    els.ctoWavesChart.innerHTML = `
      <div class="legend-inline" style="margin: 12px 0 8px;">
        <span class="legend-item"><span class="swatch" style="background:${PALETTE.clay}"></span> Winner-Take-All (Top-1 Rush · 68 total real matches)</span>
        <span class="legend-item"><span class="swatch" style="background:${PALETTE.olive}"></span> Game-Theory Stable Match (117 total real matches, +72.1%)</span>
      </div>
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Per-wave comparison of verified mutual dates across all 21 Columbia waves">
        ${gridSvg}
        ${barsSvg}
        <text x="${W / 2}" y="${H - 2}" text-anchor="middle" font-size="11" fill="${PALETTE.faint}">Columbia Experimental Waves (W1 to W21) · Y-axis = Confirmed Mutual Couples Captured</text>
      </svg>
    `;
  }

  function bindEvents() {
    els.tabBtns.forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    els.cohortBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.cohort = btn.dataset.cohort;
        state.participantId = "";
        els.participantSelect.value = "";
        renderPsychologyExplorer();
      });
    });

    els.participantSelect.addEventListener("change", (e) => {
      state.participantId = e.target.value;
      renderPsychologyExplorer();
    });

    els.randomDaterBtn.addEventListener("click", () => {
      const list = state.data.tab1_psychology.participants;
      const pool = list.filter((p) => String(p.id) !== String(state.participantId));
      const pick = pool[Math.floor(Math.random() * pool.length)] || list[0];
      state.participantId = String(pick.id);
      els.participantSelect.value = state.participantId;
      renderPsychologyExplorer();
    });

    els.stageSlider.addEventListener("input", (e) => {
      state.stageIdx = Number(e.target.value);
      renderMarketTab();
    });

    els.stageBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.stageIdx = Number(btn.dataset.stageIdx);
        renderMarketTab();
      });
    });

    els.toggleGreedyGsBtn.addEventListener("click", () => {
      state.stageIdx = state.stageIdx === 3 ? 0 : 3;
      renderMarketTab();
    });

    els.roomSelect.addEventListener("change", (e) => {
      state.roomId = e.target.value;
      renderMarketTab();
    });

    els.overloadBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.overloadMode = btn.dataset.overload;
        renderOverloadInset();
      });
    });
  }

  async function init() {
    cacheElements();
    state.data = await loadData();
    populateSelectors();
    bindEvents();
    renderHeadlineSummaryAndTab1Static();
    renderPsychologyExplorer();
    renderMarketTab();
    renderOverloadInset();
    renderCtoWeightsAndAuc();
    renderCtoWavesChart();
  }

  document.addEventListener("DOMContentLoaded", () => {
    init().catch((err) => {
      const main = document.querySelector("main");
      if (main) {
        main.innerHTML = `<section class="band band-cream"><div class="container"><div class="lab-card"><h3>Unable to load experiment data</h3><p>${escapeHtml(err.message)}</p></div></div></section>`;
      }
    });
  });
})();
