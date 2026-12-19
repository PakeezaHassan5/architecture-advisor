/* Client Tier Application (Browser SPA)
 * Classes align directly with the project Class Diagram:
 * ClientInputValidator, UIStateStore, RequirementFormComponent,
 * RecommendationDashboardView, ExportHistoryFeedbackView.
 * All visible UI copy strictly avoids hyphens.
 */

const QA_DEFINITIONS = [
  { key: "scalability", label: "More users", defaultVal: 3 },
  { key: "security", label: "Protect data", defaultVal: 4 },
  { key: "performance", label: "Quick response", defaultVal: 3 },
  { key: "maintainability", label: "Easy to maintain", defaultVal: 4 },
  { key: "extensibility", label: "Easy to change", defaultVal: 3 },
  { key: "simplicity", label: "Keep it simple", defaultVal: 4 },
  { key: "consistency", label: "Keep in sync", defaultVal: 4 },
  { key: "faultIsolation", label: "Limit failures", defaultVal: 2 },
];

const QUICK_FOLLOWUPS = [
  "My team is growing and we need to release changes separately",
  "Why might separate services not be a good fit?",
  "It must respond quickly, even after periods of no use",
  "Outside developers need to add their own features",
  "We have a small team and a tight budget",
];

class ClientInputValidator {
  validateForm(data) {
    const errors = [];
    if (!data.systemName || data.systemName.trim().length < 2) {
      errors.push("Please enter a project name (at least 2 characters).");
    }
    if (!data.domain || !data.domain.trim()) {
      errors.push("Please choose a project type.");
    }
    if (!data.functionalNeeds || data.functionalNeeds.trim().length < 15) {
      errors.push("Please tell us what the project should do (at least 15 characters).");
    }
    return { valid: errors.length === 0, errors };
  }
}

class UIStateStore {
  constructor() {
    this.sessionId = "account";
    this.user = null;
    this.currentReqId = null;
    this.currentRecId = null;
    this.currentReport = null;
    this.presets = [];
    this.kbPatterns = [];
    this.overallRating = 5;
    this.clarityRating = 5;
  }

  setRecommendation(res) {
    this.currentReqId = res.reqId;
    this.currentRecId = res.recId;
    this.currentReport = res.report;
  }
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(message, kind) {
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = `toast toast_${kind || "info"}`;
  el.textContent = message;
  stack.appendChild(el);
  requestAnimationFrame(() => el.classList.add("show"));
  setTimeout(() => {
    el.classList.remove("show");
    setTimeout(() => el.remove(), 300);
  }, 3600);
}

async function api(path, options) {
  const opts = Object.assign({}, options || {});
  if (opts.body && typeof opts.body !== "string") {
    opts.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    opts.body = JSON.stringify(opts.body);
  }
  let resp;
  try {
    resp = await fetch(path, opts);
  } catch (err) {
    showToast("Network problem. Check your connection and try again.", "error");
    throw err;
  }
  let data = {};
  try {
    data = await resp.json();
  } catch (err) {
    data = {};
  }
  if (resp.status === 401 && !path.startsWith("/api/auth/")) {
    if (typeof Router !== "undefined" && Router.store && Router.store.user) {
      Router.store.user = null;
      showToast("Your session expired. Please log in again.", "error");
    }
    AuthController.showAuth("login");
  }
  data.httpStatus = resp.status;
  return data;
}

class RecommendationDashboardView {
  constructor(store) {
    this.store = store;
  }

  renderResults(responsePayload) {
    const { report, piiWarnings, quota } = responsePayload;
    document.getElementById("emptyState").classList.add("hidden");
    document.getElementById("resultsContainer").classList.remove("hidden");

    const piiBox = document.getElementById("piiAlertBox");
    if (piiWarnings && piiWarnings.length > 0) {
      piiBox.innerHTML = "<strong>Private details hidden:</strong> We removed possible sensitive information before creating your plan.";
      piiBox.classList.remove("hidden");
    } else {
      piiBox.classList.add("hidden");
    }

    const followUpBanner = document.getElementById("followUpBanner");
    if (report.followUpNote) {
      followUpBanner.textContent = report.followUpNote;
      followUpBanner.classList.remove("hidden");
    } else {
      followUpBanner.classList.add("hidden");
    }

    document.getElementById("telemetryStrip").innerHTML = `
      <span class="telemetry_item"><strong>Budget used:</strong> $${Number(quota.spentUsd || 0).toFixed(2)} of $${Number(quota.budgetCapUsd || 100).toFixed(0)}</span>
    `;

    this.renderSpotlight(report.candidates[0]);
    this.renderRunnerUps(report.candidates.slice(1));
    this.renderRadarChart(report.qualityAttributes, report.candidates[0]);
    this.renderAllScores(report.allRanked);
    this.renderTradeOffMatrix(report.tradeoffMatrix);
  }

  renderRadialRing(score) {
    const radius = 25;
    const circumference = 2 * Math.PI * radius;
    const offset = circumference - (Number(score) / 100) * circumference;
    return `
      <svg class="radial_ring" viewBox="0 0 64 64" aria-hidden="true">
        <circle cx="32" cy="32" r="${radius}" fill="none" stroke="#e9dccb" stroke-width="6"></circle>
        <circle cx="32" cy="32" r="${radius}" fill="none" stroke="#865634" stroke-width="6"
          stroke-linecap="round"
          stroke-dasharray="${circumference.toFixed(2)}"
          stroke-dashoffset="${offset.toFixed(2)}"
          transform="rotate(270 32 32)"></circle>
        <text x="32" y="36" text-anchor="middle" font-size="13" font-weight="800" fill="#332014">${escapeHtml(score)}%</text>
      </svg>`;
  }

  renderSpotlight(opt) {
    const container = document.getElementById("heroSpotlight");
    if (!opt) {
      container.innerHTML = "";
      return;
    }

    const driversHtml = (opt.fitDrivers || [])
      .map((d) => `<span class="driver_chip">${escapeHtml(d)}</span>`)
      .join("");
    const cautionsHtml = (opt.cautions || [])
      .map((c) => `<span class="caution_chip">${escapeHtml(c)}</span>`)
      .join("");
    const strengthsHtml = (opt.strengths || [])
      .slice(0, 3)
      .map((s) => `<li>${escapeHtml(s)}</li>`)
      .join("");
    const weaknessesHtml = (opt.weaknesses || [])
      .slice(0, 3)
      .map((w) => `<li>${escapeHtml(w)}</li>`)
      .join("");
    const stacksHtml = (opt.curatedStacks || [])
      .map(
        (st) => `
      <div class="stack_card">
        <strong>${escapeHtml(st.name)}</strong>
        <div><b>Website:</b> ${escapeHtml(st.frontend)}</div>
        <div><b>App server:</b> ${escapeHtml(st.backend)}</div>
        <div><b>Data storage:</b> ${escapeHtml(st.database)}</div>
        <div><b>Hosting:</b> ${escapeHtml(st.infra)}</div>
        <div class="muted_text mt_xs">${escapeHtml(st.rationale)}</div>
      </div>`
      )
      .join("");

    const diagramHtml = this.renderVisualDiagram(opt.diagramNodes || []);

    container.innerHTML = `
      <article class="card spotlight_card">
        <div class="spotlight_top">
          <div>
            <span class="rank_tag">Best fit</span>
            <h2 class="style_heading">${escapeHtml(opt.styleName)}</h2>
            <span class="muted_text">${escapeHtml(opt.shortTag)}</span>
          </div>
          <div class="radial_score">
            ${this.renderRadialRing(opt.matchScore)}
            <div class="radial_meta">
              <strong>${escapeHtml(opt.matchScore)}% Fit</strong>
              <span>${escapeHtml(opt.confidence)} confidence</span>
            </div>
          </div>
        </div>

        <p>${escapeHtml(opt.rationale)}</p>

        <div class="drivers_wrap">${driversHtml}${cautionsHtml}</div>

        <div class="detail_split">
          <div class="sub_panel">
            <h4>What works well</h4>
            <ul class="clean_list">${strengthsHtml}</ul>
          </div>
          <div class="sub_panel">
            <h4>Things to consider</h4>
            <ul class="clean_list">${weaknessesHtml}</ul>
          </div>
        </div>

        <div class="sub_panel">
          <h4>Suggested tools</h4>
          <div class="stacks_grid">${stacksHtml}</div>
        </div>

        <div class="diagram_box">
          <div class="section_label mb_xs">How the parts fit together</div>
          ${diagramHtml}
        </div>

        <div class="citation_footer">
          <span><strong>Source:</strong> ${escapeHtml(opt.citation.literatureSource)}</span>
          <span><strong>Reviewed:</strong> ${escapeHtml(opt.citation.reviewDate)}</span>
        </div>
      </article>`;
  }

