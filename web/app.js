const $ = (s, el = document) => el.querySelector(s);
const esc = s => s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const EXAMPLES = ["How do I undo my last commit?", "How do I stash my changes?", "How do I delete a remote branch?",
  "How do I create an annotated tag?", "How do I rename a branch?", "How do I use git bisect?"];

function render(text) {  // minimal, safe renderer: ``` fences and `inline code`
  return text.split(/```\n?/).map((part, i) => i % 2
    ? `<pre><code>${esc(part.replace(/\n$/, ''))}</code></pre>`
    : part.trim() ? `<p>${esc(part.trim()).replace(/`([^`]+)`/g, '<code>$1</code>')}</p>` : '').join('');
}
async function api(path, opts) {
  const r = await fetch('/api' + path, opts && {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(opts)});
  if (!r.ok) { let m = r.statusText; try { const j = await r.json(); m = typeof j.detail === 'string' ? j.detail : 'Check your input'; } catch {} throw new Error(m); }
  return r.json();
}
function toast(msg) { const t = document.createElement('div'); t.className = 'toast'; t.textContent = msg; document.body.append(t); setTimeout(() => t.remove(), 2400); }

// tabs
document.querySelectorAll('.tab').forEach(b => b.onclick = () => {
  document.querySelectorAll('.tab,.panel').forEach(e => e.classList.remove('active'));
  b.classList.add('active'); $('#' + b.dataset.tab).classList.add('active');
  ({review: loadReview, quality: loadQuality, sources: loadSources})[b.dataset.tab]?.();
});

// ask
EXAMPLES.forEach(q => { const c = document.createElement('button'); c.className = 'chip'; c.textContent = q; c.onclick = () => ask(q); $('#chips').append(c); });
$('#ask-form').onsubmit = e => { e.preventDefault(); const v = $('#q').value.trim(); if (v) ask(v); };

async function ask(q) {
  $('.welcome')?.remove(); $('#q').value = ''; $('#send').disabled = true;
  $('#chat').insertAdjacentHTML('beforeend', `<div class="msg me"><div class="bubble">${esc(q)}</div></div>`);
  const holder = document.createElement('div'); holder.className = 'msg bot';
  holder.innerHTML = '<div class="bubble"><div class="dots"><span></span><span></span><span></span></div></div>';
  $('#chat').append(holder); holder.scrollIntoView({behavior: 'smooth', block: 'end'});
  try {
    const r = await api('/ask', {question: q});
    const pct = Math.round(r.confidence * 100), col = pct >= 75 ? 'var(--ok)' : pct >= 60 ? 'var(--warn)' : 'var(--bad)';
    holder.classList.toggle('refused', !r.answered);
    const tag = r.reviewed_by_human ? '<span class="tag human">Reviewed by a human</span>'
      : r.status === 'answered_pending_review' ? '<span class="tag warn">Lower confidence, queued for human check</span>'
      : r.status === 'refused' ? '<span class="tag warn">Sent to a human reviewer</span>' : '<span class="tag ok">Answered from the docs</span>';
    const srcs = r.sources.map((s, i) => `<a class="src" href="${esc(s.url)}" target="_blank" rel="noopener"><b>[${i + 1}]</b> ${esc(s.section)} <span>${esc(s.doc)}</span></a>`).join('');
    holder.innerHTML = `<div class="bubble"><div class="answer">${render(r.answer)}</div>
      ${srcs ? `<div class="sources">${srcs}</div>` : ''}
      <div class="meta">${tag}<span>Confidence <span class="meter"><i style="width:${pct}%;background:${col}"></i></span> ${pct}%</span>
      <span class="fb"><button data-h="1" title="Helpful">&#128077;</button><button data-h="0" title="Not helpful">&#128078;</button></span></div></div>`;
    holder.querySelectorAll('.fb button').forEach(b => b.onclick = async () => {
      await api('/feedback/' + r.id, {helpful: b.dataset.h === '1'});
      holder.querySelectorAll('.fb button').forEach(x => x.disabled = true);
      toast(b.dataset.h === '1' ? 'Thanks!' : 'Thanks, a reviewer will take a look'); badge();
    });
  } catch (err) { holder.innerHTML = `<div class="bubble">Something went wrong: ${esc(err.message)}</div>`; }
  $('#send').disabled = false; $('#q').focus(); holder.scrollIntoView({behavior: 'smooth', block: 'end'}); badge();
}