  renderRunnerUps(alternatives) {
    const grid = document.getElementById("runnerUpGrid");
    grid.innerHTML = alternatives
      .map((opt, idx) => {
        const rankNum = idx + 2;
        const driversHtml = (opt.fitDrivers || [])
          .slice(0, 2)
          .map((d) => `<span class="driver_chip">${escapeHtml(d)}</span>`)
          .join("");
        const stacksHtml = (opt.curatedStacks || [])
          .slice(0, 1)
          .map(
            (st) => `
          <div class="stack_card mt_sm">
            <strong>${escapeHtml(st.name)}</strong>
            <div><b>Website:</b> ${escapeHtml(st.frontend)}</div>
            <div><b>App server:</b> ${escapeHtml(st.backend)}</div>
            <div><b>Data storage:</b> ${escapeHtml(st.database)}</div>
          </div>`
          )
          .join("");
        const diagramHtml = this.renderVisualDiagram(opt.diagramNodes || []);
        const detailId = `altDetails_${rankNum}`;

        return `
        <article class="card runner_card">
          <div>
            <div class="runner_top">
              <div>
                <span class="rank_tag rank_tag_alt">Another option</span>
                <h3 class="runner_title">${escapeHtml(opt.styleName)}</h3>
                <span class="muted_text">${escapeHtml(opt.shortTag)}</span>
              </div>
              <div class="runner_score">${escapeHtml(opt.matchScore)}%</div>
            </div>

            <div class="score_bar_track">
              <div class="score_bar_fill" style="width:${Number(opt.matchScore)}%"></div>
            </div>

            <p class="kb_summary">${escapeHtml(opt.rationale)}</p>
            <div class="drivers_wrap">${driversHtml}</div>

            <div id="${detailId}" class="hidden">
              ${stacksHtml}
              <div class="diagram_box">${diagramHtml}</div>
            </div>
          </div>

          <div>
            <button type="button" class="chip_btn details_toggle" data-target="${detailId}">
              See suggested tools
            </button>
            <div class="citation_footer">
              <span><strong>Citation:</strong> ${escapeHtml(opt.citation.literatureSource)}</span>
            </div>
          </div>
        </article>`;
      })
      .join("");

    grid.querySelectorAll(".details_toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetEl = document.getElementById(btn.getAttribute("data-target"));
        const isHidden = targetEl.classList.toggle("hidden");
        btn.textContent = isHidden ? "See suggested tools" : "Hide details";
      });
    });
  }

  renderRadarChart(userQA, topCandidate) {
    const wrap = document.getElementById("radarChartWrap");
    const kbEntry = (this.store.kbPatterns || []).find((p) => p.styleId === topCandidate.styleId);
    const styleCaps = kbEntry ? kbEntry.capabilities : null;

    const axes = QA_DEFINITIONS;
    const cx = 168;
    const cy = 142;
    const maxR = 84;
    const angleStep = (2 * Math.PI) / axes.length;

    const ringPolygons = [1, 2, 3, 4, 5]
      .map((level) => {
        const r = (level / 5) * maxR;
        const pts = axes
          .map((_, idx) => {
            const a = -Math.PI / 2 + idx * angleStep;
            return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
          })
          .join(" ");
        return `<polygon points="${pts}" fill="none" stroke="#e4d4c2" stroke-width="1"></polygon>`;
      })
      .join("");

    const axisLines = axes
      .map((ax, idx) => {
        const a = -Math.PI / 2 + idx * angleStep;
        const cosA = Math.cos(a);
        const sinA = Math.sin(a);
        const x2 = (cx + maxR * cosA).toFixed(1);
        const y2 = (cy + maxR * sinA).toFixed(1);
        const lx = (cx + (maxR + 14) * cosA).toFixed(1);
        const ly = (cy + (maxR + 14) * sinA + (Math.abs(sinA) < 0.25 ? 3 : sinA > 0 ? 7 : -2)).toFixed(1);
        const anchor = Math.abs(cosA) < 0.2 ? "middle" : cosA > 0 ? "start" : "end";
        return `
          <line x1="${cx}" y1="${cy}" x2="${x2}" y2="${y2}" stroke="#e4d4c2" stroke-width="1"></line>
          <text x="${lx}" y="${ly}" text-anchor="${anchor}" font-size="9.5" font-weight="700" fill="#6a503e">${escapeHtml(ax.label)}</text>`;
      })
      .join("");

    const buildPolygon = (sourceMap, fill, stroke) => {
      const pts = axes
        .map((ax, idx) => {
          const val = Math.max(1, Math.min(5, Number((sourceMap && sourceMap[ax.key]) || 3)));
          const r = (val / 5) * maxR;
          const a = -Math.PI / 2 + idx * angleStep;
          return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
        })
        .join(" ");
      return `<polygon points="${pts}" fill="${fill}" stroke="${stroke}" stroke-width="2"></polygon>`;
    };

    const userPoly = buildPolygon(userQA, "rgba(178, 120, 72, 0.22)", "#b27848");
    const stylePoly = styleCaps
      ? buildPolygon(styleCaps, "rgba(134, 86, 52, 0.28)", "#6d4325")
      : "";

    wrap.innerHTML = `
      <svg width="336" height="284" viewBox="0 0 336 284" role="img" aria-label="Your goals compared with the best fit">
        ${ringPolygons}
        ${axisLines}
        ${userPoly}
        ${stylePoly}
      </svg>
      <div class="radar_legend">
        <span><i class="legend_dot" style="background:#b27848"></i>Your goals</span>
        <span><i class="legend_dot" style="background:#6d4325"></i>${escapeHtml(topCandidate.styleName)}</span>
      </div>`;
  }

  renderVisualDiagram(layers) {
    return layers
      .map((layer, index) => {
        const nodes = (layer.nodes || [])
          .map((n) => `<span class="diagram_node">${escapeHtml(n)}</span>`)
          .join("");
        const arrow = index < layers.length - 1 ? `<div class="diagram_arrow" aria-hidden="true">&#8595;</div>` : "";
        return `
          <div class="diagram_layer">
            <div class="diagram_layer_label">${escapeHtml(layer.layer)}</div>
            <div class="diagram_nodes">${nodes}</div>
          </div>
          ${arrow}`;
      })
      .join("");
  }

  renderAllScores(allRanked) {
    const el = document.getElementById("allScoresChart");
    el.innerHTML = (allRanked || [])
      .map(
        (item) => `
      <div class="bar_row">
        <span><strong>${escapeHtml(item.styleName)}</strong></span>
        <div class="score_bar_track">
          <div class="score_bar_fill" style="width:${Number(item.matchScore)}%"></div>
        </div>
        <span>${escapeHtml(item.matchScore)}%</span>
      </div>`
      )
      .join("");
  }

  renderTradeOffMatrix(matrix) {
    const table = document.getElementById("tradeoffTable");
    const headerCells = (matrix.columns || [])
      .map((c) => `<th>${escapeHtml(c)}</th>`)
      .join("");
    const bodyRows = (matrix.rows || [])
      .map((row) => {
        const cells = (row.values || []).map((v) => `<td>${escapeHtml(v)}</td>`).join("");
        return `<tr><td><strong>${escapeHtml(row.criterion)}</strong></td>${cells}</tr>`;
      })
      .join("");
    table.innerHTML = `
      <thead><tr><th>What matters</th>${headerCells}</tr></thead>
      <tbody>${bodyRows}</tbody>`;
  }
}

class ExportHistoryFeedbackView {
  constructor(store, dashboardView) {
    this.store = store;
    this.dashboardView = dashboardView;
  }

  renderRatingPills() {
    const renderGroup = (containerId, currentVal, onSelect) => {
      const el = document.getElementById(containerId);
      el.innerHTML = [1, 2, 3, 4, 5]
        .map(
          (n) =>
            `<button type="button" class="rate_pill ${n === currentVal ? "selected" : ""}" data-val="${n}">${n}</button>`
        )
        .join("");
      el.querySelectorAll(".rate_pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          const val = Number(btn.getAttribute("data-val"));
          onSelect(val);
          renderGroup(containerId, val, onSelect);
        });
      });
    };

    renderGroup("overallRatingPills", this.store.overallRating, (v) => {
      this.store.overallRating = v;
    });
    renderGroup("clarityRatingPills", this.store.clarityRating, (v) => {
      this.store.clarityRating = v;
    });
  }

  bindEvents() {
    this.renderRatingPills();

    document.getElementById("exportMdBtn").addEventListener("click", () => {
      if (!this.store.currentRecId) return;
      window.location.href = `/api/export/${encodeURIComponent(this.store.currentRecId)}?format=markdown`;
    });

    document.getElementById("exportPdfBtn").addEventListener("click", () => {
      if (!this.store.currentRecId) return;
      window.location.href = `/api/export/${encodeURIComponent(this.store.currentRecId)}?format=pdf`;
    });

    document.getElementById("feedbackForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!this.store.currentRecId) return;
      const comments = document.getElementById("feedbackComments").value.trim();

      const data = await api("/api/feedback", {
        method: "POST",
        body: {
          recId: this.store.currentRecId,
          rating: this.store.overallRating,
          clarityRating: this.store.clarityRating,
          comments,
        },
      });
      const statusEl = document.getElementById("feedbackStatus");
      if (data.ok) {
        statusEl.textContent = "Feedback saved to evaluation log. Thank you.";
        statusEl.classList.remove("hidden");
        document.getElementById("feedbackComments").value = "";
        showToast("Thanks, your rating was saved.", "success");
      }
    });

    document.getElementById("refreshHistoryBtn").addEventListener("click", () => {
      this.loadHistory();
    });
  }

  async loadHistory() {
    const listEl = document.getElementById("historyList");
    listEl.innerHTML = `<div class="skeleton_row"></div><div class="skeleton_row"></div>`;
    const data = await api("/api/history");
    const items = data.history || [];
    if (items.length === 0) {
      listEl.innerHTML = `
        <div class="empty_block">
          <strong>No evaluations yet</strong>
          <p class="muted_text">Run your first architecture evaluation and it will appear here.</p>
          <button type="button" class="btn_primary" data-goto="advisorView">Open Advisor Studio</button>
        </div>`;
      bindGotoButtons(listEl);
      return;
    }
    listEl.innerHTML = items
      .map(
        (item) => `
      <div class="history_row">
        <div>
          <strong>${escapeHtml(item.systemName)}</strong>
          <span class="badge_soft ml_sm">${escapeHtml(item.domain)}</span>
          <div class="muted_text">Top Match: ${escapeHtml(item.topStyle)} (${escapeHtml(item.topScore)}%) · ${escapeHtml(item.createdAt)}</div>
        </div>
        <button class="chip_btn" data-rec-id="${escapeHtml(item.recId)}">Open Report</button>
      </div>`
      )
      .join("");

    listEl.querySelectorAll("button[data-rec-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const recId = btn.getAttribute("data-rec-id");
        const rec = await api(`/api/recommendation/${encodeURIComponent(recId)}`);
        if (!rec.recId) return;
        this.store.currentReqId = rec.reqId;
        this.store.currentRecId = rec.recId;
        this.store.currentReport = rec.report;
        this.dashboardView.renderResults({
          reqId: rec.reqId,
          recId: rec.recId,
          report: rec.report,
          piiWarnings: [],
          kbLatencyMs: 0.4,
          quota: { spentUsd: 0, budgetCapUsd: 100 },
        });
        switchTab("advisorView");
        showToast(`Opened report for ${rec.report.systemName || "your system"}`, "info");
      });
    });
  }
}

class RequirementFormComponent {
  constructor(store, validator, dashboardView) {
    this.store = store;
    this.validator = validator;
    this.dashboardView = dashboardView;
  }

  renderSliders() {
    const container = document.getElementById("qaSliders");
    container.innerHTML = QA_DEFINITIONS.map(
      (qa) => `
      <div class="qa_item">
        <label for="qa_${qa.key}">
          <span>${escapeHtml(qa.label)}</span>
          <span class="qa_val" id="val_${qa.key}">${qa.defaultVal}</span>
        </label>
        <input id="qa_${qa.key}" type="range" min="1" max="5" value="${qa.defaultVal}" />
      </div>`
    ).join("");

    QA_DEFINITIONS.forEach((qa) => {
      const input = document.getElementById(`qa_${qa.key}`);
      const valEl = document.getElementById(`val_${qa.key}`);
      input.addEventListener("input", () => {
        valEl.textContent = input.value;
      });
    });
  }