// review queue
async function badge() { const s = await api('/stats'); const b = $('#pending-badge'); b.textContent = s.pending_review; b.classList.toggle('hidden', !s.pending_review); }
const REASONS = {low_coverage: 'Refused: the docs did not cover this.', needs_review: 'Answered with low confidence.', thumbs_down: 'A user marked this answer not helpful.'};
async function loadReview() {
  const [pending, ...done] = await Promise.all([api('/review'), api('/review?status=approved'), api('/review?status=corrected'), api('/review?status=rejected')]);
  const box = $('#review-list');
  box.innerHTML = pending.length ? '' : '<div class="empty">Nothing waiting. Ask something the docs do not cover (try "How do I use git bisect?") and it will show up here.</div>';
  pending.forEach(it => {
    const el = document.createElement('div'); el.className = 'item';
    el.innerHTML = `<h4>${esc(it.question)}</h4><div class="why">${esc(REASONS[it.reason] || it.reason)} Confidence ${Math.round(it.confidence * 100)}%.</div>
      <div class="answer">${render(it.answer)}</div>
      <textarea rows="3" placeholder="Write the correct answer (needed to correct)"></textarea>
      <input type="text" placeholder="Short note (needed to reject)">
      <div class="actions"><button class="btn good" data-a="approve">Approve as is</button><button class="btn" data-a="correct">Save my correction</button><button class="btn bad" data-a="reject">Reject</button></div>`;
    el.querySelectorAll('.btn').forEach(b => b.onclick = async () => {
      try { await api('/review/' + it.id, {action: b.dataset.a, answer: $('textarea', el).value, note: $('input', el).value}); toast('Saved'); loadReview(); badge(); }
      catch (e) { toast(e.message); }
    });
    box.append(el);
  });
  const all = done.flat().sort((a, b) => b.reviewed_at - a.reviewed_at);
  $('#resolved-list').innerHTML = all.length ? all.map(i => `<div class="item"><h4>${esc(i.question)}</h4><span class="tag human">${i.review_status}</span>${i.reviewer_note ? ' ' + esc(i.reviewer_note) : ''}</div>`).join('') : '<p class="empty">None yet.</p>';
}

// quality
const pc = x => (x * 100).toFixed(0) + '%';
async function loadQuality() {
  try {
    const e = await api('/eval'), t = e.test, a = e.all;
    $('#quality-intro').textContent = `${a.n} questions (${a.n_answerable} answerable, ${a.n_unanswerable} out of scope). Headline numbers use the ${t.n}-question test split; the refusal threshold (${e.tau_chosen_on_dev}) was tuned on the dev split only.`;
    const k = [['Right document ranked 1st', t['retrieval_hit@1']], ['Right document in top 3', t['retrieval_hit@3']], ['Answers correct', t.answer_accuracy], ['Out-of-scope refused', t.refusal_recall], ['False refusals', t.false_refusal_rate], ['Wrong answers', t.wrong_answer_rate]];
    $('#kpis').innerHTML = k.map(([l, v]) => `<div class="kpi"><b>${pc(v)}</b><span>${l}</span></div>`).join('');
    $('#failures').innerHTML = e.failures.map(f => `<li><b>${esc(f.q)}</b> ${f.answerable ? (f.why.answered ? 'answered wrongly' : 'refused') : 'should have refused'} (confidence ${Math.round(f.conf * 100)}%)</li>`).join('');
  } catch { $('#quality-intro').textContent = 'No eval results yet. Run: python evals/run_evals.py'; }
  const s = await api('/stats');
  $('#usage').innerHTML = [['Questions asked', s.total], ['Answered', s.answered], ['Refused', s.refused], ['Awaiting review', s.pending_review], ['Thumbs up', s.helpful], ['Thumbs down', s.not_helpful]].map(([l, v]) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`).join('');
}
async function loadSources() {
  const s = await api('/sources');
  $('#source-list').innerHTML = s.map(d => `<a href="${esc(d.url)}" target="_blank" rel="noopener"><span>${esc(d.doc)}</span><span style="color:var(--mute)">${d.chunks} passages</span></a>`).join('');
}
badge();