  async loadPresets() {
    const data = await api("/api/presets");
    this.store.presets = data.presets || [];
    const holder = document.getElementById("presetButtons");
    holder.innerHTML = this.store.presets
      .map((p) => `<button type="button" class="chip_btn" data-preset="${escapeHtml(p.id)}">${escapeHtml(p.label)}</button>`)
      .join("");

    holder.querySelectorAll("button[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        holder.querySelectorAll(".chip_btn").forEach((b) => b.classList.remove("active_chip"));
        btn.classList.add("active_chip");
        const found = this.store.presets.find((x) => x.id === btn.getAttribute("data-preset"));
        if (found) this.fillForm(found);
      });
    });
  }

  renderQuickFollowUps() {
    const holder = document.getElementById("quickFollowUpChips");
    holder.innerHTML = QUICK_FOLLOWUPS.map(
      (q) => `<button type="button" class="chip_btn" data-fq="${escapeHtml(q)}">${escapeHtml(q)}</button>`
    ).join("");

    holder.querySelectorAll("button[data-fq]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.getElementById("followUpInput").value = btn.getAttribute("data-fq");
      });
    });
  }

  fillForm(preset) {
    document.getElementById("systemName").value = preset.systemName;
    document.getElementById("domain").value = preset.domain;
    document.getElementById("teamSize").value = preset.teamSize;
    document.getElementById("budget").value = preset.budget;
    document.getElementById("teamSkill").value = preset.teamSkill;
    document.getElementById("trafficPattern").value = preset.trafficPattern;
    document.getElementById("functionalNeeds").value = preset.functionalNeeds;
    document.getElementById("technicalConstraints").value = preset.technicalConstraints || "";

    QA_DEFINITIONS.forEach((qa) => {
      const val = preset.qualityAttributes[qa.key] || qa.defaultVal;
      document.getElementById(`qa_${qa.key}`).value = val;
      document.getElementById(`val_${qa.key}`).textContent = val;
    });

    document.getElementById("formErrors").classList.add("hidden");
  }

  collectPayload() {
    const qualityAttributes = {};
    QA_DEFINITIONS.forEach((qa) => {
      qualityAttributes[qa.key] = Number(document.getElementById(`qa_${qa.key}`).value);
    });
    return {
      sessionId: this.store.sessionId,
      systemName: document.getElementById("systemName").value,
      domain: document.getElementById("domain").value,
      teamSize: document.getElementById("teamSize").value,
      budget: document.getElementById("budget").value,
      teamSkill: document.getElementById("teamSkill").value,
      trafficPattern: document.getElementById("trafficPattern").value,
      functionalNeeds: document.getElementById("functionalNeeds").value,
      technicalConstraints: document.getElementById("technicalConstraints").value,
      qualityAttributes,
    };
  }

  bindEvents() {
    document.getElementById("requirementForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = this.collectPayload();
      const check = this.validator.validateForm(payload);
      const errBox = document.getElementById("formErrors");

      if (!check.valid) {
        errBox.innerHTML = check.errors.map((err) => `<div>${escapeHtml(err)}</div>`).join("");
        errBox.classList.remove("hidden");
        return;
      }
      errBox.classList.add("hidden");

      const submitBtn = document.getElementById("submitBtn");
      submitBtn.disabled = true;
      submitBtn.innerHTML = `<span class="spinner spinner_sm"></span><span>Finding your best options</span>`;
      const stopLoading = startLoadingSequence();

      try {
        const [data] = await Promise.all([
          api("/api/recommend", { method: "POST", body: payload }),
          new Promise((r) => setTimeout(r, 900)),
        ]);
        if (!data.ok) {
          errBox.innerHTML = (data.errors || ["Validation error"]).map((err) => `<div>${escapeHtml(err)}</div>`).join("");
          errBox.classList.remove("hidden");
          stopLoading(false);
          return;
        }
        stopLoading(true);
        this.store.setRecommendation(data);
        this.dashboardView.renderResults(data);
        document.getElementById("feedbackStatus").classList.add("hidden");
        scrollToResults();
        showToast(`Best fit: ${data.report.candidates[0].styleName}`, "success");
      } catch (err) {
        stopLoading(false);
      } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = `<span>Find a good plan</span><span class="cta_arrow" aria-hidden="true">&#8594;</span>`;
      }
    });

    document.getElementById("followUpForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const question = document.getElementById("followUpInput").value.trim();
      const errEl = document.getElementById("followUpError");
      if (!this.store.currentReqId) return;

      const btn = e.submitter || document.querySelector("#followUpForm button");
      btn.disabled = true;
      const data = await api("/api/followup", {
        method: "POST",
        body: { reqId: this.store.currentReqId, question },
      });
      btn.disabled = false;
      if (!data.ok) {
        errEl.textContent = (data.errors || ["Invalid follow up input"]).join(" ");
        errEl.classList.remove("hidden");
        return;
      }
      errEl.classList.add("hidden");
      document.getElementById("followUpInput").value = "";
      this.store.setRecommendation(data);
      this.dashboardView.renderResults(data);
      scrollToResults();
      showToast("Recommendation refined with your new constraint.", "success");
    });
  }
}

function renderKnowledgeBaseGrid(patterns) {
  const grid = document.getElementById("kbGrid");
  if (!patterns || patterns.length === 0) {
    grid.innerHTML = `<p class="muted_text">No curated architectural styles match your filter.</p>`;
    return;
  }
  grid.innerHTML = patterns
    .map((p) => {
      const caps = p.capabilities || {};
      return `
      <article class="kb_item">
        <div class="card_header mb_xs">
          <h4>${escapeHtml(p.styleName)}</h4>
          <span class="badge_soft">${escapeHtml(p.reviewDate)}</span>
        </div>
        <div class="muted_text mb_sm">${escapeHtml(p.shortTag)}</div>
        <p class="kb_summary">${escapeHtml(p.summary)}</p>
        <div class="kb_caps_row">
          <span class="kb_cap_pill">Scalability ${escapeHtml(caps.scalability)}/5</span>
          <span class="kb_cap_pill">Security ${escapeHtml(caps.security)}/5</span>
          <span class="kb_cap_pill">Simplicity ${escapeHtml(caps.simplicity)}/5</span>
          <span class="kb_cap_pill">Consistency ${escapeHtml(caps.consistency)}/5</span>
        </div>
        <div class="kb_source">
          <strong>Source:</strong> ${escapeHtml(p.literatureSource)}
        </div>
      </article>`;
    })
    .join("");
}

async function loadKnowledgeBase(store) {
  const data = await api("/api/kb");
  store.kbPatterns = data.patterns || [];
  renderKnowledgeBaseGrid(store.kbPatterns);

  const searchInput = document.getElementById("kbSearchInput");
  searchInput.addEventListener("input", () => {
    const q = searchInput.value.trim().toLowerCase();
    if (!q) {
      renderKnowledgeBaseGrid(store.kbPatterns);
      return;
    }
    const filtered = store.kbPatterns.filter((p) =>
      `${p.styleName} ${p.shortTag} ${p.summary} ${p.literatureSource} ${(p.strengths || []).join(" ")}`
        .toLowerCase()
        .includes(q)
    );
    renderKnowledgeBaseGrid(filtered);
  });
}

const TAB_HOOKS = {};

const TAB_PATHS = {
  advisorView: "/app",
  kbView: "/app/knowledge",
  historyView: "/app/history",
  pipelineView: "/app/pipeline",
  accountView: "/app/account",
};
const TAB_TITLES = {
  advisorView: "Plan a system",
  kbView: "Ways to build",
  historyView: "History",
  pipelineView: "How we build",
  accountView: "My Account",
};

function switchTab(tabId, fromRouter) {
  const path = TAB_PATHS[tabId] || "/app";
  if (!fromRouter && location.pathname !== path) history.pushState({}, "", path);
  document.title = `${TAB_TITLES[tabId] || "Studio"} · AI Architecture Advisor`;
  document.querySelectorAll(".nav_tab").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-tab") === tabId);
  });
  document.querySelectorAll(".view_panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === tabId);
  });
  if (TAB_HOOKS[tabId]) TAB_HOOKS[tabId]();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function bindGotoButtons(root) {
  (root || document).querySelectorAll("[data-goto]").forEach((btn) => {
    if (btn.dataset.bound) return;
    btn.dataset.bound = "1";
    btn.addEventListener("click", () => {
      document.getElementById("userDropdown").classList.add("hidden");
      switchTab(btn.getAttribute("data-goto"));
    });
  });
}

function scrollToResults() {
  const el = document.getElementById("resultsContainer");
  if (window.innerWidth < 1080 && el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}

function startLoadingSequence() {
  const steps = ["Saving requirements", "Grounding against the knowledge base", "Applying team and budget guardrails", "Synthesizing tradeoffs"];
  const card = document.getElementById("loadingState");
  const label = document.getElementById("loadingStep");
  const hadResults = !document.getElementById("resultsContainer").classList.contains("hidden");
  document.getElementById("emptyState").classList.add("hidden");
  document.getElementById("resultsContainer").classList.add("hidden");
  card.classList.remove("hidden");
  let i = 0;
  label.textContent = steps[0];
  const timer = setInterval(() => {
    i = Math.min(i + 1, steps.length - 1);
    label.textContent = steps[i];
  }, 260);
  return (ok) => {
    clearInterval(timer);
    card.classList.add("hidden");
    if (!ok) {
      document.getElementById(hadResults ? "resultsContainer" : "emptyState").classList.remove("hidden");
    }
  };
}

function formatUptime(sec) {
  const s = Math.floor(Number(sec) || 0);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
  return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
}

function kpiTile(label, value, hint, tone) {
  return `
    <div class="kpi_tile ${tone ? "kpi_" + tone : ""}">
      <span class="kpi_label">${escapeHtml(label)}</span>
      <strong class="kpi_value">${escapeHtml(value)}</strong>
      <small class="muted_text">${escapeHtml(hint || "")}</small>
    </div>`;
}

class OpsView {
  constructor(ids) {
    this.ids = Object.assign({ kpis: "opsKpis", stages: "pipelineStages", insights: "pipelineInsights", meta: "pipelineRunMeta" }, ids || {});
  }

  async load() {
    const [metrics, run] = await Promise.all([api("/api/metrics"), api("/api/pipeline/latest")]);
    const errPct = (Number(metrics.errorRate || 0) * 100).toFixed(2);
    document.getElementById(this.ids.kpis).innerHTML = [
      kpiTile("App version", `v${metrics.version}`, `${metrics.environment} · ${metrics.gitSha}`),
      kpiTile("Time online", formatUptime(metrics.uptimeSeconds), "since last update"),
      kpiTile("Typical response time", `${metrics.latencyMs ? Number(metrics.latencyMs.p95).toFixed(1) : 0} ms`, "recent requests", metrics.latencyMs && metrics.latencyMs.p95 > 300 ? "warn" : "good"),
      kpiTile("Requests with errors", `${errPct}%`, `${metrics.requestsTotal} requests`, Number(errPct) > 1 ? "warn" : "good"),
    ].join("");
    this.renderRun(run);
  }

  renderRun(run) {
    const stagesEl = document.getElementById(this.ids.stages);
    const insightsEl = document.getElementById(this.ids.insights);
    const meta = document.getElementById(this.ids.meta);
    if (!run || run.available === false || !run.stages) {
      meta.textContent = "No checks yet";
      stagesEl.innerHTML = `<p class="muted_text">There are no recent checks to show.</p>`;
      insightsEl.innerHTML = "";
      return;
    }
    meta.textContent = `${run.status === "passed" ? "Passed" : "Failed"} · ${run.finishedAt} · ${run.durationSec}s`;
    meta.className = `badge_soft ${run.status === "passed" ? "badge_good" : "badge_bad"}`;
    stagesEl.innerHTML = run.stages
      .map(
        (st, idx) => `
        <div class="stage_item stage_${escapeHtml(st.status)}">
          <span class="stage_dot">${st.status === "passed" ? "&#10003;" : st.status === "skipped" ? "&#8211;" : "&#33;"}</span>
          <div class="stage_body">
            <div class="stage_head">
              <strong>${idx + 1}. ${escapeHtml(st.name)}</strong>
              <span class="stage_time">${escapeHtml(st.durationSec)}s</span>
            </div>
            <p class="muted_text">${escapeHtml(st.summary)}</p>
            ${st.ai ? `<span class="ai_tag">AI</span>` : ""}
          </div>
        </div>`
      )
      .join("");
    insightsEl.innerHTML = (run.insights || [])
      .map(
        (ins) => `
        <div class="insight_item insight_${escapeHtml(ins.level || "info")}">
          <strong>${escapeHtml(ins.title)}</strong>
          <p>${escapeHtml(ins.detail)}</p>
        </div>`
      )
      .join("");
  }
}

class AccountView {
  constructor(store) {
    this.store = store;
  }

  async load() {
    const me = await api("/api/auth/me");
    if (!me.authenticated) return;
    const u = me.user;
    const roleNames = { architect: "Architect", developer: "Developer", student: "Student", manager: "Team lead" };
    document.getElementById("profileAvatar").textContent = initials(u.fullName);
    document.getElementById("profileName").textContent = u.fullName;
    document.getElementById("profileEmail").textContent = u.email;
    document.getElementById("profileRole").textContent = roleNames[u.role] || "Member";
    document.getElementById("profileSince").textContent = u.createdAt;
    document.getElementById("profileId").textContent = u.userId;
    document.getElementById("accountStats").innerHTML = [
      kpiTile("Evaluations", String(me.stats.evaluations), "architectures analyzed"),
      kpiTile("Ratings given", String(me.stats.ratingsGiven), "feedback entries"),
      kpiTile("Average rating", me.stats.ratingsGiven ? `${me.stats.avgRating} / 5` : "None yet", "overall fit"),
    ].join("");
  }
}

function initials(name) {
  return String(name || "A")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
}

const AuthController = {
  mode: "login",
  onAuthenticated: null,

  showAuth(mode) {
    Router.go(`/${mode === "signup" ? "signup" : "login"}`);
  },

  setMode(mode) {
    this.mode = mode;
    const target = `/${mode}`;
    if (!document.getElementById("authScreen").classList.contains("hidden") && location.pathname !== target) {
      history.replaceState({}, "", target);
    }
    document.title = `${mode === "login" ? "Log in" : "Create account"} · AI Architecture Advisor`;
    const isLogin = mode === "login";
    document.getElementById("loginForm").classList.toggle("hidden", !isLogin);
    document.getElementById("signupForm").classList.toggle("hidden", isLogin);
    document.getElementById("loginTabBtn").classList.toggle("active", isLogin);
    document.getElementById("signupTabBtn").classList.toggle("active", !isLogin);
    document.getElementById("loginTabBtn").setAttribute("aria-selected", String(isLogin));
    document.getElementById("signupTabBtn").setAttribute("aria-selected", String(!isLogin));
    document.querySelector(".auth_switch").classList.toggle("signup_mode", !isLogin);
    const focusId = isLogin ? "loginEmail" : "signupName";
    setTimeout(() => document.getElementById(focusId).focus(), 50);
  },

  showErrors(id, errors) {
    const box = document.getElementById(id);
    if (!errors || errors.length === 0) {
      box.classList.add("hidden");
      return;
    }
    box.innerHTML = errors.map((e) => `<div>${escapeHtml(e)}</div>`).join("");
    box.classList.remove("hidden");
  },

  scorePassword(pw) {
    let score = 0;
    if (pw.length >= 8) score++;
    if (pw.length >= 12) score++;
    if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) score++;
    if (/\d/.test(pw)) score++;
    if (/[^A-Za-z0-9]/.test(pw)) score++;
    return Math.min(score, 4);
  },

  bind() {
    document.querySelectorAll("[data-auth]").forEach((b) => b.addEventListener("click", () => this.setMode(b.dataset.auth)));
    document.querySelectorAll("[data-auth-jump]").forEach((b) => b.addEventListener("click", () => this.setMode(b.dataset.authJump)));

    document.querySelectorAll(".pw_toggle").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = document.getElementById(btn.dataset.pw);
        const show = input.type === "password";
        input.type = show ? "text" : "password";
        btn.textContent = show ? "Hide" : "Show";
        btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      });
    });

    const pw = document.getElementById("signupPassword");
    pw.addEventListener("input", () => {
      const score = this.scorePassword(pw.value);
      const labels = ["Too short", "Weak", "Fair", "Good", "Strong"];
      const fill = document.getElementById("pwMeterFill");
      fill.style.width = `${pw.value ? Math.max(score, 1) * 25 : 0}%`;
      fill.className = `meter_${score}`;
      document.getElementById("pwMeterLabel").textContent = pw.value ? `Strength: ${labels[score]}` : "Use 8 or more characters with letters and numbers.";
    });

    document.getElementById("loginForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = document.getElementById("loginEmail").value.trim();
      const password = document.getElementById("loginPassword").value;
      const errs = [];
      if (!email) errs.push("Please enter your email address.");
      if (!password) errs.push("Please enter your password.");
      this.showErrors("loginErrors", errs);
      if (errs.length) return;
      await this.submit("loginSubmit", "loginErrors", "/api/auth/login", { email, password });
    });

    document.getElementById("signupForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fullName = document.getElementById("signupName").value.trim();
      const email = document.getElementById("signupEmail").value.trim();
      const password = document.getElementById("signupPassword").value;
      const confirm = document.getElementById("signupConfirm").value;
      const role = document.getElementById("signupRole").value;
      const errs = [];
      if (fullName.length < 2) errs.push("Please enter your full name.");
      if (!/^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(email)) errs.push("Please enter a valid email address.");
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) errs.push("Password needs 8 or more characters including a letter and a number.");
      if (password !== confirm) errs.push("Passwords do not match.");
      if (!document.getElementById("signupAgree").checked) errs.push("Please confirm the advisory and privacy notice.");
      this.showErrors("signupErrors", errs);
      if (errs.length) return;
      await this.submit("signupSubmit", "signupErrors", "/api/auth/signup", { fullName, email, password, role });
    });
  },

  async submit(btnId, errId, path, body) {
    const btn = document.getElementById(btnId);
    const original = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner spinner_sm"></span><span>Please wait</span>`;
    try {
      const data = await api(path, { method: "POST", body });
      if (!data.ok) {
        this.showErrors(errId, data.errors || ["Something went wrong. Please try again."]);
        return;
      }
      this.showErrors(errId, []);
      document.getElementById("loginForm").reset();
      document.getElementById("signupForm").reset();
      if (this.onAuthenticated) await this.onAuthenticated(data.user, path.endsWith("signup"));
    } finally {
      btn.disabled = false;
      btn.innerHTML = original;
    }
  },
};

function applyUser(user) {
  const first = String(user.fullName || "").split(" ")[0] || "Account";
  document.getElementById("userAvatar").textContent = initials(user.fullName);
  document.getElementById("userMenuName").textContent = first;
  document.getElementById("dropdownName").textContent = user.fullName;
  document.getElementById("dropdownEmail").textContent = user.email;
}

async function refreshHealth() {
  const badge = document.getElementById("healthBadge");
  try {
    const h = await api("/api/health");
    document.getElementById("healthText").textContent = h.status === "healthy" ? "All systems normal" : "Degraded";
    document.getElementById("footerVersion").textContent = `Service status: ${h.status}`;
    badge.classList.toggle("pill_bad", h.status !== "healthy");
  } catch (err) {
    document.getElementById("healthText").textContent = "Offline";
    badge.classList.add("pill_bad");
  }
}

/* ================= PUBLIC WEBSITE ================= */

const SITE_PAGES = { "/": "home", "/styles": "styles", "/platform": "platform" };
const SITE_TITLES = {
  home: "Architecture Advisor · Plan with confidence",
  styles: "Ways to Build Software · Architecture Advisor",
  platform: "How We Build · Architecture Advisor",
};
const CAP_LABELS = {
  scalability: "More users",
  security: "Protect data",
  performance: "Quick response",
  maintainability: "Easy to maintain",
  extensibility: "Easy to change",
  simplicity: "Keep it simple",
  consistency: "Keep in sync",
  faultIsolation: "Limit failures",
};

const SiteData = {
  kb: null,
  presets: null,
  async getKb() {
    if (!this.kb) this.kb = (await api("/api/kb")).patterns || [];
    return this.kb;
  },
  async getPresets() {
    if (!this.presets) this.presets = (await api("/api/presets")).presets || [];
    return this.presets;
  },
};

function capBars(caps, keys) {
  return keys
    .map(
      (k) => `
      <div class="cap_row">
        <span>${escapeHtml(CAP_LABELS[k] || k)}</span>
        <div class="cap_track"><i style="width:${(Number(caps[k] || 0) / 5) * 100}%"></i></div>
        <b>${escapeHtml(caps[k])}</b>
      </div>`
    )
    .join("");
}

const SIMPLE_STYLE_COPY = {
  "Client Server Jamstack (Static Edge)": { title: "Fast websites", summary: "Quick pages with useful features." },
  "Event Driven Architecture": { title: "Live updates", summary: "Parts respond when something happens." },
  "Hexagonal (Ports and Adapters)": { title: "Flexible app design", summary: "Keep core features easy to change." },
  "Layered Architecture (N Tier)": { title: "Clear app sections", summary: "Give each part a simple job." },
  "Microkernel (Plugin) Architecture": { title: "Apps with add ons", summary: "Add features without changing the core." },
  "Microservices Architecture": { title: "Separate app parts", summary: "Parts can change on their own." },
  "Modular Monolith": { title: "One organized app", summary: "A simple start with clear sections." },
  "Pipe and Filter Architecture": { title: "Step by step", summary: "Move information through clear stages." },
  "Serverless Architecture (FaaS)": { title: "On demand tasks", summary: "Run work only when it is needed." },
  "Space Based Architecture": { title: "For busy moments", summary: "Spread work when many people arrive." },
};

function simpleStyleCopy(pattern) {
  return SIMPLE_STYLE_COPY[pattern.styleName] || {
    title: pattern.styleName,
    summary: pattern.shortTag,
  };
}

const HomePage = {
  loaded: false,

  async load() {
    if (this.loaded) return;
    this.loaded = true;
    const [presets, kb] = await Promise.all([SiteData.getPresets(), SiteData.getKb()]);

    const holder = document.getElementById("demoScenarios");
    holder.innerHTML = presets
      .map(
        (p, idx) => `
        <button type="button" class="demo_tab ${idx === 0 ? "active" : ""}" role="tab" data-preset="${escapeHtml(p.id)}">
          <strong>${escapeHtml({
            assignment_advisor: "Student project",
            enterprise_marketplace: "Growing online shop",
            iot_telemetry: "Connected devices",
            fintech_compliance: "Banking app",
            plugin_workflow: "App with add ons",
          }[p.id] || p.label)}</strong>
        </button>`
      )
      .join("");
    holder.querySelectorAll("button[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        holder.querySelectorAll(".demo_tab").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        this.runDemo(btn.getAttribute("data-preset"));
      });
    });
    if (presets[0]) this.runDemo(presets[0].id);

    document.getElementById("stylePreviewRow").innerHTML = kb.slice(0, 5)
      .map((p) => {
        const copy = simpleStyleCopy(p);
        return `
        <a href="/styles" class="style_pill_card">
          <strong>${escapeHtml(copy.title)}</strong>
          <span>${escapeHtml(copy.summary)}</span>
        </a>`;
      })
      .join("");
  },

  async runDemo(presetId) {
    const box = document.getElementById("demoResult");
    box.innerHTML = `<div class="demo_loading"><span class="spinner"></span><span>Finding a good fit</span></div>`;
    const [data] = await Promise.all([
      api("/api/preview", { method: "POST", body: { presetId } }),
      new Promise((r) => setTimeout(r, 450)),
    ]);
    if (!data.ok) {
      box.innerHTML = `<div class="demo_placeholder">The demo is unavailable right now.</div>`;
      return;
    }
    const sc = data.scenario;
    const sizes = { small: "Small team", medium: "Medium team", growing: "Growing team", large: "Large team" };
    const budgets = { low: "Low budget", moderate: "Moderate budget", high: "High budget" };
    const [first, ...rest] = data.top;
    const firstCopy = simpleStyleCopy(first);
    box.innerHTML = `
      <div class="demo_meta">
        <span class="badge_soft">${escapeHtml(sizes[sc.teamSize] || sc.teamSize)}</span>
        <span class="badge_soft">${escapeHtml(budgets[sc.budget] || sc.budget)}</span>
      </div>
      <div class="demo_winner">
        <div>
          <span class="rank_tag">Best fit</span>
          <h3>${escapeHtml(firstCopy.title)}</h3>
          <p class="muted_text">${escapeHtml(firstCopy.summary)}</p>
          <div class="drivers_wrap">${first.fitDrivers.map((d) => `<span class="driver_chip">${escapeHtml(d)}</span>`).join("")}</div>
        </div>
        <div class="demo_score"><strong>${escapeHtml(first.matchScore)}%</strong><span>fit</span></div>
      </div>
      <div class="demo_runners">
        ${rest
          .map((r, i) => {
            const copy = simpleStyleCopy(r);
            return `
          <div class="demo_runner">
            <span class="demo_runner_rank">#${i + 2}</span>
            <div class="demo_runner_body">
              <div class="demo_runner_head"><strong>${escapeHtml(copy.title)}</strong><b>${escapeHtml(r.matchScore)}%</b></div>
              <div class="score_bar_track"><div class="score_bar_fill grow_bar" style="width:${Number(r.matchScore)}%"></div></div>
            </div>
          </div>`
          })
          .join("")}
      </div>
      <div class="demo_footer">
        <span class="muted_text">Want a plan for your idea?</span>
        <a href="/signup" class="btn_primary">Try your idea <span aria-hidden="true">&#8594;</span></a>
      </div>`;
  },
};

const StylesPage = {
  sort: "name",
  bound: false,

  async load() {
    const kb = await SiteData.getKb();
    if (!this.bound) {
      this.bound = true;
      document.getElementById("catalogSearch").addEventListener("input", () => this.render(kb));
      document.querySelectorAll("#catalogFilters .filter_chip").forEach((chip) => {
        chip.addEventListener("click", () => {
          document.querySelectorAll("#catalogFilters .filter_chip").forEach((c) => c.classList.remove("active"));
          chip.classList.add("active");
          this.sort = chip.dataset.sort;
          this.render(kb);
        });
      });
    }
    this.render(kb);
  },

  render(kb) {
    const q = document.getElementById("catalogSearch").value.trim().toLowerCase();
    let items = kb.filter((p) =>
      `${p.styleName} ${p.shortTag} ${p.summary} ${p.literatureSource} ${(p.strengths || []).join(" ")}`.toLowerCase().includes(q)
    );
    items = items.slice().sort((a, b) =>
      this.sort === "name" ? a.styleName.localeCompare(b.styleName) : (b.capabilities[this.sort] || 0) - (a.capabilities[this.sort] || 0)
    );
    const grid = document.getElementById("catalogGrid");
    if (!items.length) {
      grid.innerHTML = `<div class="empty_block"><strong>No styles match</strong><p class="muted_text">Try a different search term.</p></div>`;
      return;
    }
    grid.innerHTML = items
      .map(
        (p) => `
        <button type="button" class="catalog_card" data-style="${escapeHtml(p.styleId)}">
          <div class="catalog_card_head">
            <h3>${escapeHtml(p.styleName)}</h3>
            <span class="badge_soft">${escapeHtml(p.shortTag)}</span>
          </div>
          <p>${escapeHtml(p.summary)}</p>
          <div class="cap_list">${capBars(p.capabilities || {}, ["scalability", "simplicity", "security", "consistency"])}</div>
          <span class="catalog_more">View details <span aria-hidden="true">&#8594;</span></span>
        </button>`
      )
      .join("");
    grid.querySelectorAll(".catalog_card").forEach((card) => {
      card.addEventListener("click", () => this.openDetail(kb.find((p) => p.styleId === card.dataset.style)));
    });
  },

  openDetail(p) {
    if (!p) return;
    let dlg = document.getElementById("styleDialog");
    if (!dlg) {
      dlg = document.createElement("dialog");
      dlg.id = "styleDialog";
      dlg.className = "style_dialog";
      document.body.appendChild(dlg);
      dlg.addEventListener("click", (e) => {
        if (e.target === dlg) dlg.close();
      });
    }
    const list = (arr) => (arr || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("");
    const stacks = (p.curatedStacks || [])
      .map((st) => `<div class="stack_card"><strong>${escapeHtml(st.name)}</strong><div>${escapeHtml(st.frontend)} · ${escapeHtml(st.backend)} · ${escapeHtml(st.database)}</div></div>`)
      .join("");
    dlg.innerHTML = `
      <div class="dialog_head">
        <div>
          <span class="eyebrow_tag">${escapeHtml(p.shortTag)}</span>
          <h2>${escapeHtml(p.styleName)}</h2>
        </div>
        <button type="button" class="dialog_close" aria-label="Close">&#10005;</button>
      </div>
      <p>${escapeHtml(p.summary)}</p>
      <div class="dialog_grid">
        <div>
          <h4>Capability profile</h4>
          <div class="cap_list">${capBars(p.capabilities || {}, Object.keys(CAP_LABELS))}</div>
        </div>
        <div>
          <h4>Strengths</h4><ul class="clean_list">${list(p.strengths)}</ul>
          <h4>Weaknesses</h4><ul class="clean_list">${list(p.weaknesses)}</ul>
        </div>
      </div>
      <h4>Curated stacks</h4>
      <div class="stacks_grid">${stacks}</div>
      <div class="citation_footer"><span><strong>Source:</strong> ${escapeHtml(p.literatureSource)}</span><span><strong>Reviewed:</strong> ${escapeHtml(p.reviewDate)}</span></div>
      <div class="dialog_actions"><a href="/signup" class="btn_primary">See if it fits my system</a></div>`;
    dlg.querySelector(".dialog_close").addEventListener("click", () => dlg.close());
    dlg.querySelector(".dialog_actions a").addEventListener("click", () => dlg.close());
    dlg.showModal();
  },
};

const platformOps = new OpsView({ kpis: "platformKpis", stages: "platformStages", insights: "platformInsights", meta: "platformRunMeta" });
const PAGE_HOOKS = {
  home: () => HomePage.load(),
  styles: () => StylesPage.load(),
  platform: () => platformOps.load(),
};

let revealObserver = null;
function observeReveals() {
  const els = document.querySelectorAll(".reveal:not(.in)");
  if (!("IntersectionObserver" in window)) {
    els.forEach((el) => el.classList.add("in"));
    return;
  }
  if (!revealObserver) {
    revealObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.add("in");
            revealObserver.unobserve(en.target);
          }
        });
      },
      { threshold: 0.12 }
    );
  }
  els.forEach((el) => revealObserver.observe(el));
}

function showShell(name) {
  document.getElementById("siteShell").classList.toggle("hidden", name !== "site");
  document.getElementById("authScreen").classList.toggle("hidden", name !== "auth");
  document.getElementById("appShell").classList.toggle("hidden", name !== "app");
}

function updateSiteNavForUser(user) {
  const html = user
    ? `<a href="/app" class="btn_primary nav_cta">Open studio <span aria-hidden="true">&#8594;</span></a>`
    : `<a href="/login" class="nav_ghost">Log in</a><a href="/signup" class="btn_primary nav_cta">Try it free</a>`;
  document.getElementById("siteNavActions").innerHTML = html;
  document.getElementById("mobileMenuActions").innerHTML = user
    ? `<a href="/app" class="btn_primary">Open studio</a>`
    : `<a href="/login" class="btn_secondary">Log in</a><a href="/signup" class="btn_primary">Try it free</a>`;
}

const Router = {
  store: null,
  pending: null,
  ensureApp: null,

  go(path, replace) {
    const url = new URL(path, location.origin);
    const same = url.pathname === location.pathname;
    history[replace ? "replaceState" : "pushState"]({}, "", url.pathname + url.hash);
    if (same && url.hash) {
      this.scrollToHash(url.hash);
      return;
    }
    this.render();
  },

  scrollToHash(hash) {
    const el = hash && document.getElementById(hash.slice(1));
    if (el) {
      const top = el.getBoundingClientRect().top + window.scrollY - 76;
      window.scrollTo({ top, behavior: "smooth" });
    }
  },

  async render() {
    const path = location.pathname.replace(/\/+$/, "") || "/";
    document.getElementById("mobileMenu").classList.add("hidden");
    document.getElementById("hamburgerBtn").setAttribute("aria-expanded", "false");
    const dlg = document.getElementById("styleDialog");
    if (dlg && dlg.open) dlg.close();

    if (path === "/app" || path.startsWith("/app/")) {
      if (!this.store.user) {
        this.pending = path;
        this.go("/login", true);
        return;
      }
      showShell("app");
      await this.ensureApp();
      const tab = Object.keys(TAB_PATHS).find((k) => TAB_PATHS[k] === path) || "advisorView";
      switchTab(tab, true);
      return;
    }

    if (path === "/login" || path === "/signup") {
      if (this.store.user) {
        this.go(this.pending || "/app", true);
        return;
      }
      showShell("auth");
      AuthController.setMode(path.slice(1));
      window.scrollTo(0, 0);
      return;
    }

    const page = SITE_PAGES[path] || "home";
    if (!SITE_PAGES[path]) history.replaceState({}, "", "/");
    showShell("site");
    updateSiteNavForUser(this.store.user);
    document.querySelectorAll(".site_page").forEach((el) => el.classList.toggle("hidden", el.dataset.page !== page));
    document.querySelectorAll("#siteLinks a, #mobileMenu > a").forEach((a) => {
      a.classList.toggle("active", a.getAttribute("href") === path && path !== "/");
    });
    document.title = SITE_TITLES[page];
    if (location.hash) {
      setTimeout(() => this.scrollToHash(location.hash), 60);
    } else {
      window.scrollTo(0, 0);
    }
    observeReveals();
    if (PAGE_HOOKS[page]) await PAGE_HOOKS[page]();
    observeReveals();
  },
};

function bindSiteChrome() {
  // Client side navigation for every internal link
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey) return;
    const href = a.getAttribute("href") || "";
    if (!href.startsWith("/") || href.startsWith("//") || href.startsWith("/api/") || a.target) return;
    e.preventDefault();
    document.getElementById("userDropdown").classList.add("hidden");
    Router.go(href);
  });
  window.addEventListener("popstate", () => Router.render());

  const nav = document.getElementById("siteNav");
  window.addEventListener(
    "scroll",
    () => nav.classList.toggle("scrolled", window.scrollY > 8),
    { passive: true }
  );

  const burger = document.getElementById("hamburgerBtn");
  burger.addEventListener("click", () => {
    const menu = document.getElementById("mobileMenu");
    const open = menu.classList.toggle("hidden") === false;
    burger.setAttribute("aria-expanded", String(open));
    burger.classList.toggle("open", open);
  });
}

async function initApp() {
  const store = new UIStateStore();
  const validator = new ClientInputValidator();
  const dashboardView = new RecommendationDashboardView(store);
  const formComp = new RequirementFormComponent(store, validator, dashboardView);
  const exportHistory = new ExportHistoryFeedbackView(store, dashboardView);
  const opsView = new OpsView();
  const accountView = new AccountView(store);

  TAB_HOOKS.historyView = () => exportHistory.loadHistory();
  TAB_HOOKS.pipelineView = () => opsView.load();
  TAB_HOOKS.accountView = () => accountView.load();

  formComp.renderSliders();
  formComp.renderQuickFollowUps();
  formComp.bindEvents();
  exportHistory.bindEvents();
  AuthController.bind();
  bindGotoButtons(document);
  bindSiteChrome();

  document.querySelectorAll(".nav_tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
  });
  document.getElementById("refreshOpsBtn").addEventListener("click", () => opsView.load());

  const menuBtn = document.getElementById("userMenuBtn");
  const dropdown = document.getElementById("userDropdown");
  menuBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = dropdown.classList.toggle("hidden") === false;
    menuBtn.setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("click", (e) => {
    if (!dropdown.contains(e.target)) dropdown.classList.add("hidden");
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") dropdown.classList.add("hidden");
  });

  const logout = async () => {
    await api("/api/auth/logout", { method: "POST", body: {} });
    dropdown.classList.add("hidden");
    store.user = null;
    store.currentRecId = null;
    store.currentReqId = null;
    document.getElementById("resultsContainer").classList.add("hidden");
    document.getElementById("emptyState").classList.remove("hidden");
    Router.go("/");
    showToast("You have been logged out.", "info");
  };
  document.getElementById("logoutBtn").addEventListener("click", logout);
  document.getElementById("accountLogoutBtn").addEventListener("click", logout);

  let appLoaded = false;
  Router.store = store;
  Router.ensureApp = async () => {
    if (appLoaded) return;
    appLoaded = true;
    await Promise.all([formComp.loadPresets(), loadKnowledgeBase(store), refreshHealth()]);
    setInterval(refreshHealth, 30000);
  };

  AuthController.onAuthenticated = async (user, isNew) => {
    store.user = user;
    applyUser(user);
    const target = Router.pending || "/app";
    Router.pending = null;
    Router.go(target, true);
    const first = String(user.fullName).split(" ")[0];
    showToast(isNew ? `Welcome aboard, ${first}! Try an instant scenario to begin.` : `Welcome back, ${first}.`, "success");
  };

  const me = await api("/api/auth/me");
  if (me.authenticated) {
    store.user = me.user;
    applyUser(me.user);
  }
  document.getElementById("bootSplash").classList.add("hidden");
  await Router.render();
}

initApp();
